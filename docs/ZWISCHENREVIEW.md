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
