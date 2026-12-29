# Benachrichtigungen einrichten

Die Kaufzentrale schickt Nachrichten an einen eigenen [ntfy](https://ntfy.sh)-Server. Das Handy holt sie dort mit der ntfy-App ab. Es ist kein
Port nach außen nötig; unterwegs geht der Weg über dein VPN. Ein ntfy-Server reicht für mehrere Tools, jedes bekommt einen eigenen Kanal.

## 1. ntfy starten

In Portainer unter *Stacks → Add stack* einfügen und `NTFY_BASE_URL` anpassen:

```yaml
services:
  ntfy:
    image: binwiederhier/ntfy:latest
    container_name: ntfy
    command: serve
    restart: unless-stopped
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    tmpfs:
      - /tmp
    ports:
      - "8795:8795"
    environment:
      # Genau die Adresse, die auch das Handy benutzt
      NTFY_BASE_URL: "http://<server>:8795"
      NTFY_LISTEN_HTTP: ":8795"
      NTFY_CACHE_FILE: /var/lib/ntfy/cache.db
      # So lange wartet eine Nachricht, bis das Handy wieder verbunden ist (7 Tage)
      NTFY_CACHE_DURATION: "168h"
      NTFY_AUTH_FILE: /var/lib/ntfy/auth.db
      NTFY_AUTH_DEFAULT_ACCESS: deny-all
      NTFY_ENABLE_LOGIN: "true"
      # Nur hinter Nginx Proxy Manager:
      # NTFY_BEHIND_PROXY: "true"
      # Nur für das iPhone, siehe unten:
      # NTFY_UPSTREAM_BASE_URL: "https://ntfy.sh"
    # Im Stack, weil das fremde Image keinen mitbringt
    healthcheck:
      test: ["CMD-SHELL", "wget -q -T 4 -O - http://127.0.0.1:8795/v1/health | grep -q true"]
      interval: 60s
      timeout: 5s
      start_period: 30s
    volumes:
      - ntfy-daten:/var/lib/ntfy
    labels:
      - "com.centurylinklabs.watchtower.enable=true"

volumes:
  ntfy-daten:
```

Mit eigenem Namen, etwa `ntfy.home.arpa`:

- **AdGuard Home** (oder ein anderer lokaler DNS): *Filter → DNS-Umschreibungen*, den Namen auf die Adresse des Servers mit Nginx Proxy Manager.
- **Nginx Proxy Manager:** neuer *Proxy Host* mit dem Namen, Ziel `http`, Adresse des Servers, Port `8795`, *Websockets Support* an, Zertifikat wie
  bei den anderen Tools.
- **Stack:** `NTFY_BASE_URL` auf genau diese Adresse setzen (`http://` oder `https://`) und `NTFY_BEHIND_PROXY` einschalten.

Ohne HTTPS gehen Passwort und Nachrichten im Heimnetz unverschlüsselt über die Leitung.

## 2. Zugänge anlegen

In Portainer den Container `ntfy` öffnen, *Console → Connect* (`/bin/sh`), dann:

```sh
ntfy user add handy                   # fragt nach einem Passwort
ntfy access handy '*' read-only       # das Handy darf nur lesen
ntfy user add tools                   # fragt nach einem Passwort
ntfy access tools '*' write-only      # die Tools dürfen nur senden
ntfy token add tools                  # zeigt das Token (tk_…) für die Kaufzentrale
```

## 3. Handy

Die ntfy-App installieren. In den Einstellungen der App den eigenen Server als Standard eintragen und den Zugang `handy` hinterlegen. Dann den
Kanal `kaufzentrale` abonnieren.

- **Android:** Mit eigenem Server hält die App eine Verbindung offen und braucht keinen fremden Dienst. Die Akku-Optimierung für ntfy
  abschalten, sonst kommen Nachrichten verspätet.
- **iPhone:** Apple lässt keine dauerhafte Verbindung zu. Mit `NTFY_UPSTREAM_BASE_URL` schickt dein Server für jede Nachricht einen Anstoß über
  ntfy.sh und Apple, ohne den Inhalt; den holt das iPhone dann bei dir ab. Ohne diese Zeile kann es Stunden dauern.

## 4. Unterwegs: VPN nur für das Heimnetz

Damit das Handy den Server auch unterwegs erreicht, bleibt das VPN an, leitet aber nur Adressen im Heimnetz um. In der WireGuard-App im Tunnel unter
*Peer → Erlaubte IPs* statt `0.0.0.0/0` nur das eigene Heimnetz eintragen (etwa `<Heimnetz>/24`) und, falls du den Server über einen Namen
aufrufst, dafür sorgen, dass das Handy diesen Namen auflösen kann.

- **Android:** *Einstellungen → VPN → WireGuard → Durchgehend aktives VPN*. „Verbindungen ohne VPN blockieren“ bleibt aus. Es kann immer nur
  ein VPN aktiv sein.
- **iPhone:** im Tunnel *Bei Bedarf* für Mobilfunk und WLAN einschalten und das eigene WLAN ausnehmen.

Ohne Verbindung geht nichts verloren: Die Nachricht wartet bis zu 7 Tage auf dem Server.

## Ein Zugang für alle Tools

Ist die [gemeinsame Geräteliste](zugang.md) eingehängt, liegen Adresse und Token dort in `ntfy.json`. Du trägst sie einmal ein, und jedes Tool,
das diese Ablage kennt, benutzt sie. Die Kaufzentrale kann es seit 0.9.1.

- **Je Tool bleiben:** ein und aus, Kanal, Auswahl der Nachrichten und die Adresse zum Antippen.
- **Ausnahme:** Mit dem Haken „Eigene Adresse und eigenes Token“ nimmt ein Tool seinen eigenen Zugang. Er ist von selbst gesetzt, wenn beim
  ersten Abgleich schon ein anderer Zugang eingetragen war.
- **Fehlt der Ordner,** gilt die letzte Kopie im Datenordner des Tools.
- **Schreiben darf nur der Betreiber** an einem freigeschalteten Gerät (in der Kaufzentrale auch mit Passwort), auch wenn der Gast-Modus eines
  Tools aus ist. Sonst könnte jeder im Heimnetz die Nachrichten aller Tools umleiten. Eine neue Adresse verlangt auch das Token neu.

Für ein weiteres Tool: `app/ntfy.py` unverändert übernehmen (`zugang_lesen`, `zugang_schreiben`), Vorbild ist `beim_start` und `einstellen` in
`app/melden.py`. Das Formular der Karte in den Einstellungen ist `app/static/js/meldeform.js`, ebenfalls unverändert; die Optionen stehen im Kopf der Datei.

## 5. Kaufzentrale

Unter *Einstellungen → Benachrichtigungen* Adresse (am besten direkt `http://<server>:8795`, dann hängt das Senden nicht am Proxy), Kanal und Token eintragen, einschalten und *Speichern und Testnachricht senden* drücken. Läuft
ntfy im selben Docker-Netz, geht als Adresse auch `http://ntfy:8795`.

| Nachricht | Wann |
|---|---|
| Zielpreis erreicht | bester Preis inklusive Versand höchstens so hoch wie das Ziel, nur Preise des automatischen Abrufs. Dasselbe Vorhaben erst wieder, wenn der Preis um weitere 5 % fällt oder zwischendurch mehr als 3 % über dem Ziel lag. Höchstens alle 30 Minuten, mehrere Treffer zusammen |
| Preissturz | nur Vorhaben ohne Zielpreis: mindestens 15 % und 5 € unter dem üblichen Preis (dem mittleren der letzten 30 Tage) und der tiefste seit 90 Tagen. Erst, wenn der Shop seit drei Wochen bekannt ist. Dasselbe Vorhaben erst nach 30 Tagen wieder oder wenn der Preis um weitere 5 % fällt |
| Wochenübersicht | samstags ab 9 Uhr, wenn unter *Zu prüfen* seit der letzten Übersicht etwas dazugekommen ist. Neues im Eingang zählt erst nach 7 Tagen |
| Sicherung | die letzte ist älter als drei Tage |
| Speicher | weniger als 1 GB frei; wieder in Ordnung ab 2 GB. Teilen sich mehrere Tools die Platte, reicht der Haken in einem davon |
| Preisabruf | seit zwei Tagen keiner, obwohl Links fällig sind und der Shop nicht ruht |
| Shop | lieferte in den letzten 30 Tagen Preise, seit 7 Tagen aber keinen mehr, bei mindestens drei Versuchen |

Jede Störung kommt einmal und erst wieder, wenn sie zwischendurch behoben war. Jede Art lässt sich einzeln abschalten. Nachts von 22 bis 8 Uhr bleibt es still, abschaltbar. Kommt eine Nachricht nicht an, steht der Grund in den Einstellungen, und die nächste Runde versucht
es wieder. Das Token liegt in der Datenbank und damit auch in deinen Sicherungen; es darf nur senden, nicht lesen.
