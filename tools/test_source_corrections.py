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

    def test_changed_portal_url_removed_and_explicit_assignment(self):
        for old,new,other in (
            ('https://geizhals.de/old-a123.html','https://www.geizhals.de/new-a123.html?variant=blue','https://geizhals.de/new-a124.html'),
            ('https://www.idealo.de/preisvergleich/OffersOfProduct/123_old.html','https://idealo.de/preisvergleich/OffersOfProduct/123_new.html','https://idealo.de/preisvergleich/OffersOfProduct/124_new.html'),
            ('https://www.amazon.de/dp/B012345678','https://amazon.de/gp/product/B012345678?tag=test','https://amazon.de/dp/B012345679'),
        ):
            with self.subTest(url=old), closing(open_web_db(self.path)) as db:
                import_rows(db,[(old,'Original','List')])
                wid=db.execute('SELECT wish_id FROM imported_links WHERE url=?',(old,)).fetchone()[0]
                decide(db,[(wid,0)],'discard')
                remove(db,wid,1,old,'List')
                for origin in ('List','Other'):
                    rows=[(new,'Do not recreate',origin)]
                    plan=plan_import(db,rows)
                    self.assertIn('removed_identity',[o[4] for o in plan[0]])
                    self.assertEqual(import_rows(db,rows,expected=plan),(0,1))
                    self.assertIsNone(db.execute('SELECT 1 FROM imported_links WHERE url=?',(new,)).fetchone())
                self.assertEqual(import_rows(db,[(other,'Different product','List')]),(1,0))
                import_rows(db,[(new,'Explicit','List')],target=(wid,2))
                self.assertEqual(import_rows(db,[(new,'Repeat','List')]),(0,1))
                self.assertEqual(db.execute('SELECT wish_id FROM imported_links WHERE url=?',(new,)).fetchone()[0],wid)
                self.assertEqual(db.execute('SELECT state FROM wish_lifecycle WHERE wish_id=?',(wid,)).fetchone()[0],'discarded')
                self.assertEqual(db.execute('SELECT revision FROM wishes WHERE id=?',(wid,)).fetchone()[0],3)

    def test_changed_url_inactive_and_restoration(self):
        old='https://geizhals.de/old-a555.html'
        new='https://geizhals.de/new-a555.html'
        rows=[(new,'New','List')]
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(old,'Original','List')])
            before=plan_import(db,rows)
            decide(db,[(1,0)],'archive')
            self.assertEqual(plan_import(db,rows)[0][0][4],'inactive_identity')
            with self.assertRaises(ValueError):
                import_rows(db,rows,expected=before)
            self.assertEqual(import_rows(db,rows),(0,1))
            decide(db,[(1,1)],'restore')
            event=remove(db,1,2,old,'List')
            self.assertEqual(plan_import(db,rows)[0][0][4],'removed_identity')
            restore(db,1,3,event)
            self.assertEqual(plan_import(db,rows),((),))
            # Active same-key URLs remain only unverified hints, not merges.
            self.assertEqual(import_rows(db,rows),(1,0))
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)

    def test_changed_url_origin_and_provider_boundaries(self):
        old='https://geizhals.de/old-a777.html'
        new='https://geizhals.de/new-a777.html'
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(old,'Original','List')])
            import_rows(db,[(old,'Original','Extra')])
            remove(db,1,1,old,'List')
            self.assertEqual(plan_import(db,[(new,'Same','List')])[0][0][4],'removed_identity')
            self.assertEqual(plan_import(db,[(new,'Same','Different')]),((),))
            self.assertEqual(plan_import(db,[('https://idealo.de/preisvergleich/OffersOfProduct/777.html','Other provider','List')]),((),))
            self.assertEqual(plan_import(db,[('https://geizhals.de.evil.example/new-a777.html','Other host','List')]),((),))
            self.assertEqual(plan_import(db,[('https://geizhals.de:8443/new-a777.html','Other port','List')]),((),))

    def test_http_changed_url_conflict_and_stale_preview(self):
        old='https://www.amazon.de/dp/B012345678'
        new='https://www.amazon.de/gp/product/B012345678'
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(old,'Original','List')])
        status,_,body=self.post('/preview',raw=new,source='List',mode='urls')
        self.assertEqual(status,200)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        with closing(open_web_db(self.path)) as db:
            remove(db,1,0,old,'List')
        status,_,body=self.post('/commit',key=key)
        self.assertEqual(status,409)
        self.assertIn('gleiche unbestätigte Portal-Kennung',body)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        status,_,body=self.post('/commit',key=key)
        self.assertEqual(status,200)
        self.assertIn('1 mehrdeutig übersprungen',body)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT status FROM import_entries').fetchone()[0],'ambiguous')

    def test_anchor_and_superseded_restore_inspection(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'First','List')])
            # Normal writes are already protected by the foreign key.
            with self.assertRaises(sqlite3.IntegrityError),db:
                db.execute('DELETE FROM imported_links')
            db.execute('BEGIN')
            try:
                # Simulate a damaged legacy snapshot inside a rolled-back
                # transaction; never disable FK enforcement for normal writes.
                db.execute('PRAGMA defer_foreign_keys=ON')
                db.execute('DELETE FROM imported_links')
                with self.assertRaisesRegex(ValueError,'missing original source anchor'):
                    inspect(db)
            finally:
                db.rollback()
            first=remove(db,1,0,A,'List')
            import_rows(db,[(A,'First','List')],target=(1,1))
            second=remove(db,1,2,A,'List')
            self.assertEqual(inspect(db),2)  # repeated removal after explicit reimport is legal
            db.execute('BEGIN')
            try:
                db.execute("""INSERT INTO source_changes(wish_id,url,source,imported_at,action,changed_at,undo_of)
                    SELECT wish_id,url,source,imported_at,'restore',123,id FROM source_changes WHERE id=?""",(first,))
                with self.assertRaisesRegex(ValueError,'inconsistent source correction history'):
                    inspect(db)
            finally:
                db.rollback()
            restore(db,1,3,second)
            self.assertEqual(inspect(db),2)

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
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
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
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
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
