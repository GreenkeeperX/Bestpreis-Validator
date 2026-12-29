"""Gemeinsame Geräteliste mit Pokédex, eShopKompass und VR-Navigator: Was dort freigeschaltet ist, gilt hier als angemeldet.

Die Liste selbst führt der Baustein app/zugang.py, der mit anmelden.html in allen Tools gleich ist und hier unverändert liegt. Er ist für Tools
ohne Passwort gebaut: Bei ausgeschaltetem Gast-Modus darf dort jeder alles. Hier gilt deshalb nur die eine Auskunft, welches Gerät fragt
(`Wer.geraet`), nie `Wer.admin`.

- Freiwillig: nur, wenn der Ordner /geraete eingehängt ist, und in den Einstellungen abschaltbar. Das Passwort gilt immer daneben.
- Erst nach dem Festlegen des Passworts. Sonst käme ein Gerät hinein, und das Passwort könnte noch jeder festlegen.
- Fällt der Ordner weg oder ist die Liste beschädigt, gilt nur das Passwort; eine alte Kopie der Liste zählt nicht.
- Freischalten geht in den anderen Tools; hier gibt es weder Startcode noch Kurzcode (AKTIONEN).
- An und Aus des Gast-Modus zeigen und schalten auch die anderen Tools. Der Wert in der Liste und der eigene folgen einander.
"""
import sys

from . import anmeldung, konten, zugang

NAME = "Kaufzentrale"
zugang.einrichten(NAME, "kaufzentrale_geraet")

# Was die Seite /anmelden und die Einstellungen brauchen. Einschalten, Freischalten und Codes bleiben den anderen Tools
AKTIONEN = frozenset("hier bitte anmelden wer_bittet reihe wach entfernen".split())
NIEMAND = zugang.Wer(True, False, "", None)


def da():
    """Ist der gemeinsame Ordner eingehängt und beschreibbar?"""
    return bool(zugang._gem["ordner"])


def _einstellung(key, sonst):
    return konten._lesen(lambda con: konten._wert(con, key, sonst)) == "1"


def an():
    """Meldet die Liste hier an? Vorgabe: ja, denn der Ordner wird bewusst eingehängt."""
    return da() and _einstellung("geraeteliste", "1")


def _merken(key, wert):
    konten._schreiben(lambda con: con.execute("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)", (key, "1" if wert else "0")))


def beim_start():
    """Mit dem Ordner verbinden. Ein Fehler dort hält den Dienst nicht auf, dann bleibt es beim Passwort."""
    zugang._gem.update(ordner="", fehler="", kopie=None)
    if not anmeldung.aktiv():
        return
    try:
        zugang.verbinden()
        if da():
            _gast_modus_eintragen(_einstellung("gast_modus", "1"))
    except OSError as e:
        zugang._gem.update(ordner="", fehler=f"Die gemeinsame Geräteliste ist nicht lesbar ({e.strerror}). Es gilt nur das Passwort.")
        print(zugang._gem["fehler"], file=sys.stderr, flush=True)


def _gast_modus_eintragen(wert):
    """Nur der eigene Eintrag. `zugang._schalte` nähme beim Einschalten auch Tools mit, in denen noch nie geschaltet wurde."""
    with zugang._sperre():
        d = zugang._lesen()
        if d["tools"].get(NAME) is not wert:
            d["tools"][NAME] = wert
            zugang._speichern(d)


def wer(cookie_kopf):
    """Welches Gerät der Liste fragt? Übernimmt dabei, wenn der Gast-Modus von einem anderen Tool aus geschaltet wurde."""
    if not da():
        return NIEMAND
    try:
        w = zugang.wer(cookie_kopf)
        if w.an != _einstellung("gast_modus", "1") and isinstance(zugang._lesen()["tools"].get(NAME), bool):
            _merken("gast_modus", w.an)
        return w
    except OSError as e:
        print(f"Gemeinsame Geräteliste nicht lesbar ({e}), es gilt nur das Passwort", file=sys.stderr, flush=True)
        return NIEMAND


def gilt(w):
    """Ist dieses Gerät dadurch als Betreiber angemeldet?"""
    return bool(w.geraet) and an() and anmeldung.eingerichtet()


def sicht(w, betreiber):
    """Für die Seite /anmelden und die Karte „Anmeldung“. Die Geräte sieht nur ein Gerät, das selbst in der Liste steht."""
    out = {"app": NAME, "da": da()}
    if da():
        out.update(zugang.sicht(w), aktiv=an())
    elif zugang._gem["fehler"] and betreiber:
        out["fehler"] = zugang._gem["fehler"]
    return {**out, "admin": betreiber}


def anfrage(body, w, adresse, host):
    """POST /api/zugang: (Antwort, Set-Cookie oder None). Wer darf, prüft der Baustein; ein Gast erreicht nur mit einer Karte etwas."""
    if not da():
        raise ValueError("Hier ist keine gemeinsame Geräteliste eingehängt")
    if body.get("aktion") not in AKTIONEN:
        raise ValueError("Unbekannte Aktion")
    try:
        antwort, kopf = zugang.anfrage(body, w, adresse, host)
    except OSError as e:
        raise ValueError(f"Die gemeinsame Geräteliste ist nicht beschreibbar ({e.strerror})") from None
    return antwort, kopf


def schalten(body):
    """Betreiber: Liste hier verwenden oder nicht. In den anderen Tools ändert sich nichts."""
    if not isinstance(body.get("an"), bool):
        raise ValueError("an: ja oder nein")
    _merken("geraeteliste", body["an"])
    return {"ok": True}


def konten_einstellen(body):
    """Wie konten.einstellen; der Gast-Modus steht zuerst in der Liste, sonst nähme die nächste Anfrage ihn von dort zurück."""
    if da() and isinstance(body.get("an"), bool):
        try:
            _gast_modus_eintragen(body["an"])
        except OSError as e:
            raise ValueError(f"Die gemeinsame Geräteliste ist nicht beschreibbar ({e.strerror})") from None
    return konten.einstellen(body)
