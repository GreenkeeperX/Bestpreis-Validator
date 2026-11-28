"""Lifecycle, sorting, bulk decisions and backup regression tests."""
import sqlite3
import time
import unittest
from contextlib import closing

import test_web_preview
from backup_db import snapshot
from manual_prices import add_alternative,add_offer,record,reached_targets
from web_preview import open_web_db,import_rows
from wish_lifecycle import decide,list_wishes,set_priority

Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    def post(self,path,**fields):
        if not any(isinstance(v,list) for v in fields.values()):
            return Base.post(self,path,**fields)
        import http.client
        from urllib.parse import urlencode
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            c.request('POST',path,urlencode({'csrf':self.csrf,**fields},doseq=True),{'Content-Type':'application/x-www-form-urlencoded'})
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()
    add=Base.add

    def test_existing_data(self):
        from store_v2 import connect
        old=self.path.with_name('old.sqlite')
        with closing(connect(old)) as db:
            with db:
                db.execute("INSERT INTO wishes(title,intent,research,notes,archived) VALUES ('Old','must','idea','Keep',1)")
        with closing(open_web_db(old)) as db:
            rows=list_wishes(db,archived=True)
            self.assertEqual((rows[0]['notes'],rows[0]['lifecycle'],rows[0]['archived']),('Keep','active',1))
            self.assertIsNone(rows[0]['reviewed_at'])

    def test_decisions_and_import(self):
        with closing(open_web_db(self.path)) as db:
            rows=[('https://shop.example/item','Old','Test')]
            import_rows(db,rows)
            decide(db,[(1,0)],'discard',now=100)
            self.assertEqual(import_rows(db,rows),(0,1))
            self.assertEqual(list_wishes(db),[])
            self.assertEqual(list_wishes(db,archived=True)[0]['lifecycle'],'discarded')
            decide(db,[(1,1)],'restore',now=200)
            self.assertEqual(list_wishes(db)[0]['reviewed_at'],200)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_decisions').fetchone()[0],2)

    def test_atomic_batch(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','A','Test'),('https://shop.example/b','B','Test')])
            with self.assertRaises(ValueError):
                decide(db,[(1,0),(2,99)],'archive')
            self.assertEqual(len(list_wishes(db)),2)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_decisions').fetchone()[0],0)
            decide(db,[(1,0),(2,0)],'archive')
            self.assertEqual(len(list_wishes(db,archived=True)),2)

    def test_review_and_priority(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','A','Test')])
            self.assertEqual(len(list_wishes(db,review=True,now=100)),1)
            set_priority(db,1,0,3)
            decide(db,[(1,1)],'keep',now=100)
            self.assertEqual(list_wishes(db,review=True,now=100),[])
            self.assertEqual(len(list_wishes(db,review=True,now=100+181*86400)),1)
            self.assertEqual(list_wishes(db)[0]['priority'],3)

    def test_sort_before_page(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research,target_cents) VALUES (?,'must','idea',?)",[(f'Item {i:03}',i if i!=1 else None) for i in range(60)])
            a=list_wishes(db,sort='target',direction='asc')
            b=list_wishes(db,sort='target',direction='asc',offset=50)
            self.assertEqual(a[0]['target_cents'],0)
            self.assertEqual(b[-1]['target_cents'],None)
            self.assertEqual(list_wishes(db,sort='target',direction='desc')[0]['target_cents'],59)
            self.assertIsNone(list_wishes(db,sort='target',direction='desc',offset=50)[-1]['target_cents'])
            with self.assertRaises(ValueError):
                list_wishes(db,sort='w.id;DROP TABLE wishes')

    def test_page_price_sort_and_filtered_groups(self):
        import organization as org
        from manual_prices import change_observation,change_offer_state
        now=100000
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",
                               [(f'Item {i:03}',) for i in range(62)])
            group=org.create(db,'category','A')
            for wid in range(1,61):
                org.assign(db,wid,0,group,None,[])
            for wid,price in ((1,100),(2,200),(3,200),(61,50),(62,300)):
                vid=add_alternative(db,wid,'Brand',f'Model {wid}','Standard')
                oid=add_offer(db,wid,vid,'Shop',f'https://shop.example/{wid}','new')
                record(db,wid,oid,price,0,'in_stock',False,now)
                if wid==2:
                    bad=record(db,wid,oid,1,0,'in_stock',False,now)
                    change_observation(db,wid,bad,0,True,'Wrong')
                if wid==62:
                    change_offer_state(db,wid,oid,0,'paused','Pause')
            before=list(db.iterdump())
            for direction,expected in [('asc',[61,1,3,2]),('desc',[3,2,1,61])]:
                rows=list_wishes(db,organization=True,sort='price',direction=direction,now=now)
                self.assertEqual([r['id'] for r in rows[:4]],expected)
                self.assertIsNone(rows[4]['current_price'])
                self.assertEqual([r['id'] for r in rows[4:]],sorted([r['id'] for r in rows[4:]],reverse=True))
            args=dict(organization=True,group_by='category',sort='price',direction='asc',now=now)
            first=list_wishes(db,**args)
            second=list_wishes(db,**args,offset=50)
            self.assertEqual([r['id'] for r in first[:3]],[1,3,2])
            self.assertTrue(all(r['group_count']==60 for r in first))
            self.assertEqual([r['id'] for r in second[-2:]],[61,62])
            self.assertTrue(all(r['group_count']==2 for r in second[-2:]))
            for sort in ('id','title','category','target','priority'):
                rows=list_wishes(db,organization=True,sort=sort,now=now)
                expected_prices={1:100,2:200,3:200,61:50}
                self.assertTrue(all(r['current_price']==expected_prices.get(r['id']) for r in rows))
            self.assertEqual(list(db.iterdump()),before)

    def test_price_and_now_exclusion(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','A','Test')])
            with db:
                db.execute('UPDATE wishes SET target_cents=1000')
            v=add_alternative(db,1,'Brand','Model','Variant')
            o=add_offer(db,1,v,'Shop','https://shop.example/o','new')
            record(db,1,o,500,100,'in_stock',False,100)
            self.assertEqual(list_wishes(db,sort='price',now=100)[0]['current_price'],600)
            self.assertEqual(len(reached_targets(db,100)),1)
            decide(db,[(1,0)],'defer',now=100)
            self.assertEqual(reached_targets(db,100),[])
            self.assertEqual(list_wishes(db),[])
            decide(db,[(1,1)],'restore',now=200)
            self.assertEqual(len(reached_targets(db,200)),1)

    def test_http_bulk_and_links(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','A','Test'),('https://shop.example/b','B','Test')])
        body=self.request('GET','/?sort=title&dir=asc')[2]
        self.assertIn('aria-sort="ascending"',body)
        self.assertIn('href="https://shop.example/a"',body)
        self.assertIn('name="selection"',body)
        self.assertEqual(self.post('/bulk',action='discard',selection=['1:0','2:0'])[0],303)
        self.assertIn('Keine Einträge',self.request('GET','/')[2])
        self.assertIn('Verworfen',self.request('GET','/?archived=1')[2])
        self.assertEqual(self.post('/decision',id=1,revision=1,action='restore')[0],303)

    def test_backup_lifecycle(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','A','Test')])
            decide(db,[(1,0)],'done',now=100)
        dest=self.path.with_name('copy.sqlite')
        snapshot(self.path,dest)
        with closing(open_web_db(dest)) as db:
            self.assertEqual(list_wishes(db,archived=True)[0]['lifecycle'],'done')
            self.assertEqual(db.execute('SELECT count(*) FROM wish_decisions').fetchone()[0],1)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
