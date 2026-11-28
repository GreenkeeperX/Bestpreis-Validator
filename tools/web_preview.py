"""Local-only experimental web UI and URL/CSV import. No outbound requests."""
import argparse
import csv
import re
import secrets
import sqlite3
import shutil
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlencode

from store_v2 import update_wish
from web_schema import open_web_db
from source_registry import SOURCES, check_source, sample_summary
from web_common import esc, price_input, price_text, options, page, money, source_link, signed_money, INTENTS, RESEARCH
from web_prices import price_panel, variant_manage_page, offer_manage_page, price_history_page, observation_changes_page
from web_purchases import purchase_record_table, purchase_history_panel, purchase_history_page, purchase_changes_page
from web_planning import planning_panel, planning_page, planning_summary_page, budget_page
from web_settings import backup_panel, package_panel, settings_panel
from web_organization import org_options, organization_panel, organization_manager, group_panel, bulk_org_selection, bulk_org_form, bulk_org_preview_page
from web_import import browser_export_panel, import_form, preview_page, journal_panel, import_detail, result_page
from web_wishes import wish_form, decision_panel, correction_form, correction_history, WISH_COLUMNS, selected_columns, columns_panel, saved_views_panel, wish_page_details, wish_table, wish_table_rows
from wish_store import add_wish
from field_validation import BASE_TEXT_LIMITS, checked_text, stripped_text
from source_links import checked_url, plan_import, import_rows, import_conflict
from list_import import parse_list, read_upload, ImportInputError
from portal_links import product_key, key_label
from browser_export import bookmarklet
from collections import Counter
from itertools import groupby
import import_journal as journal
import source_corrections as corrections
import managed_backups as backups
import data_packages as packages
import organization as org
import review_reminders as reminders
import saved_views as views
import purchase_planning as planning
import personal_budgets as budgets
import purchase_history as purchases
from wish_lifecycle import list_wishes, decide, set_priority, STATES, PRIORITIES, ACTIONS
from manual_prices import add_alternative, add_offer, record, overview, history, CONDITIONS, AVAILABILITY, reached_targets, change_observation, observation_changes, OFFER_STATES, offer_changes, offer_revision, change_offer_state, replace_offer, variant_revision, variant_changes, change_variant, replace_variant

LIMIT = 100
MAX_BODY = 262144
MAX_QUERY_FIELDS = 256
MAX_CONNECTIONS = 16
MAX_IMPORT_BODY = 3100000
IMPORT_PAGE = 100


def parse_import(raw, mode, source):
    # Keep the existing test/CLI-facing helper compatible.
    return parse_list(raw,mode,source)[0]


class BoundedHTTPServer(ThreadingHTTPServer):
    """Bound concurrent connection handlers, including slow local clients."""
    def __init__(self,address,handler,*,max_connections=MAX_CONNECTIONS):
        if type(max_connections) is not int or not 1<=max_connections<=128:
            raise ValueError('invalid connection limit')
        self.slots=threading.BoundedSemaphore(max_connections)
        super().__init__(address,handler)

    def process_request(self,request,client_address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(0.2)
                request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Length: 0\r\nRetry-After: 1\r\nConnection: close\r\n\r\n')
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request,client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,client_address):
        try:
            super().process_request_thread(request,client_address)
        finally:
            self.slots.release()

    def handle_error(self,request,client_address):
        # Do not emit tracebacks containing local paths or private request data.
        # Expected validation errors are returned by the handler.
        import sys
        print('Bestpreis-Validator: interner HTTP-Verbindungsfehler.',file=sys.stderr)


def make_server(path,port=0,*,max_connections=MAX_CONNECTIONS):
    token = secrets.token_urlsafe(32)
    package_lock=threading.Lock()
    staged_package={}
    organization_lock=threading.Lock()
    staged_organization={}
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self,*args):
            pass  # URLs and private inputs are not logged.

        def reply(self,body,status=200):
            content=page(body)
            self.send_response(status)
            self.send_header('Content-Type','text/html; charset=utf-8')
            self.send_header('Content-Length',str(len(content)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header('Referrer-Policy','no-referrer')
            self.end_headers()
            self.wfile.write(content)

        def allowed(self):
            port=self.server.server_port
            return self.headers.get_all('Host') in ([f'127.0.0.1:{port}'],[f'localhost:{port}'])

        def redirect(self,location):
            self.send_response(303)
            self.send_header('Location',location)
            self.send_header('Cache-Control','no-store')
            self.end_headers()

        def do_GET(self):
            if not self.allowed():
                return self.reply('Ungültiger Host',403)
            try:
                p=urlsplit(self.path)
                q=parse_qs(p.query,max_num_fields=MAX_QUERY_FIELDS,errors='strict')
                with closing(open_web_db(path)) as db:
                    if p.path=='/organization':
                        return self.reply(organization_manager(db,token))
                    if p.path=='/settings':
                        return self.reply(settings_panel(db,token,path))
                    if p.path=='/purchase-history':
                        return self.reply(purchase_history_page(db,q,token))
                    if p.path=='/variant-manage':
                        return self.reply(variant_manage_page(db,q,token))
                    if p.path=='/offer-manage':
                        db.execute('BEGIN')
                        return self.reply(offer_manage_page(db,q,token))
                    if p.path=='/price-history':
                        db.execute('BEGIN')
                        return self.reply(price_history_page(db,q,token))
                    if p.path=='/observation-changes':
                        return self.reply(observation_changes_page(db,q))
                    if p.path=='/purchase-changes':
                        return self.reply(purchase_changes_page(db,q,token))
                    if p.path=='/budgets':
                        return self.reply(budget_page(db,q,token))
                    if p.path=='/planning-summary':
                        return self.reply(planning_summary_page(db,q))
                    if p.path=='/planning':
                        return self.reply(planning_page(db,q))
                    if p.path=='/now':
                        offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
                        intent=q.get('intent',[''])[0]
                        rows=reached_targets(db,offset=offset,limit=51,intent=intent or None)
                        body='<h2>Jetzt – Zielpreise erreicht</h2><p>Manuelle Beobachtungen, keine Live-Verifikation. Zielpreis erreicht bedeutet nicht Kaufempfehlung; Recherche und Kaufabsicht beachten.</p>'
                        body+=f'<form method="get" action="/now"><label>Kaufabsicht<select name="intent">{options({"":"Alle",**INTENTS},intent)}</select></label><button>Filtern</button></form>'
                        for row in rows[:50]:
                            body+=f'<article><a href="/wish?id={row["wish_id"]}">{esc(row["title"])}</a><p>{esc(row["manufacturer"])} {esc(row["model"])} · {esc(row["description"])}</p><p><strong>{money(row["total"])}</strong> · Ziel {money(row["target_cents"])} · {esc(row["merchant"])}</p><small>{INTENTS[row["intent"]]} · {RESEARCH[row["research"]]} · manuell erfasst</small></article>'
                        if not rows:
                            body+='<p>Keine passenden aktuellen Zielpreisangebote.</p>'
                        for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
                            if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
                                body+=f'<a href="/now?{esc(urlencode(dict(intent=intent,offset=off)))}">{label}</a> '
                        return self.reply(body)
                    if p.path=='/import':
                        return self.reply('<h2>Links einlesen</h2>'+browser_export_panel()+import_form(token)+journal_panel(db,token))
                    if p.path=='/import-detail':
                        return self.reply(import_detail(db,int(q.get('id',['0'])[0]),max(0,min(2000,int(q.get('offset',['0'])[0])))))
                    if p.path=='/wish':
                        wid=int(q.get('id',['0'])[0])
                        w=db.execute('SELECT * FROM wishes WHERE id=?',(wid,)).fetchone()
                        if w is None:
                            return self.reply('Kaufwunsch nicht gefunden',404)
                        link_offset=max(0,min(1000000,int(q.get('link_offset',['0'])[0])))
                        links=db.execute('SELECT url,source,imported_at FROM source_evidence WHERE wish_id=? ORDER BY url,source LIMIT 51 OFFSET ?',(wid,link_offset)).fetchall()
                        body='<h2>Kaufwunsch bearbeiten</h2>'+wish_form(token,dict(w))+organization_panel(db,w,token)+planning_panel(db,w,token)+purchase_history_panel(db,w,token,max(0,min(1000000,int(q.get('purchase_offset',['0'])[0]))))
                        body+='<details><summary>Quellenlinks und Herkunft</summary>'
                        for l in links[:50]:
                            body+=f'<p>Quelle: {esc(l["source"])} · {source_link(l["url"],l["url"])} · {esc(l["imported_at"])} UTC</p>'
                            if key_label(l['url']):
                                body+=f'<small>{esc(key_label(l["url"]))}</small>'
                            body+='<details><summary>Zuordnung korrigieren</summary><p>Nur diesen Herkunftsbeleg entfernen, nicht das Kaufvorhaben oder Preise.</p>'+correction_form(token,w,'/source-remove',{'url':l['url'],'source':l['source']},'Herkunftsbeleg entfernen')+'</details>'
                        if link_offset:
                            body+=f'<a href="/wish?id={wid}&amp;link_offset={max(0,link_offset-50)}">Vorherige Quellen</a> '
                        if len(links)>50:
                            body+=f'<a href="/wish?id={wid}&amp;link_offset={link_offset+50}">Weitere Quellen</a>'
                        body+='</details><details><summary>Links diesem Vorhaben zuordnen</summary>'+import_form(token,w)+'</details>'
                        body+=correction_history(db,w,token,max(0,min(1000000,int(q.get('correction_offset',['0'])[0]))))
                        # User-triggered external search only; no server fetch or affiliate link.
                        google='https://www.google.com/search?'+urlencode({'tbm':'shop','q':w['title']})
                        deals='https://www.mydealz.de/search?'+urlencode({'q':w['title']})
                        body+='<details><summary>Weitere Angebote suchen (extern)</summary><p>Beim Öffnen wird der Vorhabentitel als Suchbegriff an die jeweilige Website gesendet. Keine automatische Preisabfrage.</p><p>'+source_link(google,'Google Shopping')+' · '+source_link(deals,'mydealz')+'</p></details>'
                        return self.reply(body+decision_panel(db,w,token)+'<details><summary>Produktalternativen und Preise</summary>'+price_panel(db,wid,token,w['target_cents'])+'</details>')
                    if p.path!='/':
                        return self.reply('Nicht gefunden',404)
                    archived=int(q.get('archived',['0'])[0])==1
                    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
                    search=q.get('q',[''])[0][:200]
                    intent=q.get('intent',[''])[0]
                    if intent and intent not in INTENTS:
                        raise ValueError('Ungültiger Filter')
                    review=q.get('review',['0'])[0]=='1'
                    sort=q.get('sort',['id'])[0]
                    direction=q.get('dir',['desc'])[0]
                    state=q.get('state',[''])[0]
                    category,project,tag=(q.get(k,[''])[0] for k in ('category','project','tag'))
                    reminder_filter=q.get('reminder',[''])[0]
                    grouping=q.get('group',[''])[0]
                    collapsed=q.get('collapsed',[''])[0]
                    if q.get('previous_group',[grouping])[0]!=grouping:
                        collapsed=''
                    column_value=q.get('columns',[''])[0]
                    if column_value=='custom':
                        column_value=','.join(['title',*q.get('column',[])])
                    columns=','.join(selected_columns(column_value)) if column_value else ''
                    params=dict(archived=int(archived),review=int(review),q=search,intent=intent,sort=sort,dir=direction,state=state,category=category,project=project,tag=tag,reminder=reminder_filter,group=grouping,columns=columns,collapsed=collapsed)
                    params['collapsed']=views.checked_state({k:str(v) for k,v in params.items()},db)['collapsed']
                    rows=list_wishes(db,archived=archived,review=review,search=search,intent=intent,sort=sort,direction=direction,offset=offset,state=state,organization=True,category=category,project=project,tag=tag,reminders=True,reminder_filter=reminder_filter,group_by=grouping)
                    body='<h2>'+('Archiv' if archived else 'Zu erledigen – persönliche Sichtung' if review else 'Vorhaben')+'</h2>'
                    if review:
                        body+=f'<p>Ungesichtete oder seit mehr als {reminders.get_review_days(db)} Tagen nicht persönlich geprüfte aktive Vorhaben sowie fällige Wiedervorlagen (aktiv oder zurückgestellt).</p>'
                    body+=f'<details {"open" if search or intent or state or category or project or tag or reminder_filter or grouping else ""}><summary>Filter und Suche</summary><form method="get"><input type="hidden" name="archived" value="{int(archived)}"><input type="hidden" name="review" value="{int(review)}"><input type="hidden" name="sort" value="{esc(sort)}"><input type="hidden" name="dir" value="{esc(direction)}"><input type="hidden" name="columns" value="{esc(columns)}"><input type="hidden" name="collapsed" value="{esc(params["collapsed"])}"><input type="hidden" name="previous_group" value="{esc(grouping)}"><div class="line"><label>Suche<input type="text" name="q" value="{esc(search)}"></label><label>Kaufabsicht<select name="intent">{options({"":"Alle",**INTENTS},intent)}</select></label>'
                    if archived:
                        body+=f'<label>Status<select name="state">{options({"":"Alle",**STATES,"archived":"Archiviert"},state)}</select></label>'
                    body+=f'<label>Wiedervorlage<select name="reminder">{options({"":"Alle","due":"Fällig","future":"Termin in Zukunft","none":"Ohne Termin"},reminder_filter)}</select></label>'
                    body+=f'<label>Gruppierung<select name="group">{options({"":"Keine","category":"Kategorie","project":"Kaufprojekt"},grouping)}</select></label>'
                    labels=org.labels(db)
                    for kind,value in [('category',category),('project',project),('tag',tag)]:
                        choices=org_options(labels,kind,'Alle')
                        if kind!='tag':
                            choices={'':'Alle','none':'Ohne Zuordnung',**{k:v for k,v in choices.items() if k}}
                        body+=f'<label>{org.KINDS[kind]}<select name="{kind}">{options(choices,value)}</select></label>'
                    body+='</div><button>Filtern</button></form></details>'+columns_panel(params)+saved_views_panel(db,token,params)+group_panel(db,params)
                    if not archived and not review:
                        body+='<details><summary>Neuen Kaufwunsch anlegen</summary>'+wish_form(token)+'</details>'
                    if rows:
                        body+=wish_table(db,rows[:50],token,params,offset)
                    else:
                        body+='<p>Keine Einträge.</p>'
                    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
                        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
                            body+=f'<a href="/?{esc(urlencode(params|{"offset":off}))}">{label}</a> '
                    return self.reply(body)
            except (ValueError,sqlite3.Error,UnicodeError,OverflowError):
                return self.reply('Anfrage konnte nicht verarbeitet werden.',400)

        def do_POST(self):
            if not self.allowed():
                return self.reply('Ungültiger Host',403)
            try:
                if self.headers.get_all('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:
                    return self.reply('Ungültige Anfrage',400)
                n=int(self.headers.get('Content-Length','0'))
                limit=packages.MAX_BYTES+16384 if self.path=='/package-preview' else MAX_IMPORT_BODY if self.path in ('/preview','/preview-file') else MAX_BODY
                if not 0<n<=limit:
                    return self.reply('Ungültige Anfrage oder Größenlimit',400)
                raw=self.rfile.read(n)
                if len(raw)!=n:
                    return self.reply('Unvollständige Anfrage',400)
                kind=self.headers.get_content_type()
                if self.path=='/package-preview' and kind=='multipart/form-data':
                    f=packages.read_upload(self.headers.get('Content-Type'),raw)
                    fields={}
                elif self.path=='/preview-file' and kind=='multipart/form-data':
                    f=read_upload(self.headers.get('Content-Type'),raw)
                    fields={}
                elif self.path not in ('/preview-file','/package-preview') and kind=='application/x-www-form-urlencoded':
                    max_fields=455 if self.path=='/organization-bulk-preview' else 205 if self.path=='/organization-assign' else 105 if self.path in ('/commit','/commit-selected') else 60
                    fields=parse_qs(raw.decode('utf-8'),keep_blank_values=True,max_num_fields=max_fields,errors='strict')
                    if any(len(v)!=1 for k,v in fields.items() if not (self.path in ('/bulk','/organization-bulk-select','/organization-bulk-preview') and k=='selection') and not (self.path=='/organization-bulk-preview' and k in ('add_tag','remove_tag')) and not (self.path in ('/commit','/commit-selected') and k=='include') and not (self.path=='/organization-assign' and k=='tag')):
                        raise ValueError('Doppelte Formularfelder')
                    f={k:v[0] for k,v in fields.items()}
                else:
                    return self.reply('Ungültiges Formularformat',400)
                if not secrets.compare_digest(f.get('csrf','').encode('utf-8'),token.encode('ascii')):
                    return self.reply('Ungültige Formularfreigabe',403)
                if self.path in ('/package-export','/package-preview','/package-confirm','/package-cancel'):
                    if not package_lock.acquire(blocking=False):
                        return self.reply('Andere Paketaktion läuft bereits.',409)
                    try:
                        if staged_package and staged_package['deadline']<time.monotonic():
                            staged_package.clear()
                        if self.path=='/package-export':
                            with closing(open_web_db(path)) as db:
                                raw=packages.export(db,f['kind'])
                            self.send_response(200)
                            self.send_header('Content-Type','application/json')
                            self.send_header('Content-Disposition',f'attachment; filename="bestpreis-{f["kind"]}.json"')
                            self.send_header('Content-Length',str(len(raw)))
                            self.send_header('Cache-Control','no-store')
                            self.send_header('X-Content-Type-Options','nosniff')
                            self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")
                            self.end_headers()
                            try:
                                self.wfile.write(raw)
                            except OSError:
                                pass
                            return
                        if self.path=='/package-preview':
                            staged_package.clear()
                            data=packages.decode(f['raw'],f['kind'])
                            with closing(open_web_db(path)) as db:
                                result=packages.preview(db,data)
                            key=secrets.token_urlsafe(24)
                            staged_package.update(key=key,data=data,deadline=time.monotonic()+600,result=result)
                            personal=data['kind']=='personal'
                            desc='Persönliche Daten in einer neuen leeren Datenbank; keine Abgleichsdaten.' if personal else 'Aktuellen Bestand kopieren und ausschließlich fehlende historische Quellenprüfungen ergänzen. Vorhandene Prüfungen bleiben erhalten.'
                            body=f'<h2>Paketvorschau</h2><p>{desc}</p><p>{result["rows"]} Datensätze · {result["existing"]} bereits vorhandene Quellen (werden nicht überschrieben).</p><p>Aktive Datenbank bleibt unverändert. Die Vorschau gilt 10 Minuten.</p>'
                            if result['conflicts']:
                                body+='<p>Vorhandene Quellen: '+esc(', '.join(SOURCES[s].name for s in result['conflicts']))+'</p>'
                            for table,rows in data['tables'].items():
                                body+=f'<p>{esc(table)}: {len(rows)}</p>'
                            hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="key" value="{key}">'
                            return self.reply(body+f'<form method="post" action="/package-confirm">{hidden}<button>Neue Wiederherstellungskopie erstellen</button></form><form method="post" action="/package-cancel">{hidden}<button>Abbrechen</button></form>')
                        if not staged_package or staged_package['deadline']<time.monotonic() or not secrets.compare_digest(f.get('key','').encode('utf-8'),staged_package['key'].encode('ascii')):
                            if staged_package and staged_package['deadline']<time.monotonic():
                                staged_package.clear()
                            return self.reply('Paketvorschau abgelaufen oder bereits verwendet.',409)
                        data=staged_package['data']
                        if self.path=='/package-cancel':
                            staged_package.clear()
                            return self.reply('Paketimport abgebrochen. <a href="/settings">Einstellungen</a>')
                        # Sync conflicts may have changed since preview; require fresh preview.
                        with closing(open_web_db(path)) as db:
                            if packages.preview(db,data)!=staged_package['result']:
                                staged_package.clear()
                                return self.reply('Bestand geändert. Paket erneut prüfen.',409)
                        name=packages.restore(path,data,expected=staged_package['result'])
                        staged_package.clear()
                        return self.reply(f'<h2>Paket in separate Datei wiederhergestellt</h2><p>{esc(name)}. Aktive Datenbank unverändert. <a href="/settings">Einstellungen</a></p>')
                    except backups.BusyError:
                        return self.reply('Andere Sicherungsaktion läuft bereits.',409)
                    except (OSError,ValueError,sqlite3.Error,KeyError,TypeError,RecursionError):
                        staged_package.clear()
                        return self.reply('Ungültiges, zu großes oder nicht unterstütztes Datenpaket; Wiederherstellung abgebrochen.',400)
                    finally:
                        package_lock.release()
                if self.path in ('/backup-create','/backup-download','/backup-restore','/backup-test','/backup-forget'):
                    # No user-supplied filesystem path; selected IDs are validated in the manager.
                    try:
                        if self.path=='/backup-create':
                            name=backups.create_backup(path)
                            return self.reply(f'<h2>Sicherung erstellt</h2><p>{esc(name)}</p><a href="/settings">Einstellungen</a>')
                        if self.path=='/backup-download':
                            with backups.download(path,f['name']) as (stream,size):
                                self.send_response(200)
                                self.send_header('Content-Type','application/octet-stream')
                                self.send_header('Content-Disposition',f'attachment; filename="{f["name"]}"')
                                self.send_header('Content-Length',str(size))
                                self.send_header('Cache-Control','no-store')
                                self.send_header('X-Content-Type-Options','nosniff')
                                self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")
                                self.send_header('Referrer-Policy','no-referrer')
                                self.end_headers()
                                try:
                                    shutil.copyfileobj(stream,self.wfile,length=65536)
                                except OSError:
                                    pass  # Interrupted download; never change the backup.
                            return
                        if self.path=='/backup-restore':
                            name=backups.restore_copy(path,f['name'])
                            return self.reply(f'<h2>Wiederhergestellte Kopie erstellt</h2><p>{esc(name)}. Aktive Datenbank unverändert.</p><a href="/settings">Einstellungen</a>')
                        if self.path=='/backup-test':
                            ok=backups.test_restore(path,f['name'])
                            return self.reply('<h2>Wiederherstellungstest '+('bestanden' if ok else 'fehlgeschlagen')+'</h2><p>Aktive Datenbank unverändert.</p><a href="/settings">Einstellungen</a>',200 if ok else 400)
                        if f.get('confirm')!='1':
                            raise ValueError('confirmation missing')
                        backups.forget(path,f['name'])
                        return self.redirect('/settings')
                    except backups.BusyError:
                        return self.reply('Andere Sicherungsaktion läuft bereits.',409)
                    except (OSError,ValueError,sqlite3.Error,KeyError):
                        return self.reply('Sicherungsaktion abgebrochen. Bitte privaten Ordner, Dateilimit, freien Speicher und gewählte Datei prüfen. <a href="/settings">Einstellungen</a>',400)
                with closing(open_web_db(path)) as db:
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
                        if self.path=='/alternative':
                            add_alternative(db,wid,f['manufacturer'],f['model'],f['description'],f.get('gtin') or None)
                        elif self.path=='/offer':
                            add_offer(db,wid,int(f['variant_id']),f['merchant'],checked_url(f['url']),f['condition'],expected_variant_revision=int(f.get('variant_revision','0')))
                        else:
                            cond={'':None,'0':False,'1':True}[f['conditional']]
                            record(db,wid,int(f['offer_id']),price_input(f.get('price','')),price_input(f.get('shipping','')),f['availability'],cond,expected_revision=int(f.get('offer_revision','0')),expected_variant_revision=int(f.get('variant_revision','0')))
                        return self.redirect(f'/wish?id={wid}')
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
                            bid,notice,conflict=journal.apply(db,f.get('key',''),action,[int(x) for x in picked])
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
                return self.reply('Nicht gefunden',404)
            except ImportInputError as error:
                return self.reply(esc(error),400)
            except (ValueError,KeyError,UnicodeError,csv.Error,sqlite3.Error,RecursionError,OverflowError):
                return self.reply('Eingabe ungültig oder Bearbeitungskonflikt. Bitte erneut prüfen.',400)

    return BoundedHTTPServer(('127.0.0.1',port),Handler,max_connections=max_connections)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',type=Path,default=Path('data/web-preview.sqlite'))
    p.add_argument('--port',type=int,default=8788)
    args=p.parse_args()
    args.db.parent.mkdir(parents=True,exist_ok=True)
    with closing(open_web_db(args.db)):
        pass
    with make_server(args.db,args.port) as server:
        print(f'Bestpreis-Validator: http://127.0.0.1:{server.server_port}',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=='__main__':
    main()
