"""Benachrichtigungen des Betreibers über einen eigenen ntfy-Server (Entscheidung 28.12.2026). Versand: app/ntfy.py.

- Welche Art sich meldet, ist einstellbar (ARTEN).
- Zielpreis: alle Treffer des automatischen Abrufs seit der letzten Runde in einer Nachricht. Was schon gemeldet ist, kommt erst wieder, wenn
  der Preis um weitere NOCHMAL Prozent fällt oder zwischendurch mehr als LUFT Prozent über dem Ziel lag; sonst meldet jede Schwankung um
  ein paar Cent. Von Hand eingetragene Preise melden sich nicht: Wer sie einträgt, kennt sie.
- Preissturz, nur ohne Zielpreis (sonst entscheidet das Ziel): mindestens STURZ Prozent und STURZ_CENT unter dem üblichen Preis, dem mittleren
  der letzten 30 Tage, und zugleich der tiefste seit 90 Tagen. Erst ab STURZ_KENNT Tagen Verlauf im selben Shop, sonst wäre jeder neue,
  günstigere Link ein Sturz. Erneut nach STURZ_RUHE Tagen oder weiteren NOCHMAL Prozent.
- Wochenübersicht: samstags ab 9 Uhr, nur wenn seit der letzten etwas dazugekommen ist. Neues im Eingang zählt erst nach EINGANG_TAGE.
- Störungen (`betrieb.stoerungen`): jede einmal, bis sie behoben ist und wiederkommt.
- Was nicht ankommt, gilt nicht als gemeldet und geht in der nächsten Runde wieder hinaus.
- Adresse und Token von ntfy gelten für alle Tools, wenn der Ordner der gemeinsamen Geräteliste eingehängt ist (`ntfy.zugang_lesen`). Die eigenen
  Werte sind dann nur die Kopie für den Fall, dass der Ordner fehlt. Mit „eigen“ nimmt die Kaufzentrale nur ihre eigenen.
- Gäste bekommen keine Nachrichten; alles hier liest nur die Datei des Betreibers."""
import datetime
import json
import statistics
import sys
import threading
import traceback

from . import betrieb, db, geld, geraeteliste, ntfy, sources, vorhaben

RUNDE = 1800                          # Sekunden zwischen zwei Runden; so sammeln sich Treffer in einer Nachricht
NACHT = (22, 8)                       # Uhrzeiten, dazwischen bleibt es still
ZEILEN = 10                           # so viele Treffer nennt eine Nachricht einzeln
NOCHMAL, LUFT = 5, 3                  # Prozent
STURZ, STURZ_CENT, STURZ_KENNT, STURZ_RUHE = 15, 500, 21, 30
EINGANG_TAGE = 7
WOCHE_AB = datetime.timedelta(days=5, hours=9)      # Samstag 9 Uhr, gerechnet ab Montag 0 Uhr
STOERUNGEN = ("sicherung", "speicher", "abruf", "shop")
ARTEN = ("ziel", "sturz", "woche", *STOERUNGEN)
SCHALTER = {"an": False, **dict.fromkeys(ARTEN, True), "inhalt": True, "nacht": True}
_lock = threading.Lock()


def _lesen():
    con = db.connect()
    try:
        w = {r[0][6:]: r[1] for r in con.execute("SELECT schluessel, wert FROM einstellung WHERE schluessel LIKE 'melde\\_%' ESCAPE '\\'")}
    finally:
        con.close()
    if "stoerung" in w:                                 # bis 0.7.1 ein Haken für alle Störungen: Er gilt weiter, bis die neuen gespeichert sind
        w = {**dict.fromkeys(STOERUNGEN, w["stoerung"]), **w}
    out = {**{k: w[k] == "1" if k in w else v for k, v in SCHALTER.items()}, **{k: w.get(k, "") for k in ("server", "kanal", "token", "adresse", "samstag")},
            **{k: set(json.loads(w.get(k) or "[]")) for k in ("wartet", "offen")},
            "letzte": json.loads(w["letzte"]) if w.get("letzte") else None, "eigen": w.get("eigen") == "1", "entschieden": "eigen" in w}
    if not out["eigen"] and geraeteliste.ordner():
        out.update(ntfy.zugang_lesen(geraeteliste.ordner()) or {})
    return out


def _merken(werte):
    vorhaben._write(lambda con: con.executemany("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)",
                                               [("melde_" + k, v) for k, v in werte.items()]))


def beim_start():
    """Den Zugang zu ntfy mit dem gemeinsamen Ordner abgleichen. Beim ersten Mal: Fehlt er dort, kommt der eigene hinein; steht dort schon ein
    anderer, bleibt es beim eigenen, damit keine funktionierende Einrichtung umspringt."""
    ordner = geraeteliste.ordner()
    s = _lesen()
    if not ordner or s["eigen"]:
        return
    con = db.connect()
    try:
        eigen = {k: (con.execute("SELECT wert FROM einstellung WHERE schluessel = ?", ("melde_" + k,)).fetchone() or [""])[0] for k in ("server", "token")}
    finally:
        con.close()
    da = ntfy.zugang_lesen(ordner)
    if da and eigen["server"] and eigen != da and not s["entschieden"]:
        return _merken({"eigen": "1"})
    if da:
        return _merken({"eigen": "0", **da})
    if eigen["server"]:
        try:
            ntfy.zugang_schreiben(ordner, eigen["server"], eigen["token"])
            _merken({"eigen": "0"})
        except (OSError, ValueError) as e:
            print(f"Zugang zu ntfy nicht in den gemeinsamen Ordner geschrieben ({e})", file=sys.stderr, flush=True)


def _samstag(jetzt):
    """Die laufende Woche; eine neue beginnt samstags um 9 Uhr."""
    return "%d-%02d" % (jetzt - WOCHE_AB).isocalendar()[:2]


def zeigen():
    """Für die Einstellungen; das Token verlässt den Server nicht mehr."""
    s = _lesen()
    return {**{k: s[k] for k in (*SCHALTER, "server", "kanal", "adresse", "letzte", "eigen")}, "token": bool(s["token"]), "gemeinsam": bool(geraeteliste.ordner())}


def einstellen(body):
    """Schalter (SCHALTER), server, kanal, token (leer: bleibt), token_weg, adresse (der Kaufzentrale, zum Antippen),
    eigen (Adresse und Token nicht mit den anderen Tools teilen)."""
    alt, neu, ordner = _lesen(), {}, geraeteliste.ordner()
    eigen = body.get("eigen", alt["eigen"])
    if not isinstance(eigen, bool):
        raise ValueError("eigen: ja oder nein")
    da = ntfy.zugang_lesen(ordner) if ordner and not eigen else None
    if da and alt["eigen"]:                             # zurück zum gemeinsamen Zugang: Was im Formular steht, war der eigene
        body = {k: v for k, v in body.items() if k not in ("server", "token", "token_weg")}
        alt.update(da)
        neu.update(da)
    for k in SCHALTER:
        if k in body:
            if not isinstance(body[k], bool):
                raise ValueError(f"{k}: ja oder nein")
            neu[k] = "1" if body[k] else "0"
    for k, lesen in (("server", ntfy.adresse), ("kanal", ntfy.kanal), ("adresse", ntfy.adresse)):
        if k in body:
            neu[k] = lesen(body[k]) if str(body[k] or "").strip() else ""
    if body.get("token"):
        neu["token"] = ntfy.token(body["token"])
    elif body.get("token_weg") is True:
        neu["token"] = ""
    elif alt["token"] and neu.get("server") and neu["server"] != alt["server"]:
        # Sonst ließe sich das gespeicherte Token mit einer fremden Adresse abgreifen
        raise ValueError("Neue Adresse von ntfy: bitte auch das Token neu eintragen")
    if da and not neu.get("server", da["server"]):
        raise ValueError("Die Adresse gilt für alle Tools. Zum Abschalten hier den Haken „Benachrichtigungen einschalten“ entfernen")
    an = neu.get("an", "1" if alt["an"] else "0") == "1"
    if an and not all(neu.get(k, alt[k]) for k in ("server", "kanal")):
        raise ValueError("Zum Einschalten fehlen Server oder Kanal")
    if an and not alt["an"]:
        neu["samstag"] = _samstag(datetime.datetime.now())        # die erste Wochenübersicht kommt am nächsten Samstag, nicht sofort
    if ordner:
        soll = {k: neu.get(k, alt[k]) for k in ("server", "token")}
        if not eigen and soll["server"] and soll != da:
            try:
                ntfy.zugang_schreiben(ordner, soll["server"], soll["token"])
            except OSError as e:
                raise ValueError(f"Der gemeinsame Ordner ist nicht beschreibbar ({e.strerror})") from None
        neu.update(soll, eigen="1" if eigen else "0")
    _merken(neu)
    return zeigen()


def _senden(s, titel, text, ziel="", **mehr):
    """Schickt und merkt sich das Ergebnis für die Einstellungen."""
    fehler = None
    try:
        ntfy.senden(s["server"], s["kanal"], s["token"], titel, text, klick=s["adresse"] and f"{s['adresse']}/{ziel}",
                    kennung=f"Kaufzentrale/{sources.VERSION}", **mehr)
    except ntfy.Fehler as e:
        fehler = str(e)
    _merken({"letzte": json.dumps({"am": db.now(), "titel": titel, "fehler": fehler}, ensure_ascii=False)})
    if fehler:
        raise ntfy.Fehler(fehler)


def test(body):
    s = _lesen()
    if not (s["server"] and s["kanal"]):
        raise ValueError("Erst Server und Kanal eintragen")
    try:
        _senden(s, "Kaufzentrale: Test", "Die Benachrichtigungen kommen an.", "#einstellungen", zeichen=("white_check_mark",))
    except ntfy.Fehler as e:
        raise ValueError(str(e)) from None
    return zeigen()


# ------------------------------------------------------------------ Was gemeldet wird

def _wieder_scharf(v, m):
    """Gilt eine frühere Meldung m nicht mehr, sodass ein erreichtes Ziel neu zählt?"""
    if not v or v["ziel"] is None:
        return True
    if not v["bester"] or v["bester"]["versand_offen"]:
        return False                                    # gerade nicht lieferbar oder unklar: kein Zeichen, dass der Preis gestiegen ist
    strenger = m["ziel"] is not None and v["ziel"] < m["ziel"]
    return v["bester"]["gesamt"] * 100 > v["ziel"] * (100 if strenger else 100 + LUFT)


def _liste(zeilen):
    zeilen = list(zeilen)
    return "\n".join(zeilen[:ZEILEN] + ([f"und {len(zeilen) - ZEILEN} weitere"] if len(zeilen) > ZEILEN else []))


def _zielpreise(s):
    alle = {v["id"]: v for v in vorhaben.alle()}
    con = db.connect()
    try:
        gemeldet = {r["vorhaben"]: dict(r) for r in con.execute("SELECT * FROM meldung")}
    finally:
        con.close()
    vorbei = [i for i, m in gemeldet.items() if _wieder_scharf(alle.get(i), m)]
    if vorbei:
        vorhaben._write(lambda con: con.executemany("DELETE FROM meldung WHERE vorhaben = ?", [(i,) for i in vorbei]))
    bisher = {i: m["gesamt"] for i, m in gemeldet.items() if i not in vorbei}
    treffer = [v for v in alle.values() if v["klingelt"] and v["bester"]["quelle"] == "abruf"
               and (v["id"] not in bisher or v["bester"]["gesamt"] * 100 <= bisher[v["id"]] * (100 - NOCHMAL))]
    if not treffer or not s["ziel"]:                    # abgeschaltet: Das Aufräumen oben läuft weiter, damit der Stand stimmt
        return
    n = len(treffer)
    if s["inhalt"]:
        text = _liste(f"{v['titel'][:80]}: {geld.text(v['bester']['gesamt'])} bei {v['bester']['shop']} (Ziel {geld.text(v['ziel'])})" for v in treffer)
    else:
        text = "Ein Vorhaben hat seinen Zielpreis erreicht." if n == 1 else f"{n} Vorhaben haben ihren Zielpreis erreicht."
    _senden(s, "Zielpreis erreicht", text, f"#v/{treffer[0]['id']}" if n == 1 else "#liste", prio=4, zeichen=("bell",))
    # Nur, was es noch gibt: Während des Versands kann ein Vorhaben gelöscht worden sein
    vorhaben._write(lambda con: con.executemany("INSERT OR REPLACE INTO meldung (vorhaben, gesamt, ziel) SELECT id, ?, ? FROM vorhaben WHERE id = ?",
                                               [(v["bester"]["gesamt"], v["ziel"], v["id"]) for v in treffer]))


def ueblich(v, heute):
    """Der übliche Preis, wenn der beste gerade ein Preissturz ist, sonst None. v: Zeile aus vorhaben.alle()."""
    b = v["bester"]
    if (v["ziel"] is not None or v["status"] not in vorhaben.OFFEN or not b or b["quelle"] != "abruf" or b["veraltet"] or b["versand_offen"]
            or b["zustand"] != "neu"):
        return None
    davor = list(v["linie"])                            # Punkte je Änderung, höchstens 90 Tage zurück
    while davor and davor[-1]["gesamt"] == b["gesamt"]:
        davor.pop()
    tag = lambda n: (heute - datetime.timedelta(days=n)).isoformat()
    if not davor or davor[0]["am"] > tag(STURZ_KENNT) or min(p["gesamt"] for p in davor) <= b["gesamt"]:
        return None
    je_tag = [next((p["gesamt"] for p in reversed(v["linie"]) if p["am"] <= tag(n)), None) for n in range(1, 31)]
    mitte = round(statistics.median(x for x in je_tag if x is not None))
    return mitte if b["gesamt"] * 100 <= mitte * (100 - STURZ) and mitte - b["gesamt"] >= STURZ_CENT else None


def _sturz(s, jetzt):
    heute = jetzt.date()
    treffer = [(v, u) for v in vorhaben.alle() if (u := ueblich(v, heute))]
    if not treffer:
        return
    con = db.connect()
    try:
        gemeldet = {r["vorhaben"]: r for r in con.execute("SELECT * FROM sturz")}
        frist, kennt = ((heute - datetime.timedelta(days=n)).isoformat() for n in (STURZ_RUHE, STURZ_KENNT))

        def neu(v):
            m, b = gemeldet.get(v["id"]), v["bester"]
            if m and m["am"] > frist and b["gesamt"] * 100 > m["gesamt"] * (100 - NOCHMAL):
                return False
            return con.execute("SELECT 1 FROM preis WHERE vorhaben = ? AND shop = ? COLLATE NOCASE AND alternative IS ? AND am <= ? LIMIT 1",
                               (v["id"], b["shop"], b["alternative"], kennt)).fetchone() is not None
        treffer = [(v, u) for v, u in treffer if neu(v)]
    finally:
        con.close()
    if not treffer:
        return
    n = len(treffer)
    if s["inhalt"]:
        text = _liste(f"{v['titel'][:80]}: {geld.text(v['bester']['gesamt'])} bei {v['bester']['shop']}, sonst um {geld.text(u)} "
                      f"(−{(u - v['bester']['gesamt']) * 100 // u} %)" for v, u in treffer)
    else:
        text = "Bei einem Vorhaben ist der Preis deutlich gefallen." if n == 1 else f"Bei {n} Vorhaben ist der Preis deutlich gefallen."
    _senden(s, "Preissturz", text, f"#v/{treffer[0][0]['id']}" if n == 1 else "#liste", zeichen=("chart_with_downwards_trend",))
    vorhaben._write(lambda con: con.executemany("INSERT OR REPLACE INTO sturz (vorhaben, gesamt, am) SELECT id, ?, ? FROM vorhaben WHERE id = ?",
                                               [(v["bester"]["gesamt"], heute.isoformat(), v["id"]) for v, _ in treffer]))


WARTET = (("ziel", "Zielpreis erreicht, noch nicht gesehen"), ("faellig", "Wiedervorlage fällig"), ("monat", "Kaufmonat vorbei"),
          ("vorschlag", "Preisvorschlag offen"), ("eingang", f"seit über {EINGANG_TAGE} Tagen im Eingang"))


def _woche(s, jetzt):
    woche = _samstag(jetzt)
    if s["samstag"] == woche:
        return
    if not s["samstag"]:                                # vor 0.7.2 eingeschaltet: ab dem nächsten Samstag
        return _merken({"samstag": woche})
    alt = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=EINGANG_TAGE)).isoformat(timespec="seconds")
    wartet = {(v["id"], g) for v in vorhaben.alle() for g in v["pruefen"] if g != "eingang" or v["angelegt"] < alt}
    kennungen = {f"{i}:{g}" for i, g in wartet}
    if kennungen - s["wartet"]:
        zeilen = [f"{n} × {text}" for k, text in WARTET if (n := sum(1 for _, g in wartet if g == k))]
        if zeilen:
            _senden(s, "Kaufzentrale: Wochenübersicht", "\n".join(zeilen), "#eingang", zeichen=("calendar",))
    _merken({"samstag": woche, "wartet": json.dumps(sorted(kennungen))})


def _stoerung(s):
    offen = {k: t for k, t in betrieb.stoerungen(betrieb.status(), s["offen"]).items() if s[k.split(":")[0]]}
    neu = [t for k, t in offen.items() if k not in s["offen"]]
    if neu:
        _senden(s, "Kaufzentrale: Störung", "\n".join(neu), "#einstellungen", prio=4, zeichen=("warning",))
    if set(offen) != s["offen"]:
        _merken({"offen": json.dumps(sorted(offen))})


def still(s, jetzt):
    return s["nacht"] and (jetzt.hour >= NACHT[0] or jetzt.hour < NACHT[1])


def runde(jetzt=None):
    """Alles melden, was ansteht. Nachts bleibt es liegen und kommt am Morgen zusammen."""
    jetzt = jetzt or datetime.datetime.now()
    with _lock, db.haupt():
        s = _lesen()
        if not s["an"] or still(s, jetzt):
            return
        try:
            _zielpreise(s)
            if s["sturz"]:
                _sturz(s, jetzt)
            if s["woche"]:
                _woche(s, jetzt)
            _stoerung(s)
        except ntfy.Fehler as e:                        # steht in den Einstellungen; die nächste Runde versucht es wieder
            print(f"Benachrichtigung: {e}", flush=True)


def schleife(stop):
    """Hintergrund-Thread des Servers."""
    stop.wait(300)                      # erst nach Sicherung und erstem Abruf: War der Server länger aus, wäre beides sonst eine Störung
    while not stop.is_set():
        try:
            runde()
        except Exception:
            traceback.print_exc()
        stop.wait(RUNDE)
