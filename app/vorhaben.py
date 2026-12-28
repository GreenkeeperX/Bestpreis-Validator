"""Vorhaben, Links und Preise: lesen und ändern. Ohne Netz.

Begriffe (siehe README):
- Vorhaben: etwas, das du kaufen willst, auch ohne festes Produkt („neuer Staubsauger“).
- Link: eine Seite dazu (Shop, Preisvergleich, Test). Dieselbe Seite steht je Vorhaben nur einmal.
- Preis: ein beobachteter Preis in einem Shop an einem Tag, mit Versand, wenn bekannt.
- Bester Preis: je Shop zählt der jüngste Preis; davon der niedrigste Gesamtpreis (Preis + Versand). Versand
  unbekannt heißt: Gesamtpreis unsicher, nicht „0 €“. Neuware geht vor Gebrauchtem und B-Ware.
"""
import datetime
import re
import urllib.parse

from . import db, geld, links, rueckgaengig

STATUS = {"eingang": "Eingang", "aktiv": "Aktiv", "spaeter": "Zurückgestellt", "gekauft": "Gekauft", "verworfen": "Verworfen"}
OFFEN = ("eingang", "aktiv", "spaeter")
PRIO = {1: "hoch", 2: "mittel", 3: "niedrig"}
ZUSTAND = {"neu": "Neu", "gebraucht": "Gebraucht", "bware": "B-Ware"}
VERALTET_TAGE = 30
PRUEF_TAGE = 30                      # Vorgabe: so lange nicht angesehen, dann „Zu prüfen“
MAX_TAGS, MAX_TAG = 20, 40
MAX_TEXT = {"herkunft": 120, "titel": 300, "kategorie": 80, "notiz": 5000, "shop": 80, "url": 2000}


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


def tags_liste(v):
    """„Umzug, #Bad“ oder Liste -> ["Umzug", "Bad"]; ohne Doppelte (Groß und klein gilt gleich)."""
    if isinstance(v, list):
        v = ",".join(str(x) for x in v)
    out = {}
    for t in re.split(r"[,;\n]", str(v or "")):
        t = re.sub(r"\s+", " ", t).strip().lstrip("#").strip()
        if len(t) > MAX_TAG:
            raise ValueError(f"Tag ist zu lang (höchstens {MAX_TAG} Zeichen): {t[:MAX_TAG]} …")
        if t:
            out.setdefault(t.casefold(), t)
    if len(out) > MAX_TAGS:
        raise ValueError(f"Höchstens {MAX_TAGS} Tags je Vorhaben")
    return list(out.values())


def _tags_text(con, tags):
    """Für die Datenbank; ein Tag, den es schon gibt, behält seine Schreibweise."""
    if not tags:
        return ""
    bekannt = {}
    for r in con.execute("SELECT DISTINCT tags FROM vorhaben WHERE tags != '' ORDER BY id"):
        for t in tags_liste(r[0]):
            bekannt.setdefault(t.casefold(), t)
    return ", ".join(bekannt.get(t.casefold(), t) for t in tags)


# ------------------------------------------------------------------ lesen

def _latest_per_shop(prices):
    """Jüngster Preis je Shop und Zustand (bei gleichem Tag der zuletzt erfasste)."""
    best = {}
    for p in prices:
        k = (p["shop"].casefold(), p.get("zustand") or "neu")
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
                        "alter": alter, "veraltet": alter > VERALTET_TAGE, "nicht_lieferbar": p.get("lieferbar") == 0,
                        "zustand": p.get("zustand") or "neu"})
    aktuell.sort(key=lambda p: (p["nicht_lieferbar"], p["zustand"] != "neu", p["versand_offen"], p["gesamt"], p["shop"].casefold()))
    # Bester Preis: der günstigste lieferbare mit bekanntem Versand. Nur wenn kein Versand bekannt ist, der günstigste
    # ohne (≈). Ein Shop, der „nicht lieferbar“ meldet, zählt nicht. Gebrauchtes und B-Ware nur, wenn es keinen
    # Neupreis gibt; auch das Tief vergleicht dann nur Neuware.
    bester = aktuell[0] if aktuell and not aktuell[0]["nicht_lieferbar"] else None
    neuware = [p for p in prices if (p.get("zustand") or "neu") == "neu"]
    tief = min((p["betrag"] + (p["versand"] or 0) for p in neuware or prices), default=None)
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
        for r in con.execute("SELECT id, vorhaben, shop, betrag, versand, url, am, quelle, lieferbar, zustand FROM preis"):
            by_id[r["vorhaben"]]["_preise"].append(_row(r))
        for v in items:
            v["vorschlaege"] = 0
        for r in con.execute("SELECT l.vorhaben, count(*) FROM pruefung p JOIN link l ON l.id = p.link "
                             "WHERE p.zustand = 'pruefen' AND p.betrag IS NOT NULL GROUP BY l.vorhaben"):
            by_id[r[0]]["vorschlaege"] = r[1]
        frist = _pruef_tage(con)
    finally:
        con.close()
    heute = _today()
    for v in items:
        b = bewertung(v.pop("_preise"), v["ziel"], heute)
        v["preise"] = b["aktuell"]
        v["bester"], v["tief"], v["ziel_erreicht"], v["abstand"] = b["bester"], b["tief"], b["ziel_erreicht"], b["abstand"]
        v["faellig"] = bool(v["wieder"] and v["wieder"] <= heute and v["status"] in OFFEN)
        v["tags"] = tags_liste(v["tags"])
        v["pruefen"] = _pruefgruende(v, frist)
    return items


def _pruefgruende(v, frist):
    """Warum ein Vorhaben unter „Zu prüfen“ steht: eingang, faellig, vorschlag, lange (nicht angesehen)."""
    if v["status"] not in OFFEN:
        return []
    zuletzt = datetime.datetime.fromisoformat(max(v["angesehen"] or "", v["geaendert"]))
    ruhig = (datetime.datetime.now(datetime.timezone.utc) - zuletzt).days
    gruende = [g for g, ja in (("eingang", v["status"] == "eingang"), ("faellig", v["faellig"]), ("vorschlag", v["vorschlaege"] > 0)) if ja]
    # Wer eine Wiedervorlage in der Zukunft hat, ist schon eingeplant
    if frist and ruhig >= frist and v["status"] != "eingang" and not v["wieder"]:
        gruende.append("lange")
    return gruende


def _pruef_tage(con):
    r = con.execute("SELECT wert FROM einstellung WHERE schluessel = 'pruef_tage'").fetchone()
    return int(r[0]) if r else PRUEF_TAGE


def pruef_tage():
    con = db.connect()
    try:
        return _pruef_tage(con)
    finally:
        con.close()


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
    v["tags"] = tags_liste(v["tags"])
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
        "tags": tags_liste(get("tags")),
    }
    if f["status"] == "gekauft" and not f["gekauft_am"]:
        f["gekauft_am"] = _today()
    return f


def _add_link(con, vid, url, titel=""):
    pretty, key = links.clean(url)
    cur = con.execute("INSERT OR IGNORE INTO link (vorhaben, url, schluessel, shop, titel, angelegt, host) VALUES (?,?,?,?,?,?,?)",
                      (vid, pretty, key, links.shop(pretty), (titel or "")[:300], db.now(), links.hauptdomain(pretty)))
    return cur.rowcount == 1


def _preis_felder(body):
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
    zustand = body.get("zustand") or "neu"
    if zustand not in ZUSTAND:
        raise ValueError("unbekannter Zustand")
    return {"shop": shop, "betrag": betrag, "versand": versand, "url": url, "notiz": _text(body, "notiz"), "am": am, "zustand": zustand}


def _add_price(con, vid, body):
    f = _preis_felder(body)
    return con.execute(f"INSERT INTO preis (vorhaben, {', '.join(f)}, angelegt) VALUES (?, {', '.join('?' * len(f))}, ?)",
                       (vid, *f.values(), db.now())).lastrowid


def speichern(body):
    """Neues Vorhaben (ohne id) oder Änderung. Mit „url“ kommt gleich ein Link dazu."""
    def run(con):
        if body.get("id"):
            vid = _id(body)
            r = con.execute("SELECT * FROM vorhaben WHERE id = ?", (vid,)).fetchone()
            if not r:
                raise LookupError("Vorhaben nicht gefunden")
            alt = _row(r)
            f = _felder(body, alt)
            f["tags"] = _tags_text(con, f["tags"])
            con.execute(f"UPDATE vorhaben SET {', '.join(k + ' = ?' for k in f)}, geaendert = ? WHERE id = ?",
                        (*f.values(), db.now(), vid))
        else:
            alt = None
            f = _felder(body)
            f["tags"] = _tags_text(con, f["tags"])
            t = db.now()
            vid = con.execute(f"INSERT INTO vorhaben ({', '.join(f)}, angelegt, geaendert) VALUES ({', '.join('?' * len(f))}, ?, ?)",
                              (*f.values(), t, t)).lastrowid
        if body.get("url"):
            _add_link(con, vid, body["url"])
        return vid, rueckgaengig.unterschied("vorhaben", [alt], rueckgaengig.zeilen(con, "vorhaben", "id", [vid])) if alt else []
    vid, aendern = _write(run)
    return {"id": vid, "zurueck": rueckgaengig.merken(aendern)}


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


def _mit_anhang(con, ids):
    """Alles, was mit diesen Vorhaben gelöscht wird, für „Rückgängig“."""
    lnk = rueckgaengig.zeilen(con, "link", "vorhaben", ids)
    return {"vorhaben": rueckgaengig.zeilen(con, "vorhaben", "id", ids), "link": lnk,
            "preis": rueckgaengig.zeilen(con, "preis", "vorhaben", ids),
            "pruefung": rueckgaengig.zeilen(con, "pruefung", "link", [l["id"] for l in lnk])}


def loeschen(body):
    vid = _id(body)

    def run(con):
        weg = _mit_anhang(con, [vid])
        con.execute("DELETE FROM vorhaben WHERE id = ?", (vid,))
        return weg
    return {"ok": True, "zurueck": rueckgaengig.merken(geloescht=_write(run))}


def zurueck(body):
    """Die Aktion zu dieser Marke zurücknehmen (einmal)."""
    marke = str(body.get("marke") or "")
    eintrag = rueckgaengig.holen(marke)
    n = _write(lambda con: rueckgaengig.anwenden(con, eintrag))
    rueckgaengig.vergessen(marke)
    if not n:
        raise ValueError("Inzwischen wieder geändert, nichts zurückgenommen")
    return {"zurueckgenommen": n}


def gesehen(body):
    """Vorhaben wurde geöffnet oder abgehakt: zählt für „lange nicht angesehen“, ist aber keine Änderung."""
    vid = _id(body)
    _write(lambda con: con.execute("UPDATE vorhaben SET angesehen = ? WHERE id = ?", (db.now(), vid)))
    return {"ok": True}


def pruef_tage_setzen(body):
    tage = body.get("tage")
    if not isinstance(tage, int) or isinstance(tage, bool) or not 0 <= tage <= 3650:
        raise ValueError("Tage von 0 (aus) bis 3650")
    _write(lambda con: con.execute("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES ('pruef_tage', ?)", (str(tage),)))
    return {"tage": tage}


def sammel(body):
    """Mehrere Vorhaben auf einmal: Status, Priorität oder Kategorie setzen, Tags dazu oder weg, oder löschen."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids) or len(ids) > 5000:
        raise ValueError("Auswahl fehlt")
    aktion = body.get("aktion")
    ph = ", ".join("?" * len(ids))

    def setzen(con):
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
        if aktion in ("tag_dazu", "tag_weg"):
            tags = tags_liste(body.get("wert"))
            if not tags:
                raise ValueError("Tag fehlt")
            weg = {t.casefold() for t in tags}
            n = 0
            for r in con.execute(f"SELECT id, tags FROM vorhaben WHERE id IN ({ph})", ids).fetchall():
                alt = tags_liste(r["tags"])
                neu = tags_liste(alt + tags) if aktion == "tag_dazu" else [t for t in alt if t.casefold() not in weg]
                if neu != alt:
                    con.execute("UPDATE vorhaben SET tags = ?, geaendert = ? WHERE id = ?", (_tags_text(con, neu), db.now(), r["id"]))
                    n += 1
            return n
        raise ValueError("unbekannte Aktion")

    def run(con):
        weg = _mit_anhang(con, ids) if aktion == "loeschen" else None
        vorher = [] if weg else rueckgaengig.zeilen(con, "vorhaben", "id", ids)
        n = setzen(con)
        return n, rueckgaengig.unterschied("vorhaben", vorher, [] if weg else rueckgaengig.zeilen(con, "vorhaben", "id", ids)), weg
    n, aendern, weg = _write(run)
    return {"geaendert": n, "zurueck": rueckgaengig.merken(aendern, weg)}


def link_neu(body):
    vid = _id(body, "vorhaben")
    added = _write(lambda con: _add_link(con, vid, _text(body, "url", required=True), _text(body, "titel")))
    return {"neu": added}


def link_weg(body):
    lid = _id(body)

    def run(con):
        weg = {"link": rueckgaengig.zeilen(con, "link", "id", [lid]), "pruefung": rueckgaengig.zeilen(con, "pruefung", "link", [lid])}
        con.execute("DELETE FROM link WHERE id = ?", (lid,))
        return weg
    return {"ok": True, "zurueck": rueckgaengig.merken(geloescht=_write(run))}


def preis_neu(body):
    vid = _id(body, "vorhaben")
    return {"id": _write(lambda con: _add_price(con, vid, body))}


def preis_aendern(body):
    """Einen erfassten Preis berichtigen; fehlende Felder bleiben. Ein automatischer Preis mit neuem Betrag, Versand, Shop
    oder Datum gilt danach als von Hand erfasst, damit der nächste Abruf die Berichtigung nicht überschreibt."""
    pid = _id(body)

    def run(con):
        vorher = rueckgaengig.zeilen(con, "preis", "id", [pid])
        if not vorher:
            raise LookupError("Preis nicht gefunden")
        alt = vorher[0]
        f = _preis_felder({**alt, **{k: body[k] for k in ("shop", "betrag", "versand", "url", "notiz", "am", "zustand") if k in body}})
        lnk = []
        if alt["quelle"] == "abruf":
            if any(f[k] != alt[k] for k in ("shop", "betrag", "versand", "am")):
                f.update(quelle="", methode="")
                if f["notiz"] == alt["notiz"]:
                    f["notiz"] = "abgerufen, von Hand berichtigt"
            if f["zustand"] != alt["zustand"]:       # die Seite verkauft Gebrauchtes: gilt auch für die nächsten Abrufe
                lnk = [r for r in rueckgaengig.zeilen(con, "link", "vorhaben", [alt["vorhaben"]]) if r["url"] == alt["url"]]
                con.executemany("UPDATE link SET zustand = ? WHERE id = ?", [(f["zustand"], l["id"]) for l in lnk])
        con.execute(f"UPDATE preis SET {', '.join(k + ' = ?' for k in f)} WHERE id = ?", (*f.values(), pid))
        return (rueckgaengig.unterschied("preis", vorher, rueckgaengig.zeilen(con, "preis", "id", [pid]))
                + rueckgaengig.unterschied("link", lnk, rueckgaengig.zeilen(con, "link", "id", [l["id"] for l in lnk])))
    return {"id": pid, "zurueck": rueckgaengig.merken(_write(run))}


def preis_weg(body):
    pid = _id(body)

    def run(con):
        weg = {"preis": rueckgaengig.zeilen(con, "preis", "id", [pid])}
        con.execute("DELETE FROM preis WHERE id = ?", (pid,))
        return weg
    return {"ok": True, "zurueck": rueckgaengig.merken(geloescht=_write(run))}


def wiederherstellen(body):
    davor = db.wiederherstellen(str(body.get("name") or ""))
    rueckgaengig.vergessen()                 # die Marken gehören zum alten Stand
    return {"ok": True, "davor": davor}
