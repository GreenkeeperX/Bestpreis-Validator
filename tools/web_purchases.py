"""Read-only purchase history and correction-form rendering."""
from datetime import datetime, timezone
from urllib.parse import urlencode
import purchase_history as purchases
from web_common import esc, money, signed_money, price_text, options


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
