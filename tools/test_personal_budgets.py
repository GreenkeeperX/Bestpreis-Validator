"""Budget persistence, comparisons and compatibility."""
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch
import test_web_preview
import personal_budgets as budgets
import purchase_planning as planning
import purchase_history as history
import organization as org
import data_packages as packages
from web_schema import open_web_db
from backup_db import inspect
from wish_lifecycle import decide


class Tests(unittest.TestCase):
    setUp=test_web_preview.Tests.setUp
    request=test_web_preview.Tests.request
    post=test_web_preview.Tests.post
    add=test_web_preview.Tests.add

    def test_budget_crud_and_limits(self):
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Home')
            bid=budgets.create(db,'category',str(c),0)
            budgets.update(db,bid,0,0)
            self.assertEqual(db.execute('SELECT revision FROM personal_budgets').fetchone()[0],0)
            budgets.update(db,bid,0,1234)
            with self.assertRaises(ValueError):
                budgets.remove(db,bid,0)
            with self.assertRaises(sqlite3.IntegrityError):
                budgets.create(db,'category',str(c),1)
            for kind,key,amount in [('month','2027-13',0),('month','2027-1',1),('project',str(c),1),('month','2027-01',True),('month','2027-01',-1)]:
                with self.assertRaises(ValueError):
                    budgets.create(db,kind,key,amount)
            org.rename(db,c,0,'Renamed')
            self.assertEqual(budgets.comparison(db,'category')['budgets'][0]['label'],'Renamed')
            budgets.remove(db,bid,1)
            self.assertGreater(budgets.create(db,'category',str(c),1),bid)

    def test_month_comparison_unknown_and_flexible(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",[(str(i),) for i in range(7)])
            for wid,start,end,qty,unit in [(1,'2027-01-01',None,2,100),(2,'2027-01-31','2027-02-01',1,300),
                    (3,'2027-01-01',None,None,400),(4,None,None,1,50),(5,'2027-02-01',None,1,0),
                    (6,'2027-01-01',None,1,400),(7,'2027-02-01',None,1,800)]:
                planning.set_plan(db,wid,0,start,end,qty,None,unit)
            decide(db,[(6,1)],'defer')
            decide(db,[(7,1)],'done')
            budgets.create(db,'month','2027-01',150)
            budgets.create(db,'month','2027-02',500)
            result=budgets.comparison(db,'month')
            jan,feb=result['budgets']
            self.assertEqual((jan['known_cents'],jan['unknown'],jan['remaining_known'],jan['status']),(200,1,-50,'exceeded'))
            self.assertEqual((feb['known_cents'],feb['flexible_cents'],feb['status']),(0,300,'incomplete'))
            self.assertEqual(jan['flexible_cents'],300)
            self.assertEqual(result['undated']['count'],1)
            self.assertEqual(budgets.comparison(db,'month',include_deferred=True)['budgets'][0]['known_cents'],600)

    def test_dimension_and_package(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Category')
            p=org.create(db,'project','Project')
            org.assign(db,1,0,c,p,[])
            planning.set_plan(db,1,1,quantity=1,unit=250)
            for kind,lid in [('category',c),('project',p)]:
                budgets.create(db,kind,str(lid),300)
                row=budgets.comparison(db,kind)['budgets'][0]
                self.assertEqual((row['known_cents'],row['remaining_known'],row['status']),(250,50,'within_known'))
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('personal_budgets',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(budgets.comparison(db,'category')['budgets'][0]['budget_cents'],300)
        data.update(version=5,web_schema=8)
        del data['tables']['personal_budgets']
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        del data['tables']['purchase_changes']
        del data['tables']['purchase_history']
        data['sequences'].pop('purchase_history',None)
        data['sequences'].pop('personal_budgets',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['personal_budgets'],[])

    def test_migration_rollback(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('DROP TABLE purchase_history')
            db.execute('DROP TABLE personal_budgets')
            db.execute('UPDATE web_schema SET version=8')
        with patch('web_schema.init_budgets',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],8)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],8)

    def test_budget_http_create_update_delete(self):
        self.add('Budget test')
        self.assertEqual(self.post('/purchase-plan',id=1,revision=0,start='2027-01-01',end='',quantity=2,urgency='',unit='60')[0],303)
        fields=dict(kind='month',deferred='0',scope_key='2027-01',amount='100')
        self.assertEqual(self.request('POST','/budget-create',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/budget-create',**(fields|{'amount':''}))[0],400)
        self.assertEqual(self.post('/budget-create',**fields)[0],303)
        self.assertEqual(self.post('/budget-create',**fields)[0],400)
        status,_,body=self.request('GET','/budgets')
        self.assertEqual(status,200)
        self.assertIn('Bekannte Gesamtausgaben überschreiten Budget',body)
        self.assertIn('120,00',body)
        self.assertIn('−20,00',body)
        change=dict(id=1,revision=0,kind='month',deferred=0,amount='150')
        self.assertEqual(self.post('/budget-update',**change)[0],303)
        self.assertEqual(self.post('/budget-update',**change)[0],400)
        self.assertIn('Bekannte Gesamtausgaben innerhalb der Grenze',self.request('GET','/budgets')[2])
        self.assertEqual(self.post('/budget-delete',id=1,revision=1,kind='month')[0],400)
        self.assertEqual(self.post('/budget-delete',id=1,revision=1,kind='month',confirm=1)[0],303)
        self.assertIn('Keine Budgetgrenzen',self.request('GET','/budgets')[2])
        self.assertIn('Budget test',self.request('GET','/planning')[2])
        self.assertEqual(self.request('GET','/budgets?kind=evil')[0],400)

    def test_actuals_and_remaining_across_months(self):
        self.add('Partial')
        self.add('Archived actual')
        self.add('Unknown quantity')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Home')
            org.assign(db,1,0,c,None,[])
            planning.set_plan(db,1,1,'2026-11-01',None,3,None,1000)
            first=history.record(db,1,2,'2026-10-01',1,800,cashback=100)
            history.record(db,1,3,'2026-11-01',1,900)
            org.assign(db,2,0,c,None,[])
            history.record(db,2,1,'2026-11-02',1,500)
            decide(db,[(2,2)],'archive')
            planning.set_plan(db,3,0,'2026-11-01',None,None,None,100)
            budgets.create(db,'month','2026-10',1000)
            budgets.create(db,'month','2026-11',3000)
            budgets.create(db,'category',str(c),4000)
            octrow,nov=budgets.comparison(db,'month')['budgets']
            self.assertEqual((octrow['actual_net_cents'],octrow['known_cents'],octrow['remaining_known']),(700,0,300))
            self.assertEqual((nov['actual_net_cents'],nov['known_cents'],nov['expected_known_cents'],nov['remaining_known'],nov['unknown'],nov['status']),(1400,1000,2400,600,1,'incomplete'))
            cat=budgets.comparison(db,'category')['budgets'][0]
            self.assertEqual((cat['actual_net_cents'],cat['known_cents'],cat['expected_known_cents']),(2100,1000,3100))
            history.correct(db,first,0,voided=1)
            nov=budgets.comparison(db,'month')['budgets'][1]
            self.assertEqual(nov['known_cents'],2000)
            self.assertEqual(nov['status'],'exceeded')
            history.correct(db,first,1,voided=0)
            history.record(db,1,6,'2026-11-03',2,1000)
            nov=budgets.comparison(db,'month')['budgets'][1]
            self.assertEqual((nov['actual_net_cents'],nov['count'],nov['known_cents']),(2400,1,None))
            self.assertEqual(next(r for r in planning.planned_rows(db) if r['id']==1)['remaining_quantity'],0)

    def test_integrated_budget_http(self):
        self.add('Partial HTTP')
        self.assertEqual(self.post('/purchase-plan',id=1,revision=0,start='2020-01-01',end='',quantity=3,urgency='',unit='10')[0],303)
        self.assertEqual(self.post('/purchase-record',id=1,revision=1,day='2020-01-01',quantity=1,paid='8',merchant='',discount='',cashback='1')[0],303)
        self.assertEqual(self.post('/budget-create',kind='month',scope_key='2020-01',amount='40')[0],303)
        body=self.request('GET','/budgets')[2]
        self.assertIn('Tatsächliche Nettokosten: 7,00',body)
        self.assertIn('Bekannte Restplanung: 20,00',body)
        self.assertIn('Erwartete bekannte Gesamtausgaben: 27,00',body)
        self.assertIn('Rechnerischer Rest: 13,00',body)
        self.assertIn('Geschätzte Restkosten',self.request('GET','/planning')[2])
        self.assertIn('Restmenge: 2',self.request('GET','/wish?id=1')[2])
        self.assertIn('20,00',self.request('GET','/planning-summary')[2])

if __name__=='__main__':
    unittest.main()
