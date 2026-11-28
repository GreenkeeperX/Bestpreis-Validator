# Bestpreis-Validator

Persönlicher, selbst gehosteter Kauf- und Produktmanager: Kaufideen, Wunschlisten, Produktalternativen, Händlerangebote, Preisverläufe, Zielpreise und Kaufplanung an einem Ort.

## Ziele

- Geizhals-, Idealo- und Amazon-Wunschlisten sowie Preiswecker und beliebige Händlerlinks zusammenführen.
- Kaufabsicht und Recherchestatus unabhängig erfassen; Kaufideen ohne festgelegtes Modell zulassen.
- Produkte und Varianten verlässlich zuordnen, weitere Bezugsquellen finden und Preise einschließlich Versand und bedingter Rabatte vergleichen.
- Historische Preise, Datenalter, Verfügbarkeit und nachvollziehbare Preisurteile darstellen.
- Alternativen, Anforderungen, Testberichte, Notizen, Budgets und abgeschlossene Käufe verwalten.
- Ressourcenschonend, lokal und ohne verpflichtende Abonnements betreiben.

## Entwicklungsstand

Phase 0: Vorlagen- und Quellenprüfung. Erste Codebefunde und vorläufige Architekturentscheidung in [Projektvergleich](docs/PROJEKTVERGLEICH.md), Quellenstatus in [Quellenprüfung](docs/QUELLEN.md). Noch keine nutzbare Anwendung oder bestätigten Live-Adapter. Die endgültige technische Basis wird erst nach dem praktischen Vergleich ausgewählt.

### Offline-Prototyp

`python3 tools/price_probe.py --self-test` führt elf synthetische Tests aus. `python3 tools/price_probe.py produktseite.html` extrahiert unbestätigte EUR-Angebotskandidaten aus lokalem UTF-8-HTML; keine Netzwerkverbindung, kein automatischer Bestpreis, keine zusätzlichen Pakete. Weitere Details: [Testbericht](docs/TESTBERICHT.md).

`python3 tools/offer_validation.py` (5 Tests) und `python3 tools/offline_pipeline.py test` (8 Tests) prüfen Cent-Berechnung, Produktidentität und snapshotgebundene manuelle Angebotsprüfung. `python3 tools/offline_pipeline.py benchmark` misst den Rohpreisextraktor auf 15 synthetischen Fällen; `python3 tools/offline_pipeline.py fixtures` gibt den gemeinsamen Testkorpus als JSON aus. Der Prototyp bestätigt keine Angebote automatisch und greift nicht auf Händler zu.

## Datenschutz

Dieses Repository ist öffentlich. Private Wunschlisten, Kontodaten, Cookies, Zugangsdaten, echte Kaufdaten und private Screenshots gehören ausschließlich in lokale Datenverzeichnisse und niemals in Git.

## Projektprinzip

Eigenständiges Projekt; geeignete Lösungen aus eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer nach Prüfung gezielt übernehmen. Kein verpflichtender gemeinsamer Code-Kern. Fremdcode nur nach Lizenzprüfung; keine Lizenzentscheidung vor der Vorlagenwahl.
