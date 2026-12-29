# Zugang: Gast-Modus und freigeschaltete Geräte

Gemeinsame Regeln für alle Tools auf demselben Server, wie [betrieb.md](betrieb.md). Welche Geräte freigeschaltet sind, steht nur in den
Einstellungen der Tools, nie in einem Repository.

## Wer ist wer?

| | erkannt an | darf |
|---|---|---|
| Betreiber | freigeschaltetes Gerät; in der Kaufzentrale auf Wunsch auch ein Passwort | alles |
| Gast mit eigenem Stand | Cookie des Browsers | nur im eigenen Stand ändern |
| Gast | alle anderen | je Tool verschieden, siehe unten |

- Freigeschaltet werden nur eigene Geräte. **Ein Gerät, das in einem Tool freigeschaltet ist, ist es in allen mit gemeinsamer Geräteliste.**
- Freigeschaltet ist ein Browser, nicht das Gerät als Ganzes und nicht das Netz. Jeder Besuch verlängert um ein Jahr, höchstens 20 Geräte.
- Was Gäste nicht sehen dürfen, schickt der Server ihnen gar nicht erst. Knöpfe auszublenden reicht nicht.
- Jeder Weg unter `/api/` ist als frei, eigen oder nur für den Betreiber eingeordnet. Was nicht eingeordnet ist, ist gesperrt; ein Test prüft das.
- Das Auge in der Kopfzeile zeigt dem Betreiber die Seite wie einem Gast.

## Was die Tools unterscheidet

| Tool | Gast sieht | Gast führt selbst | Gast-Modus aus heißt |
|---|---|---|---|
| Pokédex | alles außer Protokollen und Einstellungen | eigenen Pokédex als Konto auf dem Server | jeder darf alles ändern |
| eShopKompass | die Auswahl des Betreibers, ohne Konten, Käufe und Guthaben | eigene Auswahl, nur im Browser | jeder darf alles ändern |
| VR-Navigator | Wunschlisten, Preise und Sammlung, ohne Kaufdaten und Konten | nichts | jeder darf alles ändern |
| Kaufzentrale | **nichts vom Betreiber** | eigene Kaufzentrale als Konto auf dem Server | **ohne Anmeldung sieht niemand etwas** |

Die Kaufzentrale ist strenger, weil dort Käufe, Beträge und Wünsche stehen: Ohne freigeschaltetes Gerät sieht dort niemand etwas vom Betreiber, auch
nicht bei der Einrichtung. Ein Passwort ist seit 0.9.0 freiwillig. Der Hinweis in den
anderen Tools, nach dem Ausschalten dürfe dort jedes Gerät alles ändern, gilt für die Kaufzentrale nicht.

## Gemeinsame Geräteliste

- In jedem Stack ist dasselbe externe Volume `geraete` unter `/geraete` eingehängt. Darin liegen `geraete.json` (Geräte, nur Prüfsummen der
  Kennungen), `karten.json` (kurzlebige Codes) und `ntfy.json` ([Zugang zu ntfy](benachrichtigungen.md#ein-zugang-für-alle-tools)).
- Alle Tools nutzen denselben Baustein: `app/zugang.py`, `app/anmelden.html` und `tests/gemeinsame_geraete.py`. Er bleibt überall gleich; wer ihn
  ändert, erhöht den Stand im Kopf der Datei und zieht die anderen nach. Eigenes gehört in eine eigene Datei (hier `app/geraeteliste.py`).
- An und Aus des Gast-Modus gilt je Tool, geschaltet von jedem Tool aus.

| Fall | Was gilt |
|---|---|
| Volume fehlt nach einem Neustart | die letzte Kopie der Liste |
| Liste beschädigt | gesperrt, hinein mit dem Startcode |
| Volume verschwindet im Betrieb | in der Kaufzentrale ist bis zum Neustart kein Gerät freigeschaltet |

## Handgriffe

| Was | Wie |
|---|---|
| Neues Gerät freischalten | *Einstellungen → Gast-Modus → Weiteres Gerät freischalten* (in der Kaufzentrale unter *Anmeldung*), am neuen Gerät QR-Code öffnen oder Code eingeben |
| Trotzdem „Gast“ unter einer neuen Adresse | auf „Gast“ (in der Kaufzentrale „Dieses Gerät freischalten“), dann „In einem anderen Tool schon freigeschaltet“ anklicken und dort bestätigen; jeder Name und jede IP-Adresse zählt im Browser für sich |
| Gerät verkauft oder verloren | in der Liste *Entfernen*, gilt überall. In der Kaufzentrale zusätzlich „Alle Anmeldungen mit Passwort beenden“, falls dort ein Passwort benutzt wurde |
| Kein Gerät mehr freigeschaltet | einen der Container neu starten und den Startcode aus seinem Protokoll eingeben |
| Passwort der Kaufzentrale vergessen | an einem freigeschalteten Gerät entfernen, sonst siehe [README](../README.md) |

## Grenzen

Der Schutz gilt im Heimnetz gegen Versehen und Neugier. Ohne HTTPS gehen Kennungen und Passwort unverschlüsselt durchs Netz. Keines der Tools
gehört offen ins Internet; unterwegs geht der Weg über das VPN.

## Prüfliste für ein neues Tool

- [ ] Baustein unverändert übernommen, `/geraete` im Dockerfile angelegt, Weg `/anmelden` vorhanden
- [ ] entschieden und hier eingetragen: was ein Gast sieht, was er selbst führt, was „aus“ heißt
- [ ] jeder Weg unter `/api/` eingeordnet, mit Test
- [ ] geprüft, dass ein Gast nichts Privates geschickt bekommt, auch nicht versteckt in einer Antwort
