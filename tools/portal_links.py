"""Conservative product-link recognition. No network and no automatic identity merge."""
import re
from urllib.parse import urlsplit, urljoin, parse_qsl
from source_links import checked_url

PORTALS={
    'geizhals':('https://geizhals.de/',{'geizhals.de','www.geizhals.de'}),
    'idealo':('https://www.idealo.de/',{'idealo.de','www.idealo.de'}),
    'amazon':('https://www.amazon.de/',{'amazon.de','www.amazon.de'}),
}
LABELS={'geizhals':'Geizhals','idealo':'Idealo','amazon':'Amazon'}
PATTERNS={
    'geizhals':re.compile(r'/(?:[^/]+-)?a([1-9][0-9]{0,14})\.html'),
    'idealo':re.compile(r'/preisvergleich/OffersOfProduct/([1-9][0-9]{0,14})(?:_[^/]+)?\.html'),
    'amazon':re.compile(r'/(?:[^/]+/)?(?:dp|gp/product)/([A-Z0-9]{10})(?:/ref=[^/]+)?/?'),
}
SENSITIVE=re.compile(r'(?:token|session|auth|password|cookie|signature|credential|email|customer|user_id|wishlist|listid|shareid)',re.I)


def product_key(url):
    try:
        p=urlsplit(checked_url(url))
        if p.port not in (None,443 if p.scheme=='https' else 80):
            return None
        for provider,(_,hosts) in PORTALS.items():
            if p.hostname in hosts:
                match=PATTERNS[provider].fullmatch(p.path)
                return (provider,match.group(1)) if match else None
    except ValueError:
        pass
    return None


def portal_url(raw, provider):
    """Only explicit product paths on selected provider; never follow base/redirects."""
    if not raw or provider not in PORTALS:
        return None
    raw=raw.strip()
    if raw.startswith('/') and not raw.startswith('//'):
        raw=urljoin(PORTALS[provider][0],raw)
    try:
        url=checked_url(raw)
        p=urlsplit(url)
        if p.scheme!='https' or p.port not in (None,443):
            return None
        if any(SENSITIVE.search(k) for k,_ in parse_qsl(p.query,keep_blank_values=True,max_num_fields=100)):
            return None
        if SENSITIVE.search(p.fragment):
            return None
        key=product_key(url)
        return url if key and key[0]==provider else None
    except ValueError:
        return None


def key_label(url):
    key=product_key(url)
    return f'{LABELS[key[0]]} · Kennung {key[1]} (aus URL, unbestätigt)' if key else ''
