"""Experimental local SQLite store for wishes and product alternatives."""
import argparse
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import contextmanager

from offer_validation import normalize_gtin
from private_files import prepare_database
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text, valid_int

SCHEMA = """
CREATE TABLE IF NOT EXISTS wishes (
    id INTEGER PRIMARY KEY, title TEXT NOT NULL CHECK(length(trim(title)) > 0),
    intent TEXT NOT NULL CHECK(intent IN ('must','want','maybe','observe')),
    research TEXT NOT NULL CHECK(research IN ('idea','research','shortlist','decided')),
    notes TEXT NOT NULL DEFAULT '', archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1)),
    target_cents INTEGER CHECK(target_cents IS NULL OR (typeof(target_cents)='integer' AND target_cents>=0))
);
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY, manufacturer TEXT NOT NULL, model TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS variants (
    id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id),
    description TEXT NOT NULL, gtin TEXT UNIQUE
);
CREATE TABLE IF NOT EXISTS alternatives (
    wish_id INTEGER NOT NULL REFERENCES wishes(id), variant_id INTEGER NOT NULL REFERENCES variants(id),
    PRIMARY KEY (wish_id, variant_id)
);
PRAGMA user_version=1;
"""


class LegacyConnection(sqlite3.Connection):
    """Marks connections owned by the experimental legacy CLI."""


@contextmanager
def write_transaction(db):
    """Serialize legacy writes with web migration and check the marker under lock.

    The web application reuses some helpers with its ordinary connections.
    Its existing transaction behavior remains unchanged.
    """
    if not isinstance(db, LegacyConnection):
        with db:
            yield
        return
    if db.in_transaction:
        raise ValueError('unexpected legacy transaction')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='web_schema'").fetchone():
            raise ValueError('web database: use the web application, not the legacy CLI')
        yield


def open_db(path):
    path = prepare_database(path)
    db = sqlite3.connect(path, factory=LegacyConnection)
    try:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version not in (0, 1):
            raise ValueError('unsupported schema version')
        if version == 0:
            # Initialization also competes with web migration. Re-read after
            # acquiring the lock; executescript would implicitly commit it.
            with db:
                db.execute('BEGIN IMMEDIATE')
                version = db.execute('PRAGMA user_version').fetchone()[0]
                if version == 0:
                    if db.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%' LIMIT 1").fetchone():
                        raise ValueError('refusing to initialize unrelated database')
                    statement = ''
                    for line in SCHEMA.splitlines(keepends=True):
                        statement += line
                        if sqlite3.complete_statement(statement):
                            db.execute(statement)
                            statement = ''
                    if statement.strip():
                        raise ValueError('incomplete legacy schema')
                elif version != 1:
                    raise ValueError('unsupported schema version')
        return db
    except BaseException:
        db.close()
        raise


def add_wish(db, title, intent='maybe', research='idea', target_cents=None):
    title = stripped_text(title, BASE_TEXT_LIMITS['title'])
    if target_cents is not None and not valid_int(target_cents):
        raise ValueError('invalid target price')
    with write_transaction(db):
        return db.execute('INSERT INTO wishes(title,intent,research,target_cents) VALUES (?,?,?,?)',
                          (title, intent, research, target_cents)).lastrowid


def add_variant(db, manufacturer, model, description, gtin=None):
    normalized = normalize_gtin(gtin) if gtin is not None else None
    if gtin is not None and normalized is None:
        raise ValueError('invalid GTIN')
    for field,value in zip(('manufacturer','model','description'),(manufacturer,model,description)):
        checked_text(value,BASE_TEXT_LIMITS[field])
    with write_transaction(db):
        product_id = db.execute('INSERT INTO products(manufacturer,model) VALUES (?,?)',
                                (manufacturer, model)).lastrowid
        return db.execute('INSERT INTO variants(product_id,description,gtin) VALUES (?,?,?)',
                          (product_id, description, normalized)).lastrowid


def link(db, wish_id, variant_id):
    if not valid_int(wish_id,1) or not valid_int(variant_id,1):
        raise ValueError('invalid selection')
    with write_transaction(db):
        db.execute('INSERT INTO alternatives VALUES (?,?) ON CONFLICT(wish_id,variant_id) DO NOTHING',
                   (wish_id, variant_id))


def wishes(db):
    return [dict(r) for r in db.execute('SELECT w.*, (SELECT count(*) FROM alternatives a WHERE a.wish_id=w.id) AS alternatives FROM wishes w ORDER BY w.id')]


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'test.sqlite'
        self.db = open_db(self.path)
        self.addCleanup(self.db.close)

    def test_idea(self):
        add_wish(self.db, 'New vacuum', 'must', 'research')
        self.assertEqual(wishes(self.db)[0]['alternatives'], 0)
        self.assertEqual(wishes(self.db)[0]['intent'], 'must')

    def test_reopen(self):
        add_wish(self.db, 'SSD', target_cents=11000)
        other = open_db(self.path)
        try:
            self.assertEqual(wishes(other)[0]['target_cents'], 11000)
        finally:
            other.close()

    def test_many_to_many(self):
        a, b = add_wish(self.db, 'a'), add_wish(self.db, 'b')
        x, y = add_variant(self.db, 'A', 'X', 'Blue'), add_variant(self.db, 'A', 'Y', 'Black')
        for pair in ((a,x),(a,y),(b,x),(a,x)):
            link(self.db, *pair)
        self.assertEqual([r['alternatives'] for r in wishes(self.db)], [2,1])

    def test_duplicate_gtin_rollback(self):
        add_variant(self.db, 'A', 'X', 'Blue', '4006381333931')
        with self.assertRaises(sqlite3.IntegrityError):
            add_variant(self.db, 'B', 'Y', 'Black', '04006381333931')
        self.assertEqual(self.db.execute('SELECT count(*) FROM products').fetchone()[0], 1)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            add_wish(self.db, 'x', target_cents=True)
        with self.assertRaises(sqlite3.IntegrityError):
            add_wish(self.db, 'x', intent='unknown')
        with self.assertRaises(sqlite3.IntegrityError):
            link(self.db, 99, 99)
        with self.assertRaises(ValueError):
            add_variant(self.db, 'A', 'X', 'Blue', 'bad')

    def test_schema(self):
        self.db.execute('PRAGMA user_version=2')
        with self.assertRaises(ValueError):
            open_db(self.path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', type=Path, default=Path('data/wishes.sqlite'))
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('test')
    sub.add_parser('list')
    a = sub.add_parser('add')
    a.add_argument('title')
    a.add_argument('--intent', choices=['must','want','maybe','observe'], default='maybe')
    a.add_argument('--research', choices=['idea','research','shortlist','decided'], default='idea')
    a.add_argument('--target-cents', type=int)
    args = p.parse_args()
    if args.command == 'test':
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    args.db.parent.mkdir(parents=True, exist_ok=True)
    db = open_db(args.db)
    try:
        if args.command == 'add':
            print(add_wish(db, args.title, args.intent, args.research, args.target_cents))
        else:
            print(json.dumps(wishes(db), ensure_ascii=False, indent=2))
    finally:
        db.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
