"use strict";
/* Einstellungen: Benachrichtigungen über einen eigenen ntfy-Server. Was gemeldet wird, steht in app/melden.py, der Aufbau der Karte in
   js/meldeform.js (Baustein aller Schwesterprojekte) */
const MELDEN_ARTEN = [["Preise", [["ziel", "Zielpreis erreicht: wieder erst, wenn der Preis um weitere 5 % fällt oder mehr als 3 % über dem Ziel lag"],
    ["sturz", "Preissturz ohne Zielpreis: mindestens 15 % und 5 € unter dem üblichen Preis und der tiefste seit 90 Tagen"],
    ["woche", "Wochenübersicht, samstags ab 9 Uhr: was unter „Zu prüfen“ wartet, nur wenn etwas dazugekommen ist"]]],
  ["Störungen", [["sicherung", "Sicherung: seit drei Tagen keine neue"], ["speicher", "Speicher: weniger als 1 GB frei"],
    ["abruf", "Preisabruf: seit zwei Tagen keiner, obwohl Links fällig sind"], ["shop", "Shop: liefert seit einer Woche keine Preise mehr, davor schon"]]]];
function meldenKarte(m) {
  const [art, text] = Meldeform.marke(m);
  return karte("melden", "Benachrichtigungen", marke(art || "still", text), Meldeform.html(m, {was: "Zielpreise, Preisstürze und Störungen",
    hilfe: "https://github.com/GreenkeeperX/Bestpreis-Validator/blob/main/docs/benachrichtigungen.md", kanal: "kaufzentrale", fuer: "die Kaufzentrale", von: "der Kaufzentrale",
    arten: MELDEN_ARTEN, mehr: [["inhalt", "Bei Zielpreis und Preissturz Produkt und Preis nennen, sonst nur die Anzahl"]], zeit: seit,
    fuss: "Zielpreis und Preissturz kommen tagsüber spätestens eine halbe Stunde nach dem Abruf, mehrere zusammen. Von Hand eingetragene Preise melden sich nicht."}));
}

async function meldenAbschicken(form, test) {
  const r = await Meldeform.senden(form, test, api);
  if (!r) return;
  hinweis(r.text, r.fehler ? "err" : "ok", r.fehler ? 7000 : 3500);
  einstellungenZeichnen();
}
