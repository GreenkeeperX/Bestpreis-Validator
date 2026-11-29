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

    def test_corrections_invalidate_wish_and_rollback_atomically(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            planning.set_plan(db,1,0,quantity=3,unit=1000)
            pid=history.record(db,1,1,'2020-01-01',1,800)
            def rev():
                return db.execute('SELECT revision FROM wishes WHERE id=1').fetchone()[0]
            self.assertEqual(rev(),2)
            history.correct(db,pid,0,cashback=0)
            self.assertEqual(rev(),2)
            history.correct(db,pid,0,cashback=100)
            self.assertEqual(rev(),3)
            with self.assertRaises(ValueError):
                planning.set_plan(db,1,2,quantity=4,unit=1000)
            with self.assertRaises(ValueError):
                history.correct(db,pid,0,voided=1)
            history.correct(db,pid,1,voided=1)
            self.assertEqual(rev(),4)
            self.assertEqual(planning.planned_rows(db)[0]['remaining_quantity'],3)
            with self.assertRaises(ValueError):
                decide(db,[(1,3)],'archive')
            db.execute("""CREATE TEMP TRIGGER fail_wish BEFORE UPDATE ON wishes
                BEGIN SELECT RAISE(ABORT,'test'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                history.correct(db,pid,2,voided=0)
            self.assertEqual(rev(),4)
            self.assertEqual(tuple(db.execute('SELECT revision,voided FROM purchase_history').fetchone()),(2,1))
            db.execute('DROP TRIGGER fail_wish')
            history.correct(db,pid,2,voided=0)
            self.assertEqual(rev(),5)
            self.assertEqual(planning.planned_rows(db)[0]['remaining_quantity'],2)
            self.assertIsNone(db.execute('SELECT * FROM wish_lifecycle').fetchone())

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
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        del data['tables']['purchase_changes']
        del data['tables']['purchase_history']
        data['sequences'].pop('purchase_history',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['purchase_history'],[])

    def test_migration_and_rollback(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('DROP TABLE purchase_history')
            db.execute('UPDATE web_schema SET version=9')
        with patch('web_schema.init_history',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],9)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],9)

    def test_audit_roundtrip_and_atomic_rollback(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            pid=history.record(db,1,0,'2020-01-01',2,1000)
            history.correct(db,pid,0,cashback=100)
            history.correct(db,pid,1,cashback=100)
            history.correct(db,pid,1,voided=1)
            history.correct(db,pid,2,voided=0)
            booking,events,unlogged=history.changes(db,pid)
            self.assertEqual(unlogged,0)
            self.assertEqual([tuple(r)[1:6] for r in reversed(events)],[(1,0,100,0,0),(2,100,100,0,1),(3,100,100,1,0)])
            self.assertEqual(history.totals(db)['net'],900)
            db.execute("""CREATE TEMP TRIGGER fail_change BEFORE INSERT ON purchase_changes
                BEGIN SELECT RAISE(ABORT,'test'); END""")
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                history.correct(db,pid,3,cashback=200)
            self.assertEqual(list(db.iterdump()),before)
            db.execute('DROP TRIGGER fail_change')
            self.assertEqual(inspect(db),2)
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('purchase_changes',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('audit-copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(len(history.changes(db,pid)[1]),3)
            self.assertEqual(history.totals(db)['net'],900)
            with db:
                db.execute('UPDATE purchase_changes SET old_cashback=99 WHERE purchase_id=? AND revision_after=2',(pid,))
            with self.assertRaisesRegex(ValueError,'discontinuous'):
                inspect(db)
        status,_,body=self.request('GET','/purchase-changes?id='+str(pid))
        self.assertEqual(status,200)
        self.assertIn('Revision 3',body)
        self.assertIn('Storniert',body)
        self.assertIn('Änderungshistorie',self.request('GET','/purchase-history')[2])

    def test_v10_migration_and_v7_package_preserve_unlogged_prefix(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            pid=history.record(db,1,0,'2020-01-01',1,500)
            history.correct(db,pid,0,cashback=50)
            data=packages.decode(packages.export(db,'personal'),'personal')
        data.update(version=7,web_schema=10)
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        del data['tables']['purchase_changes']
        old=packages.decode(packages.encode(data),'personal')
        self.assertEqual(old['tables']['purchase_changes'],[])
        with closing(open_web_db(self.path.with_name('old-package.sqlite'))) as db:
            packages.insert_personal(db,old)
            self.assertEqual(history.changes(db,pid)[2],1)
            history.correct(db,pid,1,cashback=75)
            self.assertEqual(history.changes(db,pid)[2],1)
            self.assertEqual(inspect(db),2)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('UPDATE web_schema SET version=10')
        with patch('web_schema.init_purchase_changes',side_effect=RuntimeError('simulated')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],10)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(history.changes(db,pid)[2],1)
            history.correct(db,pid,1,voided=1)
            self.assertEqual(history.changes(db,pid)[2],1)
            self.assertEqual(inspect(db),2)
        self.assertIn('Altbestand',self.request('GET','/purchase-changes?id='+str(pid))[2])

    def test_replacement_chain_totals_snapshot_and_restore(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            planning.set_plan(db,1,0,quantity=5,unit=1000)
            pid=history.record(db,1,1,'2020-01-01',1,900,'Shop')
            planning.set_plan(db,1,2,quantity=5,unit=700)
            new=history.replace_purchase(db,pid,0,'2020-01-02',2,1800,'Correct',100,100,'Wrong quantity')
            self.assertEqual(history.totals(db),dict(count=1,paid=1800,cashback=100,net=1700,comparable=1,delta=-300))
            self.assertEqual(planning.planned_rows(db)[0]['remaining_quantity'],3)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],4)
            self.assertEqual(db.execute('SELECT planned_unit_cents FROM purchase_history WHERE id=?',(new,)).fetchone()[0],1000)
            with self.assertRaises(ValueError):
                history.correct(db,pid,1,voided=0)
            newer=history.replace_purchase(db,new,0,'2020-01-03',3,2700,'Correct',100,0,'Wrong date and quantity')
            with self.assertRaises(ValueError):
                history.correct(db,pid,1,voided=0)
            history.correct(db,newer,0,voided=1)
            history.correct(db,pid,1,voided=0)
            self.assertEqual(history.totals(db)['paid'],900)
            with self.assertRaises(ValueError):
                history.correct(db,new,1,voided=0)
            with self.assertRaises(ValueError):
                history.replace_purchase(db,pid,2,'2020-01-01',1,1000,'Shop',None,0,'Already has successor')
            self.assertEqual(inspect(db),2)
            history.correct(db,pid,2,voided=1)
            history.correct(db,newer,1,voided=0)
            self.assertEqual(history.totals(db)['paid'],2700)

    def test_replacement_atomicity_package_and_migration(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            pid=history.record(db,1,0,'2020-01-01',1,900)
            db.execute("""CREATE TEMP TRIGGER fail_replacement BEFORE INSERT ON purchase_replacements
                BEGIN SELECT RAISE(ABORT,'test'); END""")
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                history.replace_purchase(db,pid,0,'2020-01-01',1,800,'',None,0,'Wrong price')
            self.assertEqual(list(db.iterdump()),before)
            db.execute('DROP TRIGGER fail_replacement')
            new=history.replace_purchase(db,pid,0,'2020-01-01',1,800,'',None,0,'Wrong price')
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('purchase_replacements',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('replacement-copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(history.totals(db)['paid'],800)
            self.assertEqual(history.replacement_links(db,pid)[0]['replacement_id'],new)
            with db:
                db.execute('UPDATE purchase_replacements SET original_revision=2 WHERE original_id=?',(pid,))
            with self.assertRaisesRegex(ValueError,'invalid purchase replacement history'):
                inspect(db)
        data.update(version=10,web_schema=13)
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        old=packages.decode(packages.encode(data),'personal')
        self.assertEqual(old['tables']['purchase_replacements'],[])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('UPDATE web_schema SET version=13')
        with patch('web_schema.init_purchase_replacements',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],13)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(history.totals(db)['paid'],800)

    def test_http_replacement(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            pid=history.record(db,1,0,'2020-01-01',1,900)
        fields=dict(id=pid,revision=0,day='2020-01-02',quantity=2,paid='8',merchant='Shop',discount='',cashback='0',reason='<wrong>')
        self.assertEqual(self.request('POST','/purchase-replace',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/purchase-replace',**fields)[0],400)
        self.assertEqual(self.post('/purchase-replace',**fields,confirm=1)[0],303)
        self.assertEqual(self.post('/purchase-replace',**fields,confirm=1)[0],400)
        body=self.request('GET','/purchase-changes?id='+str(pid))[2]
        self.assertIn('Ersatzbuchung #2',body)
        self.assertIn('&lt;wrong&gt;',body)
        self.assertEqual(self.post('/purchase-void',id=pid,revision=1,voided=0,confirm=1)[0],400)

    def test_history_http_record_correct_void(self):
        self.add('Purchase test')
        self.assertEqual(self.post('/purchase-plan',id=1,revision=0,start='',end='',quantity=3,urgency='',unit='10')[0],303)
        fields=dict(id=1,revision=1,day='2020-01-01',quantity=2,paid='18',merchant='<Shop>',discount='2',cashback='1')
        self.assertEqual(self.request('POST','/purchase-record',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/purchase-record',**fields)[0],303)
        self.assertEqual(self.post('/purchase-record',**fields)[0],400)
        status,_,body=self.request('GET','/purchase-history')
        self.assertEqual(status,200)
        self.assertIn('&lt;Shop&gt;',body)
        self.assertIn('17,00',body)
        self.assertIn('−3,00',body)
        self.assertEqual(self.post('/purchase-cashback',id=1,revision=0,amount='2')[0],303)
        self.assertEqual(self.post('/purchase-cashback',id=1,revision=0,amount='3')[0],400)
        self.assertEqual(self.post('/purchase-void',id=1,revision=1,voided=1)[0],400)
        self.assertEqual(self.post('/purchase-void',id=1,revision=1,voided=1,confirm=1)[0],303)
        self.assertNotIn('Purchase test',self.request('GET','/purchase-history')[2])
        self.assertIn('Storniert',self.request('GET','/purchase-history?voided=1')[2])
        self.assertEqual(self.post('/purchase-void',id=1,revision=2,voided=0,confirm=1)[0],303)
        self.assertIn('Purchase test',self.request('GET','/purchase-history')[2])
        self.assertIn('Purchase test',self.request('GET','/planning')[2])
        self.assertEqual(self.request('GET','/purchase-history?sort=bad')[0],400)

if __name__=='__main__':
    unittest.main()
