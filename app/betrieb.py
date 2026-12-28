"""Statuskarte der Einstellungen (wie in den Schwesterprojekten): läuft alles, oder braucht etwas Aufmerksamkeit? Nur für den Betreiber."""
import datetime
import json
import os
import re
import shutil

from . import abruf, db, sources

PLATZ_KNAPP, PLATZ_LEER = 2 << 30, 200 << 20
SICHERUNG_ALT = datetime.timedelta(days=3)


def _arbeitsspeicher():
    try:
        with open("/proc/self/status", encoding="ascii") as f:
            return int(re.search(r"VmRSS:\s+(\d+)", f.read()).group(1)) * 1024
    except (OSError, AttributeError):                   # nur unter Linux
        return None


def gesamt(v, jetzt=None):
    """(Probleme, Hinweise) als kurze Texte."""
    schlecht, hinweise = [], []
    if v["frei"] is not None and v["frei"] < PLATZ_KNAPP:
        (schlecht if v["frei"] < PLATZ_LEER else hinweise).append(f"nur noch {v['frei'] >> 20} MB frei")
    if v["vorhaben"]:
        if not v["sicherung"]:
            hinweise.append("noch keine Sicherung")
        elif (jetzt or datetime.datetime.now()) - datetime.datetime.fromisoformat(v["sicherung"]) > SICHERUNG_ALT:
            schlecht.append("letzte Sicherung älter als drei Tage")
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
    v["stumm"] = melde.get("melde_an") == "1" and bool(json.loads(melde.get("melde_letzte") or "{}").get("fehler"))
    v["probleme"], v["hinweise"] = gesamt(v)
    return v
