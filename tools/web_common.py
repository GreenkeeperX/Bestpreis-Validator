"""Shared presentation helpers for the local web UI; no server or DB lifecycle."""
import html
import re
from source_links import checked_url

INTENTS = {'must':'Muss ich kaufen','want':'Möchte ich kaufen','maybe':'Eventuell kaufen','observe':'Nur beobachten'}
RESEARCH = {'idea':'Kaufidee','research':'Recherche offen','shortlist':'Engere Auswahl','decided':'Entschieden'}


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


def money(cents):
    return 'unbekannt' if cents is None else price_text(cents)+' €'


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
