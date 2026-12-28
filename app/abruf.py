"""Preise automatisch abrufen: Warteschlange, schonender Abruf, Quellenstatus und Verbindungstest.

Regeln (CLAUDE.md, wie im eShopKompass):
- Die Kaufzentrale gibt sich ehrlich zu erkennen (USER_AGENT) und tarnt sich nie.
- Je Shop (Hauptdomain) liegen zwischen zwei Abrufen mindestens ABSTAND Sekunden; andere Shops laufen dazwischen.
- Bei 403, 429 oder einer Prüfseite (Captcha, Browserprüfung) ruht der Shop 24 Stunden, auch für Abrufe von Hand.
  Ein Retry-After, das länger ist, gilt. Wiederholte andere Fehler führen zu 1, 6 und 24 Stunden Pause.
- Abgerufen wird nur das öffentliche Internet: Router, andere Container und der Server selbst sind tabu, auch über
  Weiterleitungen.
- Ein Preis wird nur übernommen, wenn die Seite ihn eindeutig nennt (lesen.entscheiden). Sonst entsteht ein
  Vorschlag, den der Mensch übernimmt oder verwirft.
"""
import datetime
import gzip
import ipaddress
import json
import os
import random
import re
import socket
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from . import db, geld, lesen, links, sources

USER_AGENT = f"Kaufzentrale/{sources.VERSION} (privater Preisvergleich, selbst gehostet)"
MAX_BYTES = 3_000_000
TIMEOUT = 20
GESPERRT = (403, 429)
RUHE_SPERRE = 24 * 3600
RUHE_MAX = 7 * 24 * 3600
RUHE_FEHLER = ((3, 3600), (6, 6 * 3600), (12, 24 * 3600))     # nach so vielen Fehlern in Folge so lange Pause
_PRUEFSEITE = re.compile(r"(?i)(/cdn-cgi/challenge-platform|cf-browser-verification|cf-chl-|captcha-delivery|"
                         r"geo\.captcha|datadome|px-captcha|perimeterx|automated access to amazon|"
                         r"api-services-support@amazon)")
_PRUEFSEITE_KLEIN = re.compile(r"(?i)(captcha|are you a robot|are you human|unusual traffic|automated access|"
                               r"bist du ein mensch|sind sie ein mensch|kein roboter|just a moment|checking your browser)")
PROBE_TAGE = 30                    # so lange zählt ein Abruf für die Trefferquote
PROTOKOLL_TESTS = 40               # so viele Verbindungstests stehen im Protokoll
_wecker = threading.Event()
_zustand = {"laeuft": None, "seit": None, "reihe": 0}


def einstellungen():
    def zahl(name, std, mini):
        try:
            return max(mini, float(os.environ.get(name, std)))
        except ValueError:
            return std
    return {"an": os.environ.get("ABRUF", "an").strip().lower() not in ("aus", "0", "nein", "off", "false"),
            "stunden": zahl("ABRUF_STUNDEN", 24, 1), "abstand": zahl("ABRUF_ABSTAND", 20, 5)}




def _jetzt():
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(t):
    return t.isoformat(timespec="seconds")


# ------------------------------------------------------------------ Abruf

class Fehler(Exception):
    """Abruf gescheitert. art: 'fehler' (zählt für die Quelle), 'seite' (nur dieser Link), 'gesperrt', 'adresse'."""
    def __init__(self, text, art="fehler", status=None, warten=None):
        super().__init__(text)
        self.art, self.status, self.warten = art, status, warten


def adresse_pruefen(url):
    """Wirft Fehler, wenn die Adresse nicht ins öffentliche Internet führt. Lässt sich der Name hier nicht auflösen
    (etwa hinter einem Proxy), entscheidet der Abruf selbst."""
    p = urllib.parse.urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Fehler("nur http und https", "adresse")
    if p.username or p.password:
        raise Fehler("Adresse mit Zugangsdaten", "adresse")
    if p.port not in (None, 80, 443):
        raise Fehler("nur die üblichen Ports 80 und 443", "adresse")
    host = p.hostname.strip("[]")
    try:
        adressen = {ipaddress.ip_address(host)}
    except ValueError:
        if host == "localhost" or host.endswith((".localhost", ".local", ".lan", ".home.arpa", ".internal")):
            raise Fehler("Adresse im eigenen Netz", "adresse") from None
        try:
            adressen = {ipaddress.ip_address(i[4][0].split("%")[0]) for i in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
        except (OSError, UnicodeError, ValueError):
            return
    for a in adressen:
        if getattr(a, "ipv4_mapped", None):
            a = a.ipv4_mapped
        if not a.is_global:
            raise Fehler("Adresse im eigenen Netz", "adresse")


class _Weiter(urllib.request.HTTPRedirectHandler):
    max_redirections = 5

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        adresse_pruefen(urllib.parse.urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _warten(headers):
    v = (headers.get("Retry-After") or "").strip() if headers else ""
    if v.isdigit():
        return min(int(v), RUHE_MAX)
    try:
        t = datetime.datetime.strptime(v, "%a, %d %b %Y %H:%M:%S %Z").replace(tzinfo=datetime.timezone.utc)
        return max(0, min(int((t - _jetzt()).total_seconds()), RUHE_MAX))
    except ValueError:
        return None


def holen(url):
    """Seite abrufen. Gibt (Endadresse, HTML) zurück oder wirft Fehler."""
    adresse_pruefen(url)
    opener = urllib.request.build_opener(_Weiter())
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml",
                                               "Accept-Language": "de-DE,de;q=0.9", "Accept-Encoding": "gzip, deflate"})
    try:
        with opener.open(req, timeout=TIMEOUT) as r:
            roh = r.read(MAX_BYTES + 1)
            ende, ctype, enc = r.geturl(), r.headers.get("Content-Type", ""), (r.headers.get("Content-Encoding") or "").lower()
    except urllib.error.HTTPError as e:
        warten = _warten(e.headers)
        if e.code in GESPERRT:
            raise Fehler(f"Shop lehnt ab ({e.code})", "gesperrt", e.code, warten) from None
        if e.code in (404, 410):
            raise Fehler(f"Seite nicht gefunden ({e.code})", "seite", e.code) from None
        if e.code == 503:
            try:
                body = e.read(200_000).decode("utf-8", "replace")
            except Exception:
                body = ""
            if pruefseite(body):
                raise Fehler("Prüfseite statt Produktseite (503)", "gesperrt", 503, warten) from None
        raise Fehler(f"Antwort {e.code}", "fehler", e.code, warten) from None
    except Fehler:
        raise
    except (urllib.error.URLError, OSError, ValueError) as e:
        grund = getattr(e, "reason", e)
        raise Fehler(f"keine Verbindung: {str(grund)[:120]}") from None
    if len(roh) > MAX_BYTES:
        raise Fehler("Seite größer als 3 MB", "seite")
    try:
        if enc == "gzip":
            roh = gzip.decompress(roh)
        elif enc == "deflate":
            roh = zlib.decompress(roh)
    except (OSError, zlib.error):
        raise Fehler("Seite nicht lesbar (Komprimierung)") from None
    if ctype and not re.search(r"(?i)html|xml", ctype):
        raise Fehler(f"keine Webseite ({ctype.split(';')[0]})", "seite")
    m = re.search(r"(?i)charset=([\w-]+)", ctype) or re.search(rb"(?i)<meta[^>]+charset=[\"']?([\w-]+)", roh[:4096])
    charset = (m.group(1).decode() if isinstance(m.group(1), bytes) else m.group(1)) if m else "utf-8"
    try:
        html = roh.decode(charset, "replace")
    except LookupError:
        html = roh.decode("utf-8", "replace")
    if pruefseite(html):
        raise Fehler("Prüfseite statt Produktseite", "gesperrt", 200)
    return ende, html


def pruefseite(html):
    """Browserprüfung oder Captcha statt Produktseite? Das Wort „Captcha“ allein zählt nur auf kleinen Seiten,
    weil große Produktseiten es manchmal irgendwo im Code tragen."""
    return bool(_PRUEFSEITE.search(html[:300_000]) or (len(html) < 60_000 and _PRUEFSEITE_KLEIN.search(html)))


HOLEN = holen          # Tests ersetzen das durch eine Funktion ohne Netz


# ------------------------------------------------------------------ Quellen
# Abstand, Ruhezeit und Fehler eines Shops gelten für den ganzen Server und stehen in der Datei des Betreibers: Für den Shop kommen auch
# die Abrufe der Konten von derselben Stelle. Versandregel und „abgeschaltet“ hat jedes Konto für sich; schaltet der Betreiber einen Shop
# ab, gilt das für alle.

KONTO_LINKS = 100                  # so viele Links je Konto ruft der Server ab


def _haupt(fn):
    """fn(con) als Änderung in der Datei des Betreibers."""
    from .vorhaben import _write
    with db.haupt():
        return _write(fn)


def quellenstand():
    """{Shop: Zeile} mit dem gemeinsamen Zustand; im Konto zählt auch das eigene „abgeschaltet“."""
    def zeilen():
        con = db.connect()
        try:
            return {r["host"]: dict(r) for r in con.execute("SELECT * FROM quelle")}
        finally:
            con.close()
    with db.haupt():
        stand = zeilen()
    if db.im_konto():
        for host, q in zeilen().items():
            if q["aus"]:
                stand.setdefault(host, {"host": host, "ruhe_bis": None, "versuch": None})["aus"] = 1
    return stand


def _quelle(con, host):
    r = con.execute("SELECT * FROM quelle WHERE host = ?", (host,)).fetchone()
    if r:
        return dict(r)
    con.execute("INSERT INTO quelle (host) VALUES (?)", (host,))
    return dict(con.execute("SELECT * FROM quelle WHERE host = ?", (host,)).fetchone())


def ruht(q, jetzt=None):
    """Grund, warum die Quelle gerade nicht abgerufen wird, sonst ''."""
    if q.get("aus"):
        return "abgeschaltet"
    if q.get("ruhe_bis") and q["ruhe_bis"] > _iso(jetzt or _jetzt()):
        return f"ruht bis {q['ruhe_bis']}"
    return ""


def _quelle_merken(con, host, fehler=None):
    """Ergebnis eines Abrufs für die Quelle festhalten (Versuch, Erfolg, Fehlerzähler, Ruhezeit)."""
    q = _quelle(con, host)
    t = _jetzt()
    werte = {"versuch": _iso(t), "abrufe": (q["abrufe"] or 0) + 1}
    if fehler is None or fehler.art == "seite":
        werte.update(erfolg=_iso(t), fehler_folge=0, status="ok", grund=fehler and str(fehler) or "")
    elif fehler.art == "gesperrt":
        dauer = max(RUHE_SPERRE, fehler.warten or 0)
        werte.update(status="gesperrt", grund=str(fehler), fehler_folge=(q["fehler_folge"] or 0) + 1,
                     ruhe_bis=_iso(t + datetime.timedelta(seconds=min(dauer, RUHE_MAX))))
    else:
        n = (q["fehler_folge"] or 0) + 1
        werte.update(status="fehler", grund=str(fehler), fehler_folge=n)
        dauer = max([d for schwelle, d in RUHE_FEHLER if n >= schwelle] + [fehler.warten or 0, 0])
        if dauer:
            werte["ruhe_bis"] = _iso(t + datetime.timedelta(seconds=min(dauer, RUHE_MAX)))
    con.execute(f"UPDATE quelle SET {', '.join(k + ' = ?' for k in werte)} WHERE host = ?", (*werte.values(), host))


def quellen():
    s = einstellungen()
    con = db.connect()
    try:
        # Ohne eigenen Link nur Shops, die getestet, geregelt oder abgeschaltet sind: Die übrigen kommen aus Konten und gehen hier niemanden an
        rows = [dict(r) for r in con.execute(
            "SELECT q.*, (SELECT count(*) FROM link l WHERE l.host = q.host) AS links FROM quelle q ORDER BY q.host")]
        geprobt = {r[0] for r in con.execute("SELECT DISTINCT host FROM probe")}
        rows = [q for q in rows if q["links"] or q["aus"] or q["versand"] is not None or q["versand_frei"] is not None or q["host"] in geprobt]
        warte = con.execute(
            "SELECT count(*) FROM link l JOIN vorhaben v ON v.id = l.vorhaben LEFT JOIN pruefung p ON p.link = l.id "
            "LEFT JOIN alternative a ON a.id = l.alternative "
            f"WHERE v.status IN ('eingang','aktiv','spaeter') AND coalesce(a.zaehlt, 1) = 1 AND (p.faellig IS NULL OR p.faellig <= ?)", (_iso(_jetzt()),)).fetchone()[0]
        bekannt = {q["host"] for q in rows}         # noch nie abgerufene Shops, damit sie schon eine Versandregel bekommen können
        for r in con.execute("SELECT host, count(*) AS links FROM link WHERE host != '' GROUP BY host"):
            if r["host"] not in bekannt:
                rows.append({"host": r["host"], "aus": 0, "ruhe_bis": None, "versuch": None, "erfolg": None, "status": "", "grund": "",
                             "versand": None, "versand_frei": None, "links": r["links"]})
        quoten = _quoten(con)
        tests = con.execute("SELECT count(*) FROM probe WHERE art = 'test'").fetchone()[0]
    finally:
        con.close()
    rows.sort(key=lambda q: q["host"])
    if db.im_konto():               # nur, ob der Shop gerade ruht; wann und wie oft andere ihn abrufen, steht hier nicht
        stand, jetzt = quellenstand(), _iso(_jetzt())
        with db.haupt():
            haupt_aus = {h for h, q in quellenstand().items() if q.get("aus")}
        for q in rows:
            bis = stand.get(q["host"], {}).get("ruhe_bis")
            q.update(ruhe_bis=bis if bis and bis > jetzt else None, fest=q["host"] in haupt_aus, versuch=None, erfolg=None, status="", grund="")
            q["aus"] = int(bool(q["aus"]) or q["fest"])
    for q in rows:
        q["ruht"] = ruht(q)
        q["quote"] = quoten.get(q["host"])
        q["vergleich"] = links.vergleichsseite(q["host"])
    return {"an": s["an"], "stunden": s["stunden"], "abstand": s["abstand"], "faellig": warte,
            "tests": tests, "probe_tage": PROBE_TAGE, "laeuft": None if db.im_konto() else _zustand["laeuft"], "max_links": KONTO_LINKS if db.im_konto() else None, "kennung": USER_AGENT, "quellen": rows}


def quelle_schalten(body):
    host = str(body.get("host") or "").strip().lower()
    if not host:
        raise ValueError("Quelle fehlt")
    from .vorhaben import _write
    def run(con):
        _quelle(con, host)
        con.execute("UPDATE quelle SET aus = ? WHERE host = ?", (1 if body.get("aus") else 0, host))
    _write(run)
    _wecker.set()
    return {"ok": True}


def versandregel_setzen(body):
    """Pauschale und „frei ab“ eines Shops; beides leer löscht die Regel. Gilt für neue Preise ohne bekannten Versand und
    gleich für den jüngsten automatischen Preis jedes Links. Ältere Preise bleiben, wie sie waren."""
    host = links.hauptdomain(str(body.get("host") or "").strip().lower())
    if not host:
        raise ValueError("Shop fehlt")
    if links.vergleichsseite(host):
        raise ValueError("Bei einem Preisvergleich hat jeder Händler eigenen Versand")
    pauschale, frei = geld.wert(body.get("versand")), geld.wert(body.get("frei_ab"))
    from .vorhaben import _write, versand_regel

    def run(con):
        _quelle(con, host)
        con.execute("UPDATE quelle SET versand = ?, versand_frei = ? WHERE host = ?", (pauschale, frei, host))
        n = 0
        for l in con.execute("SELECT vorhaben, url FROM link WHERE host = ?", (host,)).fetchall():
            p = con.execute("SELECT id, betrag, versand, versand_regel, methode FROM preis WHERE vorhaben = ? AND url = ? AND quelle = 'abruf' "
                            "ORDER BY am DESC, id DESC LIMIT 1", (l["vorhaben"], l["url"])).fetchone()
            if p and (p["versand"] is None or p["versand_regel"]):
                v = versand_regel(con, l["url"], p["betrag"])
                con.execute("UPDATE preis SET versand = ?, versand_regel = ? WHERE id = ?", (v, int(v is not None), p["id"]))
                n += v != p["versand"]
        return n
    return {"ok": True, "preise": _write(run)}


# ------------------------------------------------------------------ Trefferquote und Protokoll

def _probe_merken(con, host, art, zustand, grund="", methode="", ms=None, einzel=None):
    """Ergebnis eines Abrufs oder Tests festhalten; was älter als PROBE_TAGE ist, fällt weg."""
    con.execute("DELETE FROM probe WHERE am < ?", (_iso(_jetzt() - datetime.timedelta(days=PROBE_TAGE)),))
    con.execute("INSERT INTO probe (am, host, art, zustand, grund, methode, ms, einzel) VALUES (?,?,?,?,?,?,?,?)",
                (_iso(_jetzt()), host, art, zustand, grund, methode, ms, json.dumps(einzel, ensure_ascii=False) if einzel else ""))


def _quoten(con):
    """Je Shop: wie viele Abrufe und Tests der letzten PROBE_TAGE einen eindeutigen Preis brachten."""
    out = {}
    for r in con.execute("SELECT host, zustand, count(*) AS n FROM probe WHERE am >= ? GROUP BY host, zustand",
                         (_iso(_jetzt() - datetime.timedelta(days=PROBE_TAGE)),)):
        q = out.setdefault(r["host"], {"alle": 0, "ok": 0, "pruefen": 0, "nichts": 0, "gesperrt": 0, "fehler": 0})
        q["alle"] += r["n"]
        q[r["zustand"]] += r["n"]
    return out


_ZUSTAND_TEXT = {"ok": "eindeutig", "pruefen": "Vorschlag", "nichts": "kein Preis", "gesperrt": "gesperrt", "fehler": "Fehler"}


def protokoll():
    """Trefferquote je Shop und die letzten Verbindungstests als Text zum Weitergeben. Enthält nur die getesteten Adressen
    und was dort gelesen wurde: keine Vorhaben, keine Adressen aus der Liste, nichts über den eigenen Server."""
    con = db.connect()
    try:
        quoten = _quoten(con)
        tests = con.execute("SELECT * FROM probe WHERE art = 'test' ORDER BY id DESC LIMIT ?", (PROTOKOLL_TESTS,)).fetchall()[::-1]
    finally:
        con.close()
    z = [f"Kaufzentrale {sources.VERSION}, Protokoll des Abrufs vom {_iso(_jetzt())[:16].replace('T', ' ')} UTC", "",
         f"Trefferquote je Shop, Abrufe und Tests der letzten {PROBE_TAGE} Tage:"]
    for host, q in sorted(quoten.items()):
        rest = ", ".join(f"{q[k]} {t}" for k, t in _ZUSTAND_TEXT.items() if q[k])
        z.append(f"- {host}: {q['ok']} von {q['alle']} ({rest})")
    if not quoten:
        z.append("- noch keine Abrufe")
    z += ["", f"Verbindungstests ({len(tests)}):" if tests else "Noch kein Verbindungstest."]
    for i, t in enumerate(tests, 1):
        e = json.loads(t["einzel"] or "{}")
        z += ["", f"{i}. {e.get('url') or t['host']}",
              f"   {_ZUSTAND_TEXT[t['zustand']]}{': ' + t['grund'] if t['grund'] else ''} · {t['ms']} ms"
              + (f" · {e['kb']} KB" if "kb" in e else "") + f" · {t['am'][:16].replace('T', ' ')} UTC"]
        if e.get("ende"):
            z.append(f"   weitergeleitet nach {e['ende']}")
        if "titel" in e:
            liefer = {True: "ja", False: "nein"}.get(e["verfuegbar"], "unbekannt")
            z.append(f"   Titel: {e['titel'] or '-'} · EAN: {e['ean'] or '-'} · lieferbar: {liefer}")
            for k in e["kandidaten"]:
                versand = "unbekannt" if k["versand"] is None else geld.text(k["versand"])
                haendler = f", {k['haendler']}" if k.get("haendler") else ""
                betrag = geld.text(k["betrag"]) if k["waehrung"] == "EUR" else f"{k['betrag'] / 100:.2f} {k['waehrung']}"
                z.append(f"   {k['methode']}: {betrag}, Versand {versand}, {k['art']}{haendler}")
            for h in e["hinweise"]:
                z.append(f"   Hinweis: {h}")
            s = e["spuren"]
            z.append(f"   Aufbau: JSON-LD {s['ldbloecke']} ({', '.join(s['jsonld']) or '-'}) · Microdata {', '.join(s['microdata']) or '-'}"
                     f" · Meta {', '.join(s['meta']) or '-'} · Muster {s['muster']} · Angebote {s['angebote']}")
    return {"text": "\n".join(z) + "\n", "tests": len(tests)}


# ------------------------------------------------------------------ einen Link prüfen

def _bewerten(url, html, bevorzugt=None, zuletzt=None):
    ergebnis = lesen.lesen(html, url)
    zustand, kandidat, grund = lesen.entscheiden(ergebnis, bevorzugt, zuletzt)
    return ergebnis, zustand, kandidat, grund


def test(body):
    """Verbindungstest: eine Adresse abrufen und zeigen, was die Leser finden. Speichert keinen Preis; der Abruf
    zählt aber für die Quelle (eine Sperre lässt sie ruhen) und die Trefferquote. War der Shop gerade erst dran, steht in
    „warten“, nach wie vielen Sekunden der Test wieder darf."""
    url = links.clean(str(body.get("url") or ""))[0]
    host = links.hauptdomain(url)
    abstand = einstellungen()["abstand"]

    def anmelden(con):
        """Shop belegen, damit Test und Warteschlange den Abstand einhalten. Gibt Quelle und Wartezeit zurück."""
        q = _quelle(con, host)
        seit = (_jetzt() - datetime.datetime.fromisoformat(q["versuch"])).total_seconds() if q["versuch"] else abstand
        warten = max(0, int(abstand - seit + 0.999))
        if not ruht(q) and not warten:
            con.execute("UPDATE quelle SET versuch = ? WHERE host = ?", (_iso(_jetzt()), host))
        return q, warten
    q, warten = _haupt(anmelden)
    if ruht(q):
        return {"url": url, "host": host, "ok": False, "fehler": f"Quelle {ruht(q)}; der Test wartet wie der Abruf."}
    if warten:
        return {"url": url, "host": host, "ok": False, "warten": warten, "fehler": f"Der Shop war gerade dran, noch {warten} Sekunden Pause"}
    start = time.monotonic()
    try:
        ende, html = HOLEN(url)
    except Fehler as e:
        ms = round((time.monotonic() - start) * 1000)

        def gescheitert(con):
            _quelle_merken(con, host, e)
            _probe_merken(con, host, "test", "gesperrt" if e.art == "gesperrt" else "fehler", str(e), ms=ms, einzel={"url": url})
        if e.art != "adresse":
            _haupt(gescheitert)
        return {"url": url, "host": host, "ok": False, "fehler": str(e), "art": e.art, "ms": ms}
    ms = round((time.monotonic() - start) * 1000)
    ergebnis, zustand, kandidat, grund = _bewerten(ende, html)

    def merken(con):
        _quelle_merken(con, host)
        _probe_merken(con, host, "test", zustand, grund, kandidat["methode"] if kandidat else "", ms,
                      {"url": url, "ende": ende if ende != url else "", "kb": round(len(html) / 1024), "titel": ergebnis["titel"][:120],
                       **{k: ergebnis[k] for k in ("ean", "verfuegbar", "kandidaten", "hinweise", "spuren")}})
    _haupt(merken)
    return {"url": url, "host": host, "ok": True, "ende": ende, "ms": ms,
            "bytes": len(html), "ergebnis": ergebnis, "zustand": zustand, "kandidat": kandidat, "grund": grund}


def _naechster(con, abstand):
    """Der nächste fällige Link, dessen Quelle weder ruht noch gerade dran war."""
    jetzt = _jetzt()
    zeilen = con.execute(
        "SELECT l.id, l.url, l.host FROM link l JOIN vorhaben v ON v.id = l.vorhaben LEFT JOIN pruefung p ON p.link = l.id "
        "LEFT JOIN alternative a ON a.id = l.alternative "
        "WHERE v.status IN ('eingang','aktiv','spaeter') AND coalesce(a.zaehlt, 1) = 1 AND (p.faellig IS NULL OR p.faellig <= ?) "
        + (f"AND l.id IN (SELECT id FROM link ORDER BY id LIMIT {KONTO_LINKS}) " if db.im_konto() else "") +
        "ORDER BY coalesce(p.faellig, '') LIMIT 500", (_iso(jetzt),)).fetchall()
    grenze = _iso(jetzt - datetime.timedelta(seconds=abstand))
    quellen_ = quellenstand()
    for z in zeilen:
        q = quellen_.get(z["host"]) or {}
        if ruht(q, jetzt) or (q.get("versuch") and q["versuch"] > grenze):
            continue
        return dict(z)
    return None


def link_pruefen(lid):
    """Einen Link abrufen, lesen und das Ergebnis speichern. Gibt den neuen Prüfstand zurück."""
    from .vorhaben import _write, _today
    con = db.connect()
    try:
        l = con.execute("SELECT l.*, v.ean AS v_ean FROM link l JOIN vorhaben v ON v.id = l.vorhaben WHERE l.id = ?", (lid,)).fetchone()
        if not l:
            raise LookupError("Link nicht gefunden")
        l = dict(l)
        letzter = con.execute("SELECT betrag FROM preis WHERE vorhaben = ? AND url = ? AND quelle = 'abruf' "
                              "ORDER BY am DESC, id DESC LIMIT 1", (l["vorhaben"], l["url"])).fetchone()
    finally:
        con.close()
    s = einstellungen()
    jetzt = _jetzt()
    naechste = _iso(jetzt + datetime.timedelta(hours=s["stunden"], minutes=random.randint(0, 90)))
    start = time.monotonic()
    try:
        ende, html = HOLEN(l["url"])
        fehler = None
    except Fehler as e:
        fehler, html, ende = e, "", l["url"]
    ms = round((time.monotonic() - start) * 1000)
    if fehler is None:
        ergebnis, zustand, kandidat, grund = _bewerten(ende, html, l["methode"] or None, letzter and letzter[0])
        if (links.clean(ende)[1] != l["schluessel"] and links.hauptdomain(ende) == l["host"]
                and _anderes_produkt(l["url"], ende)):
            zustand, kandidat, grund = "pruefen", kandidat, "Adresse leitet auf eine andere Seite um"
    else:
        ergebnis, kandidat = None, None
        zustand = "gesperrt" if fehler.art == "gesperrt" else "fehler"
        grund = str(fehler)

    def speichern(con):
        # Während des Abrufs gelöscht oder eine Sicherung zurückgespielt? Dann gehört das Ergebnis zu nichts mehr
        if not con.execute("SELECT 1 FROM link WHERE id = ? AND vorhaben = ? AND schluessel = ?", (lid, l["vorhaben"], l["schluessel"])).fetchone():
            return
        werte = {"versuch": _iso(jetzt), "zustand": zustand, "grund": grund, "faellig": naechste,
                 "betrag": None, "versand": None, "methode": "", "art": "", "angebote": ""}
        if ergebnis:
            werte.update(titel=ergebnis["titel"][:300], ean=ergebnis["ean"],
                         verfuegbar=None if ergebnis["verfuegbar"] is None else int(ergebnis["verfuegbar"]),
                         angebote=json.dumps(ergebnis["angebote"], ensure_ascii=False) if ergebnis["angebote"] else "")
        if kandidat:
            werte.update(betrag=kandidat["betrag"], versand=kandidat["versand"], methode=kandidat["methode"], art=kandidat["art"])
        if zustand == "ok":
            werte["erfolg"] = _iso(jetzt)
            _preis_eintragen(con, l, kandidat, werte.get("verfuegbar"), _today())
        if fehler is not None and fehler.art == "fehler":
            werte["faellig"] = _iso(jetzt + datetime.timedelta(hours=6))
        if ergebnis and ergebnis["ean"] and not l["v_ean"] and l["alternative"] is None:   # sonst wäre es die EAN einer Alternative
            con.execute("UPDATE vorhaben SET ean = ? WHERE id = ? AND ean = ''", (ergebnis["ean"], l["vorhaben"]))
        if not con.execute("SELECT 1 FROM pruefung WHERE link = ?", (lid,)).fetchone():
            con.execute("INSERT INTO pruefung (link) VALUES (?)", (lid,))
        con.execute(f"UPDATE pruefung SET {', '.join(k + ' = ?' for k in werte)} WHERE link = ?", (*werte.values(), lid))
    if fehler is None or fehler.art != "adresse":
        fuer_konto = bool(db.im_konto())

        def shop_merken(con):
            if fuer_konto and (fehler is None or fehler.art != "gesperrt"):
                # Kaputte Adressen eines Gasts sollen den Shop nicht für alle ruhen lassen; Abstand und Sperren gelten gemeinsam
                _quelle(con, l["host"])
                con.execute("UPDATE quelle SET versuch = ?, abrufe = abrufe + 1 WHERE host = ?", (_iso(_jetzt()), l["host"]))
                return
            _quelle_merken(con, l["host"], fehler)
            if not fuer_konto:          # die Trefferquote zeigt nur die eigenen Abrufe
                _probe_merken(con, l["host"], "abruf", zustand, grund, kandidat["methode"] if kandidat else "", ms)
        _haupt(shop_merken)             # auch wenn der Link inzwischen weg ist: Der Shop wurde ja abgerufen
    _write(speichern)
    return {"zustand": zustand, "grund": grund, "kandidat": kandidat}


def _anderes_produkt(alt, neu):
    """Leitet die Adresse auf einen anderen Pfad um (nicht nur http -> https, www oder ein Schrägstrich)?"""
    if lesen.artikelnummer(alt) and lesen.artikelnummer(alt) == lesen.artikelnummer(neu):
        return False
    pfad = lambda u: urllib.parse.urlsplit(u).path.rstrip("/").lower()
    return pfad(alt) != pfad(neu) and pfad(neu) not in ("", "/")


def _preis_eintragen(con, l, kandidat, verfuegbar, heute):
    """Höchstens ein automatischer Preis je Link und Tag: gibt es heute schon einen, wird er aktualisiert."""
    notiz = "automatisch, Bestpreis laut Vergleichsseite" if kandidat["art"] == "ab" else "automatisch"
    versand, haendler = kandidat["versand"], kandidat.get("haendler") or ""
    if versand is None:
        from .vorhaben import versand_regel
        versand = versand_regel(con, l["url"], kandidat["betrag"])
    regel = int(versand is not None and kandidat["versand"] is None)
    r = con.execute("SELECT id FROM preis WHERE vorhaben = ? AND url = ? AND quelle = 'abruf' AND am = ?",
                    (l["vorhaben"], l["url"], heute)).fetchone()
    if r:
        con.execute("UPDATE preis SET betrag = ?, versand = ?, versand_regel = ?, haendler = ?, lieferbar = ?, methode = ?, notiz = ? WHERE id = ?",
                    (kandidat["betrag"], versand, regel, haendler, verfuegbar, kandidat["methode"], notiz, r[0]))
    else:
        con.execute("INSERT INTO preis (vorhaben, shop, betrag, versand, versand_regel, haendler, url, notiz, am, angelegt, quelle, lieferbar, methode, zustand, alternative) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,(SELECT alternative FROM link WHERE id = ?))",
                    (l["vorhaben"], l["shop"], kandidat["betrag"], versand, regel, haendler, l["url"], notiz, heute, db.now(),
                     "abruf", verfuegbar, kandidat["methode"], l["zustand"], l["id"]))


def vorschlag(body):
    """Vorschlag eines Links übernehmen (der Leser wird für diesen Link bevorzugt) oder verwerfen."""
    from .vorhaben import _write, _id, _today
    lid = _id(body, "link")
    nehmen = bool(body.get("uebernehmen"))

    def run(con):
        p = con.execute("SELECT * FROM pruefung WHERE link = ?", (lid,)).fetchone()
        l = con.execute("SELECT * FROM link WHERE id = ?", (lid,)).fetchone()
        if not p or not l or p["zustand"] != "pruefen" or p["betrag"] is None:
            raise LookupError("Kein Vorschlag für diesen Link")
        if nehmen:
            k = {"betrag": p["betrag"], "versand": p["versand"], "methode": p["methode"], "art": p["art"] or "preis"}
            if p["art"] == "angebot" and p["angebote"]:
                k["haendler"] = json.loads(p["angebote"])[0]["shop"]
            _preis_eintragen(con, dict(l), k, p["verfuegbar"], _today())
            con.execute("UPDATE link SET methode = ? WHERE id = ?", (p["methode"], lid))
        con.execute("UPDATE pruefung SET zustand = ?, grund = ?, erfolg = coalesce(?, erfolg) WHERE link = ?",
                    ("ok" if nehmen else "verworfen", "von Hand übernommen" if nehmen else "Vorschlag verworfen",
                     _iso(_jetzt()) if nehmen else None, lid))
    _write(run)
    return {"ok": True}


def jetzt_pruefen(body):
    """Alle Links eines Vorhabens nach vorn in die Warteschlange. Ruhende Quellen warten trotzdem."""
    from .vorhaben import _write, _id
    vid = _id(body, "vorhaben")

    def run(con):
        ids = [r[0] for r in con.execute("SELECT l.id FROM link l LEFT JOIN alternative a ON a.id = l.alternative "
                                         "WHERE l.vorhaben = ? AND coalesce(a.zaehlt, 1) = 1", (vid,))]
        for lid in ids:
            if not con.execute("SELECT 1 FROM pruefung WHERE link = ?", (lid,)).fetchone():
                con.execute("INSERT INTO pruefung (link) VALUES (?)", (lid,))
            con.execute("UPDATE pruefung SET faellig = '' WHERE link = ?", (lid,))
        return len(ids)
    n = _write(run)
    _wecker.set()
    return {"links": n, "an": einstellungen()["an"]}


# ------------------------------------------------------------------ Warteschlange

def schritt():
    """Einen fälligen Link prüfen, erst die des Betreibers, dann reihum die der Konten. True, wenn etwas zu tun war."""
    from . import konten
    s = einstellungen()
    aktive = konten.aktive()
    n = _zustand["reihe"] % len(aktive) if aktive else 0
    for kid in [None] + aktive[n:] + aktive[:n]:
        with db.konto(kid):
            try:
                con = db.connect()
                try:
                    z = _naechster(con, s["abstand"])
                finally:
                    con.close()
            except sqlite3.Error as e:
                if kid is None:
                    raise
                print(f"Abruf: Konto {kid} übersprungen: {e}", flush=True)      # ein kaputtes Konto hält die anderen nicht auf
                continue
            if not z:
                continue
            if kid:
                _zustand["reihe"] = aktive.index(kid) + 1
            _zustand.update(laeuft=z["url"] if kid is None else "Konto", seit=_iso(_jetzt()))
            try:
                link_pruefen(z["id"])
            finally:
                _zustand.update(laeuft=None, seit=None)
            return True
    return False


def schleife(stop):
    """Hintergrund-Thread des Servers: arbeitet die Warteschlange ab, eine Seite nach der anderen."""
    time.sleep(10)                      # erst den Server hochkommen lassen
    while not stop.is_set():
        if not einstellungen()["an"]:
            _wecker.wait(300)
            _wecker.clear()
            continue
        try:
            getan = schritt()
        except Exception as e:          # ein kaputter Link darf die Warteschlange nicht anhalten
            print(f"Abruf: {type(e).__name__}: {e}", flush=True)
            getan = False
        if not getan:
            _wecker.wait(30)
            _wecker.clear()
        else:
            time.sleep(1)
