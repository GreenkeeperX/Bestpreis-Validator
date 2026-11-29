"""Header reception regression; disposable local endpoints only."""
import http.client
import re
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import Mock, patch

from web_auth import make_verifier
from web_http import HeaderDeadlineReader, HEADER_DEADLINE
from web_preview import make_server, make_tls_context, open_web_db


class HeaderDeadlineTests(unittest.TestCase):
    def reader(self):
        raw=Mock()
        raw.readinto.return_value=1
        connection=Mock()
        connection.gettimeout.return_value=10
        reader=HeaderDeadlineReader(raw,connection)
        self.addCleanup(reader.close)
        reader.deadline=HEADER_DEADLINE
        return reader,raw,connection

    def test_deadline_before_and_after_raw_read(self):
        reader,raw,connection=self.reader()
        with patch('web_http.header_clock',return_value=HEADER_DEADLINE):
            with self.assertRaises(TimeoutError):
                reader.readinto(bytearray(8))
        raw.readinto.assert_not_called()
        connection.settimeout.assert_not_called()
        with patch('web_http.header_clock',side_effect=[HEADER_DEADLINE-1,HEADER_DEADLINE]):
            with self.assertRaises(TimeoutError):
                reader.readinto(bytearray(8))
        self.assertEqual(raw.readinto.call_count,1)
        self.assertEqual([c.args[0] for c in connection.settimeout.call_args_list],[1,10])

    def test_inactivity_limit_and_raw_error_restore_timeout(self):
        reader,raw,connection=self.reader()
        with patch('web_http.header_clock',side_effect=[0,1]):
            self.assertEqual(reader.readinto(bytearray(8)),1)
        self.assertEqual([c.args[0] for c in connection.settimeout.call_args_list],[10,10])
        connection.reset_mock()
        raw.readinto.side_effect=TimeoutError
        with patch('web_http.header_clock',return_value=HEADER_DEADLINE-2):
            with self.assertRaises(TimeoutError):
                reader.readinto(bytearray(8))
        self.assertEqual([c.args[0] for c in connection.settimeout.call_args_list],[2,10])

    def test_body_read_does_not_use_header_clock(self):
        reader,raw,connection=self.reader()
        reader.deadline=None
        with patch('web_http.header_clock',side_effect=AssertionError('header clock used for body')):
            self.assertEqual(reader.readinto(bytearray(8)),1)
        connection.settimeout.assert_not_called()

    def test_local_transports_expire_and_recover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cert,key=root/'cert.pem',root/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                            '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                            '-keyout',str(key),'-out',str(cert)],check=True,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            key.chmod(0o600)
            tls=make_tls_context(cert,key)
            client=ssl.create_default_context(cafile=str(cert))
            password='synthetic-test-password'
            verifier=make_verifier(password)
            sockdir=root/'socket'
            sockdir.mkdir(mode=0o700)
            for mode in ('tcp','tls','unix'):
                with self.subTest(mode=mode):
                    db=root/(mode+'.sqlite')
                    with closing(open_web_db(db)):
                        pass
                    options=({'tls_context':tls} if mode=='tls' else
                             {'proxy_socket':sockdir/'app.sock','public_origin':'https://example.test'} if mode=='unix' else {})
                    with make_server(db,max_connections=1,verifier=verifier,**options) as server:
                        thread=threading.Thread(target=server.serve_forever,daemon=True)
                        thread.start()
                        host='example.test' if mode=='unix' else f'127.0.0.1:{server.server_port}'
                        def connect():
                            if mode=='unix':
                                s=socket.socket(socket.AF_UNIX)
                                s.settimeout(3)
                                s.connect(str(sockdir/'app.sock'))
                                return s
                            s=socket.create_connection(('127.0.0.1',server.server_port),timeout=3)
                            return client.wrap_socket(s,server_hostname='127.0.0.1') if mode=='tls' else s
                        def released():
                            self.assertTrue(server.slots.acquire(timeout=3),'worker did not release slot')
                            server.slots.release()
                        def request(method,path,fields=None,cookie=None):
                            body=urlencode(fields).encode() if fields is not None else b''
                            header=f'{method} {path} HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n'
                            if fields is not None:
                                header+=f'Content-Type: application/x-www-form-urlencoded\r\nContent-Length: {len(body)}\r\n'
                            if cookie:
                                header+=f'Cookie: {cookie}\r\n'
                            with connect() as s:
                                s.sendall(header.encode()+b'\r\n'+body)
                                response=http.client.HTTPResponse(s)
                                response.begin()
                                result=response.status,dict(response.getheaders()),response.read().decode()
                            released()
                            return result
                        try:
                            # Exercise real sockets with a deterministic clock crossing.
                            # Expired data must not reach any application route.
                            with patch('web_http.header_clock',side_effect=[0,0,HEADER_DEADLINE]),patch('web_preview.handle_get') as dispatch:
                                with connect() as s:
                                    s.sendall(f'GET /healthz HTTP/1.0\r\nHost: {host}\r\n\r\n'.encode())
                                    self.assertEqual(s.recv(1),b'')
                                released()
                                dispatch.assert_not_called()
                            # Independently verify a blocked read is released by the
                            # socket deadline rather than just a post-read clock check.
                            with patch('web_http.HEADER_DEADLINE',0.4),patch('web_preview.handle_get') as dispatch:
                                with connect() as s:
                                    s.sendall(f'GET /healthz HTTP/1.1\r\nHost: {host}\r\nX-Test: '.encode())
                                    self.assertEqual(s.recv(1),b'')
                                released()
                                dispatch.assert_not_called()
                            status,h,body=request('GET','/login')
                            self.assertEqual(status,200)
                            pending=h['Set-Cookie'].split(';')[0]
                            token=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
                            status,h,_=request('POST','/login',{'csrf':token,'password':password},pending)
                            self.assertEqual(status,303)
                            active=h['Set-Cookie'].split(';')[0]
                            status,_,body=request('GET','/',cookie=active)
                            self.assertEqual(status,200)
                            token=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
                            self.assertEqual(request('POST','/add',{'csrf':token,'title':'Synthetic','intent':'want','research':'idea'},active)[0],303)
                            with closing(open_web_db(db)) as conn:
                                self.assertEqual(conn.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
                        finally:
                            server.shutdown()
                            thread.join(3)
                        self.assertFalse(thread.is_alive())


if __name__=='__main__':
    unittest.main()
