"""Organization, filtered sorting, migration and personal backup roundtrips."""
import sqlite3
import re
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
        for k in packages.ORG_TABLES | packages.REMINDER_TABLES | packages.VIEW_TABLES | packages.PLANNING_TABLES | packages.BUDGET_TABLES | packages.HISTORY_TABLES | packages.PURCHASE_AUDIT_TABLES | packages.PRICE_AUDIT_TABLES | packages.OFFER_AUDIT_TABLES | packages.PURCHASE_REPLACEMENT_TABLES | packages.VARIANT_AUDIT_TABLES:
            del data['tables'][k]
        data['sequences']={k:v for k,v in data['sequences'].items() if k not in packages.ORG_TABLES | packages.REMINDER_TABLES | packages.VIEW_TABLES | packages.PLANNING_TABLES | packages.BUDGET_TABLES | packages.HISTORY_TABLES | packages.PURCHASE_AUDIT_TABLES | packages.PRICE_AUDIT_TABLES | packages.OFFER_AUDIT_TABLES | packages.PURCHASE_REPLACEMENT_TABLES | packages.VARIANT_AUDIT_TABLES}
        legacy=packages.decode(packages.encode(data),'personal')
        self.assertEqual(legacy['tables']['wish_labels'],[])
        name=packages.restore(self.path,legacy)
        with closing(open_web_db(backups.private_dir(self.path)/name)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wishes').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)

    def test_v4_migration_backup(self):
        self.add()
        with closing(sqlite3.connect(self.path)) as db,db:
            for table in ('variant_changes','purchase_replacements','offer_changes','observation_changes','purchase_changes','purchase_history','personal_budgets','purchase_plans','saved_views','reminder_changes','wish_reminders','reminder_preferences','organization_changes','wish_labels','organization_labels'):
                db.execute('DROP TABLE '+table)
            db.execute('UPDATE web_schema SET version=4')
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT version FROM web_schema').fetchone()[0],15)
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


    def test_bulk_preview_apply_and_noop(self):
        self.add('One')
        self.add('Two')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Category')
            old=org.create(db,'tag','Old')
            new=org.create(db,'tag','New')
            project=org.create(db,'project','Project')
            org.assign(db,1,0,None,project,[old])
            selections=[(1,1),(2,0)]
            plan=org.preview_bulk(db,selections,category=c,add_tags=[new],remove_tags=[old])
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],2)
            self.assertEqual(org.apply_bulk(db,plan,selections,category=c,add_tags=[new],remove_tags=[old]),2)
            self.assertEqual([tuple(r) for r in db.execute('SELECT wish_id,label_id FROM wish_labels ORDER BY wish_id,label_id')],[(1,c),(1,new),(1,project),(2,c),(2,new)])
            self.assertEqual([tuple(r) for r in db.execute('SELECT revision,notes FROM wishes ORDER BY id')],[(2,'Test'),(1,'Test')])
            with self.assertRaises(ValueError):
                org.apply_bulk(db,plan,selections,category=c,add_tags=[new],remove_tags=[old])
            fresh=[(1,2),(2,1)]
            noop=org.preview_bulk(db,fresh,category=c,add_tags=[new])
            before=db.execute('SELECT count(*) FROM organization_changes').fetchone()[0]
            self.assertEqual(org.apply_bulk(db,noop,fresh,category=c,add_tags=[new]),0)
            self.assertEqual(db.execute('SELECT count(*) FROM organization_changes').fetchone()[0],before)

    def test_bulk_stale_label_and_wish(self):
        self.add('One')
        self.add('Two')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Before')
            selections=[(1,0),(2,0)]
            plan=org.preview_bulk(db,selections,category=c)
            org.rename(db,c,0,'After')
            with self.assertRaises(ValueError):
                org.apply_bulk(db,plan,selections,category=c)
            plan=org.preview_bulk(db,selections,category=c)
            decide(db,[(2,0)],'defer')
            with self.assertRaises(ValueError):
                org.apply_bulk(db,plan,selections,category=c)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)

    def test_bulk_invalid_and_atomic_rollback(self):
        self.add('One')
        self.add('Two')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Category')
            tags=[org.create(db,'tag',f'Bulk {i}') for i in range(21)]
            selections=[(1,0),(2,0)]
            for bad in ([],[(1,0),(1,0)],[(True,0)],[(1,99)],[(999,0)]):
                with self.assertRaises(ValueError):
                    org.preview_bulk(db,bad,category=c)
            for kwargs in ({'category':tags[0]},{'add_tags':[c]},{'add_tags':tags},
                           {'add_tags':[tags[0]],'remove_tags':[tags[0]]},{'remove_tags':[999]}):
                with self.assertRaises(ValueError):
                    org.preview_bulk(db,selections,**kwargs)
            plan=org.preview_bulk(db,selections,category=c)
            db.execute("""CREATE TEMP TRIGGER fail_bulk BEFORE INSERT ON organization_changes
                WHEN NEW.wish_id=2 BEGIN SELECT RAISE(ABORT,'test'); END""")
            with self.assertRaises(sqlite3.IntegrityError):
                org.apply_bulk(db,plan,selections,category=c)
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT count(*) FROM organization_changes').fetchone()[0],0)
            self.assertEqual([r[0] for r in db.execute('SELECT revision FROM wishes ORDER BY id')],[0,0])

    def test_bulk_http_preview_confirm_replay(self):
        self.add('Bulk One')
        self.add('Bulk Two')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Home')
            tag=org.create(db,'tag','Keep')
            org.assign(db,1,0,None,None,[tag])
        from test_lifecycle import Tests as Multi
        status,_,body=Multi.post(self,'/organization-bulk-select',selection=['1:1','2:0'])
        self.assertEqual(status,200)
        self.assertIn('Bulk One',body)
        self.assertIn('Bulk Two',body)
        status,_,body=Multi.post(self,'/organization-bulk-preview',selection=['1:1','2:0'],category=c,project='keep')
        self.assertEqual(status,200)
        self.assertIn('2 Änderungen',body)
        self.assertIn('Vorher',body)
        key=re.search(r'name="key" value="([^"]+)"',body).group(1)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],1)
        self.assertEqual(self.request('POST','/organization-bulk-confirm',{'csrf':'bad','key':key})[0],403)
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],200)
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],409)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],3)

    def test_bulk_http_stale_cancel_and_expiry(self):
        self.add('Bulk')
        with closing(open_web_db(self.path)) as db:
            c=org.create(db,'category','Home')
        def preview():
            status,_,body=self.post('/organization-bulk-preview',selection='1:0',category=c,project='keep')
            self.assertEqual(status,200)
            return re.search(r'name="key" value="([^"]+)"',body).group(1)
        key=preview()
        self.assertEqual(self.post('/organization-bulk-cancel',key=key)[0],303)
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],409)
        key=preview()
        with closing(open_web_db(self.path)) as db:
            org.rename(db,c,0,'Other')
        self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],409)
        from unittest.mock import patch
        import time
        key=preview()
        with patch('web_preview.time.monotonic',return_value=time.monotonic()+601):
            self.assertEqual(self.post('/organization-bulk-confirm',key=key)[0],409)
        with closing(open_web_db(self.path)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM wish_labels').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT revision FROM wishes').fetchone()[0],0)

    def test_grouping_before_pagination_and_counts(self):
        with closing(open_web_db(self.path)) as db:
            with db:
                db.executemany("INSERT INTO wishes(title,intent,research,target_cents) VALUES (?,'want','idea',?)",
                               [(f'Item {i:02}',i if i!=5 else None) for i in range(65)])
            a=org.create(db,'category','Alpha')
            z=org.create(db,'category','Zulu')
            for wid in range(1,56):
                org.assign(db,wid,0,a,None,[])
            org.assign(db,65,0,z,None,[])
            for direction in ('asc','desc'):
                first=list_wishes(db,organization=True,group_by='category',sort='target',direction=direction)
                second=list_wishes(db,organization=True,group_by='category',sort='target',direction=direction,offset=50)
                self.assertEqual(len(first),51)
                self.assertTrue(all(r['category_name']=='Alpha' and r['group_count']==55 for r in first))
                combined=first[:50]+second
                self.assertEqual(len({r['id'] for r in combined}),65)
                self.assertIsNone(combined[54]['target_cents'])
                self.assertEqual(combined[55]['category_name'],'Zulu')
                self.assertTrue(all(r['category_name'] is None and r['group_count']==9 for r in combined[56:]))
            filtered=list_wishes(db,organization=True,group_by='category',search='Item 0')
            self.assertEqual(len(filtered),10)
            self.assertTrue(all(r['group_count']==10 for r in filtered))
            with self.assertRaises(ValueError):
                list_wishes(db,organization=True,group_by='tag')
            with self.assertRaises(ValueError):
                list_wishes(db,group_by='category')

    def test_grouping_http_and_archive(self):
        self.add('Grouped first')
        self.add('Ungrouped second')
        with closing(open_web_db(self.path)) as db:
            project=org.create(db,'project','<Test project>')
            org.assign(db,1,0,None,project,[])
        status,_,body=self.request('GET','/?group=project&sort=title&dir=asc')
        self.assertEqual(status,200)
        self.assertIn('&lt;Test project&gt; · 1 auf dieser Seite / 1 gefiltert',body)
        self.assertIn('Ohne Zuordnung · 1 auf dieser Seite / 1 gefiltert',body)
        self.assertEqual(body.count('name="selection"'),2)
        self.assertEqual(body.count('id="bulk"'),1)
        self.assertIn('group=project',body)
        self.assertEqual(self.request('GET','/?group=tag')[0],400)
        self.assertEqual(self.post('/decision',id=1,revision=1,action='archive')[0],303)
        body=self.request('GET','/?archived=1&group=project')[2]
        self.assertIn('Grouped first',body)
        self.assertNotIn('Ungrouped second',body)

    def test_column_selection_and_links(self):
        self.add('Column test')
        status,_,body=self.request('GET','/?columns=custom&column=target&group=category&sort=priority')
        self.assertEqual(status,200)
        self.assertIn('Column test',body)
        self.assertIn('110,99',body)
        self.assertIn('Sortierung nach ausgeblendeter Spalte: Priorität',body)
        self.assertIn('columns=title%2Ctarget',body)
        self.assertNotIn('>Preis¹</a>',body)
        self.assertEqual(body.count('<th scope="col"'),2)
        self.assertEqual(body.count('name="selection"'),1)
        status,_,body=self.request('GET','/?columns=title')
        self.assertEqual(status,200)
        self.assertEqual(body.count('<th scope="col"'),1)
        self.assertEqual(self.request('GET','/?columns=target')[0],400)
        self.assertEqual(self.request('GET','/?columns=title,unknown')[0],400)
        self.assertEqual(self.request('GET','/?columns=title,title')[0],400)
        self.assertEqual(self.request('GET','/')[2].count('<th scope="col"'),10)


if __name__=='__main__':
    unittest.main(defaultTest='Tests')
