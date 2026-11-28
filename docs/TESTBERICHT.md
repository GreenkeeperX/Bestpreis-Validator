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
