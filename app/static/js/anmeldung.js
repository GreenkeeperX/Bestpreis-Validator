"use strict";
/* Anmeldung: Gerät freischalten (Startcode, Kurzcode oder über ein anderes Tool), Passwort als freiwilliger zweiter Weg.
   Die Regeln stehen in app/geraeteliste.py. */
async function anmeldungZeichnen(st, code = "") {
  leereSeite();
  if (!st) {
    try { st = await api("/api/anmeldung"); } catch (e) { st = {eingerichtet: true, geraete: true, passwort: true}; }
  }
  const erst = !st.eingerichtet, woanders = !erst && st.gemeinsam && !code;
  $("#main").innerHTML = `
    <div class="card login">
      <h3>${erst ? "Kaufzentrale einrichten" : st.geraete ? "Dieses Gerät freischalten" : "Anmelden"}</h3>
      ${erst ? `<p>Schalte zuerst dieses Gerät frei. Danach siehst nur du deine Vorhaben, alle anderen sind Gäste.</p>` : ""}
      ${woanders ? `<p>Nutzt du in diesem Browser schon Pokédex, eShopKompass oder VR-Navigator als freigeschaltetes Gerät? Dann bestätigst du es dort mit einem Klick.</p>
        <div class="row"><a class="btn primary" href="/anmelden#fragen">In einem anderen Tool schon freigeschaltet</a></div><h4>Oder mit einem Code</h4>` : ""}
      ${st.geraete ? `<form data-form="geraetfrei" class="form1">
        <label>Code<input name="code" required maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="XXXX-XXXX" value="${esc(code)}"></label>
        <label>Name des Geräts<input name="name" maxlength="40" value="${esc(geraetName())}"></label>
        <button${woanders ? "" : ` class="primary"`}>Freischalten</button>
        <p class="banner err" data-anm-fehler hidden></p></form>
        <p class="hint">${erst ? "" : `Den Code zeigt ein freigeschaltetes Gerät: Einstellungen, „Anmeldung“${st.gemeinsam ? ", oder in einem anderen Tool unter „Gast-Modus“" : ""}. Ist keines mehr da, hilft der Startcode. `}Der Startcode steht im Protokoll des Containers, in der Zeile „Startcode …“. Er gilt einmal und ist nach jedem Neustart neu.</p>` : ""}
      ${st.passwort ? `${st.geraete ? "<h4>Oder mit dem Passwort</h4>" : ""}<form data-form="anmelden" class="form1">
        <label>Passwort<input name="passwort" type="password" required autocomplete="current-password"></label>
        <button${st.geraete ? "" : ` class="primary"`}>Anmelden</button>
        <p class="banner err" data-anm-fehler hidden></p></form>` : ""}
      ${st.gast ? `<p class="hint"><button class="link" data-act="neustart">Als Gast weiter</button>, mit einer eigenen, leeren Kaufzentrale</p>` : ""}
    </div>`;
  const f = woanders ? null : $("#main input");
  if (f) f.focus();
}

// Vorschlag für den Namen, änderbar, damit die Liste der Geräte lesbar bleibt
function geraetName() {
  const u = navigator.userAgent, nimm = (xs) => (xs.find(([m]) => u.includes(m)) || ["", ""])[1];
  const b = nimm([["Firefox", "Firefox"], ["Edg", "Edge"], ["OPR", "Opera"], ["Chrome", "Chrome"], ["Safari", "Safari"]]) || "Browser";
  const s = nimm([["Android", "Android"], ["iPhone", "iPhone"], ["iPad", "iPad"], ["Windows", "Windows"], ["Mac OS", "macOS"], ["Linux", "Linux"]]);
  return s ? `${b} auf ${s}` : b;
}

async function anmeldungAbschicken(form) {
  const art = form.dataset.form;
  const box = $("[data-anm-fehler]", form);
  const zeige = (t) => { if (box) { box.textContent = t; box.hidden = false; } else hinweis(t, "err", 7000); };
  const v = Object.fromEntries(new FormData(form));
  if ((art === "einrichten" || art === "pwneu") && v.neu !== v.wdh) return zeige("Die beiden Eingaben stimmen nicht überein");
  const btn = $("button", form);
  btn.disabled = true;
  try {
    if (art === "geraetfrei") {
      const z = await api("/api/zugang", {aktion: "freischalten", code: v.code, name: v.name});
      if (z.da) { location.href = "/anmelden#start"; return; }       // gleich in den übrigen Tools anmelden
      history.replaceState(null, "", location.pathname);
      return void await starten();
    }
    if (art === "einrichten" || art === "pwneu") {
      await (art === "einrichten" ? api("/api/anmeldung/einrichten", {passwort: v.neu}) : api("/api/anmeldung/aendern", {alt: v.alt, neu: v.neu}));
      hinweis(art === "einrichten" ? "Passwort festgelegt" : "Passwort geändert; andere Anmeldungen mit Passwort sind beendet");
      return void await einstellungenZeichnen();
    }
    await api("/api/anmeldung", {passwort: v.passwort});
    if (location.hash === "#anmelden") history.replaceState(null, "", location.pathname);
    await laden();
    route();
  } catch (e) {
    if (!e.anmeldung) zeige(e.message);
  } finally {
    btn.disabled = false;
  }
}

/* Gemeinsame Geräteliste: Unter dieser Adresse war das Gerät. Erst dann führen die anderen Tools neue Geräte auch hierher. Je Tab einmal */
async function adresseMelden(st) {
  try {
    if (!st.liste || !st.gemeinsam || sessionStorage.getItem("kz.hier")) return;
    await api("/api/zugang", {aktion: "hier", adresse: location.origin});
    sessionStorage.setItem("kz.hier", "1");
  } catch (e) { /* localhost oder ohne Speicher: dann eben nicht */ }
}

function geraeteTeil(z, passwort) {
  const fehlerBox = z.fehler ? `<p class="banner err">${esc(z.fehler)}</p>` : "";
  if (!z.aktiv) return `${fehlerBox}<p>Freigeschaltete Geräte gelten hier gerade nicht, jedes Gerät braucht das Passwort.</p><div class="row"><button data-act="geraeteliste" data-v="1">Geräte wieder zulassen</button></div>`;
  const fehlt = (z.adressen || []).some((a) => !a.da);
  const rows = (z.geraete || []).map((g) => `<tr><td>${esc(g.name)}${g.id === z.geraet ? ` <span class="muted">dieses Gerät</span>` : ""}</td><td class="r hide-s">${esc(day(g.seit.slice(0, 10)))}</td><td class="r">${esc(day(g.zuletzt.slice(0, 10)))}</td>
    <td class="r"><button class="small" data-act="geraetweg" data-id="${esc(g.id)}" data-name="${esc(g.name)}"${g.id === z.geraet ? ` data-selbst="1"` : ""}${z.da ? ` data-alle="1"` : ""}>Entfernen</button></td></tr>`).join("");
  return `${fehlerBox}
    ${z.geraet ? `<p>Diese Geräte sind freigeschaltet und brauchen kein Passwort.${z.da ? " Die Liste gilt gemeinsam mit den anderen Tools." : ""}</p>
      <div class="scroll"><table class="schmal"><thead><tr><th>Gerät</th><th class="r hide-s">Seit</th><th class="r">Zuletzt</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
    : `<p>Dieser Browser ist mit dem Passwort angemeldet und nicht freigeschaltet.</p>`}
    <div class="row">${z.geraet ? `<button class="primary" data-act="geraetcode">Weiteres Gerät freischalten</button>${z.da ? `<a class="btn" href="/anmelden${fehlt ? "#start" : ""}">${fehlt ? "Dieses Gerät überall anmelden" : "Wo ist dieses Gerät angemeldet?"}</a>` : ""}`
    : z.da ? `<a class="btn" href="/anmelden#fragen">In einem anderen Tool schon freigeschaltet</a>` : ""}${passwort ? `<button data-act="geraeteliste" data-v="">Nur noch das Passwort zulassen</button>` : ""}</div>
    <div id="geraetcode" aria-live="polite"></div>`;
}

function anmeldungKarte(st, z) {
  const neu = `<label>Neues Passwort<input name="neu" type="password" required minlength="8" autocomplete="new-password"></label>
      <label>Noch einmal<input name="wdh" type="password" required minlength="8" autocomplete="new-password"></label>`;
  const pw = st.passwort ? `
    <form data-form="pwneu" class="form"><label>Bisheriges Passwort<input name="alt" type="password" required autocomplete="current-password"></label>${neu}
      <label style="justify-content:flex-end"><button>Passwort ändern</button></label></form>
    <div class="row" style="margin-top:10px">${st.liste ? `<button data-act="pwweg">Passwort entfernen</button>` : `<button data-act="abmelden">Abmelden</button>`}
      <button data-act="alleab" data-tip="${st.liste ? "Freigeschaltete Geräte bleiben angemeldet" : "Auch dieses Gerät. Freigeschaltete Geräte bleiben angemeldet"}">Alle Anmeldungen mit Passwort beenden</button></div>
    <p class="hint">Mit dem Passwort bleibt ein Gerät 30 Tage nach der letzten Nutzung angemeldet. Ohne HTTPS geht es im Heimnetz unverschlüsselt über die Leitung.</p>`
    : `<p class="hint">Nicht nötig, solange du ein freigeschaltetes Gerät hast. Praktisch ist es, wenn du dich an einem fremden Gerät nur kurz anmelden willst.</p>
    <form data-form="einrichten" class="form">${neu}<label style="justify-content:flex-end"><button>Passwort festlegen</button></label></form>`;
  return karte("anm", "Anmeldung", st.liste ? "dieses Gerät ist freigeschaltet" : "mit Passwort", `${geraeteTeil(z, st.passwort)}
    <details class="grp"><summary><b>Passwort</b><span class="muted">${st.passwort ? "festgelegt" : "keines, freiwillig"}</span></summary>${pw}</details>`);
}
