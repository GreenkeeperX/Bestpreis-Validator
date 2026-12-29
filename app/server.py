"""Kleiner Webserver: liefert die Oberfläche und eine JSON-Schnittstelle. Aufbau wie im Pokédex und VR-Navigator."""
import csv
import gzip
import hashlib
import http.cookies
import io
import ipaddress
import json
import os
import re
import signal
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import abruf, anmeldung, betrieb, db, geld, geraeteliste, importe, konten, melden, sources, vorhaben, zugang

STATIC = os.path.join(os.path.dirname(__file__), "static")
LOCAL_SUFFIXES = (".home.arpa", ".local", ".lan", ".internal", ".localhost")
TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".html": "text/html; charset=utf-8"}


def host_allowed(host, extra=None):
    """Schutz gegen DNS-Rebinding: Eine fremde Webseite, deren Domain plötzlich auf den Server im Heimnetz zeigt, wäre
    für den Browser dieselbe Seite und könnte die Daten lesen. Angenommen werden nur IP-Adressen, localhost, Namen ohne
    Punkt, Namen im eigenen Netz (LOCAL_SUFFIXES) und, was in ALLOWED_HOSTS steht (mit Komma; „.beispiel.de“ gilt für
    alle Namen darunter)."""
    if not host:
        return True
    name = host.strip().lower()
    if name.startswith("["):
        name = name[1:].split("]")[0]
    elif name.count(":") == 1:
        name = name.split(":")[0]
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        pass
    name = name.rstrip(".")
    if "." not in name or name.endswith(LOCAL_SUFFIXES):
        return True
    extra = os.environ.get("ALLOWED_HOSTS", "") if extra is None else extra
    for e in (x.strip().lower().rstrip(".") for x in extra.split(",")):
        if e and (name == e or (e.startswith(".") and name.endswith(e))):
            return True
    return False


def _netze(text):
    netze = []
    for teil in (t.strip() for t in (text or "").split(",")):
        try:
            if teil:
                netze.append(ipaddress.ip_network(teil, strict=False))
        except ValueError:
            print(f"TRUSTED_PROXY: „{teil}“ ist keine Adresse und wird übergangen", file=sys.stderr)
    return netze


def echte_adresse(direkt, weiter, vertraut=None):
    """Adresse des Browsers für die Sperre nach Fehlversuchen. Hinter einem Reverse-Proxy kommt jede Anfrage von
    dessen Adresse; nur wenn sie in TRUSTED_PROXY steht (Adressen oder Netze mit Komma), gilt der letzte Eintrag in
    X-Forwarded-For, der nicht selbst ein vertrauter Proxy ist. Sonst könnte jeder Browser seine Adresse frei angeben."""
    netze = _netze(os.environ.get("TRUSTED_PROXY", "") if vertraut is None else vertraut)

    def vertrauter(adr):
        try:
            ip = ipaddress.ip_address(adr.strip().strip("[]"))
        except ValueError:
            return False
        if getattr(ip, "ipv4_mapped", None):
            ip = ip.ipv4_mapped
        return any(ip in n for n in netze)

    if not netze or not vertrauter(direkt):
        return direkt
    kette = [a.strip() for a in (weiter or "").split(",") if a.strip()]
    for adr in reversed(kette):
        if not vertrauter(adr):
            try:
                return str(ipaddress.ip_address(adr.strip("[]")))
            except ValueError:
                return direkt                           # Unsinn im Kopf: lieber die Proxy-Adresse sperren
    return direkt


# ------------------------------------------------------------------ Antworten ohne Handler

def stand():
    return {"version": sources.VERSION, "neuigkeiten": [list(n) for n in sources.NEUIGKEITEN], "vorhaben": vorhaben.alle(),
            "kategorien": vorhaben.kategorien(), "status": vorhaben.STATUS,
            "zustand": vorhaben.ZUSTAND, "pruef_tage": vorhaben.pruef_tage(), "tief_tage": vorhaben.TIEF_TAGE, "veraltet_tage": vorhaben.VERALTET_TAGE}


def export_csv():
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")
    w.writerow(["Titel", "Status", "Priorität", "Kategorie", "Tags", "Menge", "Restmenge", "Zielpreis", "Schätzpreis", "Bester Preis", "Shop", "Zustand", "Preis vom",
                "Preis bei Aufnahme", "Tief 90 Tage", "Kaufmonat", "Wiedervorlage", "Bezahlt", "Cashback", "Gekauft am", "Alternativen", "Links", "Herkunft", "Notiz"])
    for v in vorhaben.alle():
        b = v["bester"] or {}
        w.writerow([v["titel"], vorhaben.STATUS[v["status"]], vorhaben.PRIO[v["prio"]], v["kategorie"], ", ".join(v["tags"]), v["menge"], v["rest"],
                    geld.text(v["ziel"], ""), geld.text(v["schaetz"], ""), geld.text(b.get("gesamt"), ""), b.get("shop", ""), vorhaben.ZUSTAND.get(b.get("zustand"), ""), b.get("am", ""),
                    geld.text((v["start"] or {}).get("gesamt"), ""), geld.text((v["tief90"] or {}).get("gesamt"), ""), v["kaufmonat"] or "",
                    v["wieder"] or "", geld.text(v["bezahlt"], ""), geld.text(v["cashback"], ""), v["gekauft_am"] or "",
                    ", ".join(a["name"] for a in v["alternativen"]),
                    " ".join(l["url"] for l in v["links"]), v["herkunft"], v["notiz"]])
    return ("﻿" + out.getvalue()).encode("utf-8")      # BOM: Excel erkennt sonst die Umlaute nicht


_dateien = {}
_dateien_lock = threading.Lock()


def static_file(rel):
    """Eine Datei der Oberfläche: (roh, gepackt, Prüfsumme). Gelesen und gepackt nur einmal, solange sie sich nicht ändert."""
    path = os.path.join(STATIC, rel)
    st = os.stat(path)
    key = (st.st_mtime_ns, st.st_size)
    hit = _dateien.get(rel)
    if hit and hit[0] == key:
        return hit[1]
    with _dateien_lock:
        with open(path, "rb") as f:
            roh = f.read()
        out = roh, gzip.compress(roh, compresslevel=9), hashlib.sha256(roh).hexdigest()[:10]
        _dateien[rel] = (key, out)
        return out


def index_page():
    """index.html mit der Prüfsumme jeder Datei in der Adresse: nach einem Update nimmt der Browser nie alte Dateien."""
    page = static_file("index.html")[0].decode("utf-8")
    page = re.sub(r'(src|href)="((?:js/[a-z-]+\.js)|style\.css|icon\.svg)"', lambda m: f'{m.group(1)}="{m.group(2)}?v={static_file(m.group(2))[2]}"', page)
    return page.encode("utf-8")


def _backup_loop():
    while True:
        kennungen = [None]
        try:
            konten.aufraeumen()
            kennungen += konten.aktive()
        except Exception:                       # die eigene Sicherung kommt trotzdem dran
            traceback.print_exc()
        for kid in kennungen:
            try:
                with db.konto(kid):
                    db.daily_backup()
            except Exception:
                traceback.print_exc()
        time.sleep(3600)


PACKEN_AB = 1_400                    # Bytes: darunter passt die Antwort in ein Paket, Packen spart dann nichts
ANSICHT = "kz_ansicht"               # Cookie der Gast-Ansicht: Der Betreiber sieht die Seite wie ein Gast

# Gast-Modus: Jeder Weg unter /api/ gehört in genau eine Klasse (Test KontenTest). Was hier nicht steht, ist für Gäste gesperrt.
# KONTO: ein Gast mit eigenem Konto, immer nur in dessen Datei. BETREIBER: nur der Betreiber.
KONTO_LESEN = frozenset("/api/" + w for w in "stand sicherungen quellen export.csv export.json".split())
BETREIBER_LESEN = frozenset("/api/" + w for w in "abruf/protokoll betrieb konten melden".split())
KONTO_POST = frozenset("/api/" + w for w in (
    "vorhaben/speichern vorhaben/schnell vorhaben/loeschen vorhaben/sammel vorhaben/gesehen vorhaben/wecker link/neu link/weg link/alternative "
    "alternative/speichern alternative/weg kauf/speichern kauf/weg preis/neu preis/aendern preis/weg zurueck einstellung/pruefen "
    "sicherung/wiederherstellen sicherung/jetzt einlesen/vorschau einlesen/uebernehmen abruf/jetzt abruf/vorschlag quelle quelle/versand").split())
BETREIBER_POST = frozenset("/api/" + w for w in "abruf/test konten konten/einstellen geraeteliste melden/einstellen melden/test".split())
KONTO_MUSTER = re.compile(r"/api/(vorhaben/\d{1,9}|sicherung/[\w.-]+\.db)")
KONTO_RUMPF = 2_000_000


class Handler(BaseHTTPRequestHandler):
    server_version = "kaufzentrale"
    protocol_version = "HTTP/1.1"
    timeout = 60
    disable_nagle_algorithm = True
    _cookies = ()                    # Set-Cookie der laufenden Antwort

    GET = {
        "/api/sicherungen": lambda: {"sicherungen": db.backups(), "keep": db.behalten()},
        "/api/betrieb": betrieb.status,
        "/api/konten": konten.uebersicht,
        "/api/melden": melden.zeigen,
        "/api/quellen": abruf.quellen,
        "/api/abruf/protokoll": abruf.protokoll,
    }
    POST = {
        "/api/vorhaben/speichern": vorhaben.speichern,
        "/api/vorhaben/schnell": lambda b: vorhaben.schnell(b.get("text")),
        "/api/vorhaben/loeschen": vorhaben.loeschen,
        "/api/vorhaben/sammel": vorhaben.sammel,
        "/api/link/neu": vorhaben.link_neu,
        "/api/link/weg": vorhaben.link_weg,
        "/api/link/alternative": vorhaben.link_alternative,
        "/api/alternative/speichern": vorhaben.alternative_speichern,
        "/api/alternative/weg": vorhaben.alternative_weg,
        "/api/kauf/speichern": vorhaben.kauf_speichern,
        "/api/kauf/weg": vorhaben.kauf_weg,
        "/api/preis/neu": vorhaben.preis_neu,
        "/api/preis/aendern": vorhaben.preis_aendern,
        "/api/preis/weg": vorhaben.preis_weg,
        "/api/vorhaben/gesehen": vorhaben.gesehen,
        "/api/vorhaben/wecker": vorhaben.wecker_abhaken,
        "/api/zurueck": vorhaben.zurueck,
        "/api/einstellung/pruefen": vorhaben.pruef_tage_setzen,
        "/api/sicherung/wiederherstellen": vorhaben.wiederherstellen,
        "/api/einlesen/vorschau": importe.vorschau,
        "/api/einlesen/uebernehmen": importe.uebernehmen,
        "/api/sicherung/jetzt": lambda b: {"name": os.path.basename(db.backup("manuell"))},
        "/api/konten": konten.verwalten,
        "/api/konten/einstellen": geraeteliste.konten_einstellen,
        "/api/geraeteliste": geraeteliste.schalten,
        "/api/melden/einstellen": melden.einstellen,
        "/api/melden/test": melden.test,
        "/api/abruf/jetzt": abruf.jetzt_pruefen,
        "/api/abruf/test": abruf.test,
        "/api/abruf/vorschlag": abruf.vorschlag,
        "/api/quelle": abruf.quelle_schalten,
        "/api/quelle/versand": abruf.versandregel_setzen,
    }
    BODY_MAX = {"/api/einlesen/vorschau": 7_500_000, "/api/einlesen/uebernehmen": 6_000_000}

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None, etag=False, gz=None):
        """etag: Kennung aus dem Inhalt; wer genau diesen Stand schon hat (If-None-Match), bekommt 304 ohne Inhalt.
        gz: der Inhalt schon gepackt (Dateien der Oberfläche)."""
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        extra = dict(extra or {})
        if etag:
            extra["ETag"] = '"' + hashlib.sha256(body).hexdigest()[:20] + '"'
            if extra["ETag"] in [x.strip().removeprefix("W/") for x in (self.headers.get("If-None-Match") or "").split(",")]:
                code, body = 304, b""
        packbar = code != 304 and len(body) > PACKEN_AB and ctype.startswith(("text/", "application/json", "image/svg"))
        if packbar:
            extra["Vary"] = "Accept-Encoding"
            if "gzip" in (self.headers.get("Accept-Encoding") or ""):
                body = gz or gzip.compress(body, compresslevel=5)
                extra["Content-Encoding"] = "gzip"
        self.send_response(code)
        if code != 304:
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", extra.pop("Cache-Control", "no-store"))
        for c in self._cookies:
            self.send_header("Set-Cookie", c)
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        # connect: nur die Seite /anmelden fragt andere Tools, ob sie erreichbar sind
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                    f"script-src 'self' 'unsafe-inline'; {extra.pop('connect', '')}frame-ancestors 'none'")
        if self.close_connection:
            self.send_header("Connection", "close")
        for k, v in extra.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _foreign(self):
        if host_allowed(self.headers.get("Host")):
            return False
        self.close_connection = True
        self._send(421, {"error": "Unbekannte Adresse. Erlaubte Namen stehen in ALLOWED_HOSTS (siehe README)."})
        return True

    def _cross_site(self):
        """Schreiben nur von der eigenen Seite: Ein Origin-Kopf muss zum Host passen (Schutz gegen fremde Formulare)."""
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc.lower() != (self.headers.get("Host") or "").lower():
            return True
        return (self.headers.get("Sec-Fetch-Site") or "same-origin") not in ("same-origin", "none")

    def _body(self, limit):
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ValueError("nur application/json")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Content-Length fehlt") from None
        if n < 0 or n > limit:
            raise ValueError("Anfrage zu groß")
        body = json.loads(self.rfile.read(n) or b"{}", parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
        if not isinstance(body, dict):
            raise ValueError("JSON-Objekt erwartet")
        return body

    # ------------------------------------------------------------------ Wer fragt?

    ANMELDE_POST = ("/api/anmeldung", "/api/anmeldung/einrichten", "/api/anmeldung/aendern", "/api/anmeldung/entfernen", "/api/anmeldung/abmelden", "/api/konto", "/api/ansicht", "/api/zugang")

    def _keks(self, name):
        try:
            c = http.cookies.SimpleCookie(self.headers.get("Cookie") or "")
        except http.cookies.CookieError:
            return None
        return c[name].value if name in c else None

    def _setze(self, name, wert, tage=None):
        """Cookie mit der Antwort setzen; leerer Wert löscht ihn, ohne tage gilt er bis zum Schließen des Browsers."""
        alter = "; Max-Age=0" if not wert else f"; Max-Age={tage * 86400}" if tage else ""
        secure = "; Secure" if (self.headers.get("X-Forwarded-Proto") or "").lower() == "https" else ""
        self._cookies = [*self._cookies, f"{name}={wert or ''}; Path=/; HttpOnly; SameSite=Strict{alter}{secure}"]

    def _wer(self):
        """Bestimmt für diese Anfrage: betreiber (freigeschaltetes Gerät, mit Passwort angemeldet, oder Anmeldung abgeschaltet),
        liste (freigeschaltetes Gerät), zugang (Auskunft der Geräteliste), probe (Betreiber in der Gast-Ansicht), gast
        (Gast-Modus an und nicht angemeldet) und konto (das eigene Konto des Gasts). Die Seite „/“ und ihre Dateien brauchen es nicht."""
        self.betreiber = self.gast = self.probe = self.liste = False
        self.konto, self.zugang = None, geraeteliste.NIEMAND
        if not anmeldung.aktiv():
            self.betreiber = True
            return
        self.zugang = geraeteliste.wer(self.headers.get("Cookie"))
        self.liste = geraeteliste.gilt(self.zugang)
        if self.zugang.kopf:                                # der erste Besuch eines Tages verlängert, für alle Tools
            self._cookies = [*self._cookies, self.zugang.kopf]
        if self.liste or anmeldung.pruefen(self._keks(anmeldung.COOKIE)):
            self.probe = self._keks(ANSICHT) == "gast" and konten.an()
            self.betreiber = not self.probe
        self.gast = self.probe or (not self.betreiber and konten.an())
        if self.gast:
            self.konto, heute_neu = konten.finde(self._keks(konten.COOKIE))
            if heute_neu:                                   # der erste Besuch eines Tages verlängert
                self._setze(konten.COOKIE, self._keks(konten.COOKIE), konten.DAUER_TAGE)

    def _darf(self, path):
        """Betreiber alles, ein Gast mit Konto nur die Wege der Klasse KONTO, sonst niemand etwas. False: 401 oder 403 ist gesendet."""
        if self.betreiber:
            return True
        if self.konto and (path in (KONTO_POST if self.command == "POST" else KONTO_LESEN)
                           or self.command != "POST" and KONTO_MUSTER.fullmatch(path)):
            return True
        self.close_connection = self.command == "POST"
        if self.konto:
            self._send(403, {"error": "Das geht nur für den Betreiber"})
        else:
            self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
        return False

    def _wer_bin_ich(self):
        """Für die Oberfläche vor dem ersten Laden. Ein Gast erfährt hier nur sein eigenes Konto."""
        return {"aktiv": anmeldung.aktiv(), "eingerichtet": anmeldung.eingerichtet(), "angemeldet": self.betreiber, "gast": self.gast,
                "probe": self.probe, "konto": konten.sicht(self.konto) if self.konto else None, "frei": self.gast and konten.frei(),
                "liste": self.liste, "passwort": anmeldung.hat_passwort(), "geraete": geraeteliste.an(), "gemeinsam": geraeteliste.an() and geraeteliste.da()}

    def _passwort_sitzung(self, token):
        """Nach einem neuen Passwort. Ein freigeschaltetes Gerät braucht keine Sitzung daneben, sonst bliebe es nach dem Entfernen angemeldet."""
        if self.liste:
            anmeldung.abmelden(token)
            token = ""
        self._setze(anmeldung.COOKIE, token, anmeldung.DAUER_TAGE)

    def _anmeldung_post(self, path):
        body = self._body(10_000)
        adresse = echte_adresse(self.client_address[0], self.headers.get("X-Forwarded-For"))
        geraet = self.headers.get("User-Agent") or ""
        token = self._keks(anmeldung.COOKIE)
        antwort = {"ok": True}
        try:
            if path == "/api/zugang":
                # In der Gast-Ansicht nur der Schritt der Reihe, mit der ein anderes Tool diesen Browser hier anmeldet
                if self.probe and body.get("aktion") == "freischalten":
                    raise ValueError("Du siehst die Seite gerade wie ein Gast. Beende zuerst die Gast-Ansicht: ein Klick auf „Gast“ in der Kopfzeile.")
                w = self.zugang if not self.probe or body.get("aktion") == "anmelden" else geraeteliste.NIEMAND
                antwort, kopf = geraeteliste.anfrage(body, w, adresse, self.headers.get("Host") or "")
                if kopf:
                    self._cookies = [*self._cookies, kopf]
            elif path == "/api/konto":
                if not self.gast:
                    return self._send(403, {"error": "Du bist als Betreiber angemeldet; Konten sind für Gäste"} if self.betreiber else
                                      {"error": "Der Gast-Modus ist aus"})
                antwort, kennung = konten.anfrage(body, self.konto, adresse, geraet)
                if kennung is not None:
                    self._setze(konten.COOKIE, kennung, konten.DAUER_TAGE)
            elif path == "/api/ansicht":
                if not (self.betreiber and anmeldung.aktiv() or self.probe):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                an = body.get("an") is True
                if an and not konten.an():
                    raise ValueError("Der Gast-Modus ist aus")
                self._setze(ANSICHT, "gast" if an else "")
            elif path == "/api/anmeldung/aendern":
                if not (self.betreiber and anmeldung.aktiv()):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                self._passwort_sitzung(anmeldung.aendern(body.get("alt"), body.get("neu"), adresse, geraet))
            elif path == "/api/anmeldung/einrichten":
                # Nie der erste Besucher: Wer kein freigeschaltetes Gerät hat, kommt erst mit dem Startcode hinein
                if not (self.betreiber and anmeldung.aktiv()):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                self._passwort_sitzung(anmeldung.einrichten(body.get("passwort"), geraet))
            elif path == "/api/anmeldung/entfernen":
                if not (self.liste and self.betreiber):
                    raise PermissionError("Das geht nur an einem freigeschalteten Gerät, sonst kämst du nicht mehr hinein")
                anmeldung.entfernen()
                self._setze(anmeldung.COOKIE, "")
            elif path == "/api/anmeldung/abmelden":
                if body.get("alle") and not (self.liste or anmeldung.pruefen(token)):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                anmeldung.abmelden(token, alle=bool(body.get("alle")))
                self._setze(anmeldung.COOKIE, "")
                self._setze(ANSICHT, "")
            else:
                self._setze(anmeldung.COOKIE, anmeldung.anmelden(body.get("passwort"), adresse, geraet), anmeldung.DAUER_TAGE)
                self._setze(ANSICHT, "")
        except PermissionError as e:
            return self._send(403, {"error": str(e)})
        self._send(200, antwort)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        split = urllib.parse.urlsplit(self.path)
        path = split.path
        self._cookies = ()               # die Verbindung bleibt offen: nichts von der vorigen Anfrage
        if self._foreign():
            return
        try:
            if path == "/healthz":
                ok, grund = betrieb.gesund()
                self._send(200 if ok else 503, {"ok": ok, "why": grund, "version": sources.VERSION})
            elif path in ("/", "/index.html"):
                self._send(200, index_page(), TYPES[".html"], {"Cache-Control": "no-cache"}, etag=True)
            elif re.fullmatch(r"/(style\.css|icon\.svg|js/[a-z-]+\.js)", path) and os.path.isfile(os.path.join(STATIC, path[1:])):
                roh, gz, tag = static_file(path[1:])
                immutable = urllib.parse.parse_qs(split.query).get("v") == [tag]
                self._send(200, roh, TYPES[os.path.splitext(path)[1]],
                           {"Cache-Control": "public, max-age=31536000, immutable" if immutable else "no-cache"}, etag=not immutable, gz=gz)
            elif path == "/anmelden":
                self._send(200, zugang.SEITE, TYPES[".html"], {"connect": "connect-src 'self' http: https:; "})
            elif path.startswith("/api/"):
                self._wer()
                if path == "/api/anmeldung":
                    self._send(200, self._wer_bin_ich())
                elif path == "/api/zugang":
                    self._send(200, geraeteliste.sicht(geraeteliste.NIEMAND if self.probe else self.zugang, self.betreiber))
                elif self._darf(path):
                    with db.konto(self.konto and self.konto["id"]):
                        self._lesen(path)
            else:
                self._send(404, {"error": "nicht gefunden"})
        except LookupError as e:
            self._send(404, {"error": str(e)})
        except Exception as e:
            self._fail(path, e)

    def _lesen(self, path):
        """Lesewege; welche Datei gilt, hat do_GET schon gewählt."""
        if path == "/api/stand":
            self._send(200, {**stand(), "betreiber": self.betreiber, "gast_an": self.betreiber and konten.an(), "probe": self.probe,
                             "konto": konten.sicht(self.konto) if self.konto else None}, etag=True)
        elif m := re.fullmatch(r"/api/vorhaben/(\d{1,9})", path):
            self._send(200, vorhaben.eins(int(m.group(1))))
        elif path == "/api/export.csv":
            self._send(200, export_csv(), "text/csv; charset=utf-8",
                       {"Content-Disposition": 'attachment; filename="kaufzentrale.csv"'})
        elif path == "/api/export.json":
            data = json.dumps({"version": sources.VERSION, "vorhaben": [vorhaben.eins(v["id"]) for v in vorhaben.alle()]},
                              ensure_ascii=False, indent=1).encode("utf-8")
            self._send(200, data, "application/json; charset=utf-8",
                       {"Content-Disposition": 'attachment; filename="kaufzentrale.json"'})
        elif m := re.fullmatch(r"/api/sicherung/([\w.-]+\.db)", path):
            name = m.group(1)
            if name not in {b["name"] for b in db.backups()}:
                return self._send(404, {"error": "Sicherung nicht gefunden"})
            with open(os.path.join(db.backup_dir(), name), "rb") as f:
                self._send(200, f.read(), "application/vnd.sqlite3", {"Content-Disposition": f'attachment; filename="{name}"'})
        elif path in self.GET:
            self._send(200, self.GET[path]())
        else:
            self._send(404, {"error": "nicht gefunden"})

    def do_POST(self):
        self._cookies = ()
        path = urllib.parse.urlsplit(self.path).path
        if self._foreign():
            return
        if path in self.ANMELDE_POST:
            if self._cross_site():
                self.close_connection = True
                return self._send(403, {"error": "Anfrage von fremder Seite"})
            try:
                self._wer()
                return self._anmeldung_post(path)
            except ValueError as e:
                self.close_connection = True
                return self._send(400, {"error": str(e)})
            except Exception as e:
                return self._fail(path, e)
        fn = self.POST.get(path)
        if not fn or self._cross_site():
            self.close_connection = True          # Rumpf ungelesen: die Verbindung nicht weiter nutzen
            return self._send(404 if not fn else 403, {"error": "nicht gefunden" if not fn else "Anfrage von fremder Seite"})
        try:
            self._wer()
            if not self._darf(path):
                return
            limit = self.BODY_MAX.get(path, 200_000)
            body = self._body(limit if self.betreiber else min(limit, KONTO_RUMPF))
            with db.konto(self.konto and self.konto["id"]):
                out = fn(body)
            self._send(200, out)
        except LookupError as e:
            self._send(404, {"error": str(e)})
        except ValueError as e:
            self.close_connection = True
            self._send(400, {"error": str(e)})
        except sqlite3.OperationalError as e:
            if not (self.konto and "full" in str(e)):
                return self._fail(path, e)
            self.close_connection = True
            self._send(400, {"error": f"Dein Konto ist voll (höchstens {db.KONTO_MAX >> 20} MB)"})
        except Exception as e:
            self._fail(path, e)

    def _fail(self, path, e):
        print(f"Fehler bei {path}:", file=sys.stderr)
        traceback.print_exception(e, file=sys.stderr)
        if self.command == "POST":
            self.close_connection = True
        self._send(500, {"error": f"Interner Fehler ({type(e).__name__}), Einzelheiten im Protokoll des Containers"})


def main():
    db.migrate()
    anmeldung.zuruecksetzen_beim_start()
    konten.beim_start()
    geraeteliste.beim_start()
    melden.beim_start()
    port = int(os.environ.get("PORT", "8791"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    srv.daemon_threads = True
    halt = threading.Event()
    betrieb.dienste[:] = [threading.Thread(target=_backup_loop, daemon=True, name="Sicherung"),
                          threading.Thread(target=abruf.schleife, args=(halt,), daemon=True, name="Preisabruf"),
                          threading.Thread(target=melden.schleife, args=(halt,), daemon=True, name="Benachrichtigungen")]
    for t in betrieb.dienste:
        t.start()
    # docker stop schickt SIGTERM; als Prozess 1 im Container gäbe es sonst keine Reaktion und nach 10 s SIGKILL.
    # Laufende Anfragen sind kurze SQLite-Transaktionen; abgebrochene rollt SQLite beim nächsten Start zurück.
    stop = lambda *_: (halt.set(), threading.Thread(target=srv.shutdown, daemon=True).start())
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"Kaufzentrale {sources.VERSION} läuft auf Port {port}", flush=True)
    srv.serve_forever()
    srv.server_close()


if __name__ == "__main__":
    main()
