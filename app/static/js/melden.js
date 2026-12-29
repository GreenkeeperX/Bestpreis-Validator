"use strict";
/* Einstellungen: Benachrichtigungen über einen eigenen ntfy-Server. Was gemeldet wird, steht in app/melden.py */
function meldenKarte(m) {
  const l = m.letzte, kaputt = l && l.fehler;
  const haken = (k, text) => `<label class="wide haken"><input type="checkbox" name="${k}"${m[k] ? " checked" : ""}> ${text}</label>`;
  return karte("melden", "Benachrichtigungen", `${m.an ? (kaputt ? marke("bad", "kommen nicht an") : marke("ok", "an")) : marke("still", "aus")} aufs Handy, über deinen ntfy-Server`, `
    <p class="hint">Die Nachrichten gehen nur an die Adresse, die hier steht. Wie du ntfy und das Handy einrichtest, steht in der
      <a href="https://github.com/GreenkeeperX/Bestpreis-Validator/blob/main/docs/benachrichtigungen.md" target="_blank" rel="noopener noreferrer">Anleitung</a>.</p>
    <form data-form="melden" class="form">
      <label class="wide haken"><input type="checkbox" name="an"${m.an ? " checked" : ""}> <b>Benachrichtigungen einschalten</b></label>
      <label>Adresse von ntfy<input name="server" value="${esc(m.server)}" placeholder="https://ntfy.beispiel.de" inputmode="url" autocapitalize="none" spellcheck="false"></label>
      <label>Kanal<input name="kanal" value="${esc(m.kanal || "kaufzentrale")}" maxlength="64" autocapitalize="none" spellcheck="false"></label>
      <label>Token<input name="token" type="password" autocomplete="off" placeholder="${m.token ? "gespeichert, zum Ändern neu eintragen" : "tk_…"}"></label>
      ${m.gemeinsam ? haken("eigen", `Eigene Adresse und eigenes Token nur für die Kaufzentrale <span class="muted">${m.eigen ? "Ohne Haken gilt der gemeinsame Zugang aller Tools" : "Ohne Haken liegen beide bei der gemeinsamen Geräteliste, für alle Tools"}</span>`) : ""}
      <label>Adresse der Kaufzentrale<input name="adresse" value="${esc(m.adresse || location.origin)}" inputmode="url" autocapitalize="none" spellcheck="false" data-tip="Öffnet sich, wenn du eine Nachricht antippst"></label>
      <div class="wide form1 arten" role="group" aria-label="Was gemeldet wird"><b>Was gemeldet wird</b>
      ${haken("ziel", "Zielpreis erreicht: wieder erst, wenn der Preis um weitere 5 % fällt oder mehr als 3 % über dem Ziel lag")}
      ${haken("sturz", "Preissturz ohne Zielpreis: mindestens 15 % und 5 € unter dem üblichen Preis und der tiefste seit 90 Tagen")}
      ${haken("woche", "Wochenübersicht, samstags ab 9 Uhr: was unter „Zu prüfen“ wartet, nur wenn etwas dazugekommen ist")}
      ${haken("sicherung", "Sicherung: seit drei Tagen keine neue")}
      ${haken("speicher", "Speicher: weniger als 1 GB frei")}
      ${haken("abruf", "Preisabruf: seit zwei Tagen keiner, obwohl Links fällig sind")}
      ${haken("shop", "Shop: liefert seit einer Woche keine Preise mehr, davor schon")}</div>
      ${haken("inhalt", "Bei Zielpreis und Preissturz Produkt und Preis nennen, sonst nur die Anzahl")}
      ${haken("nacht", "Nachts still, 22 bis 8 Uhr; was ansteht, kommt am Morgen")}
      <div class="wide row"><button class="primary">Speichern</button><button data-test="1">Speichern und Testnachricht senden</button>
        ${m.token ? `<button type="button" class="link hint" data-act="tokenweg"${m.gemeinsam && !m.eigen ? ` data-alle="1"` : ""}>Token löschen</button>` : ""}</div>
    </form>
    ${l ? `<p class="hint">Zuletzt ${esc(seit(l.am))}: „${esc(l.titel)}“ ${kaputt ? `<span class="over">nicht angekommen. ${esc(l.fehler)}</span>` : `<span class="goal-ok">an ntfy übergeben</span>`}</p>` : ""}
    <p class="hint">Zielpreis und Preissturz kommen tagsüber spätestens eine halbe Stunde nach dem Abruf, mehrere zusammen. Von Hand eingetragene Preise melden sich nicht.</p>`);
}

async function meldenAbschicken(form, test) {
  const f = form.elements, body = {};
  for (const k of ["an", "ziel", "sturz", "woche", "sicherung", "speicher", "abruf", "shop", "inhalt", "nacht"]) body[k] = f.namedItem(k).checked;
  if (f.namedItem("eigen")) body.eigen = f.namedItem("eigen").checked;
  for (const k of ["server", "kanal", "token", "adresse"]) body[k] = f.namedItem(k).value.trim();
  const knoepfe = $$("button", form);
  knoepfe.forEach((b) => { b.disabled = true; });
  try {
    await api("/api/melden/einstellen", body);
    if (test) await api("/api/melden/test", {});
    hinweis(test ? "Testnachricht an ntfy übergeben" : "Gespeichert");
  } catch (e) { fehler("Benachrichtigungen")(e); if (!test) { knoepfe.forEach((b) => { b.disabled = false; }); return; } }
  einstellungenZeichnen();
}
