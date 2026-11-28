# Entwicklungsregeln

- Bestpreis-Validator bleibt eigenständig; kein verpflichtender gemeinsamer Kern mit Geschwisterprojekten.
- Prüfe vorhandene Lösungen vor Eigenentwicklung. Lizenz, Herkunft und Version übernommener Komponenten dokumentieren; keine fremde Lizenz stillschweigend ändern.
- Vorlagenwahl erst nach dokumentierten Praxis- und Codeprüfungen. Keine produktiven Adapter behaupten, bevor sie getestet sind.
- Keine privaten Daten, Cookies, Zugangsdaten, echten Wunschlisten oder Screenshots in Git, Logs oder CI-Artefakten.
- Keine Sperrumgehung; offizielle oder zulässige Abrufwege bevorzugen, Limits und Cool-downs respektieren.
- Geld in Integer-Cent bzw. Decimal; Währung, Zeitpunkt, Quelle, Zustand, Versand und Rabattbedingungen erhalten. Unbekannt ist nicht null Euro.
- Veraltete Daten markieren; fehlgeschlagene Abrufe überschreiben keine gültige Beobachtung. Keine falschen Varianten zusammenführen.
- Manuelle Korrekturen schützen; Importe idempotent, Zusammenführungen reversibel, Löschungen und entfernte Zuordnungen protokollieren.
- Keine automatischen Käufe. Keine Pflichtabos. Benachrichtigungen optional.
- Ressourcenschonend: inkrementelle Writes, paginierte Abfragen, limitierte Abrufe, Browser nur bei Bedarf.
- Kompakter einklappbarer Betriebsstatus in Einstellungen; monatliche Backup-Wiederherstellung prüfen.
- Tests für Regeln, Parser, Migrationen, Sicherheit, HTTP/UI und Ausfallverhalten. Tests und Grenzen ehrlich berichten.
- ROADMAP.md zentral pflegen, keine Sammlung redundanter Umsetzungsberichte. README für Nutzung, docs für dauerhafte Entscheidungen.
- Bei relevanten Verbesserungen Übertragbarkeit auf eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer bewerten, nicht automatisch dort Änderungen vornehmen.
- Übernimm die bewährten Bedienstandards aus eShop-Kompass, VR-Navigator und Pokédex als Anforderungen: Verbindungstest, manueller/automatischer Abgleich, Fortschritt und kopierbares Protokoll, GUI-Sicherung und Wiederherstellung, getrennte Abgleichsdaten mit eigenem Export/Import, lokal gecachte Produktbilder und semantische Farben mit Legende. Einzelheiten und offene Umsetzung stehen in ROADMAP.md.
- Farbcodierung: Gold nur für belegten Bestpreis, Grün positiv, Blau Rabatt, Violett prüfen/Recherche/veraltet, Rot negativ/Fehler/teurer, Grau neutral; Text/Icon und Kontrast zusätzlich. Keine Farbänderung als alleinige Information.
- Persönliche Sicherung und abgerufene Daten logisch trennen; nie manuelle Angaben durch Abgleichsdaten ersetzen. Bilder lokal, keine Drittanbieter-Requests vom Client standardmäßig, Rechte und Speichergrenzen beachten.
- Tooltips und Hover-Karten sind ein verbindlicher projektübergreifender UI-Standard: kurze Erklärungen, detaillierte Rechenwege und Quellen, reichhaltige Karten wie im Pokédex. Verwende ein einheitliches visuell abgestimmtes Komponenten-System. Kein ausschließliches Hover für wesentliche Informationen; Fokus, Touch/Info-Knopf, Escape, Bildschirmrand, Kontrast und reduzierte Bewegung berücksichtigen. Interaktive Karten als Popover, keine externen Abrufe je Hover; Herkunft und Unsicherheit sichtbar, keine erfundenen Daten. Bei neuen Reitern/Spalten/Preisregeln sinnvolle Tooltip-Abdeckung mitprüfen.
