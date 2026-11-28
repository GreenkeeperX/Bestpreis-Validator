"""Regression tests for variant-specific manual price tracking and web forms."""
import sqlite3
import unittest
from contextlib import closing

from manual_prices import add_alternative, add_offer, record, overview, history
import test_web_preview
WebTestsBase = test_web_preview.Tests
from web_preview import open_web_db


# Reuse the HTTP harness, not the original test cases.
class Tests(unittest.TestCase):
    setUp = WebTestsBase.setUp
    request = WebTestsBase.request
    post = WebTestsBase.post
    add = WebTestsBase.add

    def setup_prices(self, db):
        db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Wish','must','idea')")
        db.commit()
        v=add_alternative(db,1,'Brand','Model','Blue','4006381333931')
        w=add_alternative(db,1,'Brand','Model','Black')
        a=add_offer(db,1,v,'Shop A','https://shop.example/a','new')
        b=add_offer(db,1,v,'Shop B','https://shop.example/b','new')
        c=add_offer(db,1,w,'Shop A','https://shop.example/c','new')
        return v,w,a,b,c

    def test_total_and_variant_isolation(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            for oid,p,s in [(a,10000,499),(b,10200,0),(c,5000,0)]:
                record(db,1,oid,p,s,'in_stock',False,100000)
            self.assertEqual(overview(db,1,v,100000)['best'],10200)
            self.assertEqual(overview(db,1,w,100000)['best'],5000)

    def test_unknown_shipping_and_conditions(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,1000,None,'in_stock',False,100000)
            record(db,1,b,2000,0,'in_stock',None,100000)
            self.assertIsNone(overview(db,1,v,100000)['best'])
            record(db,1,b,2000,0,'in_stock',True,100001)
            self.assertIsNone(overview(db,1,v,100001)['best'])
            self.assertIsNone(overview(db,1,v,100001)['low'])

    def test_latest_unavailable_preserves_history(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,10000,0,'in_stock',False,100000)
            record(db,1,a,None,None,'out_of_stock',None,100001)
            data=overview(db,1,v,100001)
            self.assertIsNone(data['best'])
            self.assertEqual(data['low'],10000)
            self.assertEqual(len(history(db,1,a)),2)

    def test_stale_and_future(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,10000,0,'in_stock',False,100000)
            self.assertEqual(overview(db,1,v,186400)['best'],10000)
            self.assertIsNone(overview(db,1,v,186401)['best'])
            self.assertIsNone(overview(db,1,v,99999)['best'])
            self.assertIsNone(overview(db,1,v,99999)['low'])

    def test_used_and_same_second(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            used=add_offer(db,1,v,'Shop B','https://shop.example/used','used')
            record(db,1,used,100,0,'in_stock',False,100000)
            record(db,1,a,200,0,'in_stock',False,100000)
            record(db,1,a,300,0,'in_stock',False,100000)
            self.assertEqual(overview(db,1,v,100000)['best'],300)
            self.assertEqual(overview(db,1,v,100000)['low'],200)

    def test_reject_cross_wish_and_duplicate(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Other','must','idea')")
            db.commit()
            with self.assertRaises(ValueError):
                record(db,2,a,100,0,'in_stock',False,100000)
            with self.assertRaises(ValueError):
                overview(db,2,v,100000)
            with self.assertRaises(sqlite3.IntegrityError):
                add_alternative(db,1,'Another','Model','Blue','4006381333931')
            self.assertEqual(db.execute('SELECT count(*) FROM products').fetchone()[0],2)
            with self.assertRaises(sqlite3.IntegrityError):
                add_offer(db,1,v,'Shop A','https://shop.example/a','new')
            with self.assertRaises(ValueError):
                record(db,1,a,True,0,'in_stock',False,100000)

    def test_http_workflow(self):
        self.assertEqual(self.add()[0],303)
        self.assertEqual(self.post('/alternative',wish_id=1,manufacturer='Brand',model='SSD',description='2 TB',gtin='')[0],303)
        self.assertEqual(self.post('/offer',wish_id=1,variant_id=1,merchant='Shop',url='https://shop.example/item',condition='new')[0],303)
        self.assertEqual(self.post('/observation',wish_id=1,offer_id=1,price='100,00',shipping='4,99',availability='in_stock',conditional='0')[0],303)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Manueller Bestpreis: 104,99',body)
        self.assertIn('Zielpreis erreicht',body)
        self.assertIn('Historisches Tief: 104,99',body)
        self.assertIn('manuelle Beobachtung',body)

    def test_http_no_unknown_best(self):
        self.add()
        self.post('/alternative',wish_id=1,manufacturer='Brand',model='SSD',description='2 TB',gtin='')
        self.post('/offer',wish_id=1,variant_id=1,merchant='<script>Shop</script>',url='https://shop.example/item',condition='new')
        self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='',availability='in_stock',conditional='0')
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Manueller Bestpreis: unbekannt',body)
        self.assertIn('&lt;script&gt;Shop',body)
        self.assertNotIn('<script>Shop</script>',body)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
