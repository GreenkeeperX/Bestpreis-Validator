"""Offline portal URL recognition and bounded, explicit page commits."""
import re
import unittest
from contextlib import closing

import test_list_import
import test_web_preview
from list_import import parse_list, ImportInputError
from portal_links import product_key, portal_url
from source_links import import_rows
from web_preview import open_web_db

Base=test_web_preview.Tests
G='https://geizhals.de/test-a123.html'
I='https://www.idealo.de/preisvergleich/OffersOfProduct/123_test.html'
A='https://www.amazon.de/dp/B012345678'


def key(body):
    return re.search(r'name="key" value="([^"]+)"',body).group(1)


def lines(n):
    return '\n'.join(f'https://shop.example/item/{i}' for i in range(n))


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    upload=test_list_import.Tests.upload

    def count(self):
        with closing(open_web_db(self.path)) as db:
            return db.execute('SELECT count(*) FROM wishes').fetchone()[0]

    def test_supported_identifiers(self):
        for url,provider,ident in [(G,'geizhals','123'),(I,'idealo','123'),(A,'amazon','B012345678'),
            ('https://www.amazon.de/test/gp/product/B012345678/ref=abc','amazon','B012345678')]:
            self.assertEqual(product_key(url),(provider,ident))

    def test_host_path_and_secret_rejection(self):
        for url in ['https://geizhals.de.evil.example/test-a123.html','https://geizhals.de@evil.example/test-a123.html',
                    '//geizhals.de/test-a123.html','https://geizhals.de:8443/test-a123.html','https://geizhals.de/wishlists/123',
                    G+'?sessionId=private',G+'#token=x','http://geizhals.de/test-a123.html','/../wishlists/123']:
            self.assertIsNone(portal_url(url,'geizhals'),url)
        self.assertEqual(portal_url('/test-a123.html?variant=blue','geizhals'),G+'?variant=blue')
        self.assertIsNone(portal_url(A,'geizhals'))

    def test_selected_html_filters(self):
        raw=f'<base href="https://evil.example/"><a href="/test-a123.html">Name</a><a href="{G}">duplicate</a><a href="{A}">other</a><a href="/wishlists/1">list</a><script><a href="/x-a999.html">bad</a></script>'
        rows,stats=parse_list(raw,'portal_geizhals','List')
        self.assertEqual(rows,[(G,'Name','List')])
        self.assertEqual(stats,{'total':4,'duplicates':1,'rejected':2})

    def test_portal_file_and_identity_hint_no_merge(self):
        raw=f'<a href="{A}">Product</a><a href="{A}?variant=blue">Other</a>'
        status,body=self.upload(raw.encode(),mode='portal_amazon')
        self.assertEqual(status,200)
        self.assertIn('Kennung B012345678',body)
        self.assertIn('keine automatische Zusammenführung',body)
        self.assertEqual(self.count(),0)
        self.assertEqual(self.post('/commit',key=key(body))[0],200)
        self.assertEqual(self.count(),2)
        self.assertIn('Kennung B012345678',self.request('GET','/wish?id=1')[2])

    def test_pages_confirm_individually(self):
        status,_,body=self.post('/preview',raw=lines(205),source='Big',mode='urls')
        self.assertEqual(status,200)
        self.assertIn('1–100 von 205',body)
        self.assertNotIn('https://shop.example/item/100<',body)
        first=key(body)
        self.assertEqual(self.count(),0)
        status,_,body=self.post('/commit',key=first)
        self.assertEqual(status,200)
        self.assertIn('101–200 von 205',body)
        self.assertEqual(self.count(),100)
        self.assertEqual(self.post('/commit',key=first)[0],409)
        status,_,body=self.post('/import-skip',key=key(body))
        self.assertEqual(status,200)
        self.assertIn('201–205 von 205',body)
        self.assertEqual(self.count(),100)
        status,_,body=self.post('/commit',key=key(body))
        self.assertEqual(status,200)
        self.assertIn('105 neu',body)
        self.assertIn('100 bewusst übersprungen',body)
        self.assertEqual(self.count(),105)

    def test_cancel_remainder(self):
        _,_,body=self.post('/preview',raw=lines(101),source='Big',mode='urls')
        _,_,body=self.post('/commit',key=key(body))
        self.assertEqual(self.post('/import-cancel',key=key(body))[0],200)
        self.assertEqual(self.count(),100)

    def test_stale_page_repreview(self):
        _,_,body=self.post('/preview',raw=lines(101),source='Big',mode='urls')
        k=key(body)
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/item/0','Existing','Other')])
        status,_,body=self.post('/commit',key=k)
        self.assertEqual(status,409)
        self.assertNotEqual(key(body),k)
        self.assertEqual(self.count(),1)
        status,_,body=self.post('/commit',key=key(body))
        self.assertEqual(status,200)
        self.assertIn('101–101 von 101',body)
        self.assertEqual(self.count(),100)

    def test_limits_and_large_target(self):
        self.assertEqual(len(parse_list(lines(2000),'urls','Big')[0]),2000)
        with self.assertRaises(ImportInputError):
            parse_list(lines(2001),'urls','Big')
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(G,'Existing','Other')])
        self.assertEqual(self.post('/preview',raw=lines(101),source='Big',mode='urls',target_id=1,target_revision=0)[0],400)
        self.assertEqual(self.count(),1)

    def test_big_upload(self):
        status,body=self.upload(lines(1500).encode(),'large.txt')
        self.assertEqual(status,200)
        self.assertIn('1–100 von 1500',body)
        self.assertEqual(self.count(),0)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
