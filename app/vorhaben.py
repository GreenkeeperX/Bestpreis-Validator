"""Vorhaben, Links und Preise: lesen und ändern. Ohne Netz.

Begriffe (siehe README):
- Vorhaben: etwas, das du kaufen willst, auch ohne festes Produkt („neuer Staubsauger“).
- Link: eine Seite dazu (Shop, Preisvergleich, Test). Dieselbe Seite steht je Vorhaben nur einmal.
- Preis: ein beobachteter Preis in einem Shop an einem Tag, mit Versand, wenn bekannt.
- Bester Preis: je Shop zählt der jüngste Preis; davon der niedrigste Gesamtpreis (Preis + Versand). Versand
  unbekannt heißt: Gesamtpreis unsicher, nicht „0 €“. Neuware geht vor Gebrauchtem und B-Ware.
- Alternative: ein Produkt, das für das Vorhaben infrage kommt, mit eigenen Links und Preisen. Das Vorhaben zählt einmal,
  mit dem besten Preis aller Alternativen, die zählen (nicht ausgeschieden sind).
- Kauf: Tag, Menge, bezahlter Gesamtbetrag und Cashback. Ein Vorhaben kann in mehreren Käufen erledigt werden.
- Preiswecker: klingelt, wenn der beste Preis das Ziel erreicht, bis du ihn abhakst. Danach erst wieder bei einem
  noch günstigeren Preis oder wenn der Preis zwischendurch über dem Ziel lag.
"""
import datetime
import itertools
import json
import re
import urllib.parse

from . import db, geld, links, rueckgaengig

STATUS = {"eingang": "Eingang", "aktiv": "Aktiv", "spaeter": "Zurückgestellt", "gekauft": "Gekauft", "verworfen": "Verworfen"}
OFFEN = ("eingang", "aktiv", "spaeter")
PRIO = {1: "hoch", 2: "mittel", 3: "niedrig"}
ZUSTAND = {"neu": "Neu", "gebraucht": "Gebraucht", "bware": "B-Ware"}
VERALTET_TAGE = 30
TIEF_TAGE = 90
PRUEF_TAGE = 30                      # Vorgabe: so lange nicht angesehen, dann „Zu prüfen“
MAX_TAGS, MAX_TAG = 20, 40
MAX_TEXT = {"herkunft": 120, "titel": 300, "kategorie": 80, "name": 120, "artikel": 120, "notiz": 5000, "shop": 80, "url": 2000}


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


def _monat(v):
    if v in (None, ""):
        return None
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", str(v)):
        raise ValueError("Kaufmonat als JJJJ-MM")
    return str(v)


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

def _reihe(p):
    """Preise derselben Reihe lösen einander ab."""
    return p.get("alternative"), p["shop"].casefold(), p.get("zustand") or "neu"


def _latest_per_shop(prices):
    """Jüngster Preis je Alternative, Shop und Zustand (bei gleichem Tag der zuletzt erfasste)."""
    best = {}
    for p in prices:
        k = _reihe(p)
        if k not in best or (p["am"], p["id"]) > (best[k]["am"], best[k]["id"]):
            best[k] = p
    return list(best.values())


def _gesamt(p):
    return p["betrag"] + (p["versand"] or 0)


def _verlauf(prices, heute):
    """Wie sich der beste Preis entwickelt hat: „linie“ mit einem Punkt je Änderung, der Preis bei Aufnahme (start),
    das Tief insgesamt und das der letzten TIEF_TAGE. Es gelten die Regeln des besten Preises: nur Neuware, wenn es
    welche gibt, ohne „nicht lieferbar“, und ohne Versand (offen) nur, wenn er nirgends bekannt ist."""
    prices = [p for p in prices if (p.get("zustand") or "neu") == "neu"] or prices
    stand, punkte = {}, []
    for am, gruppe in itertools.groupby(sorted(prices, key=lambda p: (p["am"], p["id"])), key=lambda p: p["am"]):
        for p in gruppe:
            stand[_reihe(p)] = p
        frei = [p for p in stand.values() if p.get("lieferbar") != 0]
        if frei:
            p = min(frei, key=lambda p: (p["versand"] is None, _gesamt(p)))
            punkte.append({"am": am, "gesamt": _gesamt(p), "shop": p["shop"], "offen": p["versand"] is None})
    punkte = [p for p in punkte if not p["offen"]] or punkte
    linie = [p for i, p in enumerate(punkte) if not i or p["gesamt"] != punkte[i - 1]["gesamt"]]

    def tief(ab):
        gesehen = [p for p in prices if p.get("lieferbar") != 0 and p["am"] >= ab]
        gesehen = [p for p in gesehen if p["versand"] is not None] or gesehen
        if not gesehen:
            return None
        n = min(_gesamt(p) for p in gesehen)
        p = max((p for p in gesehen if _gesamt(p) == n), key=lambda p: (p["am"], p["id"]))
        return {"am": p["am"], "gesamt": n, "shop": p["shop"], "offen": p["versand"] is None}
    insgesamt = tief("")
    return {"start": punkte[0] if punkte else None, "linie": linie, "tief": insgesamt["gesamt"] if insgesamt else None,
            "tief_am": insgesamt and insgesamt["am"], "tief90": tief((heute - datetime.timedelta(days=TIEF_TAGE)).isoformat())}


def _fenster(linie, ab):
    """Die Linie ab diesem Tag; was davor galt, beginnt am ersten Tag des Fensters."""
    davor = [p for p in linie if p["am"] <= ab]
    return ([{**davor[-1], "am": ab}] if davor else []) + [p for p in linie if p["am"] > ab]


def bewertung(prices, ziel=None, heute=None):
    """Aktuelle Preise je Shop, der beste davon, Verlauf und Zielvergleich. prices: Zeilen mit
    shop, betrag, versand, am, id, url."""
    heute = datetime.date.fromisoformat(heute or _today())
    aktuell = []
    for p in _latest_per_shop(prices):
        alter = (heute - datetime.date.fromisoformat(p["am"])).days
        aktuell.append({**p, "gesamt": _gesamt(p), "versand_offen": p["versand"] is None,
                        "alter": alter, "veraltet": alter > VERALTET_TAGE, "nicht_lieferbar": p.get("lieferbar") == 0,
                        "zustand": p.get("zustand") or "neu"})
    aktuell.sort(key=lambda p: (p["nicht_lieferbar"], p["zustand"] != "neu", p["versand_offen"], p["gesamt"], p["shop"].casefold()))
    # Bester Preis: der günstigste lieferbare mit bekanntem Versand. Nur wenn kein Versand bekannt ist, der günstigste
    # ohne (≈). Ein Shop, der „nicht lieferbar“ meldet, zählt nicht. Gebrauchtes und B-Ware nur, wenn es keinen
    # Neupreis gibt.
    bester = aktuell[0] if aktuell and not aktuell[0]["nicht_lieferbar"] else None
    out = {"aktuell": aktuell, "bester": bester, **_verlauf(prices, heute), "ziel_erreicht": None, "abstand": None}
    if bester and ziel is not None:
        out["abstand"] = bester["gesamt"] - ziel
        out["ziel_erreicht"] = bester["gesamt"] <= ziel and not bester["versand_offen"]
    return out


def _klingelt(v, b):
    """Preiswecker: Ziel erreicht, Preis nicht veraltet und noch nicht (oder nur zu einem höheren Preis) abgehakt."""
    return bool(v["status"] in OFFEN and b["ziel_erreicht"] and not b["bester"]["veraltet"]
                and (v["wecker"] is None or b["bester"]["gesamt"] < v["wecker"]))


def _preise(con, vid):
    """Alle Preise, die zählen: ohne die ausgeschiedener Alternativen."""
    return [_row(p) for p in con.execute("SELECT p.* FROM preis p LEFT JOIN alternative a ON a.id = p.alternative "
                                         "WHERE p.vorhaben = ? AND coalesce(a.zaehlt, 1) = 1", (vid,))]


def _kaufstand(v, kaeufe):
    """Käufe zusammengefasst. bezahlt und cashback sind die Summen der bekannten Beträge (None: keiner bekannt),
    betrag_offen zählt die Käufe ohne Betrag."""
    summe = lambda k: sum(x[k] for x in kaeufe if x[k] is not None) if any(x[k] is not None for x in kaeufe) else None
    gekauft = sum(k["menge"] for k in kaeufe)
    v.update(kaeufe=kaeufe, gekauft=gekauft, rest=max(0, v["menge"] - gekauft), bezahlt=summe("betrag"), cashback=summe("cashback"),
             betrag_offen=sum(1 for k in kaeufe if k["betrag"] is None), gekauft_am=max((k["am"] for k in kaeufe), default=None))


def wecker_abgleichen(con):
    """Abgehakte Wecker wieder scharf stellen, wenn das Ziel nicht mehr erreicht ist. Läuft am Ende jeder Änderung."""
    for r in con.execute("SELECT id, ziel FROM vorhaben WHERE wecker IS NOT NULL").fetchall():
        if not bewertung(_preise(con, r["id"]), r["ziel"])["ziel_erreicht"]:
            con.execute("UPDATE vorhaben SET wecker = NULL WHERE id = ?", (r["id"],))


def _row(r):
    return {k: r[k] for k in r.keys()}


WERTE = ("bester", "tief", "tief_am", "tief90", "start", "ziel_erreicht", "abstand")      # aus bewertung, für Liste und Einzelheiten


def alle():
    """Alle Vorhaben mit Links und Preisbewertung, für die Liste (ein Abruf, die Oberfläche filtert und sortiert)."""
    con = db.connect()
    try:
        items = [_row(r) for r in con.execute("SELECT * FROM vorhaben ORDER BY id")]
        by_id = {v["id"]: v for v in items}
        for v in items:
            v["links"], v["_preise"], v["alternativen"], v["_kaeufe"] = [], [], [], []
        for r in con.execute("SELECT id, vorhaben, name, zaehlt FROM alternative ORDER BY id"):
            by_id[r["vorhaben"]]["alternativen"].append(_row(r))
        for r in con.execute("SELECT * FROM kauf ORDER BY am, id"):
            by_id[r["vorhaben"]]["_kaeufe"].append(_row(r))
        for r in con.execute("SELECT id, vorhaben, url, shop, titel FROM link ORDER BY id"):
            by_id[r["vorhaben"]]["links"].append(_row(r))
        for r in con.execute("SELECT p.id, p.vorhaben, shop, haendler, betrag, versand, versand_regel, url, am, quelle, lieferbar, zustand, alternative FROM preis p "
                             "LEFT JOIN alternative a ON a.id = p.alternative WHERE coalesce(a.zaehlt, 1) = 1"):
            by_id[r["vorhaben"]]["_preise"].append(_row(r))
        for v in items:
            v["vorschlaege"] = 0
        for r in con.execute("SELECT l.vorhaben, count(*) FROM pruefung p JOIN link l ON l.id = p.link LEFT JOIN alternative a ON a.id = l.alternative "
                             "WHERE coalesce(a.zaehlt, 1) = 1 AND p.zustand = 'pruefen' AND p.betrag IS NOT NULL GROUP BY l.vorhaben"):
            by_id[r[0]]["vorschlaege"] = r[1]
        frist = _pruef_tage(con)
    finally:
        con.close()
    heute = _today()
    fenster = (datetime.date.today() - datetime.timedelta(days=TIEF_TAGE)).isoformat()
    for v in items:
        b = bewertung(v.pop("_preise"), v["ziel"], heute)
        v["preise"] = b["aktuell"]
        v.update({k: b[k] for k in WERTE}, linie=_fenster(b["linie"], fenster), klingelt=_klingelt(v, b))
        _kaufstand(v, v.pop("_kaeufe"))
        v["faellig"] = bool(v["wieder"] and v["wieder"] <= heute and v["status"] in OFFEN)
        v["tags"] = tags_liste(v["tags"])
        v["pruefen"] = _pruefgruende(v, frist)
    return items


def _pruefgruende(v, frist):
    """Warum ein Vorhaben unter „Zu prüfen“ steht: eingang, ziel (Preiswecker), faellig, vorschlag,
    monat (Kaufmonat vorbei), lange (nicht angesehen)."""
    if v["status"] not in OFFEN:
        return []
    zuletzt = datetime.datetime.fromisoformat(max(v["angesehen"] or "", v["geaendert"]))
    ruhig = (datetime.datetime.now(datetime.timezone.utc) - zuletzt).days
    vorbei = bool(v["kaufmonat"]) and v["kaufmonat"] < _today()[:7]
    gruende = [g for g, ja in (("eingang", v["status"] == "eingang"), ("ziel", v["klingelt"]), ("faellig", v["faellig"]),
                               ("vorschlag", v["vorschlaege"] > 0), ("monat", vorbei)) if ja]
    # Wer eine Wiedervorlage oder einen Kaufmonat vor sich hat, ist schon eingeplant
    if frist and ruhig >= frist and v["status"] != "eingang" and not v["wieder"] and not v["kaufmonat"]:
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
    from . import abruf
    con = db.connect()
    try:
        r = con.execute("SELECT * FROM vorhaben WHERE id = ?", (vid,)).fetchone()
        if not r:
            raise LookupError("Vorhaben nicht gefunden")
        v = _row(r)
        v["links"] = [_row(x) for x in con.execute(
            "SELECT l.*, p.versuch AS p_versuch, p.erfolg AS p_erfolg, p.zustand AS p_zustand, p.grund AS p_grund, "
            "p.betrag AS p_betrag, p.versand AS p_versand, p.methode AS p_methode, p.art AS p_art, p.faellig AS p_faellig, "
            "p.verfuegbar AS p_verfuegbar, p.angebote AS p_angebote "
            "FROM link l LEFT JOIN pruefung p ON p.link = l.id "
            "WHERE l.vorhaben = ? ORDER BY l.id", (vid,))]
        verlauf = [_row(x) for x in con.execute("SELECT * FROM preis WHERE vorhaben = ? ORDER BY am DESC, id DESC", (vid,))]
        v["alternativen"] = [_row(x) for x in con.execute("SELECT id, name, zaehlt FROM alternative WHERE vorhaben = ? ORDER BY id", (vid,))]
        _kaufstand(v, [_row(x) for x in con.execute("SELECT * FROM kauf WHERE vorhaben = ? ORDER BY am, id", (vid,))])
        v["gleiche_ean"] = [_row(x) for x in con.execute(
            "SELECT id, titel FROM vorhaben WHERE ean = ? AND ean != '' AND id != ?", (v["ean"], vid))]
    finally:
        con.close()
    jetzt, quellen = db.now(), abruf.quellenstand()
    for l in v["links"]:
        l["p_angebote"] = json.loads(l["p_angebote"] or "[]")
        q = quellen.get(l["host"], {})
        l["q_aus"], l["q_ruhe_bis"] = q.get("aus", 0), q.get("ruhe_bis")
        l["q_ruht"] = bool(l["q_aus"]) or bool(l["q_ruhe_bis"] and l["q_ruhe_bis"] > jetzt)
    aus = {a["id"] for a in v["alternativen"] if not a["zaehlt"]}
    b = bewertung([p for p in verlauf if p["alternative"] not in aus], v["ziel"])
    v["preise_aus"] = bewertung([p for p in verlauf if p["alternative"] in aus])["aktuell"]
    for a in v["alternativen"]:
        eigene = bewertung([p for p in verlauf if p["alternative"] == a["id"]])
        a.update(bester=eigene["bester"], tief90=eigene["tief90"])
    v["tags"] = tags_liste(v["tags"])
    v.update({k: b[k] for k in WERTE}, verlauf=verlauf, preise=b["aktuell"], linie=b["linie"], klingelt=_klingelt(v, b))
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
                wecker_abgleichen(con)
            except BaseException:
                if con.in_transaction:          # bei voller Platte hat SQLite schon selbst zurückgerollt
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
        "kaufmonat": _monat(get("kaufmonat")),
        "schaetz": geld.wert(body["schaetz"]) if "schaetz" in body else alt.get("schaetz"),
        "tags": tags_liste(get("tags")),
    }
    return f


def _alternative(con, vid, wert):
    """Prüft, dass die Alternative zu diesem Vorhaben gehört. Leer heißt: zum Vorhaben selbst."""
    if wert in (None, "", 0):
        return None
    if not isinstance(wert, int) or isinstance(wert, bool) or not con.execute("SELECT 1 FROM alternative WHERE id = ? AND vorhaben = ?", (wert, vid)).fetchone():
        raise ValueError("Alternative gehört nicht zu diesem Vorhaben")
    return wert


def _add_link(con, vid, url, titel="", alternative=None):
    pretty, key = links.clean(url)
    cur = con.execute("INSERT OR IGNORE INTO link (vorhaben, url, schluessel, shop, titel, angelegt, host, alternative) VALUES (?,?,?,?,?,?,?,?)",
                      (vid, pretty, key, links.shop(pretty), (titel or "")[:300], db.now(), links.hauptdomain(pretty), alternative))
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


def versand_regel(con, url, betrag):
    """Versand nach der Regel des Shops (Pauschale, frei ab), sonst None. Der Warenwert ist der Preis eines Stücks."""
    host = links.hauptdomain(url) if url else ""
    r = con.execute("SELECT versand, versand_frei FROM quelle WHERE host = ?", (host,)).fetchone()
    if not r:
        return None
    return 0 if r["versand_frei"] is not None and betrag >= r["versand_frei"] else r["versand"]


def _add_price(con, vid, body, regel=False):
    """regel: fehlt der Versand, gilt die Versandregel des Shops. Beim Eintragen von Hand heißt leer unbekannt."""
    f = _preis_felder(body)
    if regel and f["versand"] is None:
        f["versand"] = versand_regel(con, f["url"], f["betrag"])
        f["versand_regel"] = int(f["versand"] is not None)
    if "alternative" in body:
        f["alternative"] = _alternative(con, vid, body["alternative"])
    elif f["url"]:                               # sonst die Alternative, zu der die Seite gehört
        r = con.execute("SELECT alternative FROM link WHERE vorhaben = ? AND url = ?", (vid, f["url"])).fetchone()
        f["alternative"] = r and r[0]
    return con.execute(f"INSERT INTO preis (vorhaben, {', '.join(f)}, angelegt) VALUES (?, {', '.join('?' * len(f))}, ?)",
                       (vid, *f.values(), db.now())).lastrowid


def speichern(body):
    """Neues Vorhaben (ohne id) oder Änderung. Mit „url“ kommt gleich ein Link dazu. Wird es „gekauft“ und hat noch keinen
    Kauf, entsteht einer über die ganze Menge (Tag und Betrag aus gekauft_am und bezahlt, sonst heute und unbekannt)."""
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
        neu = []
        if f["status"] == "gekauft" and (alt or {}).get("status") != "gekauft":
            neu = _kauf_ergaenzen(con, vid, f["menge"], _day(body.get("gekauft_am"), "Kaufdatum"), geld.wert(body.get("bezahlt")))
        return vid, neu if alt else [], rueckgaengig.unterschied("vorhaben", [alt], rueckgaengig.zeilen(con, "vorhaben", "id", [vid])) if alt else []
    vid, neu, aendern = _write(run)
    return {"id": vid, "zurueck": rueckgaengig.merken(aendern, neu=neu)}


def _kauf_ergaenzen(con, vid, menge, am=None, betrag=None):
    """Kauf über die ganze Menge, wenn es noch keinen gibt. Gibt die neuen Zeilen für „Rückgängig“ zurück."""
    if con.execute("SELECT 1 FROM kauf WHERE vorhaben = ?", (vid,)).fetchone():
        return []
    kid = con.execute("INSERT INTO kauf (vorhaben, am, menge, betrag, angelegt) VALUES (?, ?, ?, ?, ?)",
                      (vid, am or _today(), menge, betrag, db.now())).lastrowid
    return [("kauf", rueckgaengig.zeilen(con, "kauf", "id", [kid])[0])]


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
            "alternative": rueckgaengig.zeilen(con, "alternative", "vorhaben", ids), "kauf": rueckgaengig.zeilen(con, "kauf", "vorhaben", ids),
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


def wecker_abhaken(body):
    """„Gesehen“ am Preiswecker: ruhig, bis der Preis noch weiter fällt oder zwischendurch über dem Ziel lag."""
    vid = _id(body)

    def run(con):
        vorher = rueckgaengig.zeilen(con, "vorhaben", "id", [vid])
        if not vorher:
            raise LookupError("Vorhaben nicht gefunden")
        b = bewertung(_preise(con, vid), vorher[0]["ziel"])
        if b["ziel_erreicht"]:
            con.execute("UPDATE vorhaben SET wecker = ? WHERE id = ?", (b["bester"]["gesamt"], vid))
        return rueckgaengig.unterschied("vorhaben", vorher, rueckgaengig.zeilen(con, "vorhaben", "id", [vid]))
    return {"ok": True, "zurueck": rueckgaengig.merken(_write(run))}


def pruef_tage_setzen(body):
    tage = body.get("tage")
    if not isinstance(tage, int) or isinstance(tage, bool) or not 0 <= tage <= 3650:
        raise ValueError("Tage von 0 (aus) bis 3650")
    _write(lambda con: con.execute("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES ('pruef_tage', ?)", (str(tage),)))
    return {"tage": tage}


def sammel(body):
    """Mehrere Vorhaben auf einmal: Status, Priorität, Kategorie oder Kaufmonat setzen, Tags dazu oder weg, oder löschen."""
    ids = body.get("ids")
    if not isinstance(ids, list) or not ids or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids) or len(ids) > 5000:
        raise ValueError("Auswahl fehlt")
    aktion = body.get("aktion")
    ph = ", ".join("?" * len(ids))
    kaeufe = []                                  # beim Status „gekauft“ ergänzte Käufe

    def setzen(con):
        if aktion == "loeschen":
            return con.execute(f"DELETE FROM vorhaben WHERE id IN ({ph})", ids).rowcount
        if aktion == "status":
            if body.get("wert") not in STATUS:
                raise ValueError("unbekannter Status")
            if body["wert"] == "gekauft":
                for r in con.execute(f"SELECT id, menge FROM vorhaben WHERE status != 'gekauft' AND id IN ({ph})", ids).fetchall():
                    kaeufe.extend(_kauf_ergaenzen(con, r["id"], r["menge"]))
            return con.execute(f"UPDATE vorhaben SET status = ?, geaendert = ? WHERE id IN ({ph})", (body["wert"], db.now(), *ids)).rowcount
        if aktion == "prio":
            if body.get("wert") not in PRIO:
                raise ValueError("Priorität 1, 2 oder 3")
            return con.execute(f"UPDATE vorhaben SET prio = ?, geaendert = ? WHERE id IN ({ph})", (body["wert"], db.now(), *ids)).rowcount
        if aktion == "kategorie":
            wert = _text({"kategorie": body.get("wert")}, "kategorie")
            return con.execute(f"UPDATE vorhaben SET kategorie = ?, geaendert = ? WHERE id IN ({ph})", (wert, db.now(), *ids)).rowcount
        if aktion == "kaufmonat":
            return con.execute(f"UPDATE vorhaben SET kaufmonat = ?, geaendert = ? WHERE id IN ({ph})", (_monat(body.get("wert")), db.now(), *ids)).rowcount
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
    return {"geaendert": n, "zurueck": rueckgaengig.merken(aendern, weg, kaeufe)}


def link_neu(body):
    vid = _id(body, "vorhaben")
    added = _write(lambda con: _add_link(con, vid, _text(body, "url", required=True), _text(body, "titel"),
                                         _alternative(con, vid, body.get("alternative"))))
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
        if "alternative" in body:
            f["alternative"] = _alternative(con, alt["vorhaben"], body["alternative"])
        lnk = []
        if alt["quelle"] == "abruf":
            if any(f[k] != alt[k] for k in ("shop", "betrag", "versand", "am")):
                f.update(quelle="", methode="", haendler="")
                if f["notiz"] == alt["notiz"]:
                    f["notiz"] = "abgerufen, von Hand berichtigt"
            if f["zustand"] != alt["zustand"]:       # die Seite verkauft Gebrauchtes: gilt auch für die nächsten Abrufe
                lnk = [r for r in rueckgaengig.zeilen(con, "link", "vorhaben", [alt["vorhaben"]]) if r["url"] == alt["url"]]
                con.executemany("UPDATE link SET zustand = ? WHERE id = ?", [(f["zustand"], l["id"]) for l in lnk])
        if f["versand"] != alt["versand"] or f["betrag"] != alt["betrag"]:
            f["versand_regel"] = 0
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


# ------------------------------------------------------------------ Alternativen

def alternative_speichern(body):
    """Neu mit vorhaben, name und auf Wunsch url; mit id umbenennen oder ausscheiden lassen (zaehlt: false)."""
    def name_frei(con, vid, name, aid=0):
        if any(r["name"].casefold() == name.casefold() for r in con.execute("SELECT name FROM alternative WHERE vorhaben = ? AND id != ?", (vid, aid))):
            raise ValueError("Eine Alternative mit diesem Namen gibt es schon")

    def run(con):
        if not body.get("id"):
            vid = _id(body, "vorhaben")
            name = _text(body, "name", required=True)
            if not con.execute("SELECT 1 FROM vorhaben WHERE id = ?", (vid,)).fetchone():
                raise LookupError("Vorhaben nicht gefunden")
            name_frei(con, vid, name)
            aid = con.execute("INSERT INTO alternative (vorhaben, name, angelegt) VALUES (?, ?, ?)", (vid, name, db.now())).lastrowid
            if body.get("url") and not _add_link(con, vid, _text(body, "url"), alternative=aid):
                raise ValueError("Den Link gibt es bei diesem Vorhaben schon; dort lässt sich die Alternative wählen")
            return aid, []
        aid = _id(body)
        vorher = rueckgaengig.zeilen(con, "alternative", "id", [aid])
        if not vorher:
            raise LookupError("Alternative nicht gefunden")
        name = _text(body, "name", required=True) if "name" in body else vorher[0]["name"]
        name_frei(con, vorher[0]["vorhaben"], name, aid)
        con.execute("UPDATE alternative SET name = ?, zaehlt = ? WHERE id = ?", (name, int(bool(body.get("zaehlt", vorher[0]["zaehlt"]))), aid))
        return aid, rueckgaengig.unterschied("alternative", vorher, rueckgaengig.zeilen(con, "alternative", "id", [aid]))
    aid, aendern = _write(run)
    return {"id": aid, "zurueck": rueckgaengig.merken(aendern)}


def alternative_weg(body):
    """Löscht die Alternative mit ihren Links und Preisen."""
    aid = _id(body)

    def run(con):
        lnk = rueckgaengig.zeilen(con, "link", "alternative", [aid])
        weg = {"alternative": rueckgaengig.zeilen(con, "alternative", "id", [aid]), "link": lnk,
               "preis": rueckgaengig.zeilen(con, "preis", "alternative", [aid]),
               "pruefung": rueckgaengig.zeilen(con, "pruefung", "link", [l["id"] for l in lnk])}
        for tabelle, spalte in (("link", "alternative"), ("preis", "alternative"), ("alternative", "id")):
            con.execute(f"DELETE FROM {tabelle} WHERE {spalte} = ?", (aid,))
        return weg
    return {"ok": True, "zurueck": rueckgaengig.merken(geloescht=_write(run))}


def link_alternative(body):
    """Einen Link einer anderen Alternative zuordnen; die Preise dieser Seite gehen mit."""
    lid = _id(body)

    def run(con):
        lnk = rueckgaengig.zeilen(con, "link", "id", [lid])
        if not lnk:
            raise LookupError("Link nicht gefunden")
        vid = lnk[0]["vorhaben"]
        aid = _alternative(con, vid, body.get("alternative"))
        preise = [p for p in rueckgaengig.zeilen(con, "preis", "vorhaben", [vid]) if p["url"] == lnk[0]["url"]]
        con.execute("UPDATE link SET alternative = ? WHERE id = ?", (aid, lid))
        con.execute("UPDATE preis SET alternative = ? WHERE vorhaben = ? AND url = ?", (aid, vid, lnk[0]["url"]))
        return (rueckgaengig.unterschied("link", lnk, rueckgaengig.zeilen(con, "link", "id", [lid]))
                + rueckgaengig.unterschied("preis", preise, rueckgaengig.zeilen(con, "preis", "id", [p["id"] for p in preise])))
    return {"ok": True, "zurueck": rueckgaengig.merken(_write(run))}


# ------------------------------------------------------------------ Käufe

def kauf_speichern(body):
    """Neuer Kauf (vorhaben) oder Änderung (id). Ist damit die ganze Menge gekauft, wird das Vorhaben „gekauft“."""
    def run(con):
        alt = {}
        if body.get("id"):
            vorher = rueckgaengig.zeilen(con, "kauf", "id", [_id(body)])
            if not vorher:
                raise LookupError("Kauf nicht gefunden")
            alt = vorher[0]
        vid = alt.get("vorhaben") or _id(body, "vorhaben")
        v = rueckgaengig.zeilen(con, "vorhaben", "id", [vid])
        if not v:
            raise LookupError("Vorhaben nicht gefunden")
        b = {**alt, **{k: body[k] for k in ("am", "menge", "betrag", "cashback", "shop", "artikel", "notiz") if k in body}}
        menge = b.get("menge") or 1
        if not isinstance(menge, int) or isinstance(menge, bool) or not 1 <= menge <= 9999:
            raise ValueError("Menge 1 bis 9999")
        f = {"am": _day(b.get("am"), "Kaufdatum") or _today(), "menge": menge, "betrag": geld.wert(b.get("betrag")), "cashback": geld.wert(b.get("cashback")),
             "shop": _text(b, "shop"), "artikel": _text(b, "artikel"), "notiz": _text(b, "notiz")}
        if f["am"] > _today():
            raise ValueError("Datum liegt in der Zukunft")
        if f["cashback"] and f["betrag"] is not None and f["cashback"] > f["betrag"]:
            raise ValueError("Cashback ist höher als der bezahlte Betrag")
        aendern, neu = [], []
        if alt:
            kid = alt["id"]
            con.execute(f"UPDATE kauf SET {', '.join(k + ' = ?' for k in f)} WHERE id = ?", (*f.values(), kid))
            aendern = rueckgaengig.unterschied("kauf", [alt], rueckgaengig.zeilen(con, "kauf", "id", [kid]))
        else:
            kid = con.execute(f"INSERT INTO kauf (vorhaben, {', '.join(f)}, angelegt) VALUES (?, {', '.join('?' * len(f))}, ?)",
                              (vid, *f.values(), db.now())).lastrowid
            neu = [("kauf", rueckgaengig.zeilen(con, "kauf", "id", [kid])[0])]
        gekauft = con.execute("SELECT sum(menge) FROM kauf WHERE vorhaben = ?", (vid,)).fetchone()[0]
        fertig = v[0]["status"] in OFFEN and gekauft >= v[0]["menge"] and (not alt or f["menge"] != alt["menge"])
        if fertig:
            con.execute("UPDATE vorhaben SET status = 'gekauft', geaendert = ? WHERE id = ?", (db.now(), vid))
            aendern += rueckgaengig.unterschied("vorhaben", v, rueckgaengig.zeilen(con, "vorhaben", "id", [vid]))
        return kid, fertig, max(0, v[0]["menge"] - gekauft), aendern, neu
    kid, fertig, rest, aendern, neu = _write(run)
    return {"id": kid, "fertig": fertig, "rest": rest, "zurueck": rueckgaengig.merken(aendern, neu=neu)}


def kauf_weg(body):
    kid = _id(body)

    def run(con):
        weg = {"kauf": rueckgaengig.zeilen(con, "kauf", "id", [kid])}
        con.execute("DELETE FROM kauf WHERE id = ?", (kid,))
        return weg
    return {"ok": True, "zurueck": rueckgaengig.merken(geloescht=_write(run))}


def wiederherstellen(body):
    davor = db.wiederherstellen(str(body.get("name") or ""))
    rueckgaengig.vergessen()                 # die Marken gehören zum alten Stand
    return {"ok": True, "davor": davor}
