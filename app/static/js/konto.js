"use strict";
/* Gast-Modus: Begrüßung ohne Konto, eigenes Konto in den Einstellungen eines Gasts, Verwaltung durch den Betreiber.
   Die Regeln stehen in app/konten.py. */

/* Seite für Gäste ohne Konto; code: aus einem geöffneten Link #konto=CODE, dann auch für Gäste mit Konto */
function willkommenZeichnen(st, code = "") {
  leereSeite(st);
  const rest = `<div class="card login"><h3>Konto auf dieses Gerät holen</h3>
      ${st.konto ? `<p class="hint">Hier ist gerade das Konto „${esc(st.konto.name)}“ offen. Danach öffnet dieser Browser das neue; das bisherige bleibt auf ${st.konto.geraete > 1 ? "deinen anderen Geräten" : "dem Server, ist aber auf keinem Gerät mehr offen. Hol dir vorher dort in den Einstellungen einen Code"}.</p>` : `<p class="hint">Den Code zeigt ein Gerät, auf dem das Konto schon offen ist: Einstellungen, „Mein Konto“, „Weiteres Gerät“.</p>`}
      <form data-form="kontocode" class="form1"><label>Code<input name="code" required maxlength="12" autocomplete="off" autocapitalize="characters" spellcheck="false" placeholder="XXXX-XXXX" value="${esc(code)}"></label>
        <button${code ? ` class="primary"` : ""}>Konto öffnen</button><p class="banner err" data-anm-fehler hidden></p></form></div>`;
  const neu = st.konto ? "" : `<div class="card login"><h3>Deine eigene Kaufzentrale</h3>
      <p>Sammle hier, was du kaufen willst, halte Preise fest und lass dich melden, wenn dein Zielpreis erreicht ist. Dein Konto beginnt leer; andere Gäste sehen es nicht.</p>
      ${st.frei ? `<form data-form="kontoneu" class="form1"><label>Name<input name="name" required maxlength="40" autocomplete="nickname" placeholder="z. B. dein Vorname"></label>
        <button${code ? "" : ` class="primary"`}>Konto anfangen</button><p class="banner err" data-anm-fehler hidden></p></form>
        <p class="hint">Das Konto öffnet sich in diesem Browser von selbst wieder, ohne Passwort. Weitere Geräte holst du später mit einem Code dazu.</p>`
      : `<p class="banner">Gerade sind alle Plätze für Konten belegt. Wer diese Kaufzentrale betreibt, kann Platz schaffen.</p>`}</div>`;
  // Der Betreiber an einem neuen Gerät oder unter einer neuen Adresse soll nicht versehentlich ein Konto anfangen
  const chef = st.konto || code ? "" : `<p class="login mitte">Ist das deine Kaufzentrale? <a href="#anmelden">${st.geraete ? "Dieses Gerät freischalten" : "Anmelden"}</a></p>`;
  $("#main").innerHTML = chef + (code ? rest + neu : neu + rest)
    + `<p class="hint mitte">${st.konto ? `<button class="link" data-act="neustart">Zurück zu „${esc(st.konto.name)}“</button>` : ""}</p>`;
  const f = $("#main input");
  if (f && !st.konto) f.focus();
}

async function kontoAbschicken(form) {
  const box = $("[data-anm-fehler]", form), btn = $("button", form);
  const v = Object.fromEntries(new FormData(form));
  btn.disabled = true;
  try {
    await api("/api/konto", form.dataset.form === "kontoneu" ? {aktion: "anfangen", name: v.name} : {aktion: "einloesen", code: v.code});
    await starten();
  } catch (e) {
    if (!e.anmeldung) { box.textContent = e.message; box.hidden = false; }
  } finally { btn.disabled = false; }
}

// Ein Code zum Abtippen, als QR-Code und als Link. „localhost“ meint auf jedem Gerät sich selbst: dann nur der Code
function codeHtml(r, name = "", ziel = "konto") {
  const url = /^(localhost|127\.|\[::1\])/.test(location.hostname) ? "" : `${location.origin}/#${ziel}=${r.code}`;
  return `<div class="teilen">${url ? Qr.svg(url) : ""}<div><b class="gross">${esc(r.code)}</b>${url ? `<a href="${esc(url)}">${esc(url)}</a>` : ""}
    <p class="hint">${name ? `Für „${esc(name)}“. ` : ""}Am anderen Gerät den QR-Code mit der Kamera öffnen oder den Code eingeben. Er gilt einmal, ${r.minuten ? `${r.minuten} Minuten lang` : `${r.stunden} Stunden lang, höchstens bis zum nächsten Neustart des Servers`}.</p></div></div>`;
}

/* Einstellungen eines Gasts */
function meinKontoKarte(k) {
  return karte("konto", "Mein Konto", esc(k.name), `
    <form data-form="kontoname" class="row"><input name="name" value="${esc(k.name)}" maxlength="40" required aria-label="Name des Kontos"><button>Umbenennen</button></form>
    <p class="hint">Offen auf ${k.geraete === 1 ? "diesem Gerät" : `${k.geraete} Geräten`}. Das Konto hängt am Browser, nicht an einem Passwort: Hol dir ein zweites Gerät dazu, dann ist es nicht weg, wenn du die Browserdaten löschst.</p>
    <div class="row"><button data-act="kontocode">Weiteres Gerät</button><button data-act="kontoab" data-n="${k.geraete}">Auf diesem Gerät abmelden</button>
      <button data-act="kontoweg">Konto löschen</button></div>
    <div id="kontocode" aria-live="polite"></div>
    <p class="hint">Was du hier einträgst, sehen andere Gäste nicht. Wer den Server betreibt, sieht in der Oberfläche nur Name, Zahl der Vorhaben und letzten Besuch.</p>
    <p class="hint">Ist das deine Kaufzentrale? <a href="#anmelden">Dieses Gerät freischalten</a></p>`, true);
}

/* Einstellungen des Betreibers */
function gastKarte(g) {
  if (!g.moeglich) return karte("gast", "Gast-Modus", "aus", `<p class="hint">Den Gast-Modus gibt es nur mit eigener Anmeldung; sie ist über <code>ANMELDUNG=aus</code> abgeschaltet.</p>`);
  const wann = (z) => z.zuletzt === today() ? "heute" : esc(day(z.zuletzt));
  const rows = g.konten.map((z) => `<tr><td><b>${esc(z.name)}</b></td><td class="r">${z.vorhaben == null ? `<span class="over">nicht lesbar</span>` : z.vorhaben}</td>
    <td class="r hide-s">${wann(z)}</td><td class="r hide-s">${z.geraete || `<span class="old" data-tip="Auf keinem Gerät offen. Mit einem Code kommt es wieder auf eines.">0</span>`}</td><td class="r hide-s">${bytes(z.bytes)}</td>
    <td class="r nowrap"><button class="small" data-act="kontovw" data-v="code" data-id="${z.id}" data-name="${esc(z.name)}" data-tip="Code, mit dem ein weiteres Gerät dieses Konto öffnet">Gerät</button>
      <button class="x" data-act="kontovw" data-v="umbenennen" data-id="${z.id}" data-name="${esc(z.name)}" data-tip="Umbenennen" aria-label="Umbenennen">✎</button>
      <button class="x" data-act="kontovw" data-v="loeschen" data-id="${z.id}" data-name="${esc(z.name)}" data-tip="Konto löschen" aria-label="Löschen">×</button></td></tr>`).join("");
  const weg = g.geloescht.map((z) => `<li>${esc(z.name)} <span class="muted">gelöscht am ${esc(day(z.geloescht))}</span> <button class="small" data-act="kontovw" data-v="zurueckholen" data-id="${z.id}" data-name="${esc(z.name)}">Zurückholen</button></li>`).join("");
  return karte("gast", "Gast-Modus", `${g.an ? marke("ok", "an") : marke("still", "aus")} ${g.konten.length ? `${g.konten.length} ${g.konten.length === 1 ? "Konto" : "Konten"}` : ""}`, `
    <p>${g.an ? "Wer die Seite ohne Anmeldung öffnet, sieht nichts von dir und kann eine eigene, leere Kaufzentrale führen." : "Ohne Anmeldung zeigt die Seite nur die Anmeldung. Vorhandene Konten ruhen, ihre Daten bleiben."}</p>
    <div class="row"><button data-act="gastan" data-v="${g.an ? "" : "1"}"${g.an ? "" : ` class="primary"`}>Gast-Modus ${g.an ? "ausschalten" : "einschalten"}</button>
      <label class="hint">höchstens <select data-plaetze aria-label="Plätze für Konten">${[...new Set([0, 3, 5, 10, 20, 50, g.plaetze])].sort((a, b) => a - b).map((n) => `<option value="${n}"${n === g.plaetze ? " selected" : ""}>${n}</option>`).join("")}</select> Konten</label></div>
    ${rows ? `<div class="scroll"><table class="schmal"><thead><tr><th>Konto</th><th class="r">Vorhaben</th><th class="r hide-s">Zuletzt</th><th class="r hide-s">Geräte</th><th class="r hide-s">Größe</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>` : ""}
    <form data-form="kontoanlegen" class="row oben"><input name="name" required maxlength="40" placeholder="Name" aria-label="Name des neuen Kontos"><button>Konto anlegen</button></form>
    <div id="kontocode" aria-live="polite"></div>
    ${weg ? `<details class="grp"><summary><b>Gelöschte Konten</b><span class="muted">${g.geloescht.length}</span></summary><ul class="links">${weg}</ul><p class="hint">Nach ${g.papierkorb_tage} Tagen verschwinden sie endgültig.</p></details>` : ""}
    <p class="hint">Den Preisabruf teilen sich alle: Abstände und Ruhezeiten je Shop gelten für den ganzen Server, deine Links kommen zuerst. Ein leeres Konto, das ein Gast angefangen hat, verfällt nach einem Tag ohne Besuch.${g.an ? " Das Auge in der Kopfzeile zeigt dir die Seite wie einem Gast." : ""}</p>`);
}

async function kontoVerwalten(body, name) {
  try {
    const r = await api("/api/konten", body);
    if (S.view !== "einstellungen") return;
    $('[data-keep="gast"]').outerHTML = gastKarte(r);
    if (r.code) $("#kontocode").innerHTML = codeHtml(r, name);
  } catch (e) { fehler("Konto")(e); }
}

/* Klicks und Formulare; true, wenn erledigt */
async function kontoKlick(act, b) {
  if (act === "neustart") { history.replaceState(null, "", location.pathname); await starten(); }
  else if (act === "ansicht") {
    try { await api("/api/ansicht", {an: b.dataset.v === "1"}); location.hash = ""; await starten(); } catch (e) { fehler("Gast-Ansicht")(e); }
  }
  else if (act === "gastan") {
    if (!b.dataset.v && !confirm("Gast-Modus ausschalten? Gäste kommen dann nicht mehr an ihre Konten; die Daten bleiben erhalten.")) return true;
    try { await api("/api/konten/einstellen", {an: b.dataset.v === "1"}); await laden(); einstellungenZeichnen(); } catch (e) { fehler("Gast-Modus")(e); }
  }
  else if (act === "kontovw") {
    const {v, id, name} = b.dataset, body = {aktion: v, id};
    if (v === "loeschen" && !confirm(`Das Konto „${name}“ löschen? Du kannst es 14 Tage lang zurückholen; die Geräte brauchen dann einen neuen Code.`)) return true;
    if (v === "umbenennen") { body.name = prompt("Name des Kontos:", name); if (!body.name || body.name === name) return true; }
    await kontoVerwalten(body, name);
  }
  else if (act === "kontocode") {
    try { $("#kontocode").innerHTML = codeHtml(await api("/api/konto", {aktion: "code"})); } catch (e) { fehler("Code")(e); }
  }
  else if (act === "kontoab" || act === "kontoweg") {
    const frage = act === "kontoweg" ? "Dein Konto mit allen Vorhaben löschen? Wer den Server betreibt, kann es noch 14 Tage zurückholen."
      : +b.dataset.n === 1 ? "Das ist das einzige Gerät mit diesem Konto. Nach dem Abmelden kommst du nur über den Betreiber wieder hinein. Trotzdem abmelden?" : "Das Konto auf diesem Gerät abmelden?";
    if (!confirm(frage)) return true;
    try { await api("/api/konto", {aktion: act === "kontoweg" ? "loeschen" : "abmelden"}); location.hash = ""; await starten(); } catch (e) { fehler("Konto")(e); }
  }
  else return false;
  return true;
}
