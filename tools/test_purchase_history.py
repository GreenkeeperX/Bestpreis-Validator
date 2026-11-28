"""Purchase history, snapshots, corrections and migration."""
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch
import test_web_preview
import purchase_history as history
import purchase_planning as planning
import data_packages as packages
from web_schema import open_web_db
from backup_db import inspect
from wish_lifecycle import decide

class Tests(unittest.TestCase):
    setUp=test_web_preview.Tests.setUp
    request=test_web_preview.Tests.request
    post=test_web_preview.Tests.post
    add=test_web_preview.Tests.add

    def test_record_snapshot_and_lifecycle(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            planning.set_plan(db,1,0,quantity=3,unit=1000)
            pid=history.record(db,1,1,'2020-01-01',2,1800,'Shop',200,100)
            with self.assertRaises(ValueError):
                history.record(db,1,1,'2020-01-01',1,100)
            planning.set_plan(db,1,2,quantity=3,unit=500)
            history.record(db,1,3,'2020-01-02',1,600)
            decide(db,[(1,4)],'archive')
            rows=history.rows(db)
            self.assertEqual((rows[1]['estimate_cents'],rows[1]['net_cents'],rows[1]['delta_cents']),(2000,1700,-300))
            self.assertEqual((rows[0]['estimate_cents'],rows[0]['delta_cents']),(500,100))
            self.assertEqual(history.totals(db),dict(count=2,paid=2400,cashback=100,net=2300,comparable=2,delta=-200))
            history.correct(db,pid,0,cashback=200)
            with self.assertRaises(ValueError):
                history.correct(db,pid,0,voided=1)
            history.correct(db,pid,1,voided=1)
            self.assertEqual(history.totals(db)['count'],1)
            self.assertEqual(len(history.rows(db,include_voided=True)),2)
            history.correct(db,pid,2,voided=0)
            self.assertEqual(history.totals(db)['net'],2200)

    def test_invalid_and_unknown(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            for day,qty,paid,refund in [('2020-02-30',1,1,0),('9999-01-01',1,1,0),('2020-01-01',0,1,0),('2020-01-01',1,None,0),('2020-01-01',1,1,2)]:
                with self.assertRaises(ValueError):
                    history.record(db,1,0,day,qty,paid,cashback=refund)
            pid=history.record(db,1,0,'2020-01-01',1,0)
            self.assertIsNone(history.rows(db)[0]['delta_cents'])
            self.assertIsNone(history.totals(db)['delta'])
            with self.assertRaises(ValueError):
                history.correct(db,pid,0,cashback=1)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],1)
            self.assertIsNone(db.execute('SELECT * FROM wish_lifecycle').fetchone())

    def test_package_and_old_format(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            history.record(db,1,0,'2020-01-01',1,250)
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('purchase_history',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(history.totals(db)['paid'],250)
        data.update(version=6,web_schema=9)
        del data['tables']['purchase_history']
        data['sequences'].pop('purchase_history',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['purchase_history'],[])

    def test_migration_and_rollback(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE purchase_history')
            db.execute('UPDATE web_schema SET version=9')
        with patch('web_schema.init_history',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],9)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],10)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],9)

if __name__=='__main__':
    unittest.main()
