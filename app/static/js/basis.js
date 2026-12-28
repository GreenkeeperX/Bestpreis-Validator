"use strict";
/* Grundlagen: Zustand, Server, Formate, Tooltips, Hover-Karten, Ansicht hell/dunkel. Reihenfolge der Dateien in index.html */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const S = {stand: null, byId: new Map(), view: "liste", arg: null};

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

async function api(path, body) {
  const opt = body === undefined ? {} : {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  const r = await fetch(path, opt);
  let data = null;
  try { data = await r.json(); } catch (e) { /* keine JSON-Antwort */ }
  if (r.status === 401 && data && data.anmeldung) {
    anmeldungZeichnen();
    const e = new Error("Bitte anmelden");
    e.anmeldung = true;
    throw e;
  }
  if (!r.ok) throw new Error((data && data.error) || `Fehler ${r.status}`);
  return data;
}

// marke: vom Server zu einer Änderung; dann steht „Rückgängig“ daneben und der Hinweis bleibt länger
function hinweis(text, art = "ok", ms = 3500, marke = null) {
  const box = $("#hinweis");
  box.innerHTML = `<div class="banner ${art}">${esc(text)}${marke ? ` <button class="small" data-act="zurueck" data-marke="${esc(marke)}">Rückgängig</button>` : ""}</div>`;
  if (marke) ms = 12000;
  clearTimeout(hinweis.t);
  hinweis.t = setTimeout(() => { box.innerHTML = ""; }, ms);
}
const fehler = (was) => (e) => { if (!e.anmeldung) hinweis(`${was}: ${e.message}`, "err", 7000); };

async function laden() {
  S.stand = await api("/api/stand");
  S.byId = new Map(S.stand.vorhaben.map((v) => [v.id, v]));
  S.geladen = Date.now();
  $("#meta").textContent = `${S.stand.vorhaben.filter((v) => OFFEN.includes(v.status)).length} offene Vorhaben · Version ${S.stand.version}`;
  navZeichnen();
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
