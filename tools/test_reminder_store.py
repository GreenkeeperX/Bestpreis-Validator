"""Regression tests for persistent personal reminders and older backups."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch

import data_packages as packages
from backup_db import inspect, snapshot
from web_schema import open_web_db
from review_reminders import set_reminder, get_review_days, set_review_days
from wish_lifecycle import decide, list_wishes
import test_web_preview


class Tests(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path=Path(root.name)/'test.sqlite'
        with closing(open_web_db(self.path)) as db, db:
            db.execute("INSERT INTO wishes(title,intent,research) VALUES('Test','must','idea')")

    def test_revision_audit_and_lifecycle(self):
        with closing(open_web_db(self.path)) as db:
            set_reminder(db,1,0,'2026-11-28',now=100)
            set_reminder(db,1,1,'2026-11-28',now=101)
            with self.assertRaises(ValueError):
                set_reminder(db,1,0,None)
            decide(db,[(1,1)],'defer',now=200)
            self.assertEqual(db.execute('SELECT due_date FROM wish_reminders').fetchone()[0],'2026-11-28')
            set_reminder(db,1,2,'',now=300)
            self.assertEqual(db.execute('SELECT state FROM wish_lifecycle').fetchone()[0],'deferred')
            self.assertEqual([tuple(r) for r in db.execute('SELECT old_date,new_date FROM reminder_changes ORDER BY id')],[(None,'2026-11-28'),('2026-11-28',None)])
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],3)

    def test_rollback_and_validation(self):
        with closing(open_web_db(self.path)) as db:
            db.execute("CREATE TEMP TRIGGER fail_reminder BEFORE INSERT ON reminder_changes BEGIN SELECT RAISE(ABORT,'test'); END")
            with self.assertRaises(sqlite3.IntegrityError):
                set_reminder(db,1,0,'2028-02-29')
            self.assertIsNone(db.execute('SELECT * FROM wish_reminders').fetchone())
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],0)
            with self.assertRaises(ValueError):
                set_reminder(db,1,0,'2026-02-29')

    def test_preferences_and_package(self):
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(get_review_days(db),180)
            set_review_days(db,30)
            set_reminder(db,1,0,'2026-11-28')
            data=packages.decode(packages.export(db,'personal'),'personal')
        with closing(open_web_db(self.path.with_name('copy.sqlite'))) as copy:
            packages.insert_personal(copy,data)
            self.assertEqual(get_review_days(copy),30)
            self.assertEqual(copy.execute('SELECT due_date FROM wish_reminders').fetchone()[0],'2026-11-28')
            self.assertEqual(copy.execute('SELECT count(*) FROM reminder_changes').fetchone()[0],1)
        for version,schema in [(2,5),(1,4)]:
            legacy=packages.decode(packages.encode(data),'personal')
            legacy.update(version=version,web_schema=schema)
            removed=packages.REMINDER_TABLES | packages.VIEW_TABLES | packages.PLANNING_TABLES | packages.BUDGET_TABLES | packages.HISTORY_TABLES | packages.PURCHASE_AUDIT_TABLES | packages.PRICE_AUDIT_TABLES | packages.OFFER_AUDIT_TABLES | packages.PURCHASE_REPLACEMENT_TABLES | packages.VARIANT_AUDIT_TABLES | (packages.ORG_TABLES if version==1 else set())
            for table in removed:
                del legacy['tables'][table]
            legacy['sequences']={k:v for k,v in legacy['sequences'].items() if k not in removed}
            decoded=packages.decode(packages.encode(legacy),'personal')
            self.assertEqual(decoded['tables']['wish_reminders'],[])
            self.assertEqual(decoded['tables']['reminder_preferences'],[])

    def test_migration_backup_and_rollback(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            for table in ('variant_changes','purchase_replacements','offer_changes','observation_changes','purchase_changes','purchase_history','personal_budgets','purchase_plans','saved_views','wish_reminders','reminder_changes','reminder_preferences'):
                db.execute('DROP TABLE '+table)
            db.execute('UPDATE web_schema SET version=5')
        with patch('web_schema.init_reminders',side_effect=RuntimeError('simulated failure')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],5)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(get_review_days(db),180)
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'Test')
        for before in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(before)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],5)
                self.assertEqual(inspect(db),2)

    def test_snapshot_and_invalid_date(self):
        with closing(open_web_db(self.path)) as db:
            set_reminder(db,1,0,'2026-11-28')
        snapshot(self.path,self.path.with_name('backup.sqlite'))
        with closing(open_web_db(self.path.with_name('backup.sqlite'))) as db:
            self.assertEqual(db.execute('SELECT due_date FROM wish_reminders').fetchone()[0],'2026-11-28')
            with db:
                db.execute("UPDATE wish_reminders SET due_date='2026-02-30'")
            with self.assertRaises(ValueError):
                inspect(db)

    def test_due_query_and_sort(self):
        from datetime import datetime
        now=int(datetime(2026,11,28,12).timestamp())
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES(?,'must','idea')",[(x,) for x in ('Deferred','Done','Archived','Future','Missing')])
            for wid,day in [(1,'2026-11-28'),(2,'2026-11-27'),(3,'2026-11-27'),(4,'2026-11-27'),(5,'2026-11-29')]:
                set_reminder(db,wid,0,day,now=now)
            decide(db,[(1,1),(5,1)],'keep',now=now)
            decide(db,[(2,1)],'defer',now=now)
            decide(db,[(3,1)],'done',now=now)
            decide(db,[(4,1)],'archive',now=now)
            ids=lambda **kw: [r['id'] for r in list_wishes(db,reminders=True,now=now,**kw)]
            self.assertEqual(set(ids(review=True)),{1,2,6})
            self.assertEqual(set(ids(review=True,reminder_filter='due')),{1,2})
            self.assertEqual(ids(reminder_filter='future'),[5])
            self.assertEqual(ids(reminder_filter='none'),[6])
            for direction in ('asc','desc'):
                self.assertEqual(ids(sort='reminder',direction=direction)[-1],6)
            set_review_days(db,1)
            decide(db,[(5,2)],'keep',now=now-2*86400)
            self.assertIn(5,ids(review=True))


class HTTPTests(unittest.TestCase):
    setUp=test_web_preview.Tests.setUp
    request=test_web_preview.Tests.request
    post=test_web_preview.Tests.post
    add=test_web_preview.Tests.add

    def test_http_reminder_and_settings(self):
        self.assertEqual(self.add('Wiedervorlage-Test')[0],303)
        self.assertEqual(self.request('POST','/reminder',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/reminder',id=1,revision=0,due_date='2026-02-30')[0],400)
        self.assertEqual(self.post('/reminder',id=1,revision=0,due_date='2000-01-01')[0],303)
        self.assertEqual(self.post('/reminder',id=1,revision=0,due_date='')[0],400)
        self.assertEqual(self.post('/decision',id=1,revision=1,action='defer')[0],303)
        self.assertIn('Wiedervorlage-Test',self.request('GET','/?review=1&reminder=due')[2])
        self.assertIn('2000-01-01',self.request('GET','/wish?id=1')[2])
        self.assertEqual(self.post('/review-days',days=0)[0],400)
        self.assertEqual(self.post('/review-days',days=60)[0],303)
        self.assertIn('60 Tagen',self.request('GET','/?review=1')[2])
        self.assertEqual(self.post('/reminder',id=1,revision=2,due_date='')[0],303)
        self.assertNotIn('Wiedervorlage-Test',self.request('GET','/?review=1&reminder=due')[2])


if __name__=='__main__':
    unittest.main()
