"""Separated data packages, trusted schema, non-destructive restoration."""
import http.client
import json
import sqlite3
import unittest
from contextlib import closing
from urllib.parse import urlencode

import test_web_preview
import data_packages as packages
import managed_backups as backups
from web_preview import open_web_db
from manual_prices import add_alternative,add_offer,record
from source_links import import_rows
from source_registry import reserve,finish
from source_corrections import remove
from backup_db import inspect

Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    add=Base.add

    def seed(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/a','Original','List')])
            v=add_alternative(db,1,'Brand','Model','Blue')
            o=add_offer(db,1,v,'Shop','https://shop.example/offer','new')
            record(db,1,o,1000,499,'in_stock',False,1000)
            remove(db,1,0,'https://shop.example/a','List')
            reserve(db,'geizhals',100)
            finish(db,'geizhals',100,{'status':'tls_ok'},101,12)
            reserve(db,'idealo',102)

    def export(self,kind):
        with closing(open_web_db(self.path)) as db:
            return packages.export(db,kind)

    def upload(self,raw,kind):
        boundary='test-boundary-pkg'
        fields=[('csrf',self.csrf),('kind',kind)]
        body=b''
        for k,v in fields:
            body+=f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        body+=f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="package.json"\r\nContent-Type: application/json\r\n\r\n'.encode()+raw+f'\r\n--{boundary}--\r\n'.encode()
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=10)
        try:
            c.request('POST','/package-preview',body,{'Content-Type':'multipart/form-data; boundary='+boundary})
            r=c.getresponse()
            return r.status,r.read().decode()
        finally:
            c.close()

    def key(self,body):
        import re
        return re.search(r'name="key" value="([^"]+)"',body).group(1)

    def test_separation_and_personal_roundtrip(self):
        self.seed()
        data=packages.decode(self.export('personal'),'personal')
        self.assertNotIn('source_checks',data['tables'])
        self.assertEqual(len(data['tables']['price_observations']),1)
        self.assertEqual(len(data['tables']['source_changes']),1)
        self.add('New')
        name=packages.restore(self.path,data)
        root=backups.private_dir(self.path)
        with closing(open_web_db(root/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual([r[0] for r in db.execute('SELECT title FROM wishes')],['Original'])
            self.assertEqual(db.execute('SELECT count(*) FROM price_observations').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_checks').fetchone()[0],0)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)

    def test_sync_only_missing_and_no_running(self):
        self.seed()
        data=packages.decode(self.export('sync'),'sync')
        self.assertEqual(set(data['tables']),{'source_checks'})
        self.assertEqual([r[0] for r in data['tables']['source_checks']],['geizhals'])
        with closing(open_web_db(self.path)) as db,db:
            db.execute("UPDATE source_checks SET status='tls_error' WHERE source_id='geizhals'")
        data['tables']['source_checks'].append(['amazon','tls_ok',100,101,101,161,12,None])
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(db.execute("SELECT status FROM source_checks WHERE source_id='geizhals'").fetchone()[0],'tls_error')
            self.assertEqual(db.execute("SELECT status FROM source_checks WHERE source_id='amazon'").fetchone()[0],'tls_ok')
            self.assertEqual(db.execute('SELECT count(*) FROM price_observations').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT count(*) FROM source_checks WHERE status='running'").fetchone()[0],0)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM source_checks WHERE source_id='amazon'").fetchone()[0],0)

    def test_preview_confirmation_and_replay(self):
        self.add()
        raw=self.export('personal')
        status,body=self.upload(raw,'personal')
        self.assertEqual(status,200)
        self.assertIsNone(backups.private_dir(self.path))
        key=self.key(body)
        self.assertEqual(self.post('/package-confirm',key=key)[0],200)
        self.assertEqual(self.post('/package-confirm',key=key)[0],409)
        self.assertEqual(len(list(backups.private_dir(self.path).glob('restore-*.sqlite'))),1)

    def test_cancel_and_wrong_kind(self):
        raw=self.export('personal')
        self.assertEqual(self.upload(raw,'sync')[0],400)
        status,body=self.upload(raw,'personal')
        self.assertEqual(status,200)
        key=self.key(body)
        self.assertEqual(self.post('/package-cancel',key=key)[0],200)
        self.assertEqual(self.post('/package-confirm',key=key)[0],409)
        self.assertIsNone(backups.private_dir(self.path))

    def test_reject_invalid_schema_and_foreign_keys(self):
        self.add()
        data=json.loads(self.export('personal'))
        data['tables']['alternatives']=[[1,999]]
        self.assertEqual(self.upload(packages.encode(data),'personal')[0],400)
        data['tables']['alternatives']=[]
        data['tables']['arbitrary_sql']=[]
        self.assertEqual(self.upload(packages.encode(data),'personal')[0],400)
        self.assertEqual(self.upload(b'{"kind":"personal","kind":"sync"}','personal')[0],400)
        self.assertIsNone(backups.private_dir(self.path))

    def test_preview_tokens_not_exported_and_sequence_preserved(self):
        self.post('/preview',raw='https://shop.example/a',mode='urls',source='List')
        data=packages.decode(self.export('personal'),'personal')
        row=data['tables']['import_batches'][0]
        self.assertEqual(row[-2:],[None,None])
        self.assertEqual(data['sequences']['import_batches'],1)
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertIsNone(db.execute('SELECT preview_key FROM import_batches').fetchone()[0])
            self.assertEqual(db.execute("SELECT seq FROM sqlite_sequence WHERE name='import_batches'").fetchone()[0],1)

    def test_download_manifest_csrf(self):
        self.assertIn('Getrennte Datenpakete',self.request('GET','/settings')[2])
        self.assertEqual(self.request('POST','/package-export',{'csrf':'bad','kind':'personal'})[0],403)
        status,headers,body=self.post('/package-export',kind='sync')
        self.assertEqual(status,200)
        self.assertIn('attachment',headers['Content-Disposition'])
        self.assertEqual(json.loads(body)['kind'],'sync')
        self.assertEqual(self.post('/package-export',kind='other')[0],400)

    def test_sync_conflict_identity_rechecked_on_copy(self):
        self.seed()
        data=packages.decode(self.export('sync'),'sync')
        data['tables']['source_checks'].append(['amazon','tls_ok',100,101,101,161,12,None])
        with closing(open_web_db(self.path)) as db:
            expected=packages.preview(db,data)
        self.assertEqual(expected['conflicts'],['geizhals'])
        with closing(open_web_db(self.path)) as db,db:
            db.execute("DELETE FROM source_checks WHERE source_id='geizhals'")
            db.execute("INSERT INTO source_checks VALUES ('amazon','tls_ok',100,101,101,161,12,NULL)")
        with self.assertRaises(ValueError):
            packages.restore(self.path,data,expected=expected)
        self.assertEqual(list(backups.private_dir(self.path).glob('restore-*.sqlite')),[])

    def test_text_writes_remain_exportable(self):
        self.assertEqual(self.add('Bad\x00title')[0],400)
        self.assertEqual(self.add('Valid')[0],303)
        self.assertEqual(self.post('/edit',id=1,revision=0,title='Valid',intent='must',research='research',target='',notes='Bad\x00notes')[0],400)
        self.assertEqual(self.post('/preview',raw='https://shop.example/a',mode='urls',source='Bad\x00source')[0],400)
        self.assertEqual(self.post('/preview',raw='[{"url":"https://shop.example/a","title":"Bad\\u0000title"}]',mode='json',source='List')[0],400)
        self.assertEqual(self.post('/alternative',wish_id=1,manufacturer='Brand',model='Bad\x00model',description='Blue',gtin='')[0],400)
        with closing(open_web_db(self.path)) as db:
            with self.assertRaises(ValueError):
                import_rows(db,[('https://shop.example/a','Bad\x00title','List')])
            with self.assertRaises(ValueError):
                import_rows(db,[('https://shop.example/a','Title','Bad\x00source')])
            v=add_alternative(db,1,'Brand','Model','Blue')
            with self.assertRaises(ValueError):
                add_offer(db,1,v,'Bad\x00merchant','https://shop.example/a','new')
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM import_batches').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM manual_offers').fetchone()[0],0)
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertEqual(data['tables']['wishes'][0][1],'Valid')

    def test_legacy_writes_and_migration_roundtrip(self):
        from wish_store import add_wish,add_variant,link
        from store_v2 import connect,update_wish,add_existing_variant
        from field_validation import MAX_INT
        old=self.path.with_name('legacy.sqlite')
        with closing(connect(old)) as db:
            for title in ('x'*2049,'bad\x00title','\ud800'):
                with self.assertRaises(ValueError):
                    add_wish(db,title)
            for amount in (True,-1,MAX_INT+1):
                with self.assertRaises(ValueError):
                    add_wish(db,'Bad',target_cents=amount)
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
            wid=add_wish(db,'ä'*2048,target_cents=MAX_INT)
            for field in ('x'*201,'bad\x00field','\ud800'):
                for args in ((field,'M','D'),('B',field,'D'),('B','M',field)):
                    with self.assertRaises(ValueError):
                        add_variant(db,*args)
            self.assertEqual(db.execute('SELECT count(*) FROM products').fetchone()[0],0)
            vid=add_variant(db,'B'*200,'M'*200,'D'*200)
            link(db,wid,vid)
            pid=db.execute('SELECT product_id FROM variants WHERE id=?',(vid,)).fetchone()[0]
            for invalid in ('x'*201,'bad\x00description','\ud800'):
                with self.assertRaises(ValueError):
                    add_existing_variant(db,pid,invalid)
            for field,value in (('title','x'*2049),('notes','x'*10001),
                                ('notes','bad\x00notes'),('title','\ud800'),
                                ('target_cents',MAX_INT+1)):
                args=dict(title='Valid',intent='must',research='idea',notes='Keep')
                args[field]=value
                with self.assertRaises(ValueError):
                    update_wish(db,wid,0,**args)
            row=db.execute('SELECT title,revision,target_cents FROM wishes WHERE id=?',(wid,)).fetchone()
            self.assertEqual(tuple(row),('ä'*2048,0,MAX_INT))
            self.assertEqual(db.execute('SELECT count(*) FROM variants').fetchone()[0],1)
            update_wish(db,wid,0,title='ä'*2048,intent='must',research='idea',notes='n'*10000,target_cents=MAX_INT)
        with closing(open_web_db(old)) as db:
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertEqual(data['tables']['wishes'][0][4],'n'*10000)
        name=packages.restore(old,data)
        with closing(open_web_db(backups.private_dir(old)/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(packages.decode(packages.export(db,'personal'),'personal')['tables'],data['tables'])

    def test_decision_timestamp_package_parity(self):
        from wish_store import add_wish
        from wish_lifecycle import decide
        from field_validation import MAX_TIMESTAMP
        with closing(open_web_db(self.path)) as db:
            wid=add_wish(db,'Valid')
            for stamp in (-1,True,1.5,MAX_TIMESTAMP+1):
                with self.assertRaises(ValueError):
                    decide(db,[(wid,0)],'archive',now=stamp)
            self.assertEqual(tuple(db.execute('SELECT revision,archived FROM wishes').fetchone()),(0,0))
            self.assertEqual(db.execute('SELECT count(*) FROM wish_decisions').fetchone()[0],0)
            decide(db,[(wid,0)],'archive',now=MAX_TIMESTAMP)
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertEqual(data['tables']['wish_decisions'][0][-1],MAX_TIMESTAMP)
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT reviewed_at FROM wish_lifecycle').fetchone()[0],MAX_TIMESTAMP)

    def test_old_nonexportable_text_is_not_repaired(self):
        from wish_store import add_wish
        with closing(open_web_db(self.path)) as db:
            wid=add_wish(db,'Valid')
            with db:
                db.execute('UPDATE wishes SET title=? WHERE id=?',('x'*2049,wid))
            with self.assertRaisesRegex(ValueError,'wishes #1'):
                packages.export(db,'personal')
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'x'*2049)

    def test_source_check_write_package_parity(self):
        from field_validation import MAX_TIMESTAMP
        with closing(open_web_db(self.path)) as db:
            for stamp in (-1,True,1.5,MAX_TIMESTAMP):
                with self.assertRaises(ValueError):
                    reserve(db,'geizhals',stamp)
            self.assertEqual(db.execute('SELECT count(*) FROM source_checks').fetchone()[0],0)
            self.assertEqual(reserve(db,'geizhals',100),'started')
            before=tuple(db.execute('SELECT * FROM source_checks').fetchone())
            for result,stamp,duration in (
                ({'status':'fake'},101,12),({'status':'running'},101,12),
                ({'status':'tls_ok'},99,12),({'status':'tls_ok'},101,-1),
                ({'status':'tls_ok'},101,True),({'status':'tls_ok'},MAX_TIMESTAMP,12),
                ({'status':'tls_ok','http_status':200},101,12),
                ({'status':'tls_ok','retry_after':True},101,12),
                ({'status':'tls_ok','retry_after':2**31},101,12)):
                with self.assertRaises(ValueError):
                    finish(db,'geizhals',100,result,stamp,duration)
                self.assertEqual(tuple(db.execute('SELECT * FROM source_checks').fetchone()),before)
            self.assertTrue(finish(db,'geizhals',100,{'status':'tls_ok'},101,0))
            self.assertFalse(finish(db,'geizhals',100,{'status':'tls_ok'},101,0))
            data=packages.decode(packages.export(db,'sync'),'sync')
            self.assertEqual(data['tables']['source_checks'],[['geizhals','tls_ok',100,101,101,161,0,None]])
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(packages.decode(packages.export(db,'sync'),'sync')['tables'],data['tables'])

    def test_import_journal_counter_parity(self):
        import import_journal as journal
        rows=[('https://shop.example/a','Title','List')]
        good={'total':3,'duplicates':1,'rejected':1}
        with closing(open_web_db(self.path)) as db:
            for stats in ({'total':-1,'duplicates':0,'rejected':0},
                          {'total':True,'duplicates':0,'rejected':0},
                          {'total':1,'duplicates':-1,'rejected':1},
                          {'total':4,'duplicates':1,'rejected':1},
                          {'total':2001,'duplicates':2000,'rejected':0}):
                with self.assertRaises(ValueError),journal.transaction(db):
                    journal.create(db,rows,stats,None)
            self.assertEqual(db.execute('SELECT count(*) FROM import_batches').fetchone()[0],0)
            with journal.transaction(db):
                journal.create(db,rows,good,None)
            data=packages.decode(packages.export(db,'personal'),'personal')
            bad=json.loads(packages.encode(data))
            cols=packages.PERSONAL['import_batches']
            bad['tables']['import_batches'][0][cols.index('total')]=4
            with self.assertRaisesRegex(ValueError,'import_batches'):
                packages.decode(packages.encode(bad),'personal')
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(packages.decode(packages.export(db,'personal'),'personal')['tables'],data['tables'])

    def test_import_scalar_boundaries(self):
        from wish_store import add_wish
        from source_links import plan_import
        from list_import import parse_list,ImportInputError
        for field in ('url','title'):
            raw=json.dumps([{'url':'https://shop.example/a','title':'A',field:'\ud800'}])
            with self.assertRaises(ImportInputError):
                parse_list(raw,'json','List')
        with closing(open_web_db(self.path)) as db:
            wid=add_wish(db,'Valid')
            rows=[('https://shop.example/a','ä'*2048,'s'*100)]
            for target in ((True,0),(wid,False),(wid,2**63)):
                with self.assertRaises(ValueError):
                    plan_import(db,rows,target)
            for bad in (('https://shop.example/a','\ud800','List'),
                        ('https://shop.example/a','Title','\ud800')):
                with self.assertRaises(ValueError):
                    import_rows(db,[bad])
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],0)
            import_rows(db,rows,target=(wid,0))
            self.assertEqual(len(packages.decode(packages.export(db,'personal'),'personal')['tables']['source_evidence']),1)

    def test_export_checks_restore_invariants(self):
        from wish_store import add_wish
        with closing(open_web_db(self.path)) as db:
            add_wish(db,'Keep')
            with db:
                db.execute("""INSERT INTO import_batches(created_at,updated_at,status,source,total,duplicates,rejected,row_count)
                              VALUES (100,100,'open','List',1,0,0,1)""")
            before=list(db.iterdump())
            with self.assertRaisesRegex(ValueError,'inconsistent import journal'):
                packages.export(db,'personal')
            self.assertEqual(list(db.iterdump()),before)

    def test_direct_package_dict_revalidated(self):
        self.add()
        data=packages.decode(self.export('personal'),'personal')
        data['tables']['wishes'][0][1]='x'*2049
        with closing(open_web_db(self.path)) as db:
            with self.assertRaisesRegex(ValueError,'wishes #1'):
                packages.preview(db,data)
        with self.assertRaisesRegex(ValueError,'wishes #1'):
            packages.restore(self.path,data)
        self.assertIsNone(backups.private_dir(self.path))
        copy=self.path.with_name('direct.sqlite')
        with closing(open_web_db(copy)) as db:
            with self.assertRaisesRegex(ValueError,'wishes #1'):
                packages.insert_personal(db,data)
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
        sync=packages.decode(self.export('sync'),'sync')
        sync['tables']['source_checks']=[['geizhals','fake',100,101,None,161,0,None]]
        with self.assertRaises(ValueError):
            packages.restore(self.path,sync)
        self.assertIsNone(backups.private_dir(self.path))

    def test_read_only_diagnosis_independent_of_capacity(self):
        from wish_store import add_wish
        from unittest.mock import patch
        with closing(open_web_db(self.path)) as db:
            add_wish(db,'SecretSyntheticTitle')
            add_wish(db,'Valid')
            with db:
                db.execute('UPDATE wishes SET title=? WHERE id=1',('SecretSyntheticTitle'+'x'*2049,))
            before=list(db.iterdump())
        with patch.object(packages,'MAX_BYTES',10),patch.object(packages,'MAX_ROWS',1):
            result=packages.diagnose(self.path,'personal')
        self.assertEqual(result['checked_rows'],2)
        self.assertEqual(result['invalid_rows'],1)
        self.assertEqual(result['examples'],[{'table':'wishes','row':1}])
        self.assertNotIn('SecretSyntheticTitle',json.dumps(result))
        self.assertEqual(packages.diagnose(self.path,'sync')['checked_rows'],0)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)
        name=backups.create_backup(self.path)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(list(db.iterdump()),before)

    def test_direct_mutator_selection_types(self):
        from wish_store import add_wish,link
        from store_v2 import update_wish,add_existing_variant
        from wish_lifecycle import set_priority
        import organization as org
        import saved_views as views
        import personal_budgets as budgets
        import import_journal as journal
        from source_corrections import restore
        with closing(open_web_db(self.path)) as db:
            wid=add_wish(db,'Keep')
            vid=add_alternative(db,wid,'Brand','Model','Blue')
            oid=add_offer(db,wid,vid,'Shop','https://shop.example/a','new')
            lid=org.create(db,'category','Home')
            view=views.save(db,'Mine',views.DEFAULT)
            bid=budgets.create(db,'month','2027-01',100)
            for bad in (True,1.0,'1',2**63):
                actions=(
                    lambda: update_wish(db,bad,0,title='Changed',intent='want',research='idea'),
                    lambda: link(db,bad,vid),
                    lambda: add_existing_variant(db,bad,'Red'),
                    lambda: set_priority(db,bad,0,2),
                    lambda: add_alternative(db,bad,'B','M','D'),
                    lambda: add_offer(db,wid,bad,'Shop','https://shop.example/b','new'),
                    lambda: record(db,wid,bad,100,0,'in_stock',False,100),
                    lambda: org.rename(db,bad,0,'Changed'),
                    lambda: views.update(db,bad,0,'Changed',views.DEFAULT),
                    lambda: views.remove(db,bad,0),
                    lambda: budgets.update(db,bad,0,200),
                    lambda: budgets.remove(db,bad,0),
                    lambda: restore(db,wid,0,bad),
                    lambda: journal.forget(db,bad))
                before=list(db.iterdump())
                for action in actions:
                    with self.assertRaises(ValueError):
                        action()
                    self.assertEqual(list(db.iterdump()),before)
            for bad in (False,0.0,'0',2**63):
                before=list(db.iterdump())
                for action in (
                    lambda: set_priority(db,wid,bad,2),
                    lambda: org.rename(db,lid,bad,'Changed'),
                    lambda: views.update(db,view,bad,'Changed',views.DEFAULT),
                    lambda: budgets.update(db,bid,bad,200),
                    lambda: add_offer(db,wid,vid,'Shop','https://shop.example/b','new',expected_variant_revision=bad),
                    lambda: record(db,wid,oid,100,0,'in_stock',False,100,expected_revision=bad)):
                    with self.assertRaises(ValueError):
                        action()
                    self.assertEqual(list(db.iterdump()),before)
            with self.assertRaises(ValueError):
                add_alternative(db,wid,'B','M','D',gtin=False)
            self.assertEqual(inspect(db),2)
            self.assertEqual(len(packages.decode(packages.export(db,'personal'),'personal')['tables']['wishes']),1)

    def test_invalid_diagnostic_and_types(self):
        data=json.loads(self.export('sync'))
        data['tables']['source_checks']=[['geizhals','running',100,None,None,160,None,None]]
        self.assertEqual(self.upload(packages.encode(data),'sync')[0],400)
        self.add()
        data=json.loads(self.export('personal'))
        data['tables']['wishes'][0][-1]=True
        self.assertEqual(self.upload(packages.encode(data),'personal')[0],400)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
