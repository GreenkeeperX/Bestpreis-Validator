"""Purchase planning data, lifecycle, migration and local HTTP tests."""
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch
import test_web_preview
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

    def test_plans_unknown_and_revision(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            planning.set_plan(db,1,0,'2027-01-01','2027-01-31',3,2,1234)
            planning.set_plan(db,1,1,'2027-01-01','2027-01-31',3,2,1234)
            self.assertEqual(planning.planned_rows(db)[0]['total_cents'],3702)
            self.assertEqual(db.execute('SELECT revision,target_cents FROM wishes').fetchone()[0],1)
            with self.assertRaises(ValueError):
                planning.set_plan(db,1,0)
            planning.set_plan(db,1,1,quantity=2)
            self.assertIsNone(planning.planned_rows(db)[0]['total_cents'])
            planning.set_plan(db,1,2,quantity=2,unit=0)
            self.assertEqual(planning.planned_rows(db)[0]['total_cents'],0)
            planning.set_plan(db,1,3)
            self.assertEqual(planning.planned_rows(db),[])

    def test_period_validation_and_lifecycle(self):
        for args in [('2027-02-29',None,None,None,None),(None,'2027-01-01',None,None,None),
                     ('2027-02-01','2027-01-01',None,None,None),(None,None,0,None,None),
                     (None,None,True,None,None),(None,None,None,4,None),(None,None,None,None,-1)]:
            with self.assertRaises(ValueError):
                planning.validate(*args)
        self.add('One')
        self.add('Two')
        self.add('Three')
        self.add('Four')
        with closing(open_web_db(self.path)) as db:
            for wid in range(1,5):
                planning.set_plan(db,wid,0,'2027-01-01','2027-02-01',1,2,100)
            decide(db,[(2,1)],'defer')
            decide(db,[(3,1)],'done')
            decide(db,[(4,1)],'archive')
            self.assertEqual([r['id'] for r in planning.planned_rows(db)],[1])
            self.assertEqual({r['id'] for r in planning.planned_rows(db,include_deferred=True)},{1,2})
            self.assertEqual(len(planning.planned_rows(db,period_start='2027-02-01',period_end='2027-02-01')),1)
            self.assertEqual(planning.planned_rows(db,period_start='2027-02-02'),[])
            self.assertEqual(len(planning.planned_rows(db,period_end='2027-01-01')),1)
            with self.assertRaises(ValueError):
                planning.planned_rows(db,period_start='2027-02-01',period_end='2027-01-01')

    def test_pagination_unknown_and_package(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",[(str(i),) for i in range(60)])
            for wid in range(1,61):
                planning.set_plan(db,wid,0,quantity=1,unit=wid if wid!=1 else None)
            for direction in ('asc','desc'):
                page=planning.planned_rows(db,sort='estimate',direction=direction,offset=50)
                self.assertIsNone(page[-1]['total_cents'])
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('purchase_plans',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(db.execute('SELECT count(*) FROM purchase_plans').fetchone()[0],60)
        data.update(version=4,web_schema=7)
        del data['tables']['purchase_plans']
        del data['tables']['personal_budgets']
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        del data['tables']['purchase_changes']
        del data['tables']['purchase_history']
        data['sequences'].pop('purchase_history',None)
        data['sequences'].pop('personal_budgets',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['purchase_plans'],[])

    def test_migration_and_rollback(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('DROP TABLE purchase_history')
            db.execute('DROP TABLE personal_budgets')
            db.execute('DROP TABLE purchase_plans')
            db.execute('UPDATE web_schema SET version=7')
        with patch('web_schema.init_planning',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],7)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],7)

    def test_http_and_no_alternative_double_count(self):
        self.add('Planned purchase')
        fields=dict(id=1,revision=0,start='2027-01-01',end='2027-01-31',quantity=2,urgency=3,unit='10,50')
        self.assertEqual(self.request('POST','/purchase-plan',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/purchase-plan',**(fields|{'quantity':0}))[0],400)
        self.assertEqual(self.post('/purchase-plan',**fields)[0],303)
        self.assertEqual(self.post('/purchase-plan',**fields)[0],400)
        self.assertEqual(self.post('/alternative',wish_id=1,manufacturer='A',model='A',description='A')[0],303)
        self.assertEqual(self.post('/alternative',wish_id=1,manufacturer='B',model='B',description='B')[0],303)
        status,_,body=self.request('GET','/planning')
        self.assertEqual(status,200)
        self.assertEqual(body.count('Planned purchase'),1)
        self.assertIn('21,00',body)
        self.assertIn('Dringend',body)
        self.assertIn('2027-01-31',body)
        self.assertEqual(self.request('GET','/planning?sort=bad')[0],400)

    def test_cost_summary_months_and_dimensions(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",[(str(i),) for i in range(8)])
            c=org.create(db,'category','Home')
            project=org.create(db,'project','Project')
            for wid,start,end,qty,unit in [(1,'2027-01-01','2027-01-31',2,100),(2,'2027-01-31','2027-02-01',1,300),
                    (3,None,None,1,400),(4,'2027-02-01',None,None,500),(5,'2027-02-01',None,1,0),
                    (6,'2027-01-01',None,1,600),(7,'2027-01-01',None,1,700),(8,'2027-01-01',None,1,800)]:
                planning.set_plan(db,wid,0,start,end,qty,None,unit)
            org.assign(db,1,1,c,project,[])
            org.assign(db,2,1,c,None,[])
            decide(db,[(6,1)],'defer')
            decide(db,[(7,1)],'done')
            decide(db,[(8,1)],'archive')
            result=planning.cost_summary(db)
            self.assertEqual((result['count'],result['known'],result['unknown'],result['known_cents']),(5,4,1,900))
            groups={g['key']:g for g in result['groups']}
            self.assertEqual(groups['2027-01']['known_cents'],200)
            self.assertEqual(groups['flexible']['known_cents'],300)
            self.assertEqual(groups['none']['known_cents'],400)
            self.assertEqual(groups['2027-02']['known_cents'],0)
            self.assertEqual(groups['2027-02']['unknown'],1)
            self.assertEqual(planning.cost_summary(db,include_deferred=True)['known_cents'],1500)
            filtered=planning.cost_summary(db,period_start='2027-02-01',period_end='2027-02-28')
            self.assertEqual((filtered['count'],filtered['known_cents']),(3,300))
            for dimension in ('category','project'):
                grouped=planning.cost_summary(db,group=dimension)
                self.assertEqual(sum(g['known_cents'] or 0 for g in grouped['groups']),900)
                self.assertEqual(sum(g['count'] for g in grouped['groups']),5)
            self.assertEqual(planning.cost_summary(db,intent='must')['known_cents'],None)

    def test_cost_summary_full_scope_and_large_exact_sums(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'must','idea')",[(str(i),) for i in range(10000)])
                db.executemany("INSERT INTO purchase_plans(wish_id,quantity,unit_estimate_cents) VALUES (?,10000,99999999999)",[(i,) for i in range(1,10001)])
            result=planning.cost_summary(db)
            self.assertEqual(result['known_cents'],10000*10000*99999999999)
            self.assertEqual(result['groups'][0]['count'],10000)
            self.assertEqual(planning.cost_summary(db,offset=50)['groups'],[])
            self.assertEqual(planning.cost_summary(db,offset=50)['count'],10000)
            with self.assertRaises(ValueError):
                planning.cost_summary(db,group='tag')

    def test_cost_summary_http_and_filters(self):
        self.add('Cost test')
        self.assertEqual(self.post('/purchase-plan',id=1,revision=0,start='2027-01-01',end='2027-02-01',quantity=2,urgency='',unit='10,50')[0],303)
        status,_,body=self.request('GET','/planning-summary?intent=must')
        self.assertEqual(status,200)
        self.assertIn('Mehrmonatiger Zeitraum',body)
        self.assertIn('21,00',body)
        self.assertIn('Bekannte Teilsumme',body)
        self.assertNotIn('Cost test',self.request('GET','/planning?intent=want')[2])
        self.assertEqual(self.request('GET','/planning-summary?group=evil')[0],400)
        self.assertEqual(self.request('GET','/planning-summary?start=2027-02-02&end=2027-02-01')[0],400)

    def test_page_selection_and_remaining_metrics_for_all_sorts(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",
                               [(('a' if i%2 else 'B')+f'{i:02}',) for i in range(62)])
            expected={}
            for wid in range(1,63):
                qty=None if wid%7==0 else 3
                unit=None if wid%5==0 else 100+wid
                planning.set_plan(db,wid,0,quantity=qty,unit=unit,urgency=2)
                count=wid%5
                if count:
                    pid=history.record(db,wid,1,'2020-01-01',count,100)
                    if wid%3==0:
                        history.correct(db,pid,0,voided=1)
                        count=0
                remaining=None if qty is None else max(0,qty-count)
                expected[wid]=(count,remaining,0 if remaining==0 else None if remaining is None or unit is None else remaining*unit)
            before=list(db.iterdump())
            for sort in ('date','title','quantity','urgency','estimate','remaining','bought'):
                for direction in ('asc','desc'):
                    kwargs=dict(sort=sort,direction=direction)
                    first=planning.planned_rows(db,**kwargs)
                    second=planning.planned_rows(db,**kwargs,offset=50)
                    rows=first[:50]+second
                    self.assertEqual(len({r['id'] for r in rows}),62)
                    self.assertTrue(all((r['bought_quantity'],r['remaining_quantity'],r['remaining_cents'])==expected[r['id']] for r in rows))
                    field={'date':'planned_start','title':'title','quantity':'quantity','urgency':'urgency','estimate':'remaining_cents','remaining':'remaining_quantity','bought':'bought_quantity'}[sort]
                    ids=sorted(rows,key=lambda r:r['id'],reverse=True)
                    known=[r for r in ids if r[field] is not None]
                    known.sort(key=lambda r:r[field].lower() if sort=='title' else r[field],reverse=direction=='desc')
                    self.assertEqual([r['id'] for r in rows],[r['id'] for r in known+[r for r in ids if r[field] is None]])
            self.assertEqual(list(db.iterdump()),before)

    def test_remaining_cost_summary_and_sort(self):
        self.add('Partial')
        self.add('Fulfilled')
        self.add('Unknown')
        with closing(open_web_db(self.path)) as db:
            for wid,qty,unit in [(1,3,100),(2,1,None),(3,None,200)]:
                planning.set_plan(db,wid,0,quantity=qty,unit=unit)
            history.record(db,1,1,'2020-01-01',1,80)
            history.record(db,2,1,'2020-01-01',2,100)
            history.record(db,3,1,'2020-01-01',1,90)
            rows=planning.planned_rows(db,sort='remaining',direction='asc')
            self.assertEqual([r['id'] for r in rows],[2,1,3])
            self.assertEqual((rows[0]['remaining_quantity'],rows[0]['remaining_cents']),(0,0))
            self.assertEqual((rows[1]['total_cents'],rows[1]['remaining_cents']),(300,200))
            self.assertIsNone(rows[2]['remaining_quantity'])
            totals=planning.cost_summary(db)
            self.assertEqual((totals['count'],totals['known_cents'],totals['unknown']),(2,200,1))

if __name__=='__main__':
    unittest.main()
