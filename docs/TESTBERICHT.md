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

## Zweiter Offline-Testlauf (28.11.2026)

Python 3.13.5, ohne Netzwerk oder zusätzliche Pakete. Originaldateien lokal anhand der Git-Blob-SHAs abgeglichen: price_probe.py e12e208beba61100dce4cb3aa4ecdcee97bf737d (11 Tests), offer_validation.py 0d56f580760bbb46efa76721de04f46abbd96c25 (5 Tests). Neue offline_pipeline.py 7b5cb4585ac2cc846d5a63ce178f48ead6f48558 (8 Tests), veröffentlichter Blob identisch. Alle 24 Tests bestanden.

```sh
python3 tools/price_probe.py --self-test
python3 tools/offer_validation.py
python3 tools/offline_pipeline.py test
python3 tools/offline_pipeline.py benchmark
python3 tools/offline_pipeline.py fixtures
```

Benchmark: 15 synthetische HTML-Fälle, 9 erwartete EUR-Rohpreiskandidaten, 7 erkannt, 0 zusätzliche, 2 verpasst, 0 Ausnahmen. Kandidatenpräzision 7/7, Recall 7/9 (77,8 %). Fehlende Verfahren: Microdata und referenzierte JSON-LD-Offers. Die Metrik vergleicht nur Preiswerte als Multimenge je Fall; sie misst weder Händlerabdeckung noch korrekte Produkt-/Angebotsidentität oder echte Kaufbarkeit. Kein unabhängiger Holdout; Korpus muss dafür erweitert werden.

Integration: Review bindet sich an Snapshot-Hash (URL, Zeitpunkt, HTML) und Kandidatenindex. Ohne explizite manuelle Bestätigung kein Gesamtpreis; GTIN, Varianten-ID, Verkäufer, Stückzahl 1, Versand, bedingter Preis, Zustand, Verfügbarkeit und Alter werden geprüft. Varianten-ID, Verkäufer, Versand und Rabattfreiheit sind manuelle Angaben, nicht aus HTML unabhängig verifiziert. Auch die URL wird nur syntaktisch geprüft, nicht abgerufen. Mehrdeutige Kandidaten werden nicht automatisch ausgewählt. Nur Neuware/EUR/Einzelstück; keine produktive Validierung, kein automatisches Merge. Revisionsbindung schützt nicht gegen absichtlich falsche manuelle Angaben. Konflikte zwischen mehreren GTIN-Feldern, eingebettete Rabattbedingungen, Mehrfach-Seller und Adapterversionen noch separat absichern.

Praktischer Vergleich externer Kandidaten weiterhin offen: direkte GitHub-Auflösung scheitert im lokalen Container, Docker/Podman fehlen. GitHub-Anbindung erlaubt Dateiprüfungen. extruct, price-parser und Dedupe nicht installiert; RapidFuzz, BeautifulSoup, lxml, FastAPI, HTTPX und Playwright importierbar (kein Funktionstest). Keine externen Pakete installiert oder Projekte ausgeführt.

## Dritter Offline-Testlauf (28.11.2026)

Erster GitHub-Actions-Lauf für vorherigen Stand: erfolgreich, https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46086956152 (Commit 2090c0267c05bcb70bf32b9ebea21fedaaec6c41). Neuer Workflow enthält zwei zusätzliche Module; neuer CI-Erfolg noch nicht bestätigt.

Lokaler Python 3.13.5-Test: 11 Preisextraktion + 5 Angebotsprüfung + 8 Offline-Pipeline + 9 Extraktor v2 + 6 SQLite = 39 bestandene Tests. Nach letztem Microdata-Fix wurden die neun v2-Tests erneut ausgeführt; alle übrigen Dateien blieben unverändert. Veröffentlichte Blobs entsprechen den lokalen: extraction_v2.py 39af7b45567bd086018e7d5bb4f53b1ff2f57607; wish_store.py e85e4ca92cb0d7b41b9f03625e9bfd78a88a7419.

Reproduktion:
```sh
python3 tools/extraction_v2.py
python3 tools/wish_store.py test
PYTHONPATH=tools python3 -c "from extraction_v2 import extract_v2, benchmark; print(benchmark(extract_v2))"
```

Gleicher bekannter 15-Fälle-Korpus: v1 7/9 erwartete EUR-Rohpreise, v2 9/9, keine falschen Kandidaten und keine Ausnahmen. Kein Holdout, keine reale Händlergenauigkeit. v2 erkennt lokale eindeutige JSON-LD-Referenzen und einen engen Microdata-Teilbereich (explizite Scopes, meta/link); komplexe HTML-Strukturen, widersprüchliche Formate und doppelte JSON-Schlüssel bleiben offen. v2 bleibt experimentell und ist NICHT in evaluate() der alten Review-Pipeline eingebunden. GTIN-Konflikt und potenzielle Preisbedingungen werden markiert, Verkäufer nur als Hinweis; keine bestätigten Preise.

SQLite-Prototyp: CLI add/list mit temporärer Datei zusätzlich erfolgreich ausprobiert. Tests zu Persistenz, Kaufidee ohne Produkt, n:m-Alternativen, idempotentem Link, GTIN-Konflikt mit Transaktionsrollback, ungültigen Eingaben/Fremdschlüsseln, unbekannter Schemaversion. Kein produktiver Speicher: keine Migration von Version 1, keine Händlerangebote, keine vollständige Produktpflege (add_variant erzeugt je Aufruf ein Produkt), keine API/GUI, keine belastbaren Mehrprozess-/Backup-Tests.

## Vierter Offline-Testlauf (28.11.2026)

Vorheriger CI-Lauf 46087200659 erfolgreich (Commit 9e4409f26893776fb65cc886acb80d3c0b1138b7). Lokal Python 3.13.5: alle bisherigen 39 Tests erneut bestanden, dazu 8 Tests in store_v2.py und 6 in review_v2.py, insgesamt 53. Nach Fehlerbehebung bei fremder DB wurden die acht store_v2-Tests erneut ausgeführt. Lokale und veröffentlichte Git-Blobs der sieben Module abgeglichen; neue Blobs: store_v2.py 8ae06eed5de4f5c34cdf6ba6e5d3d034a0208277, review_v2.py 82acbeb6334c6994f477889216786baccd307260.

```sh
python3 tools/store_v2.py test
python3 tools/review_v2.py
```

Migration: Schema 1→2 erhält Wunsch/Preis/Zuordnung, neue DB, Wiederöffnen, Bearbeitung/Archiv/Rücknahme, Revisionskonflikt, zusätzliche Modellvariante, ungültige Daten und Fremd-/Zukunftsschema geprüft. Kein Backup-/Restore- oder Mehrprozess-Stresstest. CLI weiterhin add/list; Bearbeitung über Python-Funktionen. Migration nicht an produktiven Daten verwenden.

Review v2: bindet explizite manuelle Freigabe an Snapshot, Kandidatenindex, Extraktorversion und Extraktionsergebnis; alte Review-Objekte abgelehnt. Erkannte Bedingungen, GTIN-Konflikte, Verkäuferwiderspruch blockieren. Kein Nachweis für unerkannte Bedingungen, echte Verkäuferidentität, Variante, Menge oder Versand; keine Live-Verifikation. Komplexe Formate und unabhängiger Holdout offen. CI erweitert, neuer Lauf separat bestätigen.

## Fünfte Etappe: lokale HTTP-Webvorschau

GitHub Actions, Commit 223846bc6bbf4db85edd13a8ba4dc315131263a2: **erfolgreich** unter Python 3.12 und 3.13. Beide Jobdetails enthalten einen erfolgreichen Schritt `python tools/test_web_preview.py`. https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46087667697

53 bisherige Tests plus 6 neue HTTP-/Import-Tests = **59 Tests je Python-Version**. Die neuen Tests verwenden einen echten Loopback-HTTP-Server und temporäre SQLite-Dateien:
- Anlegen, Bearbeitung, Archivierung/Wiederherstellung, veraltete Revision ablehnen.
- CSV-Vorschau ohne Writes, Bestätigung, Wiederholungsimport, einmalige Vorschaufreigabe.
- Host- und CSRF-Prüfung, HTML-Escaping und CSP.
- Ungültige URLs/Preisangaben ablehnen.
- Varianten-URLs unterscheiden und manuell geänderten Titel/Zielpreis schützen.
- Filter und Pagination.

```sh
python3 tools/test_web_preview.py
python3 tools/web_preview.py
```

Keine lokale Ausführung dieses neuen Codes im Modellcontainer; Nachweis über GitHub CI. Keine visuelle Browserprüfung, keine E2E-Tests mit Playwright/Mobilgeräten, keine Belastungs-, Mehrbenutzer- oder Backup-Tests. Server ausschließlich für Loopback und vertrauenswürdige lokale Umgebung; keine Anmeldung, keine LAN-Freigabe. Import: maximal 100 URL-/CSV-Textzeilen pro Bestätigung; exakte URL-Identität statt Produktidentität; bislang nur erste Herkunft je URL. Kein Live-Abruf. Additive Importtabelle ist noch keine eigenständige versionierte Migration. Keine produktiven privaten Daten verwenden.

## Sechste Etappe: manuelle Preisverwaltung

GitHub Actions für Commit 7c656fd06cdbe38ca27701ee95fe0d21819c7f39 erfolgreich unter Python 3.12 und 3.13; beide Jobdetails bestätigen den neuen Schritt test_manual_prices.py. https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46088067425 . Nach Anzeigeanpassung (Commit e0638ede27d0c089fe26ac4bc50d16050a242c34) ebenfalls erfolgreicher Lauf: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46088085890 .

59 vorherige + 8 neue Tests = 67 Tests je Python-Version. Die acht neuen Tests prüfen getrennte Varianten, Versand-/Gesamtpreis, fehlende Versand- oder Rabattinformation, Verfügbarkeitswechsel und unveränderte Historie, 24-h-Grenze/Zukunftszeit, getrennte Zustände, mehrere Beobachtungen in derselben Sekunde, unzulässige Wunschzuordnungen und GTIN-/Angebotsduplikate, HTTP-Workflow einschließlich Zielpreis, HTML-Escaping und unbekanntem Bestpreis. Testdaten sind synthetisch; Ausführung über CI, keine lokale Ausführung im Modellcontainer.

```sh
python3 tools/test_manual_prices.py
```

Keine automatische Preisabfrage oder Live-Validierung, keine Aussage über tatsächliche Kaufbarkeit. Nur manuelle EUR-Neuware für Bestpreis; alle übrigen Zustände/Preisbedingungen separat als Beobachtungen erhalten. Keine nachträgliche Korrektur der Historie, keine automatische Produktzuordnung, keine vollumfängliche Migration/Backup-Prüfung, keine visuelle Browserprüfung oder Performance-Messung. Neue Preistabellen mit separater Komponenten-Schemaversion im experimentellen v2-Speicher; weitere Vereinheitlichung erforderlich. Keine produktiven Daten verwenden.

## Siebte Etappe: Backup/Restore und Jetzt-Ansicht

GitHub Actions für Commit 533a347f049c1b2de6ca1667c8aa6fb68f396ab6 erfolgreich: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46088330694 . 67 bisherige Tests plus 9 neue Tests in test_backup_now.py = 76 Tests je Python-Version. Der neue Schritt läuft unter Python 3.12 und 3.13.

Prüfungen: Snapshot und Restore mit Kaufwunsch, Herkunft und Preisbeobachtungen; restriktive Dateirechte; vorhandenes Ziel bzw. SQLite-Nebendatei nicht überschreiben; Fremddatenbanken und defekte Dateien ablehnen; WAL-Inhalte sichern; niedrigster vergleichbarer Zielpreis je Variante, Kaufabsichtsfilter, Pagination, Altersgrenze und Zukunftsdaten; letzte Beobachtung maßgeblich, Archiv und fehlender Zielpreis ausschließen; HTTP-Ansicht und Filter. Tests verwenden temporäre Datenbanken und synthetische Daten; Ausführung über CI, nicht im Modellcontainer.

`python3 tools/test_backup_now.py`

Grenzen: manuelles Backup/Restore in neue Datei auf Linux; kein automatischer Restore-Test, keine vollständige Schemamigrationsprüfung, keine produktive Freigabe, keine Verschlüsselung oder externe Backup-Kopie. Jetzt-Ansicht zeigt Zielpreistreffer, keine Empfehlung oder Live-Kaufbarkeit. Keine visuelle Browserprüfung, kein reales Quellen- oder Performance-Benchmark. Vollständige Vorlagen- und Live-Prüfung bleibt offen.

## Achte Etappe: Vorhabenübersicht und Lebenszyklus

GitHub Actions Commit 03d9c28f38e62ea9f1ca66d9fdccbd056a22de82: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46090123313 . Beide Python-Versionen 3.12/3.13 haben sämtliche Testschritte einschließlich test_lifecycle.py erfolgreich ausgeführt (Job-Nachlauf bei erster Abfrage noch offen). 76 bisherige + 8 neue Tests = 84 je Python-Version. Zwischencommit bdd09977447b3cff531e7f9d5e9cb815280f004f schlug fehl, weil die abhängige Web-/Schema-Integration noch fehlte; nach Integration sind die Tests erfolgreich.

Neue Tests: Bestandserhalt bei additiver Initialisierung, Verwerfen/Reaktivieren und identischer Wiederimport, atomare Sammelaktion mit Revisionskonflikt, Priorität und 180-Tage-Sichtung, Sortierung vor Pagination (Nullwerte zuletzt), Preis-/Jetzt-Ausschluss, HTTP-Sortierung/klickbare Quellen/Sammelentscheidung, Backup mit Entscheidungsprotokoll. Synthetische Daten; keine visuelle Browserprüfung oder lokale Ausführung im Modellcontainer.

Grenzen: Lebenszyklus als separat versionierte additive Komponente (keine einheitliche Migration oder automatische Vorab-Sicherung), bisher keine Wiedervorlage, Kategorien/Gruppierung, gemerkte Klappzustände, Spaltenwahl, Massenaktionsvorschau oder Rückgängig-Funktion. Alter Archiv-Haken umgeht das neue Entscheidungsprotokoll. Schnellsichtung feste 180 Tage. Preis der günstigsten Alternative ausdrücklich manuell, kein Live-Preis. Keine Quellenverbindung, kein Datenabgleich; offene praktische Vorlagen- und Quellenprüfungen. Nur Testdaten.

## Neunte Etappe: Mehrquellenimport (28.11.2026)

Ausgangscommit 2864d04c695c5333c000680fe6c5c5bc88982282 und CI-Lauf 46090185760 (success) erneut per GitHub geprüft. Acht neue synthetische Regressionstests ergänzt: Bestandsübernahme mit Originalzeitpunkt und Revision, idempotente Herkunft bei inaktivem Vorhaben, mehrere Links und geteilte URL, atomarer Abbruch bei veralteter Vorschau, HTTP-Zuordnung/Konflikt, HTTP-Revisionskonflikt, Backup/Restore der Belege, Ablehnung fehlender Ursprungsbelege und fremder Komponenten-Version. CI-Matrix erweitert. GitHub Actions: [Lauf 46090702824](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46090702824) für Code-Commit e3a8807aff4ea80f9069a9366931fc2483ef752b erfolgreich abgeschlossen; 84 bisherige + 8 neue = 92 Tests je Python 3.12 und 3.13, Joblogs geprüft. Der erste Code-Commit d4451af2ceb4955d46d752c21393e4bf9bb3f9c9 bestand ebenfalls (46090692713); anschließend wurde der Originalzeitpunkt beim Anlegen des Erstbelegs aus der Originaltabelle kopiert. Direkter Git-Clone im Modellcontainer wegen DNS gescheitert, keine lokale Ausführung. Keine Live- oder visuelle Browserprüfung. Weiterhin keine Gesamtmigration mit automatischer Vorab-Sicherung, keine produktive Freigabe.

## Zehnte Etappe: lokaler Datei- und Lesezeichenimport

Ausgangsstand b1d20b9fee5f65cc8da1293050de9e829c8f1ac2: GitHub Actions 46091249026 und 46091245054 erfolgreich abgeschlossen. Neue acht synthetische Regressionstests in test_list_import.py: TXT/CSV/JSON, Lesezeichen/Entitäten/Zähler, defekte/zu große Formate, ignorierter Scriptinhalt, HTTP-Vorschau/Bestätigung, Upload-/CSRF-Grenzen, explizite Zuordnung zu verworfenem Vorhaben, kodierte externe Suchlinks. CI [46091563387](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46091563387) für Commit 10574ade688c1956dd318964d05ecb312786e496 erfolgreich auf Python 3.12 und 3.13; 92 + 8 = 100 Tests je Version. Keine realen privaten Exporte, Live-Abrufe, Browser-/Mobilabnahme, vollständige Migration oder Performance-Prüfung; nur Testdaten. Maximal 100 Einträge und 100.000 Bytes, größere Exporte noch aufteilen.

## Elfte Etappe: zentraler Web-Migrationspfad

Neun synthetische Regressionstests in test_web_schema.py: Neuanlage/erneutes Öffnen und Dateirechte, v1-Vorab-Sicherung, vollständiger v2-Komponentenbestand mit Restore, simulierter Sicherungsfehler, Rollback nach bereits ausgeführter DDL, vier konkurrierende Verbindungen, WAL-Bestand, fremde/unvollständige Altkomponenten, unvollständiger aktueller Marker. Alle Web-Schema-Änderungen innerhalb einer Transaktion; Backup vor erster Änderung bestehender v1/v2-Daten. CI [46091668561](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46091668561) für Commit 010ca0fe3aa970b3e13bbbde0f1bd3e64ac8317d vollständig erfolgreich auf Python 3.12 und 3.13, beide Joblogs geprüft: 100 + 9 = 109 Tests je Version (218 Ausführungen insgesamt in dieser Matrix). Keine lokale Repository-Testausführung; CI-Lauf als Nachweis. Keine reale Datenbankabnahme, kein Prozess-übergreifender Test, keine GUI-Wiederherstellung; alte eigenständige CLI-Migrationen nicht umgestellt. Keine produktive Freigabe.

## Zwölfte Etappe: Quellenregister und Verbindungstest

Ausgangsstand b84c0c859db926d9a9ca0ff69d9b33a874cd37b4, CI 46091774468 erfolgreich. Neun neue Offline-Tests: Alias/Freigaben, private/gemischte DNS-Adressen, Worker-Zeitlimit/ungültige Ausgabe, globale Sperre/persistente Ruhezeit/letzter Erfolg, abgelaufener Lauf und Retry-After, HTTP-CSRF/Freigabe, persistenter Zustand ohne Preisänderung, lokale Extraktion, Web-Schema-1→2-Migration mit Vorab-Sicherung. CI [46092029988](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46092029988) für 303d5945e6d035fe710a47b84c3be6d105479543 vollständig erfolgreich, beide Joblogs geprüft: 109 + 9 = 118 Tests je Python 3.12/3.13 (236 Ausführungen). Keine lokale Testausführung im Modellcontainer. Keine realen Netzaufrufe in CI, keine Portal-HTTP-/Live-Adapter- oder Browserabnahme. Einzeltests statt Sammeltest, kein Verlauf/Queue/Scheduler.

## Dreizehnte Etappe: größere Listen und lokale Portal-Link-Erkennung

Ausgangsstand 42d2a10853c204f7149e130f822eac2d4abf1aa1, CI 46092126856 erfolgreich. Neun neue Regressionstests: Produktkennungen, Host-/Pfad-/Geheimnisfilter, lokale HTML-Auswahl, Portal-Datei/Identitätshinweis ohne Merge, Seitenbestätigung/Überspringen/Replay, Restabbruch, Revisionskonflikt mit Neu-Vorschau, Grenzwerte/Einzelziel und großer Upload. Alte Grenzwerttests an neue Limits angepasst. CI [46092741896](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46092741896) für Commit 5fcf06cf37cf1583ad7bf76c26347dc4b03308c2 vollständig erfolgreich, beide Joblogs geprüft: 118 + 9 = 127 Tests je Python 3.12/3.13 (254 Ausführungen insgesamt). Keine lokale Repository-Testausführung. Keine echten privaten Listen, keine Live-Adapter, kein visueller Browser-Test, keine Messung realer Portalabdeckung. Maximal 2.000 Einträge/1 MB, je 100 Links pro Seite, keine Einzelzeilenauswahl oder persistente Wiederaufnahme.

## Vierzehnte Etappe: lokaler Browserexport und einzelne Importzeilen

Ausgangsstand bf21beb776c425fe67327afda07434acb90744ea, CI 46092846061 erfolgreich. Sieben neue Python-HTTP-Regressionstests (kopierbarer Bookmarklet-Text bei unveränderter CSP, Teilmenge/Replay, ungültige Auswahl, 100 Auswahlfelder, gesamte Seite, Revisionskonflikte ausgewählter und nicht ausgewählter Zeilen); fünf Node-Tests für reine Exportfunktionen (Portal-Hosts/Selektoren, Tracking-/Geheimnisfilter, Auswahl/Sichtbarkeit, Limits). Keine tatsächliche Ausführung im Browser oder auf Portalen, keine echten privaten Daten, kein Importjournal/Undo, keine automatische Pagination. CI [46093150378](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46093150378) für Commit 6f32c2ec07134487a31e07d1e8878b8011839e6e vollständig erfolgreich; beide Joblogs geprüft: 127 + 7 = 134 Python-Tests sowie 5 Node-Tests je Python-3.12/3.13-Matrixlauf (278 Testausführungen insgesamt). Node-20-Deprecation-Warnung für bestehende GitHub-Actions-Versionen; Upgrade der Actions separat prüfen. Keine lokale Browserabnahme.

## Fünfzehnte Etappe: persistentes Importjournal

Ausgangsstand 1cbc0d7082507653441e7b5a93d70d0aa6bda0d0, CI 46093257698 erfolgreich. Neun neue synthetische Tests: Serverneustart/Wiederaufnahme und Replay, Rollback bei Journalfehler nach Wunschschreibvorgang, Abbruch/Entfernen ohne Nutzdatenverlust, offene Importgrenze, Detailstatus, Web-Schema-2→3-Sicherung und Backup offener Einträge, Ablehnung inkonsistenter Journale bei Backup, doppelte Bestätigung, keine Wiederverwendung gelöschter Journal-IDs. Alte Migrationstests an Web-Schema 3 angepasst. CI [46093560892](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46093560892) für 33ac5e56dc82b6df81dc3f6e1ac7fb066577f6fc mit 142 Python + 5 Node je Matrixlauf erfolgreich. Abschließender CI [46093619655](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46093619655) für 0f0eb194f119687b5433724baf524f3221892301 vollständig erfolgreich; beide Joblogs geprüft: 143 Python + 5 Node je Python-3.12/3.13-Matrixlauf (296 Testausführungen insgesamt). Keine echte Portal-/Browserabnahme, kein Undo, keine reale Mehrprozessabnahme, keine produktive Freigabe.

## Sechzehnte Etappe: reversible Herkunftsbelege und protokollierte Archivierung

Ausgangsstand dba8ab1bd6f2120c887e30b0b9bcb14108875f7f, CI 46093723084 erfolgreich. Acht neue Python-Tests: letzter Beleg/Originalzeitpunkt/Status, gemeinsamer Legacy-Anker, mehrere Labels/Revisionskonflikte, erneuter Import und überholtes Undo, atomarer Rollback bei Auditfehler, HTTP/CSRF und persönliche Daten, Web-Schema-3→4/Backup/Restore, veraltete Importvorschau. Bestehender HTTP-Archivtest prüft explizite Entscheidung und Schutz bei normaler Bearbeitung. Alte Migrationstests angepasst. Abschließender CI [46094953744](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46094953744) für 17ba3b929bea55e6ed64c398ca0684d871a5b457: beide Matrixjobs erfolgreich, beide Joblogs geprüft, 151 Python + 5 Node je Python-3.12/3.13-Matrixlauf (312 Testausführungen). Keine echte Browser-/Portalabnahme, kein vollständiges Import-Undo, kein Merge-Undo, kein GUI-Restore, keine reale Mehrprozessabnahme.

## Siebzehnte Etappe: GUI-Vollsicherung und Wiederherstellungstest

Ausgangsstand 670dbc3392087c2f0363686893a601614afb5224, CI 46095057518 erfolgreich. Elf neue Python-HTTP-/Dateitests: private Rechte und Einstellungen, Binärdownload/POST, Wiederherstellung ohne Live-Änderung, Teststatus/Fälligkeit, simuliertes negatives Testergebnis, Pfad-/CSRF-/Löschschutz, Symlinks/Rechte, Sperre/Kapazität, Snapshot-Größenlimit/WAL, simulierter Sicherungsfehler, Teststatus nach Dateiänderung ungültig; kein GUI-Löschen wiederhergestellter Kopien. Keine neuen Datenbanktabellen. Erster CI [46096287660](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46096287660) erfolgreich. Abschließender CI [46096338600](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46096338600) für 9f499a566fbab008a889a699ef36dacbaba9393b vollständig erfolgreich, beide Joblogs geprüft: 162 Python + 5 Node je Python-3.12/3.13-Matrixlauf (334 Testausführungen). Kein Upload fremder SQLite-Dateien, keine getrennten Exporte, keine automatische Zeitplanung, kein vollständiger Anwendungsstart-/Mehrprozess-/Browserabnahmetest oder produktive Freigabe.

## Achtzehnte Etappe: getrennte Datenpakete

Ausgangsstand 6b17a429f3b9f78d615b52dcb985e92c39570741, CI 46096456996 erfolgreich. Neun neue Tests: Datenbereichstrennung und persönlicher Roundtrip, Abgleich nur fehlender Quellen ohne laufende Prüfungen, Vorschau/Bestätigung/Replay, Abbruch/falscher Typ, ungültiges Schema/FK, Vorschau-Schlüssel/Sequenz, HTTP-Download/CSRF, ungültige Diagnose/Datentyp, geänderte Konfliktidentität bei gleicher Anzahl gegen die Kopie. Abschließender CI [46097216005](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46097216005) für bdb61545f4fdee977b17260ca20e76ac16ad8e47 vollständig erfolgreich; beide Joblogs geprüft: 171 Python + 5 Node je Python-3.12/3.13-Matrixlauf (352 Ausführungen). Keine aktive Merge-Funktion, keine echten externen Preis-/Produktdaten, keine Browserabnahme. Web-Schema bleibt 4.

## Neunzehnte Etappe: Organisation der Kaufvorhaben

Ausgangsstand d698a13865c5dedf12e1b71c8257941e0cc25db7. Acht neue Tests: normalisierte Duplikate/Umbenennung, Audit/Revisionsschutz/No-op, globale Sortierung und Filter, Archiv-/Reaktivierungsgruppen, HTTP/CSRF, JSON-Paket-Roundtrip und v1-Kompatibilität, Web-Schema-4→5 mit Vorab-Sicherung, Taglimit und atomarer Rollback. Migrationstests angepasst. CI [46098030472](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46098030472) für 98d891bf017aba191cdba2885c5a3a3bf147de92 vollständig erfolgreich, beide Joblogs geprüft: 179 Python + 5 Node je Python-3.12/3.13-Matrixlauf (368 Ausführungen). Keine echte Browserabnahme, keine Massenorganisation, keine inline Gruppierung, keine produktive Freigabe.

## Zwanzigste Etappe – C2a.1 (Teilstand)

28bb939ed3ae791a76b7c7142a2e812885416298: vier Testmethoden für inklusive Datumsgrenzen, Lebenszyklusausschlüsse, ungültige Daten/Schaltjahr und Sichtungsfrist. CI-Einbindung 0698c8357eb47884a619fa16172b1e7323e99578. Ergebnis noch nicht verifiziert. Keine Persistenz-, HTTP- oder Migrationstests in diesem Teilstand; keine produktive Funktion.

C2a.2a: fünf neue Regressionstestmethoden für Revision/Audit/No-op/Lebenszyklus, Rollback/Datumsvalidierung, Einstellung und Paket-Roundtrip v1/v2/v3, Migration 5→6 mit Vorab-Sicherung und simuliertem Fehler, Snapshot und ungültiges Datum. CI-Ergebnis ausstehend. Keine HTTP-/Browserabnahme.

C2a.2b: zwei zusätzliche Testmethoden (Abfrage und HTTP) für Fälligkeit inklusive heute, zurückgestellt/archiviert/erledigt, Sortierung fehlender Termine, Filter, Sichtungsfrist, CSRF, ungültiges Datum, stale Revision und Entfernen. CI noch nicht verifiziert.

CI [46100167060](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46100167060) für 4bbef06: Python 3.13 fehlgeschlagen in test_source_registry.test_schema_v1_upgrade_backup, Python 3.12 abgebrochen (Matrix-Fail-fast). Die älteren Fixture-Downgrades auf Schema 1/2/3 müssen auch die drei Schema-6-Tabellen entfernen; Test-Fixtures korrigiert, produktive Layoutprüfung unverändert. Erneute CI ausstehend.

C2b.1: drei neue Regressionstestmethoden (mehrere Vorhaben, Vorschau ohne Writes, Tagdelta, No-op, Wiederholung nach Änderung, veraltete Label-/Vorhabenrevision, falsche Typen/IDs, Taglimit und Rollback mitten im Batch). CI ausstehend; keine HTTP-Abnahme dieses Bausteins.

C2a-Abschluss: [CI 46100256182](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46100256182) an d145426d2b0bc29cfc699c9e8491050a2f8b2e94 erfolgreich; beide Joblogs geprüft, je 190 Python-Tests, gesamter Workflow inkl. Node erfolgreich. C2b.2 ergänzt zwei HTTP-Testmethoden für Auswahl/Vorschau ohne Writes, Bestätigung/CSRF/Replay sowie Abbruch, Umbenennungskonflikt und Ablauf. C2b-CI ausstehend; keine visuelle Browserabnahme.

C2c.1: zwei zusätzliche Tests in test_organization.py für globale Gruppen-/Spaltensortierung über 50er-Seitengrenze, fehlende Werte, gefilterte Gesamtanzahlen, Gruppenvalidierung und HTTP/Archiv/Escaping/Einzelauswahl. CI ausstehend. Keine visuelle Abnahme.

C2b-Abschluss: [CI 46100427983](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46100427983) für 037753c37a0a0ad824da1bdb936ac9fc2eabb238, beide Joblogs geprüft: je 195 Python + 5 Node erfolgreich (400 Ausführungen). C2c.2a: ein zusätzlicher HTTP-Test für Spaltenauswahl, versteckte Sortierung, Linkzustand, Pflichtspalten, ungültige/doppelte IDs und Standardansicht. CI ausstehend.

C2c.1 CI 46100548736: 197 Python + 5 Node je Matrixlauf erfolgreich; C2c.2a CI 46100604114: 198 Python + 5 Node je Matrixlauf erfolgreich, beide Joblogs geprüft. C2c.2b.1: vier Tests für Ansichten, Revision, Limits, Sicherungen, Paket v3/v4 und Migration 6→7 mit Rollback. CI ausstehend.

C2c.2b.2: zwei HTTP-Testmethoden für CSRF, Speichern/Öffnen, explizite Klappzustände, Update/Delete mit Revision/Bestätigung, Gruppierungswechsel und ungültige IDs. CI ausstehend. Insgesamt sechs neue Testmethoden in test_saved_views.py für diese Teilstufe.

C3a.1: fünf Tests für optionale Werte/Null/Revision, Zeiträume/Lebenszyklus, Sortierung vor Pagination/Pakete, Migration 7→8 mit Rollback und HTTP/CSRF/Alternativen. CI ausstehend. C2c-Persistenz-CI 46100838630 erfolgreich (202 Python + 5 Node je Matrixlauf), UI-CI noch offen zum Zeitpunkt der Erstellung.

C2c-Abschluss: [CI 46100902875](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46100902875) für 1e3e113eee0a6da886ed325a560d4a6359c2fac4 vollständig erfolgreich, beide Joblogs geprüft (204 Python + 5 Node je Matrixlauf, 418 Ausführungen). C3a.1 Nachschärfung: einseitiger Endfilter, ungültige Zeitgrenzen und sichtbare Sortierrichtung; vorhandene Testmethode erweitert. Neue CI ausstehend.

C3a.1 CI [46101135387](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46101135387) am Commit 396518a erfolgreich, beide Joblogs geprüft, 209 Python + 5 Node je Matrixlauf. C3b.1 drei neue Testmethoden für Monat/Zeitraum/Dimensionen/Null/Unbekannt/Lebenszyklus, exakte große Summen und volle gefilterte Menge unabhängig von Seitenoffset, HTTP/Filtervalidierung. CI ausstehend.

C3b.1 CI 46101470900 erfolgreich, beide Joblogs geprüft (212 Python + 5 Node je Matrixlauf). C3b.2a: vier neue Methoden für Budget-CRUD, Revision/Null/Duplikate, Monatsunsicherheit, Dimensionen, Paketkompatibilität und Migration/Rollback. CI ausstehend.

C3b.2b: zusätzlicher HTTP-Test für Budgetanlage/CSRF, ungültigen und doppelten Betrag/Scope, Überschreitung, Revisionskonflikt, explizite Löschung und Erhalt des Vorhabens. Insgesamt fünf neue Testmethoden, CI ausstehend.

C3b.3a: vier Tests für Teilkäufe, historischen Schätzsnapshot, Cashback/Storno/Wiederaufnahme, Revision, ungültige Werte, unbekannte Schätzungen, Paket v6/v7, Migration 9→10 und Rollback. CI ausstehend.

C3b.3b: zusätzlicher HTTP-Test für Kaufanlage, CSRF, Escaping, Revisionskonflikt, Cashbackkorrektur, ausdrückliches Storno und Wiederaufnahme, Planungserhalt und ungültige Sortierung. Fünf neue Testmethoden insgesamt; CI ausstehend.

C3b.2 CI 46101921331 erfolgreich (217 Python + 5 Node je Matrixlauf); Kaufhistorie CI 46102112230 erfolgreich (222 Python + 5 Node je Matrixlauf), beide Joblogs geprüft. C3b.3c drei neue Testmethoden für Monatswechsel, archivierte Ist-Käufe, Cashback, Storno/Wiederaufnahme, Überkauf, fehlende Mengen/Preise, Restkostensortierung und HTTP. CI ausstehend; reale Browser-/Ressourcenabnahme offen.

C3b.3c: [CI 46103208989](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46103208989) für 7d381b9 vollständig erfolgreich, beide Joblogs geprüft (225 Python + 5 Node je Matrixlauf, 460 Ausführungen). R01/R02: drei neue Tests für Lesen während Writer-Reservation, GET-Limit/ungültige UTF-8 und deterministische Handlerüberlast mit anschließender Erholung. CI ausstehend; keine reale Lastmessung.

R04: Regression für 50 sichtbare Vorhaben, 51. ausgeschlossen, max. drei Zusatzabfragen, distinkte Quellenzahl trotz mehrfacher Herkunft, zehn Links je Vorhaben, deterministische Quelle und Tag-Reihenfolge. CI ausstehend; keine Laufzeitmessung auf Zielhardware.

Senior-Review: CI 46103682517 für 1f5909e erfolgreich. CI 46103725868 für 1da9968 fehlgeschlagen: test_page_details_query_count_and_bounds (fehlender imported_links-Fremdschlüsselanker), Python 3.12 abgebrochen. Korrigierte Fixture, vier zusätzliche Testmethoden (SQLite-ID-Überlauf HTTP, Legacy-CLI-Webmarker, doppelte JSON-LD-Schlüssel/NaN in v1/v2); erneute CI offen. Kein lokaler Lauf oder Browser-E2E.

Etappe 26 Abschluss: [CI 46104164771](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46104164771) für dd2fdcf993d395f057d39d43629eed03bbb57ea6 vollständig erfolgreich; beide Jobprotokolle geprüft, jeweils 233 Python + 5 Node, insgesamt 476 Testausführungen. R04/R12/R13 und implementierte Teile R14/R15 bestätigt. Keine Laufzeit-, Browser- oder Live-Quellenabnahme.

Etappe 27.1 (77598e65595c15619d263f3ef59bb8c035160730): R09 atomare Kauf-/Vorhabenrevision bei tatsächlicher Änderung, No-op und Rollback; R16 Konflikt bei exakter URL mit nicht wiederhergestelltem Entfernungsbeleg, einzelne Herkunft, geteilte URL und Journal-/HTTP-Verhalten. Vier neue Testmethoden (erwartet 237 Python + 5 Node je Matrixlauf); bestehende Budgetfixture angepasst. CI und lokale Ausführung noch nicht bestätigt. Keine Schemaänderung. Kaufkorrektur-Audit und geänderte Produktidentitäts-URLs offen.

Etappe 27.1 Abschluss: [CI 46104952558](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46104952558) für 09769b90ddcbbc6d8a4c9d24438a79ea2f2800ea erfolgreich, beide Jobprotokolle geprüft: 237 Python + 5 Node je Matrixlauf, 484 Ausführungen. R09 und exakter R16-Pfad bestätigt, Identitätskonflikte/Audit offen.

Etappe 27.2 / R21: 96ae4ad0a812fb7375171a5a73140e4b2db158d2, eine neue HTTP-/Datenbank-/Paket-Regressionsmethode (erwartet 238 Python + 5 Node je Matrixlauf), CI 46105168515 zunächst laufend. Separates minimales SQLite-In-Memory-Experiment bestätigt Speicherung von abc+NUL+def (SQLite length=3) sowie typeof(revision)='real' nach Addition von 1 zu 2^63−1. Kein lokaler Lauf des Repositorys, keine praktische Abnahme.

Etappe 27.2: CI 46105168515 (96ae4ad) erfolgreich: 238 Python + 5 Node je Matrixlauf, 486 Ausführungen, beide Logs überprüft. Dokumentations-Head 3875cab: CI 46105237971 ebenfalls erfolgreich.

Etappe 27.3: R22/R23 (1169498, 73dc58b und nachfolgende Initialisierungskorrektur). Neue CI-Testdatei test_revision_guard.py mit vier Testmethoden: alle fünf Revisionstabellen, MAX_INT-1 → MAX_INT, atomare Ablehnung, Rollback von Massenaktion/Kauf/Plan/Quellenkorrektur/Import, Paketexport am Grenzwert und Erkennung bereits ungültiger Revision. Zwei weitere Migrationstests in test_web_schema.py: bereits offene v1/v2-Verbindungen und deterministisch verschränkte Initialisierung. Erwartet 244 Python + 5 Node je Matrixlauf; CI noch nicht bestätigt. Kein lokaler Projektlauf. Der erste Zwischencommit enthielt ein fehlendes f-Präfix im SQL der Quellenentfernung, vor dem finalen Stand im Folgecommit korrigiert; Zwischen-CI ist kein Freigabenachweis.

Etappe 27.3 Abschluss: CI 46105937117 erfolgreich; finaler Head 338a3fc: [CI 46106000686](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46106000686) erfolgreich, beide Jobprotokolle geprüft: 244 Python + 5 Node je Matrixlauf, 498 Ausführungen. R22/R23 bestätigt.

Etappe 27.4: aa59d23, vier neue Regressionstestmethoden (u.a. drei Portale, abweichende Kennungen, Provider/Host/Port, Herkunftslabel, ausdrückliche Zuordnung, inaktives Vorhaben, Wiederherstellung, veraltete HTTP-Vorschau und Journal). Erwartet 248 Python + 5 Node je Matrixlauf; Code-CI 46106207945 noch nicht abschließend bestätigt. Synthetische URL-Beispiele, kein Liveabruf und keine echte Portal-/Browserabnahme.

Etappe 27.4 Abschluss: Code-CI 46106207945 und Dokumentations-CI 46106250193 erfolgreich; beide Joblogs letzterer geprüft: 248 Python + 5 Node je Matrixlauf, 506 Ausführungen. R16-Portal-Konfliktschutz bestätigt, reale Portal-/Lastabnahme offen.

Etappe 27.5 (b9d29f1): zwei weitere Testmethoden für Auditkette, No-op, Storno/Wiederaufnahme, Rollback bei Belegfehler, persönliche Paket-Rundreise, Ausschluss aus Sync, korrupte Kette, HTTP-Anzeige, Migration 10→11 und v7→v8 mit unbelegtem Präfix. Historische Migration-/Paketfixtures an neue Tabelle angepasst, ohne frühere Versionsgrenzen zu ändern. Erwartet 250 Python + 5 Node je Matrixlauf. [CI 46106767936](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46106767936) ausstehend. Kein lokaler Projektlauf, keine praktische Abnahme.

Etappe 27.5 Abschluss: CI 46106767936 und 46106832972 erfolgreich. Beide Joblogs letzterer geprüft: 250 Python + 5 Node je Matrixlauf, 510 Ausführungen. Kaufkorrektur-Audit und Schema 11/Paket 8 bestätigt.

Etappe 27.6 (f0f1eb6): drei zusätzliche Regressionstestmethoden für Ausschluss/Rücknahme, alle vier Preisberechnungspfade, gemeinsame Variantenrevision, Aktualitätsgrenze, gültige Nichtverfügbarkeit, stale/no-op, Zuordnungsprüfung, atomaren Rollback, Paket-/Sync-Trennung, ungültige Korrekturkette, Migration 11→12 und Paket v8→v9, HTTP/CSRF/Bestätigung/Escaping. Historische Fixtures angepasst. Erwartet 253 Python + 5 Node je Matrixlauf; neue CI 46108636867 offen. Kein lokaler Projektlauf und keine praktische Browser- oder Lastabnahme.

Etappe 27.6 Abschluss: CI 46108636867 und 46108680877 erfolgreich. Beide Joblogs letzterer geprüft: 253 Python + 5 Node je Matrixlauf, 516 Ausführungen. R19 Beobachtungsausschluss bestätigt.

Etappe 27.7 (b68843f): drei neue Testmethoden für Pause/Wiederaufnahme, Ersatz ohne Preisübertragung, alle aktuellen Berechnungspfade, historisches Tief, gemeinsame Vorhabenrevision, stale/duplicate/unlinked, Rollback, Paket-/Sync-Trennung, ungültige Historie, Migration 12→13 und Paket v9→v10, HTTP/CSRF/Bestätigung/Escaping. Alte Fixtures angepasst. Erwartet 256 Python + 5 Node je Matrixlauf; CI 46148953501 offen. Kein lokaler Projektlauf, keine praktische Browser-/Lastabnahme.

Etappe 27.7 Abschluss: CI 46148953501 und 46149008282 erfolgreich. Beide Joblogs des Code-Commits geprüft: 256 Python + 5 Node je Matrixlauf, 522 Ausführungen. R19 Angebotspause/-ersatz bestätigt.

Etappe 27.8a (d57f2f5): drei zusätzliche Regressionstestmethoden für Ersatzkette, Summen/Restmenge/Schätzsnapshot, Wiederaufnahme-/Doppelzählungsschutz, Rollback bei Auditfehler, persönliche Paket-Rundreise, Sync-Trennung, beschädigte Verbindung, Migration 13→14 und Paket v10→v11, HTTP/CSRF/Bestätigung/Escaping. Historische Fixtures angepasst. Erwartet 259 Python + 5 Node je Matrixlauf; CI 46149196423 offen. Kein lokaler Projektlauf, keine praktische Browser-/Lastabnahme.

Etappe 27.8a Abschluss: CI 46149196423 und 46149259822 erfolgreich. Beide Joblogs letzterer geprüft: 259 Python + 5 Node je Matrixlauf, 528 Ausführungen. Kauf-Ersatzbuchungen bestätigt.

Etappe 27.8b (86ad197): drei weitere Regressionstestmethoden für gemeinsame Varianten, GTIN-Duplikatrollback, Ersatz ohne Preisübernahme, Ausschluss aus allen Preisberechnungen, Wiederaufnahme, unveränderte andere Vorhaben, Mutations-/Revisionsschutz, atomaren Rollback, persönliche Paket-Rundreise und Sync-Trennung, ungültige Historie, Migration 14→15 und Paket v11→v12, HTTP/CSRF/Bestätigung/Escaping. Historische Fixtures angepasst. Erwartet 262 Python + 5 Node je Matrixlauf; CI 46158803191 offen. Kein lokaler Projektlauf, keine praktische Browser-/Lastabnahme.

Etappe 27.8b Abschluss: CI 46158803191 und 46158866520 erfolgreich. Beide Joblogs letzterer geprüft: 262 Python + 5 Node je Matrixlauf, 534 Ausführungen. R19 Kernfunktionen CI-bestätigt; weitergehende Identitätsprüfung und praktische Abnahme offen.

Etappe 27.9a (33ab215, 67cdc7a): zwei neue Testmethoden für Dateirechte, Symlink/Hardlink, unsichere SQLite-Sidecars, unveränderte Bestandsdateien, unsicheres Verzeichnis, Snapshot und private Legacy-Neuanlage. CI 46159224068 fehlgeschlagen: vorhandener Test fremdes Schema erzeugte Datei 0644, daher Sicherheitsablehnung vor Schemaablehnung; Testfixture explizit 0600, keine Lockerung der Dateipolitik. Erwartet 264 Python + 5 Node je Matrixlauf, korrigierte CI 46159272215 erfolgreich; Dokumentations-CI 46159323335 ebenfalls erfolgreich. Kein vollständiger lokaler Projektlauf und keine praktische Installationsabnahme.

Etappe 27.9a Abschluss: CI 46159272215 und 46159323335 erfolgreich. Beide Joblogs letzterer geprüft: 264 Python + 5 Node je Matrixlauf (3.12/3.13), 538 Testausführungen. Keine praktische Installation, Browserabnahme oder vollständige unabhängige Lastprüfung. Web-Schema 15, Paket 12, SQLite-Basis 2. Nächste Etappe 27.9b: R15/R21 Schreib-/Paketvalidierung.


Etappe 27.9b.1: Übergabe-Head 09ed3e226d6fdabad2946dd533c404fb21470238, [CI 46159691994](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46159691994) beide Jobs erfolgreich. Isoliertes SQLite-Schemaexperiment bestätigt drei speicherbare, paketwidrige Werte (2049-Zeichen-Titel, NUL-Titel, negativer Sichtungszeitpunkt). Drei neue Testmethoden in test_data_packages.py: Legacy-Grenzen inklusive Migration und Restore, Entscheidungszeit und atomare Ablehnung, unveränderter nicht exportierbarer Altbestand. Erwartet 267 Python + 5 Node je Matrixlauf, **noch nicht bestätigt**. Lokaler Git-Checkout scheitert an DNS-Auflösung; kein vollständiger lokaler Repository-Testlauf. Web-Schema 15, Basis 2, Paketformat 12 unverändert. Keine produktive Freigabe.

27.9b.1 bestätigt: CI [46161140595](https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46161140595), beide Joblogs geprüft: je 267 Python + 5 Node, 544 Testausführungen. Keine gemessene reale Performance-/Browser-/Installationsabnahme.

27.9b.2: drei zusätzliche Regressionen für Diagnose-Schreib-/Sync-Paket-/Restore-Parität, Importjournal-Zähler mit atomarer Ablehnung und Paket-/Restore-Rundreise sowie UTF-8-/Importziel-Grenzen. Isoliertes Schemaexperiment mit synthetischen Daten reproduziert die alten Zähler-/Diagnoseabweichungen; kein kompletter lokaler Repository-Lauf. Erwartet 270 Python + 5 Node je Matrixlauf, noch nicht bestätigt. Vollsicherungs-/Altbestandsdiagnose und reale Uhr-/Abgleichabnahme offen.

27.9b.2 CI 46161413346 bestätigt, beide Joblogs: 270 Python + 5 Node je Matrixlauf, 550 Ausführungen.

27.9b.3: drei neue Testmethoden für Export-Proberestore bei inkonsistentem Journal, revalidierte mutable Paketdicts und read-only Felddiagnose unabhängig von Paketkapazität mit erhaltener Vollsicherung. Isoliertes SQLite-Experiment: überlanger Titel bei integrity_check=ok. Erwartet 273 Python + 5 Node je Matrixlauf; CI ausstehend, keine vollständige lokale Ausführung, keine praktische Freigabe. Schema 15 / Basis 2 / Paket 12 unverändert.

27.9b.3 R27: zusätzliche Regression für direkte bool/float/str/überlange ID- und Revisionsparameter in ausgewählten Fachfunktionen; nach jeder Ablehnung vollständiger iterdump unverändert. Erwartet 274 Python + 5 Node je Matrixlauf; CI noch nicht bestätigt. Isoliertes SQLite-Experiment bestätigt Bool-Bindung, kein vollständiger lokaler Projektlauf.

27.9b.3 CI bestätigt: 46161869558 (273 Python + 5 Node je Matrixlauf), 46161945200 (274 + 5, 558 Ausführungen), beide Versionen jeweils erfolgreich; Logs geprüft.

27.9c.1: drei neue Testmethoden: HTTP-Korrekturen bei ausgeschlossener, wieder aufgenommener und geteilter Variante; fehlende/veraltete Zuordnungsrevision ohne Teiländerung; zwei Verbindungen mit kontrollierter BEGIN-IMMEDIATE-Wartephase für alle drei Korrekturpfade; direkte obere ID-/Revision-Grenzen für Kaufhistorie, Planung, Wiedervorlage. Erwartet 277 Python + 5 Node je Matrixlauf; CI ausstehend. Keine lokale Vollausführung/Praxisabnahme.

27.9c.2 R29: zwei zusätzliche Testmethoden für sieben Strukturabweichungen bei unverändertem Web-Marker und integrity_check=ok, abgewiesenes Öffnen/Inspect/Backup ohne Veröffentlichung/Änderung, Tokenvergleich und erlaubte TEMP-Objekte. Erwartet 279 Python + 5 Node je Matrixlauf; CI noch nicht bestätigt. Isoliertes SQLite-Experiment: sqlite_master entfernt IF NOT EXISTS und erhält ALTER-TABLE-Spalten in CREATE-DDL. Keine vollständige lokale Ausführung oder reale Upgrade-Abnahme.

27.9c.1 CI 46162649665 bestätigt: 277 Python + 5 Node je Matrixlauf, 564 Ausführungen. 27.9c.2 CI 46162806472 bestätigt: 279 + 5, 568 Ausführungen. Jeweils beide Joblogs geprüft.

27.9c.3 R30: drei neue Testmethoden, darunter synthetische Migration und Snapshot aller Web-Marker 1–14, Ablehnung geänderter Altstrukturen vor Sicherung und DDL, und isolierte Migrationsfehlerinjektion bei leerem Referenzcache. Erwartet 282 Python + 5 Node je Matrixlauf; CI ausstehend. Keine lokalen Volltests oder reale historische Bestände geprüft.

27.9c.4 R31/R32: drei neue Testmethoden für Migrationsgrößen-, Zeit- und Anzahlgrenzen mit unverändertem Altbestand; Datei-/Verzeichnis-fsync- und Linkfehler, konkurrierende Zieldatei, neu aufgetauchtes Sidecar vor Veröffentlichung, erfolgreicher Snapshot mit genau einem Link. Erwartet 285 Python + 5 Node je Matrixlauf; CI ausstehend. Injizierte Fehler, kein echter voller Datenträger oder Prozessabbruch; keine lokale Vollausführung.

27.9c.3 CI 46164082968 bestätigt (282 Python + 5 Node je Matrixlauf); 27.9c.4 CI 46164175990 bestätigt (285 + 5, 580 Ausführungen), vier Joblogs geprüft. Isoliertes SQLite-Experiment: zwei verschiedene Strings nach NUL ergeben denselben iterdump-INSERT. 27.9c.5 R33: zwei neue Tests für NUL-Text, BLOB, Sequenzen, gleiche Snapshot-Digests, alte Restore-Belege und ctime-Fingerprint. Erwartet 287 Python + 5 Node je Matrixlauf, CI ausstehend. Keine lokale Vollausführung/Praxisabnahme.

27.9c.6 R34: drei neue Testmethoden für Abbruchsuffix/Zielbindung/Positionen und Snapshot-Ablehnung, kaputte Vorschauhashes ohne Mutation mit anschließendem Resume, seitenübergreifende Duplikate ohne Teilinsert. Erwartet 290 Python + 5 Node je Matrixlauf, CI ausstehend. Keine lokale Vollausführung/Praxisabnahme.

27.9c.5/6 CI 46166757968 und 46166861430 bestätigt (287/290 Python + 5 Node je Matrixlauf), beide Joblogs je Lauf geprüft. 27.9c.7: drei neue Tests für ungültige historische Diagnosewerte/Settings/Netzblockade/Vollsicherung, rückwärts springende Uhr und abgelöste Lease, fehlenden Herkunftsanker und überholten Restore. Erwartet 293 Python + 5 Node je Matrixlauf; CI ausstehend. Uhrsprünge simuliert, kein realer Netzwerkabruf.

28.1a: zwei neue Regressionstestmethoden für kompatible Re-Exports, HTML-/Preis-/URL-Hilfen, Einstellungen/CSRF und rein lesende temporäre Namenszählung (inkl. Symlink und Testverzeichnis). Erwartet 295 Python + 5 Node je Matrixlauf, CI ausstehend. Auslagerung soll bestehende HTTP-Tests unverändert bestehen; keine Browser-/Crash-/Ressourcenabnahme.

CI 46167377013 und 46167469798: fehlgeschlagen; R36-Test test_anchor_and_superseded_restore_inspection erzeugte wegen aktivem FK keinen defekten Zustand. Beide Joblogs je Lauf geprüft. Testfixture korrigiert, kein Produktionseingriff; vollständige CI erneut ausstehend.

28.1b/c: eine neue Testmethode für 13 Renderer-Re-Exports, UI-Labels, reine Lesezugriffe unter query_only, unveränderten Dump und neun GET-Routen. Erwartet 296 Python + 5 Node je Matrixlauf, nach R36-Fixture-Korrektur erneut vollständige CI erforderlich. Keine lokale Vollausführung.

28.1a (mit R36-Testkorrektur) CI 46167728162 bestätigt: 295 + 5; 28.1b/c CI 46167794199 bestätigt: 296 Python + 5 Node je Matrixlauf, 602 Ausführungen; vier Joblogs geprüft. 28.1d–f: eine neue Testmethode für Modulfunktionen, transaktionale Importvorschau, query_only der übrigen Renderer, fünf GET-Routen. Erwartet 297 Python + 5 Node je Matrixlauf; CI ausstehend.

CI 46168148839: beide Jobs am neuen Test fehlgeschlagen (bulk_org_form / BEGIN IMMEDIATE unter query_only). Fixture korrigiert; Anzahl unverändert, kein Produktcode-Workaround. Vollständiger erneuter CI-Lauf erforderlich.

28.1g.1: ein zusätzlicher Test der HTTP-Transportgrenzen (Transfer-Encoding, Body-Limit, doppelte CSRF-Felder, fehlerhafter CSRF), Sicherheitsheader, unveränderter DB und anschließender regulärer Erstellung. Erwartet 298 Python + 5 Node je Matrixlauf; CI ausstehend. Keine lokale Vollausführung.

CI 46168241167 bestätigt (297 Python + 5 Node), CI 46168326156 bestätigt (298 + 5 je Matrixlauf, 606 Ausführungen), beide Joblogs je Lauf geprüft. 28.1g.2: eine neue Testmethode für getrennten Serverzustand und HTTP-CSRF/Vorschautoken-Isolation sowie einmaligen Confirm. Erwartet 299 Python + 5 Node je Matrixlauf; CI ausstehend. Keine lokale Vollausführung.

28.1g.3: ein neuer Test der exakten POST-Routenregistrierung und unbekannten Pfade, CSRF vor Dispatch, unveränderter DB. Erwartet 300 Python + 5 Node je Matrixlauf, CI ausstehend. Keine lokale Vollausführung.

28.1g.2/3 CI 46168750818/46168831858 bestätigt (299/300 Python + 5 Node je Matrixlauf, zuletzt 610 Ausführungen), vier Joblogs geprüft. 28.2a neuer Smoke-Test für synthetisches Fixture und HTTP-Messungen; erwartet 301 Python + 5 Node. Separater Benchmark-Workflow mit vier Größen und 12 Routen; Messung ausstehend. Kein Zeit-Gate, keine Zielhardware-Messung.

CI 46169219505 (Web baseline) / 46169219463 (Offline tests): Fehler beim Server-Cleanup; HTTPServer hat kein close(). Benchmark nutzt nun den eigenen Context Manager, der server_close() aufruft. Keine gemessenen Werte als erfolgreich ausgegeben; Wiederholung erforderlich.

28.2a CI 46169289053/46169295226 erfolgreich (301 Python + 5 Node je Matrixlauf), Benchmark 46169289018 erfolgreich (alle vier Größen, zwölf Routen); fünf Joblogs geprüft. Rohmesswerte archiviert. 28.2b.1: eine neue Regression für bedarfsgerechte Preisverläufe mit vollständigem Tiefstpreis, zwei Historienseiten und unverändertem DB-Dump; bestehender Ausschlusstest angepasst, Smoke mit SQL-/HTML-Grenzen erweitert. Erwartet 302 Python + 5 Node je Matrixlauf; CI und erneute Messung offen.

28.2b.1 Messnachweis: Benchmark 46169692613 erfolgreich, 4 Größen/12 Routen, Rohdaten docs/performance/after-28.2b.1.json. Dichtes Detail bei 10.000 Vorhaben: 326 → 110 SQL-Anweisungen (−66,3 %), 384941 → 153605 HTML-Bytes (−60,1 %), 2612968 → 1123760 Python-Peak-Bytes (−57,0 %), Median 19,764 → 8,280 ms (−58,1 %). SQL/HTML bei allen vier Größen identisch. Unveränderte Liste bei 10.000 Vorhaben dagegen 40,586 → 66,324 ms; unterschiedliche CI-Läufe, keine kontrollierte Hardwaregleichheit, keine exakte kausale Laufzeit-/RSS-Zusage. Separate Historienseite weiterhin 32259 Bytes/7 SQL. Zielhardware und Browser offen. Offline-CI beim Abruf noch laufend.

28.2b.1 Offline CI 46169697067/46169781848 erfolgreich (302 + 5 je Matrixlauf; 614 Ausführungen), vier Joblogs geprüft. 28.2b.2–3: eine zusätzliche Paritäts-/HTTP-Regression, Smoke-Grenzen verschärft, zwei Benchmarkrouten ergänzt; 303 Python + 5 Node erwartet. CI offen.

28.2b.3 Messnachweis: Benchmark 46170222040 erfolgreich, 4 Größen/14 Routen, Rohdaten docs/performance/after-28.2b.3.json. Dichtes Detail bei 10.000 Vorhaben: ursprünglich 326 SQL/384941 Bytes/2612968 Python-Peak-Bytes/19,764 ms, nach Lazy Loading 110/153605/1123760/8,280 ms, nach Pagination 65/73020/563705/3,490 ms. Gesamtänderung −80,1 % SQL, −81,0 % HTML, −78,4 % Python-Peak. SQL-/HTML-Werte über alle vier Größen gleich. Median 3,490 ms ist ein Seitenabruf, nicht der Abruf aller Daten; unterschiedliche CI-Rechner möglich. Zweite Variantenseite 65 SQL/73183 Bytes, einzelne Angebotsseite 7 SQL/7510 Bytes (3 Angebote im unveränderten Benchmark-Fixture, kein 10+-Angebots-Lasttest). Browser/Zielhardware offen. Offline-CI beim Abruf noch laufend.

28.2b.3 CI 46170305570 erfolgreich (303 Python + 5 Node je Matrixlauf; 616 Ausführungen; beide Joblogs geprüft). 28.2b.4 neue Regression für Rücksprung, Validierung vor Mutation und Legacy-Redirect; 304 Python + 5 Node erwartet, CI offen. Kein lokaler Browserlauf.

28.2b.4 Benchmark 46174304534 erfolgreich: vier Größen, 14 Routen, Rohdaten docs/performance/after-28.2b.4.json. Dichtes Detail bei 10.000 Vorhaben: 65 SQL unverändert, 81181 statt 73020 HTML-Bytes (+8161 bzw. +11,2 % durch Rücksprungfelder und Hinweis), 620374 statt 563705 Python-Peak-Bytes; gegenüber Ausgangsbasis weiterhin −80,1 % SQL und −78,9 % HTML. Median 3,486 ms im separaten CI-Lauf, kein kausaler Hardwarevergleich. Offline-CI beim Abruf noch nicht vollständig bestätigt.

28.2b.4 CI 46174403566 erfolgreich (304 + 5 je Matrixlauf; 618 Ausführungen, beide Logs geprüft). 29.1a (vorgezogen): Dockerfile, .dockerignore-Positivliste, Compose mit UID/GID 10001, read-only Root-FS, network_mode none, keine Ports, keine Capabilities, no-new-privileges, benanntes privates Volume, vorläufig 384 MiB/64 PIDs. HTTP-Liveness /healthz nach Host-Prüfung ohne DB-Open; keine Readiness/Sicherungsaussage. CI prüft Build, Isolation, Dateirechte, synthetischen POST und Persistenz nach Recreate; nur CI-Wegwerfvolume wird gelöscht. Neue HTTP-Regression, erwartete 305 Python + 5 Node je Matrixlauf. Kein Docker-Lauf auf Zielsystem, keine LAN-Freigabe, keine Zielhardwaremessung. Basisimage noch nicht digest-gepinnt, graceful stop/Update/Rollback offen. CI ausstehend.

29.1a Offline CI 46175741201 erfolgreich (305 + 5 je Matrixlauf), Container 46175741132 Build/Isolation/HTTP/Recreate erfolgreich, Web-Benchmark 46175734537 erfolgreich; vier Logs geprüft. 28.3a neue Regression; 306 Python + 5 Node erwartet, Vergleich offen.

28.3a: kontrollierter Vergleich CI 46178616296 erfolgreich, 32/32 Szenarien exakt gleiche Zeilen inkl. Reihenfolge/Spalten. Bei 10.000: ID-Standardliste 1698000→11000 approximierte VM-Schritte und 38,117→0,472 ms; Archiv 277000→15000 / 7,175→0,624 ms; Preis asc 2397000→1281000 / 49,426→26,092 ms; Gruppierung 1799000→1208000 / 47,167→31,696 ms; gruppierte Preissortierung 3467000→2080000 / 88,798→56,204 ms. Titel 377000→334000 / 8,870→9,487 ms; Suche 82000→82000 / 5,969→6,026 ms, kleine Laufzeitregressionen ausdrücklich erhalten. HTTP Standardliste 51,953→15,737 ms, Preis 62,121→41,100 ms, Gruppierung 59,283→45,818 ms aus getrennten Läufen (keine kontrollierte Hardwaregleichheit); HTML-Bytes und 7 SQL-Anweisungen unverändert. SQL-Rohdaten inkl. EXPLAIN QUERY PLAN in docs/performance/list-comparison-28.3a.json, HTTP in after-28.3a.json. Keine Zielhardware-/Browserabnahme. 28.3b Planung/Budget prüfen; keine weitere Optimierung ohne Nutzen. Offline-/Container-CI beim Dokumentieren noch nicht vollständig geprüft.

28.3a CI 46178705770 erfolgreich (306 + 5 je Matrixlauf; 622 Ausführungen), Container 46178705825 erfolgreich, drei Joblogs geprüft. 28.3b neue Regression; 307 Python + 5 Node erwartet. 28.3b: Kaufplanung mit materialisierter Seitenauswahl vor Berechnung der Kaufmengen für einfache Sortierung; bei Restkosten/-mengen/Ist-Mengen-Sortierung einmalige Kaufmengenberechnung vor Seitenauswahl. Gemeinsamer remaining_scope-CTE für Kostenübersicht und Budget-Restplanung; exakte Python-Ganzzahlsummen, unbekannte Werte, flexible/undatierte Planung, Ist-Kosten und Ausschlüsse unverändert. Neue Regression aller sieben Sortierungen mit zwei Seiten, Gleichständen, unbekannten/erfüllten Mengen, Storno und unverändertem Dump. Kontrollierter Vergleich 16 Ansichten × 4 Größen gegen dc2191d, gleiche synthetische DB, EXPLAIN/VM-Schritte und exakte Parität; zusätzliche Fixture-Varianten (undatiert/flexibel/erfüllt/unbekannt), bestehender HTTP-Benchmark unverändert. Ergebnisse und CI offen; materialisierte CTEs können bei Summen Mehrkosten verursachen, nach Messung entscheiden.

28.3b kontrollierter Versuch 46180469072: 64/64 exakte Ergebnisparität; bei 10000 Vorhaben Datum 348000→136000 VM-Schritte / 6,934→3,077 ms, Menge 360000→137000 / 7,075→2,766 ms, Dringlichkeit 385000→137000 / 7,451→2,824 ms, Restkosten 411000→272000 / 7,690→5,120 ms, gekauft 420000→254000 / 8,288→5,291 ms, Restmenge 301000→250000 / 6,094→5,148 ms. Titel leicht schlechter (2,098→2,422 ms); kleine Bestände teils langsamer. Kostenübersicht/Budget weitgehend neutral bis schlechter, daher remaining_scope und beide Aggregationsänderungen zurückgenommen: cost_summary und personal_budgets exakt auf Referenzimplementierung zurückgesetzt. Kaufplanung bleibt optimiert. Rohdaten des Versuchs (nicht finaler Zustand) docs/performance/planning-experiment-28.3b.json. Erneute vollständige Messung und CI nach Rücknahme ausstehend. Kein Schemawechsel. Keine Zielhardwareabnahme.

28.3c: Abschluss CI 46180629336 erfolgreich (307 Python + 5 Node je Matrixlauf; 624 Ausführungen), Container 46180629192 erfolgreich, Benchmark 46180624829 erfolgreich, vier Joblogs geprüft. 96/96 kontrollierte Vergleiche exakt gleich; Rohdaten docs/performance/final-28.3.json. Bei 10.000 Vorhaben ID-Liste 1698000→11000 VM-Schritte / 32,994→0,409 ms; Preis 2397000→1281000 / 43,003→21,729 ms; Planung Datum 348000→136000 / 5,015→2,220 ms; Dringlichkeit 385000→137000 / 5,437→2,045 ms. Titel-Sortierungen leicht schlechter; Budget und Kostenübersicht wieder Referenzcode, nahezu gleiche Messung. CI-Hardware, synthetische Daten, keine Browser-/Zielsystem-Abnahme. 28.3 abgeschlossen als abgegrenzte Offline-Phase; R05/R08 reale Messung und R11 übrige Details offen, keine Freigabe.
29.1b.1: Basisimage-Digest aus erfolgreichem Containerlog 141089132848 festgeschrieben; OCI-Revisionslabel, commitbezogener Tag, image-only Compose ohne Build/Pull, Paritätsprüfung der beiden Compose-Konfigurationen. CI exportiert getestetes linux/amd64-Image als gzip-Tar, SHA256-Prüfsummen, Image-ID/Metadaten, Betriebssystem-/Python-Paketinventar (kein vollständiges standardisiertes SBOM), prüft Wiederimport und Start ohne Build/Pull mit erhaltenem synthetischem Volume. Nur Push/manueller Workflow speichert Artefakt 14 Tage; kein Registry-Push, Release, Produktivstack oder automatische Installation. Digest fixiert Basis, keine Garantie byteidentischer Builds; Sicherheitsupdate-/SBOM- und Image-Distributionsentscheidung offen. CI ausstehend.

29.1b.1 Push-Container-CI 46181916727 / Job 141093170577 erfolgreich, Log geprüft. Compose-Parität, Build mit festem Basisdigest, Isolation, Rechte, HTTP, Recreate, Export und Prüfsummen, Reload mit gleicher Image-ID, Start ohne Build/Pull und erhaltener synthetischer Datensatz bestätigt. Artefakt 15277308370, 45002570 Bytes, Ablauf 12.12.2026 19:35:29 UTC: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46181916727/artifacts/15277308370 (Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd). Kein Registry-Push und keine Installation auf Zielsystem; Portainer- und Netzwerkabnahme offen. Offline-CI beim Dokumentieren noch laufend.

Referenzstand 62afc5c: PR-CI 46182036026 erfolgreich (Jobs 141093533277/141093533559, je 307 Python + 5 Node, 624 Ausführungen); PR-Container 46182036014 erfolgreich (Job 141093533457, Compose-Parität/Export/Reload/Persistenz); alle drei Joblogs geprüft. PR-Container baut den synthetischen Merge-Commit 319baffe58eef0985ced5416f11ed48dccb63f22; herunterladbares Push-Artefakt bleibt separat am Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd. Kein Release, main unverändert.

## 29.2a/b – externe Sicherung
Basis b4059be: PR-Offline-CI 46183563521 und Container-CI 46183563515 erfolgreich, drei Jobs und deren Schrittkonklusionen geprüft. Neue vier synthetische Regressionen in test_managed_backups.py: externe Kopie/Restore/Digest, Pfad- und Rechtefehler, Konkurrenz/Grenzen/Schreibfehler/unterbrochene Datei, Zielkollision. Erwartet 311 Python + 5 Node je Matrixlauf; neue CI noch nicht bestätigt. Kein lokaler vollständiger Checkout, keine neue lokale Laufzeitprüfung und keine reale Container-/Datenträgerabnahme. 29.2c offen.

29.2a/b: Commit e9a8350, PR-Container 46189238859 und Push-Container 46189234010 erfolgreich; beide test_managed_backups.py-Schritte in PR-Offline-CI 46189238784 erfolgreich. Vollständige Matrix beim Dokumentieren noch laufend. 29.2c: erweiterter Container-Smoke mit tatsächlicher CLI, getrenntem Daten-/Backup-/Restore-Mount, Konfigurations-/Rechtefehlern, Recreate, unabhängigem Restore und Snapshot-Hash eingereicht; noch kein Ergebnis. Keine zusätzlichen Python-/Node-Unit-Tests in dieser Etappe, keine lokale Container-Ausführung oder reale Abnahme.

29.2a/b: vollständige PR- und Push-CI 46189238784/46189234015 erfolgreich; PR-Joblogs 141116033810/141116034057 jeweils 311 Python-Tests, Node-Testschritte erfolgreich. 29.2c: Workflow 46189491766 ohne Jobs fehlgeschlagen (fehlerhafte Einfügung der YAML-Schrittfolge). Korrigiert, erneuter CI-Nachweis ausstehend; kein fachlicher Test in diesem fehlgeschlagenen Lauf ausgeführt.

29.2c Abschluss: f28144b, PR-Container 46189581806 / 141117080489 erfolgreich, externer Snapshot, unabhängiger Restore und Persistenz im Log bestätigt. PR-Offline 46189581805 / Jobs 141117080560 und 141117080790: je 311 Python + 5 Node, insgesamt 632 Ausführungen, beide Logs geprüft. Push-CI 46189577386/46189577415 ebenfalls erfolgreich. Keine reale Zielabnahme. 29.3a: vier neue HTTP-Regressionen (Origin, Forwarded, doppelte/mehrdeutige Header, Anfrageziele und GET-Framing), erwartete 315 Python + 5 Node je Matrixlauf. CI offen; kein lokaler Checkout, keine Netzwerk-/TLS-/Browserfreigabe.

29.3a: Offline-CI 46190496488/46190492256 fehlgeschlagen, zwei PR-Logs geprüft: Test erwartet 400 für absolutes Anfrageziel, Client setzt fremden Host und erhält 403. Expliziter zulässiger Host isoliert die Zielprüfung; keine Lockerung des Guards. Container 46190496484/46190492247 und Benchmark 46190492242 erfolgreich laut Workflowkonklusion. 29.3b: sechs neue synthetische Auth-Regressionen (unauthentifizierte Routen, Rotation/CSRF/Logout, Challenge, Rate/Ablauf, Sitzungsgrenzen und private Datei), erwartete 321 Python + 5 Node je Matrixlauf. CI offen. Kein lokaler Checkout, keine TLS-/Netzwerk-/Browserabnahme.

29.3a/b: 1f022fe, PR-Offline 46190786004 / Jobs 141120848658 und 141120848902 erfolgreich, je 321 Python + 5 Node (652 Ausführungen), Container 46190786055 / 141120848871 erfolgreich. Drei Logs geprüft. Push-Offline 46190780717, Push-Container 46190780750 und Benchmark 46190780656 erfolgreich. 29.3c.1: drei synthetische TLS-Regressionsgruppen mit temporärem OpenSSL-Zertifikat (Auth-Pflicht/Schlüsselrechte, Secure-Cookies/HTTPS-Origin/Logout, Klartext-/Zertifikats-/Forwarded-Ablehnung). Erwartet 324 Python + 5 Node je Matrixlauf. CI offen; keine lokale vollständige Ausführung, keine tatsächliche Proxy-/Browser-/Netzwerkabnahme.

29.3c.1: bc44cd9, PR-Offline 46191822304 / Jobs 141124128859 und 141124129165, je 324 Python + 5 Node, 658 Ausführungen; PR-Container 46191822299 / Job 141124128706 erfolgreich. Drei Logs geprüft; Push-Offline 46191817751, Container 46191817740 und Benchmark 46191817818 erfolgreich. 29.3c.2a: drei neue synthetische Unix-Socket-Tests (Konfiguration/kein TCP, Rechte/Kollision/Cleanup, Origin/Auth/Secure-Cookies/Schreibzugriff); erwartet 327 Python + 5 Node je Matrixlauf. CI offen; kein lokaler vollständiger Checkout, kein realer Reverse-Proxy, keine Netzwerkabnahme.

29.3c.2a: PR-Offline 46192295078 (Job 141125626782) scheiterte am Vergleich sqlite3.Row mit Tupel nach erfolgreichem Schreibzugriff; Job 141125626669 abgebrochen, Push-Offline 46192290910 fehlgeschlagen. Fixture korrigiert. PR-/Push-Container 46192295097/46192290883 und Benchmark 46192290923 erfolgreich laut Konklusion. 29.3c.2b: separater nginx-Proxy-Smoke mit tatsächlicher TLS-Zertifikatsprüfung, Anmeldung, fremdem Host/Origin, Forwarded-Headern, geschütztem Export, Logout, Bodylimit, isoliertem Socket und Mount-Inventar eingereicht. Neue CI offen, erwartete 327 Python + 5 Node pro Matrixlauf unverändert. Keine vollständige lokale Laufzeitprüfung, keine LAN-/VPN-/Portainer-Abnahme.

Proxy-Smoke 46192641927 ohne Jobstart fehlgeschlagen. Runner-Verzeichnisse aus Job-env in separaten Initialisierungsschritt verlegt, Mount-Inventar um tmpfs-Unterscheidung ergänzt. Ursache mangels Workflow-Fehlerannotation nicht abschließend verifiziert, erneuter CI-Nachweis ausstehend.

7de22e2: PR-Offline 46192708749 / Jobs 141126926397 und 141126926709 erfolgreich, jeweils 327 Python + 5 Node (664 Ausführungen), Logs geprüft. PR-Proxy 46192708755 / Job 141126926215 erfolgreich, Log bestätigt E2E; Push-Proxy 46192704405 erfolgreich; PR-Container 46192708836 / Job 141126926980 erfolgreich (Reload, externer Restore). Push-Offline 46192704453 / 141126913523 scheitert an sporadischem BrokenPipeError, 3.12 abgebrochen. Lokale Teilumgebung aus verifiziertem CI-Image-Artefakt 15281423737, SHA256SUMS vollständig geprüft; exakte Git-Blob-Hashes von web_http.py, web_preview.py, web_auth.py und Basis-test_web_proxy.py abgeglichen. Ursprünglichen Fehler durch bewusst verspäteten Body nach 403/EOF deterministisch reproduziert. Korrektur: Header-only-Negativfälle, echte erfolgreiche POSTs unverändert. Python 3.13.5 lokal: compileall erfolgreich, 3/3 Proxy-Tests, 20/20 Wiederholungen der betroffenen Regression bestanden. Getesteter neuer Testblob 123b0766021053cfb1811bf299bb51d2bac23341. Vollständiger Git-Checkout, lokale Gesamtmatrix, Docker und actionlint weiterhin nicht verfügbar. Kein Funktions-/Workflowwechsel; neue CI offen.

## R42 – lokale Teilregression auf rekonstruierter Laufzeitkopie

Basis 81250176c78b3dceb1b308d3720d2605c4902ad8; Anwendung aus CI-Image mit geprüftem SHA256SUMS und den relevanten Git-Blob-SHAs; Originaldateien test_import_journal.py und test_web_auth.py gegen Git-Blob-SHA bestätigt. Für Journaltests wurden die unveränderten benötigten Fixture-Methoden aus test_web_preview.py übernommen; dessen vollständige Suite war lokal nicht vorhanden. Python 3.13, Node 22. Syntaxprüfung compileall erfolgreich. 59 eingebettete Python-Tests, 12 Journaltests, 11 Auth-/Import-Sitzungstests (6 bestehende + 5 neue), 5 Node-Tests bestanden; zentraler Cross-Session-Test zusätzlich 3/3. Insgesamt 85 Python-Testausführungen und 5 Node-Testausführungen einschließlich Wiederholungen. Keine vollständige lokale CI-Matrix, kein Docker-/Zielsystemnachweis. Sechs geänderte bzw. neue Python-Dateien vor Push anhand der lokal getesteten Git-Blob-SHAs abgeglichen. Vollständige CI offen; neue Tests über bestehenden test_web_auth.py-Aufruf eingebunden, Workflow unverändert.

V2: benchmark() und benchmark(extract_v2) auf identischen 15 synthetischen Fällen: V1 TP=7, FP=0, FN=2, Fehler=0; V2 TP=9, FP=0, FN=0, Fehler=0. V2 erfasst zusätzlich microdata und referenced_offer. Betragskandidaten, keine bestätigten Angebote. Keine externe Laufzeitmessung oder unabhängiger Holdout.

## R43a – lokale Regression und V3a

Basis bcdcb3084f69d478de82d72a826ee9e0f856b790; alle sieben CI-Läufe der Basis erfolgreich. Ausgangs-Blobs der betroffenen Module und vorhandener Auth-/Journaltests gegen Git-SHAs geprüft. Python 3.13.5, Node 22.16.0, rekonstruierte Laufzeitkopie; keine vollständige lokale CI-Matrix. Zwei neue Testmethoden auf unverändertem Code führten zu fünf fehlgeschlagenen Assertions (POST-Freigabe nach Logout in drei Routengruppen, geänderter DB-Bestand und Idle-Ablauf). Nach Korrektur 15 Auth-/Sitzungstests (vier neue R43a), zwölf Journaltests, 59 eingebettete Python-Tests und fünf Node-Tests bestanden; alle vier neuen Methoden dreimal zusätzlich wiederholt (12/12). 98 Python-Testausführungen und fünf Node-Testausführungen inklusive Wiederholungen. compileall erfolgreich. Lokal fehlende vollständige HTTP-/weitere Testdateien bleiben Blocker; vollständige CI noch offen. Vier geänderte/neue Python-Blobs vor Push mit lokal getesteten SHA-Werten abgeglichen. Kein Workflowwechsel.

V3a: tools/benchmark_matching.py mit lokal vorhandenem RapidFuzz 3.14.3 (MIT-Lizenzdatei in Distribution geprüft) ausgeführt. 16 synthetische Paare, acht positive/acht negative, difflib und drei RapidFuzz-Scores, Schwellen 70/80/90/95. Bei 95: ratio 0 TP/5 FP/8 FN/3 TN, token_sort_ratio 2/5/6/3, token_set_ratio 2/6/6/2. Kein Holdout, keine Produktfreigabe, keine externe Pflichtabhängigkeit. V2b: price-parser und extruct lokal nicht verfügbar; Paketabruf für price-parser ohne verfügbare Distribution; keine Laufzeitmessung.

## R43b.1 und V3b.1 – lokale Teilregression

Basis 8870a0ffa52d5af488e68eca039c0a61d37020ca, sieben erfolgreiche CI-Läufe; CI-Image-Artefakt 15289606000, SHA256SUMS vollständig geprüft. Vorhandene lokale Laufzeitkopie, relevante Ausgangsdateien gegen Git-Blob-SHAs bestätigt. Python 3.13.5, Node 22.16.0. Direkter Git-Checkout weiterhin DNS-blockiert; vollständige lokale Testmatrix fehlt (test_web_preview.py lokal nur benötigte Original-Fixture-Methoden). Kein Docker-/Zielsystemnachweis.

R43b.1: neuer Kapazitätstest am alten Code erwartungsgemäß fehlgeschlagen (401 statt 429), nach Korrektur bestanden. 18 Auth-/Sitzungstests einschließlich drei neuer R43b-Methoden, 12 Journaltests, 65 eingebettete Python-Tests einschließlich sechs neuer Variantenregeln, 5 JS-Tests erfolgreich. Drei zusätzliche Wiederholungen aller drei R43b-Methoden 9/9. Insgesamt 104 erfolgreiche Python-Testausführungen inklusive Wiederholungen und fünf JS-Tests. compileall erfolgreich. V1-Extraktionsbenchmark unverändert 7 TP/0 FP/2 FN. Drei geänderte Python-Dateien anhand lokal getesteter Git-Blob-SHAs abgeglichen. Kein Workflowwechsel; vollständige neue CI noch offen.

## R43b.2a – lokale Teilregression

Basis a9171d0b507bbcdcab0c6bf95bc99eb3fe835133; alle sieben CI-Läufe erfolgreich. Vorhandene rekonstruierte Laufzeitkopie, relevante Ausgangs-Blobs web_http.py (123e9f9503d98d22ec122a67545212710d5bac92), test_web_auth.py (4248aa0d41d9d864ae795141e452100351e0be3d) gegen Git-SHAs geprüft. Python-Syntaxprüfung compileall bestanden. 22 Auth-/Sitzungs-/Fristtests (vier neue Methoden), 12 Importjournaltests, fünf JS-Tests erfolgreich. Zusätzlich ein HTTP-Fristtest und zwölf Wiederholungen der drei isolierten Fristtests erfolgreich. 47 Python-Testausführungen und fünf JS-Testausführungen inklusive dieser Wiederholungen (weitere Zwischenläufe nicht mitgezählt). Journaltests auf identischem Anwendungscode vor Ergänzung der vierten Testmethode. Die vollständige lokale Testmatrix bleibt nicht verfügbar; test_web_preview.py lokal nur Original-Fixture-Methoden. Zeitablauf per kontrollierter Uhr simuliert, kein realer Lasttest. Zwei geänderte Python-Blobs vor Push mit lokal getesteten SHA-Werten abgeglichen. Keine Workflowänderung oder neue Abhängigkeit; neue CI offen.

### R43b.2b.1 – lokale Verifikation 29.11.2026

Basis 666d69b380ef087931d4117b24f183a118f72847. GitHub Actions: sieben Baseline-Läufe erfolgreich (46210635832, 46210631649, 46210635857, 46210631663, 46210635847, 46210631703, 46210631621). Laufzeitcode aus Container-Artefakt 15289543068 rekonstruiert; Archiv-SHA256 52d5d3dcc04252874226324e75170f838f0ca54682f3652461da943c3187990c und enthaltene SHA256SUMS geprüft. Originale betroffene Quellen sowie Auth-/Import-/TLS-/Proxy-Testdateien mit Git-Blob-SHAs abgeglichen.

| Prüfung | Ergebnis |
|---|---|
| Drei Altcode-Regressionen zur fehlenden Ablaufbereinigung | Fehler reproduziert |
| Neue TransientExpiryTests | 9/9 |
| Wiederholung der neuen Suite | 20/20 Läufe (180 Testausführungen) |
| Vollständiger vorhandener Auth-Einstieg einschließlich neuer Tests | 31/31 |
| Import-Sitzungstests separat | 9/9 |
| TLS / Unix-Socket | 3/3 bzw. 3/3 |
| offer_validation | 11/11 |
| Browserexport (Node) | 5/5 |
| Python compileall | erfolgreich |

Python 3.13.5, Node 22.16.0. Sieben geänderte Code-/Test-Blobs entsprechen exakt den lokal geprüften Git-Blob-SHAs. Kein vollständiger lokaler Checkout (DNS-Zugriff auf GitHub gescheitert), weitere Originaltests/Fixtures und Python 3.12 fehlen; Docker/actionlint/shellcheck nicht verfügbar. Daher bewusst begrenzte, lokal regressionsgeprüfte Korrektur ohne Workflow-/Produktionskonfigurationsänderung; vollständige CI als verbleibendes Gate. Keine reale Last- oder RSS-Messung. CI der neuen Änderung zum Zeitpunkt der Dokumentation noch nicht verifiziert.

V3: synthetische Einzelpaarprüfung mit identischer Marke/MPN, A=55, B ohne Größenmerkmal, C=65: A–B und B–C Kandidaten, A–C Konflikt. Kein Gruppenalgorithmus, kein unabhängiger Holdout und kein externer Laufzeitvergleich. V2: extruct und price-parser nicht installiert; erneuter Beschaffungsversuch für price-parser 0.5.1 ohne verfügbare Distribution in der isolierten Umgebung.

### R43b.2b.2 / V3b.2b.1 – lokale Teilprüfung

Basis 47b7a5326d6cce60ebf35340c85b4d79e6ff6e7c; alle sieben CI-Läufe erfolgreich (46212743626, 46212739331, 46212743625, 46212739337, 46212743627, 46212739383, 46212739342). Rekonstruierter Laufzeitcode aus Artefakt 15289933929; Archiv-SHA256 924f23a38f9cae8a8a4cbd9bdd40754019cf6b2993a32f339368b2cc36b87a36 und enthaltene SHA256SUMS geprüft. Git-Blob-SHAs der untersuchten offer_validation.py, web_http.py, web_preview.py und web_auth.py gegen HEAD abgeglichen. Python 3.13.5, Node 22.16.0. Git-Direktzugriff weiterhin DNS-blockiert, vollständige lokale Offline-Matrix und Docker nicht verfügbar.

- Unveränderter Transport: unvollständiger Header hält einzigen Worker trotz fortlaufender Daten 12,50 s; zweite Anfrage 503; nach Abschluss erste Anfrage 200, Slot erholt. Fragmentierter direkter TLS-Handshake endet nach 10,00 s; anschließende zertifikatsgeprüfte HTTPS-Anfrage 200. Kontrollierte Auth-Uhr: Challenge-Grenze, Ablauf, Passwortversuchsbudget, legitimer Wiederzugang bestätigt.
- Nicht veröffentlichter Header-Prototyp: kontrollierte Uhr/Timeout-Rücksetzung sowie kurze künstliche 0,4-s-Headerfrist, Erholung, Anmeldung, Cookie und kombinierter Header-/Body-Schreibvorgang mit synthetischer Datenbankmutation über TCP, TLS und Unix-Socket lokal geprüft. Erster Lauf scheiterte bei der sofortigen Unix-Socket-Folgeaktion (Status nicht erfasst); erneuter Test mit expliziter Synchronisation auf Worker-Freigabe bestand. Ursache der ersten Assertion nicht abschließend nachgewiesen. Keine vollständige Transportregression und kein realer Test der vorgeschlagenen 15-s-Grenze. Prototyp bleibt außerhalb Git.
- offer_validation.py: 11/11 Basistests vor Änderung; A–B und B–C Kandidaten, A–C Konflikt reproduziert. Nach Ergänzung 16/16 Tests bestanden, darunter fünf neue Methoden. Python compileall und 5/5 Node-Browserexporttests bestanden. Geänderter Blob 2363983e21ba943da4ab2fea9ef45f0e647b1e45 stimmt mit lokalem Teststand überein.
- Synthetische Ressourcenstichprobe (nicht Zielhardware): 50 Gruppen mit je 32 Einträgen und 32 Merkmalen pro Eintrag, je 496 Paare, insgesamt 1,994 s bzw. 39,88 ms pro Gruppe. Ein weiterer Durchlauf mit tracemalloc: 9024 Byte Peak getraceter Python-Allokationen (kein RSS, kein allgemeiner Worst-Case). Keine Fremdbibliothek, kein unabhängiger Holdout.

Nur isolierter Offline-Gruppenprototyp und Dokumentation veröffentlicht; keine produktive HTTP-/Workflow-/Konfigurationsänderung. Neue CI steht noch aus.

### R43b.2b.3 – lokale Transportregression

Basis 3b662b163a045200471e73a17f6f32aaafb0216a: sechs CI-Läufe erfolgreich (46221255987, 46221255965, 46221255992, 46221260271, 46221260259, 46221260252). Laufzeitkopie aus Artefakt 15294131339; Archiv-SHA256 705ebd6e8420f013dbf6f4b75611c4d67a11e6c7ac62fbccaa9060d879bf006b sowie alle vier Einträge in SHA256SUMS verifiziert. Relevante Ausgangs-Blobs und sechs vollständige Originaltestdateien per Git-Blob-SHA bestätigt (test_web_preview, test_web_auth, test_import_session, test_transient_expiry, test_web_tls, test_web_proxy). Python 3.13.5, Node 22.16.0.

| Prüfung | Ergebnis |
|---|---|
| Realer isolierter Loopback-Test mit unveränderter Headerfrist | Abbruch nach 15,001 s, Worker anschließend verfügbar |
| Vollständige Original-HTTP-Vorschau | 22/22 |
| Auth-Einstieg vor Einbindung der neuen Methoden | 31/31 |
| Auth-Einstieg mit neuen Methoden | 35/35 |
| Original-TLS / Unix-Socket | 3/3 bzw. 3/3 |
| Neue Header-Suite separat | erster Lauf 4/4; fünf vollständige zusätzliche Wiederholungen 20/20 |
| Weitere eingebettete Offline-Tests (price_probe, offline_pipeline, extraction_v2, wish_store, store_v2, review_v2, review_reminders) | 54/54 |
| offer_validation | 16/16 |
| Browserexport / Syntax | 5/5, compileall und node --check erfolgreich |
| Offline-Pipeline-Benchmark | 15 synthetische Fälle, 7 TP, 0 FP, 2 FN, 0 Ausführungsfehler |

Ein weiterer Header-Suitelauf durch Ausführungszeitlimit der Umgebung unterbrochen, nicht als bestanden gewertet; zwei separate nachfolgende vollständige Läufe sind in den fünf Wiederholungen enthalten. Keine abgeschwächten Assertions. Vorheriger lokaler Prototyp mit kontrollierter Uhr und verkürzter realer Frist auf TCP/TLS/Unix erneut erfolgreich. Neue Suite prüft Frist vor/nach Lektüre, Wiederherstellung des Timeouts, Body-Unabhängigkeit, keinen Dispatch bei Ablauf, Wiederverfügbarkeit sowie Anmeldung und zusammen übertragenen Header/Body mit DB-Mutation in allen drei Transporten.

Getestete neue Blobs: web_http.py 0ec55473c19e26765c47a2156a5cc0a339c6a181, test_header_deadline.py 93786837213cbba5df5537303684864a0d35245a, test_web_auth.py 34f3036e094e38ba8610eb89388900948280565b. Vollständiger lokaler Git-Checkout weiterhin durch DNS blockiert, weitere unabhängige Offline-Testdateien nicht vorhanden, keine lokale Python-3.12-Matrix oder Docker-Prüfung. Vollständige relevante Transport-Testeinstiege rekonstruiert, begrenzte Korrektur ohne Workflow-/Konfigurationsänderung. Neue CI noch offen.

R45.1: simulierter JSON-Serialisierungsfehler am unveränderten write_verifier reproduziert, leere Zieldatei, load_verifier lehnt ab, erneuter write_verifier meldet FileExistsError. Noch keine Verifier-Korrektur oder echte Passwortänderung.

### R45.1 – Verifier-Publikation

Basis 57b8c76d192a931f2a4069991e2101d7dc8167c3: alle sieben CI-Läufe erfolgreich (46268324967, 46268324824, 46268324802, 46268320482, 46268320492, 46268320564, 46268320488). Lokaler zuvor rekonstruierter Laufzeitstand aus Artefakt 15294131339 mit den drei exakt verifizierten Header-Korrekturblobs des Basiscommits. Original web_auth.py 608e5bada74dc2bc1502d0b6a26154c8c6ce8e01 und test_web_auth.py 34f3036e094e38ba8610eb89388900948280565b vor Änderung per Git-Blob-SHA bestätigt. Python 3.13.5, Linux glibc 2.41, Node 22.16.0.

| Prüfung | Ergebnis |
|---|---|
| Neue Verifier-Suite separat | 7/7 |
| Fünf zusätzliche vollständige Wiederholungen | 35/35 |
| Vollständiger Auth-Einstieg einschließlich neuer Methoden | 42/42 |
| HTTP-Vorschau | 22/22 |
| TLS / Unix-Socket | 3/3 bzw. 3/3 |
| offer_validation | 16/16 |
| Node-Browserexport | 5/5 |
| Python compileall | erfolgreich |

Fehlerinduktion bei partieller JSON-Serialisierung, Datei-fsync, fehlender Rename-Unterstützung und Directory-fsync; vorhandene Datei, dangling Symlink und Verzeichnis bleiben unverändert. Zwei Initialisierer synchronisiert unmittelbar vor realem Rename, genau ein Gewinner. Separate Python-Prozesse mit os._exit vor/nach echtem Rename: vor Veröffentlichung kein endgültiger Name, geschützter temporärer Rest, Neuinitialisierung erfolgreich; danach vollständiger gültiger Verifier mit einem Link und kein Überschreiben. Kein realer Stromausfall, keine Zielhardware- oder Dateisystemmatrix. Neue Blobs exakt lokal getestet: web_auth.py 121c57b877f33f5c2a2c0007025dc7d15c3f03f7, test_web_auth.py fc986021644cb1f46da2fc6bef1b4ef7fe1763c0, test_verifier_publication.py 13a81082f022e39d573ca895a439499caf1be626. Direkter Git-Checkout weiterhin DNS-blockiert; vollständige projektweite Offline-Matrix, Docker und Python 3.12 lokal nicht verfügbar. Begrenzte Fehlerkorrektur, vollständige relevante Testeinstiege, keine Workflow-/Konfigurationsänderung. Neue CI offen.

### R45.2a – lokale Vorprüfung, kein Laufzeit-Push

Basis 958d20775dcac4205344863944875026c3dee1e1: sieben CI-Läufe erfolgreich (46269688942, 46269688980, 46269688999, 46269682348, 46269682373, 46269682376, 46269682446). Laufzeitkopie aus Artefakt 15313581846, Archiv-SHA256 656ae26b28e8d1c602725420a6523665d087dacaea1bbd6919f042a89535104c und alle vier SHA256SUMS-Einträge geprüft. Ausgangs-Blobs web_auth.py 121c57b877f33f5c2a2c0007025dc7d15c3f03f7, web_preview.py 7c50755f1b678ae97429448550e7567955e5870b und private_files.py 647127ced6bb7bad6489c48acfd4c77f2a4c37eb bestätigt. Python 3.13.5. Git-Checkout erneut DNS-blockiert; ursprüngliche unabhängige Offline-Tests nur teilweise rekonstruierbar, kein Docker oder Python 3.12.

| Prüfung | Ergebnis |
|---|---|
| Finaler lokaler Rotationstest | 9/9 |
| Drei vollständige zusätzliche Wiederholungen | 27/27 |
| Unveränderte R45.1-Publikationstests, Blob 13a81082f022e39d573ca895a439499caf1be626 | 7/7 |
| offer_validation | 16/16 |
| Weitere eingebettete Offline-Tests | 54/54 |
| Browserexport Node / Python compileall | 5/5 / erfolgreich |

Rotationstest: falsches/identisches/zu kurzes Passwort, neues Salz, Lock in beide Richtungen, beschädigte Datei/fehlende Datei/Symlink/Hardlink, simulierte Serialisierungs-/Datei-fsync-/Rename-/Directory-fsync-Fehler, konkurrierende Rotation, os._exit vor/nach echtem Austausch, echter TCP-CLI-Serverneustart mit altem/neuem Passwort und altem Cookie, kontrollierter SIGINT während zugelassener Anfrage. Vorläufiger Acht-Methoden-Lauf ebenfalls erfolgreich, anschließend zusätzliche Shutdown-Methode und Prozesslebensdauer-Sperre ergänzt. Keine produktive Passwortänderung, keine realen Daten oder Zugangsdaten getestet. Kein vollständiger Auth-Testeinstieg oder TLS-/Unix-CLI-Starttest auf diesem Prototyp; keine Aussage über vollständige Regression, Bind-Mount-Kompatibilität oder Power-Loss-Dauerhaftigkeit. Patch lokal gesichert und Reverse-Apply-Prüfung erfolgreich; keine Änderung an Laufzeitcode, Tests oder Workflows im Repository. Neue CI für reine Dokumentationsetappe noch offen.

### R45.2b.1 – erweiterte lokale Abnahme

Dokumentationsbasis 7a9195658242c2493f0acd65b73e513a060524f5: alle vier CI-Läufe erfolgreich (46287007004, 46287006963, 46287007185, 46287002728). Laufzeitbasis 958d207 aus Artefakt 15313581846, ZIP-SHA256 656ae26b28e8d1c602725420a6523665d087dacaea1bbd6919f042a89535104c und alle SHA256SUMS-Einträge erneut bestätigt. Ausgangs-Blobs web_auth.py 121c57b877f33f5c2a2c0007025dc7d15c3f03f7 und web_preview.py 7c50755f1b678ae97429448550e7567955e5870b vor Patch-Anwendung verifiziert. Python 3.12.16 aus Image wiederhergestellt (Ausführung mit lokalen Systembibliotheken, kein vollständiger Container), zusätzlich Python 3.13.5.

| Prüfung | Python 3.12.16 | Python 3.13.5 |
|---|---:|---:|
| Rotation (neun Methoden) | 9/9 | 9/9 |
| Neue PTY-/Nicht-TTY- und TLS-/Unix-CLI-Regressionen | 2/2 | 2/2 |
| Tatsächlicher read-only Bind-Mount in isoliertem Linux-Namespace | 1/1 | 1/1 |
| offer_validation | 16/16 | 16/16 |
| Eingebettete übrige Offline-Tests | 54/54 | 54/54 |
| Offline-Pipeline-Benchmark, compileall | erfolgreich | erfolgreich |

Zusätzlich Node-Browserexport 5/5, JS-Syntax erfolgreich; Mount-Test unter UID 10001 außerhalb des isolierten Benutzer-Namespace (intern UID 0) ebenfalls 1/1. Keine negativen Assertions abgeschwächt. Testdateien des neuen lokalen Arbeitsstands: test_verifier_rotation.py f736f879fa0a772db29095f939b12e3aba4c425a, test_rotation_cli.py 5c5c5c811682422fa645eb610243578b2ef1f40c, test_rotation_readonly_mount.py 262032a38b7e2355149c103e54fd01a6242e0474; unveränderte Prototyp-Laufzeitblobs web_auth.py c07e96109a5ba4076ef663b8b029e507bc07c53c, web_preview.py c9202d95a6e21e85cae05961d0bfa9927f5241c4. Erweiterter lokaler Patch SHA256 c3c021394deb27eb02d653fabcab1d931059b23c57172acc0a4538b96364943c; Apply-Check, Rückwärts-/Vorwärtsanwendung und Bytegleichheit erfolgreich. Vollständige unabhängige Originaltestdateien (darunter Auth-Einstieg) weiterhin nicht lokal verfügbar; vollständige Offline-Matrix, Docker-/Portainer-, SIGTERM- und Zielsystem-Abnahme nicht erfolgt. Kein Prototyp- oder Testcode-Push, nur Dokumentation. Neue CI offen.

### R45.2b.2 – vollständige Offline-Folge und Docker-Abnahme (02.12.2026)

Commitgenauer Git-Checkout von 60abe24 (Tree 73be3a1d, 112 Dateien), Basis und Rotationsstand in getrennten Arbeitsverzeichnissen, Ausführung als nicht privilegierter Benutzer. Python 3.12.3 und 3.13.18, Node 22.

| Prüfung | Basis 3.12 | Basis 3.13 | Rotation 3.12 | Rotation 3.13 |
|---|---:|---:|---:|---:|
| Workflow-Schritte offline-tests.yml | 34/34 | 34/34 | 34/34 | 34/34 |
| Python-Testmethoden (Summe aller Schritte) | 374 | 374 | 374 | 374 |
| Node test_browser_export.js | 5/5 | 5/5 | 5/5 | 5/5 |
| test_web_auth.py mit eingebundenen Rotationstests, drei Läufe | – | – | 3×57/57 | 3×57/57 |
| test_rotation_readonly_mount.py (unshare -Urm) | – | – | 1/1 | 1/1 |

Docker-Abnahme `tools/test_container_rotation_acceptance.py` (Docker 29, Image aus diesem Stand, nur synthetische Daten, Wegwerfvolume): 41/41 Prüfungen, zwei weitere vollständige Läufe ebenfalls 41/41. Belegt: gehärtete Laufzeit wie compose.proxy-test.yaml; Verifier im Container mit 0600/UID 10001 erzeugt; CLI-Rotation ohne TTY abgewiesen; Rotation über read-only Mount scheitert (EROFS); Serverstart bei gehaltener Wartungssperre mit Exit 1 verweigert; `docker stop` mit zugelassener authentifizierter Budget-Transaktion: Listener schließt, Container läuft weiter, Rotation gesperrt, nach Freigabe HTTP 303, Exit 0, genau ein Datensatz, integrity_check ok; abgelaufene Stop-Grace-Period (3 s): SIGKILL, Exit 137, Rollback; Rotation nach vollständigem Stopp, Neustart, alte Sitzung und altes Passwort abgewiesen, neues Passwort und Daten unverändert. Nebenbei reproduziert: R51 (verwaister Socket nach SIGKILL blockiert Neustart).

Grenzen: keine Portainer-/Zielhardware-/Stromausfallprüfung, nur das lokale Dateisystem des Testhosts geprüft, Docker-Abnahme nicht in CI. CI des Integrationscommits offen.
