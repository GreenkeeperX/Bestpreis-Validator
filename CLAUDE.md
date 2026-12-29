# Hinweise für die Arbeit am Repository

**Dieses Repository ist öffentlich.** Vor jedem Commit und jedem Push prüfen, dass nirgends private Angaben stehen:
nicht im Code, in Kommentaren, Tests, Beispielen, in README, ROADMAP.md oder Commit-Texten.

Nicht hinein gehören:
- Namen von Personen, auch Vornamen und Benutzernamen. Wer das Tool nutzt, heißt „User“ oder gar nicht;
  Entscheidungen stehen mit Datum, ohne Herkunft,
- Hostnamen, interne Domains, IP-Adressen, Zugangsdaten, API-Schlüssel,
- eigene Daten: eigene Wunschlisten, Exporte, Preise, Bestellungen. Testdaten sind erfunden,
- private Übergabeunterlagen aus der früheren Entwicklung.

Prüfung vor dem Push, zum Beispiel:

    git diff origin/main --stat
    git grep -n -i -E "192\.168\.|10\.0\.|@[a-z0-9-]+\.(de|com)|token|passw"

Feste Regeln (wie im eShopKompass, VR-Navigator und Pokédex):
- nur die Python-Standardbibliothek und reines JavaScript ohne Build, keine Abhängigkeiten,
- Quellen schonend abrufen: Pausen je Server, bei 403 und 429 ruht die Quelle 24 Stunden, ehrliche Kennung, keine
  Umgehung von Sperren; das Lesezeichen bleibt als zweiter Weg,
- die Härtung des Containers bleibt (read_only, cap_drop ALL, no-new-privileges, Benutzer 10001),
- Beträge sind ganze Cent; unbekannt ist `None`/`null`, nie 0, und steht beim Sortieren zuletzt,
- Farben haben eine feste Bedeutung (docs/oberflaeche.md); Gold nur für den belegten besten Preis,
- jede Version mit Tests (`python3 -m unittest tests.test_all`), neuer Nummer und Eintrag in `NEUIGKEITEN` in
  `app/sources.py`, aktueller README und ROADMAP.md. Die ROADMAP führt nur Geplantes, Offenes und Entscheidungen,
- die Datenbank lädt nach jedem Update weiter: neue Tabellen in `db.SCHEMA`, neue Spalten in `db.COLUMNS`, nie löschen
  oder umbenennen; vor dem Update sichert `db.migrate` selbst,
- eigene Pull Requests dürfen nach grüner CI nach `main` gemergt werden (Freigabe vom 13.12.2026); kein Release-Tag
  und kein Deployment ohne ausdrückliche Zustimmung.

## Aufbau

- `app/server.py`: Webserver, JSON-Schnittstelle, Host- und Origin-Prüfung, Sperre ohne Sitzung, Export
- `app/anmeldung.py`: freiwilliges Passwort (scrypt), Sitzungen, Sperre nach Fehlversuchen
- `app/konten.py`: Gast-Modus und Konten; jedes Konto hat eine eigene Datei, `db.konto` wählt sie je Anfrage. Ein neuer Weg unter
  `/api/` gehört in genau eine Klasse in `server.py` (`KONTO_*` oder `BETREIBER_*`)
- `app/geraeteliste.py`: freigeschaltete Geräte, auf Wunsch gemeinsam mit den Schwesterprojekten; wer keines hat, ist nie Betreiber. `app/zugang.py` und `app/anmelden.html` sind deren Baustein und
  bleiben Zeichen für Zeichen gleich; Eigenes gehört nach `geraeteliste.py`. Von dort zählt nur `Wer.geraet`, nie `Wer.admin`.
  Regeln für alle Tools: docs/zugang.md
- `app/betrieb.py`: Statuskarte und `gesund` für `/healthz`. Regeln für Healthcheck, Port und Stack: docs/betrieb.md; ein neuer Thread im
  Hintergrund gehört in `betrieb.dienste`
- `app/melden.py`: Benachrichtigungen (was und wann); `app/ntfy.py`: Versand, bleibt ohne Bezug zur Kaufzentrale, damit ihn die
  Schwesterprojekte übernehmen können. Ebenso `app/static/js/meldeform.js`, das Formular der Karte: gleich in allen Tools, Stand im Kopf; wer
  es ändert, erhöht ihn und zieht die anderen nach. Was gemeldet wird, steht in `js/melden.js`
- `app/vorhaben.py`: Vorhaben, Links, Preise, Alternativen, Käufe; `bewertung` legt fest, was „bester Preis“ heißt
- `app/rueckgaengig.py`: merkt sich die letzten Änderungen (nur im Speicher) und nimmt sie zurück
- `app/importe.py`: Leser für Text, CSV, xlsx, Browser-Lesezeichen und „Seite lesen“; Vorschau und Übernahme
- `app/lesen.py`: Leser für Produktseiten (JSON-LD, Microdata, Meta, Muster) und `entscheiden` (eindeutig oder Vorschlag)
- `app/abruf.py`: Warteschlange, Abruf nur ins öffentliche Internet, Ruhezeiten je Shop, Quellenstatus, Verbindungstest;
  Tests ersetzen `abruf.HOLEN` und nutzen die erfundenen Seiten in `tests/seiten/`
- `app/geld.py`: Beträge lesen und schreiben (deutsch und englisch, mehrdeutiges „1,299“ ist ein Fehler)
- `app/links.py`: Adressen säubern und Shopnamen
- `app/db.py`: SQLite, Aufbau, Sicherungen
- `app/static/js/`: `basis` (Zustand, Formate, Tooltips, Hover-Karten), `liste`, `detail`, `einlesen`
  (mit dem Lesezeichen `seiteLesen`), `einstellungen`, `anmeldung`, `konto` (Gäste), `melden`, `qr`, `start` (Adressen und Ereignisse)
