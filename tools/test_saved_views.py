"""Saved view persistence, validation, package and migration tests."""
import sqlite3
import unittest
import tempfile
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
import saved_views as views
import test_web_preview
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
        del data['tables']['purchase_plans']
        del data['tables']['personal_budgets']
        del data['tables']['variant_changes']
        del data['tables']['purchase_replacements']
        del data['tables']['offer_changes']
        del data['tables']['observation_changes']
        del data['tables']['purchase_changes']
        del data['tables']['purchase_history']
        data['sequences'].pop('purchase_history',None)
        data['sequences'].pop('personal_budgets',None)
        data['sequences'].pop('saved_views',None)
        self.assertEqual(packages.decode(packages.encode(data),'personal')['tables']['saved_views'],[])

    def test_migration_and_rollback(self):
        with closing(open_web_db(self.path)):
            pass
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TABLE variant_changes')
            db.execute('DROP TABLE purchase_replacements')
            db.execute('DROP TABLE offer_changes')
            db.execute('DROP TABLE observation_changes')
            db.execute('DROP TABLE purchase_changes')
            db.execute('DROP TABLE purchase_history')
            db.execute('DROP TABLE personal_budgets')
            db.execute('DROP TABLE purchase_plans')
            db.execute('DROP TABLE saved_views')
            db.execute('UPDATE web_schema SET version=6')
        with patch('web_schema.init_views',side_effect=RuntimeError('test')):
            with self.assertRaises(RuntimeError):
                open_web_db(self.path)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],6)
            self.assertEqual(inspect(db),2)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
            self.assertEqual(db.execute('SELECT count(*) FROM saved_views').fetchone()[0],0)
        for backup in self.path.parent.glob('*.pre-migration-*.sqlite'):
            with closing(sqlite3.connect(backup)) as db:
                self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],6)

class HTTPTests(unittest.TestCase):
    setUp=test_web_preview.Tests.setUp
    request=test_web_preview.Tests.request
    post=test_web_preview.Tests.post
    add=test_web_preview.Tests.add

    def test_http_save_open_update_delete(self):
        self.add('View test')
        with closing(open_web_db(self.path)) as db:
            category=org.create(db,'category','Home')
            org.assign(db,1,0,category,None,[])
        state=views.DEFAULT|{'group':'category','collapsed':str(category),'columns':'title,target'}
        self.assertEqual(self.request('POST','/view-save',{'csrf':'bad'})[0],403)
        self.assertEqual(self.post('/view-save',name='My view',**state)[0],303)
        from urllib.parse import urlencode
        status,_,body=self.request('GET','/?'+urlencode(state))
        self.assertEqual(status,200)
        self.assertIn('My view',body)
        self.assertIn('<details><summary>Home · 1 auf dieser Seite / 1 gefiltert',body)
        self.assertIn('Standard: ausklappen',body)
        self.assertIn('columns=title%2Ctarget',body)
        self.assertEqual(self.post('/view-update',target='1:0',name='Changed',**state)[0],400)
        self.assertEqual(self.post('/view-update',target='1:0',name='Changed',confirm=1,**state)[0],303)
        self.assertEqual(self.post('/view-delete',id=1,revision=0,confirm=1)[0],400)
        self.assertEqual(self.post('/view-delete',id=1,revision=1)[0],400)
        self.assertEqual(self.post('/view-delete',id=1,revision=1,confirm=1)[0],303)
        self.assertNotIn('Changed',self.request('GET','/')[2])

    def test_group_switch_and_invalid_state(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Home')
        self.assertEqual(self.request('GET',f'/?group=category&collapsed={c}')[0],200)
        self.assertEqual(self.request('GET',f'/?group=project&previous_group=category&collapsed={c}')[0],200)
        self.assertEqual(self.request('GET',f'/?group=project&collapsed={c}')[0],400)
        self.assertEqual(self.post('/view-save',name='Invalid',**(views.DEFAULT|{'collapsed':'none'}))[0],400)


if __name__=='__main__':
    unittest.main()
