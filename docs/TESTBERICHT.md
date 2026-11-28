# Testbericht – Phase 0.1

28.11.2026: `python3 tools/price_probe.py --self-test` lokal ausgeführt: **11/11 bestanden**. Git-Blob des getesteten Skripts und der veröffentlichten Datei identisch: e12e208beba61100dce4cb3aa4ecdcee97bf737d.

Getestet: Cent-Berechnung, gültiger EUR-Kandidat, AggregateOffer, fremde Währung, mehrere Kandidaten, fehlender Preis, ungültiges JSON-LD, fehlerhafte Metadaten, kein Product-Knoten, Größenlimit, @graph.

## Grenzen
Nur synthetische UTF-8-HTML-Fixtures; kein Live-Abruf, kein bestätigter Händleradapter, keine Messung der realen Genauigkeit oder Abdeckung. GTIN ist Rohmetadatum (keine Prüfziffernvalidierung). Produktgruppen, referenzierte Offers, Varianten, Versand, Gutscheine, Verkäufer, Frische, Verfügbarkeit und tatsächliche Kaufbarkeit sind nicht validiert; `verified` bleibt false. Noch keine vollständige Absicherung gegen beliebige fehlerhafte oder besonders komplexe Eingaben. Keine Produktivverwendung. Preiswerte nur als dezimale EUR-Angaben, nicht lokalisierter Freitext. Fremdprojekte nicht installiert; keine Ressourcenbenchmarks durchgeführt.

## Nächste Prüfungen
- Fixtures mit unabhängigen erwarteten Angeboten/Varianten und Fehlerfällen erweitern.
- Komponententests anderer Extraktoren im gleichen Offline-Korpus; Abdeckung, Präzision, Fehlerrate getrennt.
- Live-Quellenproben nur mit zulässigen Zugriffen; private Listen ausschließlich lokal.
- Erst danach endgültige Architektur, Lizenz und produktive Adapter festlegen.

## Zweiter Offline-Testlauf (28.11.2026)

Python 3.13.5, ohne Netzwerk oder zusätzliche Pakete. Originaldateien lokal anhand der Git-Blob-SHAs abgeglichen: price_probe.py e12e208beba61100dce4cb3aa4ecdcee97bf737d (11 Tests), offer_validation.py 0d56f580760bbb46efa76721de04f46abbd96c25 (5 Tests). Neue offline_pipeline.py 7b5cb4585ac2cc846d5a63ce178f48ead6f48558 (8 Tests), veröffentlichter Blob identisch. Alle 24 Tests bestanden.

```sh
python3 tools/price_probe.py --self-test
python3 tools/offer_validation.py
python3 tools/offline_pipeline.py test
python3 tools/offline_pipeline.py benchmark
python3 tools/offline_pipeline.py fixtures
```

Benchmark: 15 synthetische HTML-Fälle, 9 erwartete EUR-Rohpreiskandidaten, 7 erkannt, 0 zusätzliche, 2 verpasst, 0 Ausnahmen. Kandidatenpräzision 7/7, Recall 7/9 (77,8 %). Fehlende Verfahren: Microdata und referenzierte JSON-LD-Offers. Die Metrik vergleicht nur Preiswerte als Multimenge je Fall; sie misst weder Händlerabdeckung noch korrekte Produkt-/Angebotsidentität oder echte Kaufbarkeit. Kein unabhängiger Holdout; Korpus muss dafür erweitert werden.

Integration: Review bindet sich an Snapshot-Hash (URL, Zeitpunkt, HTML) und Kandidatenindex. Ohne explizite manuelle Bestätigung kein Gesamtpreis; GTIN, Varianten-ID, Verkäufer, Stückzahl 1, Versand, bedingter Preis, Zustand, Verfügbarkeit und Alter werden geprüft. Varianten-ID, Verkäufer, Versand und Rabattfreiheit sind manuelle Angaben, nicht aus HTML unabhängig verifiziert. Auch die URL wird nur syntaktisch geprüft, nicht abgerufen. Mehrdeutige Kandidaten werden nicht automatisch ausgewählt. Nur Neuware/EUR/Einzelstück; keine produktive Validierung, kein automatisches Merge. Revisionsbindung schützt nicht gegen absichtlich falsche manuelle Angaben. Konflikte zwischen mehreren GTIN-Feldern, eingebettete Rabattbedingungen, Mehrfach-Seller und Adapterversionen noch separat absichern.

Praktischer Vergleich externer Kandidaten weiterhin offen: direkte GitHub-Auflösung scheitert im lokalen Container, Docker/Podman fehlen. GitHub-Anbindung erlaubt Dateiprüfungen. extruct, price-parser und Dedupe nicht installiert; RapidFuzz, BeautifulSoup, lxml, FastAPI, HTTPX und Playwright importierbar (kein Funktionstest). Keine externen Pakete installiert oder Projekte ausgeführt.
