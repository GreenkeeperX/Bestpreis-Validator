"""Private Unix backend tests; no external proxy or network exposure."""
import http.client
import os
import re
import secrets
import socket
import stat
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

from web_auth import make_verifier
from web_http import validate_public_origin
from web_preview import make_server,open_web_db


ORIGIN='https://bpv.example.test:8443'
HOST='bpv.example.test:8443'


class UnixConnection(http.client.HTTPConnection):
    def __init__(self,path):
        super().__init__(HOST,timeout=5)
        self.path=path

    def connect(self):
        self.sock=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(str(self.path))


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password=secrets.token_urlsafe(24)
        cls.verifier=make_verifier(cls.password)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'test.sqlite'
        self.sockdir=self.root/'socket'
        self.sockdir.mkdir(mode=0o700)
        self.sock=self.sockdir/'app.sock'
        with closing(open_web_db(self.path)):
            pass

    def start(self):
        server=make_server(self.path,verifier=self.verifier,proxy_socket=self.sock,public_origin=ORIGIN)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(server.shutdown)
        return server

    def request(self,method,path,fields=None,headers=None,*,headers_only=False):
        c=UnixConnection(self.sock)
        h=dict(headers or {})
        if fields is not None:
            h['Content-Type']='application/x-www-form-urlencoded'
        try:
            if headers_only:
                # A rejected request need not transmit a body. In particular,
                # Unix sockets can close before http.client sends its second
                # write, yielding BrokenPipeError instead of the HTTP status.
                if fields is None:
                    raise AssertionError('headers_only requires form fields')
                c.putrequest(method,path,skip_host='Host' in h)
                for key,value in h.items():
                    c.putheader(key,value)
                c.putheader('Content-Length',str(len(urlencode(fields).encode('ascii'))))
                c.endheaders()
            else:
                c.request(method,path,None if fields is None else urlencode(fields),h)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()

    def test_configuration_and_no_tcp_listener(self):
        for origin in ('http://bpv.example.test','https://bpv.example.test/',
                       'https://user@bpv.example.test','https://*.example.test',
                       'https://BPV.example.test','https://bpv.example.test:443',
                       'https://bpv.example.test:65536','https://a..test','https://a-.test',
                       'https://bpv.example.test?x=1'):
            with self.subTest(origin=origin),self.assertRaises(ValueError):
                validate_public_origin(origin)
        self.assertEqual(validate_public_origin(ORIGIN),ORIGIN)
        for kwargs in (dict(proxy_socket=self.sock),
                       dict(public_origin=ORIGIN),
                       dict(proxy_socket=self.sock,public_origin=ORIGIN)):
            with self.assertRaises(ValueError):
                make_server(self.path,**kwargs)
        server=self.start()
        self.assertEqual(server.socket.family,socket.AF_UNIX)
        self.assertEqual(server.socket.getsockname(),str(self.sock))
        self.assertEqual(stat.S_IMODE(self.sock.stat().st_mode),0o600)
        self.assertEqual(self.request('GET','/healthz')[0],200)

    def test_socket_permissions_collision_and_cleanup(self):
        def create():
            return make_server(self.path,verifier=self.verifier,proxy_socket=self.sock,public_origin=ORIGIN)
        self.sockdir.chmod(0o755)
        with self.assertRaises(ValueError):
            create()
        self.sockdir.chmod(0o700)
        self.sock.write_text('keep')
        with self.assertRaises(FileExistsError):
            create()
        self.assertEqual(self.sock.read_text(),'keep')
        self.sock.unlink()
        self.sock.symlink_to(self.root/'missing')
        with self.assertRaises(FileExistsError):
            create()
        self.sock.unlink()
        with create():
            self.assertTrue(self.sock.is_socket())
            with self.assertRaises(FileExistsError):
                create()
        self.assertFalse(os.path.lexists(self.sock))

    def test_proxy_origin_auth_and_cookie(self):
        self.start()
        with patch('web_get.open_web_db',side_effect=AssertionError('unexpected private read')):
            for headers in ({'Host':'localhost:8788'},{'Host':'evil.example.test'},
                            {'X-Forwarded-Proto':'https'},{'Forwarded':'proto=https'},
                            {'X-Forwarded-Host':HOST}):
                self.assertEqual(self.request('GET','/',headers=headers)[0],403)
            self.assertEqual(self.request('GET','/')[0],303)
        self.assertEqual(self.request('POST','/backup-download',{'csrf':'x'},headers_only=True)[0],401)
        status,h,body=self.request('GET','/login')
        self.assertEqual(status,200)
        self.assertTrue(h['Set-Cookie'].startswith('__Host-BPVSession='))
        self.assertIn('; Secure',h['Set-Cookie'])
        pending=h['Set-Cookie'].split(';')[0]
        csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
        fields={'csrf':csrf,'password':self.password}
        for origin in ('http://'+HOST,'https://evil.example.test','https://bpv.example.test'):
            self.assertEqual(self.request('POST','/login',fields,{'Cookie':pending,'Origin':origin},headers_only=True)[0],403)
        status,h,_=self.request('POST','/login',fields,{'Cookie':pending,'Origin':ORIGIN})
        self.assertEqual(status,303)
        active=h['Set-Cookie'].split(';')[0]
        status,_,body=self.request('GET','/',headers={'Cookie':active})
        self.assertEqual(status,200)
        csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
        fields={'csrf':csrf,'title':'Synthetic proxy','intent':'want','research':'idea'}
        self.assertEqual(self.request('POST','/add',fields,{'Cookie':active,'Origin':ORIGIN})[0],303)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual([row[0] for row in db.execute('SELECT title FROM wishes')],['Synthetic proxy'])


if __name__=='__main__':
    unittest.main()
