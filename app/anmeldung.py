"""Passwort des Betreibers, freiwillig. Der übliche Weg sind freigeschaltete Geräte (app/geraeteliste.py); ein Passwort hilft daneben an
fremden Geräten. Festlegen kann es nur, wer schon als Betreiber angemeldet ist, nie der erste Besucher.

- Passwort nur als scrypt-Hash in der Tabelle einstellung; Sitzungen nur als SHA-256 des Tokens in der Tabelle sitzung.
- Cookie HttpOnly, SameSite=Strict, Secure hinter HTTPS (X-Forwarded-Proto vom Reverse-Proxy); 30 Tage ohne Nutzung
  laufen ab.
- Nach 5 Fehlversuchen von einer Adresse wartet sie (1 Minute, dann doppelt so lang, höchstens 1 Stunde).
- Passwort vergessen: an einem freigeschalteten Gerät entfernen. Gibt es keines: mit dem Startcode aus dem Protokoll des Containers
  eines freischalten. ANMELDUNG_ZURUECKSETZEN=1 löscht es beim Start. Wer Anmeldung über einen Reverse-Proxy regelt, kann sie mit ANMELDUNG=aus abschalten.
"""
import datetime
import hashlib
import hmac
import os
import secrets
import threading
import time

from . import db, zugang

COOKIE = "kz_sitzung"
DAUER_TAGE = 30
MIN_LAENGE = 8
MAX_LAENGE = 1024
_N, _R, _P = 2 ** 14, 8, 1          # scrypt: etwa 16 MB und 50 ms je Prüfung

_fehl = {}                           # Adresse -> (Fehlversuche, gesperrt bis)
_fehl_lock = threading.Lock()


def aktiv():
    return os.environ.get("ANMELDUNG", "an").strip().lower() not in ("aus", "off", "0", "nein")


def _hash(passwort, salt):
    return hashlib.scrypt(passwort.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P, dklen=32)


def _get(con, key):
    r = con.execute("SELECT wert FROM einstellung WHERE schluessel = ?", (key,)).fetchone()
    return r[0] if r else None


def hat_passwort():
    con = db.connect()
    try:
        return _get(con, "passwort") is not None
    finally:
        con.close()


def eingerichtet():
    """Gibt es einen Betreiber, also ein Passwort oder ein freigeschaltetes Gerät? Vorher kommt niemand hinein, auch kein Gast."""
    try:
        return hat_passwort() or bool(zugang._lesen()["geraete"])
    except OSError:                                  # Ordner der Geräteliste im Betrieb verschwunden
        return False


def zuruecksetzen_beim_start():
    """ANMELDUNG_ZURUECKSETZEN=1: Passwort und alle Sitzungen löschen (einmal beim Start)."""
    if os.environ.get("ANMELDUNG_ZURUECKSETZEN", "").strip() not in ("1", "ja", "true"):
        return False
    with db.lock:
        con = db.connect()
        try:
            con.execute("DELETE FROM einstellung WHERE schluessel = 'passwort'")
            con.execute("DELETE FROM sitzung")
        finally:
            con.close()
    print("Passwort gelöscht. Hinein geht es mit einem freigeschalteten Gerät oder dem Startcode; ANMELDUNG_ZURUECKSETZEN wieder entfernen", flush=True)
    return True


def _pruefe_neues(passwort):
    if not isinstance(passwort, str) or len(passwort) < MIN_LAENGE:
        raise ValueError(f"Das Passwort braucht mindestens {MIN_LAENGE} Zeichen")
    if len(passwort) > MAX_LAENGE:
        raise ValueError("Das Passwort ist zu lang")


def _speichern(con, passwort):
    salt = secrets.token_bytes(16)
    con.execute("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES ('passwort', ?)",
                (f"scrypt${_N}${_R}${_P}${salt.hex()}${_hash(passwort, salt).hex()}",))


def _stimmt(con, passwort):
    gespeichert = _get(con, "passwort")
    if not gespeichert or not isinstance(passwort, str) or len(passwort) > MAX_LAENGE:
        return False
    _, n, r, p, salt, h = gespeichert.split("$")
    probe = hashlib.scrypt(passwort.encode("utf-8"), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
    return hmac.compare_digest(probe.hex(), h)


def _neue_sitzung(con, geraet):
    token = secrets.token_urlsafe(32)
    t = db.now()
    con.execute("INSERT INTO sitzung (hash, angelegt, zuletzt, geraet) VALUES (?, ?, ?, ?)",
                (hashlib.sha256(token.encode()).hexdigest(), t, t, (geraet or "")[:120]))
    return token


# ------------------------------------------------------------------ Fehlversuche

def _wartezeit(adresse):
    with _fehl_lock:
        n, bis = _fehl.get(adresse, (0, 0))
        return max(0, int(bis - time.monotonic() + 0.999))


def _fehlversuch(adresse):
    with _fehl_lock:
        n, _ = _fehl.get(adresse, (0, 0))
        n += 1
        bis = time.monotonic() + min(3600, 60 * 2 ** (n - 5)) if n >= 5 else 0
        _fehl[adresse] = (n, bis)
        if len(_fehl) > 10000:                       # Speicher begrenzen
            _fehl.clear()


def _erfolg(adresse):
    with _fehl_lock:
        _fehl.pop(adresse, None)


# ------------------------------------------------------------------ Aktionen (geben das neue Token oder None zurück)

def einrichten(passwort, geraet=""):
    """Ein Passwort festlegen, solange keines gesetzt ist. Dass nur der Betreiber das darf, prüft der Server."""
    _pruefe_neues(passwort)
    with db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            if _get(con, "passwort") is not None:
                con.execute("ROLLBACK")
                raise PermissionError("Es gibt schon ein Passwort")
            _speichern(con, passwort)
            token = _neue_sitzung(con, geraet)
            con.execute("COMMIT")
            return token
        finally:
            con.close()


def anmelden(passwort, adresse, geraet=""):
    warte = _wartezeit(adresse)
    if warte:
        raise PermissionError(f"Zu viele Fehlversuche, bitte {warte} s warten")
    with db.lock:
        con = db.connect()
        try:
            if not _stimmt(con, passwort):
                _fehlversuch(adresse)
                raise PermissionError("Passwort falsch")
            _erfolg(adresse)
            return _neue_sitzung(con, geraet)
        finally:
            con.close()


def pruefen(token):
    """Gültige Sitzung? Verlängert sie höchstens einmal je Stunde (weniger Schreibzugriffe)."""
    if not token or len(token) > 200:
        return False
    h = hashlib.sha256(token.encode()).hexdigest()
    con = db.connect()
    try:
        r = con.execute("SELECT zuletzt FROM sitzung WHERE hash = ?", (h,)).fetchone()
        if not r:
            return False
        zuletzt = datetime.datetime.fromisoformat(r[0])
        jetzt = datetime.datetime.now(datetime.timezone.utc)
        if jetzt - zuletzt > datetime.timedelta(days=DAUER_TAGE):
            with db.lock:
                con.execute("DELETE FROM sitzung WHERE hash = ?", (h,))
            return False
        if jetzt - zuletzt > datetime.timedelta(hours=1):
            with db.lock:
                con.execute("UPDATE sitzung SET zuletzt = ? WHERE hash = ?", (db.now(), h))
        return True
    finally:
        con.close()


def abmelden(token, alle=False):
    with db.lock:
        con = db.connect()
        try:
            if alle:
                con.execute("DELETE FROM sitzung")
            elif token:
                con.execute("DELETE FROM sitzung WHERE hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
        finally:
            con.close()


def aendern(alt, neu, adresse, geraet=""):
    """Neues Passwort; alle anderen Geräte werden abgemeldet."""
    _pruefe_neues(neu)
    warte = _wartezeit(adresse)
    if warte:
        raise PermissionError(f"Zu viele Fehlversuche, bitte {warte} s warten")
    with db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            if not _stimmt(con, alt):
                con.execute("ROLLBACK")
                _fehlversuch(adresse)
                raise PermissionError("Bisheriges Passwort falsch")
            _erfolg(adresse)
            _speichern(con, neu)
            con.execute("DELETE FROM sitzung")
            token = _neue_sitzung(con, geraet)
            con.execute("COMMIT")
            return token
        finally:
            con.close()


def entfernen():
    """Ohne Passwort gelten nur noch freigeschaltete Geräte; alle Anmeldungen mit Passwort enden."""
    with db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM einstellung WHERE schluessel = 'passwort'")
            con.execute("DELETE FROM sitzung")
            con.execute("COMMIT")
        finally:
            con.close()


def sitzungen():
    con = db.connect()
    try:
        return con.execute("SELECT count(*) FROM sitzung").fetchone()[0]
    finally:
        con.close()
