# Bestpreis-Validator – fortgeschriebenes Gesamtkonzept

Stand: 28.11.2026. Arbeitstitel KaufKompass abgelöst; Ziel unverändert: ein lokaler, persönlicher Kauf- und Produktmanager, nicht nur ein Preisalarm.

## Primärziel: Übersicht und Entscheidungen über Kaufvorhaben

Der Bestpreis-Validator ist in erster Linie ein persönlicher Vorhaben- und Wunschlistenmanager, in zweiter Linie Preisüberwachung und Recherchehilfe. Verstreute Geizhals-/Idealo-/Amazon-Listen, Preiswecker, Händlerlinks und unkonkrete Ideen sollen in einer übersichtlichen Zentrale zusammenlaufen. Der Nutzer soll alte Pläne bewusst überprüfen, behalten, zurückstellen, als erledigt markieren, verwerfen, archivieren und bei Bedarf wiederherstellen können. Kaufabsicht, Recherchestatus und Lebenszyklus bleiben getrennt. Keine automatische Löschung oder Wiederaktivierung durch erneuten Import. Archiv und verworfene Vorhaben zählen nicht in aktive Planung oder Preisalarme; gemeinsame aktive Zuordnungen bleiben erhalten. Herkunft, Links, Entscheidungen und Historie bleiben nachvollziehbar.

Eine kompakte Tabelle mit Suche, Gruppen, Prioritäten, Status, letzter persönlicher Sichtung, Ziel-/aktuellem Preis, Datenalter und direkten Links hat Vorrang vor Produktdetailseiten. Ein Eingang für ungesichtete Importe, einfache Einzel-/Massenaktionen, Budget ohne Doppelzählung von Alternativen und optionale Wiedervorlagen erleichtern das Aussortieren. Produktdaten sind nur soweit erforderlich, wie sie Identifikation, Wiedererkennung und Preisvergleich verbessern; weitere technische Details können über verlinkte Vergleichsseiten geprüft werden. Ausführliche Recherche, technische Vergleiche und Netzdiagramme sind optionale Erweiterungen, keine Freigabevoraussetzung. Produktbilder, Tooltips, Farbcodierung und sichere Betriebsfunktionen bleiben vorgesehen.

### Zusätzliche Produktdaten: mitnehmen statt erzwingen

Bei ohnehin stattfindenden zulässigen Quellenabrufen auch verfügbare Produktbilder, Beschreibungen, technische Eigenschaften, Kennungen, Bewertungen, Testlinks und sonstige nützliche Metadaten möglichst generisch erfassen, sofern Qualität, Aufwand, Speicherbedarf und Nutzungsrechte dies rechtfertigen. Unterschiedliche Daten je Produktart sind ausdrücklich erlaubt. Fehlende Daten bleiben unbekannt; Herkunft, Einheit, Variante und Aktualität nachvollziehbar halten. Keine flächendeckende Spezialerfassung als Freigabevoraussetzung. Die Hauptansicht zeigt entscheidungsrelevante Informationen; Zusatzdaten erscheinen bei Bedarf in einklappbaren Details, Tooltips und Hover-Karten. Direkte Quellenlinks bleiben verfügbar.

## Anforderungen und aktueller Stand

| Bereich | Ziel | Aktueller Stand |
|---|---|---|
| Kaufwünsche | Muss/möchte/eventuell/beobachten, Kaufidee ohne Modell, Recherche unabhängig, Priorität, Dringlichkeit, Mengen, Zeitpunkte, Notizen, Kategorien, Tags | SQLite-Prototyp, Zielpreis, Lebenszyklus, Archivierung, Priorität, persönliche Sichtung und Revisionsschutz; Browser-Vorschau mit sortierbarer Tabelle und Massenentscheidungen |
| Import | Geizhals, Idealo, Amazon (Listen und Preiswecker), beliebige Händlerlinks, TXT/CSV/JSON/XLSX, Browser-Lesezeichen, Browserimport privater Listen ohne Passworttransfer; Vorschau und Herkunft, keine Duplikate oder Überschreibung manueller Änderungen | URL-/CSV-/JSON-/Lesezeichen-Text- und Dateiimport (100 Einträge, 100.000 Bytes), Vorschau, exakte URL-Identität, mehrere Herkunftslabels und explizite n:m-Quellenzuordnung; mehrdeutige URLs überspringen; keine bestätigten Live-Adapter |
| Produktidentität | Modell, Varianten, GTIN/EAN/ASIN/MPN, n:m-Kandidaten, vorsichtiges Matching, reversible Zusammenführung | GTIN-Prüfung und n:m-SQLite-Prototyp; neue Alternativen im Browser anlegen, keine automatische Zuordnung |
| Preisquellen | Geizhals, Idealo, Amazon, Händler, Keepa optional, mydealz, Google Shopping/SearXNG, billiger.de, Hersteller, eBay; EU/Gebraucht später; offizielle/zulässige Zugriffe bevorzugen | Quellenübersicht und statische Vorlagenprüfung; offline JSON-LD/Microdata, manuelle Review-Pipeline |
| Preise | Aktuell, letzter, Aufnahme, historische Tiefs 30/90/365 Tage, Median, Angebotsrhythmus, Datenabdeckung; Wunsch-, Sofortkauf-, Maximalpreis | Cent-Logik, konservative Validierungsprototypen, manuelle Beobachtungen, historisches Tief und Zielpreisabstand je Variante; weitere Regeln und Zeitplan fehlen |
| Gesamtpreis | Versand, Zustand, Menge, Währung, Gutscheine, Cashback, Mitgliedschaft, Mindestbestellwert, Gebühren, Zubehör; regulärer vs persönlich erreichbarer Preis | EUR-Neuware, Stückzahl eins, bestätigte Versandkosten, Ausschluss erkannter Bedingungen; weiter offen |
| Recherche | Anforderungen, gewichtete Kriterien, Kandidaten, Tests/Videos/Notizen, offene Fragen, optional KI mit nachvollziehbarer Importvorschau | Alternativenmodell vorhanden; Recherchefunktionen offen |
| Planung | Kaufprojekte, Budget, Mengen, Kaufzeitpunkt, Abhängigkeiten, Kaufhistorie, Alternativen nach Kauf pausieren | offen |
| Oberfläche | Jetzt, Wunschliste, Recherche, Preise, Planung, Archiv, Einlesen, Einstellungen; globale Suche, kompakte Tabellen und Karten, Filter, Zu erledigen | Jetzt (manuelle Zielpreise), Vorhaben, Zu erledigen, Archiv und Einlesen in lokaler Vorschau; weitere Reiter offen |
| Betrieb | Linux, optional Docker/PWA, lokale Daten, keine Pflichtabos, kompakter einklappbarer Status in Einstellungen, keine aufdringlichen Benachrichtigungen, Backups monatlich wiederherstellen | CLI- und lokale HTTP-Prototypen, CI unter Python 3.12/3.13; manuelle SQLite-Sicherung/Restore in neue Datei, zentraler Web-Migrationspfad mit Vorab-Sicherung; regelmäßige Betriebsfunktionen und reale Abnahme offen |

## Gemeinsame Bedienstandards

Der verbindliche UI/UX-Zielentwurf steht in [OBERFLAECHE.md](OBERFLAECHE.md). Kompakte sortierbare Vorhabentabellen sind der Standard. Erste Tabelle, einklappbare Zeilen/Filter, Priorität und Schnellsichtung sind implementiert; Gruppierung, gemerkte Zustände, Kartenansicht und vollständige responsive Abnahme bleiben offen.

Wie in den Geschwisterprojekten: Verbindungstest mit Quellen-/Extraktionsdiagnose, manueller und zeitgesteuerter Abgleich, persistenter Fortschritt und kopierbares Protokoll, einklappbare Einstellungen mit Status und Speicherplatz, persönliche Sicherung mit GUI-Download/Restore, gesonderter Export und Restore von Abgleichsdaten ohne Überschreiben persönlicher Daten, optional vollständiges Wiederherstellungspaket, lokal gecachte Produktbilder je Variante und einheitliche semantische Farbcodierung samt Legende. Diese Funktionen sind bis auf die bereits vorhandene CLI-Sicherung/Restore-Grundlage noch nicht implementiert; die Einzelaufgaben sind in ROADMAP.md priorisiert.

### Tooltips und Hover-Karten

Nach Vorbild des Pokédex (Artwork, Diagramm, kompakte Eigenschaften und vollständige Rechenwege) und VR-Navigators (Quellen, Preisurteile, Bewertungsdetails): kurze Tooltips für Begriffe/Symbole, erweiterte Tooltips für Berechnungen und Provenienz, reichhaltige Hover-Karten für Produkte, Varianten, Händler, Preise und Recherche. Die Hauptansichten bleiben kompakt. Karten nutzen lokale Bilder und Daten, konsistente semantische Farben, adaptive Positionierung, Tastaturfokus und Touch-Info-Knöpfe. Interaktive Karten sind Popover; wichtige Informationen bleiben auch ohne Hover zugänglich. Noch nicht implementiert; Umsetzung und UI-/Performance-Tests als P0 in ROADMAP.md.

### Datengetriebene Produktvisualisierung

Standard-Hover-Karten zeigen nur tatsächlich vorhandene Daten (Bild, Preise, Verlauf, Händler, Kennungen, Eigenschaften und Herkunft). Technische Eigenschaften dynamisch als Tabelle darstellen; keine flächendeckende kategoriespezifische Datenerfassung voraussetzen. Netzdiagramme sind eine optionale spätere Erweiterung für gezielt recherchierte Produkte mit ausreichend belegten, vergleichbaren Kriterien und transparenter Normalisierung. Keine erfundenen Bewertungen, keine Nullwerte für fehlende Daten; bei unzureichender Datengrundlage Tabellen/Balken oder keine Bewertung. Keine Voraussetzung für die Grundanwendung.

## Parallelisierte Entwicklung und Freigabe

1. Nutzbare Grundanwendung: Wunschliste und manueller Preismanager mit Jetzt-Ansicht sind als lokale Vorschau vorhanden. Weiter vorrangig mit Vorhabenübersicht, Eingangsbereich, Quellenlinks, Priorität, Lebenszyklus, Aussortieren/Massenaktionen, Importen und Planung; Preisregeln/Angebotskorrekturen ergänzen. Detaillierte Recherche und technische Vergleiche optional später.
2. Betriebssicherheit (P0): Sicherung und Restore-Grundlage vorhanden. Zentraler Web-Migrationspfad mit Vorab-Sicherung als Prototyp implementiert und synthetisch getestet. Reale Mehrprozess-/Updateabnahme, GUI-Restore, monatlicher Restore-Test, Sicherheitsprüfung, Installationsweg, LAN-Authentifizierung und Ressourcenmessungen bleiben offen. Bis zur Abnahme nur Testdaten verwenden.
3. Automatische Datenbeschaffung (P0): zulässige Quellenproben, praktische Vorlagenvergleiche, unabhängiger Matching-/Extraktions-Holdout, Adapter, Abrufversuche und persistente Warteschlange. Kein automatischer Bestpreis ohne Beleg. Diese Arbeiten nicht durch weitere reine UI-Ausbaustufen verdrängen.

## Entwicklungspfad

Phase 0.1: Vorlagen- und Quellenprüfung weiterführen. Kein Komplettfork ohne belastbaren Vorteil; Python/SQLite und eShop-Kompass-UX als reversible Arbeitshypothese. Price Tracker (tet0r), andrewschultzw, PriceBuddy, PriceStalker, CommerceLens und weitere siehe PROJEKTVERGLEICH.md. Gewichte: Architektur 15, Preisqualität 15, Modell 12, Quellen 12, Funktionen 10, Ressourcen 10, Wartbarkeit 8, Lizenz 6, Sicherheit 5, Tests 4, UX 3; nicht gemessene Werte bleiben offen. Keine fremden Komponenten ohne geklärte Lizenz. Eigene Projekte bleiben eigenständig, nur geeignete Konzepte gezielt übernehmen.

Phase 0.2–0.3: Parallel zur Quellenprüfung lokale Weboberfläche, Datenmodell und Migrationen, CRUD/Archiv, sichere Backup- und Restore-Tests, URL-/CSV-Import mit Vorschau und Quellzuordnung. Ziel ist eine früh nutzbare manuelle Zentrale, auch wenn einzelne Preisportale noch nicht zugänglich sind. Lokale UTF-8-Dateiimporte und Browser-Lesezeichen sind als begrenzter Prototyp umgesetzt; große Listen, quellenspezifische Identitäten und echte Portaladapter folgen parallel zu Migrations-/Backup-Sicherheit.

Phase 0.4–0.5: Händler, Angebote, Abrufversuche, Preisbeobachtungen; Quellenadapter, Zeitplan, persistente Warteschlange, Cool-down, getrennte letzte erfolgreiche Beobachtung und letzter Versuch. Preisurteile und Jetzt-Ansicht mit transparentem Gesamtpreis und Datenalter. Keine Live- oder automatische Kaufbarkeitsbehauptung ohne Belege.

Phase 0.6–0.7: Händlersuche per Kennung und Modell, Kandidaten-/Variantenabgleich, historische Daten, recherchierbare Anforderungen, technische Vergleichstabellen und optional KI. Mehrdeutige Treffer bleiben zur Prüfung offen.

Phase 0.8–0.9: Kaufplanung, Budget und Kaufhistorie (P0); Händler-, Deal- und Sparoptimierung (P1, Preis-/Bedingungsmodell früh P0), Browser-Erweiterung, PWA, optionale Benachrichtigungen und Betriebskomfort (P1/P2). Phase 1.0: reale Testbestände, Sicherheits-/Performance-/Migrationsprüfung, stabiler Release. 1.x: EU, Gebraucht, Folgekosten, Nachfolger, Garantie.

## Abnahmeziele (noch nicht gemessen)

99 % Importvollständigkeit bei unterstützten Formaten, 98 % Preisgenauigkeit bei unterstützten erreichbaren Seiten, 99 % Präzision automatisch bestätigter Zuordnungen. Abdeckung und Recall getrennt messen; unabhängiger Holdout und repräsentative Händlerseiten erforderlich. Centgenauigkeit, wiederholbare Importe, keine stillen Datenverluste; Tests mit 100/1.000/5.000/10.000 Produkten. Vorläufige Ressourcen-Ziele: Leerlauf unter 150 MB, regulärer Abgleich unter 300 MB jeweils ohne Browser, Startseite unter 2 s, Filter unter 500 ms bei üblichen Beständen. Hardware, Datenbestand und Messverfahren dokumentieren.

## Grenzen

Aktuell experimentelle Werkzeuge und lokal startbare Webvorschau ohne zusätzliche Pakete; keine produktionsreife Installation oder LAN-Freigabe. Kein eigener Live-Abruf. Die vollständigen praktischen Vorlagen- und Händlerprüfungen bleiben offen. Kein Pflicht-Cloud-Dienst, keine Sperrumgehung, keine automatische Kaufabwicklung. Private Daten ausschließlich lokal; öffentliches Repository. ROADMAP.md bleibt alleinige Aufgabenliste, TESTBERICHT.md dokumentiert tatsächliche Prüfungen.

## Händlerbezogene Sparoptimierung (Anforderung, noch nicht implementiert)

Cashback (zunächst TopCashback und Shoop), ggf. PAYBACK, verifizierte Rabattcodes und Herstelleraktionen ergänzen den regulären Preisvergleich. Weitere Anbieter und persönliche Vorteile (vergünstigte Wertgutscheine, Mitgliedschaft, Kartenangebote) optional. Sparvorteil als eigenes, zeitlich versioniertes Objekt am Händler bzw. konkreten Angebot, nicht als pauschaler Produktpreis. Belege, Datum, Ablauf, Teilnahmevoraussetzung, Kundengruppe, Kategorie/Variante, Mindestbestellwert, Berechnungsbasis, Währung, Rate/Festbetrag/Punkte, Höchstbetrag und Kombinierbarkeit getrennt führen; unbekannt bleibt unbekannt. Maximalraten sind keine zugesicherten Raten.

Preislogik: regulärer Gesamtpreis inkl. Versand/Gebühren; persönlich erreichbarer Zahlbetrag nach belegten Sofortrabatten; möglicher effektiver Aufwand nach bedingten Rückvergütungen und ggf. gesondert bewerteten Punkten; realisierter Aufwand erst nach tatsächlich bestätigten/gutgeschriebenen Vorteilen. Netto-Basis nicht mit Bruttobetrag verwechseln, Cent-/Decimal-Rechnung, keine doppelte Anrechnung, keine Kombination ohne Beleg. Wertgutschein: Nennwert, Kaufkosten, verwendeter Anteil und Restguthaben unterscheiden. Bestehendes Guthaben ist nicht automatisch eine Ersparnis. Abgelehnte, offene oder stornierte Vergütung nie als sicher abziehen. Bestpreis/Preishistorie und Zielpreis standardmäßig auf reguläre vergleichbare Preise; mögliche Vorteile separat anzeigen und optional filtern. Keine automatische Kaufabwicklung oder Pflichtmitgliedschaft.

Gutscheine ausschließlich aus nachvollziehbar gesicherten Quellen: offizielle Händler-/Hersteller-/Programmseiten oder primär belegte Hinweise. Aggregatoren und Community-Angebote liefern zunächst Kandidaten; keine zufälligen Gutschein-Spam-Seiten, Clickbait oder veralteten Codes in der Preisrechnung. Persönliche Coupons nur aus autorisiertem lokalen Import/Handeingabe; keine Zugangsdaten oder Cookies sammeln. Cashback Optimizer als Vorlage für händlerbezogenen Vergleich, nicht als automatisch vertrauenswürdige Primärquelle. Datenmodell/Regeln früh berücksichtigen (P0), Adapter und Komfort P1 parallel zu Grundanwendung, ohne diese zu blockieren.

Ergänzende Quellenrollen: Google Shopping zur Entdeckung zusätzlicher Händler (Suchlink zuerst, optionale zulässige API), mydealz für relevante Deals zu bestehenden Kaufvorhaben (nicht als ungezielter Schnäppchenfeed; keine automatische Wunsch-Neuanlage), Corporate Benefits als freiwillige private Vorteilsquelle, CHECK24 Sachprodukte nachrangig. Suchtreffer und Community-Deals sind Kandidaten, keine bestätigten Preise. Deal-Temperatur getrennt von Preisqualität und persönlicher Kaufabsicht. Ablauf und Bedingungen berücksichtigen; persönliche Berechtigungen und vertrauliche Codes lokal schützen. Keine Pflichtabos und keine automatische kostenpflichtige API-Verlängerung.

Technische Zwischenentscheidung: zentraler Web-Migrationspfad mit eigenem web_schema-Versionsmarker (Basis user_version=2 bleibt für bestehende Test-/CLI-Schnittstellen), bestehende Komponentenmarker als validierte Altstände. Alle Web-DDL und Backfills in einer Transaktion, Schreibsperre vor validierter Vorab-Sicherung, keine Datenänderung bei Sicherungsfehlern, Rollback bei Migrationsfehlern. Neue Webdateien und Sicherungen restriktiv, Originaldaten niemals durch Restore überschreiben. Separater CLI-Altpfad noch nicht konsolidiert; reale Mehrprozess-/Update-/GUI-Restore-Abnahme offen.
