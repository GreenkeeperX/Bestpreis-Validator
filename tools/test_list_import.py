"""File/list import tests, including HTTP upload and safe preview."""
import http.client
import re
import unittest
from contextlib import closing

import test_web_preview
from list_import import parse_list, ImportInputError, read_upload
from web_preview import open_web_db
from source_links import import_rows
from wish_lifecycle import decide

A='https://shop.example/a'
B='https://shop.example/b'
HTML='<!DOCTYPE NETSCAPE-Bookmark-file-1>\n<DL><p><DT><A HREF="'+A+'">A &amp; B</A><DT><A HREF="'+B+'">Other</A><DT><A HREF="'+A+'">Duplicate</A><DT><A HREF="javascript:alert(1)">Bad</A></DL>'
Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    add=Base.add

    def upload(self, data, filename='list.html', csrf=None, extra=(), mode='auto'):
        boundary='bpv-test-boundary'
        fields=[('csrf',self.csrf if csrf is None else csrf),('source','Imported list'),('mode',mode),*extra]
        body=b''
        for name,value in fields:
            body+=f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        body+=f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode()+data+b'\r\n'
        body+=f'--{boundary}--\r\n'.encode()
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            c.request('POST','/preview-file',body,{'Content-Type':'multipart/form-data; boundary='+boundary})
            r=c.getresponse()
            return r.status,r.read().decode()
        finally:
            c.close()

    def test_txt_csv_and_json(self):
        for mode,raw in [('urls',A+'\n'+B),('csv','\ufefftitle;url\nFirst;'+A+'\nSecond;'+B),('json','[{"title":"First","url":"'+A+'"},{"url":"'+B+'"}]')]:
            rows,stats=parse_list(raw,mode,'List')
            self.assertEqual([r[0] for r in rows],[A,B])
            self.assertEqual(stats,{'total':2,'rejected':0,'duplicates':0})

    def test_bookmark_counters_and_entities(self):
        rows,stats=parse_list(HTML,'bookmarks','List')
        self.assertEqual(rows,[(A,'A & B','List'),(B,'Other','List')])
        self.assertEqual(stats,{'total':4,'duplicates':1,'rejected':1})

    def test_malformed_or_overlimit(self):
        for raw,mode in [('{"url":"'+A+'"}','json'),('[{"url":"'+A+'","url":"'+B+'"}]','json'),('title,url\nTitle','csv'),('<a href="'+A+'">A</a>','bookmarks'),(HTML[:-20]+'<a href="'+A+'">','bookmarks'),(('\n'.join([A]*2001)),'urls'),('x'*1000001,'urls')]:
            with self.subTest(mode=mode):
                with self.assertRaises(ImportInputError):
                    parse_list(raw,mode,'List')

    def test_html_inert_and_unsafe_links(self):
        html='<!DOCTYPE NETSCAPE-Bookmark-file-1><DL><script>var x="<A HREF=\"'+B+'\">bad</A>";</script><DT><A HREF="'+A+'">&lt;script&gt;bad&lt;/script&gt;</A><DT><A HREF="file:///tmp/local">Private</A></DL>'
        rows,stats=parse_list(html,'bookmarks','List')
        self.assertEqual(rows,[(A,'<script>bad</script>','List')])
        self.assertEqual(stats['rejected'],1)

    def test_http_bookmark_preview_commit(self):
        status,body=self.upload(HTML.encode())
        self.assertEqual(status,200)
        self.assertIn('4 Listeneinträge',body)
        self.assertIn('1 doppelte',body)
        self.assertIn('1 abgewiesene',body)
        self.assertIn('A &amp; B',body)
        self.assertNotIn('javascript:alert',body)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        self.assertEqual(self.post('/commit',key=key)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)

    def test_http_upload_security(self):
        for data,filename,csrf,extra,mode in [
            (HTML.encode(),'x.html','bad',(),'auto'),
            (HTML.encode(),'x.exe',None,(),'auto'),
            (HTML.encode(),'x.html',None,(('source','duplicate'),),'auto'),
            (b'x'*1000001,'x.txt',None,(),'auto'),
            (b'\xff','x.txt',None,(),'auto'),
            (HTML.encode(),'x.html',None,(),'csv')]:
            with self.subTest(filename=filename,csrf=csrf,extra=extra):
                self.assertIn(self.upload(data,filename,csrf,extra,mode)[0],(400,403))
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)

    def test_http_explicit_assignment_preserves_discarded(self):
        with closing(open_web_db(self.path)) as db:
            import_rows(db,[(A,'Existing','Original')])
            decide(db,[(1,0)],'discard')
        status,body=self.upload(B.encode(),'list.txt',extra=(('target_id','1'),('target_revision','1')))
        self.assertEqual(status,200)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        self.assertEqual(self.post('/commit',key=key)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM source_evidence').fetchone()[0],2)
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'discarded')

    def test_external_search_links_are_explicit_and_encoded(self):
        self.add('Kamera & Objektiv')
        status,_,body=self.request('GET','/wish?id=1')
        self.assertEqual(status,200)
        self.assertIn('https://www.google.com/search?tbm=shop&amp;q=Kamera+%26+Objektiv',body)
        self.assertIn('https://www.mydealz.de/search?q=Kamera+%26+Objektiv',body)
        self.assertIn('Keine automatische Preisabfrage',body)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
