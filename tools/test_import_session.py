import http.client
import re
import secrets
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch
from web_auth import Auth, IDLE, make_verifier
from web_preview import make_server,open_web_db
import import_journal as journal

def field(body,name):
    return re.search(r'name="'+name+r'" value="([^"]+)"',body).group(1)

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.password=secrets.token_urlsafe(24)
        cls.verifier=make_verifier(cls.password)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'test.sqlite'
        with closing(open_web_db(self.path)):
            pass
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.server=make_server(self.path,verifier=self.verifier)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(2)

    def req(self,method,path,fields=None,cookie=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        headers={}
        if cookie: headers['Cookie']=cookie
        if fields is not None: headers['Content-Type']='application/x-www-form-urlencoded'
        try:
            c.request(method,path,None if fields is None else urlencode(fields),headers)
            r=c.getresponse()
            return r.status,dict(r.getheaders()),r.read().decode()
        finally:
            c.close()

    def login(self):
        status,h,body=self.req('GET','/login')
        self.assertEqual(status,200)
        status,h,_=self.req('POST','/login',{'csrf':field(body,'csrf'),'password':self.password},h['Set-Cookie'].split(';')[0])
        self.assertEqual(status,303)
        cookie=h['Set-Cookie'].split(';')[0]
        status,_,body=self.req('GET','/',cookie=cookie)
        self.assertEqual(status,200)
        return cookie,field(body,'csrf')

    def post(self,session,path,**fields):
        cookie,csrf=session
        return self.req('POST',path,dict(fields,csrf=csrf),cookie)

    def preview(self,session,n=3):
        status,_,body=self.post(session,'/preview',raw='\n'.join(f'https://shop.example/item/{i}' for i in range(n)),mode='urls',source='Synthetic')
        self.assertEqual(status,200)
        return field(body,'key')

    def resume(self,session):
        status,_,body=self.post(session,'/import-resume',id=1)
        self.assertEqual(status,200)
        return field(body,'key')

    def state(self):
        with closing(open_web_db(self.path)) as db:
            return (db.execute('SELECT count(*) FROM wishes').fetchone()[0],journal.counts(db,1),dict(journal.batch(db,1)))

    def test_cross_session_all_actions_and_reissue(self):
        a,b=self.login(),self.login()
        k=self.preview(a)
        initial=self.state()
        for route in ('/commit','/commit-selected','/import-skip','/import-cancel'):
            self.assertEqual(self.post(b,route,key=k,include=0)[0],409,route)
            self.assertEqual(self.state(),initial)
        self.assertNotEqual(initial[2]['preview_key'],k)
        k2=self.resume(b)
        self.assertNotEqual(k,k2)
        self.assertEqual(self.post(a,'/commit',key=k)[0],409)
        self.assertEqual(self.post(a,'/commit',key=k2)[0],409)
        self.assertEqual(self.post(b,'/commit',key=k2)[0],200)
        self.assertEqual(self.post(b,'/commit',key=k2)[0],409)
        self.assertEqual(self.state()[0],3)

    def test_logout_new_login_requires_resume(self):
        a=self.login()
        k=self.preview(a)
        self.assertEqual(self.post(a,'/logout')[0],303)
        b=self.login()
        self.assertEqual(self.post(b,'/commit',key=k)[0],409)
        self.assertEqual(self.state()[1]['pending'],3)
        self.assertEqual(self.post(b,'/commit',key=self.resume(b))[0],200)
        self.assertEqual(self.state()[0],3)

    def test_restart_before_resume_and_partial_progress(self):
        a=self.login()
        k=self.preview(a,101)
        status,_,body=self.post(a,'/commit',key=k)
        self.assertEqual(status,200)
        k2=field(body,'key')
        self.stop(); self.start()
        b=self.login()
        self.assertEqual(self.post(b,'/commit',key=k2)[0],409)
        self.assertEqual(self.state()[0],100)
        self.assertEqual(self.state()[1]['pending'],1)
        self.assertEqual(self.post(b,'/commit',key=self.resume(b))[0],200)
        self.assertEqual(self.state()[0],101)

    def test_idle_expiration_requires_resume(self):
        now=[0]
        self.stop()
        with patch('web_preview.Auth',side_effect=lambda path,verifier: Auth(path,verifier,clock=lambda:now[0])):
            self.start()
        a=self.login()
        k=self.preview(a)
        now[0]+=IDLE
        self.assertEqual(self.req('GET','/',cookie=a[0])[0],303)
        b=self.login()
        self.assertEqual(self.post(b,'/commit',key=k)[0],409)
        self.assertEqual(self.state()[1]['pending'],3)
        self.assertEqual(self.post(b,'/commit',key=self.resume(b))[0],200)

    def test_legacy_and_malformed_preview_keys(self):
        a=self.login()
        k=self.preview(a)
        with closing(open_web_db(self.path)) as db,db:
            db.execute('UPDATE import_batches SET preview_key=?',(k,))
        initial=self.state()
        for bad in (k,'','invalid','x'*1000):
            self.assertEqual(self.post(a,'/commit',key=bad)[0],409)
            self.assertEqual(self.state(),initial)
        self.assertEqual(self.post(a,'/commit',key=self.resume(a))[0],200)

if __name__=='__main__': unittest.main()
