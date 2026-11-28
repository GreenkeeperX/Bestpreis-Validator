"""Saved view persistence, validation, package and migration tests."""
import sqlite3
import unittest
import tempfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import saved_views as views
import organization as org
import data_packages as packages
from web_schema import open_web_db
from backup_db import inspect, snapshot


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'test.sqlite'

    def test_save_update_delete(self):
        with closing(open_web_db(self.path)) as db:
            category=org.create(db,'category','Home')
            state=views.DEFAULT|{'group':'category','category':str(category),'collapsed':str(category)+',none','columns':'title,target','q':'SSD'}
            vid=views.save(db,' Ｔest ',state)
            row=db.execute('SELECT * FROM saved_views').fetchone()
            self.assertEqual(row['name'],'Test')
            self.assertEqual(views.decode_state(row['view_state'],db),state)
            with self.assertRaises(sqlite3.IntegrityError):
                views.save(db,'test',state)
            org.rename(db,category,0,'New name')
            views.update(db,vid,0,'New view',state|{'q':'Monitor'})
            with self.assertRaises(ValueError):
                views.remove(db,vid,0)
            views.remove(db,vid,1)
            self.assertEqual(db.execute('SELECT count(*) FROM saved_views').fetchone()[0],0)

    def test_validation_capacity(self):
        with closing(open_web_db(self.path)) as db:
            for state in ({'unknown':'x'},views.DEFAULT|{'sort':'evil'},views.DEFAULT|{'columns':'target'},
                          views.DEFAULT|{'collapsed':'none'},views.DEFAULT|{'group':'category','collapsed':'99'},
                          views.DEFAULT|{'category':'99'},views.DEFAULT|{'q':'x'*201}):
                with self.assertRaises(ValueError):
                    views.save(db,'Invalid',state)
            for i in range(views.MAX_VIEWS):
                views.save(db,str(i),views.DEFAULT)
            with self.assertRaises(ValueError):
                views.save(db,'Overflow',views.DEFAULT)

    def test_package_and_snapshot(self):
        with closing(open_web_db(self.path)) as db:
            views.save(db,'Mine',views.DEFAULT|{'columns':'title'})
            data=packages.decode(packages.export(db,'personal'),'personal')
            self.assertNotIn('saved_views',packages.decode(packages.export(db,'sync'),'sync')['tables'])
        with closing(open_web_db(self.path.with_name('restored.sqlite'))) as db:
            packages.insert_personal(db,data)
            self.assertEqual(views.decode_state(db.execute('SELECT view_state FROM saved_views').fetchone()[0])['columns'],'title')
        snapshot(self.path,self.path.with_name('backup.sqlite'))
        with closing(open_web_db(self.path.with_name('backup.sqlite'))) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT name FROM saved_views').fetchone()[0],'Mine')
        data.update(version=3,web_schema=6)
        del data['tables']['saved_views']
        data['sequences'].pop('saved_views',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['saved_views'],[])

    def test_migration_and_rollback(self):
        with closing(open_web_db(self.path)):
            pass
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE saved_views')
            db.execute('UPDATE web_schema SET version=6')
        with patch('web_schema.init_views',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],6)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],7)
            self.assertEqual(db.execute('SELECT count(*) FROM saved_views').fetchone()[0],0)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],6)


if __name__=='__main__':
    unittest.main()
