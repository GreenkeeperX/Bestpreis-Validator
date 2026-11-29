"""Read-only offer, variant and price history rendering. Writes stay in the HTTP/domain layer."""
from datetime import datetime, timezone
import time
from urllib.parse import urlencode
from field_validation import valid_int
from manual_prices import overview, history, CONDITIONS, AVAILABILITY, OFFER_STATES, variant_changes, variant_revision, offer_changes, offer_revision, observation_changes
from web_common import esc, money, options, source_link


VARIANT_PAGE=10
OFFER_PAGE=10
MAX_OFFSET=1000000


def return_fields(view,variant_offset,offer_offset=0):
    # Only numeric UI state; never an arbitrary destination URL.
    return (f'<input type="hidden" name="return_view" value="{view}">'
            f'<input type="hidden" name="return_variant_offset" value="{variant_offset}">'
            f'<input type="hidden" name="return_offer_offset" value="{offer_offset}">')


def price_panel(db,wid,token,target,offset=0):
    if not valid_int(offset,0,MAX_OFFSET):
        raise ValueError('invalid variant pagination')
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}">'
    hidden+=return_fields('wish',offset)
    body='<h2>Produktalternativen und Angebote</h2><p><small>Manuell erfasst, keine Live-Verifikation. Vergleiche nur je Variante; aktuelle Übersicht: letzte Beobachtung höchstens 24 Stunden alt, Neuware, verfügbar, ohne Bedingungen, Versand bekannt.</small></p>'
    body+=f'<details><summary>Alternative anlegen</summary><form class="panel" method="post" action="/alternative">{hidden}<label>Hersteller<input name="manufacturer" required maxlength="200"></label><label>Modell<input name="model" required maxlength="200"></label><label>Variante<input name="description" required maxlength="200"></label><label>GTIN (optional)<input name="gtin" maxlength="14"></label><button>Alternative speichern</button></form></details>'
    variants=db.execute("""SELECT v.id,v.description,v.gtin,p.manufacturer,p.model FROM alternatives a JOIN variants v ON a.variant_id=v.id JOIN products p ON p.id=v.product_id WHERE a.wish_id=? ORDER BY v.id LIMIT ? OFFSET ?""",(wid,VARIANT_PAGE+1,offset)).fetchall()
    now=int(time.time())
    for v in variants[:VARIANT_PAGE]:
        body+=variant_offer_panel(db,wid,v,token,target,now=now,parent_offset=offset)
    if not variants:
        body+='<p>Keine Produktalternativen auf dieser Seite.</p>'
    for label,off in [('Vorherige Varianten',max(0,offset-VARIANT_PAGE)),('Weitere Varianten',offset+VARIANT_PAGE)]:
        if (label=='Vorherige Varianten' and offset>0) or (label=='Weitere Varianten' and len(variants)>VARIANT_PAGE and off<=MAX_OFFSET):
            body+=f'<a href="/wish?id={wid}&amp;variant_offset={off}&amp;prices=1#prices">{label}</a> '
    return body


def variant_offer_panel(db,wid,v,token,target,*,now=None,offer_offset=0,parent_offset=0,standalone=False):
    vid=v['id']
    hidden=f'<input type="hidden" name="csrf" value="{token}"><input type="hidden" name="wish_id" value="{wid}">'
    hidden+=return_fields('offers' if standalone else 'wish',parent_offset,offer_offset)
    body=''
    body+=f'<article><h3>{esc(v["manufacturer"])} {esc(v["model"])} · {esc(v["description"])}</h3>'
    if v['gtin']:
        body+=f'<p>GTIN: {esc(v["gtin"])}</p>'
    data=overview(db,wid,vid,now,offer_offset=offer_offset,offer_limit=OFFER_PAGE)
    best=data['best']
    body+=f'<p>{"Für dieses Vorhaben ausgeschlossen" if data["variant_excluded"] else "Aktive Alternative"} · <a href="/variant-manage?wish_id={wid}&amp;variant_id={vid}">Variante verwalten / korrigieren</a></p>'
    body+=f'<p><strong>Manueller Bestpreis: {money(best)}</strong> · Historisches Tief: {money(data["low"])}</p><small>Preiskennzahlen berücksichtigen alle gültigen Angebote dieser Variante, unabhängig von der Seite.</small>'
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
        body+=f'<p><a href="/price-history?wish_id={wid}&amp;offer_id={oid}">Preisverlauf (auch ausgeschlossene Beobachtungen) / korrigieren</a></p>'
        # Load original observations only on the dedicated, paginated page.
        body+='</article>'
    if not data['offers']:
        body+='<p>Keine Händlerangebote auf dieser Seite.</p>'
    def offer_link(off,label):
        query=urlencode(dict(wish_id=wid,variant_id=vid,offset=off,variant_offset=parent_offset))
        return f'<a href="/variant-offers?{esc(query)}">{label}</a> '
    if standalone and offer_offset:
        body+=offer_link(max(0,offer_offset-OFFER_PAGE),'Vorherige Angebote')
    if data['has_more'] and offer_offset+OFFER_PAGE<=MAX_OFFSET:
        body+=offer_link(offer_offset+OFFER_PAGE,'Weitere Angebote')
    body+='</article>'
    return body


def variant_offers_page(db,q,token):
    wid=int(q.get('wish_id',['0'])[0])
    vid=int(q.get('variant_id',['0'])[0])
    offset=max(0,min(MAX_OFFSET,int(q.get('offset',['0'])[0])))
    parent=max(0,min(MAX_OFFSET,int(q.get('variant_offset',['0'])[0])))
    row=db.execute("""SELECT v.id,v.description,v.gtin,p.manufacturer,p.model,w.target_cents
        FROM alternatives a JOIN variants v ON a.variant_id=v.id JOIN products p ON p.id=v.product_id
        JOIN wishes w ON w.id=a.wish_id WHERE a.wish_id=? AND a.variant_id=?""",(wid,vid)).fetchone()
    if row is None:
        raise ValueError('unknown variant association')
    return (f'<h2>Händlerangebote – Variante #{vid}</h2><p><a href="/wish?id={wid}&amp;variant_offset={parent}&amp;prices=1#prices">Zurück zum Vorhaben</a></p>'
            +variant_offer_panel(db,wid,row,token,row['target_cents'],offer_offset=offset,parent_offset=parent,standalone=True))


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
