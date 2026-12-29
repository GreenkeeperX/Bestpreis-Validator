"""Konten der Gäste (Gast-Modus). Vorbild ist der Pokédex, hier strenger: Ein Gast sieht nichts vom Bestand des Betreibers.

- Wer ein freigeschaltetes Gerät benutzt oder sich mit dem Passwort anmeldet, ist der Betreiber. Alle anderen sind Gäste, solange der Gast-Modus an ist (Vorgabe: an, Entscheidung
  28.12.2026). Ein Gast fängt ein eigenes, leeres Konto an und führt darin seine eigene Kaufzentrale.
- Jedes Konto hat einen eigenen Ordner konten/<id>/ mit eigener Datenbank und eigenen Sicherungen. Der Server wählt ihn je Anfrage
  (db.konto). Vorhaben, Export, Sicherung und Versandregeln sind damit getrennt, ohne dass eine Abfrage daran denken muss.
- Der Browser bekommt eine zufällige Kennung als Cookie; in der Tabelle konto_geraet steht nur ihre Prüfsumme. Ein weiteres Gerät kommt
  mit einem Code dazu (CODE_S lang gültig, einmal; als Link oder QR-Code). Codes stehen nur im Speicher.
- Es gibt höchstens „gast_plaetze“ Konten. Ein neues verdrängt nie ein vorhandenes. Von selbst verfällt nur ein von einem Gast angefangenes
  Konto ganz ohne Vorhaben, einen Tag nach dem letzten Besuch.
- Löschen heißt erst nur gesperrt: PAPIERKORB_TAGE lang kann der Betreiber das Konto zurückholen, dann verschwinden die Dateien.
"""
import datetime
import hashlib
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time

from . import anmeldung, db

COOKIE = "kz_konto"
DAUER_TAGE = 365
PLAETZE, PLAETZE_MAX = 10, 100
GERAETE_MAX = 10                      # Browser je Konto; ein weiterer verdrängt den am längsten unbenutzten
CODE_S, CODES_MAX = 86400, 50
PAPIERKORB_TAGE = 14
ZEICHEN = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # ohne I, O, 0 und 1: am anderen Gerät abzutippen

_codes = {}                           # {Code: (Konto, gültig bis)}
_lock = threading.RLock()


def _heute():
    return datetime.date.today().isoformat()


def _summe(kennung):
    return hashlib.sha256(kennung.encode("utf-8")).hexdigest()


def _lesen(fn):
    with db.haupt():
        con = db.connect()
        try:
            return fn(con)
        finally:
            con.close()


def _schreiben(fn):
    with _lock, db.haupt(), db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                out = fn(con)
            except BaseException:
                if con.in_transaction:          # bei voller Platte hat SQLite schon selbst zurückgerollt
                    con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")
            return out
        finally:
            con.close()


# ------------------------------------------------------------------ Einstellungen des Betreibers

def _wert(con, key, sonst):
    r = con.execute("SELECT wert FROM einstellung WHERE schluessel = ?", (key,)).fetchone()
    return r[0] if r else sonst


def an():
    """Gast-Modus an? Erst, wenn es einen Betreiber gibt: Sonst hielte sich der bei der Einrichtung selbst für einen Gast."""
    if not anmeldung.aktiv() or _lesen(lambda con: _wert(con, "gast_modus", "1")) != "1":
        return False
    with db.haupt():
        return anmeldung.eingerichtet()


def _plaetze(con):
    return int(_wert(con, "gast_plaetze", PLAETZE))


def einstellen(body):
    """Betreiber: Gast-Modus an oder aus, Zahl der Plätze."""
    werte = {}
    if "an" in body:
        if not isinstance(body["an"], bool):
            raise ValueError("an: ja oder nein")
        werte["gast_modus"] = "1" if body["an"] else "0"
    if "plaetze" in body:
        n = body["plaetze"]
        if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= PLAETZE_MAX:
            raise ValueError(f"Plätze: 0 bis {PLAETZE_MAX}")
        werte["gast_plaetze"] = str(n)
    _schreiben(lambda con: con.executemany("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)", list(werte.items())))
    return uebersicht()


# ------------------------------------------------------------------ Konto eines Browsers

def finde(kennung):
    """Das Konto zu dieser Kennung: (Konto oder None, erster Besuch heute?)."""
    if not kennung or len(kennung) > 200:
        return None, False
    r = _lesen(lambda con: con.execute("SELECT k.id, k.name, g.hash, g.zuletzt FROM konto_geraet g JOIN konto k ON k.id = g.konto "
                                       "WHERE g.hash = ? AND k.geloescht IS NULL", (_summe(kennung),)).fetchone())
    if not r or not os.path.isfile(db.konto_datei(r["id"])):
        return None, False
    neu = r["zuletzt"] != _heute()
    if neu:
        def merken(con):
            con.execute("UPDATE konto_geraet SET zuletzt = ? WHERE hash = ?", (_heute(), r["hash"]))
            con.execute("UPDATE konto SET zuletzt = ? WHERE id = ?", (_heute(), r["id"]))
        _schreiben(merken)
    return {"id": r["id"], "name": r["name"], "hash": r["hash"]}, neu


def sicht(k):
    """Das eigene Konto für die Oberfläche des Gasts."""
    return {"name": k["name"], "geraete": _lesen(lambda con: con.execute("SELECT count(*) FROM konto_geraet WHERE konto = ?", (k["id"],)).fetchone()[0])}


def frei():
    """Kann ein Gast gerade ein Konto anfangen?"""
    return _lesen(lambda con: con.execute("SELECT count(*) FROM konto WHERE geloescht IS NULL").fetchone()[0] < _plaetze(con))


def _name(con, name, ausser=""):
    name = " ".join(str(name or "").split())[:40]
    if not name:
        raise ValueError("Ein Konto braucht einen Namen")
    if any(r["name"].casefold() == name.casefold() for r in con.execute("SELECT name FROM konto WHERE geloescht IS NULL AND id != ?", (ausser,))):
        raise ValueError(f"Ein Konto „{name}“ gibt es schon")
    return name


def _anlegen(con, name, gast):
    name = _name(con, name)
    if con.execute("SELECT count(*) FROM konto WHERE geloescht IS NULL").fetchone()[0] >= _plaetze(con):
        raise ValueError("Alle Plätze für Konten sind belegt" + (". Wer diese Kaufzentrale betreibt, kann Platz schaffen" if gast else ""))
    if gast and con.execute("SELECT count(*) FROM konto WHERE geloescht IS NOT NULL").fetchone()[0] >= PLAETZE_MAX:
        raise ValueError("Gerade lässt sich kein Konto anfangen, der Papierkorb ist voll")      # anfangen, löschen, anfangen … füllt sonst die Platte
    kid = secrets.token_hex(4)
    with db.konto(kid):
        db.migrate()
    con.execute("INSERT INTO konto (id, name, gast, angelegt, zuletzt) VALUES (?, ?, ?, ?, ?)", (kid, name, int(gast), _heute(), _heute()))
    return kid


def _koppeln(con, kid, geraet):
    """Diesen Browser an das Konto hängen. Die Kennung geht nur als Cookie hinaus."""
    kennung = secrets.token_urlsafe(32)
    con.execute("DELETE FROM konto_geraet WHERE konto = ? AND hash NOT IN (SELECT hash FROM konto_geraet WHERE konto = ? "
                "ORDER BY zuletzt DESC, rowid DESC LIMIT ?)", (kid, kid, GERAETE_MAX - 1))
    con.execute("INSERT INTO konto_geraet (hash, konto, zuletzt, geraet) VALUES (?, ?, ?, ?)", (_summe(kennung), kid, _heute(), (geraet or "")[:120]))
    return kennung


def _code_neu(kid):
    with _lock:
        t = time.time()
        for c in [c for c, (_, bis) in _codes.items() if bis < t] + list(_codes)[:max(0, len(_codes) - CODES_MAX + 1)]:
            _codes.pop(c, None)
        code = "".join(secrets.choice(ZEICHEN) for _ in range(8))
        _codes[code] = (kid, t + CODE_S)
    return {"code": f"{code[:4]}-{code[4:]}", "stunden": CODE_S // 3600}


def _einloesen(eingabe, k, adresse, geraet):
    warte = anmeldung._wartezeit(adresse)
    if warte:
        raise PermissionError(f"Zu viele Fehlversuche, bitte {warte} s warten")
    code = re.sub(r"[^A-Z0-9]", "", str(eingabe or "").upper())
    with _lock:
        kid, bis = _codes.get(code, ("", 0))

        def run(con):
            if bis < time.time() or not con.execute("SELECT 1 FROM konto WHERE id = ? AND geloescht IS NULL", (kid,)).fetchone():
                return None
            if k:                                       # ein Browser führt ein Konto; das bisherige bleibt auf seinen anderen Geräten
                con.execute("DELETE FROM konto_geraet WHERE hash = ?", (k["hash"],))
            return _koppeln(con, kid, geraet)
        kennung = _schreiben(run)
        if not kennung:
            anmeldung._fehlversuch(adresse)
            raise PermissionError("Der Code stimmt nicht oder ist abgelaufen")
        _codes.pop(code, None)
    anmeldung._erfolg(adresse)
    return kennung


def _loeschen(con, kid):
    con.execute("UPDATE konto SET geloescht = ? WHERE id = ?", (_heute(), kid))
    con.execute("DELETE FROM konto_geraet WHERE konto = ?", (kid,))


def anfrage(body, k, adresse, geraet=""):
    """POST /api/konto eines Gasts; k: sein Konto oder None. Gibt (Antwort, neue Kennung) zurück; Kennung "" heißt Cookie löschen,
    None lässt ihn, wie er ist. aktion: anfangen (name), einloesen (code), code, umbenennen (name), abmelden, loeschen."""
    was = body.get("aktion")
    if was == "anfangen":
        if k:
            raise ValueError("Dieser Browser hat schon ein Konto")
        aufraeumen()
        return {"ok": True}, _schreiben(lambda con: _koppeln(con, _anlegen(con, body.get("name"), True), geraet))
    if was == "einloesen":
        return {"ok": True}, _einloesen(body.get("code"), k, adresse, geraet)
    if was not in ("code", "umbenennen", "abmelden", "loeschen"):
        raise ValueError("Unbekannte Aktion")
    if not k:
        raise ValueError("Du hast hier noch kein Konto")
    if was == "code":
        return _code_neu(k["id"]), None
    if was == "umbenennen":
        _schreiben(lambda con: con.execute("UPDATE konto SET name = ? WHERE id = ?", (_name(con, body.get("name"), k["id"]), k["id"])))
        return {"ok": True}, None
    if was == "abmelden":
        _schreiben(lambda con: con.execute("DELETE FROM konto_geraet WHERE hash = ?", (k["hash"],)))
    else:
        _schreiben(lambda con: _loeschen(con, k["id"]))
    return {"ok": True}, ""


# ------------------------------------------------------------------ Verwaltung durch den Betreiber

def _zahl(kid):
    """Zahl der Vorhaben im Konto; None, wenn es sich nicht lesen lässt."""
    if not os.path.isfile(db.konto_datei(kid)):
        return None
    with db.konto(kid):
        try:
            con = db.connect()
            try:
                return con.execute("SELECT count(*) FROM vorhaben").fetchone()[0]
            finally:
                con.close()
        except sqlite3.Error:
            return None


def uebersicht():
    """Alle Konten für die Einstellungen des Betreibers: Name, Besuche und Größe, nichts vom Inhalt."""
    zeilen = _lesen(lambda con: [dict(r) for r in con.execute(
        "SELECT k.*, (SELECT count(*) FROM konto_geraet g WHERE g.konto = k.id) AS geraete FROM konto k ORDER BY k.name COLLATE NOCASE")])
    for z in zeilen:
        z["vorhaben"] = _zahl(z["id"])
        z["bytes"] = db.groesse(db.konto_ordner(z["id"]))
    return {"moeglich": anmeldung.aktiv(), "an": an(), "plaetze": _lesen(_plaetze), "papierkorb_tage": PAPIERKORB_TAGE,
            "konten": [z for z in zeilen if not z["geloescht"]], "geloescht": [z for z in zeilen if z["geloescht"]]}


def verwalten(body):
    """aktion: anlegen (name), umbenennen (id, name), code (id), loeschen (id), zurueckholen (id). Antwort wie uebersicht, dazu
    bei anlegen, code und zurueckholen der Code für ein Gerät."""
    was, kid = body.get("aktion"), str(body.get("id") or "")

    def run(con):
        nonlocal kid
        if was == "anlegen":
            kid = _anlegen(con, body.get("name"), False)
            return
        r = con.execute("SELECT * FROM konto WHERE id = ?", (kid,)).fetchone()
        if not r or bool(r["geloescht"]) != (was == "zurueckholen"):
            raise LookupError("Dieses Konto gibt es nicht mehr")
        if was == "umbenennen":
            con.execute("UPDATE konto SET name = ? WHERE id = ?", (_name(con, body.get("name"), kid), kid))
        elif was == "loeschen":
            _loeschen(con, kid)
        elif was == "zurueckholen":
            _name(con, r["name"], kid)
            con.execute("UPDATE konto SET geloescht = NULL, zuletzt = ? WHERE id = ?", (_heute(), kid))
    if was not in ("anlegen", "umbenennen", "code", "loeschen", "zurueckholen"):
        raise ValueError("Unbekannte Aktion")
    _schreiben(run)
    return {**uebersicht(), **(_code_neu(kid) if was in ("anlegen", "code", "zurueckholen") else {})}


# ------------------------------------------------------------------ Betrieb

def aktive():
    """Kennungen aller Konten, die gerade gelten: für Abruf und Sicherung. Bei ausgeschaltetem Gast-Modus ruhen sie."""
    return _lesen(lambda con: [r[0] for r in con.execute("SELECT id FROM konto WHERE geloescht IS NULL ORDER BY id")]) if an() else []


def aufraeumen():
    """Leere, verlassene Konten und abgelaufene aus dem Papierkorb samt Dateien löschen."""
    gestern = (datetime.date.today() - datetime.timedelta(days=1)).isoformat()
    alt = (datetime.date.today() - datetime.timedelta(days=PAPIERKORB_TAGE)).isoformat()
    with _lock:
        weg = [r["id"] for r in _lesen(lambda con: con.execute("SELECT * FROM konto").fetchall())
               if (r["geloescht"] and r["geloescht"] < alt) or (r["gast"] and not r["geloescht"] and r["zuletzt"] < gestern and _zahl(r["id"]) == 0)]
        for kid in weg:
            _schreiben(lambda con: con.execute("DELETE FROM konto WHERE id = ?", (kid,)))
            shutil.rmtree(db.konto_ordner(kid), ignore_errors=True)
    return len(weg)


def beim_start():
    """Neue Tabellen und Spalten auch in den Konten anlegen. Ein kaputtes Konto hält den Dienst nicht auf."""
    aufraeumen()
    for kid in _lesen(lambda con: [r[0] for r in con.execute("SELECT id FROM konto")]):
        try:
            with db.konto(kid):
                db.migrate()
        except (sqlite3.Error, OSError) as e:
            print(f"Konto {kid} lässt sich nicht öffnen: {e}", file=sys.stderr, flush=True)
