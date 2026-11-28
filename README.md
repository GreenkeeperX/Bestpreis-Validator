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

[Fortgeschriebenes Gesamtkonzept](docs/KONZEPT.md) · [Roadmap](ROADMAP.md)

Phase 0: Vorlagen- und Quellenprüfung. Erste Codebefunde und vorläufige Architekturentscheidung in [Projektvergleich](docs/PROJEKTVERGLEICH.md), Quellenstatus in [Quellenprüfung](docs/QUELLEN.md). Noch keine nutzbare Anwendung oder bestätigten Live-Adapter. Die endgültige technische Basis wird erst nach dem praktischen Vergleich ausgewählt.

### Offline-Prototyp

`python3 tools/price_probe.py --self-test` führt elf synthetische Tests aus. `python3 tools/price_probe.py produktseite.html` extrahiert unbestätigte EUR-Angebotskandidaten aus lokalem UTF-8-HTML; keine Netzwerkverbindung, kein automatischer Bestpreis, keine zusätzlichen Pakete. Weitere Details: [Testbericht](docs/TESTBERICHT.md).

`python3 tools/offer_validation.py` (5 Tests) und `python3 tools/offline_pipeline.py test` (8 Tests) prüfen Cent-Berechnung, Produktidentität und snapshotgebundene manuelle Angebotsprüfung. `python3 tools/offline_pipeline.py benchmark` misst den Rohpreisextraktor auf 15 synthetischen Fällen; `python3 tools/offline_pipeline.py fixtures` gibt den gemeinsamen Testkorpus als JSON aus. Der Prototyp bestätigt keine Angebote automatisch und greift nicht auf Händler zu.

### Experimenteller Datenbank-Prototyp

```sh
python3 tools/extraction_v2.py
python3 tools/wish_store.py test
python3 tools/wish_store.py add "Saugwischroboter" --intent must --research research --target-cents 50000
python3 tools/wish_store.py list
```

Die CLI speichert Kaufwünsche in `data/wishes.sqlite` (optional `--db PFAD` vor dem Unterbefehl). Zielpreis in Cent; die Kaufabsicht und der Recherchestatus sind getrennt. Dies ist ein Wegwerf-Prototyp ohne zugesicherte Migration, kein produktiver Wunschlistenspeicher. Extraktor v2 unterstützt eingeschränkte Microdata und lokale JSON-LD-Referenzen, bleibt aber von der bisherigen Validierung getrennt. Keine Live-Quellen.

### Weitere experimentelle Bausteine

`python3 tools/store_v2.py test` prüft Schema-Migration 1→2, Bearbeitung/Archiv und mehrere Varianten. `python3 tools/store_v2.py add "Kaufidee"` und `python3 tools/store_v2.py list` nutzen standardmäßig eine getrennte experimentelle Datenbank `data/wishes-v2.sqlite`. Eine bestehende v1-Datenbank nur als Kopie mit `--db PFAD` testen: Migration ist nicht rückwärtskompatibel; Backup-/Restore-Stresstests fehlen.

`python3 tools/review_v2.py` prüft die integrierte konservative Angebotsprüfung. Keine Live-Daten oder automatische Freigabe. Details im [Testbericht](docs/TESTBERICHT.md).

## Datenschutz

Dieses Repository ist öffentlich. Private Wunschlisten, Kontodaten, Cookies, Zugangsdaten, echte Kaufdaten und private Screenshots gehören ausschließlich in lokale Datenverzeichnisse und niemals in Git.

## Projektprinzip

Eigenständiges Projekt; geeignete Lösungen aus eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer nach Prüfung gezielt übernehmen. Kein verpflichtender gemeinsamer Code-Kern. Fremdcode nur nach Lizenzprüfung; keine Lizenzentscheidung vor der Vorlagenwahl.
