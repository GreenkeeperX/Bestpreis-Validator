"""Kleiner Webserver: liefert die Oberfläche und eine JSON-Schnittstelle. Aufbau wie im Pokédex und VR-Navigator."""
import csv
import hashlib
import http.cookies
import io
import ipaddress
import json
import os
import re
import signal
import sys
import threading
import time
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import abruf, anmeldung, db, geld, importe, sources, vorhaben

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


def _tag(rel):
    with open(os.path.join(STATIC, rel), "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:10]


def index_page():
    """index.html mit der Prüfsumme jeder Datei in der Adresse: nach einem Update nimmt der Browser nie alte Dateien."""
    with open(os.path.join(STATIC, "index.html"), encoding="utf-8") as f:
        page = f.read()
    page = re.sub(r'(src|href)="((?:js/[a-z-]+\.js)|style\.css|icon\.svg)"', lambda m: f'{m.group(1)}="{m.group(2)}?v={_tag(m.group(2))}"', page)
    return page.encode("utf-8")


def _backup_loop():
    while True:
        try:
            db.daily_backup()
        except Exception:
            traceback.print_exc()
        time.sleep(3600)


class Handler(BaseHTTPRequestHandler):
    server_version = "kaufzentrale"
    protocol_version = "HTTP/1.1"
    timeout = 60
    disable_nagle_algorithm = True

    GET = {
        "/api/stand": stand,
        "/api/sicherungen": lambda: {"sicherungen": db.backups(), "keep": db.BACKUP_KEEP},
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
        "/api/abruf/jetzt": abruf.jetzt_pruefen,
        "/api/abruf/test": abruf.test,
        "/api/abruf/vorschlag": abruf.vorschlag,
        "/api/quelle": abruf.quelle_schalten,
        "/api/quelle/versand": abruf.versandregel_setzen,
    }
    BODY_MAX = {"/api/einlesen/vorschau": 7_500_000, "/api/einlesen/uebernehmen": 6_000_000}

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", (extra or {}).pop("Cache-Control", "no-store"))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                    "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        if self.close_connection:
            self.send_header("Connection", "close")
        for k, v in (extra or {}).items():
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

    # ------------------------------------------------------------------ Anmeldung

    OFFEN = ("/healthz", "/api/anmeldung")     # ohne Sitzung erreichbar; Oberfläche und Dateien enthalten keine Daten

    def _token(self):
        try:
            c = http.cookies.SimpleCookie(self.headers.get("Cookie") or "")
        except http.cookies.CookieError:
            return None
        return c[anmeldung.COOKIE].value if anmeldung.COOKIE in c else None

    def _gesperrt(self, path):
        """True und 401 gesendet, wenn eine Schnittstelle ohne gültige Sitzung aufgerufen wird."""
        if not anmeldung.aktiv() or not path.startswith("/api/") or path in self.OFFEN:
            return False
        if anmeldung.pruefen(self._token()):
            return False
        self.close_connection = self.command == "POST"
        self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
        return True

    def _cookie(self, token):
        secure = "; Secure" if (self.headers.get("X-Forwarded-Proto") or "").lower() == "https" else ""
        if token:
            return f"{anmeldung.COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={anmeldung.DAUER_TAGE * 86400}{secure}"
        return f"{anmeldung.COOKIE}=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0{secure}"

    def _anmeldung_post(self, path):
        body = self._body(10_000)
        adresse = echte_adresse(self.client_address[0], self.headers.get("X-Forwarded-For"))
        geraet = self.headers.get("User-Agent") or ""
        try:
            if path == "/api/anmeldung/einrichten":
                token = anmeldung.einrichten(body.get("passwort"), geraet)
            elif path == "/api/anmeldung":
                token = anmeldung.anmelden(body.get("passwort"), adresse, geraet)
            elif path == "/api/anmeldung/aendern":
                if not anmeldung.pruefen(self._token()):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                token = anmeldung.aendern(body.get("alt"), body.get("neu"), adresse, geraet)
            else:                                          # /api/anmeldung/abmelden
                if body.get("alle") and not anmeldung.pruefen(self._token()):
                    return self._send(401, {"error": "Bitte anmelden", "anmeldung": True})
                anmeldung.abmelden(self._token(), alle=bool(body.get("alle")))
                token = None
        except PermissionError as e:
            return self._send(403, {"error": str(e)})
        self._send(200, {"ok": True}, extra={"Set-Cookie": self._cookie(token)})

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        split = urllib.parse.urlsplit(self.path)
        path = split.path
        if self._foreign():
            return
        try:
            if path == "/healthz":
                ok = os.access(db.DATA_DIR, os.W_OK)
                self._send(200 if ok else 503, {"ok": ok, "version": sources.VERSION})
            elif path in ("/", "/index.html"):
                self._send(200, index_page(), TYPES[".html"], {"Cache-Control": "no-cache"})
            elif re.fullmatch(r"/(style\.css|icon\.svg|js/[a-z-]+\.js)", path) and os.path.isfile(os.path.join(STATIC, path[1:])):
                with open(os.path.join(STATIC, path[1:]), "rb") as f:
                    immutable = "v=" in split.query
                    self._send(200, f.read(), TYPES[os.path.splitext(path)[1]],
                               {"Cache-Control": "public, max-age=31536000, immutable" if immutable else "no-cache"})
            elif self._gesperrt(path):
                return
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
            elif path == "/api/anmeldung":
                self._send(200, {"aktiv": anmeldung.aktiv(), "eingerichtet": anmeldung.eingerichtet(),
                                 "angemeldet": not anmeldung.aktiv() or anmeldung.pruefen(self._token())})
            elif path in self.GET:
                self._send(200, self.GET[path]())
            else:
                self._send(404, {"error": "nicht gefunden"})
        except LookupError as e:
            self._send(404, {"error": str(e)})
        except Exception as e:
            self._fail(path, e)

    def do_POST(self):
        path = urllib.parse.urlsplit(self.path).path
        if self._foreign():
            return
        if path in ("/api/anmeldung", "/api/anmeldung/einrichten", "/api/anmeldung/aendern", "/api/anmeldung/abmelden"):
            if self._cross_site():
                self.close_connection = True
                return self._send(403, {"error": "Anfrage von fremder Seite"})
            try:
                return self._anmeldung_post(path)
            except ValueError as e:
                self.close_connection = True
                return self._send(400, {"error": str(e)})
            except Exception as e:
                return self._fail(path, e)
        fn = self.POST.get(path)
        if fn and not self._cross_site() and self._gesperrt(path):
            return
        if not fn or self._cross_site():
            self.close_connection = True          # Rumpf ungelesen: die Verbindung nicht weiter nutzen
            return self._send(404 if not fn else 403, {"error": "nicht gefunden" if not fn else "Anfrage von fremder Seite"})
        try:
            self._send(200, fn(self._body(self.BODY_MAX.get(path, 200_000))))
        except LookupError as e:
            self._send(404, {"error": str(e)})
        except ValueError as e:
            self.close_connection = True
            self._send(400, {"error": str(e)})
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
    port = int(os.environ.get("PORT", "8790"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    srv.daemon_threads = True
    threading.Thread(target=_backup_loop, daemon=True, name="sicherung").start()
    halt = threading.Event()
    threading.Thread(target=abruf.schleife, args=(halt,), daemon=True, name="abruf").start()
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
