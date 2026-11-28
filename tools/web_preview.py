"""Local-only experimental web UI and URL/CSV import. No outbound requests."""
import argparse
import csv
import html
import re
import secrets
import sqlite3
import shutil
import shlex
import threading
import time
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit, urlencode

from store_v2 import update_wish
from web_schema import open_web_db
from source_registry import SOURCES, STATUSES, check_source, sample_summary, invalid_checks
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

INTENTS = {'must':'Muss ich kaufen','want':'Möchte ich kaufen','maybe':'Eventuell kaufen','observe':'Nur beobachten'}
RESEARCH = {'idea':'Kaufidee','research':'Recherche offen','shortlist':'Engere Auswahl','decided':'Entschieden'}
LIMIT = 100
MAX_BODY = 262144
MAX_QUERY_FIELDS = 256
MAX_CONNECTIONS = 16
MAX_IMPORT_BODY = 3100000
IMPORT_PAGE = 100


def parse_import(raw, mode, source):
    # Keep the existing test/CLI-facing helper compatible.
    return parse_list(raw,mode,source)[0]


def esc(x):
    return html.escape(str(x),quote=True)


def price_input(value):
    value = value.strip().replace(',','.')
    if not value:
        return None
    if not re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,2})?',value):
        raise ValueError('Zielpreis als Eurobetrag eingeben, z. B. 499,99')
    whole,_,fraction = value.partition('.')
    return int(whole)*100+int((fraction+'00')[:2])


def price_text(cents):
    return '' if cents is None else f'{cents//100},{cents%100:02d}'


def options(values, current):
    return ''.join(f'<option value="{esc(k)}"'+(' selected' if k==current else '')+f'>{esc(v)}</option>' for k,v in values.items())


def page(body):
    return ('''<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bestpreis-Validator</title><style>
:root{color-scheme:light dark;font:16px system-ui}body{max-width:65rem;margin:auto;padding:1rem}nav{display:flex;gap:1rem;flex-wrap:wrap}article,form.panel{border:1px solid #8886;border-radius:.6rem;padding:1rem;margin:1rem 0}label{display:block;margin:.6rem 0}input,select,textarea,button{font:inherit;max-width:100%;box-sizing:border-box;padding:.45rem}input[type=text],textarea{width:100%}textarea{min-height:5rem}button{cursor:pointer}small{opacity:.8}h2{font-size:1.2rem}a{overflow-wrap:anywhere}.line{display:flex;gap:.7rem;flex-wrap:wrap}.line>*{flex:1;min-width:9rem}p{overflow-wrap:anywhere}summary{cursor:pointer}.table-wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.9rem}th,td{padding:.5rem;text-align:left;border-bottom:1px solid #8884;vertical-align:top}th{white-space:nowrap}td.price{white-space:nowrap}.positive{color:#147c47}.negative{color:#b82e38}.review{color:#7950a5}.muted{opacity:.8}@media(prefers-color-scheme:dark){.positive{color:#79d6a1}.negative{color:#ff9299}.review{color:#c4a5ef}}.table-wrap details{min-width:12rem}.compact{font-size:.85rem} </style>
<header><h1>Bestpreis-Validator</h1><nav><a href="/now">Jetzt</a><a href="/planning">Kaufplanung</a><a href="/">Vorhaben</a><a href="/?review=1">Zu erledigen</a><a href="/?archived=1">Archiv</a><a href="/import">Einlesen</a><a href="/settings">Einstellungen</a></nav><p><small>Lokaler Prototyp · Keine automatischen Preisabfragen</small></p></header>'''+body+'</html>').encode('utf-8')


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



def money(cents):
    return 'unbekannt' if cents is None else price_text(cents)+' €'


def price_panel(db,wid,token,target):
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}">'
    body='<h2>Produktalternativen und Angebote</h2><p><small>Manuell erfasst, keine Live-Verifikation. Vergleiche nur je Variante; aktuelle Übersicht: letzte Beobachtung höchstens 24 Stunden alt, Neuware, verfügbar, ohne Bedingungen, Versand bekannt.</small></p>'
    body+=f'<details><summary>Alternative anlegen</summary><form class="panel" method="post" action="/alternative">{hidden}<label>Hersteller<input name="manufacturer" required maxlength="200"></label><label>Modell<input name="model" required maxlength="200"></label><label>Variante<input name="description" required maxlength="200"></label><label>GTIN (optional)<input name="gtin" maxlength="14"></label><button>Alternative speichern</button></form></details>'
    variants=db.execute("""SELECT v.id,v.description,v.gtin,p.manufacturer,p.model FROM alternatives a JOIN variants v ON a.variant_id=v.id JOIN products p ON p.id=v.product_id WHERE a.wish_id=? ORDER BY v.id""",(wid,)).fetchall()
    for v in variants:
        vid=v['id']
        body+=f'<article><h3>{esc(v["manufacturer"])} {esc(v["model"])} · {esc(v["description"])}</h3>'
        if v['gtin']:
            body+=f'<p>GTIN: {esc(v["gtin"])}</p>'
        data=overview(db,wid,vid)
        best=data['best']
        body+=f'<p>{"Für dieses Vorhaben ausgeschlossen" if data["variant_excluded"] else "Aktive Alternative"} · <a href="/variant-manage?wish_id={wid}&amp;variant_id={vid}">Variante verwalten / korrigieren</a></p>'
        body+=f'<p><strong>Manueller Bestpreis: {money(best)}</strong> · Historisches Tief: {money(data["low"])}</p>'
        if best is not None and target is not None:
            delta=best-target
            body+=f'<p>{"Zielpreis erreicht" if delta<=0 else "Über Zielpreis"} · Abstand: {money(abs(delta))}</p>'
        if not data['variant_excluded']:
            body+=f'<details><summary>Händlerangebot hinzufügen</summary><form class="panel" method="post" action="/offer">{hidden}<input type="hidden" name="variant_id" value="{vid}"><input type="hidden" name="variant_revision" value="{data["variant_revision"]}"><label>Händler<input name="merchant" required maxlength="200"></label><label>Produkt-URL<input name="url" type="url" required maxlength="2048"></label><label>Zustand<select name="condition">{options(CONDITIONS,"new")}</select></label><button>Angebot anlegen</button></form></details>'
        for o in data['offers']:
            oid=o['offer_id']
            body+=f'<article><strong>{esc(o["merchant"])}</strong> · {CONDITIONS[o["condition"]]} · {OFFER_STATES[o["offer_state"]]}<p>{source_link(o["url"],o["url"])}</p><p><a href="/offer-manage?wish_id={wid}&amp;offer_id={oid}">Angebot verwalten / korrigieren</a></p>'
            body+=f'<p>Artikel: {money(o["price_cents"])} · Versand: {money(o["shipping_cents"])} · Gesamt (vergleichbar): {money(o["total"])}</p>'
            if o['observed_at'] is not None:
                stamp=datetime.fromtimestamp(o['observed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
                body+=f'<small>{AVAILABILITY[o["availability"]]} · {"Aktuell erfasst" if o["fresh"] else "Veraltet"} · manuelle Beobachtung: {stamp}</small>'
            if o['offer_state']=='active' and not data['variant_excluded']:
                body+=f'<details><summary>Preisbeobachtung erfassen</summary><form class="panel" method="post" action="/observation">{hidden}<input type="hidden" name="offer_id" value="{oid}"><input type="hidden" name="offer_revision" value="{o["offer_revision"]}"><input type="hidden" name="variant_revision" value="{data["variant_revision"]}"><label>Artikelpreis (€)<input name="price" inputmode="decimal"></label><label>Versand (€; 0 nur wenn kostenlos)<input name="shipping" inputmode="decimal"></label><label>Verfügbarkeit<select name="availability">{options(AVAILABILITY,"unknown")}</select></label><label>Rabattbedingungen<select name="conditional"><option value="">Unbekannt</option><option value="0">Keine</option><option value="1">Bedingt</option></select></label><button>Beobachtung speichern</button></form></details>'
            else:
                body+='<p>Keine aktuellen Vergleiche oder neuen Beobachtungen für dieses Angebot.</p>'
            body+=f'<p><a href="/price-history?wish_id={wid}&amp;offer_id={oid}">Preisverlauf / Beobachtungen korrigieren</a></p>'
            body+='<details><summary>Letzte 30 Beobachtungen (einschließlich ausgeschlossener)</summary>'
            for h in history(db,wid,oid):
                stamp=datetime.fromtimestamp(h['observed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
                body+=f'<p>{stamp} · Artikel {money(h["price_cents"])} · Versand {money(h["shipping_cents"])} · {AVAILABILITY[h["availability"]]} · Bedingungen: { {None:"unbekannt",0:"keine",1:"bedingt"}[h["conditional"]] }{" · Ausgeschlossen" if h["excluded"] else ""}</p>'
            body+='</details></article>'
        body+='</article>'
    return body



def variant_manage_page(db,q,token):
    wid=int(q.get('wish_id',['0'])[0])
    vid=int(q.get('variant_id',['0'])[0])
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    row,events=variant_changes(db,wid,vid,offset)
    rev,excluded=variant_revision(db,wid,vid)
    body=f'<h2>Variante #{vid} verwalten</h2><p><a href="/wish?id={wid}">Zurück zum Vorhaben</a></p><p>{esc(row["manufacturer"])} {esc(row["model"])} · {esc(row["description"])} · {"Ausgeschlossen" if excluded else "Aktiv"}</p>'
    body+='<p>Diese Änderung betrifft ausschließlich die Zuordnung zu diesem Vorhaben. Andere Vorhaben und ursprüngliche Angebote bleiben unverändert. Ein Ersatz erhält keine bisherigen Preise. Bereits belegte GTINs werden nicht automatisch zusammengeführt.</p>'
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}"><input type="hidden" name="id" value="{vid}"><input type="hidden" name="revision" value="{rev}">'
    confirm='<label>Begründung<input name="reason" maxlength="500" required></label><label><input type="checkbox" name="confirm" value="1" required> Änderung ausdrücklich bestätigen</label>'
    verb='Wieder aufnehmen' if excluded else 'Ausschließen'
    body+=f'<details><summary>{verb}</summary><form method="post" action="/variant-state">{hidden}<input type="hidden" name="excluded" value="{1-excluded}">{confirm}<button>{verb}</button></form></details>'
    if not excluded:
        body+=f'<details><summary>Fehlerhafte Variante ersetzen</summary><form method="post" action="/variant-replace">{hidden}<label>Hersteller<input name="manufacturer" required maxlength="200" value="{esc(row["manufacturer"])}"></label><label>Modell<input name="model" required maxlength="200" value="{esc(row["model"])}"></label><label>Variante<input name="description" required maxlength="200" value="{esc(row["description"])}"></label><label>Neue GTIN (optional; keine doppelte GTIN)<input name="gtin" maxlength="14"></label>{confirm}<button>Ersatzvariante anlegen</button></form></details>'
    body+='<h3>Änderungshistorie</h3>'
    for event in events[:50]:
        stamp=datetime.fromtimestamp(event['changed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        body+=f'<article>Revision {event["revision_after"]} · {esc(stamp)} · {"Ausgeschlossen" if event["excluded"] else "Wieder aufgenommen"}<p>{esc(event["reason"])}</p>'
        if event['replacement_variant_id'] is not None:
            body+=f'<p><a href="/variant-manage?wish_id={wid}&amp;variant_id={event["replacement_variant_id"]}">Ersatzvariante #{event["replacement_variant_id"]}</a></p>'
        body+='</article>'
    if not events:
        body+='<p>Keine Änderungen auf dieser Seite.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(events)>50):
            body+=f'<a href="/variant-manage?wish_id={wid}&amp;variant_id={vid}&amp;offset={off}">{label}</a> '
    return body


def offer_manage_page(db,q,token):
    wid=int(q.get('wish_id',['0'])[0])
    oid=int(q.get('offer_id',['0'])[0])
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    row,events=offer_changes(db,wid,oid,offset)
    revision,state=offer_revision(db,oid)
    association_revision,variant_excluded=variant_revision(db,wid,row['variant_id'])
    merchant=db.execute('SELECT name FROM merchants WHERE id=?',(row['merchant_id'],)).fetchone()[0]
    body=f'<h2>Angebot #{oid} verwalten</h2><p><a href="/wish?id={wid}">Zurück zum Vorhaben</a> · <a href="/price-history?wish_id={wid}&amp;offer_id={oid}">Originale Preisbeobachtungen</a></p><p>{esc(merchant)} · {CONDITIONS[row["condition"]]} · {OFFER_STATES[state]} · {source_link(row["url"],row["url"])}</p>'
    body+='<p>Eine Pause betrifft nur aktuelle Vergleiche; historische gültige Preise bleiben erhalten. Bei einer sachlichen Korrektur entsteht ein neues Angebot ohne übertragene Preisbelege. Das ersetzte Angebot wird auch aus historischen Vergleichen entfernt. Alle mit der Variante verknüpften Vorhaben sind betroffen.</p>'
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}"><input type="hidden" name="id" value="{oid}"><input type="hidden" name="revision" value="{revision}"><input type="hidden" name="variant_revision" value="{association_revision}">'
    confirmation='<label>Begründung<input name="reason" required maxlength="500"></label><label><input type="checkbox" name="confirm" value="1" required> Änderung ausdrücklich bestätigen</label>'
    target='paused' if state=='active' else 'active'
    verb='Pausieren' if state=='active' else 'Wieder aufnehmen'
    if target=='active':
        body+='<p>Bei Wiederaufnahme zählen gültige Beobachtungen wieder nach der üblichen Aktualitätsfrist. Ein ggf. angelegtes Ersatzangebot bleibt unverändert; bitte separat prüfen.</p>'
    if variant_excluded:
        body+='<p>Variante für dieses Vorhaben ausgeschlossen. Angebotsänderungen sind hier nicht möglich.</p>'
    else:
        body+=f'<details><summary>{verb}</summary><form method="post" action="/offer-state">{hidden}<input type="hidden" name="state" value="{target}">{confirmation}<button>{verb}</button></form></details>'
    if state!='invalid' and not variant_excluded:
        body+=f'<details><summary>Sachlich falsch erfasst – Ersatzangebot anlegen</summary><form method="post" action="/offer-replace">{hidden}<label>Händler<input name="merchant" required maxlength="200" value="{esc(merchant)}"></label><label>URL<input name="url" type="url" required maxlength="2048" value="{esc(row["url"])}"></label><label>Zustand<select name="condition">{options(CONDITIONS,row["condition"])}</select></label>{confirmation}<button>Neues Ersatzangebot anlegen</button></form></details>'
    body+='<h3>Änderungshistorie</h3>'
    if not events:
        body+='<p>Keine Änderungen auf dieser Seite.</p>'
    for event in events[:50]:
        stamp=datetime.fromtimestamp(event['changed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        body+=f'<article>Revision {event["revision_after"]} · {esc(stamp)} · {OFFER_STATES[event["state"]]}<p>{esc(event["reason"])}</p>'
        if event['replacement_id'] is not None:
            body+=f'<p><a href="/offer-manage?wish_id={wid}&amp;offer_id={event["replacement_id"]}">Ersatzangebot #{event["replacement_id"]}</a></p>'
        body+='</article>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(events)>50):
            body+=f'<a href="/offer-manage?wish_id={wid}&amp;offer_id={oid}&amp;offset={off}">{label}</a> '
    return body


def price_history_page(db,q,token):
    wid=int(q.get('wish_id',['0'])[0])
    oid=int(q.get('offer_id',['0'])[0])
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    rows=history(db,wid,oid,offset,51)
    vid=db.execute('SELECT variant_id FROM manual_offers WHERE id=?',(oid,)).fetchone()[0]
    association_revision,variant_excluded=variant_revision(db,wid,vid)
    body=f'<h2>Preisverlauf – Angebot #{oid}</h2><p><a href="/wish?id={wid}">Zurück zum Vorhaben</a></p><p>Fehlerhafte Beobachtungen können ausdrücklich ausgeschlossen oder wieder aufgenommen werden. Originalwerte bleiben erhalten. Nur nicht ausgeschlossene Beobachtungen zählen; ein älterer gültiger Preis ist nur innerhalb der üblichen Frist aktuell.</p>'
    for h in rows[:50]:
        stamp=datetime.fromtimestamp(h['observed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        status='Ausgeschlossen' if h['excluded'] else 'Gültig'
        verb='Wieder aufnehmen' if h['excluded'] else 'Ausschließen'
        body+=f'<article><strong>{esc(stamp)} · {status}</strong><p>Artikel: {money(h["price_cents"])} · Versand: {money(h["shipping_cents"])} · {AVAILABILITY[h["availability"]]} · Bedingungen: { {None:"unbekannt",0:"keine",1:"bedingt"}[h["conditional"]] }</p>'
        if h['reason']:
            body+=f'<p>Letzter Korrekturgrund: {esc(h["reason"])}</p>'
        body+=f'<a href="/observation-changes?wish_id={wid}&amp;id={h["id"]}">Änderungshistorie</a>'
        if not variant_excluded:
            body+=f'<details><summary>{verb}</summary><form method="post" action="/observation-change"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}"><input type="hidden" name="id" value="{h["id"]}"><input type="hidden" name="revision" value="{h["correction_revision"]}"><input type="hidden" name="variant_revision" value="{association_revision}"><input type="hidden" name="excluded" value="{1-h["excluded"]}"><label>Begründung<input name="reason" maxlength="500" required></label><label><input type="checkbox" name="confirm" value="1" required> {verb} ausdrücklich bestätigen</label><button>{verb}</button></form></details>'
        body+='</article>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
            body+=f'<a href="/price-history?wish_id={wid}&amp;offer_id={oid}&amp;offset={off}">{label}</a> '
    return body


def observation_changes_page(db,q):
    wid=int(q.get('wish_id',['0'])[0])
    oid=int(q.get('id',['0'])[0])
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    row,events=observation_changes(db,wid,oid,offset)
    body=f'<h2>Änderungshistorie der Beobachtung #{oid}</h2><p><a href="/price-history?wish_id={wid}&amp;offer_id={row["offer_id"]}">Zurück zum Preisverlauf</a></p>'
    if not events:
        body+='<p>Keine Korrekturen auf dieser Seite.</p>'
    for event in events[:50]:
        stamp=datetime.fromtimestamp(event['changed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        body+=f'<article>Revision {event["revision_after"]} · {esc(stamp)} · {"Ausgeschlossen" if event["excluded"] else "Wieder aufgenommen"}<p>{esc(event["reason"])}</p></article>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(events)>50):
            body+=f'<a href="/observation-changes?wish_id={wid}&amp;id={oid}&amp;offset={off}">{label}</a> '
    return body


def source_link(url,label):
    try:
        checked_url(url)
    except ValueError:
        return esc(label)
    return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)}</a>'


def signed_money(value):
    if value is None:
        return money(None)
    return ('−' if value<0 else '+' if value>0 else '')+money(abs(value))


def purchase_record_table(rows,token,*,detail=False):
    body='<div class="table-wrap"><table><thead><tr><th>Kaufdatum</th><th>Vorhaben / Händler</th><th>Menge</th><th>Bezahlt</th><th>Erhaltenes Cashback</th><th>Nettokosten</th><th>Schätzung gleicher Menge</th><th>Abweichung</th><th>Korrektur</th></tr></thead><tbody>'
    for row in rows:
        hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{row["id"]}"><input type="hidden" name="revision" value="{row["revision"]}"><input type="hidden" name="detail" value="{int(detail)}">'
        status=' · Storniert (nicht in Summen)' if row['voided'] else ''
        body+=f'<tr><td>{esc(row["purchased_on"])}</td><td><a href="/wish?id={row["wish_id"]}">{esc(row["title"])}</a>{status}<p>{esc(row["merchant_text"] or "Händler unbekannt")}</p>'
        if row['discount_cents'] is not None:
            body+=f'<small>Enthaltener Rabatt: {money(row["discount_cents"])}</small>'
        body+=f'</td><td>{row["quantity"]}</td><td>{money(row["paid_cents"])}</td><td>{money(row["cashback_cents"])}</td><td>{money(row["net_cents"])}</td><td>{money(row["estimate_cents"])}</td><td>{signed_money(row["delta_cents"])}</td><td><a href="/purchase-changes?id={row["id"]}">Änderungshistorie</a><details><summary>Korrigieren</summary>'
        body+=f'<form method="post" action="/purchase-cashback">{hidden}<label>Tatsächlich erhaltenes Cashback (EUR)<input type="text" name="amount" value="{price_text(row["cashback_cents"])}" required inputmode="decimal"></label><button>Cashback speichern</button></form>'
        verb='Wieder aufnehmen' if row['voided'] else 'Stornieren'
        body+=f'<form method="post" action="/purchase-void">{hidden}<input type="hidden" name="voided" value="{1-row["voided"]}"><label><input type="checkbox" name="confirm" value="1" required> {verb} ausdrücklich bestätigen</label><button>{verb}</button></form></details></td></tr>'
    return body+'</tbody></table></div>'


def purchase_history_panel(db,w,token,offset=0):
    rows=purchases.rows(db,wid=w['id'],include_voided=True,offset=offset)
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    body='<details><summary>Kaufhistorie / tatsächlichen Kauf erfassen</summary><p>Ein Kauf ändert weder den Lebenszyklus noch die Planung. Teilkäufe einzeln erfassen. Bezahlt ist der gesamte tatsächlich bezahlte Betrag inkl. Versand und abgezogener Rabatte. Nur bereits erhaltenes Cashback abziehen; Rabattangabe ist rein informativ.</p>'
    body+=f'<form method="post" action="/purchase-record">{hidden}<div class="line"><label>Kaufdatum<input type="date" name="day" required></label><label>Stückzahl<input type="number" name="quantity" min="1" max="10000" required value="1"></label><label>Bezahlt gesamt (EUR)<input type="text" name="paid" inputmode="decimal" required></label><label>Händler (optional)<input type="text" name="merchant" maxlength="200"></label><label>Enthaltener Rabatt (optional, EUR)<input type="text" name="discount" inputmode="decimal"></label><label>Erhaltenes Cashback (EUR)<input type="text" name="cashback" value="0" inputmode="decimal" required></label></div><button>Kauf erfassen</button></form>'
    body+='<p>Für andere Korrekturen die Änderungshistorie öffnen und eine verknüpfte Ersatzbuchung anlegen. Stornierte Einträge bleiben sichtbar.</p>'
    if rows:
        body+=purchase_record_table(rows[:50],token,detail=True)
    else:
        body+='<p>Noch keine Käufe erfasst.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
            body+=f'<a href="/wish?id={w["id"]}&amp;purchase_offset={off}">{label}</a> '
    return body+'</details>'


def purchase_history_page(db,q,token):
    include=q.get('voided',['0'])[0]=='1'
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    sort=q.get('sort',['date'])[0]
    direction=q.get('dir',['desc'])[0]
    rows=purchases.rows(db,include_voided=include,offset=offset,sort=sort,direction=direction)
    totals=purchases.totals(db)
    params=dict(voided=int(include),sort=sort,dir=direction)
    body='<h2>Kaufhistorie</h2><p><a href="/planning">Kaufplanung</a> · <a href="/budgets">Persönliche Budgets</a></p><p>Alle ausdrücklich erfassten Käufe einschließlich archivierter Vorhaben. Stornierte Einträge werden nie summiert. Der Plan-Ist-Vergleich verwendet den bei Erfassung hinterlegten geschätzten Stückpreis für die tatsächlich gekaufte Menge; er ist kein Vergleich mit dem gesamten ursprünglichen Budget.</p>'
    body+=f'<article><h3>Gesamter nicht stornierter Bestand</h3><p>{totals["count"]} Kaufbuchungen · Bezahlt: {money(totals["paid"])} · Erhaltenes Cashback: {money(totals["cashback"])} · Nettokosten: <strong>{money(totals["net"])}</strong></p><p>Vergleichbare Buchungen: {totals["comparable"]} von {totals["count"]} · Abweichung der vergleichbaren Buchungen: {signed_money(totals["delta"])}</p></article>'
    body+=f'<form method="get" action="/purchase-history"><label>Sortieren nach<select name="sort">{options({"date":"Kaufdatum","title":"Vorhaben","quantity":"Menge","paid":"Bezahlt","net":"Nettokosten"},sort)}</select></label><label>Richtung<select name="dir">{options({"asc":"Aufsteigend","desc":"Absteigend"},direction)}</select></label><label><input type="checkbox" name="voided" value="1" {"checked" if include else ""}> Stornierte anzeigen</label><button>Anzeigen</button></form>'
    if rows:
        body+=purchase_record_table(rows[:50],token)
    else:
        body+='<p>Keine Kaufbuchungen auf dieser Seite. Käufe am jeweiligen Vorhaben erfassen.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
            body+=f'<a href="/purchase-history?{esc(urlencode(params|{"offset":off}))}">{label}</a> '
    return body


def purchase_changes_page(db,q,token):
    pid=int(q.get('id',['0'])[0])
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    booking,events,unlogged=purchases.changes(db,pid,offset)
    body=f'<h2>Änderungshistorie der Kaufbuchung #{pid}</h2><p><a href="/wish?id={booking["wish_id"]}">{esc(booking["title"])}</a> · <a href="/purchase-history">Kaufhistorie</a></p>'
    body+=f'<p>Kaufdatum: {esc(booking["purchased_on"])} · Aktuell erhaltenes Cashback: {money(booking["cashback_cents"])} · {"Storniert" if booking["voided"] else "Gültig"}</p>'
    links=purchases.replacement_links(db,pid)
    for link in links:
        other=link['replacement_id'] if link['original_id']==pid else link['original_id']
        label='Ersatzbuchung' if link['original_id']==pid else 'Ursprüngliche Buchung'
        body+=f'<p><a href="/purchase-changes?id={other}">{label} #{other}</a> · {esc(link["reason"])}</p>'
    if not booking['voided'] and not any(link['original_id']==pid for link in links):
        hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{pid}"><input type="hidden" name="revision" value="{booking["revision"]}">'
        body+=f'<details><summary>Fehlerhafte Buchung ersetzen</summary><p>Original wird storniert, Ersatzbuchung übernimmt die damalige Stückpreisschätzung. Nur eine Buchung der Korrekturkette darf gültig sein.</p><form method="post" action="/purchase-replace">{hidden}<label>Kaufdatum<input type="date" name="day" required value="{esc(booking["purchased_on"])}"></label><label>Stückzahl<input type="number" name="quantity" min="1" max="10000" required value="{booking["quantity"]}"></label><label>Bezahlt gesamt (EUR)<input name="paid" inputmode="decimal" required value="{price_text(booking["paid_cents"])}"></label><label>Händler<input name="merchant" maxlength="200" value="{esc(booking["merchant_text"])}"></label><label>Enthaltener Rabatt (EUR)<input name="discount" inputmode="decimal" value="{price_text(booking["discount_cents"])}"></label><label>Erhaltenes Cashback (EUR)<input name="cashback" inputmode="decimal" required value="{price_text(booking["cashback_cents"])}"></label><label>Begründung<input name="reason" maxlength="500" required></label><label><input type="checkbox" name="confirm" value="1" required> Ersatz ausdrücklich bestätigen</label><button>Ersatzbuchung anlegen</button></form></details>'
    body+='<p>Eine Wiederaufnahme einer stornierten Buchung ist nur möglich, wenn alle anderen Buchungen derselben Korrekturkette storniert sind. Weitere Ersatzbuchungen können nur am Ende der Kette angelegt werden.</p>'
    if unlogged:
        body+=f'<p>{unlogged} frühere Revision(en) ohne einzelne Änderungsbelege (Altbestand). Keine nachträgliche Rekonstruktion.</p>'
    if not events:
        body+='<p>Keine protokollierten Korrekturen auf dieser Seite.</p>'
    for row in events[:50]:
        before='Storniert' if row['old_voided'] else 'Gültig'
        after='Storniert' if row['new_voided'] else 'Gültig'
        stamp=datetime.fromtimestamp(row['changed_at'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')
        body+=f'<article><strong>Revision {row["revision_after"]}</strong> · {esc(stamp)}<p>Cashback: {money(row["old_cashback"])} → {money(row["new_cashback"])} · Status: {before} → {after}</p></article>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(events)>50):
            body+=f'<a href="/purchase-changes?id={pid}&amp;offset={off}">{label}</a> '
    return body


def planning_panel(db,w,token):
    row=db.execute('SELECT * FROM purchase_plans WHERE wish_id=?',(w['id'],)).fetchone()
    def value(key):
        return '' if row is None or row[key] is None else str(row[key])
    unit=price_text(row['unit_estimate_cents']) if row else ''
    body='<details><summary>Kaufplanung</summary><p>Geplanter Kauf, nicht Wiedervorlage oder Zielpreis. Stückzahl bedeutet insgesamt gewünschte Menge einschließlich bereits erfasster Käufe. Leere Felder sind unbekannt. Ohne Enddatum gilt der Start als einzelner Tag; für einen Monat ersten und letzten Tag eintragen.</p>'
    body+=f'<form method="post" action="/purchase-plan"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="id" value="{w["id"]}"><input type="hidden" name="revision" value="{w["revision"]}">'
    body+=f'<div class="line"><label>Geplant ab / am<input type="date" name="start" value="{esc(value("planned_start"))}"></label><label>Geplant bis (optional)<input type="date" name="end" value="{esc(value("planned_end"))}"></label><label>Stückzahl<input type="number" name="quantity" min="1" max="10000" value="{esc(value("quantity"))}"></label><label>Dringlichkeit<select name="urgency">{options({"":"Unbekannt",**{str(k):v for k,v in planning.URGENCY.items()}},value("urgency"))}</select></label><label>Geschätzter Stückpreis (EUR)<input type="text" name="unit" inputmode="decimal" value="{esc(unit)}"></label></div>'
    total=row['quantity']*row['unit_estimate_cents'] if row and row['quantity'] is not None and row['unit_estimate_cents'] is not None else None
    bought=db.execute('SELECT COALESCE(SUM(quantity),0) FROM purchase_history WHERE wish_id=? AND voided=0',(w['id'],)).fetchone()[0]
    remaining=max(0,row['quantity']-bought) if row and row['quantity'] is not None else None
    rest=0 if remaining==0 else remaining*row['unit_estimate_cents'] if remaining is not None and row['unit_estimate_cents'] is not None else None
    body+=f'<p>Geschätzte Gesamtkosten: {money(total)}. Bereits gekauft: {bought}. Restmenge: {remaining if remaining is not None else "unbekannt"}. Geschätzte Restkosten: {money(rest)}. Alternativen werden nicht zusätzlich gezählt.</p><button>Planung speichern</button></form><p>Alle Felder leeren und speichern entfernt die Planung.</p></details>'
    return body


def planning_page(db,q):
    include=q.get('deferred',['0'])[0]=='1'
    start=q.get('start',[''])[0] or None
    end=q.get('end',[''])[0] or None
    sort=q.get('sort',['date'])[0]
    direction=q.get('dir',['asc'])[0]
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    intent=q.get('intent',[''])[0]
    rows=planning.planned_rows(db,include_deferred=include,offset=offset,sort=sort,direction=direction,period_start=start,period_end=end,intent=intent)
    params=dict(deferred=int(include),start=start or '',end=end or '',sort=sort,dir=direction,intent=intent)
    body='<h2>Kaufplanung</h2><p>Persönliche Kostenschätzungen, keine Live-Preise. Stückzahl ist die insgesamt gewünschte Menge; nicht stornierte Käufe reduzieren die Restmenge. Ein Vorhaben zählt einmal, unabhängig von Alternativen. Unbekannte Kosten sind nicht null. Erledigte, verworfene und archivierte Vorhaben sind ausgeschlossen.</p>'
    body+=f'<p><a href="/planning-summary?{esc(urlencode({k:params[k] for k in ("deferred","start","end","intent")}))}">Kostenübersichten nach Monat, Kategorie und Kaufprojekt</a> · <a href="/budgets">Persönliche Budgets</a> · <a href="/purchase-history">Kaufhistorie</a></p>'
    body+=f'<form method="get" action="/planning"><input type="hidden" name="sort" value="{esc(sort)}"><input type="hidden" name="dir" value="{esc(direction)}"><label>Zeitraum ab<input type="date" name="start" value="{esc(start or "")}"></label><label>Zeitraum bis<input type="date" name="end" value="{esc(end or "")}"></label><label><input type="checkbox" name="deferred" value="1" {"checked" if include else ""}> Zurückgestellte einbeziehen</label><label>Kaufabsicht<select name="intent">{options({"":"Alle",**INTENTS},intent)}</select></label><button>Filtern</button></form>'
    body+='<div class="table-wrap"><table><thead><tr>'
    for key,label in [('title','Vorhaben'),('date','Kaufzeitraum'),('quantity','Sollmenge'),('bought','Gekauft'),('remaining','Restmenge'),('urgency','Dringlichkeit'),('estimate','Geschätzte Restkosten')]:
        url='/planning?'+urlencode(params|{'sort':key,'dir':'desc' if sort==key and direction=='asc' else 'asc'})
        aria=(' aria-sort="'+('ascending' if direction=='asc' else 'descending')+'"') if sort==key else ''
        arrow=(' ↑' if direction=='asc' else ' ↓') if sort==key else ''
        body+=f'<th scope="col"{aria}><a href="{esc(url)}">{label}{arrow}</a></th>'
    body+='</tr></thead><tbody>'
    for row in rows[:50]:
        period=row['planned_start'] or '–'
        if row['planned_end'] and row['planned_end']!=row['planned_start']:
            period+=' bis '+row['planned_end']
        status=' · Zurückgestellt' if row['lifecycle']=='deferred' else ''
        body+=f'<tr><td><a href="/wish?id={row["id"]}">{esc(row["title"])}</a>{status}</td><td>{esc(period)}</td><td>{row["quantity"] if row["quantity"] is not None else "–"}</td><td>{row["bought_quantity"]}</td><td>{row["remaining_quantity"] if row["remaining_quantity"] is not None else "–"}</td><td>{planning.URGENCY.get(row["urgency"],"–")}</td><td>{money(row["remaining_cents"])}</td></tr>'
    body+='</tbody></table></div>'
    if not rows:
        body+='<p>Keine geplanten Vorhaben in dieser Ansicht. Kaufplanung am Vorhaben hinterlegen.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and len(rows)>50):
            body+=f'<a href="/planning?{esc(urlencode(params|{"offset":off}))}">{label}</a> '
    return body


def planning_summary_page(db,q):
    group=q.get('group',['month'])[0]
    include=q.get('deferred',['0'])[0]=='1'
    start=q.get('start',[''])[0] or None
    end=q.get('end',[''])[0] or None
    intent=q.get('intent',[''])[0]
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    data=planning.cost_summary(db,group=group,include_deferred=include,period_start=start,period_end=end,intent=intent,offset=offset)
    params=dict(group=group,deferred=int(include),start=start or '',end=end or '',intent=intent)
    back='/planning?'+urlencode({k:v for k,v in params.items() if k!='group'})
    body=f'<h2>Kostenübersichten</h2><p><a href="{esc(back)}">Zur Kaufplanung</a> · <a href="/budgets">Persönliche Budgets</a></p><p>Nur noch offene Mengen ausdrücklich geplanter Vorhaben, keine Live-Preise. Vollständig erfüllte Mengen werden nicht erneut gezählt. Mehrmonatige Zeiträume werden einmal separat ausgewiesen; keine Verteilung auf Monate. Nicht terminierte Vorhaben bleiben ohne Datumsfilter sichtbar. Jede Gruppierungsart ist eine alternative Sicht derselben Kosten, nicht addierbar.</p>'
    body+=f'<form method="get" action="/planning-summary"><label>Gruppieren nach<select name="group">{options({"month":"Monat","category":"Kategorie","project":"Kaufprojekt"},group)}</select></label><label>Zeitraum ab<input type="date" name="start" value="{esc(start or "")}"></label><label>Zeitraum bis<input type="date" name="end" value="{esc(end or "")}"></label><label>Kaufabsicht<select name="intent">{options({"":"Alle",**INTENTS},intent)}</select></label><label><input type="checkbox" name="deferred" value="1" {"checked" if include else ""}> Zurückgestellte einbeziehen</label><button>Filtern</button></form>'
    body+=f'<article><h3>Gesamter gefilterter Bestand</h3><p>{data["count"]} Vorhaben · {data["known"]} mit Kostenschätzung · {data["unknown"]} ohne vollständige Kostenangabe</p><p>Bekannte Teilsumme: <strong>{money(data["known_cents"])}</strong></p><p>Unbekannte Kosten sind nicht enthalten.</p></article>'
    body+='<div class="table-wrap"><table><thead><tr><th>Gruppe</th><th>Vorhaben</th><th>Mit Schätzung</th><th>Unbekannt</th><th>Bekannte Teilsumme</th></tr></thead><tbody>'
    for row in data['groups']:
        label=row['label']
        if group=='month':
            label={'none':'Ohne Termin','flexible':'Mehrmonatiger Zeitraum'}.get(row['key'],label)
        body+=f'<tr><td>{esc(label)}</td><td>{row["count"]}</td><td>{row["known"]}</td><td>{row["unknown"]}</td><td>{money(row["known_cents"])}</td></tr>'
    body+='</tbody></table></div>'
    if not data['groups']:
        body+='<p>Keine Gruppen auf dieser Seite.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and data['group_count']>offset+50):
            body+=f'<a href="/planning-summary?{esc(urlencode(params|{"offset":off}))}">{label}</a> '
    return body


def budget_page(db,q,token):
    kind=q.get('kind',['month'])[0]
    include=q.get('deferred',['0'])[0]=='1'
    offset=max(0,min(1000000,int(q.get('offset',['0'])[0])))
    data=budgets.comparison(db,kind,include_deferred=include,offset=offset)
    params=dict(kind=kind,deferred=int(include))
    kinds={'month':'Monat','category':'Kategorie','project':'Kaufprojekt'}
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="kind" value="{kind}"><input type="hidden" name="deferred" value="{int(include)}">'
    body='<h2>Persönliche Budgets</h2><p><a href="/planning">Zur Kaufplanung</a> · <a href="/planning-summary">Kostenübersichten</a></p><p>Planungsgrenzen in EUR: erfasste tatsächliche Nettokosten plus bekannte Restplanung, keine Bankdaten oder Kaufempfehlungen. Ist-Kosten nach Kaufmonat, Cashback dem Kaufmonat zugerechnet; Kategorie und Projekt nach aktueller Zuordnung (auch frühere Käufe ändern dadurch ihre Gruppenzugehörigkeit). Kategorien und Projekte gelten zeitübergreifend; Monatsbudgets nur für den angegebenen Kalendermonat. Die Budgetarten überschneiden sich und dürfen nicht addiert werden.</p>'
    body+=f'<form method="get" action="/budgets"><label>Budgetart<select name="kind">{options(kinds,kind)}</select></label><label><input type="checkbox" name="deferred" value="1" {"checked" if include else ""}> Zurückgestellte einbeziehen</label><button>Anzeigen</button></form>'
    body+='<details><summary>Budget anlegen</summary><form method="post" action="/budget-create">'+hidden
    if kind=='month':
        body+='<label>Kalendermonat<input type="month" name="scope_key" required></label>'
    else:
        labels={str(r['id']):r['name'] for r in org.labels(db) if r['kind']==kind}
        body+=f'<label>{kinds[kind]}<select name="scope_key" required>{options({"":"Bitte auswählen",**labels},"")}</select></label>'
        if not labels:
            body+='<p>Zuerst eine passende Kategorie oder ein Kaufprojekt anlegen. <a href="/organization">Organisation</a></p>'
    body+='<label>Budgetgrenze (EUR)<input type="text" name="amount" inputmode="decimal" required></label><button>Budget anlegen</button></form></details>'
    if kind=='month':
        u=data['undated']
        subtotal=money(None if u['count'] and u['unknown']==u['count'] else u['known_cents'])
        body+=f'<p>Ohne Kaufmonat: {u["count"]} Vorhaben, bekannte Teilsumme {subtotal}, {u["unknown"]} unbekannt. Nicht auf Monate verteilt.</p><p>Mehrmonatige Vorhaben erscheinen als mögliche Belastung in überlappenden Monatsbudgets, nicht in deren gebuchter Plansumme. Diese möglichen Belastungen nicht über Monate addieren.</p>'
    body+='<p>Der rechnerische Rest berücksichtigt tatsächliche Nettokosten und ausschließlich bekannte, eindeutig zugeordnete Restpläne. Ein positiver Rest bedeutet bei offenen Kosten keine Budgetfreigabe.</p>'
    for row in data['budgets']:
        status={'exceeded':'Bekannte Gesamtausgaben überschreiten Budget','incomplete':'Vergleich unvollständig','within_known':'Bekannte Gesamtausgaben innerhalb der Grenze'}[row['status']]
        label=esc(row['label'])
        rest=money(row['remaining_known']) if row['remaining_known']>=0 else '−'+money(-row['remaining_known'])
        body+=f'<article><h3>{label}</h3><p>Budget: <strong>{money(row["budget_cents"])}</strong> · Tatsächliche Nettokosten: {money(row["actual_net_cents"])} · Bekannte Restplanung: {money(row["known_cents"])} · Erwartete bekannte Gesamtausgaben: {money(row["expected_known_cents"])} · Rechnerischer Rest: {rest}</p><p>{row["actual_count"]} Kaufbuchungen (bezahlt {money(row["paid_cents"])}, Cashback {money(row["cashback_cents"])}); {row["count"]} offene Pläne, davon {row["unknown"]} mit unbekannten Kosten. {status}.</p>'
        if kind=='month' and row['flexible_count']:
            body+=f'<p>Mögliche zusätzliche Belastung: {row["flexible_count"]} mehrmonatige Vorhaben, bekannte Teilsumme {money(row["flexible_cents"])}, {row["flexible_unknown"]} unbekannt.</p>'
        fields=hidden+f'<input type="hidden" name="id" value="{row["id"]}"><input type="hidden" name="revision" value="{row["revision"]}">'
        body+=f'<details><summary>Budget ändern oder entfernen</summary><form method="post" action="/budget-update">{fields}<label>Neue Budgetgrenze (EUR)<input type="text" name="amount" inputmode="decimal" required value="{price_text(row["budget_cents"])}"></label><button>Änderung speichern</button></form><form method="post" action="/budget-delete">{fields}<label><input type="checkbox" name="confirm" value="1" required> Nur diese Budgetgrenze entfernen, Vorhaben behalten</label><button>Budget entfernen</button></form></details></article>'
    if not data['budgets']:
        body+='<p>Keine Budgetgrenzen auf dieser Seite.</p>'
    for label,off in [('Zurück',max(0,offset-50)),('Weiter',offset+50)]:
        if (label=='Zurück' and offset>0) or (label=='Weiter' and data['more']):
            body+=f'<a href="/budgets?{esc(urlencode(params|{"offset":off}))}">{label}</a> '
    return body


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


def backup_panel(path,token):
    body='<details><summary>Sicherung und Wiederherstellung</summary><p>Vollständige private SQLite-Sicherung (unverschlüsselt), einschließlich Notizen, Preise, Import- und Korrekturjournale. Nur lokal, keine fremden Dateien hochladen. Wiederherstellen erzeugt eine separate Datei; die aktive Datenbank wird nie ersetzt.</p>'
    hidden=f'<input type="hidden" name="csrf" value="{token}">'
    def action(route,label,name=None,confirm=False):
        extra='' if name is None else f'<input type="hidden" name="name" value="{esc(name)}">'
        if confirm:
            extra+='<label><input type="checkbox" name="confirm" value="1" required> Nur diese Sicherungsdatei endgültig entfernen</label>'
        return f'<form method="post" action="{route}">{hidden}{extra}<button>{label}</button></form>'
    try:
        rows,receipt,current=backups.status(path)
    except (OSError,ValueError):
        return body+'<p>Sicherungsordner nicht verfügbar oder nicht privat (0700 erforderlich).</p></details>'
    body+=action('/backup-create','Vollständige Sicherung erstellen')
    body+=f'<p>{len(rows)}/{backups.MAX_FILES} Dateien · max. 128 MiB je Datei · keine automatische Löschung.</p>'
    body+='<details><summary>Wiederherstellungstest (alle 30 Tage empfohlen)</summary>'
    if receipt:
        stamp=datetime.fromtimestamp(receipt['at'],timezone.utc).strftime('%d.%m.%Y %H:%M UTC')
        body+=f'<p>Letzter Test: {stamp} · {"Bestanden" if receipt["status"]=="ok" else "Fehlgeschlagen"} · {esc(receipt["backup"])}</p>'
    body+='<p>'+('Test aktuell.' if current else 'Test fällig oder noch nicht durchgeführt.')+' Manuell starten; noch keine automatische Zeitplanung. Testkopie wird anschließend entfernt.</p></details>'
    for name,size,stamp,valid in rows[:backups.MAX_FILES]:
        body+=f'<article><strong>{esc(name)}</strong>'
        if not valid:
            body+='<p>Datei ungültig oder nicht privat. Keine Aktion möglich.</p></article>'
            continue
        body+=f'<p>{size/1048576:.2f} MiB · {datetime.fromtimestamp(stamp,timezone.utc).strftime("%d.%m.%Y %H:%M UTC")}</p>'
        if name.startswith('backup-'):
            body+=action('/backup-download','Herunterladen',name)+action('/backup-restore','In separate Datei wiederherstellen',name)+action('/backup-test','Wiederherstellung testen',name)
        else:
            # No automatic switch. The shell example quotes the full local path.
            restored=backups.private_dir(path)/name
            cmd='python3 tools/web_preview.py --db '+shlex.quote(str(restored))+' --port 8789'
            body+=f'<details><summary>Wiederhergestellte Kopie öffnen (manuell)</summary><p>Nur bei Bedarf aus dem Projektordner starten:</p><code>{esc(cmd)}</code></details>'
        if name.startswith('backup-'):
            body+='<details><summary>Sicherung entfernen</summary>'+action('/backup-forget','Sicherung entfernen',name,True)+'</details>'
        else:
            body+='<p><small>Kopie nur manuell bei gestoppter Kopie entfernen; möglicherweise anderweitig geöffnet.</small></p>'
        body+='</article>'
    return body+'</details>'


def package_panel(token):
    body='<details><summary>Getrennte Datenpakete (JSON)</summary><p>Private, unverschlüsselte Dateien. Persönlich: Vorhaben, manuelle Preise, Zuordnungen und Journale. Abgleich: abgeschlossene technische Quellenprüfungen; noch keine automatischen Preise. Wiederherstellung nur in separate Datei, nie in die aktive Datenbank. Max. 4 MiB pro Paket.</p>'
    for kind,label in [('personal','Persönliche Daten'),('sync','Abgleichsdaten')]:
        hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="kind" value="{kind}">'
        body+=f'<h3>{label}</h3><form method="post" action="/package-export">{hidden}<button>JSON herunterladen</button></form>'
        body+=f'<form method="post" action="/package-preview" enctype="multipart/form-data">{hidden}<label>JSON-Datei<input type="file" name="file" accept=".json" required></label><button>Wiederherstellung prüfen</button></form>'
    return body+'</details>'


def settings_panel(db,token,path):
    invalid,invalid_count=invalid_checks(db)
    rows={r['source_id']:r for r in db.execute('SELECT * FROM source_checks') if r['source_id'] not in invalid}
    body='<h2>Einstellungen</h2><details open><summary>Betriebsstatus und Quellen</summary><p>Keine aktiven Live-Preisadapter. Verbindungstest nur auf ausdrücklichen Klick: feste öffentliche Hosts, DNS/TLS, HTTP HEAD ausschließlich am Referenzhost example.com. Keine Wunschdaten werden übertragen. Eine Prüfung gleichzeitig, mindestens 60 Sekunden Ruhezeit je Quelle.</p>'
    if invalid_count:
        body+=f'<p>{invalid_count} ungültige historische Quellenprüfungen. Keine neuen Verbindungstests, bis der Altbestand geprüft wurde. Vollsicherung weiterhin möglich.</p>'
    body+='<div class="table-wrap"><table><thead><tr><th>Quelle</th><th>Rolle / Zugriff</th><th>Letzter Versuch</th><th>Letzter Verbindungserfolg</th><th>Test</th></tr></thead><tbody>'
    for sid,source in SOURCES.items():
        row=rows.get(sid)
        status='Historischer Datensatz ungültig' if sid in invalid else STATUSES.get(row['status'],'Unbekannt') if row else 'Nicht getestet'
        stamp=lambda v: datetime.fromtimestamp(v,timezone.utc).strftime('%d.%m.%Y %H:%M:%S UTC') if v is not None else '–'
        label=source_link(source.url,source.name) if source.url else esc(source.name)
        if source.alias:
            label+=' · '+source_link(source.alias,'Alias')
        body+=f'<tr><td>{label}</td><td>{esc(source.role)}<br><small>{esc(source.access)}</small></td><td>{esc(status)}'
        if row:
            body+=f'<br><small>{stamp(row["started_at"])} · {row["duration_ms"] if row["duration_ms"] is not None else "–"} ms'
            if row['http_status'] is not None:
                body+=f' · HTTP {row["http_status"]}'
            body+=f'<br>Frühestens erneut: {stamp(row["next_at"])}</small>'
        body+=f'</td><td>{stamp(row["last_success"]) if row else "–"}</td><td>'
        if invalid_count and source.mode!='none':
            body+='Altbestand prüfen'
        elif source.mode!='none':
            body+=f'<form method="post" action="/source-check"><input type="hidden" name="csrf" value="{token}"><input type="hidden" name="source_id" value="{sid}"><button>{"HTTP" if source.mode=="http" else "DNS/TLS"} prüfen</button></form>'
        else:
            body+='Nicht freigegeben'
        body+='</td></tr>'
    body+='</tbody></table></div><p>Verbindungserfolg ist kein Beleg für Listenimport, Preisgenauigkeit oder Nutzungsrechte. Gesicherte oder importierte Ergebnisse sind historische Prüfungen, keine aktuelle Bestätigung für dieses Gerät.</p></details>'
    body+=f'<details><summary>Lokale HTML-Extraktionsprobe</summary><p>Nur freigegebene lokale Produktseiten-Auszüge ohne private Daten einfügen. Keine Netzabfrage, kein Speichern, kein bestätigter Preis.</p><form method="post" action="/source-sample"><input type="hidden" name="csrf" value="{token}"><label>HTML<textarea name="sample" required maxlength="50000"></textarea></label><button>Extraktion prüfen</button></form></details>'
    body+=f'<details><summary>Persönliche Sichtungsfrist</summary><form method="post" action="/review-days"><input type="hidden" name="csrf" value="{token}"><label>Tage seit letzter persönlicher Sichtung<input type="number" name="days" min="1" max="3650" required value="{reminders.get_review_days(db)}"></label><button>Sichtungsfrist speichern</button></form><p>Keine automatische Benachrichtigung; ungesichtete Vorhaben bleiben sichtbar.</p></details>'
    return body+backup_panel(path,token)+package_panel(token)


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
    def preview_page(db,bid,notice=''):
        b,page_rows,planned,key,c=journal.preview(db,bid)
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

    def journal_panel(db):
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
                        return self.reply('<h2>Links einlesen</h2>'+browser_export_panel()+import_form(token)+journal_panel(db))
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
                            body=preview_page(db,bid)
                        return self.reply(body)
                    if self.path in ('/import-resume','/import-abandon','/import-forget'):
                        bid=int(f['id'])
                        with journal.transaction(db):
                            if self.path=='/import-resume':
                                try:
                                    body=preview_page(db,bid)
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
                                    body=preview_page(db,bid,notice)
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
