"""Read-only purchase planning, cost summaries and budget rendering."""
from urllib.parse import urlencode
import purchase_planning as planning
import personal_budgets as budgets
import organization as org
from web_common import esc, money, price_text, options, INTENTS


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
