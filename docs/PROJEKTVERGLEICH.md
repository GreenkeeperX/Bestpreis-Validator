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
