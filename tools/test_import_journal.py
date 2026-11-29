"""Persistent import journal and atomic page application regressions."""
import re
import sqlite3
import threading
import unittest
from contextlib import closing
from unittest.mock import patch

import test_web_preview
import import_journal as journal
from web_preview import make_server,open_web_db
from backup_db import snapshot,inspect

Base=test_web_preview.Tests

def key(body):
    return re.search(r'name="key" value="([^"]+)"',body).group(1)

def lines(n):
    return '\n'.join(f'https://shop.example/item/{i}' for i in range(n))


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post

    def preview(self,n=3):
        status,_,body=self.post('/preview',raw=lines(n),mode='urls',source='List')
        self.assertEqual(status,200)
        return key(body)

    def restart(self):
        self.server.shutdown()
        self.server.server_close()
        self.server=make_server(self.path)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(self.server.shutdown)
        self.csrf=re.search(r'name="csrf" value="([^"]+)"',self.request('GET','/')[2]).group(1)

    def test_restart_resume_and_replay(self):
        k=self.preview(101)
        status,_,body=self.post('/commit',key=k)
        self.assertEqual(status,200)
        old=key(body)
        self.restart()
        self.assertIn('100/101',self.request('GET','/import')[2])
        status,_,body=self.post('/import-resume',id=1)
        self.assertEqual(status,200)
        self.assertNotEqual(old,key(body))
        self.assertEqual(self.post('/commit',key=old)[0],409)
        self.assertEqual(self.post('/commit',key=key(body))[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(journal.counts(db,1)['new'],101)
            self.assertEqual(journal.batch(db,1)['status'],'done')

    def test_atomic_failure_after_wish_write(self):
        k=self.preview()
        with closing(open_web_db(self.path)) as db:
            with db:
                db.execute("""CREATE TEMP TRIGGER fail_journal BEFORE UPDATE OF status ON import_entries
                    BEGIN SELECT RAISE(ABORT,'test'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                with journal.transaction(db):
                    journal.apply(db,k,'all',[],scope=self.csrf)
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
            self.assertEqual(journal.counts(db,1)['pending'],3)
        self.assertEqual(self.post('/commit',key=k)[0],200)

    def test_cancel_and_forget_preserve_wishes(self):
        k=self.preview(101)
        self.post('/commit',key=k)
        self.assertEqual(self.post('/import-forget',id=1)[0],400)
        self.assertEqual(self.post('/import-abandon',id=1)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(journal.counts(db,1)['cancelled'],1)
        self.assertEqual(self.post('/import-forget',id=1)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],100)
            self.assertEqual(db.execute('SELECT count(*) FROM import_entries').fetchone()[0],0)

    def test_old_batch_actions_cannot_affect_new_import(self):
        k=self.preview()
        self.post('/commit',key=k)
        self.assertEqual(self.post('/import-forget',id=1)[0],200)
        self.preview()
        self.assertEqual(self.post('/import-abandon',id=1)[0],400)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(journal.batch(db,2)['status'],'open')
            self.assertEqual(journal.counts(db,2)['pending'],3)

    def test_open_limit_no_eviction(self):
        for _ in range(4):
            self.preview()
        status,_,body=self.post('/preview',raw=lines(1),mode='urls',source='List')
        self.assertEqual(status,400)
        self.assertIn('Vier offene Importe',body)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM import_batches').fetchone()[0],4)

    def test_details_and_selected_status(self):
        k=self.preview()
        status,_,body=self.post('/commit-selected',key=k,include=1)
        self.assertEqual(status,200)
        self.assertIn('2 bewusst übersprungen',body)
        detail=self.request('GET','/import-detail?id=1')[2]
        self.assertIn('Übersprungen',detail)
        self.assertIn('Vorhaben #1',detail)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(journal.counts(db,1)['new'],1)

    def test_backup_and_v2_migration(self):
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
            db.execute('DROP TABLE import_entries')
            db.execute('DROP TABLE import_batches')
            db.execute('UPDATE web_schema SET version=2')
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
        old,=self.path.parent.glob('*.pre-migration-*.sqlite')
        with closing(sqlite3.connect(old)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],2)
        self.preview()
        dest=self.path.with_name('copy.sqlite')
        snapshot(self.path,dest)
        with closing(open_web_db(dest)) as db:
            self.assertEqual(journal.counts(db,1)['pending'],3)

    def test_invalid_journal_rejected_by_backup(self):
        self.preview()
        with closing(open_web_db(self.path)) as db,db:
            db.execute('UPDATE import_batches SET offset=1')
        with self.assertRaises(ValueError):
            snapshot(self.path,self.path.with_name('invalid.sqlite'))

    def test_cancelled_suffix_and_target_invariants(self):
        from wish_store import add_wish
        with closing(open_web_db(self.path)) as db:
            first=add_wish(db,'Target')
            second=add_wish(db,'Other')
            rows=[(f'https://shop.example/a/{i}',f'Item {i}','List') for i in range(3)]
            with journal.transaction(db):
                bid=journal.create(db,rows,{'total':3,'duplicates':0,'rejected':0},(first,0))
                journal.cancel(db,bid)
            self.assertEqual(inspect(db),2)
            for sql,args in (
                ("UPDATE import_entries SET status='skipped' WHERE position=2",()),
                ("UPDATE import_entries SET status='existing',wish_id=? WHERE position=0",(second,)),
                ("UPDATE import_entries SET status='new',wish_id=? WHERE position=0",(first,)),
                ("UPDATE import_entries SET status='ambiguous' WHERE position=0",()),
                ("UPDATE import_entries SET position=0.5 WHERE position=0",()),
                ("UPDATE import_batches SET status='done'",()),
            ):
                db.execute('BEGIN')
                try:
                    db.execute(sql,args)
                    with self.assertRaisesRegex(ValueError,'inconsistent import journal'):
                        inspect(db)
                finally:
                    db.rollback()
            self.assertEqual(inspect(db),2)
            with db:
                db.execute("UPDATE import_entries SET status='skipped' WHERE position=2")
        dest=self.path.with_name('invalid-cancel.sqlite')
        with self.assertRaisesRegex(ValueError,'inconsistent import journal'):
            snapshot(self.path,dest)
        self.assertFalse(dest.exists())

    def test_malformed_preview_cannot_authorize_import(self):
        k=self.preview()
        with closing(open_web_db(self.path)) as db:
            for raw in ('[]','{}','[1,2,3]','not json','["a","b","c"]','x'*8000):
                with db:
                    db.execute('UPDATE import_batches SET preview_hashes=?',(raw,))
                before=list(db.iterdump())
                with self.assertRaisesRegex(ValueError,'invalid import preview'):
                    with journal.transaction(db):
                        journal.apply(db,k,'all',[],scope=self.csrf)
                self.assertEqual(list(db.iterdump()),before)
                self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
            self.assertEqual(inspect(db),2)  # transient damage, full backup still possible
        status,_,body=self.post('/import-resume',id=1)
        self.assertEqual(status,200)
        self.assertEqual(self.post('/commit',key=key(body))[0],200)

    def test_cross_page_duplicate_rejected_before_write(self):
        with closing(open_web_db(self.path)) as db:
            rows=[(f'https://shop.example/a/{i}','Title','List') for i in range(100)]
            rows.append(rows[0])
            with journal.transaction(db):
                before=list(db.iterdump())
                with self.assertRaisesRegex(ValueError,'duplicate import row across pages'):
                    journal.create(db,rows,{'total':101,'duplicates':0,'rejected':0},None)
                # Even if caller handles validation failure within its transaction.
                self.assertEqual(list(db.iterdump()),before)
            self.assertEqual(db.execute('SELECT count(*) FROM import_batches').fetchone()[0],0)

    def test_double_confirmation_serialized(self):
        k=self.preview()
        with closing(open_web_db(self.path)) as db:
            with journal.transaction(db):
                self.assertFalse(journal.apply(db,k,'all',[],scope=self.csrf)[2])
            with journal.transaction(db):
                self.assertIsNone(journal.apply(db,k,'all',[],scope=self.csrf)[0])
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],3)

if __name__=='__main__':
    unittest.main(defaultTest='Tests')
