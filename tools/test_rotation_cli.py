"""Offline rotation acceptance; synthetic credentials and disposable endpoints."""
import errno
import http.client
import os
from pathlib import Path
import pty
import re
import select
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from urllib.parse import urlencode

from web_auth import load_verifier, make_verifier, rotate_verifier, write_verifier

TOOLS=Path(__file__).resolve().parent
OLD='synthetic-old-password'
NEW='synthetic-new-password'
ORIGIN='https://bpv.example.test'


class RotationCLITests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.auth=self.root/'auth'
        self.auth.mkdir(mode=0o700)
        self.path=self.auth/'verifier.json'
        write_verifier(self.path,make_verifier(OLD))

    def test_interactive_cli_and_noninteractive_refusal(self):
        command=[sys.executable,'web_auth.py','rotate',str(self.path)]
        result=subprocess.run(command,input=f'{OLD}\n{NEW}\n{NEW}\n',text=True,
                              capture_output=True,cwd=TOOLS,timeout=10)
        self.assertNotEqual(result.returncode,0)
        self.assertTrue(load_verifier(self.path).check(OLD))
        self.assertNotIn(OLD,result.stdout+result.stderr)
        self.assertNotIn(NEW,result.stdout+result.stderr)
        master,slave=pty.openpty()
        proc=None
        transcript=bytearray()
        def receive(marker):
            deadline=time.monotonic()+8
            while marker not in transcript:
                remaining=deadline-time.monotonic()
                self.assertGreater(remaining,0,'missing prompt')
                self.assertTrue(select.select([master],[],[],remaining)[0],'missing prompt')
                transcript.extend(os.read(master,4096))
        try:
            proc=subprocess.Popen(command,stdin=slave,stdout=slave,stderr=slave,
                                  start_new_session=True,cwd=TOOLS)
            os.close(slave)
            slave=None
            for prompt,password in ((b'Current password: ',OLD),(b'New password: ',NEW),
                                    (b'Repeat password: ',NEW)):
                receive(prompt)
                os.write(master,(password+'\n').encode())
            self.assertEqual(proc.wait(timeout=10),0)
            while select.select([master],[],[],0)[0]:
                try:
                    chunk=os.read(master,4096)
                except OSError as exc:
                    if exc.errno!=errno.EIO:
                        raise
                    break
                if not chunk:
                    break
                transcript.extend(chunk)
            self.assertNotIn(OLD.encode(),transcript)
            self.assertNotIn(NEW.encode(),transcript)
            self.assertTrue(load_verifier(self.path).check(NEW))
            self.assertFalse(load_verifier(self.path).check(OLD))
        finally:
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            if slave is not None:
                os.close(slave)
            os.close(master)

    def test_secure_cli_server_restart(self):
        cert,key=self.root/'cert.pem',self.root/'key.pem'
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1',
                        '-keyout',str(key),'-out',str(cert)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        key.chmod(0o600)
        tls=ssl.create_default_context(cafile=str(cert))
        sockdir=self.root/'socket'
        sockdir.mkdir(mode=0o700)
        sock=sockdir/'app.sock'
        for mode in ('tls','unix'):
            with self.subTest(mode=mode):
                if mode=='unix':
                    rotate_verifier(self.path,NEW,OLD)
                db=self.root/(mode+'.sqlite')
                options=(['--port','0','--tls-cert',str(cert),'--tls-key',str(key)] if mode=='tls'
                         else ['--proxy-socket',str(sock),'--public-origin',ORIGIN])
                def start():
                    proc=subprocess.Popen([sys.executable,'web_preview.py','--db',str(db),
                                           '--auth-file',str(self.path),*options],cwd=TOOLS,
                                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                    self.addCleanup(stop,proc)
                    self.assertTrue(select.select([proc.stdout],[],[],10)[0])
                    line=proc.stdout.readline()
                    if mode=='tls':
                        match=re.search(r'https://127\.0\.0\.1:(\d+)',line)
                        self.assertIsNotNone(match,line)
                        return proc,int(match.group(1))
                    self.assertIn('Proxy-Socket aktiv',line)
                    self.assertTrue(sock.is_socket())
                    return proc,None
                def stop(proc):
                    if proc.poll() is None:
                        proc.send_signal(signal.SIGINT)
                        try:
                            proc.wait(timeout=10)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                            proc.wait(timeout=5)
                            raise AssertionError('server did not stop')
                    proc.stdout.close()
                    proc.stderr.close()
                def request(port,method,path,fields=None,cookie=None):
                    if mode=='tls':
                        conn=http.client.HTTPSConnection('127.0.0.1',port,context=tls,timeout=5)
                    else:
                        conn=http.client.HTTPConnection('bpv.example.test',timeout=5)
                        conn.sock=socket.socket(socket.AF_UNIX)
                        conn.sock.settimeout(5)
                        conn.sock.connect(str(sock))
                    headers={}
                    if fields is not None:
                        headers['Content-Type']='application/x-www-form-urlencoded'
                        headers['Origin']=f'https://127.0.0.1:{port}' if mode=='tls' else ORIGIN
                    if cookie:
                        headers['Cookie']=cookie
                    try:
                        conn.request(method,path,None if fields is None else urlencode(fields),headers)
                        response=conn.getresponse()
                        return response.status,dict(response.getheaders()),response.read().decode()
                    finally:
                        conn.close()
                def login(port,password):
                    status,h,body=request(port,'GET','/login')
                    self.assertEqual(status,200)
                    self.assertIn('Secure',h['Set-Cookie'])
                    pending=h['Set-Cookie'].split(';')[0]
                    token=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
                    status,h,_=request(port,'POST','/login',{'csrf':token,'password':password},pending)
                    return status,h.get('Set-Cookie','').split(';')[0]
                first,port=start()
                self.assertEqual(request(port,'GET','/healthz')[0],200)
                status,cookie=login(port,OLD)
                self.assertEqual(status,303)
                self.assertEqual(request(port,'GET','/',cookie=cookie)[0],200)
                with self.assertRaises(BlockingIOError):
                    rotate_verifier(self.path,OLD,NEW)
                stop(first)
                self.assertEqual(first.returncode,0)
                if mode=='unix':
                    self.assertFalse(sock.exists())
                rotate_verifier(self.path,OLD,NEW)
                second,port=start()
                self.assertEqual(request(port,'GET','/',cookie=cookie)[0],303)
                self.assertEqual(login(port,OLD)[0],401)
                status,active=login(port,NEW)
                self.assertEqual(status,303)
                self.assertEqual(request(port,'GET','/',cookie=active)[0],200)
                stop(second)
                self.assertEqual(second.returncode,0)


if __name__=='__main__':
    unittest.main()
