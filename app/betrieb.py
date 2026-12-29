"""Statuskarte der Einstellungen (wie in den Schwesterprojekten): läuft alles, oder braucht etwas Aufmerksamkeit? Nur für den Betreiber."""
import datetime
import json
import os
import re
import shutil

from . import abruf, db, sources

PLATZ_KNAPP, PLATZ_LEER = 2 << 30, 1 << 30        # Hinweis und Problem; unter 1 GB bleibt noch Zeit, bevor etwas ausfällt
SICHERUNG_ALT = datetime.timedelta(days=3)        # zwei verpasste Tage: Einer kann am ausgeschalteten Server liegen
ABRUF_STEHT = datetime.timedelta(days=2)
SHOP_TAGE, SHOP_FEHLER = 7, 3                     # so lange und so oft vergeblich, bis ein Shop als verstummt gilt


dienste = []                                      # Threads im Hintergrund, vom Server beim Start eingetragen


def gesund():
    """Für /healthz und den HEALTHCHECK des Containers: (gesund?, Grund). Regeln in docs/betrieb.md: billig, ohne Datenbank und Netz, und nur,
    was ein Neustart beheben kann. Alles andere steht auf der Statuskarte."""
    if not os.path.isdir(db.DATA_DIR) or not os.access(db.DATA_DIR, os.W_OK | os.X_OK):
        return False, "Datenordner nicht beschreibbar"
    tot = [t.name for t in dienste if not t.is_alive()]
    return not tot, f"Dienst läuft nicht mehr: {', '.join(tot)}" if tot else ""


def _arbeitsspeicher():
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            return int(re.search(r"VmRSS:\s+(\d+)", f.read()).group(1)) * 1024
    except (OSError, AttributeError):                   # nur unter Linux
        return None


def abruf_lage(con, an, jetzt=None):
    """(Steht der Abruf?, [verstummte Shops]). Er steht, wenn seit ABRUF_STEHT nichts abgerufen wurde, obwohl ein fälliger Link bei einem Shop
    liegt, der nicht ruht. Ein Shop ist verstummt, wenn er in den letzten 30 Tagen Preise lieferte, seit SHOP_TAGE aber keinen mehr, bei
    mindestens SHOP_FEHLER Versuchen. Shops, die noch nie einen Preis lieferten, sind keine Störung."""
    if not an:
        return False, []
    jetzt = jetzt or datetime.datetime.now(datetime.timezone.utc)
    iso = lambda t: t.isoformat(timespec="seconds")
    quellen = {r["host"]: dict(r) for r in con.execute("SELECT * FROM quelle")}
    links = con.execute("SELECT l.host, coalesce(p.faellig, '') AS faellig FROM link l JOIN vorhaben v ON v.id = l.vorhaben LEFT JOIN pruefung p ON p.link = l.id "
                        "LEFT JOIN alternative a ON a.id = l.alternative WHERE v.status IN ('eingang','aktiv','spaeter') AND coalesce(a.zaehlt, 1) = 1").fetchall()
    faellig = any(r["faellig"] <= iso(jetzt) and not abruf.ruht(quellen.get(r["host"], {}), jetzt) for r in links)
    letzter = max((q["versuch"] for q in quellen.values() if q["versuch"]), default="")
    stumm, wach = [], {r["host"] for r in links if not quellen.get(r["host"], {}).get("aus")}
    for host in sorted(wach):
        gut = con.execute("SELECT max(am) FROM probe WHERE host = ? AND art = 'abruf' AND zustand IN ('ok', 'pruefen')", (host,)).fetchone()[0]
        if gut and gut < iso(jetzt - datetime.timedelta(days=SHOP_TAGE)):
            if con.execute("SELECT count(*) FROM probe WHERE host = ? AND art = 'abruf' AND am > ?", (host, gut)).fetchone()[0] >= SHOP_FEHLER:
                stumm.append(host)
    return bool(faellig and letzter and letzter < iso(jetzt - ABRUF_STEHT)), stumm


def stoerungen(v, bisher=(), jetzt=None):
    """{Kennung: Text} aller Störungen, die eine Nachricht wert sind. bisher: Kennungen, die schon gemeldet sind; der Speicher gilt dann erst
    ab PLATZ_KNAPP wieder als frei, damit er an der Grenze nicht hin und her meldet."""
    out = {}
    if v["frei"] is not None and v["frei"] < (PLATZ_KNAPP if "speicher" in bisher else PLATZ_LEER):
        out["speicher"] = f"nur noch {v['frei'] >> 20} MB frei"
    if v["vorhaben"] and v["sicherung"] and (jetzt or datetime.datetime.now()) - datetime.datetime.fromisoformat(v["sicherung"]) > SICHERUNG_ALT:
        out["sicherung"] = "letzte Sicherung älter als drei Tage"
    if v.get("steht"):
        out["abruf"] = "seit zwei Tagen kein Preisabruf, obwohl Links fällig sind"
    for host in v.get("verstummt", ()):
        out["shop:" + host] = f"{host} liefert seit einer Woche keine Preise mehr"
    return out


def gesamt(v, jetzt=None):
    """(Probleme, Hinweise) als kurze Texte."""
    offen = stoerungen(v, (), jetzt)
    schlecht = [t for k, t in offen.items() if not k.startswith("shop:")]
    hinweise = [t for k, t in offen.items() if k.startswith("shop:")]
    if v["frei"] is not None and PLATZ_LEER <= v["frei"] < PLATZ_KNAPP:
        hinweise.append(f"nur noch {v['frei'] >> 20} MB frei")
    if v["vorhaben"] and not v["sicherung"]:
        hinweise.append("noch keine Sicherung")
    if v["ruhen"]:
        hinweise.append("1 Shop ruht" if v["ruhen"] == 1 else f"{v['ruhen']} Shops ruhen")
    if v.get("stumm"):
        hinweise.append("letzte Benachrichtigung kam nicht an")
    return schlecht, hinweise


def status():
    con = db.connect()
    try:
        n = con.execute("SELECT count(*) FROM vorhaben").fetchone()[0]
        melde = dict(tuple(r) for r in con.execute("SELECT schluessel, wert FROM einstellung WHERE schluessel IN ('melde_an', 'melde_letzte')"))
        steht, verstummt = abruf_lage(con, abruf.einstellungen()["an"])
    finally:
        con.close()
    try:
        platz = shutil.disk_usage(db.DATA_DIR)
    except OSError:
        platz = None
    q, sich = abruf.quellen(), db.backups()
    zeit = sich and re.match(r"kaufzentrale-(\d{8})-(\d{6})", sich[0]["name"])
    v = {"version": sources.VERSION, "vorhaben": n, "belegt": db.groesse(db.DATA_DIR), "datenbank": os.path.getsize(db.path()),
         "frei": platz and platz.free, "platz": platz and platz.total, "arbeitsspeicher": _arbeitsspeicher(),
         "sicherung": datetime.datetime.strptime("".join(zeit.groups()), "%Y%m%d%H%M%S").isoformat() if zeit else None,
         "sicherungen": len(sich), "abruf": q["an"], "faellig": q["faellig"],
         "letzter_abruf": max((x["versuch"] for x in q["quellen"] if x["versuch"]), default=None),
         "ruhen": sum(1 for x in q["quellen"] if x["ruht"] and not x["aus"])}
    v.update(steht=steht, verstummt=verstummt)
    v["stumm"] = melde.get("melde_an") == "1" and bool(json.loads(melde.get("melde_letzte") or "{}").get("fehler"))
    v["probleme"], v["hinweise"] = gesamt(v)
    return v
