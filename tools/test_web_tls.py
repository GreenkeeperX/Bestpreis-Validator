"""Authenticated loopback TLS regression with disposable synthetic certificate."""
import http.client
import re
import secrets
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode

from web_auth import make_verifier
from web_preview import make_server,make_tls_context,open_web_db


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.cert=cls.root/'test-cert.pem'
        cls.key=cls.root/'test-key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1,DNS:localhost',
                        '-keyout',str(cls.key),'-out',str(cls.cert)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        cls.key.chmod(0o600)
        cls.password=secrets.token_urlsafe(24)
        cls.verifier=make_verifier(cls.password)
        cls.context=make_tls_context(cls.cert,cls.key)
        cls.client=ssl.create_default_context(cafile=str(cls.cert))

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite'
        with closing(open_web_db(self.path)):
            pass
        self.server=make_server(self.path,verifier=self.verifier,tls_context=self.context)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(self.server.shutdown)

    def request(self,method,path,fields=None,headers=None):
        c=http.client.HTTPSConnection('127.0.0.1',self.server.server_port,context=self.client,timeout=5)
        h=dict(headers or {})
        if fields is not None:
            h['Content-Type']='application/x-www-form-urlencoded'
        try:
            c.request(method,path,None if fields is None else urlencode(fields),h)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()

    def test_tls_requires_auth_and_private_key(self):
        with self.assertRaises(ValueError):
            make_server(self.path,tls_context=self.context)
        self.key.chmod(0o644)
        try:
            with self.assertRaises(ValueError):
                make_tls_context(self.cert,self.key)
        finally:
            self.key.chmod(0o600)
        self.assertEqual(self.context.minimum_version,ssl.TLSVersion.TLSv1_2)

    def test_tls_cookie_origin_and_logout(self):
        self.assertEqual(self.request('GET','/')[0],303)
        status,h,body=self.request('GET','/login')
        self.assertEqual(status,200)
        self.assertTrue(h['Set-Cookie'].startswith('__Host-BPVSession='))
        for attr in ('Secure','HttpOnly','SameSite=Strict','Path=/'):
            self.assertIn(attr,h['Set-Cookie'])
        pending=h['Set-Cookie'].split(';')[0]
        csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
        fields={'csrf':csrf,'password':self.password}
        origin=f'https://127.0.0.1:{self.server.server_port}'
        self.assertEqual(self.request('POST','/login',fields,{'Cookie':pending,'Origin':origin.replace('https:','http:')})[0],403)
        status,h,_=self.request('POST','/login',fields,{'Cookie':pending,'Origin':origin})
        self.assertEqual(status,303)
        active=h['Set-Cookie'].split(';')[0]
        self.assertEqual(self.request('GET','/',headers={'Cookie':active.replace('__Host-','')})[0],303)
        status,_,body=self.request('GET','/',headers={'Cookie':active})
        self.assertEqual(status,200)
        csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
        status,h,_=self.request('POST','/logout',{'csrf':csrf},{'Cookie':active,'Origin':origin,'Referer':origin+'/'})
        self.assertEqual(status,303)
        self.assertIn('Secure',h['Set-Cookie'])
        self.assertIn('Max-Age=0',h['Set-Cookie'])
        self.assertEqual(self.request('GET','/',headers={'Cookie':active})[0],303)

    def test_plaintext_untrusted_certificate_and_forwarded_rejected(self):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            with self.assertRaises((OSError,http.client.HTTPException)):
                c.request('GET','/healthz')
                c.getresponse()
        finally:
            c.close()
        c=http.client.HTTPSConnection('127.0.0.1',self.server.server_port,context=ssl.create_default_context(),timeout=5)
        try:
            with self.assertRaises(ssl.SSLCertVerificationError):
                c.request('GET','/healthz')
        finally:
            c.close()
        self.assertEqual(self.request('GET','/healthz',headers={'X-Forwarded-Proto':'https'})[0],403)
        self.assertEqual(self.request('GET','/healthz')[0],200)


if __name__=='__main__':
    unittest.main()
