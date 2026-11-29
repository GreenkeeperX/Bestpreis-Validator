# Projektvergleich – Phase 0.1
Stand 28.11.2026. Stufen: D = Dokumentation/Repository-Metadaten, S = Struktur bzw. ausgewählte Quelldateien, P = praktischer Vergleich (noch offen). Keine Punktzahlen für ungemessene Kriterien.

## Gesamtkandidaten
| Projekt | Stufe | Lizenz (Metadaten/Lizenzdatei) | Eignung/Entscheidung |
|---|---|---|---|
| [tet0r/price-tracker](https://github.com/tet0r/price-tracker) | S | MIT | Sehr guter Preis-Subsystem-Kandidat, Python/FastAPI/SQLite, mehrere URLs, aber REAL-Geld, keine getrennten Kaufwünsche/Varianten im gelesenen Schema. |
| [eShop-Kompass](https://github.com/GreenkeeperX/eshop-kompass) | S | Eigentümerprojekt; Rechte vor Weitergabe prüfen | UX, Cent-Rechnung, Preisurteile, Quellenbegrenzung, Tests und Betrieb; domänenspezifische JSON-Daten nicht als neues Modell kopieren. |
| [PriceBuddy](https://github.com/jez500/pricebuddy) | S | GPL-3.0-only | Laravel/Filament, PHP 8.4; Mehrhändler, Browserextension. Kein bevorzugter Komplettfork wegen Stackwechsel und Copyleft; Inspiration. |
| [PriceStalker](https://github.com/mikeknight85/PriceStalker) | S | MIT | Node/pnpm, Backend/Frontend/Scraper; Preisarten und Bestätigung interessant. Keine Tarn-/Sperrumgehungsfunktionen übernehmen. |
| [andrewschultzw/price-tracker](https://github.com/andrewschultzw/price-tracker) | S | MIT | SQLite, Node, mehrere Händler, Deal-Logik, Extension; Alternative, kein unmittelbarer Stackvorteil. |
| [armanckeser/wishlist](https://github.com/armanckeser/wishlist) | S | AGPL-3.0 | Budget/Kaufwunsch/PWA, besonders guter UX-Vergleich; keine direkte Codeübernahme vor Lizenzentscheidung. |
| [furey/price-tracker](https://github.com/furey/price-tracker) | D | nicht bestätigt | Freitext-Kaufidee und Produktsuche laut README-Suchergebnis; GitHub API 404, Zugriff/Lizenz offen. |
| [devoidx/price-tracker](https://github.com/devoidx/price-tracker) | D | nicht bestätigt | Multi-Quellen-Diagramme; kein Kopieren ohne Lizenz. |
| [Centsible](https://github.com/aloglu/centsible) | D | MIT | Alternativer Tracker; kein belegter Vorteil gegenüber Erstkandidaten. |
| [wishthis](https://github.com/wishthis/wishthis) | D | AGPL-3.0 | Wunschlisten-UX, Geschenke statt Kern-Preisvergleich. |
| [Wilik](https://github.com/joostvanopdorp/wilik) | D | MIT | Wunschlisten, Notizen, URL-Import; Geschenke nicht Kernziel. |
| [Munus](https://github.com/nojusmorkunas/munus) | D | MIT | PWA/URL-Import; Geschenkfokus, Go/TS statt Python. |
| [Noted](https://github.com/dbwg2009/Noted) | D | MIT | Browserextension, Produktsuche, Alarm; Geburtstagsfokus. |
| [Price Scout](https://github.com/bulletinmybeard/price-scout) | D | MIT | Warenkorb/Einzelhandel; als Spezialmodul prüfen. |
| [Dataprice](https://github.com/Glitchero/dataprice) | D | Apache-2.0 | Java, letzter Push laut API 2018; nur konzeptionell. |

## Spezialkomponenten
| Kandidat | Stufe | Lizenz | Nutzen |
|---|---|---|---|
| [PriceGrabber](https://github.com/tinloaf/pricegrabber) | S | MIT | Geizhals/Idealo-Konfigurationen als Hinweise, nicht ungeprüft verwenden; siteconfig.py eval() ablehnen. |
| [changedetection.io](https://github.com/dgtlmoon/changedetection.io) | S | Apache-2.0 | Selektoren, Watch-API, Worker und Tests; optional eigenständiger Dienst, kein Pflichtcontainer. |
| [CommerceLens](https://github.com/dipeshbabu/commerce-lens) | S | Apache-2.0 | Python, normalisierte Produkt-/Angebotsdaten, Historie, Tests; vertiefen. |
| [price-scraper](https://github.com/Don-Monteverdi/price-scraper) | S | MIT | EAN-basierte Angebotsentdeckung, Python, Tests; regionale Quellen nicht blind übernehmen. |
| [product-matcher](https://github.com/Zarenk/product-matcher) | S | MIT | TypeScript, GTIN/MPN/Modell/Attribute, README nennt 146 Tests; Matching-Verfahren vergleichen. |
| [catalog-forge](https://github.com/alex-hahn/catalog-forge) | S | Lizenzdatei vorhanden, Inhalt noch prüfen | Produkt/Variante/Angebot und Entity-Resolution-Benchmarks; Vergleich, kein Codeimport. |
| [product-extraction-benchmark](https://github.com/scrapinghub/product-extraction-benchmark) | D | MIT, archiviert | Reproduzierbare Offline-Snapshots, Methodik; Datenlizenzen getrennt beachten. |
| [price-tracker-bot](https://github.com/bernalli/price-tracker-bot) | S | MIT | Python-Pluginarchitektur, Quarantäne, Observability, Tests. |
| [SearXNG](https://github.com/searxng/searxng) | D | AGPL-3.0 | Optionaler Suchdienst; Treffer keine bestätigten Angebote. |
| [extruct](https://github.com/scrapinghub/extruct) | D | vor Integration prüfen | JSON-LD, Microdata, OpenGraph. |
| [price-parser](https://github.com/scrapinghub/price-parser) | D | vor Integration prüfen | Locale-Preisparser; Mehrdeutigkeit trotzdem prüfen. |
| [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), [Dedupe](https://github.com/dedupeio/dedupe) | D | vor Integration prüfen | Kandidatensuche, kein automatisches Merge nur nach Namensähnlichkeit. |

## Codebefunde (Blob-SHAs, keine Laufzeittests)
- tet0r app/db.py a35f867dc004f7b2af6d18a21a0ff7bee8ecf4f1: SQLite WAL, stores/products/urls/prices; REAL für Geld, Cookies in stores; neue Wunsch/Varianten/Angebots-/Versandstruktur nötig.
- tet0r app/extract.py c9e8f1a95cedbc32bf0946e1a9763c2380d6e893: feldweise auto/schema/selector/regex/json; parse_price liefert float, Currency-Erkennung und Heuristiken nicht als verifizierte Preise behandeln.
- tet0r app/fetch.py 4566473b68d8a1580e47d1c4543056104d988701: Antwortlimits, Retry-After, Blockstatus, Browser-Semaphor; Browseroptionen zur Tarnung und Cookie-Handling nicht übernehmen.
- tet0r app/netguard.py 73a0710cc0e92a1faa957d01b532e2078d14400d: öffentliche IP-Prüfung bei jedem Request, dokumentiertes DNS-TOCTOU; DNS-Pinning/Netzwerkisolierung und Redirect-Tests nötig.
- PriceGrabber pricegrabber/siteconfig.py 808e1c2bafaf884176ac490f6237d56ef5b2f4b7: eval(vg_func_str), damit ungeeignet für untrusted Konfiguration.
- eShop app/sources.py e6e608931d3fc5152bd3c94656a45ca23e5e8ebe: eigener User-Agent, FetchError, HTTP-Limits, Redirect-Guard; DNS-Fehler derzeit fail-open, verbessern.
- eShop app/sync.py 2af168c2d3890ff438fc8e2bf636550e43bb1d78: quellenspezifische Ruhezeiten und Abrufbudgets.
- eShop app/planner.py e1912b45bddce0f88c80c7c9bb20b91379a3d737: Cent-Beträge, Preisalter, Währung, Abweichungsprüfung, begründbare Kaufregeln; keine Nintendo-spezifischen Schwellen blind übertragen.
- PriceBuddy composer.json 37e8a2009784db27ebe8a0a11b29c742c60a849c; PriceStalker package.json 4c7088286ff541ae23353375ec1ea1086e755d3f: unterschiedliche Stacks.

## Eigene Projekte
VR-Navigator: Browserimport, Zuordnungsprüfung, Rechercheauftrag mit JSON-Vorschau, Angebotsrhythmus. Pokédex: SQLite, Varianten, Filter und gewichteter Vergleich. Buch-Radar: persistente Jobs, letzter Versuch/Erfolg getrennt, Barcode. Webpage Analyzer: Adapter/Extraktion; aktueller Code nicht zugänglich. Diese wurden anhand früher eingesehener Projektbeschreibungen eingeschätzt, nicht vollständig erneut geprüft.

## Vorläufige Architekturentscheidung
Eigenständiger Python/SQLite-Kern, UX/Betrieb nach eShop-Kompass, Extraktionsstrategien nach Price Tracker; CommerceLens und Matching-Projekte vor endgültiger Integrationswahl prüfen. Kein Fremdcode kopiert, keine endgültige Lizenzentscheidung. Ein isolierter Offline-Prototyp für Preisvalidierung ist unabhängig von der endgültigen Frameworkwahl zulässig. Vollständiger Fork bleibt offen, falls Praxistests deutlichen Vorteil zeigen.

## Praktische Prüfung (offen)
Gleiche eingefrorene HTML-Fälle plus zulässige Live-Stichproben für jeden ernsthaften Kandidaten; Version/Commit, Installation, Testkommando, Erfolg/Fehler, RAM, Zeit, Abdeckung, Preisgenauigkeit und Matching-Präzision dokumentieren. Unbekannte Werte nicht als 0 oder bestanden werten. Gewichte: Architektur 15, Preisqualität 15, Modell 12, Quellen 12, Funktionen 10, Ressourcen 10, Wartbarkeit 8, Lizenz 6, Sicherheit 5, Tests 4, UX 3. Ausschluss bei unvereinbarer Lizenz oder unvertretbaren Sicherheitsrisiken. Noch keine praktischen Installationen oder Live-Quellentests; keine abschließende Rangliste.

## Erweiterte Recherche – zweite Sichtung

Metadaten und Verzeichnisstruktur über GitHub API geprüft (28.11.2026); weitere Kandidaten anhand README bzw. Suchergebnissen. Push-Datum ist kein Qualitätsnachweis. P bleibt offen.

| Projekt | Stufe | Lizenz / Stack | Empfehlung |
|---|---|---|---|
| [Discount Bandit](https://github.com/Cybrarist/Discount-Bandit) | S (Struktur) | PHP/Laravel; Lizenz in API nicht ausgewiesen, keine Lizenzdatei im Root | Händleradapter und Browsererweiterung konzeptionell prüfen; kein Codeimport bis Rechte geklärt. |
| [Yaadegar](https://github.com/yaad-index/yaadegar) | S (Struktur) | MIT, Go | Prioritäten/Mengen, API-first, CSV-Import, URL-Entwurf; gute UX-/Importvorlage, kein bevorzugter Fork. |
| [Price Pulse](https://github.com/Muky-dev/price-pulse) | S (Struktur) | MIT, TS/pnpm Monorepo | Sekundärer Tracker, kein dokumentierter entscheidender Vorteil; Praxistest nach Erstkandidaten. |
| [App Price Tracker](https://github.com/Rayane1997/app-price-tracker) | S (Struktur) | MIT, Python; Backend/Frontend, Testberichte | Persönliche Wishlist, Zielpreise; zusätzliche Fork-Alternative. Berichte auf Reproduzierbarkeit prüfen. |
| [PriceGhost](https://github.com/clucraft/PriceGhost) | D | TS, Lizenz nicht per API bestätigt | Verwandt mit PriceStalker; keine doppelte Priorisierung, Herkunft der Forks prüfen. |
| [Pricecious](https://github.com/ds-sebastian/pricecious) | D | GPL-3.0, Python | Vision-/Prognose-Ansatz optional; kein Kern wegen Browser-/KI-Aufwand. |
| [Noted](https://github.com/dbwg2009/Noted) | D | siehe oben | Geschenkplanung, Browser-Import, Preiswecker; Ideen, kein Kern. |
| [rahman-io/price-tracker](https://github.com/rahman-io/price-tracker) | D | Lizenz offen, Python | Offline-Händler-Fixtures und Preis-/Bestandsänderungen als Testvorbild. |
| [sonoyumi/price-tracker](https://github.com/sonoyumi/price-tracker) | D | Lizenz offen, Python CLI | Schlanke Preis- und Bestandsbeobachtung, kein Kaufmanager. |
| [Kydenius/pricetracker](https://github.com/Kydenius/pricetracker) | D | Lizenz offen, Python CLI | ECB-Umrechnung, SQLite, kein Kaufmanager. |

Vertiefung: andrewschultzw/price-tracker MIT; Repository enthält server, client, extension, scripts. README beschreibt mehrere Händler, Historienexport, Record-Low-Alarme mit Mindestabdeckung, PWA Share-Target und verschlüsselte Einstellungen. Gute Vorlage für Preisgüte, jedoch Node-Stack und fehlender Nachweis des benötigten getrennten Kaufwunsch-/Variantenmodells. Keine Sperrumgehung übernehmen.
Catalog Forge: MIT laut API, Python, pyproject.toml, src, tests, configs, data. Hohe Priorität für Matching-Benchmark; vorhandene Testdaten und Lizenz separat prüfen. Keine Genauigkeitsbehauptung aus README ungeprüft übernehmen.
devoidx: README bestätigt FastAPI/PostgreSQL/React/APScheduler und bis zu fünf Quellen pro Produkt; schwererer Stack als SQLite-Kandidaten.
Centsible: README bestätigt SQLite, MIT, Diagnose/Extractor Lab und Erhalt letzter vertrauenswürdiger Preise; Node, laut README keine eingebaute Authentifizierung.
armanckeser/wishlist: README bestätigt AGPL-3.0, Budget und Abkühlzeit, tägliche Checks; Budgetideen übernehmen, Zwang zum Warten nicht als Standard.

### Priorisierung der praktischen Prüfung (keine gemessene Rangliste)
1. tet0r, eShop-Kompass/eigener Kern, andrewschultzw: Preis-/Betriebsarchitektur; App Price Tracker und PriceBuddy als Vergleich.
2. Catalog Forge, product-matcher, CommerceLens, PriceGrabber, changedetection.io: Spezialkomponenten, getrennte Benchmarks.
3. PriceStalker, Discount Bandit, Centsible, Price Pulse, devoidx: zusätzliche Preis-/Adaptervergleiche; nur bei belegtem Zusatznutzen als Fork.
4. Wishlist/Yaadegar/Wilik/Munus/wishthis/Noted: Import, Budget, UX. Weitere CLI, Forks und KI-Tracker nur gezielt.
5. SearXNG, extruct, price-parser, RapidFuzz/Dedupe: Bibliotheks-/Dienstentscheidungen separat.

Eine vollständige Installation aller Projekte ist in der aktuellen Umgebung nicht möglich: git ls-remote scheitert an DNS-Auflösung, Docker ist nicht vorhanden. GitHub-API-Quellcode und Dokumentation sind zugänglich. Deshalb keine numerische Gesamtwertung oder endgültige Vorlagenwahl. Die Auswahl ist auf relevante auffindbare Kandidaten begrenzt, kein Anspruch auf sämtliche GitHub-Repositories.

## Vertiefung: Spezialbibliotheken und Produktmatching

- Catalog Forge (pyproject.toml a4d5bb4a16bd9ba4f0315fa7f77f2545d20bba69, README 90527d5de9615666c3e50265f98dbaef5e6d07b3): Python >=3.12, MIT laut Metadaten, Polars/DuckDB/Scikit-learn/PyArrow u. a.; Embeddings/Torch optional. README meldet auf unterschiedlichen öffentlichen Produktpaar-Korpora Präzision etwa 0,639 bis 0,833. Nicht selbst reproduziert; reicht nicht für unkontrollierte automatische Zusammenführungen mit Ziel 99 %. Kandidatenvorschläge/Offline-Benchmark statt Pflichtabhängigkeit. Trainings-, Validierungs- und Testsplits getrennt.
- product-matcher (package.json 93e8d0bc8b61b62866caea7e570a72b42256342c): MIT, TypeScript/Node >=18, fuzzball, Vitest. Als methodisches Vorbild für Normalisierung/Blocking/Attribute, nicht als Pflicht-Node-Dienst.
- CommerceLens (pyproject.toml 0ad92a2ecea59bd5e7f2454a87a7a4cdf1f488ef): Apache-2.0, Python >=3.10, bs4/lxml/httpx/Pydantic/FastAPI; Browser/Postgres/LLM optional. Hohe Priorität für modularen Offline-Extraktorvergleich statt Komplettfork.
- extruct (README.rst 01595119775f16f23ce1cb2e8ea32da499ae0428): JSON-LD, Microdata, OpenGraph, RDFa. Könnte eine konkret gemessene Lücke im eigenen Benchmark schließen; Metadaten sind keine bestätigten Angebote. Lizenzdatei und Adaptertests vor Integration.
- price-parser (README.rst 519abf603c20111d7e6b01d7d92ef67eae502968): BSD-3-Clause laut README, Decimal, internationale Tausender-/Dezimaltrennzeichen; als Parser interessant, Preisart/Einheit/Bedingungen separat prüfen.

Der erste gemeinsame Benchmark ist über tools/offline_pipeline.py exportierbar und kann Adapter mit normalisiertem Kandidatenformat auswerten. Keine externen Laufzeitergebnisse; keine endgültige Architekturentscheidung.

## Übertragbarkeit: Quellenbelege und konfliktgeschützte Importe

Eigenständiger Prototyp im Bestpreis-Validator: exakte URL getrennt von Herkunft und persönlicher Zuordnung, additive transaktionale Bestandsübernahme, Vorschau mit Revisionsabgleich. Empfehlung für VR-Navigator (Mehrquellen und manuelle Zuordnung) und Webpage Analyzer (Eingabezeilen/Quellbelege und wiederholte Imports) besonders hoch; für Buch-Radar sinnvoll bei mehreren Listen gleicher ISBN, für eShop-Kompass bei getrennten Wunschlisten/Shopzuordnungen, für Pokédex bei Quellenherkunft und Konfliktprüfung. Domänenschlüssel statt URLs verwenden, wo angemessen. Keine Codeübernahme oder Änderungen an Geschwisterprojekten vorgenommen; zunächst deren aktuelle Modelle prüfen.

## Cashback Optimizer – ergänzende Vorlage (28.11.2026)

[Cashback Optimizer](https://cashback-optimizer.de/) ([alternative URL](https://kolateeprojects.gitlab.io/cashback_optimizer/)) (Stufe D: öffentliche Oberfläche gesichtet, kein Quellcode-/Laufzeittest im eigenen Projekt). Händlerzentrierte Suche; verschiedene Cashback-Portale, vergünstigte Wertgutscheine samt Nennwerten, Punkte, Mitgliedervorteile und weitere Programme. Hohe fachliche Relevanz für den persönlich erreichbaren Gesamtpreis. Als UX- und Quellenentdeckungs-Vorlage nutzen; Daten vor Verwendung primär belegen. Lizenz/API/automatisierter Zugriff nicht verifiziert; kein Code oder Datenbestand übernommen. Praktische Prüfung offen. Übertragbarkeit besonders auf eShop-Kompass (Shop-Rabatte, Punkte und Gutscheinbedingungen), ggf. VR-Navigator (Händlerangebote), unabhängig implementieren; keine Änderung an Geschwisterprojekten.

Beide Adressen am 28.11.2026 per Web-Sichtung erreichbar, gleiche sichtbare Inhalte und gleiches Impressum. Die eigene Domain ist die bevorzugte Referenz; die GitLab-Pages-Adresse ist ein Alias derselben Quelle, kein unabhängiger Beleg und kein zweiter Abgleich. Betreiberhinweise zu Urheberrecht und fehlender Aktualitätsgarantie beachten; keine API oder Freigabe zur automatisierten Übernahme bestätigt.

Übertragbarkeit: begrenzter, lokaler Dateiimport ohne Netzabruf und sichtbare Ablehnungs-/Duplikatzähler ist besonders für VR-Navigator (Lesezeichen), Webpage Analyzer (URL-/CSV-Listen) und Buch-Radar (ISBN-Listen) relevant; für eShop-Kompass und Pokédex bei Dateiimporten prüfen. Keine automatische Übernahme, keine Änderungen an anderen Projekten.

Übertragbarkeit: zentraler transaktionaler Migrationspfad und validierte Vorab-Sicherung vor dem ersten Write bei SQLite-Projekten (Pokédex, Buch-Radar, Webpage Analyzer) besonders relevant. Für eShop-Kompass und VR-Navigator bei abweichenden Datenformaten analog atomare Versionierung/Sicherung/Rollback prüfen. Kein gemeinsamer Pflicht-Code, keine Änderungen an anderen Projekten.

Übertragbarkeit: Quellenregister mit festen Fähigkeiten, getrenntem Verbindungs-/Extraktionsstatus, persistenter Ruhezeit, globaler Laufbegrenzung und zeitbegrenztem Diagnoseprozess für eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer relevant. Insbesondere DNS-Pinning und getrennte Live-/Offline-Prüfung bei URL-Verarbeitung prüfen. Kein gemeinsamer Code-Kern, keine Änderungen an anderen Projekten.

Übertragbarkeit: seitenweise bestätigte große Importe, sichtbare Rest-/Abbruchzähler, enge Host-/Pfad-Erkennung und unbestätigte externe Kennungen besonders für Webpage Analyzer, VR-Navigator, eShop-Kompass und Buch-Radar. Pokédex bei Listenimporten prüfen. Keine automatische Zuordnungsentscheidung anhand eines URL-Musters; keine Änderungen an Geschwisterprojekten.

Übertragbarkeit: lokale, explizit ausgelöste Browser-Linkexporte ohne Zugangsdaten und einzelne Importzeilenauswahl besonders für VR-Navigator, eShop-Kompass und Webpage Analyzer; Buch-Radar/Pokédex bei passenden Quellen prüfen. Grenzen (keine automatische Pagination, sichtbare Links, enge URL-Filter) erhalten. Kein gemeinsamer Kern, keine Änderungen an anderen Projekten.

Übertragbarkeit: persistentes Importjournal mit gemeinsamem Transaktionsabschluss von Nutzdaten und Fortschritt, neuer Vorschau bei Wiederaufnahme, expliziten Statuswerten und begrenzten Beständen besonders für Webpage Analyzer, Buch-Radar, eShop-Kompass und VR-Navigator; Pokédex bei großen Abgleichen prüfen. Keine automatische Codeübernahme oder Änderungen anderer Projekte.

Übertragbarkeit: revisionsgeschütztes Entfernen/Wiederherstellen einzelner Herkunftsbelege mit Audit und Erhaltung gemeinsam genutzter Identitäten für eShop-Kompass, VR-Navigator, Buch-Radar, Webpage Analyzer und ggf. Pokédex prüfen. Historischer Importstatus nicht mit aktuellem Zustand verwechseln. Keine Änderungen anderer Projekte.

Übertragbarkeit: private verwaltete Sicherungen mit GUI-Download, Restore ausschließlich in neue Datei, temporärem Wiederherstellungstest mit logischem Vergleich, 30-Tage-Status und expliziter Dateientfernung für alle fünf Geschwisterprojekte prüfen. Bei JSON-/Dateibeständen entsprechende formatgerechte Prüfungen statt SQLite übernehmen. Keine Änderungen an anderen Projekten.

Übertragbarkeit: versionierte Daten-only-Pakete mit festem Schema, getrennten persönlichen/manuellen und abgerufenen Daten, Vorschau und Restore in neue Kopie für alle fünf Geschwisterprojekte prüfen. Keine gemeinsame Implementierung oder Änderungen anderer Repositories; formatspezifische Validierung und Konfliktregeln erforderlich.

Übertragbarkeit: freie persönliche Gruppierungen, normalisierte Namen, revisionsgeschützte Zuordnung mit Audit und kombinierbare Filter vor Pagination insbesondere für eShop-Kompass, VR-Navigator und Buch-Radar; Webpage Analyzer und Pokédex bei persönlichen Sammlungen prüfen. Neue persönliche Tabellen immer in Sicherungs-/Paketformat integrieren und alte Formate prüfen. Keine Änderungen an Geschwisterprojekten.

C2a.1 Transferempfehlung: getrennte Kalendertermine und technische Abgleichintervalle für eShop-Kompass (Kaufentscheidungen), VR-Navigator (Sammlungssichtung), Buch-Radar (persönliche Verkaufsprüfung) und Webpage Analyzer (manuelle Nachprüfung) prüfen; Pokédex nur bei persönlichen Sammlungsaufgaben. Keine automatische Reaktivierung oder Änderungen anderer Projekte, kein gemeinsamer Kern.

C2a.2a: Terminänderungen als revisionsgeschütztes Audit mit separater persönlicher Einstellung und Altpaket-Kompatibilität für eShop-Kompass, VR-Navigator und Buch-Radar bei Sichtungsaufgaben prüfen; für Webpage Analyzer bei manueller Nachprüfung; Pokédex nur bei persönlichen Sammlungen. Kein gemeinsamer Kern, keine Änderungen an diesen Projekten.

C2b.1: atomare Vorschau- und Massenänderungslogik mit Soll/Ist und Labelrevisionen für eShop-Kompass und VR-Navigator besonders relevant; Buch-Radar bei Büchergruppen, Webpage Analyzer bei Zuordnungs-/Metadatenkorrekturen, Pokédex bei persönlichen Sammlungen prüfen. Kein gemeinsamer Kern, keine Änderungen anderer Projekte.

C2c.1: gruppierte, paginierte persönliche Listen mit gefilterten Gruppenzahlen und sortierbaren Zeilen für eShop-Kompass, VR-Navigator, Buch-Radar besonders prüfen; Pokédex für Sammlungen, Webpage Analyzer für Quellen-/Statusgruppen bei großen Beständen. Keine gemeinsame Implementierung oder Änderungen anderer Projekte.

C2c.2a: validierte Spaltenauswahl mit fest sichtbaren Identifikations-/Aktionsspalten und URL-Zustand für alle fünf Geschwisterprojekte bei großen Tabellen prüfen; verborgene Sortierkriterien sichtbar erklären. Keine Änderungen anderer Projekte.

C2c.2b: benannte persönliche Ansichten mit validiertem, versioniert gesichertem Filter-/Spalten-/Sortierzustand und stabilen Gruppen-IDs für eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer prüfen. Explizite Speicherung statt unerwarteter Überschreibung; kein gemeinsamer Kern, keine Änderungen anderer Repositories.

C3a.1: optionale persönliche Zeit-/Mengenkostenschätzungen getrennt von Zielpreis und Wiedervorlage insbesondere für eShop-Kompass prüfen; VR-Navigator bei Hardwareanschaffungen, Buch-Radar bei persönlichen Beschaffungsvorhaben, Pokédex und Webpage Analyzer nur bei entsprechenden persönlichen Planungsaufgaben. Keine Änderungen anderer Projekte.

C3b.1: additive Kosten-/Mengenübersichten mit getrennten unbekannten Werten und nicht überlappenden Gruppen für eShop-Kompass (geplante Käufe), VR-Navigator (Hardwarebudget), Buch-Radar (Beschaffung/Verkauf getrennt) prüfen; Pokédex und Webpage Analyzer nur bei relevanten persönlichen Mengen-/Kostenübersichten. Keine Änderungen anderer Projekte.

C3b.2: persönliche Budgetgrenzen mit unabhängigen Dimensionen, unbekannten Kosten und flexiblen Planungszeiträumen für eShop-Kompass besonders relevant; VR-Navigator für Hardware, Buch-Radar für Beschaffung, Pokédex und Webpage Analyzer bei persönlichen Beschaffungsbudgets optional. Keine Änderungen anderer Projekte.

C3b.3: getrennte Plan-/Ist-Werte, realisierte Rückvergütungen, historische Schätzsnapshots und nachvollziehbare Stornierung für eShop-Kompass besonders relevant; VR-Navigator bei Käufen, Buch-Radar bei getrennten Beschaffungs-/Verkaufsvorgängen; Pokédex und Webpage Analyzer optional bei persönlichen Beschaffungsaufgaben. Keine Änderungen anderer Projekte.

C3b.3c: Restmengen aus Gesamtziel und nicht stornierten Käufen statt doppelter Plan-/Ist-Zählung besonders für eShop-Kompass und Buch-Radar prüfen, VR-Navigator bei Hardwarekäufen; Pokédex und Webpage Analyzer nur bei entsprechenden Mengen-/Beschaffungsvorgängen. Historische Zuordnungen und Cashback-Zeitpunkt bei Bedarf separat modellieren. Keine Änderungen anderer Projekte.

Zwischenreview R01/R02: eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer auf unnötige Schreibsperren beim Lesen sowie begrenzte parallele lokale HTTP-Handler, Eingabe-/Body-Limits und datensparsame Fehlerprotokolle prüfen. Je nach Architektur separat bewerten; keine Änderungen anderer Projekte.

R04: N+1-Abfragen in paginierten Tabellen bei allen fünf Geschwisterprojekten prüfen; seitenweise Bündelung bei unveränderten fachlichen Limits und Query-Count-Regression empfehlen, tatsächliche Laufzeit separat messen.

Senior-Review: für alle fünf Geschwisterprojekte CI-Fehler vor Features, Schema-/Legacy-Zugangsschutz, reproduzierbare Fremdschlüssel-Fixtures, begrenzte Detailansichten und übergroße ID-Validierung prüfen. Für eShop-Kompass und Webpage Analyzer zusätzlich mehrdeutige JSON-/Quellenbelege und unabhängige Holdouts priorisieren; für VR-Navigator/Pokédex Detailpayload/Abfragen, für Buch-Radar sichere Bestands-/Restore-Invarianten. Jeweils eigene Implementierung; keine Änderungen anderer Repositories.

Etappe 27.1: Abhängige Revisionen bei Änderung von Kinddatensätzen atomar invalidieren (insbesondere Kauf/Restplanung im eShop-Kompass bzw. Buch-Radar, Sammlungs-/Statuskorrekturen im VR-Navigator/Pokédex); No-op unverändert lassen und Rollback testen. Webpage Analyzer, eShop-Kompass und Buch-Radar: manuell entfernte Quellen oder Zuordnungen bei Wiederimport als sichtbaren Konflikt behandeln, nicht unbemerkt neu erzeugen; bestehendes Audit als Sperrbeleg verwenden, explizite Wiederzuordnung möglich. Nutzen hoch, Aufwand abhängig vom bestehenden Datenmodell; keine gemeinsame Pflichtbibliothek und keine Änderungen an Geschwisterprojekten. Neue CI noch offen.

R21/R22: Schreibvalidierung und Import-/Exportgrenzen projektübergreifend vergleichen; SQLite-basierte Werkzeuge (Pokédex, Buch-Radar, Webpage Analyzer soweit zutreffend) auf Nullzeichen, nichtfinite Zahlen, Integergrenzen und konsistente Wiederherstellbarkeit prüfen. Bei eShop-Kompass/VR-Navigator auch JSON-Roundtrips und Revisionen vorhandener Speicherformate prüfen. Hoher Integritätsnutzen, begrenzter Aufwand für Negativtests; keine automatische Änderung anderer Projekte. Keine projektübergreifende Pflichtbibliothek.

Etappe 27.3: R22/R23 konkretisieren die übertragbaren Regeln: exakte SQLite-Revisionen bei Mutationen atomar begrenzen, Typprüfung in Restore/Backup, Migration und Legacy-Schreibzugriffe unter gemeinsamer Sperre koordinieren. Potenziell relevant für Pokédex, Buch-Radar und Webpage Analyzer (jeweils lokale Schema-/Writerarchitektur zuerst prüfen), für eShop-Kompass/VR-Navigator analog bei konkurrierenden Dateischreibern und Versionsformaten. Keine pauschale Übernahme oder Änderung der Geschwisterprojekte.

R16: Bei erneuten Importen geänderter URLs frühere bewusste Entfernungen/Archivierungen anhand enger quellenspezifischer Kennungen als Konflikthinweis berücksichtigen, nicht automatisch zusammenführen. Besonders prüfenswert für eShop-Kompass und VR-Navigator (stabile Store-/Produktkennungen, manuelle Listenentscheidungen) sowie Webpage Analyzer (Herkunft und Redirect-Identität getrennt). Für Pokédex/Buch-Radar analog nur sofern wiederholte Datenimporte persönliche Entscheidungen berühren. Keine Änderung der Geschwisterprojekte, kein gemeinsamer Pflichtcode.

R19 / Etappe 27.5: Bei revisionsgebundenen manuellen Korrekturen vorher/nachher-Belege zusammen mit Fachänderung atomar speichern, bestehende nicht belegte Historie nicht erfinden; Restore/Pakete auf Kettenkonsistenz prüfen. Besonders relevant für eShop-Kompass (Kauf-/Preisbelege), VR-Navigator (manuelle Sammlungskorrekturen) und Buch-Radar (Ankaufs-/Verkaufsverläufe), ggf. Pokédex und Webpage Analyzer bei manuellen Datenkorrekturen. Eignung pro Projekt prüfen; keine gemeinsame Pflichtbibliothek oder Änderung anderer Projekte.

Etappe 27.6: Bei fehlerhaften Preis-/Quellenbeobachtungen Rohbeleg erhalten, Ausschlussstatus revisionsgebunden mit Grund und Rücknahme protokollieren, sämtliche abgeleiteten Berechnungen konsistent filtern. Besonders relevant eShop-Kompass, VR-Navigator und Buch-Radar bei Preis-/Ankaufsbeobachtungen, Webpage Analyzer bei falsch klassifizierten Belegen; für Pokédex ggf. bei nachweislich falschen Datenquellen. Nicht pauschal ältere Daten als aktuell interpretieren. Keine Änderung der Geschwisterprojekte.

Etappe 27.7: Zeitweilig nicht zu vergleichendes Angebot von sachlich falsch zugeordnetem Angebot unterscheiden. Pause lässt historische Belege gültig; Ersatz erzeugt neue Identität ohne Preisübertragung, frühere falsche Daten bleiben nachvollziehbar. Übertragbarkeit besonders für eShop-Kompass, VR-Navigator und Buch-Radar prüfen (Shop-/Produkt-/Ankaufszuordnung); Webpage Analyzer bei fehlerhaften Quellenzuordnungen und Pokédex bei Varianten-/Datenkorrekturen analog. Keine Änderung anderer Projekte, kein gemeinsamer Pflichtcode.

Etappe 27.8a: Fachlich falsche Buchung durch verknüpften Nachfolger korrigieren; Original und historischer Schätzsnapshot bleiben erhalten. Atomare Storno-/Ersatzverbindung und höchstens ein gültiger Datensatz je Korrekturkette verhindern doppelte Summen. Besonders für eShop-Kompass, Buch-Radar und VR-Navigator bei Kauf-/Ankauf-/Sammlungsbuchungen prüfenswert; analoge Belegketten bei Webpage Analyzer/Pokédex nur bei entsprechender Fachsemantik. Keine Änderung anderer Projekte.

Etappe 27.8b: Bei gemeinsam verwendeten Produktvarianten falsche Zuordnung vorhabensbezogen korrigieren, ohne globale Identität oder historische Belege umzuschreiben. Neue Ersatzidentität ohne Preisübernahme; belegte Kennungen nicht still zusammenführen. Relevant für eShop-Kompass und VR-Navigator (Store-Varianten und Listen), Buch-Radar (ISBN/Ausgabe), Pokédex (Formen/Editionen) und Webpage Analyzer (Quellenzuordnung), jeweils nur nach Prüfung eigener Fachsemantik. Keine Änderung anderer Projekte.

Etappe 27.9a: Dateipolitik bei privaten SQLite-Beständen, WAL/SHM/Journal und Sicherungen konsistent prüfen; bestehende Berechtigungen nicht still ändern, private Datenordner außerhalb Git empfehlen. Besonders relevant für Pokédex, eShop-Kompass, VR-Navigator, Buch-Radar und Webpage Analyzer bei persönlichen Daten und Sicherungen; konkrete Dateisystem-/Mehrbenutzeranforderungen je Projekt bewerten. Keine Änderungen an anderen Projekten.

Etappe 27.9b.1: Gemeinsame skalare Feldgrenzen innerhalb eines Projekts (nicht zwischen Projekten) reduzieren Abweichungen zwischen Legacy-, Web- und Paketpfaden. Für Pokédex, Buch-Radar und Webpage Analyzer sind direkte CRUD-/Migrations-/Export-Rundreisen mit ungültigen Grenzwerten empfehlenswert; eShop-Kompass und VR-Navigator analog für JSON-Writer und Restore. Altbestand diagnostizieren, nicht still reparieren. Hoher Integritätsnutzen, kleiner Aufwand für gemeinsame feldbezogene Validatoren und Regressionen, projektspezifische Datenverträge zuerst prüfen. Keine Änderungen an Geschwisterprojekten.

27.9b.2: Abgleich-/Importjournal-Zähler und Diagnosezeitpunkte vor SQLite- oder JSON-Write mit denselben Invarianten wie bei Export/Restore prüfen (exakte Integer, konsistente Summen und Zeitfenster, Status und Quellmodus). Besonders eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer bei Abgleich- und Importprotokollen prüfen; kein pauschaler Austausch von Modulen. Uhrsprünge und alte Bestände separat testen.

27.9b.3: Exportprobe im frischen Zielschema und rein lesende, kapazitätsunabhängige Altbestandsdiagnose sind für SQLite-Projekte Pokédex/Buch-Radar/Webpage Analyzer und analog JSON-Speicher eShop-Kompass/VR-Navigator geeignet. Aufwand und Laufzeit pro Projekt messen; keine automatische Reparatur und kein gemeinsamer Pflichtkern.

R27: direkte IDs und erwartete Revisionen vor Mutation prüfen, auch wenn HTTP bereits validiert; bool/float/str können bei SQLite-Gleichheit gültige IDs treffen. Eigene projektbezogene Negativtests empfehlen, kein gemeinsamer Pflichtkern.

27.9c.1 R28: bei interaktiven Korrekturen nicht nur Objektversion, sondern relevante Zuordnungs-/Kontextversion binden und im selben Writer-Lock prüfen (ABA-Problem). Für Pokédex, eShop-Kompass, VR-Navigator und Buch-Radar je nach eigener Zuordnungs-/Archivlogik prüfen; keine verpflichtende gemeinsame Implementierung.

R29: Versionsmarker durch Strukturprüfung ergänzen. Für SQLite-Projekte vertrauenswürdige DDL-Referenz oder explizite strukturierte Signatur (Tabellen, Spalten, FK, CHECK, Indizes, Trigger) prüfen; für JSON-Projekte analog erwartete Schema-/Version-/Invariantenprüfung. Vor striktem Einsatz alte echte Bestände und Kosten messen; keine stillschweigende Reparatur, kein Pflichtkern.

R30: Strukturprüfung vor Migration/Sicherung auch auf historische Layouts anwenden; erwartete Signaturen aus vertrauenswürdiger DDL bzw. versionierten Schemas ableiten. Synthetische Fixtures durch additive Schema-Subsets ersetzen keine echten alten Dateien; insbesondere beim Pokédex und Buch-Radar prüfen, ohne einen gemeinsamen Pflichtkern einzuführen.

R31/R32: Pre-Migration-Backups ebenfalls begrenzen, niemals still löschen; Veröffentlichung mit Datei-/Verzeichnis-fsync, no-overwrite und Fehler-/Inodeprüfung testen. Für SQLite-Projekte und JSON-Dateiersatz der Geschwisterprojekte jeweils separat bewerten; echte Strom-/Platten-/Crashfälle nicht durch bloße Mock-Tests als erledigt markieren.

R33: Restore-Vergleiche nicht allein anhand SQL-Dump-Text, Zähler oder ungerahmter Stringkonkatenation durchführen; typisierte Werte, eindeutige Framing-Regeln, Reihenfolge und eine konsistente Lesetransaktion prüfen. Versionswechsel im Prüfverfahren macht alte Erfolgsbelege veraltet, löscht aber keine Backups. Für Pokédex/Buch-Radar und JSON-Geschwister jeweils geeignete eigenständige Prüfungen bewerten.

R34: Bei paginierten persistenten Importen Zustandsautomaten und kontextbezogene Zuordnung zusätzlich zu SQLite-FKs prüfen; transiente Vorschauen strikt validieren und ohne Änderung der Nutzdaten neu erzeugbar halten. Für eShop-Kompass, VR-Navigator, Pokédex und Buch-Radar je nach Importarchitektur bewerten.

R35/R36: historische Diagnosewerte vor Anzeige und Cool-down-Entscheidung prüfen; rückwärts springende Uhr und abgelöste Worker konservativ behandeln, keine stillschweigende Bereinigung. Reversible Zuordnungen auf vollständige Anker und unmittelbar vorangehende Undo-Referenzen prüfen, explizite Reimporte nicht mit Korruption verwechseln. Für Geschwisterprojekte eigenständig bewerten.

28.1a: Monolith schrittweise entlang funktionaler Darstellungsgrenzen zerlegen, bisherige Schnittstellen per explizitem Re-Export erhalten und Regressionen vor weiteren Optimierungen nutzen. Für große UI-Dateien der Geschwisterprojekte unabhängig bewerten. Temporäre Backupnamen ohne Inhaltszugriff und automatische Löschung anzeigen; laufende Vorgänge nicht als verwaist behaupten.

28.1b/c: fachliche Renderer separat von HTTP-Schreibpfaden auslagern, öffentliche Imports vorerst kompatibel halten; query_only-Regression und bestehende HTTP-Tests gegen unbeabsichtigte Mutationen. Keine Performancebehauptung aus geringerer Größe der Hauptdatei. Bei Geschwisterprojekten unabhängig prüfen.

28.1d–f: Fachseiten mit expliziten Abhängigkeiten auslagern, versteckte Closure-Abhängigkeiten wie CSRF-Token als Parameter übergeben, schreibende Vorschau nicht als rein lesenden Renderer ausgeben. Geschwisterprojekte eigenständig bewerten.

28.1g.1: HTTP-Transport und Formulardekodierung von Fachrouting trennen, Requestgrenzen und Sicherheitsheader als explizite Regressionen sichern. Für Geschwisterprojekte eigenständig prüfen; kein verpflichtender gemeinsamer Kern.

28.1g.2: serverlokale transiente Vorschauen und Locks als expliziten Zustand modellieren, nie modulglobal teilen; CSRF und Vorschautoken über zwei Instanzen gegenprüfen. Transport vor Fachrouting; separate Sicherungsrouten mit unveränderten Sicherheitsgrenzen. Geschwisterprojekte eigenständig bewerten.

28.1g.3: explizite exakte Routenzuordnung nach zentraler Validierung, doppelte Pfade als Startfehler erkennen; Fachaktionen entlang Domänen trennen. Unbekannte Pfade und unveränderten Datenbestand testen.

28.2a: synthetische, reproduzierbare Größenstaffel und bewusst dichte Detailansicht vor Performanceänderungen messen; Antwortbytes, SQL-Statements, Laufzeiten und Python-Speicher getrennt ausweisen, keine CI-Zeitwerte als Zielhardware-Nachweis. Für Geschwisterprojekte eigenständig bewerten.

28.2b.1: eingeklappte Details nicht mit Lazy Loading verwechseln; umfangreiche Historien über explizite paginierte Route abrufen. Vollständige fachliche Aggregationen von angezeigtem Seitenausschnitt trennen. Strukturbezogene SQL-/Antwortgrößengrenzen statt fragiler Zeit-Gates. Für Geschwisterprojekte eigenständig bewerten.

28.2b.2–3: SQL-Pagination mit +1 Sentinel und vollständiger separat berechneter Aggregation, Parität gegen unpaginierte Fachfunktion prüfen, konsistente Lesesnapshots und Zuordnungsprüfung. Geschwisterprojekte unabhängig bewerten.

28.2b.4: begrenzte typisierte UI-Rücksprungparameter statt freier Redirect-URLs, vor Mutationen validieren, tatsächliche Entitätszuordnung serverseitig prüfen; Kompatibilitäts- und Negativtests. Für Geschwisterprojekte eigenständig bewerten.

29.1a: minimale Container-Images, strikte Build-Kontext-Positivliste, nicht privilegierte Prozesse, persistentes Volume, liveness getrennt von Datenintegrität und sicheren Ingress separat abnehmen. Für Geschwisterprojekte unabhängig prüfen; keine automatische Änderung.

28.3a: schmale SQL-Seitenauswahl vor teurer Anzeige-Aggregation, Preis-Sortierung dagegen über vollständigen gefilterten Bestand; kontrollierte Paritäts-/VM-Schritt-/Abfrageplanmessung gegen fixierte Referenz. Für Geschwisterprojekte nach Messung eigenständig bewerten.

28.3a Messnachweis: kontrollierter Vergleich 32/32 gleiche Ergebnisse, insbesondere Nicht-Preis-ID-Sortierung reduziert VM-Aufwand stark. Titel-/Suchzeiten leicht schlechter, daher keine pauschale Übertragung ohne eigene Messung. SQL-/HTTP-Rohdaten in docs/performance.

28.3b: wiederholte korrelierte Mengensummen je Entität einmal berechnen, Sortierung vor Pagination und Gesamtbudgets unverändert halten. Materialisierungsmehrkosten durch kontrollierten Vergleich prüfen, nicht pauschal übertragen.

28.3b kontrollierter Versuch 46180469072: 64/64 exakte Ergebnisparität; bei 10000 Vorhaben Datum 348000→136000 VM-Schritte / 6,934→3,077 ms, Menge 360000→137000 / 7,075→2,766 ms, Dringlichkeit 385000→137000 / 7,451→2,824 ms, Restkosten 411000→272000 / 7,690→5,120 ms, gekauft 420000→254000 / 8,288→5,291 ms, Restmenge 301000→250000 / 6,094→5,148 ms. Titel leicht schlechter (2,098→2,422 ms); kleine Bestände teils langsamer. Kostenübersicht/Budget weitgehend neutral bis schlechter, daher remaining_scope und beide Aggregationsänderungen zurückgenommen: cost_summary und personal_budgets exakt auf Referenzimplementierung zurückgesetzt. Kaufplanung bleibt optimiert. Rohdaten des Versuchs (nicht finaler Zustand) docs/performance/planning-experiment-28.3b.json. Erneute vollständige Messung und CI nach Rücknahme ausstehend. Kein Schemawechsel. Keine Zielhardwareabnahme.

28.3c: nur gemessene Optimierungen behalten, auch negative Resultate archivieren. 29.1b.1: Basis-Digest, Commit-Label, geprüfter Export/Import mit Image-ID und Prüfsummen, Paketinventar; keine automatische Registry-Freigabe. Eigenständig für Geschwisterprojekte bewerten.

## Feature-Abdeckung und Integrationsentscheidungen (V1–V11)

Eigenvergleich auf 9584bd79beb1aaee096b5003458bd9eecf259493. Startmatrix, keine abschließende Prüfung. E = Eigenlösung/Teilfunktion vorhanden, Gleichwertigkeit offen; O = offen; K = Konzept. D/S/P wie oben. Normative Aufgaben ausschließlich in ROADMAP.md. Bei Bearbeitung je Feature eine separate Nachweiszeile mit festem Commit/Datei/Test, Lizenz, Prüftiefe, Entscheidung, Akzeptanzkriterien und Implementierungs-/Testreferenz ergänzen.

| Kandidat | Featuregruppen und Eigenstand | Roadmap |
|---|---|---|
| eShop-Kompass | E: Cent, Quellenregister, UI/Betrieb; O: Scheduler, Preisbewertung, Alarme, Abgleichlimits | V5/V6/V8 |
| tet0r/price-tracker | E: JSON-LD/Microdata, Angebotsmodell; O: Selektor/Regex/Browser, Abruf/Scheduler | V2/V4/V5 |
| andrewschultzw/price-tracker | E: Kaufhistorie/Mehrhändler manuell; O: Tiefpreise, Datenabdeckung, PWA, Alarme | V6/V8 |
| PriceBuddy | E: manuelle Angebote/Browserexport; O: Erweiterung, automatische Erfassung | V4/V6/V8 |
| App Price Tracker | E: Wünsche/Zielpreise; O: automatische Überwachung und Adapter | V4/V6/V8 |
| PriceStalker | E: Extraktion/Validierung; O: Strategien, Preisarten, Abruf | V2/V4 |
| armanckeser/wishlist | E: Budget/Planung/Priorität; O: PWA, optionale Bedenkzeit | V8 |
| Discount Bandit | E: Quellenregister/Browserexport; O: Adapter, Erweiterung, Preisregeln | V4/V6/V8 |
| furey/price-tracker | E: freie Kaufidee; O: Produktsuche; Zugriff/Lizenz offen | V9 |
| Centsible | E: Diagnosegrundlagen; O: Extraktionslabor, Erhalt letzter guter automatischer Preise | V5/V7 |
| devoidx/price-tracker | E: manuelle Historie; O: Mehrhändlerdiagramme, automatische Historie | V6 |
| Price Pulse | E: Mehrangebotsmodell; O: automatische Überwachung | V4/V5/V6 |
| PriceGhost | E: Extraktionsprototyp; O: weitere Strategien/Fork-Herkunft prüfen | V2 |
| Yaadegar | E: Wünsche/Prioritäten/Mengen/CSV; O: API-/Import-UX-Vergleich | V8 |
| Pricecious | O: Vision, Prognose; optional | V2/V10 |
| wishthis | E: Wünsche/Organisation; O: verbleibende UX | V8/V10 |
| Wilik | E: Wünsche/Notizen/URL; O: Erfassungskomfort | V8/V10 |
| Munus | E: Importgrundlage; O: PWA/mobil | V8/V10 |
| Noted | E: Wünsche/Recherchegrundlage; O: Browserintegration/Produktsuche | V8/V10 |
| Dataprice | E: allgemeines Preis-/Speicherkonzept; O: verbleibende Legacy-Ideen | V10 |
| Catalog Forge | E: Produkt/Variante/Angebot; O: Regeln, Blocking, Matching, Benchmarks | V3 |
| CommerceLens | E: eigenes Modell/Extraktion; O: Normalisierung, Extraktoren, Matching | V2/V3 |
| product-matcher | E: GTIN-Validierung; O: Kennungs-/Modell-/Attributkonflikte, Kandidaten | V3 |
| PriceGrabber | E: Portal-URL-Erkennung; O: reale Portaladapter, eval ausgeschlossen | V4 |
| changedetection.io | E: Diagnosegrundlage; O: Watch/Selektoren/Worker/Fehlerstrategie | V4/V5/V7 |
| extruct | E: JSON-LD/Microdata; O: weitere Formate/Bibliotheksvergleich | V2 |
| price-parser | E: strikte EUR-Cent-Konvertierung; O: internationale Preistexte/Locale/Währung | V2 |
| SearXNG | O: Händlersuche als Kandidatenquelle | V9 |
| RapidFuzz | O: begrenzte Kandidatensuche, kein Merge anhand Score | V3 |
| Dedupe | E: manuelle Konfliktbehandlung; O: trainierbares Matching | V3 |
| price-scraper | E: GTIN-Prüfung; O: EAN-basierte Händlersuche | V3/V4/V9 |
| price-tracker-bot | E: Quellenregister; O: Plugin/Quarantäne/Observability | V5/V7 |
| product-extraction-benchmark | E: synthetischer Benchmark; O: unabhängige Fixtures/Vergleich | V2 |
| Price Scout | E: Budgetplanung; O: Warenkorboptimierung | V9/V10 |
| rahman-io/price-tracker | E: eigene synthetische Tests; O: realistischere Händler-Fixtures | V2/V7 |
| sonoyumi/price-tracker | E: manuelle SQLite-Historie; O: schlanker automatischer Abgleich | V5/V6 |
| Kydenius/pricetracker | E: EUR-Parser; O: Währung/Preistextvergleich | V2/V10 |
| Cashback Optimizer | K: Sparvorteilmodell; O: Datenbelege, Händler-UX, Rechenregeln | V9 |
| VR-Navigator | E: Importvorschau/Quellenbelege; O: Recherchekomfort, Browser-/Import-UX | V8/V9 |
| Pokédex | E: SQLite/Varianten/Tabellen; O: Tooltips/Hover, Vergleiche | V8 |
| Buch-Radar | E: persistente Verarbeitung; O: Abgleichjobs, Barcode/EAN | V3/V5 |
| Webpage Analyzer | E: Offline-Extraktion/Quellenbelege; O: Adapterqualität, Holdouts, Browser-Fallback | V2/V7 |

### V1a – erste vertiefte statische Gegenüberstellung

Referenzversionen und Lizenzmetadaten per GitHub API geprüft: extruct d24f5414fd32c874989492ebd04cb1deb6d7d04e (BSD-3-Clause), price-parser 80bd24fd0daf79ea0917b0ee78eec8a8b4ce9d6d (BSD-3-Clause), RapidFuzz 05172672e5865b18d667f389184e01623f1f4eaf (MIT), product-matcher 7908e1d8da715c3af04f2368cf249a022699a262 (MIT), Catalog Forge 748f6d698e18baf9c8817d62047f5f2a7800f167 (MIT), CommerceLens d41d90e6f56b1327fcb5f9fd0c4a2d194d784bb6 (Apache-2.0). Alle sechs nicht archiviert laut API. Lizenzdateien noch abschließend prüfen; kein Codeimport.

| Feature | Statischer Befund | Entscheidung / nächster Nachweis |
|---|---|---|
| V2: strukturierter Betrag vs. Preistext | Eigenes tools/price_probe.py Blob 8bcc872f1567f849386d47ae73e5a2f5b87933bf, cents(): strikter Dezimaltext mit maximal zwei Nachkommastellen. price-parser price_parser/parser.py Blob a7b0552e879037618004f1ed6cb41deb4c55c917: Decimal, Währungssymbol/-hinweis, explizite oder geratene Trennzeichen. | Strikten Parser behalten, separate Preistextstufe vergleichen. Fälle: 1.234,56 EUR; 1,234.56 USD; 1.000 mit/ohne Locale; mehrere Beträge; Rate/UVP; kostenlos; fehlende Währung; negative Beträge; Überlauf/Rundung. Mehrdeutigkeit darf nicht zur Freigabe führen. |
| V3: harte Identitätsregeln | Catalog Forge src/catalog_forge/match/rules.py Blob bb6ce74d8f7b1f72309dfa33d420f6033d059adb: unterschiedliche gültige GTIN, gleiche GTIN mit Markenwiderspruch, Marke+MPN, Mengen-/produktdefinierende Konflikte und Erklärungen. Eigene GTIN-Prüfung und manuelle Varianten-/Angebotskorrekturen, kein gleichwertig geprüfter automatischer Matcher. | Regeln vergleichen, Produkt-/Variantenidentität getrennt behandeln, Kandidaten statt Auto-Merge. Negative Paare für Größe, Farbe, Packmenge, Edition, GTIN, Marke. Unbekannt nicht als Übereinstimmung zählen. |
| V3: zusammengesetzter Score | product-matcher src/composite-matcher.ts Blob d14b2c0a0a463611b864d4d8e621876f19b5a9a5, gewichtete Score-Schnittstelle identifiziert; Detailprüfung offen. | Kein Score als alleinige Merge-Erlaubnis. Identifier-/Modell-/Fuzzy-/Attributmodule und Tests einzeln prüfen. |
| V2/V3: Extraktion/Normalisierung | extruct _extruct.py, jsonld.py, w3cmicrodata.py, opengraph.py, rdfa.py; CommerceLens extractors/{jsonld,opengraph,price,product,adapters}.py und matching/evaluation.py, corrections.py im Git-Inventar identifiziert. | Gezielte Quell-/Testprüfung und gemeinsame Adapter-Schnittstelle; noch keine gemessene Güte. |

Nächster praktischer Schritt: eigene Offline-Fixtures unverändert als Regression erhalten, zusätzliche Preistext-/Metadatenfälle separat definieren und externe Parser gegen identischen Kandidatenvertrag messen. V3: unabhängige Produktpaar-Fixtures mit Variantengegenbelegen. Laufzeitvergleiche, Lizenzdateiprüfung und Integration offen; vollständige lokale Testumgebung nicht nachgewiesen. Keine Laufzeit-/Workflowänderung in dieser Dokumentationsetappe.

### V2a – reproduzierter Eigenvergleich (synthetisch)

Identische 15 Fälle aus tools/offline_pipeline.py, unveränderter Extraktorcode auf der rekonstruierten Laufzeitkopie von 8125017. V1 (price_probe.extract): 7 TP, 0 FP, 2 FN, 0 Fehler; Präzision 1, Recall 7/9. V2 (extraction_v2.extract_v2): 9 TP, 0 FP, 0 FN, 0 Fehler; Präzision und Recall 1. Die zusätzlichen Fälle sind microdata und referenced_offer. Das ist eine Messung der Betragskandidaten in einer kleinen eigenen synthetischen Suite, keine unabhängige Erkennungsgüte oder Live-Angebotsvalidierung. V2b: dieselben Fälle plus unabhängige Preistext-/Metadaten- und Konflikt-Holdouts für externe Adapter; Lizenzdatei/Version/Abhängigkeiten prüfen, keine ungeprüfte Integration.

### V2b – Lizenz und Installationsprüfung

price-parser Referenz 80bd24fd0daf79ea0917b0ee78eec8a8b4ce9d6d: LICENSE Blob 3abd521a848af08953dd575c7cf41ca8aa4eac3a geprüft (BSD-3-Clause, Lizenz-/Copyright-Hinweise bei Weitergabe erhalten), pyproject.toml Blob a1181bced49bff112d5c34cf0668f11e4cd961e1 (Version 0.5.1, Python >=3.9, attrs >=17.3.0). parser.py nutzt auch _currencies.py; kein unvollständiges Nachbauen der Bibliothek. Lokales Paket fehlt; isolierter pip-download lieferte keine passende Distribution, extruct ebenfalls nicht lokal installiert. Kein praktischer Vergleich und kein Codeimport, V2b bleibt offen.

### V3a – RapidFuzz: erster reproduzierbarer Titelähnlichkeitstest

Lokal installiertes RapidFuzz 3.14.3, MIT-Lizenzdatei geprüft; nicht als Produktionsabhängigkeit aufgenommen. Neue optionale tools/benchmark_matching.py (kein Netzwerk, keine DB), mit difflib.SequenceMatcher und RapidFuzz ratio/token_sort_ratio/token_set_ratio, vier festen Schwellen 70/80/90/95. 16 handgeschriebene synthetische Paare (acht gleiche, acht unterschiedliche Varianten). Kein unabhängiger Holdout und keine Aussage über repräsentative Genauigkeit.

| Score | Schwelle | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|
| difflib | 95 | 0 | 5 | 8 | 3 |
| ratio | 95 | 0 | 5 | 8 | 3 |
| token_sort_ratio | 95 | 2 | 5 | 6 | 3 |
| token_set_ratio | 95 | 2 | 6 | 6 | 2 |

Beispiele ratio: unterschiedliche Bildschirmgröße 95,2; unterschiedliche Modellnummer 96,6; unterschiedliche SSD-Kapazität 96,3; abweichendes Modell 98,3; identische Titel trotz unterschiedlicher Kit-/Body-Ausführung 100. token_set_ratio bewertet auch 1-kg-Einzelpackung vs. 2er-Pack mit 100. Konsequenz: Titelähnlichkeit ausschließlich als Kandidatensignal, nicht als Identitäts-/Merge-Entscheidung. Harte Konflikte und getrennte Produkt-/Variantenidentität vor Score; fehlende Merkmale sind kein Beleg. Nächster Vergleich anhand unabhängig gelabelter Daten und Kennungs-/Merkmalsregeln, danach Catalog Forge/product-matcher/CommerceLens/Dedupe. Kein pauschaler Ausschluss oder Qualitätsurteil über die Bibliothek.

### V3b.1 – konservativer Variantenkandidaten-Prototyp

Vertiefte statische Sichtung der festgeschriebenen Vorlagen: Catalog Forge src/catalog_forge/match/rules.py Blob bb6ce74d8f7b1f72309dfa33d420f6033d059adb: GTIN, Marke+MPN und Mengen-/Attributkonflikte, getrennte Familien-/Variantenebene; product-matcher src/identifier-matcher.ts Blob 8147b5c515b44afb7ebb5bfbc80c85aad2ae4f25 (UPC/EAN/ASIN/MPN) sowie src/model-number-matcher.ts Blob 902cb648cd57717780e86a6abdc760c8a139ccfb (Marken-/Modellvergleich) ausgewählte Regeln geprüft. Kein Fremdcode kopiert und keine externe Matcher-Laufzeitmessung.

Eigenständige Implementierung in tools/offer_validation.py: VariantEvidence und variant_candidate. Erwartet bereits kanonisierte, vergleichbare Hersteller-/Modell- und Merkmalsbelege, keine Rohtexte. Gültige unterschiedliche GTIN, unterschiedliche kanonische Marke, abweichende MPN bei gleicher Marke, unterschiedliche Packungszahl oder widersprüchliche gemeinsame Merkmale desselben Schemas blockieren Variantenkandidaten; ein Konflikt ist kein Beweis für verschiedene Produktfamilien. Ungültige GTIN ohne harten Konflikt bleibt unbekannt. Positive GTIN- oder Marke+MPN-Übereinstimmung ist nur ein Kandidat, kein Nachweis, kein Merge. Fehlende Angaben und unterschiedlich normalisierte Merkmale werden nicht als Übereinstimmung interpretiert. Eingabe-/Attributgrenzen und doppelte Merkmale geprüft. Sechs neue synthetische Testmethoden, alle erfolgreich; keine gemessene externe Gleichwertigkeit. ASIN/Quellidentität, Evidenzherkunft, Normierung und separate Familienzuordnung noch offen. V3b.2: unabhängige Holdouts und externe Matcher gegen denselben Evidenzvertrag vergleichen. Kein Produktionsaufruf des Prototyps, keine neue Abhängigkeit.

### V3b.2a – CommerceLens, gezielte statische Prüfung

Referenz d41d90e6f56b1327fcb5f9fd0c4a2d194d784bb6: commercelens/matching/products.py (Blob 2708d5674efcd315ae05d2dfb323fcfd37f0a58f), identity.py (fe7c2a2e8bb0aaaf029e9e74bfda2a000ff43492), evaluation.py (0e3166561166d34a56498af6269bac3c4cf3dd2f). Paarvergleich gewichtet Titel, Token, Marke, Währung, Preis und Domain; Varianten-/Bundle-/Markenkonflikte begrenzen den Score, aber die Grenze ist nicht als absolutes Veto implementiert, sodass ein hinreichend niedriger konfigurierter Schwellenwert Konflikte zulassen kann. Gruppierung per Union-Find über akzeptierte Paarkanten; kein sichtbarer erneuter Konfliktabgleich aller Mitglieder vor Union. Risiko A-B und B-C akzeptiert trotz A-C-Konflikt. Cluster-Minimum/Maximum nutzt Beträge ohne sichtbaren Währungsvergleich, daher kein unmittelbar vergleichbarer Bestpreis. Dies sind statische Codebefunde, keine ausgeführten Fehlernachweise.

Übernehmen/ergänzen als Methode: nachvollziehbare Merkmalskonflikte, begrenzte Top-k-Vorschläge, Fehlzuordnungsrate, Kalibrierungsübersicht und kategoriengetrennte Auswertung. Beibehalten: absolute Konfliktregeln in variant_candidate; Preis/Währung nicht als Identitätsbeweis verwenden. Vor Gruppenbildung alle belegten Konflikte prüfen, kein transitive Merge aus Score allein; Schwellenwahl nur Trainings-/Validierungssplit, unabhängiger Holdout separat. V3b.2b: eigene zusätzliche Ketten-/Währungs-/Merkmalsfälle und praktische Vergleichsmessung, keine Fremdcodeintegration in dieser Etappe.

### V3b.2b / V2b – vertiefte statische Prüfung 29.11.2026

Zarenk/product-matcher, Referenz 7908e1d8da715c3af04f2368cf249a022699a262: LICENSE (MIT) vollständig geprüft; spec-normalizer.ts (6a1728cbe449d81a9c512e1c63a200886dc8842c), spec-normalizer.spec.ts (5ca3086e8860db0652a0c9b7261cc8d61e82b017), composite-matcher.ts (d14b2c0a0a463611b864d4d8e621876f19b5a9a5) und composite-matcher.spec.ts (812748dd0c66ff1e5dbb86862f346daba0d651be) statisch gelesen. Nutzen: kanonische Merkmale, nachvollziehbare Score-Komponenten. Risiken im gelesenen Normalisierer: Windows Home/Pro werden zusammengefasst, GPU-Laptop/Desktop-Unterscheidung kann verloren gehen; AMD-Suffix-Alternative xt vor xtx und Auflösungsalias hd vor hd+ können durch Teiltreffer falsche Normalisierung erzeugen. Gewichtetes Mittel allein ist keine harte Konfliktsperre; keine Aussage über ungeprüfte Aufrufer. Keine externen Tests ausgeführt und kein Fremdcode übernommen.

Eigenmodell praktisch auf synthetischen Daten geprüft: gleiche Marke/MPN und gleiches Merkmalsschema; A=55, B ohne Größenmerkmal, C=65. A–B und B–C liefern Kandidaten, A–C liefert einen Variantenkonflikt. Folgerung: keine transitive Zusammenführung allein aus paarweisen Kandidaten; gruppenweite Konfliktprüfung vor Zusammenführung, fehlende Werte nicht als Gleichheit behandeln. Rohwert und Herkunft erhalten, Normalisierung nur mit eindeutiger Dimension/Semantik. Keine Pflicht zu kategoriespezifischen Adaptern, keine Abhängigkeit aufgenommen. Gruppenlogik, unabhängige Holdouts und externe Vergleichsläufe verbleiben in V3b.2b gemäß ROADMAP.md.

V2b: extruct/price-parser nicht lokal installiert; erneuter Versuch, price-parser 0.5.1 isoliert zu beschaffen, ohne verfügbare Distribution. Kein praktischer externer Vergleich, keine Ersatzimplementierung als Vergleich ausgegeben. Weiterhin offen gemäß ROADMAP.md.

### V3b.2b.1 – eigener Gruppenprototyp

Die vorherigen statischen Befunde zu CommerceLens und product-matcher führen zu einem begrenzten eigenen Offline-Baustein in tools/offer_validation.py: variant_group_candidate prüft jede Paarbeziehung einer vorgeschlagenen Gruppe von 2–32 VariantEvidence-Einträgen. Konflikt hat Vorrang vor unknown; candidate nur bei positiver paarweiser Evidenz für alle Paare. Vollständiger strukturierter Paarbericht, kein Score und keine transitive automatische Zusammenführung. Fünf neue synthetische Testmethoden, alle sechs Permutationen der A–B–C-Kette, fehlende Kennungen, widersprüchliche GTIN/Marken, Gruppengrößenlimit und ungültige GTIN geprüft. Ressourcenstichprobe in TESTBERICHT.md. Konservative Methode kann echte Gruppen mit lückenhafter Evidenz zurückstellen. Preis/Währung sind keine Identitätsevidenz. Keine neue Abhängigkeit oder Fremdcodeübernahme; keine externe Laufzeitmessung oder Aussage über Überlegenheit. Normalisierung, unabhängige Holdouts und manuelle/reversible Integration bleiben gemäß ROADMAP.md offen.

### V3b.2b – Dedupe, vertiefte statische Prüfung

dedupeio/dedupe, Referenz 3f61e79102910bd355e920a2df7e44c14c9cb247, Version 3.0.3 laut pyproject.toml (fab99ec4ca3d90612c13113308443861cdccbf73); MIT-Lizenzdatei afaf574642c6d8f7b34bb4bc5283def1c41457d4 geprüft. Abhängigkeiten u. a. scikit-learn, NumPy, BTrees und weitere Distanz-/Indexbibliotheken; Cython im Build. dedupe/clustering.py (f6e148ce7296b120456be506a8bfc4a8b96ee3a1) vollständig statisch geprüft: verbundene Komponenten mit Union-Find als Vorstufe, memmap und stückweise Kopien, Größenbegrenzung durch erneute Filterung, anschließend hierarchisches Centroid-Clustering über kondensierte Distanzmatrix; fehlende Paar-Scores initial als Distanz 1. Per-Record-Konfidenzen. Keine sichtbare produktspezifische harte Konfliktsperre in cluster(); kein Ersatz für den Varianten-Gruppenveto-Vertrag. Dedupe ist nicht bloß transitive Union-Find-Gruppierung. Bei 30000 Elementen umfasst die kondensierte float32-Matrix rechnerisch rund 1,8 GB, ohne weitere Arrays oder Overhead (theoretischer Wert, nicht gemessen). Daher vor Integration kleine begrenzte Kandidatenblöcke und tatsächliche Ressourcenmessung; trainierbare Kandidaten-/Blocking- und Konfidenzmethoden als optionalen Vergleich prüfen. Keine Pflichtabhängigkeit, kein Fremdcode übernommen, keine externen Laufzeittests ausgeführt. Lizenz-/Abhängigkeitsprüfung sämtlicher transitiver Pakete, Holdout und praktische Güte offen. Eigene V3b.2b.1-Gruppenprüfung in sechs CI-Läufen bestätigt.

### V2b – price-parser, vertiefte statische Prüfung

scrapinghub/price-parser, Referenz 80bd24fd0daf79ea0917b0ee78eec8a8b4ce9d6d (0.5.1): BSD-3-Clause-Lizenzdatei 3abd521a848af08953dd575c7cf41ca8aa4eac3a und vollständige price_parser/parser.py a7b0552e879037618004f1ed6cb41deb4c55c917 gelesen. Nützlich: Decimal-Ausgabe, Rohbetragsfeld, explizit konfigurierbare Dezimal-/Gruppentrenner, Währungshinweise, Behandlung von Leerzeichen und verbreiteten Währungssymbolen. Einschränkungen im Code: erste preisähnliche Zahl statt semantisch belegter Angebotspreis; 'free'-Teilstring kann bei fehlender Zahl zu Null führen, etwa bei bloßer Versandbeschreibung; Separatorheuristik interpretiert drei abschließende Stellen als Tausendergruppe; Währungssymbol ist nicht generell ein eindeutiger ISO-Code. Ein Zahlenbetrag allein belegt weder aktuellen Preis noch Variante, Lieferbarkeit oder Rabattbedingungen. Eigenstand tools/price_probe.py (8bcc872f1567f849386d47ae73e5a2f5b87933bf), tools/extraction_v2.py (adc8a1ab52065547ffcd5e0050a8aa767b2520e8) verwenden begrenzte strukturierte Angaben, strikte Cent-Konvertierung und explizites EUR. Diese Grenze beibehalten. Optionale Textkandidaten nur mit Rohtext, Kontext, expliziter Währung und getrenntem Prüfstatus; kein Bestpreis aus unbestätigtem Betrag. Vergleichsfälle: durchgestrichener Altpreis und neuer Preis, Ratenpreis, Prozentrabatt, Gratisversand, mehrere Währungen, negative Beträge, verschiedene Separatoren. Kein Fremdcode übernommen; vollständige Paketbeschaffung und externe Laufzeitmessung weiterhin offen, keine behauptete praktische Überlegenheit.
