"""Central web migration tests: rollback, backup, legacy data, concurrency."""
import concurrent.futures
import sqlite3
import stat
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from backup_db import inspect, snapshot
from manual_prices import init_prices, add_alternative, add_offer, record
from source_links import init_sources, import_rows
from store_v2 import connect, update_wish, add_existing_variant
from web_schema import open_web_db
from wish_lifecycle import init_lifecycle, decide
from wish_store import open_db, add_wish, add_variant, link


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db.sqlite'

    def backups(self):
        return list(self.path.parent.glob('db.sqlite.pre-migration-*.sqlite'))

    def legacy_v1(self):
        with closing(open_db(self.path)) as db:
            wid=add_wish(db,'Original','must','research',20000)
            vid=add_variant(db,'Brand','Model','Variant','4006381333931')
            link(db,wid,vid)

    def legacy_v2(self):
        with closing(connect(self.path)) as db:
            add_wish(db,'Original')
            with db:
                db.execute("""CREATE TABLE imported_links(url TEXT PRIMARY KEY,wish_id INTEGER NOT NULL REFERENCES wishes(id),
                    source TEXT NOT NULL,imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
                db.execute("INSERT INTO imported_links VALUES ('https://shop.example/a',1,'Old','2020-01-01 00:00:00')")
            init_prices(db)
            init_lifecycle(db)
            init_sources(db)
            vid=add_alternative(db,1,'Brand','Model','Variant')
            oid=add_offer(db,1,vid,'Shop','https://shop.example/a','new')
            record(db,1,oid,10000,0,'in_stock',False,100)
            decide(db,[(1,0)],'discard',now=100)

    def test_private_existing_files_and_sidecars(self):
        with closing(open_web_db(self.path)):
            pass
        before=self.path.read_bytes()
        self.path.chmod(0o644)
        with self.assertRaisesRegex(ValueError,'0600'):
            open_web_db(self.path)
        with self.assertRaisesRegex(ValueError,'0600'):
            snapshot(self.path,self.path.with_name('unsafe.sqlite'))
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o644)
        self.path.chmod(0o600)
        link=self.path.with_name('hard.sqlite')
        os.link(self.path,link)
        try:
            with self.assertRaisesRegex(ValueError,'one link'):
                open_web_db(self.path)
        finally:
            link.unlink()
        link.symlink_to(self.path)
        try:
            with self.assertRaises(ValueError):
                open_web_db(link)
            with self.assertRaises(ValueError):
                snapshot(link,self.path.with_name('unsafe.sqlite'))
        finally:
            link.unlink()
        for suffix in ('-wal','-shm','-journal'):
            side=self.path.with_name(self.path.name+suffix)
            side.symlink_to(self.path)
            try:
                with self.assertRaises(ValueError):
                    open_web_db(self.path)
                with self.assertRaises(ValueError):
                    snapshot(self.path,self.path.with_name('unsafe.sqlite'))
            finally:
                side.unlink()
            side.touch(mode=0o644)
            side.chmod(0o644)
            try:
                with self.assertRaises(ValueError):
                    open_web_db(self.path)
            finally:
                side.unlink()
        self.assertEqual(self.path.read_bytes(),before)
        with closing(open_web_db(self.path)):
            pass

    def test_private_parent_and_legacy_creation(self):
        unsafe=self.path.parent/'shared'
        unsafe.mkdir(mode=0o700)
        unsafe.chmod(0o777)
        try:
            for opener in (open_web_db,open_db,connect):
                with self.assertRaisesRegex(ValueError,'directory'):
                    opener(unsafe/'db.sqlite')
            self.assertFalse((unsafe/'db.sqlite').exists())
            self.legacy_v1()
            with self.assertRaisesRegex(ValueError,'directory'):
                snapshot(self.path,unsafe/'copy.sqlite')
            self.assertFalse((unsafe/'copy.sqlite').exists())
        finally:
            unsafe.chmod(0o700)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o600)
        with closing(connect(self.path)):
            pass
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o600)
        fresh=self.path.with_name('v2.sqlite')
        with closing(connect(fresh)):
            pass
        self.assertEqual(stat.S_IMODE(fresh.stat().st_mode),0o600)
        self.path.chmod(0o644)
        try:
            for opener in (open_db,connect,open_web_db):
                with self.assertRaisesRegex(ValueError,'0600'):
                    opener(self.path)
        finally:
            self.path.chmod(0o600)

    def test_fresh_and_reopen(self):
        for _ in range(2):
            with closing(open_web_db(self.path)) as db:
                self.assertEqual(inspect(db),2)
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
        self.assertEqual(self.backups(),[])
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode),0o600)

    def test_v1_backup_before_upgrade(self):
        self.legacy_v1()
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(tuple(db.execute('SELECT title,target_cents,revision FROM wishes').fetchone()),('Original',20000,0))
            self.assertEqual(db.execute('SELECT count(*) FROM alternatives').fetchone()[0],1)
        backup,=self.backups()
        with closing(sqlite3.connect(backup)) as db:
            self.assertEqual(inspect(db),1)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='web_schema'").fetchone())
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Original')
        self.assertEqual(stat.S_IMODE(backup.stat().st_mode),0o600)
        with closing(open_web_db(self.path)):
            pass
        self.assertEqual(len(self.backups()),1)

    def test_legacy_v2_preserves_all_components(self):
        self.legacy_v2()
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'discarded')
            self.assertEqual(db.execute('SELECT count(*) FROM wish_decisions').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT price_cents FROM price_observations').fetchone()[0],10000)
            self.assertEqual(tuple(db.execute('SELECT source,imported_at FROM source_evidence').fetchone()),('Old','2020-01-01 00:00:00'))
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],1)
        backup,=self.backups()
        restored=self.path.with_name('restore.sqlite')
        snapshot(backup,restored)
        with closing(open_web_db(restored)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM price_observations').fetchone()[0],1)

    def test_backup_failure_aborts_before_ddl(self):
        self.legacy_v1()
        with patch('web_schema.snapshot',side_effect=OSError('simulated disk full')):
            with self.assertRaises(OSError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),1)
            self.assertNotIn('revision',{r[1] for r in db.execute('PRAGMA table_info(wishes)')})
        self.assertEqual(self.backups(),[])

    def test_migration_snapshot_limits_preserve_old_database(self):
        self.legacy_v1()
        before=self.path.read_bytes()
        with patch('web_schema.MIGRATION_MAX_BYTES',1):
            with self.assertRaisesRegex(ValueError,'snapshot size limit'):
                open_web_db(self.path)
        self.assertEqual(self.backups(),[])
        with patch('web_schema.MIGRATION_TIMEOUT',0):
            with self.assertRaises((TimeoutError,sqlite3.OperationalError)):
                open_web_db(self.path)
        self.assertEqual(self.backups(),[])
        old=self.path.with_name(self.path.name+'.pre-migration-'+'a'*16+'.sqlite')
        snapshot(self.path,old)
        old_bytes=old.read_bytes()
        with patch('web_schema.MIGRATION_MAX_FILES',1):
            with self.assertRaisesRegex(ValueError,'migration backup limit'):
                open_web_db(self.path)
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(old.read_bytes(),old_bytes)
        self.assertEqual(self.backups(),[old])
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),1)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(inspect(db),2)
        self.assertEqual(len(self.backups()),2)
        self.assertEqual(old.read_bytes(),old_bytes)

    def test_rollback_after_ddl_failure(self):
        self.legacy_v1()
        with patch('web_schema.init_sources',side_effect=RuntimeError('simulated failure after DDL')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),1)
            self.assertEqual({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")},{'wishes','products','variants','alternatives'})
        self.assertEqual(len(self.backups()),1)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(inspect(db),2)

    def test_concurrent_upgrade_once(self):
        self.legacy_v1()
        def run():
            with closing(open_web_db(self.path)) as db:
                return db.execute('SELECT version FROM web_schema').fetchone()[0]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(lambda _:run(),range(4))),[15,15,15,15])
        self.assertEqual(len(self.backups()),1)

    def test_wal_migration_includes_committed_data(self):
        self.legacy_v1()
        with closing(sqlite3.connect(self.path)) as old:
            old.execute('PRAGMA journal_mode=WAL')
            old.execute('PRAGMA wal_autocheckpoint=0')
            with old:
                old.execute("UPDATE wishes SET notes='committed WAL'")
            with closing(open_web_db(self.path)) as db:
                self.assertEqual(db.execute('SELECT notes FROM wishes').fetchone()[0],'committed WAL')
            backup,=self.backups()
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT notes FROM wishes').fetchone()[0],'committed WAL')

    def test_future_and_incomplete_schema_rejected(self):
        self.legacy_v2()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE price_component SET version=9')
        with self.assertRaises(ValueError):
            open_web_db(self.path)
        self.assertEqual(self.backups(),[])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE price_component SET version=1')
            db.execute('DROP TABLE wish_decisions')
        with self.assertRaises(ValueError):
            open_web_db(self.path)
        self.assertEqual(self.backups(),[])

    def test_current_marker_rejects_missing_component(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.execute('DROP TABLE source_evidence')
        with self.assertRaises(ValueError):
            open_web_db(self.path)
        with self.assertRaises(ValueError):
            snapshot(self.path,self.path.with_name('broken.sqlite'))

    def test_all_historical_web_layouts_snapshot_and_upgrade(self):
        import web_schema as schema
        for version in range(1,schema.WEB_VERSION):
            with self.subTest(version=version):
                path=self.path.with_name(f'old-{version}.sqlite')
                allowed=schema.BASE_COMPLETE if version==1 else getattr(schema,f'V{version}_COMPLETE')
                with closing(open_web_db(path)) as db:
                    add_wish(db,'Historical')
                # Build a historical fixture by removing only the components
                # introduced later. FK enforcement off on this fixture connection.
                with closing(sqlite3.connect(path)) as db,db:
                    for table in sorted(schema.COMPLETE-allowed):
                        db.execute('DROP TABLE '+table)
                    db.execute('UPDATE web_schema SET version=?',(version,))
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(inspect(db),2)
                copy=path.with_name(f'old-copy-{version}.sqlite')
                snapshot(path,copy)
                with closing(open_web_db(path)) as db:
                    self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],schema.WEB_VERSION)
                    self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Historical')
                    self.assertEqual(inspect(db),2)
                with closing(sqlite3.connect(copy)) as db:
                    self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],version)
                    self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Historical')

    def test_historical_structure_rejected_before_migration_snapshot(self):
        self.legacy_v1()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('ALTER TABLE products ADD COLUMN unexpected TEXT')
        before=self.path.read_bytes()
        with self.assertRaisesRegex(ValueError,'historical database schema structure mismatch'):
            open_web_db(self.path)
        with self.assertRaisesRegex(ValueError,'historical database schema structure mismatch'):
            snapshot(self.path,self.path.with_name('bad.sqlite'))
        self.assertEqual(self.backups(),[])
        self.assertEqual(self.path.read_bytes(),before)
        self.assertFalse(self.path.with_name('bad.sqlite').exists())

        path=self.path.with_name('old-web.sqlite')
        with closing(open_web_db(path)) as db:
            add_wish(db,'Historical')
        with closing(sqlite3.connect(path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('UPDATE web_schema SET version=14')
            db.execute('DROP INDEX alternatives_variant')
        before=path.read_bytes()
        with self.assertRaisesRegex(ValueError,'historical database schema structure mismatch'):
            open_web_db(path)
        self.assertEqual(list(path.parent.glob(path.name+'.pre-migration-*.sqlite')),[])
        self.assertEqual(path.read_bytes(),before)

    def test_reference_not_affected_by_migration_failure_injection(self):
        import web_schema as schema
        self.legacy_v1()
        schema.canonical_schema.cache_clear()
        schema.canonical_base_v1.cache_clear()
        with patch('web_schema.init_sources',side_effect=RuntimeError('test failure')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        self.assertEqual(len(self.backups()),1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(inspect(db),1)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(inspect(db),2)

    def test_current_schema_structure_detects_tampering(self):
        from managed_backups import create_backup
        for n,statements in enumerate((
            ('DROP INDEX alternatives_variant',),
            ('DROP INDEX alternatives_variant','CREATE INDEX alternatives_variant ON alternatives(wish_id)'),
            ('ALTER TABLE products ADD COLUMN extra TEXT',),
            ('CREATE VIEW unexpected_view AS SELECT 1',),
            ("CREATE TRIGGER unexpected_trigger AFTER INSERT ON products BEGIN SELECT 1; END",),
            ("PRAGMA writable_schema=ON",
             "UPDATE sqlite_master SET sql=replace(sql,' REFERENCES wishes(id)','') WHERE name='alternatives'",
             "PRAGMA schema_version=1234",
             "PRAGMA writable_schema=OFF"),
            ("PRAGMA writable_schema=ON",
             "UPDATE sqlite_master SET sql=replace(sql,'''must''','''other''') WHERE name='wishes'",
             "PRAGMA schema_version=1235",
             "PRAGMA writable_schema=OFF"),
        )):
            path=self.path.with_name(f'tampered-{n}.sqlite')
            with closing(open_web_db(path)) as db:
                self.assertEqual(inspect(db),2)
            with closing(sqlite3.connect(path)) as db,db:
                original=db.execute("SELECT sql FROM sqlite_master WHERE name IN ('alternatives','wishes') ORDER BY name").fetchall()
                for statement in statements:
                    db.execute(statement)
                if statements[0]=='PRAGMA writable_schema=ON':
                    self.assertNotEqual(db.execute("SELECT sql FROM sqlite_master WHERE name IN ('alternatives','wishes') ORDER BY name").fetchall(),original)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                with self.assertRaisesRegex(ValueError,'schema structure mismatch'):
                    inspect(db)
            before=path.read_bytes()
            with self.assertRaisesRegex(ValueError,'schema structure mismatch'):
                open_web_db(path)
            with self.assertRaisesRegex(ValueError,'schema structure mismatch'):
                snapshot(path,path.with_name(f'bad-copy-{n}.sqlite'))
            self.assertFalse(path.with_name(f'bad-copy-{n}.sqlite').exists())
            with self.assertRaisesRegex(ValueError,'schema structure mismatch'):
                create_backup(path)
            self.assertEqual(path.read_bytes(),before)

    def test_current_schema_allows_ddl_formatting_and_temp_objects(self):
        from web_schema import ddl_tokens
        self.assertEqual(ddl_tokens("CREATE TABLE t(x TEXT CHECK(x='A B'))"),
                         ddl_tokens("create table t ( x text check ( x = 'A B' ) )"))
        self.assertNotEqual(ddl_tokens("CHECK(x='A B')"),ddl_tokens("CHECK(x='a b')"))
        with closing(open_web_db(self.path)) as db:
            db.execute('CREATE TEMP VIEW local_test AS SELECT 1')
            self.assertEqual(inspect(db),2)

    def test_current_open_does_not_reserve_writer(self):
        with closing(open_web_db(self.path)) as db, db:
            db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Committed','must','idea')")
        with closing(sqlite3.connect(self.path)) as writer:
            writer.execute('BEGIN IMMEDIATE')
            writer.execute("UPDATE wishes SET title='Uncommitted'")
            # A normal open/read succeeds while another connection owns the writer.
            # No sleep or timing threshold is needed to establish the lock property.
            with closing(open_web_db(self.path)) as reader:
                self.assertFalse(reader.in_transaction)
                self.assertEqual(reader.execute('SELECT title FROM wishes').fetchone()[0],'Committed')
                self.assertEqual(reader.execute('PRAGMA foreign_keys').fetchone()[0],1)
                self.assertEqual(reader.execute('PRAGMA trusted_schema').fetchone()[0],0)
            writer.rollback()
        self.assertEqual(self.backups(),[])

    def test_legacy_initialization_rechecks_after_web_wins(self):
        from wish_store import LegacyConnection
        path=self.path

        class InterleavedConnection(LegacyConnection):
            def execute(self,sql,*args):
                if sql=='BEGIN IMMEDIATE':
                    # Deterministically interleave a complete competing web
                    # initialization between the legacy read and writer lock.
                    with closing(open_web_db(path)):
                        pass
                return super().execute(sql,*args)

        with patch('wish_store.LegacyConnection',InterleavedConnection):
            with self.assertRaisesRegex(ValueError,'unsupported schema version'):
                open_db(path)
        with closing(open_web_db(path)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)

    def test_already_open_legacy_connections_cannot_write_after_migration(self):
        self.legacy_v1()
        with closing(open_db(self.path)) as v1, closing(connect(self.path)) as v2:
            # The v2 connection is still usable before web migration.
            update_wish(v2,1,0,title='Before migration',intent='must',research='idea')
            with closing(open_web_db(self.path)) as web:
                before=list(web.iterdump())
                for action in (
                    lambda: add_wish(v1,'Blocked'),
                    lambda: add_variant(v1,'Brand','Blocked','Blue'),
                    lambda: link(v1,1,1),
                    lambda: add_wish(v2,'Blocked'),
                    lambda: update_wish(v2,1,1,title='Blocked',intent='must',research='idea'),
                    lambda: add_existing_variant(v2,1,'Blocked'),
                ):
                    with self.subTest(action=action):
                        with self.assertRaisesRegex(ValueError,'web database'):
                            action()
                        self.assertFalse(v1.in_transaction)
                        self.assertFalse(v2.in_transaction)
                        self.assertEqual(list(web.iterdump()),before)
                # The ordinary web connection can still use the shared helper.
                update_wish(web,1,1,title='Web edit',intent='must',research='idea')
                self.assertEqual(web.execute('SELECT title,revision FROM wishes').fetchone()[:],('Web edit',2))

    def test_legacy_cli_refuses_web_database(self):
        with closing(open_web_db(self.path)) as db, db:
            db.execute("INSERT INTO wishes(title,intent,research) VALUES ('Original','must','idea')")
        with self.assertRaisesRegex(ValueError,'web database'):
            connect(self.path)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Original')
        self.assertEqual(self.backups(),[])


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
