"""Regression tests for variant-specific manual price tracking and web forms."""
import sqlite3
import unittest
from unittest.mock import patch
from contextlib import closing

from manual_prices import add_alternative, add_offer, record, overview, history, change_observation, reached_targets, change_offer_state, replace_offer, offer_revision, offer_changes, variant_revision, variant_changes, change_variant, replace_variant
from wish_lifecycle import list_wishes
from backup_db import inspect
import data_packages as packages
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

    def test_exclusion_all_comparisons_and_shared_revisions(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            with db:
                db.execute('UPDATE wishes SET target_cents=500 WHERE id=1')
                db.execute("INSERT INTO wishes(title,intent,research,target_cents) VALUES ('Shared','want','idea',500)")
                db.execute('INSERT INTO alternatives VALUES (2,?)',(v,))
            old=record(db,1,a,1000,0,'in_stock',False,100000)
            wrong=record(db,1,a,100,0,'in_stock',False,100001)
            self.assertEqual(overview(db,1,v,100001)['low'],100)
            self.assertEqual(len(reached_targets(db,100001)),2)
            change_observation(db,1,wrong,0,True,'Wrong price')
            self.assertEqual(overview(db,1,v,100001)['best'],1000)
            self.assertEqual(overview(db,1,v,100001)['low'],1000)
            self.assertEqual(reached_targets(db,100001),[])
            self.assertEqual([r['current_price'] for r in list_wishes(db,now=100001)],[1000,1000])
            self.assertEqual([r[0] for r in db.execute('SELECT revision FROM wishes ORDER BY id')],[1,1])
            self.assertIsNone(overview(db,1,v,186401)['best'])
            self.assertEqual(history(db,1,a)[0]['price_cents'],100)
            self.assertEqual(history(db,1,a)[0]['excluded'],1)
            with self.assertRaises(ValueError):
                change_observation(db,1,wrong,0,False,'Stale')
            with self.assertRaises(ValueError):
                change_observation(db,1,wrong,1,True,'No change')
            change_observation(db,2,wrong,1,False,'Verified')
            self.assertEqual(overview(db,1,v,100001)['best'],100)
            unavailable=record(db,1,a,None,None,'out_of_stock',None,100002)
            self.assertIsNone(overview(db,1,v,100002)['best'])
            self.assertEqual(reached_targets(db,100002),[])
            change_observation(db,1,unavailable,0,True,'Wrong availability')
            self.assertEqual(overview(db,1,v,100002)['best'],100)
            self.assertEqual(inspect(db),2)

    def test_exclusion_atomicity_packages_and_migration(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            obs=record(db,1,a,100,0,'in_stock',False,100001)
            with db:
                db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Other','must','idea')")
            with self.assertRaises(ValueError):
                change_observation(db,2,obs,0,True,'Unlinked')
            with self.assertRaises(ValueError):
                change_observation(db,1,obs,0,True,'')
            with db:
                db.execute('UPDATE wishes SET revision=? WHERE id=1',(2**63-1,))
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                change_observation(db,1,obs,0,True,'Rollback')
            self.assertEqual(list(db.iterdump()),before)
            with db:
                db.execute('UPDATE wishes SET revision=0 WHERE id=1')
            change_observation(db,1,obs,0,True,'Invalid')
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('observation_changes',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('price-copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertIsNone(overview(db,1,v,100001)['low'])
            with db:
                db.execute('UPDATE observation_changes SET revision_after=2 WHERE observation_id=?',(obs,))
            with self.assertRaisesRegex(ValueError,'invalid observation correction history'):
                inspect(db)
        data.update(version=8,web_schema=11)
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        old=packages.decode(packages.encode(data),'personal')
        with closing(open_web_db(self.path.with_name('price-old.sqlite'))) as db:
            packages.insert_personal(db,old)
            self.assertEqual(overview(db,1,v,100001)['low'],100)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('UPDATE web_schema SET version=11')
        with patch('web_schema.init_observation_changes',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],11)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(overview(db,1,v,100001)['low'],100)

    def test_http_exclusion_confirmation_and_history(self):
        self.add()
        self.post('/alternative',wish_id=1,manufacturer='Brand',model='SSD',description='2 TB',gtin='')
        self.post('/offer',wish_id=1,variant_id=1,merchant='Shop',url='https://shop.example/item',condition='new')
        self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='0',availability='in_stock',conditional='0')
        fields=dict(wish_id=1,id=1,revision=0,variant_revision=0,excluded=1,reason='<wrong>')
        self.assertEqual(self.request('POST','/observation-change',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/observation-change',**fields)[0],400)
        self.assertEqual(self.post('/observation-change',**fields,confirm=1)[0],303)
        self.assertEqual(self.post('/observation-change',**fields,confirm=1)[0],400)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Manueller Bestpreis: unbekannt',body)
        self.assertIn('Historisches Tief: unbekannt',body)
        self.assertIn('auch ausgeschlossene Beobachtungen',body)
        self.assertNotIn('Letzte 30 Beobachtungen',body)
        body=self.request('GET','/price-history?wish_id=1&offer_id=1')[2]
        self.assertIn('Ausgeschlossen',body)
        self.assertIn('&lt;wrong&gt;',body)
        self.assertNotIn('<wrong>',body)
        self.assertIn('Wieder aufnehmen',body)
        self.assertIn('&lt;wrong&gt;',self.request('GET','/observation-changes?wish_id=1&id=1')[2])
        self.assertEqual(self.post('/observation-change',wish_id=1,id=1,revision=1,variant_revision=0,excluded=0,reason='Verified',confirm=1)[0],303)
        self.assertIn('Manueller Bestpreis: 1,00',self.request('GET','/wish?id=1')[2])

    def test_offer_pause_replace_restore_and_price_isolation(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            with db:
                db.execute('UPDATE wishes SET target_cents=500 WHERE id=1')
                db.execute("INSERT INTO wishes(title,intent,research,target_cents) VALUES ('Shared','want','idea',500)")
                db.execute('INSERT INTO alternatives VALUES (2,?)',(v,))
            record(db,1,a,100,0,'in_stock',False,100000)
            record(db,1,b,1000,0,'in_stock',False,100000)
            self.assertEqual(len(reached_targets(db,100000)),2)
            change_offer_state(db,1,a,0,'paused','Temporary pause')
            self.assertEqual(overview(db,1,v,100000)['best'],1000)
            self.assertEqual(overview(db,1,v,100000)['low'],100)
            self.assertEqual(reached_targets(db,100000),[])
            self.assertEqual([r['current_price'] for r in list_wishes(db,now=100000)],[1000,1000])
            self.assertEqual([r[0] for r in db.execute('SELECT revision FROM wishes ORDER BY id')],[1,1])
            with self.assertRaises(ValueError):
                record(db,1,a,1,0,'in_stock',False,100001)
            with self.assertRaises(ValueError):
                change_offer_state(db,1,a,0,'active','Stale')
            change_offer_state(db,1,a,1,'active','Continue')
            self.assertEqual(overview(db,1,v,100000)['best'],100)
            with self.assertRaises(ValueError):
                record(db,1,a,1,0,'in_stock',False,100001,expected_revision=0)
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                replace_offer(db,1,a,2,'Shop B','https://shop.example/b','new','Duplicate')
            self.assertEqual(list(db.iterdump()),before)
            replacement=replace_offer(db,1,a,2,'Correct Shop','https://shop.example/correct','new','Wrong merchant')
            self.assertEqual(offer_revision(db,a),(3,'invalid'))
            self.assertEqual(overview(db,1,v,100000)['low'],1000)
            self.assertEqual(overview(db,1,v,100000)['best'],1000)
            self.assertEqual(len(history(db,1,a)),1)
            self.assertEqual(history(db,1,replacement),[])
            self.assertEqual(db.execute('SELECT url FROM manual_offers WHERE id=?',(a,)).fetchone()[0],'https://shop.example/a')
            record(db,1,replacement,250,0,'in_stock',False,100001)
            self.assertEqual(overview(db,1,v,100001)['best'],250)
            self.assertEqual(overview(db,1,v,100001)['low'],250)
            self.assertEqual(len(reached_targets(db,100001)),2)
            change_offer_state(db,2,a,3,'active','Original valid after all')
            self.assertEqual(overview(db,1,v,100001)['low'],100)
            self.assertEqual(offer_revision(db,replacement),(0,'active'))
            self.assertEqual(inspect(db),2)

    def test_offer_audit_atomicity_package_and_migration(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,100,0,'in_stock',False,100000)
            with db:
                db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Other','must','idea')")
            with self.assertRaises(ValueError):
                change_offer_state(db,2,a,0,'paused','Unlinked')
            with db:
                db.execute('UPDATE wishes SET revision=? WHERE id=1',(2**63-1,))
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                replace_offer(db,1,a,0,'Wrong','https://shop.example/new','new','Rollback')
            self.assertEqual(list(db.iterdump()),before)
            with db:
                db.execute('UPDATE wishes SET revision=0 WHERE id=1')
            replacement=replace_offer(db,1,a,0,'Correct','https://shop.example/new','new','Correction')
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('offer_changes',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('offer-copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(offer_changes(db,1,a)[1][0]['replacement_id'],replacement)
            self.assertIsNone(overview(db,1,v,100000)['low'])
            with db:
                db.execute('UPDATE offer_changes SET revision_after=2 WHERE offer_id=?',(a,))
            with self.assertRaisesRegex(ValueError,'invalid offer correction history'):
                inspect(db)
        data.update(version=9,web_schema=12)
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        old=packages.decode(packages.encode(data),'personal')
        with closing(open_web_db(self.path.with_name('offer-old.sqlite'))) as db:
            packages.insert_personal(db,old)
            self.assertEqual(offer_revision(db,a),(0,'active'))
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('UPDATE web_schema SET version=12')
        with patch('web_schema.init_offer_changes',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],12)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(offer_revision(db,a),(0,'active'))

    def test_http_offer_correction(self):
        self.add()
        self.post('/alternative',wish_id=1,manufacturer='Brand',model='SSD',description='2 TB',gtin='')
        self.post('/offer',wish_id=1,variant_id=1,merchant='Shop',url='https://shop.example/item',condition='new')
        self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='0',availability='in_stock',conditional='0')
        fields=dict(wish_id=1,id=1,revision=0,variant_revision=0,state='paused',reason='<pause>')
        self.assertEqual(self.request('POST','/offer-state',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/offer-state',**fields)[0],400)
        self.assertEqual(self.post('/offer-state',**fields,confirm=1)[0],303)
        self.assertEqual(self.post('/offer-state',**fields,confirm=1)[0],400)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Pausiert',body)
        self.assertIn('Manueller Bestpreis: unbekannt',body)
        self.assertIn('Historisches Tief: 1,00',body)
        self.assertIn('&lt;pause&gt;',self.request('GET','/offer-manage?wish_id=1&offer_id=1')[2])
        self.assertEqual(self.post('/offer-replace',wish_id=1,id=1,revision=1,variant_revision=0,merchant='Correct',url='https://shop.example/correct',condition='new',reason='Wrong URL',confirm=1)[0],303)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Historisches Tief: unbekannt',body)
        self.assertIn('Fehlerhaft ersetzt',body)
        self.assertIn('Ersatzangebot #2',self.request('GET','/offer-manage?wish_id=1&offer_id=1')[2])
        self.assertEqual(self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='0',availability='in_stock',conditional='0')[0],400)

    def test_variant_replacement_preserves_shared_identity(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            with db:
                db.execute('UPDATE wishes SET target_cents=500 WHERE id=1')
                db.execute("INSERT INTO wishes(title,intent,research,target_cents) VALUES ('Shared','want','idea',500)")
                db.execute('INSERT INTO alternatives VALUES (2,?)',(v,))
            obs=record(db,1,a,100,0,'in_stock',False,100000)
            self.assertEqual(len(reached_targets(db,100000)),2)
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                replace_variant(db,1,v,0,'Brand','Correct','New','4006381333931','Duplicate GTIN')
            self.assertEqual(list(db.iterdump()),before)
            new=replace_variant(db,1,v,0,'Brand','Correct','New',None,'Wrong variant')
            self.assertEqual(variant_revision(db,1,v),(1,1))
            self.assertEqual(variant_revision(db,2,v),(0,0))
            self.assertIsNone(overview(db,1,v,100000)['best'])
            self.assertIsNone(overview(db,1,v,100000)['low'])
            self.assertEqual(overview(db,2,v,100000)['best'],100)
            self.assertEqual(overview(db,1,new,100000)['offers'],[])
            self.assertEqual([r['wish_id'] for r in reached_targets(db,100000)],[2])
            self.assertEqual({r['id']:r['current_price'] for r in list_wishes(db,now=100000)},{1:None,2:100})
            self.assertEqual([r[0] for r in db.execute('SELECT revision FROM wishes ORDER BY id')],[1,0])
            self.assertEqual(history(db,1,a)[0]['id'],obs)
            with self.assertRaises(ValueError):
                record(db,1,a,1,0,'in_stock',False,100001)
            with self.assertRaises(ValueError):
                change_observation(db,1,obs,0,True,'Invalid link')
            with self.assertRaises(ValueError):
                change_offer_state(db,1,a,0,'paused','Invalid link')
            with self.assertRaises(ValueError):
                add_offer(db,1,v,'Other','https://shop.example/new','new')
            with self.assertRaises(ValueError):
                change_variant(db,1,v,0,False,'Stale')
            change_variant(db,1,v,1,False,'Original valid')
            self.assertEqual(overview(db,1,v,100000)['best'],100)
            with self.assertRaises(ValueError):
                record(db,1,a,1,0,'in_stock',False,100001,expected_variant_revision=0)
            self.assertEqual(inspect(db),2)

    def test_variant_audit_atomicity_package_and_migration(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,100,0,'in_stock',False,100000)
            with db:
                db.execute('UPDATE wishes SET revision=? WHERE id=1',(2**63-1,))
            before=list(db.iterdump())
            with self.assertRaises(sqlite3.IntegrityError):
                replace_variant(db,1,v,0,'Brand','New','New',None,'Rollback')
            self.assertEqual(list(db.iterdump()),before)
            with db:
                db.execute('UPDATE wishes SET revision=0 WHERE id=1')
            new=replace_variant(db,1,v,0,'Brand','New','New',None,'Correction')
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('variant_changes',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('variant-copy.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(variant_changes(db,1,v)[1][0]['replacement_variant_id'],new)
            self.assertIsNone(overview(db,1,v,100000)['low'])
            with db:
                db.execute('UPDATE variant_changes SET revision_after=2 WHERE wish_id=1 AND variant_id=?',(v,))
            with self.assertRaisesRegex(ValueError,'invalid variant correction history'):
                inspect(db)
        data.update(version=11,web_schema=14)
        del data['tables']['variant_changes']
        old=packages.decode(packages.encode(data),'personal')
        self.assertEqual(old['tables']['variant_changes'],[])
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('UPDATE web_schema SET version=14')
        with patch('web_schema.init_variant_changes',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],14)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(variant_revision(db,1,v),(0,0))

    def test_http_corrections_require_fresh_association_revision(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            obs=record(db,1,a,100,0,'in_stock',False,100000)
            with db:
                db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Shared','want','idea')")
                db.execute('INSERT INTO alternatives VALUES (2,?)',(v,))
        def fields(wid,rev):
            return dict(wish_id=wid,id=a,revision=0,variant_revision=rev,reason='Verified',confirm=1)
        def forms(wid,rev):
            offer=self.request('GET',f'/offer-manage?wish_id={wid}&offer_id={a}')[2]
            history_page=self.request('GET',f'/price-history?wish_id={wid}&offer_id={a}')[2]
            marker=f'name="variant_revision" value="{rev}"'
            self.assertIn(marker,offer)
            self.assertIn(marker,history_page)
        def actions(wid,rev):
            base=fields(wid,rev)
            return [
                ('/offer-state',dict(base,state='paused')),
                ('/offer-replace',dict(base,merchant='New shop',url='https://shop.example/new',condition='new')),
                ('/observation-change',dict(base,id=obs,excluded=1))]
        forms(1,0)
        self.assertEqual(self.post('/variant-state',wish_id=1,id=v,revision=0,excluded=1,reason='Exclude',confirm=1)[0],303)
        with closing(open_web_db(self.path)) as db:
            before=list(db.iterdump())
        for url,values in actions(1,0):
            self.assertEqual(self.post(url,**values)[0],400)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)
        self.assertEqual(self.post('/variant-state',wish_id=1,id=v,revision=1,excluded=0,reason='Include',confirm=1)[0],303)
        forms(1,2)
        forms(2,0)
        with closing(open_web_db(self.path)) as db:
            before=list(db.iterdump())
        for url,values in actions(1,0):
            self.assertEqual(self.post(url,**values)[0],400)
            values.pop('variant_revision')
            self.assertEqual(self.post(url,**values)[0],400)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)
        # Association of the other wish is independent, even though offers are shared.
        url,values=actions(2,0)[0]
        self.assertEqual(self.post(url,**values)[0],303)
        url,values=actions(1,2)[2]
        self.assertEqual(self.post(url,**values)[0],303)
        url,values=actions(1,2)[1]
        values['revision']=1
        self.assertEqual(self.post(url,**values)[0],303)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(variant_revision(db,1,v),(2,0))
            self.assertEqual(variant_revision(db,2,v),(0,0))
            self.assertEqual(offer_revision(db,a),(2,'invalid'))
            self.assertEqual(inspect(db),2)
            packages.export(db,'personal')

    def test_correction_revision_checked_after_writer_lock(self):
        import threading
        from manual_prices import _variant_change
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            obs=record(db,1,a,100,0,'in_stock',False,100000)
            for action in (
                lambda other,rev: change_offer_state(other,1,a,0,'paused','Check',expected_variant_revision=rev),
                lambda other,rev: replace_offer(other,1,a,0,'New shop','https://shop.example/new','new','Check',expected_variant_revision=rev),
                lambda other,rev: change_observation(other,1,obs,0,True,'Check',expected_variant_revision=rev)):
                ready=threading.Event()
                start=threading.Event()
                waiting=threading.Event()
                errors=[]
                rev=variant_revision(db,1,v)[0]
                def worker():
                    try:
                        with closing(open_web_db(self.path)) as other:
                            other.set_trace_callback(lambda sql: waiting.set() if sql=='BEGIN IMMEDIATE' else None)
                            ready.set()
                            if not start.wait(5):
                                raise RuntimeError('start timeout')
                            action(other,rev)
                    except Exception as exc:
                        errors.append(exc)
                thread=threading.Thread(target=worker,daemon=True)
                thread.start()
                try:
                    self.assertTrue(ready.wait(5))
                    db.execute('BEGIN IMMEDIATE')
                    _variant_change(db,1,v,rev,True,'Exclude')
                    _variant_change(db,1,v,rev+1,False,'Include')
                    before=list(db.iterdump())
                    start.set()
                    self.assertTrue(waiting.wait(5))
                    db.commit()
                finally:
                    db.rollback()
                    start.set()
                    thread.join(12)
                self.assertFalse(thread.is_alive())
                self.assertEqual(len(errors),1)
                self.assertIsInstance(errors[0],ValueError)
                self.assertIn('stale variant association',str(errors[0]))
                self.assertEqual(list(db.iterdump()),before)
            self.assertEqual(inspect(db),2)

    def test_http_variant_correction(self):
        self.add()
        self.post('/alternative',wish_id=1,manufacturer='Brand',model='SSD',description='2 TB',gtin='')
        self.post('/offer',wish_id=1,variant_id=1,merchant='Shop',url='https://shop.example/item',condition='new')
        self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='0',availability='in_stock',conditional='0')
        fields=dict(wish_id=1,id=1,revision=0,manufacturer='Brand',model='SSD',description='4 TB',gtin='',reason='<wrong>')
        self.assertEqual(self.request('POST','/variant-replace',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/variant-replace',**fields)[0],400)
        self.assertEqual(self.post('/variant-replace',**fields,confirm=1)[0],303)
        self.assertEqual(self.post('/variant-replace',**fields,confirm=1)[0],400)
        body=self.request('GET','/variant-manage?wish_id=1&variant_id=1')[2]
        self.assertIn('Ersatzvariante #2',body)
        self.assertIn('&lt;wrong&gt;',body)
        body=self.request('GET','/wish?id=1')[2]
        self.assertIn('Für dieses Vorhaben ausgeschlossen',body)
        self.assertNotIn('Manueller Bestpreis: 1,00',body)
        self.assertEqual(self.post('/observation',wish_id=1,offer_id=1,price='1',shipping='0',availability='in_stock',conditional='0')[0],400)
        self.assertEqual(self.post('/variant-state',wish_id=1,id=1,revision=1,excluded=0,reason='Verified',confirm=1)[0],303)
        self.assertIn('Manueller Bestpreis: 1,00',self.request('GET','/wish?id=1')[2])

    def test_price_form_return_context_and_invalid_navigation(self):
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            for i in range(10):
                add_alternative(db,1,'Brand',f'Later {i:02}','Standard')
            offers=[add_offer(db,1,v,f'Later shop {i:02}',f'https://shop.example/later/{i}','new') for i in range(10)]
            oid=offers[-1]
            before=list(db.iterdump())
        status,_,body=self.request('GET','/wish?id=1&variant_offset=10&prices=1')
        self.assertEqual(status,200)
        self.assertIn('name="return_view" value="wish"',body)
        self.assertIn('name="return_variant_offset" value="10"',body)
        status,_,body=self.request('GET',f'/variant-offers?wish_id=1&variant_id={v}&offset=10&variant_offset=0')
        self.assertEqual(status,200)
        self.assertIn('name="return_view" value="offers"',body)
        self.assertIn('name="return_offer_offset" value="10"',body)
        base=dict(wish_id=1,offer_id=oid,price='12,34',shipping='0',availability='in_stock',conditional='0',offer_revision=0,variant_revision=0)
        ctx=dict(return_view='offers',return_variant_offset=0,return_offer_offset=10)
        for bad in (dict(ctx,return_view='https://evil.example'),dict(ctx,return_offer_offset=-1),
                    dict(ctx,return_variant_offset=1000001),dict(ctx,return_offer_offset='0%0aX'),
                    dict(ctx,return_view='wish'),{'return_view':'offers'}):
            self.assertEqual(self.post('/observation',**base,**bad)[0],400)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)
        status,headers,_=self.post('/observation',**base,**ctx)
        self.assertEqual(status,303)
        self.assertEqual(headers['Location'],f'/variant-offers?wish_id=1&variant_id={v}&offset=10&variant_offset=0')
        self.assertIn('12,34',self.request('GET',headers['Location'])[2])
        status,headers,_=self.post('/alternative',wish_id=1,manufacturer='Brand',model='New model',description='Standard',gtin='',return_view='wish',return_variant_offset=10,return_offer_offset=0)
        self.assertEqual(status,303)
        self.assertEqual(headers['Location'],'/wish?id=1&variant_offset=10&prices=1#prices')
        status,headers,_=self.post('/offer',wish_id=1,variant_id=v,merchant='New shop',url='https://shop.example/new-return',condition='new',variant_revision=0,**ctx)
        self.assertEqual(status,303)
        self.assertEqual(headers['Location'],f'/variant-offers?wish_id=1&variant_id={v}&offset=10&variant_offset=0')
        status,headers,_=self.post('/observation',**base)
        self.assertEqual(status,303)
        self.assertEqual(headers['Location'],'/wish?id=1')

    def test_variant_and_offer_pages_preserve_full_aggregates(self):
        import time
        from web_prices import VARIANT_PAGE, OFFER_PAGE
        now=int(time.time())
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            variants=[v,w]+[add_alternative(db,1,'Brand',f'Page model {i:02}','Standard') for i in range(VARIANT_PAGE)]
            offers=[a,b]+[add_offer(db,1,v,f'Extra shop {i:02}',f'https://shop.example/extra/{i}','new') for i in range(OFFER_PAGE+2)]
            for oid in offers:
                record(db,1,oid,10000,0,'in_stock',False,now-1)
            last=offers[-1]
            record(db,1,last,123,0,'in_stock',False,now-3600)
            record(db,1,last,456,0,'in_stock',False,now)
            wrong=record(db,1,last,1,0,'in_stock',False,now)
            change_observation(db,1,wrong,0,True,'Wrong price')
            record(db,1,offers[-2],100,0,'in_stock',False,now)
            change_offer_state(db,1,offers[-2],0,'paused','Pause')
            expected=overview(db,1,v,now)
            self.assertEqual((expected['best'],expected['low']),(456,100))
            for offset in (0,OFFER_PAGE,100):
                page=overview(db,1,v,now,offer_offset=offset,offer_limit=OFFER_PAGE)
                self.assertEqual((page['best'],page['low']),(456,100))
                self.assertEqual(page['offers'],expected['offers'][offset:offset+OFFER_PAGE])
                self.assertEqual(page['has_more'],offset+OFFER_PAGE<len(offers))
            for kwargs in ({'offer_offset':True,'offer_limit':10},{'offer_offset':1},{'offer_limit':0},{'offer_limit':51}):
                with self.assertRaises(ValueError):
                    overview(db,1,v,now,**kwargs)
            db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Other','want','idea')")
            db.commit()
            before=list(db.iterdump())
        status,_,first=self.request('GET','/wish?id=1')
        self.assertEqual(status,200)
        self.assertIn('Manueller Bestpreis: 4,56',first)
        self.assertIn('Historisches Tief: 1,00',first)
        self.assertIn('Weitere Varianten',first)
        self.assertIn('Weitere Angebote',first)
        self.assertNotIn('Page model 09',first)
        self.assertNotIn('Extra shop 11',first)
        status,_,second=self.request('GET',f'/wish?id=1&variant_offset={VARIANT_PAGE}&prices=1')
        self.assertEqual(status,200)
        self.assertIn('id="prices" open',second)
        self.assertIn('Page model 09',second)
        self.assertIn('Vorherige Varianten',second)
        route=f'/variant-offers?wish_id=1&variant_id={v}'
        status,_,body=self.request('GET',route+f'&offset={OFFER_PAGE}')
        self.assertEqual(status,200)
        self.assertIn('Extra shop 11',body)
        self.assertIn('Manueller Bestpreis: 4,56',body)
        self.assertIn('Historisches Tief: 1,00',body)
        self.assertIn('Vorherige Angebote',body)
        self.assertNotIn('Weitere Angebote',body)
        self.assertEqual(self.request('GET',f'/variant-offers?wish_id=2&variant_id={v}')[0],400)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)

    def test_history_only_on_request_preserves_full_price_summary(self):
        import time
        now=int(time.time())
        with closing(open_web_db(self.path)) as db:
            v,w,a,b,c=self.setup_prices(db)
            record(db,1,a,123,0,'in_stock',False,now-60*3600)
            for i in range(54):
                record(db,1,a,9999,0,'in_stock',False,now-(54-i)*3600)
            bad=record(db,1,a,1,0,'in_stock',False,now-1)
            change_observation(db,1,bad,0,True,'Excluded sentinel')
            expected=overview(db,1,v,now)
            self.assertEqual((expected['best'],expected['low']),(9999,123))
            before=list(db.iterdump())
        with patch('web_prices.history',side_effect=AssertionError('history eagerly loaded')):
            status,_,body=self.request('GET','/wish?id=1')
        self.assertEqual(status,200)
        self.assertIn('Manueller Bestpreis: 99,99',body)
        self.assertIn('Historisches Tief: 1,23',body)
        self.assertIn(f'/price-history?wish_id=1&amp;offer_id={a}',body)
        self.assertNotIn('Letzte 30 Beobachtungen',body)
        self.assertNotIn('Excluded sentinel',body)
        route=f'/price-history?wish_id=1&offer_id={a}'
        status,_,first=self.request('GET',route)
        self.assertEqual(status,200)
        self.assertIn('Excluded sentinel',first)
        self.assertIn('Ausgeschlossen',first)
        self.assertIn('offset=50',first)
        self.assertNotIn('Artikel: 1,23',first)
        status,_,second=self.request('GET',route+'&offset=50')
        self.assertEqual(status,200)
        self.assertIn('Artikel: 1,23',second)
        self.assertNotIn('Excluded sentinel',second)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)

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
