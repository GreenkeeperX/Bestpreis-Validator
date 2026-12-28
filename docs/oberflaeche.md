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
