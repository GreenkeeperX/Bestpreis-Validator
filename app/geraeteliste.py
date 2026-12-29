"""Freigeschaltete Geräte: Wer eines benutzt, ist der Betreiber, alle anderen sind Gäste. Ein Passwort braucht es dafür nicht.

Die Liste führt der Baustein app/zugang.py, der mit anmelden.html in allen Schwesterprojekten gleich ist und hier unverändert liegt. Ist der
Ordner /geraete eingehängt, ist es eine Liste für alle Tools, sonst die eigene im Datenordner. Im Baustein darf bei ausgeschaltetem Gast-Modus
jeder alles. Hier sieht dann ohne Anmeldung niemand etwas. Deshalb gilt nur die eine Auskunft, welches Gerät fragt (`Wer.geraet`), nie `Wer.admin`.

- Das erste Gerät schaltet der Startcode aus dem Protokoll des Containers frei, weitere ein Kurzcode oder ein anderes Tool. Ohne Code
  kommt niemand hinein, auch nicht in eine leere oder beschädigte Liste.
- Fällt der gemeinsame Ordner nach einem Neustart weg, gilt wie in den anderen Tools die letzte Kopie der Liste weiter.
- Wer ein Passwort festgelegt hat, kann die Geräte abschalten (Einstellung `geraeteliste`); ohne Passwort gelten sie immer.
- An und Aus des Gast-Modus zeigen und schalten auch die anderen Tools. Der Wert in der Liste und der eigene folgen einander.
"""
import sys

from . import anmeldung, konten, zugang

NAME = "Kaufzentrale"
zugang.einrichten(NAME, "kaufzentrale_geraet")

# Was die Seite /anmelden und die Einstellungen brauchen. „freischalten“ macht dieses Modul selbst, den Gast-Modus schaltet konten_einstellen
AKTIONEN = frozenset("hier bitte anmelden wer_bittet reihe wach entfernen code".split())
NUR_GEMEINSAM = AKTIONEN - {"entfernen", "code"}
NIEMAND = zugang.Wer(True, False, "", None)


def da():
    """Ist der gemeinsame Ordner eingehängt und beschreibbar?"""
    return bool(zugang._gem["ordner"])


def ordner():
    """Der gemeinsame Ordner oder "". Dort liegt auch der gemeinsame Zugang zu ntfy (app/melden.py)."""
    return zugang._gem["ordner"]


def _einstellung(key, sonst):
    return konten._lesen(lambda con: konten._wert(con, key, sonst)) == "1"


def an():
    """Gelten freigeschaltete Geräte hier? Ohne Passwort immer, sonst käme niemand mehr hinein."""
    return _einstellung("geraeteliste", "1") or not anmeldung.hat_passwort()


def _merken(key, wert):
    konten._schreiben(lambda con: con.execute("INSERT OR REPLACE INTO einstellung (schluessel, wert) VALUES (?, ?)", (key, "1" if wert else "0")))


def beim_start():
    """Mit dem Ordner verbinden und den Startcode ausgeben. Ein Fehler im Ordner hält den Dienst nicht auf, dann gilt die eigene Liste."""
    zugang._gem.update(ordner="", fehler="", kopie=None)
    if not anmeldung.aktiv():
        return
    try:
        zugang.verbinden()
        if da():
            _gast_modus_eintragen(_einstellung("gast_modus", "1"))
    except OSError as e:
        zugang._gem.update(ordner="", fehler=f"Die gemeinsame Geräteliste ist nicht lesbar ({e.strerror}). Es gilt die letzte Kopie.")
        print(zugang._gem["fehler"], file=sys.stderr, flush=True)
    print(f"Startcode {zugang.startcode()} schaltet ein Gerät als Betreiber frei (gilt einmal, bis zum nächsten Start)", flush=True)


def _gast_modus_eintragen(wert):
    """Nur der eigene Eintrag. `zugang._schalte` nähme beim Einschalten auch Tools mit, in denen noch nie geschaltet wurde."""
    with zugang._sperre():
        d = zugang._lesen()
        if d["tools"].get(NAME) is not wert:
            d["tools"][NAME] = wert
            zugang._speichern(d)


def wer(cookie_kopf):
    """Welches Gerät der Liste fragt? Übernimmt dabei, wenn der Gast-Modus von einem anderen Tool aus geschaltet wurde."""
    try:
        w = zugang.wer(cookie_kopf)
        if da() and w.an != _einstellung("gast_modus", "1") and isinstance(zugang._lesen()["tools"].get(NAME), bool):
            _merken("gast_modus", w.an)
        return w
    except OSError as e:
        print(f"Gemeinsame Geräteliste nicht lesbar ({e}): bis zum Neustart gilt kein freigeschaltetes Gerät", file=sys.stderr, flush=True)
        return NIEMAND


def gilt(w):
    """Ist dieses Gerät dadurch als Betreiber angemeldet?"""
    return bool(w.geraet) and an()


def sicht(w, betreiber):
    """Für die Seite /anmelden und die Karte „Anmeldung“. Die Geräte sieht nur ein Gerät, das selbst in der Liste steht."""
    out = {**zugang.sicht(w), "da": da(), "aktiv": an(), "admin": betreiber}
    out.pop("fehler", None)                             # im Baustein sieht ihn bei ausgeschaltetem Gast-Modus jeder
    if zugang._gem["fehler"] and betreiber:
        out["fehler"] = zugang._gem["fehler"]
    return out


def _freischalten(body, w, adresse, host):
    """Mit Startcode oder Kurzcode. Nicht über den Baustein: Der schaltete dabei den Gast-Modus ein, auch in anderen Tools."""
    if w.geraet:
        return sicht(w, True), None
    with zugang._sperre():
        d = zugang._lesen()
        if len(d["geraete"]) >= zugang.GERAETE_MAX:     # vor dem Prüfen: sonst wäre der Code verbraucht
            raise ValueError(f"Höchstens {zugang.GERAETE_MAX} Geräte. Bitte zuerst eines entfernen.")
        zugang.pruefen(body.get("code"), adresse, zugang._nehmen)
        geraet, kopf = zugang._neu(d, body.get("name"), zugang._host("//" + host.lower()))
        zugang._speichern(d)
    return sicht(zugang.Wer(True, True, geraet, None), True), kopf


def anfrage(body, w, adresse, host):
    """POST /api/zugang: (Antwort, Set-Cookie oder None). Wer darf, prüft der Baustein; ein Gast erreicht nur mit einer Karte etwas."""
    was = body.get("aktion")
    if was not in AKTIONEN and was != "freischalten":
        raise ValueError("Unbekannte Aktion")
    if was in NUR_GEMEINSAM and not da():
        raise ValueError("Hier ist keine gemeinsame Geräteliste eingehängt")
    if was in ("freischalten", "code") and not an():
        raise ValueError("Freigeschaltete Geräte sind hier ausgeschaltet, es gilt nur das Passwort.")
    try:
        return _freischalten(body, w, adresse, host) if was == "freischalten" else zugang.anfrage(body, w, adresse, host)
    except OSError as e:
        raise ValueError(f"Die Geräteliste ist nicht beschreibbar ({e.strerror})") from None


def schalten(body):
    """Betreiber: Geräte hier gelten lassen oder nur das Passwort. In den anderen Tools ändert sich nichts."""
    if not isinstance(body.get("an"), bool):
        raise ValueError("an: ja oder nein")
    if not body["an"] and not anmeldung.hat_passwort():
        raise ValueError("Lege zuerst ein Passwort fest, sonst kommst du nicht mehr hinein")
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
