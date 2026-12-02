# Roadmap – Bestpreis-Validator

Stand: 28.11.2026. [x] abgegrenzter Teilschritt abgeschlossen, [ ] offen. Prototypen sind keine produktiven Features. Gesamtziel und Reihenfolge: docs/KONZEPT.md. Vorlagen-/Live-Prüfung parallel zu unabhängigem Datenmodell, Import und UI; endgültige Architektur bleibt offen.

## V1–V11 – verbindlicher Vorlagen-, Feature- und Integrationsstrang

Querschnittlich parallel zu Sicherheit/Betrieb; Etappen 29.3–30 behalten Vorrang für die erste manuelle Testinstallation. Diese Aufgaben ergänzen die bestehenden Phasen, keine zweite Aufgabenliste. Alle Kandidaten der Matrix in docs/PROJEKTVERGLEICH.md einschließlich niedriger Prioritäten einzeln und featurebezogen prüfen.

- [x] V1a (P0): Kandidateninventar konsolidieren, Prüfverfahren verbindlich machen, erste statische Gegenüberstellung von Preisparsern und Matching-Regeln dokumentieren.
- [ ] V1b (P0, fortlaufend): jedes Feature mit festem Commit/Datei/Test, Lizenzdatei, Prüftiefe D/S/P, Eigenstand und Entscheidung erfassen. Fehlender Zugriff ist ein Blocker, kein Ausschluss. Neue Kandidaten ergänzen, keine pauschale Erledigung ganzer Projekte.
- [ ] V2 (P0; 0.1/33–35, R10/R14): extruct, price-parser, CommerceLens, tet0r, PriceStalker, PriceGhost, product-extraction-benchmark, rahman-io, Pricecious, Kydenius gegen eigene Extraktoren vergleichen. Identische versionierte HTML-/Preistextfälle und unabhängige Holdouts; JSON-LD/Microdata/OpenGraph/RDFa, CSS/JSON/Regex, Locale/Währung, Preisart, Versand, Verfügbarkeit, Konflikte, Limits. Browser/Vision separat messen; Extraktion liefert Kandidaten, keine Bestpreisfreigabe.
- [ ] V3 (P0; 31–32, R10/R14/R16): Catalog Forge, product-matcher, CommerceLens, RapidFuzz, Dedupe, price-scraper und Buch-Radar vergleichen: GTIN/EAN/MPN/ASIN, Marke, Modell, Menge, Variante, Konflikte, Barcode. Harte Gegenbelege vor Ähnlichkeit. Unabhängige positive/negative Paare, quellengetrennte Holdouts, Präzision/Recall/Fehlzuordnungen; keine automatische Zusammenführung ohne belegte Freigabe und reversible Korrektur.
- [ ] V4 (P0; 31–35): PriceGrabber, Discount Bandit, PriceBuddy, PriceStalker, Price Pulse, App Price Tracker, tet0r, price-scraper je Händler/Adapter prüfen. Geizhals/Idealo/Amazon und weitere zulässige Quellen; reale Exportproben, Abrufrechte, Adapterversion, Fixtures, Abdeckung, HTTP-Fehler und Limits. Keine eval-Konfiguration, Tarnung oder Sperrumgehung.
- [ ] V5 (P0; 33–35): eShop-Kompass, changedetection.io, price-tracker-bot, tet0r, Centsible, sonoyumi, Price Pulse, Buch-Radar für Queue/Scheduler, Pause/Resume, Cool-down, Retry-After, Quarantäne, Lastgrenzen, letzter Versuch vs. letzter Erfolg vergleichen. Neustart/Fehler/Parallelität testen; kein Pflichtdienst ohne Ressourcenvergleich.
- [ ] V6 (P0/P1; 34–35): andrewschultzw, eShop-Kompass, devoidx, App Price Tracker, PriceBuddy, Price Pulse, sonoyumi, Discount Bandit für Preisverläufe, Tiefpreise, Datenabdeckung, Zielpreise, bedingte Angebote, Alarme und Mehrhändlervergleich prüfen. Cent-Rechnung, Zeitfenster, Lücken, keine falschen Bestpreise; UI und Tests.
- [ ] V7 (P1; 33–35/39): Centsible, changedetection.io, price-tracker-bot, rahman-io, Webpage Analyzer für Extraktionslabor, Diagnose, Adapterqualität und getrennte Prüfdaten vergleichen. Kompakte einklappbare Einstellungen, Strategie/Beleg/Fehler nachvollziehbar, letzte gültige Beobachtung erhalten; keine personenbezogenen HTML-/Log-Exporte.
- [ ] V8 (P1; 31–32/39): PriceBuddy, Discount Bandit, andrewschultzw, Munus, Noted, Yaadegar, armanckeser/wishlist, wishthis, Wilik, App Price Tracker, VR-Navigator, Pokédex für Browserexport/Erweiterung, PWA/Share-Target, mobile Erfassung, Import, Planung, Tooltips und UX prüfen. Eigene Funktionen gegenprüfen; Berechtigungen/Datenschutz/Browser-/Touch-Abnahme.
- [ ] V9 (P1; 36–38/39): Cashback Optimizer, SearXNG, price-scraper, furey, Price Scout, VR-Navigator für Händlerentdeckung, Freitext-Kaufideen, Recherche, Warenkorb und Sparvorteile prüfen. Primärbelege/Nutzungsrechte, Zahlbetrag/bedingte Vorteile/mögliches und realisiertes Cashback trennen; Suchtreffer ist kein bestätigtes Angebot.
- [ ] V10 (P2; 39): verbleibende Spezialfunktionen aller Kandidaten einschließlich Pricecious (Vision/Prognose), Kydenius (Währung), Dataprice (Legacy-Konzepte), Noted/wishthis/Wilik/Munus (UX) und Price Scout (Warenkorb) bewerten. Kein Pflicht-KI-Dienst ohne Mehrwert.
- [ ] V11 (P0 vor Abschluss der zugehörigen Feature-Etappe, fortlaufend): jedes sinnvoll bewertete Feature verbindlich mit V-Referenz, Zielphase, Akzeptanztest, Review und Umsetzungsergebnis verknüpfen. Eigenlösung nur nach geprüfter Abdeckung als ausreichend, nur nach reproduzierbarem Vergleich als besser markieren. Zurückgestellte/verworfene Features mit Begründung und Wiederprüfbedingungen erhalten.

Prüfstandard: feste Version, Lizenz/Nutzungsrechte, statische Prüfung, reproduzierbare identische Testfälle und unabhängige Holdouts, zulässige Live-Abnahme separat. Fehlerraten, CPU/RAM/I/O/Netzwerk/Laufzeit, Wartbarkeit, Datenschutz und fachliche Invarianten messen. Keine fingierten Messwerte. Fehlende Testumgebung als Blocker führen; Pre-Push-Regeln gelten unverändert.

## Produktfokus und nächste Freigabe (P0)

Stand Etappe 29.3c.2 (PR-Offline 46192708749 und Proxy 46192708755 erfolgreich; 327 Python + 5 Node je Matrixlauf; Stabilisierung des sporadischen Push-Testfehlers vor weiterer Entwicklung): nächster arbeitsfähiger Meilenstein ist die manuelle Kaufzentrale auf einer abgesicherten lokalen Testkopie. Import-Grundpfad (inkl. Browserexport/Journal) vorhanden; reversible Herkunftsbelege und protokollierte Web-Archivaktionen umgesetzt; GUI-Vollsicherung/Restore in neue Datei als Prototyp umgesetzt; getrennte JSON-Datenpakete mit Restore in separate Kopie als Prototyp umgesetzt; Kategorien/Tags/Kaufprojekte mit Filtern und Gruppenübersicht umgesetzt; nächste Reihenfolge: Zwischenreview und lokale Installations-/Sicherungsabnahme, Sammelverbindungstest/Protokoll; echte Portalproben und Abgleichqueue parallel, danach automatisierte Preise und Deal-/Sparvorteile. Keine produktive Freigabe vor realer Abnahme. Bestehende Detailaufgaben unten bleiben maßgeblich; erledigte Teilschritte von offenen Resten trennen.

Aktualisierte Freigabereihenfolge (verbindliche Priorisierung; Einzelaufgaben in den ursprünglichen Abschnitten und R-Befunden unten):
1. P0/P1: Etappen 27–28.3 abgegrenzte Revisions-/Integritäts-/Korrekturgrenzen, Web-Modularisierung, Navigation, Detailpagination und kontrollierte Listen-/Planungsmessungen CI-bestätigt. Offline-Performancephase abgeschlossen (96/96 Parität); Zielhardware- und Browserabnahme offen. 29.1a/b.1 isolierter Compose-Stack und versionierter Image-Export/Reload CI-bestätigt. Keine unbefristete Vorab-Optimierung.
2. P0: 29.2 persistente Pfade, externe validierte Sicherung; 29.3 abgesicherter Ingress; 29.4 Update/Rollback, Migration, Shutdown/Readiness; 29.5 monatliche Restore-Prüfung; 29.6/30 Portainer-Installation und reale Abnahme auf Zielsystem. 29.1b.2 Image-Sicherheits-/Distributionspflege parallel, kein ungeprüftes Registry-Publishing. R03/R05/R07/R08/R18 und vollständigen Review querschnittlich fortführen.
3. P0: reale Geizhals-/Idealo-/Amazon-Exporte, Import-/Identitätskonflikte und reversible Zusammenführung (A); unabhängiger Holdout und zulässige Quellenproben parallel. Erst lokale manuelle Testfreigabe ohne Live-Adapter, wenn Sicherheits-/Restore-/UI-Gates erfüllt sind.
4. P0: Quellenverwaltung, Sammelverbindungstest, persistente Abgleichqueue, Pause/Resume/Cooldown/Protokoll und zulässige Preisadapter (D); getrennte echte Abgleichsdaten.
5. P0/P1: Preisregeln, Verläufe, Preisbewertung, Preiswecker (E); kein verifizierter Bestpreis ohne Belege.
6. P1: Google Shopping als Händlerentdeckung, mydealz als Deal-Hinweis, Cashback Optimizer (cashback-optimizer.de und GitLab-Pages-Alias), TopCashback/Shoop, offizielle Gutscheine; PAYBACK/Corporate Benefits optional, CHECK24 nachrangig (F). Preis-/Bedingungsmodell früh, tatsächliche Adapter erst bei Freigabe.
7. P1/P2: generische Recherche-/Produktdetails, lokale Bilder, Tooltips, responsive Komfortfunktionen (G); keine kategoriespezifische Pflichtrecherche und keine erzwungenen Diagramme.
8. P0: gestufte reale Freigaben H, nachgewiesene Import-/Preis-/Matchingqualität, Ressourcen-, Sicherheits- und Update-/Restore-Nachweise. Kein Merge/Release ohne Zustimmung.

Primärziel: persönliche Zentrale für alle Kaufvorhaben, nicht ein universeller Produktkatalog. Erfolg bedeutet, dass der Nutzer verstreute Listen zusammenführt, den Bestand schnell sichtet, priorisiert, überholte Pläne verwirft oder archiviert und relevante Anschaffungen samt Preis und Herkunft wiederfindet. Technische Produktdetails sind optional und keine Freigabevoraussetzung.

- [x] Eingangsbereich Zu erledigen für ungesichtete Vorhaben, Linkimport ohne Pflicht zur Produktpflege und klickbare Herkunftslinks (Prototyp). Offene Konflikt-/Duplikataufgaben und reale Portalabnahme siehe A.
- [x] Kaufvorhaben als zentrale Einheit, mehrere Links/Alternativen, optionale Produktpflege, Kategorien/Projekte, Kaufabsicht/Priorität/Zielpreis/Notizen, keine doppelte Planung von Alternativen. Detailpagination und R19-Kernkorrekturen CI-bestätigt; weitere Detailhistorien/Browserabnahme (R11) und Identitätskorrekturen (A) offen.
- [x] Lebenszyklus-Prototyp getrennt von Kaufabsicht/Recherche und Archivflag: aktiv, zurückgestellt, erledigt, verworfen, reaktivieren; Entscheidung mit Zeitpunkt protokolliert. Priorität und persönliche Sichtung gespeichert; Bestandsdaten bleiben erhalten.
- [x] Web-Archivcheckbox durch explizite protokollierte Lebenszyklusaktionen ersetzt; normale Bearbeitung erhält Archivstatus. Alter eigenständiger CLI-Pfad nicht umgestellt.
- [x] Wiedervorlage mit Audit und Fälligkeitsansicht (C2a).
- [ ] Optionaler Entscheidungsgrund und Undo von Lebenszyklusentscheidungen.
- [x] Zu-erledigen-Ansicht für ungesichtete und >180 Tage nicht persönlich geprüfte aktive Vorhaben; Einzel-/Massenentscheidungen (max. 50 explizit ausgewählte, atomar, Revisionsschutz).
- [x] Einstellbare Sichtungsfrist, Wiedervorlage, Filter, Gruppierung und Vorschau der Massenorganisation; keine automatische Löschung.
- [ ] Vorschau/Undo bei Lebenszyklus-Massenentscheidungen prüfen.
- [x] Identischer URL-Wiederimport reaktiviert verworfene/archivierte/erledigte Wünsche nicht; bestehende Zuordnung bleibt.
- [ ] Stabile quellenspezifische Identität, mehrere Herkunftsbelege, produktbezogene Konflikte, reversibles Zusammenführen und explizite endgültige Löschung.

- [x] Kompakte Vorhabentabelle mit sortierbaren Titel-, Kaufabsicht-, Status-, Prioritäts-, Preis-, Zielpreis- und Sichtungsspalten, unbekannt zuletzt, Sortierung vor Pagination; einklappbare Zeilen/Filter, klickbare Quellenlinks. Jetzt schließt nichtaktive Vorhaben aus.
- [x] Gruppierung, Spaltenwahl, gespeicherte Ansichten und explizite Standard-Klappzustände (C2c).
- [ ] Reale UI-Abnahme, Komfort der Klappzustände, Bilder, gemeinsame aktive Abgleichzuordnungen und weitere Filter absichern.
- [ ] Erste alltagstaugliche Version erst nach Backup-/Migrationssicherheit und Bedien-/Importtests. Automatische Preise, Quellenprüfung und Importe parallel weiterführen; keine Produktdetail-Vollständigkeit verlangen.

## Aktueller Arbeitsplan ab Etappe 29.2 (28.11.2026)

Die nachstehenden Etappen konkretisieren die Freigabereihenfolge; die ursprünglichen Anforderungen und R-Befunde bleiben erhalten. CI-Bestätigung ist keine praktische Freigabe.

| Etappe | Schwerpunkt | Status / Gate |
|---|---|---|
| 26 | Senior-Review, HTTP-/SQL-Grundstabilisierung | abgegrenzte Korrekturen CI-bestätigt |
| 27.1–27.8b | Revisionen, Quellenkonflikte, Kauf-/Preis-/Angebots-/Varianten-Audits | Kernpfade CI-bestätigt; Restbefunde R16/R19 unten |
| 27.9a | private DB-/Sidecar-/Snapshot-Dateipfade | CI-bestätigt; reale Installation offen |
| 27.9b | R15/R21/R24–R27: Schreib-/Export-/Restore-Validierung, Altbestände, Grenzwerte | b.1–b.3 einschließlich ergänzender ID-/Revisionsgrenzen Kauf/Planung/Wiedervorlage CI-bestätigt. Rest: fachliche Invarianten, Backup-/Schema-Parität, Uhrsprünge, verbleibende indirekte Pfade und Ressourcenmessung |
| 27.9c | R17/R19/R06/R28–R37: Schema-/Restore-Invarianten, veraltete Formulare nach Variantenstatuswechsel, Transaktionen und Fehlerfälle | c.1–c.7 und read-only Erkennung temporärer Sicherungsnamen nach Fixture-Korrektur CI-bestätigt. Rest: echte historische Bestände, Schema-/Restore-Fachinvarianten, tatsächlicher Prozessabbruch/Datenträgerfehler und Ressourcenmessung |
| 28.1 | R03: modulare Webgrenzen | CI-bestätigt; gezielter Architekturreview, vollständiges Dateireview offen |
| 28.2a–b.3 | R05/R11: Baseline, Preisverläufe, Varianten-/Angebotspagination | CI-bestätigt; 3 Messreihen in docs/performance; dichtes Detail 326→65 SQL, 384941→73020 Bytes |
| 28.2b.4 | Rücksprung nach Anlage/Preisbeobachtung, offene Detailgrenzen | CI 46174403566 und Benchmark bestätigt; reale Browserprüfung und weitere Detailhistorien offen |
| 28.3 | R05: Listen-/Sortier-/Gruppierungsabfragen, Planung/Budgets | Offline-Phase abgeschlossen; 96/96 Parität, finale Messung 46180624829; Zielsystem-/Browserabnahme offen |
| 29 | R06/R17/R20: Docker/Portainer auf Zielsystem, Update/Rollback, externe Sicherung, monatlicher automatisierter Restore-Test | 29.1a CI-bestätigt, 29.1b.1 Image-Export/Reload CI-bestätigt; sichere Browserfreigabe und Zielsystem-Abnahme offen |
| 30 | R08: reale lokale UI-/UX-/Ressourcenabnahme, erste manuelle lokale Testversion | Freigabegate; keine produktive Freigabe allein aus CI |
| 31–32 | A/R10/R14/R16: reale Portalexporte, Identität, GTIN-Konflikte, reversible Zuordnung/Zusammenführung | offen; zulässige unabhängige Proben parallel |
| 33–35 | D/E: Quellenverwaltung, persistente Queue, zulässige Adapter, Preisverläufe/-regeln/-wecker | offen |
| 36–38 | F: Google Shopping/mydealz, Cashback/Gutscheine, quellenübergreifende Bestpreisvalidierung | offen; belegte Bedingungen, keine Pflichtabos |
| 39 | G/H: optionale Recherche-/Komfortfunktionen, gestufte Gesamtabnahme | offen |

R07/R18 und der vollständige unabhängige Senior-Review bleiben querschnittlich. Keine zusätzliche Aufgabenliste; Details in den folgenden Abschnitten.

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
- [x] Extraktor v2 in separate Review-Pipeline integrieren (6 Tests): Kandidaten-/Snapshot-/Versionsbindung, Ablehnung erkannter Bedingungen, GTIN- und Verkäuferkonflikte.
- [ ] v2 unabhängig prüfen; komplexes Microdata, doppelte JSON-Schlüssel, formatübergreifende Widersprüche, gemeinsame Referenzen und weitere Bedingungen absichern. Keine automatische Bestätigung.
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
- [x] Experimentelle Migration 1→2, Kaufwünsche bearbeiten/archivieren/wiederherstellen, Revisionsschutz, mehrere Varianten pro Modell (8 Tests).
- [x] Experimentelle lokale Weboberfläche: Wunschliste, Suche, Absichtsfilter, Pagination, Anlegen/Bearbeiten, Archivieren/Wiederherstellen.
- [ ] Vollständige CRUD/API und Variantenpflege in UI, konsistente Detailabfragen bei Parallelzugriff, Migration mit Backup/Rollback- und Mehrprozessprüfung, Angebote/Beobachtungen; Prototyp noch nicht produktiv.
- [x] Experimentelle Händler-, Angebots- und manuelle Preisbeobachtungstabellen mit separater Komponenten-Schemaversion; Angebot eindeutig je Variante/Händler/URL/Zustand.
- [ ] Vollständiges Datenmodell: Kaufprojekt, weitere Kennungen, Quellen, Abrufversuche, Preisregeln, Recherche, Kauf; neue Schemaänderungen zentral migrieren und Backup-/Rollback-Tests ergänzen.
- [ ] Lokale persistente Datenhaltung, Migrationen, API, responsive deutsche Oberfläche.
- [ ] Installation Linux/Docker, Sicherheitsmodell, Backups, Tests und Releases.
- [x] Navigation Jetzt, Wunschliste, Archiv und Einlesen in der lokalen Webvorschau.
- [x] Einstellungen mit Quellenregister und Einzelverbindungstests (Prototyp).
- [ ] Weitere Reiter Recherche, Preise und globale Suche; Kaufplanung, Kostenübersicht, Budgets und Kaufhistorie bereits als Prototyp vorhanden.
- [x] SQLite-Backup und Wiederherstellung in neue Dateien (SQLite Backup API, Integritäts-/Fremdschlüsselprüfung, WAL-Test, kein Überschreiben).
- [x] Zentraler Web-Schema-Migrationspfad (Basis-, Import-, Preis-, Lebenszyklus- und Quellenkomponenten in einer Transaktion), automatische Vorab-Sicherung; synthetische v1/v2-, WAL-, Rollback- und Konkurrenztests ergänzt.
- [ ] Vollständige Migrationsabnahme mit realen bereinigten Beständen, getrennten Prozessen, Update-/Restore-Bedienung; produktive Freigabe erst danach.

## 0.3 – Wunschlisten und Import (P0)
- [x] Kaufabsicht und Recherchestatus unabhängig sowie Kaufideen ohne Produkt im SQLite-Prototyp.
- [x] Deutschsprachige Browserformulare für Kaufabsicht, Recherche, Zielpreis und Notizen.
- [x] Priorität und Zurückstellen im Lebenszyklus-Prototyp.
- [x] Kaufmenge, Dringlichkeit und Kaufzeitpunkt (C3a).
- [ ] Getrennte Abgleichspausierung.
- [x] Kategorien, Tags, Kaufprojekte und Notizen, Einzelzuordnung, Filter und Gruppenübersicht (Prototyp).
- [x] Massenorganisation mit Vorschau, gespeicherte Ansichten und explizite Standard-Klappzustände (C2b/c).
- [ ] Geizhals, Idealo, Amazon, Preiswecker soweit zugänglich; Browserimport für private Listen ohne serverseitige Passwortspeicherung.
- [x] Offline-URL- und CSV-Textimport mit Vorschau, Bestätigung, Quelllabel, exakter URL-Deduplikation und Schutz bestehender manueller Felder.
- [x] Mehrere Herkunftslabels je URL und Vorhaben, explizite Verknüpfung vorhandener/neuer Links, Mehrdeutigkeit bei mehreren Zuordnungen; kein automatisches Merge oder Reaktivieren.
- [x] Lokaler Dateiupload, TXT/CSV/JSON und Netscape-Lesezeichen (begrenzte Vorschau), Duplikat-/Ablehnungszähler.
- [x] Große Listen bis 2.000 Einträge, Einzel-/Seitenbestätigung, Browserexport und persistentes Importjournal (Prototyp).
- [ ] XLSX, Lesezeichen-Ordnerprovenienz, dauerhaft indizierte quellenspezifische Identifikatoren, Massenkorrektur von Zuordnungen und produktbezogene Deduplikation; einzelne Herkunftsbelege mit Audit reversibel.
- [ ] Variantenabgleich über GTIN/EAN/MPN/ASIN; unklare Zuordnungen prüfen, reversible Zusammenführung.

## 0.4 – Preise und Jetzt-Ansicht (P0)
- [ ] Quellenspezifische und generische Adapter, strukturierte Daten zuerst; Browser optional.
- [ ] Persistente Warteschlange, Zeitplan, begrenzte Parallelität, Cool-down, letzte erfolgreiche Beobachtung getrennt vom letzten Versuch.
- [x] Manueller EUR-Bestpreis je Variante aus jüngster Beobachtung (höchstens 24 h), Neuware, verfügbar, Versand bekannt, keine Bedingungen; getrennt von Live-Validierung.
- [ ] Automatisch verifizierter Bestpreis, Zustandsklassen, Währungen, bedingte Rabatte und Quellenbelege.
- [x] Manuelle Preishistorie je Angebot (bei Bedarf auf eigener paginierter Seite, 50 pro Seite), historisches Gesamttief und aktueller Bestpreis unabhängig von Pagination je Variante für vergleichbare EUR-Neuware.
- [ ] Zeitraum-Tiefs (30/90/365 Tage), Median, Datenabdeckung, Diagramme, Angebotsrhythmus; paginierter manueller Verlauf bereits umgesetzt.
- [ ] Wunsch-, Sofortkauf- und Maximalpreis, erklärbares Preisurteil, optionale Preiswecker.

## 0.5 – Preisbewertung und Jetzt-Ansicht (P0)
- [ ] Preis bei Aufnahme, letzter Preis, aktuelle und historische Tiefstpreise, Zeitraum/Abdeckung und Preisveränderungen anzeigen.
- [ ] Regulären und persönlich erreichbaren Gesamtpreis trennen; Versand, Gutschein, Mitgliedschaft, Cashback und Bedingungen separat behandeln.
- [ ] Preisurteile aus Preisgüte, Kaufabsicht und Recherchefortschritt erklären; keine automatische Kaufabwicklung.
- [x] Zentraler Jetzt-Reiter: manuelle Zielpreisangebote pro Variante, Kaufabsichtsfilter, Pagination, archivierte Wünsche und nicht vergleichbare/veraltete Beobachtungen ausschließen.
- [ ] Neue Tiefstpreise, Verfügbarkeit und Preissturz filtern; zusätzliche Preisregeln, optionale und deduplizierte Alarme.

## 0.6 – Händlersuche (P1)
- [x] P1 Google Shopping und mydealz: nutzerinitiierte Suchlinks anhand Vorhabentitel.
- [ ] P1 Google Shopping: präzisere Suchlinks per EAN/MPN/Modell, manuelle Übernahme gefundener Händlerangebote; optional Drittanbieter-API nur nach Rechte-, Datenschutz-, Kosten- und Qualitätsprüfung, hartes Abrufbudget ohne automatische kostenpflichtige Verlängerung. Merchant API nicht als allgemeine Verbraucher-Such-API einplanen. Google-Preiswecker nur bei tatsächlich verfügbarer regionaler Funktion und zulässigem Export.
- [ ] P1 mydealz-Integration: zulässige RSS-/Alarm- oder Exportwege praktisch prüfen, alternativ manuell Deal-URLs übernehmen. Deal-ID, Titel, Händler, Preis/Versand, Vergleichspreis, Zeit, Laufzeit, Temperatur, gesponsert/abgelaufen und Bedingungen soweit vorhanden erhalten. Relevante Deals zu aktiven Vorhaben vorschlagen, auch als alternative Produkte; keine automatische Anlage neuer Wünsche. Treffer per EAN/MPN/exaktem Modell bevorzugen, Ähnlichkeit nur Vorschlag; Dealpreis/Community-Temperatur kein verifizierter Preis bzw. Qualitätsurteil. Primärbeleg vor Bestpreisberechnung. Private Alarm-Feed-Adressen schützen; keine Fremdfeeds mit privaten Tokens verwenden.
- [ ] P1/P2 Corporate Benefits: optionaler lokaler persönlicher Vorteilsdatensatz je Händler/Angebot mit Gültigkeit, Bedingungen und privater Herkunft; zunächst Handeingabe, autorisierten Export/Import nur nach Prüfung der konkreten Teilnahmebedingungen. Keine Weitergabe vertraulicher Codes, keine automatisierte Anmeldung oder Pflichtkonto.
- [ ] P2 CHECK24 Elektronik & Haushalt: ergänzender manueller Suchlink und spätere Stichprobe auf zusätzliche Händler/Preisabdeckung; keine Tarif-/Versicherungs-/Reiseintegration im Produktkern. Adapter nur bei nachgewiesenem Mehrwert und zulässigem Zugriff.

- [ ] Weitere Bezugsquellen über Produktkennungen suchen; Treffer validieren.
- [ ] Historische Daten importieren, Händlerfilter und mydealz als Hinweisquelle.
- [ ] P0 Preis-/Quellenmodell: Sparvorteile getrennt vom Angebot modellieren (Händler, ggf. Produkt/Kategorie, Quelle, Beleg, Gültigkeit, Abrufzeit, Teilnahme, Berechnungsbasis netto/brutto, Grenzen, Kombinierbarkeit, Verifizierungsstatus). Regulären Zahlbetrag, bedingten Zahlbetrag und effektiven Betrag nach möglichen/realisierten Rückvergütungen getrennt halten; Preisverlauf und Zielpreis nicht mit unsicherem Cashback verfälschen.
- [ ] P1 Quellenprüfung und Anbindung priorisiert: TopCashback, Shoop, offizielle Händler-/Herstelleraktionen; PAYBACK optional, danach iGraal/ShopBack und weitere zulässige Quellen. Cashback Optimizer als besonders relevante Vorlage und mögliche sekundäre Hinweisquelle prüfen (API/Lizenz/Zugriffsbedingungen offen); kein ungeprüfter Datenimport.
- [ ] P1 Gutschein-Positivliste: offizielle Händler/Hersteller und Anbieterbelege; Community-/Aggregator-Hinweise nur nach belegter Prüfung. Keine Gutschein-Spam-/Clickbait-Seiten, keine abgelaufenen oder unbelegten Codes in der Preisberechnung. Ablauf und Datenalter, Mindestbestellwert, Neukunden, Produkte, Zahlungsmittel, Deckel und Ausschlüsse prüfen.
- [ ] P1 Persönliche Sparoptimierung: aktivierbare Portale/Programme, PAYBACK-Coupons, ggf. Wertgutscheine, Mitarbeiter-/Mitgliedervorteile und Kartenangebote. Nur ausdrücklich kompatible Kombinationen berechnen, keine doppelte Vergütung; unklare Bedingungen sichtbar, keine automatischen Käufe, Kontoanmeldungen oder Tracking-Links.
- [ ] P1 Kompakte Sparhinweise am Angebot, einklappbarer Vergleich samt Rechenweg und Primärquellenlinks; optionale Überwachung erhöhter Raten für aktive Vorhaben, gemeinsame Abgleichsgrenzen. Tests für netto/brutto, Rundung, feste/variable Raten, bis-zu, Punkte, Deckel, Gutschein-Ausschlüsse, fehlende Belege, Ablauf, Doppelzählung, Storno und Teilzahlung. Keine Freigabesperre für Grundanwendung wegen fehlender Cashback-Adapter.

## 0.7 – Recherche und Alternativen (P1/P2)
- [ ] P0: einfache Alternativen, Notizen, klickbare Quellen-/Testlinks und offene Recherchefragen direkt am Vorhaben.
- [ ] P1: Bei regulären Abrufen vorhandene zusätzliche Produktmetadaten generisch mit erfassen (Eigenschaften, Beschreibungen, Bewertungen, Testlinks), mit Herkunft, Einheiten, Variante und Aktualität; Aufwand/Speicher/Rechte begrenzen. Zusatzdaten in einklappbaren Details, Tooltips oder Hover-Karten statt in Pflichtspalten der Vorhabenübersicht. Keine Pflichtadapter je Produktkategorie.
- [ ] P2: optionale gewichtete Vergleichskriterien, ausführliche Tests und Spezialrecherche; nur vorhandene belegte Daten nutzen.
- [ ] Optionale Netzdiagramme (P2) ausschließlich bei geeigneten, vergleichbaren, ausreichend belegten und transparent normalisierten Kriterien, insbesondere aus gezielter Recherche; fehlende Werte nicht als null oder Schätzung ausgeben. Ohne geeignete Daten Tabellen/Balken oder keine Bewertung. Kein Pflichtbestandteil von Hover-Karten und kein Blocker für die Grundanwendung.
- [ ] P2: Rechercheaufträge mit Quellen, strukturiertem Import und Vorschau; KI optional.

## 0.8 – Planung (P0/P1)
- [x] P0: Kaufprojekte als freie Zuordnung und Priorität.
- [x] P0: Zeitpunkte, Mengen und Budgetüberblick ohne Doppelzählung (C3).
- [ ] P1: Abhängigkeiten und erweiterte Planung.
- [x] Kaufhistorie, tatsächliche Nettokosten, Restmengen, Budgets und Archiv (C3).
- [ ] Alternativen nach Kauf gezielt pausieren; keine automatische Lebenszyklusentscheidung.

## Projektübergreifende Betriebs- und Oberflächenstandards (P0)

- [x] Verbindlichen UI/UX-Zielentwurf in docs/OBERFLAECHE.md dokumentieren (keine Implementierung).
- [ ] Kompakte Vorhabentabelle als Standard, sinnvolle Spalten sortierbar (global vor Pagination, stabil, unbekannt zuletzt), optionale Spalten, responsive Listen-/Kartenansicht, filterbare Gruppen, sichtbare aktive Filter und gespeicherte Ansichten.
- [ ] Sinnvolle Bereiche, Gruppen, Zeilen, Filter, Diagramme, Einstellungen und Protokolle einklappbar; alle auf/zu mit Limits, Klappzustände je Ansicht merken, Details bedarfsgerecht laden. Primäraktionen und wichtige Zustände sichtbar lassen.
- [ ] UI-Abnahme nach docs/OBERFLAECHE.md: Desktop 1366×768 und 1920×1080, Mobil, Hell/Dunkel, Tastatur, sortierte Pagination, Klappzustände, Massenaktionen, keine unbeabsichtigten Zeilenaktionen und Performance.

- [ ] Einstellungen mit einklappbaren Bereichen für Status, Abgleich, Quellen, Verbindungstest, Sicherung, Abgleichsdaten, Speicherplatz/Bilder und Protokoll; keine separate Gesundheitsseite.
- [ ] Verbindungstest pro Quelle und für alle aktiven Quellen, auch geplante Quellen separat als solche markieren. HTTP/DNS/TLS, Dauer, Erreichbarkeit, tatsächliche Extraktionsqualität, Währung, Varianten-/Listenunterstützung, Sperre/Ruhezeit getrennt ausweisen; nur kleine zulässige Stichproben. Fortschritt bei Reiterwechsel erhalten; Protokoll kopierbar und datenschutzbereinigt herunterladbar; Test überschreibt keine Nutzdaten und umgeht keine Cool-downs.
- [ ] Manueller Abgleich global, je Quelle, Wunsch/Variante und Angebot; gemeinsame persistente Warteschlange für manuelle/automatische Läufe, kein paralleler Doppellauf, respektierte Sperren, begrenzte Parallelität, Fortschritt, Pause/Abbruch/Wiederaufnahme, letzter Versuch/Erfolg, Zeitplan und kopierbares/downloadbares Protokoll.
- [x] GUI: persönliche Sicherung als versioniertes JSON herunterladen, prüfen und in separate DB wiederherstellen (bestehende persönliche Tabellen einschließlich manueller Preise und Journale).
- [ ] Persönliches Paket mit künftigen Einstellungen, Käufen, Recherche, Regeln erweitern; aktive Zusammenführung mit Konfliktstrategie und Vorab-Backup nach Abnahme.
- [x] GUI: getrenntes JSON-Paket für abgeschlossene Quellenprüfungen; Vorschau und Ergänzung fehlender Prüfungen in separater Kopie, persönliche Daten unverändert.
- [ ] Automatisch abgerufene Produkt-/Angebotsdaten, externe Historie, bereinigtes Protokoll und optionale Bilder ergänzen; stabile Identifikatoren, Konflikte und veraltete Daten kennzeichnen, fehlende Entitäten nicht blind löschen.
- [ ] Vollständiges lokales Wiederherstellungspaket optional mit beiden Datenbereichen und Bildcache; keine Zugangsdaten/Cookies im normalen Export. Exporte als privat kennzeichnen (auch Abgleichsdaten können Wünsche verraten); Download-/Upload-Grenzen, keine Archivpfad-Traversierung, keine untrusted SQLite als aktive DB, Integrität, Rückrollbarkeit und monatlichen Restore-Test prüfen.
- [ ] Produktbilder pro Produktvariante: zulässige Hersteller-/Shop-/Vergleichsportal-Metadaten, JSON-LD/OpenGraph, Quellenbeleg, lokale Miniaturen/Cache, Platzhalter, manuelle Korrektur, getrennte Bildaktualisierung und Speicherbereinigung. Keine fremden Bild-Requests im Browser standardmäßig, keine privaten Bilder in Git, keine SVG/HTML-Ausführung; SSRF-/Redirect-/Größen-/Dekodierlimits, Rechte und Zuordnung prüfen. Anzeige abschaltbar.
- [ ] Konsistente semantische Farben nach eShop-Kompass/VR-Navigator: Gold ausschließlich belegter Bestpreis (Geltungsbereich sichtbar), Grün positiv/erreicht, Blau Rabatt, Violett prüfen/Recherche/unsicher/veraltet, Rot negativ/teurer/Fehler, Grau neutral/unbekannt; optional orange für laufende Vorgänge/Wartezeit nur bei eindeutiger Bedeutung. Text/Icon zusätzlich, Kontrast in Hell/Dunkel, keine Farbinformation allein; Legende „?“.
- [ ] Farbregeln für Preisänderung, Zielpreis, Historie, Datenalter, Kaufabsicht und Recherchestatus, Verfügbarkeit, Variantenkonflikt, Händler-/Quellenstatus, Bewertung, Importvorschau und Budget; keine Farbe als pauschales Qualitätsurteil bei fehlender Evidenz. Hell/Dunkel/System und kompaktes Tabellenlayout prüfen.

- [ ] Einheitliches Tooltip-/Hover-Karten-System nach Vorbild von Pokédex und VR-Navigator: kurze Begriff-/Symbolerklärung, erweiterte Rechenweg-/Quellen-Tooltips, reichhaltige Produkt-/Varianten-/Händler-/Preis-/Recherchekarten mit lokalem Bild, Kennungen, Preisverlauf, Eigenschaften, Datenalter und Quellen (nur belegte Daten).
- [ ] Semantische Farben und typografische Hierarchie auch in Tooltips/Karten; Hell/Dunkel/System, begrenzte Breite, adaptive Position, keine abgeschnittenen Karten, dezente Animation mit prefers-reduced-motion. Verzögert öffnen und beim Überfahren der Karte offen halten; keine flackernden Übergänge.
- [ ] Tastaturfokus und Escape, Touch-Alternative über expliziten Info-Knopf; interaktive Inhalte als Popover statt ARIA-Tooltip, keine wichtigen Informationen ausschließlich bei Hover. Kein Konflikt mit Links, Sortieren, Zeilenöffnung oder Scrollen. Keine Netzabrufe je Hover; lokale Daten, kleine Cache-/Detailabfragen, keine tausend versteckten DOM-Karten. HTML-Escaping und sichere Links.
- [ ] Tooltip-Inventar je Reiter: Gesamtpreis, Versand, Rabatt, Bestpreis-/Zeitraum, Zielpreis, Preisurteil und Rechenweg; Variantenidentität, Bewertung/Score, Herkunft/Frische, Verfügbarkeit, Quelle/Sperre, Abgleich, Importkonflikte, Budget, Recherche, Einstellungen und Legende. Fehlende Daten als unbekannt, keine erfundenen Werte. UI-Tests für Fokus/Touch/Escape, Position am Bildschirmrand, Kontrast, Inhalt und Performance.

## 0.9 – Komfort und Betrieb (P1)
- [ ] Browser-Erweiterung, PWA, optionale Benachrichtigungen.
- [x] Manueller GUI-Wiederherstellungstest mit gespeichertem Ergebnis und 30-Tage-Fälligkeitsstatus.
- [ ] Monatlicher automatisierter Wiederherstellungstest, unabhängige externe Sicherung.

## 1.0 – Stabilisierung (P0)
- [ ] Reale und synthetische Bestände, Migrationen, Ausfälle, Sicherheit, Langzeittests.
- [ ] Zielwerte: Import >=99%, Preisgenauigkeit >=98%, Präzision automatisch bestätigter Zuordnungen >=99% auf definiertem Testsatz; Abdeckung getrennt berichten.
- [ ] Tests bei 100/1000/5000/10000 Produkten; keine stillen Datenverluste.
- [ ] Dokumentation, Updateprozess und Wiederherstellung abnehmen.

## 1.x – Erweiterungen (P2)
- [ ] EU-Preise, Gebrauchtmarkt, Refurbished, Folgekosten, Nachfolger, Garantien, Rechnungen.
- [ ] Preisprognosen nur bei nachweislich ausreichender Datenbasis.

## Nächste konkrete Etappe
- [x] Lokale Webvorschau mit paginierter Wunschliste, Bearbeitung/Archiv und sechs HTTP-/Importtests erfolgreich im CI unter Python 3.12/3.13 (46087667697).
- [x] Importvorschau für CSV/URLs mit Provenienz und Schutz manueller Felder, exakte URL-Identität.
- [ ] Browser-E2E-/Mobiltests, echte Portaladapter und Variantenpflege.
- [ ] Web- und Datenbank-Prototyp zu installierbarer, sicherer Anwendung konsolidieren (inkl. Authentifizierung für LAN-Betrieb und realer Abnahme des zentralen Web-Migrationspfads).
- [x] Webformulare für neue Produktalternativen, Händlerangebote und manuelle Preisbeobachtungen, Zielpreisabstand in Variantendetails.
- [x] Angebot/Alternative revisionsgeschützt ausschließen, pausieren, wieder aufnehmen oder ersetzen; historische Fehlbeobachtungen reversibel korrigieren und protokollieren (R19). Explizite Verknüpfung bestehender Varianten/GTIN-Konflikte weiterhin Etappe 32.
- [x] Erste Jetzt-Ansicht und manuelles Backup/Restore-Werkzeug implementiert.
- [ ] Preisregel- und Abrufversuchsmodell, automatische Preisabfragen und künftige Migrationen über den zentralen Web-Schema-Einstieg.
- [x] Vorhaben-Lebenszyklus, Priorität, Schnellsichtung, erste Massenaktionen, klickbare Links und sortierbare Tabelle als Prototyp; versionierte additive Lebenszykluskomponente und Backup-Prüfung.
- [x] Etappe A1 (P0, experimentell): mehrere Links je Vorhaben, mehrere Herkunftslabels je URL, explizite gemeinsame Zuordnung, Konfliktvorschau und atomarer Revisionsschutz; additive Bestandsübernahme und erweiterte Backup-Prüfung. Acht neue Regressionstests in test_source_links.py, CI 46090702824 erfolgreich: 92 Tests je Python 3.12/3.13.
- [x] Etappe A2a (P0, experimentell): lokale UTF-8-Dateien TXT/CSV/JSON/Netscape-Lesezeichen (Firefox/Chromium), CSV Komma/Semikolon, Vorschau mit Anzahl abgewiesener Lesezeichen und Duplikate; bestehende atomare Zuordnung. Damals 100 Einträge und 100.000 Bytes; durch A2b erweitert. Acht neue Regressionstests; CI 46091563387 erfolgreich, 100 Tests je Python-Version.
- [x] P1-Teilschritt: direkte, nutzerinitiierte Google-Shopping-/mydealz-Suchlinks am Vorhaben; keine API oder automatische Abfrage.
- [x] Etappe A2b1 (P0, experimentell): lokale TXT/CSV/JSON/Lesezeichen bis 2.000 Einträge/1 MB, 100 Links je einzeln bestätigter/überspringbarer Vorschauseite, Abbruch des Restes, erneute Vorschau bei Revisionskonflikt. Explizite Einzelvorhaben-Zuordnung weiterhin bis 100.
- [x] Etappe A2b2 (P0, experimentell): ausgewählte lokale Geizhals-/Idealo-/Amazon-HTML-Links anhand enger Host-/Pfadmuster, relative Root-Links, Ausschluss anderer Portale/Navigations-/offensichtlicher Geheimnisparameter, aus Original-URL abgeleitete Kennung und Hinweis auf gleiche Kennung in unterschiedlichen URLs derselben Liste. Keine automatische Zusammenführung, kein Live- oder Kontozugriff. Neun neue Tests; CI 46092741896 erfolgreich: 127 Tests je Python-Version.
- [x] Etappe A2c1 (P0, experimentell): einzelne Importzeilen markieren, explizite Auswahl oder gesamte Seite bestätigen, nicht ausgewählte Zeilen zählen, Seiten-Replay und Revisionsschutz; sieben neue HTTP-Tests.
- [x] Etappe A2c2 (P0, experimentell): lokal kopierbares Bookmarklet für Geizhals/Idealo/Amazon, sichtbare Produktlinks aus markiertem Bereich oder nach Bestätigung der Seite als JSON-Datei exportieren; bekannte Trackingparameter entfernen, unbekannte Parameter/Fragmente ablehnen, Größenlimits, keine Netzabfrage oder Kontodatenübertragung. Fünf Node-Tests mit synthetischen DOM-Objekten; CI 46093150378 erfolgreich (134 Python + 5 Node je Matrixlauf). Echte Browser-/Portalabnahme offen.
- [x] Etappe A2d1 (P0, experimentell): persistentes Importjournal mit Wiederaufnahme nach Neustart, Status je Eintrag, Ergebnis-/Vorhabenbezug, atomarer Bestätigung und Fortschritt, explizitem Abbruch und Entfernen abgeschlossener Journale ohne Löschen von Vorhaben. Vier offene/30 gespeicherte Importe, je 2.000 Einträge; Web-Schema 2→3 mit Vorab-Sicherung. Neun Regressionstests; alte Journal-IDs bleiben auch nach Entfernung unverwendbar. CI 46093619655 erfolgreich: 143 Python + 5 Node je Matrixlauf.
- [x] Etappe A2d2a (P0, experimentell): einzelne Herkunftsbelege explizit entfernen/wiederherstellen mit Originalzeitpunkt, Audit, Revisionsschutz und gültigem Legacy-Anker; keine Vorhaben-/Preis-/Journal-Löschung. Web-Schema 3→4 mit Vorab-Sicherung, acht neue Tests. Web-Archivierung ausschließlich über Entscheidungsweg. CI 46094953744: 151 Python + 5 Node je Matrixlauf erfolgreich.
- [ ] Etappe A2d2b (P0): Massenkorrektur, reversible Zusammenführung, große direkte Zuordnung, XLSX, Ordnerprovenienz, dauerhaft indizierte quellenspezifische IDs, reale bereinigte Portalexporte und unabhängige Abdeckungsmessung.
- [x] Etappe A3a (P0, experimentell): festes Quellenregister (inkl. Cashback/Deals, Alias), einklappbare Einstellungen, manuell ausgelöste DNS/TLS-Diagnose für feste öffentliche Hosts und HTTP HEAD am Referenzhost, persistenter letzter Versuch/Verbindungserfolg, globale Laufbegrenzung/Ruhezeit, lokale Extraktionsprobe ohne Preisübernahme. Web-Schema 1→2 mit Vorab-Sicherung; neun synthetische Tests, CI 46092029988 erfolgreich: 118 Tests je Python-Version.
- [ ] Etappe A3b (P0): tatsächliche zulässige Listen-/Produktproben je Geizhals/Idealo/Amazon, HTTP-/Extraktionsadapter mit Quellenfreigabe; Test aller aktiven Quellen, Laufübersicht/Verlaufsprotokoll, Queue/Abgleich. TLS-Erfolg ist keine Adapterfreigabe.
- [x] Etappe B1 (P0, experimentell): einheitlicher transaktionaler Web-Schema-Einstieg mit zentralem Versionsmarker (Basis-v2 beibehalten), automatischer Vorab-Sicherung bei v1/v2-Beständen, Ablehnung unbekannter/unvollständiger Komponenten und restriktiven Rechten für neue DB/Sicherungen. Neun Regressionstests (inkl. WAL, konkurrierende Verbindungen, Fehler/Rollback); CI 46091668561 erfolgreich, 109 Tests je Python-Version.
- [x] Etappe B2a (P0, experimentell): vollständige lokale SQLite-Sicherung im privaten Ordner, Download, Wiederherstellen in neue Datei ohne Wechsel der aktiven DB, explizite Dateientfernung, manueller Restore-Test mit logischem Vergleich und 30-Tage-Status. 128 MiB/Datei, max. 30 Dateien, übergreifende Dateisperre, begrenzte Snapshot-Verarbeitung; elf Regressionstests ergänzt; wiederhergestellte Kopien nicht über GUI löschbar, Teststatus bei geänderter Sicherungsdatei ungültig. CI 46096338600: 162 Python + 5 Node je Matrixlauf erfolgreich.
- [x] Etappe B2b1 (P0, experimentell): getrennte versionierte JSON-Datenpakete, persönliche Daten inkl. manueller Preise/Importjournal/Audit, Abgleich derzeit abgeschlossene Quellenprüfungen; Download, Upload/Vorschau, ausdrücklicher Restore in separate Datei, persönliche Wiederherstellung in leere DB, Abgleich ergänzt nur fehlende Quellen in Kopie des aktuellen Bestands. Keine aktiven Daten überschreiben, keine SQL-/SQLite-Uploads, 4 MiB/70.000 Zeilen, Vorschau 10 Minuten und einmalig. Neun Tests; Konfliktquellen namentlich sichtbar und gegen tatsächliche Wiederherstellungskopie geprüft. CI 46097216005: 171 Python + 5 Node je Matrixlauf erfolgreich.
- [ ] Etappe B2b2 (P0): spätere echte Abgleichsdaten/Produktidentitäten in Paketformat aufnehmen, Konfliktvorschau je Entität und sichere aktive Zusammenführung erst nach Abnahme; automatische monatliche Restore-Prüfung, externe Sicherung, reale Mehrprozess-/Update-/Restore- und Browserabnahme. Keine Produktionsfreigabe ohne diese Abnahme.
- [x] Etappe C1 (P0, experimentell): frei anlegbare/umbenennbare Kategorien, Kaufprojekte und Tags; je Vorhaben eine Kategorie/ein Projekt und bis 20 Tags, revisionsgeschützte Einzelzuordnung mit Audit, Filter und kompakte Gruppenübersicht, Kategorie-/Projektsortierung vor Pagination. Web-Schema 4→5, persönliche JSON-Pakete v2 mit v1-Lesekompatibilität. Acht neue Tests; CI 46098030472 erfolgreich: 179 Python + 5 Node je Matrixlauf.
- [x] Etappe C2 (P0, automatisierte Abnahme): Wiedervorlage, Massenorganisationsvorschau, Gruppierung, Spaltenwahl, gespeicherte Ansichten und Standard-Klappzustände. Reale Abnahme siehe H. Planung/Budget in C3.
- [ ] Unabhängiger Matching-Testbestand, externe Adaptervergleichsmessungen und zulässige Live-Quellenproben parallel fortführen.

Jede Etappe aktualisiert diese Roadmap und dokumentiert Tests, offene Einschränkungen und übertragbare Erkenntnisse.

- [x] C2a: Wiedervorlage, Audit, Revisionsschutz, Fälligkeitsfilter und persönliche Sichtungsfrist; Web-Schema 6, persönliche Datenpakete v3. CI 46100256182 (190 Python + 5 Node je Matrixlauf).
- [x] C2b: revisionsgebundene Massenorganisation bis 50 explizite Vorhaben, gezielte Tagänderungen, einmalige Vorschau/Bestätigung und atomarer Rollback. CI 46100427983 (195 Python + 5 Node je Matrixlauf).
- [x] C2c.1: gruppierte Tabelle nach Kategorie/Projekt, gefilterte Gruppenzahlen, Sortierung vor Pagination, einklappbare Gruppen. CI 46100548736 (197 Python + 5 Node je Matrixlauf).
- [x] C2c.2a: individuelle Spaltenwahl mit Pflichtspalten und URL-Zustand. CI 46100604114 (198 Python + 5 Node je Matrixlauf).
- [x] C2c.2b: benannte gespeicherte Ansichten, Revision, Standard-Klappzustände, Schema 7 und Datenpakete v4. CI 46100902875 (204 Python + 5 Node je Matrixlauf); beide Joblogs geprüft.
- [ ] C2/C3 reale Browser-/Mobil-/Tastatur-/Ressourcenabnahme und produktive Freigabe bleiben offen. Native Klappvorgänge sind temporär, Standard-Link lädt neu und verliert Markierungen; spätere Komfortverbesserung prüfen.

- [x] C3a.1: Kaufplanung pro Vorhaben (Tag/Zeitraum, optionale Stückzahl, unabhängige Dringlichkeit, geschätzter Stückpreis), revisionsgeschützte Änderung, separate paginierte Planungsliste mit Zeitfilter und optional zurückgestellten Vorhaben. Schema 8, persönliche Pakete v5 (v1–v4 lesbar); fünf Tests, CI 46101135387 erfolgreich (209 Python + 5 Node je Matrixlauf).
- [x] C3b.1: Kostenübersichten Monat/Kategorie/Kaufprojekt, bekannte Teilsumme und unbekannte Kosten getrennt, mehrmonatige Zeiträume genau einmal in separater Gruppe, Filter nach Zeitraum/Kaufabsicht/Zurückstellung, exakte Ganzzahlsummen über alle Seiten. Drei neue Tests, CI 46101470900 erfolgreich (212 Python + 5 Node je Matrixlauf).
- [x] C3b.2: explizite persönliche Monats-/Kategorie-/Projektbudgets, Vergleich mit offenen Kosten und flexiblen Monatsbelastungen; Schema 9 und Paket v6; CI 46101921331 erfolgreich (217 Python + 5 Node je Matrixlauf).
- [x] C3b.3a/b: Kaufhistorie, Teilkäufe, realisiertes Cashback, historischer Schätzsnapshot, Storno/Wiederaufnahme, Web-UI, Schema 10 und Paket v7; CI 46102112230 erfolgreich (222 Python + 5 Node je Matrixlauf).
- [x] C3b.3c: Ist-Budgetvergleich und Restmengen ohne Doppelzählung, tatsächliche Kaufmonate, aktuelle organisatorische Zuordnung, nicht stornierte Kaufmengen über alle Monate, unbekannte Werte und flexible Restpläne getrennt. Drei neue Tests, CI 46103208989 erfolgreich (225 Python + 5 Node je Matrixlauf).
- [ ] C3 Abschluss: Zwischenreview (Funktionsumfang, UI/UX, Datenintegrität, Sicherheit, Ressourcen, Architektur und Dokumentation). Reale lokale Browser-/Mobil-/Tastatur-/Restore-/Update-Abnahme vor produktiver Freigabe. Danach B und A/D priorisieren.

## Etappe 26 – Stabilisierung nach manuellem Kaufmanager

Befundbasis: docs/ZWISCHENREVIEW.md (7d381b9). Keine produktive Abnahme.

- [x] R01/R02: aktuelles Schema ohne Writer-Lock öffnen, Migration nach erneuter Prüfung weiterhin transaktional; HTTP-Handlerlimit, GET-Feldlimit, vollständige Body-Länge, strikte Dekodierung. CI 46103682517 erfolgreich.
- [x] R04: Quellen-/Tag-Abfragen je sichtbarer Seite gebündelt (max. drei statt bis zu 150); korrigierte Fixture CI 46104164771 erfolgreich. Laufzeitbenchmark offen (R05).
- [ ] R03/R05: Web-UI schrittweise modularisieren, Restmengen-/Budgetabfragen messen und belegte Engpässe verbessern.
- [ ] R06/R08: Migrationsgrenzen, Installation, Update/Rollback, monatliche Restore-Prüfung, externe Sicherung und reale Browser-/Mobil-/Tastatur-/Ressourcenabnahme.
- [ ] R07: README und langfristige Dokumentation konsolidieren, Testbelege erhalten.
- [x] R09: atomare Vorhabenrevision bei Kaufkorrektur (77598e6), CI 46104952558 bestätigt. Audit und Ersatzketten inzwischen unter R19 CI-bestätigt.
- [ ] R10: zulässige reale Portalexporte und getrennte Adapter-Holdouts, Abgleichqueue; keine Freigabe ohne Nachweis.

## Ergänzung Senior-Review (Basis 1da9968)
- [x] R12 (P0): korrigierter Fremdschlüssel-Test und Negativtests, CI 46104164771 erfolgreich.
- [x] R13 (P0): Legacy-CLI weist Web-Datenbanken ab, CI 46104164771 erfolgreich. Weitere Mutationsgrenzen siehe R15/R17.
- [ ] R14 (P0 vor Live-Preisen): doppelte JSON-LD-Schlüssel und nichtfinite Zahlen ablehnen; v2.2 implementiert, CI 46104164771 erfolgreich. Widersprüche zwischen Formaten, gemeinsam referenzierte Offers, Verkäufer/Varianten/Mengen und unabhängige Holdouts weiter prüfen.
- [ ] R15 (P1): übergroße SQLite-IDs liefern HTTP 400 statt Verbindungsabbruch; implementiert, CI 46104164771 erfolgreich. Eingabe-/Paketvalidierung und Snapshot-Konsistenz systematisch prüfen.
- [ ] R11 (P1): Varianten-/Angebotsdetail je 10 und Preisverlauf je 50 paginiert, volle Best-/Tiefstpreise, 28.2b.3 CI und Messung bestätigt. Rücksprung 28.2b.4 CI 46174403566 bestätigt. Rest: weitere Detailhistorien/Browserabnahme, 10+-Angebote-Lasttest und gezielter Sprung zum neuen Eintrag.
- [ ] R16 (P1): exakte URL mit ungelöstem Entfernungsbeleg als Konflikt in Vorschau und Journal überspringen; explizite Zuordnung/Wiederherstellung weiterhin möglich. Implementiert (77598e6), CI 46104952558 bestätigt. Geänderte URL mit gleicher unbestätigter Portal-Kennung (Geizhals/Idealo/Amazon) bei ungelöster Entfernung oder inaktivem Vorhaben: Konflikt in Vorschau, Journal und Revisionsabgleich implementiert (aa59d23), CI 46106207945 und 46106250193 bestätigt. Andere aktive Varianten werden nicht automatisch zusammengeführt. Reale Portalproben, skalierbare Kennungsindizes und weitergehende Identitäts-/Konflikthistorie verbleiben Etappe 31/32; keine allgemeine Identitätsgarantie.
- [ ] R17 (P1): private SQLite-Dateien und Sidecars (0600, Eigentümer, reguläre Datei, keine Hard-/Symlinks), unmittelbares Elternverzeichnis (Eigentümer, nicht gruppen-/weltbeschreibbar), Web-/Legacy-Öffnen und Snapshot-Quelle/Ziel prüfen (33ab215, Testfixture 67cdc7a); Bestandsrechte nicht automatisch ändern. Erste CI 46159224068 rot wegen fremder Testdatei 0644; korrigierte CI 46159272215 und 46159323335 erfolgreich. Weiter offen: Schema-/Paket-Invarianten, Wiederherstellungsgrenzen und praktische Installation/Abnahme; keine automatische Löschung von Sicherungen.
- [ ] R18 (P1): CI-Fail-fast diagnostisch verbessern, einheitlicher Test-Runner/Discovery, explizite Node-Version, Actions-Versionen und Abhängigkeiten prüfen, Syntaxprüfung und Browser-E2E; unabhängige Holdouts statt nur eigener Fixtures. 
- [ ] R19 (P1): Kaufkorrektur-Audit für Cashback und Storno/Wiederaufnahme, revisionsgebunden und atomar, mit vorher/nachher-Werten, Zeitstempel, paginierter Anzeige und Sicherungs-/Paketprüfung implementiert (b9d29f1), Schema 11/Paket 8; CI 46106767936 und 46106832972 bestätigt. Ältere Korrekturen ohne Belege bleiben ausdrücklich unbekannt. Weitere Kaufkorrekturen (Datum, Menge, Betrag, Händler, Rabatt, Cashback) über atomare verknüpfte Ersatzbuchung mit Pflichtbegründung, ursprünglichem Schätzsnapshot und höchstens einer aktiven Buchung pro Kette implementiert (d57f2f5). Reaktivierung nur wenn alle anderen Ketteneinträge storniert; weitere Ersatzbuchungen nur am Kettenende. Keine automatische Übertragung in alte, nicht verknüpfte Buchungen. Schema 14/Paket 11, CI 46149196423 und 46149259822 bestätigt. Reversibler Ausschluss fehlerhafter Preisbeobachtungen samt Begründung, Revisionsschutz aller verknüpften Vorhaben, Historie, konsistente Filter für Bestpreis/Tiefstpreis/Zielpreis/Vorhabenliste implementiert (f0f1eb6), Schema 12/Paket 9, CI 46108636867 und 46108680877 bestätigt. Ältere gültige Beobachtungen nur innerhalb der Frist als aktuell; gültige Nichtverfügbarkeit bleibt maßgeblich. Angebotspause/Wiederaufnahme und revisionsgeschützter Ersatz sachlich fehlerhafter Händler-/URL-/Zustandsdaten implementiert (b68843f), mit Pflichtbegründung, Historie und atomarem Revisionsschutz aller verknüpften Vorhaben. Pausierte Angebote nur aus aktuellen Vergleichen nehmen; fehlerhaft ersetzte auch aus historischen Tiefs. Ersatzangebot ohne alte Beobachtungen, keine automatische Zuordnung zu bestehendem Angebot. Schema 13/Paket 10, CI 46148953501 und 46149008282 bestätigt. Variantenkorrektur (27.8b, 86ad197): vorhabensbezogener Ausschluss/Wiederaufnahme und neuer Ersatz ohne Preisübernahme, gemeinsame Varianten anderer Vorhaben unverändert, Revision/Begründung/Audit, Schutz vor neuer Erfassung aus ausgeschlossener Zuordnung, konsistente Preisfilter. Schema 15/Paket 12, CI 46158803191 und 46158866520 bestätigt. Doppelte GTINs (auch unveränderte belegte GTIN) ablehnen; kein automatisches Zusammenführen, keine globale Metadatenkorrektur. Weitergehende Identitäts-/GTIN-Korrektur und explizite Zuordnung bestehender Varianten verbleiben Etappe 32; vollständige praktische/Lastabnahme offen; keine stillschweigende Preis-/Bestandsänderung.
- [ ] R20 (P2): vor LAN-/Mehrnutzerbetrieb separates Sicherheitsmodell, Authentifizierung und HTTPS/Proxy-Abnahme; bis dahin strikt Loopback.
Siehe docs/ZWISCHENREVIEW.md für Belege und Grenzen. Die ursprünglichen 0.1–1.x-Abschnitte bleiben erhalten; offene Anforderungen nicht durch reine Prototyp-Tests als erledigt deklarieren.

## Fortlaufender Senior-Review (Etappe 27.2)
- [ ] Dateibezogene Abdeckungsmatrix in docs/ZWISCHENREVIEW.md vollständig abarbeiten; geänderte Pfade erneut prüfen. Unabhängige Fach-/Security-/Konkurrenztests, Performance-Messung und praktische Abnahme getrennt nachweisen (R03/R05/R06/R08/R10/R18).
- [ ] R21 (P1): Nullzeichen in Vorhaben/Notizen/Importtiteln/Quellen/manuellen Produktdaten vor Schreiben abweisen; 96ae4ad, CI 46105168515 und 46105237971 erfolgreich. Bestehende betroffene Daten und weitere Unterschiede zwischen Schreib- und Paketvalidierung ohne stillen Datenverlust prüfen.
- [x] R22 (P1): zentraler Schutz aller erfassten Revisionsinkremente in fünf Tabellen, Integritätsprüfung für revisionierte Datensätze/Importzielrevisionen und Grenz-/Rollbacktests implementiert (1169498, 73dc58b); CI 46106000686 bestätigt. MAX_INT bleibt lesbar/exportierbar, weitere Inkremente scheitern atomar. Keine automatische Reparatur alter ungültiger Werte.
- [x] R23 (P1): Markerprüfung unter Schreibsperre in allen unterstützten Legacy-CRUD-Helfern, auch bei bereits offenen Verbindungen; erneute Layoutprüfung unter Sperre bei Initialisierung (Web gewinnt Konkurrenz). Regressionen implementiert, CI 46106000686 bestätigt. Direkte fremde SQL-Zugriffe bleiben außerhalb des CLI-Schutzes.

- [ ] R24 (P1, 27.9b.2): direkte Quellen-Diagnoseschreibpfade gegen unzulässige Zeiten, Status, Dauer, HTTP-Modus und Cool-down-Grenzen abgesichert; gemeinsame Paketprüfung, neue Regressionen eingereicht. CI-bestätigt (27.9b/c; siehe TESTBERICHT.md); Altbestand/Backup-Prüfung und Verhalten bei rückwärts springender Systemuhr real abnehmen.
- [ ] R25 (P1, 27.9b.2): Importjournal-Zähler vor Write und Paketannahme typ-/bereichs-/summengeprüft, Quellen-/Titel-/URL-Felder und Importzielrevision mit exakter skalarer Prüfung; neue Regressionen eingereicht. CI-bestätigt (27.9b/c; siehe TESTBERICHT.md); Altbestandsdiagnose, Snapshot- und weitere Journalinvarianten offen.

- [ ] R26 (P1, 27.9b.3): persönliche Exporte vor Ausgabe gegen frisches Schema und inspect prüfen; direkte mutable Paketdicts vor Vorschau/Restore/Insert erneut validieren. Rein lesende skalare Altbestandsdiagnose unabhängig vom JSON-Limit, Vollsicherung für skalare Altbestandsprobleme erhalten. CI-bestätigt; Ressourcenmessung und weitergehende Schema-/Snapshot-Invarianten offen (27.9c).

- [ ] R27 (P1, 27.9b.3): ausgewählte direkte Legacy-/Fach-Mutationspfade auf exakte positive SQLite-IDs und nichtnegative Revisionen begrenzt, optionale Preisrevisionen geprüft. Regression eingereicht; verbliebene indirekte Pfade und obere Grenzen weiterer bereits typgeprüfter Funktionen nachprüfen. CI-bestätigt (27.9b/c; siehe TESTBERICHT.md).

- [ ] R28 (P1, 27.9c.1): Web-Angebotszustand/Ersatzangebot/Beobachtungskorrektur verlangen angezeigte Zuordnungsrevision; atomare Prüfung im bestehenden Writer-Lock. GET liest Korrekturansicht aus einer konsistenten Lesetransaktion. HTTP-/Zweiverbindungsregressionen eingereicht; CI-bestätigt; praktische UI-Abnahme offen. Direkte Fach-API bleibt für bereits vorhandene Aufrufer ohne erwartete Zuordnungsrevision kompatibel; bei interaktiven Aufrufern Revision übergeben.

- [ ] R29 (P1, 27.9c.2): gültiger Web-Marker allein schützt nicht vor fehlenden/veränderten Indizes, Spalten, Constraints oder zusätzlichen persistierten Triggern/Views. Aktuelles Layout mit aus vertrauenswürdiger DDL erzeugter In-Memory-Referenz vergleichen, bei Abweichung Öffnen/Inspect/Backup abweisen, keine Reparatur. Tests eingereicht; CI-bestätigt; ältere Layouts, reale Upgrade-Kompatibilität und Kostenmessung offen.

- [ ] R30 (P1, 27.9c.3): Strukturvergleich auch für Legacy v1/v2 und Web-Marker 1–14 vor Migration und Snapshot. Referenz aus unveränderter vertrauenswürdiger DDL, bei v1 ohne Revision, bei v2 mit historisch zulässigem Tabellen-/Index-Subset; zusätzliche persistente Objekte abweisen, keine Reparatur. Synthetische Migrationen aller Marker, fehlerhafte Altbestände und Fehlerinjektion eingereicht; CI-bestätigt; reale historische Originaldateien offen.

- [ ] R31 (P1, 27.9c.4): automatische Migrationssicherungen auf 128 MiB pro Datei, 30 Sekunden Prüf-/Kopierbudget und 30 vorhandene Migrationskopien pro DB begrenzt (separat von verwalteten GUI-Sicherungen). Keine automatische Löschung; bei Grenze Migration vor DDL abbrechen. Regressionen eingereicht, CI-bestätigt; reale Zielhardware offen; für größere Bestände separat getesteten Offline-Upgradepfad planen.
- [ ] R32 (P1, 27.9c.4): Snapshot-Publikation prüft Ziel/Sidecars nochmals, entfernt temporären Hardlink vor Verzeichnis-fsync; bei Fehler nach Link nur selbst erzeugte Zieldatei anhand Inode entfernen und Verzeichnis erneut syncen. Ungewisse Bereinigung explizit melden. Tests für Datei-/Verzeichnis-fsync, Linkfehler, konkurrierendes Ziel und neu entstandenes Sidecar; CI-bestätigt; echte Crash-/ENOSPC-/Dateisystemtests offen. Kein Sandboxschutz gegen gleichberechtigte Prozesse; SIGKILL zwischen Link und Unlink kann private verwaiste Links hinterlassen, keine automatische Löschung.

- [ ] R33 (P1, 27.9c.5): SQLite iterdump kürzt NUL-Text, dadurch falscher Gleichheitsnachweis bei Altbeständen möglich. Typ-/längengerahmter Digest in einer Lesetransaktion inklusive Schema, rowid, gespeicherten Werten, sqlite_sequence und user_version; Belegversion und Fingerprint mit Gerät/ctime ergänzen, bisherige Belege nicht mehr aktuell. Regressionen eingereicht, CI-bestätigt; praktische Restore-Abnahme offen. Keine automatische Änderung bestehender Daten.

- [ ] R34 (P1, 27.9c.6): Importjournal prüft exakte Positionswerte, abgebrochenen Zeilensuffix und Zielzuordnung vor Vorschau/Bestätigung/Abbruch sowie bei Inspect/Snapshot/Personal-Restore. Global doppelte URLs vor Insert ablehnen. Defekte transiente Vorschauhashes dürfen keine Vorhaben-/Quellenschreibvorgänge autorisieren; erneute Vorschau möglich, Vollsicherung bleibt bei rein transientem Fehler erlaubt. Skalare Altbestandsdiagnose (R25/R26) bewusst separat. Regressionen eingereicht; CI-bestätigt; echte Altbestände offen.

- [ ] R35 (P1, 27.9c.7): ungültige historische Quellenprüfungen im kompakten Betriebsstatus erkennen, keine fehlerhaften Zeitwerte rendern, Netzabfragen konservativ blockieren; Vollsicherung unverändert möglich. Rückwärtsuhr beim laufenden Worker als Diagnosefehler bei Startzeit-Untergrenze und konservativem Cool-down abschließen; abgelöste Worker nicht als erfolgreich melden. Tests eingereicht; echte Systemuhr-/Netzabnahme, expliziter Altbestandskorrekturpfad und Restgrenzen offen.
- [ ] R36 (P1, 27.9c.7): Snapshot/Inspect/Personal-Restore verlangt einen Originalanker pro vorhandener URL und Restore muss den unmittelbar vorangegangenen Herkunftsaudit-Eintrag referenzieren. Expliziter Reimport mit erneuter Entfernung bleibt zulässig. Keine Altbestandsreparatur. Tests eingereicht, CI-bestätigt; reale historische Bestände offen.

- [ ] R37 (P2, 28.1a): temporäre Snapshot-/Restore-Test-/Belegnamen im Datenbankordner (ordnerweit) und eigenen Sicherungsordner rein lesend zählen, kompakt ausklappbar anzeigen. Nicht als verwaist klassifizieren, keine Inhalte lesen, keine automatische Bereinigung. Test mit Symlink und Testverzeichnis; CI-bestätigt; echter Prozessabbruch offen.

27.9c.7 / 28.1a: CI 46167377013 und 46167469798 fehlgeschlagen am neuen R36-Test: vorhandener FK verhindert absichtliche Ankerlöschung vor Inspect. Testaufbau korrigiert (normaler FK-Abbruch separat prüfen, dann nur innerhalb zurückgerollter Testtransaktion FK-Prüfung aufschieben). Keine Lockerung der Produktionsprüfung. Gesamtläufe erneut erforderlich.

28.1d–f CI 46168148839 fehlgeschlagen: neue Regression setzte bulk_org_form unter query_only, obwohl org.preview_bulk unverändert BEGIN IMMEDIATE verwendet. Test korrigiert: Vorschau mit unverändertem Dump und beendeter Transaktion separat, andere Renderer weiterhin query_only; keine Produktions-Transaktionsänderung. Vollständige CI erneut erforderlich.

28.2a: erster Benchmark-/Offline-CI-Lauf 46169219505/46169219463 am Testserver-Cleanup gescheitert (HTTPServer besitzt server_close, kein close). Eigener Context Manager wie im Programmeinstieg verwendet; keine Änderung am produktiven Server. Messlauf erneut erforderlich.

28.2b.1: Benchmark 46169692613 erfolgreich, 4 Größen/12 Routen, Rohdaten docs/performance/after-28.2b.1.json. Dichtes Detail bei 10.000 Vorhaben: 326 → 110 SQL-Anweisungen (−66,3 %), 384941 → 153605 HTML-Bytes (−60,1 %), 2612968 → 1123760 Python-Peak-Bytes (−57,0 %), Median 19,764 → 8,280 ms (−58,1 %). SQL/HTML bei allen vier Größen identisch. Unveränderte Liste bei 10.000 Vorhaben dagegen 40,586 → 66,324 ms; unterschiedliche CI-Läufe, keine kontrollierte Hardwaregleichheit, keine exakte kausale Laufzeit-/RSS-Zusage. Separate Historienseite weiterhin 32259 Bytes/7 SQL. Zielhardware und Browser offen.

28.2b.2–3: je 10 Varianten und 10 Händlerangebote pro sichtbarer Seite, deterministische ID-Reihenfolge, +1 Sentinel, eigene Angebotsseite /variant-offers mit Zuordnungsprüfung und Rücklink. Vollständiger Bestpreis via SQL über alle Angebote (identische Latest-/Status-/Freshness-/Vergleichbarkeitsregeln), historisches Tief unverändert; bisherige unpaginierte overview-API bleibt für Fachaufrufe und Paritätsvergleich. GET-Detail und Angebotsseite nutzen konsistenten Lesesnapshot. Keine Änderung der POST-Routen oder Datenformate; bestehende POST-Weiterleitung führt weiterhin zur ersten Vorhabenseite (Rücksprungkomfort offen). 10/10 als vorläufige UI-Grenzen gewählt. Test mit 12 Varianten/14 Angeboten, günstigstem aktuellen Angebot außerhalb erster Seite, historisch gültigem pausiertem Angebot, ausgeschlossener letzter Beobachtung, unverändertem Dump, Fremdzuordnung und ungültigen Parametern. Smoke-Grenzen <80 SQL/<100000 Bytes, keine Zeit-Gates; Benchmark um zwei Routen ergänzt, Fixture unverändert. Vergleich und CI ausstehend.

Benchmark 46170222040 erfolgreich, 4 Größen/14 Routen, Rohdaten docs/performance/after-28.2b.3.json. Dichtes Detail bei 10.000 Vorhaben: ursprünglich 326 SQL/384941 Bytes/2612968 Python-Peak-Bytes/19,764 ms, nach Lazy Loading 110/153605/1123760/8,280 ms, nach Pagination 65/73020/563705/3,490 ms. Gesamtänderung −80,1 % SQL, −81,0 % HTML, −78,4 % Python-Peak. SQL-/HTML-Werte über alle vier Größen gleich. Median 3,490 ms ist ein Seitenabruf, nicht der Abruf aller Daten; unterschiedliche CI-Rechner möglich. Zweite Variantenseite 65 SQL/73183 Bytes, einzelne Angebotsseite 7 SQL/7510 Bytes (3 Angebote im unveränderten Benchmark-Fixture, kein 10+-Angebots-Lasttest). Browser/Zielhardware offen.

28.2b.3 CI 46170305570 bestätigt (303 Python + 5 Node je Matrixlauf; beide Joblogs geprüft). 28.2b.4: Rücksprungkontext in Anlage-/Beobachtungsformularen (wahlweise Vorhaben oder eigene Angebotsseite, zwei begrenzte numerische Offsets). Validierung vor Mutation, kein beliebiges Rücksprungziel; Variante der Beobachtung aus DB, fachliche Revisions-/Zuordnungsprüfung unverändert. Ohne Kontext alter Redirect. Aktuelle Seite bleibt nach Speichern sichtbar; neu angelegte Elemente können auf späteren Seiten liegen, gezielter Sprung zum neuen Eintrag und Rücklinks bei Korrekturen bleiben Komfortrest. Separate Regression für HTML, Redirects, fremde URL, negative/überlange/inkomplette Werte, unveränderten DB-Dump und alte Aufrufer. Kein Schema-/Paketwechsel. CI offen.

28.2b.4 Benchmark 46174304534 erfolgreich: vier Größen, 14 Routen, Rohdaten docs/performance/after-28.2b.4.json. Dichtes Detail bei 10.000 Vorhaben: 65 SQL unverändert, 81181 statt 73020 HTML-Bytes (+8161 bzw. +11,2 % durch Rücksprungfelder und Hinweis), 620374 statt 563705 Python-Peak-Bytes; gegenüber Ausgangsbasis weiterhin −80,1 % SQL und −78,9 % HTML. Median 3,486 ms im separaten CI-Lauf, kein kausaler Hardwarevergleich. Offline-CI beim Abruf noch nicht vollständig bestätigt.

## Etappe 29 – verbindliche Zielumgebung Zielsystem / Portainer

- [x] 29.1a Dockerfile, isolierter Compose-Stack, Liveness, CI-Build/Recreate/Volume-Smoke (CI 46175741132 bestätigt; Zielsystem-Abnahme offen).
- [x] 29.1b.1 festes Basisimage, commitbezogene Testimages, Build-/Export-/Reload-Workflow, Image-only-Compose und Inventar (CI 46181916727).
- [ ] 29.1b.2 vollständiges SBOM, Basisimage-Pflege, Signatur-/Distributionsentscheidung und tatsächlicher Portainer-Stack-Test.
- [x] 29.2a (Offline-CI bestätigt, reale Zielabnahme separat offen): Datenpfad-/Mount-Vertrag prüfen und dokumentieren; bestehendes /data-Volume unverändert erhalten. Private Eigentümer-/Dateirechte, lokales Dateisystem, freier Speicher, explizit konfigurierter separater Sicherungspfad; keine automatische chown/chmod-Bestandskorrektur oder Übernahme beliebiger UI-Pfade. Keine vorzeitige physische DB-Aufteilung.
- [x] 29.2b (Offline-CI bestätigt, reale Zielabnahme separat offen): geprüfter externer SQLite-Snapshot außerhalb des aktiven Datenvolumens, atomare Publikation, Größen-/Zeit-/Anzahlgrenzen, sichere Dateirechte und verständliche Fehler (Ziel fehlt/ungeeignet/kein Platz/belegt). Keine Kopie nur der aktiven DB-Datei mit offenen Sidecars, kein Überschreiben, keine automatische Löschung. Bestehende backup_db/managed_backups-Mechanismen nutzen und gezielt testen.
- [x] 29.2c (Offline-CI bestätigt, reale Zielabnahme separat offen): getrennte Testvolumes/Mounts und Container-Smoke für externe Sicherung, separate Restore-Kopie und Neustart/Recreate; keine echten persönlichen Daten in CI. Persönliches Paket v12 und technische Quellenchecks getrennt erhalten; tatsächliche Abgleichdaten und Bilder erst mit späteren Funktionen getrennt modellieren. Realer externer Sicherungsort/Hostrechte auf Zielsystem noch zu bestimmen.
- [ ] 29.3 Sicherer Ingress; LAN/VPN erst nach vollständiger Sicherheits- und praktischer Abnahme.
  - [x] 29.3a HTTP-Grenzprüfung (Host, Anfrageziel, Header/Framing, Origin/Referer/Fetch-Metadata, keine implizite Proxy-Vertrauensstellung): Offline-CI 46190786004 bestätigt; reale Ingress-Abnahme separat.
  - [ ] 29.3b Authentifizierung, sichere Sitzungen, sitzungsgebundene CSRF/temporäre Vorschauen, Anmeldegrenzen und Logout; private Betreiberkonfiguration. Opt-in Loopback-Prototyp und sechs Regressionen CI-bestätigt; persistente Importvorschauen, Ressourcen-/Browserprüfung und Produktionsvertrag offen.
  - [ ] 29.3c Expliziter HTTPS-/Reverse-Proxy-Vertrag, keine direkte Umgehung, Host-/Origin-Allowlist, keine ungeprüften Forwarded-Header, sichere Cookie-Attribute und Negativtests.
    - [x] 29.3c.1 Authentifizierungspflichtiger direkter TLS-Loopback-Modus, sichere Cookies, private TLS-Konfiguration; Offline-CI 46191822304 bestätigt.
    - [ ] 29.3c.2 Konkreter Proxy-/Container-Transport, explizite externe Origin, isolierter Backend-Zugang, Zertifikatsbereitstellung, Negativtests. Keine ungeprüfte Freigabe.
      - [ ] 29.3c.2a Privater Unix-Socket-Backendmodus, verpflichtende HTTPS-Origin und Authentifizierung, Secure-Cookies, drei Regressionen in PR-CI 46192708749 bestätigt; sporadischer BrokenPipe im Push-Lauf 46192704453 lokal reproduziert, Negativtest korrigiert und lokal wiederholt; erneute CI offen.
      - [ ] 29.3c.2b Optionaler isolierter Compose-Backendstack und konkreter Proxy mit TLS-Terminierung, Zertifikatsprüfung, Header-/Body-/Timeout-Vertrag, synthetischer End-to-End-Test und direkter Umgehungsschutz. Kein öffentlicher Port. Isolierter nginx-Teststack und E2E-Workflow in PR 46192708755 und Push 46192704405 bestätigt; Produktionskonfiguration, Zertifikatserneuerung und weitere Sicherheitsabnahme separat.
  - [ ] 29.3d Isolierte Container-/Browser-/LAN-/VPN-Abnahme; keine automatische Internetfreigabe.
- [ ] 29.4 Update/Rollback, Migrationsbackup, SIGTERM/Abbruchtest, Neustartpolitik, Readiness vs. Liveness.
- [ ] 29.5 Automatisierter monatlicher Restore-Test, kompakter Einstellungsstatus und externe Sicherung.
- [ ] 29.6 Tatsächliche Portainer-Installation auf ressourcenbegrenzter x86-64-Zielhardware, Ressourcenmessung bei Parallelbetrieb anderer Container, Browser-/Mobilabnahme (30).

29.1a vorgezogen zur Prüfung der Containergrenzen, 28.3 gezielte Listen-/Aggregationsmessung bleibt nächste reguläre Etappe. Offline-Container bewusst network_mode none, ohne Ports; keine Live-Adapter oder produktiver Browserzugriff. Vorläufige Ressourcenbudgets siehe docs/DEPLOYMENT.md; keine Freigabe ohne Zielhardware-Nachweis. 28.2b.4 CI 46174403566 bestätigt (304 Python + 5 Node je Matrixlauf; 618 Ausführungen, beide Joblogs geprüft).

28.3a: materialisierte Auswahl von max. 51 Seiten-IDs vor Anzeige-Preisberechnung für Nicht-Preis-Sortierung; Preissortierung berechnet vollständigen gefilterten Preis-Schlüssel einmal in schmalem materialisiertem CTE. Filter, Gruppenanzahl vor Pagination, unbekannt zuletzt, ID-Tie-breaker und Preisregeln erhalten; keine Schemaänderung. Neue Regression für Gleichpreise, ausgeschlossene/pausierte Beobachtungen, Gruppenzahlen und Seiten. Kontrollierter SQL-Vergleich auf identischer synthetischer DB mit festem Referenzcommit 3aa13d4: 8 Ansichten × 4 Größen, exakte Zeilenparität, EXPLAIN QUERY PLAN, ungefähre SQLite-VM-Schritte (1000er Takt), Median nach Warmup. Reihenfolge Referenz→neu, keine randomisierte Zeitmessung. CI/Messwerte offen. Preis-Sortierung materialisiert alle gefilterten IDs/Preis-/Gruppenschlüssel; mögliche Mehrkosten messen.

28.3a: kontrollierter Vergleich CI 46178616296 erfolgreich, 32/32 Szenarien exakt gleiche Zeilen inkl. Reihenfolge/Spalten. Bei 10.000: ID-Standardliste 1698000→11000 approximierte VM-Schritte und 38,117→0,472 ms; Archiv 277000→15000 / 7,175→0,624 ms; Preis asc 2397000→1281000 / 49,426→26,092 ms; Gruppierung 1799000→1208000 / 47,167→31,696 ms; gruppierte Preissortierung 3467000→2080000 / 88,798→56,204 ms. Titel 377000→334000 / 8,870→9,487 ms; Suche 82000→82000 / 5,969→6,026 ms, kleine Laufzeitregressionen ausdrücklich erhalten. HTTP Standardliste 51,953→15,737 ms, Preis 62,121→41,100 ms, Gruppierung 59,283→45,818 ms aus getrennten Läufen (keine kontrollierte Hardwaregleichheit); HTML-Bytes und 7 SQL-Anweisungen unverändert. SQL-Rohdaten inkl. EXPLAIN QUERY PLAN in docs/performance/list-comparison-28.3a.json, HTTP in after-28.3a.json. Keine Zielhardware-/Browserabnahme. 28.3b Planung/Budget prüfen; keine weitere Optimierung ohne Nutzen. Offline-/Container-CI beim Dokumentieren noch nicht vollständig geprüft.

28.3a Offline-CI 46178705770 und Container 46178705825 bestätigt (306 Python + 5 Node je Matrixlauf; 622 Ausführungen, drei Joblogs geprüft).
28.3b: Kaufplanung mit materialisierter Seitenauswahl vor Berechnung der Kaufmengen für einfache Sortierung; bei Restkosten/-mengen/Ist-Mengen-Sortierung einmalige Kaufmengenberechnung vor Seitenauswahl. Gemeinsamer remaining_scope-CTE für Kostenübersicht und Budget-Restplanung; exakte Python-Ganzzahlsummen, unbekannte Werte, flexible/undatierte Planung, Ist-Kosten und Ausschlüsse unverändert. Neue Regression aller sieben Sortierungen mit zwei Seiten, Gleichständen, unbekannten/erfüllten Mengen, Storno und unverändertem Dump. Kontrollierter Vergleich 16 Ansichten × 4 Größen gegen dc2191d, gleiche synthetische DB, EXPLAIN/VM-Schritte und exakte Parität; zusätzliche Fixture-Varianten (undatiert/flexibel/erfüllt/unbekannt), bestehender HTTP-Benchmark unverändert. Ergebnisse und CI offen; materialisierte CTEs können bei Summen Mehrkosten verursachen, nach Messung entscheiden.

28.3b kontrollierter Versuch 46180469072: 64/64 exakte Ergebnisparität; bei 10000 Vorhaben Datum 348000→136000 VM-Schritte / 6,934→3,077 ms, Menge 360000→137000 / 7,075→2,766 ms, Dringlichkeit 385000→137000 / 7,451→2,824 ms, Restkosten 411000→272000 / 7,690→5,120 ms, gekauft 420000→254000 / 8,288→5,291 ms, Restmenge 301000→250000 / 6,094→5,148 ms. Titel leicht schlechter (2,098→2,422 ms); kleine Bestände teils langsamer. Kostenübersicht/Budget weitgehend neutral bis schlechter, daher remaining_scope und beide Aggregationsänderungen zurückgenommen: cost_summary und personal_budgets exakt auf Referenzimplementierung zurückgesetzt. Kaufplanung bleibt optimiert. Rohdaten des Versuchs (nicht finaler Zustand) docs/performance/planning-experiment-28.3b.json. Erneute vollständige Messung und CI nach Rücknahme ausstehend. Kein Schemawechsel. Keine Zielhardwareabnahme.

28.3c: Abschluss CI 46180629336 erfolgreich (307 Python + 5 Node je Matrixlauf; 624 Ausführungen), Container 46180629192 erfolgreich, Benchmark 46180624829 erfolgreich, vier Joblogs geprüft. 96/96 kontrollierte Vergleiche exakt gleich; Rohdaten docs/performance/final-28.3.json. Bei 10.000 Vorhaben ID-Liste 1698000→11000 VM-Schritte / 32,994→0,409 ms; Preis 2397000→1281000 / 43,003→21,729 ms; Planung Datum 348000→136000 / 5,015→2,220 ms; Dringlichkeit 385000→137000 / 5,437→2,045 ms. Titel-Sortierungen leicht schlechter; Budget und Kostenübersicht wieder Referenzcode, nahezu gleiche Messung. CI-Hardware, synthetische Daten, keine Browser-/Zielsystem-Abnahme. 28.3 abgeschlossen als abgegrenzte Offline-Phase; R05/R08 reale Messung und R11 übrige Details offen, keine Freigabe.
29.1b.1: Basisimage-Digest aus erfolgreichem Containerlog 141089132848 festgeschrieben; OCI-Revisionslabel, commitbezogener Tag, image-only Compose ohne Build/Pull, Paritätsprüfung der beiden Compose-Konfigurationen. CI exportiert getestetes linux/amd64-Image als gzip-Tar, SHA256-Prüfsummen, Image-ID/Metadaten, Betriebssystem-/Python-Paketinventar (kein vollständiges standardisiertes SBOM), prüft Wiederimport und Start ohne Build/Pull mit erhaltenem synthetischem Volume. Nur Push/manueller Workflow speichert Artefakt 14 Tage; kein Registry-Push, Release, Produktivstack oder automatische Installation. Digest fixiert Basis, keine Garantie byteidentischer Builds; Sicherheitsupdate-/SBOM- und Image-Distributionsentscheidung offen. CI ausstehend.

29.1b.1 Push-Container-CI 46181916727 / Job 141093170577 erfolgreich, Log geprüft. Compose-Parität, Build mit festem Basisdigest, Isolation, Rechte, HTTP, Recreate, Export und Prüfsummen, Reload mit gleicher Image-ID, Start ohne Build/Pull und erhaltener synthetischer Datensatz bestätigt. Artefakt 15277308370, 45002570 Bytes, Ablauf 12.12.2026 19:35:29 UTC: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46181916727/artifacts/15277308370 (Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd). Kein Registry-Push und keine Installation auf Zielsystem; Portainer- und Netzwerkabnahme offen. Offline-CI beim Dokumentieren noch laufend.

## Übergabestand 29.1b.1

Referenzstand 62afc5c: PR-CI 46182036026 erfolgreich (Jobs 141093533277/141093533559, je 307 Python + 5 Node, 624 Ausführungen); PR-Container 46182036014 erfolgreich (Job 141093533457, Compose-Parität/Export/Reload/Persistenz); alle drei Joblogs geprüft. PR-Container baut den synthetischen Merge-Commit 319baffe58eef0985ced5416f11ed48dccb63f22; herunterladbares Push-Artefakt bleibt separat am Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd. Kein Release, main unverändert.

Nächster Implementierungsschritt: Stabilisierung der CI (R50): Korrektur der sporadischen Test-Fixture nach lokaler Prüfung eingereicht; neue CI prüfen. Vollständige lokale Testumgebung und Pre-Push-Prüfungen gemäß AGENTS.md vor neuen Funktionen wiederherstellen; redundante Trigger erst nach validierter Alternative ändern. Danach Restprüfung R42/R43 und 29.3d. Private Übergaben außerhalb des Repositorys; ROADMAP.md bleibt einzige normative Aufgabenliste. Historische CI-offen-Vermerke in früheren Berichten sind Zeitpunktaufnahmen, maßgeblich sind jüngste Nachweise. Keine automatische Freigabe.


### Repository-Hygiene (separate Freigabe)
- [ ] Vor späterer Veröffentlichung/Migration Repository-Inhalte, Historie, Commitmetadaten, PR-/Actions-Metadaten und Artefakte auf unbeabsichtigte private Informationen prüfen; bereinigtes neues Repository erst nach expliziter Zustimmung übertragen und verifizieren. Keine Historienänderung oder Löschung ohne Freigabe. Konkrete Fundstellen nur privat führen.

## 29.3b – R42: persistente Importvorschau (Fortschritt)

- [x] R42: Bestätigungsschlüssel per HMAC an serverseitigen sitzungsgebundenen CSRF-Token binden; Datenbankschema und persistenter Importfortschritt unverändert. Alte rohe Vorschaukeys sowie fremde Sitzungen abweisen; bewusste Wiederaufnahme erzeugt neue Vorschau. Fünf neue lokale Regressionen, zwölf bestehende Journaltests und sechs Authentifizierungstests bestanden.
- [ ] R42: vollständige CI-Matrix des Korrekturcommits und isolierte praktische Abnahme prüfen. Keine Aussage über bereits laufende Requests bei Logout; R43 separat.
- [ ] R43: expliziten Lebenszyklus bereits zugelassener Requests bei Logout/Ablauf, Ressourcen-/Anmeldegrenzen und Fehlerpfade prüfen; deterministische Konkurrenztests vor Freigabe.
- [x] V2a: Referenzmessung beider eigener Extraktoren auf identischen 15 synthetischen Fällen: V1 7 TP/0 FP/2 FN, V2 9 TP/0 FP/0 FN; keine Ausführungsfehler. Kein unabhängiger Holdout oder Live-Nachweis.
- [ ] V2b: externe Extraktoren/Preistextparser auf denselben und zusätzlichen unabhängigen Fällen ausführen; zuerst Lizenz-/Abhängigkeits-/Versionsprüfung. V3 parallel gemäß V-Aufgaben.

## R43a – Freigabegrenze für laufende Anfragen; V2/V3

- [x] R42: sämtliche sieben CI-Läufe des Commits bcdcb3084f69d478de82d72a826ee9e0f856b790 erfolgreich (Offline, Proxy, Container jeweils Push/PR, Web-Benchmark Push); praktische Abnahme weiterhin offen.
- [x] R43a: abgelaufene/abgemeldete Sitzung nach Formulareinlesen und vor Fachfreigabe erneut prüfen, für alle POST-Routengruppen. Reproduzierter Fehler und vier neue deterministische Regressionen lokal bestanden. Bereits freigegebene Aktionen dürfen einmalig regulär abschließen; keine pauschale Unterbrechung von Transaktionen. GET-Freigabe bei Sitzungssuche, keine Garantie gegen Beendigung bereits freigegebener Übertragungen.
- [ ] R43a: CI des Korrekturcommits und praktische Abnahme; Grenzen bereits freigegebener Aktionen und Ressourcen unter parallelem Logout/Anmeldung gesondert prüfen.
- [ ] R43b: Anmelde-/Challenge-/Sitzungsgrenzen, globale Sperre/Verfügbarkeit, in-flight-Ressourcen, langsame Requests und abgelaufene Vorschauobjekte prüfen, deterministische Last-/Fehlerfälle. Keine künstliche Aufhebung bestehender Schutzgrenzen.
- [ ] V2b: price-parser 0.5.1 Referenzcommit und BSD-3-Clause-Lizenzdatei/attrs-Abhängigkeit geprüft. Kein Paket lokal verfügbar; isolierter Paketabruf ohne Erfolg, extruct ebenfalls nicht installiert. Vergleich bleibt offen, keine Produktionsabhängigkeit.
- [x] V3a: optionaler reproduzierbarer Titelähnlichkeits-Benchmark (tools/benchmark_matching.py, RapidFuzz 3.14.3 gegen difflib; 16 synthetische Paare, 4 feste Schwellen). Hohe Scores auch bei belegten Variantenkonflikten; niemals automatische Zuordnung anhand Titel-Score.
- [ ] V3b: Merkmals-/Kennungsregeln vor Score, getrennte Produkt-/Variantenidentität, unabhängige Holdouts, Vergleich von Catalog Forge/product-matcher/CommerceLens/Dedupe; kein automatisches Merge ohne Nachweis.

## R43b.1 – Authentifizierungsaufwand; V3b.1 – Identitätsregeln

- [x] R43a: alle sieben CI-Läufe von 8870a0ffa52d5af488e68eca039c0a61d37020ca erfolgreich; reale Netzwerk-/Betriebsabnahme bleibt offen.
- [x] R43b.1: bei vollständig belegter Sitzungskapazität vor PBKDF2 mit 429 ablehnen; verbrauchte Challenge nicht wiederverwenden, keine ungenutzte Passwortprüfung auf das globale Budget anrechnen. Bestehende Grenzen und Nachprüfung nach KDF unverändert. Drei lokale Regressionen (Kapazität, parallele Verifizierung/Fehlerfreigabe, Challenge-Ablauf) bestanden.
- [ ] R43b.1: CI des Korrekturcommits und praktische Abnahme. R43b.2: Verfügbarkeit bei globaler Anmeldesperre/Challenge-Flut, langsame Clients, verbleibende In-flight-Ressourcen und Vorschauobjekte gezielt messen; Schutzgrenzen nicht aufweichen. R45 bleibt offen.
- [x] V3b.1: rein lokaler Variantenkandidaten-Prototyp mit prüfsummennormalisierter GTIN, kanonischer Marke/MPN, Packungsmenge, schema-gebundenen Merkmalen; harte Konflikte vor positiven Signalen; candidate/unknown/conflict, keine automatische Bestätigung. Sechs neue Testmethoden lokal bestanden.
- [ ] V3b.2: Herkunft und kanonische Normalisierung der Merkmale, unabhängige gelabelte Holdouts, Vergleich der Kandidaten mit Catalog Forge/product-matcher/CommerceLens/Dedupe und RapidFuzz, getrennte Produktfamilien-/Variantenidentität und explizite UI-Freigabe. Keine Live-Zuordnung oder automatische Datenänderung durch den Prototyp.
- [ ] V2b: externe Extraktoren nach weiter bestehendem Installationsblocker prüfen; keine unvollständige Bibliothekskopie als Vergleich ausgeben.

## R43b.2a – POST-Übertragungsfrist; V3b.2a – CommerceLens

- [x] R43b.1/V3b.1: alle sieben CI-Läufe von a9171d0b507bbcdcab0c6bf95bc99eb3fe835133 erfolgreich.
- [x] R43b.2a: POST-Body in begrenzten Blöcken lesen, zusätzlich zur bisherigen Inaktivitätsgrenze eine monotone Gesamtfrist von 30 Sekunden ab Beginn des Body-Lesens durchsetzen; bei Fristablauf/Lesetimeout HTTP 408 und Verbindung schließen, kein Fachdispatch. Vier neue lokale Testmethoden bestanden. Bestehende Body-Größenlimits beibehalten.
- [ ] R43b.2a: neue CI prüfen und reale Last-/Uploadmessungen einschließlich TLS/Proxy; 30-Sekunden-Budget auf Zielsystem prüfen. Frist erfasst weder Header/TLS-Handshake noch bereits freigegebene Fachaktionen. R43b.2b: verbleibende Verbindungs-/Headerressourcen, globale Anmeldesperre und abgelaufene Vorschauobjekte prüfen. R45 bleibt offen.
- [x] V3b.2a: CommerceLens-Identität, Paarvergleich und Evaluierung statisch vertieft. Nützliche Ideen: strukturierte Konfliktgründe, Top-k-Kandidaten, Fehlzuordnungs-/Kalibrierungsbericht. Keine transitive automatische Zusammenführung über bloße Ähnlichkeitskanten; harte Konflikte vor Score und bei Gruppenbildung erhalten.
- [ ] V3b.2b: unabhängige Testfälle für Normalisierung, A-B-C-Konfliktketten, unvollständige Merkmale, Schwellenabsenkung und unterschiedliche Währungen; gleiche Evidenz für externe Matcher, separate Holdouts, keine automatische Zusammenführung. V2b-Installationsblocker und Dedupe-Prüfung offen.

### R43b.2b.1 / V3b.2b – Zwischenstand 29.11.2026

- [x] R43b.2b.1: Ablaufbereinigung flüchtiger Paket-/Organisationsvorschauen und Auth-Zustände im vorhandenen Serverzyklus; belegte Locks überspringen, Fristgrenze einschließlich Gleichheit. Neun neue Regressionen lokal bestanden; keine zusätzliche Hintergrundarbeit oder Schemaänderung.
- [x] CI der Basis 666d69b: alle sieben Läufe erfolgreich.
- [ ] R43b.2b: CI der Korrektur prüfen; verbleibende Verfügbarkeitsprüfungen (langsame Header/TLS, Challenge-Verfügbarkeit, legitime parallele Last und Downloads) sowie Ressourcenmessung abschließen. Best-effort-Bereinigung ist keine harte Speichergrenze.
- [ ] R45: atomare Verifier-Publikation, Passwortwechsel und Wiederherstellung einschließlich Fehler- und Konkurrenzfällen; bestehende Befunde bleiben gültig.
- [ ] V3b.2b: statische Prüfung der Merkmalsnormalisierung von product-matcher und synthetischer Nachweis der A–B–C-Konfliktkette erfolgt. Gruppenweite Konfliktsperre, normalisierte Merkmale mit Herkunft und unabhängiger Holdout noch offen.
- [ ] V2b: extruct und price-parser praktisch vergleichen; Paketbeschaffung in der aktuellen isolierten Umgebung weiterhin blockiert. Keine externe Laufzeitmessung behauptet.

### R43b.2b.2 / V3b.2b.1 – nächste Teilprüfung

- [x] CI von 47b7a53: alle sieben Läufe erfolgreich; R43b.2b.1 im isolierten CI-Umfang bestätigt.
- [x] R43b.2b.2: isolierter Loopback-Nachweis der Header-Gesamtfristlücke; TLS-Handshake-Gesamtfrist und Erholung der Challenge-/Anmeldegrenzen unter kontrollierten Bedingungen geprüft.
- [x] R43b.2b.3: monotone Header-Gesamtfrist von 15 s, Standardparser und gemeinsamer Lesepuffer erhalten. Vollständige vier betroffene lokale HTTP-/Auth-/TLS-/Unix-Testeinstiege (63 Testmethoden) einschließlich neuer Regressionen bestanden; reale Loopback-Frist 15,001 s. Siehe TESTBERICHT.md.
- [x] R43b.2b.3: alle sieben CI-Läufe von 57b8c76 erfolgreich.
- [ ] R43b.2b: legitime parallele Anfragen, Proxy-Last, Downloads und Zielsystem-Ressourcenmessung bleiben offen. Projektweite lokale Offline-Matrix weiterhin unvollständig. Keine Erhöhung der Anmeldegrenzen oder behaupteter DoS-Schutz.
- [x] V3b.2b.1: begrenzte gruppenweite Offline-Konfliktprüfung mit vollständigem Paarbericht; Konflikt vor unbekannt vor Kandidat; fünf neue Testmethoden lokal bestanden. Kein automatisches Merge.
- [x] V3b.2b.1: alle sechs CI-Läufe von 3b662b1 erfolgreich.
- [ ] V3b.2b: Normalisierung mit Herkunft, unabhängige Holdouts, externe Vergleichsläufe, produktive Zuordnung und manuelle Freigabe bleiben offen. Dedupe 3.0.3 (Referenzcommit, Lizenz, Abhängigkeiten, Clusterverfahren statisch geprüft) als optionalen Vergleichskandidaten behalten, keine Pflichtabhängigkeit.

### R45.1 – nächste Verifier-Etappe

- [x] R45.1: Fehler bei initialer Verifier-Publikation reproduziert; fehlgeschlagene Serialisierung lässt ungültige Zieldatei zurück und blockiert erneute Initialisierung.
- [x] R45.1: initiale Verifier-Publikation atomar und exklusiv mittels Linux renameat2(RENAME_NOREPLACE), Datei- und Verzeichnis-fsync; sieben neue lokale Tests einschließlich Prozessabbruch und konkurrierender Initialisierung bestanden.
- [x] R45.1: alle sieben CI-Läufe von 958d207 erfolgreich.
- [ ] R45.1: Dateisystemkompatibilität bei realer Installation prüfen. Unterbrochene temporäre Dateien nur nach gesondertem sicheren Wartungsverfahren behandeln; keine automatische Löschung. Stromausfall-/Zielhardware-Abnahme offen.
- [x] R45.2a: lokaler, nicht veröffentlichter Passwortwechsel-Prototyp mit kooperativer Verzeichnissperre, exklusiver Wartung, atomarem Austausch und Neustartvertrag. Neun neue Testmethoden und drei zusätzliche Wiederholungen lokal bestanden; sieben ursprüngliche Publikationstests ebenfalls bestanden. Siehe TESTBERICHT.md.
- [x] R45.2b.1: lokale Abnahme erweitert: Originalprototyp erneut geprüft, Python 3.12.16 aus verifiziertem CI-Image wiederhergestellt; interaktive PTY-CLI einschließlich Nicht-Echo/Nicht-TTY-Abweisung, TLS-/Unix-CLI-Neustart mit Sitzungsinvalidierung, tatsächlicher schreibgeschützter Linux-Bind-Mount und konkurrierender Start/Wartung getestet. Elf Rotations-/CLI-Methoden und ein Mount-Test je Python 3.12/3.13 bestanden. Kein Docker-Abnahmenachweis.
- [x] R45.2b.2: vollständige Offline-Folge aus .github/workflows/offline-tests.yml auf commitgenauem Git-Checkout, Basis 60abe24 und Rotationsstand getrennt, je Python 3.12 und 3.13 bestanden (34/34 Workflow-Schritte, 374 Python-Testmethoden + 5 Node je Lauf). SIGTERM-/SIGINT-Vertrag (Signal nur als Stop-Absicht, Standard-shutdown, Worker-Drain, Lease bis Prozessende) samt authentifizierter Transaktions-Regression. Echte Docker-Abnahme mit gehärteter Laufzeit (UID 10001, read-only Root, keine Capabilities, network none, read-only Auth-Mount): 41/41 Prüfungen, zwei vollständige Wiederholungen. Siehe TESTBERICHT.md.
- [x] R45.2b.2: Passwortwechsel (`web_auth.py rotate`), Laufzeitänderungen und Tests in Git; reguläre Rotationstests im bestehenden Auth-Einstieg test_web_auth.py (57 Methoden), Namespace-Mount- und Docker-Abnahme bleiben manuelle Einstiege außerhalb der CI.
- [ ] R45.2b.2: CI des Integrationscommits auswerten. Ziel-Dateisystem, Portainer-Bedienung des Wartungscontainers und Stromausfall weiterhin offen; keine Live-Rotation, keine Webroute.
- [ ] R51: Nach erzwungenem Ende (SIGKILL nach Stop-Grace-Period, OOM) bleibt die Unix-Socket-Datei zurück und verhindert jeden Neustart (FileExistsError, Exit 1), bis der Betreiber sie entfernt. Für Portainer/Neustartrichtlinien relevant. Sicheren Vertrag zur Übernahme eigener verwaister Sockets entwerfen (z. B. nur nach erfolgloser Verbindungsprobe unter Verzeichnissperre), testen; keine pauschale Löschung fremder Dateien.
- [x] Vier CI-Läufe des Dokumentationscommits 7a91956 erfolgreich; keine Aussage über den nicht veröffentlichten Prototyp.
- [ ] R45.3: kontrollierte lokale Wiederherstellung bei vergessenem Passwort oder beschädigtem Verifier, Fehler-/Konkurrenz-/Rollback-Prüfung und Betreibervertrag. Keine automatische Entfernung oder Übernahme alter Verifier; R45 bleibt offen.
- [ ] V2b: price-parser 0.5.1 Quellparser und Lizenz vertieft statisch geprüft. Als optionalen Textpreis-Kandidaten weiter untersuchen; keine Übernahme in bestätigte Angebotspreise ohne Kontext- und Währungsprüfung. Vollständige Bibliotheksbeschaffung, externe Laufzeitmessung und unabhängiger Holdout weiterhin offen.
