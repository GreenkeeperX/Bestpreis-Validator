"""Offline correction, restoration, audit and migration regression tests."""
import re
import sqlite3
import unittest
from contextlib import closing

import test_web_preview
from backup_db import inspect,snapshot
from source_links import import_rows,plan_import
from source_corrections import remove,restore
from wish_lifecycle import decide
from web_preview import open_web_db

A='https://shop.example/a'
B='https://shop.example/b'
Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post

    def test_remove_last_and_restore_original(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            stamp=db.execute('SELECT imported_at FROM source_evidence').fetchone()[0]
            decide(db,[(1,0)],'discard')
            eid=remove(db,1,1,A,'List')
            self.assertEqual(db.execute('SELECT count(*) FROM imported_links').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],0)
            restore(db,1,2,eid)
            self.assertEqual(tuple(db.execute('SELECT wish_id,source,imported_at FROM source_evidence').fetchone()),(1,'List',stamp))
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'discarded')
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],3)
            self.assertEqual([r[0] for r in db.execute('SELECT action FROM source_changes ORDER BY id')],['remove','restore'])
            inspect(db)

    def test_shared_anchor_reassigned_and_restored(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List'),(B,'Second','Other')])
            import_rows(db,[(A,'First','Extra')],target=(2,0))
            eid=remove(db,1,0,A,'List')
            self.assertEqual(tuple(db.execute('SELECT wish_id,source FROM imported_links WHERE url=?',(A,)).fetchone()),(2,'Extra'))
            restore(db,1,1,eid)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence WHERE url=?',(A,)).fetchone()[0],2)
            self.assertEqual(len(plan_import(db,[(A,'First','New')])[0]),2)
            inspect(db)

    def test_multiple_labels_and_stale_revision(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            import_rows(db,[(A,'First','Extra')])
            with self.assertRaises(ValueError):
                remove(db,1,0,A,'List')
            eid=remove(db,1,1,A,'List')
            self.assertEqual(db.execute('SELECT source FROM source_evidence').fetchone()[0],'Extra')
            with self.assertRaises(ValueError):
                restore(db,1,1,eid)
            restore(db,1,2,eid)
            with self.assertRaises(ValueError):
                restore(db,1,3,eid)

    def test_reimport_is_explicit_and_old_undo_rejected(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            eid=remove(db,1,0,A,'List')
            import_rows(db,[(A,'First','List')],target=(1,1))
            with self.assertRaises(ValueError):
                restore(db,1,2,eid)
            new=remove(db,1,2,A,'List')
            with self.assertRaises(ValueError):
                restore(db,1,3,eid)
            restore(db,1,3,new)

    def test_general_reimport_preserves_removed_origin(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            decide(db,[(1,0)],'discard')
            eid=remove(db,1,1,A,'List')
            for label in ('List','Other'):
                rows=[(A,'Do not recreate',label)]
                plan=plan_import(db,rows)
                self.assertEqual(plan[0][0][4],'removed')
                self.assertEqual(import_rows(db,rows,expected=plan),(0,1))
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],2)
            restore(db,1,2,eid)
            self.assertEqual(import_rows(db,[(A,'First','Other')]),(0,1))
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'discarded')
            inspect(db)

    def test_shared_url_and_removed_single_origin(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List'),(B,'Second','Other')])
            import_rows(db,[(A,'First','Extra')])
            remove(db,1,1,A,'List')
            self.assertEqual(import_rows(db,[(A,'First','List')]),(0,1))
            self.assertEqual(db.execute("SELECT count(*) FROM source_evidence WHERE source='List'").fetchone()[0],0)
            import_rows(db,[(A,'First','Third')])
            self.assertEqual(db.execute("SELECT count(*) FROM source_evidence WHERE source='Third'").fetchone()[0],1)
            import_rows(db,[(A,'First','Shared')],target=(2,0))
            remove(db,1,3,A,'Extra')
            remove(db,1,4,A,'Third')
            self.assertEqual(import_rows(db,[(A,'First','Fresh')]),(0,1))
            self.assertEqual(db.execute("SELECT count(*) FROM source_evidence WHERE source='Fresh'").fetchone()[0],0)
            import_rows(db,[(A,'First','Fresh')],target=(1,5))
            self.assertEqual(db.execute("SELECT wish_id FROM source_evidence WHERE source='Fresh'").fetchone()[0],1)
            inspect(db)

    def test_http_removed_import_conflict_and_journal(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            remove(db,1,0,A,'List')
        status,_,body=self.post('/preview',raw=A,source='List',mode='urls')
        self.assertEqual(status,200)
        self.assertIn('manuell entfernt',body)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        status,_,body=self.post('/commit',key=key)
        self.assertEqual(status,200)
        self.assertIn('1 mehrdeutig übersprungen',body)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],0)

    def test_rollback_on_audit_failure(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            db.execute("""CREATE TEMP TRIGGER fail_audit BEFORE INSERT ON source_changes
                BEGIN SELECT RAISE(ABORT,'test'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                remove(db,1,0,A,'List')
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],0)

    def test_http_correction_and_preservation(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            with db:
                db.execute("UPDATE wishes SET notes='Keep',target_cents=123 WHERE id=1")
        self.assertIn('Herkunftsbeleg entfernen',self.request('GET','/wish?id=1')[2])
        self.assertEqual(self.request('POST','/source-remove',{'csrf':'bad','id':1})[0],403)
        self.assertEqual(self.post('/source-remove',id=1,revision=0,url=A,source='List')[0],303)
        self.assertIn('Herkunftsbeleg wiederherstellen',self.request('GET','/wish?id=1')[2])
        self.assertEqual(self.post('/source-restore',id=1,revision=1,event=1)[0],303)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(tuple(db.execute('SELECT title,notes,target_cents FROM wishes').fetchone()),('First','Keep',123))

    def test_v3_migration_and_backup_of_removed_evidence(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE purchase_history')
            db.execute('DROP TABLE personal_budgets')
            db.execute('DROP TABLE purchase_plans')
            db.execute('DROP TABLE saved_views')
            db.execute('DROP TABLE reminder_changes')
            db.execute('DROP TABLE wish_reminders')
            db.execute('DROP TABLE reminder_preferences')
            db.execute('DROP TABLE organization_changes')
            db.execute('DROP TABLE wish_labels')
            db.execute('DROP TABLE organization_labels')
            db.execute('DROP TABLE source_changes')
            db.execute('UPDATE web_schema SET version=3')
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],10)
            import_rows(db,[(A,'First','List')])
            remove(db,1,0,A,'List')
        before,=self.path.parent.glob('*.pre-migration-*.sqlite')
        with closing(sqlite3.connect(before)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],3)
        copy=self.path.with_name('copy.sqlite')
        snapshot(self.path,copy)
        with closing(open_web_db(copy)) as db:
            restore(db,1,1,1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],1)

    def test_import_preview_invalidated_by_correction(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            plan=plan_import(db,[(A,'First','Other')])
            remove(db,1,0,A,'List')
            with self.assertRaises(ValueError):
                import_rows(db,[(A,'First','Other')],expected=plan)
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
