# Kaufzentrale

Eine Seite für alles, was du kaufen willst: Vorhaben sammeln, Preise mehrerer Shops mit Datum festhalten, den
besten belegten Preis sehen und erst kaufen, wenn er stimmt. Ersetzt Merkzettel, Wunschlisten, Lesezeichenordner und
die Excel-Liste. Läuft als kleiner Container im Heimnetz (Portainer), ohne Konto und ohne Cloud.

## Kurzanleitung

1. **Notieren.** Oben in der Liste Titel oder Adresse eintragen. Mit Adresse entsteht der Titel aus dem Link.
   Neues landet im **Eingang**.
2. **Einlesen.** Unter *Einlesen* geht auf einmal: eingefügter Text mit Adressen, CSV oder Excel (.xlsx), exportierte
   Browser-Lesezeichen (Ordner werden Kategorien) und das Lesezeichen **„Seite lesen“**. Vor dem Übernehmen zeigt eine
   Vorschau je Zeile, was passiert: neu, nur neuer Preis, schon vorhanden, doppelt oder fehlerhaft.
3. **Sichten.** Im Eingang je Vorhaben *Aktiv*, *Später* oder *Verwerfen*.
4. **Preise.** In den Einzelheiten Preis, Versand und Datum je Shop eintragen. Je Shop zählt der jüngste Preis.
   Die Links „Suchen bei“ öffnen Geizhals, Idealo, Amazon, mydealz und Google Shopping mit dem Titel.
5. **Kaufen.** Status *Gekauft* mit bezahltem Preis; das Vorhaben wandert ins Archiv.

### Lesezeichen „Seite lesen“

Das Lesezeichen läuft im eigenen Browser auf der Shopseite und schickt, was es dort findet, an die Kaufzentrale.
Der Server ruft keine Shops selbst ab. Erkannt werden:

- Amazon-Wunschlisten (alle geladenen Einträge; vorher bis zum Ende scrollen),
- Preislisten bei Geizhals und Idealo,
- einzelne Produktseiten mit strukturierten Daten (JSON-LD oder Meta-Angaben, das haben die meisten Shops).

Die Leser für bestimmte Seiten hängen vom Aufbau der Seite ab und können brechen, wenn der Shop seine Seite ändert.
Dann hilft „Als Datei sichern“ und eine Meldung mit der Datei.

## Begriffe

| Begriff | Bedeutung |
|---|---|
| Vorhaben | etwas, das du kaufen willst, mit Links, Preisen, Zielpreis, Priorität, Kategorie |
| Eingang | neu notiert oder eingelesen, noch nicht gesichtet |
| Bester Preis (★, Gold) | jüngster Preis je Shop, davon der günstigste mit bekanntem Versand |
| ≈ | Versand unbekannt, der Gesamtpreis ist unsicher |
| Veraltet (violett) | Preis älter als 30 Tage |
| Zielpreis | ab diesem Gesamtpreis inklusive Versand würdest du kaufen |
| Wiedervorlage | Tag, an dem das Vorhaben als fällig erscheint |

Alle Farben und Zeichen stehen auch in der Oberfläche unter *Einstellungen*. Regeln für Farben, Tabellen und Tooltips:
[docs/oberflaeche.md](docs/oberflaeche.md).

## Betrieb

Portainer: *Stacks → Add stack* und den Inhalt von [docker-compose.yml](docker-compose.yml) einfügen. Danach unter
`http://<server>:8790` aufrufen. Das Image entsteht bei jedem Push auf `main` (GitHub Actions) und liegt unter
`ghcr.io/greenkeeperx/kaufzentrale`; Watchtower holt neue Versionen.

Lokal ohne Docker (Python 3.11 oder neuer, keine Pakete nötig):

    DATA_DIR=./data python3 -m app.server

Tests:

    python3 -m unittest tests.test_all

### Anmeldung, Adresse und Zugriff

Beim ersten Aufruf legst du ein Passwort fest (mindestens 8 Zeichen). Jeder Browser bleibt danach 30 Tage nach der
letzten Nutzung angemeldet. Unter *Einstellungen* lässt sich das Passwort ändern; dabei werden alle anderen Geräte
abgemeldet. Nach 5 Fehlversuchen von einer Adresse wartet die Anmeldung erst eine Minute, dann jeweils doppelt so lang.

Das Passwort liegt nur als scrypt-Hash in der Datenbank. Ohne HTTPS geht es im Heimnetz unverschlüsselt über die
Leitung. HTTPS liefert ein Reverse-Proxy davor; hinter ihm (Kopf `X-Forwarded-Proto: https`) setzt die Kaufzentrale
das Cookie nur noch für HTTPS.

Passwort vergessen: Container stoppen, `ANMELDUNG_ZURUECKSETZEN=1` setzen, starten, neues Passwort festlegen und die
Variable wieder entfernen. Die Daten bleiben erhalten. Wer die Anmeldung schon im Reverse-Proxy regelt, kann die
eigene mit `ANMELDUNG=aus` abschalten.

Die Kaufzentrale gehört ins Heimnetz (von unterwegs per VPN) und nicht offen ins Internet. Gegen DNS-Rebinding
nimmt der Server nur Anfragen an IP-Adressen, Namen ohne Punkt und Namen im eigenen Netz (`.home.arpa`, `.local`,
`.lan`, `.internal`) an. Wer über eine eigene Domain zugreift, trägt sie in `ALLOWED_HOSTS` ein, mehrere mit Komma;
`.beispiel.de` gilt für alle Namen darunter. Schreibende Anfragen nimmt der Server nur von der eigenen Seite an
(Origin und Sec-Fetch-Site).

### Daten und Sicherung

Alles liegt in einer SQLite-Datei `kaufzentrale.db` im Datenordner (`/data` im Container). Einmal am Tag (wenn es
Vorhaben gibt) und vor jedem Update der Datenbank entsteht eine Kopie unter `backups/`; die letzten 14 bleiben.
Unter *Einstellungen* lassen sich Sicherungen herunterladen und alle Daten als CSV (für Excel) oder JSON exportieren.

Wiederherstellen:

1. Container stoppen.
2. Im Volume `kaufzentrale.db` sowie, falls vorhanden, `kaufzentrale.db-wal` und `kaufzentrale.db-shm` entfernen.
3. Die gewünschte Sicherung als `kaufzentrale.db` in den Datenordner legen.
4. Container starten.

Eine Sicherung im selben Volume schützt nicht vor dem Verlust des Servers: ab und zu herunterladen.

## Aufbau

- `app/server.py`: Webserver und JSON-Schnittstelle (nur Standardbibliothek)
- `app/vorhaben.py`: Vorhaben, Links, Preise und die Preisbewertung
- `app/importe.py`: Einlesen (Text, CSV, xlsx, Lesezeichen, Seite lesen) mit Vorschau
- `app/geld.py`, `app/links.py`: Beträge in Cent, Adressen säubern (Tracking weg, Amazon auf `/dp/ASIN`)
- `app/db.py`: SQLite, Aufbau, Sicherungen
- `app/static/`: Oberfläche ohne Build-Schritt
