# Betrieb im Container: gemeinsame Regeln

Gedacht für alle Tools, die auf demselben Server laufen (Pokédex, eShopKompass, VR-Navigator, Kaufzentrale und künftige). Die Kaufzentrale setzt
die Regeln seit 0.8.2 vollständig um und dient als Vorlage. Gast-Modus und freigeschaltete Geräte: [zugang.md](zugang.md).

## Healthcheck

Er beantwortet nur eine Frage: **Arbeitet das Programm in diesem Container noch?** Alles andere gehört auf die Statuskarte.

1. **Er steht im Image, nicht im Stack.** So gilt er überall gleich und ändert sich mit dem Programm. Der Stack braucht keinen `healthcheck`.

   ```dockerfile
   HEALTHCHECK --interval=60s --timeout=5s --start-period=30s --retries=3 \
       CMD wget -q -T 4 -O /dev/null "http://127.0.0.1:${PORT}/healthz" || exit 1
   ```

   Der Port kommt immer aus `PORT`. Ohne `wget` im Image fragt die Laufzeit des Tools selbst, mit denselben Zeiten.
2. **Der Weg heißt `/healthz`.** Er antwortet mit 200 oder 503 und JSON: `{"ok": true, "why": "", "version": "1.2.3"}`. `why` nennt den Grund in einem
   kurzen Satz.
3. **Er prüft drei Dinge:** Der Server antwortet, der Datenordner ist beschreibbar, und die Dienste im Hintergrund laufen (etwa Abruf und Sicherung).
4. **Er ist billig und verrät nichts.** Keine Anmeldung, kein Netz, keine großen Dateien, keine Pfade, Namen oder Daten.
5. **Was ein Neustart nicht behebt, macht ihn nicht rot:** ein gesperrter Shop, eine Quelle ohne Antwort, wenig Speicherplatz, eine alte
   Sicherung, ein Preisabruf, der trotz laufendem Dienst nichts holt.

| Wo | Frage | Beispiele |
|---|---|---|
| `/healthz`, in Portainer „healthy“ oder „unhealthy“ | Arbeitet das Programm? | Dienst abgestürzt, Datenordner nicht beschreibbar |
| *Einstellungen → Status* | Läuft alles, wie es soll? | letzte Sicherung, letzter Abruf, Speicherplatz |
| Benachrichtigung über ntfy ([benachrichtigungen.md](benachrichtigungen.md)) | Muss ich etwas tun? | Abruf steht seit zwei Tagen, Speicher fast voll |

**Docker startet einen Container nicht neu, nur weil er „unhealthy“ ist.** `restart: unless-stopped` greift erst, wenn das Programm endet. Die Anzeige
ist also ein Hinweis: Den Grund nennt `http://<server>:<port>/healthz`, Einzelheiten stehen im Protokoll des Containers. Danach neu starten.

## Port

- Jedes Tool hat eine eigene Nummer. Sie ist im Image voreingestellt (`PORT`) und im Stack links und rechts gleich, etwa `"8791:8791"`.
- Ein neues Tool nimmt die nächste freie Nummer. Vergeben sind: 8787 eShopKompass, 8788 VR-Navigator, 8789 Pokédex, 8790 ein weiteres Tool,
  8791 Kaufzentrale, 8795 ntfy.
- Wer die Nummer eines laufenden Tools ändert, ändert den Stack gleichzeitig: Watchtower holt das neue Image von selbst, und mit der alten
  Portzeile ist die Seite dann nicht erreichbar.

## Stack

- Härtung: `read_only`, `cap_drop: ALL`, `no-new-privileges`, `/tmp` als `tmpfs`, im Image Benutzer 10001.
- Daten in einem benannten Volume unter `/data`; die gemeinsame Geräteliste als externes Volume `geraete` unter `/geraete`.
- `restart: unless-stopped` und das Label für Watchtower.
- `environment` nur für Abweichungen. Was für alle gilt, ist im Image voreingestellt.

## Prüfliste für ein Tool

- [ ] `HEALTHCHECK` im Dockerfile mit den Zeiten von oben und `${PORT}`, keiner im Stack
- [ ] `/healthz` mit `ok`, `why` und `version`, 503 bei einem Fehler
- [ ] Datenordner und alle Dienste im Hintergrund geprüft, mit Tests für jeden Fall
- [ ] Portzeile links und rechts gleich
- [ ] Zugang nach [zugang.md](zugang.md)
