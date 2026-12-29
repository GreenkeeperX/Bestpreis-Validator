"use strict";
/* Grundlagen: Zustand, Server, Formate, Tooltips, Hover-Karten, Ansicht hell/dunkel. Reihenfolge der Dateien in index.html */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const S = {stand: null, tag: null, byId: new Map(), view: "liste", arg: null, code: "", frei: ""};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const eur = (c) => c == null ? "–" : (c / 100).toLocaleString("de-DE", {minimumFractionDigits: 2, maximumFractionDigits: 2}) + " €";
const eurIn = (c) => c == null ? "" : (c / 100).toLocaleString("de-DE", {minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false});
const day = (iso) => iso ? new Date(iso.length === 10 ? iso + "T12:00:00" : iso).toLocaleDateString("de-DE", {day: "2-digit", month: "2-digit", year: "numeric"}) : "";
const today = () => new Date().toLocaleDateString("sv-SE");
// Monate als „2027-03“
const monat = (m, art = "long") => m ? new Date(m + "-15T12:00:00").toLocaleDateString("de-DE", {month: art, year: "numeric"}) : "";
const monatPlus = (n) => { const d = new Date(); d.setDate(15); d.setMonth(d.getMonth() + n); return d.toLocaleDateString("sv-SE").slice(0, 7); };
const monatOptionen = (akt) => { const m = Array.from({length: 24}, (_, i) => monatPlus(i)); return akt && !m.includes(akt) ? [akt, ...m] : m; };
// Zeitpunkt (ISO mit Uhrzeit) relativ zu jetzt: „vor 5 Min.“, „vor 3 Std.“, „vor 2 Tagen“, „in 4 Std.“
const seit = (iso) => {
  if (!iso) return "";
  const m = Math.round((Date.now() - new Date(iso)) / 6e4), a = Math.abs(m), pre = m >= 0 ? "vor" : "in";
  if (a < 2) return m >= 0 ? "gerade eben" : "gleich";
  if (a < 90) return `${pre} ${a} Min.`;
  if (a < 36 * 60) return `${pre} ${Math.round(a / 60)} Std.`;
  return `${pre} ${Math.round(a / 1440)} Tagen`;
};
const bytes = (n) => n >= 1 << 30 ? `${(n / (1 << 30)).toLocaleString("de-DE", {maximumFractionDigits: 1})} GB` : n >= 1 << 20 ? `${(n / (1 << 20)).toLocaleString("de-DE", {maximumFractionDigits: 1})} MB` : `${Math.ceil(n / 1024)} KB`;
const LESER = {vergleich: "Angebotsliste", jsonld: "Produktdaten (JSON-LD)", microdata: "Produktdaten (Microdata)", meta: "Meta-Angaben", muster: "Seitenmuster"};
const ago = (days) => days === 0 ? "heute" : days === 1 ? "gestern" : `vor ${days} Tagen`;
// In die Zwischenablage. Ohne HTTPS gibt es navigator.clipboard nicht, dann über ein markiertes Textfeld
async function kopieren(text) {
  try { await navigator.clipboard.writeText(text); return true; } catch (e) { /* unten weiter */ }
  const t = document.createElement("textarea");
  t.value = text;
  t.style.cssText = "position:fixed;opacity:0";
  document.body.appendChild(t);
  t.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (e) { /* dann eben von Hand */ }
  t.remove();
  return ok;
}
const local = {
  get(k, d) { try { const v = localStorage.getItem("kz." + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("kz." + k, JSON.stringify(v)); } catch (e) { /* privates Fenster: nur nicht merken */ } },
};

// Reißt die Verbindung ab (WLAN, VPN), wird Lesen nach 0,7 und 2,5 Sekunden wiederholt. Nie das Speichern: Es könnte schon angekommen sein
const NOCHMAL = [700, 2500];
async function holen(path, opt = {}) {
  for (let i = 0; ; i++) {
    try { return await fetch(path, opt); } catch (e) {
      if (opt.method === "POST" || i >= NOCHMAL.length) throw new Error("Server nicht erreichbar, die Verbindung brach ab");
      await new Promise((ok) => setTimeout(ok, NOCHMAL[i]));
    }
  }
}
async function antwort(r) {
  let data = null;
  try { data = await r.json(); } catch (e) { /* keine JSON-Antwort */ }
  if (r.status === 401 && data && data.anmeldung) {
    // Sitzung abgelaufen: Der Betreiber kommt gleich zur Anmeldung, ein Gast zur Begrüßung
    if (S.stand && S.stand.betreiber) anmeldungZeichnen(); else starten();
    const e = new Error("Bitte anmelden");
    e.anmeldung = true;
    throw e;
  }
  if (!r.ok) throw new Error((data && data.error) || `Fehler ${r.status}`);
  return data;
}
const api = async (path, body) => antwort(await holen(path, body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)}));

// marke: vom Server zu einer Änderung; dann steht „Rückgängig“ daneben und der Hinweis bleibt länger
function hinweis(text, art = "ok", ms = 3500, marke = null) {
  const box = $("#hinweis");
  box.innerHTML = `<div class="banner ${art}">${esc(text)}${marke ? ` <button class="small" data-act="zurueck" data-marke="${esc(marke)}">Rückgängig</button>` : ""}</div>`;
  if (marke) ms = 12000;
  clearTimeout(hinweis.t);
  hinweis.t = setTimeout(() => { box.innerHTML = ""; }, ms);
}
const fehler = (was) => (e) => { if (!e.anmeldung) hinweis(`${was}: ${e.message}`, "err", 7000); };

/* Alle Vorhaben laden. Der Server antwortet 304 ohne Inhalt, solange sich nichts geändert hat; dann bleibt der Stand im Speicher
   (nicht im Browser-Cache, dort soll nichts liegen bleiben). Gibt zurück, ob es etwas Neues gab */
async function laden() {
  const r = await holen("/api/stand", S.stand && S.tag ? {headers: {"If-None-Match": S.tag}} : {});
  S.geladen = Date.now();
  if (r.status === 304) return false;
  S.stand = await antwort(r);
  S.tag = r.headers.get("ETag");
  S.byId = new Map(S.stand.vorhaben.map((v) => [v.id, v]));
  const n = S.stand.vorhaben.filter((v) => OFFEN.includes(v.status)).length;
  $("#meta").textContent = n === 1 ? "1 offenes Vorhaben" : `${n} offene Vorhaben`;
  kopfZeichnen(S.stand);
  navZeichnen();
  return true;
}
// Vor Anmeldung und Begrüßung: nichts vom vorigen Stand stehen lassen
function leereSeite(st) {
  S.stand = S.tag = null;
  S.byId = new Map();
  SEL.clear();
  schliessen();
  $("#nav").innerHTML = "";
  $("#meta").textContent = "";
  $("#hinweis").innerHTML = "";
  document.title = "Kaufzentrale";
  kopfZeichnen(st || {});
}

/* Knöpfe der Kopfzeile wie in den Schwesterprojekten: Version, Auge oder „Gast“, „?“, hell und dunkel, überall 10 px Abstand */
const SVG = (d, g = 16) => `<svg viewBox="0 0 24 24" width="${g}" height="${g}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const AUGE = SVG(`<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>`);
function kopfZeichnen(st) {
  const ver = $("#verBtn");
  ver.hidden = !st.version;
  if (st.version) {
    if (!local.get("version", "")) local.set("version", st.version);
    ver.textContent = "v" + st.version;
    ver.classList.toggle("frisch", local.get("version", "") !== st.version);
  }
  $("#wer").innerHTML = st.probe ? `<button class="pille" data-act="ansicht" data-v="" data-tip="Du siehst die Seite wie ein Gast. Klick: zurück zu deiner Ansicht">${AUGE}Gast</button>`
    : st.konto ? `<a class="pille" href="#einstellungen" data-tip="Dein Konto auf diesem Server">${esc(st.konto.name)}</a>`
    : st.gast_an ? `<button class="rund" data-act="ansicht" data-v="1" data-tip="Als Gast anzeigen: die Seite so sehen, wie Gäste sie sehen" aria-label="Als Gast anzeigen">${AUGE}</button>` : "";
}
function dialog(titel, html) {
  const d = $("#dlg");
  d.innerHTML = `<div class="row dkopf"><h3 id="dlgTitel">${esc(titel)}</h3><span class="grow"></span><button class="x" data-act="dlgzu" aria-label="Schließen">✕</button></div>${html}`;
  if (!d.open) d.showModal();
  d.scrollTop = 0;
}

// Alle Gruppen auf- oder zuklappen: Pfeile auseinander und zueinander; grau, was nichts ändern würde (foldSync)
const FOLD = (d) => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${d}"/></svg>`;
const foldIcons = () => `<span class="gfold" role="group" aria-label="Alle auf- oder zuklappen"><button data-act="alleauf" aria-label="Alle aufklappen" data-tip="Alle aufklappen">${FOLD("M5 5.5 8 2.5l3 3M5 10.5l3 3 3-3M3 8h10")}</button><button data-act="allezu" aria-label="Alle zuklappen" data-tip="Alle zuklappen">${FOLD("M5 2.5l3 3 3-3M5 13.5l3-3 3 3M3 8h10")}</button></span>`;
function foldSync() {
  const ds = $$("#tbl details.grp[data-grp]"), auf = $('[data-act="alleauf"]'), zu = $('[data-act="allezu"]');
  if (auf) auf.disabled = ds.every((d) => d.open);
  if (zu) zu.disabled = !ds.some((d) => d.open);
}

const OFFEN = ["eingang", "aktiv", "spaeter"];
const STATUS_TIP = {
  eingang: "Neu eingelesen oder schnell notiert, noch nicht gesichtet",
  aktiv: "Willst du kaufen; Preise im Blick behalten",
  spaeter: "Bewusst zurückgestellt; bleibt in der Liste, zählt nicht zur Summe",
  gekauft: "Erledigt; steht im Archiv mit bezahltem Preis",
  verworfen: "Willst du nicht mehr; steht im Archiv",
};
const statusChip = (s) => `<span class="chip${s === "eingang" ? " w" : s === "gekauft" ? " go" : ""}" data-tip="${esc(STATUS_TIP[s])}">${esc(S.stand.status[s])}</span>`;
const prioMark = (p) => `<span class="prio p${p}" data-tip="Priorität ${["", "hoch", "mittel", "niedrig"][p]}">${["", "▲", "•", "▽"][p]}</span>`;

// Preis einer Vergleichsseite: der Händler dahinter gehört dazu
const shopName = (p) => p.haendler ? `${p.haendler} über ${p.shop}` : p.shop;
const zustandChip = (z) => z && z !== "neu" ? ` <span class="chip" data-tip="Keine Neuware: zählt nur als bester Preis, wenn es keinen Neupreis gibt, und wird nie golden">${esc(S.stand.zustand[z])}</span>` : "";
const altName = (v, p) => { const a = p.alternative && v.alternativen.find((x) => x.id === p.alternative); return a ? a.name : ""; };
// Tatsächliche Kosten: bezahlt abzüglich Cashback; null, solange kein Betrag bekannt ist
const kosten = (v) => v.bezahlt == null ? null : v.bezahlt - (v.cashback || 0);
const tagChips = (tags) => tags.map((t) => `<button class="chip tag" data-act="tagfilter" data-v="${esc(t)}" data-tip="Nur Vorhaben mit diesem Tag">#${esc(t)}</button>`).join(" ");
// Belegter bester Preis: Neuware, Versand bekannt, nicht veraltet, lieferbar. Nur der wird golden
const belegt = (v, p) => !!v.bester && p.id === v.bester.id && !p.versand_offen && !p.veraltet && !p.nicht_lieferbar && p.zustand === "neu";

/* Preis einer Zeile: Gold nur für den belegten besten Preis (jüngster Preis je Shop, davon der günstigste mit bekanntem
   Versand, nur Neuware). Violett: älter als VERALTET_TAGE. Rot/Grün: Abstand zum Zielpreis */
function preisZelle(v, mitShop = true) {
  const b = v.bester;
  if (!b && v.preise && v.preise.length) return `<span class="unk" data-tip="Alle Shops mit Preis melden „nicht lieferbar“">nicht lieferbar</span>`;
  if (!b && v.schaetz != null) return `<span class="unk" data-tip="Dein Schätzpreis; noch kein Preis erfasst">geschätzt ${eur(v.schaetz)}</span>`;
  if (!b) return `<span class="unk" data-tip="Noch kein Preis erfasst">–</span>`;
  const cls = b.veraltet ? "old" : belegt(v, b) ? "best" : "";
  const an = altName(v, b);
  const tip = [an, `${shopName(b)}: ${eur(b.betrag)}${b.versand == null ? " + Versand unbekannt" : b.versand ? ` + ${eur(b.versand)} Versand` : " inkl. Versand"}${b.versand_regel ? " (nach Versandregel)" : ""}${b.zustand !== "neu" ? ` (${S.stand.zustand[b.zustand]})` : ""}`,
    `Stand ${day(b.am)} (${ago(b.alter)})${b.veraltet ? ", veraltet" : ""}`,
    v.preise.length > 1 ? `Günstigster von ${v.preise.length} aktuellen Preisen` : "Einziger aktueller Preis",
    v.tief != null && v.tief < b.gesamt ? `Bisheriges Tief: ${eur(v.tief)}` : ""].filter(Boolean).join("\n");
  return `<span class="money ${cls}" data-tip="${esc(tip)}">${b.versand_offen ? "≈ " : belegt(v, b) ? "★ " : ""}${eur(b.gesamt)}</span>${mitShop ? `<div class="sub">${esc(shopName(b))}${an ? ` · ${esc(an)}` : ""}${zustandChip(b.zustand)}${b.veraltet ? ` · <span class="old">${esc(ago(b.alter))}</span>` : ""}</div>` : ""}`;
}
/* Preis jetzt gegenüber dem Preis bei Aufnahme, in Prozent; null, wenn sich beides nicht vergleichen lässt */
function seitAufnahme(v) {
  const a = v.start, b = v.bester;
  if (!a || !b || !a.gesamt || a.offen !== b.versand_offen || (a.am === b.am && a.gesamt === b.gesamt)) return null;
  return (b.gesamt - a.gesamt) / a.gesamt * 100;
}
function seitText(v) {
  const p = seitAufnahme(v);
  if (p == null) return "";
  const n = Math.round(p);
  const text = !n ? "±0 %" : `${n > 0 ? "+" : "−"}${Math.abs(n)} %`;
  return `<span class="${n < 0 ? "deal" : n > 0 ? "over" : "unk"}" data-tip="${esc(`Bei Aufnahme (${day(v.start.am)}): ${eur(v.start.gesamt)} bei ${v.start.shop}\nJetzt: ${eur(v.bester.gesamt)} bei ${v.bester.shop}`)}">${text}</span>`;
}
/* Verlaufslinie des besten Preises als Stufen: ein Preis gilt, bis der nächste kommt. bis: letzter Tag der Achse.
   Gibt die Punkte in Prozent der Fläche zurück, damit Liste und Einzelheiten dieselbe Rechnung nutzen. */
function stufen(linie, von, bis, extra = []) {
  const t = (d) => new Date(d + "T12:00:00").getTime();
  const werte = [...linie.map((p) => p.gesamt), ...extra];
  const lo = Math.min(...werte), hi = Math.max(...werte), t0 = t(von), dt = Math.max(1, t(bis) - t0);
  const x = (d) => (t(d) - t0) / dt * 100, y = (g) => hi === lo ? 50 : (hi - g) / (hi - lo) * 100;
  const teile = linie.map((p, i) => ({...p, x: x(p.am), x2: x(i + 1 < linie.length ? linie[i + 1].am : bis), y: y(p.gesamt), ende: i + 1 < linie.length ? linie[i + 1].am : null}));
  return {teile, lo, hi, y, pfad: teile.map((p, i) => `${i ? "V" + p.y.toFixed(2) + "H" : `M${p.x.toFixed(2)} ${p.y.toFixed(2)}H`}${p.x2.toFixed(2)}`).join("")};
}
function kleineLinie(v) {
  if (!v.linie || v.linie.length < 2) return "";
  const s = stufen(v.linie, v.linie[0].am, today()), l = v.linie;
  const text = `Bester Preis seit ${day(l[0].am)}: zwischen ${eur(s.lo)} und ${eur(s.hi)}`;
  return `<span class="spark" role="img" aria-label="${esc(text)}" data-tip="${esc(text)}"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="${s.pfad}"/></svg><i style="top:${s.teile.at(-1).y}%"></i></span>`;
}

function zielZelle(v) {
  if (v.ziel == null) return `<span class="unk">–</span>`;
  let extra = "";
  if (v.abstand != null) {
    extra = v.ziel_erreicht ? `<div class="sub goal-ok" data-tip="Bester Preis liegt beim oder unter dem Zielpreis">✓ erreicht</div>`
      : v.abstand <= 0 ? `<div class="sub" data-tip="Ohne Versand erreicht; Versandkosten unbekannt">≈ erreicht</div>`
      : `<div class="sub over" data-tip="So viel liegt der beste Preis über dem Ziel">+${eur(v.abstand)}</div>`;
  }
  return `<span class="money">${eur(v.ziel)}</span>${extra}`;
}

/* ------------------------------------------------------------------ Tooltips (data-tip) und Hover-Karten (data-hc)
   Erreichbar mit Maus, Tastatur (Fokus) und Touch (Antippen zeigt, erneutes Antippen woanders schließt). Esc schließt. */
const tip = () => $("#tip"), hc = () => $("#hc");
function place(box, el) {
  const r = el.getBoundingClientRect(), w = box.offsetWidth, h = box.offsetHeight;
  let x = r.left + window.scrollX, y = r.bottom + window.scrollY + 6;
  x = Math.max(8, Math.min(x, window.scrollX + document.documentElement.clientWidth - w - 8));
  if (r.bottom + h + 12 > window.innerHeight && r.top > h + 12) y = r.top + window.scrollY - h - 6;
  box.style.left = x + "px";
  box.style.top = y + "px";
}
let tipTimer, hcTimer;
function zeigeTip(el) {
  const t = tip();
  t.textContent = el.dataset.tip;
  t.hidden = !el.dataset.tip;
  if (!t.hidden) place(t, el);
}
function zeigeKarte(el) {
  const v = S.byId.get(+el.dataset.hc);
  if (!v || !el.isConnected) return;
  const box = hc();
  box.innerHTML = karteHtml(v);
  box.hidden = false;
  place(box, el);
}
function karteHtml(v) {
  const rows = v.preise.map((p) => `<tr><td>${esc(p.shop)}${altName(v, p) ? ` <span class="muted">${esc(altName(v, p))}</span>` : ""}${p.zustand !== "neu" ? ` <span class="muted">${esc(S.stand.zustand[p.zustand])}</span>` : ""}</td><td class="r"><span class="${belegt(v, p) ? "best" : p.veraltet ? "old" : ""}">${eur(p.gesamt)}</span>${p.versand_offen ? " <span class=muted>+ Versand?</span>" : ""}</td><td class="muted">${esc(ago(p.alter))}</td></tr>`).join("");
  return `<b>${esc(v.titel)}</b><div class="muted">${esc(S.stand.status[v.status])} · Priorität ${["", "hoch", "mittel", "niedrig"][v.prio]}${v.kategorie ? " · " + esc(v.kategorie) : ""}${v.menge > 1 ? ` · ${v.gekauft ? `noch ${v.rest} von ` : ""}${v.menge} Stück` : ""}${v.tags.length ? " · " + v.tags.map((t) => "#" + esc(t)).join(" ") : ""}</div>
    ${rows ? `<table>${rows}</table>` : `<p class="muted">Noch kein Preis erfasst.</p>`}
    ${kleineLinie(v)}
    ${[v.ziel != null ? `Ziel ${eur(v.ziel)}` : "", v.start ? `bei Aufnahme ${eur(v.start.gesamt)}` : "", v.tief90 ? `Tief ${S.stand.tief_tage} Tage ${eur(v.tief90.gesamt)}` : "", v.kaufmonat ? `geplant ${monat(v.kaufmonat)}` : ""].filter(Boolean).map((x) => `<div>${esc(x)}</div>`).join("")}
    ${v.notiz ? `<p class="muted">${esc(v.notiz.slice(0, 240))}${v.notiz.length > 240 ? " …" : ""}</p>` : ""}
    <div class="muted">${v.links.length} Link${v.links.length === 1 ? "" : "s"} · Klick öffnet die Einzelheiten</div>`;
}
const schliessen = () => { clearTimeout(tipTimer); clearTimeout(hcTimer); tip().hidden = true; hc().hidden = true; };
document.addEventListener("mouseover", (e) => {
  const t = e.target.closest("[data-tip]");
  if (t) { clearTimeout(tipTimer); tipTimer = setTimeout(() => zeigeTip(t), 250); }
  const c = e.target.closest("[data-hc]");
  if (c && !t) { clearTimeout(hcTimer); hcTimer = setTimeout(() => { if (c.matches(":hover")) zeigeKarte(c); }, 350); }
});
document.addEventListener("mouseout", (e) => {
  const t = e.target.closest("[data-tip]");
  if (t && !t.contains(e.relatedTarget)) { clearTimeout(tipTimer); tip().hidden = true; }
  const c = e.target.closest("[data-hc]");
  if (c && !c.contains(e.relatedTarget)) { clearTimeout(hcTimer); hc().hidden = true; }
});
document.addEventListener("focusin", (e) => {
  const t = e.target.closest("[data-tip]");
  if (t && e.target.matches(":focus-visible")) zeigeTip(t);
  const c = e.target.closest("[data-hc]");
  if (c && e.target.matches(":focus-visible")) zeigeKarte(c);
});
document.addEventListener("focusout", schliessen);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") { schliessen(); $("#thmMenu").hidden = true; } });
document.addEventListener("scroll", schliessen, {passive: true});
// Touch: ein Tippen auf etwas mit Tooltip zeigt ihn (Links und Knöpfe handeln trotzdem)
document.addEventListener("touchstart", (e) => {
  const t = e.target.closest("[data-tip]");
  if (t) zeigeTip(t); else schliessen();
}, {passive: true});

/* ------------------------------------------------------------------ Ansicht hell/dunkel (wie im eShopKompass) */
const THEMES = [["system", "◐", "System"], ["light", "☀", "Hell"], ["dark", "☾", "Dunkel"]];
function themeZeichnen() {
  const cur = local.get("theme", "system");
  $("#thmBtn").textContent = THEMES.find((t) => t[0] === cur)[1];
  $("#thmMenu").innerHTML = THEMES.map(([k, s, n]) => `<button data-act="thmset" data-v="${k}" class="${k === cur ? "on" : ""}">${s} ${n}</button>`).join("");
}
function themeSetzen(k) {
  local.set("theme", k);
  if (k === "system") delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = k;
  themeZeichnen();
}

/* ------------------------------------------------------------------ Navigation */
const VIEWS = [["liste", "Vorhaben"], ["eingang", "Zu prüfen"], ["archiv", "Archiv"], ["einlesen", "Einlesen"], ["einstellungen", "Einstellungen"]];
function navZeichnen() {
  const vs = S.stand ? S.stand.vorhaben : [];
  const n = {
    liste: vs.filter((v) => v.status === "aktiv" || v.status === "spaeter").length,
    eingang: vs.filter((v) => v.pruefen.length).length,
    archiv: vs.filter((v) => !OFFEN.includes(v.status)).length,
  };
  const klingelt = vs.filter((v) => v.klingelt).length;
  document.title = `${klingelt ? `(${klingelt}) ` : ""}Kaufzentrale`;
  const active = S.view === "detail" ? "liste" : S.view;
  $("#nav").innerHTML = VIEWS.map(([k, name]) => `<a href="#${k}" class="${k === active ? "on" : ""}">${name}${n[k] != null ? `<span class="n${k === "eingang" && n[k] ? " w" : ""}">${n[k]}</span>` : ""}</a>`).join("");
}
