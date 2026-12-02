"""Synthetic loopback authentication and isolation regressions."""
import http.client
import re
import secrets
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import Mock, patch

from web_auth import Auth, AuthError, make_verifier, write_verifier, load_verifier, ATTEMPTS, IDLE, ABSOLUTE, MAX_CHALLENGES, MAX_SESSIONS
from web_preview import make_server,open_web_db
from web_http import BODY_DEADLINE, FormRequestError, LocalHTTPHandler


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password=secrets.token_urlsafe(24)
        cls.verifier=make_verifier(cls.password)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite'
        with closing(open_web_db(self.path)):
            pass
        self.server=make_server(self.path,verifier=self.verifier)
        thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join,2)
        self.addCleanup(self.server.shutdown)

    def request(self,method,path,fields=None,cookie=None,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        h=dict(headers or {})
        if cookie:
            h['Cookie']=cookie
        if fields is not None:
            h['Content-Type']='application/x-www-form-urlencoded'
        try:
            c.request(method,path,None if fields is None else urlencode(fields),h)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()

    def challenge(self):
        status,h,body=self.request('GET','/login')
        self.assertEqual(status,200)
        return h['Set-Cookie'].split(';')[0],re.search(r'name="csrf" value="([^"]+)"',body).group(1)

    def login(self):
        pending,csrf=self.challenge()
        status,h,_=self.request('POST','/login',{'csrf':csrf,'password':self.password},pending)
        self.assertEqual(status,303)
        self.assertIn('HttpOnly',h['Set-Cookie'])
        self.assertIn('SameSite=Strict',h['Set-Cookie'])
        self.assertNotIn('Domain=',h['Set-Cookie'])
        active=h['Set-Cookie'].split(';')[0]
        self.assertNotEqual(pending,active)
        self.assertEqual(self.request('GET','/',cookie=pending)[0],303)
        status,_,body=self.request('GET','/',cookie=active)
        self.assertEqual(status,200)
        return active,re.search(r'name="csrf" value="([^"]+)"',body).group(1)

    def test_no_unauthenticated_database_or_download_access(self):
        with patch('web_get.open_web_db',side_effect=AssertionError('unauthenticated read')),patch('web_post.open_web_db',side_effect=AssertionError('unauthenticated write')):
            for path in ('/','/settings','/wish?id=1','/healthz?x=1','/import'):
                self.assertEqual(self.request('GET',path)[0],303)
            for path in ('/add','/backup-download','/package-export','/package-confirm'):
                self.assertEqual(self.request('POST',path,{'csrf':'bad'})[0],401)
            self.assertEqual(self.request('GET','/healthz')[0],200)

    def test_login_rotation_csrf_and_logout(self):
        a,token=self.login()
        b,other=self.login()
        self.assertNotEqual(token,other)
        fields={'csrf':token,'title':'Synthetic','intent':'want','research':'idea'}
        self.assertEqual(self.request('POST','/add',fields,b)[0],403)
        self.assertEqual(self.request('POST','/add',fields,a)[0],303)
        self.assertEqual(self.request('POST','/logout',{'csrf':other},a)[0],403)
        status,h,_=self.request('POST','/logout',{'csrf':token},a)
        self.assertEqual(status,303)
        self.assertIn('Max-Age=0',h['Set-Cookie'])
        self.assertEqual(self.request('POST','/add',fields,a)[0],401)
        self.assertEqual(self.request('GET','/',cookie=b)[0],200)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)

    def test_login_challenge_and_duplicate_cookie(self):
        pending,csrf=self.challenge()
        fields={'csrf':csrf,'password':self.password}
        self.assertEqual(self.request('POST','/login',fields)[0],403)
        self.assertEqual(self.request('POST','/login',fields,pending+'; '+pending)[0],403)
        self.assertEqual(self.request('POST','/login',dict(fields,csrf='wrong'),pending)[0],403)
        self.assertEqual(self.request('POST','/login',fields,pending,{'Origin':'https://example.test'})[0],403)
        self.assertEqual(self.request('POST','/login',fields,pending)[0],303)
        self.assertEqual(self.request('POST','/login',fields,pending)[0],403)

    def test_attempt_limit_and_expiration(self):
        now=[0]
        auth=Auth(self.path,self.verifier,clock=lambda:now[0])
        for _ in range(ATTEMPTS):
            key,csrf=auth.challenge()
            with self.assertRaises(AuthError) as err:
                auth.login(key,csrf,'wrong')
            self.assertEqual(err.exception.status,401)
        key,csrf=auth.challenge()
        with self.assertRaises(AuthError) as err:
            auth.login(key,csrf,self.password)
        self.assertEqual(err.exception.status,429)
        now[0]=60
        key,csrf=auth.challenge()
        active=auth.login(key,csrf,self.password)
        self.assertIsNotNone(auth.session(active))
        now[0]+=IDLE
        self.assertIsNone(auth.session(active))

    def test_session_state_capacity_and_absolute_expiry(self):
        now=[0]
        auth=Auth(self.path,self.verifier,clock=lambda:now[0])
        keys=[]
        for _ in range(MAX_SESSIONS):
            key,csrf=auth.challenge()
            keys.append(auth.login(key,csrf,self.password))
        a,b=map(auth.session,keys)
        a.staged_package['test']=1
        a.staged_organization['test']=1
        self.assertFalse(b.staged_package)
        self.assertFalse(b.staged_organization)
        key,csrf=auth.challenge()
        with self.assertRaises(AuthError):
            auth.login(key,csrf,self.password)
        for t in range(IDLE-1,ABSOLUTE,IDLE-1):
            now[0]=t
            self.assertIsNotNone(auth.session(keys[0]))
        now[0]=ABSOLUTE
        self.assertIsNone(auth.session(keys[0]))
        self.assertIsNone(auth.session(keys[1]))
        for _ in range(MAX_CHALLENGES):
            auth.challenge()
        with self.assertRaises(AuthError):
            auth.challenge()

    def test_full_session_capacity_skips_password_work(self):
        class CountingVerifier:
            calls=0
            def check(self,password):
                self.calls+=1
                return password=='valid'
        verifier=CountingVerifier()
        now=[0]
        auth=Auth(self.path,verifier,clock=lambda:now[0])
        active=[]
        for _ in range(MAX_SESSIONS):
            key,csrf=auth.challenge()
            active.append(auth.login(key,csrf,'valid'))
        for _ in range(ATTEMPTS+1):
            key,csrf=auth.challenge()
            with self.assertRaises(AuthError) as err:
                auth.login(key,csrf,'wrong')
            self.assertEqual(err.exception.status,429)
            self.assertIsNone(auth.challenge_csrf(key))
        self.assertEqual(verifier.calls,MAX_SESSIONS)
        self.assertEqual(len(auth.attempts),MAX_SESSIONS)
        self.assertTrue(all(auth.session(key) is not None for key in active))
        auth.logout(active[0])
        key,csrf=auth.challenge()
        self.assertIsNotNone(auth.session(auth.login(key,csrf,'valid')))
        self.assertEqual(verifier.calls,MAX_SESSIONS+1)

    def test_concurrent_verification_is_bounded_and_releases_lock(self):
        entered,release=threading.Event(),threading.Event()
        class BlockingVerifier:
            def check(self,password):
                entered.set()
                if not release.wait(4):
                    raise AssertionError('verification was not released')
                if password=='error':
                    raise ValueError('synthetic verifier error')
                return True
        auth=Auth(self.path,BlockingVerifier(),clock=lambda:0)
        first,csrf=auth.challenge()
        errors=[]
        def run():
            try:
                auth.login(first,csrf,'error')
            except Exception as error:
                errors.append(error)
        thread=threading.Thread(target=run,daemon=True)
        thread.start()
        try:
            self.assertTrue(entered.wait(3))
            key,token=auth.challenge()
            with self.assertRaises(AuthError) as err:
                auth.login(key,token,'valid')
            self.assertEqual(err.exception.status,429)
            self.assertIsNone(auth.challenge_csrf(key))
            self.assertEqual(len(auth.attempts),1)
        finally:
            release.set()
            thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertEqual(len(errors),1)
        self.assertIsInstance(errors[0],ValueError)
        key,token=auth.challenge()
        self.assertIsNotNone(auth.session(auth.login(key,token,'valid')))
        self.assertEqual(len(auth.attempts),2)

    def test_challenge_capacity_and_expiry_do_not_evict(self):
        now=[0]
        auth=Auth(self.path,self.verifier,clock=lambda:now[0])
        challenges=[auth.challenge() for _ in range(MAX_CHALLENGES)]
        with self.assertRaises(AuthError) as err:
            auth.challenge()
        self.assertEqual(err.exception.status,429)
        for key,csrf in challenges:
            self.assertEqual(auth.challenge_csrf(key),csrf)
        from web_auth import CHALLENGE_TTL
        now[0]=CHALLENGE_TTL
        for key,csrf in challenges:
            self.assertIsNone(auth.challenge_csrf(key))
        self.assertIsNotNone(auth.challenge_csrf(auth.challenge()[0]))
        self.assertFalse(auth.attempts)

    def test_body_deadline_rejects_before_database_and_recovers(self):
        cookie,csrf=self.login()
        fields={'csrf':csrf,'title':'Synthetic','intent':'want','research':'idea'}
        with patch('web_http.monotonic',side_effect=[0,0,BODY_DEADLINE]),patch('web_post.open_web_db',side_effect=AssertionError('expired body must not reach database')):
            self.assertEqual(self.request('POST','/add',fields,cookie)[0],408)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],0)
        self.assertEqual(self.request('POST','/add',fields,cookie)[0],303)

    def test_private_verifier_file(self):
        path=self.path.with_name('verifier.json')
        write_verifier(path,self.verifier)
        self.assertTrue(load_verifier(path).check(self.password))
        self.assertNotIn(self.password,path.read_text())
        with self.assertRaises(FileExistsError):
            write_verifier(path,self.verifier)
        link=path.with_name('link')
        link.symlink_to(path)
        with self.assertRaises(OSError):
            load_verifier(link)
        path.chmod(0o644)
        with self.assertRaises(ValueError):
            load_verifier(path)


class BodyDeadlineTests(unittest.TestCase):
    def handler(self):
        handler=object.__new__(LocalHTTPHandler)
        handler.connection=Mock()
        handler.connection.gettimeout.return_value=10
        handler.rfile=Mock()
        handler.close_connection=False
        return handler

    def test_fragmented_body_and_timeout_restoration(self):
        handler=self.handler()
        handler.rfile.read1.side_effect=[b'ab',b'cd']
        with patch('web_http.monotonic',side_effect=[0,0,1,1,2]):
            self.assertEqual(handler.read_body(4),b'abcd')
        self.assertEqual([c.args[0] for c in handler.rfile.read1.call_args_list],[4,2])
        handler.connection.settimeout.assert_called_with(10)
        self.assertFalse(handler.close_connection)

    def test_trickle_cannot_extend_total_deadline(self):
        handler=self.handler()
        handler.rfile.read1.return_value=b'x'
        with patch('web_http.monotonic',side_effect=[0,0,BODY_DEADLINE-1,BODY_DEADLINE-1,BODY_DEADLINE]):
            with self.assertRaises(FormRequestError) as error:
                handler.read_body(3)
        self.assertEqual(error.exception.status,408)
        self.assertTrue(handler.close_connection)
        self.assertEqual(handler.rfile.read1.call_count,2)
        self.assertEqual([c.args[0] for c in handler.connection.settimeout.call_args_list],[10,1,10])

    def test_idle_timeout_and_eof(self):
        handler=self.handler()
        handler.rfile.read1.side_effect=TimeoutError
        with self.assertRaises(FormRequestError) as error:
            handler.read_body(4)
        self.assertEqual(error.exception.status,408)
        self.assertTrue(handler.close_connection)
        handler.connection.settimeout.assert_called_with(10)
        handler=self.handler()
        handler.rfile.read1.side_effect=[b'a',b'']
        self.assertEqual(handler.read_body(4),b'a')
        handler.connection.settimeout.assert_called_with(10)


if __name__=='__main__':
    from test_import_session import Tests as ImportSessionTests
    from test_transient_expiry import TransientExpiryTests
    from test_header_deadline import HeaderDeadlineTests
    from test_verifier_publication import VerifierPublicationTests
    from test_verifier_rotation import RotationTests as VerifierRotationTests
    from test_rotation_cli import RotationCLITests
    from test_rotation_transaction import RotationTransactionTests
    unittest.main()
