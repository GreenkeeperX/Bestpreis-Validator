"""Preis, Versand, Lieferbarkeit und EAN aus einer Produktseite lesen. Ohne Netz, nur die Standardbibliothek.

Mehrere Leser schauen unabhängig auf die Seite und geben Kandidaten mit ihrer Methode ab:
  jsonld     schema.org-Daten im <script type="application/ld+json"> (die meisten Shops liefern sie für Suchmaschinen)
  microdata  itemprop="price" im HTML
  meta       <meta property="product:price:amount">, og:price:amount und Verwandte
  vergleich  die Angebotsliste einer Produktseite bei Geizhals oder Idealo: Händler, Preis, Versand (geht allen vor)
  muster     Elemente mit „price“/„preis“ in Klasse oder id und einem Betrag mit €; nur ein Hinweis, nie allein belegt
Danach entscheidet `entscheiden`, ob ein Preis eindeutig ist. Unklare Fälle gehen zur Prüfung an den Menschen;
geraten wird nicht. Ideen dazu aus price-tracker-bot, PriceStalker, tet0r/price-tracker und changedetection.io
(siehe ROADMAP), Code ist keiner übernommen.
"""
import decimal
import json
import re
import urllib.parse
from html.parser import HTMLParser

from . import geld, links

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}
# Klassen und ids, die einen alten oder Vergleichspreis kennzeichnen: durchgestrichen, UVP, „statt“, Mitglieder
_ALT = re.compile(r"(?i)(old|strike|crossed|uvp|rrp|msrp|was[-_]?price|before|regular|statt|streich|list[-_]?price|"
                  r"original|member|mitglied|unit[-_]?price|grundpreis|per[-_]?unit|monat|rate|finanz)")
_PREIS_KLASSE = re.compile(r"(?i)(price|preis)")
_BETRAG_EUR = re.compile(r"(?:€|EUR)\s*(\d[\d.\s  ]*(?:,\d{1,2}|,-{1,2})?)|(\d[\d.\s  ]*(?:,\d{1,2}|,-{1,2})?)\s*(?:€|EUR)")
# Texte, die „nicht lieferbar“ bedeuten (deutsch und englisch). Nur aus der Seite, nie aus einem Fehler geschlossen
_NICHT_LIEFERBAR = ("nicht lieferbar", "nicht verfügbar", "nicht auf lager", "nicht vorrätig", "nicht lagernd",
                    "ausverkauft", "derzeit nicht verfügbar", "zurzeit nicht verfügbar", "artikel zurzeit vergriffen",
                    "nicht mehr lieferbar", "out of stock", "sold out", "currently unavailable")
_VERFUEGBAR = {"instock": True, "onlineonly": True, "limitedavailability": True, "instoreonly": False,
               "outofstock": False, "soldout": False, "discontinued": False, "preorder": None, "presale": None,
               "backorder": None}
MAX_SEITE = 3_000_000


class _Sammler(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ld, self.meta, self.micro, self.muster = [], {}, [], []
        self.titel, self.canonical = "", ""
        self._stack = []          # (tag, scope, capture, alt, muster_index)
        self._ld_buf = None
        self._in_title = False
        self._text = []           # sichtbarer Text, gekürzt, für Lieferbarkeit
        self._text_len = 0
        self._skip = 0            # in <script>/<style>

    # ---------------------------------------------------------------- helpers
    def _scope(self):
        for tag, scope, *_ in reversed(self._stack):
            if scope is not None:
                return scope
        return None

    def _alt(self):
        return any(e[3] for e in self._stack)

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script":
            if "ld+json" in a.get("type", "").lower():
                self._ld_buf = []
            self._skip += 1
        elif tag == "style":
            self._skip += 1
        elif tag == "title" and not self.titel:
            self._in_title = True
        if tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key and "content" in a and key not in self.meta:
                self.meta[key] = a["content"].strip()
        if tag == "link" and "canonical" in a.get("rel", "").lower() and not self.canonical:
            self.canonical = a.get("href", "")
        marks = f"{a.get('class', '')} {a.get('id', '')}"
        alt = tag in ("del", "s", "strike") or bool(_ALT.search(marks))
        scope = None
        if "itemscope" in a:
            typ = a.get("itemtype", "").rsplit("/", 1)[-1]
            scope = {"typ": typ, "props": {}}
            parent = self._scope()
            if parent is not None and a.get("itemprop"):
                parent["props"].setdefault(a["itemprop"].lower(), scope)
            self.micro.append(scope)
        capture = None
        prop = a.get("itemprop", "").lower()
        target = self._scope()
        if prop and "itemscope" not in a and target is not None and not (alt or self._alt()):
            if "content" in a:
                target["props"].setdefault(prop, a["content"].strip())
            elif tag in ("link", "meta"):
                target["props"].setdefault(prop, a.get("href", "").strip())
            elif tag not in VOID:
                capture = (target, prop, [])
        mi = None
        if (not alt and not self._alt() and _PREIS_KLASSE.search(marks) and tag not in VOID
                and len(self.muster) < 40):
            self.muster.append([])
            mi = len(self.muster) - 1
        if tag not in VOID:
            self._stack.append((tag, scope, capture, alt, mi))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self._stack and self._stack[-1][0] == tag:
            self._close()

    def _close(self):
        tag, scope, capture, alt, mi = self._stack.pop()
        if capture:
            target, prop, buf = capture
            target["props"].setdefault(prop, " ".join("".join(buf).split()))

    def handle_endtag(self, tag):
        if tag == "script":
            if self._ld_buf is not None:
                self.ld.append("".join(self._ld_buf))
                self._ld_buf = None
            self._skip = max(0, self._skip - 1)
        elif tag == "style":
            self._skip = max(0, self._skip - 1)
        elif tag == "title":
            self._in_title = False
        if tag in VOID or not any(e[0] == tag for e in self._stack):
            return
        while self._stack:
            if self._stack[-1][0] == tag:
                self._close()
                break
            self._close()

    def handle_data(self, data):
        if self._ld_buf is not None:
            self._ld_buf.append(data)
            return
        if self._skip:
            return
        if self._in_title:
            self.titel += data
        alt = self._alt()
        for tag, scope, capture, a, mi in self._stack:
            if capture:
                capture[2].append(data)
            if mi is not None and not alt:
                self.muster[mi].append(data)
        if self._text_len < 200_000 and data.strip():
            self._text.append(data)
            self._text_len += len(data)

    def text(self):
        return " ".join(" ".join(self._text).split()).lower()


# ------------------------------------------------------------------ Beträge

def schema_betrag(v):
    """Betrag aus schema.org: Zahl oder Text mit Punkt als Dezimalzeichen („1299.00“). Deutsch geschriebene Beträge
    gehen über geld.cents. Unklar oder negativ -> None."""
    try:
        if isinstance(v, bool) or v is None:
            return None
        if isinstance(v, (int, float)):
            d = decimal.Decimal(str(v))
        else:
            s = str(v).strip().replace(" ", " ")
            s = re.sub(r"(?i)\s*(€|eur)\s*", "", s)
            if re.fullmatch(r"\d+(\.\d{1,2})?", s):
                d = decimal.Decimal(s)
            else:
                c = geld.cents(s)
                return c if c is not None and c > 0 else None
        c = int((d * 100).to_integral_value(decimal.ROUND_HALF_UP))
        return c if 0 < c <= 100_000_000_00 else None
    except (ValueError, decimal.InvalidOperation):
        return None


def _text_betrag(text):
    """Betrag mit €-Zeichen aus einem kurzen Text, sonst None."""
    m = _BETRAG_EUR.search(text or "")
    if not m:
        return None
    try:
        c = geld.cents((m.group(1) or m.group(2)).strip())
    except ValueError:
        return None
    return c if c else None


# ------------------------------------------------------------------ JSON-LD

def _knoten(data):
    """Alle Objekte eines JSON-LD-Baums (auch in @graph und Listen)."""
    stack = [data]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            yield x
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)


def _typ(node):
    t = node.get("@type")
    t = t if isinstance(t, list) else [t]
    return {str(x).rsplit("/", 1)[-1].lower() for x in t if x}


def _als_liste(v):
    return v if isinstance(v, list) else [] if v is None else [v]


def _verfuegbar(v):
    if not v:
        return None
    key = str(v).rsplit("/", 1)[-1].lower().replace("_", "")
    return _VERFUEGBAR.get(key)


def _ean(node):
    for k in ("gtin13", "gtin", "gtin14", "gtin12", "gtin8", "ean"):
        v = re.sub(r"\D", "", str(node.get(k) or ""))
        if len(v) in (8, 12, 13, 14):
            return v.zfill(13) if len(v) == 12 else v
    return ""


def _versand(offer):
    for sd in _als_liste(offer.get("shippingDetails")):
        if not isinstance(sd, dict):
            continue
        rate = sd.get("shippingRate")
        if isinstance(rate, dict):
            if str(rate.get("currency") or "EUR").upper() != "EUR":
                continue
            c = 0 if str(rate.get("value")).strip() in ("0", "0.0", "0.00") else schema_betrag(rate.get("value"))
            if c is not None:
                return c
    return None


def _produkte_aus_ld(blobs):
    """Je Product-Knoten: Name, URL, EAN und seine Angebote."""
    produkte = []
    for raw in blobs:
        try:
            data = json.loads(raw.strip().rstrip(";"), strict=False)
        except ValueError:
            continue
        for node in _knoten(data):
            if "product" not in _typ(node) and "productgroup" not in _typ(node):
                continue
            angebote = []
            for off in _als_liste(node.get("offers")):
                if not isinstance(off, dict):
                    continue
                typ = _typ(off)
                waehrung = str(off.get("priceCurrency") or "").upper()
                if "aggregateoffer" in typ:
                    betrag, art = schema_betrag(off.get("lowPrice") or off.get("price")), "ab"
                else:
                    spec = off.get("priceSpecification")
                    preis = off.get("price")
                    if preis is None and isinstance(spec, dict):
                        preis = spec.get("price")
                        waehrung = waehrung or str(spec.get("priceCurrency") or "").upper()
                    betrag, art = schema_betrag(preis), "preis"
                if betrag is None:
                    continue
                angebote.append({"betrag": betrag, "waehrung": waehrung or "EUR", "art": art,
                                 "versand": _versand(off), "verfuegbar": _verfuegbar(off.get("availability")),
                                 "url": str(off.get("url") or "")})
            produkte.append({"name": str(node.get("name") or "")[:300], "url": str(node.get("url") or ""),
                             "ean": _ean(node), "angebote": angebote})
    return produkte


def _gleiche_seite(a, b, mit_query=False):
    def norm(u):
        u = (u or "").split("#")[0]
        u = u if mit_query else u.split("?")[0]
        return re.sub(r"^https?://(www\.)?", "", u).rstrip("/").lower()
    return bool(a and b) and norm(a) == norm(b)


# ------------------------------------------------------------------ Angebotslisten: Geizhals und Idealo

_GH_HOST = re.compile(r"^geizhals\.(de|at|eu)$")
_GH_ARTIKEL = re.compile(r"-a(\d+)\.html$")
_ID_HOST = re.compile(r"^idealo\.(de|at)$")
_ID_ARTIKEL = re.compile(r"/OffersOfProduct/(\d+)")
_GTIN = re.compile(r"""["']?\bgtin["']?\s*:\s*["'](\d{8,14})["']""")
_GH_BETRAG = r"€\s*(\d[\d.]*(?:,\d{1,2}|,-{1,2})?)"
_GH_FREI_AB = re.compile(rf"(?i)^gratisversand ab {_GH_BETRAG} warenwert(.*)")
_GH_KOSTEN = re.compile(rf"(\bab )?{_GH_BETRAG}(?: \({_GH_BETRAG} ab {_GH_BETRAG} Warenwert\))?")
_GH_NEBENBEI = re.compile(r"(?i)^(express|abholung|liefer|gratis|finanz|raten|nachnahme|spedition)")
_GEBRAUCHT = re.compile(r"(?i)\b(gebraucht\w*|b-ware|refurbished|generalüberholt\w*|renewed)\b")
MAX_ANGEBOTE = 30


class _Angebote(HTMLParser):
    """Sammelt je Angebot Händler, Preis, Versandtext und Beschreibung. Unterklassen sagen, woran ein Angebot und seine
    Felder zu erkennen sind. Aufbau an echten Seiten angesehen am 28.12.2026."""
    FELDER = {}                    # Klasse -> Feld
    SHOP = ""                      # Attribut mit dem Namen des Händlers

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.angebote = []
        self._stack = []           # (tag, Feld oder None); gefüllt nur innerhalb eines Angebots

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        klassen = a.get("class", "").split()
        if not self._stack:
            if self.beginn(tag, klassen, a):
                self.angebote.append({"shop": "", "preis": "", "versand": "", "text": "", "markt": "", "klassen": set(klassen)})
                self._stack.append((tag, None))
            return
        o = self.angebote[-1]
        o["shop"] = o["shop"] or a.get(self.SHOP, "").strip()
        o["klassen"].update(klassen)
        if tag == "br":
            o["versand"] += "\n"
        if tag not in VOID:
            self._stack.append((tag, next((f for k, f in self.FELDER.items() if k in klassen), None)))

    def handle_endtag(self, tag):
        if tag in VOID or not any(t == tag for t, _ in self._stack):
            return
        while self._stack.pop()[0] != tag:
            pass

    def handle_data(self, data):
        feld = next((f for _, f in reversed(self._stack) if f), None)
        if feld:
            self.angebote[-1][feld] += re.sub(r"\s+", " ", data.replace("\u00ad", ""))


class _Geizhals(_Angebote):
    FELDER = {"gh_price": "preis", "offer__delivery-payment": "versand", "offer__details": "text"}
    SHOP = "data-merchant-name"

    def beginn(self, tag, klassen, a):
        return tag == "div" and "offer" in klassen and a.get("id", "").startswith("offer-index")


class _Idealo(_Angebote):
    FELDER = {"productOffers-listItemOfferPrice": "preis", "productOffers-listItemOfferShippingDetails": "versand",
              "productOffers-listItemTitleInner": "text", "productOffers-listItemOfferShopV2MarketPlaceMerchantName": "markt"}
    SHOP = "data-shop-name"

    def beginn(self, tag, klassen, a):
        return tag == "li" and "productOffers-listItem" in klassen


def geizhals_versand(text, betrag):
    """Versandkosten aus dem Text eines Angebots, ein Absatz je Zeile. Es gilt die günstigste Zahlungsart ohne
    Vorkasse-Rabatt. „ab € 2,99“ und Ausnahmen („ausgenommen Speditionsware“) sind unbekannt, also None."""
    kosten = []
    for zeile in text.split("\n"):
        zeile = re.sub(r"\s+", " ", zeile).strip(" .")
        if zeile == "GRATISVERSAND":
            return 0
        m = _GH_FREI_AB.match(zeile)
        if m:
            if betrag >= geld.cents(m.group(1)) and "ausgenommen" not in m.group(2):
                return 0
            continue
        m = None if _GH_NEBENBEI.match(zeile) else _GH_KOSTEN.search(zeile)
        if m and not m.group(1):
            staffel = m.group(3) and betrag >= geld.cents(m.group(4))
            kosten.append(geld.cents(m.group(3) if staffel else m.group(2)))
    return min(kosten, default=None)


def _geizhals_angebot(o, betrag):
    # „unavailable“ heißt bei Geizhals nur „längere Lieferzeit“: bestellbar, aber nicht als lieferbar belegt
    return o["shop"], geizhals_versand(o["versand"], betrag), True if {"offer--available", "offer--shortly"} & o["klassen"] else None


def _idealo_angebot(o, betrag):
    """Idealo nennt den Gesamtpreis („12,99 € inkl. Versand“), der Versand ist die Differenz."""
    gesamt = _text_betrag(o["versand"]) if "inkl. Versand" in o["versand"] else None
    shop, markt = o["shop"].split(" - Shop aus ")[0], o["markt"].strip()
    lieferbar = False if "delivery--out" in o["klassen"] else True if {"delivery--short", "delivery--medium"} & o["klassen"] else None
    return f"{shop} ({markt})" if markt else shop, gesamt - betrag if gesamt and gesamt >= betrag else None, lieferbar


def _angebote(html, leser, deuten):
    """Neuware-Angebote einer Produktseite, das günstigste zuerst (wie beim besten Preis): ohne bekannten Versand weiter
    hinten, „nicht lieferbar“ ganz hinten. Idealo zeigt nur die ersten rund 20 Angebote, nach Preis ohne Versand sortiert."""
    p = leser()
    try:
        p.feed(html[:MAX_SEITE])
        p.close()
    except Exception:            # kaputtes HTML: nehmen, was bis dahin da war
        pass
    out = []
    for o in p.angebote:
        betrag = _text_betrag(o["preis"])
        if not betrag or not o["shop"] or _GEBRAUCHT.search(o["text"]):
            continue
        try:
            shop, versand, lieferbar = deuten(o, betrag)
        except ValueError:                         # unerwarteter Versandtext: Versand unbekannt
            shop, versand, lieferbar = o["shop"], None, None
        out.append({"shop": shop[:80], "betrag": betrag, "versand": versand, "lieferbar": lieferbar})
    return sorted(out, key=lambda o: (o["lieferbar"] is False, o["versand"] is None, o["betrag"] + (o["versand"] or 0)))[:MAX_ANGEBOTE]


def artikelnummer(url):
    """Nummer des Produkts in der Adresse bei Geizhals und Idealo. Der Name darin kann sich ändern, das Produkt bleibt."""
    host = links.hauptdomain(url) if url else ""
    muster = _GH_ARTIKEL if _GH_HOST.match(host) else _ID_ARTIKEL if _ID_HOST.match(host) else None
    m = muster and muster.search(urllib.parse.urlsplit(url).path)
    return m.group(1) if m else None


# ------------------------------------------------------------------ Hauptfunktion

def lesen(html, url=""):
    """Alles, was die Seite über das Produkt verrät. Ergebnis:
    {titel, ean, verfuegbar (True/False/None), kandidaten: [{betrag, versand, waehrung, methode, art}], hinweise,
    unsicher (Grund, warum ein Mensch entscheiden soll), angebote (nur Vergleichsseite),
    spuren (was die Seite an Daten mitbringt, für das Protokoll)}"""
    p = _Sammler()
    try:
        p.feed((html or "")[:MAX_SEITE])
        p.close()
    except Exception:            # kaputtes HTML: lesen, was bis dahin da war
        pass
    out = {"titel": " ".join(p.titel.split())[:300], "ean": "", "verfuegbar": None, "kandidaten": [], "hinweise": [],
           "unsicher": "", "angebote": [], "spuren": {}}
    seite = p.canonical or url

    # JSON-LD: gehört der Preis zum Produkt der Seite? Mehrere Produkte mit verschiedenen Preisen ohne passende
    # Adresse (etwa „Ähnliche Artikel“) sind mehrdeutig: dann wird aus JSON-LD nichts genommen.
    produkte = [x for x in _produkte_aus_ld(p.ld) if x["angebote"]]
    if produkte:
        passend = [x for x in produkte if _gleiche_seite(x["url"], seite) or _gleiche_seite(x["url"], url)]
        wahl = passend or produkte
        preise = {a["betrag"] for x in wahl for a in x["angebote"] if a["waehrung"] == "EUR"}
        if len(wahl) > 1 and not passend and len({x["name"] for x in wahl}) > 1:
            out["hinweise"].append(f"Seite nennt {len(wahl)} Produkte; JSON-LD nicht eindeutig")
        else:
            prod = wahl[0]
            genau = [a for a in prod["angebote"] if _gleiche_seite(a["url"], url, True)]
            if genau:                      # Variante über die Adresse gewählt (etwa ?variant=…)
                prod = {**prod, "angebote": genau}
                preise = {a["betrag"] for a in genau if a["waehrung"] == "EUR"}
            out["ean"] = prod["ean"]
            out["titel"] = prod["name"] or out["titel"]
            for a in prod["angebote"]:
                out["kandidaten"].append({"betrag": a["betrag"], "versand": a["versand"], "waehrung": a["waehrung"],
                                          "methode": "jsonld", "art": a["art"]})
                if a["verfuegbar"] is not None and out["verfuegbar"] is not True:
                    out["verfuegbar"] = a["verfuegbar"]
            if len(preise) > 1:
                out["hinweise"].append("mehrere Angebote auf der Seite")

    # Microdata: Angebote innerhalb eines Product-Bereichs, ohne alte Preise
    for scope in p.micro:
        if scope["typ"].lower() != "offer" and scope["typ"].lower() != "aggregateoffer":
            continue
        props = scope["props"]
        betrag = schema_betrag(props.get("price") or props.get("lowprice"))
        if betrag is None:
            continue
        out["kandidaten"].append({"betrag": betrag, "versand": None, "waehrung": str(props.get("pricecurrency") or "EUR").upper(),
                                  "methode": "microdata", "art": "ab" if scope["typ"].lower() == "aggregateoffer" else "preis"})
        v = _verfuegbar(props.get("availability"))
        if v is not None and out["verfuegbar"] is None:
            out["verfuegbar"] = v
    for scope in p.micro:
        if scope["typ"].lower() == "product" and not out["ean"]:
            out["ean"] = _ean(scope["props"])

    # Meta-Angaben (Facebook/Pinterest-Produktdaten)
    for key, cur in (("product:price:amount", "product:price:currency"), ("og:price:amount", "og:price:currency")):
        if key in p.meta:
            betrag = schema_betrag(p.meta[key])
            if betrag is not None:
                out["kandidaten"].append({"betrag": betrag, "versand": None, "waehrung": (p.meta.get(cur) or "EUR").upper(),
                                          "methode": "meta", "art": "preis"})
                break
    if out["verfuegbar"] is None:
        out["verfuegbar"] = _verfuegbar(p.meta.get("product:availability") or p.meta.get("og:availability"))
    if not out["titel"]:
        out["titel"] = p.meta.get("og:title", "")[:300]

    # Seitenmuster: nur ein Hinweis
    gesehen = set()
    for teile in p.muster:
        text = " ".join("".join(teile).split())
        if not text or len(text) > 60:
            continue
        betrag = _text_betrag(text)
        if betrag and betrag not in gesehen:
            gesehen.add(betrag)
            out["kandidaten"].append({"betrag": betrag, "versand": None, "waehrung": "EUR", "methode": "muster", "art": "preis"})
        if len(gesehen) >= 5:
            break

    host = links.hauptdomain(url) if url else ""
    if _GH_HOST.match(host):
        _liste_ergaenzen(out, html or "", _Geizhals, _geizhals_angebot, varianten=not artikelnummer(url))
    elif _ID_HOST.match(host) and artikelnummer(url):
        _liste_ergaenzen(out, html or "", _Idealo, _idealo_angebot, varianten=_varianten(p.ld) > 1)
    if links.vergleichsseite(host):               # auch ohne Angebotsliste ist es ein „ab“-Preis, kein Shoppreis
        for k in out["kandidaten"]:
            if k["art"] == "preis":
                k["art"] = "ab"
    out["spuren"] = {"jsonld": sorted({t for raw in p.ld for t in _ld_typen(raw)})[:12], "ldbloecke": len(p.ld),
                     "microdata": sorted({s["typ"] for s in p.micro if s["typ"]})[:12],
                     "meta": sorted(k for k in p.meta if "price" in k)[:8], "muster": len(gesehen), "angebote": len(out["angebote"])}

    if out["verfuegbar"] is None:
        text = p.text()
        treffer = next((t for t in _NICHT_LIEFERBAR if t in text), None)
        if treffer:                     # nur ein Hinweis: der Text kann auch zu einem anderen Artikel gehören
            out["hinweise"].append(f"Seite enthält „{treffer}“")
    return out


def _ld_typen(raw):
    """Welche schema.org-Typen ein JSON-LD-Block enthält; „unlesbar“, wenn er kein JSON ist."""
    try:
        return {t for n in _knoten(json.loads(raw.strip().rstrip(";"), strict=False)) for t in _typ(n)}
    except ValueError:
        return {"unlesbar"}


def _varianten(blobs):
    """Wie viele Varianten eine ProductGroup im JSON-LD nennt (Idealo: Sammelseite für alle Farben und Größen)."""
    anzahl = 0
    for raw in blobs:
        try:
            for n in _knoten(json.loads(raw.strip().rstrip(";"), strict=False)):
                if "productgroup" in _typ(n):
                    anzahl = max(anzahl, len(_als_liste(n.get("hasVariant"))))
        except ValueError:
            continue
    return anzahl


def _liste_ergaenzen(out, html, leser, deuten, varianten):
    """Angebotsliste einer Vergleichsseite auswerten. Auf Sammelseiten gehören die Angebote zu verschiedenen Varianten:
    dort zählt sie nicht, und ein „ab“-Preis wird höchstens ein Vorschlag."""
    if varianten:
        out["unsicher"], out["ean"] = "Seite mit mehreren Varianten; besser die Adresse einer Variante nehmen", ""
        return
    gtins = set(_GTIN.findall(html))
    out["ean"] = out["ean"] or (_ean({"gtin": gtins.pop()}) if len(gtins) == 1 else "")
    out["angebote"] = _angebote(html, leser, deuten)
    if not out["angebote"]:
        out["hinweise"].append("keine Angebotsliste gefunden")
        return
    b = out["angebote"][0]
    out["kandidaten"].insert(0, {"betrag": b["betrag"], "versand": b["versand"], "waehrung": "EUR", "methode": "vergleich",
                                 "art": "angebot", "haendler": b["shop"]})
    out["kandidaten"] = [k for k in out["kandidaten"] if k["methode"] != "muster"]     # einzelne Beträge aus derselben Liste
    out["verfuegbar"] = b["lieferbar"]


RANG = {"vergleich": 4, "jsonld": 3, "microdata": 2, "meta": 2, "muster": 1}


def entscheiden(ergebnis, bevorzugt=None, zuletzt=None):
    """Welcher Preis gilt? Gibt (zustand, kandidat, grund) zurück:
      ("ok", k, "")        eindeutig und belegt
      ("pruefen", k, grund) es gibt einen Preis, aber ein Mensch sollte ihn bestätigen
      ("nichts", None, grund)
    bevorzugt: Methode, die bei einem früher bestätigten Preis gewann. zuletzt: letzter Betrag dieses Links."""
    eur = [k for k in ergebnis["kandidaten"] if k["waehrung"] == "EUR"]
    if not eur:
        fremd = {k["waehrung"] for k in ergebnis["kandidaten"]}
        if ergebnis.get("unsicher"):
            return "nichts", None, ergebnis["unsicher"]
        if fremd:
            return "nichts", None, f"nur Preise in {', '.join(sorted(fremd))}"
        if any(h.endswith("nicht eindeutig") for h in ergebnis["hinweise"]):
            return "nichts", None, "mehrere Produkte auf der Seite, keins eindeutig"
        return "nichts", None, "kein Preis gefunden"
    bester_rang = max(RANG[k["methode"]] for k in eur)
    oben = [k for k in eur if RANG[k["methode"]] == bester_rang]
    # Ein früher von Hand bestätigter Leser gilt als Anker: er entscheidet, solange er genau einen Preis findet
    wahl = [k for k in eur if bevorzugt and k["methode"] == bevorzugt] if bester_rang < RANG["vergleich"] else []
    if wahl:
        oben = wahl
    betraege = sorted({k["betrag"] for k in oben})
    k = min(oben, key=lambda x: (x["betrag"], x["versand"] is None))
    if ergebnis.get("unsicher") and not wahl:
        return "pruefen", k, ergebnis["unsicher"]
    if len(betraege) > 1:
        return "pruefen", k, f"{len(betraege)} verschiedene Preise auf der Seite"
    if not wahl:
        if bester_rang == 1:
            return "pruefen", k, "nur aus dem Seitenmuster gelesen"
        # Stimmen gut belegte Leser nicht überein, ist das ein Zeichen für ein falsch gelesenes Element
        andere = {x["betrag"] for x in eur if RANG[x["methode"]] >= 2 and x["methode"] != k["methode"]}
        if bester_rang < RANG["vergleich"] and andere and k["betrag"] not in andere:
            return "pruefen", k, "Leser sind sich nicht einig"
    if zuletzt and (k["betrag"] >= zuletzt * 3 or k["betrag"] * 3 <= zuletzt):
        return "pruefen", k, "weicht stark vom letzten Preis ab"
    return "ok", k, ""
