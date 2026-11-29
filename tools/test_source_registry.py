"""Offline diagnostics regression tests. No real network traffic in CI."""
import socket
import sqlite3
import subprocess
import unittest
from contextlib import closing
from unittest.mock import patch

import test_web_preview
from backup_db import inspect, snapshot
from source_registry import (SOURCES, public_addresses, run_worker, reserve, finish,
                             sample_summary, check_source, LEASE)
from web_schema import open_web_db

Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post

    def test_registry_alias_and_restrictions(self):
        self.assertEqual(SOURCES['optimizer'].host,'cashback-optimizer.de')
        self.assertIn('gitlab.io',SOURCES['optimizer'].alias)
        self.assertEqual([k for k,v in SOURCES.items() if v.mode=='http'],['diagnostic'])
        self.assertEqual(SOURCES['corporate'].mode,'none')

    def test_dns_rejects_mixed_and_private(self):
        def row(ip):
            return (socket.AF_INET,socket.SOCK_STREAM,socket.IPPROTO_TCP,'',(ip,443))
        with patch('source_registry.socket.getaddrinfo',return_value=[row('8.8.8.8')]):
            self.assertEqual(public_addresses('example.com')[0][-1],('8.8.8.8',443))
        for ip in ('127.0.0.1','10.0.0.1','169.254.169.254','224.0.0.1','192.0.2.1'):
            with patch('source_registry.socket.getaddrinfo',return_value=[row('8.8.8.8'),row(ip)]):
                with self.assertRaises(ValueError):
                    public_addresses('example.com')

    def test_worker_timeout_and_invalid_output(self):
        with patch('source_registry.subprocess.run',side_effect=subprocess.TimeoutExpired('test',12)):
            self.assertEqual(run_worker('geizhals')['status'],'timeout')
        with patch('source_registry.subprocess.run',return_value=subprocess.CompletedProcess([],0,b'{"status":"fake"}',b'')):
            self.assertEqual(run_worker('geizhals')['status'],'internal_error')

    def test_global_lock_and_persistent_cooldown(self):
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(reserve(db,'geizhals',100),'started')
            self.assertEqual(reserve(db,'idealo',101),'busy')
            self.assertTrue(finish(db,'geizhals',100,{'status':'tls_ok'},102,12))
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(reserve(db,'geizhals',103),'cooldown')
            self.assertEqual(reserve(db,'geizhals',162),'started')
            finish(db,'geizhals',162,{'status':'tls_error'},163,10)
            row=db.execute("SELECT status,last_success FROM source_checks WHERE source_id='geizhals'").fetchone()
            self.assertEqual(tuple(row),('tls_error',102))

    def test_expired_lease_and_retry_after(self):
        with closing(open_web_db(self.path)) as db:
            reserve(db,'geizhals',100)
            self.assertEqual(reserve(db,'diagnostic',100+LEASE),'started')
            self.assertFalse(finish(db,'geizhals',100,{'status':'tls_ok'},141,1))
            finish(db,'diagnostic',140,{'status':'http_blocked','http_status':429,'retry_after':7200},141,20)
            self.assertEqual(reserve(db,'diagnostic',7000),'cooldown')
            self.assertEqual(reserve(db,'diagnostic',7341),'started')

    def test_invalid_history_visible_and_blocks_network_not_backup(self):
        with closing(open_web_db(self.path)) as db,db:
            db.execute("INSERT INTO source_checks VALUES ('geizhals','tls_ok',100,101,101,999999999999999,0,NULL)")
            db.execute("INSERT INTO source_checks VALUES ('unknown','fake',100,101,NULL,160,0,NULL)")
        with patch('source_registry.run_worker') as worker:
            status,_,body=self.request('GET','/settings')
            self.assertEqual(status,200)
            self.assertIn('2 ungültige historische Quellenprüfungen',body)
            self.assertIn('Historischer Datensatz ungültig',body)
            self.assertNotIn('999999999999999',body)
            self.assertEqual(self.post('/source-check',source_id='idealo')[0],409)
            worker.assert_not_called()
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(reserve(db,'idealo',200),'invalid_history')
            before=list(db.iterdump())
        target=self.path.with_name('historical.sqlite')
        snapshot(self.path,target)
        with closing(open_web_db(target)) as db:
            self.assertEqual(list(db.iterdump()),before)

    def test_backward_clock_and_superseded_worker(self):
        from source_registry import invalid_checks
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(reserve(db,'geizhals',100),'started')
            self.assertTrue(finish(db,'geizhals',100,{'status':'tls_ok'},101,1))
            with patch('source_registry.time.time',side_effect=[200,190]),patch('source_registry.run_worker',return_value={'status':'tls_ok'}):
                self.assertEqual(check_source(db,'geizhals'),'finished')
            row=db.execute("SELECT status,started_at,finished_at,last_success,next_at FROM source_checks").fetchone()
            self.assertEqual(tuple(row),('internal_error',200,200,101,260))
            self.assertEqual(reserve(db,'geizhals',190),'cooldown')
            self.assertEqual(invalid_checks(db),(set(),0))
            def expire(_):
                with closing(open_web_db(self.path)) as other:
                    self.assertEqual(reserve(other,'idealo',300+LEASE),'started')
                return {'status':'tls_ok'}
            with patch('source_registry.time.time',side_effect=[300,341]),patch('source_registry.run_worker',side_effect=expire):
                self.assertEqual(check_source(db,'geizhals'),'superseded')
            self.assertEqual(db.execute("SELECT status FROM source_checks WHERE source_id='geizhals'").fetchone()[0],'timeout')

    def test_settings_no_network_and_csrf(self):
        with patch('source_registry.run_worker') as worker:
            status,_,body=self.request('GET','/settings')
            self.assertEqual(status,200)
            self.assertIn('Corporate Benefits',body)
            self.assertIn('Keine aktiven Live-Preisadapter',body)
            self.assertEqual(self.request('POST','/source-check',{'csrf':'bad','source_id':'geizhals'})[0],403)
            self.assertEqual(self.post('/source-check',source_id='https://127.0.0.1')[0],400)
            self.assertEqual(self.post('/source-check',source_id='corporate')[0],400)
            worker.assert_not_called()

    def test_http_check_persists_without_price_changes(self):
        with patch('source_registry.run_worker',return_value={'status':'tls_ok'}) as worker:
            self.assertEqual(self.post('/source-check',source_id='geizhals')[0],303)
            self.assertEqual(self.post('/source-check',source_id='geizhals')[0],409)
            worker.assert_called_once_with('geizhals')
        self.assertIn('DNS/TLS erfolgreich',self.request('GET','/settings')[2])
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM price_observations').fetchone()[0],0)

    def test_local_extraction(self):
        raw='<script type="application/ld+json">{"@type":"Product","mpn":"XYZ","offers":{"@type":"Offer","price":"19.99","priceCurrency":"EUR"}}</script>'
        self.assertEqual(sample_summary(raw)['count'],1)
        with patch('source_registry.run_worker') as worker:
            status,_,body=self.post('/source-sample',sample=raw)
            self.assertEqual(status,200)
            self.assertIn('1 unbestätigte Kandidaten',body)
            self.assertIn('Keine Live-Verifikation',body)
            worker.assert_not_called()

    def test_schema_v1_upgrade_backup(self):
        # Reconstruct the exact previous web layout (no diagnostic table).
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('DROP TABLE purchase_history')
            db.execute('DROP TABLE personal_budgets')
            db.execute('DROP TABLE purchase_plans')
            db.execute('DROP TABLE saved_views')
            db.execute('DROP TABLE reminder_changes')
            db.execute('DROP TABLE wish_reminders')
            db.execute('DROP TABLE reminder_preferences')
            db.execute('DROP TABLE organization_changes')
            db.execute('DROP TABLE wish_labels')
            db.execute('DROP TABLE organization_labels')
            db.execute('DROP TABLE source_changes')
            db.execute('DROP TABLE import_entries')
            db.execute('DROP TABLE import_batches')
            db.execute('DROP TABLE source_checks')
            db.execute('UPDATE web_schema SET version=1')
            db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Keep','must','idea')")
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Keep')
        backup,=list(self.path.parent.glob('*.pre-migration-*.sqlite'))
        with closing(sqlite3.connect(backup)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],1)
        target=self.path.with_name('copy.sqlite')
        snapshot(self.path,target)
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
