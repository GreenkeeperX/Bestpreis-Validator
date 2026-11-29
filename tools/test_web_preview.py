"""HTTP and import regression tests for the local web preview."""
import http.client
import re
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode

from web_preview import make_server, open_web_db, parse_import, import_rows, price_input


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'web.sqlite'
        with closing(open_web_db(self.path)):
            pass
        self.server=make_server(self.path)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(self.server.shutdown)
        _,_,body=self.request('GET','/')
        self.csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)

    def request(self,method,path,fields=None,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            h=dict(headers or {})
            body=None if fields is None else urlencode(fields)
            if fields is not None:
                h['Content-Type']='application/x-www-form-urlencoded'
            c.request(method,path,body,h)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()

    def post(self,path,**fields):
        return self.request('POST',path,{'csrf':self.csrf,**fields})

    def add(self,title='SSD'):
        return self.post('/add',title=title,intent='must',research='research',target='110,99',notes='Test')

    def test_healthz_is_local_liveness_without_database_access(self):
        from unittest.mock import patch
        with patch('web_get.open_web_db',side_effect=AssertionError('health must not open database')):
            status,headers,body=self.request('GET','/healthz')
            self.assertEqual(status,200)
            self.assertIn('OK',body)
            self.assertEqual(headers['Cache-Control'],'no-store')
            self.assertEqual(self.request('GET','/healthz',headers={'Host':'evil.example'})[0],403)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM wishes').fetchone()[0],0)

    def test_extracted_ui_helpers_keep_public_entry_points(self):
        import web_preview as web
        import web_common as common
        import web_settings as settings
        for name in ('esc','price_input','price_text','options','page','money','source_link','signed_money'):
            self.assertIs(getattr(web,name),getattr(common,name))
        for name in ('settings_panel','backup_panel','package_panel'):
            self.assertIs(getattr(web,name),getattr(settings,name))
        self.assertEqual(common.esc('<script>'), '&lt;script&gt;')
        self.assertEqual(common.price_input('12,34'),1234)
        self.assertEqual(common.source_link('javascript:alert(1)','<unsafe>'),'&lt;unsafe&gt;')
        status,_,body=self.request('GET','/settings')
        self.assertEqual(status,200)
        self.assertIn('Betriebsstatus und Quellen',body)
        self.assertIn('Sicherung und Wiederherstellung',body)
        self.assertIn('Getrennte Datenpakete (JSON)',body)
        self.assertIn('name="csrf" value="'+self.csrf+'"',body)

    def test_extracted_price_purchase_planning_renderers(self):
        import web_preview as web
        import web_prices
        import web_purchases
        import web_planning
        import web_common
        for module,names in (
            (web_prices,('price_panel','variant_manage_page','offer_manage_page','price_history_page','observation_changes_page')),
            (web_purchases,('purchase_record_table','purchase_history_panel','purchase_history_page','purchase_changes_page')),
            (web_planning,('planning_panel','planning_page','planning_summary_page','budget_page')),
            (web_common,('INTENTS','RESEARCH')),
        ):
            for name in names:
                self.assertIs(getattr(web,name),getattr(module,name))
        self.assertEqual(self.add('<Test>')[0],303)
        with closing(open_web_db(self.path)) as db:
            from manual_prices import add_alternative, add_offer, record
            vid=add_alternative(db,1,'Maker','Model','Variant')
            oid=add_offer(db,1,vid,'Shop','https://shop.example/a','new')
            record(db,1,oid,1000,200,'in_stock',False,100)
            obs=db.execute('SELECT id FROM price_observations').fetchone()[0]
            w=dict(db.execute('SELECT * FROM wishes WHERE id=1').fetchone())
            db.execute('PRAGMA query_only=ON')
            before=list(db.iterdump())
            for body,fragment in (
                (web_prices.price_panel(db,1,self.csrf,None),'Produktalternativen und Angebote'),
                (web_prices.variant_manage_page(db,{'wish_id':['1'],'variant_id':[str(vid)]},self.csrf),'Variante'),
                (web_prices.offer_manage_page(db,{'wish_id':['1'],'offer_id':[str(oid)]},self.csrf),'variant_revision'),
                (web_prices.price_history_page(db,{'wish_id':['1'],'offer_id':[str(oid)]},self.csrf),'variant_revision'),
                (web_prices.observation_changes_page(db,{'wish_id':['1'],'id':[str(obs)]}),'Änderungshistorie'),
                (web_purchases.purchase_history_panel(db,w,self.csrf),'Kaufhistorie'),
                (web_purchases.purchase_history_page(db,{},self.csrf),'Kaufhistorie'),
                (web_planning.planning_panel(db,w,self.csrf),'Kaufplanung'),
                (web_planning.planning_page(db,{}),'Kaufplanung'),
                (web_planning.planning_summary_page(db,{}),'Kostenübersichten'),
                (web_planning.budget_page(db,{},self.csrf),'Persönliche Budgets'),
            ):
                self.assertIn(fragment,body)
            self.assertEqual(list(db.iterdump()),before)
        for route in ('/wish?id=1','/variant-manage?wish_id=1&variant_id='+str(vid),
                      '/offer-manage?wish_id=1&offer_id='+str(oid),
                      '/price-history?wish_id=1&offer_id='+str(oid),
                      '/observation-changes?wish_id=1&id='+str(obs),
                      '/purchase-history','/planning','/planning-summary','/budgets'):
            with self.subTest(route=route):
                self.assertEqual(self.request('GET',route)[0],200)

    def test_extracted_organization_import_wish_renderers(self):
        import web_preview as web
        import web_organization
        import web_import
        import web_wishes
        import import_journal as journal
        from wish_lifecycle import list_wishes
        for module,names in (
            (web_organization,('org_options','organization_panel','organization_manager','group_panel','bulk_org_selection','bulk_org_form','bulk_org_preview_page')),
            (web_import,('browser_export_panel','import_form','preview_page','journal_panel','import_detail','result_page')),
            (web_wishes,('wish_form','decision_panel','correction_form','correction_history','WISH_COLUMNS','selected_columns','columns_panel','saved_views_panel','wish_page_details','wish_table','wish_table_rows')),
        ):
            for name in names:
                self.assertIs(getattr(web,name),getattr(module,name))
        self.assertEqual(self.add('<Test>')[0],303)
        with closing(open_web_db(self.path)) as db:
            with journal.transaction(db):
                bid=journal.create(db,[('https://shop.example/a','Test','List')],{'total':1,'duplicates':0,'rejected':0},None)
                body=web_import.preview_page(db,bid,self.csrf)
                self.assertIn('Importvorschau',body)
                self.assertIn('name="csrf" value="'+self.csrf+'"',body)
            self.assertIsNotNone(db.execute('SELECT preview_key FROM import_batches').fetchone()[0])
            # The bulk preview reserves a writer transaction for consistency,
            # but must not change any persistent row.
            before=list(db.iterdump())
            self.assertIn('Massenorganisation',web_organization.bulk_org_form(db,self.csrf,[(1,0)]))
            self.assertEqual(list(db.iterdump()),before)
            self.assertFalse(db.in_transaction)
            w=dict(db.execute('SELECT * FROM wishes WHERE id=1').fetchone())
            db.execute('PRAGMA query_only=ON')
            before=list(db.iterdump())
            rows=list_wishes(db,organization=True,reminders=True)
            for body,fragment in (
                (web_organization.organization_panel(db,w,self.csrf),'Kategorie'),
                (web_organization.organization_manager(db,self.csrf),'Kaufprojekte'),
                (web_organization.group_panel(db,{'archived':0}),'Gruppenübersicht'),
                (web_import.journal_panel(db,self.csrf),'Importjournal'),
                (web_import.import_detail(db,bid,0),'Importjournal'),
                (web_wishes.wish_form(self.csrf,w),'&lt;Test&gt;'),
                (web_wishes.decision_panel(db,w,self.csrf),'Entscheidungsprotokoll'),
                (web_wishes.correction_history(db,w,self.csrf,0),'Quellenkorrekturen'),
                (web_wishes.wish_table(db,rows,self.csrf,{'columns':'','sort':'id','dir':'desc'}),'&lt;Test&gt;'),
            ):
                self.assertIn(fragment,body)
            self.assertEqual(list(db.iterdump()),before)
        for route in ('/','/wish?id=1','/organization','/import','/import-detail?id='+str(bid)):
            self.assertEqual(self.request('GET',route)[0],200)

    def test_server_transient_state_isolation(self):
        from web_state import ServerState
        from organization import create
        first,second=ServerState(self.path),ServerState(self.path)
        self.assertNotEqual(first.token,second.token)
        first.staged_package['test']=True
        first.staged_organization['test']=True
        self.assertEqual(second.staged_package,{})
        self.assertEqual(second.staged_organization,{})
        for name in ('package_lock','organization_lock'):
            self.assertIsNot(getattr(first,name),getattr(second,name))
        self.assertEqual(self.add()[0],303)
        with closing(open_web_db(self.path)) as db:
            category=create(db,'category','Test')
        status,_,body=self.post('/organization-bulk-preview',selection='1:0',category=category,project='keep')
        self.assertEqual(status,200)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        other=make_server(self.path)
        thread=threading.Thread(target=other.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(other.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(other.shutdown)
        original=self.server
        try:
            self.server=other
            status,_,body=self.request('GET','/')
            self.assertEqual(status,200)
            other_csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
            self.assertNotEqual(other_csrf,self.csrf)
            self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],403)
            self.assertEqual(self.request('POST','/organization-bulk-confirm',{'csrf':other_csrf,'key':key})[0],409)
        finally:
            self.server=original
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],200)
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],409)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT label_id FROM wish_labels').fetchone()[0],category)

    def test_exact_post_route_registration(self):
        from web_mutations import MUTATION_ROUTES, ROUTE_GROUPS
        from web_storage_routes import PACKAGE_ROUTES, BACKUP_ROUTES
        self.assertEqual(len(ROUTE_GROUPS),6)
        self.assertEqual(len(MUTATION_ROUTES),46)
        self.assertEqual(len(PACKAGE_ROUTES),4)
        self.assertEqual(len(BACKUP_ROUTES),5)
        self.assertFalse(set(MUTATION_ROUTES)&(PACKAGE_ROUTES|BACKUP_ROUTES))
        self.assertFalse(PACKAGE_ROUTES&BACKUP_ROUTES)
        self.assertEqual(self.add()[0],303)
        with closing(open_web_db(self.path)) as db:
            before=list(db.iterdump())
        for route in ('/add/','/add?x=1','/unknown','/package-confirm/'):
            self.assertEqual(self.post(route,title='Unexpected')[0],404)
        self.assertEqual(self.request('POST','/unknown',{'csrf':'bad'})[0],403)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(list(db.iterdump()),before)

    def test_web_benchmark_smoke(self):
        from benchmark_web import benchmark
        report=benchmark(12,1,(('list','/'),('detail','/wish?id=1'),('budgets','/budgets?kind=category')))
        self.assertEqual(report['counts']['wishes'],12)
        self.assertEqual(report['counts']['alternatives'],29)
        self.assertEqual(report['counts']['source_evidence'],24)
        self.assertEqual(report['counts']['price_observations'],2570)
        for sample in report['routes'].values():
            self.assertGreater(sample['response_bytes'],0)
            self.assertGreater(sample['route_sql_statements'],0)
            self.assertGreater(sample['python_peak_bytes'],0)
            self.assertGreaterEqual(sample['median_ms'],0)
        self.assertGreater(report['routes']['detail']['response_bytes'],report['routes']['list']['response_bytes'])
        # Structural bounds, not timing gates: 72 offer histories must not
        # be loaded eagerly (baseline was 326 SQL statements / 384941 bytes).
        self.assertLess(report['routes']['detail']['route_sql_statements'],80)
        self.assertLess(report['routes']['detail']['response_bytes'],100000)

    def test_add_edit_archive(self):
        self.assertEqual(self.add()[0],303)
        self.assertIn('110,99',self.request('GET','/')[2])
        f=dict(id=1,revision=0,title='Neue SSD',intent='want',research='decided',target='99',notes='Changed')
        self.assertEqual(self.post('/edit',**f,archived='1')[0],400)
        self.assertEqual(self.post('/edit',**f)[0],303)
        self.assertEqual(self.post('/decision',id=1,revision=1,action='archive')[0],303)
        self.assertNotIn('Neue SSD',self.request('GET','/')[2])
        self.assertIn('Neue SSD',self.request('GET','/?archived=1')[2])
        self.assertEqual(self.post('/edit',**f)[0],400)
        f['revision']=2
        self.assertEqual(self.post('/edit',**f)[0],303)
        self.assertNotIn('Neue SSD',self.request('GET','/')[2])
        self.assertEqual(self.post('/decision',id=1,revision=3,action='restore')[0],303)
        self.assertIn('Neue SSD',self.request('GET','/')[2])
        with closing(open_web_db(self.path)) as db:
            self.assertEqual([tuple(r) for r in db.execute('SELECT action,old_archived,new_archived FROM wish_decisions ORDER BY id')],[('archive',0,1),('restore',1,0)])

    def test_preview_commit_and_repeat(self):
        raw='title,url\nKamera,https://shop.example/p?variant=1\n'
        for expected in ('1 neu, 0','0 neu, 1'):
            status,_,body=self.post('/preview',raw=raw,mode='csv',source='Testquelle')
            self.assertEqual(status,200)
            key=re.search(r'name="key" value="([^"]+)"',body).group(1)
            if expected.startswith('1'):
                self.assertNotIn('Kamera',self.request('GET','/')[2])
            self.assertIn(expected,self.post('/commit',key=key)[2])
            self.assertEqual(self.post('/commit',key=key)[0],409)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT source FROM imported_links').fetchone()[0],'Testquelle')

    def test_security(self):
        self.assertEqual(self.request('GET','/',headers={'Host':'evil.example'})[0],403)
        self.assertEqual(self.request('POST','/add',{'csrf':'bad'})[0],403)
        self.assertEqual(self.add('<script>alert(1)</script>')[0],303)
        status,headers,body=self.request('GET','/')
        self.assertEqual(status,200)
        self.assertNotIn('<script>alert(1)</script>',body)
        self.assertIn('&lt;script&gt;',body)
        self.assertIn("default-src 'none'",headers['Content-Security-Policy'])

    def test_validation(self):
        for raw in ('javascript:alert(1)','https://user:pass@shop.example/a','https://shop.example/a\nnot-a-url'):
            self.assertEqual(self.post('/preview',raw=raw,mode='urls',source='test')[0],400)
        for price in ('1.234','-1','NaN','1e2'):
            with self.assertRaises(ValueError):
                price_input(price)
        self.assertEqual(price_input('0,01'),1)

    def test_exact_urls_and_manual_fields(self):
        rows=parse_import('https://shop.example/a?variant=1\nhttps://shop.example/a?variant=2\nhttps://shop.example/a?variant=1','urls','test')
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(import_rows(db,rows),(2,0))
            with db:
                db.execute("UPDATE wishes SET title='Manual',target_cents=123 WHERE id=1")
            self.assertEqual(import_rows(db,rows),(0,2))
            self.assertEqual(tuple(db.execute('SELECT title,target_cents FROM wishes WHERE id=1').fetchone()),('Manual',123))

    def test_filters_and_pagination(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'must','idea')",[(f'Item {i:03}',) for i in range(51)])
        body=self.request('GET','/?intent=must')[2]
        self.assertIn('Weiter',body)
        self.assertNotIn('Item 000',body)
        self.assertIn('Item 000',self.request('GET','/?intent=must&offset=50')[2])
        self.assertNotIn('Item 050',self.request('GET','/?q=Item+000')[2])

    def test_http_query_limits_and_invalid_encoding(self):
        from web_preview import MAX_QUERY_FIELDS
        self.assertEqual(self.request('GET','/?'+ '&'.join('x=1' for _ in range(MAX_QUERY_FIELDS+1)))[0],400)
        self.assertEqual(self.request('GET','/?q=%FF')[0],400)
        self.assertEqual(self.request('GET','/?q=')[0],200)

    def test_extracted_http_transport_and_form_boundaries(self):
        import web_preview as web
        import web_http
        self.assertIs(web.BoundedHTTPServer,web_http.BoundedHTTPServer)
        self.assertIsInstance(self.server,web_http.BoundedHTTPServer)
        for name in ('MAX_BODY','MAX_QUERY_FIELDS','MAX_CONNECTIONS','MAX_IMPORT_BODY'):
            self.assertEqual(getattr(web,name),getattr(web_http,name))
        for fields,headers,status in (
            ({'csrf':self.csrf},{'Transfer-Encoding':'chunked'},400),
            ({'csrf':self.csrf},{'Content-Length':str(web.MAX_BODY+1)},400),
            ([('csrf',self.csrf),('csrf',self.csrf)],{},400),
            ({'csrf':'invalid'},{},403),
        ):
            with self.subTest(fields=fields,headers=headers):
                actual,response,body=self.request('POST','/add',fields,headers)
                self.assertEqual(actual,status)
                self.assertEqual(response['Cache-Control'],'no-store')
                self.assertEqual(response['X-Content-Type-Options'],'nosniff')
                self.assertIn("default-src 'none'",response['Content-Security-Policy'])
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM wishes').fetchone()[0],0)
        self.assertEqual(self.add()[0],303)

    def test_connection_limit_and_recovery(self):
        # Deterministically exhaust all slots without races or sleeping sockets.
        from web_preview import MAX_CONNECTIONS
        for _ in range(MAX_CONNECTIONS):
            self.assertTrue(self.server.slots.acquire(timeout=5))
        try:
            c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
            try:
                c.connect()
                response=c.response_class(c.sock)
                response.begin()
                self.assertEqual(response.status,503)
                self.assertEqual(response.getheader('Retry-After'),'1')
                response.read()
            finally:
                c.close()
        finally:
            for _ in range(MAX_CONNECTIONS):
                self.server.slots.release()
        self.assertEqual(self.request('GET','/')[0],200)

    def test_page_details_query_count_and_bounds(self):
        from web_preview import wish_page_details
        from organization import create,assign
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",[(str(i),) for i in range(51)])
                # Each URL has an original anchor; additional owners/labels share it.
                db.executemany("INSERT INTO imported_links(url,wish_id,source,imported_at) VALUES (?,1,'A','2020-01-01 00:00:00')",
                               [(f'https://shop.example/{i:02}',) for i in range(12)])
                db.executemany("INSERT INTO source_evidence(wish_id,url,source,imported_at) VALUES (?,?,?,'2020-01-01 00:00:00')",
                               [(wid,f'https://shop.example/{i:02}',source) for wid in (1,50,51) for i in range(12) for source in ('B','A')])
            z=create(db,'tag','Zulu')
            a=create(db,'tag','Alpha')
            assign(db,1,0,None,None,[z,a])
            rows=db.execute('SELECT id FROM wishes ORDER BY id LIMIT 50').fetchall()
            statements=[]
            db.set_trace_callback(statements.append)
            data=wish_page_details(db,rows)
            db.set_trace_callback(None)
            self.assertEqual(len(statements),3)
            self.assertEqual(len(data),50)
            self.assertNotIn(51,data)
            for wid in (1,50):
                self.assertEqual(data[wid]['count'],12)
                self.assertEqual(data[wid]['links'],[(f'https://shop.example/{i:02}','A') for i in range(10)])
            self.assertEqual(data[1]['tags'],['Alpha','Zulu'])
            self.assertEqual(data[2],{'count':0,'links':[],'tags':[]})
            self.assertEqual(wish_page_details(db,[]),{})
            with self.assertRaises(ValueError):
                wish_page_details(db,db.execute('SELECT id FROM wishes').fetchall())

    def test_out_of_range_sqlite_id_returns_validation_error(self):
        self.add()
        too_big=2**63
        self.assertEqual(self.request('GET',f'/wish?id={too_big}')[0],400)
        self.assertEqual(self.post('/edit',id=too_big,revision=0,title='Other',intent='must',research='idea',notes='',target='')[0],400)
        self.assertIn('SSD',self.request('GET','/')[2])



    def test_post_exact_origin_and_fetch_metadata(self):
        port=self.server.server_port
        own=f'http://127.0.0.1:{port}'
        fields={'csrf':self.csrf,'title':'Origin test','intent':'want','research':'idea'}
        for headers in (
            {'Origin':'null'}, {'Origin':'https://evil.example'},
            {'Origin':f'http://localhost:{port}'},
            {'Origin':own+'/'}, {'Origin':own+', '+own},
            {'Referer':'https://evil.example/'},
            {'Referer':own+'@evil.example/'},
            {'Sec-Fetch-Site':'cross-site'}, {'Sec-Fetch-Site':'same-site'},
            {'Origin':own,'Referer':'https://evil.example/'},
        ):
            with self.subTest(headers=headers):
                self.assertEqual(self.request('POST','/add',fields,headers)[0],403)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
        self.assertEqual(self.request('POST','/add',fields,{'Origin':own,'Referer':own+'/','Sec-Fetch-Site':'same-origin'})[0],303)
        self.assertEqual(self.add('Native client')[0],303)

    def test_forwarded_headers_do_not_enable_proxy_mode(self):
        from unittest.mock import patch
        for headers in ({'Forwarded':'proto=https;host=example.test'},
                        {'X-Forwarded-Host':'example.test'},
                        {'X-Forwarded-Proto':'https'},
                        {'X-Forwarded-For':'192.0.2.1'}):
            with self.subTest(headers=headers):
                with patch('web_get.open_web_db',side_effect=AssertionError('unexpected database access')):
                    self.assertEqual(self.request('GET','/',headers=headers)[0],403)
                self.assertEqual(self.request('POST','/add',{'csrf':self.csrf},headers)[0],403)

    def test_ambiguous_request_headers(self):
        def raw(method,target,headers,body=b''):
            c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
            try:
                c.putrequest(method,target,skip_host=True)
                for k,v in headers:
                    c.putheader(k,v)
                c.endheaders(body)
                r=c.getresponse()
                status=r.status
                r.read()
                return status
            finally:
                c.close()
        host=('Host',f'127.0.0.1:{self.server.server_port}')
        ct=('Content-Type','application/x-www-form-urlencoded')
        body=urlencode({'csrf':self.csrf,'title':'Rejected','intent':'want','research':'idea'}).encode()
        cl=('Content-Length',str(len(body)))
        self.assertEqual(raw('GET','/',[host,host]),403)
        self.assertEqual(raw('GET','/',[]),403)
        for headers in ([host,ct,cl,cl],[host,ct,ct,cl],
                        [host,ct,('Content-Length','+1')],
                        [host,ct,('Content-Length','01')],
                        [host,ct,cl,('Expect','100-continue')]):
            self.assertEqual(raw('POST','/add',headers,body),400)
        for header in ('Origin','Referer','Sec-Fetch-Site'):
            value={'Origin':'http://'+host[1],'Referer':'http://'+host[1]+'/','Sec-Fetch-Site':'same-origin'}[header]
            self.assertEqual(raw('POST','/add',[host,ct,cl,(header,value),(header,value)],body),403)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)

    def test_request_target_and_get_body_rejected_before_db(self):
        from unittest.mock import patch
        with patch('web_get.open_web_db',side_effect=AssertionError('unexpected database access')):
            for target in ('http://example.test/','//example.test/','/\\example.test/','/#fragment'):
                self.assertEqual(self.request('GET',target,headers={'Host':f'127.0.0.1:{self.server.server_port}'})[0],400)
            self.assertEqual(self.request('GET','/',headers={'Content-Length':'1'})[0],400)
            self.assertEqual(self.request('GET','/',headers={'Transfer-Encoding':'chunked'})[0],400)
        self.assertEqual(self.request('GET','/healthz')[0],200)


if __name__=='__main__':
    unittest.main()
