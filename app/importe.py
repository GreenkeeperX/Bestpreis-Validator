"""Einlesen: Text mit Adressen, Tabellen (CSV, aus Excel kopiert, .xlsx), Browser-Lesezeichen und das Lesezeichen
„Seite lesen“. Ohne Netz.

Ablauf: vorschau() zerlegt die Eingabe in Zeilen und sagt je Zeile, was passieren würde; uebernehmen() führt nur die
ausgewählten Zeilen aus. Neue Vorhaben landen im Eingang. Steht eine Adresse schon bei einem Vorhaben, entsteht kein
zweites; ein mitgelesener Preis kommt als neuer Preis zu diesem Vorhaben (so frischt erneutes Lesen einer Wunschliste
die Preise auf). Nichts wird still verworfen: abgelehnte Zeilen stehen mit Grund in der Vorschau.
"""
import base64
import csv
import html.parser
import io
import json
import re
import zipfile
from xml.etree import ElementTree

from . import db, geld, links, vorhaben

MAX_ZEILEN = 5000
MAX_BYTES = 5_000_000

# Spaltennamen, die eine Tabelle haben darf (klein geschrieben, ohne Leer- und Sonderzeichen)
SPALTEN = {
    "titel": ("titel", "title", "name", "artikel", "produkt", "product", "bezeichnung", "beschreibung", "was", "item"),
    "url": ("url", "link", "adresse", "href", "webseite", "website", "quelle"),
    "preis": ("preis", "price", "aktuellerpreis", "betrag", "kosten", "eur", "euro", "preiseur"),
    "ziel": ("ziel", "zielpreis", "wunschpreis", "maxpreis", "target", "targetprice", "limit"),
    "shop": ("shop", "haendler", "händler", "laden", "store", "anbieter"),
    "kategorie": ("kategorie", "category", "gruppe", "bereich", "ordner", "raum"),
    "notiz": ("notiz", "notizen", "note", "notes", "bemerkung", "kommentar", "anmerkung"),
    "tags": ("tags", "tag", "schlagwort", "schlagworte", "schlagwörter", "stichworte", "stichwörter", "label", "labels"),
    "menge": ("menge", "anzahl", "stueck", "stück", "qty", "quantity"),
}
_KEY = {alias: feld for feld, names in SPALTEN.items() for alias in names}
_URL = re.compile(r"https?://[^\s<>\"']+|(?<![\w@/.])(?:www\.)[^\s<>\"']+")


def _norm(name):
    return re.sub(r"[^a-zäöüß]", "", (name or "").lower())


# ------------------------------------------------------------------ Zerlegen

def aus_text(text):
    """Freier Text: jede Zeile ein Vorhaben. Eine Adresse in der Zeile wird der Link, der Rest der Titel."""
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        urls = _URL.findall(line)
        titel = _URL.sub(" ", line).strip(" \t-–|;,:")
        titel = re.sub(r"\s{2,}", " ", titel)
        if not urls:
            rows.append({"titel": titel})
        for u in urls:
            rows.append({"titel": titel, "url": u.rstrip(").,;")})
    return rows


def aus_tabelle(rows):
    """Zeilen einer Tabelle (Liste von Listen). Erste Zeile mit erkennbaren Spaltennamen ist der Kopf; ohne Kopf
    gilt: Spalte mit Adresse = Link, längster Text = Titel, erster Betrag = Preis."""
    rows = [[("" if c is None else str(c)).strip() for c in r] for r in rows if any(str(c or "").strip() for c in r)]
    if not rows:
        return []
    head = [_KEY.get(_norm(c)) for c in rows[0]]
    out = []
    if sum(1 for h in head if h) >= 1 and ("titel" in head or "url" in head):
        for r in rows[1:]:
            item = {}
            for h, c in zip(head, r):
                if h and c and h not in item:
                    item[h] = c
            if item:
                out.append(item)
        return out
    for r in rows:
        item = {}
        for c in r:
            if not c:
                continue
            if "url" not in item and _URL.fullmatch(c):
                item["url"] = c
            elif "preis" not in item and re.fullmatch(r"[\d.,\s]+\s*(€|EUR)?|€\s*[\d.,]+", c, re.I):
                item["preis"] = c
            elif len(c) > len(item.get("titel", "")):
                if item.get("titel"):
                    item.setdefault("notiz", item["titel"])
                item["titel"] = c
        if item:
            out.append(item)
    return out


def aus_csv(text):
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=";,\t|")
    except csv.Error:
        dialect = csv.excel_tab if "\t" in sample else csv.excel
    return aus_tabelle(list(csv.reader(io.StringIO(text), dialect)))


class _Bookmarks(html.parser.HTMLParser):
    """Lesezeichen-Export der Browser (Netscape-Format): Ordnername wird Kategorie."""

    def __init__(self):
        super().__init__()
        self.rows, self.folders, self._in, self._href, self._text, self._pending = [], [], None, None, "", None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h3":
            self._in, self._text = "h3", ""
        elif tag == "a":
            self._in, self._text, self._href = "a", "", a.get("href")
        elif tag == "dl":
            self.folders.append(self._pending or "")
            self._pending = None

    def handle_endtag(self, tag):
        if tag == "h3" and self._in == "h3":
            self._pending, self._in = self._text.strip(), None
        elif tag == "a" and self._in == "a":
            if self._href and self._href.startswith(("http://", "https://")):
                folder = next((f for f in reversed(self.folders) if f), "")
                self.rows.append({"titel": self._text.strip(), "url": self._href, "kategorie": folder})
            self._in = None
        elif tag == "dl" and self.folders:
            self.folders.pop()

    def handle_data(self, data):
        if self._in:
            self._text += data


def aus_lesezeichen(text):
    p = _Bookmarks()
    p.feed(text)
    return p.rows


def aus_xlsx(raw):
    """Erstes Tabellenblatt einer .xlsx-Datei, ohne Zusatzpaket: Texte, Zahlen, Formelergebnisse."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist()) > 50_000_000:
            raise ValueError("Tabelle zu groß")
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ElementTree.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        sheets = sorted(n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n))
        if not sheets:
            raise ValueError("Kein Tabellenblatt gefunden")
        first = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in sheets else sheets[0]
        root = ElementTree.fromstring(z.read(first))
    table = []
    for row in root.iter("{%s}row" % ns["m"]):
        cells = {}
        for c in row.findall("m:c", ns):
            col = re.match(r"[A-Z]+", c.get("r", "A")).group(0)
            idx = 0
            for ch in col:
                idx = idx * 26 + ord(ch) - 64
            t, v = c.get("t"), c.find("m:v", ns)
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
            elif v is not None:
                val = v.text or ""
                if re.fullmatch(r"-?\d+\.\d+(E-?\d+)?", val):     # Zahl: als Euro mit Komma, wie getippt
                    val = f"{float(val):.2f}".replace(".", ",")
            else:
                val = ""
            cells[idx] = val
        if cells:
            table.append([cells.get(i, "") for i in range(1, max(cells) + 1)])
    return aus_tabelle(table)


def aus_seite(data):
    """Ergebnis des Lesezeichens „Seite lesen“ (JSON): Liste von Artikeln mit Titel, Adresse, Preis, Shop."""
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Unbekanntes Format des Lesezeichens")
    rows = []
    for it in data["items"][:MAX_ZEILEN]:
        if not isinstance(it, dict):
            continue
        rows.append({k: str(it[k])[:2000] for k in ("titel", "url", "preis", "versand", "shop", "notiz") if it.get(k) not in (None, "")})
    return rows


def zerlegen(body):
    """Wählt den Leser nach Art oder Inhalt. body: {art?, text?, datei?: base64, name?}"""
    art = body.get("art") or "auto"
    if body.get("datei"):
        raw = base64.b64decode(body["datei"], validate=True)
        if len(raw) > MAX_BYTES:
            raise ValueError("Datei zu groß (höchstens 5 MB)")
        name = (body.get("name") or "").lower()
        if raw[:2] == b"PK" or name.endswith(".xlsx"):
            return "xlsx", aus_xlsx(raw)
        for enc in ("utf-8-sig", "cp1252"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
    else:
        text = body.get("text") or ""
        if len(text.encode("utf-8")) > MAX_BYTES:
            raise ValueError("Text zu groß (höchstens 5 MB)")
    stripped = text.lstrip()
    if art == "seite" or (art == "auto" and stripped.startswith("{")):
        try:
            return "seite", aus_seite(json.loads(text))
        except json.JSONDecodeError:
            if art == "seite":
                raise ValueError("Kein gültiges Ergebnis des Lesezeichens") from None
    if art == "lesezeichen" or (art == "auto" and re.search(r"<!DOCTYPE NETSCAPE-Bookmark|<DT><A\s", text[:5000], re.I)):
        return "lesezeichen", aus_lesezeichen(text)
    first = stripped.split("\n", 1)[0]
    if art == "tabelle" or (art == "auto" and ("\t" in first or (first.count(";") >= 1 and not _URL.search(first.split(";")[0])) or
                                               any(_KEY.get(_norm(c)) for c in re.split(r"[;,\t]", first)))):
        return "tabelle", aus_csv(text)
    return "text", aus_text(text)


# ------------------------------------------------------------------ Vorschau und Übernahme

def _pruefen(row):
    """Werte einer Zeile in Form bringen; Fehler als Text statt Ausnahme (die Vorschau zeigt sie)."""
    item, fehler = {}, []
    url = row.get("url")
    if url:
        try:
            item["url"], item["schluessel"] = links.clean(url)
        except ValueError as e:
            fehler.append(str(e))
    titel = (row.get("titel") or "").strip()
    if not titel and item.get("url"):
        titel = vorhaben.titel_aus_url(item["url"])
    item["titel"] = titel[:300]
    if not item["titel"]:
        fehler.append("Kein Titel und keine Adresse")
    for k in ("preis", "versand", "ziel"):
        if row.get(k) not in (None, ""):
            try:
                item[k] = geld.wert(row[k]) if isinstance(row[k], int) else geld.cents(row[k])
            except ValueError as e:
                fehler.append(str(e))
    if row.get("menge"):
        item["menge"] = max(1, min(9999, int(re.sub(r"\D", "", str(row["menge"]))[:4] or 1)))
    item["shop"] = (row.get("shop") or (links.shop(item["url"]) if item.get("url") else ""))[:80]
    item["kategorie"] = (row.get("kategorie") or "")[:80]
    item["notiz"] = (row.get("notiz") or "")[:5000]
    try:
        item["tags"] = vorhaben.tags_liste(row.get("tags"))
    except ValueError as e:
        fehler.append(str(e))
    if item.get("preis") is not None and not item["shop"]:
        fehler.append("Preis ohne Shop oder Adresse")
    return item, fehler


def _herkunft(body, art, rows):
    """Vorschlag für die Herkunft; in der Vorschau änderbar."""
    if body.get("datei") and body.get("name"):
        return str(body["name"])[:vorhaben.MAX_TEXT["herkunft"]]
    if art == "seite":
        shop = next((r["shop"] for r in rows if r.get("shop")), "") or next((links.shop(r["url"]) for r in rows if r.get("url")), "")
        return f"Seite lesen: {shop}"[:vorhaben.MAX_TEXT["herkunft"]] if shop else "Seite lesen"
    return {"text": "Text", "tabelle": "Tabelle", "lesezeichen": "Browser-Lesezeichen"}.get(art, art)


def vorschau(body):
    art, rows = zerlegen(body)
    if len(rows) > MAX_ZEILEN:
        raise ValueError(f"Zu viele Zeilen ({len(rows)}), höchstens {MAX_ZEILEN} auf einmal")
    con = db.connect()
    try:
        known = {}
        for r in con.execute("SELECT l.schluessel, v.id, v.titel, v.status FROM link l JOIN vorhaben v ON v.id = l.vorhaben"):
            known.setdefault(r[0], {"id": r[1], "titel": r[2], "status": r[3]})
    finally:
        con.close()
    out, seen = [], {}
    for n, row in enumerate(rows):
        item, fehler = _pruefen(row)
        item["nr"] = n
        key = item.get("schluessel")
        if fehler:
            item["aktion"], item["grund"] = "fehler", "; ".join(fehler)
        elif key and key in seen:
            item["aktion"], item["grund"] = "doppelt", f"wie Zeile {seen[key] + 1}"
        elif key and key in known:
            item["vorhanden"] = known[key]
            item["aktion"] = "preis" if item.get("preis") is not None else "vorhanden"
        else:
            item["aktion"] = "neu"
        if key and key not in seen:
            seen[key] = n
        out.append(item)
    zahl = {a: sum(1 for i in out if i["aktion"] == a) for a in ("neu", "preis", "vorhanden", "doppelt", "fehler")}
    return {"art": art, "zeilen": out, "zahl": zahl, "herkunft": _herkunft(body, art, rows)}


def uebernehmen(body):
    """body: {zeilen: [...] aus der Vorschau, nur die ausgewählten, herkunft?}. Prüft jede Zeile erneut."""
    zeilen = body.get("zeilen")
    if not isinstance(zeilen, list) or len(zeilen) > MAX_ZEILEN:
        raise ValueError("Keine Zeilen")
    herkunft = vorhaben._text(body, "herkunft")
    ergebnis = {"neu": 0, "preis": 0, "uebersprungen": 0}
    with db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                for z in zeilen:
                    if not isinstance(z, dict):
                        raise ValueError("Zeile im falschen Format")
                    item, fehler = _pruefen({k: v for k, v in z.items()
                                             if k in ("titel", "url", "preis", "versand", "ziel", "shop", "kategorie", "notiz", "menge", "tags")})
                    if fehler:
                        ergebnis["uebersprungen"] += 1
                        continue
                    hit = con.execute("SELECT vorhaben FROM link WHERE schluessel = ? ORDER BY id LIMIT 1", (item.get("schluessel", ""),)).fetchone()
                    if hit:
                        if item.get("preis") is not None and _neuer_preis(con, hit[0], item):
                            vorhaben._add_price(con, hit[0], {"shop": item["shop"], "betrag": item["preis"], "versand": item.get("versand"), "url": item["url"]}, regel=True)
                            ergebnis["preis"] += 1
                        else:
                            ergebnis["uebersprungen"] += 1
                        continue
                    t = db.now()
                    vid = con.execute("INSERT INTO vorhaben (titel, status, prio, kategorie, notiz, ziel, menge, tags, herkunft, angelegt, geaendert) "
                                      "VALUES (?, 'eingang', 2, ?, ?, ?, ?, ?, ?, ?, ?)",
                                      (item["titel"], item["kategorie"], item["notiz"], item.get("ziel"), item.get("menge", 1),
                                       vorhaben._tags_text(con, item["tags"]), herkunft, t, t)).lastrowid
                    if item.get("url"):
                        vorhaben._add_link(con, vid, item["url"], item["titel"])
                    if item.get("preis") is not None:
                        vorhaben._add_price(con, vid, {"shop": item["shop"], "betrag": item["preis"], "versand": item.get("versand"), "url": item.get("url", "")}, regel=True)
                    ergebnis["neu"] += 1
                vorhaben.wecker_abgleichen(con)
            except BaseException:
                if con.in_transaction:          # bei voller Platte hat SQLite schon selbst zurückgerollt
                    con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")
        finally:
            con.close()
    return ergebnis


def _neuer_preis(con, vid, item):
    """Gleicher Shop, gleicher Tag, gleicher Betrag schon erfasst? Dann nicht doppelt."""
    return not con.execute("SELECT 1 FROM preis WHERE vorhaben = ? AND shop = ? AND am = ? AND betrag = ?",
                           (vid, item["shop"], vorhaben._today(), item["preis"])).fetchone()
