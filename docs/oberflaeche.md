# Oberfläche: Regeln

## Farben

Jede Farbe hat genau eine Bedeutung. Wer eine neue Stelle einfärbt, nimmt die passende Klasse und keine neue Farbe.

| Klasse | Farbe | Bedeutung |
|---|---|---|
| `.best` | Gold | belegter bester Preis (jüngster je Shop, günstigster mit bekanntem Versand); sonst nirgends |
| `.goal-ok` | Grün | Ziel erreicht, etwas ist in Ordnung |
| `.over` | Rot | über dem Ziel, Fehler |
| `.old` | Violett | prüfen: veralteter Preis, Eingang, fällige Wiedervorlage |
| `.unk` | Grau | unbekannt oder nicht vorhanden |

Gold gibt es nie für einen Preis mit unbekanntem Versand (dann „≈“) oder einen veralteten Preis.

Das dunkle Blaugrau der Kopfleiste (`--kopf`) ist Rahmen und keine Signalfarbe; es steht nur dort und am aktiven Reiter.

## Tabellen

- Die Liste ist die Hauptansicht. Spalten sortieren per Klick oder Enter, `aria-sort` zeigt die Richtung.
- Unbekannte Werte stehen beim Sortieren immer zuletzt, egal in welche Richtung.
- Bei gleichem Wert entscheidet der Titel, dann die Nummer: die Reihenfolge springt nicht.
- Filter, Sortierung und zugeklappte Gruppen merkt sich der Browser je Ansicht.

## Tooltips und Hover-Karten

- `data-tip="…"` an einem Element zeigt einen kurzen Hinweis: mit der Maus nach 250 ms, mit der Tastatur beim Fokus,
  auf dem Telefon beim Antippen. Esc oder Scrollen schließt.
- `data-hc="<id>"` an einem Vorhaben zeigt nach 350 ms eine Karte mit allen aktuellen Preisen, Ziel, Tief und Notiz.
- Jede Zahl, die nicht für sich spricht, bekommt einen Tooltip mit ihrer Herkunft (Shop, Datum, Versand).

## Texte

Deutsch, kurz, ohne Fachwörter. Fehler sagen, was zu tun ist („Datum liegt in der Zukunft“).
