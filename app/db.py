"""Eine SQLite-Datei im Datenordner: deine Vorhaben, Links und Preise.

Nach einem Update lädt die Datei weiter: migrate() legt nur fehlende Tabellen und Spalten an, löscht nie.
Jedes Konto eines Gasts (app/konten.py) hat eine eigene Datei; welche gilt, wählt konto() für den laufenden Thread.
Vor jeder Änderung des Schemas und einmal am Tag entsteht eine Sicherung in backups/ (die letzten BACKUP_KEEP).
"""
import contextlib
import datetime
import os
import shutil
import sqlite3
import threading

from . import links

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
BACKUP_KEEP, BACKUP_KEEP_KONTO = 14, 5
KONTO_MAX = 10 << 20           # so groß darf die Datenbank eines Kontos werden
lock = threading.RLock()       # Schreibzugriffe nacheinander; SQLite selbst schützt die Datei
_wahl = threading.local()      # .konto: Kennung des Kontos, in dem dieser Thread gerade arbeitet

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
    # Alternativen und Käufe (0.5.1). Links und Preise ohne Alternative gehören zum Vorhaben selbst
    """CREATE TABLE IF NOT EXISTS alternative (
        id INTEGER PRIMARY KEY,
        vorhaben INTEGER NOT NULL REFERENCES vorhaben(id) ON DELETE CASCADE,
        name TEXT NOT NULL CHECK (length(trim(name)) > 0),
        zaehlt INTEGER NOT NULL DEFAULT 1,
        angelegt TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS kauf (
        id INTEGER PRIMARY KEY,
        vorhaben INTEGER NOT NULL REFERENCES vorhaben(id) ON DELETE CASCADE,
        am TEXT NOT NULL,
        menge INTEGER NOT NULL DEFAULT 1 CHECK (menge >= 1),
        betrag INTEGER CHECK (betrag IS NULL OR betrag >= 0),
        cashback INTEGER CHECK (cashback IS NULL OR cashback >= 0),
        shop TEXT NOT NULL DEFAULT '',
        artikel TEXT NOT NULL DEFAULT '',
        notiz TEXT NOT NULL DEFAULT '',
        angelegt TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS kauf_vorhaben ON kauf(vorhaben)",
    # Ergebnis jedes Abrufs und jedes Verbindungstests, für Trefferquote und Protokoll (0.5.2); nach 30 Tagen gelöscht
    """CREATE TABLE IF NOT EXISTS probe (
        id INTEGER PRIMARY KEY,
        am TEXT NOT NULL,
        host TEXT NOT NULL,
        art TEXT NOT NULL,
        zustand TEXT NOT NULL,
        grund TEXT NOT NULL DEFAULT '',
        methode TEXT NOT NULL DEFAULT '',
        ms INTEGER,
        einzel TEXT NOT NULL DEFAULT '')""",
    "CREATE INDEX IF NOT EXISTS probe_am ON probe(am)",
    # Konten der Gäste (0.6.0), nur in der Datei des Betreibers gefüllt; ihre Daten liegen in konten/<id>/
    """CREATE TABLE IF NOT EXISTS konto (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        gast INTEGER NOT NULL DEFAULT 0,
        angelegt TEXT NOT NULL,
        zuletzt TEXT NOT NULL,
        geloescht TEXT)""",
    """CREATE TABLE IF NOT EXISTS konto_geraet (
        hash TEXT PRIMARY KEY,
        konto TEXT NOT NULL REFERENCES konto(id) ON DELETE CASCADE,
        zuletzt TEXT NOT NULL,
        geraet TEXT NOT NULL DEFAULT '')""",
    # Zu welchem Gesamtpreis ein erreichtes Ziel schon als Nachricht hinausging (0.7.0). Eigene Tabelle, damit „Rückgängig“ am Vorhaben gilt
    """CREATE TABLE IF NOT EXISTS meldung (
        vorhaben INTEGER PRIMARY KEY REFERENCES vorhaben(id) ON DELETE CASCADE,
        gesamt INTEGER NOT NULL)""",
    # Gemeldete Preisstürze von Vorhaben ohne Zielpreis (0.7.3)
    """CREATE TABLE IF NOT EXISTS sturz (
        vorhaben INTEGER PRIMARY KEY REFERENCES vorhaben(id) ON DELETE CASCADE,
        gesamt INTEGER NOT NULL,
        am TEXT NOT NULL)""",
)
# Spalten, die später dazukommen: (Tabelle, Spalte, Typ). Alte Dateien bekommen sie beim Start
COLUMNS = (
    ("link", "host", "TEXT NOT NULL DEFAULT ''"),          # Hauptdomain, für Abstand und Ruhezeit (0.3)
    ("link", "methode", "TEXT NOT NULL DEFAULT ''"),       # Leser eines von Hand übernommenen Vorschlags (0.3)
    ("preis", "quelle", "TEXT NOT NULL DEFAULT ''"),       # '' von Hand, 'abruf' automatisch (0.3)
    ("preis", "lieferbar", "INTEGER"),                     # 1, 0 oder unbekannt (0.3)
    ("preis", "methode", "TEXT NOT NULL DEFAULT ''"),      # Leser, der den Preis fand (0.3)
    ("vorhaben", "ean", "TEXT NOT NULL DEFAULT ''"),       # vom Abruf gefüllt (0.3)
    ("vorhaben", "tags", "TEXT NOT NULL DEFAULT ''"),      # mit „, “ getrennt (0.4)
    ("vorhaben", "herkunft", "TEXT NOT NULL DEFAULT ''"),  # woher eingelesen, '' von Hand notiert (0.4)
    ("vorhaben", "angesehen", "TEXT"),                     # zuletzt geöffnet, für „Zu prüfen“ (0.4)
    ("preis", "zustand", "TEXT NOT NULL DEFAULT 'neu'"),   # neu, gebraucht, bware (0.4)
    ("link", "zustand", "TEXT NOT NULL DEFAULT 'neu'"),    # gilt für automatisch abgerufene Preise des Links (0.4)
    ("vorhaben", "wecker", "INTEGER"),                     # Gesamtpreis, zu dem der Preiswecker abgehakt wurde (0.5)
    ("vorhaben", "kaufmonat", "TEXT"),                     # geplant, JJJJ-MM (0.5)
    ("vorhaben", "schaetz", "INTEGER"),                    # Schätzpreis je Stück, solange kein Preis da ist (0.5)
    ("link", "alternative", "INTEGER REFERENCES alternative(id) ON DELETE SET NULL"),     # (0.5.1)
    ("preis", "alternative", "INTEGER REFERENCES alternative(id) ON DELETE SET NULL"),    # (0.5.1)
    ("quelle", "versand", "INTEGER"),                      # Versandregel: Pauschale, NULL unbekannt (0.5.2)
    ("quelle", "versand_frei", "INTEGER"),                 # Versandregel: frei ab diesem Preis (0.5.2)
    ("preis", "versand_regel", "INTEGER NOT NULL DEFAULT 0"),   # 1: Versand stammt aus der Regel des Shops (0.5.2)
    ("preis", "haendler", "TEXT NOT NULL DEFAULT ''"),     # Anbieter hinter dem Preis einer Vergleichsseite (0.5.2)
    ("meldung", "ziel", "INTEGER"),                        # Zielpreis beim Melden: Wird er strenger, zählt das Ziel neu (0.7.2)
    ("pruefung", "angebote", "TEXT NOT NULL DEFAULT ''"),  # Angebotsliste der Vergleichsseite als JSON, bestes zuerst (0.5.2)
)


def konto_ordner(kid):
    return os.path.join(DATA_DIR, "konten", kid)


def konto_datei(kid):
    return os.path.join(konto_ordner(kid), "kaufzentrale.db")


def im_konto():
    """Kennung des Kontos, in dem dieser Thread arbeitet; None beim Betreiber."""
    return getattr(_wahl, "konto", None)


@contextlib.contextmanager
def konto(kid):
    """Darin gelten Datenbank und Sicherungen dieses Kontos (None: die des Betreibers)."""
    davor, _wahl.konto = im_konto(), kid
    try:
        yield
    finally:
        _wahl.konto = davor


def haupt():
    """Darin gilt die Datei des Betreibers: für Anmeldung, Konten und den gemeinsamen Zustand der Shops."""
    return konto(None)


def ordner():
    return konto_ordner(im_konto()) if im_konto() else DATA_DIR


def path():
    return os.path.join(ordner(), "kaufzentrale.db")


def groesse(pfad):
    """Bytes aller Dateien in einem Ordner."""
    n = 0
    for wo, _, dateien in os.walk(pfad):
        for d in dateien:
            try:
                n += os.path.getsize(os.path.join(wo, d))
            except OSError:                             # gerade eben verschwunden
                pass
    return n


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def connect(p=None):
    con = sqlite3.connect(p or path(), timeout=10, isolation_level=None)   # Transaktionen ausdrücklich mit BEGIN
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if p is None and im_konto():
        con.execute(f"PRAGMA max_page_count = {KONTO_MAX // con.execute('PRAGMA page_size').fetchone()[0]}")
    return con


def _needs_migration(con):
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"vorhaben", "link", "preis", "einstellung", "sitzung", "quelle", "pruefung", "alternative", "kauf", "probe", "konto", "konto_geraet"} <= have:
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
                ohne_kauf = not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'kauf'").fetchone()
                con.execute("BEGIN")
                for sql in SCHEMA:
                    con.execute(sql)
                for table, col, typ in COLUMNS:
                    if col not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
                        con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
                for lid, url in con.execute("SELECT id, url FROM link WHERE host = ''").fetchall():
                    con.execute("UPDATE link SET host = ? WHERE id = ?", (links.hauptdomain(url), lid))
                if ohne_kauf:       # bis 0.5.0 stand der eine Kauf am Vorhaben; die Spalten bezahlt und gekauft_am ruhen seitdem
                    con.execute("INSERT INTO kauf (vorhaben, am, menge, betrag, angelegt) SELECT id, coalesce(gekauft_am, substr(geaendert, 1, 10)), "
                                "menge, bezahlt, geaendert FROM vorhaben WHERE status = 'gekauft' OR bezahlt IS NOT NULL")
                con.execute("COMMIT")
        finally:
            con.close()


def backup_dir():
    return os.path.join(ordner(), "backups")


def behalten():
    return BACKUP_KEEP_KONTO if im_konto() else BACKUP_KEEP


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
    for old in files[:-behalten()]:
        os.remove(os.path.join(backup_dir(), old))
    return target


def backups():
    try:
        names = sorted((f for f in os.listdir(backup_dir()) if f.endswith(".db")), reverse=True)
    except FileNotFoundError:
        return []
    return [{"name": n, "bytes": os.path.getsize(os.path.join(backup_dir(), n))} for n in names]


def wiederherstellen(name):
    """Eine Sicherung zurückspielen. Der jetzige Stand wird vorher gesichert; gibt den Namen dieser Sicherung zurück.

    Die Kopie wird neben der Datenbank fertig gemacht (prüfen, auf das heutige Schema bringen) und erst dann in einem
    Schritt eingespielt: scheitert etwas, bleibt alles wie es war. Passwort, angemeldete Geräte, Gast-Modus, Konten, Benachrichtigungen und der
    Zustand der Quellen bleiben die heutigen. Sonst gälte ein altes Passwort wieder, oder ein ruhender Shop würde zu früh abgerufen."""
    if name not in {b["name"] for b in backups()}:
        raise LookupError("Sicherung nicht gefunden")
    tmp = os.path.join(ordner(), "wiederherstellen.tmp")

    def weg():
        for endung in ("", "-wal", "-shm", "-journal"):
            if os.path.exists(tmp + endung):
                os.remove(tmp + endung)
    with lock:
        weg()
        try:
            shutil.copyfile(os.path.join(backup_dir(), name), tmp)
            try:
                neu = connect(tmp)
                try:
                    heil = neu.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                    tabellen = {r[0] for r in neu.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                finally:
                    neu.close()
            except sqlite3.DatabaseError:
                heil, tabellen = False, set()
            if not heil or not {"vorhaben", "link", "preis"} <= tabellen:
                raise ValueError("Diese Sicherung ist beschädigt; es wurde nichts geändert")
            migrate(tmp)
            jetzt, neu = connect(), connect(tmp)
            try:
                neu.execute("BEGIN")
                for tabelle, wo in (("einstellung", "WHERE schluessel IN ('passwort', 'gast_modus', 'gast_plaetze', 'geraeteliste') OR schluessel LIKE 'melde\\_%' ESCAPE '\\'"), ("sitzung", ""), ("quelle", ""),
                                     ("probe", ""), ("konto", ""), ("konto_geraet", "")):
                    neu.execute(f"DELETE FROM {tabelle} {wo}")
                    for r in jetzt.execute(f"SELECT * FROM {tabelle} {wo}").fetchall():
                        neu.execute(f"INSERT INTO {tabelle} ({', '.join(r.keys())}) VALUES ({', '.join('?' * len(r))})", tuple(r))
                neu.execute("COMMIT")
                davor = os.path.basename(backup("vor-wiederherstellen"))
                neu.backup(jetzt)
            finally:
                neu.close()
                jetzt.close()
        finally:
            weg()
    return davor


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
