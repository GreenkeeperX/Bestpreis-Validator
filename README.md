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

Phase 0: Vorlagen- und Quellenprüfung. Erste Codebefunde und vorläufige Architekturentscheidung in [Projektvergleich](docs/PROJEKTVERGLEICH.md), Quellenstatus in [Quellenprüfung](docs/QUELLEN.md). Experimentelle lokal bedienbare Webvorschau, noch keine produktionsreife Anwendung oder bestätigten Live-Adapter. Die endgültige technische Basis wird erst nach dem praktischen Vergleich ausgewählt.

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

## Lokale Browser-Vorschau (experimentell)

Python 3.12/3.13, keine zusätzlichen Pakete. Im Repository-Verzeichnis:

```sh
python3 tools/web_preview.py
```

Öffne http://127.0.0.1:8788 im Browser. Beenden mit Strg+C. Andere lokale Ports: `--port 8790`. Die Vorschau bindet ausschließlich an 127.0.0.1; keine LAN-Freigabe, kein Reverse-Proxy-Betrieb, keine Benutzeranmeldung. Nur für vertrauenswürdige lokale Testumgebung. Eigene Datenbank `data/web-preview.sqlite` (optional `--db PFAD`); keine produktiven Originaldaten verwenden. Zentraler Web-Schema-Migrationspfad mit automatischer Vorab-Sicherung bestehender unterstützter Datenbanken; reale Abnahme bleibt offen.

Funktionen: Kaufwünsche anlegen, ändern, suchen/filtern, archivieren/wiederherstellen; Notizen, Kaufabsicht, Recherche, Zielpreis. Unter **Einlesen** URLs zeilenweise oder CSV-Inhalt (Kopfzeile `title,url` oder `url`, Komma als Trennzeichen) einfügen, Quelle benennen, Vorschau prüfen und bestätigen. Bis 2.000 Listeneinträge je Import, 100 Links je Bestätigung. Keine Webseiten werden abgerufen. Identische URLs werden beim erneuten Import übersprungen (keine Änderung vorhandener Wünsche); unterschiedliche Varianten-URLs bleiben getrennt. Noch keine Produktidentifikation oder Zusammenführung mehrerer Herkunftslisten.

Tests: `python3 tools/test_web_preview.py`. Keine echten Wunschlisten oder Zugangsdaten in Git speichern.

### Manuelle Preisverwaltung

In den Einzelheiten eines Kaufwunsches unter **Produktalternativen und Angebote**:
1. Eine konkrete Produktalternative mit Hersteller, Modell, Variante und optionaler GTIN anlegen.
2. Pro Variante Händlerangebot mit Produkt-URL und Zustand anlegen.
3. Artikelpreis, Versand, Verfügbarkeit und Rabattbedingungen als neue Beobachtung erfassen. Leere Preise bleiben unbekannt; Versand 0 nur bei tatsächlich kostenlosem Versand.

Der manuelle Bestpreis wird je Variante aus der letzten Beobachtung jedes Angebots berechnet (maximal 24 Stunden alt, EUR, Neuware, verfügbar, keine Bedingungen, beide Preisbestandteile bekannt). Das historische Tief nutzt vergleichbare vergangene Beobachtungen, auch wenn das Angebot inzwischen nicht mehr verfügbar ist. Die letzten 30 Beobachtungen je Angebot und Zielpreisabstand sind in den Details sichtbar. Alle Angaben sind manuell, nicht live verifiziert. Keine automatische Zusammenführung von Produkten oder Händleridentitäten. Preisbeobachtungen sind noch nicht korrigierbar; weiter nur Testdaten verwenden. Die Preistabellen haben einen validierten Komponentenmarker und werden im zentralen Web-Migrationspfad initialisiert; GUI-Restore in neue Datei als Prototyp vorhanden; reale Abnahme bleibt offen.

Tests: `python3 tools/test_manual_prices.py`.

### Jetzt-Ansicht

Unter **Jetzt** werden aktuelle manuell erfasste Zielpreisangebote angezeigt, pro Kaufwunsch und Variante jeweils das günstigste vergleichbare Angebot. Archivierte Wünsche, fehlende Zielpreise, veraltete, nicht verfügbare oder bedingte Angebote sowie unbekannter Versand werden ausgeschlossen. Filter nach Kaufabsicht; Recherchefortschritt bleibt sichtbar. Keine Kaufempfehlung und keine Live-Verifikation.

### Manuelle SQLite-Sicherung und Wiederherstellung

Vor Änderungen an Testdaten oder Updates:

```sh
mkdir -p -m 700 backups
python3 tools/backup_db.py backup data/web-preview.sqlite "backups/web-preview-$(date +%Y%m%d-%H%M%S).sqlite"
```

Für einen Wiederherstellungstest die konkrete Sicherungsdatei auswählen, Anwendung zunächst beenden und in eine **neue** Datei wiederherstellen:

```sh
python3 tools/backup_db.py restore backups/DATEINAME.sqlite data/restore-test.sqlite
python3 tools/web_preview.py --db data/restore-test.sqlite
```

DATEINAME durch den tatsächlichen Dateinamen ersetzen. Keine vorhandene Datenbank oder SQLite-Nebendatei wird überschrieben. Sicherung verwendet die SQLite Backup API (auch WAL-Inhalte), prüft unterstützte Schemaversion, Datenbankintegrität und Fremdschlüssel, legt die Zieldatei mit restriktiven Rechten an. Zielverzeichnis muss existieren, auf einem Linux-Dateisystem liegen und vertrauenswürdig sein. Sicherung enthält alle privaten Daten unverschlüsselt; niemals in Git oder öffentlich ablegen. Automatische Vorab-Sicherung bei Web-Migration vorhanden; regelmäßige automatische Sicherung, vollständige Migrationsabnahme und externe Sicherung offen. Weiterhin nur Testdaten verwenden.

Tests: `python3 tools/test_backup_now.py`.

### Vorhaben, Schnellsichtung und Massenentscheidungen

Die Vorhabenansicht zeigt eine kompakte Tabelle. Klick auf Spaltenkopf sortiert den gesamten gefilterten Bestand vor der Pagination; unbekannte Werte bleiben am Ende. Zeilen und Filter sind einklappbar. Preise sind die günstigste aktuelle vergleichbare manuelle Alternative, keine Live-Bestpreise; konkrete Variantenpreise in den Einzelheiten. Quellenlinks öffnen sich separat.

Unter **Zu erledigen** stehen aktive Vorhaben ohne persönliche Sichtung oder mit einer Sichtung vor mehr als 180 Tagen (vorläufige feste Frist). In den Einzelheiten Priorität und Entscheidung speichern. Behalten, Zurückstellen, Verwerfen, Erledigt, Archivieren und Reaktivieren sind getrennte Aktionen; keine Löschung. Massenentscheidung über ausdrücklich angekreuzte Einträge der sichtbaren Seite (maximal 50); bei einem Revisionskonflikt wird die gesamte Aktion abgebrochen. Archiv zeigt auch zurückgestellte, verworfene und erledigte Vorhaben; Jetzt nur aktive, nicht archivierte. Identischer URL-Wiederimport ändert keine Entscheidung.

Neue additive versionierte Lebenszyklus-Tabellen; ältere v2-Bestände bleiben erhalten, ohne eine erfundene persönliche Sichtung. Backup-Werkzeug prüft auch diese Komponenten. Zentraler Web-Migrationspfad und automatische Vorab-Sicherung vorhanden; reale und Mehrprozess-Abnahme offen. Archivierung und Reaktivierung ausschließlich über explizite protokollierte Web-Entscheidungen; Bearbeiten erhält Archivstatus. Weiter nur Testdaten/Kopien verwenden.

Tests: `python3 tools/test_lifecycle.py`.

### Mehrere Quellen pro Vorhaben (experimentell)

Unter **Einlesen** Links wie bisher einfügen; bekannte URLs erhalten bei eindeutiger Zuordnung weitere Herkunftslabels, ohne Titel, Zielpreis, Notizen oder Lebenszyklus zu verändern. In den Vorhabendetails **Links diesem Vorhaben zuordnen** öffnen, Quelle/Liste und URLs oder CSV eingeben, Vorschau prüfen und bestätigen. Eine URL darf bewusst mehreren Vorhaben zugeordnet sein; vorhandene Zuordnungen bleiben erhalten. Ein allgemeiner Import einer mehrfach zugeordneten URL wird als mehrdeutig angezeigt und übersprungen. Bei geänderter Zuordnung oder Revision eines ausgewählten Links seit der Vorschau wird die aktuelle Bestätigung abgelehnt; bereits bestätigte Seiten bleiben erhalten. Die Detailansicht zeigt Herkunft und Zeitpunkt, paginiert in 50 Belegen.

Additive, versionierte Quellenkomponente; die ursprüngliche Importtabelle bleibt erhalten, ihre bestehenden Belege werden einmalig transaktional übernommen. Backup prüft die Vollständigkeit der ursprünglichen Belege. Zentraler Web-Migrationspfad und automatische Vorab-Sicherung vorhanden, kein Rückwärtskompatibilitätsversprechen für ältere Webversionen. Vor Upgrade eine Kopie/Sicherung erstellen, weiterhin nur Testdaten verwenden. Kein Live-Abruf, keine privaten Portaladapter, keine automatische Produktzuordnung; einzelne Herkunftsbelege explizit entfernbar; generischer Dateiimport siehe unten.

Tests: `python3 tools/test_source_links.py`.

### Lokale Listen-Dateien und externe Suchlinks (experimentell)

Unter **Einlesen** oder im Vorhaben unter **Links diesem Vorhaben zuordnen** den Bereich **Lokale Datei einlesen** öffnen. Unterstützt: UTF-8 TXT (eine URL pro Zeile), CSV (Kopf url oder title,url, auch Semikolon), JSON-Liste mit Objekten mit url und optional title, Netscape-HTML-Lesezeichenexport aus Firefox/Chromium. Datei bleibt lokal, Dateiname wird nicht gespeichert, kein Abruf der Links. Bis 2.000 Listeneinträge und 1.000.000 Bytes pro Import; je 100 eindeutige Links einzeln bestätigen oder überspringen, Rest abbrechen. Direkte Zuordnung zu einem Vorhaben weiterhin max. 100. Bei Lesezeichen werden ungültige HTTP(S)-Links, bei Portal-HTML nicht erkannte oder abgewiesene Produktlinks sichtbar gezählt und übersprungen; TXT/CSV/JSON brechen bei ungültigen Links ab. Exakte Duplikate werden sichtbar gezählt; Vorschau/Bestätigung und Revisionsprüfung bleiben erhalten. Ordnerhierarchie, XLSX, direkter Kontozugriff und Preisweckerimport noch nicht unterstützt. Für selbst ausgewählte HTML-Links von Geizhals, Idealo oder Amazon das entsprechende Format wählen (Datei oder Text). Nur enge Produktpfadmuster und bekannte Hosts, keine Kontoarchive oder vollständigen privaten Seiten. Kennungen aus URLs sind unbestätigte Hinweise, gleiche Kennung führt nicht zum Merge; Original-URL bleibt erhalten. Importvorschauen werden lokal in SQLite gespeichert und können nach einem Neustart unter Einlesen → Importjournal fortgesetzt werden.

Beispiel JSON: `[{"title":"Kamera","url":"https://shop.example/camera"}]`.

In Vorhabendetails unter **Weitere Angebote suchen (extern)** Google Shopping oder mydealz öffnen. Erst durch den Klick wird der Titel als Suchbegriff an die externe Website übermittelt; keine Hintergrundabfrage, keine Preisübernahme oder API. 

Portal-HTML testen: Im eigenen Browser die gewünschten Produktlinks bzw. den HTML-Ausschnitt mit diesen Links lokal auswählen und in eine UTF-8-HTML-Datei kopieren (z. B. über die Entwicklerwerkzeuge nur die Linkelemente kopieren). Alternativ die Produkt-URLs direkt als TXT einlesen. Keine kompletten privaten Seiten, versteckten Kontodaten oder Zugangsdaten übernehmen. In der Vorschau insbesondere URLs, Titel und Varianten prüfen. Der Importer entfernt keine beliebigen URL-Parameter; der Filter offensichtlicher Geheimnisparameter ist keine vollständige Datenschutzgarantie.

Tests: `python3 tools/test_list_import.py`, `python3 tools/test_portal_import.py`. CI 46092741896: 127 Tests je Python 3.12/3.13.

### Automatische Vorab-Sicherung und zentraler Web-Schema-Stand

Die lokale Webvorschau benutzt jetzt einen gemeinsamen Migrationspfad: Basis-v1/v2, Import, Preise, Lebenszyklus und Quellen werden in einer SQLite-Transaktion migriert. Die Basis bleibt bei user_version=2; der Web-Versionsmarker web_schema=5 kennzeichnet die zusammenhängende Webmigration. Bei einer bestehenden unterstützten Datenbank mit älterem oder ohne diesen Marker entsteht vor Änderungen eine geprüfte SQLite-Sicherung neben der Datenbank: DATEINAME.pre-migration-<Zufall>.sqlite (Dateirechte 0600). Bei Sicherungs-/Migrationsfehlern bricht die Initialisierung ab; die Transaktion wird zurückgerollt. Bestehende unvollständige oder unbekannte Komponenten werden nicht stillschweigend neu angelegt. Neue Web-DBs werden mit 0600 angelegt; bestehende Dateirechte bleiben unverändert. Kein Rückwärtskompatibilitätsversprechen für alte Programme, diese vor Update beenden. Nur vertrauenswürdige lokale Dateien/Testdaten; Migrationen über eigenständige alte CLI-Prototypen nutzen den Web-Schutz nicht.

Wiederherstellung in eine **neue** Datei über backup_db.py bei gestoppter Anwendung oder GUI für eigene verwaltete Sicherungen (siehe unten); kein automatischer Restore-Test und keine automatische Löschung der Vorab-Sicherungen. Reale Migrations-/Mehrprozessabnahme weiterhin offen.

Tests: `python3 tools/test_web_schema.py`.

### Quellenregister und Verbindungstest (experimentell)

Unter **Einstellungen** stehen Quellen und ihr geplanter Zugriffsweg. Auf ausdrücklichen Klick wird für fest hinterlegte öffentliche Hosts DNS/TLS geprüft; nur der Referenzhost example.com erhält einen HTTP-HEAD-Abruf. Keine Portal-HTTP-Abrufe, Login-Daten, importierten URLs oder Wunschdaten. DNS-Adressen werden auf öffentliche Ziele geprüft, numerisch verbunden und TLS-Zertifikate zum ursprünglichen Host validiert; keine Weiterleitung, kein Proxy, ein Verbindungsversuch, 12 Sekunden Worker-Zeitlimit. Globale Laufbegrenzung, mindestens 60 Sekunden Ruhezeit pro Quelle, bei HTTP 403/429 mindestens eine Stunde bzw. längeres Retry-After. Letzter Versuch und letzter Verbindungserfolg bleiben getrennt gespeichert. Noch kein Sammeltest, Verlaufsprotokoll, Zeitplan oder Live-Adapter. Bei Prozessabbruch wird ein veralteter Lauf beim nächsten Test bereinigt.

Die lokale HTML-Extraktionsprobe (bis 50.000 UTF-8-Bytes) nutzt den vorhandenen Extraktor; nur Anzahl unbestätigter Kandidaten, EUR, Versand, Kennung und Hinweise, keine Speicherung/Live-Verifikation. Keine privaten HTML-Inhalte einfügen. Neue Web-Schemaversion 2 migriert v1 mit Vorab-Sicherung.

Tests: `python3 tools/test_source_registry.py`. CI 46092029988: 118 Tests je Python 3.12/3.13; Netzwerkresultate simuliert.

### Browserexport und einzelne Importzeilen (experimentell)

Unter **Einlesen → Browserexport (Bookmarklet)** die Adresse kopieren und in Firefox/Chromium ein eigenes Lesezeichen mit dieser Adresse erstellen. Auf der eigenen Geizhals-, Idealo- oder Amazon-Wunschliste den gewünschten Bereich markieren und das Lesezeichen anklicken. Ohne Markierung erst die Prüfung aller sichtbaren Links bestätigen. Das Bookmarklet untersucht ausschließlich aktuell sichtbare Produkt-Linkelemente auf dem unterstützten HTTPS-Host und erzeugt nach einer zweiten Bestätigung eine lokale JSON-Datei; kein Abruf, Login, Cookie-/Speicherzugriff oder direkter Transfer. Bekannte Trackingparameter werden entfernt, nur eng begrenzte bekannte Selektoren erhalten; unbekannte Parameter und Fragmente werden abgewiesen. Es lädt keine weiteren Listenseiten und kann Empfehlungen enthalten. Keine vollständige Datenschutzgarantie, nur auf vertrauenswürdigen eigenen Seiten verwenden und Datei/Vorschau kontrollieren. In der lokalen Anwendung die JSON-Datei einlesen und das Herkunftslabel selbst wählen. Browser-/Portal-Praxistest offen.

In der Vorschau einzelne Links markieren und **Nur markierte Links übernehmen** wählen, alternativ **Alle Links dieser Seite bestätigen**. Nicht ausgewählte Links zählen als bewusst übersprungen; keine Auswahl führt zu keiner Änderung. Die gesamte Seite oder der Rest kann weiterhin übersprungen/abgebrochen werden. Jede Bestätigung ist einmalig; Konflikte verlangen neue Vorschau. Vorschau und Ergebnisstatus werden dauerhaft lokal im Importjournal gespeichert; noch kein Undo kompletter Importe; einzelne Herkunftsbelege reversibel.

Tests: `python3 tools/test_import_selection.py`, `node --test tools/test_browser_export.js` (Node nur für Entwicklungstests). CI 46093150378: 134 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

### Importjournal und Wiederaufnahme (experimentell)

Unter **Einlesen → Importjournal** offene Importe fortsetzen oder den Rest abbrechen. Pro Zeile Status und ggf. Vorhabenbezug; bestätigte Seiten und Fortschritt in einer Transaktion. Fortsetzen erzeugt eine neue Vorschau und macht frühere Bestätigungslinks ungültig. Bei geändertem explizitem Zielvorhaben Rest abbrechen und neu importieren. Maximal vier offene, 30 gespeicherte Importe mit bis zu 2.000 Einträgen je Import. Keine automatische Verdrängung; abgeschlossene oder abgebrochene Journale können ausdrücklich entfernt werden, ohne Vorhaben/Quellenbelege zu löschen. Auch unbestätigte/übersprungene Titel und URLs bleiben bis dahin lokal gespeichert und sind Bestandteil vollständiger SQLite-Sicherungen; nur bereinigte eigene Links importieren. Einzelne bestätigte Herkunftsbelege über Vorhabendetails korrigierbar, kein Undo kompletter Importe. Web-Schema 2→3 mit Vorab-Sicherung.

Tests: `python3 tools/test_import_journal.py`. CI 46093619655: 143 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

### Quellenkorrekturen und Archivierung (experimentell)

Unter **Vorhaben → Quellenlinks und Herkunft → Zuordnung korrigieren** einen einzelnen Herkunftsbeleg entfernen. Andere Herkunftslabels, Vorhaben, Notizen, Preise und Importjournale bleiben erhalten. Der ursprüngliche Beleg erscheint mit Zeitstempel unter **Quellenkorrekturen / Protokoll** und kann ausdrücklich wiederhergestellt werden, solange keine neuere Korrektur oder erneute Zuordnung entgegensteht. Ein erneuter ausdrücklich bestätigter Import darf einen entfernten Link wieder zuordnen oder ein neues Vorhaben anlegen; kein automatisches Reaktivieren oder Merge. Der Auditverlauf bleibt lokal erhalten. Bei gemeinsam genutzten URLs bleibt ein gültiger Anker erhalten. Web-Schema 3→4 mit Vorab-Sicherung.

Archivierung und Reaktivierung ausschließlich über **Entscheidung** (auch Massenaktionen), nicht über das Bearbeitungsformular. Bearbeitung ändert den Archivstatus nicht. Alte eigenständige CLI bleibt separat. Kein Undo kompletter Importe oder Lebenszyklusentscheidungen.

Tests: `python3 tools/test_source_corrections.py`. CI 46094953744: 151 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

### Sicherung und Wiederherstellung in den Einstellungen (experimentell, Linux)

Unter **Einstellungen → Sicherung und Wiederherstellung** vollständige SQLite-Sicherung erstellen, herunterladen, in eine separate Datei wiederherstellen oder manuell testen. Der private Ordner neben der aktiven DB heißt DATEINAME.backups (0700), Dateien 0600; keine frei eingebbaren Dateipfade, keine fremden SQLite-Uploads, kein automatischer Wechsel der aktiven Datenbank. Es wird ausschließlich aus eigenen verwalteten Sicherungen wiederhergestellt. Zum separaten Start einer wiederhergestellten Kopie den angezeigten Terminalbefehl aus dem Projektordner verwenden; der bisherige Bestand bleibt unverändert. Keine Sicherung enthält Verschlüsselung; Kopien/Downloads privat und getrennt vom Repo aufbewahren. Betrieb setzt ein vertrauenswürdiges lokales Linux-Datenverzeichnis und einen einzelnen berechtigten OS-Nutzer voraus.

Max. 30 Sicherungs-/Kopiedateien und 128 MiB pro Datei; Snapshot-Verarbeitung mit 30-Sekunden-Prüfdeadline und einer prozessübergreifenden Dateisperre. Keine automatische Löschung; nur einzelne verwaltete Sicherungen mit ausdrücklicher Bestätigung entfernen; wiederhergestellte Kopien ausschließlich manuell bei gestoppter Kopie entfernen. Bestehende Migrationssicherungen bleiben separat. Der manuelle Wiederherstellungstest erstellt eine temporäre Kopie, prüft Integrität/Fremdschlüssel und vergleicht logische Inhalte; die Testkopie wird entfernt, letzter Teststatus lokal gespeichert. Nach 30 Tagen oder bei geänderter/entfernter geprüfter Sicherungsdatei fällig (Datei-Metadatenvergleich, keine kryptografische Überwachung im Hintergrund), noch kein automatischer Zeitplan. Kein Test einer kompletten Anwendungsinstallation. Getrennte JSON-Datenpakete mit Vorschau und Restore in neue Datei siehe unten; externe Sicherung und reale Abnahme bleiben offen.

Tests: `python3 tools/test_managed_backups.py`. CI 46096338600: 162 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

## Datenschutz

Dieses Repository ist öffentlich. Private Wunschlisten, Kontodaten, Cookies, Zugangsdaten, echte Kaufdaten und private Screenshots gehören ausschließlich in lokale Datenverzeichnisse und niemals in Git.

## Projektprinzip

Eigenständiges Projekt; geeignete Lösungen aus eShop-Kompass, VR-Navigator, Pokédex, Buch-Radar und Webpage Analyzer nach Prüfung gezielt übernehmen. Kein verpflichtender gemeinsamer Code-Kern. Fremdcode nur nach Lizenzprüfung; keine Lizenzentscheidung vor der Vorlagenwahl.

### Getrennte Datenpakete (experimentell)

Unter Einstellungen → Getrennte Datenpakete persönliche Daten oder Abgleichsdaten als versioniertes JSON herunterladen und eine eigene JSON-Datei zur Vorschau hochladen. Persönlich enthält Vorhaben, manuelle Preise, Varianten, Zuordnungen, Lebenszyklus- und Import-/Korrekturjournale; keine Quellenprüfungen. Abgleich enthält derzeit ausschließlich abgeschlossene technische Quellenprüfungen, noch keine automatisch abgerufenen Preise. Keine aktiven Importvorschau-Schlüssel exportieren. Dateigrenze 4 MiB, 70.000 Zeilen; für größere Bestände Vollsicherung verwenden. Eine Vorschau pro Server, 10 Minuten gültig; nach Neustart erneut hochladen. Persönliche Wiederherstellung erzeugt leere neue DB mit Paketinhalt; Abgleich kopiert aktuellen Bestand und ergänzt ausschließlich fehlende Quellenprüfungen. Bereits vorhandene Prüfungen bleiben erhalten; Konfliktquellen werden in der Vorschau genannt und gegen die tatsächliche Kopie erneut geprüft; importierte Prüfungen sind historische Daten, keine aktuelle Verifikation. Keine SQL-/SQLite-Dateiübernahme, keine aktive Zusammenführung oder automatische Umschaltung. Neue Kopie unter Sicherungen separat starten. Pakete unverschlüsselt und privat aufbewahren. Keine echte Browser-/Portalabnahme.

Tests: `python3 tools/test_data_packages.py`. CI 46097216005: 171 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

### Organisation der Vorhaben (experimentell)

Unter Vorhaben → Gruppenübersicht → Gruppen verwalten Kategorien, Kaufprojekte und Tags frei anlegen/umbenennen (je 200, Namen bis 80 Zeichen). Am Vorhaben eine Kategorie, ein Projekt und bis 20 Tags zuordnen oder entfernen; Änderungen mit Zeitstempel protokolliert. Keine automatische Klassifizierung, keine Gruppenlöschung. Filter kombinierbar, Kategorie/Projekt sortierbar (unbekannt zuletzt, gesamter Bestand vor Pagination), Gruppenübersicht zeigt Anzahlen im aktiven bzw. Archivbestand unabhängig von weiteren Filtern. Noch keine inline gruppierte Tabelle, Massenorganisation, Budget oder gespeicherten Ansichten. Web-Schema 4→5 mit Vorab-Sicherung; persönliche JSON-Pakete v2 enthalten Organisationsdaten und lesen alte v1-Pakete als Bestand ohne Gruppen. Abgleichspaket bleibt von persönlichen Zuordnungen getrennt.

Tests: `python3 tools/test_organization.py`. CI 46098030472: 179 Python- und 5 Node-Tests je Matrixlauf erfolgreich.

### Wiedervorlage (Entwicklungsbaustein)

`python3 tools/review_reminders.py` prüft die Kalender- und Sichtungsregeln. Der ursprüngliche isolierte Regelbaustein wurde anschließend in Web-Schema 6 und die Oberfläche integriert (siehe unten).

Persistenter Wiedervorlage-Baustein: Web-Schema 6 mit Vorab-Sicherung, Datenpakete v3 (v1/v2 lesbar), Termin/Audit/Sichtungsfrist in persönlichen Daten. Test: `python3 tools/test_reminder_store.py`. Die Bedienoberfläche wurde im Folgeschritt ergänzt; CI ausstehend.

Wiedervorlage im Vorhabendetail unter Wiedervorlage einstellen oder mit leerem Datum entfernen. In Zu erledigen erscheinen fällige aktive/zurückgestellte Vorhaben ohne Statuswechsel. Sortierbare Spalte und Filter Fällig/Termin in Zukunft/Ohne Termin wirken auf den sichtbaren Bereich; für fällige zurückgestellte Vorhaben Zu erledigen öffnen. Persönliche Sichtungsfrist unter Einstellungen (1–3650 Tage). Keine Benachrichtigung. Termine bleiben bei Archivierung erhalten. CI und Browserabnahme ausstehend.

Massenorganisation: zunächst interner Vorschau-/Bestätigungsbaustein mit gezielten Tagänderungen und atomarer Revisionsprüfung. Noch keine Bedienung in der Oberfläche. Tests in `tools/test_organization.py`, CI ausstehend.

Massenorganisation (Prototyp): In der Vorhabentabelle gewünschte Zeilen markieren und „Organisation vorbereiten“ wählen. Kategorie und Kaufprojekt setzen, entfernen oder unverändert lassen, Tags gezielt hinzufügen/entfernen. Änderungsvorschau zeigt vorher/nachher je Vorhaben und Anzahl Änderungen/No-ops. Erst Bestätigung speichert atomar. Eine Vorschau je Server, 10 Minuten gültig und einmalig, bei Konflikt neue Vorschau. Maximal 50 explizite Vorhaben; kein seitenübergreifendes Auswählen. Keine Preis-/Lebenszyklusänderung. CI ausstehend; C2a-CI 46100256182 erfolgreich.

Gruppierte Vorhabentabelle (Prototyp): unter Filter und Suche Gruppierung nach Kategorie oder Kaufprojekt wählen. Alphabetische Gruppen, ohne Zuordnung zuletzt; Spaltensortierung innerhalb der Gruppen, global vor Pagination. Maximal 50 Zeilen pro Seite, Gruppen können sich über mehrere Seiten erstrecken. Kopf zeigt Seitenanteil und gefilterte Gesamtzahl. Gruppen per Klick einklappen, explizite Auswahl bleibt erhalten. Sortierung/Filter/Gruppierung bleiben in Links erhalten; dauerhafte Ansichten/Klappzustände folgen. CI ausstehend.

Spaltenauswahl: einklappbar unter Spalten auswählen; Auswahl und Vorhaben bleiben immer sichtbar, weitere Spalten einzeln auswählbar. Alle Spalten anzeigen setzt Standard zurück. Zustand bleibt in Filter-, Sortier-, Gruppen- und Seitenlinks erhalten. Sortierung nach ausgeblendeter Spalte wird textlich angezeigt. Noch keine dauerhafte Speicherung. C2b-CI 46100427983: 195 Python + 5 Node je Matrixlauf erfolgreich; C2c-CI ausstehend.

Gespeicherte Ansichten: unter Vorhaben/Archiv/Zu erledigen Filter, Sortierung, Gruppierung und Spalten einstellen. In gruppierter Ansicht die Links „Standard: einklappen/ausklappen“ für speicherbare Klappzustände verwenden; normales Auf-/Zuklappen ist temporär. Links laden die Seite neu und verlieren Auswahlmarkierungen. Unter Gespeicherte Ansichten einen Namen vergeben, öffnen, ausdrücklich aktualisieren oder löschen. Max. 50, keine Seitenposition oder Auswahlmarkierungen gespeichert. Web-Schema 7 mit Vorab-Sicherung, persönliche JSON-Pakete v4 (v1–v3 lesbar), keine Abgleichsdaten. CI ausstehend; C2c.1/2a erfolgreich (198 Python + 5 Node je Lauf).

Kaufplanung (Prototyp): am Vorhaben geplanten Tag oder Zeitraum, Stückzahl, Dringlichkeit und geschätzten Stückpreis in EUR eintragen. Unbekannte Felder leer lassen; alle Felder leeren entfernt die Planung. Kaufplanung im Hauptmenü zeigt geplante aktive Vorhaben, optional zurückgestellte, mit Zeitfilter und sortierbaren Spalten. Gesamtkosten nur bei bekannter Menge und Stückpreis, keine Mehrfachzählung von Alternativen, keine Kaufautomatik. Web-Schema 8 mit Vorab-Sicherung, persönliche Datenpakete v5 (v1–v4 lesbar). CI ausstehend.

C2c-CI 46100902875 erfolgreich: 204 Python + 5 Node je Matrixlauf. Kaufplanungs-Zeitfilter unterstützt einseitige Grenzen und inklusive Überschneidung; nicht terminierte Vorhaben bei Datumsfilter ausgeschlossen. Neue Kaufplanung noch nicht CI-bestätigt.

Kostenübersichten über Kaufplanung öffnen: nach Monat, Kategorie oder Kaufprojekt gruppieren; Zeitraum, Kaufabsicht und zurückgestellte Vorhaben filtern. Bekannte Teilsumme und Anzahl unbekannter Kosten getrennt; mehrere Monate umfassende Pläne einmal separat, keine künstliche Monatsverteilung. Ohne Termin separat, bei Datumsfilter ausgeschlossen. Gruppierungen sind alternative Sichten und nicht addierbar. Max. 50 Gruppen je Seite, Gesamtsumme umfasst alle gefilterten Vorhaben. C3a-CI 46101135387 erfolgreich (209 Python + 5 Node je Lauf); Kostenübersicht CI ausstehend.

Persönliche Budgets (Prototyp): über Kaufplanung oder Kostenübersichten öffnen. Monats-, Kategorie- oder Kaufprojektbudget anlegen, ändern oder ausdrücklich entfernen. Vergleich gegen bekannte geplante Kosten, separat unbekannte und möglicherweise einem Monat zuzuordnende mehrmonatige Kosten; nicht terminierte Vorhaben separat. Kategorien/Projekte zeitübergreifend. Kein Ist-Ausgabenvergleich oder automatische Freigabe. Web-Schema 9, persönliche Pakete v6 (v1–v5 lesbar). CI ausstehend.

Kaufhistorie: am Kaufvorhaben tatsächliche Käufe oder Teilkäufe erfassen; Gesamtbetrag inkl. Versand und bereits abgezogener Rabatte, optional Händler/Rabatt, nur erhaltenes Cashback. Im Menüpfad Kaufplanung → Kaufhistorie alle Käufe sehen; stornierte optional, nie in Summen. Historische Stückpreisschätzung bei Erfassung für die tatsächliche Menge, nicht rückwirkend geändert. Korrektur per Cashbackänderung oder Storno und erneuter Erfassung; Wiederaufnahme möglich. Keine automatische Lebenszyklus-/Planänderung. Web-Schema 11, persönliche Pakete v8 (v1–v7 lesbar). Kaufkorrekturhistorie für Cashback/Storno/Wiederaufnahme mit vorher/nachher-Werten; frühere unbelegte Korrekturen bleiben unbekannt. CI für Schema 11 ausstehend.

Integrierter Budgetvergleich: gewünschte Stückzahl ist die Gesamtmenge des Vorhabens, nicht eine zusätzliche Bestellung. Alle nicht stornierten Teilkäufe reduzieren die Restmenge, unabhängig vom Kaufmonat; Überkäufe ergeben Restmenge 0, unbekannte Sollmenge bleibt unbekannt. Kostenübersichten zeigen offene Restplanung; Budgets kombinieren tatsächliche Nettokosten mit bekannten Restkosten. Tatsächliche Käufe auch erledigter/archivierter Vorhaben zählen im Kaufmonat (Cashback dem Kauf zugeordnet), Kategorie/Projekt nach aktueller Zuordnung. Mehrmonatige Restpläne separat; keine Bankbuchung, keine automatische Freigabe. Kaufhistorie CI 46102112230 erfolgreich, integrierter Vergleich CI ausstehend.

Zwischenreview Etappe 26: C3b.3c CI 46103208989 erfolgreich (225 Python + 5 Node je Matrixlauf). Normaler Datenbankzugriff ohne Writer-Reservation, Migration weiterhin mit Writer-Lock; lokale Webverbindungen max. 16 parallel, GET max. 256 Felder, vollständige Formulardaten und strikte UTF-8-Dekodierung. Befunde: docs/ZWISCHENREVIEW.md. Neue CI ausstehend; keine produktive Freigabe.

Senior-Review Etappe 26: letzter bestätigter vollständiger Kaufmanager 7d381b9 (225 Python + 5 Node je Matrixlauf); R01/R02 CI 46103682517 grün, R04 CI 46103725868 rot wegen Testfixture, Korrektur und Schutzmaßnahmen zur erneuten CI eingereicht. Web-Schema 10, JSON-Format 7. Legacy-CLI nicht auf Web-Datenbank anwenden. Details [Zwischenreview](docs/ZWISCHENREVIEW.md), aktuelle Freigabereihenfolge [Roadmap](ROADMAP.md). Keine produktive Freigabe.

Etappe 26 Abschluss: [CI 46104164771](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46104164771) erfolgreich für dd2fdcf9 (233 Python + 5 JavaScript je Python 3.12/3.13). Etappe 27.1: Kaufkorrekturen invalidieren die Vorhabenrevision; manuell entfernte exakte Quellen-URLs werden bei Konflikt im allgemeinen Import übersprungen, explizite Zuordnung/Wiederherstellung bleibt möglich. Neue CI offen. Keine produktive Freigabe.

Etappe 27.4: R22/R23 (Revisionsgrenzen, Legacy-Schreib-/Initialisierungsschutz) bestätigt durch CI 46106000686: 244 Python + 5 Node je Matrixlauf. R16: geänderte Geizhals-/Idealo-/Amazon-URLs mit gleicher unbestätigter Kennung wie ein manuell entfernter Beleg oder inaktives Vorhaben werden im allgemeinen Import als Konflikt übersprungen; ausdrückliche Zuordnung bleibt möglich. Keine automatische Zusammenführung; CI 46106250193 bestätigt, keine produktive Freigabe. Zu diesem Zeitpunkt Schema 10/Paketformat 7.

Etappe 27.5 (b9d29f1): Kaufkorrekturhistorie unter „Änderungshistorie“ an der Kaufbuchung, seitenweise; keine künstliche Historie für Altbestände. Änderungen, Buchungsrevision und Vorhabenrevision atomar; Sicherungs- und Paketprüfung der aufgezeichneten Kette. Schema 11/Paketformat 8 (Formate 1–7 lesbar), SQLite-Basisschema 2. CI 46106767936 offen. Keine produktive Freigabe; direkte Korrektur anderer Buchungsfelder und Preis-/Angebotskorrekturen weiterhin offen.

Etappe 27.6: Kaufkorrekturhistorie CI-bestätigt (46106832972, 250 Python + 5 Node je Matrixlauf). Fehlerhafte manuelle Preisbeobachtungen können über Preisverlauf / Beobachtungen korrigieren mit ausdrücklicher Bestätigung und Begründung ausgeschlossen bzw. wieder aufgenommen werden. Originalwerte und Änderungsbelege bleiben erhalten; Bestpreis, historisches Tief, Zielpreisanzeige und Vorhabenliste berücksichtigen nur nicht ausgeschlossene Beobachtungen. Web-Schema 12, JSON-Paket 9 (1–8 lesbar), SQLite-Basisschema 2. Neueste CI 46108636867 offen, keine produktive Freigabe.

Etappe 27.7: Beobachtungsausschluss CI-bestätigt (46108680877, 253 Python + 5 Node je Matrixlauf). Händlerangebote über „Angebot verwalten / korrigieren“ ausdrücklich pausieren, wieder aufnehmen oder bei falschem Händler, falscher URL oder falschem Zustand durch ein neues Angebot derselben Variante ersetzen. Pause erhält gültige historische Tiefs, Ersatz nimmt falsche alte Beobachtungen auch aus historischen Vergleichen. Keine Preisübertragung, keine stille Zusammenführung. Schema 13/Paket 10 (1–9 lesbar), SQLite-Basisschema 2. CI 46148953501 offen, keine produktive Freigabe.

Etappe 27.8a: Angebotspause/-ersatz CI-bestätigt (46148953501 und 46149008282, 256 Python + 5 Node je Matrixlauf). Weitere fehlerhafte Kaufbuchungsfelder über „Änderungshistorie → Fehlerhafte Buchung ersetzen“ korrigieren: Original stornieren, Ersatz mit ursprünglicher Stückpreisschätzung und Begründung atomar erfassen. Höchstens eine gültige Buchung pro Kette; Wiederaufnahme nur wenn alle anderen storniert, weitere Ersetzungen nur am Kettenende. Web-Schema 14, Paket 11 (1–10 lesbar), Basis 2. CI 46149196423 offen; Variantenkorrektur folgt separat. Keine produktive Freigabe.

Etappe 27.8b: Kauf-Ersatzbuchungen CI-bestätigt (46149259822, 259 Python + 5 Node je Matrixlauf). Varianten je Vorhaben ausdrücklich ausschließen, wieder aufnehmen oder durch neue Alternative ersetzen (ohne Preisübernahme). Andere Vorhaben behalten die alte Variante und ihre Preisbelege. Doppelte GTINs werden abgewiesen; weitergehende Identitätskorrektur folgt Etappe 32. Web-Schema 15, JSON-Paket 12 (1–11 lesbar), Basis 2. CI 46158803191 offen, keine produktive Freigabe.

Etappe 27.9a: Variantenkorrektur CI-bestätigt (46158866520, 262 Python + 5 Node je Matrixlauf). Linux-Dateipolitik für Web-/Legacy-Datenbanken und SQLite-Sicherungen: neue DB 0600, vorhandene DB und -wal/-shm/-journal müssen regulär, im Besitz des laufenden Benutzers, Modus 0600, genau ein Hardlink sein; direktes Elternverzeichnis muss diesem Benutzer gehören und darf nicht gruppen-/weltbeschreibbar oder selbst ein Symlink sein. Unsichere Bestände werden nicht automatisch verändert. Empfohlen: privater Datenordner außerhalb des Git-Repos, z. B. `install -d -m 700 ~/.local/share/bestpreis-validator`, danach `python3 tools/web_preview.py --db ~/.local/share/bestpreis-validator/wishes.sqlite`. Bestehende DB nach Beenden aller Zugriffe und Prüfung von Eigentümer, Pfad, Linkanzahl und Nebenfiles gezielt absichern (z. B. `chmod 600 /konkreter/pfad/zur/DB.sqlite` für eine geprüfte eigene reguläre Datei; keine rekursiven chmod-Aktionen, keine Sidecars löschen). Keine automatische Verschiebung, keine Umgehung der Prüfungen durch chmod fremder Dateien. Vertrauenswürdige Vorfahren/Dateisystem und gleichberechtigte Prozesse vorausgesetzt; kein Schutz gegen Prozesse desselben Benutzers oder Root. Schema 15/Paket 12 unverändert. Erste CI 46159224068 wegen Testfixture 0644 fehlgeschlagen, Korrektur 67cdc7a eingereicht; CI 46159272215 und 46159323335 erfolgreich. Keine produktive Freigabe.

Aktueller bestätigter Stand (28.11.2026, 27.9a): Web-Schema 15, SQLite-Basis 2, persönliche/Abgleich-JSON-Pakete 12 (1–11 lesbar); 264 Python + 5 Node je Matrixlauf, [CI 46159323335](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46159323335). Nächste Arbeit 27.9b (R15/R21). Keine produktive Freigabe; die vollständige aktuelle Aufgabenliste und Freigabereihenfolge stehen in ROADMAP.md.

Etappe 27.9b.1 (in Arbeit): Basistextgrenzen, Legacy-Zielpreis und Entscheidungszeit vor dem Schreiben mit Paketgrenzen abgestimmt; Zeilenfehler beim Paketvalidieren ohne private Feldwerte lokalisiert. Keine automatische Altbestandsreparatur. Neue Regressionen eingereicht, CI noch nicht bestätigt; übrige R15/R21-Prüfungen offen. Schema-/Paketversionen unverändert.

27.9b.1 CI 46161140595 bestätigt (267 Python + 5 Node je Matrixlauf). 27.9b.2 in Arbeit: gemeinsame Diagnose- und Importjournal-Zählerregeln, exakte Importziel- und UTF-8-Grenzen; neue Regressionen eingereicht, CI ausstehend. Keine Schemaänderung, keine produktive Freigabe.

27.9b.2 CI 46161413346 bestätigt (270 Python + 5 Node je Matrixlauf). 27.9b.3: persönliche Exporte mit privater Probewiederherstellung, direkte Paketdicts revalidiert; CI ausstehend. Optionaler lokaler Altbestandscheck ohne Reparatur oder Migration: `python3 tools/data_packages.py --check-db ~/.local/share/bestpreis-validator/wishes.sqlite --kind personal` (für Quellenprüfungen `--kind sync`). Nur aktuelles Web-Schema, private vorhandene Datei; Ausgabe Tabellen/Zeilenordinal/Zähler ohne persönliche Feldwerte. Exit 0 = keine skalaren Befunde, 1 = Befunde, 2 = unvollständige Prüfung. Keine vollständige Restore-/Schemaabnahme; Vollsicherung bleibt unabhängig von JSON-Kapazität. Keine produktive Freigabe.

27.9b.3 R27: ausgewählte direkte Fach-/Legacy-IDs und Revisionen werden vor SQLite exakt typ-/bereichsgeprüft; Regression eingereicht, CI ausstehend. Weitere Pfade siehe Roadmap.

27.9b.3 CI 46161945200 bestätigt: 274 Python + 5 Node je Matrixlauf. 27.9c.1: Korrekturformulare für Angebote/Beobachtungen binden die aktuelle vorhabenspezifische Variantenrevision; alte Formulare nach Ausschluss/Wiederaufnahme werden abgewiesen und müssen neu geladen werden. Weitere ID-Grenzen ergänzt. CI ausstehend; keine produktive Freigabe.

27.9c.2 R29: aktuelles Web-Schema 15 wird zusätzlich gegen eine vertrauenswürdige In-Memory-DDL-Referenz geprüft. Fehlende/veränderte Indizes, Spalten, Constraints und zusätzliche persistierte Objekte führen zur konservativen Ablehnung beim Öffnen/Inspect/Backup; keine automatische Reparatur. Absichtlich keine beliebigen benutzerdefinierten persistenten Indizes/Trigger/Views in verwalteten v15-Dateien; TEMP-Objekte ausgenommen. Bestehende reguläre Dateien benötigen keine Migration. Historische Layouts und reale Upgrade-Kompatibilität weiter prüfen; CI ausstehend.

27.9c.2 CI 46162806472 bestätigt (279 Python + 5 Node je Matrixlauf). 27.9c.3 R30: konservative Strukturprüfung nun auch für unterstützte historische Layouts vor Migration und Snapshot; keine automatische Reparatur. Synthetische Migrationsfixtures für alle Web-Marker 1–14, reale historische Originaldateien weiterhin abnehmen. CI ausstehend; keine produktive Freigabe.

27.9c.4: automatische Migrationssicherungen sind getrennt von GUI-Backups begrenzt (128 MiB je Snapshot, 30 s Prüf-/Kopierbudget, 30 passende Pre-Migration-Dateien je Datenbank). Bei Grenze bleibt das alte Schema unverändert; alte Kopien werden nicht automatisch gelöscht. Bei Bedarf bewusst extern archivieren; für größere Datenbanken ist ein separat geprüfter Upgradepfad erforderlich. Snapshot-Publikation prüft Ziel/Sidecars erneut, synchronisiert die Datei und das Verzeichnis nach Entfernen des temporären Links; bei Fehlern wird nur das eigene Ziel zurückgenommen, ungewisse Bereinigung gemeldet. Nach hartem Prozessabbruch private verwaiste Dateien manuell prüfen, nicht automatisch löschen. CI ausstehend; keine produktive Freigabe.

27.9c.4 CI 46164175990 bestätigt (285 Python + 5 Node je Matrixlauf). 27.9c.5: Restore-Test vergleicht typisierte tatsächliche SQLite-Werte, Schema, Zeilenidentität und Sequenzen anstelle von SQL-Dump-Text. Alte Testbelege bleiben sichtbar, gelten jedoch nicht mehr als aktuell; erneuten Restore-Test in Einstellungen ausführen. Bestehende Sicherungen unverändert. CI ausstehend; keine produktive Freigabe.

27.9c.6: Importjournal prüft strukturelle Abbruch-, Positions- und Zielzuordnungsinvarianten vor Bestätigung und Sicherung. Beschädigte Vorschauhashes autorisieren keine Übernahme; Vorschau ausdrücklich erneut öffnen. Rein transiente Fehler verhindern die Vollsicherung nicht. CI ausstehend.

27.9c.6 CI 46166861430 bestätigt (290 Python + 5 Node je Matrixlauf). 27.9c.7: ungültige historische Quellenprüfungen im Betriebsstatus sichtbar; keine neuen Verbindungstests bis Prüfung, Vollsicherung bleibt möglich. Rückwärts springende Uhr wird als Diagnosefehler mit konservativem Cool-down behandelt. Herkunftsanker/Restore-Audit zusätzlich geprüft. CI ausstehend.

28.1a: gemeinsame HTML-/Preis-Hilfen in tools/web_common.py, Einstellungen/Backup-/Paketdarstellung in tools/web_settings.py. Einstieg weiterhin tools/web_preview.py, unveränderte URLs. Temporäre Sicherungsnamen werden in den Einstellungen bei Bedarf ausgeklappt angezeigt, niemals automatisch bereinigt. CI ausstehend.

28.1b/c: Preis-/Varianten-/Angebotsdarstellung in tools/web_prices.py, Kaufhistorie in tools/web_purchases.py und Kaufplanung/Kostenübersichten/Budgets in tools/web_planning.py. Start und Routen unverändert; keine Schema-/Paketänderung. CI nach korrigiertem R36-Testaufbau ausstehend.

28.1d–f: Organisation in tools/web_organization.py, Importdarstellung in tools/web_import.py, Vorhaben/Ansichten in tools/web_wishes.py; bisheriger Start und Routen unverändert. Importvorschau bleibt bewusst ein transaktionaler Token-Schreibpfad. 28.1c CI bestätigt (296 Python + 5 Node je Matrixlauf), neue CI offen.

28.1g.1: HTTP-Transport, Sicherheitsheader und begrenzte Formulardekodierung in tools/web_http.py; bisheriger Start und Routen unverändert. CI ausstehend.

28.1g.2: GET/POST in tools/web_get.py und tools/web_post.py, Paket-/Sicherungsrouting in tools/web_storage_routes.py, expliziter per-server Zustand in tools/web_state.py. Einstieg, URLs und Datenformate unverändert. 28.1g.1 CI 46168326156 bestätigt (298 Python + 5 Node je Matrixlauf), neue CI ausstehend.

28.1g.3: fachliche POST-Aktionen in tools/web_mutations.py in sechs Gruppen getrennt; web_post.py übernimmt nur validierten Dispatch und Fehlerbehandlung. Exakte Routen, keine Schemaänderung. CI offen.

### Performance-Baseline (synthetisch)

Aus dem Repository: `python tools/benchmark_web.py --sizes 100 1000 5000 10000 --repeat 3`. Erzeugt ausschließlich eigene temporäre Datenbanken, führt lokale HTTP-GETs durch und gibt JSON-Zeilen aus. Kein Zugriff auf eigene Kaufvorhaben und keine Anbieterabrufe. Laufzeiten nach Warmup; SQL-Trace zählt nur nach DB-Open, Python-Peak separat mit tracemalloc; Linux-RSS ist kumulatives Prozessmaximum, kein routenspezifischer Speicherwert. Ergebnisse hängen von Hardware und Umgebung ab. 28.1g.3 CI bestätigt, 28.2a Messlauf offen.

28.2a Baseline erfolgreich: docs/performance/baseline-28.2a.json (CI 46169289018). 28.2b.1: Preisverläufe werden ausschließlich über die bereits vorhandene paginierte Historienseite geladen; Originalbeobachtungen und vollständige Preiszusammenfassung bleiben erhalten. CI/Vergleich offen.

28.2b.1 Vergleichsbenchmark erfolgreich: dichtes Detail 326 → 110 SQL-Anweisungen, 384941 → 153605 HTML-Bytes. Vollständige Rohdaten: docs/performance/after-28.2b.1.json. Laufzeiten aus getrennten CI-Läufen, keine Zielhardware-Aussage. Offline-CI beim Abruf offen.

28.2b.2–3: Varianten-/Angebotsseiten mit je zehn Einträgen; vollständige Best-/Tiefstpreise pro Variante bleiben unabhängig vom Seitenausschnitt. 28.2b.1 CI bestätigt, neue CI und Vergleich offen.

28.2b.3 Vergleichsbenchmark erfolgreich: dichtes Detail 65 SQL-Anweisungen / 73020 HTML-Bytes statt ursprünglich 326 / 384941. Rohdaten docs/performance/after-28.2b.3.json; Seitenabrufe, keine Zielhardware-Abnahme. Offline-CI offen.

28.2b.3 vollständig CI-bestätigt (303 Python + 5 Node je Matrixlauf). 28.2b.4 Rücksprung nach Preisformularen auf der gewählten Varianten-/Angebotsseite; CI offen. Aktueller Gesamtplan in ROADMAP.md, ursprüngliche Vision in docs/KONZEPT.md.

## Zielumgebung hq / Portainer

Docker/Portainer auf SGIN M15 Pro (Celeron J4105) ist verbindliches Bereitstellungsziel. Der erste abgeschottete Compose-Prototyp dient ausschließlich synthetischen Tests (keine Ports, kein Netzwerk, noch keine Browserfreigabe). Siehe [Bereitstellung und Grenzen](docs/DEPLOYMENT.md). 28.2b.4 CI 46174403566 bestätigt, 29.1a Container-Smoke ausstehend.

28.3a: kontrollierter SQL-Referenzvergleich `tools/benchmark_list.py` (32/32 gleiche Ergebnisse), Standardliste bei 10.000 Vorhaben 38,117→0,472 ms reine SQL-Abfrage, 1698000→11000 approximierte VM-Schritte. Gruppierung und Preissortierung ebenfalls verbessert; Titelsortierung/Suche geringfügig langsamer. Rohdaten docs/performance/list-comparison-28.3a.json. CI-Hardware, keine hq-Abnahme; vollständige Offline-/Container-CI noch nicht vollständig geprüft.

28.3b kontrollierter Versuch 46180469072: 64/64 exakte Ergebnisparität; bei 10000 Vorhaben Datum 348000→136000 VM-Schritte / 6,934→3,077 ms, Menge 360000→137000 / 7,075→2,766 ms, Dringlichkeit 385000→137000 / 7,451→2,824 ms, Restkosten 411000→272000 / 7,690→5,120 ms, gekauft 420000→254000 / 8,288→5,291 ms, Restmenge 301000→250000 / 6,094→5,148 ms. Titel leicht schlechter (2,098→2,422 ms); kleine Bestände teils langsamer. Kostenübersicht/Budget weitgehend neutral bis schlechter, daher remaining_scope und beide Aggregationsänderungen zurückgenommen: cost_summary und personal_budgets exakt auf Referenzimplementierung zurückgesetzt. Kaufplanung bleibt optimiert. Rohdaten des Versuchs (nicht finaler Zustand) docs/performance/planning-experiment-28.3b.json. Erneute vollständige Messung und CI nach Rücknahme ausstehend. Kein Schemawechsel. Keine Zielhardwareabnahme.

28.3c abgeschlossen: 624 Regressionstest-Ausführungen, 96/96 kontrollierte Vergleiche, finale Rohdaten docs/performance/final-28.3.json. 29.1b.1: versioniertes isoliertes Testimage als CI-Artefakt und compose.image.yaml (ohne Build/Pull); CI offen, kein produktiver Stack. Siehe docs/DEPLOYMENT.md.

29.1b.1 Push-Container-CI 46181916727 / Job 141093170577 erfolgreich, Log geprüft. Compose-Parität, Build mit festem Basisdigest, Isolation, Rechte, HTTP, Recreate, Export und Prüfsummen, Reload mit gleicher Image-ID, Start ohne Build/Pull und erhaltener synthetischer Datensatz bestätigt. Artefakt 15277308370, 45002570 Bytes, Ablauf 12.12.2026 19:35:29 UTC: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46181916727/artifacts/15277308370 (Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd). Kein Registry-Push und keine Installation auf hq; Portainer- und Netzwerkabnahme offen. Offline-CI beim Dokumentieren noch laufend.

## Entwicklungsübergabe (29.1b.1)

[Aktuelle Übergabe](docs/UEBERGABE.md) · [Verbindlicher Plan](ROADMAP.md) · [Deployment](docs/DEPLOYMENT.md). Referenzstand 62afc5c: PR-CI 46182036026 erfolgreich (Jobs 141093533277/141093533559, je 307 Python + 5 Node, 624 Ausführungen); PR-Container 46182036014 erfolgreich (Job 141093533457, Compose-Parität/Export/Reload/Persistenz); alle drei Joblogs geprüft. PR-Container baut den synthetischen Merge-Commit 319baffe58eef0985ced5416f11ed48dccb63f22; herunterladbares Push-Artefakt bleibt separat am Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd. Kein Release, main unverändert. Nächster Schwerpunkt 29.2: persistente Pfade, externe Sicherungen, danach sicherer Netzwerkzugriff. Keine produktive Freigabe.
