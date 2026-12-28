"""Benachrichtigungen des Betreibers über einen eigenen ntfy-Server (Entscheidung 28.12.2026). Versand: app/ntfy.py.

- Welche Art sich meldet, ist einstellbar (SCHALTER: ziel, woche, stoerung).
- Zielpreis: alle Treffer des automatischen Abrufs seit der letzten Runde in einer Nachricht. Es gilt die Regel des Preisweckers; was
  schon gemeldet ist, kommt erst bei einem noch niedrigeren Preis wieder oder wenn der Preis zwischendurch über dem Ziel lag.
  Von Hand eingetragene Preise melden sich nicht: Wer sie einträgt, kennt sie.
- Wochenübersicht: einmal je Woche, was unter „Zu prüfen“ wartet. Störungen: die Probleme der Statuskarte, einmal je Störung.
- Was nicht ankommt, gilt nicht als gemeldet und geht in der nächsten Runde wieder hinaus.
- Gäste bekommen keine Nachrichten; alles hier liest nur die Datei des Betreibers."""
import datetime
import json
import re
import threading
import traceback

from . import betrieb, db, geld, ntfy, sources, vorhaben

RUNDE = 1800                          # Sekunden zwischen zwei Runden; so sammeln sich Treffer in einer Nachricht
NACHT = (22, 8)                       # Uhrzeiten, dazwischen bleibt es still
ZEILEN = 10                           # so viele Treffer nennt eine Nachricht einzeln
SCHALTER = {"an": False, "ziel": True, "inhalt": True, "woche": True, "stoerung": True, "nacht": True}
_lock = threading.Lock()


def _lesen():
    con = db.connect()
    try:
        w = {r[0][6:]: r[1] for r in con.execute("SELECT schluessel, wert FROM einstellung WHERE schluessel LIKE 'melde\\_%' ESCAPE '\\'")}
    finally:
        con.close()
    return {**{k: w[k] == "1" if k in w else v for k, v in SCHALTER.items()}, **{k: w.get(k, "") for k in ("server", "kanal", "token", "adresse", "kw", "problem")},
            "letzte": json.loads(w["letzte"]) if w.get("letzte") else None}


def _merken(werte):
    vorhaben._write(lambda con: con.executemany("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)",
                                               [("melde_" + k, v) for k, v in werte.items()]))


def _kw(jetzt):
    return "%d-%02d" % jetzt.isocalendar()[:2]


def zeigen():
    """Für die Einstellungen; das Token verlässt den Server nicht mehr."""
    s = _lesen()
    return {**{k: s[k] for k in (*SCHALTER, "server", "kanal", "adresse", "letzte")}, "token": bool(s["token"])}


def einstellen(body):
    """Schalter (SCHALTER), server, kanal, token (leer: bleibt), token_weg, adresse (der Kaufzentrale, zum Antippen)."""
    alt, neu = _lesen(), {}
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
    an = neu.get("an", "1" if alt["an"] else "0") == "1"
    if an and not all(neu.get(k, alt[k]) for k in ("server", "kanal")):
        raise ValueError("Zum Einschalten fehlen Server oder Kanal")
    if an and not alt["an"]:
        neu["kw"] = _kw(datetime.datetime.now())        # die erste Wochenübersicht kommt nächste Woche, nicht sofort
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

def _zielpreise(s):
    alle = {v["id"]: v for v in vorhaben.alle()}
    con = db.connect()
    try:
        gemeldet = {r[0]: r[1] for r in con.execute("SELECT vorhaben, gesamt FROM meldung")}
    finally:
        con.close()
    vorbei = [(i,) for i in gemeldet if i not in alle or not alle[i]["ziel_erreicht"]]
    if vorbei:
        vorhaben._write(lambda con: con.executemany("DELETE FROM meldung WHERE vorhaben = ?", vorbei))
    treffer = [v for v in alle.values() if v["klingelt"] and v["bester"]["quelle"] == "abruf"
               and (v["id"] not in gemeldet or v["bester"]["gesamt"] < gemeldet[v["id"]])]
    if not treffer or not s["ziel"]:                    # abgeschaltet: Das Aufräumen oben läuft weiter, damit der Stand stimmt
        return
    n = len(treffer)
    if s["inhalt"]:
        zeilen = [f"{v['titel'][:80]}: {geld.text(v['bester']['gesamt'])} bei {v['bester']['shop']} (Ziel {geld.text(v['ziel'])})" for v in treffer[:ZEILEN]]
        text = "\n".join(zeilen + ([f"und {n - ZEILEN} weitere"] if n > ZEILEN else []))
    else:
        text = "Ein Vorhaben hat seinen Zielpreis erreicht." if n == 1 else f"{n} Vorhaben haben ihren Zielpreis erreicht."
    _senden(s, "Zielpreis erreicht", text, f"#v/{treffer[0]['id']}" if n == 1 else "#liste", prio=4, zeichen=("bell",))
    # Nur, was es noch gibt: Während des Versands kann ein Vorhaben gelöscht worden sein
    vorhaben._write(lambda con: con.executemany("INSERT OR REPLACE INTO meldung (vorhaben, gesamt) SELECT id, ? FROM vorhaben WHERE id = ?",
                                               [(v["bester"]["gesamt"], v["id"]) for v in treffer]))


WARTET = (("eingang", "neu im Eingang"), ("ziel", "Zielpreis erreicht, noch nicht gesehen"), ("faellig", "Wiedervorlage fällig"),
          ("vorschlag", "Preisvorschlag offen"), ("monat", "Kaufmonat vorbei"))


def _woche(s, jetzt):
    if s["kw"] == _kw(jetzt):
        return
    alle = vorhaben.alle()
    zeilen = [f"{n} × {text}" for k, text in WARTET if (n := sum(1 for v in alle if k in v["pruefen"]))]
    if zeilen:
        _senden(s, "Kaufzentrale: Wochenübersicht", "\n".join(zeilen), "#eingang", zeichen=("calendar",))
    _merken({"kw": _kw(jetzt)})


def _stoerung(s):
    probleme = betrieb.status()["probleme"]
    kern = re.sub(r"\d+", "#", "; ".join(probleme))     # „noch 180 MB frei“ und „noch 170 MB frei“ sind dieselbe Störung
    if kern == s["problem"]:
        return
    if probleme:
        _senden(s, "Kaufzentrale: Störung", "\n".join(probleme), "#einstellungen", prio=4, zeichen=("warning",))
    _merken({"problem": kern})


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
            if s["woche"]:
                _woche(s, jetzt)
            if s["stoerung"]:
                _stoerung(s)
        except ntfy.Fehler as e:                        # steht in den Einstellungen; die nächste Runde versucht es wieder
            print(f"Benachrichtigung: {e}", flush=True)


def schleife(stop):
    """Hintergrund-Thread des Servers."""
    stop.wait(60)
    while not stop.is_set():
        try:
            runde()
        except Exception:
            traceback.print_exc()
        stop.wait(RUNDE)
