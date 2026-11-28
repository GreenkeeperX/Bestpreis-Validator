"""Regression tests: multi-source import, explicit assignment and backup."""
import re
import sqlite3
import unittest
from contextlib import closing

import test_web_preview
from backup_db import snapshot, inspect
from store_v2 import connect
from source_links import plan_import, import_rows
from web_preview import open_web_db
from wish_lifecycle import decide

Base=test_web_preview.Tests
A='https://shop.example/a'
B='https://shop.example/b'


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    add=Base.add

    def test_legacy_backfill(self):
        old=self.path.with_name('legacy.sqlite')
        with closing(connect(old)) as db, db:
            db.execute("INSERT INTO wishes(title,intent,research,notes,archived,revision) VALUES ('Original','must','research','Notiz',1,4)")
            db.execute("""CREATE TABLE imported_links(url TEXT PRIMARY KEY,wish_id INTEGER NOT NULL REFERENCES wishes(id),
                source TEXT NOT NULL,imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
            db.execute("INSERT INTO imported_links VALUES (?,1,'Old list','2020-01-01 12:00:00')",(A,))
        for _ in range(2):
            with closing(open_web_db(old)) as db:
                self.assertEqual([tuple(r) for r in db.execute('SELECT wish_id,url,source,imported_at FROM source_evidence')],[(1,A,'Old list','2020-01-01 12:00:00')])
                self.assertEqual(tuple(db.execute('SELECT notes,archived,revision FROM wishes').fetchone()),('Notiz',1,4))

    def test_multiple_origins_idempotent_and_inactive(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'Manual','List A')])
            decide(db,[(1,0)],'discard',now=100)
            for _ in range(2):
                self.assertEqual(import_rows(db,[(A,'Wrong title','List B')]),(0,1))
            self.assertEqual(tuple(db.execute('SELECT title,revision FROM wishes').fetchone()),('Manual',2))
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'discarded')
            self.assertEqual([r[0] for r in db.execute('SELECT source FROM source_evidence ORDER BY source')],['List A','List B'])

    def test_multiple_links_and_shared_url(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','A'),(B,'Second','B')])
            rows=[(B,'Other','Extra'),('https://shop.example/c','New','Extra')]
            self.assertEqual(import_rows(db,rows,target=(1,0)),(0,2))
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT count(DISTINCT url) FROM source_evidence WHERE wish_id=1').fetchone()[0],3)
            self.assertEqual(db.execute('SELECT count(DISTINCT wish_id) FROM source_evidence WHERE url=?',(B,)).fetchone()[0],2)
            self.assertEqual(import_rows(db,[(B,'No merge','Ambiguous')]),(0,1))
            self.assertEqual(db.execute("SELECT count(*) FROM source_evidence WHERE source='Ambiguous'").fetchone()[0],0)

    def test_stale_preview_rolls_back_batch(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','A')])
            rows=[(B,'New','B'),(A,'Other','B')]
            plan=plan_import(db,rows)
            decide(db,[(1,0)],'archive',now=100)
            with self.assertRaises(ValueError):
                import_rows(db,rows,expected=plan)
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],1)
            with self.assertRaises(ValueError):
                import_rows(db,rows,target=(1,0))

    def test_http_assignment_and_conflict(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','A'),(B,'Second','B')])
        self.assertIn('Links diesem Vorhaben zuordnen',self.request('GET','/wish?id=1')[2])
        status,_,body=self.post('/preview',raw=B,source='Extra',mode='urls',target_id=1,target_revision=0)
        self.assertEqual(status,200)
        self.assertIn('Konflikt',body)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        self.assertEqual(self.post('/commit',key=key)[0],200)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn(B,body)
        self.assertIn('Extra',body)
        status,_,body=self.post('/preview',raw=B,source='Third',mode='urls')
        self.assertEqual(status,200)
        self.assertIn('Mehrdeutig',body)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        self.assertIn('1 mehrdeutig übersprungen',self.post('/commit',key=key)[2])

    def test_http_changed_preview(self):
        status,_,body=self.post('/preview',raw=A,mode='urls',source='A')
        self.assertEqual(status,200)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','Other')])
        self.assertEqual(self.post('/commit',key=key)[0],409)

    def test_backup_and_restore(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','A')])
            import_rows(db,[(B,'New','B')],target=(1,0))
        copy=self.path.with_name('copy.sqlite')
        restored=self.path.with_name('restored.sqlite')
        snapshot(self.path,copy)
        snapshot(copy,restored)
        with closing(sqlite3.connect(restored)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],2)

    def test_reject_missing_evidence_and_future_version(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','A')])
            with db:
                db.execute('DELETE FROM source_evidence')
        with self.assertRaises(ValueError):
            snapshot(self.path,self.path.with_name('bad.sqlite'))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE source_component SET version=99')
        with self.assertRaises(ValueError):
            open_web_db(self.path)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
