"""GET routes for the local web application. No domain writes."""
import sqlite3
from contextlib import closing
from urllib.parse import parse_qs, urlsplit, urlencode
from web_http import MAX_QUERY_FIELDS
from web_schema import open_web_db
from web_common import esc, options, money, source_link, INTENTS, RESEARCH
from web_prices import price_panel, variant_manage_page, offer_manage_page, price_history_page, observation_changes_page, variant_offers_page
from web_purchases import purchase_history_panel, purchase_history_page, purchase_changes_page
from web_planning import planning_panel, planning_page, planning_summary_page, budget_page
from web_settings import settings_panel
from web_organization import org_options, organization_panel, organization_manager, group_panel
from web_import import browser_export_panel, import_form, journal_panel, import_detail
from web_wishes import wish_form, decision_panel, correction_form, correction_history, selected_columns, columns_panel, saved_views_panel, wish_table
from portal_links import key_label
from wish_lifecycle import list_wishes, STATES
from manual_prices import reached_targets
import organization as org
import review_reminders as reminders
import saved_views as views


def handle_get(self,path,token):
    if not self.allowed():
        return self.reply('Ungültiger Host',403)
    try:
        p=urlsplit(self.path)
        q=parse_qs(p.query,max_num_fields=MAX_QUERY_FIELDS,errors='strict')
        # Liveness only: no database access, migration or external request.
        if p.path=='/healthz':
            return self.reply('OK')
        with closing(open_web_db(path)) as db:
            if p.path=='/organization':
                return self.reply(organization_manager(db,token))
            if p.path=='/settings':
                return self.reply(settings_panel(db,token,path))
            if p.path=='/purchase-history':
                return self.reply(purchase_history_page(db,q,token))
            if p.path=='/variant-offers':
                db.execute('BEGIN')
                return self.reply(variant_offers_page(db,q,token))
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
                db.execute('BEGIN')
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
                variant_offset=max(0,min(1000000,int(q.get('variant_offset',['0'])[0])))
                price_open=' open' if variant_offset or q.get('prices',['0'])[0]=='1' else ''
                return self.reply(body+decision_panel(db,w,token)+f'<details id="prices"{price_open}><summary>Produktalternativen und Preise</summary>'+price_panel(db,wid,token,w['target_cents'],variant_offset)+'</details>')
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
