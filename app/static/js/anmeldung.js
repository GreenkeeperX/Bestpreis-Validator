"use strict";
/* Anmeldung: Passwort festlegen (beim ersten Aufruf), anmelden, Passwort ändern, abmelden */
async function anmeldungZeichnen(st) {
  S.stand = null;
  S.byId = new Map();
  schliessen();
  $("#nav").innerHTML = "";
  $("#meta").textContent = "";
  if (!st) {
    try { st = await api("/api/anmeldung"); } catch (e) { st = {eingerichtet: true}; }
  }
  const neu = !st.eingerichtet;
  $("#main").innerHTML = `
    <div class="card login">
      <h3 style="margin-top:0">${neu ? "Passwort festlegen" : "Anmelden"}</h3>
      ${neu ? `<p class="hint">Beim ersten Aufruf legst du das Passwort fest. Danach fragt jedes neue Gerät danach; angemeldet bleibt es 30 Tage.</p>` : ""}
      <form data-form="${neu ? "einrichten" : "anmelden"}" class="form1">
        <label>Passwort<input name="passwort" type="password" required minlength="${neu ? 8 : 1}" autocomplete="${neu ? "new-password" : "current-password"}" autofocus></label>
        ${neu ? `<label>Noch einmal<input name="wdh" type="password" required minlength="8" autocomplete="new-password"></label>` : ""}
        <button class="primary">${neu ? "Festlegen und anmelden" : "Anmelden"}</button>
        <p class="banner err" data-anm-fehler hidden></p>
      </form>
      ${neu ? "" : `<details class="grp"><summary class="hint">Passwort vergessen?</summary><p class="hint">Container stoppen, die Umgebungsvariable <code>ANMELDUNG_ZURUECKSETZEN=1</code> setzen und starten. Dann hier ein neues Passwort festlegen und die Variable wieder entfernen. Deine Daten bleiben erhalten.</p></details>`}
    </div>`;
  const f = $("#main input[name=passwort]");
  if (f) f.focus();
}

async function anmeldungAbschicken(form) {
  const art = form.dataset.form;
  const box = $("[data-anm-fehler]", form);
  const zeige = (t) => { if (box) { box.textContent = t; box.hidden = false; } else hinweis(t, "err", 7000); };
  const v = Object.fromEntries(new FormData(form));
  if ((art === "einrichten" && v.passwort !== v.wdh) || (art === "pwneu" && v.neu !== v.wdh)) return zeige("Die beiden Eingaben stimmen nicht überein");
  const btn = $("button", form);
  btn.disabled = true;
  try {
    if (art === "einrichten") await api("/api/anmeldung/einrichten", {passwort: v.passwort});
    else if (art === "anmelden") await api("/api/anmeldung", {passwort: v.passwort});
    else {
      await api("/api/anmeldung/aendern", {alt: v.alt, neu: v.neu});
      form.reset();
      hinweis("Passwort geändert; andere Geräte sind abgemeldet");
      return;
    }
    await laden();
    route();
  } catch (e) {
    if (!e.anmeldung) zeige(e.message);
  } finally {
    btn.disabled = false;
  }
}

function anmeldungKarte() {
  return `<details class="card grp" data-keep="anm"><summary><b>Anmeldung</b> <span class="muted">Passwort und Geräte</span></summary>
    <form data-form="pwneu" class="form" style="margin-top:6px">
      <label>Bisheriges Passwort<input name="alt" type="password" required autocomplete="current-password"></label>
      <label>Neues Passwort<input name="neu" type="password" required minlength="8" autocomplete="new-password"></label>
      <label>Noch einmal<input name="wdh" type="password" required minlength="8" autocomplete="new-password"></label>
      <label style="justify-content:flex-end"><button class="primary">Passwort ändern</button></label>
    </form>
    <div class="row" style="margin-top:10px"><button data-act="abmelden">Abmelden</button>
      <button data-act="alleab" data-tip="Meldet alle Browser ab, die angemeldet sind, auch diesen">Alle Geräte abmelden</button></div>
    <p class="hint">Angemeldet bleibt ein Gerät 30 Tage nach der letzten Nutzung. Ohne HTTPS geht das Passwort im Heimnetz unverschlüsselt über die Leitung; HTTPS liefert ein Reverse-Proxy (siehe README).</p>
  </details>`;
}
