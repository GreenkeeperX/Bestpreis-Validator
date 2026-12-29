# Kaufzentrale

Eine Seite für alles, was du kaufen willst: Vorhaben sammeln, Preise mehrerer Shops mit Datum festhalten, den
besten belegten Preis sehen und erst kaufen, wenn er stimmt. Ersetzt Merkzettel, Wunschlisten, Lesezeichenordner und
die Excel-Liste. Läuft als kleiner Container im Heimnetz (Portainer), ohne Cloud.

## Kurzanleitung

1. **Notieren.** Oben in der Liste Titel oder Adresse eintragen. Mit Adresse entsteht der Titel aus dem Link.
   Neues landet im **Eingang** unter *Zu prüfen*.
2. **Einlesen.** Unter *Einlesen* geht auf einmal: eingefügter Text mit Adressen, CSV oder Excel (.xlsx), exportierte
   Browser-Lesezeichen (Ordner werden Kategorien) und das Lesezeichen **„Seite lesen“**. Vor dem Übernehmen zeigt eine
   Vorschau je Zeile, was passiert: neu, nur neuer Preis, schon vorhanden, doppelt oder fehlerhaft.
   Die Herkunft (etwa der Dateiname) steht danach an jedem neuen Vorhaben, und die Liste lässt sich danach filtern.
3. **Sichten.** Unter *Zu prüfen* steht alles, was eine Entscheidung braucht: der Eingang, fällige Wiedervorlagen,
   Vorschläge des Abrufs und Vorhaben, die du lange nicht angesehen hast (Frist dort einstellbar, Standard 30 Tage).
4. **Preise.** Die Kaufzentrale ruft die Links offener Vorhaben etwa einmal am Tag selbst ab (siehe unten). Von Hand
   geht es in den Einzelheiten: Preis, Versand, Datum und Zustand je Shop; ✎ berichtigt einen Preis. Je Shop zählt der
   jüngste Preis. Gebrauchtes und B-Ware zählen nur, wenn es keinen Neupreis gibt.
   Die Links „Suchen bei“ öffnen Geizhals, Idealo, Amazon, mydealz und Google Shopping mit dem Titel und, wenn bekannt,
   mit der EAN.
5. **Zielpreis erreicht.** Der **Preiswecker** meldet sich oben in der Liste, unter *Zu prüfen* und im Titel des
   Browser-Tabs, bis du ihn mit *Gesehen* abhakst. Danach erst wieder, wenn der Preis noch weiter fällt oder zwischendurch
   über dem Ziel lag. Eine offene Seite lädt dafür alle zehn Minuten nach. Er meldet sich nicht bei veralteten Preisen
   und nicht, solange der Versand unbekannt ist.
6. **Planen.** Ein **Kaufmonat** sagt, wann du kaufen willst; die Liste lässt sich danach sortieren und gruppieren. Ist er
   vorbei, steht das Vorhaben unter *Zu prüfen*. Der **Schätzpreis** zählt in der Summe, solange kein Preis da ist.
7. **Alternativen.** Kommen mehrere Produkte oder Varianten infrage, bekommt jede in den Einzelheiten eigene Links und
   Preise. Das Vorhaben zählt einmal, mit dem besten Preis aller Alternativen. Ohne den Haken *zählt* ist eine Alternative
   ausgeschieden: ihre Preise bleiben sichtbar im Verlauf, zählen aber nicht und werden nicht mehr abgerufen.
8. **Kaufen.** Unter *Käufe* Menge, bezahlten Gesamtbetrag und Cashback eintragen, auch in mehreren Käufen. Die Liste zeigt,
   wie viel noch fehlt, und die Summe rechnet nur damit. Ist die ganze Menge gekauft, wandert das Vorhaben ins Archiv.
   Der Status *Gekauft* schließt es sofort ab; gibt es noch keinen Kauf, entsteht einer ohne Betrag.

Vorhaben können neben der Kategorie mehrere **Tags** tragen (etwa „Umzug“). Die Liste filtert nach Tag, Kategorie,
Priorität, Herkunft und *Ziel erreicht*. Der Knopf **Filter** klappt die Auswahl zu und zählt, was gerade wirkt; jeder
aktive Filter lässt sich einzeln entfernen. Nach jeder Änderung und jedem Löschen steht einige Sekunden **Rückgängig** im
Hinweis.

### Automatischer Abruf

Jeder Link eines offenen Vorhabens wird etwa alle 24 Stunden abgerufen, eine Seite nach der anderen. Mehrere Leser
schauen auf die Seite: Produktdaten (JSON-LD), Microdata, Meta-Angaben und zuletzt das Seitenmuster. Ein Preis wird
nur dann eingetragen, wenn die Seite ihn eindeutig nennt. Sonst erscheint ein **Vorschlag**, den du in den
Einzelheiten übernimmst oder verwirfst. Ein übernommener Vorschlag merkt sich den Leser, der ihn fand; der gilt dann
für diesen Link. Automatische Preise tragen ein ⟳, höchstens einer je Link und Tag.

- Streichpreise, UVP und Mitgliederpreise zählen nicht. Weicht ein Preis um mehr als das Dreifache vom letzten ab,
  wird er ein Vorschlag.
- Meldet die Seite „nicht lieferbar“ (schema.org), zählt der Shop nicht als bester Preis.
- Bei **Geizhals** und **Idealo** (Seiten einzelner Artikel) zählt das günstigste Neuware-Angebot inklusive Versand, mit dem Namen des
  Händlers. Bei Geizhals gilt der Versand für die günstigste Zahlungsart ohne Vorkasse-Rabatt; Angaben wie „ab 2,99 €“
  gelten als unbekannt. Idealo zeigt auf der Seite nur die ersten rund 20 Angebote; weiter hinten wird nicht gesucht. Die
  gelesenen Angebote stehen aufklappbar beim Link. Seiten mit mehreren Varianten ergeben höchstens einen Vorschlag.
- Bei anderen Vergleichsseiten wird der „ab“-Preis eingetragen, der Versand bleibt unbekannt.
- Nennt ein Shop den Versand nicht, hilft eine **Versandregel** (*Einstellungen → Automatischer Abruf*, ✎): Pauschale und
  „frei ab“. Sie gilt auch für „Seite lesen“ und gleich für den jüngsten automatischen Preis; solche Beträge tragen ein *.
  Die Angabe der Seite geht immer vor.
- Findet der Abruf eine EAN, steht sie am Vorhaben; zwei Vorhaben mit derselben EAN bekommen einen Hinweis.

Schonend und ehrlich: Die Kaufzentrale meldet sich als `Kaufzentrale/<Version> (privater Preisvergleich, selbst
gehostet)`. Zwischen zwei Abrufen beim selben Shop liegen mindestens 20 Sekunden. Antwortet ein Shop mit 403, 429 oder
einer Prüfseite (Captcha, Browserprüfung), ruht er 24 Stunden (länger, wenn er per Retry-After darum bittet), auch für
Abrufe von Hand. Nach 3, 6 und 12 Fehlern in Folge pausiert er 1, 6 und 24 Stunden. Sperren werden nie umgangen; für
solche Shops (oft Amazon) bleibt das Lesezeichen. Abgerufen wird nur das öffentliche Internet, nie Adressen im
Heimnetz, auch nicht über Weiterleitungen.

Unter *Einstellungen → Automatischer Abruf* stehen je Shop Status, letzter Erfolg, letzter Versuch und Grund. Ein
Shop lässt sich dort ganz abschalten. Die **Trefferquote** sagt, wie viele Abrufe und Tests der letzten 30 Tage einen
eindeutigen Preis brachten. Der **Verbindungstest** ruft bis zu 20 Adressen nacheinander ab, mit dem üblichen Abstand je Shop,
und zeigt, was jeder Leser findet, ohne einen Preis zu speichern. *Protokoll kopieren* fasst Trefferquoten und die letzten
Tests als Text zusammen: mit den getesteten Adressen, ohne Vorhaben und ohne Angaben zum eigenen Server. In den Einzelheiten holt *Jetzt abrufen* die Links eines Vorhabens nach vorn.

| Variable | Wirkung |
|---|---|
| `ABRUF=aus` | kein automatischer Abruf |
| `ABRUF_STUNDEN` | Abstand zwischen zwei Abrufen eines Links, Standard 24 |
| `ABRUF_ABSTAND` | Sekunden zwischen zwei Abrufen beim selben Shop, Standard 20, mindestens 5 |

### Benachrichtigungen aufs Handy

Die Kaufzentrale kann erreichte Zielpreise, Preisstürze, eine Wochenübersicht und Störungen über einen eigenen **ntfy**-Server melden. Alles bleibt im
Heimnetz; unterwegs kommt das Handy per VPN heran. Einrichten: [docs/benachrichtigungen.md](docs/benachrichtigungen.md),
danach *Einstellungen → Benachrichtigungen*. Anfangs ist die Funktion aus, Gäste bekommen keine Nachrichten.

### Lesezeichen „Seite lesen“

Das Lesezeichen läuft im eigenen Browser auf der Shopseite und schickt, was es dort findet, an die Kaufzentrale.
Es hilft bei Shops, die den Abruf durch den Server ablehnen, und bei Wunschlisten. Erkannt werden:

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
| Bester Preis (★, Gold) | jüngster Preis je Shop, davon der günstigste mit bekanntem Versand, nur Neuware |
| ≈ | Versand unbekannt, der Gesamtpreis ist unsicher |
| Veraltet (violett) | Preis älter als 30 Tage |
| Vorschlag (violett) | vom Abruf gefunden, aber nicht eindeutig; übernehmen oder verwerfen |
| ⟳ | automatisch abgerufener Preis |
| Bei Aufnahme | bester Preis am ersten Tag, für den es einen Preis gibt |
| Tief der letzten 90 Tage | niedrigster erfasster Preis in dieser Zeit, nach den Regeln des besten Preises |
| Verlaufslinie | bester Preis im Lauf der Zeit; ein Preis gilt, bis im selben Shop ein neuer erfasst ist |
| Alternative | ein Produkt, das für das Vorhaben infrage kommt |
| Kosten | bezahlter Betrag abzüglich Cashback |
| Zielpreis | ab diesem Gesamtpreis inklusive Versand würdest du kaufen |
| Wiedervorlage | Tag, an dem das Vorhaben als fällig erscheint |

Alle Farben und Zeichen stehen auch in der Oberfläche unter **?** in der Kopfzeile, die Neuigkeiten hinter der Versionsnummer. Regeln für Farben, Tabellen und Tooltips:
[docs/oberflaeche.md](docs/oberflaeche.md).

## Betrieb

Portainer: *Stacks → Add stack* und den Inhalt von [docker-compose.yml](docker-compose.yml) einfügen. Danach unter
`http://<server>:8791` aufrufen. Das Image entsteht bei jedem Push auf `main` (GitHub Actions) und liegt unter
`ghcr.io/greenkeeperx/kaufzentrale`; Watchtower holt neue Versionen.

Ob das Programm arbeitet, prüft Docker jede Minute über `/healthz`; Portainer zeigt „healthy“ oder „unhealthy“. Was dabei zählt und die
gemeinsamen Regeln für Port und Stack stehen in [docs/betrieb.md](docs/betrieb.md).

Lokal ohne Docker (Python 3.11 oder neuer, keine Pakete nötig):

    DATA_DIR=./data python3 -m app.server

Tests:

    python3 -m unittest tests.test_all

### Anmeldung, Adresse und Zugriff

Ein Passwort ist nicht nötig. Wer ein **freigeschaltetes Gerät** benutzt, ist der Betreiber, alle anderen sind Gäste.

- **Erstes Gerät:** Im Protokoll des Containers steht eine Zeile „Startcode …“. Den Code gibst du auf der Seite ein. Er gilt einmal und ist nach
  jedem Neustart neu. Ohne ihn kommt niemand hinein, auch nicht der erste Besucher. Mit der [gemeinsamen Geräteliste](#ein-gerät-alle-tools) brauchst
  du ihn nicht: Dann bestätigst du das Gerät in einem anderen Tool.
- **Weitere Geräte:** *Einstellungen → Anmeldung → Weiteres Gerät freischalten* zeigt einen QR-Code und einen Code (zehn Minuten, einmal).
- **Gerät verloren:** dort *Entfernen*. Ist gar keines mehr freigeschaltet, den Container neu starten und den neuen Startcode nehmen.
- Freigeschaltet ist der Browser, nicht das ganze Gerät. Jeder Besuch verlängert um ein Jahr.

**Passwort, freiwillig:** An derselben Stelle lässt sich eines festlegen (mindestens 8 Zeichen), etwa um dich an einem fremden Gerät kurz anzumelden.
Damit bleibt ein Browser 30 Tage nach der letzten Nutzung angemeldet. Nach 5 Fehlversuchen von einer Adresse wartet die Anmeldung erst eine Minute,
dann jeweils doppelt so lang. Gespeichert ist nur ein scrypt-Hash. Entfernen geht an jedem freigeschalteten Gerät.

Ohne HTTPS gehen Kennungen und Passwort im Heimnetz unverschlüsselt über die Leitung. HTTPS liefert ein Reverse-Proxy davor.

### Gast-Modus und Konten

Wer die Seite an einem nicht freigeschalteten Gerät öffnet, ist Gast und sieht nichts von deinen Vorhaben, Preisen und Einstellungen. Ein Gast kann
ein **eigenes Konto** anfangen: eine leere, eigene Kaufzentrale mit eigenen Einstellungen, eigener Sicherung und eigenem Export.
Das Konto hängt am Browser (ein Jahr nach dem letzten Besuch), nicht an einem Passwort. Weitere Geräte kommen mit einem Code
dazu, zum Abtippen oder als QR-Code; er gilt einmal und 24 Stunden.

- Der Gast-Modus ist **an**, sobald das erste Gerät freigeschaltet ist. Unter *Einstellungen → Gast-Modus* lässt er sich ausschalten;
  vorhandene Konten ruhen dann, ihre Daten bleiben.
- Dort stehen auch die Konten mit Name, Zahl der Vorhaben, letztem Besuch und Größe, ohne Inhalt. Du kannst sie umbenennen,
  einen Code für ein weiteres Gerät holen, löschen (14 Tage lang zurückholbar), selbst anlegen und die Zahl der Plätze
  festlegen (Standard 10). Mit Zugriff auf den Server lassen sich die Dateien der Konten natürlich lesen.
- Ein Konto fasst 10 MB. Ein leeres, von einem Gast angefangenes Konto verfällt nach einem Tag ohne Besuch.
- **Preisabruf:** Der Server ruft auch die Links der Gäste ab, höchstens 100 je Konto und erst nach deinen. Abstände und
  Ruhezeiten je Shop gelten gemeinsam; schaltest du einen Shop ab, gilt das für alle. Verbindungstest und Protokoll hast nur du.
- Das Auge in der Kopfzeile zeigt dir die Seite wie einem Gast.

Mit `ANMELDUNG=aus` gibt es keinen Gast-Modus: Dann sieht und ändert jeder alles.

### Ein Gerät, alle Tools

Die Regeln dazu und die Unterschiede zwischen den Tools stehen in [docs/zugang.md](docs/zugang.md).

Freiwillig: Die Kaufzentrale kann die gemeinsame Geräteliste von Pokédex, eShopKompass und VR-Navigator mitbenutzen. Ein dort
freigeschaltetes Gerät ist es dann auch hier. Hänge die Liste also nur ein, wenn dort nur deine eigenen Geräte stehen.

1. Das Volume `geraete` gibt es schon, wenn die anderen Tools es nutzen. Sonst einmal anlegen (Portainer: Volumes, Add volume).
2. Im Stack zwei Stellen ergänzen:

```yaml
    volumes:
      - kaufzentrale-daten:/data
      - geraete:/geraete      # neu

volumes:
  kaufzentrale-daten:
  geraete:                    # neu
    external: true
```

3. Unter derselben IP-Adresse wie ein anderes Tool bist du gleich angemeldet. Unter einem eigenen Namen klickst du einmal auf „Dieses Gerät
   freischalten“, dann auf „In einem anderen Tool schon freigeschaltet“ und bestätigst dort.

- Freischalten und Entfernen gilt überall, egal in welchem Tool.
- Fehlt der Ordner nach einem Neustart, gilt die letzte Kopie der Liste. Ist die Liste beschädigt, ist gesperrt, bis du ein Gerät mit dem Startcode
  freischaltest.
- Der Gast-Modus der Kaufzentrale lässt sich auch in den anderen Tools schalten. Der Hinweis dort, jedes Gerät dürfe danach alles ändern, trifft
  hier nicht zu: „Aus“ heißt, dass ohne Anmeldung niemand etwas sieht.
- Wer ein Passwort festgelegt hat, kann die Geräte für die Kaufzentrale abschalten und nur noch das Passwort zulassen.

### HTTPS mit Nginx Proxy Manager

Ein Zertifikat, dem jedes Gerät ohne Installation vertraut, gibt es von Let's Encrypt über die DNS-Prüfung. Dafür muss
kein Port nach außen offen sein:

1. Eine Domain, deren DNS sich per API ändern lässt, etwa kostenlos bei DuckDNS (`name.duckdns.org`) oder eine eigene
   bei einem Anbieter, den NPM kennt.
2. In NPM unter *SSL Certificates → Add SSL Certificate → Let's Encrypt* `*.name.duckdns.org` eintragen, *Use a DNS
   Challenge* wählen und den API-Schlüssel angeben. Das Zertifikat gilt für alle Dienste darunter; NPM verlängert es.
3. Im Router oder lokalen DNS `kauf.name.duckdns.org` auf die Adresse des Heimservers zeigen lassen.
4. In NPM einen *Proxy Host* anlegen: Domain `kauf.name.duckdns.org`, Ziel `http`, Host `kaufzentrale` (gleiches
   Docker-Netz) oder die Adresse des Servers, Port `8791`. Unter *SSL* das Zertifikat wählen, *Force SSL* und *HSTS*
   einschalten. NPM reicht `Host`, `X-Forwarded-Proto` und `X-Forwarded-For` selbst weiter.
5. In der Kaufzentrale `ALLOWED_HOSTS: "kauf.name.duckdns.org"` setzen und `TRUSTED_PROXY` auf die Adresse oder das
   Docker-Netz von NPM (siehe unten). Wenn NPM im selben Docker-Netz läuft, kann der Port 8791 in der Compose-Datei
   entfallen; dann geht jeder Zugriff über HTTPS.

Ohne `TRUSTED_PROXY` kommen hinter dem Proxy alle Anmeldungen von dessen Adresse. Das ist sicher, aber nach 5
Fehlversuchen wartet dann jedes Gerät. Mit `TRUSTED_PROXY` (Adressen oder Netze mit Komma, z. B. `172.18.0.0/16`) zählt
die Adresse aus `X-Forwarded-For`, und zwar nur, wenn die Anfrage wirklich von dort kommt.

### Beispiel für Nginx ohne Proxy Manager

    server {
        listen 443 ssl;
        http2 on;
        server_name kauf.name.duckdns.org;
        ssl_certificate     /pfad/fullchain.pem;
        ssl_certificate_key /pfad/privkey.pem;
        add_header Strict-Transport-Security "max-age=31536000" always;
        client_max_body_size 10m;                 # große Tabellen beim Einlesen (bis 7,5 MB)

        location / {
            proxy_pass http://kaufzentrale:8791;
            proxy_set_header Host $http_host;     # mit Port, sonst passt Origin nicht zum Host
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }
    }
    server {
        listen 80;
        server_name kauf.name.duckdns.org;
        return 301 https://$host$request_uri;
    }

Passwort vergessen: an einem freigeschalteten Gerät entfernen und neu festlegen. Gibt es keines, eines mit dem Startcode freischalten; sind Geräte
abgeschaltet, vorher einmal mit `ANMELDUNG_ZURUECKSETZEN=1` starten, das löscht das Passwort. Die Daten bleiben erhalten. Wer die Anmeldung schon im Reverse-Proxy regelt, kann die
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

Jedes Konto eines Gasts hat einen eigenen Ordner `konten/<Kennung>/` mit eigener Datenbank und den letzten 5 Sicherungen.
Sie stecken nicht in deiner Sicherungsdatei: Wer alles mitnehmen will, sichert den ganzen Ordner `/data`.

Die Karte *Status* unter *Einstellungen* sagt, ob alles läuft: letzte Sicherung, letzter Abruf, Speicherplatz.

Wiederherstellen: unter *Einstellungen → Sicherung* neben der gewünschten Datei. Der jetzige Stand wird vorher gesichert.
Zurückgesetzt werden Vorhaben, Links, Preise und Käufe; Passwort, angemeldete Geräte, Konten der Gäste, Benachrichtigungen und Ruhezeiten der Shops bleiben. Eine
beschädigte Datei wird abgelehnt, ohne etwas zu ändern.

Eine heruntergeladene Sicherung einspielen (etwa auf einem neuen Server): die Datei in den Ordner `backups/` im Volume
legen, dann in den Einstellungen wiederherstellen.

Eine Sicherung im selben Volume schützt nicht vor dem Verlust des Servers: ab und zu herunterladen.

## Aufbau

- `app/server.py`: Webserver und JSON-Schnittstelle (nur Standardbibliothek)
- `app/konten.py`: Gast-Modus und Konten der Gäste
- `app/geraeteliste.py`: freigeschaltete Geräte; `app/zugang.py` und `app/anmelden.html` sind der Baustein der Schwesterprojekte, unverändert,
  `app/store.py` liest und schreibt seine Dateien
- `app/betrieb.py`: Statuskarte der Einstellungen
- `app/melden.py`: was gemeldet wird; `app/ntfy.py`: der Versand, unabhängig von der Kaufzentrale
- `app/static/js/meldeform.js`: Formular der Karte „Benachrichtigungen“, gemeinsamer Baustein der Schwesterprojekte
- `app/vorhaben.py`: Vorhaben, Links, Preise und die Preisbewertung
- `app/rueckgaengig.py`: letzte Änderungen zurücknehmen
- `app/importe.py`: Einlesen (Text, CSV, xlsx, Lesezeichen, Seite lesen) mit Vorschau
- `app/lesen.py`: Preis, Versand, Lieferbarkeit und EAN aus einer Produktseite lesen und entscheiden, ob er eindeutig ist
- `app/abruf.py`: Warteschlange, schonender Abruf, Ruhezeiten, Quellenstatus, Verbindungstest
- `tests/seiten/`: erfundene Beispielseiten für die Leser
- `app/geld.py`, `app/links.py`: Beträge in Cent, Adressen säubern (Tracking weg, Amazon auf `/dp/ASIN`)
- `app/db.py`: SQLite, Aufbau, Sicherungen
- `app/static/`: Oberfläche ohne Build-Schritt
