"""Organization, filtered sorting, migration and personal backup roundtrips."""
import sqlite3
import unittest
from contextlib import closing

import test_web_preview
import organization as org
import data_packages as packages
import managed_backups as backups
from backup_db import inspect
from web_preview import open_web_db
from wish_lifecycle import list_wishes,decide

Base=test_web_preview.Tests


class Tests(unittest.TestCase):
    setUp=Base.setUp
    request=Base.request
    post=Base.post
    add=Base.add

    def test_unicode_duplicates_and_rename(self):
        with closing(open_web_db(self.path)) as db:
            lid=org.create(db,'category',' Ｈaushalt ')
            with self.assertRaises(sqlite3.IntegrityError):
                org.create(db,'category','HAUSHALT')
            org.create(db,'project','Haushalt')
            org.rename(db,lid,0,'Wohnen')
            with self.assertRaises(ValueError):
                org.rename(db,lid,0,'Alt')
            self.assertEqual(db.execute('SELECT name FROM organization_labels WHERE id=?',(lid,)).fetchone()[0],'Wohnen')

    def test_assignment_audit_revision_and_noop(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Haushalt')
            p=org.create(db,'project','Umzug')
            t=org.create(db,'tag','Wichtig')
            org.assign(db,1,0,c,p,[t])
            org.assign(db,1,1,c,p,[t])
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],1)
            with self.assertRaises(ValueError):
                org.assign(db,1,0,None,None,[])
            with self.assertRaises(ValueError):
                org.assign(db,1,1,p,c,[t])
            org.assign(db,1,1,None,p,[])
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],1)
            self.assertEqual(db.execute("SELECT count(*) FROM organization_changes WHERE action='remove'").fetchone()[0],2)
            self.assertEqual(db.execute('SELECT notes FROM wishes').fetchone()[0],'Test')

    def test_filters_global_sort_and_missing_last(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research) VALUES (?,'want','idea')",[(f'W{i:02}',) for i in range(60)])
            a=org.create(db,'category','Alpha')
            z=org.create(db,'category','Zulu')
            t=org.create(db,'tag','Tag')
            org.assign(db,1,0,z,None,[t])
            org.assign(db,60,0,a,None,[t])
            for direction,expected in [('asc',[60,1]),('desc',[1,60])]:
                rows=list_wishes(db,organization=True,sort='category',direction=direction)
                self.assertEqual([r['id'] for r in rows[:2]],expected)
                self.assertIsNone(rows[2]['category_name'])
            self.assertEqual(len(list_wishes(db,organization=True,category='none')),51)
            self.assertEqual([r['id'] for r in list_wishes(db,organization=True,tag=str(t))],[60,1])
            self.assertEqual([r['id'] for r in list_wishes(db,organization=True,category=str(a))],[60])

    def test_groups_respect_archive_and_reactivation(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Haushalt')
            org.assign(db,1,0,c,None,[])
            self.assertEqual(org.groups(db)[0]['count'],1)
            decide(db,[(1,1)],'archive')
            self.assertEqual(org.groups(db)[0]['count'],0)
            self.assertEqual(org.groups(db,True)[0]['count'],1)
            decide(db,[(1,2)],'restore')
            self.assertEqual(org.groups(db)[0]['count'],1)

    def test_http_create_assign_filter_rename(self):
        self.add('SSD')
        self.add('Camera')
        self.assertEqual(self.post('/organization-create',kind='category',name='Technik')[0],303)
        self.assertEqual(self.post('/organization-create',kind='tag',name='Wichtig')[0],303)
        self.assertEqual(self.post('/organization-assign',id=1,revision=0,category=1,project='',tag=2)[0],303)
        self.assertIn('Tags auswählen',self.request('GET','/wish?id=1')[2])
        status,_,body=self.request('GET','/?category=1')
        self.assertEqual(status,200)
        self.assertIn('SSD',body)
        self.assertNotIn('Camera',body)
        self.assertEqual(self.post('/organization-rename',id=1,revision=0,name='Elektronik')[0],303)
        self.assertIn('Elektronik',self.request('GET','/?category=1')[2])
        self.assertEqual(self.request('POST','/organization-assign',{'csrf':'bad'})[0],403)

    def test_package_roundtrip_and_legacy(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Haushalt')
            org.assign(db,1,0,c,None,[])
            data=packages.decode(packages.export(db,'personal'),'personal')
        name=packages.restore(self.path,data)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],1)
            self.assertEqual(inspect(db),2)
        data['version']=1
        data['web_schema']=4
        for k in packages.ORG_TABLES | packages.REMINDER_TABLES:
            del data['tables'][k]
        data['sequences']={k:v for k,v in data['sequences'].items() if k not in packages.ORG_TABLES | packages.REMINDER_TABLES}
        legacy=packages.decode(packages.encode(data),'personal')
        self.assertEqual(legacy['tables']['wish_labels'],[])
        name=packages.restore(self.path,legacy)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)

    def test_v4_migration_backup(self):
        self.add()
        with closing(sqlite3.connect(self.path)) as db,db:
            for table in ('reminder_changes','wish_reminders','reminder_preferences','organization_changes','wish_labels','organization_labels'):
                db.execute('DROP TABLE '+table)
            db.execute('UPDATE web_schema SET version=4')
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],6)
            self.assertEqual(db.execute('SELECT title FROM wishes').fetchone()[0],'SSD')
        before,=self.path.parent.glob('*.pre-migration-*.sqlite')
        with closing(sqlite3.connect(before)) as db:
            self.assertEqual(inspect(db),2)
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],4)

    def test_tag_limit_and_rollback(self):
        self.add()
        with closing(open_web_db(self.path)) as db:
            tags=[org.create(db,'tag',f'T{i}') for i in range(21)]
            with self.assertRaises(ValueError):
                org.assign(db,1,0,None,None,tags)
            db.execute("""CREATE TEMP TRIGGER fail_org BEFORE INSERT ON organization_changes BEGIN SELECT RAISE(ABORT,'test'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                org.assign(db,1,0,None,None,[tags[0]])
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],0)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
