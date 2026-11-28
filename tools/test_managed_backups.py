"""Local UI backups, streaming download, copy-only restore, manual restore test."""
import http.client
import os
import sqlite3
import stat
import unittest
from contextlib import closing
from unittest.mock import patch
from urllib.parse import urlencode

import test_web_preview
import managed_backups as backups
from backup_db import inspect,snapshot
from web_preview import open_web_db
from source_links import import_rows

Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    add=Base.add

    def make(self):
        self.assertEqual(self.post('/backup-create')[0],200)
        root=backups.private_dir(self.path)
        return root,next(root.glob('backup-*.sqlite')).name

    def test_settings_and_private_directory(self):
        self.assertIn('Sicherung und Wiederherstellung',self.request('GET','/settings')[2])
        self.assertIsNone(backups.private_dir(self.path))
        self.add('Original')
        root,name=self.make()
        self.assertEqual(stat.S_IMODE(root.stat().st_mode),0o700)
        self.assertEqual(stat.S_IMODE((root/name).stat().st_mode),0o600)
        self.assertIn(name,self.request('GET','/settings')[2])
        with closing(sqlite3.connect(root/name)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Original')

    def test_download_binary_and_post_only(self):
        root,name=self.make()
        self.assertEqual(self.request('GET','/backup-download?name='+name)[0],404)
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            c.request('POST','/backup-download',urlencode({'csrf':self.csrf,'name':name}),{'Content-Type':'application/x-www-form-urlencoded'})
            response=c.getresponse()
            self.assertEqual(response.status,200)
            self.assertIn('attachment',response.getheader('Content-Disposition'))
            self.assertEqual(response.getheader('Cache-Control'),'no-store')
            self.assertEqual(response.read(),(root/name).read_bytes())
        finally:
            c.close()

    def test_restore_copy_preserves_live_data(self):
        self.add('Old')
        root,name=self.make()
        self.add('New')
        self.assertEqual(self.post('/backup-restore',name=name)[0],200)
        restored,=root.glob('restore-*.sqlite')
        with closing(open_web_db(restored)) as db:
            self.assertEqual([r[0] for r in db.execute('SELECT title FROM wishes')],['Old'])
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)
        self.assertIn('--port 8789',self.request('GET','/settings')[2])
        self.assertEqual(self.post('/backup-forget',name=restored.name,confirm='1')[0],400)
        self.assertTrue(restored.exists())

    def test_restore_test_persistence_and_due(self):
        self.add()
        root,name=self.make()
        self.assertEqual(self.post('/backup-test',name=name)[0],200)
        self.assertEqual(list(root.glob('.restore-test-*')),[])
        rows,receipt,current=backups.status(self.path)
        self.assertTrue(current)
        self.assertEqual(receipt['status'],'ok')
        self.assertFalse(backups.status(self.path,now=receipt['at']+backups.MONTH)[2])
        self.assertIn('Test aktuell',self.request('GET','/settings')[2])
        self.assertEqual(self.post('/backup-forget',name=name,confirm='1')[0],303)
        self.assertFalse(backups.status(self.path)[2])

    def test_changed_backup_invalidates_receipt(self):
        root,name=self.make()
        self.assertEqual(self.post('/backup-test',name=name)[0],200)
        path=root/name
        info=path.stat()
        os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns+1000000000))
        self.assertFalse(backups.status(self.path)[2])

    def test_typed_digest_distinguishes_nul_text_and_sequence(self):
        self.add('Legacy')
        with closing(open_web_db(self.path)) as db,db:
            db.execute('UPDATE wishes SET notes=?',('same\x00first',))
            db.execute("INSERT INTO sqlite_sequence(name,seq) VALUES ('import_batches',7)")
        root,name=self.make()
        source=root/name
        dest=self.path.with_name('digest-copy.sqlite')
        snapshot(source,dest)
        original=backups.logical_digest(source)
        self.assertEqual(original,backups.logical_digest(dest))
        with closing(sqlite3.connect(source)) as db:
            old_dump=list(db.iterdump())
        with closing(sqlite3.connect(dest)) as db,db:
            db.execute('UPDATE wishes SET notes=?',('same\x00other',))
            # Reproduces the former false-positive comparison.
            self.assertEqual(list(db.iterdump()),old_dump)
        self.assertNotEqual(original,backups.logical_digest(dest))
        with closing(sqlite3.connect(dest)) as db,db:
            db.execute('UPDATE wishes SET notes=?',(b'same\x00first',))
        self.assertNotEqual(original,backups.logical_digest(dest))
        with closing(sqlite3.connect(dest)) as db,db:
            db.execute('UPDATE wishes SET notes=?',('same\x00first',))
            db.execute("UPDATE sqlite_sequence SET seq=8 WHERE name='import_batches'")
        self.assertNotEqual(original,backups.logical_digest(dest))
        with closing(sqlite3.connect(dest)) as db,db:
            db.execute("UPDATE sqlite_sequence SET seq=7 WHERE name='import_batches'")
        self.assertEqual(original,backups.logical_digest(dest))
        self.assertEqual(self.post('/backup-test',name=name)[0],200)

    def test_restore_receipt_requires_current_digest_and_fingerprint(self):
        root,name=self.make()
        path=root/name
        info=path.stat()
        backups.write_receipt(root,{'at':int(__import__('time').time()),'status':'ok',
            'backup':name,'fingerprint':[info.st_ino,info.st_size,info.st_mtime_ns]})
        rows,receipt,current=backups.status(self.path)
        self.assertEqual(receipt['status'],'ok')
        self.assertFalse(current)
        self.assertEqual(self.post('/backup-test',name=name)[0],200)
        rows,receipt,current=backups.status(self.path)
        self.assertTrue(current)
        self.assertEqual(receipt['digest_version'],backups.DIGEST_VERSION)
        self.assertEqual(len(receipt['fingerprint']),5)
        info=path.stat()
        # A restored mtime alone no longer revalidates an altered file.
        with open(path,'r+b') as stream:
            byte=stream.read(1)
            stream.seek(0)
            stream.write(byte)
            stream.flush()
            os.fsync(stream.fileno())
        os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
        self.assertFalse(backups.status(self.path)[2])

    def test_failed_restore_test_recorded(self):
        root,name=self.make()
        with patch('managed_backups.logical_digest',side_effect=[b'a',b'b']):
            self.assertEqual(self.post('/backup-test',name=name)[0],400)
        self.assertEqual(backups.status(self.path)[1]['status'],'failed')
        self.assertFalse(backups.status(self.path)[2])
        self.assertEqual(list(root.glob('.restore-test-*')),[])

    def test_path_csrf_and_explicit_delete(self):
        root,name=self.make()
        for route in ('/backup-download','/backup-restore','/backup-test','/backup-forget'):
            self.assertEqual(self.post(route,name='../'+self.path.name,confirm='1')[0],400)
            self.assertEqual(self.request('POST',route,{'csrf':'bad','name':name})[0],403)
        self.assertEqual(self.post('/backup-forget',name=name)[0],400)
        self.assertTrue((root/name).exists())
        self.assertEqual(self.post('/backup-forget',name=name,confirm='1')[0],303)
        self.assertTrue(self.path.exists())
        self.assertFalse((root/name).exists())

    def test_symlinks_and_permissions_rejected(self):
        root,name=self.make()
        other=root/backups.new_name('backup')
        other.symlink_to(self.path)
        self.assertEqual(self.post('/backup-restore',name=other.name)[0],400)
        self.assertEqual(self.post('/backup-forget',name=other.name,confirm='1')[0],400)
        os.chmod(root/name,0o644)
        self.assertEqual(self.post('/backup-download',name=name)[0],400)
        os.chmod(root,0o755)
        self.assertEqual(self.post('/backup-create')[0],400)
        os.chmod(root,0o700)

    def test_lock_and_capacity(self):
        root,name=self.make()
        with backups.locked(self.path):
            self.assertEqual(self.post('/backup-create')[0],409)
        with patch('managed_backups.MAX_FILES',1):
            self.assertEqual(self.post('/backup-create')[0],400)
            self.assertEqual(self.post('/backup-restore',name=name)[0],400)
        self.assertEqual(len(list(root.glob('*.sqlite'))),1)

    def test_snapshot_size_and_wal(self):
        target=self.path.with_name('limited.sqlite')
        with self.assertRaises(ValueError):
            snapshot(self.path,target,max_bytes=1,timeout=10)
        self.assertFalse(target.exists())
        with closing(open_web_db(self.path)) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA wal_autocheckpoint=0')
            import_rows(db,[('https://shop.example/a','WAL','List')])
            root,name=self.make()
            with closing(sqlite3.connect(root/name)) as saved:
                self.assertEqual(saved.execute('SELECT title FROM wishes').fetchone()[0],'WAL')

    def test_temporary_artifacts_reported_without_read_or_delete(self):
        root,name=self.make()
        parent_file=self.path.parent/'.bpv-interrupted.sqlite'
        parent_file.write_bytes(b'old')
        managed_file=root/'.test-interrupted'
        managed_file.symlink_to(parent_file)
        nested=root/'.restore-test-interrupted'
        nested.mkdir()
        (nested/'private.sqlite').write_bytes(b'keep')
        ignored=root/'.other'
        ignored.write_bytes(b'other')
        self.assertEqual(backups.temporary_artifact_counts(self.path),(1,2))
        status,_,body=self.request('GET','/settings')
        self.assertEqual(status,200)
        self.assertIn('Temporäre Sicherungsdateien prüfen',body)
        self.assertIn('alle Datenbanken): 1 · eigener Sicherungsordner: 2',body)
        self.assertNotIn('private.sqlite',body)
        self.assertEqual(parent_file.read_bytes(),b'old')
        self.assertTrue(managed_file.is_symlink())
        self.assertEqual((nested/'private.sqlite').read_bytes(),b'keep')
        self.assertEqual(ignored.read_bytes(),b'other')
        self.assertTrue((root/name).exists())

    def test_backup_failure_does_not_publish(self):
        with patch('managed_backups.copy_checked',side_effect=OSError('disk full')):
            self.assertEqual(self.post('/backup-create')[0],400)
        root=backups.private_dir(self.path)
        self.assertEqual(list(root.glob('*.sqlite')),[])
        self.assertTrue(self.path.exists())



    def test_external_snapshot_and_separate_restore(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from external_backups import create_external_backup
        self.add('Original')
        with TemporaryDirectory() as folder, TemporaryDirectory() as restore_folder:
            root=Path(folder)
            name=create_external_backup(self.path,root)
            source=root/name
            self.assertEqual(stat.S_IMODE(source.stat().st_mode),0o600)
            self.add('Later')
            restored=Path(restore_folder)/'restored.sqlite'
            backups.copy_checked(source,restored)
            self.assertEqual(backups.logical_digest(source),backups.logical_digest(restored))
            with closing(sqlite3.connect(restored)) as db:
                self.assertEqual([r[0] for r in db.execute('SELECT title FROM wishes')],['Original'])
            with closing(open_web_db(self.path)) as db:
                self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],2)

    def test_external_invalid_directories(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from external_backups import create_external_backup
        with TemporaryDirectory() as folder:
            root=Path(folder)
            child=self.path.parent/'external-test'
            child.mkdir(mode=0o700)
            link=child/'alias'
            link.symlink_to(root,target_is_directory=True)
            for target in (self.path.parent,child,self.path.parent.parent,root/'missing',link,Path('relative')):
                with self.subTest(target=target.name), self.assertRaises((OSError,ValueError)):
                    create_external_backup(self.path,target)
            root.chmod(0o755)
            with self.assertRaises(ValueError):
                create_external_backup(self.path,root)
            self.assertEqual(list(root.iterdir()),[])

    def test_external_lock_limits_and_failures(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from external_backups import create_external_backup
        self.add()
        with TemporaryDirectory() as folder:
            root=Path(folder)
            with backups.lock_directory(root), self.assertRaises(backups.BusyError):
                create_external_backup(self.path,root)
            with patch('external_backups.MAX_FILES',0), self.assertRaises(ValueError):
                create_external_backup(self.path,root)
            with patch('external_backups.copy_checked',side_effect=OSError('disk full')), self.assertRaises(OSError):
                create_external_backup(self.path,root)
            orphan=root/'.bpv-interrupted.sqlite'
            orphan.write_bytes(b'keep')
            with self.assertRaises(ValueError):
                create_external_backup(self.path,root)
            self.assertEqual(orphan.read_bytes(),b'keep')
            self.assertEqual(list(root.glob('backup-*.sqlite')),[])
            self.assertTrue(self.path.exists())

    def test_external_never_overwrites(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from external_backups import create_external_backup
        self.add()
        with TemporaryDirectory() as folder:
            root=Path(folder)
            name=backups.new_name('backup')
            existing=root/name
            existing.write_bytes(b'keep')
            with patch('external_backups.new_name',return_value=name), self.assertRaises(FileExistsError):
                create_external_backup(self.path,root)
            self.assertEqual(existing.read_bytes(),b'keep')
            self.assertTrue(self.path.exists())


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
