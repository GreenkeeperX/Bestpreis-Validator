"""Import UI; preview_page intentionally stages a token in the caller transaction."""
from collections import Counter
from datetime import datetime, timezone
from browser_export import bookmarklet
from source_links import import_conflict
from portal_links import product_key, key_label
from wish_lifecycle import STATES
from web_common import esc
import import_journal as journal


def browser_export_panel():
    return ('<details><summary>Browserexport (Bookmarklet, experimentell)</summary>'
            '<p>Ein neues Browser-Lesezeichen anlegen und den folgenden Code als Adresse speichern. '
            'Eigene Wunschliste auf Geizhals, Idealo oder Amazon öffnen, gewünschten Bereich markieren und das Lesezeichen anklicken. '
            'Ohne Markierung wird vor dem Export aller sichtbaren Links nachgefragt. '
            'Bekannte Trackingparameter werden entfernt, unbekannte Parameter und Fragmente führen zur Ablehnung des Links. '
            'Keine Cookies, Kontodaten, Hintergrundabrufe oder direkte Übertragung an das Tool. '
            'Die erzeugte JSON-Datei lokal unter Einlesen hochladen und die Vorschau prüfen. '
            'Nur aktuell vorhandene sichtbare Links; kein Nachladen. Browser-/Portal-Abnahme offen.</p>'
            f'<label>Bookmarklet-Adresse<textarea readonly rows="4">{esc(bookmarklet())}</textarea></label></details>')


def import_form(token, wish=None):
    target=''
    if wish is not None:
        target=f'<input type="hidden" name="target_id" value="{wish["id"]}"><input type="hidden" name="target_revision" value="{wish["revision"]}">'
    common=f'<input type="hidden" name="csrf" value="{token}">{target}<label>Quelle / Liste<input type="text" name="source" value="Linksammlung" required maxlength="100"></label>'
    return (f'<details open><summary>Text einfügen</summary><form class="panel" method="post" action="/preview">{common}'
            '<label>Format<select name="mode"><option value="urls">Eine URL pro Zeile</option><option value="csv">CSV: title,url</option><option value="json">JSON: Liste mit url, title</option><option value="bookmarks">Browser-Lesezeichen (HTML)</option><option value="portal_geizhals">Geizhals: ausgewählte HTML-Links</option><option value="portal_idealo">Idealo: ausgewählte HTML-Links</option><option value="portal_amazon">Amazon: ausgewählte HTML-Links</option></select></label>'
            '<label>Daten<textarea name="raw" required></textarea></label><button>Vorschau</button></form></details>'
            f'<details><summary>Lokale Datei einlesen</summary><form class="panel" method="post" action="/preview-file" enctype="multipart/form-data">{common}'
            '<label>Format<select name="mode"><option value="auto">Automatisch (HTML = Lesezeichen)</option><option value="portal_geizhals">Geizhals HTML</option><option value="portal_idealo">Idealo HTML</option><option value="portal_amazon">Amazon HTML</option></select></label><label>Datei<input type="file" name="file" accept=".txt,.csv,.json,.html,.htm" required></label><button>Dateivorschau</button></form></details>'
            '<small>Nur UTF-8; TXT, CSV, JSON und Netscape-Lesezeichenexport. Maximal 1.000.000 Bytes und 2.000 Listeneinträge, je 100 Links pro Vorschauseite. Direkte Zuordnung zu einem Vorhaben maximal 100 eindeutige Links. Nur selbst ausgewählte Produktlinks, keine Kontoarchive, Cookies oder vollständigen privaten Webseiten. Keine Webseitenabrufe. Dateiinhalte bleiben lokal; nur bestätigte Links und Herkunft werden gespeichert.</small>')


def preview_page(db,bid,token,notice=''):
    b,page_rows,planned,key,c=journal.preview(db,bid,scope=token)
    target=journal.target_of(b)
    offset=b['offset']
    stats=b
    progress=(c['new'],c['existing']+c['ambiguous'],c['skipped']+c['cancelled'])
    body='<h2>Importvorschau</h2>'
    if notice:
        body+=f'<p>{esc(notice)}</p>'
    body+=f'<p>{stats["total"]} Listeneinträge · {b["row_count"]} gültige eindeutige Links · {stats["duplicates"]} doppelte · {stats["rejected"]} abgewiesene Links.</p>'
    body+=f'<p>Einträge {offset+1}–{offset+len(page_rows)} von {b["row_count"]} · {progress[0]} neu, {progress[1]} ohne neues Vorhaben, {progress[2]} übersprungen.</p>'
    if target is not None:
        chosen=db.execute('SELECT title FROM wishes WHERE id=?',(target[0],)).fetchone()
        body+=f'<p>Explizite Zuordnung zu #{target[0]}: {esc(chosen[0])}. Andere Zuordnungen bleiben erhalten.</p>'
    keys=Counter(product_key(r[0]) for r in db.execute('SELECT url FROM import_entries WHERE batch_id=?',(bid,)))
    body+=f'<form method="post" action="/commit-selected"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="key" value="{key}"><p>Nur markierte Links übernehmen oder die ganze Seite ausdrücklich bestätigen.</p>'
    for index,((url,title,source),owners) in enumerate(zip(page_rows,planned)):
        if target is not None:
            status='Zuordnen / Herkunft ergänzen'
            if any(o[0]!=target[0] for o in owners):
                status+=' · Konflikt: andere Vorhaben betroffen; keine Zusammenführung'
            if any(o[4] in ('removed','removed_identity','inactive_identity') for o in owners):
                status+=' · Frühere manuelle Entscheidung beachten; ausdrückliche Zuordnung'
        elif any(o[4]=='removed_identity' for o in owners):
            status='Konflikt: gleiche unbestätigte Portal-Kennung wie manuell entfernter Link – wird übersprungen; bitte ausdrücklich zuordnen'
        elif any(o[4]=='inactive_identity' for o in owners):
            status='Konflikt: gleiche unbestätigte Portal-Kennung wie inaktives Vorhaben – wird übersprungen; bitte ausdrücklich zuordnen'
        elif any(o[4]=='removed' for o in owners):
            status='Konflikt: manuell entfernt – wird übersprungen; bitte ausdrücklich zuordnen oder wiederherstellen'
        elif import_conflict(owners):
            status='Mehrdeutig – wird übersprungen; bitte über ein konkretes Vorhaben zuordnen'
        elif owners:
            status='Bereits importiert – Herkunft ggf. ergänzen'
        else:
            status='Neu – neues Vorhaben'
        body+=f'<article><label><input type="checkbox" name="include" value="{index}"> {esc(title)}</label><p>{esc(url)}</p><small>{esc(source)} · {esc(status)}</small>'
        identity=product_key(url)
        if identity:
            body+=f'<p><small>{esc(key_label(url))}</small></p>'
            if keys[identity]>1:
                body+='<p>Gleiche Portal-Kennung in mehreren unterschiedlichen URLs dieser Liste – manuell prüfen; keine automatische Zusammenführung.</p>'
        for wid,rev,name,archived,state in owners:
            body+=f'<p><a href="/wish?id={wid}">#{wid} {esc(name)}</a> · { {"removed":"Quellenbeleg entfernt","removed_identity":"Andere URL, Quellenbeleg entfernt","inactive_identity":"Andere URL, inaktives Vorhaben"}.get(state,STATES.get(state,"Unbekannt")) }{" · Archiviert" if archived else ""}</p>'
        body+='</article>'
    body+='<button>Nur markierte Links übernehmen</button> <button formaction="/commit">Alle Links dieser Seite bestätigen</button></form>'
    for action,label in [("/import-skip","Diese Seite überspringen"),("/import-cancel","Rest abbrechen")]:
        body+=f'<form method="post" action="{action}"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="key" value="{key}"><button>{label}</button></form>'
    body+='<p><a href="/import">Später fortsetzen / Importjournal</a></p>'
    return body

def journal_panel(db,token):
    body='<details open><summary>Importjournal</summary><p>Maximal vier offene und 30 gespeicherte Importe. Nur bestätigte Links ändern Vorhaben; offene und abgeschlossene Einträge bleiben lokal gespeichert. Abgeschlossene Journale können ausdrücklich entfernt werden, ohne Vorhaben zu löschen.</p>'
    for b in db.execute('SELECT * FROM import_batches ORDER BY updated_at DESC,id DESC LIMIT 30'):
        c=journal.counts(db,b['id'])
        bid=b['id']
        stamp=datetime.fromtimestamp(b['updated_at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
        body+=f'<article><strong>#{bid} {esc(b["source"])}</strong> · {esc({"open":"Offen","done":"Abgeschlossen","cancelled":"Abgebrochen"}[b["status"]])}<p><small>Letzte Bearbeitung: {stamp}</small></p><p>{b["offset"]}/{b["row_count"]} · {c["new"]} neu · {c["existing"]} vorhanden · {c["ambiguous"]} mehrdeutig · {c["skipped"]+c["cancelled"]} übersprungen</p><a href="/import-detail?id={bid}">Einträge ansehen</a>'
        actions=[('/import-resume','Fortsetzen'),('/import-abandon','Rest abbrechen')] if b['status']=='open' else [('/import-forget','Nur Journal entfernen')]
        for action,label in actions:
            body+=f'<form method="post" action="{action}"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{bid}"><button>{label}</button></form>'
        body+='</article>'
    return body+'</details>'

def import_detail(db,bid,offset):
    b=journal.batch(db,bid)
    body=f'<h2>Importjournal #{bid}: {esc(b["source"])}</h2><p>{b["offset"]}/{b["row_count"]} · {b["duplicates"]} doppelte · {b["rejected"]} abgewiesene Links. <a href="/import">Zurück</a></p>'
    rows=db.execute('SELECT * FROM import_entries WHERE batch_id=? ORDER BY position LIMIT 101 OFFSET ?',(bid,offset)).fetchall()
    for r in rows[:100]:
        body+=f'<article>{esc(r["title"])}<p>{esc(r["url"])}</p><small>{esc(journal.STATES[r["status"]])}</small>'
        if r['decided_at'] is not None:
            stamp=datetime.fromtimestamp(r['decided_at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
            body+=f' · <small>{stamp}</small>'
        if r['wish_id'] is not None:
            body+=f' · <a href="/wish?id={r["wish_id"]}">Vorhaben #{r["wish_id"]}</a>'
        body+='</article>'
    if offset:
        body+=f'<a href="/import-detail?id={bid}&amp;offset={max(0,offset-100)}">Zurück</a> '
    if len(rows)>100:
        body+=f'<a href="/import-detail?id={bid}&amp;offset={offset+100}">Weiter</a>'
    return body

def result_page(db,bid,notice):
    c=journal.counts(db,bid)
    b=journal.batch(db,bid)
    return f'<h2>{"Rest abgebrochen" if b["status"]=="cancelled" else "Import abgeschlossen"}</h2><p>{esc(notice)}</p><p>Gesamt: {c["new"]} neu, {c["existing"]+c["ambiguous"]} ohne neues Vorhaben, {c["skipped"]+c["cancelled"]} bewusst übersprungen.</p><a href="/import-detail?id={bid}">Importjournal</a> · <a href="/">Wunschliste öffnen</a>'
