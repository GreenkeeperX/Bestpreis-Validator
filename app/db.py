"""Eine SQLite-Datei im Datenordner: deine Vorhaben, Links und Preise.

Nach einem Update lädt die Datei weiter: migrate() legt nur fehlende Tabellen und Spalten an, löscht nie.
Vor jeder Änderung des Schemas und einmal am Tag entsteht eine Sicherung in backups/ (die letzten BACKUP_KEEP).
"""
import datetime
import os
import sqlite3
import threading

from . import links

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
BACKUP_KEEP = 14
lock = threading.RLock()       # Schreibzugriffe nacheinander; SQLite selbst schützt die Datei

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS vorhaben (
        id INTEGER PRIMARY KEY,
        titel TEXT NOT NULL CHECK (length(trim(titel)) > 0),
        status TEXT NOT NULL DEFAULT 'eingang',
        prio INTEGER NOT NULL DEFAULT 2 CHECK (prio IN (1, 2, 3)),
        kategorie TEXT NOT NULL DEFAULT '',
        notiz TEXT NOT NULL DEFAULT '',
        ziel INTEGER CHECK (ziel IS NULL OR ziel >= 0),
        menge INTEGER NOT NULL DEFAULT 1 CHECK (menge >= 1),
        wieder TEXT,
        bezahlt INTEGER CHECK (bezahlt IS NULL OR bezahlt >= 0),
        gekauft_am TEXT,
        angelegt TEXT NOT NULL,
        geaendert TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS link (
        id INTEGER PRIMARY KEY,
        vorhaben INTEGER NOT NULL REFERENCES vorhaben(id) ON DELETE CASCADE,
        url TEXT NOT NULL,
        schluessel TEXT NOT NULL,
        shop TEXT NOT NULL DEFAULT '',
        titel TEXT NOT NULL DEFAULT '',
        angelegt TEXT NOT NULL,
        UNIQUE (vorhaben, schluessel))""",
    "CREATE INDEX IF NOT EXISTS link_schluessel ON link(schluessel)",
    """CREATE TABLE IF NOT EXISTS preis (
        id INTEGER PRIMARY KEY,
        vorhaben INTEGER NOT NULL REFERENCES vorhaben(id) ON DELETE CASCADE,
        shop TEXT NOT NULL CHECK (length(trim(shop)) > 0),
        betrag INTEGER NOT NULL CHECK (betrag >= 0),
        versand INTEGER CHECK (versand IS NULL OR versand >= 0),
        url TEXT NOT NULL DEFAULT '',
        notiz TEXT NOT NULL DEFAULT '',
        am TEXT NOT NULL,
        angelegt TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS preis_vorhaben ON preis(vorhaben, shop, am)",
    # Anmeldung (0.2): Einstellungen als Schlüssel/Wert (Passwort nur als scrypt-Hash), Sitzungen nur als SHA-256 des Tokens
    "CREATE TABLE IF NOT EXISTS einstellung (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS sitzung (
        hash TEXT PRIMARY KEY,
        angelegt TEXT NOT NULL,
        zuletzt TEXT NOT NULL,
        geraet TEXT NOT NULL DEFAULT '')""",
    # Automatischer Abruf (0.3): Zustand je Shop (Hauptdomain) und je Link
    """CREATE TABLE IF NOT EXISTS quelle (
        host TEXT PRIMARY KEY,
        aus INTEGER NOT NULL DEFAULT 0,
        ruhe_bis TEXT,
        fehler_folge INTEGER NOT NULL DEFAULT 0,
        versuch TEXT,
        erfolg TEXT,
        status TEXT NOT NULL DEFAULT '',
        grund TEXT NOT NULL DEFAULT '',
        abrufe INTEGER NOT NULL DEFAULT 0)""",
    """CREATE TABLE IF NOT EXISTS pruefung (
        link INTEGER PRIMARY KEY REFERENCES link(id) ON DELETE CASCADE,
        versuch TEXT,
        erfolg TEXT,
        faellig TEXT,
        zustand TEXT NOT NULL DEFAULT '',
        grund TEXT NOT NULL DEFAULT '',
        betrag INTEGER,
        versand INTEGER,
        methode TEXT NOT NULL DEFAULT '',
        art TEXT NOT NULL DEFAULT '',
        verfuegbar INTEGER,
        titel TEXT NOT NULL DEFAULT '',
        ean TEXT NOT NULL DEFAULT '')""",
)
# Spalten, die später dazukommen: (Tabelle, Spalte, Typ). Alte Dateien bekommen sie beim Start
COLUMNS = (
    ("link", "host", "TEXT NOT NULL DEFAULT ''"),          # Hauptdomain, für Abstand und Ruhezeit (0.3)
    ("link", "methode", "TEXT NOT NULL DEFAULT ''"),       # Leser eines von Hand übernommenen Vorschlags (0.3)
    ("preis", "quelle", "TEXT NOT NULL DEFAULT ''"),       # '' von Hand, 'abruf' automatisch (0.3)
    ("preis", "lieferbar", "INTEGER"),                     # 1, 0 oder unbekannt (0.3)
    ("preis", "methode", "TEXT NOT NULL DEFAULT ''"),      # Leser, der den Preis fand (0.3)
    ("vorhaben", "ean", "TEXT NOT NULL DEFAULT ''"),       # vom Abruf gefüllt (0.3)
)


def path():
    return os.path.join(DATA_DIR, "kaufzentrale.db")


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def connect(p=None):
    con = sqlite3.connect(p or path(), timeout=10, isolation_level=None)   # Transaktionen ausdrücklich mit BEGIN
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def _needs_migration(con):
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"vorhaben", "link", "preis", "einstellung", "sitzung", "quelle", "pruefung"} <= have:
        return True
    return any(col not in [r[1] for r in con.execute(f"PRAGMA table_info({t})")] for t, col, _ in COLUMNS)


def migrate(p=None):
    """Fehlende Tabellen und Spalten anlegen; vorher sichern, wenn schon Daten da sind."""
    os.makedirs(os.path.dirname(p or path()), exist_ok=True)
    with lock:
        con = connect(p)
        try:
            con.execute("PRAGMA journal_mode = WAL")
            if _needs_migration(con):
                if p is None and con.execute("SELECT count(*) FROM sqlite_master WHERE name='vorhaben'").fetchone()[0]:
                    backup("vor-update")
                con.execute("BEGIN")
                for sql in SCHEMA:
                    con.execute(sql)
                for table, col, typ in COLUMNS:
                    if col not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
                        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
                for lid, url in con.execute("SELECT id, url FROM link WHERE host = ''").fetchall():
                    con.execute("UPDATE link SET host = ? WHERE id = ?", (links.hauptdomain(url), lid))
                con.execute("COMMIT")
        finally:
            con.close()


def backup_dir():
    return os.path.join(DATA_DIR, "backups")


def backup(reason="taeglich"):
    """Vollständige Kopie über die Sicherungs-Schnittstelle von SQLite (auch während Zugriffen konsistent)."""
    os.makedirs(backup_dir(), exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = os.path.join(backup_dir(), f"kaufzentrale-{stamp}-{reason}.db")
    tmp = target + ".tmp"
    src = connect()
    try:
        dst = sqlite3.connect(tmp)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    os.replace(tmp, target)
    files = sorted(f for f in os.listdir(backup_dir()) if f.startswith("kaufzentrale-") and f.endswith(".db"))
    for old in files[:-BACKUP_KEEP]:
        os.remove(os.path.join(backup_dir(), old))
    return target


def backups():
    try:
        names = sorted((f for f in os.listdir(backup_dir()) if f.endswith(".db")), reverse=True)
    except FileNotFoundError:
        return []
    return [{"name": n, "bytes": os.path.getsize(os.path.join(backup_dir(), n))} for n in names]


def daily_backup():
    """Einmal je Kalendertag, wenn es Vorhaben gibt."""
    today = datetime.datetime.now().strftime("%Y%m%d")
    if any(b["name"].startswith(f"kaufzentrale-{today}") for b in backups()):
        return None
    con = connect()
    try:
        if not con.execute("SELECT count(*) FROM vorhaben").fetchone()[0]:
            return None
    finally:
        con.close()
    return backup()
