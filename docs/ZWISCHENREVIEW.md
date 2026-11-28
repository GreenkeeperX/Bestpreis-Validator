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
