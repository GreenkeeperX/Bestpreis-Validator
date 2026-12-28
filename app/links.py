"""Web-Adressen: säubern, vergleichen, Shop erkennen. Ohne Netz."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

SHOPS = {
    "amazon": "Amazon", "geizhals": "Geizhals", "idealo": "Idealo", "ebay": "eBay", "mediamarkt": "MediaMarkt",
    "saturn": "Saturn", "otto": "Otto", "alternate": "Alternate", "mindfactory": "Mindfactory", "cyberport": "Cyberport",
    "notebooksbilliger": "notebooksbilliger.de", "galaxus": "Galaxus", "kaufland": "Kaufland", "ikea": "IKEA",
    "thomann": "Thomann", "billiger": "billiger.de", "mydealz": "mydealz", "tink": "tink", "proshop": "Proshop",
    "bauhaus": "Bauhaus", "obi": "OBI", "hornbach": "Hornbach", "lidl": "Lidl", "aldi-onlineshop": "Aldi",
    "zalando": "Zalando", "decathlon": "Decathlon", "conrad": "Conrad", "reichelt": "reichelt", "bol": "bol.com",
}
# Teile der Adresse, die nur Werbung oder Sitzung verfolgen; sie machen gleiche Seiten verschieden
_TRACKING = re.compile(
    r"^(utm_.*|ref|ref_|tag|linkcode|psc|th|smid|gclid|fbclid|msclkid|mc_[ce]id|campaign|affid|partner|_encoding|"
    r"pd_rd_.*|pf_rd_.*|content-id|sp_csd|sr|qid|keywords|crid|sprefix|dib|dib_tag|srsltid|spm|trk|source)$", re.I)
_ASIN = re.compile(r"/(?:dp|gp/product|gp/aw/d|exec/obidos/asin)/([A-Z0-9]{10})(?:[/?]|$)", re.I)
_BARE = re.compile(r"^[\w-]+(\.[\w-]+)+(/|$)")


def clean(url):
    """Gibt (Adresse, Vergleichsschlüssel) zurück oder wirft ValueError.

    Der Schlüssel erkennt dieselbe Seite trotz www, Werbeteilen, abschließendem Schrägstrich und bei Amazon trotz
    Produktname in der Adresse (nur die ASIN zählt)."""
    url = (url or "").strip()
    if _BARE.match(url):
        url = "https://" + url
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
        raise ValueError(f"Keine gültige Web-Adresse: {url[:80]}")
    host = parts.hostname.lower()
    if "." not in host.strip("."):
        raise ValueError(f"Keine gültige Web-Adresse: {url[:80]}")
    bare = host[4:] if host.startswith("www.") else host
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    asin = _ASIN.search(path)
    if asin and re.search(r"(^|\.)amazon\.", bare):
        path, query = f"/dp/{asin.group(1).upper()}", ""
    else:
        query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not _TRACKING.match(k)])
    port = f":{parts.port}" if parts.port else ""
    pretty = urlunsplit((parts.scheme, host + port, path, query, ""))
    key = bare + port + (path.rstrip("/") or "") + (f"?{query}" if query else "")
    return pretty, key


def shop(url):
    """Shopname aus der Adresse: bekannte Namen schön geschrieben, sonst der Domainname."""
    host = (urlsplit(url).hostname or "").lower()
    labels = [x for x in host.split(".") if x not in ("www", "m", "shop", "de", "com", "at", "ch", "eu", "co", "uk", "nl", "fr", "it", "es")]
    for part in labels:
        if part in SHOPS:
            return SHOPS[part]
    return labels[-1].capitalize() if labels else host


def vergleichsseite(host):
    """Preisvergleich statt Shop: die Preise gehören anderen Händlern."""
    return bool(re.match(r"(geizhals|idealo|billiger)\.", host or ""))


_ZWEITE_EBENE = {"co.uk", "com.au", "co.at", "or.at", "co.jp", "com.br", "co.nz", "com.tr", "com.cn"}


def hauptdomain(url_or_host):
    """Shop-Schlüssel für Abstand und Ruhezeit: die registrierte Domain (shop.example.de -> example.de)."""
    host = (urlsplit(url_or_host).hostname if "/" in url_or_host else url_or_host) or ""
    teile = host.lower().strip(".").split(".")
    if len(teile) >= 3 and ".".join(teile[-2:]) in _ZWEITE_EBENE:
        return ".".join(teile[-3:])
    return ".".join(teile[-2:])
