"use strict";
/* Anmeldung: Passwort festlegen (beim ersten Aufruf), anmelden, Passwort ändern, abmelden */
async function anmeldungZeichnen(st) {
  leereSeite();
  if (!st) {
    try { st = await api("/api/anmeldung"); } catch (e) { st = {eingerichtet: true}; }
  }
  const neu = !st.eingerichtet;
  $("#main").innerHTML = `
    <div class="card login">
      <h3>${neu ? "Passwort festlegen" : "Anmelden"}</h3>
      ${neu ? `<p class="hint">Beim ersten Aufruf legst du das Passwort fest. Danach fragt jedes neue Gerät danach; angemeldet bleibt es 30 Tage.</p>` : ""}
      <form data-form="${neu ? "einrichten" : "anmelden"}" class="form1">
        <label>Passwort<input name="passwort" type="password" required minlength="${neu ? 8 : 1}" autocomplete="${neu ? "new-password" : "current-password"}" autofocus></label>
        ${neu ? `<label>Noch einmal<input name="wdh" type="password" required minlength="8" autocomplete="new-password"></label>` : ""}
        <button class="primary">${neu ? "Festlegen und anmelden" : "Anmelden"}</button>
        <p class="banner err" data-anm-fehler hidden></p>
      </form>
      ${neu ? "" : `<details class="grp"><summary class="hint">Passwort vergessen?</summary><p class="hint">Container stoppen, die Umgebungsvariable <code>ANMELDUNG_ZURUECKSETZEN=1</code> setzen und starten. Dann hier ein neues Passwort festlegen und die Variable wieder entfernen. Deine Daten bleiben erhalten.</p></details>`}
      ${neu ? "" : ausAnderemTool(st)}
      ${st.gast ? `<p class="hint"><button class="link" data-act="neustart">Ohne Passwort weiter</button>, mit einem eigenen Konto als Gast</p>` : ""}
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

/* Gemeinsame Geräteliste (app/geraeteliste.py): Was in Pokédex, eShopKompass oder VR-Navigator freigeschaltet ist, gilt hier als angemeldet */
const ausAnderemTool = (st) => st.geraeteliste ? `<p class="hint"><a href="/anmelden#fragen">In einem anderen Tool schon freigeschaltet</a></p>` : "";

// Unter dieser Adresse war das Gerät: Erst dann führen die anderen Tools neue Geräte auch hierher. Je Tab einmal
async function adresseMelden(st) {
  try {
    if (!st.liste || sessionStorage.getItem("kz.hier")) return;
    await api("/api/zugang", {aktion: "hier", adresse: location.origin});
    sessionStorage.setItem("kz.hier", "1");
  } catch (e) { /* localhost oder ohne Speicher: dann eben nicht */ }
}

function geraeteTeil(z) {
  if (!z.da) return z.fehler ? `<h4>Gemeinsame Geräteliste</h4><p class="banner err">${esc(z.fehler)}</p>` : "";
  const schalter = `<button data-act="geraeteliste" data-v="${z.aktiv ? "" : "1"}">${z.aktiv ? "Hier nicht mehr verwenden" : "Hier verwenden"}</button>`;
  if (!z.aktiv) return `<h4>Gemeinsame Geräteliste</h4><p class="hint">Ist hier ausgeschaltet: Jedes Gerät braucht das Passwort.</p><div class="row">${schalter}</div>`;
  const fehlt = (z.adressen || []).some((a) => !a.da);
  const rows = (z.geraete || []).map((g) => `<tr><td>${esc(g.name)}${g.id === z.geraet ? ` <span class="muted">dieses Gerät</span>` : ""}</td><td class="r hide-s">${esc(day(g.seit.slice(0, 10)))}</td><td class="r">${esc(day(g.zuletzt.slice(0, 10)))}</td>
    <td class="r"><button class="small" data-act="geraetweg" data-id="${esc(g.id)}" data-name="${esc(g.name)}"${g.id === z.geraet ? ` data-selbst="1"` : ""}>Entfernen</button></td></tr>`).join("");
  return `<h4>Gemeinsame Geräteliste</h4>
    <p class="hint">Geräte, die du in Pokédex, eShopKompass oder VR-Navigator freigeschaltet hast, brauchen hier kein Passwort. Ein neues Gerät schaltest du dort frei.</p>
    ${z.geraet ? `<div class="scroll"><table class="schmal"><thead><tr><th>Gerät</th><th class="r hide-s">Seit</th><th class="r">Zuletzt</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
    : `<p>Dieser Browser steht nicht in der Liste, du bist mit dem Passwort angemeldet.</p>`}
    <div class="row">${z.geraet ? `<a class="btn" href="/anmelden${fehlt ? "#start" : ""}">${fehlt ? "Dieses Gerät überall anmelden" : "Wo ist dieses Gerät angemeldet?"}</a>` : `<a class="btn" href="/anmelden#fragen">In einem anderen Tool schon freigeschaltet</a>`}${schalter}</div>`;
}

function anmeldungKarte(st, z) {
  return karte("anm", "Anmeldung", st.liste ? "über die gemeinsame Geräteliste" : "mit Passwort", `
    <form data-form="pwneu" class="form" style="margin-top:6px">
      <label>Bisheriges Passwort<input name="alt" type="password" required autocomplete="current-password"></label>
      <label>Neues Passwort<input name="neu" type="password" required minlength="8" autocomplete="new-password"></label>
      <label>Noch einmal<input name="wdh" type="password" required minlength="8" autocomplete="new-password"></label>
      <label style="justify-content:flex-end"><button class="primary">Passwort ändern</button></label>
    </form>
    <div class="row" style="margin-top:10px">${st.liste ? "" : `<button data-act="abmelden">Abmelden</button>`}
      <button data-act="alleab" data-tip="${st.liste ? "Meldet alle Browser ab, die mit dem Passwort angemeldet sind. Geräte aus der gemeinsamen Liste bleiben" : "Meldet alle Browser ab, die mit dem Passwort angemeldet sind, auch diesen"}">Alle Geräte abmelden</button></div>
    <p class="hint">Mit dem Passwort bleibt ein Gerät 30 Tage nach der letzten Nutzung angemeldet. Ohne HTTPS geht das Passwort im Heimnetz unverschlüsselt über die Leitung; HTTPS liefert ein Reverse-Proxy (siehe README).</p>
    ${geraeteTeil(z)}`);
}
