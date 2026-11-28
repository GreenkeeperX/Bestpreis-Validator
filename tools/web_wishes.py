"""Read-only wish forms, list rendering, saved views and detail previews."""
from datetime import datetime, timezone
from itertools import groupby
from urllib.parse import urlencode
from web_common import esc, options, price_text, money, source_link, INTENTS, RESEARCH
from wish_lifecycle import STATES, PRIORITIES, ACTIONS
import review_reminders as reminders
import saved_views as views


def wish_form(token,w=None):
    w = w or {}
    editing = 'id' in w
    hidden = f'<input type="hidden" name="csrf" value="{token}">'
    if editing:
        hidden += f'<input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    return (f'<form class="panel" method="post" action="/{"edit" if editing else "add"}">{hidden}'
        f'<label>Titel<input type="text" name="title" required maxlength="2048" value="{esc(w.get("title",""))}"></label>'
        f'<div class="line"><label>Kaufabsicht<select name="intent">{options(INTENTS,w.get("intent","maybe"))}</select></label>'
        f'<label>Recherche<select name="research">{options(RESEARCH,w.get("research","idea"))}</select></label>'
        f'<label>Zielpreis (€)<input type="text" name="target" inputmode="decimal" value="{price_text(w.get("target_cents"))}"></label></div>'
        f'<label>Notizen<textarea name="notes" maxlength="10000">{esc(w.get("notes",""))}</textarea></label>'
        + ('<p><small>Archivierung und Reaktivierung über die Entscheidung unten.</small></p>' if editing else '')
        + '<button>Speichern</button></form>')



def decision_panel(db,w,token):
    row=db.execute('SELECT * FROM wish_lifecycle WHERE wish_id=?',(w['id'],)).fetchone()
    state=row['state'] if row else 'active'
    priority=row['priority'] if row else None
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    body=f'<p>Status: {STATES[state]}{" · Archiviert" if w["archived"] else ""}</p>'
    body+=f'<form method="post" action="/priority">{hidden}<label>Priorität<select name="priority">{options({"":"Unbekannt",**{str(k):v for k,v in PRIORITIES.items()}},"" if priority is None else str(priority))}</select></label><button>Priorität speichern</button></form>'
    body+=f'<form method="post" action="/decision">{hidden}<label>Entscheidung<select name="action">{options(ACTIONS,"keep" if state=="active" and not w["archived"] else "restore")}</select></label><button>Entscheidung speichern</button></form>'
    reminder=db.execute('SELECT due_date FROM wish_reminders WHERE wish_id=?',(w['id'],)).fetchone()
    value=reminder[0] if reminder else ''
    body+=f'<details><summary>Wiedervorlage: {esc(value or "Kein Termin")}</summary><p>Lokales Kalenderdatum; fällige aktive und zurückgestellte Vorhaben erscheinen unter Zu erledigen. Kein automatischer Statuswechsel. Leeres Datum entfernt den Termin.</p><form method="post" action="/reminder">{hidden}<label>Wiedervorlagedatum<input type="date" name="due_date" value="{esc(value)}"></label><button>Termin speichern / entfernen</button></form><details><summary>Terminänderungen (letzte 30)</summary>'
    for h in db.execute('SELECT * FROM reminder_changes WHERE wish_id=? ORDER BY id DESC LIMIT 30',(w['id'],)):
        stamp=datetime.fromtimestamp(h['changed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        body+=f'<p>{stamp} · {esc(h["old_date"] or "–")} → {esc(h["new_date"] or "–")}</p>'
    body+='</details></details>'
    body+='<details><summary>Entscheidungsprotokoll</summary>'
    for h in db.execute('SELECT * FROM wish_decisions WHERE wish_id=? ORDER BY id DESC LIMIT 30',(w['id'],)):
        stamp=datetime.fromtimestamp(h['decided_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        body+=f'<p>{stamp} · {ACTIONS.get(h["action"],"Entscheidung")} · {STATES[h["old_state"]]}{" · Archiviert" if h["old_archived"] else ""} → {STATES[h["new_state"]]}{" · Archiviert" if h["new_archived"] else ""}</p>'
    return body+'</details>'


def correction_form(token,w,action,fields,label):
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    for name,value in fields.items():
        hidden+=f'<input type="hidden" name="{name}" value="{esc(value)}">'
    return f'<form method="post" action="{action}">{hidden}<button>{label}</button></form>'


def correction_history(db,w,token,offset):
    body='<details><summary>Quellenkorrekturen / Protokoll</summary><p>Entfernte Herkunftsbelege bleiben im lokalen Protokoll. Wiederherstellen ergänzt den Beleg, ohne andere Vorhaben zu ändern. Entfernte Links werden beim allgemeinen Wiederimport als Konflikt übersprungen. Über ein konkretes Vorhaben können sie ausdrücklich wieder zugeordnet werden.</p>'
    rows=db.execute("""SELECT c.*, NOT EXISTS(SELECT 1 FROM source_changes newer
          WHERE newer.wish_id=c.wish_id AND newer.url=c.url AND newer.source=c.source AND newer.id>c.id)
          AND NOT EXISTS(SELECT 1 FROM source_evidence e WHERE e.wish_id=c.wish_id AND e.url=c.url AND e.source=c.source) AS reversible
          FROM source_changes c WHERE c.wish_id=? ORDER BY c.id DESC LIMIT 51 OFFSET ?""",(w['id'],offset)).fetchall()
    for r in rows[:50]:
        stamp=datetime.fromtimestamp(r['changed_at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
        body+=f'<article>{stamp} · {"Entfernt" if r["action"]=="remove" else "Wiederhergestellt"} · {esc(r["source"])}<p>{esc(r["url"])}</p><small>Ursprünglicher Import: {esc(r["imported_at"])} UTC</small>'
        if r['action']=='remove' and r['reversible']:
            body+=correction_form(token,w,'/source-restore',{'event':r['id']},'Herkunftsbeleg wiederherstellen')
        body+='</article>'
    if offset:
        body+=f'<a href="/wish?id={w["id"]}&amp;correction_offset={max(0,offset-50)}">Vorherige Korrekturen</a> '
    if len(rows)>50:
        body+=f'<a href="/wish?id={w["id"]}&amp;correction_offset={offset+50}">Weitere Korrekturen</a>'
    return body+'</details>'


WISH_COLUMNS={'title':'Vorhaben','category':'Kategorie','project':'Kaufprojekt','intent':'Kaufabsicht','state':'Status','priority':'Priorität','price':'Preis¹','target':'Zielpreis','reviewed':'Persönlich geprüft','reminder':'Wiedervorlage'}


def selected_columns(value):
    if value=='':
        return tuple(WISH_COLUMNS)
    keys=value.split(',')
    if len(keys)!=len(set(keys)) or 'title' not in keys or any(k not in WISH_COLUMNS for k in keys):
        raise ValueError('invalid columns')
    return tuple(k for k in WISH_COLUMNS if k in keys)


def columns_panel(params):
    selected=selected_columns(params['columns'])
    base={k:v for k,v in params.items() if k!='columns'}
    hidden=''.join(f'<input type="hidden" name="{esc(k)}" value="{esc(v)}">' for k,v in base.items())
    body='<details><summary>Spalten auswählen</summary><p>Auswahl und Vorhaben bleiben sichtbar. Die Reihenfolge der Spalten bleibt gleich.</p>'
    body+='<form method="get" action="/">'+hidden+'<input type="hidden" name="columns" value="custom">'
    for key,label in WISH_COLUMNS.items():
        if key!='title':
            body+=f'<label><input type="checkbox" name="column" value="{key}" {"checked" if key in selected else ""}> {esc(label)}</label>'
    body+='<button>Spalten übernehmen</button></form>'
    body+=f'<p><a href="/?{esc(urlencode(base))}">Alle Spalten anzeigen</a></p></details>'
    if params['sort'] not in selected and params['sort']!='id':
        body+=f'<p class="compact">Sortierung nach ausgeblendeter Spalte: {esc(WISH_COLUMNS.get(params["sort"],params["sort"]))}</p>'
    return body


def saved_views_panel(db,token,params):
    state={key:str(params[key]) for key in views.DEFAULT}
    hidden=f'<input type="hidden" name="csrf" value="{token}">'+''.join(f'<input type="hidden" name="{esc(key)}" value="{esc(value)}">' for key,value in state.items())
    body='<details><summary>Gespeicherte Ansichten</summary><p>Filter, Sortierung, Gruppierung, Spalten und ausdrücklich gesetzte Standard-Klappzustände speichern. Keine Auswahlmarkierungen oder Seitenpositionen.</p>'
    body+=f'<form method="post" action="/view-save">{hidden}<label>Name<input type="text" name="name" maxlength="80" required></label><button>Aktuelle Ansicht speichern</button></form>'
    rows=db.execute('SELECT * FROM saved_views ORDER BY name_key,id').fetchall()
    if rows:
        body+='<details open><summary>Ansicht öffnen oder löschen</summary>'
        for row in rows:
            value=views.decode_state(row['view_state'],db)
            body+=f'<p><a href="/?{esc(urlencode(value))}">{esc(row["name"])}</a></p><details><summary>Ansicht entfernen</summary><form method="post" action="/view-delete"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{row["id"]}"><input type="hidden" name="revision" value="{row["revision"]}"><label><input type="checkbox" name="confirm" value="1" required> Nur diese Ansicht löschen</label><button>Löschen</button></form></details>'
        body+='</details>'
        body+=f'<details><summary>Gespeicherte Ansicht aktualisieren</summary><form method="post" action="/view-update">{hidden}<label>Ansicht<select name="target" required><option value="">Bitte auswählen</option>'
        for row in rows:
            body+=f'<option value="{row["id"]}:{row["revision"]}">{esc(row["name"])}</option>'
        body+='</select></label><label>Neuer Name (optional)<input type="text" name="name" maxlength="80"></label><label><input type="checkbox" name="confirm" value="1" required> Mit aktueller Ansicht überschreiben</label><button>Aktualisieren</button></form></details>'
    else:
        body+='<p>Noch keine gespeicherten Ansichten.</p>'
    return body+'</details>'


def wish_page_details(db,rows):
    """Load detail previews for the visible page, not once per row/group."""
    ids=[row['id'] for row in rows]
    if len(ids)>50 or len(set(ids))!=len(ids):
        raise ValueError('invalid visible page')
    result={wid:{'count':0,'links':[],'tags':[]} for wid in ids}
    if not ids:
        return result
    marks=','.join('?' for _ in ids)
    # Preserve distinct-URL count, deterministic source and ten-link limit.
    for wid,count in db.execute(f"""SELECT wish_id,COUNT(DISTINCT url) FROM source_evidence
        WHERE wish_id IN ({marks}) GROUP BY wish_id""",ids):
        result[wid]['count']=count
    for wid,url,source in db.execute(f"""WITH distinct_links AS (
        SELECT wish_id,url,MIN(source) AS source FROM source_evidence
        WHERE wish_id IN ({marks}) GROUP BY wish_id,url
        ), ranked AS (
        SELECT *,ROW_NUMBER() OVER (PARTITION BY wish_id ORDER BY url) AS n FROM distinct_links
        ) SELECT wish_id,url,source FROM ranked WHERE n<=10 ORDER BY wish_id,n""",ids):
        result[wid]['links'].append((url,source))
    for wid,name in db.execute(f"""SELECT a.wish_id,o.name FROM wish_labels a
        JOIN organization_labels o ON o.id=a.label_id WHERE a.wish_id IN ({marks})
        AND a.kind='tag' ORDER BY a.wish_id,o.name_key,o.id""",ids):
        result[wid]['tags'].append(name)
    return result


def wish_table(db,rows,token,params,offset=0):
    body='<form id="bulk" method="post" action="/bulk">'
    body+=f'<input type="hidden" name="csrf" value="{token}"><label>Ausgewählte Einträge auf dieser Seite <select name="action">{options(ACTIONS,"keep")}</select></label><button>Auswahl bearbeiten</button> <button formaction="/organization-bulk-select">Organisation vorbereiten</button></form>'
    details=wish_page_details(db,rows)
    grouping=params.get('group','')
    if grouping:
        body+='<p>Gruppen alphabetisch, ohne Zuordnung zuletzt. Sortierung innerhalb der Gruppen; maximal 50 Vorhaben pro Seite. Gruppen können über mehrere Seiten reichen. Markierte Zeilen bleiben beim Zuklappen ausgewählt. Standard-Klappzustand über den Link ändern (Seite wird neu geladen; Auswahlmarkierungen gehen dabei verloren).</p>'
        collapsed=set(params.get('collapsed','').split(','))-{''}
        for name,items in groupby(rows,key=lambda row:row[grouping+'_name']):
            items=list(items)
            caption=esc(name or 'Ohne Zuordnung')
            gid=str(items[0]['group_id']) if items[0]['group_id'] is not None else 'none'
            closed=gid in collapsed
            updated=collapsed^{gid}
            collapse_value=','.join(sorted(updated,key=lambda v:(v=='none',0 if v=='none' else int(v))))
            url='/?'+urlencode(params|{'collapsed':collapse_value,'offset':offset})
            body+=f'<p class="compact"><a href="{esc(url)}">Standard: {"ausklappen" if closed else "einklappen"} – {caption}</a></p>'
            body+=f'<details{"" if closed else " open"}><summary>{caption} · {len(items)} auf dieser Seite / {items[0]["group_count"]} gefiltert</summary>'+wish_table_rows(items,params,details)+'</details>'
    else:
        body+=wish_table_rows(rows,params,details)
    return body+'<p class="compact">¹ Niedrigster manuell erfasster vergleichbarer Preis einer hinterlegten Alternative, höchstens 24 Stunden alt; nicht live verifiziert. Variantenpreise in den Einzelheiten.</p>'


def wish_table_rows(rows,params,details):
    body='<div class="table-wrap"><table><thead><tr><th>Auswahl</th>'
    columns=selected_columns(params['columns'])
    for key in columns:
        label=WISH_COLUMNS[key]
        active=params['sort']==key
        direction='desc' if active and params['dir']=='asc' else 'asc'
        url='/?'+urlencode(params|{'sort':key,'dir':direction,'offset':0})
        aria=(' aria-sort="'+('ascending' if params['dir']=='asc' else 'descending')+'"') if active else ''
        arrow=(' ↑' if params['dir']=='asc' else ' ↓') if active else ''
        body+=f'<th scope="col"{aria}><a href="{esc(url)}">{label}{arrow}</a></th>'
    body+='</tr></thead><tbody>'
    for w in rows:
        wid=w['id']
        reviewed=datetime.fromtimestamp(w['reviewed_at'],timezone.utc).strftime('%d.%m.%Y') if w['reviewed_at'] is not None else 'Ungesichtet'
        current=w['current_price']
        cls='positive' if current is not None and w['target_cents'] is not None and current<=w['target_cents'] else 'muted'
        body+=f'<tr><td><input form="bulk" type="checkbox" name="selection" value="{wid}:{w["revision"]}" aria-label="Auswahl: {esc(w["title"])}"></td>'
        body+=f'<td><details><summary>{esc(w["title"])}</summary><a href="/wish?id={wid}">Bearbeiten / Preise / Entscheidungen</a>'
        detail=details[wid]
        count=detail['count']
        body+=f'<p>{count} Quellenlinks</p>'
        for url,source in detail['links']:
            body+=f'<p>{source_link(url,source)}</p>'
        if count>10:
            body+=f'<a href="/wish?id={wid}">Alle Quellenlinks / Herkunftsbelege</a>'
        if detail['tags']:
            body+='<p>Tags: '+esc(', '.join(detail['tags']))+'</p>'
        body+='</details></td>'
        status=STATES[w['lifecycle']]+(' · Archiviert' if w['archived'] else '')
        due=w['reminder_date']
        reminder_text=(due+' · fällig' if reminders.reminder_due(due,w['lifecycle'],w['archived']) else due or '–')
        cells={
            'category':f'<td>{esc(w["category_name"] or "–")}</td>',
            'project':f'<td>{esc(w["project_name"] or "–")}</td>',
            'intent':f'<td>{INTENTS[w["intent"]]}</td>',
            'state':f'<td>{status}</td>',
            'priority':f'<td>{PRIORITIES.get(w["priority"],"–")}</td>',
            'price':f'<td class="price {cls}">{money(current)}</td>',
            'target':f'<td class="price">{money(w["target_cents"])}</td>',
            'reviewed':f'<td>{reviewed}</td>',
            'reminder':f'<td>{esc(reminder_text)}</td>',
        }
        body+=''.join(cells[k] for k in columns if k!='title')+'</tr>'
    return body+'</tbody></table></div>'
