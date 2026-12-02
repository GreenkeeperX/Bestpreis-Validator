# Zwischenreview – Etappe 26

Basis: Entwicklungsbranch, Commit 7d381b9b952bfe6398be8a2441803e3d888abd55. CI 46103208989: 225 Python + 5 Node je Matrixlauf erfolgreich, beide Jobprotokolle geprüft. Umfang: gezielte statische Prüfung von AGENTS, README, ROADMAP, UI-Leitfaden, Quellenübersicht und den zentralen Web-, Schema-, Planungs-, Budget-, Historien-, Backup-, Paket-, Lifecycle-, Preis- und Diagnosemodulen. Kein vollständiges Codeaudit aller Dateien, keine lokale Ausführung, kein Browser-/Mobiltest und keine Live-Quellenabnahme.

## Befunde und Maßnahmen

| ID | Prio | Befund / Nachweis | Maßnahme / Status |
|---|---|---|---|
| R01 | P0 | open_web_db reservierte BEGIN IMMEDIATE auch beim aktuellen Schema und reinen GET; unnötige Konkurrenz mit Schreibern | Lesesnapshot für aktuellen Stand; Migration weiterhin Writer-Lock mit erneuter Layoutprüfung; Regression ergänzt |
| R02 | P0 | ThreadingHTTPServer ohne Obergrenze für gleichzeitig belegte Verbindungen; GET parse_qs ohne Feldlimit; POST akzeptierte kurze Reads und ersetzte ungültige Prozentkodierung | 16 Handler, 503/Retry-After, GET max. 256 Felder, vollständige POST-Body-Länge, strikte UTF-8-Formulardekodierung; HTTP-Tests ergänzt; lokale Lastprobe offen |
| R03 | P1 | web_preview.py 1.278 Zeilen / 106.090 Zeichen am Review-Basiscommit; HTML, Routing, Formulare, Import-/Backup-Orchestrierung in einer Datei | Schrittweise Render-/Handler-Module extrahieren, Schnittstellen und HTTP-Verhalten stabil halten |
| R04 | P1 | wish_table_rows lädt pro sichtbarem Vorhaben Quellenanzahl, bis 10 Quellen und Tags (bis 150 Zusatzabfragen für 50 Zeilen) | Seitenweise gebündelte Abfragen umgesetzt (max. drei Zusatzabfragen, zehn Quellen je Vorhaben); Query-Count-Regression ergänzt, CI und Laufzeitbenchmark offen |
| R05 | P1 | Restmengenberechnung wiederholt korrelierte Kaufmengensubquery; Budgetvergleich streamt offene Pläne und Ist-Käufe auch für kleine Budgetseiten | EXPLAIN QUERY PLAN und große synthetische Bestände messen, dann nur belegte Engpässe optimieren |
| R06 | P0 | Migration verwendet snapshot ohne max_bytes/timeout; verwaltete Sicherungen dagegen 128 MiB/30 s; reale Wiederherstellung und Update nicht abgenommen | Explizite Migrationsgrenzen mit verständlichem Abbruch/CLI-Pfad prüfen; automatische monatliche Restore-Prüfung, externe Kopie und Update-Rollback priorisieren |
| R07 | P1 | README 217 Zeilen/31.809 Zeichen und ROADMAP 207 Zeilen/35.433 Zeichen an Basis; historisch ergänzte Stände teils widersprüchlich; UI-Leitfaden nennt sich noch Zielentwurf | README auf aktuellen Einstieg reduzieren, historische CI-Belege im Testbericht bewahren, ROADMAP einzige Aufgabenliste |
| R08 | P0 | Keine produktive Browser-/Mobil-/Tastatur-/Ressourcen-/Installationsabnahme, nur serverseitige HTTP- und synthetische Tests | Abnahmeprotokoll auf Testkopie, echte Browserprüfung, Benchmarks auf schwacher Hardware; keine produktive Freigabe ohne Nachweis |
| R09 | P1 | Kaufkorrektur erhöht Buchungsrevision, nicht Vorhabenrevision; Rücknahme verändert effektive Restmenge | Konsistenz von Vorschauen und revisionsgeschützten Entscheidungen prüfen; keine stillschweigende Lebenszyklusänderung |
| R10 | P0 | Quellenregister bietet überwiegend DNS/TLS-Diagnose und Offline-Probe, keine produktiv bestätigten Listen-/Preisadapter | zulässige reale Portalexporte, getrennte Test-/Holdout-Fixtures, Adapterabdeckung, Queue und Cooldown; keine Live-Freigabe behaupten |

## Abnahmereihenfolge

R01/R02 CI, R04 Query-Bündelung, R03 modulare Extraktion mit Regression, R05 Messung, R06 Installations-/Sicherungsworkflow, R07 Dokumentation, R08 reale Abnahme und R10 parallel. R09 bei Revisionsreview mitprüfen. Prioritäten/Status verbindlich in ROADMAP.md; dieser Bericht dokumentiert nur Befunde.

## Vertiefter Senior-Review – Basis 1da99684178f2d3f4f4fe22a0de4808b47cdbac8

Repositoryinventar: 28 Python-/JavaScript-Quelldateien (inkl. eingebetteter Tests/Benchmarks) und 21 separate Testdateien, insgesamt 464.274 Bytes Python/JS. Tree vollständig gelistet. Funktions-/Architekturprüfung über alle Subsysteme, zentrale Pfade und ausgewählte Tests vertieft; keine vollständige Zeile-für-Zeile-Abnahme sämtlicher Dateien und kein eigener lokaler Testlauf. CI-Protokolle: 46103682517 erfolgreich; 46103725868 fehlgeschlagen (3.13 Fremdschlüssel-Testfixture, 3.12 abgebrochen). Grüne Basis vor R04, keine Freigabe.

| ID | Priorität | Beleg am Basiscommit / Konsequenz |
|---|---|---|
| R12 | P0 | tools/test_web_preview.py:151, source_evidence.url verweist auf imported_links.url (source_links.py:34ff). Fixture fehlte Anker; 46103725868 rot. Anker im Test ergänzt, FK bleibt aktiv. |
| R13 | P0 | store_v2.py:14–33 prüft nur user_version=2, das Web-Schema nutzt ebenfalls v2; Legacy-CLI öffnet daher Web-DB ohne Komponentenprüfung. CLI-Verbindung verweigert Webmarker, Regression ergänzt. |
| R14 | P0 vor Live | price_probe.py:81 und extraction_v2.py:108 json.loads ohne object_pairs_hook, doppelte Preise/GTIN überschreiben frühere Angaben. Doppelte Schlüssel/NaN/Infinity nun abgelehnt, Review-Version v2.2; zwei Tests. Formatübergreifende Widersprüche und geteilte Referenzen bleiben offen. |
| R15 | P1 | web_preview.py:908–910 und POST-ID-Parameter werden als int an SQLite gebunden; Werte > 2^63−1 lösen OverflowError aus, bislang nicht behandelt. HTTP 400 und Regression ergänzt. |
| R11 | P1 | web_preview.py:106–139 lädt alle Varianten/Angebote, pro Angebot bis 30 Historieneinträge; native details verbirgt nur Darstellung. Pagination/bedarfsgerechtes Laden und Antwortgrößen messen, globale Bestpreisberechnung erhalten. |
| R09 | P1 | purchase_history.py:65ff correct ändert Buchungsrevision, nicht Vorhabenrevision; Storno/Wiederaufnahme ändert Restmenge. Revisionssemantik und Audit klären, Regression für veraltete Vorhabenformulare/Preview. |
| R16 | P1 | source_corrections.py:30–53 entfernt letzten Anker; source_links.py:99–115 kennt ohne aktiven Beleg frühere Entfernung nicht und kann beim Wiederimport einen neuen Wunsch erzeugen. Test deckt bislang explizite Wiederzuordnung ab, nicht Konfliktfall ohne Ziel. Historische Korrekturen als Konflikt behandeln; keine automatische Wiederanlage. |
| R17 | P1 | web_schema.py open_web_db setzt 0600 bei Neuanlage, prüft bestehende Datei nicht auf Modus/Eigentümer; Migration ohne Snapshot-Größen-/Zeitlimit. backup_db.inspect prüft Integrität/FK/ausgewählte Fachregeln, nicht vollständige Schema-/Audit-Invarianten. Private Pfade, sichere Grenzen, Restore-Praxis und konsistente Validierung. |
| R19 | P1 | manual_prices.py:55–101 bietet Add/Record, keine revisionsgebundenen Korrekturen oder reversible Aussonderung fehlerhafter Beobachtungen; offer validation und manuelle Preise bleiben getrennte Prototypen. Korrekturen und Quellversuche getrennt von gültigen Beobachtungen modellieren. |
| R18 | P1 | .github/workflows/offline-tests.yml: explizite lange Testliste, fail-fast bricht zweite Matrix ab; Node nicht explizit eingerichtet, Runner warnt vor Node-20-Actions. Tests/Versionswahl/CI-Diagnostik prüfen; kein Browser-E2E oder unabhängiger Holdout. |
| R05 | P1 | purchase_planning.py BOUGHT_SQL mehrfach korreliert; wish_lifecycle.py:168–175 Preis-/Gruppierungs-Subqueries über Filterbestand, personal_budgets.py streamt alle relevanten Pläne und Käufe. Keine Laufzeitbehauptung ohne Messung. |
| R20 | P2 bis LAN | Webserver bindet Loopback, Hostprüfung/CSRF/CSP, keine Benutzeranmeldung. Gut für lokalen Test, nicht für LAN-Exposition. Keine Reverse-Proxy-Freigabe. |

Positiv: transaktionale Migration mit Vorab-Sicherung, restriktive lokale Backupverwaltung, getrennte Datenpakete, Revisionsprüfung bei Massenaktionen, Cent-Berechnung, klare Unbekannt-/Bedingungsregeln, begrenzte sichtbare Listen, feste Diagnosehosts mit Cooldown und keine automatischen Käufe. Tatsächliche Preisadapter, Live-Qualität, Browser- und Ressourcenabnahme fehlen. Nicht alle fachlichen Invarianten sind unabhängig getestet. Review deckt keine realen Anbieterbedingungen oder Live-Daten ab.

Entscheidung: keine neue Featurewelle. Erst CI grün, dann P0-Daten-/Betriebssicherheit und reale manuelle Testfreigabe; Quellenproben parallel. R03/R05/R07 modularisieren/messen/konsolidieren, keine Komplettneuentwicklung. Vollständige Roadmap mit Originalabschnitten aktualisiert. Keine Änderungen anderer Projekte.

Nachtrag Etappe 27.1: CI 46104164771 für dd2fdcf9 vollständig erfolgreich (233 Python + 5 Node je Matrixlauf, beide Joblogs geprüft). R04/R12/R13 und die implementierten Teilkorrekturen R14/R15 bestätigt. R09: Buchungs- und Vorhabenrevision werden bei tatsächlicher Korrektur atomar erhöht; Kaufkorrektur-Audit bleibt R19. R16: exakte URL mit ungelöster manueller Entfernung (gleiche Herkunft oder keine aktive URL des früheren Vorhabens) wird als Konflikt übersprungen, explizite Zuordnung bleibt möglich; geänderte Identitäts-URLs offen. Neue Regressionen implementiert (77598e6), CI ausstehend. Keine produktive Freigabe.

## Fortlaufender Senior-Review – Etappe 27.2

Basis 09769b90ddcbbc6d8a4c9d24438a79ea2f2800ea; CI 46104952558 vollständig erfolgreich, 237 Python + 5 Node je Matrixlauf, beide Logs geprüft. R09 und exakter R16-Pfad CI-bestätigt. R16 geänderte Produkt-URLs und R19 Audit offen. Neuer Code 96ae4ad; dessen CI noch offen.

| ID | Prio | Nachweis / Befund |
|---|---|---|
| R21 | P1 | data_packages.validate_row lehnt NUL-Text ab, während web_preview /add,/edit, source_links.plan_import, list_import.parse_list und manual_prices.text_value solche Werte teilweise akzeptierten. Isoliertes SQLite-Experiment bestätigt Speicherung. Schreibgrenzen korrigiert, Regression für HTTP und Paketexport ergänzt (96ae4ad); Altbestand und übrige Validierungsparität offen. |
| R22 | P1 | data_packages.valid_int akzeptiert MAX_INT als Revision; SQL revision=revision+1 in store_v2.update_wish und weiteren Mutationen kann REAL erzeugen. Isoliertes SQLite-Experiment bestätigt Typwechsel; vollständiger Projekt-Regressionsnachweis und Mutationsschutz offen. |
| R23 | P1 | store_v2.connect prüft Webmarker nur beim Öffnen. Bereits vor Migration geöffnete Legacy-Verbindung könnte danach update_wish ausführen; konkrete Konkurrenzregression erforderlich. Keine Behauptung eines bereits praktisch reproduzierten Projektfehlers. |

### Abdeckungsmatrix (Inventar fortgeschrieben auf Etappe 27.3)

63 versionierte Dateien, davon 49 Python-, 2 JS-Dateien, 22 separate Testdateien. HTML/CSS/SQL in Python/JS eingebettet; keine separaten Installationsskripte im Tree. CI-Schritt bedeutet nur Ausführung des jeweiligen Skripts in der grünen Basismatrix, keine Aussage zur Zeilenabdeckung. Frühere Teilreviews oben dokumentiert; konservativ bleibt nicht erneut überprüfte Vollabdeckung offen. Keine unabhängige vollständige Datei-, Browser-, Last-, Installations- oder Live-Abnahme. Bei Änderungen erneut prüfen.

| Datei | Geprüfter Commit | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| `.github/workflows/offline-tests.yml` | 73dc58b | neue Testdatei in Matrix aufgenommen | R18/R22 | CI 46106000686 bestätigt; vollständige CI-Sicherheitsprüfung offen |
| `.gitignore` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `AGENTS.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `CLAUDE.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `README.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `ROADMAP.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/KONZEPT.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/OBERFLAECHE.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/PROJEKTVERGLEICH.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/QUELLEN.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/TESTBERICHT.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `docs/ZWISCHENREVIEW.md` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `tools/backup_db.py` | 33ab215 / 67cdc7a | gezielte Dateipolitik-/Snapshot-/Legacy-/Regressionspfade | R17 (frühere Befunde siehe oben) | CI 46159272215/46159323335 bestätigt; Vollreview offen |
| `tools/browser_export.js` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `tools/browser_export.py` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `tools/data_packages.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/extraction_v2.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/import_journal.py` | 338a3fc | statisch gelesen: Vorschauhash, Transaktion, Konfliktjournal | R16 | CI für neue Konflikte offen; Vollreview offen |
| `tools/list_import.py` | 09769b9 → 96ae4ad | statisch gelesen; keine vollständige unabhängige Abnahme | R21 | R21 CI 46105168515 erfolgreich; Vollreview offen |
| `tools/managed_backups.py` | 09769b9 | statisch gelesen; keine vollständige unabhängige Abnahme | R06/R17 | kein eigener CI-Schritt nachgewiesen |
| `tools/manual_prices.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/offer_validation.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/offline_pipeline.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/organization.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/personal_budgets.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/portal_links.py` | 338a3fc | statisch gelesen: Host/Pfad/URL-Kennung | R16/R10 | synthetische Muster; unabhängige Portalabnahme offen |
| `tools/price_probe.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/purchase_history.py` | d57f2f5 | gezielte Ersatzketten-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46149259822 bestätigt; Vollreview offen |
| `tools/purchase_planning.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/review_reminders.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/revision_guard.py` | 73dc58b | neuer zentraler SQL-Ausdruck und Revisionsprüfung | R22 | CI 46106000686 bestätigt |
| `tools/review_v2.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/saved_views.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/source_corrections.py` | 73dc58b | gezielte Revisions-/Transaktionspfade | R22 | CI 46106000686 bestätigt; Vollreview offen |
| `tools/source_links.py` | aa59d23 | gezielte Konflikt-/Vorschau-/Regressionspfade | R16 (weitere frühere Befunde siehe oben) | CI 46106250193 bestätigt; Vollreview offen |
| `tools/source_registry.py` | — | inventarisiert; vollständiger Review offen | — | kein eigener CI-Schritt nachgewiesen |
| `tools/store_v2.py` | 33ab215 / 67cdc7a | gezielte Dateipolitik-/Snapshot-/Legacy-/Regressionspfade | R17 (frühere Befunde siehe oben) | CI 46159272215/46159323335 bestätigt; Vollreview offen |
| `tools/test_backup_now.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_browser_export.js` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_data_packages.py` | 09769b9 → 96ae4ad | statisch gelesen; keine vollständige unabhängige Abnahme | R21/R22 | R21 CI 46105168515 erfolgreich; Vollreview offen |
| `tools/test_import_journal.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_import_selection.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_lifecycle.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_list_import.py` | 09769b9 | statisch gelesen; keine vollständige unabhängige Abnahme | R21 | CI-Schritt 46104952558 |
| `tools/test_managed_backups.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_manual_prices.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_organization.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_personal_budgets.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_portal_import.py` | — | inventarisiert; vollständiger Review offen | — | CI-Schritt 46104952558 |
| `tools/test_purchase_history.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_purchase_planning.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_reminder_store.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_revision_guard.py` | 73dc58b | neue Grenzfall- und Rollbacktests | R22 | CI 46106000686 bestätigt |
| `tools/test_saved_views.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_source_corrections.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_source_links.py` | 09769b9 (Basis vorheriger Etappe) | gezielte Pfade in Etappe 27.1 | R09/R16 | CI-Schritt 46104952558; Vollreview offen |
| `tools/test_source_registry.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/test_web_preview.py` | 09769b9 | gezielte statische Pfade | R02/R04/R21 | CI-Schritt 46104952558 |
| `tools/test_web_schema.py` | 33ab215 / 67cdc7a | gezielte Dateipolitik-/Snapshot-/Legacy-/Regressionspfade | R17 (frühere Befunde siehe oben) | CI 46159272215/46159323335 bestätigt; Vollreview offen |
| `tools/web_preview.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/web_schema.py` | 33ab215 / 67cdc7a | gezielte Dateipolitik-/Snapshot-/Legacy-/Regressionspfade | R17 (frühere Befunde siehe oben) | CI 46159272215/46159323335 bestätigt; Vollreview offen |
| `tools/wish_lifecycle.py` | 86ad197 | gezielte Varianten-/Preisfilter-/Audit-/Migration-/Paket- bzw. Regressionspfade | R19 (frühere Befunde siehe oben) | CI 46158866520 bestätigt; Vollreview offen |
| `tools/wish_store.py` | 33ab215 / 67cdc7a | gezielte Dateipolitik-/Snapshot-/Legacy-/Regressionspfade | R17 (frühere Befunde siehe oben) | CI 46159272215/46159323335 bestätigt; Vollreview offen |

Nächste Reviewblöcke: Datenbankmutationen/Revisionen und Paket-/Backupgrenzen; Offline-Extraktion/Identität; HTTP/UI/Import/Quellen; Testarchitektur/CI; Dokumentation und reale Ressourcen-/Betriebsabnahme. Prioritäten verbindlich in ROADMAP.md. Matrix nach jedem Abschnitt fortschreiben.

Etappe 27.3: R21-Teilkorrektur CI 46105168515 bestätigt (238 Python + 5 Node je Matrixlauf), 46105237971 ebenfalls erfolgreich. R22: alle erfassten Revisionsinkremente nutzen NEXT_REVISION; im ungültigen/exhausted Fall führt NOT NULL zur atomaren Ablehnung. Backup-Inspektion prüft Typ und Bereich aller fünf Tabellen sowie import_batches.target_revision. MAX_INT als letzte exakte Revision weiterhin exportierbar. R23: Legacy-CRUD-Helfer prüfen Webmarker unter BEGIN IMMEDIATE, nicht nur beim Öffnen; Legacy-Initialisierung liest Version erneut unter Sperre. Neue Regressionen im CI, Ergebnis noch offen. Keine Änderung an Schema 10/Paket 7, kein automatisches Umschreiben von Beständen, keine Zusicherung gegen beliebige externe SQLite-Schreibprogramme. Vollständige unabhängige Abnahme weiterhin offen.

Etappe 27.4: R22/R23 final bestätigt (338a3fc, CI 46106000686, 244 Python + 5 Node je Matrixlauf). R16 erweitert: bekannte Portal-Kennungen werden ausschließlich als Hinweis auf Konflikte mit entfernten Belegen oder inaktiven Vorhaben verwendet. Vollständige URL/Herkunft bleibt maßgeblich, ausdrückliche Zuordnung möglich, keine automatische Zusammenführung/Reaktivierung. Ein Scan je Importseite über relevante historische bzw. inaktive Belege (kein Netzwerk, keine Schemaänderung); Skalierbarkeit bei großen Beständen nicht gemessen, dauerhafte Kennungsindizes und unabhängige Identitätsprüfung verbleiben R05/Etappe 31/32. Vier neue Tests, CI offen. Nächster Schwerpunkt R19: auditierbare Kauf-/Preis-/Angebotskorrekturen. Vollständige unabhängige Prüfung und praktische Abnahme weiterhin offen.

Etappe 27.5: CI 46106250193 bestätigt R16-Portal-Konfliktschutz, 248 Python + 5 Node je Matrixlauf. R19 Teilkorrektur Kaufhistorie: purchase_changes ab Schema 11, persönliche Pakete v8, alte Formate lesbar. Audit von Cashback/Storno/Wiederaufnahme, No-op ohne Beleg, atomare Revisionen, Prüfung der vorhandenen Kette einschließlich Endzustand, paginierte Anzeige. Frühere Revisionen ohne Beleg bleiben ausdrücklich unbelegt; keine manipulationssichere Auditierung und keine automatische Rekonstruktion. Andere Buchungsfelder sowie Preis-/Varianten-/Angebotskorrekturen bleiben offen. Zwei neue Testmethoden und angepasste historische Fixtures, CI 46106767936 offen. Reviewmatrix fortgeschrieben, keine vollständige unabhängige Abnahme. Inventarzahl unverändert (63 Dateien).

Etappe 27.6: R19 Kaufkorrekturhistorie CI 46106832972 bestätigt (250 Python + 5 Node je Matrixlauf). Zweiter Teil R19: append-only observation_changes, Ausschlussstatus aus letzter Revision, keine Löschung/Änderung der Rohbeobachtung, explizite Begründung/Bestätigung, alle vier Preisabfragen konsistent angepasst, gemeinsame Vorhabenrevision atomar, paginierte Historie. Schema 12, persönliche Pakete 9; alte Formate lesbar. Timestamp-Obergrenze bei manueller Beobachtung an Paketgrenze angepasst. SQL-Filter nutzt Primärschlüssel (observation_id, revision_after), Laufzeit bei größeren Datenbeständen ungemessen. Drei neue Testmethoden, CI 46108636867 offen. Angebots-/Variantenkorrektur, direkte weitere Kaufkorrekturen und vollständige unabhängige Abnahme offen. 63 Dateien unverändert. Keine manipulationssichere Auditierung gegen fremde SQL-Programme.

Etappe 27.7: R19 Beobachtungsausschluss CI 46108680877 bestätigt (253 Python + 5 Node je Matrixlauf). Angebotspause, Wiederaufnahme und sachlicher Ersatz über offer_changes; alte Preisbeobachtungen unverändert. Pausiert: nur aktuelle Vergleiche ausgeschlossen; invalid: auch historische Tiefs ausgeschlossen; neue Angebotserfassung ohne alte Beobachtungen. Kein automatisches Zusammenführen oder Reaktivieren. Atomare gemeinsame Vorhabenrevision, revisionsgebundene Webformulare, Auditkette in Backup/Paketprüfung. Schema 13/Paket 10, Altformate 1–9 lesbar. Drei neue Testmethoden; CI 46148953501 offen. Varianten- und weitere Kaufkorrekturen offen. SQL-Zusatzfilter und Detailseiten noch nicht unter Last/real im Browser geprüft; Audit nicht gegen vollständige externe SQL-Löschung manipulationssicher. Inventar unverändert (63 Dateien).

Etappe 27.8a: R19 Angebotspause/-ersatz CI-bestätigt (46148953501/46149008282, 256 Python + 5 Node je Matrixlauf). Kauf-Ersatzbuchungen als lineare Kette: Original unverändert bis auf revisionsgebundenes Storno, neue Buchung mit ursprünglichem Schätzsnapshot, atomare Auditverbindung, höchstens eine aktive Buchung pro Kette, Wiederaufnahme nur ohne anderen aktiven Eintrag, keine weiteren Ersetzungen eines Nicht-Endknotens. Inspektion der Verbindungen und Summeninvariante, Paket 11/Schema 14, alte Formate lesbar. Drei neue Testmethoden; CI 46149196423 offen. Variantenkorrektur bewusst getrennt (27.8b): gemeinsame Varianten und historische Preisbelege benötigen eigenen Schutz. Keine nachträgliche Rekonstruktion alter Ersatzbeziehungen, kein Schutz gegen vollständige externe SQL-Löschung. Kein vollständiger lokaler Lauf, keine reale Browser-/Lastabnahme. Inventar unverändert (63 Dateien).

Etappe 27.8b: R19 Kauf-Ersatzketten CI 46149259822 bestätigt (259 Python + 5 Node je Matrixlauf). Varianten-Audit auf Vorhaben/Variante, Ausschluss/Wiederaufnahme und Ersatz ohne Übertragung von Angeboten/Preisen. Globale Variante und andere Vorhaben unverändert, Korrekturbelege und Originalhistorie lesbar, Mutationen bei ausgeschlossener Zuordnung abweisen, aktuelle und historische Preisfilter konsistent angepasst. Schema 15/Paket 12, Formate 1–11 lesbar. Drei neue Testmethoden, CI 46158803191 offen. Keine globale Metadatenkorrektur, keine Wiederverwendung belegter GTINs/automatische Zusammenführung; Etappe 32. Stale Angebots-/Beobachtungskorrekturformulare nach Ausschluss und Wiederaufnahme übergreifend weiter prüfen, Erfassungsformulare bereits revisionsgebunden. SQL-Zusatzkosten, Detailgrenzen, unabhängige Browser-/Lastabnahme offen. Inventar unverändert (63 Dateien). Keine manipulationssichere externe Auditierung.

Etappe 27.9a: R19 Variantenkorrektur CI 46158866520 bestätigt (262 Python + 5 Node je Matrixlauf). R17 Dateipolitik: 33ab215 gemeinsame private DB-/Sidecar-/Elternverzeichnisprüfung in Web/Legacy/Snapshot; keine eigenmächtige Bestandsrechteänderung, vertrauenswürdige Vorfahren und gleichberechtigte Prozesse vorausgesetzt. 67cdc7a korrigiert Testfixture nach CI 46159224068 (fremde DB 0644 löste neue Schutzgrenze statt Schemafehler aus). Korrektur-CI 46159272215 und 46159323335 erfolgreich; keine praktische Installations-/Restore-Abnahme. Inventar +1 Python-Datei (64 Dateien, 50 Python, 2 JS, 22 Testdateien). Neue Dateizeile ergänzt; volle unabhängige Abnahme ausstehend. Nächster Schwerpunkt R15/R21 Paket-/Schreibvalidierung und R19 stale Korrekturformulare.

| Datei | Commit | Prüftiefe | Befund | Status |
|---|---|---|---|---|
| `tools/private_files.py` | 33ab215 | Implementierung und gezielte statische Prüfung | R17 | CI 46159323335 bestätigt, lokale Abnahme offen |

Stand 27.9a bestätigt: 64 versionierte Dateien, 50 Python, 2 JS, 22 separate Testdateien; web_preview.py 129161 Bytes. Beide CI-Jobs 46159323335 mit je 264 Python + 5 Node erfolgreich (538 Ausführungen). R19-Kernkorrekturen CI-bestätigt, globale GTIN/Identität Etappe 32 und veraltete Korrekturformulare 27.9c bleiben offen. R17-Dateipolitik CI-bestätigt, weitere Integritäts-/Restore-Grenzen offen. Keine Gleichsetzung von Inventar, CI, unabhängiger Prüfung und praktischer Abnahme. Nächster Schwerpunkt R15/R21 (27.9b).

## Etappe 27.9b.1 – Schreib-/Paketparität (R15/R21)

Basis 09ed3e226d6fdabad2946dd533c404fb21470238; CI 46159691994 abgeschlossen, beide Matrixjobs erfolgreich. Gezielter Vergleich, kein abgeschlossener Gesamtdateireview.

| Feld / Pfad | Vorherige Abweichung zur Paketgrenze | Teilkorrektur / Rest |
|---|---|---|
| wishes.title / wish_store.add_wish, store_v2.update_wish, Web add/edit | Legacy akzeptiert >2048 Zeichen und NUL (SQLite CHECK prüft nur nichtleer); Paket lehnt ab | gemeinsame Textgrenze, nichtleer nach strip, UTF-8, kein NUL |
| wishes.notes / store_v2.update_wish, Web | Legacy akzeptiert >10000 oder NUL | gemeinsame Grenze, Leertext erlaubt |
| products.manufacturer/model, variants.description / Legacy add_variant/add_existing_variant, manuelle Preise | Legacy akzeptiert >200, NUL; Paket lehnt ab | gemeinsame Textgrenzen, bestehende Strip-Semantik beibehalten |
| wishes.target_cents / Legacy create/edit | bool/negativ bereits abgewiesen, >SQLite MAX_INT erst beim Binden | exakte Integergrenze 0..2^63-1 oder NULL; niedrigere Web-Formulargrenze bleibt; keine Änderung bestehender zulässiger Pakete |
| wish_lifecycle.reviewed_at, wish_decisions.decided_at / decide | injizierbarer Zeitstempel ungeprüft (negativ oder REAL speicherbar) | exakter int 0..253402300799 vor Writer-Lock |
| Paketdiagnose | generische Zeilenfehler | Tabellenname und 1-basierte Zeilennummer ohne private Feldwerte |

Isoliertes SQLite-Experiment mit originalen Schemaausschnitten bestätigt Speicherung eines 2049-Zeichen-Titels, eines NUL-Titels und reviewed_at=-1. Kein vollständiger lokaler Projektlauf (DNS/Checkout nicht verfügbar). Neue Regressionen für Legacy-Migration, Grenzwerte, fehlgeschlagene Writes, separate Restore-Rundreise und unveränderten nicht exportierbaren Altbestand; CI ausstehend. Vollsicherungen bleiben bewusst von JSON-Kapazitätsgrenzen und dieser Teilvalidierung getrennt; keine automatische Reparatur. Restprüfung: Importjournal-Statistik/Quellenchecks und Zeitgrenzen, übrige IDs/Revisionen, alle weiteren fachlichen Invarianten, Altbestandsdiagnose und Schema-/Restore-Parität. R15/R21 offen.

| Datei / Komponente | Geprüfte Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/field_validation.py (neu) | 27.9b.1 | gezielte statische Änderung | R15/R21 | CI ausstehend |
| tools/wish_store.py, tools/store_v2.py | 09ed3e2 | gezielte CRUD-/Schema-Pfade | R15/R21/R23 | Regressionen eingereicht; Vollreview offen |
| tools/manual_prices.py, tools/web_preview.py | 09ed3e2 | gezielte Textschreibpfade | R21 | CI ausstehend; übrige Pfade offen |
| tools/wish_lifecycle.py | 09ed3e2 | gezielte Entscheidungsschreibpfade | R15 | CI ausstehend |
| tools/data_packages.py, tools/test_data_packages.py | 09ed3e2 | Pakettext-/Zeitgrenzen und neue Regressionen | R15/R21 | CI ausstehend, übrige Invarianten offen |


27.9b.1 Abschluss: [CI 46161140595](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46161140595) für b160852b81abbce07bbf2d69be57d5a06483e024, beide Matrixjobs erfolgreich; beide Joblogs mit je 267 Python + 5 Node (544 Ausführungen) geprüft. 65 versionierte Dateien, 51 Python, 2 JS, 22 separate Testdateien. Vollreview weiter offen.

## Etappe 27.9b.2 – neue Teilbefunde

| ID | Prio | Feld / Schreibpfad | Befund / Maßnahme |
|---|---|---|---|
| R24 | P1 | source_registry.reserve/finish, source_checks | Ungültige Zeit-/Dauer-/Statuswerte konnten in SQLite gespeichert werden, aber sync-Paket scheitert. Gemeinsamer Validator mit Paket, Start-/End-/Cool-down-Bereich, exakter int, HTTP-Status nur für HTTP-Quelle. Fehler vor Write; rückwärts springende Systemzeit wird nicht als falscher erfolgreicher Abschluss gespeichert; bestehender Lease-Recovery bleibt. Praktische Uhr-/Altbestands-/Snapshot-Prüfung offen. |
| R25 | P1 | import_journal.create, import_batches | Ungeprüfte Zähler (negative Werte, SQLite-Affinität, widersprüchliche Summen). Parservertrag total = row_count + duplicates + rejected, exakt int, je 0..2000 (total/row_count mindestens 1); gemeinsamer Validator vor Write und Paketannahme. Falsche historische Zähler nicht automatisch reparieren; explizite Diagnose. |
| R21 (Teil) | P1 | source_links.checked_url/plan_import, list_import.parse_list | Gemeinsame Titel-/Quellen-/URL-Textgrenzen inkl. UTF-8 vor Identitätsprüfung; Parser lehnt Surrogates ab. Direktes Importziel: positive int-ID und nichtnegative exakte int-Revision im SQLite-Bereich. |

Isoliertes SQLite-Experiment mit Schemaausschnitten bestätigt u. a. negative Journalzähler und fake-Diagnosestatus, Ende vor Beginn, negative Dauer, HTTP-Code bei TLS-Quelle. Kein kompletter lokaler Checkout. Zusätzliche Regressionen in test_data_packages.py; CI ausstehend. Keine Schema-/Paketversionsänderung; keine Änderung regulär vom Parser erzeugter Zähler. Semantische Altbestands-/Vollsicherungsdiagnose bleibt offen.

| Datei | Geprüfte Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/source_registry.py | b160852 | gezielte Diagnose-/Mutationspfade | R24 | Regression eingereicht; Vollreview offen |
| tools/import_journal.py | b160852 | gezielte Create-/Statistikpfade | R25 | Regression eingereicht; übrige Journalinvarianten offen |
| tools/source_links.py, tools/list_import.py, tools/field_validation.py | b160852 | gezielte skalare Schreib- und Parsergrenzen | R21/R25 | CI ausstehend; Vollreview offen |
| tools/data_packages.py, tools/test_data_packages.py | b160852 | gezielte Sync-/Journalvalidierung und Regressionen | R24/R25 | CI ausstehend; übrige Invarianten offen |

27.9b.2 bestätigt: CI [46161413346](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46161413346), beide Joblogs geprüft, 270 Python + 5 Node je Matrixlauf (550 Ausführungen). R24/R25 Teilkorrekturen bestätigt, Restaufgaben offen.

## Etappe 27.9b.3 – R26

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R26 | P1 | Export prüfte nur decode, nicht frisches Schema und fachliche inspect-Invarianten; direkte mutable Paketdicts konnten decode umgehen. Persönlicher Export prüft den tatsächlich erzeugten Datensnapshot in privater temporärer DB außerhalb der Live-Lesesperre; direkte Vorschau/Restore/Insert revalidieren, Sequenzduplikate und zu niedrige Floors abweisen. Keine Änderung des Formats. |
| R15/R21 | P1 | Read-only CLI-Felddiagnose für aktuelles Web-Schema mit privater Dateiprüfung, Zeitlimit, Paketprojektion (keine Preview-Secrets), begrenzten anonymisierten Beispielen, unabhängig von JSON-Byte-/Zeilenlimits. Keine Reparatur, Migration oder Garantie vollständiger Restorefähigkeit. |

Isoliertes SQLite-Experiment: überlanger Titel trotz integrity_check=ok; bool-ID/Revision bindbar (weiterer Schreibpfadbefund noch offen). Kein kompletter lokaler Projektlauf. Neue Tests für Restore-Invarianten vor Export, mutable Paketdicts, read-only Diagnose unabhängig von Kapazität und Erhalt der Vollsicherung. CI ausstehend. Mehraufwand der privaten Export-Probewiederherstellung in R05/R18 messen. R17/R19/R06 und Schema-/Snapshot-Prüfungen bleiben 27.9c.

| Datei | Geprüfte Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/data_packages.py, tools/test_data_packages.py | 9f4a9be | Export-/Decode-/Restore-/Diagnosepfade, gezielte Regressionen | R26/R15/R21 | CI ausstehend; Vollreview offen |

| R27 | P1 | Direkte Legacy-/Fach-IDs und Revisionen teils ohne exakte Typ-/Bereichsprüfung; isoliertes SQLite-Experiment bestätigt True/False als ID 1/Revision 0. Korrektur in wish_store, store_v2, wish_lifecycle, manual_prices, organization, saved_views, personal_budgets, source_corrections und import_journal mit gemeinsamem valid_int; optionale Preisrevisionen geprüft und nichttextuelle falsy GTIN nicht als unbekannt behandelt. Neue Regression mit unverändertem iterdump. CI und übrige Pfade offen. |

R27: gezielte statische Prüfung der genannten Mutationspfade auf Basis 9f4a9be; keine vollständige Datei-/HTTP-/Praxisabnahme. Bereits typgeprüfte Kauf-/Planungs-/Wiedervorlagepfade auf obere ID-Grenzen separat nachprüfen. Keine Änderung der MAX_INT-Revisions-Rollbacksemantik.

27.9b.3 bestätigt: CI 46161869558 (273 Python + 5 Node je Matrixlauf) und 46161945200 (274 + 5 je Matrixlauf, 558 Ausführungen), alle vier Joblogs ohne Fehler geprüft. R26/R27 Teilkorrekturen bestätigt, Restaufgaben bleiben offen.

## 27.9c.1 – R28 und R27-Rest

| ID | Prio | Befund und Korrektur |
|---|---|---|
| R28 | P1 | Angebots-/Beobachtungskorrekturen prüften nur Objekt-Revision und aktuelle aktive Variante; nach Ausschluss/Wiederaufnahme blieb alte Formularrevision wirksam. GET bindet nun die vorhabenspezifische Zuordnungsrevision aus derselben Lesetransaktion; POST verlangt sie ausdrücklich; Fachfunktionen prüfen sie unter BEGIN IMMEDIATE vor jeder Änderung. Geteilte Variante: andere Zuordnung bleibt unabhängig; Angebots-/Beobachtungsänderungen wirken weiterhin global. Direkte nichtinteraktive Altaufrufer behalten optionalen Parameter. |
| R27 | P1 | Kaufhistorie (record/correct/replace), Kaufplanung und Wiedervorlage prüften Typ, aber nicht stets SQLite-Obergrenze. Gemeinsames valid_int vor Mutation; MAX_REVISION für lesbare/no-op Revision und bisherige atomare Überlaufsemantik erhalten. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| manual_prices, web_preview, test_manual_prices | 2ec2669 | gezielte Korrekturformulare, Zuordnungsrevision, Writer-Lock und HTTP-/Zweiverbindungsregression | R28/R19 | eingereicht, CI offen; Gesamtdateireview offen |
| purchase_history, purchase_planning, review_reminders, test_revision_guard | 2ec2669 | obere ID-/Revision-Grenzen in Mutationspfaden | R27 | eingereicht, CI offen |

Keine Schemaänderung. Keine vollständige lokale Testausführung. Schema-/Indexprüfung, Sicherungs-/Restoreinvarianten und praktische Browserabnahme bleiben offen.

## 27.9c.2 – R29

| ID | Prio | Befund und Korrektur |
|---|---|---|
| R29 | P1 | Gleichbleibende Versionsmarker und Tabellenmenge erlaubten fehlende bzw. manipulierte Indizes/Spalten/FKs/CHECKs sowie zusätzliche persistierte Views/Trigger. Für Web-Schema 15 wird eine ausschließlich aus dem gemeinsamen Migrations-DDL in RAM gebaute Referenz der main.sqlite_master-Objekte mit tatsächlichen Objekten verglichen. SQL-Tokenvergleich ignoriert Leerraum und unquoted ASCII-Wort-Großschreibung, aber nicht Stringliterale, Quoting, Operatoren, Prädikate oder Constraints. SQLite-interne Objekte ausgenommen, TEMP-Objekte nicht Teil von main. Bei Abweichung konservativ abweisen, nicht reparieren. |

Prüftiefe: web_schema.py, backup_db.py und test_web_schema.py (Basis 4098a10), gezielte Layout-, Migrations-, Inspect- und Snapshot-Pfade. Kein vollständiger unabhängiger Review. Testfälle mit gültigem Marker und integrity_check=ok, fehlendem/falschem Index, zusätzlicher Spalte/View/Trigger sowie geänderter FK-/CHECK-DDL; kein Snapshot veröffentlicht, Quelldatei unverändert. Historische Layouts vor Web-Schema 15 weiterhin mit bisheriger Layoutprüfung; reale Upgrades und Kosten des aktuellen Vergleichs auf Zielhardware offen. DDL-Vergleich ist kein Sandboxschutz gegen gleichberechtigte lokale Prozesse. Keine Schemaänderung oder Migration für vorhandene reguläre v15-Dateien. CI ausstehend.

27.9c.1 CI 46162649665 bestätigt (277 Python + 5 Node je Matrixlauf); 27.9c.2 CI 46162806472 bestätigt (279 + 5, 568 Ausführungen), beide Jobs jeweils geprüft.

## 27.9c.3 – R30

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R30 | P1 | Historische Layouts konnten vor der Sicherung/DDL nur über Tabellenmenge und Marker geprüft werden. Gemeinsame check_layout/Strukturprüfung auch im Backup-Inspect; Legacy v1 aus SCHEMA, Legacy v2 und Web 1–14 aus dem zulässigen Tabellen-/Index-Subset des vertrauenswürdigen Schemas. Referenz bleibt unabhängig von simulierten Migrationsfehlern. Konservative Ablehnung bei Abweichung, kein automatisches Reparieren. |

| Datei | Basis | Prüftiefe | Befund | Status |
|---|---|---|---|---|
| web_schema, backup_db, test_web_schema | 9222b62 | historische Layouts, Preflight, Migration/Snapshot und injizierte Fehler | R30/R29/R06 | eingereicht; CI offen |

Synthetische Fixtures für Web 1–14 entstehen durch Entfernen späterer Komponenten vom aktuellen vertrauenswürdigen Schema. Das prüft die vorgesehenen additiven Layouts, ersetzt nicht reale historische Originaldateien oder unabhängige Abnahme. Keine Versionsänderung; abweichendes DDL (auch benutzerdefinierte persistente Objekte) wird konservativ abgewiesen. Keine vollständige lokale Ausführung.

## 27.9c.4 – R31/R32

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R31 | P1 | Automatische Pre-Migration-Snapshots hatten anders als GUI-Backups keine Größen-/Zeit-/Anzahlgrenzen. Unter bestehendem Writer-Lock je Datenbank 128 MiB, 30 s und höchstens 30 Kopien (auch ungültige passende Einträge zählen); bei Überschreitung vor DDL abbrechen. Keine automatische Pruning-/Löschlogik. |
| R32 | P1 | Nach erfolgreichem Hardlink und fehlgeschlagenem Verzeichnis-fsync blieb ein sichtbares Ziel trotz Fehler; temporärer Link wurde erst nach fsync entfernt. Ziel und Sidecars unmittelbar vor Publikation erneut prüfen, temporären Link vor Verzeichnis-fsync entfernen, bei Fehler nur eigenen Inode zurücknehmen und erneut syncen; ungewisse Bereinigung melden. Kein Überschreiben fremder Zieldateien. |

| Datei | Basis | Prüftiefe | Befund | Status |
|---|---|---|---|---|
| web_schema, backup_db, test_web_schema, test_backup_now | 7970d2f | Migrationsgrenzen, Snapshot-Publikation, injizierte Fehler/Races | R31/R32/R06/R17 | eingereicht, CI offen |

Grenzen konservativ entsprechend GUI-Backups gewählt, keine Leistungszusage auf schwacher Hardware. Testfehler sind injiziert, kein reales ENOSPC oder SIGKILL. Prozessabbruch zwischen Link/Unlink und Verzeichnis-fsync kann private verwaiste Einträge hinterlassen; manuelle Untersuchung statt automatischer Bereinigung. Größere Datenbanken benötigen einen separat geprüften Upgradepfad. Kein Schemawechsel.

27.9c.3 CI 46164082968 bestätigt (282 Python + 5 Node je Matrixlauf); 27.9c.4 CI 46164175990 bestätigt (285 + 5, 580 Ausführungen); alle vier Joblogs geprüft.

## 27.9c.5 – R33

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R33 | P1 | iterdump gibt unterschiedliche TEXT-Werte nach NUL mit identischem SQL-Literal aus (isoliert reproduziert). Restore-Vergleich nun typ-/längengerahmt in einer Lesetransaktion mit geordnetem Schema, rowid und sämtlichen Werten einschließlich SQLite-Sequenzen. Belege mit Digest-Version 2 und erweitertem Fingerprint (Gerät, Inode, Größe, mtime, ctime); alte Belege sichtbar, aber nicht aktuell. Kein Schutz gegen privilegierte Manipulation oder gleichberechtigte Prozesse zugesichert. |

| Datei | Basis | Prüftiefe | Befund | Status |
|---|---|---|---|---|
| managed_backups, test_managed_backups | 7498388 | Restore-Vergleich, Belegversion, Altbestand NUL/BLOB, Sequenzen, Fingerprint | R33/R06 | eingereicht, CI offen |

Keine Änderung der DB oder des JSON-Paketformats. Digestvergleich setzt die unterstützten rowid-Tabellen voraus. Keine vollständige lokale Ausführung, keine Praxisabnahme.

## 27.9c.6 – R34

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R34 | P1 | Journalprüfungen ließen inkonsistente Abbruchsuffixe, gebrochene Zielzuordnungen und nichtganzzahlige Positionen zu; fehlerhafte Vorschauhashlisten konnten außerdem Ausnahmen außerhalb des erwarteten Validierungspfads auslösen. Gemeinsame strukturelle Prüfung vor Preview/Apply/Cancel und Inspect, typ-/längen-/formatgeprüfte Hashliste vor bestätigter Übernahme, globaler Duplikatcheck vor Insert. Rein transiente Fehler bleiben sicherbar und per ausdrücklicher neuer Vorschau ersetzbar; skalare Altbestände getrennt diagnostizieren. |

| Datei | Basis | Prüftiefe | Befund | Status |
|---|---|---|---|---|
| import_journal, backup_db, test_import_journal | 0dab75c | Journalzustände, Zielbindung, Hashliste, Duplikate, Snapshot-Pfad | R34/R25 | eingereicht, CI offen |

Keine Schema-/Paketversionsänderung, keine Reparatur vorhandener Daten, keine lokale Vollausführung. Historische Daten und reale Abnahme offen.

27.9c.5 CI 46166757968 bestätigt (287 Python + 5 Node je Matrixlauf); 27.9c.6 CI 46166861430 bestätigt (290 + 5, 590 Ausführungen), vier Joblogs geprüft.

## 27.9c.7 – R35/R36

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R35 | P1 | Alte ungültige Quellenzeiten konnten Einstellungen blockieren oder Cool-down verfälschen; laufender Worker bei rückwärts springender Uhr blieb mit Fehlermeldung als laufend stehen, abgelöster Worker meldete dennoch finished. Historische Werte vor Anzeige/Reserve prüfen, nur Anzahl und bekannte IDs melden, Netzabfragen blockieren, Vollsicherung erhalten; Rückwärtsuhr als internal_error mit konservativer Startzeit-Untergrenze/Retry-After, abgelösten Worker melden. Finish prüft vorhandenen Lease unter Writer-Lock. |
| R36 | P1 | Reverse-Ankerprüfung für source_evidence fehlte; Restore eines überholten Remove-Audits konnte Snapshot-Inspect bestehen. Beide Invarianten ergänzt, bewusst keine Alternationspflicht für wiederholte Entfernung nach explizitem Reimport. |

Prüftiefe: source_registry, source_corrections, backup_db, web_preview und betroffene Tests (Basis 2a05d68), gezielte Pfade, nicht vollständiger Dateireview. Historische Diagnosewerte werden nicht verändert. Netzblockade bis zur ausdrücklichen Altbestandsprüfung; tatsächlicher Korrekturpfad, Uhrsprünge auf Zielhardware, echte historische Daten und weitere Auditpfade offen. Keine Schemaänderung. CI ausstehend.

## 28.1a – R03/R37

| ID | Prio | Befund / Maßnahme |
|---|---|---|
| R03 | P1 | Erste Auslagerung von acht gemeinsamen Darstellungshilfen (web_common.py) und drei Einstellungsrenderern (web_settings.py) aus web_preview.py. Explizite Imports und kompatible Re-Exports, unveränderte Routen und HTTP-Mutationsgrenzen. Keine allgemeine Framework-/Shared-Core-Pflicht. |
| R37 | P2 | Temporäre Sicherungsnamen waren im Betriebsstatus nicht sichtbar. Ausschließlich Namenszählung in Datenbankordner (ordnerweit) und eigenem Backupordner, ohne Inhalt/Folgen von Symlinks, ohne Löschung. Laufende Operationen nicht von Crashresten unterscheidbar; als solche bezeichnet. |
| R35 | P1 | Einstellungsdarstellung verwendet eine einzige validierte SELECT-Ergebnismenge statt zwei zeitlich getrennten Reads. |

| Datei | Basis | Prüftiefe | Status |
|---|---|---|---|
| web_common.py, web_settings.py | 5c86da1 | neue Modulgrenzen/Imports/übernommene Renderer, Regression für öffentliche Re-Exports | eingereicht, CI offen |
| web_preview.py | 5c86da1 | gezielte Auslagerung, Kompatibilität der Handler | R03 teilweise; Gesamtmonolith offen |
| managed_backups.py, source_registry.py, test_managed_backups.py, test_web_preview.py | 5c86da1 | temporäre Artefaktnamen, konsistenter Diagnose-Read, Regressionen | R37/R35 eingereicht |

Weitere Fachrenderer und HTTP-Handler getrennt auslagern, Baseline vor Optimierungen, keine pauschale Performancezusage. Keine Schema-/Paketänderung, kein realer Browser-/Crash-Test, keine lokale Vollausführung.

R36-Testkorrektur (Basis e866fdf): beide CI-Läufe 46167377013/46167469798 rot, da die bestehende FK-Definition source_evidence.url REFERENCES imported_links(url) den simulierten Defekt schon beim DELETE verhindert. Der zusätzliche Reverse-Anker-Inspect ist somit eine gezielte Fehlermeldung für beschädigte/extern bearbeitete Dateien, kein bislang fehlender Schutz bei normalen FK-aktiven Schreibzugriffen. Test prüft erst reguläre FK-Ablehnung und danach Inspect unter transaktional aufgeschobenen FK-Prüfungen, mit Rollback. Produktionscode unverändert.

## 28.1b/c – R03: Preise, Kaufhistorie und Planung

13 Renderer unverändert aus web_preview.py nach web_prices.py (5), web_purchases.py (4), web_planning.py (4) verschoben. INTENTS/RESEARCH in web_common.py als gemeinsame UI-Labels; explizite kompatible Re-Exports. Keine Änderung der Routen, Transaktionen, SQL-Statements, Preisberechnungen oder Formfelder. Mutationen bleiben beim HTTP-/Fachlayer. Neue Prüfung der Re-Exports und read-only Renderer mit query_only und unverändertem Dump; vorhandene fachliche HTTP-/Korrekturtests weiterhin maßgeblich. Basis 16b58ee; CI offen. R03 teilweise, weitere Auslagerung und Baseline/Ressourcenmessung offen.

| Datei | Zeilen (inkl. abschließendem Zeilenumbruch) | Status |
|---|---:|---|
| web_preview.py | 1075 (vorher 1425) | Teilmodularisierung |
| web_prices.py | 154 | neuer Renderer |
| web_purchases.py | 88 | neuer Renderer |
| web_planning.py | 127 | neuer Renderer |

Keine vollständige lokale Ausführung oder praktische Browserabnahme; keine Leistungszusage aus Zeilenzahlen.

CI nach R36-Fixture-Korrektur 46167728162 bestätigt (295 Python + 5 Node je Matrixlauf), 28.1b/c CI 46167794199 bestätigt (296 + 5, 602 Ausführungen), vier Joblogs geprüft.

## 28.1d–f – R03

23 Funktionen und WISH_COLUMNS in web_organization.py (7), web_import.py (6), web_wishes.py (10 Funktionen einschließlich Datenabfrage für Detailvorschau; WISH_COLUMNS als Konstante) ausgelagert. Import-Preview schreibt wie zuvor einen transienten Token innerhalb der vom Handler gehaltenen Transaktion, jetzt expliziter CSRF-Parameter; keine neue Transaktionsgrenze. Sonstige Renderer lesen nur, Bulk-Auswahlparser bleibt unverändert. Routen/SQL/Formfelder unverändert. Basis 1a34b67. Hauptdatei 1075 → 659 Zeilen (split, inkl. abschließendem Umbruch); Organisation 103, Import 122, Vorhaben 220. Re-Exports und query_only-Regression sowie GET-Routen eingereicht; CI offen. Weitere HTTP-Grenzen/Performance/Praxisabnahme offen. Keine lokale Vollausführung.

28.1d–f Testkorrektur: CI 46168148839 rot; bulk_org_form nutzt org.preview_bulk mit BEGIN IMMEDIATE, query_only weist bereits die Reservierung ab. Test trennt diesen Pfad von den rein lesenden Renderern und prüft unveränderten Dump und beendete Transaktion. Importvorschau ist weiterhin der ausdrücklich schreibende Token-Pfad. Keine Änderung der fachlichen Transaktionen; CI erneut offen.

## 28.1g.1 – R03/R02

HTTP-Transport und Formulardekodierung in tools/web_http.py ausgelagert. BoundedHTTPServer und bisherige Grenzkonstanten bleiben re-exportiert, lokale Handler-Basisklasse übernimmt Antwortheader, Host-Prüfung, Timeout und Redirect. Formularparser behält Routenlimits, erlaubte Mehrfachfelder, Uploadparser und CSRF-Prüfung; strukturierte FormRequestError erhält bisherige Statuscodes/Antworttexte. Anwendungsrouten und Schreibtransaktionen bleiben unverändert. Hauptdatei 659 → 566 Zeilen (split, inkl. abschließendem Umbruch), web_http 119. Neue Regression zu Transportgrenzen, CSRF, Headern und unverändertem Datenbestand bei abgelehnten Requests. CI offen; reale LAN-/Lastabnahme und weitere Routing-/Zustandsgrenzen offen. Keine lokale Vollausführung.

28.1d–f nach Fixture-Korrektur CI 46168241167 bestätigt (297 Python + 5 Node je Matrixlauf); 28.1g.1 CI 46168326156 bestätigt (298 + 5, 606 Ausführungen); vier Joblogs geprüft.

## 28.1g.2 – R03/R02

GET-Routing in web_get.py, POST-Routing in web_post.py, Paket-/Sicherungsrouten in web_storage_routes.py, expliziter serverlokaler Zustand in web_state.py. Host-/Form-/CSRF-Prüfung bleibt vor POST-Dispatch, bestehende Paket- und Organisationslocks, Token-Lebensdauer, SQL, Transaktionen, Statuscodes und Redirects bleiben erhalten. ServerState erhält je Instanz eigene Locks, Dictionaries und CSRF-Token; neue Regression mit zwei lokalen Servern auf gleicher DB (fremde CSRF und fremde Organisationsvorschau abgelehnt, eigener Schlüssel weiterhin einmalig gültig). Bestehende web_preview-Imports absichtlich kompatibel, darunter time.monotonic-Patch für Ablaufregression. Hauptdatei 566 → 90 Zeilen (split inkl. abschließendem Umbruch); GET 149, POST 297, Storage 118, Zustand 16. Basis 74bbe1f. CI ausstehend; fachliche POST-Routengrenzen, Architekturreview, lokale Performance-/Browserabnahme offen. Keine Datenformatänderung.

## 28.1g.3 – R03/R02

web_post.py auf 39 Zeilen (zuvor 297, split inkl. Abschlussumbruch) reduziert; web_mutations.py (314) enthält sechs fachliche Aktionsgruppen. 46 DB-POST-Pfade und neun Storage-Pfade, exakte Zuordnung, Importzeitprüfung gegen doppelte Registrierung, unbekannte Pfade wie zuvor 404 nach Host/Form/CSRF-Prüfung. Keine Änderung der DB-Lebensdauer oder fachlichen Transaktionsgrenzen; kein vorzeitiges Routing vor Validierung. Neue Regression für Anzahl, Disjunktheit, exakte Pfade, ungültige CSRF und unveränderte DB. Basis 98c91bb. CI ausstehend. Abschlussreview der Architektur und Baseline-Messung vor Lazy Loading noch offen.

28.1g.2 CI 46168750818 bestätigt (299 Python + 5 Node je Matrixlauf); 28.1g.3 CI 46168831858 bestätigt (300 + 5, 610 Ausführungen); vier Joblogs geprüft.

## 28.1h / 28.2a – R03/R05/R11

Gezielte Architekturprüfung an c4b51f2: Transport/Host/CSRF vor Dispatch, getrennte GET-/POST-/Storage-Pfade, serverlokale Vorschauzustände, bestehende Fachtransaktionen und neun Storage-/46 Fach-POST-Routen durch CI bestätigt. Rest: web_get baut weiterhin große Seiten zusammen, POST-Gruppen in einem Modul, kompatible Altimporte in web_preview, HTTP-Ausgaben teils innerhalb offener Lesetransaktionen. Kein Vollreview aller Dateien; keine erneute große Umstrukturierung vor Messung. R03 abgegrenzte Modularisierung CI-bestätigt, Restpunkte offen.

Benchmark tools/benchmark_web.py: ausschließlich synthetische private Temp-DB, Schema/Integritätsprüfung vor Messung, 100/1.000/5.000/10.000 Vorhaben, dichtes Detail mit 24 Varianten/72 Angeboten/2.520 Beobachtungen. 12 GET-Pfade per Loopback, Warmup und wiederholte Laufzeiten, Antwortbytes, separate SQL-Trace-Messung nach DB-Open, separate Python-tracemalloc-Messung, kumulatives Linux-Prozess-RSS separat. Keine Browsermessung, kein Echtbestand, kein Netzwerkabruf an Anbieter. Zeiten nicht als harte CI-Grenze. Messlauf ausstehend. R05/R11 offen bis Baseline/Vergleich und Zielhardware-Abnahme.

28.2a Benchmark-Korrektur: CI 46169219505 und 46169219463 rot wegen closing(make_server(path)) statt HTTPServer-Context-Manager. Traceback am Ende des Benchmark-Serverblocks, keine auswertbaren Messreihen. Testwerkzeug korrigiert; Produktcode unverändert. CI und Messung erneut offen.

## 28.2b.1 – R05/R11

28.2a: Offline CI 46169289053 und 46169295226 erfolgreich (301 Python + 5 Node je Matrixlauf; vier Joblogs geprüft), Benchmark 46169289018 erfolgreich. Rohdaten aus Job 141053788639 in docs/performance/baseline-28.2a.json archiviert. 10.000 Vorhaben: Liste 40,586 ms, Preissortierung 48,618 ms, Gruppierung 48,071 ms, Detail dicht 19,764 ms / 384941 Bytes / 326 SQL-Anweisungen / 2612968 Python-Peak-Bytes; CI-Rechner, keine Zielhardware. R11: Entfernen der vorab gerenderten letzten 30 Beobachtungen je Angebot; bestehender Link zur paginierten vollständigen Historie einschließlich ausgeschlossener Beobachtungen bleibt. overview und vollständiges historisches Tief unverändert; Regression mit 56 Beobachtungen, Tief auf zweiter Seite, ausgeschlossener letzter Beobachtung, kein eager history-Aufruf und unverändertem DB-Dump. Bestehender Ausschlusstest an neue Darstellung angepasst, Ausschlussstatus weiterhin auf Historienseite überprüft. Smoke-Test setzt strukturbezogene Grenzen <150 SQL und <200000 Bytes, keine Laufzeit-Gates. Varianten-/Angebotspagination und Zielhardware offen; Vergleichslauf ausstehend.

28.2b.1 Messnachweis: Benchmark 46169692613 erfolgreich, 4 Größen/12 Routen, Rohdaten docs/performance/after-28.2b.1.json. Dichtes Detail bei 10.000 Vorhaben: 326 → 110 SQL-Anweisungen (−66,3 %), 384941 → 153605 HTML-Bytes (−60,1 %), 2612968 → 1123760 Python-Peak-Bytes (−57,0 %), Median 19,764 → 8,280 ms (−58,1 %). SQL/HTML bei allen vier Größen identisch. Unveränderte Liste bei 10.000 Vorhaben dagegen 40,586 → 66,324 ms; unterschiedliche CI-Läufe, keine kontrollierte Hardwaregleichheit, keine exakte kausale Laufzeit-/RSS-Zusage. Separate Historienseite weiterhin 32259 Bytes/7 SQL. Zielhardware und Browser offen.

28.2b.1 Offline CI 46169697067 und 46169781848 bestätigt (302 Python + 5 Node je Matrixlauf; vier Joblogs geprüft).

## 28.2b.2–3 – R11/R05

28.2b.2–3: je 10 Varianten und 10 Händlerangebote pro sichtbarer Seite, deterministische ID-Reihenfolge, +1 Sentinel, eigene Angebotsseite /variant-offers mit Zuordnungsprüfung und Rücklink. Vollständiger Bestpreis via SQL über alle Angebote (identische Latest-/Status-/Freshness-/Vergleichbarkeitsregeln), historisches Tief unverändert; bisherige unpaginierte overview-API bleibt für Fachaufrufe und Paritätsvergleich. GET-Detail und Angebotsseite nutzen konsistenten Lesesnapshot. Keine Änderung der POST-Routen oder Datenformate; bestehende POST-Weiterleitung führt weiterhin zur ersten Vorhabenseite (Rücksprungkomfort offen). 10/10 als vorläufige UI-Grenzen gewählt. Test mit 12 Varianten/14 Angeboten, günstigstem aktuellen Angebot außerhalb erster Seite, historisch gültigem pausiertem Angebot, ausgeschlossener letzter Beobachtung, unverändertem Dump, Fremdzuordnung und ungültigen Parametern. Smoke-Grenzen <80 SQL/<100000 Bytes, keine Zeit-Gates; Benchmark um zwei Routen ergänzt, Fixture unverändert. Vergleich und CI ausstehend.

28.2b.3 Messnachweis: Benchmark 46170222040 erfolgreich, 4 Größen/14 Routen, Rohdaten docs/performance/after-28.2b.3.json. Dichtes Detail bei 10.000 Vorhaben: ursprünglich 326 SQL/384941 Bytes/2612968 Python-Peak-Bytes/19,764 ms, nach Lazy Loading 110/153605/1123760/8,280 ms, nach Pagination 65/73020/563705/3,490 ms. Gesamtänderung −80,1 % SQL, −81,0 % HTML, −78,4 % Python-Peak. SQL-/HTML-Werte über alle vier Größen gleich. Median 3,490 ms ist ein Seitenabruf, nicht der Abruf aller Daten; unterschiedliche CI-Rechner möglich. Zweite Variantenseite 65 SQL/73183 Bytes, einzelne Angebotsseite 7 SQL/7510 Bytes (3 Angebote im unveränderten Benchmark-Fixture, kein 10+-Angebots-Lasttest). Browser/Zielhardware offen.

## 28.2b.4 – R11/R05/R07

28.2b.3 CI 46170305570 bestätigt (303 + 5 je Matrixlauf, 616 Ausführungen; beide Logs geprüft). 28.2b.4: Rücksprungkontext in Anlage-/Beobachtungsformularen (wahlweise Vorhaben oder eigene Angebotsseite, zwei begrenzte numerische Offsets). Validierung vor Mutation, kein beliebiges Rücksprungziel; Variante der Beobachtung aus DB, fachliche Revisions-/Zuordnungsprüfung unverändert. Ohne Kontext alter Redirect. Aktuelle Seite bleibt nach Speichern sichtbar; neu angelegte Elemente können auf späteren Seiten liegen, gezielter Sprung zum neuen Eintrag und Rücklinks bei Korrekturen bleiben Komfortrest. Separate Regression für HTML, Redirects, fremde URL, negative/überlange/inkomplette Werte, unveränderten DB-Dump und alte Aufrufer. Kein Schema-/Paketwechsel. CI offen. Gesamtkonzept, verbindliche Priorisierung, historische Statuswidersprüche in ROADMAP und UI-Leitfaden aktualisiert; ursprüngliche Ziele/Review-IDs bleiben erhalten.

28.2b.4 Benchmark 46174304534 erfolgreich: vier Größen, 14 Routen, Rohdaten docs/performance/after-28.2b.4.json. Dichtes Detail bei 10.000 Vorhaben: 65 SQL unverändert, 81181 statt 73020 HTML-Bytes (+8161 bzw. +11,2 % durch Rücksprungfelder und Hinweis), 620374 statt 563705 Python-Peak-Bytes; gegenüber Ausgangsbasis weiterhin −80,1 % SQL und −78,9 % HTML. Median 3,486 ms im separaten CI-Lauf, kein kausaler Hardwarevergleich. Offline-CI beim Abruf noch nicht vollständig bestätigt.

## 29.1a – R06/R17/R20/R05

28.2b.4 CI 46174403566 bestätigt, 304 Python + 5 Node je Matrixlauf, beide Logs geprüft. 29.1a (vorgezogen): Dockerfile, .dockerignore-Positivliste, Compose mit UID/GID 10001, read-only Root-FS, network_mode none, keine Ports, keine Capabilities, no-new-privileges, benanntes privates Volume, vorläufig 384 MiB/64 PIDs. HTTP-Liveness /healthz nach Host-Prüfung ohne DB-Open; keine Readiness/Sicherungsaussage. CI prüft Build, Isolation, Dateirechte, synthetischen POST und Persistenz nach Recreate; nur CI-Wegwerfvolume wird gelöscht. Neue HTTP-Regression, erwartete 305 Python + 5 Node je Matrixlauf. Kein Docker-Lauf auf Zielsystem, keine LAN-Freigabe, keine Zielhardwaremessung. Basisimage noch nicht digest-gepinnt, graceful stop/Update/Rollback offen. CI ausstehend.

29.1a CI 46175741201 (305 Python + 5 Node je Matrixlauf, 620 Ausführungen) und Container-Smoke 46175741132 erfolgreich, drei Joblogs geprüft. Benchmark 46175734537 erfolgreich. Zielsystem-Abnahme offen.

## 28.3a – R05

28.3a: materialisierte Auswahl von max. 51 Seiten-IDs vor Anzeige-Preisberechnung für Nicht-Preis-Sortierung; Preissortierung berechnet vollständigen gefilterten Preis-Schlüssel einmal in schmalem materialisiertem CTE. Filter, Gruppenanzahl vor Pagination, unbekannt zuletzt, ID-Tie-breaker und Preisregeln erhalten; keine Schemaänderung. Neue Regression für Gleichpreise, ausgeschlossene/pausierte Beobachtungen, Gruppenzahlen und Seiten. Kontrollierter SQL-Vergleich auf identischer synthetischer DB mit festem Referenzcommit 3aa13d4: 8 Ansichten × 4 Größen, exakte Zeilenparität, EXPLAIN QUERY PLAN, ungefähre SQLite-VM-Schritte (1000er Takt), Median nach Warmup. Reihenfolge Referenz→neu, keine randomisierte Zeitmessung. CI/Messwerte offen. Preis-Sortierung materialisiert alle gefilterten IDs/Preis-/Gruppenschlüssel; mögliche Mehrkosten messen.

28.3a: kontrollierter Vergleich CI 46178616296 erfolgreich, 32/32 Szenarien exakt gleiche Zeilen inkl. Reihenfolge/Spalten. Bei 10.000: ID-Standardliste 1698000→11000 approximierte VM-Schritte und 38,117→0,472 ms; Archiv 277000→15000 / 7,175→0,624 ms; Preis asc 2397000→1281000 / 49,426→26,092 ms; Gruppierung 1799000→1208000 / 47,167→31,696 ms; gruppierte Preissortierung 3467000→2080000 / 88,798→56,204 ms. Titel 377000→334000 / 8,870→9,487 ms; Suche 82000→82000 / 5,969→6,026 ms, kleine Laufzeitregressionen ausdrücklich erhalten. HTTP Standardliste 51,953→15,737 ms, Preis 62,121→41,100 ms, Gruppierung 59,283→45,818 ms aus getrennten Läufen (keine kontrollierte Hardwaregleichheit); HTML-Bytes und 7 SQL-Anweisungen unverändert. SQL-Rohdaten inkl. EXPLAIN QUERY PLAN in docs/performance/list-comparison-28.3a.json, HTTP in after-28.3a.json. Keine Zielhardware-/Browserabnahme. 28.3b Planung/Budget prüfen; keine weitere Optimierung ohne Nutzen. Offline-/Container-CI beim Dokumentieren noch nicht vollständig geprüft.

28.3a Offline CI 46178705770 und Container 46178705825 bestätigt; drei Joblogs geprüft.

## 28.3b – R05

28.3b: Kaufplanung mit materialisierter Seitenauswahl vor Berechnung der Kaufmengen für einfache Sortierung; bei Restkosten/-mengen/Ist-Mengen-Sortierung einmalige Kaufmengenberechnung vor Seitenauswahl. Gemeinsamer remaining_scope-CTE für Kostenübersicht und Budget-Restplanung; exakte Python-Ganzzahlsummen, unbekannte Werte, flexible/undatierte Planung, Ist-Kosten und Ausschlüsse unverändert. Neue Regression aller sieben Sortierungen mit zwei Seiten, Gleichständen, unbekannten/erfüllten Mengen, Storno und unverändertem Dump. Kontrollierter Vergleich 16 Ansichten × 4 Größen gegen dc2191d, gleiche synthetische DB, EXPLAIN/VM-Schritte und exakte Parität; zusätzliche Fixture-Varianten (undatiert/flexibel/erfüllt/unbekannt), bestehender HTTP-Benchmark unverändert. Ergebnisse und CI offen; materialisierte CTEs können bei Summen Mehrkosten verursachen, nach Messung entscheiden.

28.3b kontrollierter Versuch 46180469072: 64/64 exakte Ergebnisparität; bei 10000 Vorhaben Datum 348000→136000 VM-Schritte / 6,934→3,077 ms, Menge 360000→137000 / 7,075→2,766 ms, Dringlichkeit 385000→137000 / 7,451→2,824 ms, Restkosten 411000→272000 / 7,690→5,120 ms, gekauft 420000→254000 / 8,288→5,291 ms, Restmenge 301000→250000 / 6,094→5,148 ms. Titel leicht schlechter (2,098→2,422 ms); kleine Bestände teils langsamer. Kostenübersicht/Budget weitgehend neutral bis schlechter, daher remaining_scope und beide Aggregationsänderungen zurückgenommen: cost_summary und personal_budgets exakt auf Referenzimplementierung zurückgesetzt. Kaufplanung bleibt optimiert. Rohdaten des Versuchs (nicht finaler Zustand) docs/performance/planning-experiment-28.3b.json. Erneute vollständige Messung und CI nach Rücknahme ausstehend. Kein Schemawechsel. Keine Zielhardwareabnahme.

28.3c: Abschluss CI 46180629336 erfolgreich (307 Python + 5 Node je Matrixlauf; 624 Ausführungen), Container 46180629192 erfolgreich, Benchmark 46180624829 erfolgreich, vier Joblogs geprüft. 96/96 kontrollierte Vergleiche exakt gleich; Rohdaten docs/performance/final-28.3.json. Bei 10.000 Vorhaben ID-Liste 1698000→11000 VM-Schritte / 32,994→0,409 ms; Preis 2397000→1281000 / 43,003→21,729 ms; Planung Datum 348000→136000 / 5,015→2,220 ms; Dringlichkeit 385000→137000 / 5,437→2,045 ms. Titel-Sortierungen leicht schlechter; Budget und Kostenübersicht wieder Referenzcode, nahezu gleiche Messung. CI-Hardware, synthetische Daten, keine Browser-/Zielsystem-Abnahme. 28.3 abgeschlossen als abgegrenzte Offline-Phase; R05/R08 reale Messung und R11 übrige Details offen, keine Freigabe.
29.1b.1: Basisimage-Digest aus erfolgreichem Containerlog 141089132848 festgeschrieben; OCI-Revisionslabel, commitbezogener Tag, image-only Compose ohne Build/Pull, Paritätsprüfung der beiden Compose-Konfigurationen. CI exportiert getestetes linux/amd64-Image als gzip-Tar, SHA256-Prüfsummen, Image-ID/Metadaten, Betriebssystem-/Python-Paketinventar (kein vollständiges standardisiertes SBOM), prüft Wiederimport und Start ohne Build/Pull mit erhaltenem synthetischem Volume. Nur Push/manueller Workflow speichert Artefakt 14 Tage; kein Registry-Push, Release, Produktivstack oder automatische Installation. Digest fixiert Basis, keine Garantie byteidentischer Builds; Sicherheitsupdate-/SBOM- und Image-Distributionsentscheidung offen. CI ausstehend.

29.1b.1 Push-Container-CI 46181916727 / Job 141093170577 erfolgreich, Log geprüft. Compose-Parität, Build mit festem Basisdigest, Isolation, Rechte, HTTP, Recreate, Export und Prüfsummen, Reload mit gleicher Image-ID, Start ohne Build/Pull und erhaltener synthetischer Datensatz bestätigt. Artefakt 15277308370, 45002570 Bytes, Ablauf 12.12.2026 19:35:29 UTC: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46181916727/artifacts/15277308370 (Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd). Kein Registry-Push und keine Installation auf Zielsystem; Portainer- und Netzwerkabnahme offen. Offline-CI beim Dokumentieren noch laufend.

Referenzstand 62afc5c: PR-CI 46182036026 erfolgreich (Jobs 141093533277/141093533559, je 307 Python + 5 Node, 624 Ausführungen); PR-Container 46182036014 erfolgreich (Job 141093533457, Compose-Parität/Export/Reload/Persistenz); alle drei Joblogs geprüft. PR-Container baut den synthetischen Merge-Commit 319baffe58eef0985ced5416f11ed48dccb63f22; herunterladbares Push-Artefakt bleibt separat am Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd. Kein Release, main unverändert.

## Etappe 29.2a/b – gezielte statische Prüfung
| ID | Priorität | Befund und Maßnahme |
|---|---|---|
| R38 | P0 | Bisher nur internes Datenvolume, keine explizite externe Mount-Konfiguration. Optionales Bind-Override und Betreiber-CLI eingereicht; bestehende Mounts unverändert. Alias-/Dateisystem- und unabhängige Datenträgerprüfung bleibt Betreiberpflicht. |
| R39 | P1 | Externes Ziel benötigt eigenen Lock, Größen-/Zeit-/Anzahlgrenzen und Fehlerbehandlung. Wiederverwendung bestehender Snapshot-/Inspect- und Lock-Mechanismen; keine automatische Bereinigung, vier Regressionen eingereicht. CI und reale Fehlerabnahme offen. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/private_files.py, tools/backup_db.py | b4059be | gezielte statische Prüfung Pfad-/Snapshot-/Publikationsvertrag | R17/R38/R39 | keine neue vollständige Abnahme |
| tools/managed_backups.py, tools/external_backups.py | b4059be + Änderung | Lock, Grenzen, Pfade, CLI | R38/R39 | CI offen |
| compose.yaml, compose.image.yaml, compose.backup.yaml, Dockerfile | b4059be + Änderung | Mount-/Isolationsvertrag, optionales Override | R38 | 29.2c offen |
| tools/test_managed_backups.py | b4059be + Änderung | vier synthetische externe Regressionen | R38/R39 | CI offen |

Übertragbarkeit: für SQLite-Projekte getrennte Betreiber-Mounts, unveränderliche Snapshots und Restore in neue Dateien prüfen; für dateibasierte Projekte formatgerechte atomare Sicherungen. Keine Änderung anderer Projekte. Keine vollständige Review-Abdeckung behauptet.

## Etappe 29.2c – erweiterter Container-Smoke
| ID | Priorität | Befund und Maßnahme |
|---|---|---|
| R40 | P0 | Frühere Container-CI prüft nur das aktive Datenvolume; eine Sicherung außerhalb davon ist erst nach Restore ohne Originalvolume belastbar nachgewiesen. Neue Prüfung mit getrennten Bind-Mounts, echter CLI, Rechte-/Konfigurationsfehlern, Recreate und read-only Sicherung im unabhängigen Restore-Container eingereicht. CI und reale Abnahme offen. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| .github/workflows/container-smoke.yml | e9a8350 + Änderung | gezielte statische Prüfung der Compose-Parität, Mount- und Restore-Verträge, synthetischer Negativfälle und Wegwerf-Cleanup | R38–R40 | erweiterte CI offen |
| compose.backup.yaml, tools/external_backups.py, tools/test_managed_backups.py | e9a8350 | erneute gezielte Prüfung der Schnittstellen; beide Backup-Testschritte erfolgreich | R38/R39 | vollständige Matrix und erweiterte Container-CI offen |

Übertragbarkeit: unabhängigen Restore ohne Zugriff auf den produktiven Speicher bei allen Geschwisterprojekten formatgerecht testen; keine Änderung anderer Projekte.

29.2a/b: vollständige PR-Matrix 46189238784 und Push-Matrix 46189234015 erfolgreich; beide PR-Python-Logs mit jeweils 311 Tests ausgewertet. 29.2c: erster Workflow 46189491766 scheiterte vor Jobstart an fehlerhafter YAML-Einfügung; korrigiert und erneut eingereicht. R40 bleibt bis erfolgreicher Ausführung offen.

29.2c: PR-Container 46189581806, Offline 46189581805, Push 46189577386/46189577415 erfolgreich. Drei PR-Joblogs geprüft; externer Snapshot, unabhängiger Restore und Persistenz bestätigt; R38–R40 im Offline-Umfang bestätigt, reale Abnahme offen.

## 29.3a – HTTP-Eingangsgrenze
| ID | Priorität | Befund und Maßnahme |
|---|---|---|
| R41 | P0 | Host-/CSRF-Prüfung vorhanden, aber kein expliziter Origin-/Referer-/Fetch-Metadata-Vertrag für POST; mehrdeutige Anfrageziele und Header nicht zentral behandelt. Guard vor GET/POST eingereicht, keine implizite Proxy-Vertrauensstellung. Vier Regressionen, CI offen. |
| R42 | P0 | Serverweiter CSRF-Token und temporäre Vorschauen ohne authentifizierte Sitzung sind für Netzwerkfreigabe ungeeignet. Sitzungsbindung, Authentifizierung/Logout, Ablauf und Anmeldegrenzen in 29.3b; noch nicht behoben. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/web_http.py, tools/web_preview.py | f28144b + Änderung | gezielte statische Prüfung Host, Framing, Origin und Dispatch-Grenze | R41/R42 | CI offen |
| tools/web_get.py, tools/web_post.py, tools/web_storage_routes.py, tools/web_state.py | f28144b | gezielte Prüfung DB-Zugriff, CSRF, Download/Restore und serverweiter Vorschauzustände | R42 | Sitzungsbindung offen |
| tools/test_web_preview.py | f28144b + Änderung | vier HTTP-Regressionsgruppen | R41 | CI offen |

Übertragbarkeit: bei den Geschwisterprojekten mit HTTP-Oberfläche zentrale Eingangsgrenzen und expliziten Proxy-Vertrag prüfen; keine Änderungen anderer Projekte. Kein vollständiges Sicherheits-Audit.

29.3a: Offline-CI 46190496488/46190492256 fehlgeschlagen: HTTP-Testclient setzte bei absolutem Request-Target automatisch fremden Host, daher 403 statt erwarteter 400. Test mit explizitem erlaubtem Host korrigiert; Schutz nicht gelockert. Container 46190496484/46190492247 und Benchmark 46190492242 erfolgreich.

## 29.3b – Authentifizierung (Loopback-Prototyp)
| ID | Priorität | Befund/Maßnahme |
|---|---|---|
| R42 | P0 | Opt-in Anmeldung mit sitzungsgebundenem CSRF und getrennten flüchtigen Paket-/Organisationsvorschauen eingereicht; persistente Importjournal-Bestätigung, HTTPS und praktische Abnahme offen. |
| R43 | P0 | Keine bisherige Passwort-/Sitzungsprüfung. Privater gesalzener PBKDF2-Verifier, begrenzte Anmeldeversuche, Sitzungskapazität, Rotation, Ablauf und Logout eingereicht. Globales Limit kann absichtliche Anmeldesperre verursachen; keine Netzwerkfreigabe, Secure-Cookie/Proxy-Vertrag und Ressourcenmessung offen. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/web_auth.py, tools/web_preview.py, tools/web_http.py | a527553 + Änderung | gezielte statische Prüfung Passwortdatei, Auth-Gate, CSRF, Zustandsbindung, Grenzen und Abmeldung | R41–R43 | CI offen |
| tools/test_web_auth.py, tools/test_web_preview.py, .github/workflows/offline-tests.yml | a527553 + Änderung | sechs neue Auth-Regressionsgruppen und korrigierte HTTP-Fixture | R41–R43 | CI offen |

Übertragbarkeit: bei Web-Geschwisterprojekten pro Sitzung isolierte Vorschauzustände, private Verifier und begrenzte Authentifizierungsarbeit prüfen; keine automatische Übernahme oder Änderungen anderer Projekte. Kein vollständiges Security-Audit.

29.3a/b: Commit 1f022fe, PR-CI 46190786004/46190786055 erfolgreich, alle drei Logs geprüft (321 Python + 5 Node pro Matrixlauf). R41 im Offline-Umfang bestätigt, R42/R43 teilweise behoben, Netzwerkabnahme offen.

## 29.3c.1 – TLS-Transport
| ID | Priorität | Befund/Maßnahme |
|---|---|---|
| R44 | P0 | Bisher nur HTTP, kein Secure-Cookie und keine TLS-spezifische Origin-Bindung. Authentifizierungspflichtiger TLS-Loopback-Modus, getrenntes __Host-Cookie und TLS-Handshake innerhalb begrenzter Worker eingereicht. Keine Proxy-/Netzwerkfreigabe; CI offen. |
| R45 | P1 | Passwortinitialisierung könnte bei fehlendem Terminal auf sichtbare Eingabe zurückfallen; interaktives Terminal verlangt. Verifier-Dateilesung zusätzlich auf tatsächliche Bytezahl begrenzt. Rest: atomare Verifier-Publikation, Wiederherstellung/Passwortwechsel und Prüfung auf Ressourcenengpässe. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/web_http.py, tools/web_preview.py, tools/web_auth.py | 1f022fe + Änderung | gezielte statische Prüfung TLS-Worker, Cookie-Trennung, Startkonfiguration und Origin | R41–R45 | CI offen |
| tools/test_web_tls.py, .github/workflows/offline-tests.yml | 1f022fe + Änderung | drei synthetische TLS-Regressionen mit Zertifikatsprüfung | R44 | CI offen |

Übertragbarkeit: HTTPS-Pflicht bei Netzwerkbetrieb, getrennte Secure-Cookies und begrenzte Handshake-Arbeit für Geschwisterprojekte mit Weboberfläche prüfen. Keine Änderung anderer Projekte.

29.3c.1: bc44cd9, PR-Offline 46191822304, PR-Container 46191822299, Push 46191817751/46191817740 und Benchmark 46191817818 erfolgreich. Drei PR-Logs geprüft; R44 direkter TLS-Modus offline bestätigt, Proxy/Realabnahme offen.

## 29.3c.2a – privater IPC-Transport
| ID | Priorität | Befund/Maßnahme |
|---|---|---|
| R46 | P0 | Netzwerkbackend darf nicht direkt am LAN oder einem gemeinsam genutzten TCP-Port erreichbar sein. Optionaler Unix-Socket-Modus mit 0700-Verzeichnis/0600-Socket, exklusivem Pfad, Auth-Pflicht und ohne TCP eingereicht. Konkreter Proxy/Compose/End-to-End-Abnahme offen. |
| R47 | P0 | Externe Origin darf nicht aus Forwarded-Headern abgeleitet werden. Kanonischer HTTPS-Origin verpflichtend konfiguriert, exakte Host- und POST-Origin-Prüfung, Secure-Cookies im Proxy-Modus; Forwarded-Header abgelehnt. Vertrauenswürdige TLS-Terminierung und Proxy-Vertrag bleiben zwingend. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/web_http.py, tools/web_preview.py | bc44cd9 + Änderung | gezielte statische Prüfung Socket-Lebenszyklus, Host-/Origin-Bindung, Auth-Pflicht und TCP-Trennung | R44/R46/R47 | CI offen |
| tools/test_web_proxy.py, .github/workflows/offline-tests.yml | bc44cd9 + Änderung | drei Unix-Socket-Regressionsgruppen | R46/R47 | CI offen |

Übertragbarkeit: private IPC-Backends sind bei Web-Geschwisterprojekten eine mögliche Alternative zu intern veröffentlichten TCP-Ports. Eignung separat prüfen; keine Änderungen anderer Projekte.

29.3c.2a: PR-Offline 46192295078 fehlgeschlagen (Row-vs-Tuple-Vergleich nach erfolgreicher authentifizierter Änderung; zweiter Matrixlauf abgebrochen), Push-Offline 46192290910 ebenfalls fehlgeschlagen. Vergleich auf Titelwerte korrigiert; Container 46192295097/46192290883 und Benchmark 46192290923 erfolgreich laut Konklusion.

## 29.3c.2b – isolierter Reverse-Proxy
| ID | Priorität | Befund/Maßnahme |
|---|---|---|
| R48 | P0 | Konkrete TLS-Terminierung und sichere Weiterleitung fehlten. Isolierter nginx-Teststack mit Socket-only-Backend, expliziten Headern, begrenztem Upload, privaten getrennten Mounts und E2E-Test eingereicht; CI und Produktionsvertrag offen. |
| R49 | P1 | Proxy-Image-Lieferkette und Ressourcenabnahme offen. CI löst Testtag auf einen Digest auf, kein Produktionsdigest; beide Container ohne Netzwerk, Root oder Hostports. Gepinnter geprüfter Produktionsdigest, Updateverfahren und reale Messung bleiben erforderlich. |

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| deploy/nginx-proxy.conf, compose.proxy-test.yaml | c233907 + Änderung | statische Prüfung TLS, Header, Limits, Isolation und private Mounts | R46–R49 | CI offen |
| .github/workflows/proxy-smoke.yml, tools/test_web_proxy.py | c233907 + Änderung | E2E-Prüfvertrag und Row-Fixture-Korrektur | R46–R49 | CI offen |

Übertragbarkeit: getrennte Proxy-/Backend-Mounts und automatisierte TLS-/Auth-Negativtests bei Web-Geschwisterprojekten separat prüfen. Keine Änderung anderer Projekte.

Erster Proxy-Smoke 46192641927 wurde vor Jobstart abgewiesen (keine Jobs). Runner-spezifische Verzeichnisse nun im ersten Schritt über RUNNER_TEMP/GITHUB_ENV setzen, nicht im Job-env; Mount-Inventar unterscheidet tmpfs von Bind-/Datenmounts. Erneute CI offen; R48/R49 bleiben offen.

29.3c.2: 7de22e2, PR-Offline 46192708749 erfolgreich (327 Python + 5 Node je Matrixlauf); PR-Proxy 46192708755 erfolgreich, Log 141126926215 bestätigt TLS/Auth/Origin/Uploadlimit. Push-Proxy 46192704405 und PR-Container 46192708836 erfolgreich. Push-Offline 46192704453 jedoch sporadischer BrokenPipeError in Testclient (Job 141126913523; 3.12 abgebrochen). R46–R48 im isolierten CI-Umfang nachgewiesen, R49 und reale Abnahme offen.

## R50 – deterministische Negativtests und Pre-Push-Qualität (P1)
Der Unix-Socket-Backend-Guard lehnt unerlaubte Origin bzw. fehlende Authentifizierung vor Body-Lektüre ab. http.client sendet Header und Body getrennt; bei bereits geschlossenem Socket ist der zweite Schreibzugriff zeitabhängig. Lokal mit getrenntem Header/Body und bewusst abgewartetem 403/EOF reproduziert. Negativtest prüft nun explizit Header-Ablehnung ohne Body; gültige POSTs behalten vollständige Body- und Datenbankprüfung. Keine Laufzeitänderung, kein Retry, keine Abschwächung der Status-Assertions. Lokal exakte Basis-Testdatei und betroffene HTTP/Auth-Module über Git-Blob-Hashes verifiziert; Python-Syntaxprüfung, 3/3 Proxy-Tests und 20/20 Wiederholungen des betroffenen Tests bestanden. Erneute CI offen. AGENTS.md erhält verbindliche Pre-Push-Prüfregeln; vollständiger Checkout und lokale Gesamtmatrix sowie Workflow-/Container-Werkzeuge fehlen weiterhin, daher keine neuen Funktionen oder Triggeränderungen. Übertragbarkeit: deterministische Sicherheits-Negativtests und Pre-Push-Qualitätsgrenze bei Geschwisterprojekten separat prüfen.

| Datei | Basis | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/test_web_proxy.py | 7de22e2 + Änderung | lokal reproduzierter Verbindungsabbruch, gezielte Regression und 20 Wiederholungen | R50 | lokal bestanden, CI offen |
| AGENTS.md, ROADMAP.md | 7de22e2 + Änderung | Pre-Push-Vertrag, Blocker und Reihenfolge | R50 | dokumentiert |

## R42 – persistente Importvorschau, sitzungsgebundener Bestätigungsschlüssel

| Datei | Prüftiefe | Ergebnis |
|---|---|---|
| tools/import_journal.py, tools/web_import.py, tools/web_mutations.py | gezielter statischer Review und lokale HTTP-/DB-Regression | HMAC-SHA256 über zufälligen Vorschaukey mit serverseitigem sitzungsgebundenen CSRF-Token; nur Digest in DB; kein Schemawechsel. Alte rohe Keys und fremde Sitzungen können keine Vorschauseiten anwenden/überspringen/abbrechen. |
| tools/test_import_session.py, tools/test_import_journal.py, tools/test_web_auth.py | lokale gezielte Regression | Fünf neue Tests, zwölf Journaltests, sechs vorhandene Authentifizierungstests; zentraler Cross-Session-Test dreimal zusätzlich bestanden. |
| Rest | offen | Vollständige CI und reale Abnahme; R43 (bereits zugelassene laufende Requests bei Logout/Ablauf) bleibt offen. Explizite Abbruch-/Fortsetzungsaktion des angemeldeten einzelnen Eigentümers bleibt erlaubt. |

R42: scoped lookup in der bestehenden DB-Transaktion, Plan-/Revisionsprüfung und atomare Journalfortschreibung bleiben erhalten. Kein Mehrbenutzer-Zugriffsschutz versprochen; Datenbestand bleibt ein Eigentümerbestand. Kein privates Material, keine neuen Abhängigkeiten oder Workflowänderungen.

## R43a – Freigabegrenze nach Formulareinlesen

| Datei | Prüftiefe | Ergebnis |
|---|---|---|
| tools/web_preview.py, tools/web_post.py | gezielte statische Prüfung und HTTP-Regression | Sitzungssuche vor Request bleibt; erneute Prüfung per serverseitigem Callback nach Body/CSRF und vor Fachdispatch. Auth.session prüft Ablauf/Existenz unter Auth-Lock. Bei Ablehnung 401 ohne erneuten Sitzungstoken oder Fachzugriff. |
| tools/test_import_session.py | deterministische Event-Barrieren | Fehler am alten Code für Datenänderung, Paketexport, Sicherung und Idle-Ablauf reproduziert. Vier neue Tests einschließlich absolutem Ablauf und bereits freigegebener Aktion; alle lokal erfolgreich und dreimal zusätzlich wiederholt. |
| Rest R43 | offen | Freigegebene Aktionen dürfen regulär abschließen, keine erzwungene Unterbrechung laufender DB-Transaktionen/Downloads. Ressourcen und globale Anmeldegrenzen, langsame Clients, reale Netzwerkabnahme noch prüfen. |

Freigabe ist der Zeitpunkt der erneuten Sitzungssuche unter dem Auth-Lock, nicht erst der SQLite-Commit. Logout widerruft weitere Freigaben; vor Logout freigegebene Aktionen können danach abschließen. Kein Lock während Formulareinlesen oder Fachaktion, keine neue Produktionsabhängigkeit, kein Schemawechsel. Explizite Entscheidung für kontrollierten Transaktionsabschluss statt unvollständiger Schreibvorgänge. R42-CI vollständig grün; R43a-CI noch offen.

## R43b.1 – Sitzungsgrenzen und unnötige Passwortarbeit

| Datei | Befund und Maßnahme |
|---|---|
| tools/web_auth.py | Bei voller Sitzungskapazität wurden bislang PBKDF2-Prüfungen gestartet und das globale Budget belastet, obwohl kein Sitzungsplatz verfügbar war. Vorprüfung unter Auth-Lock vor KDF/Versuchsbudget, nach gültiger einmaliger Challenge. Zweite Kapazitätsprüfung nach KDF bleibt bestehen. |
| tools/test_web_auth.py | Drei neue deterministische Tests: volle Kapazität ohne Verifier-Aufruf/Versuchsverbrauch; konkurrierende Prüfung und Lockfreigabe bei Verifier-Fehler; Challenge-Grenze ohne Verdrängung und Ablauf. Alter Code scheitert am neuen Kapazitätstest (401 statt 429); korrigierter Code lokal grün. |

Keine Erhöhung oder Umgehung der bestehenden Limits. Globaler Schutz kann legitime Neuanmeldung weiterhin verzögern; keine behauptete Lösung des Netzwerk-DoS-Problems. Langsame Clients, Netzwerkisolation, bereits zugelassene Aktionen, tatsächlich gemessener Ressourcenverbrauch und R45 offen. R43a-CI vollständig bestanden; neue CI offen.

## R43b.2a – begrenzte POST-Datenübertragung

tools/web_http.py: bisher rfile.read(n) mit Socket-Inaktivitätstimeout; fortlaufend eintreffende Teilmengen können die Gesamtlesedauer verlängern. Neue read_body-Methode nutzt monotone Gesamtfrist (30 s), read1 in maximal 64 KiB Blöcken und je Leseoperation das Minimum aus bisherigem Socket-Timeout und verbleibendem Budget. Nach Fristablauf/Timeout 408, Verbindung schließen, vor Formulardekodierung/Fachfreigabe; vorherigen Timeout im finally wiederherstellen. EOF und bestehende Größenlimits bleiben unverändert. Kein Eingriff in TLS-Handshake, Header-Lesen, Download oder laufende Fachaktion. Keine Behauptung vollständigen DoS-Schutzes.

tools/test_web_auth.py: vier lokale Testmethoden für fragmentierten Body, monotone Gesamtfrist trotz Datenfortschritt, Timeout/EOF und HTTP-408 vor DB-Zugriff mit anschließend gültigem Request. Zeitverlauf deterministisch simuliert, kein realer 30-Sekunden-Netzlasttest. Lokale Teilregression bestanden; CI und praktische TLS-/Proxy-/Uploadabnahme offen. 30 Sekunden als vorläufige Grenze gewählt; Zielsystemmessung und langsame legitime Uploads beachten.

### Ergänzung R43b.2b.1 (29.11.2026)

Basis 666d69b: abgelaufene flüchtige Vorschauobjekte blieben ohne erneute passende Aktion referenziert. Drei Regressionen am Altcode reproduziert. Bereinigung jetzt im vorhandenen service_actions-Zyklus (auch ohne Anfragen); kein zusätzlicher Thread. Auth-Lock wird nicht blockierend erworben und vor Vorschau-Locks freigegeben; belegte Vorschau-Locks werden übersprungen. Keine Verlängerung von Sitzungen, keine Änderung von Auth-Limits. Paket-/Organisationsfrist bei Gleichheit abgelaufen. Bereits zugelassene Aktionen werden nicht unterbrochen. Bereinigung ist best effort; bei belegtem Lock, verzögertem Serverzyklus oder laufender Aktion keine harte Freigabefrist. Physischer RSS-Rückgang nicht gemessen.

| Datei | Prüfgegenstand / Ergebnis |
|---|---|
| tools/web_state.py | Nichtblockierende, fristgenaue Vorschau-Bereinigung |
| tools/web_auth.py | Challenge-/Sitzungsbereinigung ohne Sliding-Refresh, keine Lock-Verschachtelung |
| tools/web_http.py | Einbindung in bestehenden Serverzyklus |
| tools/web_preview.py | Einbindung für ungeschützte Vorschau, Auth/TLS und Unix-Socket |
| tools/web_storage_routes.py | Einheitliche Ablaufgrenze |
| tools/test_transient_expiry.py | Neun Regressionen einschließlich Konkurrenz, Idle-Server, Frist und Transportvarianten |
| tools/test_web_auth.py | Einbindung in vorhandenen CI-Testeinstieg |

Lokale Regressionen bestanden; vollständige lokale Offline-Matrix nicht verfügbar. R43b.2b bleibt offen für Last-/Ressourcen-/Transportprüfungen. R45 nicht als erledigt markieren. Alle bisherigen Review-Befunde bleiben erhalten; Aufgabenstatus ausschließlich in ROADMAP.md.

### R43b.2b.2 – verbleibende Transport- und Anmelderessourcen

Basis 47b7a53; alle sieben CI-Läufe erfolgreich. tools/web_http.py und tools/web_preview.py: der Handler begrenzt die Inaktivität, aber nicht die Gesamtdauer des Header-Empfangs. Isolierter Loopback-Test mit einem Worker: nach 12,50 s fortschreitender unvollständiger Headerübertragung weiterhin belegt; zweite Anfrage 503, nach Abschluss erste Anfrage 200, Slot anschließend wieder verfügbar. R43b.2b bleibt offen. Der direkte TLS-Handshake endete im gesonderten fragmentierten Loopback-Test nach 10,00 s trotz Fortschritt; nachfolgender zertifikatsgeprüfter HTTPS-Aufruf 200. Das ist keine Aussage zur TLS-Terminierung des nginx-Produktionsbetriebs. tools/web_auth.py: kontrollierte Uhr bestätigt Challenge-Kapazität ohne Verdrängung, Ablauf sowie Wiederzugang nach Ende des globalen Anmeldebudgets. Globaler Anmeldestopp bleibt ein Verfügbarkeitskompromiss. Keine Abschwächung der Schutzgrenzen.

Ein lokaler, noch nicht in Git übernommener Header-Fristprototyp erhält Standardparser und gemeinsamen Lesepuffer, beschränkt Blockierzeit nur während der Header-Lektüre und lässt Body-/Fachaktionsgrenzen unabhängig. Vollständige HTTP-/Auth-/TLS-/Proxy-Matrix vor Veröffentlichung erforderlich; insbesondere parallele Worker-Freigabe und Grenzfälle überprüfen.

tools/offer_validation.py: V3b.2b.1, Offline-Gruppenprüfung aller Paare mit harten Konflikten und nachvollziehbaren Paarindizes. Begrenzung auf 2–32 Einträge, maximal 496 Paarprüfungen. Kein neuer produktiver Aufrufer, keine Datenänderung; fünf zusätzliche Methoden lokal bestanden. Unbekannte Evidenz bleibt unbekannt, keine Score-basierte automatische Freigabe. Keine Änderung an bisherigen Befunden.

### R43b.2b.3 – Gesamtfrist für Anfragezeile und Header

Basis 3b662b1; sechs CI-Läufe erfolgreich. Der zuvor reproduzierte Header-Gesamtfristbefund wird mit einem RawIOBase-Wrapper unter dem standardmäßigen HTTP-Lesepuffer korrigiert. Ein gemeinsamer Puffer für Header und Body bleibt bestehen. Monotone 15-s-Gesamtfrist, verbleibendes Budget vor jeder blockierenden Lektüre, Prüfung nach Lektüre, ursprünglichen Inaktivitätstimeout im finally wiederherstellen. Der Standardhandler beendet abgelaufene Headerverbindungen ohne Fachdispatch; kein garantiertes HTTP-408 für unvollständige Header. Nach Headerparsing wird die Frist aufgehoben; bestehende POST-Body-Frist und Freigabe bereits zugelassener Fachaktionen bleiben unverändert.

| Datei | Prüftiefe / Status |
|---|---|
| tools/web_http.py | Review des Puffer-, Timeout- und Schließvertrags; lokal getestet |
| tools/test_header_deadline.py, tools/test_web_auth.py | vier neue Methoden, drei Transportarten, deterministische Uhr, verkürzte reale Frist, Wiederanmeldung und Mutation; bestehender CI-Einstieg |
| tools/test_web_preview.py, tools/test_import_session.py, tools/test_transient_expiry.py, tools/test_web_tls.py, tools/test_web_proxy.py | vollständige Originaldateien anhand Git-Blob-SHA rekonstruiert und lokal getestet |

Tatsächliche Loopback-Headerfrist 15,001 s und anschließende Slot-Erholung. Kein Nachweis einer harten Gesamtfrist für vorgelagerten Proxy, langsame Downloads oder Fachaktionen; Last-/Ressourcenmessung und reale Abnahme bleiben offen. Keine Workflow-/Proxy-/Produktionskonfigurationsänderung. Neue CI noch offen.

### R45.1 – reproduzierter Initialisierungsfehler

tools/web_auth.py, tools/private_files.py (Basis 3b662b1, Original-Blobs 608e5bada74dc2bc1502d0b6a26154c8c6ce8e01 und 647127ced6bb7bad6489c48acfd4c77f2a4c37eb): write_verifier öffnet den endgültigen Dateinamen exklusiv vor JSON-Serialisierung. Simulierter Serialisierungsfehler lässt eine leere Zieldatei zurück; load_verifier weist sie zurück, erneute Initialisierung scheitert mit FileExistsError. Reproduziert mit synthetischer Verifier-Datei. Atomare, nicht überschreibende Veröffentlichung, Crash- und Verzeichnissynchronisationsvertrag, Konkurrenz sowie Passwortwechsel/Recovery offen. Keine Änderung des Verifier-Codes in dieser Etappe. Bestehende Review-Befunde unverändert.

### R45.1 – atomare initiale Verifier-Publikation

Basis 57b8c76; alle sieben CI-Läufe erfolgreich. tools/web_auth.py: gültige Verifier-Struktur vor Erstellung prüfen, privaten Elternordner als Directory-FD ohne finalen Symlink öffnen und Eigentümer/Schreibrechte erneut prüfen. Zufällige exklusive temporäre Datei im selben Verzeichnis, Modus 0600, vollständige Serialisierung, flush und Datei-fsync, anschließend Linux renameat2 mit RENAME_NOREPLACE. Kein Hardlink-Zwischenzustand mit Linkzahl zwei und kein überschreibender Fallback. Directory-fsync nach Veröffentlichung. Vor Veröffentlichung fehlgeschlagene Operationen räumen nur die eigene temporäre Datei auf. Directory-fsync-Fehler nach Veröffentlichung melden eigenen Fehlerzustand, kein Rollback der gültigen Zieldatei. Verifier-Format, PBKDF2, laufende Sitzungen, Auth-Routen und bestehende Dateiprüfung bleiben unverändert. Annahme: vertrauenswürdige, vom Operator kontrollierte Vorfahren und gleichberechtigte lokale Prozesse gemäß private_files.py; keine Sandbox gegen denselben OS-Benutzer.

tools/test_verifier_publication.py, tools/test_web_auth.py: sieben neue Testmethoden im bisherigen Auth-CI-Einstieg, fünf zusätzliche vollständige lokale Wiederholungen. Fehler vor und nach Publikation, existierende Datei/Link/Verzeichnis, unsicherer Ordner, ungültiger Verifier, zwei synchronisierte Initialisierungs-Threads, echte separate Prozesse mit os._exit vor und nach Rename. Ein abrupt beendeter Prozess kann vor Rename eine temporäre Datei mit Modus 0600 zurücklassen; erneute Initialisierung bleibt möglich. Keine automatische Bereinigung fremder oder verwaister temporärer Dateien. Nach Rename vor Directory-fsync bleibt der vollständige Verifier bei bloßem Prozessabbruch sichtbar; kein Nachweis der Dauerhaftigkeit bei Stromausfall. Fehlende libc-/Kernel-/Dateisystemunterstützung führt zu Fehler ohne überschreibenden Fallback. Zielsystemkompatibilität, Passwortwechsel und Recovery separat offen. Keine Änderung am Workflow oder Produktionskonfiguration. Neue CI noch offen.

### R45.2a – lokaler Passwortwechsel-Prototyp (nicht Bestandteil des Laufzeitcodes in Git)

Basis 958d207; sieben CI-Läufe erfolgreich. Befund: web_preview.py lädt den Verifier einmalig; ein bloßer Dateiaustausch entzieht weder die bisherige Passwortprüfung noch laufende Sitzungen. Lokaler Lösungsentwurf: gemeinsam genutzte flock-Sperre am stabilen Verzeichnis-FD für die Lebenszeit des authentifizierten CLI-Serverprozesses; exklusiver nichtblockierender Wartungszugriff für interaktiven init/rotate. Kein Lock auf dem ersetzten Verifier-Inode, keine zusätzliche beschreibbare Lockdatei. Verifier-Lektüre und -Publikation relativ zum Verzeichnis-FD; alte Zugangsdaten prüfen, abweichendes neues Passwort und frisches Salz, private temporäre Datei, Datei-fsync, atomarer Austausch, Directory-fsync. Initialisierung behält RENAME_NOREPLACE; kein Web-Endpunkt. Der bestehende Low-Level-Initialisierer bleibt nichtüberschreibend. Verifier-Sperre ist kooperativ, nicht Schutz gegen denselben OS-Benutzer, manuelle Fremdschreibzugriffe oder ältere Versionen. Verzeichnis nicht während des Betriebs umhängen oder austauschen; dediziertes Auth-Verzeichnis und lokales Linux-Dateisystem voraussetzen. Bei fehlender Sperrunterstützung kein stiller Fallback.

Der Entwurf hält die Sperre bis Prozessende, nutzt nicht-daemonische Worker für den authentifizierten CLI-Start und lässt bereits zugelassene Aktionen bei regulärem SIGINT-Shutdown auslaufen. Im lokalen TCP-Subprozesstest bleibt der Verifier während laufender Anfrage gesperrt; nach regulärem Stopp/Wechsel/Neustart sind altes Passwort und Cookie unwirksam. Das ist kein Nachweis für alle Signal-/Shutdown-Fälle, tatsächlichen Container-Mount, Netzwerkdateisysteme, Stromausfall oder reale Zielhardware. Ein Fehler nach Veröffentlichung darf nicht als Nichtveröffentlichung interpretiert werden; kein automatisches Zurücksetzen. Verwaiste private temporäre Dateien bleiben getrennte Wartungsaufgabe. Wiederherstellung ohne altes Passwort offen.

Lokaler Patch betrifft tools/web_auth.py, tools/web_preview.py und neuen Test tools/test_verifier_rotation.py. Neun Methoden und drei zusätzliche Wiederholungen erfolgreich, sieben bytegenau rekonstruierte ursprüngliche R45.1-Tests ebenfalls erfolgreich. Auth-CLI/Serverstart ändert sich; wegen unvollständiger projektweiter Offline-Matrix, fehlendem Docker und fehlender Zielsystemprüfung keine Veröffentlichung des Prototyps in Git. Codebestand dieser Etappe unverändert; nur Review, Roadmap, Testbericht und Vorlagenvergleich aktualisiert. Weitere Abnahmekriterien in ROADMAP.md.

### R45.2b.1 – erweiterte lokale Abnahme (weiterhin kein Laufzeit-Push)

Basis 7a91956, vier CI-Läufe erfolgreich; Laufzeitcode unverändert gegenüber 958d207. Lokaler Rotationspatch erneut gegen commitbezogenes, prüfsummenverifiziertes CI-Image angewendet; die zwei Laufzeit-Blobs des Prototyps sind gegenüber R45.2a unverändert. Python 3.12.16 aus demselben Image wiederhergestellt und mit lokalen Systembibliotheken ausgeführt, zusätzlich Python 3.13.5. Zwei zusätzliche Testmethoden in test_rotation_cli.py: tatsächliche PTY-Passworteingabe ohne Passwort-Echo, Nicht-TTY-Abweisung ohne Änderung; echte TLS- und Unix-Socket-CLI-Starts, Anmeldung, Wartungssperre, SIGINT-Stopp, Rotation, Neustart und Ablehnung alter Passwörter/Cookies. Zertifikatsprüfung im TLS-Client aktiv. Beide Methoden auf beiden Interpretern bestanden.

Separater manueller Linux-Namespace-Test test_rotation_readonly_mount.py: temporäres Auth-Verzeichnis tatsächlich bind-gemountet und auf read-only remountet; statvfs und EROFS bei Schreibversuch bestätigen die Mount-Eigenschaft, Geräte-/Inodegleichheit bestätigt dasselbe Verzeichnis. Unix-Socket-CLI-Start über read-only Alias während exklusiver Wartung verweigert; laufender Server sperrt Rotation über beschreibbaren Originalpfad; nach Stopp Austausch und erneuter Start erfolgreich. Beide Python-Versionen erfolgreich, ein zusätzlicher Lauf mit UID 10001 außerhalb des Benutzer-Namespace erfolgreich (innerhalb UID 0 abgebildet). Kein Docker-/Portainer- oder Zielhardware-Test, keine allgemeine Aussage über andere Mount- oder Dateisystemtypen.

Der lokale erweiterte Patch enthält fünf Dateien einschließlich der drei Rotations-/Abnahmetestdateien. Rückwärts-/Vorwärtsanwendung und Bytegleichheit geprüft. Vollständige unabhängige Offline-Matrix weiterhin nicht rekonstruiert; direkter Git-Zugriff DNS-blockiert, Archivabruf ebenfalls nicht möglich. Deshalb keine Serverstart-Änderung in Git; Original-Auth-Einstieg, vollständige projektweite Matrix, Docker und kontrollierte SIGTERM-Abnahme bleiben offen. Recovery und weitere Vorlagenprüfung in dieser Etappe nicht erweitert. Keine Änderung am Produktionsbetrieb oder an Workflows.

### R45.2b.2 – Abnahme und Integration des Passwortwechsels

Basis 60abe24 (CI 4/4 erfolgreich), commitgenauer Git-Checkout statt rekonstruierter Teilkopie; Git-Tree aller 112 Dateien identisch. Laufzeit-Blobs nach Integration: web_auth.py c07e96109a5ba4076ef663b8b029e507bc07c53c, web_preview.py 370b302bb1d15d72b0186d910b9e659f60a64ac0.

Review (statisch, vollständig für die beiden Laufzeitdateien und die Rotationstests):
- Sperrvertrag: kooperative `flock` auf stabiler Verzeichnis-FD; Server geteilt über die gesamte Prozesslebensdauer (atexit), Wartung exklusiv nichtblockierend. Kein Lock auf dem ersetzten Datei-Inode, kein stiller Fallback. Funktioniert über Container-Grenzen hinweg auf demselben Host-Inode (Docker-Abnahme belegt); nur für kooperierende Versionen, nicht gegen Fremdschreiber.
- Austausch: neue Zufallsdatei O_EXCL 0600, fsync, `os.replace` relativ zur Verzeichnis-FD, Verzeichnis-fsync; Fehler vor Austausch erhalten alte Datei, Fehler nach Austausch werden als VerifierDurabilityError gemeldet, nicht zurückgerollt. Initialisierung bleibt RENAME_NOREPLACE.
- CLI: Passwortabfrage nur per TTY, GetPassWarning als Fehler (kein Echo-Fallback), altes Passwort geprüft, neues muss abweichen und make_verifier-Grenzen erfüllen.
- Signale: Handler setzen nur ein Flag; separater Watcher ruft `shutdown()`; `daemon_threads=False`, damit zugelassene Worker vor Freigabe der Sperre fertig werden. Grenze: Drain dauert höchstens so lange wie die bestehenden Header-/Body-Fristen bzw. die Fachaktion; die Compose-Stop-Grace-Period von 60 s deckt die bekannten Fristen ab, danach SIGKILL mit SQLite-Rollback (belegt).
- Nebenbefund (P3, kein Blocker): schlägt in `_publish_verifier` das Aufräumen der temporären Datei fehl, überdeckt dieser Fehler die ursprüngliche Ausnahme. Wirkung nur auf die Fehlermeldung, Sicherheitsverhalten unverändert.

| ID | Priorität | Befund |
|---|---|---|
| R51 | P1 | Nach erzwungenem Prozessende bleibt die Unix-Socket-Datei zurück; jeder Neustart scheitert mit FileExistsError, bis manuell bereinigt wird. In der Docker-Abnahme reproduziert. Vorbestehend seit 29.3c.2a, nicht durch R45.2 verursacht. |

| Datei | Commit | Prüftiefe | Befunde | Status |
|---|---|---|---|---|
| tools/web_auth.py, tools/web_preview.py | 60abe24 + R45.2b.2 | vollständig statisch, Offline-Folge, Docker-Abnahme | R45, R51 | lokal bestanden, CI offen |
| tools/test_verifier_rotation.py, test_rotation_cli.py, test_rotation_transaction.py, test_rotation_readonly_mount.py, test_container_rotation_acceptance.py, test_web_auth.py | neu / Änderung | vollständig gelesen, ausgeführt | – | lokal bestanden, CI offen |
