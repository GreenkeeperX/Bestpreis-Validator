"""Experimental SQLite v2: non-destructive migration and wish/variant CRUD."""
from revision_guard import NEXT_REVISION
import argparse
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from wish_store import open_db, add_wish, add_variant, link, wishes, LegacyConnection, write_transaction
from offer_validation import normalize_gtin
from private_files import prepare_database
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text, valid_int


def connect(path):
    path = prepare_database(path)
    db = sqlite3.connect(path, factory=LegacyConnection)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    try:
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == 0:
            db.close()
            db = None
            db = open_db(path)
        db.execute('BEGIN IMMEDIATE')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='web_schema'").fetchone():
            raise ValueError('web database: use the web application, not the legacy CLI')
        if version == 1:
            db.execute('ALTER TABLE wishes ADD COLUMN revision INTEGER NOT NULL DEFAULT 0')
            db.execute('CREATE INDEX alternatives_variant ON alternatives(variant_id)')
            db.execute('PRAGMA user_version=2')
        elif version != 2:
            raise ValueError('unsupported schema version')
        db.commit()
        return db
    except BaseException:
        if db is not None:
            db.rollback()
            db.close()
        raise


def update_wish(db, wish_id, revision, *, title, intent, research, notes='', target_cents=None, archived=False):
    title = stripped_text(title, BASE_TEXT_LIMITS['title'])
    checked_text(notes,BASE_TEXT_LIMITS['notes'],allow_blank=True)
    if target_cents is not None and not valid_int(target_cents):
        raise ValueError('invalid target price')
    if (archived is not None and type(archived) is not bool) or not valid_int(revision) or not valid_int(wish_id,1):
        raise ValueError('invalid revision or archive flag')
    with write_transaction(db):
        cur = db.execute(f'''UPDATE wishes SET title=?,intent=?,research=?,notes=?,target_cents=?,archived=COALESCE(?,archived),revision={NEXT_REVISION}
                            WHERE id=? AND revision=?''', (title.strip(), intent, research, notes, target_cents, None if archived is None else int(archived), wish_id, revision))
        if cur.rowcount != 1:
            raise ValueError('wish missing or revision conflict')
    return revision + 1


def add_existing_variant(db, product_id, description, gtin=None):
    if not valid_int(product_id,1):
        raise ValueError('invalid selection')
    description = stripped_text(description,BASE_TEXT_LIMITS['description'])
    normalized = normalize_gtin(gtin) if gtin is not None else None
    if gtin is not None and normalized is None:
        raise ValueError('invalid GTIN')
    with write_transaction(db):
        return db.execute('INSERT INTO variants(product_id,description,gtin) VALUES (?,?,?)',
                          (product_id, description.strip(), normalized)).lastrowid


def detail(db, wish_id):
    row = db.execute('SELECT * FROM wishes WHERE id=?', (wish_id,)).fetchone()
    if row is None:
        raise ValueError('unknown wish')
    return {**dict(row), 'alternatives': [dict(r) for r in db.execute('''SELECT v.*,p.manufacturer,p.model FROM alternatives a
        JOIN variants v ON v.id=a.variant_id JOIN products p ON p.id=v.product_id WHERE a.wish_id=? ORDER BY v.id''', (wish_id,))]}


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'test.sqlite'
        with closing(open_db(self.path)) as old:
            self.w = add_wish(old, 'SSD', 'must', 'research', 10000)
            self.v = add_variant(old, 'A', 'X', 'Blue', '4006381333931')
            link(old, self.w, self.v)
        self.db = connect(self.path)
        self.addCleanup(self.db.close)

    def test_migration(self):
        d = detail(self.db, self.w)
        self.assertEqual((d['title'], d['target_cents'], d['revision']), ('SSD',10000,0))
        self.assertEqual(d['alternatives'][0]['id'], self.v)
        with closing(connect(self.path)) as other:
            self.assertEqual(other.execute('PRAGMA user_version').fetchone()[0], 2)

    def test_fresh(self):
        with closing(connect(self.path.with_name('fresh.sqlite'))) as db:
            self.assertEqual(wishes(db), [])
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0], 2)

    def test_edit_archive_restore(self):
        r = update_wish(self.db,self.w,0,title='New SSD',intent='want',research='decided',notes='Test',target_cents=9000,archived=True)
        d = detail(self.db,self.w)
        self.assertEqual((d['title'],d['archived'],d['notes'],d['revision']),('New SSD',1,'Test',1))
        update_wish(self.db,self.w,r,title='New SSD',intent='want',research='decided',archived=False)
        self.assertEqual(detail(self.db,self.w)['archived'],0)

    def test_conflict(self):
        args = dict(title='A',intent='want',research='idea')
        update_wish(self.db,self.w,0,**args)
        with self.assertRaises(ValueError):
            update_wish(self.db,self.w,0,**args)
        self.assertEqual(detail(self.db,self.w)['revision'],1)

    def test_multiple_variants(self):
        p = detail(self.db,self.w)['alternatives'][0]['product_id']
        v = add_existing_variant(self.db,p,'Black')
        link(self.db,self.w,v)
        self.assertEqual(len(detail(self.db,self.w)['alternatives']),2)
        self.assertEqual(self.db.execute('SELECT count(*) FROM products').fetchone()[0],1)

    def test_validation(self):
        with self.assertRaises(ValueError):
            update_wish(self.db,self.w,0,title='A',intent='want',research='idea',target_cents=True)
        with self.assertRaises(sqlite3.IntegrityError):
            add_existing_variant(self.db,999,'Blue')
        self.assertEqual(detail(self.db,self.w)['revision'],0)

    def test_unrelated_db(self):
        path = self.path.with_name("other.sqlite")
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE unrelated (x TEXT)")
        path.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "unrelated database"):
            connect(path)

    def test_future_schema(self):
        self.db.execute('PRAGMA user_version=99')
        with self.assertRaises(ValueError):
            connect(self.path)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=Path('data/wishes-v2.sqlite'))
    sub = p.add_subparsers(dest='command',required=True)
    sub.add_parser('test')
    sub.add_parser('list')
    a = sub.add_parser('add')
    a.add_argument('title')
    a.add_argument('--intent',choices=['must','want','maybe','observe'],default='maybe')
    a.add_argument('--research',choices=['idea','research','shortlist','decided'],default='idea')
    a.add_argument('--target-cents',type=int)
    args = p.parse_args()
    if args.command == 'test':
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    args.db.parent.mkdir(parents=True,exist_ok=True)
    with closing(connect(args.db)) as db:
        if args.command == 'add':
            print(add_wish(db,args.title,args.intent,args.research,args.target_cents))
        else:
            print(json.dumps(wishes(db),ensure_ascii=False,indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
