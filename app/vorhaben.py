"""Vorhaben, Links und Preise: lesen und ändern. Ohne Netz.

Begriffe (siehe README):
- Vorhaben: etwas, das du kaufen willst, auch ohne festes Produkt („neuer Staubsauger“).
- Link: eine Seite dazu (Shop, Preisvergleich, Test). Dieselbe Seite steht je Vorhaben nur einmal.
- Preis: ein beobachteter Preis in einem Shop an einem Tag, mit Versand, wenn bekannt.
- Bester Preis: je Shop zählt der jüngste Preis; davon der niedrigste Gesamtpreis (Preis + Versand). Versand
  unbekannt heißt: Gesamtpreis unsicher, nicht „0 €“.
"""
import datetime
import re
import urllib.parse

from . import db, geld, links

STATUS = {"eingang": "Eingang", "aktiv": "Aktiv", "spaeter": "Zurückgestellt", "gekauft": "Gekauft", "verworfen": "Verworfen"}
OFFEN = ("eingang", "aktiv", "spaeter")
PRIO = {1: "hoch", 2: "mittel", 3: "niedrig"}
VERALTET_TAGE = 30
MAX_TEXT = {"titel": 300, "kategorie": 80, "notiz": 5000, "shop": 80, "url": 2000}


def _text(body, key, required=False):
    v = body.get(key)
    v = "" if v is None else str(v).strip()
    if required and not v:
        raise ValueError(f"{key} fehlt")
    if len(v) > MAX_TEXT.get(key, 300):
        raise ValueError(f"{key} ist zu lang")
    return v


def _day(v, key):
    if v in (None, ""):
        return None
    try:
        return datetime.date.fromisoformat(str(v)).isoformat()
    except ValueError:
        raise ValueError(f"{key}: Datum als JJJJ-MM-TT") from None


def _id(body, key="id"):
    v = body.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
        raise ValueError(f"{key} fehlt")
    return v


def _today():
    return datetime.date.today().isoformat()


# ------------------------------------------------------------------ lesen

def _latest_per_shop(prices):
    """Jüngster Preis je Shop (bei gleichem Tag der zuletzt erfasste)."""
    best = {}
    for p in prices:
        k = p["shop"].casefold()
        if k not in best or (p["am"], p["id"]) > (best[k]["am"], best[k]["id"]):
            best[k] = p
    return list(best.values())


def bewertung(prices, ziel=None, heute=None):
    """Aktuelle Preise je Shop, der beste davon, Tiefstpreis und Zielvergleich. prices: Zeilen mit
    shop, betrag, versand, am, id, url."""
    heute = datetime.date.fromisoformat(heute or _today())
    aktuell = []
    for p in _latest_per_shop(prices):
        alter = (heute - datetime.date.fromisoformat(p["am"])).days
        aktuell.append({**p, "gesamt": p["betrag"] + (p["versand"] or 0), "versand_offen": p["versand"] is None,
                        "alter": alter, "veraltet": alter > VERALTET_TAGE, "nicht_lieferbar": p.get("lieferbar") == 0})
    aktuell.sort(key=lambda p: (p["nicht_lieferbar"], p["versand_offen"], p["gesamt"], p["shop"].casefold()))
    # Bester Preis: der günstigste lieferbare mit bekanntem Versand. Nur wenn kein Versand bekannt ist, der günstigste
    # ohne (≈). Ein Shop, der „nicht lieferbar“ meldet, zählt nicht.
    bester = aktuell[0] if aktuell and not aktuell[0]["nicht_lieferbar"] else None
    tief = min((p["betrag"] + (p["versand"] or 0) for p in prices), default=None)
    out = {"aktuell": aktuell, "bester": bester, "tief": tief, "ziel_erreicht": None, "abstand": None}
    if bester and ziel is not None:
        out["abstand"] = bester["gesamt"] - ziel
        out["ziel_erreicht"] = bester["gesamt"] <= ziel and not bester["versand_offen"]
    return out


def _row(r):
    return {k: r[k] for k in r.keys()}


def alle():
    """Alle Vorhaben mit Links und Preisbewertung, für die Liste (ein Abruf, die Oberfläche filtert und sortiert)."""
    con = db.connect()
    try:
        items = [_row(r) for r in con.execute("SELECT * FROM vorhaben ORDER BY id")]
        by_id = {v["id"]: v for v in items}
        for v in items:
            v["links"], v["_preise"] = [], []
        for r in con.execute("SELECT id, vorhaben, url, shop, titel FROM link ORDER BY id"):
            by_id[r["vorhaben"]]["links"].append(_row(r))
        for r in con.execute("SELECT id, vorhaben, shop, betrag, versand, url, am, quelle, lieferbar FROM preis"):
            by_id[r["vorhaben"]]["_preise"].append(_row(r))
        for v in items:
            v["vorschlaege"] = 0
        for r in con.execute("SELECT l.vorhaben, count(*) FROM pruefung p JOIN link l ON l.id = p.link "
                             "WHERE p.zustand = 'pruefen' AND p.betrag IS NOT NULL GROUP BY l.vorhaben"):
            by_id[r[0]]["vorschlaege"] = r[1]
    finally:
        con.close()
    heute = _today()
    for v in items:
        b = bewertung(v.pop("_preise"), v["ziel"], heute)
        v["preise"] = b["aktuell"]
        v["bester"], v["tief"], v["ziel_erreicht"], v["abstand"] = b["bester"], b["tief"], b["ziel_erreicht"], b["abstand"]
        v["faellig"] = bool(v["wieder"] and v["wieder"] <= heute and v["status"] in OFFEN)
    return items


def eins(vid):
    con = db.connect()
    try:
        r = con.execute("SELECT * FROM vorhaben WHERE id = ?", (vid,)).fetchone()
        if not r:
            raise LookupError("Vorhaben nicht gefunden")
        v = _row(r)
        v["links"] = [_row(x) for x in con.execute(
            "SELECT l.*, p.versuch AS p_versuch, p.erfolg AS p_erfolg, p.zustand AS p_zustand, p.grund AS p_grund, "
            "p.betrag AS p_betrag, p.versand AS p_versand, p.methode AS p_methode, p.art AS p_art, p.faellig AS p_faellig, "
            "p.verfuegbar AS p_verfuegbar, q.aus AS q_aus, q.ruhe_bis AS q_ruhe_bis "
            "FROM link l LEFT JOIN pruefung p ON p.link = l.id LEFT JOIN quelle q ON q.host = l.host "
            "WHERE l.vorhaben = ? ORDER BY l.id", (vid,))]
        verlauf = [_row(x) for x in con.execute("SELECT * FROM preis WHERE vorhaben = ? ORDER BY am DESC, id DESC", (vid,))]
        v["gleiche_ean"] = [_row(x) for x in con.execute(
            "SELECT id, titel FROM vorhaben WHERE ean = ? AND ean != '' AND id != ?", (v["ean"], vid))]
    finally:
        con.close()
    jetzt = db.now()
    for l in v["links"]:
        l["q_ruht"] = bool(l["q_aus"]) or bool(l["q_ruhe_bis"] and l["q_ruhe_bis"] > jetzt)
    b = bewertung(verlauf, v["ziel"])
    v.update(verlauf=verlauf, preise=b["aktuell"], bester=b["bester"], tief=b["tief"], ziel_erreicht=b["ziel_erreicht"], abstand=b["abstand"])
    return v


def kategorien():
    con = db.connect()
    try:
        return [r[0] for r in con.execute("SELECT DISTINCT kategorie FROM vorhaben WHERE kategorie != '' ORDER BY kategorie COLLATE NOCASE")]
    finally:
        con.close()


# ------------------------------------------------------------------ ändern

def _write(fn):
    with db.lock:
        con = db.connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            try:
                out = fn(con)
            except BaseException:
                con.execute("ROLLBACK")
                raise
            con.execute("COMMIT")
            return out
        finally:
            con.close()


def _felder(body, alt=None):
    alt = alt or {}
    get = lambda k: body[k] if k in body else alt.get(k)
    status = get("status") or "eingang"
    if status not in STATUS:
        raise ValueError("unbekannter Status")
    prio = get("prio") or 2
    if prio not in PRIO:
        raise ValueError("Priorität 1, 2 oder 3")
    menge = get("menge") or 1
    if not isinstance(menge, int) or isinstance(menge, bool) or not 1 <= menge <= 9999:
        raise ValueError("Menge 1 bis 9999")
    f = {
        "titel": _text({"titel": get("titel")}, "titel", required=True),
        "status": status, "prio": prio, "menge": menge,
        "kategorie": _text({"kategorie": get("kategorie")}, "kategorie"),
        "notiz": _text({"notiz": get("notiz")}, "notiz"),
        "ziel": geld.wert(body["ziel"]) if "ziel" in body else alt.get("ziel"),
        "wieder": _day(get("wieder"), "Wiedervorlage"),
        "bezahlt": geld.wert(body["bezahlt"]) if "bezahlt" in body else alt.get("bezahlt"),
        "gekauft_am": _day(get("gekauft_am"), "Kaufdatum"),
    }
    if f["status"] == "gekauft" and not f["gekauft_am"]:
        f["gekauft_am"] = _today()
    return f


def _add_link(con, vid, url, titel=""):
    pretty, key = links.clean(url)
    cur = con.execute("INSERT OR IGNORE INTO link (vorhaben, url, schluessel, shop, titel, angelegt, host) VALUES (?,?,?,?,?,?,?)",
                      (vid, pretty, key, links.shop(pretty), (titel or "")[:300], db.now(), links.hauptdomain(pretty)))
    return cur.rowcount == 1


def _add_price(con, vid, body):
    shop = _text(body, "shop")
    url = _text(body, "url")
    if url:
        url = links.clean(url)[0]
        shop = shop or links.shop(url)
    if not shop:
        raise ValueError("Shop fehlt")
    betrag = geld.wert(body.get("betrag"))
    if betrag is None:
        raise ValueError("Preis fehlt")
    versand = geld.wert(body.get("versand"))
    am = _day(body.get("am"), "Datum") or _today()
    if am > _today():
        raise ValueError("Datum liegt in der Zukunft")
    cur = con.execute("INSERT INTO preis (vorhaben, shop, betrag, versand, url, notiz, am, angelegt) VALUES (?,?,?,?,?,?,?,?)",
                      (vid, shop, betrag, versand, url, _text(body, "notiz"), am, db.now()))
    return cur.lastrowid


def speichern(body):
    """Neues Vorhaben (ohne id) oder Änderung. Mit „url“ kommt gleich ein Link dazu."""
    def run(con):
        if body.get("id"):
            vid = _id(body)
            r = con.execute("SELECT * FROM vorhaben WHERE id = ?", (vid,)).fetchone()
            if not r:
                raise LookupError("Vorhaben nicht gefunden")
            f = _felder(body, _row(r))
            con.execute(f"UPDATE vorhaben SET {', '.join(k + ' = ?' for k in f)}, geaendert = ? WHERE id = ?",
                        (*f.values(), db.now(), vid))
        else:
            f = _felder(body)
            t = db.now()
            vid = con.execute(f"INSERT INTO vorhaben ({', '.join(f)}, angelegt, geaendert) VALUES ({', '.join('?' * len(f))}, ?, ?)",
                              (*f.values(), t, t)).lastrowid
        if body.get("url"):
            _add_link(con, vid, body["url"])
        return vid
    return {"id": _write(run)}


def schnell(text):
    """Eine Zeile aus dem Feld oben: Adresse -> Vorhaben mit Link (Titel aus der Adresse), sonst Titel."""
    text = (text or "").strip()
    if not text:
        raise ValueError("Titel oder Adresse eingeben")
    m = re.search(r"https?://\S+", text)
    if m:
        url = m.group(0)
        titel = text.replace(url, "").strip(" -–|") or titel_aus_url(url)
        return speichern({"titel": titel, "url": url})
    return speichern({"titel": text})


def titel_aus_url(url):
    """Lesbarer Vorschlag aus dem Pfad („/Philips-Airfryer-XXL/dp/…“ -> „Philips Airfryer XXL“)."""
    pretty = links.clean(url)[0]          # prüft die Adresse; der Name steht aber oft nur im ungekürzten Pfad (Amazon)
    path = urllib.parse.urlsplit(url if "://" in url else "https://" + url).path
    parts = [p for p in urllib.parse.unquote(path).split("/") if p]
    words = max((p for p in parts if re.search(r"[A-Za-zÄÖÜäöü]{3}", p) and not re.fullmatch(r"[A-Z0-9]{10}", p)),
                key=lambda p: len(re.findall(r"[-_+]", p)), default="")
    words = re.sub(r"\.(html?|php|aspx?)$", "", words)
    words = re.sub(r"-a\d+$|[-_]?\d{6,}$", "", words)
    words = re.sub(r"^\d+_-?", "", words)                           # Idealo: „201234_-name“
    words = re.sub(r"[-_+]+", " ", words).strip()
    if words == words.lower():                                       # „airfryer xxl“ -> „Airfryer xxl“
        words = words[:1].upper() + words[1:]
    return words[:120] or f"Artikel bei {links.shop(pretty)}"


def loeschen(body):
    vid = _id(body)
    _write(lambda con: con.execute("DELETE FROM vorhaben WHERE id = ?", (vid,)))
    return {"ok": True}


def sammel(body):
    """Mehrere Vorhaben auf einmal: Status, Priorität oder Kategorie setzen, oder löschen."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids) or len(ids) > 5000:
        raise ValueError("Auswahl fehlt")
    aktion = body.get("aktion")
    ph = ", ".join("?" * len(ids))

    def run(con):
        if aktion == "loeschen":
            return con.execute(f"DELETE FROM vorhaben WHERE id IN ({ph})", ids).rowcount
        if aktion == "status":
            if body.get("wert") not in STATUS:
                raise ValueError("unbekannter Status")
            extra = ", gekauft_am = coalesce(gekauft_am, ?)" if body["wert"] == "gekauft" else ""
            args = [body["wert"]] + ([_today()] if extra else [])
            return con.execute(f"UPDATE vorhaben SET status = ?{extra}, geaendert = ? WHERE id IN ({ph})", (*args, db.now(), *ids)).rowcount
        if aktion == "prio":
            if body.get("wert") not in PRIO:
                raise ValueError("Priorität 1, 2 oder 3")
            return con.execute(f"UPDATE vorhaben SET prio = ?, geaendert = ? WHERE id IN ({ph})", (body["wert"], db.now(), *ids)).rowcount
        if aktion == "kategorie":
            wert = _text({"kategorie": body.get("wert")}, "kategorie")
            return con.execute(f"UPDATE vorhaben SET kategorie = ?, geaendert = ? WHERE id IN ({ph})", (wert, db.now(), *ids)).rowcount
        raise ValueError("unbekannte Aktion")
    return {"geaendert": _write(run)}


def link_neu(body):
    vid = _id(body, "vorhaben")
    added = _write(lambda con: _add_link(con, vid, _text(body, "url", required=True), _text(body, "titel")))
    return {"neu": added}


def link_weg(body):
    lid = _id(body)
    _write(lambda con: con.execute("DELETE FROM link WHERE id = ?", (lid,)))
    return {"ok": True}


def preis_neu(body):
    vid = _id(body, "vorhaben")
    return {"id": _write(lambda con: _add_price(con, vid, body))}


def preis_weg(body):
    pid = _id(body)
    _write(lambda con: con.execute("DELETE FROM preis WHERE id = ?", (pid,)))
    return {"ok": True}
