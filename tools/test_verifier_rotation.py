"""Local experimental verifier rotation; synthetic passwords and files only."""
import errno
import http.client
import os
from pathlib import Path
import re
import select
import signal
import stat
import time
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.parse import urlencode
from unittest.mock import patch

from web_auth import (VerifierDurabilityError, load_verifier, make_verifier,
                      rotate_verifier, verifier_directory, write_verifier)

OLD='synthetic-old-password'
NEW='synthetic-new-password'
OTHER='synthetic-other-password'
TOOLS=Path(__file__).resolve().parent


class RotationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=make_verifier(OLD)

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.auth=self.root/'auth'
        self.auth.mkdir(mode=0o700)
        self.path=self.auth/'verifier.json'
        write_verifier(self.path,self.original)

    def unchanged(self):
        self.assertEqual(load_verifier(self.path),self.original)
        self.assertEqual(list(self.auth.iterdir()),[self.path])

    def changed(self,password=NEW):
        current=load_verifier(self.path)
        self.assertTrue(current.check(password))
        self.assertFalse(current.check(OLD))
        self.assertNotEqual(current.salt,self.original.salt)
        info=self.path.stat()
        self.assertEqual(stat.S_IMODE(info.st_mode),0o600)
        self.assertEqual(info.st_nlink,1)
        self.assertEqual(list(self.auth.iterdir()),[self.path])

    def test_password_validation_and_new_salt(self):
        for old,new in (('wrong',NEW),(OLD,OLD),(OLD,'short')):
            with self.assertRaises(ValueError):
                rotate_verifier(self.path,old,new)
            self.unchanged()
        rotate_verifier(self.path,OLD,NEW)
        self.changed()

    def test_read_lease_blocks_rotation_and_reverse(self):
        with verifier_directory(self.path):
            with verifier_directory(self.path):
                with self.assertRaises(BlockingIOError):
                    rotate_verifier(self.path,OLD,NEW)
            self.unchanged()
        with verifier_directory(self.path,exclusive=True):
            with self.assertRaises(BlockingIOError):
                with verifier_directory(self.path):
                    self.fail('reader acquired during maintenance')
        rotate_verifier(self.path,OLD,NEW)
        self.changed()

    def test_bad_existing_files_fail_closed(self):
        saved=self.path.read_bytes()
        self.path.unlink()
        with self.assertRaises(FileNotFoundError):
            rotate_verifier(self.path,OLD,NEW)
        self.path.write_text('{')
        self.path.chmod(0o600)
        with self.assertRaises(ValueError):
            rotate_verifier(self.path,OLD,NEW)
        self.assertEqual(self.path.read_text(),'{')
        self.path.unlink()
        other=self.auth/'other'
        other.write_bytes(saved)
        other.chmod(0o600)
        self.path.symlink_to(other)
        with self.assertRaises(OSError):
            rotate_verifier(self.path,OLD,NEW)
        self.assertTrue(self.path.is_symlink())
        self.path.unlink()
        os.link(other,self.path)
        with self.assertRaises(ValueError):
            rotate_verifier(self.path,OLD,NEW)
        self.assertEqual(other.read_bytes(),saved)

    def test_prepublication_errors_preserve_old(self):
        def partial(obj,stream):
            stream.write('{')
            raise OSError(errno.EIO,'synthetic')
        for target,kwargs in (('web_auth.json.dump',{'side_effect':partial}),
                              ('web_auth.os.fsync',{'side_effect':OSError(errno.EIO,'synthetic')}),
                              ('web_auth.os.replace',{'side_effect':OSError(errno.EIO,'synthetic')})):
            with self.subTest(target=target),patch(target,**kwargs),self.assertRaises(OSError):
                rotate_verifier(self.path,OLD,NEW)
            self.unchanged()
        rotate_verifier(self.path,OLD,NEW)
        self.changed()

    def test_postpublication_error_does_not_revert(self):
        actual=os.fsync
        def sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                raise OSError(errno.EIO,'synthetic')
            actual(fd)
        with patch('web_auth.os.fsync',side_effect=sync),self.assertRaises(VerifierDurabilityError):
            rotate_verifier(self.path,OLD,NEW)
        self.changed()
        with self.assertRaises(ValueError):
            rotate_verifier(self.path,OLD,OTHER)

    def test_competing_rotation(self):
        entered=threading.Event()
        release=threading.Event()
        result=[]
        from web_auth import _publish_verifier
        def paused(*args,**kwargs):
            entered.set()
            if not release.wait(5):
                raise AssertionError('test did not release writer')
            return _publish_verifier(*args,**kwargs)
        def worker():
            try:
                rotate_verifier(self.path,OLD,NEW)
            except BaseException as error:
                result.append(error)
            else:
                result.append('success')
        with patch('web_auth._publish_verifier',side_effect=paused):
            thread=threading.Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(entered.wait(5))
                with self.assertRaises(BlockingIOError):
                    rotate_verifier(self.path,OLD,OTHER)
            finally:
                release.set()
                thread.join(5)
            self.assertFalse(thread.is_alive())
        self.assertEqual(result,['success'])
        self.changed()

    def test_process_exit_before_after_replace(self):
        script='''import os,sys
from pathlib import Path
from unittest.mock import patch
import web_auth
original=os.replace
def crash(*args,**kwargs):
    if sys.argv[2]=='after':
        original(*args,**kwargs)
    os._exit(73)
with patch('web_auth.os.replace',side_effect=crash):
    web_auth.rotate_verifier(Path(sys.argv[1]),'synthetic-old-password','synthetic-new-password')
'''
        for stage in ('before','after'):
            result=subprocess.run([sys.executable,'-c',script,str(self.path),stage],cwd=TOOLS,timeout=10)
            self.assertEqual(result.returncode,73)
            if stage=='before':
                self.assertEqual(load_verifier(self.path),self.original)
                leftovers=[p for p in self.auth.iterdir() if p!=self.path]
                self.assertEqual(len(leftovers),1)
                self.assertEqual(stat.S_IMODE(leftovers[0].stat().st_mode),0o600)
                leftovers[0].unlink()  # synthetic test-owned file only
            else:
                self.changed()

    def test_cli_server_excludes_rotation_and_restart_rejects_old_session(self):
        db=self.root/'test.sqlite'
        def start():
            proc=subprocess.Popen([sys.executable,'web_preview.py','--db',str(db),
                                   '--auth-file',str(self.path),'--port','0'],
                                  cwd=TOOLS,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            self.addCleanup(stop,proc)
            self.assertTrue(select.select([proc.stdout],[],[],10)[0],'server not ready')
            line=proc.stdout.readline()
            match=re.search(r'127\.0\.0\.1:(\d+)',line)
            self.assertIsNotNone(match,line)
            return proc,int(match.group(1))
        def stop(proc):
            if proc.poll() is None:
                proc.send_signal(signal.SIGINT)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
                    raise AssertionError('server did not stop')
            if proc.stdout is not None:
                proc.stdout.close()
            if proc.stderr is not None:
                proc.stderr.close()
        def request(port,method,path,fields=None,cookie=None):
            conn=http.client.HTTPConnection('127.0.0.1',port,timeout=5)
            headers={}
            if cookie: headers['Cookie']=cookie
            if fields is not None: headers['Content-Type']='application/x-www-form-urlencoded'
            try:
                conn.request(method,path,urlencode(fields) if fields is not None else None,headers)
                r=conn.getresponse()
                return r.status,dict(r.getheaders()),r.read().decode()
            finally:
                conn.close()
        def login(port,password):
            status,h,body=request(port,'GET','/login')
            self.assertEqual(status,200)
            pending=h['Set-Cookie'].split(';')[0]
            csrf=re.search(r'name="csrf" value="([^"]+)"',body).group(1)
            status,h,_=request(port,'POST','/login',{'csrf':csrf,'password':password},pending)
            return status,h.get('Set-Cookie','').split(';')[0]
        first,port=start()
        status,cookie=login(port,OLD)
        self.assertEqual(status,303)
        self.assertEqual(request(port,'GET','/',cookie=cookie)[0],200)
        with self.assertRaises(BlockingIOError):
            rotate_verifier(self.path,OLD,NEW)
        self.unchanged()
        stop(first)
        self.assertEqual(first.returncode,0)
        rotate_verifier(self.path,OLD,NEW)
        second,port=start()
        self.assertEqual(request(port,'GET','/',cookie=cookie)[0],303)
        self.assertEqual(login(port,OLD)[0],401)
        status,new_cookie=login(port,NEW)
        self.assertEqual(status,303)
        self.assertEqual(request(port,'GET','/',cookie=new_cookie)[0],200)
        stop(second)
        self.assertEqual(second.returncode,0)

    def test_shutdown_keeps_lease_until_admitted_action_finishes(self):
        self._shutdown_with_worker(signal.SIGINT)

    def test_sigterm_drains_worker_and_keeps_lease(self):
        self._shutdown_with_worker(signal.SIGTERM)

    def test_forced_stop_releases_lease_after_process_exit(self):
        self._shutdown_with_worker(signal.SIGTERM, force=True)

    def _shutdown_with_worker(self, stop_signal, *, force=False):
        entered=self.root/'entered'
        release=self.root/'release'
        script='''import sys,time
from pathlib import Path
import web_preview
original=web_preview.handle_get
entered,release=map(Path,sys.argv[1:3])
sys.argv=[sys.argv[0],*sys.argv[3:]]
def blocked(handler,*args):
    entered.touch()
    end=time.monotonic()+8
    while not release.exists():
        if time.monotonic()>=end:
            raise RuntimeError('test did not release worker')
        time.sleep(.01)
    return original(handler,*args)
web_preview.handle_get=blocked
web_preview.main()
'''
        proc=subprocess.Popen([sys.executable,'-c',script,str(entered),str(release),
                               '--db',str(self.root/'test.sqlite'),'--auth-file',str(self.path),'--port','0'],
                              cwd=TOOLS,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        import socket
        try:
            self.assertTrue(select.select([proc.stdout],[],[],10)[0])
            match=re.search(r'127\.0\.0\.1:(\d+)',proc.stdout.readline())
            self.assertIsNotNone(match)
            port=int(match.group(1))
            with socket.create_connection(('127.0.0.1',port),timeout=5) as client:
                client.sendall(f'GET /healthz HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\n\r\n'.encode())
                deadline=time.monotonic()+3
                while not entered.exists() and time.monotonic()<deadline:
                    time.sleep(.01)
                self.assertTrue(entered.exists())
                proc.send_signal(stop_signal)
                # Wait for the listener to close, not for a guessed delay.
                deadline=time.monotonic()+3
                while True:
                    with socket.socket() as probe:
                        probe.settimeout(.2)
                        if probe.connect_ex(('127.0.0.1',port))!=0:
                            break
                    self.assertLess(time.monotonic(),deadline)
                    time.sleep(.02)
                self.assertIsNone(proc.poll())
                with self.assertRaises(BlockingIOError):
                    rotate_verifier(self.path,OLD,NEW)
                if stop_signal==signal.SIGTERM:
                    proc.send_signal(signal.SIGTERM)
                    with self.assertRaises(BlockingIOError):
                        rotate_verifier(self.path,OLD,NEW)
                if force:
                    proc.kill()
                    self.assertEqual(proc.wait(timeout=5),-signal.SIGKILL)
                    rotate_verifier(self.path,OLD,NEW)
                    self.changed()
                    return
                release.touch()
                response=http.client.HTTPResponse(client)
                response.begin()
                self.assertEqual(response.status,200)
                response.read()
            self.assertEqual(proc.wait(timeout=5),0)
            rotate_verifier(self.path,OLD,NEW)
            self.changed()
        finally:
            release.touch(exist_ok=True)
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            proc.stdout.close()
            proc.stderr.close()


if __name__=='__main__':
    unittest.main()
