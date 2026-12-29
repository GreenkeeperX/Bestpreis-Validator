"use strict";
/* Wer ist da? Betreiber und Gäste mit Konto sehen ihre Liste, Gäste ohne Konto die Begrüßung, sonst kommt die Anmeldung */
async function starten() {
  const st = await api("/api/anmeldung");
  const code = S.code, frei = S.frei;
  S.code = S.frei = "";
  if (code && st.gast) return willkommenZeichnen(st, code);
  if (st.angemeldet || st.konto) {
    S.stand = S.tag = null;
    await laden();
    route();
    adresseMelden(st);
    if (frei && st.angemeldet) hinweis("Dieses Gerät ist schon freigeschaltet");
    else if (frei) anmeldungZeichnen(st, frei);                // ein Gast mit Konto
    if (code) hinweis("Du bist hier als Betreiber angemeldet. Den Link für das Konto öffnest du am Gerät des Gasts", "err", 9000);
  } else if (st.gast && !frei && location.hash !== "#anmelden") willkommenZeichnen(st);
  else anmeldungZeichnen(st, frei);
}

/* Start, Adressteil (#liste, #eingang, #archiv, #einlesen, #einstellungen, #v/ID, #seite=…) und alle Ereignisse */
function route() {
  const h = location.hash.slice(1);
  if (h.startsWith("konto=")) { S.code = h.slice(6); history.replaceState(null, "", location.pathname); return starten(); }
  if (h.startsWith("freischalten=")) { S.frei = h.slice(13); history.replaceState(null, "", location.pathname); return starten(); }
  if (!S.stand) return starten();                 // erst anmelden oder ein Konto öffnen, die Adresse bleibt für danach
  if (h === "anmelden" && !S.stand.betreiber) return anmeldungZeichnen();
  if (h.startsWith("seite=")) { S.view = "einlesen"; S.arg = null; navZeichnen(); einlesenZeichnen(); return seiteAusAdresse(h.slice(6)); }
  const m = h.match(/^v\/(\d+)$/);
  S.view = m ? "detail" : VIEWS.some(([k]) => k === h) ? h : "liste";
  S.arg = m ? +m[1] : null;
  preisEdit = kaufEdit = null;
  schliessen();
  if (m) gesehen(S.arg);
  zeichnen();
  window.scrollTo(0, 0);
}

function zeichnen() {
  navZeichnen();
  if (S.view === "detail") return detailZeichnen(S.arg);
  if (S.view === "einlesen") return einlesenZeichnen();
  if (S.view === "einstellungen") return einstellungenZeichnen();
  listeZeichnen(S.view);
}

// Geöffnet heißt angesehen: zählt für „lange nicht angesehen“. Höchstens einmal am Tag je Vorhaben melden
async function gesehen(id) {
  const v = S.byId.get(id);
  if (!v || (v.angesehen && new Date(v.angesehen).toLocaleDateString("sv-SE") === today())) return;
  try {
    await api("/api/vorhaben/gesehen", {id});
    v.angesehen = new Date().toISOString();
    v.pruefen = v.pruefen.filter((g) => g !== "lange");
    navZeichnen();
  } catch (e) { fehler("Ansehen")(e); }
}

async function alternativeAendern(body, pfad = "/api/alternative/speichern") {
  try { const r = await api(pfad, body); await laden(); hinweis("Geändert", "ok", 3500, r.zurueck); }
  catch (e) { fehler("Alternative")(e); }
  detailZeichnen(S.arg);
}

function filterSetzen(werte) {
  Object.assign(listState(S.view), werte);
  saveState(S.view);
  listeZeichnen(S.view);
}

async function setStatus(id, status) {
  try {
    const r = await api("/api/vorhaben/speichern", {id, status});
    await laden();
    hinweis(`„${S.byId.get(id).titel.slice(0, 50)}“: ${S.stand.status[status]}`, "ok", 3500, r.zurueck);
    zeichnen();
  } catch (e) { fehler("Status")(e); }
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]");
  if (!b) {
    if (!e.target.closest(".thm")) $("#thmMenu").hidden = true;
    return;
  }
  const act = b.dataset.act, id = +b.dataset.id;
  if (await kontoKlick(act, b)) return;
  if (act === "zurueck") {
    try { await api("/api/zurueck", {marke: b.dataset.marke}); await laden(); hinweis("Zurückgenommen"); zeichnen(); } catch (err) { fehler("Rückgängig")(err); }
  }
  else if (act === "filterweg") { filterSetzen(FILTER_LEER); }
  else if (act === "filtereins") { filterSetzen({[b.dataset.k]: FILTER_LEER[b.dataset.k]}); }
  else if (act === "filterauf") { filterUmschalten(); listeZeichnen(S.view); $(".gfbtn").focus(); }
  else if (act === "tagfilter") {
    schliessen();
    filterSetzen({tag: listState(S.view).tag === b.dataset.v ? "" : b.dataset.v});
  }
  else if (act === "zuziel") { listState("eingang").sub = "ziel"; }
  else if (act === "wecker") {
    try { const r = await api("/api/vorhaben/wecker", {id}); await laden(); hinweis("Preiswecker abgehakt", "ok", 3500, r.zurueck); zeichnen(); } catch (err) { fehler("Preiswecker")(err); }
  }
  else if (act === "kaufmonat") {
    try {
      const r = await api("/api/vorhaben/speichern", {id, kaufmonat: b.dataset.v || null});
      await laden();
      hinweis(b.dataset.v ? `Geplant für ${monat(b.dataset.v)}` : "Kaufmonat gelöscht", "ok", 3500, r.zurueck);
      zeichnen();
    } catch (err) { fehler("Kaufmonat")(err); }
  }
  else if (act === "zufaellig") { listState("eingang").sub = "faellig"; }
  else if (act === "gesehen") { await gesehen(id); zeichnen(); }
  else if (act === "wieder") {
    const d = new Date();
    d.setDate(d.getDate() + (+b.dataset.v || 0));
    const wieder = b.dataset.v ? d.toLocaleDateString("sv-SE") : null;
    try {
      const r = await api("/api/vorhaben/speichern", {id, wieder});
      await laden();
      hinweis(wieder ? `Wiedervorlage am ${day(wieder)}` : "Wiedervorlage erledigt", "ok", 3500, r.zurueck);
      zeichnen();
    } catch (err) { fehler("Wiedervorlage")(err); }
  }
  else if (act === "bulktag") {
    const wert = $("[data-bulk-tag]").value;
    if (wert.trim()) sammel(b.dataset.v, wert); else hinweis("Erst einen Tag eingeben", "err");
  }
  else if (act === "preisedit" || act === "preiseditweg") {
    preisEdit = act === "preisedit" ? id : null;
    await detailZeichnen(S.arg);
    const f = $('form[data-form="preis"]');
    if (preisEdit && f) { f.scrollIntoView({block: "center"}); f.betrag.focus(); f.betrag.select(); }
  }
  else if (act === "restore") {
    if (!confirm(`Alle Vorhaben, Links und Preise auf den Stand dieser Sicherung setzen?\n\n${b.dataset.name}\n\nDer jetzige Stand wird vorher gesichert.`)) return;
    try {
      const r = await api("/api/sicherung/wiederherstellen", {name: b.dataset.name});
      SEL.clear();
      await laden();
      hinweis(`Wiederhergestellt. Der Stand davor liegt in ${r.davor}`, "ok", 12000);
      zeichnen();
    } catch (err) { fehler("Wiederherstellen")(err); }
  }
  else if (act === "thm") { const m = $("#thmMenu"); m.hidden = !m.hidden; b.setAttribute("aria-expanded", String(!m.hidden)); }
  else if (act === "thmset") { themeSetzen(b.dataset.v); $("#thmMenu").hidden = true; }
  else if (act === "legende") { dialog("Farben und Zeichen", legendeHtml()); }
  else if (act === "neu") { local.set("version", S.stand.version); kopfZeichnen(S.stand); dialog("Was ist neu?", neuHtml()); }
  else if (act === "dlgzu") { $("#dlg").close(); }
  else if (act === "sub") { const st = listState(S.view); st.sub = b.dataset.v; saveState(S.view); listeZeichnen(S.view); }
  else if (act === "setstatus") { setStatus(id, b.dataset.v); }
  else if (act === "bulkdel") { sammel("loeschen"); }
  else if (act === "bulkkat") { sammel("kategorie", $("[data-bulk-kat]").value); }
  else if (act === "selnone") { SEL.clear(); listeZeichnen(S.view); }
  else if (act === "alleauf" || act === "allezu") {
    const keys = $$("details.grp[data-grp]").map((d) => d.dataset.grp);
    local.set("zu." + S.view, act === "allezu" ? keys : []);
    listeZeichnen(S.view);
  }
  else if (act === "angabenspeichern") { angabenSpeichern(id); }
  else if (act === "vorhabenweg") {
    if (!confirm("Dieses Vorhaben mit allen Links und Preisen löschen?")) return;
    try { const r = await api("/api/vorhaben/loeschen", {id}); await laden(); hinweis("Gelöscht", "ok", 3500, r.zurueck); location.hash = "#liste"; } catch (err) { fehler("Löschen")(err); }
  }
  else if (act === "kaufedit" || act === "kaufeditweg") {
    kaufEdit = act === "kaufedit" ? id : null;
    await detailZeichnen(S.arg);
    const f = $('form[data-form="kauf"]');
    if (kaufEdit && f) { f.scrollIntoView({block: "center"}); f.betrag.focus(); f.betrag.select(); }
  }
  else if (act === "altname") {
    const name = prompt("Name der Alternative:", b.dataset.name);
    if (name && name.trim() && name !== b.dataset.name) alternativeAendern({id, name});
  }
  else if (act === "linkweg" || act === "preisweg" || act === "altweg" || act === "kaufweg") {
    const [pfad, text] = {linkweg: ["link", "Link entfernt"], preisweg: ["preis", "Preis gelöscht"], altweg: ["alternative", "Alternative mit Links und Preisen gelöscht"], kaufweg: ["kauf", "Kauf gelöscht"]}[act];
    try { const r = await api(`/api/${pfad}/weg`, {id}); await laden(); hinweis(text, "ok", 3500, r.zurueck); detailZeichnen(S.arg); } catch (err) { fehler("Entfernen")(err); }
  }
  else if (act === "vorschau") { vorschau(); }
  else if (act === "uebernehmen") { uebernehmen(); }
  else if (act === "vorschauweg") { EIN.vorschau = null; einlesenZeichnen(); }
  else if (act === "dateiweg") { EIN.datei = null; EIN.text = $("#eintext").value; einlesenZeichnen(); }
  else if (act === "nobm") { e.preventDefault(); hinweis("Nicht hier klicken: in die Lesezeichenleiste ziehen und auf der Shopseite anklicken", "err"); }
  else if (act === "bmcopy") {
    if (await kopieren(bookmarklet())) hinweis("Code kopiert"); else prompt("Code kopieren:", bookmarklet());
  }
  else if (act === "abmelden" || act === "alleab") {
    if (act === "alleab" && !confirm("Alle Anmeldungen mit Passwort beenden? Freigeschaltete Geräte bleiben.")) return;
    try { await api("/api/anmeldung/abmelden", {alle: act === "alleab"}); location.hash = ""; await starten(); } catch (err) { fehler("Abmelden")(err); }
  }
  else if (act === "geraeteliste") {
    if (!b.dataset.v && !confirm("Nur noch das Passwort zulassen? Jedes Gerät braucht es dann, auch dieses.")) return;
    try { await api("/api/geraeteliste", {an: b.dataset.v === "1"}); await starten(); } catch (err) { fehler("Geräteliste")(err); }
  }
  else if (act === "geraetweg") {
    if (!confirm(`„${b.dataset.name}“ entfernen?${b.dataset.alle ? " Das gilt in allen Tools." : ""}${b.dataset.selbst ? " Du bist gerade an diesem Gerät und danach hier Gast." : ""}`)) return;
    try { await api("/api/zugang", {aktion: "entfernen", id: b.dataset.id}); await starten(); } catch (err) { fehler("Gerät")(err); }
  }
  else if (act === "geraetcode") {
    try { $("#geraetcode").innerHTML = codeHtml(await api("/api/zugang", {aktion: "code"}), "", "freischalten"); } catch (err) { fehler("Code")(err); }
  }
  else if (act === "pwweg") {
    if (!confirm("Das Passwort entfernen? Dann kommen nur noch freigeschaltete Geräte hinein.")) return;
    try { await api("/api/anmeldung/entfernen", {}); hinweis("Passwort entfernt"); await einstellungenZeichnen(); } catch (err) { fehler("Passwort")(err); }
  }
  else if (act === "jetztpruefen") {
    try {
      const r = await api("/api/abruf/jetzt", {vorhaben: id});
      hinweis(r.an ? `${r.links} ${r.links === 1 ? "Link" : "Links"} in der Warteschlange; das dauert je Shop etwas` : "Der automatische Abruf ist abgeschaltet (ABRUF=aus)", r.an ? "ok" : "err");
      detailZeichnen(S.arg);
    } catch (err) { fehler("Abruf")(err); }
  }
  else if (act === "vorschlag") {
    try { await api("/api/abruf/vorschlag", {link: id, uebernehmen: b.dataset.v === "1"}); await laden(); hinweis(b.dataset.v === "1" ? "Preis übernommen" : "Vorschlag verworfen"); detailZeichnen(S.arg); } catch (err) { fehler("Vorschlag")(err); }
  }
  else if (act === "quelleaus") {
    try { await api("/api/quelle", {host: b.dataset.host, aus: b.dataset.v === "1"}); einstellungenZeichnen(); } catch (err) { fehler("Quelle")(err); }
  }
  else if (act === "tokenweg") {
    if (b.dataset.alle && !confirm("Das Token löschen? Es gilt für alle Tools mit gemeinsamer Geräteliste.")) return;
    try { await api("/api/melden/einstellen", {token_weg: true}); hinweis("Token gelöscht"); einstellungenZeichnen(); } catch (err) { fehler("Token")(err); }
  }
  else if (act === "protokoll") { protokollKopieren(); }
  else if (act === "versandedit") { versandEdit = b.dataset.host || null; await einstellungenZeichnen(); const f = $('form[data-form="versandregel"]'); if (f) { f.scrollIntoView({block: "center"}); f.versand.focus(); } }
  else if (act === "sichern") {
    try { const r = await api("/api/sicherung/jetzt", {}); hinweis(`Gesichert: ${r.name}`); einstellungenZeichnen(); } catch (err) { fehler("Sicherung")(err); }
  }
});

$("#dlg").addEventListener("click", (e) => { if (e.target === e.currentTarget) e.currentTarget.close(); });      // Klick daneben
document.addEventListener("click", (e) => {
  const th = e.target.closest("th[data-sort]");
  if (th) sortieren(th.dataset.sort);
});
document.addEventListener("keydown", (e) => {
  const th = e.target.closest && e.target.closest("th[data-sort]");
  if (th && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); sortieren(th.dataset.sort); }
});
function sortieren(k) {
  const st = listState(S.view);
  if (st.sort === k) st.dir = -st.dir; else { st.sort = k; st.dir = ["preis", "verlauf", "ziel", "abstand", "wieder", "kaufmonat", "prio", "titel", "kategorie", "status"].includes(k) ? 1 : -1; }
  saveState(S.view);
  listeZeichnen(S.view);
}

document.addEventListener("input", (e) => {
  const f = e.target.dataset.f;
  if (f === "q") {
    listState(S.view).q = e.target.value;
    clearTimeout(route.t);
    route.t = setTimeout(() => { const pos = e.target.selectionStart; listeZeichnen(S.view); const i = $('[data-f="q"]'); i.focus(); i.setSelectionRange(pos, pos); }, 150);
  }
});
document.addEventListener("change", (e) => {
  const t = e.target, f = t.dataset.f;
  if (f && f !== "q") {
    const st = listState(S.view);
    st[f] = f === "prio" ? +t.value : f === "zielok" ? t.checked : t.value;
    saveState(S.view);
    listeZeichnen(S.view);
  } else if (t.dataset.sel) {
    t.checked ? SEL.add(+t.dataset.sel) : SEL.delete(+t.dataset.sel);
    bulkZeichnen(S.view);
  } else if (t.matches("[data-selall]")) {
    $$("input[data-sel]", t.closest("table")).forEach((c) => { c.checked = t.checked; t.checked ? SEL.add(+c.dataset.sel) : SEL.delete(+c.dataset.sel); });
    bulkZeichnen(S.view);
  } else if (t.dataset.bulk) {
    if (t.value) sammel(t.dataset.bulk, t.dataset.bulk === "prio" ? +t.value : t.value === "-" ? null : t.value);
  } else if (t.dataset.altzaehlt) {
    alternativeAendern({id: +t.dataset.altzaehlt, zaehlt: t.checked});
  } else if (t.dataset.linkalt) {
    alternativeAendern({id: +t.dataset.linkalt, alternative: +t.value || null}, "/api/link/alternative");
  } else if (t.matches("[data-plaetze]")) {
    api("/api/konten/einstellen", {plaetze: +t.value}).then(einstellungenZeichnen).catch(fehler("Plätze"));
  } else if (t.matches("[data-pruef]")) {
    api("/api/einstellung/pruefen", {tage: +t.value}).then(laden).then(zeichnen).catch(fehler("Frist"));
  } else if (t.matches("[data-einall]")) {
    $$("input[data-ein]:not(:disabled)").forEach((c) => { c.checked = t.checked; });
  } else if (t.id === "einfile" && t.files[0]) {
    dateiLesen(t.files[0]);
  }
});
document.addEventListener("toggle", (e) => {
  const d = e.target;
  if (d.matches && d.matches("details.karte[data-keep]")) return local.set("karte." + d.dataset.keep, d.open);
  if (!d.matches || !d.matches("details.grp[data-grp]")) return;
  foldSync();
  const zu = new Set(local.get("zu." + S.view, []));
  d.open ? zu.delete(d.dataset.grp) : zu.add(d.dataset.grp);
  local.set("zu." + S.view, [...zu]);
}, true);

document.addEventListener("submit", async (e) => {
  const form = e.target;
  e.preventDefault();
  if (["geraetfrei", "anmelden", "einrichten", "pwneu"].includes(form.dataset.form)) return anmeldungAbschicken(form);
  if (form.dataset.form === "kontoneu" || form.dataset.form === "kontocode") return kontoAbschicken(form);
  if (form.dataset.form === "kontoanlegen") return kontoVerwalten({aktion: "anlegen", name: form.elements.name.value}, form.elements.name.value);
  if (form.dataset.form === "melden") return meldenAbschicken(form, Boolean(e.submitter && e.submitter.dataset.test));
  if (form.dataset.form === "kontoname") {
    try { await api("/api/konto", {aktion: "umbenennen", name: form.elements.name.value}); await laden(); hinweis("Umbenannt"); einstellungenZeichnen(); } catch (err) { fehler("Name")(err); }
  } else if (form.dataset.form === "schnell") {
    const text = form.text.value.trim();
    if (!text) return;
    try {
      const r = await api("/api/vorhaben/schnell", {text});
      await laden();
      hinweis("Notiert im Eingang, unter „Zu prüfen“");
      zeichnen();
      $('[data-form="schnell"] input').focus();
      return r;
    } catch (err) { fehler("Notieren")(err); }
  } else if (form.dataset.form === "preis") {
    preisEintragen(form);
  } else if (form.dataset.form === "kauf") {
    kaufEintragen(form);
  } else if (form.dataset.form === "alternative") {
    try { await api("/api/alternative/speichern", {vorhaben: S.arg, name: form.elements.name.value, url: form.url.value}); await laden(); hinweis("Alternative hinzugefügt"); detailZeichnen(S.arg); } catch (err) { fehler("Alternative")(err); }
  } else if (form.dataset.form === "abruftest") {
    abrufTest(form);
  } else if (form.dataset.form === "versandregel") {
    versandregelSpeichern(form);
  } else if (form.dataset.form === "link") {
    try { const r = await api("/api/link/neu", {vorhaben: S.arg, url: form.url.value}); await laden(); hinweis(r.neu ? "Link hinzugefügt" : "Den Link gibt es hier schon"); detailZeichnen(S.arg); } catch (err) { fehler("Link")(err); }
  }
});

// Datei auf das Feld ziehen
document.addEventListener("dragover", (e) => { const d = e.target.closest && e.target.closest("#drop"); if (d) { e.preventDefault(); d.classList.add("over"); } });
document.addEventListener("dragleave", (e) => { const d = e.target.closest && e.target.closest("#drop"); if (d) d.classList.remove("over"); });
document.addEventListener("drop", (e) => {
  const d = e.target.closest && e.target.closest("#drop");
  if (!d) return;
  e.preventDefault();
  if (e.dataTransfer.files[0]) dateiLesen(e.dataTransfer.files[0]);
});

window.addEventListener("hashchange", route);

/* Offene Seite: alle zehn Minuten und beim Zurückkehren neu laden, damit der Preiswecker ohne Klick erscheint.
   Neu gezeichnet wird nur eine Liste, in der gerade niemand etwas eintippt oder auswählt. */
async function auffrischen() {
  if (document.hidden || !S.stand || Date.now() - S.geladen < 5 * 6e4) return;
  const vorher = new Set(S.stand.vorhaben.filter((v) => v.klingelt).map((v) => v.id));
  const wer = (s) => `${s.betreiber} ${s.konto && s.konto.name}`, bisher = wer(S.stand);
  try { if (!(await laden())) return; } catch (e) { return; }      // nichts Neues, oder Server kurz weg: beim nächsten Mal
  if (wer(S.stand) !== bisher) return route();               // in einem anderen Tab an- oder abgemeldet
  const neu = S.stand.vorhaben.filter((v) => v.klingelt && !vorher.has(v.id));
  if (neu.length) hinweis(`🔔 Ziel erreicht: ${neu.slice(0, 3).map((v) => `${v.titel.slice(0, 60)} (${eur(v.bester.gesamt)})`).join(", ")}${neu.length > 3 ? ` und ${neu.length - 3} weitere` : ""}`, "ok", 12000);
  const tippt = document.activeElement && document.activeElement.matches("input, select, textarea");
  const entwurf = $('[data-form="schnell"] input');
  if (["liste", "eingang", "archiv"].includes(S.view) && !tippt && !SEL.size && !(entwurf && entwurf.value)) listeZeichnen(S.view);
}
document.addEventListener("visibilitychange", auffrischen);
setInterval(auffrischen, 10 * 6e4);
themeZeichnen();
Promise.resolve(route())                            // ohne Stand führt das zu starten()
  .catch((e) => { if (!e.anmeldung) $("#main").innerHTML = `<p class="banner err">Server nicht erreichbar: ${esc(e.message)}</p>`; });
