"""Rückgängig: merkt sich zu den letzten Änderungen, was vorher in der Datenbank stand. Nur im Speicher, denn der Knopf
steht nur ein paar Sekunden im Hinweis; nach einem Neustart ist nichts mehr zurückzunehmen.

Zurückgenommen werden nur die Spalten, die die Aktion geändert hat, und nur, wenn sie seitdem unverändert sind. Preise,
die der Abruf inzwischen eingetragen hat, bleiben."""
import collections
import secrets
import threading

from . import db

MERKEN = 30
_eintraege = collections.OrderedDict()       # (Datei, Marke) -> (Änderungen, gelöschte Zeilen, neue Zeilen); jedes Konto für sich
_lock = threading.Lock()


def merken(aendern=(), geloescht=None, neu=()):
    """aendern: [(Tabelle, id, alt, neu)], geloescht: {Tabelle: [Zeilen]}, neu: [(Tabelle, Zeile)]. Gibt die Marke für den Knopf zurück."""
    if not aendern and not neu and not any((geloescht or {}).values()):
        return None
    marke = secrets.token_urlsafe(12)
    with _lock:
        _eintraege[db.path(), marke] = (list(aendern), geloescht or {}, list(neu))
        eigene = [k for k in _eintraege if k[0] == db.path()]
        for k in eigene[:-MERKEN]:
            del _eintraege[k]
    return marke


def holen(marke):
    with _lock:
        if (db.path(), marke) not in _eintraege:
            raise LookupError("Lässt sich nicht mehr zurücknehmen")
        return _eintraege[db.path(), marke]


def vergessen(marke=None):
    with _lock:
        if marke is None:
            for k in [k for k in _eintraege if k[0] == db.path()]:
                del _eintraege[k]
        else:
            _eintraege.pop((db.path(), marke), None)


def unterschied(tabelle, vorher, nachher):
    """Zeilen vor und nach der Aktion -> [(Tabelle, id, alt, neu)] mit nur den geänderten Spalten."""
    neu = {r["id"]: r for r in nachher}
    out = []
    for a in vorher:
        n = neu.get(a["id"])
        spalten = [k for k in a if n and a[k] != n[k]]
        if any(k != "geaendert" for k in spalten):
            out.append((tabelle, a["id"], {k: a[k] for k in spalten}, {k: n[k] for k in spalten}))
    return out


def zeilen(con, tabelle, spalte, ids):
    ids = list(ids)
    return [dict(r) for r in con.execute(f"SELECT * FROM {tabelle} WHERE {spalte} IN ({', '.join('?' * len(ids))})", ids)]


def _einfuegen(con, tabelle, zeile):
    """Zeile wieder anlegen, mit ihrer alten Nummer, wenn die noch frei ist. Gibt die Nummer oder None zurück."""
    if "id" in zeile and con.execute(f"SELECT 1 FROM {tabelle} WHERE id = ?", (zeile["id"],)).fetchone():
        zeile = {k: v for k, v in zeile.items() if k != "id"}
    cur = con.execute(f"INSERT OR IGNORE INTO {tabelle} ({', '.join(zeile)}) VALUES ({', '.join('?' * len(zeile))})", tuple(zeile.values()))
    return cur.lastrowid if cur.rowcount == 1 else None


def anwenden(con, eintrag):
    """Gibt zurück, wie viele Zeilen zurückgenommen wurden."""
    aendern, geloescht, angelegt = eintrag
    n = 0
    for tabelle, zeile in angelegt:              # nur löschen, was seitdem niemand bearbeitet hat
        r = con.execute(f"SELECT * FROM {tabelle} WHERE id = ?", (zeile["id"],)).fetchone()
        if r and dict(r) == zeile:
            con.execute(f"DELETE FROM {tabelle} WHERE id = ?", (zeile["id"],))
            n += 1
    for tabelle, rid, alt, neu in aendern:
        r = con.execute(f"SELECT * FROM {tabelle} WHERE id = ?", (rid,)).fetchone()
        if not r or any(r[k] != neu[k] for k in alt if k != "geaendert"):
            continue
        setzen = {k: v for k, v in alt.items() if r[k] == neu[k]}
        con.execute(f"UPDATE {tabelle} SET {', '.join(k + ' = ?' for k in setzen)} WHERE id = ?", (*setzen.values(), rid))
        n += 1
    nummer = {"vorhaben": {}, "alternative": {}, "link": {}}
    for z in geloescht.get("vorhaben", ()):
        nummer["vorhaben"][z["id"]] = _einfuegen(con, "vorhaben", z)
        n += 1
    for tabelle, eltern in (("alternative", "vorhaben"), ("kauf", "vorhaben"), ("link", "vorhaben"), ("preis", "vorhaben"), ("pruefung", "link")):
        for z in geloescht.get(tabelle, ()):
            ziel = nummer[eltern].get(z[eltern], z[eltern])
            if ziel is None or not con.execute(f"SELECT 1 FROM {eltern} WHERE id = ?", (ziel,)).fetchone():
                continue
            z = {**z, eltern: ziel}
            if z.get("alternative") is not None:
                a = nummer["alternative"].get(z["alternative"], z["alternative"])
                z["alternative"] = a if con.execute("SELECT 1 FROM alternative WHERE id = ? AND vorhaben = ?", (a, ziel)).fetchone() else None
            neu = _einfuegen(con, tabelle, z)
            if tabelle in nummer:
                nummer[tabelle][z["id"]] = neu
            n += tabelle != "pruefung" and neu is not None
    return n
