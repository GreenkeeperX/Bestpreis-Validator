# Zielbetrieb auf Zielsystem

Stand 28.11.2026. Verbindliche Zielumgebung: ressourcenbegrenzte x86-64-Zielhardware, Docker/Portainer auf Zielsystem; eigenständiger Dienst neben den übrigen Tools. Kein Pflichtabo, keine zusätzliche Datenbank, lokale SQLite-Dateien und später optional lokaler Bildcache. Host-OS, Docker-/Portainer-Version, freier RAM/Platte, UID-/GID-Strategie und vorhandener Reverse Proxy sind noch nicht praktisch erhoben.

## 29.1a: abgeschotteter Container-Prototyp

Dockerfile und compose.yaml sind **nur für eine isolierte synthetische Testinstallation**, keine LAN-/VPN-Freigabe. Die Anwendung bindet unverändert an 127.0.0.1 im Container. Keine veröffentlichten Ports, network_mode: none (auch keine Anbieterabrufe), kein Host-Netzwerk, kein Docker-Socket. UID/GID 10001, Root-FS read-only, keine Capabilities, no-new-privileges, begrenztes /tmp, vorläufig 384 MiB und 64 Prozesse/Threads. Das sind Testgrenzen, keine Messwerte. Startet nur explizit (restart: no); Neustartautomatik folgt nach Betriebsabnahme. Python 3.12 Slim Debian Bookworm, noch kein digest-gepinntes Release-Image.

Lokaler Test mit Docker Compose v2 aus ausgechecktem Repository:

```sh
docker compose up --build -d --wait
docker compose ps
docker compose exec -T bestpreis python -c "import http.client; c=http.client.HTTPConnection('127.0.0.1',8788); c.request('GET','/healthz'); print(c.getresponse().status)"
docker compose down
```

/healthz prüft ausschließlich HTTP-Liveness nach normaler Startup-Schemaprüfung, keine aktuelle Datenbank-, Sicherungs- oder Quellenprüfung. Zugriff nur per exec im Container, noch keine Browser-URL von außen. In Portainer später Grundlage eines Git-Stacks (Build-Kontext muss vorhanden sein); Image-Bereitstellung und konkrete Portainer-Version separat prüfen. Nicht als produktiven Stack verwenden.

Das benannte Volume bpv_data enthält DB, Sidecars, GUI-Sicherungen und Migrationskopien; bleibt bei Recreate und normalem down erhalten. Kein down --volumes auf persönlichen Beständen. Frisches Volume aus /data (0700, UID 10001), DB 0600. Falsche Rechte bestehender Volumes nicht automatisch korrigieren. Keine Originaldaten einspielen. Sicherung im selben Volume ersetzt keine externe Kopie. CI verwendet nur eigenes Wegwerfvolume. Build-Kontext per Positivliste begrenzt.

## Abnahme für Zielsystem

Verbindliche Aufgaben in ROADMAP.md (29/30). Authentifizierung, HTTPS/vertrauenswürdiger Proxy, exakte Host-Allowlist, Schutz gegen direkte Proxy-Umgehung, CSRF/Session-Abnahme und getrennte Browser-/Netztests vor Veröffentlichung. Kein einfaches Aufweiten des bestehenden Binds. LAN/VPN statt Internetfreigabe; Proxy/Portainer-Konfiguration und Ports erst anhand vorhandener Infrastruktur entscheiden. Anbieter-Netzwerkzugriff erst begrenzt bewusst aktivieren.

Vorläufige Zielwerte im Parallelbetrieb: Leerlauf-RAM <100 MB, normale Bedienung <150 MB, regulärer Abgleich <300 MB ohne Browser; Leerlauf-CPU nahe null, Startseite <2 s, typische Filter <500 ms. Max. 1–2 reguläre Quellenabrufe, max. ein Headless-Browser bei Bedarf. Nicht zugesichert oder bereits gemessen. Container-RSS/cgroup, CPU, Speicherplatz und Antwortzeiten auf Zielhardware separat messen. Vor Updates versionierte Images, externe validierte Sicherung, Migration/Rollback mit Datenbankkompatibilität; kein automatisches Downgrade migrierter Dateien. Monatlicher Restore-Test und kompakter Einstellungsstatus.

29.1a Container-CI 46175741132 erfolgreich: Build, Healthcheck, nicht privilegierter Benutzer, Rechte, fehlende Netzwerk-/Portfreigabe, synthetischer POST und Persistenz nach Recreate bestätigt. Kein Nachweis auf Zielsystem.

## 29.1b.1: versioniertes Offline-Testimage

29.1b.1: Basisimage-Digest aus erfolgreichem Containerlog 141089132848 festgeschrieben; OCI-Revisionslabel, commitbezogener Tag, image-only Compose ohne Build/Pull, Paritätsprüfung der beiden Compose-Konfigurationen. CI exportiert getestetes linux/amd64-Image als gzip-Tar, SHA256-Prüfsummen, Image-ID/Metadaten, Betriebssystem-/Python-Paketinventar (kein vollständiges standardisiertes SBOM), prüft Wiederimport und Start ohne Build/Pull mit erhaltenem synthetischem Volume. Nur Push/manueller Workflow speichert Artefakt 14 Tage; kein Registry-Push, Release, Produktivstack oder automatische Installation. Digest fixiert Basis, keine Garantie byteidentischer Builds; Sicherheitsupdate-/SBOM- und Image-Distributionsentscheidung offen. CI ausstehend.

Aus dem erfolgreichen **Push**-Workflow das Artefakt bpv-offline-amd64-COMMIT herunterladen und in einem separaten lokalen Ordner entpacken. Erst SHA256SUMS prüfen, dann exakt dieses Testimage laden (keine Originaldaten). Beispiel:

```sh
sha256sum -c SHA256SUMS
docker load -i bestpreis-image.tar.gz
# Exakten Tag aus metadata.json übernehmen, keinen beliebigen/latest-Tag.
export BPV_IMAGE=bestpreis-validator:sha-VOLLSTAENDIGER_COMMIT
# compose.image.yaml aus demselben Commit verwenden.
docker compose -f compose.image.yaml up --no-build --pull never -d --wait
```

Portainer Standalone-Stack: compose.image.yaml verwenden, BPV_IMAGE als Stack-Umgebungsvariable auf den zuvor geladenen Tag setzen. Nur isoliertes Testvolume und keine Browserfreigabe; Portainer-Verhalten noch nicht tatsächlich geprüft. Image-Archiv und Prüfsummen aus demselben vertrauenswürdigen CI-Lauf beziehen; Prüfsumme ist keine Signatur. Artefakte laufen nach 14 Tagen ab; für späteres Rollback vorher bewusst archivieren, noch keine automatische Verteilung. Keine Installation oder Änderung auf Zielsystem durch diesen Workflow. Basisimage regelmäßig auf Sicherheitsupdates prüfen, neuen Digest absichtlich übernehmen und CI wiederholen. Vollständiges SBOM/Signatur und ggf. Registry-Verteilung separat entscheiden.

29.1b.1 Push-Container-CI 46181916727 / Job 141093170577 erfolgreich, Log geprüft. Compose-Parität, Build mit festem Basisdigest, Isolation, Rechte, HTTP, Recreate, Export und Prüfsummen, Reload mit gleicher Image-ID, Start ohne Build/Pull und erhaltener synthetischer Datensatz bestätigt. Artefakt 15277308370, 45002570 Bytes, Ablauf 12.12.2026 19:35:29 UTC: https://github.com/GreenkeeperX/Bestpreis-Validator/actions/runs/46181916727/artifacts/15277308370 (Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd). Kein Registry-Push und keine Installation auf Zielsystem; Portainer- und Netzwerkabnahme offen. Offline-CI beim Dokumentieren noch laufend.

Referenzstand 62afc5c: PR-CI 46182036026 erfolgreich (Jobs 141093533277/141093533559, je 307 Python + 5 Node, 624 Ausführungen); PR-Container 46182036014 erfolgreich (Job 141093533457, Compose-Parität/Export/Reload/Persistenz); alle drei Joblogs geprüft. PR-Container baut den synthetischen Merge-Commit 319baffe58eef0985ced5416f11ed48dccb63f22; herunterladbares Push-Artefakt bleibt separat am Image-Commit 46deb073eca5fc68f4e25b26f04f13acdaa80bdd. Kein Release, main unverändert.

## 29.2a/b – optionaler externer Sicherungspfad (Offline-Prototyp)
Der bisherige /data-Mount und die beiden Basis-Compose-Dateien bleiben unverändert. Optionales compose.backup.yaml ergänzt ausschließlich einen expliziten Bind-Mount nach /backup; kein automatisches Anlegen des Host-Verzeichnisses. Betreiber muss getrennte Mount-Quelle, vertrauenswürdige Vorfahren, lokale Dateisystemsemantik (SQLite, flock, Hardlinks, fsync), Besitzer UID 10001 und Modus 0700 vorab sicherstellen. Keine automatische Änderung bestehender Rechte oder Verschiebung von Daten. Gleiches physisches Medium ist kein unabhängiges Disaster-Recovery-Ziel; Bind-Aliase sind nicht vollständig per Pfadprüfung erkennbar.

Mit gesetztem BPV_EXTERNAL_BACKUP_DIR (nur lokale Betreiberkonfiguration, nicht Git) beispielsweise im isolierten Teststack:

```sh
docker compose -f compose.yaml -f compose.backup.yaml config --quiet
docker compose -f compose.yaml -f compose.backup.yaml up -d
docker compose -f compose.yaml -f compose.backup.yaml exec -T bestpreis python tools/external_backups.py --db /data/bestpreis.sqlite --backup-dir /backup
```

Alternativ Basis compose.image.yaml und exaktes BPV_IMAGE. CLI nur für lokale Betreiber, kein HTTP-Endpunkt und kein Scheduler. Wiederverwendete Snapshot-/Inspect-Grenzen 128 MiB, 30 s (kooperativ, keine harte OS-I/O-Frist), maximal 30 verwaltete Namen, exklusiver Zielordner-Lock, kein Überschreiben, keine automatische Löschung; freier Speicher wird grob vorgeprüft, echte Schreibfehler bleiben maßgeblich. Bei unterbrochenen temporären Snapshotnamen wird abgebrochen; Betreiber prüft diese privat. Restore mit vorhandenem Snapshot-Verfahren nur in eine neue Datei, nie in die aktive DB. Container-Test mit getrennten Mounts/Recreate und reale Abnahme offen (29.2c).

## 29.2c – isolierte Container-Prüfung
Erweiterter CI-Smoke: beide Compose-Basen mit optionalem Override vergleichen, fehlende Konfiguration und fehlendes Host-Verzeichnis ablehnen, reale Mount-Typen und Isolation prüfen, unsichere Zielrechte ohne Pfadoffenlegung ablehnen. Externe Sicherung via CLI, danach aktiven Bestand per HTTP ändern und Container neu erstellen. Wiederherstellung in separatem Container ohne aktives Datenvolume, mit read-only Sicherungsmount und separatem Restore-Mount; logischer Digest, Rechte, Überschreibschutz und unveränderter Snapshot-Hash. Nur synthetische CI-Daten, temporäre Bind-Verzeichnisse und benanntes Wegwerfvolume; keine persönlichen Sicherungen in Artefakten. CI-Ergebnis noch offen. Getrennte Mounts auf einem CI-Datenträger simulieren keine physische Ausfallsicherheit.

29.2a–c: Commit f28144b, PR-Container 46189581806 (Job 141117080489) und PR-Offline 46189581805 erfolgreich; alle drei Joblogs geprüft. Externe Sicherung, unabhängiger Restore, Hash- und Digestvergleich, Fehlerfälle und Recreate bestätigt. Realer Sicherungsdatenträger und Betreiberrechte bleiben offen.

## 29.3a – HTTP-Grenzprüfung (noch isoliert)
Loopback-Bindung und bestehende Host-Allowlist unverändert. Zentraler Guard vor allen GET-/POST-Routen; origin-form Anfrageziel, keine mehrdeutigen Framing-/Inhaltstypheader, keine Transfer-Encoding-/Expect-Anfragen, GET ohne Body, keine impliziten Forwarded-Header. POST: Origin und Referer, sofern vorhanden, exakt an die lokale Host-Origin binden; Fetch-Metadata same-origin/none, weiterhin bestehender CSRF-Token. Native lokale Clients ohne Browser-Metadaten weiterhin möglich. Kein Ersatz für Authentifizierung, individuelle Sitzungen, TLS oder realen Proxy-Vertrag. Kein Netzwerkzugriff aktiviert; CI offen.

## 29.3b – optionaler lokaler Anmeldeprototyp
Nur Loopback, bestehender Container bleibt abgeschottet. Explizit mit --auth-file aktivierbar; fehlende/unsichere konfigurierte Datei führt zum Startabbruch. Datei außerhalb Git, Docker-Buildkontext und Datenpaketen halten, über `python tools/web_auth.py init PFAD_ZUR_PRIVATEN_DATEI` interaktiv erzeugen; Verzeichnis muss vertrauenswürdig sein. PBKDF2-HMAC-SHA256, 600000 Iterationen, zufälliges 128-Bit-Salz, Modus 0600, exklusives Anlegen; kein Klartextpasswort in Parametern oder Protokollen. Kein Standardpasswort. Maximal zwei aktive Sitzungen, acht Anmeldechallenges, fünf Prüfversuche pro 60 Sekunden global (auch erfolgreiche), eine gleichzeitige Passwortprüfung. 30 Minuten Inaktivität, 12 Stunden absolute Laufzeit, Challenge zehn Minuten, Logout mit CSRF; Neustart verwirft alle Sitzungen. Host-only HttpOnly SameSite=Strict Cookie, Rotation nach Anmeldung; Secure erst im verpflichtenden HTTPS-Vertrag 29.3c. Kein Netzwerkbetrieb mit diesem HTTP-Prototyp. In-Memory Paket-/Organisationsvorschauen pro Sitzung, persistente Importjournale bleiben gemeinsamer Eigentümerbestand; deren Bestätigungs-/Sichtbarkeitsvertrag separat prüfen. Ablauf/Logout sperrt nachfolgende Anfragen, nicht bereits zugelassene laufende Aktionen. Keine Mehrbenutzer-/Rollenfunktion, keine Passwortänderung im Browser. Reale Browser-, Proxy-, Ressourcen- und Containerabnahme offen.

**Passwortwechsel (R45.2, offline):** `python tools/web_auth.py rotate PFAD_ZUR_PRIVATEN_DATEI` fragt interaktiv aktuelles und neues Passwort ab (nur TTY, kein Echo). Ablauf im Container: 1. Anwendungscontainer vollständig stoppen (`docker compose stop`, bei laufenden Aktionen bis zu stop_grace_period). 2. Einmaligen Wartungscontainer mit demselben Image, Benutzer 10001 und **beschreibbarem** Auth-Verzeichnis starten, z. B. `docker compose run --rm -it -v AUTH_VERZEICHNIS:/auth bestpreis python tools/web_auth.py rotate /auth/verifier.json`. 3. Anwendung neu starten; alle Sitzungen und das alte Passwort sind danach ungültig. Läuft noch ein Serverprozess mit diesem Verzeichnis, verweigert die Wartung den Wechsel (Verzeichnissperre); umgekehrt startet kein Server während einer Wartung. Die Sperre schützt nur kooperierende Programmversionen; ältere Versionen vorher beenden. Keine Live-Rotation, kein Hot Reload. Nach erzwungenem Ende kann eine verwaiste Socket-Datei den Neustart blockieren (R51), dann nach Prüfung manuell entfernen.

29.3a/b: Offline-CI 46190786004 (321 Python + 5 Node je Matrixlauf) und Container 46190786055 erfolgreich, drei PR-Joblogs geprüft; Push-CI und Benchmark ebenfalls erfolgreich. Reale Abnahme offen.

## 29.3c.1 – authentifizierungspflichtiger TLS-Loopback-Modus
Optional --tls-cert und --tls-key gemeinsam mit --auth-file. Kein Fallback auf ungeschützten Betrieb bei unvollständiger TLS-Konfiguration. Private Schlüsseldatei muss Betreiber-Eigentum, 0600 und Einzeldatei ohne Symlink sein. TLS mindestens 1.2, Zertifikatskette und Namensprüfung durch Client. Keine selbstsignierten Produktionszertifikate automatisch erzeugen, keine privaten Schlüssel in Git oder Buildkontext. Handshake in begrenztem Verbindungsthread, Socket-Timeout 10 s (keine harte Gesamtfrist), kein Klartext-503 bei erschöpften TLS-Verbindungen. Cookie im TLS-Modus __Host-BPVSession, Secure/HttpOnly/SameSite=Strict/Path=/, getrennt von HTTP-Prototyp. Origin/Referer müssen zur HTTPS-Host-Origin passen, Forwarded-Header weiterhin abgelehnt. Nur Loopback, bestehende Compose-Stacks unverändert; noch kein Proxy, keine externe Host-Allowlist, keine Ports. Synthetische Tests mit temporärem Zertifikat; CI offen. Zertifikatserneuerung, Proxy-Vertrag, Healthcheck und reale Browser-/Ressourcenprüfung bleiben offen.

29.3c.1: Commit bc44cd9, PR-Offline 46191822304 (324 Python + 5 Node je Matrixlauf), PR-Container 46191822299, Push-Offline/Container/Benchmark erfolgreich. Drei PR-Joblogs geprüft.

## 29.3c.2a – privater Proxy-Backendtransport
Optional --proxy-socket und --public-origin gemeinsam mit --auth-file; direkte TLS-Optionen dabei unzulässig. Kein TCP-Listener der Anwendung, HTTP nur über Unix-Domain-Socket. Absoluter kanonischer Socketpfad in bestehendem Verzeichnis 0700 des Anwendungsbenutzers; Socket 0600, kein automatisches Entfernen fremder oder verwaister Dateien; beim regulären Schließen nur eigenen Socket entfernen. Betreiber muss vertrauenswürdige Vorfahren und exklusiven Zugriff kontrollieren. Proxy benötigt Zugriff als derselbe dedizierte Benutzer; kein Root, kein allgemeiner Socket-Mount. Ein expliziter kanonischer HTTPS-Origin (kleingeschriebener ASCII-DNS-Name bzw. IPv4, optional Port ungleich 443) bestimmt Host-Allowlist und POST-Origin-/Referer-Prüfung; Secure- und __Host-Cookies auch auf lokalem IPC, Forwarded/X-Forwarded-* weiterhin abgelehnt. Proxy MUSS HTTPS terminieren, Host unverändert erhalten, Forwarded-Header entfernen, sichere Framing-/Größen-/Zeitlimits und keine privaten Requestlogs gewährleisten. Nicht ohne vertrauenswürdigen TLS-Proxy einsetzen. Bestehende Offline-Compose-Dateien unverändert; noch keine konkrete Proxy-Instanz, Zertifikatsbereitstellung oder End-to-End-Abnahme. Socket-Datei ist keine Grenze gegen Prozesse desselben Benutzers. CI offen.

## 29.3c.2b – isolierter nginx-Teststack
Separates compose.proxy-test.yaml (nicht mit Standardstack kombinieren), eigenes Wegwerf-Datenvolume. Beide Container nicht privilegiert, UID 10001, read-only Root, keine Capabilities, network_mode none, keine Hostports. Backend besitzt nur Daten-, Verifier- und Socketmount; nginx nur Konfiguration, TLS und read-only Socketmount. nginx lauscht ausschließlich auf seinem eigenen Loopback 8443; TLS 1.2/1.3, kein Klartextlistener. Explizite Requestheader-Allowlist, ursprünglicher Host und Origin zum Backend; Forwarded-Header werden nicht weitergegeben. Proxy begrenzt Header, Body (4210688 Bytes, größter erlaubter Paketupload plus Formularrahmen), Verbindungen (8 pro IP) und I/O-Zeit; Backendgrenzen bleiben maßgeblich. Keine Requestlogs oder automatische Retry-Schreibzugriffe; Antwortstreaming. Proxy 96 MiB und 64 MiB tmpfs, Backend bisher 384 MiB; reale Messung offen. CI nutzt temporäre Zertifikate und zufälliges Testpasswort, testet TLS über einen Wegwerfclient im Proxy-Netznamespace ohne Hostport; keine Zertifikate/Passwörter als Artefakte. nginx:stable-alpine wird ausschließlich in CI zur Testimage-Auswahl aufgelöst; der konkrete Digest wird für den Test verwendet, noch kein dauerhaft gepinnter Produktionsdigest. Reale Host-/VPN-Bindung, sichere Zertifikatsbereitstellung/Erneuerung, Browser- und Ressourcenabnahme offen. Socket-Verzeichnis und private Konfiguration nur lokal; keine produktive Installation. CI offen.

29.3c.2b: PR-Proxy 46192708755 / Job 141126926215 und Push-Proxy 46192704405 erfolgreich; PR-Container 46192708836 erfolgreich. Isolierte E2E-Prüfung bestätigt, keine produktive Freigabe. Offline-Push-Test sporadisch fehlgeschlagen, lokale Fixture-Korrektur separat (R50, TESTBERICHT.md). Reale Browser-/LAN-/VPN-/Ressourcenabnahme, gepinnter Produktionsdigest und Zertifikatserneuerung offen.
