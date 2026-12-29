# Oberfläche: Regeln

## Farben

Jede Farbe hat genau eine Bedeutung. Wer eine neue Stelle einfärbt, nimmt die passende Klasse und keine neue Farbe.

| Klasse | Farbe | Bedeutung |
|---|---|---|
| `.best` | Gold | belegter bester Preis (jüngster je Shop, günstigster mit bekanntem Versand, nur Neuware); sonst nirgends |
| `.deal` | Blau | günstiger als bei der Aufnahme |
| `.goal-ok` | Grün | Ziel erreicht, etwas ist in Ordnung |
| `.over` | Rot | über dem Ziel, teurer als bei der Aufnahme, Fehler |
| `.old` | Violett | prüfen: veralteter Preis, Eingang, fällige Wiedervorlage, vergangener Kaufmonat, lange nicht angesehen |
| `.unk` | Grau | unbekannt oder nicht vorhanden |

Gold gibt es nie für einen Preis mit unbekanntem Versand (dann „≈“), einen veralteten Preis, Gebrauchtes oder B-Ware.

Das dunkle Blaugrau der Kopfleiste (`--kopf`) ist Rahmen und keine Signalfarbe; es steht nur dort und am aktiven Reiter.

## Verlaufslinie

Eine Reihe, deshalb neutrale Tinte und keine Legende; nur die gestrichelte Ziellinie ist grün. Stufen statt Schrägen, weil
ein Preis gilt, bis der nächste kommt. Die Werte stehen als Tabelle im „Verlauf“. Ohne Änderung gibt es keine Linie.

## Tabellen

- Die Liste ist die Hauptansicht. Spalten sortieren per Klick oder Enter, `aria-sort` zeigt die Richtung.
- Unbekannte Werte stehen beim Sortieren immer zuletzt, egal in welche Richtung.
- Bei gleichem Wert entscheidet der Titel, dann die Nummer: die Reihenfolge springt nicht.
- Filter, Sortierung und zugeklappte Gruppen merkt sich der Browser je Ansicht.

## Kopfzeile, Einstellungen und Filter

Wie in den Schwesterprojekten:
- Kopfzeile: Version (öffnet „Was ist neu?“, hervorgehoben bis gelesen), Auge, „Gast“ oder Name des Kontos, „?“ (Farben und
  Zeichen), hell und dunkel; überall 10 px Abstand.
- Einstellungen: Status, Automatischer Abruf, Sicherung, Benachrichtigungen, Anmeldung, Gast-Modus. Jede Karte nennt auch zugeklappt ihren Zustand als
  Marke: `.badge` mit `ok` (grün), `warn` (violett), `bad` (rot) oder `still` (grau). Der Browser merkt sich, was offen ist.
- Benachrichtigungen: Aufbau, Maße und Absenden stehen in `js/meldeform.js`, gleich in allen Schwesterprojekten, nicht in `style.css`. Vier Felder in
  einer Reihe, bei wenig Platz zwei und zwei, am Handy untereinander; „Was gemeldet wird“ 15 px, Haken 14 px, Feldnamen und Hinweise 13 px.
- Der Knopf „Filter“ zählt aktive Filter; sie bleiben auch zugeklappt als Marke sichtbar. Am Handy ist er anfangs zu.
- Symbole für alle auf und alle zu sind grau, wenn sie nichts ändern würden.
- Ein Kästchen schaltet nur beim Klick auf das Kästchen oder seinen Text um: Die Beschriftung ist so breit wie ihr Text (`.mf-haken` in `js/meldeform.js`). Knöpfe stehen
  nie in einem `label`, sonst löst auch die Fläche darüber aus (`.knopf`).
- Schriftgrößen: 23, 17, 15, 14, 13, 12, 11 und 9 px, keine Zwischenstufen.

## Tooltips und Hover-Karten

- `data-tip="…"` an einem Element zeigt einen kurzen Hinweis: mit der Maus nach 250 ms, mit der Tastatur beim Fokus,
  auf dem Telefon beim Antippen. Esc oder Scrollen schließt.
- `data-hc="<id>"` an einem Vorhaben zeigt nach 350 ms eine Karte mit allen aktuellen Preisen, Ziel, Tief und Notiz.
- Jede Zahl, die nicht für sich spricht, bekommt einen Tooltip mit ihrer Herkunft (Shop, Datum, Versand).

## Hinweise und Rückgängig

- Jede Aktion, die Daten ändert oder löscht, gibt vom Server eine Marke (`zurueck`) zurück; `hinweis(…, marke)` zeigt
  dann 12 Sekunden lang „Rückgängig“.
- Zurückgenommen wird nur, was die Aktion geändert hat und was seitdem niemand anders geändert hat.

## Texte

Deutsch, kurz, ohne Fachwörter. Fehler sagen, was zu tun ist („Datum liegt in der Zukunft“).
