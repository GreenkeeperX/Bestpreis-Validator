"""Domain POST route groups. The dispatcher owns form validation and DB lifetime."""
import re
import secrets
import sqlite3
import time
from urllib.parse import urlencode
from web_common import esc, price_input, INTENTS, RESEARCH
from web_prices import MAX_OFFSET
from web_organization import bulk_org_form, bulk_org_selection, bulk_org_preview_page
from web_import import preview_page, result_page
from store_v2 import update_wish
from source_registry import check_source, sample_summary
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text
from source_links import checked_url
from list_import import parse_list, ImportInputError
from wish_lifecycle import decide, set_priority
from manual_prices import add_alternative, add_offer, record, change_observation, change_offer_state, replace_offer, change_variant, replace_variant
import import_journal as journal
import source_corrections as corrections
import organization as org
import review_reminders as reminders
import saved_views as views
import purchase_planning as planning
import personal_budgets as budgets
import purchase_history as purchases

IMPORT_PAGE = 100


def handle_source_views(self,db,server_state,f,fields):
    if self.path=='/source-check':
        state=check_source(db,f['source_id'])
        if state=='invalid_history':
            return self.reply('Historische Quellenprüfungen ungültig. Keine Netzabfrage ausgeführt. <a href="/settings">Einstellungen</a>',409)
        if state!='finished':
            return self.reply('Verbindungstest läuft bereits, wurde abgelöst oder Ruhezeit aktiv. <a href="/settings">Einstellungen</a>',409)
        return self.redirect('/settings')
    if self.path=='/source-sample':
        if len(f['sample'].encode('utf-8'))>50000:
            raise ValueError('sample too large')
        result=sample_summary(f['sample'])
        return self.reply(f'<h2>Lokale Extraktionsprobe</h2><p>{result["count"]} unbestätigte Kandidaten · {result["eur"]} EUR · {result["shipping"]} mit Versand · {result["identity"]} mit Kennung · {result["issues"]} Hinweise</p><p>Keine Live-Verifikation oder Zuordnung. <a href="/settings">Einstellungen</a></p>')
    if self.path in ('/view-save','/view-update','/view-delete'):
        if self.path=='/view-delete':
            if f.get('confirm')!='1':
                raise ValueError('explicit confirmation required')
            views.remove(db,int(f['id']),int(f['revision']))
            return self.redirect('/')
        state=views.checked_state({key:f[key] for key in views.DEFAULT},db)
        if self.path=='/view-save':
            views.save(db,f['name'],state)
        else:
            if f.get('confirm')!='1':
                raise ValueError('explicit confirmation required')
            vid,revision=map(int,f['target'].split(':'))
            row=db.execute('SELECT name FROM saved_views WHERE id=? AND revision=?',(vid,revision)).fetchone()
            if row is None:
                raise ValueError('stale view')
            views.update(db,vid,revision,f['name'].strip() or row[0],state)
        return self.redirect('/?'+urlencode(state))
    raise AssertionError('unregistered source_views route')


def handle_planning_purchases(self,db,server_state,f,fields):
    if self.path in ('/budget-create','/budget-update','/budget-delete'):
        kind=f['kind']
        if kind not in budgets.KINDS:
            raise ValueError('invalid budget kind')
        if self.path=='/budget-create':
            budgets.create(db,kind,f['scope_key'],price_input(f['amount']))
        else:
            bid,revision=int(f['id']),int(f['revision'])
            if self.path=='/budget-delete':
                if f.get('confirm')!='1':
                    raise ValueError('explicit confirmation required')
                budgets.remove(db,bid,revision)
            else:
                budgets.update(db,bid,revision,price_input(f['amount']))
        return self.redirect('/budgets?'+urlencode(dict(kind=kind,deferred=int(f.get('deferred')=='1'))))
    if self.path=='/purchase-record':
        wid=int(f['id'])
        purchases.record(db,wid,int(f['revision']),f['day'],int(f['quantity']),price_input(f['paid']),f['merchant'],price_input(f['discount']),price_input(f['cashback']))
        return self.redirect(f'/wish?id={wid}')
    if self.path=='/purchase-replace':
        if f.get('confirm')!='1':
            raise ValueError('explicit confirmation required')
        new=purchases.replace_purchase(db,int(f['id']),int(f['revision']),f['day'],int(f['quantity']),price_input(f['paid']),f['merchant'],price_input(f['discount']),price_input(f['cashback']),f['reason'])
        return self.redirect(f'/purchase-changes?id={new}')
    if self.path in ('/purchase-cashback','/purchase-void'):
        pid,revision=int(f['id']),int(f['revision'])
        if self.path=='/purchase-void':
            if f.get('confirm')!='1':
                raise ValueError('explicit confirmation required')
            wid=purchases.correct(db,pid,revision,voided=int(f['voided']))
        else:
            amount=price_input(f['amount'])
            if amount is None:
                raise ValueError('cashback amount required')
            wid=purchases.correct(db,pid,revision,cashback=amount)
        return self.redirect(f'/wish?id={wid}' if f.get('detail')=='1' else '/purchase-history')
    if self.path=='/purchase-plan':
        wid=int(f['id'])
        planning.set_plan(db,wid,int(f['revision']),f['start'] or None,f['end'] or None,int(f['quantity']) if f['quantity'] else None,int(f['urgency']) if f['urgency'] else None,price_input(f['unit']))
        return self.redirect(f'/wish?id={wid}')
    if self.path=='/reminder':
        wid=int(f['id'])
        reminders.set_reminder(db,wid,int(f['revision']),f['due_date'])
        return self.redirect(f'/wish?id={wid}')
    if self.path=='/review-days':
        reminders.set_review_days(db,int(f['days']))
        return self.redirect('/settings')
    raise AssertionError('unregistered planning_purchases route')


def handle_organization(self,db,server_state,f,fields):
    token=server_state.token
    organization_lock,staged_organization=server_state.organization_lock,server_state.staged_organization
    if self.path=='/organization-bulk-select':
        return self.reply(bulk_org_form(db,token,bulk_org_selection(fields)))
    if self.path in ('/organization-bulk-preview','/organization-bulk-confirm','/organization-bulk-cancel'):
        if not organization_lock.acquire(blocking=False):
            return self.reply('Andere Organisationsaktion läuft bereits.',409)
        try:
            if staged_organization and staged_organization['deadline']<=time.monotonic():
                staged_organization.clear()
            if self.path=='/organization-bulk-preview':
                # Only one outstanding preview per local server.
                staged_organization.clear()
                selections=bulk_org_selection(fields)
                def single(value):
                    return 'keep' if value=='keep' else None if value=='none' else int(value)
                kwargs=dict(category=single(f['category']),project=single(f['project']),
                            add_tags=[int(x) for x in fields.get('add_tag',[])],
                            remove_tags=[int(x) for x in fields.get('remove_tag',[])])
                plan=org.preview_bulk(db,selections,**kwargs)
                key=secrets.token_urlsafe(32)
                staged_organization.update(key=key,deadline=time.monotonic()+600,plan=plan,selections=selections,kwargs=kwargs)
                return self.reply(bulk_org_preview_page(plan,token,key))
            if not staged_organization or not secrets.compare_digest(f.get('key','').encode('utf-8'),staged_organization['key'].encode('ascii')):
                return self.reply('Vorschau ungültig oder abgelaufen. Bitte erneut auswählen. <a href="/">Vorhaben</a>',409)
            staged=dict(staged_organization)
            staged_organization.clear()
            if self.path=='/organization-bulk-cancel':
                return self.redirect('/')
            try:
                count=org.apply_bulk(db,staged['plan'],staged['selections'],**staged['kwargs'])
            except (ValueError,sqlite3.Error):
                return self.reply('Organisation nicht geändert. Konflikt oder Fehler; bitte neue Vorschau erstellen. <a href="/">Vorhaben</a>',409)
            return self.reply(f'<h2>Organisation gespeichert</h2><p>{count} Vorhaben geändert; {len(staged["selections"])-count} unverändert.</p><a href="/">Vorhaben</a>')
        finally:
            organization_lock.release()
    if self.path in ('/organization-create','/organization-rename','/organization-assign'):
        if self.path=='/organization-create':
            org.create(db,f['kind'],f['name'])
        elif self.path=='/organization-rename':
            org.rename(db,int(f['id']),int(f['revision']),f['name'])
        else:
            wid=int(f['id'])
            org.assign(db,wid,int(f['revision']),int(f['category']) if f['category'] else None,int(f['project']) if f['project'] else None,[int(x) for x in fields.get('tag',[])])
            return self.redirect(f'/wish?id={wid}')
        return self.redirect('/organization')
    raise AssertionError('unregistered organization route')


def handle_wishes(self,db,server_state,f,fields):
    if self.path in ('/source-remove','/source-restore'):
        wid,rev=int(f['id']),int(f['revision'])
        if self.path=='/source-remove':
            corrections.remove(db,wid,rev,f['url'],f['source'])
        else:
            corrections.restore(db,wid,rev,int(f['event']))
        return self.redirect(f'/wish?id={wid}')
    if self.path in ('/decision','/bulk','/priority'):
        if self.path=='/priority':
            wid=int(f['id'])
            set_priority(db,wid,int(f['revision']),int(f['priority']) if f['priority'] else None)
            return self.redirect(f'/wish?id={wid}')
        if self.path=='/decision':
            wid=int(f['id'])
            decide(db,[(wid,int(f['revision']))],f['action'])
            return self.redirect(f'/wish?id={wid}')
        pairs=[tuple(map(int,x.split(':'))) for x in fields.get('selection',[])]
        if any(len(x)!=2 for x in pairs):
            raise ValueError('invalid selection')
        decide(db,pairs,f['action'])
        return self.redirect('/?archived=1' if f['action'] in ('archive','defer','discard','done') else '/')
    if self.path in ('/add','/edit'):
        title=stripped_text(f['title'],BASE_TEXT_LIMITS['title'])
        notes=checked_text(f.get('notes',''),BASE_TEXT_LIMITS['notes'],allow_blank=True)
        if f['intent'] not in INTENTS or f['research'] not in RESEARCH:
            raise ValueError('Ungültiger Kaufwunsch')
        target=price_input(f.get('target',''))
        if self.path=='/add':
            with db:
                db.execute('INSERT INTO wishes(title,intent,research,notes,target_cents) VALUES (?,?,?,?,?)',(title,f['intent'],f['research'],notes,target))
        else:
            if 'archived' in f:
                raise ValueError('use explicit lifecycle action')
            update_wish(db,int(f['id']),int(f['revision']),title=title,intent=f['intent'],research=f['research'],notes=notes,target_cents=target,archived=None)
            return self.redirect(f'/wish?id={int(f["id"])}')
        return self.redirect('/')
    raise AssertionError('unregistered wishes route')


def price_return_context(f,route):
    """Validate optional form navigation before any mutation."""
    names=('return_view','return_variant_offset','return_offer_offset')
    if not any(name in f for name in names):
        return None
    if not all(name in f for name in names):
        raise ValueError('incomplete price return context')
    view=f['return_view']
    if view not in ('wish','offers') or (route=='/alternative' and view!='wish'):
        raise ValueError('invalid price return view')
    offsets=[]
    for name in names[1:]:
        value=f[name]
        if not re.fullmatch(r'0|[1-9][0-9]{0,6}',value) or int(value)>MAX_OFFSET:
            raise ValueError('invalid price return offset')
        offsets.append(int(value))
    if view=='wish' and offsets[1]!=0:
        raise ValueError('invalid inline offer offset')
    return view,*offsets


def price_return_location(wid,vid,context):
    if context is None:
        return f'/wish?id={wid}'
    view,parent,offset=context
    if view=='offers':
        return '/variant-offers?'+urlencode(dict(wish_id=wid,variant_id=vid,offset=offset,variant_offset=parent))
    return '/wish?'+urlencode(dict(id=wid,variant_offset=parent,prices=1))+'#prices'


def handle_prices(self,db,server_state,f,fields):
    if self.path in ('/variant-state','/variant-replace'):
        wid,vid,revision=int(f['wish_id']),int(f['id']),int(f['revision'])
        if f.get('confirm')!='1':
            raise ValueError('explicit variant confirmation required')
        if self.path=='/variant-state':
            if f['excluded'] not in ('0','1'):
                raise ValueError('invalid state')
            change_variant(db,wid,vid,revision,f['excluded']=='1',f['reason'])
        else:
            replace_variant(db,wid,vid,revision,f['manufacturer'],f['model'],f['description'],f.get('gtin') or None,f['reason'])
        return self.redirect(f'/variant-manage?wish_id={wid}&variant_id={vid}')
    if self.path in ('/offer-state','/offer-replace'):
        wid=int(f['wish_id'])
        oid=int(f['id'])
        revision=int(f['revision'])
        if f.get('confirm')!='1':
            raise ValueError('explicit offer confirmation required')
        if self.path=='/offer-state':
            change_offer_state(db,wid,oid,revision,f['state'],f['reason'],expected_variant_revision=int(f['variant_revision']))
        else:
            replace_offer(db,wid,oid,revision,f['merchant'],f['url'],f['condition'],f['reason'],expected_variant_revision=int(f['variant_revision']))
        return self.redirect(f'/offer-manage?wish_id={wid}&offer_id={oid}')
    if self.path=='/observation-change':
        wid=int(f['wish_id'])
        oid=int(f['id'])
        if f.get('confirm')!='1' or f['excluded'] not in ('0','1'):
            raise ValueError('explicit correction confirmation required')
        change_observation(db,wid,oid,int(f['revision']),f['excluded']=='1',f['reason'],expected_variant_revision=int(f['variant_revision']))
        row=db.execute('SELECT offer_id FROM price_observations WHERE id=?',(oid,)).fetchone()
        return self.redirect(f'/price-history?wish_id={wid}&offer_id={row[0]}')
    if self.path in ('/alternative','/offer','/observation'):
        wid=int(f['wish_id'])
        context=price_return_context(f,self.path)
        vid=None
        if self.path=='/alternative':
            add_alternative(db,wid,f['manufacturer'],f['model'],f['description'],f.get('gtin') or None)
        elif self.path=='/offer':
            vid=int(f['variant_id'])
            add_offer(db,wid,vid,f['merchant'],checked_url(f['url']),f['condition'],expected_variant_revision=int(f.get('variant_revision','0')))
        else:
            oid=int(f['offer_id'])
            if context is not None and context[0]=='offers':
                row=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(oid,)).fetchone()
                if row is None:
                    raise ValueError('unknown offer')
                vid=row[0]
            cond={'':None,'0':False,'1':True}[f['conditional']]
            record(db,wid,oid,price_input(f.get('price','')),price_input(f.get('shipping','')),f['availability'],cond,expected_revision=int(f.get('offer_revision','0')),expected_variant_revision=int(f.get('variant_revision','0')))
        return self.redirect(price_return_location(wid,vid,context))
    raise AssertionError('unregistered prices route')


def handle_imports(self,db,server_state,f,fields):
    token=server_state.token
    if self.path in ('/preview','/preview-file'):
        rows,stats=parse_list(f['raw'],f['mode'],f['source'])
        target=(int(f['target_id']),int(f['target_revision'])) if 'target_id' in f else None
        if target is not None and len(rows)>IMPORT_PAGE:
            raise ImportInputError('Direkte Zuordnung zu einem Vorhaben: höchstens 100 Links pro Import.')
        with journal.transaction(db):
            if db.execute("SELECT count(*) FROM import_batches WHERE status='open'").fetchone()[0]>=journal.MAX_OPEN:
                raise ImportInputError('Vier offene Importe: bitte einen fortsetzen oder abbrechen.')
            if db.execute('SELECT count(*) FROM import_batches').fetchone()[0]>=journal.MAX_BATCHES:
                raise ImportInputError('Importjournal voll: bitte ein abgeschlossenes Journal entfernen.')
            bid=journal.create(db,rows,stats,target)
            body=preview_page(db,bid,token)
        return self.reply(body)
    if self.path in ('/import-resume','/import-abandon','/import-forget'):
        bid=int(f['id'])
        with journal.transaction(db):
            if self.path=='/import-resume':
                try:
                    body=preview_page(db,bid,token)
                except ValueError:
                    return self.reply('Vorhaben geändert oder Import abgeschlossen. Rest ggf. im <a href="/import">Importjournal</a> abbrechen.',409)
            elif self.path=='/import-abandon':
                journal.cancel(db,bid)
                body=result_page(db,bid,'Rest abgebrochen. Bereits bestätigte Seiten bleiben erhalten.')
            else:
                journal.forget(db,bid)
                body='<h2>Journal entfernt</h2><p>Vorhaben und Quellenbelege bleiben erhalten.</p><a href="/import">Einlesen</a>'
        return self.reply(body)
    if self.path in ('/commit','/commit-selected','/import-skip','/import-cancel'):
        action={'/commit':'all','/commit-selected':'selected','/import-skip':'skip','/import-cancel':'cancel'}[self.path]
        picked=fields.get('include',[])
        if any(not re.fullmatch(r'0|[1-9][0-9]?',x) for x in picked):
            raise ValueError('invalid selection')
        with journal.transaction(db):
            bid,notice,conflict=journal.apply(db,f.get('key',''),action,[int(x) for x in picked],scope=token)
            if bid is None:
                body=esc(notice)
            elif journal.batch(db,bid)['status']=='open':
                try:
                    body=preview_page(db,bid,token,notice)
                except ValueError:
                    body=esc(notice)+' <a href="/import">Importjournal</a>'
                    conflict=True
            else:
                body=result_page(db,bid,notice)
        return self.reply(body,409 if conflict else 200)
    raise AssertionError('unregistered imports route')


# Exact paths only. The registration check prevents silent route overwrites.
ROUTE_GROUPS=(
    (handle_source_views,('/source-check','/source-sample','/view-save','/view-update','/view-delete',)),
    (handle_planning_purchases,('/budget-create','/budget-update','/budget-delete','/purchase-record','/purchase-replace','/purchase-cashback','/purchase-void','/purchase-plan','/reminder','/review-days',)),
    (handle_organization,('/organization-bulk-select','/organization-bulk-preview','/organization-bulk-confirm','/organization-bulk-cancel','/organization-create','/organization-rename','/organization-assign',)),
    (handle_wishes,('/source-remove','/source-restore','/decision','/bulk','/priority','/add','/edit',)),
    (handle_prices,('/variant-state','/variant-replace','/offer-state','/offer-replace','/observation-change','/alternative','/offer','/observation',)),
    (handle_imports,('/preview','/preview-file','/import-resume','/import-abandon','/import-forget','/commit','/commit-selected','/import-skip','/import-cancel',)),
)
MUTATION_ROUTES={}
for handler,paths in ROUTE_GROUPS:
    for route in paths:
        if route in MUTATION_ROUTES:
            raise RuntimeError('duplicate POST route')
        MUTATION_ROUTES[route]=handler
