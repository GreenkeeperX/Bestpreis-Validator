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
- **02.12.2026: Anmeldung auch im Heimnetz** (seit 0.2.0). Ein Passwort, Sitzung per Cookie, Sperre nach
  Fehlversuchen. Zugriff nur aus dem Heimnetz oder per VPN; HTTPS über Nginx Proxy Manager mit Let's-Encrypt-Zertifikat
  per DNS-Prüfung (kein offener Port, keine eigene Zertifizierungsstelle auf jedem Gerät). Host- und Origin-Prüfung
  bleiben.
- **02.12.2026: Kennungen leicht.** EAN als Feld, vom Abruf gefüllt, Hinweis bei zwei Vorhaben mit derselben EAN.
  Zusammenführen nur per Klick, nie automatisch. Varianten (Farbe, Größe) sind Alternativen eines Vorhabens.
- **Beträge in Cent, unbekannt ist nie 0.** Fehlender Versand bleibt unbekannt (≈) und zählt nicht als belegter
  bester Preis.
- **Gestrichen (02.12.2026):** eigene Skala für Kaufabsicht (Priorität und Status reichen), Recherchestatus,
  Monatsbudget, Wunsch-/Sofortkauf-/Höchstpreis, Netzdiagramme, getrennte Datenpakete (eine Sicherung reicht),
  Dateirechte- und Strukturprüfungen, Importjournal mit Wiederaufnahme, Seitenweise Anzeige, Messungen bis
  10.000 Vorhaben.

## 0.1.x: in Betrieb nehmen

- Stack in Portainer anlegen, eigene Listen einlesen, Lesezeichen auf den echten Seiten prüfen und nachbessern.
- Farbgebung überarbeiten: Kopfleiste ist seit 13.12.2026 sachlich dunkelblau; Hintergrund, Schaltflächen und
  Reiter folgen nach Rückmeldung.

## 0.2: Alltag

- „Rückgängig“ im Hinweis nach Statusänderung, Sammelaktion und Löschen.
- Ansicht „Zu prüfen“: Eingang, fällige Wiedervorlagen und Vorhaben, die länger als eine einstellbare Frist nicht
  angesehen wurden.
- Tags zusätzlich zur Kategorie, mit Filter (deckt Kaufprojekte ab).
- Zustand (neu, gebraucht, B-Ware) am Preis; Gold nur für Neuware („nicht lieferbar“ gibt es seit 0.3.0).
- Preis bearbeiten statt nur löschen.
- Filter „Ziel erreicht“.
- Herkunft beim Einlesen speichern und filtern.
- Sicherung aus der Oberfläche wiederherstellen, mit Sicherung davor.

## 0.3: Automatischer Abruf

Seit 0.3.0: Leserkette (JSON-LD, Microdata, Meta, Muster) mit Entscheidung „eindeutig oder Vorschlag“, Warteschlange
mit Abstand je Shop, Ruhezeit bei 403/429/Prüfseite und Fehlerstufen, Quellenstatus, Verbindungstest, Abruf nur ins
öffentliche Internet, „nicht lieferbar“, EAN mit Hinweis auf Doppelte, erfundene Beispielseiten als Tests. Grundlage:
[docs/fremdprojekte.md](docs/fremdprojekte.md).

Offen:
- Verbindungstest auf dem Heimserver gegen echte Seiten von Geizhals, Idealo und den eigenen Shops; je nach Ergebnis
  eigene Leser für Geizhals und Idealo (Angebotsliste mit Shop und Versand statt nur „ab“-Preis).
- Trefferquote je Shop und kopierbares Protokoll im Verbindungstest.
- Suche nach EAN bei Vergleichsseiten, um zu einem Vorhaben weitere Shops zu finden.
- Versand aus der Seite lesen, wenn er nicht in den Produktdaten steht (Versandregel je Shop: Pauschale, frei ab).

## 0.4: Preise auswerten und kaufen

- Preiswecker: Hinweis in der Oberfläche, wenn ein Preis das Ziel erreicht; Benachrichtigung nach außen optional.
- Alternativen je Vorhaben mit eigenen Preisen; das Vorhaben zählt einmal.
- Preis bei Aufnahme, Tief der letzten 90 Tage, kleine Verlaufslinie.
- Geplanter Kaufmonat und Schätzpreis.
- Mehrere Käufe je Vorhaben, Restmenge, Cashback als Betrag.

## Ideen

Gespeicherte Ansichten und Spaltenwahl, Garantieende am Kauf, Händlersuche per EAN (Google Shopping, Idealo,
Geizhals), mydealz-Hinweise zu eigenen Vorhaben, Cashback- und Gutscheinhinweise am Preis (Cashback-Portale, PAYBACK,
Mitarbeitervorteile), Kriterienliste für die Recherche, Produktbild und technische Daten aus dem Abruf, App-Symbol
und Teilen-Ziel am Handy.

## Offen

- Leser des Lesezeichens für Amazon-Wunschlisten, Geizhals und Idealo sind gegen nachgebaute Seiten geprüft, nicht
  gegen die echten Seiten.
- Name des Repositories: Das Tool heißt Kaufzentrale; ein Umzug in ein neues Repository ist geplant.
