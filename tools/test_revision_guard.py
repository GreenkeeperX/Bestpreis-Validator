"""Boundary and atomicity regressions for every revision-bearing table."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from backup_db import inspect
from revision_guard import MAX_REVISION
from web_schema import open_web_db
from store_v2 import update_wish
from wish_lifecycle import decide
from source_links import import_rows
from source_corrections import remove, restore
import data_packages as packages
import organization as org
import personal_budgets as budgets
import purchase_history as history
import purchase_planning as planning
import saved_views as views


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db=open_web_db(Path(tmp.name)/'test.sqlite')
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("INSERT INTO wishes(title,intent,research) VALUES ('First','must','idea')")
            self.db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Second','must','idea')")

    def rev(self,table,ident,value):
        with self.db:
            self.db.execute(f'UPDATE {table} SET revision=? WHERE id=?',(value,ident))

    def unchanged(self,action):
        before=list(self.db.iterdump())
        with self.assertRaises(sqlite3.IntegrityError):
            action()
        self.assertFalse(self.db.in_transaction)
        self.assertEqual(list(self.db.iterdump()),before)

    def test_wish_limit_and_bulk_atomicity(self):
        db=self.db
        self.rev('wishes',2,MAX_REVISION-1)
        update_wish(db,2,MAX_REVISION-1,title='Last edit',intent='must',research='idea')
        self.assertEqual(tuple(db.execute('SELECT revision,typeof(revision) FROM wishes WHERE id=2').fetchone()),(MAX_REVISION,'integer'))
        self.unchanged(lambda: update_wish(db,2,MAX_REVISION,title='Blocked',intent='must',research='idea'))
        self.unchanged(lambda: decide(db,[(1,0),(2,MAX_REVISION)],'archive'))
        self.unchanged(lambda: planning.set_plan(db,2,MAX_REVISION,quantity=2,unit=100))
        self.unchanged(lambda: history.record(db,2,MAX_REVISION,'2020-01-01',1,100))
        self.assertEqual(inspect(db),2)
        data=packages.decode(packages.export(db,'personal'),'personal')
        self.assertEqual(data['tables']['wishes'][1][-1],MAX_REVISION)

    def test_other_revision_tables_and_purchase_rollback(self):
        db=self.db
        lid=org.create(db,'category','Home')
        vid=views.save(db,'Mine',views.DEFAULT)
        bid=budgets.create(db,'month','2027-01',100)
        pid=history.record(db,1,0,'2020-01-01',1,100)
        for table,ident,action in (
            ('organization_labels',lid,lambda: org.rename(db,lid,MAX_REVISION,'Other')),
            ('saved_views',vid,lambda: views.update(db,vid,MAX_REVISION,'Other',views.DEFAULT)),
            ('personal_budgets',bid,lambda: budgets.update(db,bid,MAX_REVISION,200)),
            ('purchase_history',pid,lambda: history.correct(db,pid,MAX_REVISION,cashback=10)),
        ):
            self.rev(table,ident,MAX_REVISION)
            with self.subTest(table=table):
                self.unchanged(action)
        self.rev('purchase_history',pid,0)
        self.rev('wishes',1,MAX_REVISION)
        self.unchanged(lambda: history.correct(db,pid,0,cashback=10))
        # A true no-op does not consume a revision.
        history.correct(db,pid,0,cashback=0)
        self.assertEqual(db.execute('SELECT revision FROM purchase_history').fetchone()[0],0)

    def test_source_correction_and_import_rollback(self):
        db=self.db
        url='https://shop.example/a'
        import_rows(db,[(url,'First','List')],target=(1,0))
        self.rev('wishes',1,MAX_REVISION)
        self.unchanged(lambda: remove(db,1,MAX_REVISION,url,'List'))
        self.unchanged(lambda: import_rows(db,[(url,'First','Other')],target=(1,MAX_REVISION)))
        self.rev('wishes',1,1)
        event=remove(db,1,1,url,'List')
        self.rev('wishes',1,MAX_REVISION)
        self.unchanged(lambda: restore(db,1,MAX_REVISION,event))

    def test_remaining_mutator_id_and_revision_bounds(self):
        import review_reminders as reminders
        db=self.db
        pid=history.record(db,1,0,'2020-01-01',1,100)
        for ident,rev in ((2**63,0),(1,2**63),(True,0),(1,False)):
            before=list(db.iterdump())
            for action in (
                lambda: history.record(db,ident,rev,'2020-01-01',1,100),
                lambda: history.correct(db,ident,rev,cashback=1),
                lambda: history.replace_purchase(db,ident,rev,'2020-01-01',1,101,'',None,0,'Correction'),
                lambda: planning.set_plan(db,ident,rev,quantity=1),
                lambda: reminders.set_reminder(db,ident,rev,'2027-01-01')):
                with self.assertRaises(ValueError):
                    action()
                self.assertEqual(list(db.iterdump()),before)
        self.assertEqual(pid,1)

    def test_preexisting_invalid_revision_fails_inspection(self):
        self.rev('wishes',1,MAX_REVISION)
        with self.db:
            self.db.execute('UPDATE wishes SET revision=revision+1 WHERE id=1')
        self.assertEqual(self.db.execute('SELECT typeof(revision) FROM wishes WHERE id=1').fetchone()[0],'real')
        with self.assertRaisesRegex(ValueError,'invalid revision'):
            inspect(self.db)


if __name__=='__main__':
    unittest.main()
