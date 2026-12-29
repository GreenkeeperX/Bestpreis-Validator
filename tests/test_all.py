"""Alle Tests ohne Netz und ohne Fremdpakete: python3 -m unittest tests.test_all"""
import base64
import datetime
import gzip
import io
import json
import os
import re
import shutil
import tempfile
import threading
import unittest
import unittest.mock
import urllib.error
import urllib.request
import zipfile

_TMP = tempfile.mkdtemp(prefix="kaufzentrale-test-")
os.environ["DATA_DIR"] = _TMP

from app import abruf, anmeldung, betrieb, db, geld, geraeteliste, importe, konten, lesen, links, melden, ntfy, server, vorhaben, zugang  # noqa: E402
from tests.gemeinsame_geraete import GemeinsameGeraete, Tool  # noqa: E402,F401 (der Baustein bringt seine Tests mit)


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


def leeren():
    db.migrate()
    con = db.connect()
    con.execute("DELETE FROM vorhaben")
    con.execute("DELETE FROM quelle")
    con.execute("DELETE FROM probe")
    con.close()


SEITEN = os.path.join(os.path.dirname(__file__), "seiten")


def seite(name):
    with open(os.path.join(SEITEN, name), encoding="utf-8") as f:
        return f.read()


class GeldTest(unittest.TestCase):
    def test_formate(self):
        for text, c in [("129,99", 12999), ("129,99 €", 12999), ("1.234,56", 123456), ("1 234,56 €", 123456),
                        ("12,-", 1200), ("EUR 5", 500), ("1,234.56", 123456), ("19.9", 1990), ("0", 0), ("€ 3,5", 350)]:
            self.assertEqual(geld.cents(text), c, text)

    def test_leer_und_falsch(self):
        self.assertIsNone(geld.cents(""))
        self.assertIsNone(geld.cents(None))
        for bad in ("1,299", "abc", "-5", "12,345,67"):
            with self.assertRaises(ValueError, msg=bad):
                geld.cents(bad)

    def test_wert_int_sind_cent(self):
        self.assertEqual(geld.wert(1299), 1299)
        self.assertEqual(geld.wert("12,99"), 1299)
        self.assertIsNone(geld.wert(""))

    def test_text(self):
        self.assertEqual(geld.text(123456), "1.234,56 €")
        self.assertEqual(geld.text(None), "–")


class LinksTest(unittest.TestCase):
    def test_amazon_wird_kurz(self):
        url, key = links.clean("https://www.amazon.de/Philips-Airfryer/dp/B0ABCDEFGH/ref=sr_1_3?tag=x-21&th=1")
        self.assertEqual(url, "https://www.amazon.de/dp/B0ABCDEFGH")
        self.assertEqual(key, links.clean("https://amazon.de/dp/B0ABCDEFGH?psc=1")[1])

    def test_tracking_weg(self):
        url, _ = links.clean("https://www.geizhals.de/foo-a123.html?utm_source=x&hloc=de")
        self.assertNotIn("utm_", url)
        self.assertIn("hloc=de", url)

    def test_ohne_schema_und_unsicher(self):
        self.assertTrue(links.clean("www.idealo.de/x")[0].startswith("https://"))
        for bad in ("javascript:alert(1)", "ftp://x.de", "https://user:pw@shop.de/", "https://x"):
            with self.assertRaises(ValueError, msg=bad):
                links.clean(bad)

    def test_shop(self):
        self.assertEqual(links.shop("https://www.amazon.de/dp/B0ABCDEFGH"), "Amazon")
        self.assertEqual(links.shop("https://www.kleinerladen.de/x"), "Kleinerladen")


class BewertungTest(unittest.TestCase):
    P = [
        {"id": 1, "shop": "A", "betrag": 10000, "versand": 0, "am": "2026-11-01", "url": ""},
        {"id": 2, "shop": "A", "betrag": 12000, "versand": 0, "am": "2026-11-20", "url": ""},   # jünger zählt
        {"id": 3, "shop": "B", "betrag": 11000, "versand": 499, "am": "2026-11-25", "url": ""},
        {"id": 4, "shop": "C", "betrag": 9000, "versand": None, "am": "2026-11-25", "url": ""},
    ]

    def test_juengster_je_shop_und_bester(self):
        b = vorhaben.bewertung(self.P, None, "2026-12-01")
        # Bekannter Versand vor unbekanntem, auch wenn der unbekannte billiger aussieht
        self.assertEqual([p["id"] for p in b["aktuell"]], [3, 2, 4])
        self.assertEqual(b["bester"]["id"], 3)
        self.assertEqual(b["bester"]["gesamt"], 11499)
        self.assertEqual(b["tief"], 10000)                    # 9000 zählt nicht: Versand unbekannt
        nur_offen = vorhaben.bewertung(self.P[3:], None, "2026-12-01")
        self.assertTrue(nur_offen["bester"]["versand_offen"])

    def test_ziel_nur_mit_bekanntem_versand(self):
        b = vorhaben.bewertung(self.P[3:], 9500, "2026-12-01")
        self.assertEqual(b["abstand"], -500)
        self.assertFalse(b["ziel_erreicht"])
        b = vorhaben.bewertung(self.P[:3], 11500, "2026-12-01")
        self.assertTrue(b["ziel_erreicht"])

    def test_veraltet(self):
        b = vorhaben.bewertung(self.P[:1], None, "2026-12-15")
        self.assertTrue(b["bester"]["veraltet"])
        self.assertEqual(b["bester"]["alter"], 44)

    def test_leer(self):
        self.assertIsNone(vorhaben.bewertung([], 100)["bester"])


class VorhabenTest(unittest.TestCase):
    def setUp(self):
        leeren()

    def test_schnell_mit_adresse(self):
        vid = vorhaben.schnell("https://www.amazon.de/Philips-Airfryer-XXL/dp/B0ABCDEFGH?tag=x")["id"]
        v = vorhaben.eins(vid)
        self.assertEqual(v["titel"], "Philips Airfryer XXL")
        self.assertEqual(v["status"], "eingang")
        self.assertEqual(v["links"][0]["url"], "https://www.amazon.de/dp/B0ABCDEFGH")

    def test_preise_und_status(self):
        vid = vorhaben.speichern({"titel": "Monitor", "ziel": "300", "status": "aktiv"})["id"]
        vorhaben.preis_neu({"vorhaben": vid, "shop": "A", "betrag": "299,00", "versand": "0"})
        vorhaben.preis_neu({"vorhaben": vid, "shop": "B", "betrag": "289,00"})
        v = vorhaben.eins(vid)
        self.assertEqual(v["bester"]["shop"], "A")          # B ist billiger, aber ohne Versand
        self.assertTrue(v["ziel_erreicht"])           # 299 € inkl. Versand <= 300 €
        vorhaben.speichern({"id": vid, "status": "gekauft", "bezahlt": "299"})
        v = vorhaben.eins(vid)
        self.assertEqual(v["bezahlt"], 29900)
        self.assertTrue(v["gekauft_am"])
        self.assertEqual(v["titel"], "Monitor")

    def test_zukunft_und_fehler(self):
        vid = vorhaben.speichern({"titel": "X"})["id"]
        with self.assertRaises(ValueError):
            vorhaben.preis_neu({"vorhaben": vid, "shop": "A", "betrag": "1", "am": "2999-01-01"})
        with self.assertRaises(ValueError):
            vorhaben.speichern({"titel": ""})
        with self.assertRaises(LookupError):
            vorhaben.eins(999999)

    def test_link_doppelt(self):
        vid = vorhaben.speichern({"titel": "X", "url": "https://shop.de/a?utm_source=x"})["id"]
        self.assertFalse(vorhaben.link_neu({"vorhaben": vid, "url": "https://shop.de/a"})["neu"])

    def test_sammel_und_loeschen_kaskade(self):
        a = vorhaben.speichern({"titel": "A"})["id"]
        b = vorhaben.speichern({"titel": "B", "url": "https://shop.de/b"})["id"]
        vorhaben.preis_neu({"vorhaben": b, "shop": "S", "betrag": "5"})
        self.assertEqual(vorhaben.sammel({"ids": [a, b], "aktion": "kategorie", "wert": "Küche"})["geaendert"], 2)
        self.assertEqual(vorhaben.kategorien(), ["Küche"])
        vorhaben.sammel({"ids": [b], "aktion": "loeschen"})
        con = db.connect()
        self.assertEqual(con.execute("SELECT count(*) FROM preis").fetchone()[0], 0)
        self.assertEqual(con.execute("SELECT count(*) FROM link").fetchone()[0], 0)
        con.close()
        with self.assertRaises(ValueError):
            vorhaben.sammel({"ids": [a], "aktion": "status", "wert": "quatsch"})


def _xlsx(rows):
    """Kleinste gültige xlsx mit gemeinsamen Zeichenketten, wie Excel sie schreibt."""
    strings, cells = [], []
    for r, row in enumerate(rows, 1):
        cs = []
        for c, val in enumerate(row):
            ref = f"{'ABCDEFGH'[c]}{r}"
            if isinstance(val, (int, float)):
                cs.append(f'<c r="{ref}"><v>{val}</v></c>')
            else:
                strings.append(val)
                cs.append(f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>')
        cells.append(f'<row r="{r}">{"".join(cs)}</row>')
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                                      '<sheets><sheet name="T" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/sharedStrings.xml", f'<sst {ns}>' + "".join(f"<si><t>{s}</t></si>" for s in strings) + "</sst>")
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet {ns}><sheetData>{"".join(cells)}</sheetData></worksheet>')
    return buf.getvalue()


class EinlesenTest(unittest.TestCase):
    def setUp(self):
        leeren()

    def test_text_mit_adressen(self):
        art, rows = importe.zerlegen({"text": "Kaffeemühle https://shop.de/muehle\nwww.idealo.de/preisvergleich/x\n\nnur ein Titel"})
        self.assertEqual(art, "text")
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["titel"], "Kaffeemühle")

    def test_csv_mit_kopf(self):
        text = "Artikel;Link;Preis;Kategorie\nLampe;https://shop.de/lampe;49,90;Wohnen\nTisch;;129;Wohnen\n"
        art, rows = importe.zerlegen({"text": text})
        self.assertEqual(art, "tabelle")
        self.assertEqual(rows[0]["url"], "https://shop.de/lampe")
        r = importe.vorschau({"text": text})
        self.assertEqual(r["zahl"]["neu"], 1)
        self.assertEqual(r["zahl"]["fehler"], 1)          # Preis ohne Shop oder Adresse

    def test_lesezeichen_ordner_wird_kategorie(self):
        html = ('<!DOCTYPE NETSCAPE-Bookmark-file-1><DL><p><DT><H3>Garten</H3><DL><p>'
                '<DT><A HREF="https://shop.de/schlauch">Gartenschlauch</A></DL><p></DL>')
        art, rows = importe.zerlegen({"text": html})
        self.assertEqual(art, "lesezeichen")
        self.assertEqual(rows[0]["kategorie"], "Garten")
        self.assertEqual(rows[0]["titel"], "Gartenschlauch")

    def test_xlsx(self):
        raw = _xlsx([["Titel", "URL", "Preis"], ["Kopfhörer", "https://shop.de/kh", 79.9]])
        r = importe.vorschau({"datei": base64.b64encode(raw).decode(), "name": "liste.xlsx"})
        self.assertEqual(r["art"], "xlsx")
        self.assertEqual(r["zeilen"][0]["preis"], 7990)
        self.assertEqual(r["zeilen"][0]["aktion"], "neu")

    def test_seite_und_zweiter_lauf_nur_preis(self):
        seite = json.dumps({"items": [{"titel": "Akkuschrauber", "url": "https://www.amazon.de/dp/B0ABCDEFGH", "preis": "89,99"},
                                      {"titel": "Doppelt", "url": "https://amazon.de/dp/B0ABCDEFGH?tag=y"}]})
        r = importe.vorschau({"text": seite})
        self.assertEqual(r["art"], "seite")
        self.assertEqual([z["aktion"] for z in r["zeilen"]], ["neu", "doppelt"])
        self.assertEqual(importe.uebernehmen({"zeilen": r["zeilen"][:1]})["neu"], 1)
        # Gleicher Preis am gleichen Tag: übersprungen; anderer Preis: neuer Preis am vorhandenen Vorhaben
        r2 = importe.vorschau({"text": seite})
        self.assertEqual(r2["zeilen"][0]["aktion"], "preis")
        self.assertEqual(importe.uebernehmen({"zeilen": r2["zeilen"][:1]}), {"neu": 0, "preis": 0, "uebersprungen": 1})
        r2["zeilen"][0]["preis"] = 7999
        self.assertEqual(importe.uebernehmen({"zeilen": r2["zeilen"][:1]})["preis"], 1)
        v = vorhaben.alle()[0]
        self.assertEqual(v["status"], "eingang")
        self.assertEqual(v["bester"]["betrag"], 7999)
        self.assertEqual(v["tief"], 7999)

    def test_grenzen(self):
        with self.assertRaises(ValueError):
            importe.zerlegen({"text": "x" * (importe.MAX_BYTES + 1)})
        with self.assertRaises(ValueError):
            importe.zerlegen({"art": "seite", "text": "{kaputt"})


class HostTest(unittest.TestCase):
    def test_erlaubt(self):
        for h in ("localhost:8791", "192.168.1.5:8791", "[::1]:8791", "homeserver", "nas.local", "kauf.home.arpa"):
            self.assertTrue(server.host_allowed(h, ""), h)

    def test_fremd(self):
        self.assertFalse(server.host_allowed("evil.example.com", ""))
        self.assertTrue(server.host_allowed("kauf.beispiel.de", ".beispiel.de"))


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.migrate()
        cls.srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.cookie = ""
        if not anmeldung.eingerichtet():
            anmeldung.einrichten("testpasswort")
        cls.cookie = f"{anmeldung.COOKIE}={anmeldung.anmelden('testpasswort', 'test')}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        leeren()

    def req(self, path, body=None, headers=None, cookie=True):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        h = {"Content-Type": "application/json"} if body is not None else {}
        if cookie:
            h["Cookie"] = self.cookie
        h.update(headers or {})
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=h)) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def test_seite_und_dateien(self):
        code, body, h = self.req("/")
        self.assertEqual(code, 200)
        self.assertIn(b"js/basis.js?v=", body)
        self.assertIn("frame-ancestors 'none'", h["Content-Security-Policy"])
        self.assertEqual(self.req("/js/start.js")[0], 200)
        self.assertEqual(self.req("/js/../server.py")[0], 404)
        self.assertEqual(json.loads(self.req("/healthz")[1])["ok"], True)

    def test_ablauf(self):
        code, body, _ = self.req("/api/vorhaben/schnell", {"text": "Staubsauger"})
        self.assertEqual(code, 200)
        vid = json.loads(body)["id"]
        self.assertEqual(self.req("/api/preis/neu", {"vorhaben": vid, "shop": "A", "betrag": "199,00", "versand": ""})[0], 200)
        stand = json.loads(self.req("/api/stand")[1])
        self.assertEqual(stand["vorhaben"][0]["bester"]["gesamt"], 19900)
        self.assertEqual(json.loads(self.req(f"/api/vorhaben/{vid}")[1])["titel"], "Staubsauger")
        code, body, h = self.req("/api/export.csv")
        self.assertTrue(body.startswith("﻿".encode()))
        self.assertIn("Staubsauger;Eingang", body.decode("utf-8-sig"))
        exp = json.loads(self.req("/api/export.json")[1])
        self.assertEqual(len(exp["vorhaben"][0]["verlauf"]), 1)

    def test_fehlerantworten(self):
        self.assertEqual(self.req("/api/vorhaben/12345")[0], 404)
        self.assertEqual(self.req("/api/vorhaben/speichern", {"titel": ""})[0], 400)
        self.assertEqual(self.req("/api/vorhaben/speichern", b"titel=x", {"Content-Type": "application/x-www-form-urlencoded"})[0], 400)
        self.assertEqual(self.req("/api/gibtsnicht", {})[0], 404)

    def test_fremde_seite_und_host(self):
        code, _, _ = self.req("/api/vorhaben/schnell", {"text": "x"}, {"Origin": "https://evil.example.com"})
        self.assertEqual(code, 403)
        code, _, _ = self.req("/api/vorhaben/schnell", {"text": "x"}, {"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(code, 403)
        self.assertEqual(self.req("/api/stand", headers={"Host": "evil.example.com"})[0], 421)

    def test_sicherung(self):
        self.req("/api/vorhaben/schnell", {"text": "Etwas"})
        code, body, _ = self.req("/api/sicherung/jetzt", {})
        self.assertEqual(code, 200)
        name = json.loads(body)["name"]
        code, raw, _ = self.req(f"/api/sicherung/{name}")
        self.assertEqual(code, 200)
        self.assertTrue(raw.startswith(b"SQLite format 3"))
        self.assertEqual(self.req("/api/sicherung/fremd.db")[0], 404)

    def test_ohne_sitzung_gesperrt(self):
        self.assertEqual(self.req("/api/stand", cookie=False)[0], 401)
        self.assertEqual(self.req("/api/export.csv", cookie=False)[0], 401)
        self.assertEqual(self.req("/api/vorhaben/schnell", {"text": "x"}, cookie=False)[0], 401)
        self.assertEqual(self.req("/api/stand", headers={"Cookie": f"{anmeldung.COOKIE}=falsch"})[0], 401)
        # offen bleiben Oberfläche, Zustand und Status der Anmeldung
        self.assertEqual(self.req("/", cookie=False)[0], 200)
        self.assertEqual(self.req("/healthz", cookie=False)[0], 200)
        st = json.loads(self.req("/api/anmeldung", cookie=False)[1])
        self.assertEqual(st, {"aktiv": True, "eingerichtet": True, "angemeldet": False, "gast": True, "probe": False, "konto": None, "frei": True,
                              "liste": False, "passwort": True, "geraete": True, "gemeinsam": False})

    def test_anmelden_ueber_http(self):
        code, _, h = self.req("/api/anmeldung", {"passwort": "falsch"}, cookie=False)
        self.assertEqual(code, 403)
        code, _, h = self.req("/api/anmeldung", {"passwort": "testpasswort"}, cookie=False)
        self.assertEqual(code, 200)
        c = h["Set-Cookie"]
        self.assertIn("HttpOnly", c)
        self.assertIn("SameSite=Strict", c)
        self.assertNotIn("Secure", c)
        token = c.split(";")[0]
        self.assertEqual(self.req("/api/stand", headers={"Cookie": token})[0], 200)
        # Anmeldung von fremder Seite abgewiesen
        self.assertEqual(self.req("/api/anmeldung", {"passwort": "testpasswort"}, {"Origin": "https://evil.example.com"}, cookie=False)[0], 403)
        # Hinter HTTPS-Proxy: Secure
        _, _, h = self.req("/api/anmeldung", {"passwort": "testpasswort"}, {"X-Forwarded-Proto": "https"}, cookie=False)
        self.assertIn("Secure", h["Set-Cookie"])
        # Abmelden löscht nur diese Sitzung
        code, _, h = self.req("/api/anmeldung/abmelden", {}, {"Cookie": token}, cookie=False)
        self.assertIn("Max-Age=0", h["Set-Cookie"])
        self.assertEqual(self.req("/api/stand", headers={"Cookie": token})[0], 401)
        self.assertEqual(self.req("/api/stand")[0], 200)
        # Festlegen darf nur der Betreiber, und nur einmal
        self.assertEqual(self.req("/api/anmeldung/einrichten", {"passwort": "nochmalneu1"}, cookie=False)[0], 401)
        self.assertEqual(self.req("/api/anmeldung/einrichten", {"passwort": "nochmalneu1"})[0], 403)


class ProxyTest(unittest.TestCase):
    def test_echte_adresse(self):
        f = server.echte_adresse
        # ohne TRUSTED_PROXY zählt nur die direkte Adresse, der Kopf ist frei erfunden
        self.assertEqual(f("172.18.0.5", "203.0.113.9", ""), "172.18.0.5")
        # vom vertrauten Proxy: letzter fremder Eintrag
        self.assertEqual(f("172.18.0.5", "203.0.113.9", "172.18.0.0/16"), "203.0.113.9")
        self.assertEqual(f("172.18.0.5", "1.2.3.4, 198.51.100.20", "172.18.0.0/16"), "198.51.100.20")
        self.assertEqual(f("172.18.0.5", "198.51.100.20, 172.18.0.7", "172.18.0.0/16"), "198.51.100.20")
        self.assertEqual(f("::ffff:172.18.0.5", "198.51.100.20", "172.18.0.5"), "198.51.100.20")
        # fremder Absender mit Kopf: Kopf zählt nicht
        self.assertEqual(f("198.51.100.30", "203.0.113.99", "172.18.0.0/16"), "198.51.100.30")
        # Unsinn oder fehlender Kopf: Proxy-Adresse
        self.assertEqual(f("172.18.0.5", "quatsch", "172.18.0.0/16"), "172.18.0.5")
        self.assertEqual(f("172.18.0.5", None, "172.18.0.0/16"), "172.18.0.5")
        self.assertEqual(f("172.18.0.5", "203.0.113.9", "kein-netz, 172.18.0.5"), "203.0.113.9")


class AnmeldungTest(unittest.TestCase):
    def setUp(self):
        db.migrate()
        con = db.connect()
        con.execute("DELETE FROM einstellung")
        con.execute("DELETE FROM sitzung")
        con.close()
        anmeldung._fehl.clear()

    def tearDown(self):
        self.setUp()
        os.environ.pop("ANMELDUNG_ZURUECKSETZEN", None)

    def test_einrichten_und_hash(self):
        with self.assertRaises(ValueError):
            anmeldung.einrichten("kurz")
        token = anmeldung.einrichten("geheim123")
        self.assertTrue(anmeldung.pruefen(token))
        con = db.connect()
        wert = con.execute("SELECT wert FROM einstellung WHERE schluessel='passwort'").fetchone()[0]
        gespeichert = con.execute("SELECT hash FROM sitzung").fetchone()[0]
        con.close()
        self.assertTrue(wert.startswith("scrypt$"))
        self.assertNotIn("geheim123", wert)
        self.assertNotEqual(gespeichert, token)
        with self.assertRaises(PermissionError):
            anmeldung.einrichten("anderes123")

    def test_sperre_nach_fehlversuchen(self):
        anmeldung.einrichten("geheim123")
        for _ in range(5):
            with self.assertRaises(PermissionError):
                anmeldung.anmelden("falsch", "1.2.3.4")
        with self.assertRaisesRegex(PermissionError, "warten"):
            anmeldung.anmelden("geheim123", "1.2.3.4")
        self.assertTrue(anmeldung.anmelden("geheim123", "5.6.7.8"))      # andere Adresse nicht betroffen

    def test_aendern_meldet_andere_ab(self):
        t1 = anmeldung.einrichten("geheim123")
        t2 = anmeldung.anmelden("geheim123", "a")
        with self.assertRaises(PermissionError):
            anmeldung.aendern("falsch", "neuesgeheim", "a")
        t3 = anmeldung.aendern("geheim123", "neuesgeheim", "a")
        self.assertFalse(anmeldung.pruefen(t1))
        self.assertFalse(anmeldung.pruefen(t2))
        self.assertTrue(anmeldung.pruefen(t3))
        self.assertTrue(anmeldung.anmelden("neuesgeheim", "a"))

    def test_ablauf_und_zuruecksetzen(self):
        token = anmeldung.einrichten("geheim123")
        con = db.connect()
        con.execute("UPDATE sitzung SET zuletzt = '2000-01-01T00:00:00+00:00'")
        con.close()
        self.assertFalse(anmeldung.pruefen(token))
        self.assertFalse(anmeldung.zuruecksetzen_beim_start())
        os.environ["ANMELDUNG_ZURUECKSETZEN"] = "1"
        self.assertTrue(anmeldung.zuruecksetzen_beim_start())
        self.assertFalse(anmeldung.eingerichtet())



class LesenTest(unittest.TestCase):
    def check(self, name, zustand, betrag=None, url="https://shop.example/x", **mehr):
        e = lesen.lesen(seite(name), url)
        z, k, grund = lesen.entscheiden(e)
        self.assertEqual(z, zustand, (name, grund, e))
        if betrag is not None:
            self.assertEqual(k["betrag"], betrag, name)
        for key, wert in mehr.items():
            self.assertEqual(k[key] if key in ("versand", "methode", "art") else e[key], wert, (name, key))
        return e, grund

    def test_beispielseiten(self):
        self.check("jsonld-einfach.html", "ok", 12999, versand=499, methode="jsonld", ean="4006381333931", verfuegbar=True,
                   titel="Beispiel-Kopfhörer X1")
        self.check("jsonld-aehnliche.html", "ok", 24900)                      # Hauptprodukt über die kanonische Adresse
        self.check("microdata.html", "ok", 5990, methode="microdata", ean="4012345678901")   # Streichpreis übergangen
        self.check("meta.html", "ok", 1999, methode="meta", titel="Kabel K3")
        self.check("vergleich-ab.html", "ok", 8990, art="ab", ean="4011111111118")
        self.check("varianten.html", "ok", 1200, url="https://shop.example/t-shirt?variant=2")
        self.check("nicht-lieferbar.html", "ok", 49900, verfuegbar=False)
        self.check("muster.html", "pruefen", 129900, methode="muster")       # nicht der alte Preis 1.499,00
        _, grund = self.check("jsonld-mehrdeutig.html", "nichts")
        self.assertIn("mehrere Produkte", grund)
        _, grund = self.check("dollar.html", "nichts")
        self.assertIn("USD", grund)
        e, _ = self.check("text-ausverkauft.html", "ok", 950)
        self.assertIsNone(e["verfuegbar"])                                     # Text allein ist nur ein Hinweis
        self.assertTrue(any("ausverkauft" in h for h in e["hinweise"]))

    def test_varianten_ohne_passende_adresse(self):
        z, k, grund = lesen.entscheiden(lesen.lesen(seite("varianten.html"), "https://shop.example/t-shirt"))
        self.assertEqual((z, k["betrag"]), ("pruefen", 1000))
        self.assertIn("verschiedene Preise", grund)

    def test_anker_und_ausreisser(self):
        e = lesen.lesen(seite("muster.html"))
        self.assertEqual(lesen.entscheiden(e, bevorzugt="muster")[0], "ok")
        e = lesen.lesen(seite("jsonld-einfach.html"))
        self.assertEqual(lesen.entscheiden(e, zuletzt=12999 * 4)[0], "pruefen")
        self.assertEqual(lesen.entscheiden(e, zuletzt=13999)[0], "ok")

    def test_uneinig(self):
        html = seite("jsonld-einfach.html").replace("</head>", '<meta property="product:price:amount" content="99.00"></head>')
        z, k, grund = lesen.entscheiden(lesen.lesen(html))
        self.assertEqual((z, grund), ("pruefen", "Leser sind sich nicht einig"))

    def test_betraege(self):
        self.assertEqual(lesen.schema_betrag("1299.00"), 129900)
        self.assertEqual(lesen.schema_betrag(19.99), 1999)
        self.assertEqual(lesen.schema_betrag("1.299,00 €"), 129900)
        self.assertIsNone(lesen.schema_betrag("0"))
        self.assertIsNone(lesen.schema_betrag("gratis"))
        self.assertIsNone(lesen.schema_betrag(True))

    def test_kaputtes_html(self):
        e = lesen.lesen("<html><div class='price'>12,99 €<script type='application/ld+json'>{kaputt", "")
        self.assertEqual(lesen.entscheiden(e)[0], "pruefen")


class AbrufTest(unittest.TestCase):
    def setUp(self):
        leeren()
        self.seiten = {}
        self.aufrufe = []
        abruf.HOLEN = self.holen
        self.vid = vorhaben.speichern({"titel": "Kopfhörer X1", "status": "aktiv", "url": "https://shop.example/p/kopfhoerer-x1"})["id"]
        self.lid = vorhaben.eins(self.vid)["links"][0]["id"]

    def tearDown(self):
        abruf.HOLEN = abruf.holen

    def holen(self, url):
        self.aufrufe.append(url)
        x = self.seiten.get(url, abruf.Fehler("keine Verbindung: Test"))
        if isinstance(x, Exception):
            raise x
        return x if isinstance(x, tuple) else (url, x)

    def test_adressen(self):
        for url in ("http://127.0.0.1/", "http://172.16.0.1/x", "http://[::1]/", "http://localhost/", "http://router.lan/",
                    "ftp://shop.example/", "http://shop.example:8080/", "http://user:pw@shop.example/"):
            with self.assertRaises(abruf.Fehler, msg=url):
                abruf.adresse_pruefen(url)
        self.assertEqual(links.hauptdomain("https://www.shop.example.de/p"), "example.de")
        self.assertEqual(links.hauptdomain("https://a.b.example.co.uk/"), "example.co.uk")

    def test_pruefseite(self):
        self.assertTrue(abruf.pruefseite(seite("pruefseite.html")))
        self.assertFalse(abruf.pruefseite(seite("jsonld-einfach.html")))
        self.assertFalse(abruf.pruefseite("<p>captcha</p>" + "x" * 70_000))     # große Seite: Wort allein reicht nicht

    def test_preis_eintragen(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = seite("jsonld-einfach.html")
        self.assertEqual(abruf.link_pruefen(self.lid)["zustand"], "ok")
        abruf.link_pruefen(self.lid)                                           # gleicher Tag: kein zweiter Preis
        v = vorhaben.eins(self.vid)
        self.assertEqual(len(v["verlauf"]), 1)
        p = v["verlauf"][0]
        self.assertEqual((p["betrag"], p["versand"], p["quelle"], p["methode"], p["lieferbar"]), (12999, 499, "abruf", "jsonld", 1))
        self.assertEqual(v["bester"]["id"], p["id"])
        self.assertEqual(v["ean"], "4006381333931")
        self.assertEqual(v["links"][0]["p_zustand"], "ok")
        self.assertTrue(v["links"][0]["p_faellig"] > db.now())

    def test_nicht_lieferbar_nie_bester(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = seite("nicht-lieferbar.html")
        abruf.link_pruefen(self.lid)
        vorhaben.preis_neu({"vorhaben": self.vid, "shop": "Teurer", "betrag": "599,00", "versand": "0"})
        v = vorhaben.eins(self.vid)
        self.assertEqual(v["bester"]["shop"], "Teurer")
        self.assertTrue(v["preise"][-1]["nicht_lieferbar"])

    def test_sperre_und_ruhe(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = abruf.Fehler("Shop lehnt ab (429)", "gesperrt", 429, 3 * 86400)
        self.assertEqual(abruf.link_pruefen(self.lid)["zustand"], "gesperrt")
        q = abruf.quellen()["quellen"][0]
        self.assertEqual((q["host"], q["status"]), ("shop.example", "gesperrt"))
        self.assertTrue(q["ruht"].startswith("ruht bis"))
        self.assertGreater(q["ruhe_bis"], abruf._iso(abruf._jetzt() + abruf.datetime.timedelta(days=2)))   # Retry-After 3 Tage
        # die Warteschlange und der Verbindungstest fassen den Shop nicht an
        abruf.jetzt_pruefen({"vorhaben": self.vid})
        self.assertFalse(abruf.schritt())
        n = len(self.aufrufe)
        self.assertFalse(abruf.test({"url": "https://shop.example/anderes"})["ok"])
        self.assertEqual(len(self.aufrufe), n)

    def test_fehlerstufen(self):
        for _ in range(2):
            abruf.link_pruefen(self.lid)
        self.assertFalse(abruf.quellen()["quellen"][0]["ruht"])
        abruf.link_pruefen(self.lid)                                           # dritter Fehler in Folge: 1 Stunde Pause
        self.assertTrue(abruf.quellen()["quellen"][0]["ruht"])
        self.assertEqual(vorhaben.eins(self.vid)["verlauf"], [])

    def test_abstand_je_shop(self):
        vorhaben.link_neu({"vorhaben": self.vid, "url": "https://shop.example/p/kopfhoerer-x1-schwarz"})
        vorhaben.link_neu({"vorhaben": self.vid, "url": "https://anderer.example/k-x1"})
        for u in ("https://shop.example/p/kopfhoerer-x1", "https://shop.example/p/kopfhoerer-x1-schwarz", "https://anderer.example/k-x1"):
            self.seiten[u] = seite("jsonld-einfach.html")
        self.assertTrue(abruf.schritt())
        self.assertTrue(abruf.schritt())
        self.assertFalse(abruf.schritt())                                      # zweiter Link bei shop.example muss warten
        self.assertEqual({links.hauptdomain(u) for u in self.aufrufe}, {"shop.example", "anderer.example"})

    def test_vorschlag(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = seite("muster.html")
        self.assertEqual(abruf.link_pruefen(self.lid)["zustand"], "pruefen")
        self.assertEqual(vorhaben.eins(self.vid)["verlauf"], [])
        self.assertEqual([v["vorschlaege"] for v in vorhaben.alle()], [1])
        abruf.vorschlag({"link": self.lid, "uebernehmen": True})
        v = vorhaben.eins(self.vid)
        self.assertEqual(v["verlauf"][0]["betrag"], 129900)
        self.assertEqual(v["links"][0]["methode"], "muster")
        self.assertEqual(abruf.link_pruefen(self.lid)["zustand"], "ok")      # der bestätigte Leser gilt jetzt
        with self.assertRaises(LookupError):
            abruf.vorschlag({"link": self.lid})

    def test_umleitung_auf_anderes_produkt(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = ("https://shop.example/p/nachfolger-x2", seite("jsonld-einfach.html"))
        r = abruf.link_pruefen(self.lid)
        self.assertEqual((r["zustand"], r["grund"]), ("pruefen", "Adresse leitet auf eine andere Seite um"))

    def test_verbindungstest_speichert_nichts(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = seite("jsonld-einfach.html")
        r = abruf.test({"url": "https://shop.example/p/kopfhoerer-x1?utm_source=x"})
        self.assertEqual((r["ok"], r["zustand"], r["kandidat"]["betrag"]), (True, "ok", 12999))
        self.assertEqual(vorhaben.eins(self.vid)["verlauf"], [])
        self.assertEqual(abruf.quellen()["quellen"][0]["status"], "ok")

    def test_quelle_abschalten(self):
        self.seiten["https://shop.example/p/kopfhoerer-x1"] = seite("jsonld-einfach.html")
        abruf.quelle_schalten({"host": "shop.example", "aus": True})
        self.assertFalse(abruf.schritt())
        abruf.quelle_schalten({"host": "shop.example", "aus": False})
        self.assertTrue(abruf.schritt())

    def test_migration_alter_datei(self):
        alt = os.path.join(_TMP, "alt.db")
        con = db.connect(alt)
        con.execute("CREATE TABLE link (id INTEGER PRIMARY KEY, vorhaben INTEGER, url TEXT, schluessel TEXT, shop TEXT, titel TEXT, angelegt TEXT)")
        con.execute("INSERT INTO link VALUES (1, 1, 'https://www.shop.example/a', 'k', 'Shop', '', 'x')")
        con.close()
        db.migrate(alt)
        con = db.connect(alt)
        self.assertEqual(con.execute("SELECT host FROM link").fetchone()[0], "shop.example")
        con.close()


GH = "https://geizhals.de/ssd-s1-1tb-a123456.html"


class GeizhalsTest(unittest.TestCase):
    def test_angebotsliste(self):
        e = lesen.lesen(seite("geizhals.html"), GH)
        self.assertEqual([(a["shop"], a["betrag"], a["versand"], a["lieferbar"]) for a in e["angebote"]],
                         [("Laden Süd | Marktplatz", 9200, 0, True), ("Laden Nord", 8990, 599, True), ("Laden West", 109200, 0, None),
                          ("Laden Ost", 9050, None, True)])                    # Gebrauchtes fehlt, unbekannter Versand zuletzt
        z, k, _ = lesen.entscheiden(e, bevorzugt="meta")                       # die Angebotsliste geht jedem Anker vor
        self.assertEqual((z, k["methode"], k["haendler"], k["betrag"], k["versand"]), ("ok", "vergleich", "Laden Süd | Marktplatz", 9200, 0))
        self.assertEqual((e["ean"], e["verfuegbar"]), ("4011111111118", True))

    def test_versandtexte(self):
        v = lesen.geizhals_versand
        self.assertEqual(v("PayPal\nGRATISVERSAND.\n", 100), 0)
        self.assertEqual(v("Vorkasse € 5,85 minus € 0,21 Rabatt.\nPayPal € 5,85.", 100), 585)
        self.assertEqual(v("PayPal € 6,99.\nGratisversand ab € 50,- Warenwert.", 4999), 699)
        self.assertEqual(v("PayPal € 6,99.\nGratisversand ab € 50,- Warenwert.", 5000), 0)
        self.assertIsNone(v("PayPal ab € 2,99.\nGratisversand ab € 69,- Warenwert, ausgenommen Speditionsware.", 24900))
        self.assertEqual(v("PayPal € 6,30 (€ 5,94 ab € 53,55 Warenwert).", 5000), 630)
        self.assertEqual(v("PayPal € 6,30 (€ 5,94 ab € 53,55 Warenwert).", 6000), 594)
        self.assertIsNone(v("Expressversand ab € 16,90 möglich.\nNachnahme € 9,90.", 5000))
        self.assertIsNone(v("", 5000))

    def test_ohne_liste_und_varianten(self):
        nur_meta = seite("geizhals.html").split("<h1>")[0]
        z, k, _ = lesen.entscheiden(lesen.lesen(nur_meta, GH))
        self.assertEqual((z, k["art"], k["betrag"]), ("ok", "ab", 8990))
        z, k, grund = lesen.entscheiden(lesen.lesen(seite("geizhals.html"), "https://geizhals.de/ssd-s1-v1.html"))
        self.assertEqual(z, "pruefen")
        self.assertIn("Varianten", grund)
        self.assertEqual(lesen.lesen(seite("geizhals.html"), "https://geizhals.example/x-a1.html")["angebote"], [])

    def test_abruf(self):
        leeren()
        vid = vorhaben.speichern({"titel": "SSD", "status": "aktiv", "url": GH, "ziel": "95"})["id"]
        lid = vorhaben.eins(vid)["links"][0]["id"]
        neu = "https://geizhals.de/ssd-s1-1tb-neu-a123456.html"                # umbenannt, gleiche Nummer: dasselbe Produkt
        abruf.HOLEN = lambda url: (neu, seite("geizhals.html"))
        try:
            self.assertEqual(abruf.link_pruefen(lid)["zustand"], "ok")
        finally:
            abruf.HOLEN = abruf.holen
        v = vorhaben.eins(vid)
        b = v["bester"]
        self.assertEqual((b["shop"], b["haendler"], b["gesamt"], b["versand_offen"]), ("Geizhals", "Laden Süd | Marktplatz", 9200, False))
        self.assertTrue(v["ziel_erreicht"])
        self.assertEqual(len(v["links"][0]["p_angebote"]), 4)
        self.assertEqual(vorhaben.alle()[0]["bester"]["haendler"], "Laden Süd | Marktplatz")
        vorhaben.preis_aendern({"id": b["id"], "betrag": "91,00"})
        self.assertEqual(vorhaben.eins(vid)["bester"]["haendler"], "")


class IdealoTest(unittest.TestCase):
    URL = "https://www.idealo.de/preisvergleich/OffersOfProduct/123456789_-lampe-l7.html"

    def test_angebotsliste(self):
        e = lesen.lesen(seite("idealo.html"), self.URL)
        self.assertEqual([(a["shop"], a["betrag"], a["versand"], a["lieferbar"]) for a in e["angebote"]],
                         [("Marktplatz (Lampenhaus)", 8000, 0, True), ("laden-nord.example", 7900, 699, True),
                          ("laden-west.example", 108000, 4399, True), ("laden-ost.example", 8100, None, None),
                          ("laden-weg.example", 7000, 0, False)])              # nicht lieferbar zuletzt, Gebrauchtes fehlt
        z, k, _ = lesen.entscheiden(e)
        self.assertEqual((z, k["methode"], k["haendler"], k["betrag"], k["versand"]), ("ok", "vergleich", "Marktplatz (Lampenhaus)", 8000, 0))
        self.assertEqual((e["ean"], e["verfuegbar"]), ("4011111111118", True))

    def test_sammelseite_mit_varianten(self):
        def blob(html, start):
            i = html.index(start) + len(start)
            return html[i:html.index("</script>", i)]
        html = seite("idealo.html")
        alt = blob(html, '<script type="application/ld+json">')
        gruppe = json.loads(alt)
        gruppe["hasVariant"].append({**gruppe["hasVariant"][0], "name": "Lampe L7 blau", "url": self.URL.replace("123456789", "123456790")})
        e = lesen.lesen(html.replace(alt, json.dumps(gruppe)), self.URL)
        z, _, grund = lesen.entscheiden(e)
        self.assertIn(z, ("pruefen", "nichts"))
        self.assertIn("Varianten", grund)
        self.assertEqual((e["angebote"], e["ean"]), ([], ""))

    def test_artikelnummer(self):
        self.assertEqual(lesen.artikelnummer(self.URL), "123456789")
        self.assertIsNone(lesen.artikelnummer("https://idealo.example/OffersOfProduct/1_-x.html"))
        self.assertFalse(abruf._anderes_produkt(self.URL, self.URL.replace("lampe-l7", "lampe-l7-neu")))


class VersandregelTest(unittest.TestCase):
    URL = "https://shop.example/p/kabel"

    def setUp(self):
        leeren()
        self.vid = vorhaben.speichern({"titel": "Kabel K3", "status": "aktiv", "url": self.URL})["id"]
        self.lid = vorhaben.eins(self.vid)["links"][0]["id"]
        self.html = seite("meta.html")                                         # 19,99 € ohne Versandangabe
        abruf.HOLEN = lambda url: (url, self.html)

    def tearDown(self):
        abruf.HOLEN = abruf.holen

    def preis(self):
        p = vorhaben.eins(self.vid)["verlauf"][0]
        return p["versand"], p["versand_regel"]

    def test_gilt_sofort_und_beim_abruf(self):
        abruf.link_pruefen(self.lid)
        self.assertEqual(self.preis(), (None, 0))
        self.assertEqual(abruf.versandregel_setzen({"host": "shop.example", "versand": "4,99", "frei_ab": "29"})["preise"], 1)
        self.assertEqual(self.preis(), (499, 1))
        self.html = self.html.replace("19.99", "29.00")
        abruf.link_pruefen(self.lid)
        self.assertEqual(self.preis(), (0, 1))
        abruf.versandregel_setzen({"host": "shop.example", "versand": "", "frei_ab": ""})
        self.assertEqual(self.preis(), (None, 0))                              # unbekannt, nicht 0

    def test_nur_frei_ab(self):
        abruf.versandregel_setzen({"host": "shop.example", "versand": "", "frei_ab": "29"})
        abruf.link_pruefen(self.lid)
        self.assertEqual(self.preis(), (None, 0))

    def test_seite_geht_vor_und_hand_bleibt(self):
        abruf.versandregel_setzen({"host": "shop.example", "versand": "9,99"})
        self.html = seite("jsonld-einfach.html")
        abruf.link_pruefen(self.lid)
        self.assertEqual(self.preis(), (499, 0))                               # Versand aus den Produktdaten
        vorhaben.preis_neu({"vorhaben": self.vid, "shop": "Shop", "betrag": "10", "url": self.URL})
        self.assertEqual(self.preis(), (None, 0))                              # von Hand leer gelassen heißt unbekannt

    def test_vergleichsseite_und_unsinn(self):
        for body in ({"host": "geizhals.de", "versand": "5"}, {"versand": "5"}, {"host": "shop.example", "versand": "-5"}):
            with self.assertRaises(ValueError):
                abruf.versandregel_setzen(body)


class ProtokollTest(unittest.TestCase):
    def setUp(self):
        leeren()

    def tearDown(self):
        abruf.HOLEN = abruf.holen

    def test_quote_und_text(self):
        vorhaben.speichern({"titel": "Geheimes Vorhaben", "status": "aktiv", "url": "https://shop.example/geheim"})
        abruf.HOLEN = lambda url: (url, seite("jsonld-einfach.html"))
        abruf.schritt()
        abruf.HOLEN = lambda url: (url, seite("geizhals.html"))
        self.assertTrue(abruf.test({"url": GH})["ok"])

        def sperre(url):
            raise abruf.Fehler("Shop lehnt ab (403)", "gesperrt", 403)
        abruf.HOLEN = sperre
        abruf.test({"url": "https://anderer.example/p"})
        q = {x["host"]: x["quote"] for x in abruf.quellen()["quellen"]}
        self.assertEqual((q["shop.example"]["ok"], q["shop.example"]["alle"]), (1, 1))
        self.assertEqual((q["anderer.example"]["ok"], q["anderer.example"]["gesperrt"]), (0, 1))
        p = abruf.protokoll()
        self.assertEqual(p["tests"], 2)
        for teil in ("shop.example: 1 von 1", "anderer.example: 0 von 1 (1 gesperrt)", GH, "vergleich: 92,00 €, Versand 0,00 €, angebot, Laden Süd",
                     "Versand unbekannt", "Shop lehnt ab (403)", "Angebote 4"):
            self.assertIn(teil, p["text"])
        self.assertNotIn("eheim", p["text"])                                   # weder Titel noch Adresse aus der Liste

    def test_abstand_gilt_auch_im_test(self):
        abruf.HOLEN = lambda url: (url, seite("jsonld-einfach.html"))
        self.assertTrue(abruf.test({"url": "https://shop.example/a"})["ok"])
        r = abruf.test({"url": "https://shop.example/b"})
        self.assertFalse(r["ok"])
        self.assertTrue(0 < r["warten"] <= 21)
        self.assertEqual(abruf.protokoll()["tests"], 1)

    def test_alte_proben_fallen_weg(self):
        con = db.connect()
        con.execute("INSERT INTO probe (am, host, art, zustand) VALUES ('2020-01-01T00:00:00+00:00', 'alt.example', 'abruf', 'ok')")
        con.close()
        self.assertIn("noch keine Abrufe", abruf.protokoll()["text"])
        abruf.HOLEN = lambda url: (url, "<html></html>")
        abruf.test({"url": "https://shop.example/a"})
        con = db.connect()
        self.assertEqual([r[0] for r in con.execute("SELECT host FROM probe")], ["shop.example"])
        con.close()


class AlltagTest(unittest.TestCase):
    """0.4: Rückgängig, Preis bearbeiten, Zustand, Tags, „Zu prüfen“, Herkunft."""
    def setUp(self):
        leeren()
        self.vid = vorhaben.speichern({"titel": "Kaffeemühle", "status": "aktiv", "ziel": "100", "url": "https://shop.example/muehle"})["id"]

    def sql(self, *a):
        con = db.connect()
        try:
            return con.execute(*a).fetchall()
        finally:
            con.close()

    def test_status_zurueck(self):
        geaendert = vorhaben.eins(self.vid)["geaendert"]
        marke = vorhaben.speichern({"id": self.vid, "status": "gekauft"})["zurueck"]
        self.assertTrue(vorhaben.eins(self.vid)["gekauft_am"])
        vorhaben.zurueck({"marke": marke})
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["status"], v["gekauft_am"], v["geaendert"]), ("aktiv", None, geaendert))
        with self.assertRaises(LookupError):
            vorhaben.zurueck({"marke": marke})
        self.assertIsNone(vorhaben.speichern({"id": self.vid, "status": "aktiv"})["zurueck"])      # nichts geändert

    def test_zurueck_laesst_spaeteres_stehen(self):
        marke = vorhaben.speichern({"id": self.vid, "status": "spaeter"})["zurueck"]
        vorhaben.speichern({"id": self.vid, "status": "verworfen"})
        with self.assertRaises(ValueError):
            vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["status"], "verworfen")
        # eine andere Spalte stört nicht und bleibt
        marke = vorhaben.speichern({"id": self.vid, "status": "aktiv"})["zurueck"]
        vorhaben.speichern({"id": self.vid, "notiz": "neu"})
        vorhaben.zurueck({"marke": marke})
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["status"], v["notiz"]), ("verworfen", "neu"))

    def test_loeschen_zurueck(self):
        vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": "99", "versand": "0"})
        lid = vorhaben.eins(self.vid)["links"][0]["id"]
        con = db.connect()
        con.execute("INSERT INTO pruefung (link, zustand, grund) VALUES (?, 'ok', 'x')", (lid,))
        con.close()
        vorher = vorhaben.eins(self.vid)
        marke = vorhaben.loeschen({"id": self.vid})["zurueck"]
        self.assertEqual(vorhaben.alle(), [])
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid), vorher)

    def test_loeschen_zurueck_wenn_die_nummer_vergeben_ist(self):
        vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": "99", "versand": "0"})
        marke = vorhaben.sammel({"ids": [self.vid], "aktion": "loeschen"})["zurueck"]
        neu = vorhaben.speichern({"titel": "Anderes", "url": "https://shop.example/anderes"})["id"]
        self.assertEqual(neu, self.vid)                                        # SQLite vergibt die Nummer neu
        vorhaben.zurueck({"marke": marke})
        alle = {v["titel"]: v for v in vorhaben.alle()}
        self.assertEqual(set(alle), {"Anderes", "Kaffeemühle"})
        self.assertEqual([l["url"] for l in alle["Kaffeemühle"]["links"]], ["https://shop.example/muehle"])
        self.assertEqual(alle["Kaffeemühle"]["bester"]["betrag"], 9900)
        self.assertEqual((alle["Anderes"]["bester"], len(alle["Anderes"]["links"])), (None, 1))

    def test_link_und_preis_zurueck(self):
        pid = vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": "99"})["id"]
        lid = vorhaben.eins(self.vid)["links"][0]["id"]
        for marke in (vorhaben.preis_weg({"id": pid})["zurueck"], vorhaben.link_weg({"id": lid})["zurueck"]):
            vorhaben.zurueck({"marke": marke})
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["verlauf"][0]["id"], v["links"][0]["id"]), (pid, lid))
        marke = vorhaben.link_weg({"id": lid})["zurueck"]
        vorhaben.link_neu({"vorhaben": self.vid, "url": "https://shop.example/muehle"})
        with self.assertRaises(ValueError):                                    # schon wieder da: kein zweiter Link
            vorhaben.zurueck({"marke": marke})
        self.assertEqual(len(vorhaben.eins(self.vid)["links"]), 1)

    def test_preis_aendern(self):
        pid = vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": "990", "am": "2026-12-01"})["id"]
        marke = vorhaben.preis_aendern({"id": pid, "betrag": "99,00", "versand": "4,90"})["zurueck"]
        p = vorhaben.eins(self.vid)["verlauf"][0]
        self.assertEqual((p["shop"], p["betrag"], p["versand"], p["am"]), ("A", 9900, 490, "2026-12-01"))
        vorhaben.preis_aendern({"id": pid, "versand": ""})
        self.assertIsNone(vorhaben.eins(self.vid)["verlauf"][0]["versand"])    # leer heißt unbekannt, nicht 0
        with self.assertRaises(ValueError):
            vorhaben.zurueck({"marke": marke})
        for falsch in ({"betrag": ""}, {"am": "2999-01-01"}, {"zustand": "kaputt"}):
            with self.assertRaises(ValueError):
                vorhaben.preis_aendern({"id": pid, **falsch})
        with self.assertRaises(LookupError):
            vorhaben.preis_aendern({"id": 999999, "betrag": "1"})

    def abrufen(self, html):
        abruf.HOLEN = lambda url: (url, html)
        try:
            abruf.link_pruefen(vorhaben.eins(self.vid)["links"][0]["id"])
        finally:
            abruf.HOLEN = abruf.holen

    def test_automatischer_preis_berichtigt(self):
        self.abrufen(seite("jsonld-einfach.html"))
        pid = vorhaben.eins(self.vid)["verlauf"][0]["id"]
        vorhaben.preis_aendern({"id": pid, "betrag": "120"})
        p = vorhaben.eins(self.vid)["verlauf"][0]
        self.assertEqual((p["quelle"], p["notiz"]), ("", "abgerufen, von Hand berichtigt"))
        self.abrufen(seite("jsonld-einfach.html"))                             # überschreibt die Berichtigung nicht
        self.assertIn(12000, [p["betrag"] for p in vorhaben.eins(self.vid)["verlauf"]])

    def test_zustand_gilt_fuer_naechsten_abruf(self):
        self.abrufen(seite("jsonld-einfach.html"))
        pid = vorhaben.eins(self.vid)["verlauf"][0]["id"]
        marke = vorhaben.preis_aendern({"id": pid, "zustand": "gebraucht"})["zurueck"]
        self.assertEqual(vorhaben.eins(self.vid)["verlauf"][0]["quelle"], "abruf")
        self.sql("UPDATE preis SET am = '2026-01-01'")
        self.abrufen(seite("jsonld-einfach.html"))
        self.assertEqual([p["zustand"] for p in vorhaben.eins(self.vid)["verlauf"]], ["gebraucht", "gebraucht"])
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["links"][0]["zustand"], "neu")

    def test_neuware_vor_gebrauchtem(self):
        for betrag, zustand in (("80", "gebraucht"), ("95", "neu"), ("85", "bware")):
            vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": betrag, "versand": "0", "zustand": zustand})
        v = vorhaben.eins(self.vid)
        self.assertEqual([p["zustand"] for p in v["preise"]], ["neu", "gebraucht", "bware"])      # je Zustand einer
        self.assertEqual((v["bester"]["betrag"], v["tief"]), (9500, 9500))
        self.sql("DELETE FROM preis WHERE zustand = 'neu'")
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["bester"]["zustand"], v["tief"]), ("gebraucht", 8000))

    def test_tags(self):
        vorhaben.speichern({"id": self.vid, "tags": " #Küche, umzug ,Küche;"})
        self.assertEqual(vorhaben.eins(self.vid)["tags"], ["Küche", "umzug"])
        b = vorhaben.speichern({"titel": "B", "tags": ["Umzug"]})["id"]
        self.assertEqual(vorhaben.eins(b)["tags"], ["umzug"])                  # vorhandene Schreibweise gilt
        vorhaben.speichern({"id": b, "notiz": "x"})
        self.assertEqual(vorhaben.eins(b)["tags"], ["umzug"])
        r = vorhaben.sammel({"ids": [self.vid, b], "aktion": "tag_dazu", "wert": "küche, Bad"})
        self.assertEqual(r["geaendert"], 2)
        self.assertEqual(vorhaben.eins(b)["tags"], ["umzug", "Küche", "Bad"])
        vorhaben.zurueck({"marke": r["zurueck"]})
        self.assertEqual(vorhaben.eins(b)["tags"], ["umzug"])
        self.assertEqual(vorhaben.sammel({"ids": [self.vid, b], "aktion": "tag_weg", "wert": "KÜCHE"})["geaendert"], 1)
        with self.assertRaises(ValueError):
            vorhaben.speichern({"id": b, "tags": "x" * 41})
        with self.assertRaises(ValueError):
            vorhaben.sammel({"ids": [b], "aktion": "tag_dazu", "wert": " , "})

    def gruende(self):
        return {v["id"]: v["pruefen"] for v in vorhaben.alle()}[self.vid]

    def test_zu_pruefen(self):
        self.assertEqual(self.gruende(), [])
        self.sql("UPDATE vorhaben SET geaendert = '2026-01-01T00:00:00+00:00'")
        self.assertEqual(self.gruende(), ["lange"])
        vorhaben.pruef_tage_setzen({"tage": 0})
        self.assertEqual(self.gruende(), [])
        vorhaben.pruef_tage_setzen({"tage": 30})
        vorhaben.gesehen({"id": self.vid})
        self.assertEqual(self.gruende(), [])
        self.assertEqual(vorhaben.eins(self.vid)["geaendert"], "2026-01-01T00:00:00+00:00")
        vorhaben.speichern({"id": self.vid, "wieder": "2026-01-02"})
        self.assertEqual(self.gruende(), ["faellig"])
        vorhaben.speichern({"id": self.vid, "wieder": None, "status": "eingang"})
        self.assertEqual(self.gruende(), ["eingang"])
        vorhaben.speichern({"id": self.vid, "status": "gekauft"})
        self.assertEqual(self.gruende(), [])
        with self.assertRaises(ValueError):
            vorhaben.pruef_tage_setzen({"tage": -1})

    def test_herkunft_und_tags_beim_einlesen(self):
        text = "Titel;Link;Tags\nLampe;https://shop.example/lampe;Flur, Umzug\n"
        r = importe.vorschau({"datei": base64.b64encode(text.encode()).decode(), "name": "liste.csv"})
        self.assertEqual(r["herkunft"], "liste.csv")
        importe.uebernehmen({"zeilen": r["zeilen"], "herkunft": r["herkunft"]})
        v = next(v for v in vorhaben.alle() if v["titel"] == "Lampe")
        self.assertEqual((v["herkunft"], v["tags"]), ("liste.csv", ["Flur", "Umzug"]))
        r = importe.vorschau({"text": json.dumps({"items": [{"titel": "X", "url": "https://www.amazon.de/dp/B0ABCDEFGH"}]})})
        self.assertEqual(r["herkunft"], "Seite lesen: Amazon")

    def test_abruf_nach_loeschen_traegt_nichts_ein(self):
        lid = vorhaben.eins(self.vid)["links"][0]["id"]

        def holen(url):                                                        # während des Abrufs verschwindet das Vorhaben
            vorhaben.loeschen({"id": self.vid})
            vorhaben.speichern({"titel": "Anderes", "url": "https://shop.example/anderes"})
            return url, seite("jsonld-einfach.html")
        abruf.HOLEN = holen
        try:
            abruf.link_pruefen(lid)
        finally:
            abruf.HOLEN = abruf.holen
        self.assertEqual(self.sql("SELECT * FROM preis"), [])


class VerlaufTest(unittest.TestCase):
    """0.5: Preis bei Aufnahme, Tief der letzten 90 Tage, Verlaufslinie."""
    @staticmethod
    def p(nr, am, betrag, shop="A", versand=0, **mehr):
        return {"id": nr, "shop": shop, "betrag": betrag, "versand": versand, "am": am, "url": "", **mehr}

    def test_linie_start_und_tief(self):
        b = vorhaben.bewertung([self.p(5, "2026-12-10", 11000), self.p(1, "2026-06-01", 12000), self.p(2, "2026-07-01", 8000),
                                self.p(3, "2026-11-01", 12500), self.p(4, "2026-11-05", 12500), self.p(6, "2026-12-10", 11500, "B")], None, "2026-12-20")
        self.assertEqual([(x["am"], x["gesamt"]) for x in b["linie"]],
                         [("2026-06-01", 12000), ("2026-07-01", 8000), ("2026-11-01", 12500), ("2026-12-10", 11000)])
        self.assertEqual(b["start"]["gesamt"], 12000)
        self.assertEqual((b["tief"], b["tief_am"]), (8000, "2026-07-01"))
        self.assertEqual((b["tief90"]["gesamt"], b["tief90"]["am"]), (11000, "2026-12-10"))
        self.assertEqual(b["linie"][-1]["gesamt"], b["bester"]["gesamt"])
        self.assertEqual([(x["am"], x["gesamt"]) for x in vorhaben._fenster(b["linie"], "2026-09-21")],
                         [("2026-09-21", 8000), ("2026-11-01", 12500), ("2026-12-10", 11000)])

    def test_regeln_des_besten_preises(self):
        b = vorhaben.bewertung([self.p(1, "2026-12-01", 5000, zustand="gebraucht"), self.p(2, "2026-12-02", 7000, "B", None),
                                self.p(3, "2026-12-03", 10000, "C"), self.p(4, "2026-12-04", 6000, "C", lieferbar=0),
                                self.p(5, "2026-12-05", 9000, "D", 500)], None, "2026-12-20")
        self.assertEqual([x["gesamt"] for x in b["linie"]], [10000, 9500])
        self.assertEqual((b["start"]["gesamt"], b["tief"], b["tief90"]["gesamt"]), (10000, 9500, 9500))

    def test_nur_unsicher_oder_leer(self):
        b = vorhaben.bewertung([self.p(1, "2026-12-02", 7000, versand=None)], None, "2026-12-20")
        self.assertTrue(b["start"]["offen"] and b["tief90"]["offen"])
        b = vorhaben.bewertung([self.p(1, "2026-12-02", 7000, lieferbar=0)], None, "2026-12-20")
        self.assertEqual((b["linie"], b["start"], b["tief"], b["tief90"]), ([], None, None, None))
        self.assertIsNone(vorhaben.bewertung([self.p(1, "2026-01-02", 7000)], None, "2026-12-20")["tief90"])


class WeckerTest(unittest.TestCase):
    """0.5: Preiswecker, Kaufmonat, Schätzpreis."""
    def setUp(self):
        leeren()
        self.vid = vorhaben.speichern({"titel": "Kaffeemühle", "status": "aktiv", "ziel": "100", "url": "https://shop.example/muehle"})["id"]

    def preis(self, betrag, **mehr):
        return vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": betrag, "versand": "0", **mehr})["id"]

    def klingelt(self):
        v = vorhaben.alle()[0]
        self.assertEqual("ziel" in v["pruefen"], v["klingelt"])
        self.assertEqual(vorhaben.eins(self.vid)["klingelt"], v["klingelt"])
        return v["klingelt"]

    def test_klingeln_und_abhaken(self):
        self.preis("110")
        self.assertFalse(self.klingelt())
        self.preis("95")
        self.assertTrue(self.klingelt())
        marke = vorhaben.wecker_abhaken({"id": self.vid})["zurueck"]
        self.assertFalse(self.klingelt())
        vorhaben.zurueck({"marke": marke})
        self.assertTrue(self.klingelt())
        vorhaben.wecker_abhaken({"id": self.vid})
        self.preis("97")                                                       # etwas teurer, noch unter dem Ziel: ruhig
        self.assertFalse(self.klingelt())
        self.preis("90")                                                       # noch günstiger
        self.assertTrue(self.klingelt())
        vorhaben.wecker_abhaken({"id": self.vid})
        self.preis("120")                                                      # über dem Ziel: wieder scharf
        self.preis("99")
        self.assertTrue(self.klingelt())

    def test_neues_ziel_und_einlesen_stellen_scharf(self):
        self.preis("95")
        vorhaben.wecker_abhaken({"id": self.vid})
        vorhaben.speichern({"id": self.vid, "ziel": "80"})
        vorhaben.speichern({"id": self.vid, "ziel": "100"})
        self.assertTrue(self.klingelt())
        vorhaben.wecker_abhaken({"id": self.vid})
        importe.uebernehmen({"zeilen": [{"titel": "x", "url": "https://shop.example/muehle", "shop": "A", "preis": 15000, "versand": 0}]})
        self.preis("95")
        self.assertTrue(self.klingelt())

    def test_nicht_bei_altem_preis_versand_offen_oder_archiv(self):
        pid = self.preis("95", am="2026-01-01")
        self.assertFalse(self.klingelt())
        vorhaben.preis_aendern({"id": pid, "am": vorhaben._today(), "versand": ""})
        self.assertFalse(self.klingelt())
        vorhaben.preis_aendern({"id": pid, "versand": "0"})
        self.assertTrue(self.klingelt())
        vorhaben.speichern({"id": self.vid, "status": "gekauft"})
        self.assertFalse(self.klingelt())
        with self.assertRaises(LookupError):
            vorhaben.wecker_abhaken({"id": 999999})

    def test_kaufmonat_und_schaetzpreis(self):
        vorhaben.speichern({"id": self.vid, "kaufmonat": "2099-01", "schaetz": "120"})
        v = vorhaben.alle()[0]
        self.assertEqual((v["kaufmonat"], v["schaetz"], v["pruefen"]), ("2099-01", 12000, []))
        r = vorhaben.sammel({"ids": [self.vid], "aktion": "kaufmonat", "wert": "2026-01"})
        self.assertEqual(vorhaben.alle()[0]["pruefen"], ["monat"])
        vorhaben.zurueck({"marke": r["zurueck"]})
        vorhaben.speichern({"id": self.vid, "kaufmonat": None, "schaetz": ""})
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["kaufmonat"], v["schaetz"]), (None, None))
        for falsch in ("2026-13", "Januar", "2026-1"):
            with self.assertRaises(ValueError):
                vorhaben.speichern({"id": self.vid, "kaufmonat": falsch})


class AlternativenTest(unittest.TestCase):
    """0.5.1: Alternativen mit eigenen Links und Preisen."""
    def setUp(self):
        leeren()
        self.vid = vorhaben.speichern({"titel": "Kaffeemühle", "status": "aktiv", "ziel": "100", "url": "https://shop.example/a"})["id"]
        self.alt = vorhaben.alternative_speichern({"vorhaben": self.vid, "name": "Modell B", "url": "https://shop.example/b"})["id"]

    def preis(self, betrag, **mehr):
        return vorhaben.preis_neu({"vorhaben": self.vid, "shop": "A", "betrag": betrag, "versand": "0", **mehr})["id"]

    def test_vorhaben_zaehlt_einmal(self):
        self.preis("120")
        self.preis("90", url="https://shop.example/b")                         # gehört über den Link zu Modell B
        liste = vorhaben.alle()
        self.assertEqual(len(liste), 1)
        self.assertEqual((liste[0]["bester"]["gesamt"], liste[0]["bester"]["alternative"], len(liste[0]["preise"])), (9000, self.alt, 2))
        self.assertTrue(liste[0]["klingelt"])
        self.assertEqual(vorhaben.eins(self.vid)["alternativen"][0]["bester"]["gesamt"], 9000)

    def test_ausscheiden(self):
        self.preis("120")
        self.preis("90", alternative=self.alt)
        vorhaben.wecker_abhaken({"id": self.vid})
        marke = vorhaben.alternative_speichern({"id": self.alt, "zaehlt": False})["zurueck"]
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["bester"]["gesamt"], v["tief"], [p["gesamt"] for p in v["preise_aus"]]), (12000, 12000, [9000]))
        self.assertEqual((vorhaben.alle()[0]["bester"]["gesamt"], v["wecker"]), (12000, None))
        self.assertEqual(abruf.jetzt_pruefen({"vorhaben": self.vid})["links"], 1)          # ausgeschiedene nicht mehr abrufen
        con = db.connect()
        con.execute("UPDATE pruefung SET faellig = '2999-01-01'")
        self.assertIsNone(abruf._naechster(con, 5))
        con.close()
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["bester"]["gesamt"], 9000)

    def test_abruf_traegt_bei_der_alternative_ein(self):
        lid = vorhaben.eins(self.vid)["links"][1]["id"]
        abruf.HOLEN = lambda url: (url, seite("jsonld-einfach.html"))
        try:
            abruf.link_pruefen(lid)
        finally:
            abruf.HOLEN = abruf.holen
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["verlauf"][0]["alternative"], v["ean"]), (self.alt, ""))
        marke = vorhaben.link_alternative({"id": lid, "alternative": None})["zurueck"]     # Preise gehen mit
        self.assertIsNone(vorhaben.eins(self.vid)["verlauf"][0]["alternative"])
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["verlauf"][0]["alternative"], self.alt)

    def test_loeschen_zurueck(self):
        self.preis("90", url="https://shop.example/b")
        vorher = vorhaben.eins(self.vid)
        marke = vorhaben.alternative_weg({"id": self.alt})["zurueck"]
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["alternativen"], len(v["links"]), v["verlauf"]), ([], 1, []))
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid), vorher)
        marke = vorhaben.alternative_weg({"id": self.alt})["zurueck"]
        neu = vorhaben.alternative_speichern({"vorhaben": self.vid, "name": "C"})["id"]     # Nummer inzwischen vergeben
        self.assertEqual(neu, self.alt)
        vorhaben.zurueck({"marke": marke})
        v = vorhaben.eins(self.vid)
        nummer = {a["name"]: a["id"] for a in v["alternativen"]}
        self.assertEqual(v["verlauf"][0]["alternative"], nummer["Modell B"])
        marke = vorhaben.loeschen({"id": self.vid})["zurueck"]
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid), v)

    def test_fehler(self):
        fremd = vorhaben.speichern({"titel": "Anderes"})["id"]
        for body in ({"vorhaben": self.vid, "name": "modell b"}, {"vorhaben": self.vid, "name": " "},
                     {"vorhaben": self.vid, "name": "D", "url": "https://shop.example/a"}):
            with self.assertRaises(ValueError):
                vorhaben.alternative_speichern(body)
        self.assertEqual(len(vorhaben.eins(self.vid)["alternativen"]), 1)
        with self.assertRaises(ValueError):
            vorhaben.preis_neu({"vorhaben": fremd, "shop": "A", "betrag": "1", "alternative": self.alt})
        with self.assertRaises(LookupError):
            vorhaben.alternative_speichern({"vorhaben": 999999, "name": "X"})


class KaufTest(unittest.TestCase):
    """0.5.1: mehrere Käufe, Restmenge, Cashback."""
    def setUp(self):
        leeren()
        self.vid = vorhaben.speichern({"titel": "Lampe", "status": "aktiv", "menge": 3})["id"]

    def test_teilkaeufe(self):
        r = vorhaben.kauf_speichern({"vorhaben": self.vid, "menge": 2, "betrag": "50", "cashback": "4,50", "shop": "A"})
        self.assertEqual((r["fertig"], r["rest"]), (False, 1))
        v = vorhaben.alle()[0]
        self.assertEqual((v["status"], v["gekauft"], v["rest"], v["bezahlt"], v["cashback"]), ("aktiv", 2, 1, 5000, 450))
        r = vorhaben.kauf_speichern({"vorhaben": self.vid, "menge": 1})
        v = vorhaben.eins(self.vid)
        self.assertEqual((r["fertig"], v["status"], v["rest"], v["bezahlt"], v["betrag_offen"]), (True, "gekauft", 0, 5000, 1))
        vorhaben.zurueck({"marke": r["zurueck"]})
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["status"], len(v["kaeufe"])), ("aktiv", 1))

    def test_status_gekauft_ergaenzt_kauf(self):
        marke = vorhaben.speichern({"id": self.vid, "status": "gekauft"})["zurueck"]
        v = vorhaben.eins(self.vid)
        self.assertEqual((v["gekauft"], v["bezahlt"], v["gekauft_am"]), (3, None, vorhaben._today()))      # unbekannt ist nicht 0
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["kaeufe"], [])
        vorhaben.kauf_speichern({"vorhaben": self.vid, "menge": 1})
        r = vorhaben.sammel({"ids": [self.vid, vorhaben.speichern({"titel": "B"})["id"]], "aktion": "status", "wert": "gekauft"})
        self.assertEqual([v["gekauft"] for v in vorhaben.alle()], [1, 1])                       # Teilkauf bleibt, wie er ist
        vorhaben.zurueck({"marke": r["zurueck"]})
        self.assertEqual([(v["status"], v["gekauft"]) for v in vorhaben.alle()], [("aktiv", 1), ("eingang", 0)])

    def test_aendern_und_fehler(self):
        kid = vorhaben.kauf_speichern({"vorhaben": self.vid, "menge": 1, "betrag": "20"})["id"]
        marke = vorhaben.kauf_speichern({"id": kid, "cashback": "2"})["zurueck"]
        self.assertEqual((vorhaben.eins(self.vid)["bezahlt"], vorhaben.eins(self.vid)["cashback"]), (2000, 200))
        vorhaben.zurueck({"marke": marke})
        self.assertIsNone(vorhaben.eins(self.vid)["cashback"])
        for falsch in ({"cashback": "21"}, {"menge": -1}, {"am": "2999-01-01"}):
            with self.assertRaises(ValueError):
                vorhaben.kauf_speichern({"id": kid, **falsch})
        marke = vorhaben.kauf_weg({"id": kid})["zurueck"]
        self.assertIsNone(vorhaben.eins(self.vid)["bezahlt"])
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(self.vid)["kaeufe"][0]["id"], kid)

    def test_alte_kaeufe_werden_uebernommen(self):
        with tempfile.TemporaryDirectory() as ordner:
            alt = os.path.join(ordner, "alt.db")
            con = db.connect(alt)
            for sql in db.SCHEMA[:5]:
                con.execute(sql)
            t = "2026-12-03T00:00:00+00:00"
            con.executemany("INSERT INTO vorhaben (titel, status, menge, bezahlt, gekauft_am, angelegt, geaendert) VALUES (?,?,?,?,?,?,?)",
                            [("A", "gekauft", 2, 1500, "2026-12-01", t, t), ("B", "gekauft", 1, None, None, t, t), ("C", "aktiv", 1, None, "2026-12-01", t, t)])
            con.close()
            for _ in range(2):                                                 # der zweite Start legt nichts doppelt an
                db.migrate(alt)
            con = db.connect(alt)
            self.assertEqual([tuple(r) for r in con.execute("SELECT vorhaben, am, menge, betrag FROM kauf ORDER BY id")],
                             [(1, "2026-12-01", 2, 1500), (2, "2026-12-03", 1, None)])
            con.close()


class WiederherstellenTest(unittest.TestCase):
    def setUp(self):
        leeren()
        shutil.rmtree(db.backup_dir(), ignore_errors=True)

    def test_hin_und_zurueck(self):
        vorhaben.speichern({"titel": "Alt", "url": "https://shop.example/a"})
        con = db.connect()
        con.execute("INSERT OR REPLACE INTO einstellung VALUES ('passwort', 'altes')")
        con.close()
        name = os.path.basename(db.backup("test"))
        con = db.connect()
        con.execute("UPDATE einstellung SET wert = 'neues' WHERE schluessel = 'passwort'")
        con.execute("INSERT INTO quelle (host, ruhe_bis) VALUES ('shop.example', '2999-01-01T00:00:00+00:00')")
        con.execute("DELETE FROM vorhaben")
        con.close()
        marke = vorhaben.speichern({"titel": "Neu"}) and vorhaben.loeschen({"id": vorhaben.speichern({"titel": "Weg"})["id"]})["zurueck"]
        r = vorhaben.wiederherstellen({"name": name})
        self.assertEqual([v["titel"] for v in vorhaben.alle()], ["Alt"])
        con = db.connect()
        self.assertEqual(con.execute("SELECT wert FROM einstellung WHERE schluessel = 'passwort'").fetchone()[0], "neues")
        self.assertEqual(con.execute("SELECT count(*) FROM quelle WHERE ruhe_bis > '2998'").fetchone()[0], 1)
        con.execute("DELETE FROM einstellung")
        con.close()
        with self.assertRaises(LookupError):
            vorhaben.zurueck({"marke": marke})
        vorhaben.wiederherstellen({"name": r["davor"]})
        self.assertEqual([v["titel"] for v in vorhaben.alle()], ["Neu"])
        self.assertEqual([f for f in os.listdir(_TMP) if f.startswith("wiederherstellen")], [])

    def test_sicherung_einer_alten_version(self):
        os.makedirs(db.backup_dir(), exist_ok=True)
        name = "kaufzentrale-20261201-000000-taeglich.db"
        con = db.connect(os.path.join(db.backup_dir(), name))
        for sql in db.SCHEMA[:5]:                                              # Stand 0.1: ohne Anmeldung und Abruf
            con.execute(sql)
        con.execute("INSERT INTO vorhaben (titel, angelegt, geaendert) VALUES ('Von früher', '2026-12-01T00:00:00+00:00', '2026-12-01T00:00:00+00:00')")
        con.close()
        vorhaben.wiederherstellen({"name": name})
        v = vorhaben.alle()[0]
        self.assertEqual((v["titel"], v["tags"], v["herkunft"]), ("Von früher", [], ""))

    def test_kaputt_oder_fremd_aendert_nichts(self):
        vorhaben.speichern({"titel": "Bleibt"})
        os.makedirs(db.backup_dir(), exist_ok=True)
        with open(os.path.join(db.backup_dir(), "kaufzentrale-20260101-000000-x.db"), "wb") as f:
            f.write(b"kein SQLite" * 500)
        with self.assertRaises(ValueError):
            vorhaben.wiederherstellen({"name": "kaufzentrale-20260101-000000-x.db"})
        for name in ("../kaufzentrale.db", "", "gibtsnicht.db"):
            with self.assertRaises(LookupError):
                vorhaben.wiederherstellen({"name": name})
        self.assertEqual([v["titel"] for v in vorhaben.alle()], ["Bleibt"])
        self.assertEqual(len(db.backups()), 1)


class KontenTest(unittest.TestCase):
    """Gast-Modus: Gäste sehen nichts vom Betreiber und nichts voneinander."""

    @classmethod
    def setUpClass(cls):
        db.migrate()
        cls.srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        self.tearDown()
        self.chef = f"{anmeldung.COOKIE}={anmeldung.einrichten('testpasswort')}"

    def tearDown(self):
        leeren()
        con = db.connect()
        for t in ("einstellung", "sitzung", "konto_geraet", "konto"):
            con.execute(f"DELETE FROM {t}")
        con.close()
        shutil.rmtree(os.path.join(_TMP, "konten"), ignore_errors=True)
        shutil.rmtree(db.backup_dir(), ignore_errors=True)
        konten._codes.clear()
        anmeldung._fehl.clear()
        abruf.HOLEN = abruf.holen

    def req(self, path, body=None, cookie="", roh=False, **kopf):
        h = {"Cookie": cookie, **{k.replace("_", "-"): v for k, v in kopf.items()}}
        if body is not None:
            h["Content-Type"] = "application/json"
        r = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(), headers=h)
        try:
            with urllib.request.urlopen(r) as x:
                code, raw, kopf = x.status, x.read(), x.headers
        except urllib.error.HTTPError as e:
            code, raw, kopf = e.code, e.read(), e.headers
        return code, raw if roh else json.loads(raw or b"null"), kopf

    def ok(self, path, body=None, cookie=""):
        code, out, _ = self.req(path, body, cookie)
        self.assertEqual(code, 200, (path, out))
        return out

    def konto(self, name):
        code, out, h = self.req("/api/konto", {"aktion": "anfangen", "name": name})
        self.assertEqual(code, 200, out)
        self.assertIn("HttpOnly", h["Set-Cookie"])
        return h["Set-Cookie"].split(";")[0]

    def titel(self, cookie):
        return [v["titel"] for v in self.ok("/api/stand", cookie=cookie)["vorhaben"]]

    def test_jeder_weg_in_genau_einer_klasse(self):
        H = server.Handler
        self.assertEqual(server.KONTO_POST | server.BETREIBER_POST, set(H.POST))
        self.assertFalse(server.KONTO_POST & server.BETREIBER_POST)
        self.assertEqual(server.KONTO_LESEN | server.BETREIBER_LESEN, set(H.GET) | {"/api/stand", "/api/export.csv", "/api/export.json"})
        self.assertFalse(server.KONTO_LESEN & server.BETREIBER_LESEN)

    def test_gast_ohne_konto_sieht_nichts(self):
        vid = vorhaben.speichern({"titel": "Geheim"})["id"]
        name = os.path.basename(db.backup("x"))
        for path in [*server.KONTO_LESEN, *server.BETREIBER_LESEN, f"/api/vorhaben/{vid}", f"/api/sicherung/{name}"]:
            self.assertEqual(self.req(path)[0], 401, path)
        for path in [*server.KONTO_POST, *server.BETREIBER_POST]:
            self.assertEqual(self.req(path, {})[0], 401, path)
        self.assertNotIn("Geheim", json.dumps(self.ok("/api/anmeldung"), ensure_ascii=False))

    def test_konten_sind_getrennt(self):
        vid = vorhaben.speichern({"titel": "Geheim", "url": "https://geheim.example/p"})["id"]
        name = os.path.basename(db.backup("x"))
        a, b = self.konto("Anna"), self.konto("Bert")
        self.assertEqual((self.titel(a), self.titel(b), self.titel(self.chef)), ([], [], ["Geheim"]))
        self.ok("/api/vorhaben/schnell", {"text": "Lampe"}, a)
        self.assertEqual((self.titel(a), self.titel(b), self.titel(self.chef)), (["Lampe"], [], ["Geheim"]))
        for path in ("/api/export.csv", "/api/export.json"):
            raw = self.req(path, cookie=a, roh=True)[1].decode()
            self.assertIn("Lampe", raw)
            self.assertNotIn("Geheim", raw)
        self.assertEqual(self.ok("/api/sicherungen", cookie=a)["sicherungen"], [])
        self.assertEqual(self.req(f"/api/sicherung/{name}", cookie=a)[0], 404)
        self.assertEqual(self.req("/api/sicherung/wiederherstellen", {"name": name}, a)[0], 404)
        self.assertEqual(self.req(f"/api/vorhaben/{vid + 5}", cookie=a)[0], 404)
        self.assertNotIn("geheim", json.dumps(self.ok("/api/quellen", cookie=a)))
        # Betreiberwege bleiben zu
        for path in server.BETREIBER_LESEN:
            self.assertEqual(self.req(path, cookie=a)[0], 403, path)
        for path in server.BETREIBER_POST:
            self.assertEqual(self.req(path, {}, a)[0], 403, path)
        self.assertEqual(self.req("/api/anmeldung/aendern", {"alt": "testpasswort", "neu": "neuesneues"}, a)[0], 401)
        # Der Betreiber sieht Namen und Zahl, keinen Inhalt
        r = self.ok("/api/konten", cookie=self.chef)
        self.assertEqual([(k["name"], k["vorhaben"], k["gast"]) for k in r["konten"]], [("Anna", 1, 1), ("Bert", 0, 1)])
        self.assertNotIn("Lampe", json.dumps(r))

    def test_rueckgaengig_und_sicherung_im_konto(self):
        a, b = self.konto("Anna"), self.konto("Bert")
        for c in (a, b, self.chef):
            self.ok("/api/vorhaben/schnell", {"text": "Lampe"}, c)
        marke = self.ok("/api/vorhaben/loeschen", {"id": self.ok("/api/stand", cookie=a)["vorhaben"][0]["id"]}, a)["zurueck"]
        for c in (b, self.chef):
            self.assertEqual(self.req("/api/zurueck", {"marke": marke}, c)[0], 404)
        self.ok("/api/zurueck", {"marke": marke}, a)
        self.assertEqual(self.titel(a), ["Lampe"])
        name = self.ok("/api/sicherung/jetzt", {}, a)["name"]
        self.ok("/api/vorhaben/schnell", {"text": "Zweites"}, a)
        self.ok("/api/sicherung/wiederherstellen", {"name": name}, a)
        self.assertEqual((self.titel(a), self.titel(b), self.titel(self.chef)), (["Lampe"],) * 3)

    def test_einlesen_im_konto(self):
        a = self.konto("Anna")
        v = self.ok("/api/einlesen/vorschau", {"text": "https://shop.example/p/lampe"}, a)
        self.assertTrue(v["zeilen"])
        self.assertEqual(self.titel(self.chef), [])

    def test_code_fuer_weiteres_geraet(self):
        a = self.konto("Anna")
        code = self.ok("/api/konto", {"aktion": "code"}, a)["code"]
        self.assertEqual(self.req("/api/konto", {"aktion": "einloesen", "code": "AAAA-AAAA"})[0], 403)
        st, _, h = self.req("/api/konto", {"aktion": "einloesen", "code": code.lower()})
        self.assertEqual(st, 200)
        zwei = h["Set-Cookie"].split(";")[0]
        self.assertEqual(self.ok("/api/anmeldung", cookie=zwei)["konto"], {"name": "Anna", "geraete": 2})
        self.assertEqual(self.req("/api/konto", {"aktion": "einloesen", "code": code})[0], 403)        # nur einmal
        self.ok("/api/konto", {"aktion": "abmelden"}, a)
        self.assertEqual(self.req("/api/stand", cookie=a)[0], 401)
        self.assertEqual(self.titel(zwei), [])
        with db.haupt():
            con = db.connect()
            hashes = [r[0] for r in con.execute("SELECT hash FROM konto_geraet")]
            con.close()
        self.assertNotIn(zwei.split("=", 1)[1], hashes)

    def test_plaetze_namen_und_ausschalten(self):
        a = self.konto("Anna")
        self.assertEqual(self.req("/api/konto", {"aktion": "anfangen", "name": "anna"})[0], 400)
        self.ok("/api/konten/einstellen", {"plaetze": 1}, self.chef)
        self.assertEqual(self.req("/api/konto", {"aktion": "anfangen", "name": "Bert"})[0], 400)
        self.assertFalse(self.ok("/api/anmeldung")["frei"])
        for falsch in ({"plaetze": -1}, {"plaetze": True}, {"plaetze": 101}, {"an": 1}):
            self.assertEqual(self.req("/api/konten/einstellen", falsch, self.chef)[0], 400, falsch)
        self.ok("/api/konten/einstellen", {"an": False}, self.chef)
        self.assertEqual(self.req("/api/stand", cookie=a)[0], 401)
        self.assertEqual(self.req("/api/konto", {"aktion": "anfangen", "name": "Cora"})[0], 403)
        self.assertEqual((konten.aktive(), self.ok("/api/anmeldung")["gast"]), ([], False))
        self.ok("/api/konten/einstellen", {"an": True}, self.chef)
        self.assertEqual(self.titel(a), [])

    def test_loeschen_und_zurueckholen(self):
        a = self.konto("Anna")
        self.ok("/api/vorhaben/schnell", {"text": "Lampe"}, a)
        self.ok("/api/konto", {"aktion": "loeschen"}, a)
        self.assertEqual(self.req("/api/stand", cookie=a)[0], 401)
        r = self.ok("/api/konten", cookie=self.chef)
        self.assertEqual((r["konten"], len(r["geloescht"])), ([], 1))
        kid = r["geloescht"][0]["id"]
        code = self.ok("/api/konten", {"aktion": "zurueckholen", "id": kid}, self.chef)["code"]
        h = self.req("/api/konto", {"aktion": "einloesen", "code": code})[2]
        self.assertEqual(self.titel(h["Set-Cookie"].split(";")[0]), ["Lampe"])
        self.ok("/api/konten", {"aktion": "loeschen", "id": kid}, self.chef)
        con = db.connect()
        con.execute("UPDATE konto SET geloescht = '2026-01-01'")
        con.close()
        self.assertEqual(konten.aufraeumen(), 1)
        self.assertFalse(os.path.exists(db.konto_ordner(kid)))

    def test_nur_leere_gastkonten_verfallen(self):
        a = self.konto("Voll")
        self.konto("Leer")
        self.ok("/api/konten", {"aktion": "anlegen", "name": "Vorbereitet"}, self.chef)
        self.ok("/api/vorhaben/schnell", {"text": "Lampe"}, a)
        self.assertEqual(konten.aufraeumen(), 0)
        con = db.connect()
        con.execute("UPDATE konto SET zuletzt = '2026-01-01'")
        con.close()
        self.assertEqual(konten.aufraeumen(), 1)
        self.assertEqual([k["name"] for k in konten.uebersicht()["konten"]], ["Voll", "Vorbereitet"])

    def test_gast_ansicht(self):
        vorhaben.speichern({"titel": "Geheim"})
        self.assertEqual(self.req("/api/ansicht", {"an": True})[0], 401)
        h = self.req("/api/ansicht", {"an": True}, self.chef)[2]
        probe = self.chef + "; " + h["Set-Cookie"].split(";")[0]
        self.assertEqual(self.req("/api/stand", cookie=probe)[0], 401)
        st = self.ok("/api/anmeldung", cookie=probe)
        self.assertEqual((st["gast"], st["probe"], st["angemeldet"]), (True, True, False))
        self.assertIn("Max-Age=0", self.req("/api/ansicht", {"an": False}, probe)[2]["Set-Cookie"])

    def test_wiederherstellen_behaelt_konten(self):
        name = os.path.basename(db.backup("x"))
        a = self.konto("Anna")
        self.ok("/api/konten/einstellen", {"plaetze": 3}, self.chef)
        self.ok("/api/sicherung/wiederherstellen", {"name": name}, self.chef)
        self.assertEqual(self.titel(a), [])
        self.assertEqual(konten.uebersicht()["plaetze"], 3)

    def test_volles_konto(self):
        a = self.konto("Anna")
        alt, db.KONTO_MAX = db.KONTO_MAX, 1 << 18
        try:
            codes = [self.req("/api/vorhaben/speichern", {"titel": f"Nr {i}", "notiz": "x" * 4000}, a) for i in range(80)]
        finally:
            db.KONTO_MAX = alt
        self.assertEqual({c for c, *_ in codes}, {200, 400})
        self.assertIn("voll", codes[-1][1]["error"])
        self.ok("/api/vorhaben/schnell", {"text": "Lampe"}, self.chef)

    def test_abruf_erst_betreiber_dann_reihum(self):
        rufe = []
        abruf.HOLEN = lambda url: (rufe.append(url), (url, seite("jsonld-einfach.html")))[1]
        a, b = self.konto("Anna"), self.konto("Bert")
        for c, wer in ((a, "a"), (b, "b")):
            for i in (1, 2):
                self.ok("/api/vorhaben/speichern", {"titel": wer + str(i), "status": "aktiv", "url": f"https://{wer}{i}.example/p"}, c)
        vorhaben.speichern({"titel": "Meins", "status": "aktiv", "url": "https://chef.example/p"})
        while abruf.schritt():
            pass
        wer = [u.split("//")[1][0] for u in rufe]
        self.assertEqual((wer[0], sorted(wer[1:3]), sorted(wer[3:])), ("c", ["a", "b"], ["a", "b"]))
        self.assertTrue(all(v["bester"] for v in self.ok("/api/stand", cookie=a)["vorhaben"]))
        # der Betreiber sieht keine Shops, die nur Gäste nutzen
        self.assertEqual([q["host"] for q in abruf.quellen()["quellen"]], ["chef.example"])

    def test_abruf_grenzen_und_gemeinsame_ruhe(self):
        a = self.konto("Anna")
        self.ok("/api/vorhaben/speichern", {"titel": "A", "status": "aktiv", "url": "https://shop.example/a"}, a)
        self.ok("/api/vorhaben/speichern", {"titel": "B", "status": "aktiv", "url": "https://zwei.example/b"}, a)
        alt, abruf.KONTO_LINKS = abruf.KONTO_LINKS, 1
        rufe = []

        def gesperrt(url):
            rufe.append(url)
            raise abruf.Fehler("403", "gesperrt")
        abruf.HOLEN = gesperrt
        try:
            while abruf.schritt():
                pass
        finally:
            abruf.KONTO_LINKS = alt
        self.assertEqual(rufe, ["https://shop.example/a"])                       # mehr Links ruft der Server für das Konto nicht ab
        self.assertTrue(abruf.ruht(abruf.quellenstand()["shop.example"]))        # die Sperre gilt für alle
        vorhaben.speichern({"titel": "Meins", "status": "aktiv", "url": "https://shop.example/c"})
        self.ok("/api/vorhaben/loeschen", {"id": self.ok("/api/stand", cookie=a)["vorhaben"][0]["id"]}, a)
        self.ok("/api/vorhaben/loeschen", {"id": self.ok("/api/stand", cookie=a)["vorhaben"][0]["id"]}, a)
        self.assertFalse(abruf.schritt())

    def test_abgeschalteter_shop_gilt_fuer_alle(self):
        a = self.konto("Anna")
        vorhaben.speichern({"titel": "Meins", "status": "aktiv", "url": "https://shop.example/c"})
        self.ok("/api/quelle", {"host": "shop.example", "aus": True}, self.chef)
        self.ok("/api/vorhaben/speichern", {"titel": "A", "status": "aktiv", "url": "https://shop.example/a"}, a)
        q = self.ok("/api/quellen", cookie=a)["quellen"][0]
        self.assertEqual((q["aus"], q["fest"]), (1, True))
        self.assertFalse(abruf.schritt())

    def test_304_und_gzip(self):
        for i in range(8):
            vorhaben.speichern({"titel": f"Lampe {i}"})
        code, roh, h = self.req("/api/stand", cookie=self.chef, roh=True)
        self.assertEqual((code, h["Cache-Control"], h["Content-Encoding"]), (200, "no-store", None))
        self.assertEqual(self.req("/api/stand", cookie=self.chef, roh=True, If_None_Match=h["ETag"])[:2], (304, b""))
        _, gz, hz = self.req("/api/stand", cookie=self.chef, roh=True, Accept_Encoding="gzip")
        self.assertEqual((hz["Content-Encoding"], hz["ETag"], gzip.decompress(gz)), ("gzip", h["ETag"], roh))
        self.assertLess(len(gz), len(roh))
        vorhaben.speichern({"titel": "Neu"})
        self.assertEqual(self.req("/api/stand", cookie=self.chef, roh=True, If_None_Match=h["ETag"])[0], 200)
        # ohne Sitzung hilft auch die richtige Kennung nicht
        self.assertEqual(self.req("/api/stand", If_None_Match=h["ETag"])[0], 401)


class NtfyTest(unittest.TestCase):
    def test_eingaben(self):
        self.assertEqual(ntfy.adresse(" https://ntfy.example/ "), "https://ntfy.example")
        self.assertEqual(ntfy.adresse("http://server:8080"), "http://server:8080")
        for bad in ("", "ntfy.example", "ftp://ntfy.example", "http://u:p@ntfy.example", "http://ntfy.example/?a=1", "http://x:99999", "http://a b"):
            with self.assertRaises(ValueError, msg=bad):
                ntfy.adresse(bad)
        for bad in ("", "mit leer", "ä", "x" * 65, "a/b"):
            with self.assertRaises(ValueError, msg=bad):
                ntfy.kanal(bad)
        with self.assertRaises(ValueError):
            ntfy.token("abc")
        self.assertLess(len(ntfy._kurz("ä" * 5000).encode()), 4096)

    def test_senden(self):
        gesehen, antwort = [], [200, {"event": "message", "id": "x"}, {}]

        class H(server.BaseHTTPRequestHandler):
            def do_POST(self):
                gesehen.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(antwort[0])
                for k, v in antwort[2].items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(json.dumps(antwort[1]).encode())

            def log_message(self, *a):
                pass
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            ntfy.senden(url, "k", "tk_x", "Größe", "Text €", klick="http://a.example/#v/1", zeichen=("bell",))
            pfad, kopf, daten = gesehen[0]
            self.assertEqual((pfad, kopf["Authorization"]), ("/", "Bearer tk_x"))
            self.assertEqual((daten["topic"], daten["title"], daten["message"], daten["click"]), ("k", "Größe", "Text €", "http://a.example/#v/1"))
            for code, body, mehr, wort in ((403, {}, {}, "Token"), (429, {}, {}, "bremst"), (500, {}, {}, "500"), (200, {"ok": 1}, {}, "kein ntfy"),
                                           (302, {}, {"Location": url + "/fremd"}, "leitet weiter")):
                antwort[:] = [code, body, mehr]
                with self.assertRaisesRegex(ntfy.Fehler, wort):
                    ntfy.senden(url, "k", "tk_x", "t", "x")
            self.assertEqual({p for p, *_ in gesehen}, {"/"})                    # das Token folgt keiner Weiterleitung
        finally:
            srv.shutdown()
            srv.server_close()
        with self.assertRaisesRegex(ntfy.Fehler, "nicht erreichbar"):
            ntfy.senden(url, "k", "", "t", "x")


class NtfyZugangTest(unittest.TestCase):
    """Adresse und Token von ntfy einmal für alle Tools, im Ordner der gemeinsamen Geräteliste."""
    A, B = {"server": "http://ntfy.example", "token": "tk_a"}, {"server": "http://andere.example", "token": "tk_b"}

    def setUp(self):
        self.leer()
        self.addCleanup(self.leer)
        self.ordner = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ordner, True)
        p = unittest.mock.patch.object(geraeteliste, "ordner", lambda: self.ordner)
        p.start()
        self.addCleanup(p.stop)

    def leer(self):
        db.migrate()
        con = db.connect()
        con.execute("DELETE FROM einstellung")
        con.close()

    def gilt(self):
        s = melden._lesen()
        return {k: s[k] for k in ("server", "token")}

    def da(self):
        return ntfy.zugang_lesen(self.ordner)

    def test_vorhandener_zugang_kommt_in_den_ordner(self):
        ordner, self.ordner = self.ordner, ""                                    # eingetragen, bevor es die Ablage gab
        melden.einstellen({**self.A, "kanal": "kauf", "an": True})
        self.assertFalse(melden.zeigen()["gemeinsam"])
        self.ordner = ordner
        melden.beim_start()
        self.assertEqual(self.da(), self.A)
        self.assertEqual(os.stat(os.path.join(ordner, "ntfy.json")).st_mode & 0o777, 0o600)
        ntfy.zugang_schreiben(ordner, self.B["server"], self.B["token"])      # in einem anderen Tool geändert
        self.assertEqual(self.gilt(), self.B)
        melden.beim_start()
        self.assertEqual((self.gilt(), melden.zeigen()["eigen"], melden.zeigen()["kanal"]), (self.B, False, "kauf"))
        self.ordner = ""                                                         # Volume fehlt: die letzte Kopie
        self.assertEqual(self.gilt(), self.B)

    def test_in_einem_anderen_tool_eingetragen(self):
        ntfy.zugang_schreiben(self.ordner, "http://ntfy.example", "tk_a")
        melden.beim_start()
        self.assertEqual(self.gilt(), self.A)
        self.assertEqual({k: melden.zeigen()[k] for k in ("server", "token", "gemeinsam", "eigen")},
                         {"server": "http://ntfy.example", "token": True, "gemeinsam": True, "eigen": False})
        melden.einstellen({"an": True, "kanal": "kauf"})
        self.assertEqual(self.da(), self.A)

    def test_abweichender_eigener_zugang_bleibt(self):
        ordner, self.ordner = self.ordner, ""
        melden.einstellen(self.B)
        self.ordner = ordner
        ntfy.zugang_schreiben(ordner, "http://ntfy.example", "tk_a")
        melden.beim_start()
        self.assertEqual((self.gilt(), self.da(), melden.zeigen()["eigen"]), (self.B, self.A, True))
        melden.einstellen({"server": self.B["server"], "eigen": False})          # Haken weg: ab jetzt gilt der gemeinsame
        self.assertEqual((self.gilt(), self.da()), (self.A, self.A))
        melden.einstellen({**self.B, "eigen": True})
        self.assertEqual((self.gilt(), self.da()), (self.B, self.A))

    def test_token_nicht_mit_fremder_adresse_abgreifen(self):
        melden.einstellen(self.A)
        for body in ({"server": "http://fremd.example"}, {"server": "http://fremd.example", "eigen": True}, {"server": ""}):
            with self.assertRaises(ValueError):
                melden.einstellen(body)
        self.assertEqual(self.da(), self.A)
        melden.einstellen(self.B)
        self.assertEqual(self.da(), self.B)

    def test_beschaedigt_oder_nicht_beschreibbar(self):
        melden.einstellen(self.A)
        for text in ("{kaputt", "[]", '{"server": 5}', '{"server": "http://x.example", "token": "falsch"}'):
            with open(os.path.join(self.ordner, "ntfy.json"), "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(self.gilt(), self.A, text)                          # die eigene Kopie
        melden.beim_start()
        self.assertEqual(self.da(), self.A)
        with unittest.mock.patch.object(os, "replace", side_effect=OSError(28, "voll")), self.assertRaisesRegex(ValueError, "nicht beschreibbar"):
            melden.einstellen(self.B)
        self.assertEqual((self.gilt(), os.listdir(self.ordner)), (self.A, ["ntfy.json"]))


class MeldenTest(unittest.TestCase):
    TAG = datetime.datetime(2026, 12, 28, 12)

    def setUp(self):
        self.tearDown()
        self.raus, self.kaputt = [], False
        ntfy.senden = self.senden
        melden.einstellen({"an": True, "server": "http://ntfy.example", "kanal": "kauf", "token": "tk_geheim", "adresse": "http://kauf.example/",
                           "woche": False, **dict.fromkeys(melden.STOERUNGEN, False)})

    def test_jeder_schalter_hat_einen_haken(self):
        """Die Karte (js/melden.js und der Baustein js/meldeform.js) kennt genau die Schalter des Servers."""
        ordner = os.path.join(os.path.dirname(melden.__file__), "static")
        texte = {}
        for name in ("js/melden.js", "js/meldeform.js", "index.html"):
            with open(os.path.join(ordner, name), encoding="utf-8") as f:
                texte[name] = f.read()
        eigene = re.findall(r'\["([a-z]+)", "', texte["js/melden.js"])
        gemeinsam = re.findall(r'haken\("([a-z]+)"', texte["js/meldeform.js"])
        self.assertEqual({"an", "nacht"} & set(gemeinsam), {"an", "nacht"})
        self.assertEqual(sorted(eigene + ["an", "nacht"]), sorted(melden.SCHALTER))
        self.assertLess(texte["index.html"].index("js/meldeform.js"), texte["index.html"].index("js/melden.js"))

    def tearDown(self):
        leeren()
        con = db.connect()
        con.execute("DELETE FROM einstellung")
        con.close()
        ntfy.senden = self.echt

    echt = staticmethod(ntfy.senden)

    def senden(self, server_, kanal, token, titel, text, klick="", **mehr):
        if self.kaputt:
            raise ntfy.Fehler("Server nicht erreichbar")
        self.raus.append((titel, text, klick))

    def treffer(self, titel="Lampe", betrag=9000, ziel=10000, quelle="abruf"):
        vid = vorhaben.speichern({"titel": titel, "status": "aktiv", "ziel": ziel})["id"]
        self.preis(vid, betrag, quelle)
        return vid

    def preis(self, vid, betrag, quelle="abruf"):
        pid = vorhaben.preis_neu({"vorhaben": vid, "shop": "Shop", "betrag": betrag, "versand": 0})
        con = db.connect()
        con.execute("UPDATE preis SET quelle = ? WHERE vorhaben = ?", (quelle, vid))
        con.close()
        return pid

    def runde(self, jetzt=None):
        n = len(self.raus)
        melden.runde(jetzt or self.TAG)
        return self.raus[n:]

    def test_zielpreis_einmal(self):
        vid = self.treffer()
        self.assertEqual(self.runde(), [("Zielpreis erreicht", "Lampe: 90,00 € bei Shop (Ziel 100,00 €)", f"http://kauf.example/#v/{vid}")])
        self.assertEqual(self.runde(), [])
        self.preis(vid, 8500)                                                    # noch billiger: wieder melden
        self.assertEqual(len(self.runde()), 1)
        self.preis(vid, 12000)                                                   # über dem Ziel: neu scharf
        self.assertEqual(self.runde(), [])
        self.preis(vid, 9500)
        self.assertEqual(len(self.runde()), 1)

    def test_mehrere_zusammen_und_ohne_inhalt(self):
        for i in range(12):
            self.treffer(f"Nr {i}")
        (_, text, klick), = self.runde()
        self.assertEqual((len(text.splitlines()), text.splitlines()[-1], klick), (11, "und 2 weitere", "http://kauf.example/#liste"))
        melden.einstellen({"inhalt": False})
        self.treffer("Geheim")
        (_, text, _), = self.runde()
        self.assertEqual(text, "Ein Vorhaben hat seinen Zielpreis erreicht.")

    def test_zielpreise_abschaltbar(self):
        con = db.connect()                                                       # Stand vor 0.7.1: den Haken gab es noch nicht
        self.assertEqual(con.execute("SELECT count(*) FROM einstellung WHERE schluessel = 'melde_ziel'").fetchone()[0], 0)
        con.close()
        self.assertIs(melden.zeigen()["ziel"], True)
        vid = self.treffer()
        self.assertEqual(len(self.runde()), 1)
        melden.einstellen({"ziel": False})
        self.preis(vid, 12000)
        self.assertEqual(self.runde(), [])
        self.preis(vid, 9000)
        self.assertEqual(self.runde(), [])
        melden.einstellen({"ziel": True})                                        # war zwischendurch über dem Ziel: meldet sich wieder
        self.assertEqual(len(self.runde()), 1)

    def test_was_nicht_gemeldet_wird(self):
        self.treffer(quelle="")                                                  # von Hand eingetragen
        self.treffer("Zu teuer", 11000)
        vorhaben.wecker_abhaken({"id": self.treffer("Gesehen")})
        self.assertEqual(self.runde(), [])

    def test_nachts_still_und_ausfall(self):
        self.treffer()
        self.assertEqual(self.runde(datetime.datetime(2026, 12, 28, 23)) + self.runde(datetime.datetime(2026, 12, 28, 7, 59)), [])
        self.kaputt = True
        self.assertEqual(self.runde(), [])
        self.assertIn("nicht erreichbar", melden.zeigen()["letzte"]["fehler"])
        self.assertIn("letzte Benachrichtigung kam nicht an", betrieb.status()["hinweise"])
        with self.assertRaises(ValueError):
            melden.test({})
        self.kaputt = False
        self.assertEqual(len(self.runde()), 1)                                   # nachgeholt
        self.assertIsNone(melden.zeigen()["letzte"]["fehler"])
        melden.einstellen({"an": False})
        self.treffer("Zweite")
        self.assertEqual(self.runde(), [])

    def test_rueckgaengig_bleibt_moeglich(self):
        vid = self.treffer()
        marke = vorhaben.speichern({"id": vid, "titel": "Neuer Name"})["zurueck"]
        self.runde()
        vorhaben.zurueck({"marke": marke})
        self.assertEqual(vorhaben.eins(vid)["titel"], "Lampe")

    def test_schwellen_beim_zielpreis(self):
        vid = self.treffer(betrag=10000)
        self.assertEqual(len(self.runde()), 1)
        for betrag, n in ((9990, 0), (9510, 0), (9500, 1), (9030, 0), (10300, 0), (9900, 0), (10301, 0), (9990, 1)):
            self.preis(vid, betrag)
            self.assertEqual(len(self.runde()), n, betrag)
        vorhaben.speichern({"id": vid, "ziel": 9900})                            # strengeres Ziel, noch nicht erreicht
        self.assertEqual(self.runde(), [])
        self.preis(vid, 9890)
        self.assertEqual(len(self.runde()), 1)
        vorhaben.speichern({"id": vid, "ziel": 12000})                           # großzügiger: den Preis kennt der User schon
        self.assertEqual(self.runde(), [])

    def sturz(self, *preise, **mehr):
        """Vorhaben ohne Ziel mit abgerufenen Preisen: (vor wie vielen Tagen, Betrag)."""
        vid = vorhaben.speichern({"titel": "Lampe", "status": "aktiv", **mehr})["id"]
        for tage, betrag, *shop in preise:
            self.am(vid, tage, betrag, *shop)
        return vid

    def am(self, vid, tage, betrag, shop="Shop"):
        tag = (datetime.date.today() - datetime.timedelta(days=tage)).isoformat()
        vorhaben.preis_neu({"vorhaben": vid, "shop": shop, "betrag": betrag, "versand": 0, "am": tag})
        con = db.connect()
        con.execute("UPDATE preis SET quelle = 'abruf'")
        con.close()

    def heute(self, tage=0):
        return self.runde(datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=tage), datetime.time(12)))

    def test_preissturz(self):
        vid = self.sturz((60, 10000), (10, 10200), (0, 8000))
        self.assertEqual(self.heute(), [("Preissturz", "Lampe: 80,00 € bei Shop, sonst um 100,00 € (−20 %)", f"http://kauf.example/#v/{vid}")])
        self.assertEqual(self.heute(), [])
        self.am(vid, 0, 7700)
        self.assertEqual(self.heute(), [])
        self.am(vid, 0, 7600)                                                    # weitere 5 %
        self.assertEqual(len(self.heute()), 1)
        melden.einstellen({"sturz": False})
        self.sturz((60, 10000), (0, 8000))
        self.assertEqual(self.heute(), [])

    def test_kein_preissturz(self):
        for grund, preise, mehr in (
                ("nur 14 %", [(60, 10000), (0, 8600)], {}),
                ("unter 5 €", [(60, 2000), (0, 1501)], {}),
                ("war schon so tief", [(80, 8000), (70, 10000), (0, 8000)], {}),
                ("Verlauf zu kurz", [(20, 10000), (0, 8000)], {}),
                ("neuer Shop", [(60, 10000), (0, 8000, "Anderer")], {}),
                ("hat ein Ziel", [(60, 10000), (0, 8000)], {"ziel": 7000}),
                ("gilt schon lange", [(60, 10000), (20, 8000)], {}),
                ("nicht offen", [(60, 10000), (0, 8000)], {"status": "verworfen"})):
            vid = self.sturz(*preise, **mehr)
            self.assertEqual(self.heute(), [], grund)
            vorhaben.loeschen({"id": vid})

    def test_woche(self):
        def alt(vid):
            con = db.connect()
            con.execute("UPDATE vorhaben SET angelegt = '2026-01-01T00:00:00+00:00' WHERE id = ?", (vid,))
            con.close()
        melden.einstellen({"an": False})
        melden.einstellen({"an": True, "woche": True})
        alt(vorhaben.speichern({"titel": "Liegt lange"})["id"])
        vorhaben.speichern({"titel": "Ganz neu"})
        melden._merken({"samstag": melden._samstag(datetime.datetime(2026, 12, 28, 12))})
        sa = datetime.datetime(2027, 1, 2, 9)                                    # ein Samstag
        self.assertEqual(self.runde(datetime.datetime(2027, 1, 1, 12)) + self.runde(sa - datetime.timedelta(minutes=1)), [])
        (titel, text, _), = self.runde(sa)
        self.assertEqual((titel, text), ("Kaufzentrale: Wochenübersicht", "1 × seit über 7 Tagen im Eingang"))
        self.assertEqual(self.runde(sa + datetime.timedelta(days=3)), [])
        self.assertEqual(self.runde(sa + datetime.timedelta(days=7)), [])        # nichts dazugekommen
        alt(vorhaben.speichern({"titel": "Zweites"})["id"])
        (_, text, _), = self.runde(sa + datetime.timedelta(days=15))             # Server am Samstag aus: am Sonntag nachgeholt
        self.assertEqual(text, "2 × seit über 7 Tagen im Eingang")

    def test_stoerung_einmal(self):
        melden.einstellen({"speicher": True, "sicherung": True})
        alt, stand = betrieb.status, {"frei": 900 << 20, "vorhaben": 1, "sicherung": None}
        betrieb.status = lambda: stand
        try:
            for frei, n in ((900, 1), (700, 0), (1500, 0), (900, 0), (2100, 0), (1500, 0), (1000, 1)):
                stand["frei"] = frei << 20
                self.assertEqual(len(self.runde()), n, frei)
            stand["sicherung"] = "2026-01-01T00:00:00"
            (_, text, _), = self.runde()                                         # nur das Neue
            self.assertEqual(text, "letzte Sicherung älter als drei Tage")
            self.assertEqual(self.runde(), [])
        finally:
            betrieb.status = alt

    def test_alter_haken_fuer_stoerungen_gilt_weiter(self):
        con = db.connect()
        con.execute("DELETE FROM einstellung WHERE schluessel IN ('melde_sicherung', 'melde_speicher', 'melde_abruf', 'melde_shop')")
        self.assertTrue(all(melden.zeigen()[k] for k in melden.STOERUNGEN))
        con.execute("INSERT INTO einstellung VALUES ('melde_stoerung', '0')")
        con.close()
        self.assertFalse(any(melden.zeigen()[k] for k in melden.STOERUNGEN))
        self.assertTrue(melden.einstellen({"speicher": True})["speicher"])
        self.assertFalse(melden.zeigen()["shop"])

    def test_einstellungen(self):
        self.assertIs(melden.zeigen()["token"], True)
        self.assertNotIn("tk_geheim", json.dumps(melden.zeigen()))
        melden.einstellen({"token": ""})
        self.assertIs(melden.zeigen()["token"], True)
        self.assertIs(melden.einstellen({"token_weg": True})["token"], False)
        for bad in ({"server": ""}, {"server": "quatsch"}, {"kanal": "a b"}, {"an": 1}):
            with self.assertRaises(ValueError, msg=bad):
                melden.einstellen(bad)
        name = os.path.basename(db.backup("test"))
        melden.einstellen({"kanal": "neu"})
        vorhaben.wiederherstellen({"name": name})
        self.assertEqual(melden.zeigen()["kanal"], "neu")                        # wie das Passwort: gilt weiter


class BetriebTest(unittest.TestCase):
    def test_gesamt(self):
        jetzt = datetime.datetime(2026, 12, 28, 12)
        gut = {"frei": 50 << 30, "vorhaben": 3, "sicherung": "2026-12-28T03:00:00", "ruhen": 0}
        f = lambda **k: betrieb.gesamt({**gut, **k}, jetzt)
        self.assertEqual(f(), ([], []))
        self.assertEqual(len(f(frei=1 << 30)[1]), 1)
        self.assertEqual(len(f(frei=(1 << 30) - 1)[0]), 1)
        self.assertEqual(f(frei=None), ([], []))
        self.assertEqual(len(f(sicherung="2026-12-20T03:00:00")[0]), 1)
        self.assertEqual(f(sicherung=None)[1], ["noch keine Sicherung"])
        self.assertEqual(f(sicherung=None, vorhaben=0), ([], []))
        self.assertEqual(f(ruhen=2)[1], ["2 Shops ruhen"])

    def test_abruf_lage(self):
        leeren()
        jetzt = datetime.datetime(2026, 12, 28, 12, tzinfo=datetime.timezone.utc)
        vor = lambda tage: (jetzt - datetime.timedelta(days=tage)).isoformat(timespec="seconds")
        vid = vorhaben.speichern({"titel": "Lampe", "status": "aktiv", "url": "https://shop.example/p"})["id"]
        con = db.connect()
        self.addCleanup(con.close)
        lage = lambda an=True: betrieb.abruf_lage(con, an, jetzt)
        self.assertEqual(lage(), (False, []))                                    # noch nie abgerufen: keine Störung
        con.execute("INSERT OR REPLACE INTO quelle (host, versuch) VALUES ('shop.example', ?)", (vor(1.9),))
        self.assertFalse(lage()[0])
        con.execute("UPDATE quelle SET versuch = ?", (vor(2.1),))
        self.assertTrue(lage()[0])
        self.assertFalse(lage(an=False)[0])
        con.execute("UPDATE quelle SET ruhe_bis = ?", (vor(-1),))
        self.assertFalse(lage()[0])                                              # der einzige Shop ruht

        def probe(tage, zustand):
            con.execute("INSERT INTO probe (am, host, art, zustand) VALUES (?, 'shop.example', 'abruf', ?)", (vor(tage), zustand))
        for t in (6, 5, 4, 3):
            probe(t, "gesperrt")
        self.assertEqual(lage()[1], [])                                          # lieferte noch nie Preise
        probe(6.5, "ok")
        self.assertEqual(lage()[1], [])
        con.execute("DELETE FROM probe WHERE zustand = 'ok'")
        probe(8, "ok")
        self.assertEqual(lage()[1], ["shop.example"])
        probe(1, "pruefen")                                                      # ein Vorschlag heißt: Der Shop liefert noch
        self.assertEqual(lage()[1], [])
        con.execute("DELETE FROM probe WHERE zustand = 'pruefen'")
        con.execute("UPDATE vorhaben SET status = 'gekauft' WHERE id = ?", (vid,))
        self.assertEqual(lage()[1], [])

    def test_gesund(self):
        self.assertEqual(betrieb.gesund(), (True, ""))
        halt = threading.Event()
        lebt = threading.Thread(target=halt.wait, name="Preisabruf", daemon=True)
        tot = threading.Thread(target=lambda: None, name="Sicherung")
        for t in (lebt, tot):
            t.start()
        tot.join()
        self.addCleanup(halt.set)
        with unittest.mock.patch.object(betrieb, "dienste", [lebt]):
            self.assertEqual(betrieb.gesund(), (True, ""))
        with unittest.mock.patch.object(betrieb, "dienste", [lebt, tot]):
            self.assertEqual(betrieb.gesund(), (False, "Dienst läuft nicht mehr: Sicherung"))
        with unittest.mock.patch.object(db, "DATA_DIR", os.path.join(_TMP, "fehlt")):
            self.assertEqual(betrieb.gesund(), (False, "Datenordner nicht beschreibbar"))
        # ein nicht beschreibbarer Ordner; als root darf man immer schreiben, deshalb nachgestellt
        with unittest.mock.patch.object(os, "access", return_value=False):
            self.assertFalse(betrieb.gesund()[0])

    def test_healthz(self):
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        url = f"http://127.0.0.1:{srv.server_address[1]}/healthz"
        with urllib.request.urlopen(url) as r:
            self.assertEqual(json.loads(r.read()), {"ok": True, "why": "", "version": server.sources.VERSION})
        with unittest.mock.patch.object(betrieb, "gesund", return_value=(False, "Grund")), self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(url)
        self.assertEqual((e.exception.code, json.loads(e.exception.read())["why"]), (503, "Grund"))

    def test_sicherung_trotz_kaputter_konten(self):
        """Ein Fehler bei den Konten beendet weder den Dienst noch fällt die eigene Sicherung aus."""
        class Ende(Exception):
            pass
        with unittest.mock.patch.object(konten, "aufraeumen"), unittest.mock.patch.object(konten, "aktive", side_effect=OSError), \
                unittest.mock.patch.object(db, "daily_backup") as sichern, unittest.mock.patch.object(server.time, "sleep", side_effect=Ende), \
                unittest.mock.patch("sys.stderr"), self.assertRaises(Ende):
            server._backup_loop()
        sichern.assert_called_once()

    def test_status(self):
        leeren()
        v = betrieb.status()
        self.assertGreater(v["datenbank"], 0)
        self.assertEqual((v["vorhaben"], v["ruhen"]), (0, 0))


class EigeneListeTest(KontenTest):
    """Ohne gemeinsamen Ordner und ohne Passwort: Hinein geht es nur mit dem Startcode aus dem Protokoll."""

    def setUp(self):
        super().setUp()
        self.addCleanup(self.weg)

    def weg(self):
        zugang._falsch.clear()
        for n in os.listdir(_TMP):
            if n.startswith("zugang.json"):
                os.remove(os.path.join(_TMP, n))

    def frisch(self):
        anmeldung.entfernen()
        with unittest.mock.patch.dict(os.environ, {"GERAETE_DIR": ""}), unittest.mock.patch("builtins.print") as p:
            geraeteliste.beim_start()
        return next(a.args[0] for a in p.call_args_list if a.args[0].startswith("Startcode ")).split()[1]

    def frei(self, code, name="PC", cookie=""):
        status, out, h = self.req("/api/zugang", {"aktion": "freischalten", "code": code, "name": name}, cookie)
        return status, out, (h["Set-Cookie"] or "").split(";")[0]

    def test_der_erste_besucher_bekommt_nichts(self):
        vorhaben.speichern({"titel": "Meins"})
        start = self.frisch()
        st = self.ok("/api/anmeldung")
        self.assertEqual((st["eingerichtet"], st["angemeldet"], st["gast"], st["passwort"]), (False, False, False, False))
        for path, body in (("/api/stand", None), ("/api/anmeldung/einrichten", {"passwort": "fremdfremd"}), ("/api/konten", None)):
            self.assertEqual(self.req(path, body)[0], 401, path)
        self.assertEqual(self.req("/api/anmeldung", {"passwort": "fremdfremd"})[0], 403)
        self.assertEqual(self.req("/api/konto", {"aktion": "anfangen", "name": "X"})[0], 403)
        self.assertFalse(self.ok("/api/zugang")["admin"])
        self.assertEqual(self.frei("AAAA-AAAA")[0], 400)
        code, out, c = self.frei(start)
        self.assertEqual((code, out["da"], [g["name"] for g in out["geraete"]]), (200, False, ["PC"]))
        self.assertEqual(self.titel(c), ["Meins"])
        self.assertEqual(self.frei(start)[0], 400)                               # der Startcode gilt einmal
        self.assertTrue(self.ok("/api/anmeldung")["gast"])                       # ab jetzt sind alle anderen Gäste

    def test_weiteres_geraet_und_entfernen(self):
        _, _, c = self.frei(self.frisch())
        self.assertEqual(self.req("/api/zugang", {"aktion": "code"})[0], 400)
        code, out, h = self.frei(self.ok("/api/zugang", {"aktion": "code"}, c)["code"], "Handy")
        self.assertEqual(code, 200, out)
        self.ok("/api/zugang", {"aktion": "entfernen", "id": next(g["id"] for g in out["geraete"] if g["name"] == "PC")}, h)
        self.assertEqual([self.ok("/api/anmeldung", cookie=x)["angemeldet"] for x in (c, h)], [False, True])
        self.frisch()                                                            # die Liste übersteht einen Neustart
        self.assertTrue(self.ok("/api/anmeldung", cookie=h)["angemeldet"])

    def test_falsche_codes(self):
        start = self.frisch()
        for _ in range(zugang.VERSUCHE):
            self.frei("AAAA-AAAA")
        self.assertIn("Zu viele", self.frei(start)[1]["error"])

    def test_gast_ansicht_nimmt_keinen_code(self):
        start = self.frisch()
        _, _, c = self.frei(start)
        neu = self.ok("/api/zugang", {"aktion": "code"}, c)["code"]
        _, _, h = self.req("/api/ansicht", {"an": True}, c)
        self.assertEqual(self.frei(neu, cookie=f"{c}; {h['Set-Cookie'].split(';')[0]}")[0], 400)
        self.assertEqual(self.frei(neu, "Handy")[0], 200)                         # nicht verbraucht

    def test_update_mit_passwort(self):
        """Bis 0.8.2 gab es immer ein Passwort: Es gilt weiter, auch für offene Sitzungen."""
        with unittest.mock.patch("builtins.print"), unittest.mock.patch.dict(os.environ, {"GERAETE_DIR": ""}):
            geraeteliste.beim_start()
        self.assertTrue(self.ok("/api/anmeldung", cookie=self.chef)["angemeldet"])
        self.assertEqual(self.req("/api/anmeldung", {"passwort": "testpasswort"})[0], 200)
        self.assertTrue(self.ok("/api/anmeldung")["gast"])


@unittest.skipUnless(zugang.fcntl, "braucht fcntl (Linux, macOS)")
class GeraetelisteTest(KontenTest):
    """Gemeinsame Geräteliste: Ein in einem anderen Tool freigeschaltetes Gerät ist hier angemeldet, sonst ändert sich nichts.

    Erbt von KontenTest: Alles, was für Gäste gilt, gilt mit eingehängter Liste genauso."""
    PC = "http://pokedex.home.arpa"

    def setUp(self):
        super().setUp()
        self.ordner = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.dex = Tool("Pokédex", "pokedex_geraet", self.ordner)
        self.addCleanup(shutil.rmtree, self.dex.dir, True)
        self.glas = {}
        self.dex.ruf(self.glas, self.PC, "einschalten", code=self.dex.code, name="PC")
        self.dex.ruf(self.glas, self.PC, "hier")
        self.start()

    def tearDown(self):
        zugang._gem.update(ordner="", fehler="", kopie=None)
        for n in os.listdir(_TMP):
            if n.startswith("zugang.json"):
                os.remove(os.path.join(_TMP, n))
        super().tearDown()

    def start(self, ordner=None):
        with unittest.mock.patch.dict(os.environ, {"GERAETE_DIR": self.ordner if ordner is None else ordner}), unittest.mock.patch("sys.stdout"), unittest.mock.patch("sys.stderr"):
            geraeteliste.beim_start()

    def liste(self):
        with open(os.path.join(self.ordner, "geraete.json"), encoding="utf-8") as f:
            return json.load(f)

    # Der Testserver steht auf 127.0.0.1; für den Baustein ist er unter einem Namen im Heimnetz erreichbar
    HOST = "kauf.home.arpa"

    def zg(self, aktion, cookie="", **rumpf):
        return self.req("/api/zugang", {"aktion": aktion, "adresse": f"http://{self.HOST}", **rumpf}, cookie, Host=self.HOST)

    def angemeldet(self, cookie):
        return self.ok("/api/anmeldung", cookie=cookie)["angemeldet"]

    def geraet(self):
        """Der Weg im Browser: hier Gast, im Pokédex bestätigen, zurück mit der Karte. Gibt den Cookie dieses Browsers hier zurück."""
        code, out, _ = self.zg("bitte")
        self.assertEqual((code, out["ueber"]), (200, [{"app": "Pokédex", "url": self.PC}]))
        self.assertEqual(self.dex.ruf(self.glas, self.PC, "wer_bittet", bitte=out["bitte"]), {"app": "Kaufzentrale", "url": f"http://{self.HOST}"})
        r = self.dex.ruf(self.glas, self.PC, "reihe", bitte=out["bitte"])
        code, out, h = self.zg("anmelden", karte=r["karte"])
        self.assertEqual((code, out), (200, {"weiter": "", "fertig": True}))
        self.assertIn("HttpOnly", h["Set-Cookie"])
        return h["Set-Cookie"].split(";")[0]

    def test_im_anderen_tool_freigeschaltet_ist_hier_angemeldet(self):
        vorhaben.speichern({"titel": "Meins"})
        c = self.geraet()
        self.assertEqual(self.titel(c), ["Meins"])
        st = self.ok("/api/anmeldung", cookie=c)
        self.assertEqual((st["angemeldet"], st["liste"], st["gast"]), (True, True, False))
        z = self.ok("/api/zugang", cookie=c)
        self.assertEqual([g["name"] for g in z["geraete"]], ["PC"])
        self.assertIn({"app": "Kaufzentrale", "url": f"http://{self.HOST}", "da": True}, z["adressen"])
        self.ok("/api/konten/einstellen", {"plaetze": 5}, c)                     # auch die Wege des Betreibers
        self.ok("/api/anmeldung/aendern", {"alt": "testpasswort", "neu": "neuespasswort"}, c)
        self.ok("/api/anmeldung/abmelden", {"alle": True}, c)
        self.assertFalse(self.angemeldet(self.chef))
        self.assertTrue(self.angemeldet(c))
        # im Pokédex entfernt: hier wieder Gast
        self.dex.ruf(self.glas, self.PC, "entfernen", id=z["geraet"])
        self.assertFalse(self.angemeldet(c))

    def test_gast_kommt_so_nicht_hinein(self):
        for aktion in ("hier", "reihe", "wer_bittet", "wach", "entfernen"):
            self.assertEqual(self.zg(aktion, id=self.liste()["geraete"][0]["id"])[0], 400, aktion)
        code = self.dex.ruf(self.glas, self.PC, "code")["code"]
        for aktion in ("einschalten", "code", "ausschalten", "ansicht"):       # gibt es hier nicht oder nur am freigeschalteten Gerät
            self.assertEqual(self.zg(aktion, code=code, an=True)[0], 400, aktion)
        self.assertEqual(self.zg("freischalten", code="AAAA-AAAA")[0], 400)
        self.assertEqual(self.zg("anmelden", karte="x")[0], 400)
        self.assertEqual(self.req("/api/zugang", {"aktion": "bitte", "adresse": f"http://{self.HOST}"}, Host=self.HOST, Origin="http://fremd.example")[0], 403)
        out = self.ok("/api/zugang")
        self.assertFalse({"geraete", "adressen", "tools"} & set(out))
        self.assertFalse(out["admin"])
        self.assertEqual(self.req("/api/geraeteliste", {"an": False})[0], 401)

    def test_gast_modus_aus_laesst_niemanden_hinein(self):
        """Im Baustein heißt „aus“: jeder darf alles. Hier heißt es: nur noch mit Anmeldung."""
        c = self.geraet()
        self.ok("/api/konten/einstellen", {"an": False}, self.chef)
        self.assertFalse(self.liste()["tools"]["Kaufzentrale"])
        self.assertTrue(self.liste()["tools"]["Pokédex"])
        st = self.ok("/api/anmeldung")
        self.assertEqual((st["angemeldet"], st["gast"]), (False, False))
        self.assertEqual(self.req("/api/stand")[0], 401)
        self.assertFalse(self.ok("/api/zugang")["admin"])
        self.assertTrue(self.angemeldet(c))
        self.dex.ruf(self.glas, self.PC, "ausschalten")                          # auch wenn er überall aus ist
        self.assertFalse(self.angemeldet(""))

    def test_gast_modus_schalten_beide_seiten(self):
        self.assertTrue(self.liste()["tools"]["Kaufzentrale"])
        self.dex.ruf(self.glas, self.PC, "ausschalten", app="Kaufzentrale")
        self.assertFalse(self.ok("/api/anmeldung")["gast"])
        self.assertFalse(konten.an())
        self.start()                                                             # der Neustart ändert nichts
        self.assertFalse(self.liste()["tools"]["Kaufzentrale"])
        self.dex.ruf(self.glas, self.PC, "einschalten", app="Kaufzentrale")
        self.assertTrue(self.ok("/api/anmeldung")["gast"])

    def test_verbinden_schaltet_anderswo_nichts_ein(self):
        d = self.liste()
        d.update(an=False, tools={"VR-Navigator": None, "Pokédex": False})
        with open(os.path.join(self.ordner, "geraete.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.start()
        self.assertEqual(self.liste()["tools"], {"VR-Navigator": None, "Pokédex": False, "Kaufzentrale": True})
        self.ok("/api/konten/einstellen", {"an": False}, self.chef)
        self.ok("/api/konten/einstellen", {"an": True}, self.chef)
        self.assertEqual(self.liste()["tools"], {"VR-Navigator": None, "Pokédex": False, "Kaufzentrale": True})

    def ohne_passwort(self):
        with unittest.mock.patch.dict(os.environ, {"ANMELDUNG_ZURUECKSETZEN": "1"}), unittest.mock.patch("builtins.print"):
            anmeldung.zuruecksetzen_beim_start()

    def test_ohne_passwort(self):
        """Der übliche Fall: Liste eingehängt, nie ein Passwort. Eigene Geräte sind Betreiber, alle anderen Gäste."""
        vorhaben.speichern({"titel": "Meins"})
        self.ohne_passwort()
        c = self.geraet()
        self.assertEqual(self.titel(c), ["Meins"])
        st = self.ok("/api/anmeldung")
        self.assertEqual((st["eingerichtet"], st["passwort"], st["gast"], st["angemeldet"]), (True, False, True, False))
        self.assertEqual(self.req("/api/stand")[0], 401)
        self.assertEqual(self.titel(self.konto("Gast")), [])
        self.assertEqual(self.req("/api/anmeldung/einrichten", {"passwort": "fremdfremd"})[0], 401)
        self.assertEqual(self.req("/api/anmeldung", {"passwort": ""})[0], 403)
        self.assertEqual(self.req("/api/geraeteliste", {"an": False}, c)[0], 400)      # sonst käme niemand mehr hinein
        self.assertTrue(self.angemeldet(c))

    def test_passwort_freiwillig_dazu_und_wieder_weg(self):
        self.ohne_passwort()
        c = self.geraet()
        self.ok("/api/anmeldung/einrichten", {"passwort": "geheim123"}, c)
        self.assertEqual(anmeldung.sitzungen(), 0)                               # das Gerät braucht keine Sitzung daneben
        _, _, h = self.req("/api/anmeldung", {"passwort": "geheim123"})
        mit = h["Set-Cookie"].split(";")[0]
        self.assertTrue(self.angemeldet(mit))
        self.assertEqual(self.req("/api/anmeldung/entfernen", {}, mit)[0], 403)    # sperrte sich selbst aus
        self.assertEqual(self.req("/api/anmeldung/entfernen", {})[0], 403)
        self.ok("/api/anmeldung/entfernen", {}, c)
        self.assertFalse(self.angemeldet(mit))
        self.assertTrue(self.angemeldet(c))

    def test_leere_oder_beschaedigte_liste_ohne_passwort(self):
        self.ohne_passwort()
        c = self.geraet()
        with open(os.path.join(self.ordner, "geraete.json"), "w", encoding="utf-8") as f:
            f.write("{kaputt")
        with unittest.mock.patch("sys.stderr"):
            for cookie in (c, ""):
                st = self.ok("/api/anmeldung", cookie=cookie)
                self.assertEqual((st["eingerichtet"], st["angemeldet"], st["gast"]), (False, False, False))
                self.assertEqual(self.req("/api/stand", cookie=cookie)[0], 401)
        self.assertEqual(self.req("/api/anmeldung/einrichten", {"passwort": "fremdfremd"})[0], 401)
        self.assertEqual(self.req("/api/konto", {"aktion": "anfangen", "name": "X"})[0], 403)
        code, out, h = self.zg("freischalten", code=zugang.startcode(), name="Neu")
        self.assertEqual((code, [g["name"] for g in out["geraete"]]), (200, ["Neu"]))
        self.assertTrue(self.angemeldet(h["Set-Cookie"].split(";")[0]))

    def test_code_gilt_in_beide_richtungen(self):
        self.ohne_passwort()
        d = self.liste()
        d["tools"]["VR-Navigator"] = None
        with open(os.path.join(self.ordner, "geraete.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.ok("/api/konten/einstellen", {"an": False}, self.geraet())
        vorher = self.liste()["tools"]
        code = self.dex.ruf(self.glas, self.PC, "code")["code"]
        status, out, h = self.zg("freischalten", code=code, name="Handy")
        self.assertEqual(status, 200, out)
        c = h["Set-Cookie"].split(";")[0]
        self.assertTrue(self.angemeldet(c))
        self.assertEqual(self.liste()["tools"], vorher)                          # weder hier noch anderswo geht der Gast-Modus davon an
        self.assertEqual(self.zg("freischalten", code=code, name="Handy")[0], 400)   # nur einmal
        code = self.zg("code", c)[1]["code"]
        glas = {}
        self.dex.ruf(glas, self.PC, "freischalten", code=code, name="Tablet")
        self.assertTrue(self.dex.wer(glas, self.PC).geraet)

    def test_abschalten_und_weggefallener_ordner(self):
        c = self.geraet()
        self.ok("/api/geraeteliste", {"an": False}, c)
        self.assertFalse(self.angemeldet(c))
        self.assertTrue(self.angemeldet(self.chef))
        self.assertFalse(self.ok("/api/anmeldung")["geraete"])
        self.assertEqual(self.zg("freischalten", code="AAAA-AAAA")[0], 400)
        self.assertTrue(self.geraet())                                           # die Reihe der anderen Tools läuft trotzdem durch
        self.ok("/api/geraeteliste", {"an": True}, self.chef)
        c = self.geraet()
        self.assertTrue(self.angemeldet(c))
        self.start("")                                                           # Volume fehlt nach einem Neustart: Die letzte Kopie gilt
        self.assertTrue(self.angemeldet(c))
        self.assertFalse(self.angemeldet(""))
        self.assertNotIn("geraete", self.ok("/api/zugang"))
        self.assertEqual(self.zg("bitte")[0], 400)
        self.start()
        self.assertTrue(self.angemeldet(c))
        shutil.rmtree(self.ordner)                                               # im Betrieb verschwunden
        with unittest.mock.patch("sys.stderr"):
            self.assertFalse(self.angemeldet(c))
            self.assertTrue(self.angemeldet(self.chef))

    def test_beschaedigte_liste_mit_passwort(self):
        c = self.geraet()
        konten.einstellen({"an": False})
        geraeteliste.beim_start()
        self.start()
        with open(os.path.join(self.ordner, "geraete.json"), "w", encoding="utf-8") as f:
            f.write("{kaputt")
        with unittest.mock.patch("sys.stderr"):
            self.assertFalse(self.angemeldet(c))
        self.assertTrue(self.angemeldet(self.chef))
        self.assertFalse(konten.an())                                            # der Gast-Modus geht davon nicht an

    def test_gast_ansicht_am_freigeschalteten_geraet(self):
        c = self.geraet()
        _, _, h = self.req("/api/ansicht", {"an": True}, c)
        beide = f"{c}; {h['Set-Cookie'].split(';')[0]}"
        st = self.ok("/api/anmeldung", cookie=beide)
        self.assertEqual((st["angemeldet"], st["probe"]), (False, True))
        self.assertNotIn("geraete", self.ok("/api/zugang", cookie=beide))
        self.assertEqual(self.zg("hier", beide)[0], 400)

    def test_seite_anmelden(self):
        code, raw, h = self.req("/anmelden", roh=True)
        self.assertEqual((code, raw), (200, zugang.SEITE))
        self.assertIn("connect-src 'self' http: https:;", h["Content-Security-Policy"])
        self.assertNotIn("connect-src", self.req("/", roh=True)[2]["Content-Security-Policy"])
        self.assertNotIn("connect", h)

    def test_wiederherstellen_laesst_die_wahl(self):
        vorhaben.speichern({"titel": "A"})
        name = os.path.basename(db.backup("x"))
        self.ok("/api/geraeteliste", {"an": False}, self.chef)
        self.ok("/api/sicherung/wiederherstellen", {"name": name}, self.chef)
        self.assertFalse(geraeteliste.an())


if __name__ == "__main__":
    unittest.main()
