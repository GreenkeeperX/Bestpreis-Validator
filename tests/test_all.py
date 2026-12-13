"""Alle Tests ohne Netz und ohne Fremdpakete: python3 -m unittest tests.test_all"""
import base64
import io
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

_TMP = tempfile.mkdtemp(prefix="kaufzentrale-test-")
os.environ["DATA_DIR"] = _TMP

from app import anmeldung, db, geld, importe, links, server, vorhaben  # noqa: E402


def tearDownModule():
    shutil.rmtree(_TMP, ignore_errors=True)


def leeren():
    db.migrate()
    con = db.connect()
    con.execute("DELETE FROM vorhaben")
    con.close()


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
        self.assertEqual(b["tief"], 9000)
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
        for h in ("localhost:8790", "192.168.1.5:8790", "[::1]:8790", "homeserver", "nas.local", "kauf.home.arpa"):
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
        self.assertEqual(st, {"aktiv": True, "eingerichtet": True, "angemeldet": False})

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
        # Einrichten geht nur einmal
        self.assertEqual(self.req("/api/anmeldung/einrichten", {"passwort": "nochmalneu1"}, cookie=False)[0], 403)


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


if __name__ == "__main__":
    unittest.main()
