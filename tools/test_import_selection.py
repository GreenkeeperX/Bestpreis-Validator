"""Offline HTTP selection and bookmarklet delivery regression tests."""
import re
import unittest
from contextlib import closing
from urllib.parse import unquote
from html import unescape

import test_web_preview
from browser_export import bookmarklet
from web_preview import open_web_db
from source_links import import_rows

Base=test_web_preview.Tests


def key(body):
    return re.search(r'name="key" value="([^"]+)"',body).group(1)


def lines(n):
    return '\n'.join(f'https://shop.example/item/{i}' for i in range(n))


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post

    def preview(self,n=3,**extra):
        status,_,body=self.post('/preview',raw=lines(n),source='Test',mode='urls',**extra)
        self.assertEqual(status,200)
        return body

    def select(self,k,*indices):
        return self.request('POST','/commit-selected',[('csrf',self.csrf),('key',k),*[('include',i) for i in indices]])

    def urls(self):
        with closing(open_web_db(self.path)) as db:
            return {r[0] for r in db.execute('SELECT url FROM imported_links')}

    def test_bookmarklet_display_not_execution(self):
        status,headers,body=self.request('GET','/import')
        self.assertEqual(status,200)
        self.assertIn("default-src 'none'",headers['Content-Security-Policy'])
        self.assertNotIn('<script',body)
        code=unescape(re.search(r'<textarea readonly rows="4">(.*?)</textarea>',body,re.S).group(1))
        self.assertEqual(code,bookmarklet())
        self.assertTrue(code.startswith('javascript:void('))
        self.assertIn('document.querySelectorAll',unquote(code))
        self.assertNotIn('fetch(',unquote(code))

    def test_selected_subset_and_replay(self):
        body=self.preview()
        self.assertEqual(body.count('name="include"'),3)
        k=key(body)
        status,_,result=self.select(k,2,0)
        self.assertEqual(status,200)
        self.assertIn('1 bewusst übersprungen',result)
        self.assertEqual(self.urls(),{'https://shop.example/item/0','https://shop.example/item/2'})
        self.assertEqual(self.select(k,1)[0],409)

    def test_bad_selection_does_not_consume_preview(self):
        k=key(self.preview())
        for values in [(),(0,0),(3,),(-1,),('01',),('foo',)]:
            self.assertEqual(self.select(k,*values)[0],400)
            self.assertEqual(self.urls(),set())
        self.assertEqual(self.select(k,1)[0],200)

    def test_all_100_checkboxes_and_page_count(self):
        k=key(self.preview(101))
        status,_,body=self.select(k,*range(100))
        self.assertEqual(status,200)
        self.assertIn('101–101 von 101',body)
        self.assertEqual(len(self.urls()),100)
        status,_,body=self.select(key(body),0)
        self.assertEqual(status,200)
        self.assertIn('101 neu',body)

    def test_whole_page_button_explicitly_includes_all(self):
        k=key(self.preview())
        self.assertEqual(self.post('/commit',key=k,include=1)[0],200)
        self.assertEqual(len(self.urls()),3)

    def test_selected_stale_no_write(self):
        k=key(self.preview())
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/item/0','Existing','Other')])
        status,_,body=self.select(k,0,2)
        self.assertEqual(status,409)
        self.assertEqual(len(self.urls()),1)
        self.assertNotEqual(key(body),k)
        self.assertEqual(self.select(key(body),2)[0],200)
        self.assertEqual(len(self.urls()),2)

    def test_unselected_conflict_does_not_modify_owner(self):
        k=key(self.preview())
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[('https://shop.example/item/0','Existing','Other')])
        self.assertEqual(self.select(k,1)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute("SELECT title FROM wishes WHERE id=1").fetchone()[0],'Existing')
            self.assertEqual(db.execute("SELECT count(*) FROM source_evidence WHERE wish_id=1").fetchone()[0],1)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
