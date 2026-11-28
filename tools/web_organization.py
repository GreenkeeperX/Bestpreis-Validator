"""Organization rendering and selection parsing; bulk preview reserves a domain transaction."""
from datetime import datetime, timezone
from urllib.parse import urlencode
import organization as org
from web_common import esc, options


def org_options(labels,kind,none='–'):
    return {'':none,**{str(r['id']):r['name'] for r in labels if r['kind']==kind}}


def organization_panel(db,w,token):
    labels=org.labels(db)
    assigned={r['label_id'] for r in db.execute('SELECT label_id FROM wish_labels WHERE wish_id=?',(w['id'],))}
    body='<details><summary>Kategorie, Kaufprojekt und Tags</summary><p>Eine Kategorie, ein Kaufprojekt und bis zu 20 Tags. <a href="/organization">Gruppen verwalten</a></p>'
    body+=f'<form method="post" action="/organization-assign"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    for kind in ('category','project'):
        selected=next((str(r['id']) for r in labels if r['kind']==kind and r['id'] in assigned),'')
        body+=f'<label>{org.KINDS[kind]}<select name="{kind}">{options(org_options(labels,kind),selected)}</select></label>'
    body+='<details><summary>Tags auswählen</summary>'
    for r in labels:
        if r['kind']=='tag':
            checked=' checked' if r['id'] in assigned else ''
            body+=f'<label><input type="checkbox" name="tag" value="{r["id"]}"{checked}> {esc(r["name"])}</label>'
    body+='</details><button>Zuordnungen speichern</button></form><details><summary>Letzte 30 Zuordnungsänderungen</summary>'
    for r in db.execute('SELECT c.*,o.name FROM organization_changes c JOIN organization_labels o ON o.id=c.label_id WHERE c.wish_id=? ORDER BY c.id DESC LIMIT 30',(w['id'],)):
        stamp=datetime.fromtimestamp(r['changed_at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
        body+=f'<p>{stamp} · {"Hinzugefügt" if r["action"]=="add" else "Entfernt"} · {esc(r["name"])}</p>'
    return body+'</details></details>'


def organization_manager(db,token):
    hidden=f'<input type="hidden" name="csrf" value="{token}">'
    body='<h2>Kategorien, Kaufprojekte und Tags</h2><p>Frei anlegbar und umbenennbar. Zuordnungen am Vorhaben ändern. Keine automatische Klassifizierung oder Löschung.</p>'
    all_labels=org.labels(db)
    for kind,label in org.KINDS.items():
        body+=f'<details open><summary>{label}</summary><form method="post" action="/organization-create">{hidden}<input type="hidden" name="kind" value="{kind}"><label>Name<input type="text" name="name" required maxlength="80"></label><button>Anlegen</button></form>'
        for r in all_labels:
            if r['kind']==kind:
                body+=f'<form method="post" action="/organization-rename">{hidden}<input type="hidden" name="id" value="{r["id"]}"><input type="hidden" name="revision" value="{r["revision"]}"><label>Name<input type="text" name="name" value="{esc(r["name"])}" maxlength="80" required></label><button>Umbenennen</button></form>'
        body+='</details>'
    return body


def group_panel(db,params):
    rows=org.groups(db,bool(params['archived']))
    body='<details><summary>Gruppenübersicht</summary><p>Anzahlen im gesamten aktiven bzw. Archivbestand, unabhängig von weiteren Filtern.</p><p><a href="/organization">Gruppen verwalten</a></p>'
    for kind,label in org.KINDS.items():
        body+=f'<details><summary>{label}</summary>'
        if kind!='tag':
            body+=f'<p><a href="/?{esc(urlencode(params|{kind:"none","offset":0}))}">Ohne {label}</a></p>'
        for r in rows:
            if r['kind']==kind:
                body+=f'<p><a href="/?{esc(urlencode(params|{kind:str(r["id"]),"offset":0}))}">{esc(r["name"])}</a> · {r["count"]}</p>'
        body+='</details>'
    return body+'</details>'


def bulk_org_selection(fields):
    pairs=[tuple(map(int,x.split(':'))) for x in fields.get('selection',[])]
    if any(len(x)!=2 for x in pairs):
        raise ValueError('invalid selection')
    return pairs


def bulk_org_form(db,token,selections):
    plan=org.preview_bulk(db,selections)
    hidden=f'<input type="hidden" name="csrf" value="{token}">'
    for wid,rev,title,before,after in plan[0]:
        hidden+=f'<input type="hidden" name="selection" value="{wid}:{rev}">'
    labels=org.labels(db)
    body='<h2>Massenorganisation vorbereiten</h2><p>Nur die ausdrücklich markierten Vorhaben werden berücksichtigt. Andere Felder bleiben unverändert.</p>'
    body+='<details><summary>Ausgewählte Vorhaben ('+str(len(selections))+')</summary><ul>'
    for wid,rev,title,before,after in plan[0]:
        body+=f'<li>{esc(title)} (#{wid})</li>'
    body+='</ul></details><form class="panel" method="post" action="/organization-bulk-preview">'+hidden
    for kind in ('category','project'):
        choices={'keep':'Unverändert lassen','none':'Zuordnung entfernen',**{str(r['id']):r['name'] for r in labels if r['kind']==kind}}
        body+=f'<label>{org.KINDS[kind]}<select name="{kind}">{options(choices,"keep")}</select></label>'
    for field,label in [('add_tag','Tags hinzufügen'),('remove_tag','Tags entfernen')]:
        body+=f'<details><summary>{label}</summary>'
        for row in labels:
            if row['kind']=='tag':
                body+=f'<label><input type="checkbox" name="{field}" value="{row["id"]}"> {esc(row["name"])}</label>'
        body+='</details>'
    return body+'<button>Änderungsvorschau</button></form><p><a href="/">Abbrechen</a></p>'


def bulk_org_preview_page(plan,token,key):
    rows,label_rows=plan
    names={(kind,lid):name for lid,kind,name,rev in label_rows}
    def description(items):
        return '; '.join(org.KINDS[kind]+': '+names[(kind,lid)] for kind,lid in items) or 'Keine Zuordnung'
    changed=sum(before!=after for wid,rev,title,before,after in rows)
    body=f'<h2>Änderungsvorschau – Organisation</h2><p>{changed} Änderungen · {len(rows)-changed} unverändert · {len(rows)} ausgewählt. Noch nichts gespeichert.</p>'
    body+='<div class="table-wrap"><table><thead><tr><th>Vorhaben</th><th>Vorher</th><th>Nachher</th><th>Ergebnis</th></tr></thead><tbody>'
    for wid,rev,title,before,after in rows:
        body+=f'<tr><td>{esc(title)} (#{wid})</td><td>{esc(description(before))}</td><td>{esc(description(after))}</td><td>{"Ändern" if before!=after else "Unverändert"}</td></tr>'
    body+='</tbody></table></div><p>Bei geänderten Vorhaben oder Gruppen ist eine neue Vorschau erforderlich. Gültig für 10 Minuten, einmalig verwendbar.</p>'
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="key" value="{key}">'
    body+=f'<form method="post" action="/organization-bulk-confirm">{hidden}<button>Änderungen bestätigen</button></form>'
    return body+f'<form method="post" action="/organization-bulk-cancel">{hidden}<button>Abbrechen</button></form>'
