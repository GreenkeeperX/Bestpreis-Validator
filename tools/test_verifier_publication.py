"""Synthetic verifier publication tests; no real credentials or external paths."""
import errno
import os
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from web_auth import Verifier, VerifierDurabilityError, load_verifier, write_verifier


class VerifierPublicationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=self.root/'verifier.json'
        self.first=Verifier(b'a'*16,b'b'*32)
        self.second=Verifier(b'c'*16,b'd'*32)

    def assert_complete(self,expected):
        self.assertEqual(load_verifier(self.path),expected)
        info=self.path.lstat()
        self.assertEqual(stat.S_IMODE(info.st_mode),0o600)
        self.assertEqual(info.st_nlink,1)
        self.assertEqual(list(self.root.iterdir()),[self.path])

    def test_serialization_failure_does_not_publish(self):
        def partial(obj,stream):
            stream.write('{')
            self.assertFalse(self.path.exists())
            raise OSError('synthetic write error')
        with patch('web_auth.json.dump',side_effect=partial),self.assertRaises(OSError):
            write_verifier(self.path,self.first)
        self.assertEqual(list(self.root.iterdir()),[])
        write_verifier(self.path,self.first)
        self.assert_complete(self.first)

    def test_file_sync_failure_and_unsupported_rename(self):
        with patch('web_auth.os.fsync',side_effect=OSError(errno.EIO,'synthetic')),self.assertRaises(OSError):
            write_verifier(self.path,self.first)
        self.assertEqual(list(self.root.iterdir()),[])
        with patch('web_auth._rename_noreplace',side_effect=OSError(errno.ENOSYS,'synthetic')),self.assertRaises(OSError):
            write_verifier(self.path,self.first)
        self.assertEqual(list(self.root.iterdir()),[])
        write_verifier(self.path,self.first)
        self.assert_complete(self.first)

    def test_directory_sync_failure_preserves_published_file(self):
        actual=os.fsync
        def sync(fd):
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                self.assertEqual(load_verifier(self.path),self.first)
                raise OSError(errno.EIO,'synthetic directory error')
            actual(fd)
        with patch('web_auth.os.fsync',side_effect=sync),self.assertRaises(VerifierDurabilityError):
            write_verifier(self.path,self.first)
        self.assert_complete(self.first)
        with self.assertRaises(FileExistsError):
            write_verifier(self.path,self.second)
        self.assert_complete(self.first)

    def test_existing_file_symlink_and_directory_are_not_replaced(self):
        self.path.write_bytes(b'keep')
        self.path.chmod(0o600)
        with self.assertRaises(FileExistsError):
            write_verifier(self.path,self.first)
        self.assertEqual(self.path.read_bytes(),b'keep')
        self.path.unlink()
        other=self.root/'missing'
        self.path.symlink_to(other)
        with self.assertRaises(FileExistsError):
            write_verifier(self.path,self.first)
        self.assertTrue(self.path.is_symlink())
        self.assertFalse(other.exists())
        self.path.unlink()
        self.path.mkdir()
        with self.assertRaises(FileExistsError):
            write_verifier(self.path,self.first)
        self.assertTrue(self.path.is_dir())
        self.assertEqual(list(self.root.iterdir()),[self.path])

    def test_invalid_verifier_and_directory_rejected(self):
        for verifier in (Verifier(b'a',b'b'*32),Verifier(b'a'*16,b'b'),object()):
            with self.assertRaises(ValueError):
                write_verifier(self.path,verifier)
        self.root.chmod(0o777)
        try:
            with self.assertRaises(ValueError):
                write_verifier(self.path,self.first)
        finally:
            self.root.chmod(0o700)
        self.assertEqual(list(self.root.iterdir()),[])

    def test_concurrent_initializers_have_one_winner(self):
        from web_auth import _rename_noreplace
        barrier=threading.Barrier(2,timeout=5)
        results=[]
        def publish(*args):
            barrier.wait()
            _rename_noreplace(*args)
        def attempt(verifier):
            try:
                write_verifier(self.path,verifier)
            except FileExistsError:
                results.append(('exists',verifier))
            except BaseException as exc:
                results.append(('unexpected',type(exc).__name__))
            else:
                results.append(('success',verifier))
        with patch('web_auth._rename_noreplace',side_effect=publish):
            threads=[threading.Thread(target=attempt,args=(v,)) for v in (self.first,self.second)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(7)
                self.assertFalse(thread.is_alive())
        self.assertEqual(sorted(status for status,_ in results),['exists','success'])
        winner=next(v for status,v in results if status=='success')
        self.assert_complete(winner)

    def test_process_exit_before_and_after_publication(self):
        # os._exit bypasses Python cleanup. It models process termination,
        # not a filesystem power-loss or hardware durability test.
        script='''import os, sys
from pathlib import Path
import web_auth
from web_auth import Verifier, write_verifier
from unittest.mock import patch
original=web_auth._rename_noreplace
def stop(*args):
    if sys.argv[2]=='after':
        original(*args)
    os._exit(73)
with patch('web_auth._rename_noreplace',side_effect=stop):
    write_verifier(Path(sys.argv[1]),Verifier(b'a'*16,b'b'*32))
'''
        for stage in ('before','after'):
            result=subprocess.run([sys.executable,'-c',script,str(self.path),stage],
                                  cwd=Path(__file__).resolve().parent,timeout=10)
            self.assertEqual(result.returncode,73)
            if stage=='before':
                self.assertFalse(self.path.exists())
                leftover=list(self.root.iterdir())
                self.assertEqual(len(leftover),1)
                self.assertEqual(stat.S_IMODE(leftover[0].stat().st_mode),0o600)
                write_verifier(self.path,self.second)
                self.assertEqual(load_verifier(self.path),self.second)
                # Test-owned artifacts only; no automatic production cleanup.
                self.path.unlink()
                leftover[0].unlink()
            else:
                self.assert_complete(self.first)
                with self.assertRaises(FileExistsError):
                    write_verifier(self.path,self.second)
                self.assert_complete(self.first)


if __name__=='__main__':
    unittest.main()
