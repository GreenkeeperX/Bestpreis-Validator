"""Tests for backup/restore and central target-price view."""
import sqlite3
import stat
import time
import unittest
from contextlib import closing

import test_web_preview
from backup_db import snapshot, inspect
from manual_prices import add_alternative, add_offer, record, reached_targets
from web_preview import open_web_db, import_rows

Base = test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp = Base.setUp
    request = Base.request
    post = Base.post
    add = Base.add

    def populate(self, db, now):
        import_rows(db,[('https://shop.example/wish','SSD','Testquelle')])
        with db:
            db.execute("UPDATE wishes SET intent='must',target_cents=11000 WHERE id=1")
        v=add_alternative(db,1,'Brand','SSD','2 TB','4006381333931')
        a=add_offer(db,1,v,'Shop A','https://shop.example/a','new')
        b=add_offer(db,1,v,'Shop B','https://shop.example/b','new')
        record(db,1,a,10000,499,'in_stock',False,now)
        record(db,1,b,10200,0,'in_stock',False,now)
        return v,a,b

    def test_backup_restore_full(self):
        with closing(open_web_db(self.path)) as db:
            self.populate(db,100000)
        backup=self.path.with_name('backup.sqlite')
        restored=self.path.with_name('restored.sqlite')
        snapshot(self.path,backup)
        with closing(open_web_db(self.path)) as db:
            with db:
                db.execute("UPDATE wishes SET title='Changed'")
        snapshot(backup,restored)
        with closing(sqlite3.connect(restored)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'SSD')
            self.assertEqual(db.execute('SELECT source FROM imported_links').fetchone()[0],'Testquelle')
            self.assertEqual(db.execute('SELECT count(*) FROM price_observations').fetchone()[0],2)
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode),0o600)

    def test_no_overwrite(self):
        target=self.path.with_name('existing.sqlite')
        target.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            snapshot(self.path,target)
        self.assertEqual(target.read_bytes(),b'keep')
        with self.assertRaises(FileExistsError):
            snapshot(self.path,self.path)

    def test_publication_sync_and_link_failures(self):
        from unittest.mock import patch
        import os
        self.add()
        before=self.path.read_bytes()
        target=self.path.with_name('publication.sqlite')
        real_fsync=os.fsync
        real_link=os.link
        calls=[]
        def fail_directory_once(fd):
            import stat
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                calls.append('directory')
                if len(calls)==1:
                    # Publication is complete and has one link before dir sync.
                    self.assertEqual(target.stat().st_nlink,1)
                    raise OSError('simulated directory fsync failure')
            return real_fsync(fd)
        with patch('backup_db.os.fsync',side_effect=OSError('simulated file fsync failure')):
            with self.assertRaises(OSError):
                snapshot(self.path,target)
        self.assertFalse(target.exists())
        with patch('backup_db.os.fsync',side_effect=fail_directory_once):
            with self.assertRaises(OSError):
                snapshot(self.path,target)
        self.assertEqual(calls,['directory','directory'])
        self.assertFalse(target.exists())
        with patch('backup_db.os.link',side_effect=OSError('simulated link failure')):
            with self.assertRaises(OSError):
                snapshot(self.path,target)
        self.assertFalse(target.exists())
        def competitor(source,dest):
            target.write_bytes(b'competitor')
            return real_link(source,dest)
        with patch('backup_db.os.link',side_effect=competitor):
            with self.assertRaises(FileExistsError):
                snapshot(self.path,target)
        self.assertEqual(target.read_bytes(),b'competitor')
        target.unlink()
        self.assertEqual(list(self.path.parent.glob('.bpv-*')),[])
        self.assertEqual(self.path.read_bytes(),before)
        snapshot(self.path,target)
        self.assertEqual(target.stat().st_nlink,1)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode),0o600)

    def test_sidecar_created_before_publication_is_not_touched(self):
        from unittest.mock import patch
        import os
        target=self.path.with_name('sidecar-race.sqlite')
        side=target.with_name(target.name+'-wal')
        real_fsync=os.fsync
        def sidecar_after_file_sync(fd):
            real_fsync(fd)
            side.write_bytes(b'other')
        with patch('backup_db.os.fsync',side_effect=sidecar_after_file_sync):
            with self.assertRaises(FileExistsError):
                snapshot(self.path,target)
        self.assertEqual(side.read_bytes(),b'other')
        self.assertFalse(target.exists())
        self.assertEqual(list(self.path.parent.glob('.bpv-*')),[])

    def test_reject_existing_sidecar(self):
        target=self.path.with_name('restore.sqlite')
        self.path.with_name('restore.sqlite-wal').write_bytes(b'old sidecar')
        with self.assertRaises(FileExistsError):
            snapshot(self.path,target)
        self.assertFalse(target.exists())

    def test_reject_unrelated_and_broken(self):
        for name in ('unrelated.sqlite','broken.sqlite'):
            other=self.path.with_name(name)
            if name.startswith('unrelated'):
                with closing(sqlite3.connect(other)) as db:
                    db.execute('CREATE TABLE unrelated(x)')
            else:
                other.write_bytes(b'not sqlite')
            dest=self.path.with_name('output.sqlite')
            with self.assertRaises((ValueError,sqlite3.DatabaseError)):
                snapshot(other,dest)
            self.assertFalse(dest.exists())

    def test_wal_snapshot(self):
        with closing(open_web_db(self.path)) as db:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA wal_autocheckpoint=0')
            self.populate(db,100000)
            dest=self.path.with_name('wal-backup.sqlite')
            snapshot(self.path,dest)
            with closing(sqlite3.connect(dest)) as copied:
                self.assertEqual(copied.execute('SELECT count(*) FROM price_observations').fetchone()[0],2)

    def test_target_best_and_filter(self):
        with closing(open_web_db(self.path)) as db:
            v,a,b=self.populate(db,100000)
            rows=reached_targets(db,100000)
            self.assertEqual(len(rows),1)
            self.assertEqual((rows[0]['total'],rows[0]['offer_id']),(10200,b))
            self.assertEqual(reached_targets(db,100000,intent='maybe'),[])
            self.assertEqual(reached_targets(db,100000,offset=1),[])
            self.assertEqual(reached_targets(db,186401),[])
            self.assertEqual(reached_targets(db,99999),[])

    def test_latest_and_archive(self):
        with closing(open_web_db(self.path)) as db:
            v,a,b=self.populate(db,100000)
            record(db,1,b,None,None,'out_of_stock',None,100001)
            self.assertEqual(reached_targets(db,100001)[0]['total'],10499)
            record(db,1,a,100,None,'in_stock',False,100002)
            self.assertEqual(reached_targets(db,100002),[])
            record(db,1,a,100,0,'in_stock',False,100003)
            with db:
                db.execute('UPDATE wishes SET archived=1 WHERE id=1')
            self.assertEqual(reached_targets(db,100003),[])

    def test_variants_and_target(self):
        with closing(open_web_db(self.path)) as db:
            v,a,b=self.populate(db,100000)
            other=add_alternative(db,1,'Brand','SSD','1 TB')
            o=add_offer(db,1,other,'Shop A','https://shop.example/other','new')
            record(db,1,o,5000,0,'in_stock',False,100000)
            self.assertEqual([r['total'] for r in reached_targets(db,100000)],[10200,5000])
            with db:
                db.execute('UPDATE wishes SET target_cents=NULL WHERE id=1')
            self.assertEqual(reached_targets(db,100000),[])

    def test_now_http(self):
        with closing(open_web_db(self.path)) as db:
            self.populate(db,int(time.time()))
        status,_,body=self.request('GET','/now')
        self.assertEqual(status,200)
        self.assertIn('102,00',body)
        self.assertIn('Shop B',body)
        self.assertIn('keine Live-Verifikation',body)
        self.assertNotIn('Shop A',body)
        self.assertNotIn('Shop B',self.request('GET','/now?intent=maybe')[2])
        self.assertEqual(self.request('GET','/now?intent=bad')[0],400)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
