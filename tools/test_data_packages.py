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
