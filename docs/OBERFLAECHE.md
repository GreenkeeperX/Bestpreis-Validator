# Oberfläche und Bedienung – verbindlicher UI/UX-Leitfaden

Stand 28.11.2026. Verbindlicher Zielentwurf mit bereits implementierten Prototypteilen; reale Abnahme offen. Gilt für alle neuen und überarbeiteten Ansichten; ROADMAP.md bleibt Aufgabenliste. Orientierung an eShop-Kompass, VR-Navigator (docs/oberflaeche.md) und Pokédex; eigenständige Umsetzung.

## Leitidee und Navigation

Kaufvorhaben statt Produktkatalog. Kompakte Tabelle als Desktop-Standard, optionale Kartenansicht, mobile kompakte Liste. Keine Pflicht zur Produktpflege. Hauptnavigation: Jetzt, Vorhaben/Wunschliste, Zu erledigen, Planung, Archiv, Einlesen, Einstellungen; Recherche und Preise zunächst als Unteransichten/Details, später bei Bedarf eigene Reiter. Diese Gruppierung ist eine reversible UX-Arbeitshypothese, keine Streichung von Funktionen. Global: Suche, Aktualisieren mit Laufstatus, Farblegende ?, Hell/Dunkel/System. Keine separate Gesundheitsseite. Keine aufdringlichen Meldungen.

- Jetzt: Zielpreis, Sofortkaufpreis, belegtes Tief, relevante Preisänderung; Kaufabsicht und Recherche sichtbar; keine Kaufempfehlung allein aus Preis.
- Vorhaben: eine Zeile pro Kaufvorhaben, Alternativen und Bezugsquellen darunter, ohne Doppelzählung. Schnelle Entscheidungen (behalten, zurückstellen, verwerfen, archivieren, erledigen), Priorität, Kategorie, Mengen, Notiz, direkte Quellenlinks.
- Zu erledigen: ungesichtete Importe, alte persönliche Sichtungen, Wiedervorlage, Duplikate, Konflikte; getrennt davon technische Datenlücken. Nur sinnvolle Prüfaufgaben, kein Zwang zur Produktdatenvollständigkeit.
- Planung: Gruppen/Projekte, Budget, Kaufzeitpunkt, Ausgaben, Mengen, alternative Produkte nicht doppelt zählen; unbekannte Preise separat ausweisen.
- Archiv: zurückgestellte, verworfene, erledigte und archivierte Einträge getrennt filterbar, reaktivierbar; keine Wiederaktivierung durch Import.
- Einlesen: Quelle, Vorschau, Zuordnungen/Konflikte, Bestätigung, Ergebnis, Protokoll.
- Einstellungen: kompakte Statuskarte, Abgleich, Quellen, Verbindungstest, Sicherung/Restore, Abgleichsdaten, Bilder/Speicher, Protokoll, Darstellung.

## Tabellen und Listen

Standardspalten: Auswahl, auf-/zuklappen, optional kleines Bild, Vorhaben/Produkt, Kaufabsicht, Lebenszyklus, Priorität, aktueller vergleichbarer Preis, Zielpreis, letzte persönliche Sichtung bzw. Alter, Quellen/Links, Aktionen. Weitere Spalten optional: Kategorie, Recherche, Rabatt, Tief, Preisänderung, Datenalter, Anzahl Alternativen/Händler, Wiedervorlage. Keine breite Zwangstabelle; sinnvolle Standardspalten, Spaltenauswahl, kompakt/komfortabel. Kopfzeile beim Scrollen nach Möglichkeit sichtbar; horizontales Scrollen nur falls nötig. Titel bleibt lesbar, Bilder optional.

Alle sinnvoll sortierbaren Datenspalten erhalten klickbare und per Tastatur erreichbare Überschriften mit sichtbarer Richtung und aria-sort. Zahlen/Preise in Cent, Zeitpunkte chronologisch, Status/Priorität nach dokumentierter fachlicher Reihenfolge, Texte nach sprachgerechter Sortierung. Unbekannt bleibt in beiden Richtungen zuletzt; nicht als null. Stabile sekundäre ID-Sortierung; Sortierung und Filter auf gesamtem gefilterten Datenbestand vor Pagination, nicht nur sichtbare Seite. Optionale Mehrfachsortierung; innerhalb von Gruppen klar definierte Sortierung, globale Sortierung ohne Gruppierung möglich. Aktions-/Auswahlspalten nicht künstlich sortierbar machen. Bei gemischten Währungen/Zuständen nur vergleichbare Preise sortieren oder Gruppen ausdrücklich trennen.

Suche mit Löschen (×/Esc), Filter für Kategorie, Kaufabsicht, Lebenszyklus, Priorität, Quelle, Preis, Zielerreichung, Alter/Sichtung. Filterleiste einklappbar, aktive Filter als kompakte Chips mit Anzahl und Zurücksetzen sichtbar. Filter/Sortierung/Pagination getrennt je Reiter; gespeicherte Ansichten, optionale URL-Zustände ohne private Suchinhalte in teilbaren URLs standardmäßig. Gefilterte Liste als CSV exportieren; ausgewählte Spalten/Umfang nennen. Massenaktionen mit explizitem Umfang (Seite/Auswahl/alle gefilterten), Anzahl und Vorschau bei weitreichenden Änderungen; keine stillen Löschungen. Revisionsschutz, Rücknahme soweit möglich.

## Klappzustände und Zusatzinformationen

Gruppen, Tabellenzeilen, Produktalternativen, Händlerangebote, technische Daten, Notizen, Preisverläufe, Bewertung/Quellen, Filter, Zusammenfassungen, Planung, Einstellungen und Protokolle einklappbar, soweit sinnvoll. Überschrift, Anzahl, Status und relevante Summe bleiben eingeklappt sichtbar. Primäre Aktionen, aktive Warnungen/Fehler und wesentliche Informationen nie unzugänglich verstecken. Nicht jede einzelne Zelle klappbar machen; keine unnötig tiefe Verschachtelung.

Einheitliche Pfeile und Trefferflächen, aria-expanded, Fokus/Tastatur. Links, Checkboxen, Sortierüberschriften und Aktionsknöpfe klappen nicht versehentlich die Zeile. Alle auf/zu pro sinnvoller Gruppe/Ansicht; bei großen Beständen begrenzen, Umfang nennen und Details nur bei Bedarf laden. Keine tausenden unsichtbaren DOM-Karten. Klappzustände mit stabilen IDs lokal pro Ansicht merken; Suche kann Treffergruppen vorübergehend öffnen, ohne gespeicherte Zustände zu zerstören. Keine personenbezogenen Daten in URL oder öffentliche Artefakte. Einstellungen zurücksetzbar.

Hover-Karten und Tooltips: kurze Begriffserklärung, ausführlicher Rechenweg, Quellenbeleg oder kompakte Produktkarte mit vorhandenen Daten; Details bei Bedarf aufklappbar. Tastaturfokus/Touch-Info-Knopf, Escape, Randpositionierung, reduzierte Animation, keine externen Abrufe beim Hover. Interaktive Karten als Popover. Fehlende Daten nicht erfinden; keine Pflicht-Netzdiagramme. Links zu Preisvergleich und Hersteller leicht erreichbar.

## Farben und Gestaltung

Semantische Tokens: Gold nur belegter Bestpreis im angegebenen Vergleichsbereich; Grün positiv/Ziel erreicht; Blau Rabatt; Violett Prüfung/Recherche/veraltet; Rot negativ/Aufpreis/Fehler; Grau neutral/unbekannt. Orange nur bei eindeutig definierter Warte-/Laufbedeutung. Text/Icon zusätzlich, gute Kontraste in Hell und Dunkel; gedeckte Grundschrift im Dunkelmodus. Keine farbigen Flächen für jede Eigenschaft. Einheitliche Legende ?. Produktbilder lokal und optional; Platzhalter, einheitliche kleine Größe. Typografie und Abstände kompakt, responsive, keine Animationen als Selbstzweck.

## Umsetzung und Abnahme

Zuerst Vorhabentabelle mit sortierbaren Spalten, Klappen, direkten Links, Such-/Filterzuständen und Lebenszyklusaktionen. Danach Zu erledigen/Schnellsichtung, Import und Planung; Jetzt-Ansicht und Einstellungen nach demselben Muster. Basis-Tooltip/Popover und Farbtokens früh etablieren, zusätzliche Karten datengetrieben ergänzen. Kein Aufschub von Import/Backup/Quellenprüfung wegen rein optischer Perfektion.

UI-Abnahme: Desktop 1366×768 und 1920×1080, mobile ca. 360–430 px, Hell/Dunkel, Tastatur/Touch, lange Titel, leere Daten, unbekannte Preise, große Bestände. Teste Sortierung vor Pagination, stabile Reihenfolge und Nullwerte, Klappzustände/Filterwiederherstellung, Massenaktionsumfang, Links vs. Zeilenklick, Tooltip/Popover, archivierte Einträge, keine unbeabsichtigte Wiederaktivierung. HTTP-Tests allein sind keine visuelle oder Browser-E2E-Abnahme. Performance messen statt behaupten; Serverabfragen paginiert, Details lazy, Bilder lokal, keine vollständige Datenbankübertragung an den Browser.

Quellenzuordnung (erster Prototyp): Herkunft und direkte Links in der einklappbaren Vorhabenzeile; vollständige Belege paginiert in den Details. Bewusste Mehrfachzuordnung über Vorhabendetails mit Vorschau, sichtbarer Warnung bei anderen Zuordnungen, ohne stilles Verschieben oder Zusammenführen. Allgemeiner Import mehrdeutiger URLs überspringt sie sichtbar. Visuelle Abnahme weiterhin offen.

Sparoptimierung (geplant): kompakter optionaler Hinweis am Angebot mit getrenntem regulärem Gesamtpreis, bedingtem Zahlbetrag und möglichem effektivem Aufwand. Aufklappbarer Vergleich je Anbieter/Programm, direkte Primärquellenlinks, Gültigkeit, Teilnahme, Berechnungsbasis, Ausschlüsse, Kombinierbarkeit, Status und nachvollziehbarer Rechenweg im Tooltip. Blau für Rabatt, violett für unsichere/bedingte Rückvergütung, Gold nicht für ungeprüfte Effektivpreise. Optionale Spalten/Filter für persönlich nutzbare Vorteile, keine zusätzliche Pflichtspalte oder eigene Hauptnavigation. In Einstellungen Programme auswählbar; keine voreingestellte Mitgliedschaft.

Ergänzende Quellen (geplant): direkte Suchlinks zu Google Shopping und mydealz an Vorhaben; bei zulässigem Deal-Abruf einklappbare relevante Treffer unter Vorhaben bzw. Jetzt mit Status, Preis, Zeit, Temperatur, Bedingungen und direkten Deal-/Händlerlinks. Keine Vermischung von Deal-Temperatur und Preisurteil; unbestätigte Treffer violett/neutral, kein Gold. Persönliche Corporate-Benefits-Hinweise nur nach Aktivierung, vertrauliche Details nicht in öffentlichen Exporten; CHECK24 optional nachrangig.

Dateiimport-Prototyp: einklappbare Text-/Dateieingabe global und am Vorhaben, formatgebundene Vorschau mit Anzahl der eindeutigen, doppelten und abgewiesenen Links; kein unbemerktes Abschneiden. Externe Google-Shopping-/mydealz-Suchlinks in separaten Details, Hinweis auf Übermittlung des Suchbegriffs beim Klick. Keine Live-Daten. Seitenweise Vorschau größerer Listen umgesetzt; Einzelzeilenauswahl umgesetzt; Ordnerprovenienz und Browser-/Mobilabnahme offen; persistente Wiederaufnahme umgesetzt.

Einstellungen-Prototyp: einklappbarer Betriebsstatus/Quellenregister, letzter Versuch, letzter Verbindungserfolg, Dauer und Ruhezeit pro Quelle, manuell ausgelöster Test; geplante bzw. nicht freigegebene Funktionen deutlich beschriften. Lokale Extraktionsprobe getrennt, keine private Datenübertragung. Tabellensortierung, Sammeltest, Fortschrittsverlauf, kopier-/downloadbares Protokoll und visuelle Abnahme folgen.

Große Importvorschau: 100 eindeutige Links pro Seite, Gesamtzahl/Position, kumulierte Ergebnisse, Seite bestätigen/überspringen oder Rest abbrechen; Konflikt erzeugt eine neue ausdrückliche Vorschau, bereits bestätigte Seiten bleiben erhalten. Portalformat im Datei-/Textformular, aus URL abgeleitete Kennungen und Hinweis bei gleicher Kennung innerhalb der Liste, kein bestätigtes Matching. Einzelzeilenauswahl und persistente Wiederaufnahme umgesetzt.

Einlesen: einklappbarer Bookmarklet-Hilfebereich mit kopierbarer Adresse (kein Script in der lokalen Oberfläche). Vorschauseiten enthalten unmarkierte Checkboxen je Link und getrennte Aktionen „Nur markierte Links übernehmen“/„Alle Links dieser Seite bestätigen“; nicht ausgewählte Zeilen zählen als übersprungen. Keine automatische Auswahl. Konflikte benötigen erneute Bestätigung, keine Auswahl ändert nichts. Browser-/Mobilabnahme offen.

Importjournal unter Einlesen, einklappbar, offene/abgeschlossene/abgebrochene Importe mit Zählern, paginierte Detailzeilen, Fortsetzen/Rest abbrechen bzw. nur Journal entfernen. Keine automatische Verdrängung; bei Limits klare Fehlermeldung. Alte Vorschau nach Fortsetzen ungültig; ausgewählte Zeilen erneut prüfen. Sortierung und visuelle Abnahme folgen.

Quellenkorrektur am Vorhaben: je Herkunftsbeleg einklappbare explizite Entfernen-Aktion, separat paginiertes Korrekturprotokoll mit ursprünglicher Quelle/URL/Zeit und Wiederherstellen nur bei gültigem letzten Beleg. Keine automatische Löschung des Vorhabens. Archivierung aus Bearbeitungsformular entfernt, nur protokollierte Entscheidung; Archivwechsel im Entscheidungsverlauf sichtbar. Visuelle Abnahme offen.

Einstellungen: einklappbare Sicherung/Wiederherstellung mit Vollsicherung, Download, Restore in separate Datei, sichtbare Dateigröße und Zeit, manuellem Teststatus/30-Tage-Fälligkeit, ausdrücklich bestätigter Entfernung von Sicherungen; wiederhergestellte Kopien nicht per GUI löschen. Keine automatische Datenbankumschaltung. Separat startbare Kopie mit Terminalbefehl, keine Uploads. Persönliche/Abgleichsdatenpakete, automatischer Test, externe Sicherung und Browserabnahme offen.

Getrennte Datenpakete als einklappbare Einstellung: persönliche/Abgleichsdaten jeweils JSON-Download und Upload, Vorschau mit Datensatzzahlen je Tabelle und bereits vorhandenen Quellen, ausdrückliche Bestätigung oder Abbruch. Ergebnis separate Wiederherstellungskopie unter Sicherungen. Aktive DB bleibt unverändert. Historische Quellenprüfungen nicht als aktuelle Verifikation ausgeben. Browserabnahme offen.

Vorhaben: Kategorie und Kaufprojekt als sortierbare Spalten, Tags in einklappbaren Zeilendetails. Kombinierbare Kategorie-/Projekt-/Tagfilter und „Ohne Zuordnung“, Gruppenübersicht mit bereichsweiten Anzahlen (nicht gefilterte Seitenzahlen), Gruppenverwaltung mit Anlegen/Umbenennen, Zuordnungsformular am Vorhaben und letzte 30 Audit-Einträge. Noch keine inline gruppierte Tabelle, gespeicherte Klappzustände/Spaltenwahl, Massenorganisation oder visuelle Browserabnahme.

C2a: einklappbarer Terminbereich mit Datumseingabe, Entfernen durch leeres Datum und letzter 30 Terminänderungen. Sortierbare Wiedervorlagespalte, sichtbare textliche Fälligkeit und Filter. Einstellungen: einklappbare persönliche Sichtungsfrist. Keine Pflichtmeldungen; reale visuelle Abnahme offen.

C2b: vorhandene Zeilenauswahl auf der aktuellen Seite, getrennte Aktion Organisation vorbereiten (keine Lebenszyklusentscheidung). Einklappbare Liste der ausgewählten Vorhaben und Tagoperationen, Kategorie/Projekt standardmäßig unverändert; Vorschau-Tabelle mit Vorher/Nachher und Anzahl geänderter/unveränderter Vorhaben. Bestätigung/Abbruch separat. Kein implizites Ersetzen aller Tags oder Auswählen über Pagination. Reale Browser-/Mobilabnahme offen.

C2c.1: optional nach Kategorie oder Kaufprojekt gruppieren, mit nativen einklappbaren Gruppen und wiederholten Spaltenköpfen. Gruppen alphabetisch, ohne Zuordnung zuletzt, sortierbar innerhalb der Gruppen; Kopf unterscheidet Seitenanteil und gesamte gefilterte Gruppe. Gruppen können über Seiten reichen. Gemeinsame explizite Massenaktionsauswahl der Seite; Zuklappen hebt Markierung nicht auf (Hinweis sichtbar). Visuelle Abnahme und persistente Zustände offen.

C2c.2a: native einklappbare Spaltenwahl, einzelne Checkboxen, explizites Übernehmen und Alle Spalten anzeigen. Auswahl und Vorhaben stets sichtbar. Gleiche Spalten in jeder Gruppe. Filter, Gruppierung, Sortierung und Seitenlinks erhalten Spaltenzustand. Keine lokale JavaScript-Abhängigkeit; dauerhafte Speicherung und visuelle Abnahme offen.

C2c.2b: einklappbarer Bereich Gespeicherte Ansichten mit Name, Speichern, Öffnen, Aktualisieren (Bestätigung) und Entfernen (Bestätigung). Gruppen bieten zusätzlich zu nativen temporären Details-Toggles explizite Links für Standard-Klappzustände. Standard-Link lädt neu, Markierungen gehen verloren; Hinweis sichtbar. Keine automatische Speicherung, keine Produktivabnahme.

C3a.1: einklappbare Kaufplanung am Vorhaben und separate sortierbare Planungsliste im Menü, Zeitfilter und explizites Einbeziehen zurückgestellter Vorhaben. Keine automatisch errechneten Schätzwerte aus Zielpreisen oder Alternativen. Unbekannt als Strich; Kosten als persönliche Schätzung kennzeichnen. Reale Browserabnahme offen.

C3b.1: Kostenübersicht aus Kaufplanung verlinkt, kompakte Gesamtsumme als bekannte Teilsumme mit Anzahl bekannter/unbekannter Kostenschätzungen. Auswahl Monat/Kategorie/Kaufprojekt, Filter Zeitraum/Kaufabsicht/Zurückstellung, Tabelle mit 50 Gruppen je Seite. Keine Addition der alternativen Gruppierungsansichten. Reale Browserabnahme offen.

C3b.2: Budgetseite über Kaufplanung und Kostenübersichten, Art auswählen, zurückgestellte Pläne optional, einklappbare Formulare zum Anlegen/Ändern/Entfernen. Bekannte Plankosten und rechnerischer Rest, offene Kosten und mögliche Belastung als Text, keine grüne Freigabe bei Unsicherheit. Reale Abnahme offen.

C3b.3: einklappbare Kaufhistorie im Vorhabendetail, tatsächlicher Kauf separat von Planung/Entscheidung. Globale Historie über Kaufplanung, sortierbare paginierte Liste, bezahlte Beträge/Cashback/Nettokosten, ursprüngliche Schätzung für gleiche Menge, Abweichung und Vergleichbarkeitsanzahl. Korrekturformulare einklappbar; Storno mit expliziter Bestätigung, sichtbar auf Wunsch. Reale Abnahme offen.

C3b.3c: Kaufplanung mit Sollmenge, bereits gekauft, Restmenge und sortierbaren Restkosten; Detail zeigt ursprüngliche Schätzung und Rest. Budgets: Ist-Nettokosten, bekannte Restplanung, erwartete bekannte Gesamtausgaben, rechnerischer Rest und offene Kosten; aktuelle Kategorien-/Projektzuordnung und Kaufmonat/Cashback-Zuordnung erklärt. Keine Budgetfreigabe bei offenen Kosten.

Zwischenreview: serverseitige Überlastantwort HTTP 503 mit Retry-After, keine aufdringlichen Statusmeldungen. Reale Browser-/Mobil-/Tastaturabnahme weiterhin offen; UI-Leitfaden bleibt maßgeblich.

Importvorschau (Etappe 27.4): Ein Konflikt mit einer anderen URL gleicher unbestätigter Portal-Kennung nennt die frühere manuelle Entfernung bzw. das inaktive Vorhaben und verlinkt die betroffenen Vorhaben. Allgemeiner Import überspringt den Eintrag; direkte Zuordnung ist eine ausdrückliche Entscheidung, keine Reaktivierung. Veränderte Konflikte erzwingen eine neue Vorschau; Journal vermerkt mehrdeutig übersprungen. Keine praktische Browserabnahme.

Etappe 27.5: Link „Änderungshistorie“ je Kaufbuchung öffnet separat die paginierte Liste (50 pro Seite) mit Revision, UTC-Zeit und vorher/nachher Cashback sowie Stornierungsstatus. Altbestand ohne einzelne Belege wird sichtbar benannt. Keine zusätzliche Gesundheitsseite; Kauf- und Budgetübersichten bleiben kompakt. Praktische Browserabnahme offen.

Etappe 27.6: Je Händlerangebot Link „Preisverlauf / Beobachtungen korrigieren“, paginiert (50 Einträge). Ausgeschlossene Originalbeobachtungen deutlich kennzeichnen, Begründung und ausdrückliche Bestätigung verpflichtend; Rücknahme ebenfalls mit Begründung. Separater paginierter Korrekturverlauf je Beobachtung. Die letzten 30 Beobachtungen in der Vorhabendetailansicht bleiben sichtbar, inkl. Ausschlussmarkierung. Keine praktische Browserabnahme.

Etappe 27.7: Status aktiv/pausiert/fehlerhaft ersetzt je Händlerangebot und Link „Angebot verwalten / korrigieren“. Separate Seite mit Begründung, ausdrücklicher Bestätigung, paginierter Änderungshistorie und Link auf etwaiges Ersatzangebot. Inaktive Angebote zeigen keine Erfassungsformulare; Originalpreisverlauf bleibt erreichbar. Wiederaufnahme kann bisherige gültige Preise innerhalb der üblichen Aktualitätsfrist erneut berücksichtigen; Ersatzangebot separat prüfen. Praktische Browserabnahme offen.

Etappe 27.8a: Kaufbuchung → Änderungshistorie → Fehlerhafte Buchung ersetzen. Vorausgefüllte Felder, Pflichtbegründung und ausdrückliche Bestätigung; Original-/Ersatzbuchungen verlinkt. Weitere Ersatzbuchungen nur am Kettenende; Wiederaufnahme eines anderen Ketteneintrags erfordert vorheriges Storno der derzeit gültigen Buchung. Keine automatische Änderung von Kaufplanung oder Lebenszyklus. Praktische Browserabnahme offen.

Etappe 27.8b: Variante verwalten / korrigieren je Alternative, Status aktiv oder für dieses Vorhaben ausgeschlossen. Begründung/Bestätigung verpflichtend, Historie paginiert, Ersatzvariante verlinkt. Originalpreisverlauf bleibt erreichbar; ausgeschlossene Zuordnungen zeigen keine neuen Angebots-/Preis-Erfassungs- oder Korrekturformulare. Wiederaufnahme ausdrücklich; Ersatz bleibt separat aktiv. Keine automatische GTIN-Zusammenführung. Praktische Browserabnahme offen.

28.2b.4: Varianten und Angebote je zehn pro Seite, Preisverlauf auf eigener Seite je 50. Preiskennzahlen über gesamten gültigen Variantenbestand; Rücksprung nach Preisbeobachtung/Anlage hält die aktuelle Preisansicht offen und die Seitenposition fest. Kein frei übergebbares Ziel. Neu angelegte Einträge ggf. auf späteren Seiten. Praktische Desktop-/Mobil-/Tastaturabnahme offen.
