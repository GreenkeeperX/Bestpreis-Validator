"""Manual Linux mount-namespace acceptance; run inside unshare -Ur -m.

Creates only disposable local files and mounts. No production paths.
"""
import errno
import http.client
import os
from pathlib import Path
import select
import signal
import socket
import subprocess
import sys
import tempfile
import unittest

from web_auth import load_verifier, make_verifier, rotate_verifier, verifier_directory, write_verifier

OLD='synthetic-old-password'
NEW='synthetic-new-password'
TOOLS=Path(__file__).resolve().parent
ORIGIN='https://bpv.example.test'


class ReadonlyMountTests(unittest.TestCase):
    def test_server_and_maintenance_across_readonly_bind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            auth,readonly,ipc=(root/x for x in ('auth','readonly','ipc'))
            for directory in (auth,readonly,ipc):
                directory.mkdir(mode=0o700)
            path=auth/'verifier.json'
            mounted=readonly/'verifier.json'
            sock=ipc/'app.sock'
            write_verifier(path,make_verifier(OLD))
            subprocess.run(['mount','--bind',str(auth),str(readonly)],check=True)
            try:
                subprocess.run(['mount','-o','remount,bind,ro',str(readonly)],check=True)
                self.assertTrue(os.statvfs(readonly).f_flag & os.ST_RDONLY)
                self.assertFalse(os.statvfs(auth).f_flag & os.ST_RDONLY)
                self.assertEqual((auth.stat().st_dev,auth.stat().st_ino),
                                 (readonly.stat().st_dev,readonly.stat().st_ino))
                with self.assertRaises(OSError) as caught:
                    (readonly/'probe').touch()
                self.assertEqual(caught.exception.errno,errno.EROFS)
                cmd=[sys.executable,'web_preview.py','--db',str(root/'test.sqlite'),
                     '--auth-file',str(mounted),'--proxy-socket',str(sock),'--public-origin',ORIGIN]
                def start():
                    proc=subprocess.Popen(cmd,cwd=TOOLS,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                    try:
                        self.assertTrue(select.select([proc.stdout],[],[],10)[0])
                        self.assertIn('Proxy-Socket aktiv',proc.stdout.readline())
                        return proc
                    except BaseException:
                        stop(proc)
                        raise
                def stop(proc):
                    try:
                        if proc.poll() is None:
                            proc.send_signal(signal.SIGINT)
                            try:
                                proc.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                                proc.wait(timeout=5)
                                raise
                    finally:
                        proc.stdout.close()
                        proc.stderr.close()
                def health():
                    conn=http.client.HTTPConnection('bpv.example.test',timeout=5)
                    try:
                        conn.sock=socket.socket(socket.AF_UNIX)
                        conn.sock.settimeout(5)
                        conn.sock.connect(str(sock))
                        conn.request('GET','/healthz')
                        response=conn.getresponse()
                        self.assertEqual(response.status,200)
                        response.read()
                    finally:
                        conn.close()
                with verifier_directory(path,exclusive=True):
                    denied=subprocess.run(cmd,cwd=TOOLS,capture_output=True,timeout=10)
                    self.assertEqual(denied.returncode,1)
                    self.assertFalse(sock.exists())
                    self.assertFalse((root/'test.sqlite').exists())
                first=start()
                try:
                    health()
                    with self.assertRaises(BlockingIOError):
                        rotate_verifier(path,OLD,NEW)
                    self.assertTrue(load_verifier(mounted).check(OLD))
                finally:
                    stop(first)
                self.assertEqual(first.returncode,0)
                rotate_verifier(path,OLD,NEW)
                self.assertTrue(load_verifier(mounted).check(NEW))
                self.assertFalse(load_verifier(mounted).check(OLD))
                second=start()
                try:
                    health()
                finally:
                    stop(second)
                self.assertEqual(second.returncode,0)
            finally:
                subprocess.run(['umount',str(readonly)],check=True)


if __name__=='__main__':
    unittest.main()
