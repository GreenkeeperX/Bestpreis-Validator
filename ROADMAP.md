# Roadmap – Bestpreis-Validator

Stand: 28.11.2026. [x] abgeschlossen, [ ] offen. Keine geplante Funktion als implementiert ausgeben.

## 0.1 – Machbarkeit und Vorlagenwahl (P0)
- [x] Repository initialisieren und Projektziel definieren.
- [x] Erste Kandidaten und Übernahmepotentiale aus eigenen Projekten identifizieren.
- [x] Erweiterte Vorlagenrecherche: weitere Tracker, Wunschlisten, Produktmatching, Datenextraktion und Testmethodik; Ergebnisse in docs/PROJEKTVERGLEICH.md.
- [x] Erste statische Codeprüfung der Kernkandidaten; weitere Detailprüfungen offen.
- [x] Offline-Prototyp zur Angebotsvalidierung (tools/offer_validation.py): 5 synthetische Unit-Tests lokal bestanden. Kein Live-Adapter.
- [x] Offline-Preisextraktion und Angebotsvalidierung verbinden; explizites, snapshotgebundenes Review mit GTIN, Variante, Verkäufer, Menge, Versand und Rabattbedingung (8 Tests).
- [ ] Unabhängige Quellenbelege für Varianten, Verkäufer, Menge und Rabatte; Konflikte und Adapterversionen absichern. Manuelle Angaben sind noch kein Nachweis.
- [x] Gemeinsamer synthetischer Fixture-Korpus (15 Fälle) und Baseline-Benchmark mit getrenntem Precision/Recall; exportierbar.
- [ ] Unabhängigen Holdout und Identitäts-/Angebotsbenchmark ergänzen; externe Adapter mit denselben Fixtures messen.
- [x] Experimentellen Extraktor v2 für eingeschränkte Microdata und lokale JSON-LD-Offer-Referenzen entwickeln: 9/9 Rohpreise im bekannten Korpus, 9 zusätzliche Tests.
- [ ] v2 unabhängig prüfen und in die Review-Pipeline integrieren; komplexes Microdata, doppelte JSON-Schlüssel, formatübergreifende Widersprüche, gemeinsame Referenzen und Bedingungen absichern. Keine automatische Bestätigung.
- [x] CI für Python 3.12/3.13 eingerichtet; erster Lauf erfolgreich (46086956152); neue Module zum Workflow hinzugefügt.
- [x] Spezialkandidaten Catalog Forge, product-matcher, CommerceLens, extruct und price-parser vertieft dokumentieren.
- [x] Erweiterte Vorlagensuche und erste dokumentierte Struktur-/Lizenz-/Codeprüfung durchführen.
- [x] Quellen-Machbarkeit und Prüfprotokoll dokumentieren.
- [x] Offline-Prototyp für strukturierte EUR-Angebotskandidaten entwickeln; 11 synthetische Tests bestanden.
- [ ] Verbleibende Kandidaten auf Codeebene vertiefen; Commitstände, Lizenzen und Tests vollständig prüfen.
- [ ] Kandidaten installieren und mit identischem Testbestand vergleichen.
- [ ] Quellenproben für Geizhals, Idealo, Amazon, private Listen und einzelne Händler durchführen; Zugriffsbedingungen prüfen.
- [ ] Architekturentscheidung mit gewichteter Matrix und Ausschlussgründen dokumentieren.

## 0.2 – Grundgerüst (P0)
- [x] Experimenteller SQLite-Kern: Kaufwunsch, Kaufabsicht, Recherchestatus, Zielpreis, Produkt, Variante, Alternativen (6 Tests; CLI add/list).
- [ ] Schema-Migrationen, mehrere Varianten desselben Modells, CRUD, sichere Backups, Angebote/Beobachtungen und Weboberfläche ergänzen; Prototyp noch nicht produktiv.
- [ ] Datenmodell: Kaufprojekt, Kaufwunsch, Produkt, Variante, Kennung, Quelle, Händler, Angebot, Beobachtung, Preisregel, Recherche, Kauf.
- [ ] Lokale persistente Datenhaltung, Migrationen, API, responsive deutsche Oberfläche.
- [ ] Installation Linux/Docker, Sicherheitsmodell, Backups, Tests und Releases.
- [ ] Navigation Jetzt, Wunschliste, Recherche, Preise, Planung, Archiv, Einlesen, Einstellungen.

## 0.3 – Wunschlisten und Import (P0)
- [ ] Kaufabsicht und Recherchestatus getrennt; Kaufideen ohne konkretes Produkt.
- [ ] Kategorien, Tags, Notizen, Filter, Massenbearbeitung und gespeicherte Ansichten.
- [ ] Geizhals, Idealo, Amazon, Preiswecker soweit zugänglich; Browserimport für private Listen ohne serverseitige Passwortspeicherung.
- [ ] URLs, CSV/JSON/XLSX, Browser-Lesezeichen; Vorschau, Herkunft, wiederholbarer Import ohne Duplikate.
- [ ] Variantenabgleich über GTIN/EAN/MPN/ASIN; unklare Zuordnungen prüfen, reversible Zusammenführung.

## 0.4 – Preise und Jetzt-Ansicht (P0)
- [ ] Quellenspezifische und generische Adapter, strukturierte Daten zuerst; Browser optional.
- [ ] Persistente Warteschlange, Zeitplan, begrenzte Parallelität, Cool-down, letzte erfolgreiche Beobachtung getrennt vom letzten Versuch.
- [ ] Aktueller bestätigter Bestpreis inklusive Versand, getrennte Zustände, Währungen und bedingte Rabatte.
- [ ] Preisverlauf, historische Tiefstpreise (30/90/365 Tage), Median, Datenabdeckung und Angebotsrhythmus.
- [ ] Wunsch-, Sofortkauf- und Maximalpreis, erklärbares Preisurteil, optionale Preiswecker.

## 0.5 – Recherche und Händlersuche (P1)
- [ ] Weitere Bezugsquellen über Produktkennungen suchen; Treffer validieren.
- [ ] Historische Daten importieren, Händlerfilter, Gutscheine und mydealz.
- [ ] Anforderungen, Alternativen, gewichtete Vergleichskriterien, Tests, Videos, Notizen.
- [ ] Rechercheaufträge mit Quellen, strukturiertem Import und Vorschau; KI optional.

## 0.6 – Planung und Komfort (P1)
- [ ] Kaufprojekte, Mengen, Budget, Zeitpunkte und Abhängigkeiten.
- [ ] Kaufhistorie, tatsächliche Endpreise, Alternativen nach Kauf pausieren, Archiv.
- [ ] Browser-Erweiterung, PWA, optionale Benachrichtigungen.
- [ ] Monatlicher Wiederherstellungstest, kompakter Betriebsstatus in Einstellungen.

## 1.0 – Stabilisierung (P0)
- [ ] Reale und synthetische Bestände, Migrationen, Ausfälle, Sicherheit, Langzeittests.
- [ ] Zielwerte: Import >=99%, Preisgenauigkeit >=98%, Präzision automatisch bestätigter Zuordnungen >=99% auf definiertem Testsatz; Abdeckung getrennt berichten.
- [ ] Tests bei 100/1000/5000/10000 Produkten; keine stillen Datenverluste.
- [ ] Dokumentation, Updateprozess und Wiederherstellung abnehmen.

## 1.x – Erweiterungen (P2)
- [ ] EU-Preise, Gebrauchtmarkt, Refurbished, Folgekosten, Nachfolger, Garantien, Rechnungen.
- [ ] Preisprognosen nur bei nachweislich ausreichender Datenbasis.

Jede Etappe aktualisiert diese Roadmap und dokumentiert Tests, offene Einschränkungen und übertragbare Erkenntnisse.
