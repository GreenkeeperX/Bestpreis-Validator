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
import os
import random
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from . import db, lesen, links, sources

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
_wecker = threading.Event()
_zustand = {"laeuft": None, "seit": None}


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
        rows = [dict(r) for r in con.execute(
            "SELECT q.*, (SELECT count(*) FROM link l WHERE l.host = q.host) AS links FROM quelle q ORDER BY q.host")]
        warte = con.execute(
            "SELECT count(*) FROM link l JOIN vorhaben v ON v.id = l.vorhaben LEFT JOIN pruefung p ON p.link = l.id "
            "LEFT JOIN alternative a ON a.id = l.alternative "
            f"WHERE v.status IN ('eingang','aktiv','spaeter') AND coalesce(a.zaehlt, 1) = 1 AND (p.faellig IS NULL OR p.faellig <= ?)", (_iso(_jetzt()),)).fetchone()[0]
    finally:
        con.close()
    for q in rows:
        q["ruht"] = ruht(q)
    return {"an": s["an"], "stunden": s["stunden"], "abstand": s["abstand"], "faellig": warte,
            "laeuft": _zustand["laeuft"], "kennung": USER_AGENT, "quellen": rows}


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


# ------------------------------------------------------------------ einen Link prüfen

def _bewerten(url, html, bevorzugt=None, zuletzt=None):
    ergebnis = lesen.lesen(html, url)
    zustand, kandidat, grund = lesen.entscheiden(ergebnis, bevorzugt, zuletzt)
    return ergebnis, zustand, kandidat, grund


def test(body):
    """Verbindungstest: eine Adresse abrufen und zeigen, was die Leser finden. Speichert keinen Preis; der Abruf
    zählt aber für die Quelle (eine Sperre lässt sie ruhen)."""
    url = links.clean(str(body.get("url") or ""))[0]
    host = links.hauptdomain(url)
    from .vorhaben import _write
    q = _write(lambda con: _quelle(con, host))
    if ruht(q):
        return {"url": url, "host": host, "ok": False, "fehler": f"Quelle {ruht(q)}; der Test wartet wie der Abruf."}
    start = time.monotonic()
    try:
        ende, html = HOLEN(url)
    except Fehler as e:
        if e.art != "adresse":
            _write(lambda con: _quelle_merken(con, host, e))
        return {"url": url, "host": host, "ok": False, "fehler": str(e), "art": e.art,
                "ms": round((time.monotonic() - start) * 1000)}
    _write(lambda con: _quelle_merken(con, host))
    ergebnis, zustand, kandidat, grund = _bewerten(ende, html)
    return {"url": url, "host": host, "ok": True, "ende": ende, "ms": round((time.monotonic() - start) * 1000),
            "bytes": len(html), "ergebnis": ergebnis, "zustand": zustand, "kandidat": kandidat, "grund": grund}


def _naechster(con, abstand):
    """Der nächste fällige Link, dessen Quelle weder ruht noch gerade dran war."""
    jetzt = _jetzt()
    zeilen = con.execute(
        "SELECT l.id, l.url, l.host FROM link l JOIN vorhaben v ON v.id = l.vorhaben LEFT JOIN pruefung p ON p.link = l.id "
        "LEFT JOIN alternative a ON a.id = l.alternative "
        "WHERE v.status IN ('eingang','aktiv','spaeter') AND coalesce(a.zaehlt, 1) = 1 AND (p.faellig IS NULL OR p.faellig <= ?) "
        "ORDER BY coalesce(p.faellig, '') LIMIT 500", (_iso(jetzt),)).fetchall()
    grenze = _iso(jetzt - datetime.timedelta(seconds=abstand))
    quellen_ = {r["host"]: dict(r) for r in con.execute("SELECT * FROM quelle")}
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
    try:
        ende, html = HOLEN(l["url"])
        fehler = None
    except Fehler as e:
        fehler, html, ende = e, "", l["url"]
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
        if fehler is None or fehler.art != "adresse":
            _quelle_merken(con, l["host"], fehler)
        werte = {"versuch": _iso(jetzt), "zustand": zustand, "grund": grund, "faellig": naechste,
                 "betrag": None, "versand": None, "methode": "", "art": ""}
        if ergebnis:
            werte.update(titel=ergebnis["titel"][:300], ean=ergebnis["ean"],
                         verfuegbar=None if ergebnis["verfuegbar"] is None else int(ergebnis["verfuegbar"]))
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
    _write(speichern)
    return {"zustand": zustand, "grund": grund, "kandidat": kandidat}


def _anderes_produkt(alt, neu):
    """Leitet die Adresse auf einen anderen Pfad um (nicht nur http -> https, www oder ein Schrägstrich)?"""
    pfad = lambda u: urllib.parse.urlsplit(u).path.rstrip("/").lower()
    return pfad(alt) != pfad(neu) and pfad(neu) not in ("", "/")


def _preis_eintragen(con, l, kandidat, verfuegbar, heute):
    """Höchstens ein automatischer Preis je Link und Tag: gibt es heute schon einen, wird er aktualisiert."""
    notiz = "automatisch, Bestpreis laut Vergleichsseite" if kandidat["art"] == "ab" else "automatisch"
    r = con.execute("SELECT id FROM preis WHERE vorhaben = ? AND url = ? AND quelle = 'abruf' AND am = ?",
                    (l["vorhaben"], l["url"], heute)).fetchone()
    if r:
        con.execute("UPDATE preis SET betrag = ?, versand = ?, lieferbar = ?, methode = ?, notiz = ? WHERE id = ?",
                    (kandidat["betrag"], kandidat["versand"], verfuegbar, kandidat["methode"], notiz, r[0]))
    else:
        con.execute("INSERT INTO preis (vorhaben, shop, betrag, versand, url, notiz, am, angelegt, quelle, lieferbar, methode, zustand, alternative) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,(SELECT alternative FROM link WHERE id = ?))",
                    (l["vorhaben"], l["shop"], kandidat["betrag"], kandidat["versand"], l["url"], notiz, heute, db.now(),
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
    """Einen fälligen Link prüfen. True, wenn etwas zu tun war."""
    s = einstellungen()
    con = db.connect()
    try:
        z = _naechster(con, s["abstand"])
    finally:
        con.close()
    if not z:
        return False
    _zustand.update(laeuft=z["url"], seit=_iso(_jetzt()))
    try:
        link_pruefen(z["id"])
    finally:
        _zustand.update(laeuft=None, seit=None)
    return True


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
