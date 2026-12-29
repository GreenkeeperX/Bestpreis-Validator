# Roadmap

Nur Geplantes, Offenes und Entscheidungen. Was sich je Version geändert hat, steht in `NEUIGKEITEN` (`app/sources.py`),
in Commits und Pull Requests.

## Entscheidungen

- **02.12.2026: Neubau statt Weiterbau.** Die erste Fassung (Preisprüfung mit Mehrquellen-Import, Revisions- und
  Audit-Ketten, eigener Prüfpipeline) war für den Kern zu groß. Kern: Kaufvorhaben und Preisvergleiche an einem Ort,
  Tabelle als Hauptansicht, Import aus den bisherigen Listen, Preise mit Shop und Datum als Beleg. Die alte Fassung
  bleibt über den Tag `alte-fassung` erreichbar.
- **02.12.2026: Preise sollen automatisch kommen.** Ziel ist der Abruf durch den Server mit Adaptern je Quelle,
  Warteschlange, Quellenstatus und Verbindungstest wie in den Schwesterprojekten. Abrufe schonend: Pausen je Server,
  bei 403 und 429 ruht die Quelle 24 Stunden, ehrliche Kennung, keine Umgehung von Sperren. Das Lesezeichen
  „Seite lesen“ bleibt als zweiter Weg, etwa für Seiten mit Anmeldung oder gesperrte Quellen.
- **02.12.2026: Anmeldung auch im Heimnetz** (seit 0.2.0). Seit 0.9.0 über freigeschaltete Geräte, ein Passwort ist freiwillig. Zugriff nur aus dem Heimnetz oder per VPN; HTTPS über Nginx Proxy Manager mit Let's-Encrypt-Zertifikat
  per DNS-Prüfung (kein offener Port, keine eigene Zertifizierungsstelle auf jedem Gerät). Host- und Origin-Prüfung
  bleiben.
- **02.12.2026: Kennungen leicht.** EAN als Feld, vom Abruf gefüllt, Hinweis bei zwei Vorhaben mit derselben EAN.
  Zusammenführen nur per Klick, nie automatisch. Varianten (Farbe, Größe) sind Alternativen eines Vorhabens.
- **Beträge in Cent, unbekannt ist nie 0.** Fehlender Versand bleibt unbekannt (≈) und zählt nicht als belegter
  bester Preis.
- **28.12.2026: Neuware geht vor.** Gebrauchtes und B-Ware zählen nur als bester Preis, wenn es keinen Neupreis gibt,
  und werden nie golden. Je Shop zählt der jüngste Preis je Zustand.
- **28.12.2026: Wiederherstellen setzt nur die eigenen Daten zurück.** Passwort, angemeldete Geräte und Ruhezeiten der
  Shops bleiben die heutigen, sonst gälte ein altes Passwort wieder oder ein ruhender Shop würde zu früh abgerufen.
- **28.12.2026: Der Preiswecker bleibt an, bis er abgehakt ist.** Danach meldet er sich erst wieder, wenn der Preis noch
  weiter fällt oder zwischendurch über dem Ziel lag, sonst käme derselbe Hinweis nach jedem Abruf.
- **28.12.2026: Ein Teilkauf bleibt ein Teilkauf.** Der Status „Gekauft“ schließt ein Vorhaben ab, ohne die fehlende Menge
  als gekauft einzutragen. Nur wenn es noch gar keinen Kauf gibt, entsteht einer über die ganze Menge.
- **28.12.2026: Keine automatische Suche bei Geizhals und Idealo.** Beide schließen die Suche in der robots.txt für alle
  Programme aus, Produktseiten nicht. Gesucht wird deshalb per Klick im eigenen Browser, auch nach EAN.
- **28.12.2026: Ein Preisvergleich liefert einen Preis, nicht einen je Händler.** Es zählt das günstigste Angebot mit
  bekanntem Versand; die übrigen stehen beim Link. Sonst blieben Preise von Händlern stehen, die längst nicht mehr
  gelistet sind.
- **28.12.2026: Gast-Modus an, Gäste sehen nichts.** Anders als in den Schwesterprojekten gibt es keinen Lesezugriff auf den Bestand
  des Betreibers. Gäste führen ein eigenes Konto wie im Pokédex und kommen an ihre eigenen Einstellungen. Jedes Konto hat eine
  eigene Datenbankdatei, damit keine Abfrage an die Trennung denken muss.
- **28.12.2026: Der Abruf für Gäste ist begrenzt** (100 Links je Konto, eigene Links zuerst, Abstand und Ruhezeit gemeinsam),
  weil die Shops alle Abrufe derselben Adresse zurechnen. Vorläufig, bis die Nutzung anderes nahelegt.
- **29.12.2026: Gemeinsame Geräteliste mit den Schwesterprojekten** (seit 0.8.0, ersetzt die Entscheidung vom 28.12.2026 dagegen). Dort sind
  nur eigene Geräte freigeschaltet, alle anderen sind Gäste. Der Baustein
  (`app/zugang.py`, `app/anmelden.html`) bleibt in allen Tools gleich; was hier anders ist, steht in `app/geraeteliste.py`.
- **29.12.2026: Kein Passwort nötig** (seit 0.9.0). Freigeschaltete Geräte sind der Betreiber, alle anderen Gäste. Das erste Gerät braucht den
  Startcode oder die Bestätigung in einem anderen Tool, damit nie der erste Besucher die Einrichtung übernimmt. Bis dahin gibt es auch keine Gäste.
- **29.12.2026: Einheitliche Regeln für Healthcheck, Port und Stack** in [docs/betrieb.md](docs/betrieb.md), gedacht auch für die Schwesterprojekte. Der
  Healthcheck steht im Image und wird nur rot, wenn das Programm selbst nicht mehr arbeitet.
- **28.12.2026: Benachrichtigungen nur über einen eigenen ntfy-Server im Heimnetz.** Unterwegs erreicht ihn das Handy per VPN, das nur
  Adressen im Heimnetz umleitet. E-Mail und ntfy.sh entfallen, weil Inhalte über fremde Server gingen; Web Push, weil Python die
  Verschlüsselung nicht mitbringt. Der Versand (`app/ntfy.py`) soll auch in die Schwesterprojekte; ein ntfy-Server reicht für alle.
- **29.12.2026: Die Karte „Benachrichtigungen“ sieht in allen Tools gleich aus** (seit 0.9.3, gemeinsamer Baustein `js/meldeform.js`).
- **29.12.2026: Ein Zugang zu ntfy für alle Tools** (seit 0.9.1). Adresse und Token liegen im Ordner der gemeinsamen Geräteliste, Kanal und
  Auswahl bleiben je Tool.
- **28.12.2026: Schwellen gegen Meldungsflut.** Ein erreichtes Ziel meldet sich erst nach weiteren 5 % oder nach mehr als 3 % über dem Ziel
  erneut, ein Preissturz (nur ohne Zielpreis) nach 30 Tagen oder weiteren 5 %; Störungen erst, wenn sie nicht von selbst vergehen. Einzelne Fehlschläge und ruhende Shops bleiben in der Oberfläche.
- **Gestrichen (02.12.2026):** eigene Skala für Kaufabsicht (Priorität und Status reichen), Recherchestatus,
  Monatsbudget, Wunsch-/Sofortkauf-/Höchstpreis, Netzdiagramme, getrennte Datenpakete (eine Sicherung reicht),
  Dateirechte- und Strukturprüfungen, Importjournal mit Wiederaufnahme, Seitenweise Anzeige, Messungen bis
  10.000 Vorhaben.

## 0.1.x: in Betrieb nehmen

- Stack in Portainer anlegen, eigene Listen einlesen, Lesezeichen auf den echten Seiten prüfen und nachbessern.
- Farbgebung überarbeiten: Kopfleiste ist seit 13.12.2026 sachlich dunkelblau; Hintergrund, Schaltflächen und
  Reiter folgen nach Rückmeldung.

## 0.3: Automatischer Abruf

Seit 0.5.3: Angebotsliste von Idealo.
Seit 0.5.2: Angebotsliste von Geizhals, Versandregel je Shop, Trefferquote und Protokoll, Suche nach EAN per Klick.
Seit 0.3.0: Leserkette (JSON-LD, Microdata, Meta, Muster) mit Entscheidung „eindeutig oder Vorschlag“, Warteschlange
mit Abstand je Shop, Ruhezeit bei 403/429/Prüfseite und Fehlerstufen, Quellenstatus, Verbindungstest, Abruf nur ins
öffentliche Internet, „nicht lieferbar“, EAN mit Hinweis auf Doppelte, erfundene Beispielseiten als Tests. Grundlage:
[docs/fremdprojekte.md](docs/fremdprojekte.md).

Offen:
- Verbindungstest auf dem Heimserver gegen echte Seiten von Geizhals, Idealo und den eigenen Shops. Die Leser für Geizhals
  und Idealo folgen dem Aufbau der echten Seiten; ob der Server sie abrufen darf, zeigt erst der Test.

## 0.5: Preise auswerten und kaufen

Seit 0.5.0: Preiswecker in der Oberfläche, Preis bei Aufnahme, Tief der letzten 90 Tage, Verlaufslinie, Kaufmonat und
Schätzpreis.
Seit 0.5.1: Alternativen mit eigenen Links und Preisen, mehrere Käufe mit Restmenge und Cashback.

Seit 0.7.0: Benachrichtigungen über einen eigenen ntfy-Server.

## Ideen

Mehrere vorhandene Vorhaben zu Alternativen eines Vorhabens zusammenfassen, heruntergeladene Sicherung in der Oberfläche
hochladen und einspielen, gespeicherte Ansichten und Spaltenwahl, Garantieende am Kauf, mydealz-Hinweise zu eigenen Vorhaben, Cashback- und Gutscheinhinweise am Preis (Cashback-Portale, PAYBACK,
Mitarbeitervorteile), Kriterienliste für die Recherche, Produktbild und technische Daten aus dem Abruf, App-Symbol
und Teilen-Ziel am Handy.

## Offen

- Leser des Lesezeichens für Amazon-Wunschlisten, Geizhals und Idealo sind gegen nachgebaute Seiten geprüft, nicht
  gegen die echten Seiten.
- Name des Repositories: Das Tool heißt Kaufzentrale; ein Umzug in ein neues Repository ist geplant.
