"use strict";
/* Reiter Vorhaben, Zu prüfen (#eingang) und Archiv: eine Tabelle, sortierbar über den ganzen gefilterten Bestand, unbekannte Werte
   immer zuletzt, gleiche Werte nach Titel. Auswahl für Sammelaktionen, Gruppen nach Kategorie klappbar (gemerkt). */
const SEL = new Set();
const STATUS_ORDER = {eingang: 0, aktiv: 1, spaeter: 2, gekauft: 3, verworfen: 4};
const COLL = new Intl.Collator("de", {sensitivity: "base", numeric: true});
const SORT_KEYS = {
  prio: (v) => v.prio,
  titel: (v) => v.titel,
  status: (v) => STATUS_ORDER[v.status],
  kategorie: (v) => v.kategorie || null,
  preis: (v) => v.bester ? v.bester.gesamt : null,
  verlauf: (v) => seitAufnahme(v),
  ziel: (v) => v.ziel,
  kaufmonat: (v) => v.kaufmonat,
  abstand: (v) => v.abstand,
  wieder: (v) => v.wieder,
  geaendert: (v) => v.geaendert,
  bezahlt: kosten,
  gekauft_am: (v) => v.gekauft_am,
};

const PRUEFGRUND = {
  eingang: ["Eingang", "Neu, noch nicht gesichtet"],
  ziel: ["Ziel erreicht", "Preiswecker: der beste Preis liegt beim oder unter dem Zielpreis"],
  faellig: ["Fällig", "Wiedervorlage erreicht"],
  vorschlag: ["Vorschlag", "Der Abruf hat einen Preis gefunden, der nicht eindeutig war"],
  monat: ["Kaufmonat vorbei", "Der geplante Kaufmonat liegt zurück: kaufen oder neu planen"],
  lange: ["Lange nicht angesehen", "Seit der eingestellten Frist weder geöffnet noch geändert"],
};
const WECKER_TIP = "Meldet sich erst wieder, wenn der Preis noch weiter fällt oder zwischendurch über dem Ziel lag";
/* Filter zum Zuklappen wie in den Schwesterprojekten: am Handy zu, am PC offen, eine abweichende Wahl merkt sich der Browser. Was
   gerade wirkt, bleibt als Marke sichtbar; die Zahl am Knopf zählt mit */
const SCHMAL = "(max-width:760px)";
const REGLER = `<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" aria-hidden="true"><path d="M2.5 4.5h11M2.5 11.5h11"/><circle cx="10.5" cy="4.5" r="1.8" fill="var(--card)"/><circle cx="5.5" cy="11.5" r="1.8" fill="var(--card)"/></svg>`;
const filterOffen = () => local.get("filter", null) ?? !matchMedia(SCHMAL).matches;
function filterUmschalten() {
  const auf = !filterOffen();
  local.set("filter", auf === !matchMedia(SCHMAL).matches ? null : auf);
}
const FILTER_LEER = {q: "", prio: 0, kat: "", tag: "", her: "", zielok: false};

function listState(view) {
  const def = {...FILTER_LEER, sort: view === "archiv" ? "gekauft_am" : "prio", dir: view === "archiv" ? -1 : 1,
               gruppen: "", sub: view === "archiv" ? "alle" : view === "liste" ? "aktiv" : "alle"};
  S.ls = S.ls || {};
  S.ls[view] = S.ls[view] || Object.assign(def, local.get("ls." + view, {}), {q: ""});
  S.ls[view].sub = S.ls[view].sub || "alle";
  if (typeof S.ls[view].gruppen === "boolean") S.ls[view].gruppen = S.ls[view].gruppen ? "kategorie" : "";      // bis 0.4: nur nach Kategorie
  return S.ls[view];
}
const saveState = (view) => { const {q, ...rest} = S.ls[view]; local.set("ls." + view, rest); };

function filtered(view, st) {
  const q = st.q.trim().toLocaleLowerCase("de");
  return S.stand.vorhaben.filter((v) => {
    if (view === "eingang" && !(st.sub === "alle" ? v.pruefen.length : v.pruefen.includes(st.sub))) return false;
    if (view === "liste" && !(st.sub === "alle" ? ["aktiv", "spaeter"] : [st.sub]).includes(v.status)) return false;
    if (view === "archiv" && (OFFEN.includes(v.status) || (st.sub !== "alle" && v.status !== st.sub))) return false;
    if (st.prio && v.prio !== st.prio) return false;
    if (st.kat && (v.kategorie || "—") !== st.kat) return false;
    if (st.tag && !v.tags.includes(st.tag)) return false;
    if (st.her && (v.herkunft || "—") !== st.her) return false;
    if (st.zielok && view !== "archiv" && !v.ziel_erreicht) return false;
    if (q && ![v.titel, v.notiz, v.kategorie, ...v.alternativen.map((a) => a.name), v.tags.map((t) => "#" + t).join(" "), ...v.links.map((l) => l.url + " " + l.shop)].join(" ").toLocaleLowerCase("de").includes(q)) return false;
    return true;
  });
}

function sorted(list, st) {
  const key = SORT_KEYS[st.sort] || SORT_KEYS.prio;
  return list.slice().sort((a, b) => {
    const x = key(a), y = key(b);
    if (x == null && y != null) return 1;            // unbekannt in beiden Richtungen zuletzt
    if (y == null && x != null) return -1;
    let c = x == null ? 0 : typeof x === "string" ? COLL.compare(x, y) : x - y;
    c *= st.dir;
    return c || COLL.compare(a.titel, b.titel) || a.id - b.id;
  });
}

function columns(view) {
  const th = (k, name, cls = "", t = "") => [k, name, cls, t];
  const cols = [th("prio", "", "", "Priorität"), th("titel", "Vorhaben"), th("status", "Status", "hide-s")];
  if (view === "archiv") return cols.concat([th("bezahlt", "Bezahlt", "r", "Alle Käufe zusammen, abzüglich Cashback"), th("gekauft_am", "Datum", "r hide-s"), th("kategorie", "Kategorie", "hide-s")]);
  return cols.concat([th("preis", "Bester Preis", "r", "Jüngster Preis je Shop, davon der günstigste inkl. Versand"),
    th("verlauf", "Verlauf", "r hide-m", `Bester Preis der letzten ${S.stand.tief_tage} Tage und Änderung seit der Aufnahme`),
    th("ziel", "Ziel", "r", "Dein Zielpreis; darunter der Abstand des besten Preises"),
    th("kaufmonat", "Geplant", "r hide-m", "Kaufmonat, den du dir vorgenommen hast"),
    th("wieder", "Wiedervorlage", "r hide-s", "An diesem Tag erscheint das Vorhaben unter „fällig“"),
    th("kategorie", "Kategorie", "hide-s")]);
}

function rowHtml(v, view) {
  const shops = v.links.slice(0, 4).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(l.url)}">${esc(l.shop || "Link")}</a>`).join("")
    + (v.links.length > 4 ? `<span class="sub">+${v.links.length - 4}</span>` : "");
  const chips = [v.klingelt ? `<span class="chip go" data-tip="${esc(PRUEFGRUND.ziel[1])}">🔔 Ziel erreicht</span>` : "",
    v.faellig ? `<span class="chip w" data-tip="Wiedervorlage ${esc(day(v.wieder))} erreicht">fällig</span>` : "",
    v.gekauft && !OFFEN.includes(v.status) && v.rest ? `<span class="chip">${v.gekauft} von ${v.menge}</span>` : v.gekauft && OFFEN.includes(v.status) ? `<span class="chip" data-tip="${v.gekauft} von ${v.menge} gekauft">noch ${v.rest} von ${v.menge}</span>` : v.menge > 1 ? `<span class="chip">${v.menge}×</span>` : "",
    v.alternativen.length ? `<span class="chip" data-tip="${esc(v.alternativen.map((a) => a.name + (a.zaehlt ? "" : " (ausgeschieden)")).join("\n"))}">${v.alternativen.length} ${v.alternativen.length === 1 ? "Alternative" : "Alternativen"}</span>` : "",
    v.vorschlaege ? `<span class="chip w" data-tip="Der automatische Abruf hat einen Preis gefunden, der nicht eindeutig war: in den Einzelheiten übernehmen oder verwerfen">Vorschlag</span>` : "",
    view === "eingang" && v.pruefen.includes("lange") ? `<span class="chip w" data-tip="${esc(PRUEFGRUND.lange[1])}">lange nicht angesehen</span>` : "",
    tagChips(v.tags)].join(" ");
  const grund = view === "eingang" ? v.pruefen : [];
  const quick = grund.includes("eingang") ? `<div class="row" style="margin-top:4px">
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="aktiv" data-tip="Übernehmen: willst du kaufen">✓ Aktiv</button>
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="spaeter" data-tip="Zurückstellen">Später</button>
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="verworfen" data-tip="Willst du nicht; ins Archiv">Verwerfen</button></div>`
    : grund.length ? `<div class="row" style="margin-top:4px">${grund.includes("ziel") ? `
      <button class="small" data-act="wecker" data-id="${v.id}" data-tip="${esc(WECKER_TIP)}">✓ Gesehen</button>` : ""}${grund.includes("monat") ? `
      <button class="small" data-act="kaufmonat" data-id="${v.id}" data-v="${monatPlus(0)}">${esc(monat(monatPlus(0)))}</button>
      <button class="small" data-act="kaufmonat" data-id="${v.id}" data-v="${monatPlus(1)}">${esc(monat(monatPlus(1)))}</button>
      <button class="small" data-act="kaufmonat" data-id="${v.id}" data-v="" data-tip="Kaufmonat löschen">Ohne Monat</button>` : ""}${grund.includes("faellig") ? `
      <button class="small" data-act="wieder" data-id="${v.id}" data-v="" data-tip="Wiedervorlage löschen">✓ Erledigt</button>
      <button class="small" data-act="wieder" data-id="${v.id}" data-v="30" data-tip="Wiedervorlage in 30 Tagen">In 30 Tagen</button>` : ""}${grund.includes("lange") ? `
      <button class="small" data-act="gesehen" data-id="${v.id}" data-tip="Passt noch so; die Frist beginnt neu">✓ Passt noch</button>
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="verworfen" data-tip="Willst du nicht mehr; ins Archiv">Verwerfen</button>` : ""}${grund.includes("vorschlag") ? `
      <a class="btn small" href="#v/${v.id}" data-tip="In den Einzelheiten übernehmen oder verwerfen">Vorschlag ansehen</a>` : ""}</div>` : "";
  const cells = [
    `<td class="cb"><input type="checkbox" data-sel="${v.id}" aria-label="Auswählen"${SEL.has(v.id) ? " checked" : ""}></td>`,
    `<td>${prioMark(v.prio)}</td>`,
    `<td class="t"><a class="name" href="#v/${v.id}" data-hc="${v.id}">${esc(v.titel)}</a> ${chips}<div class="shoplinks">${shops}</div>${quick}</td>`,
    `<td class="hide-s">${statusChip(v.status)}</td>`,
  ];
  if (view === "archiv") {
    cells.push(`<td class="r">${v.bezahlt != null ? `<span class="money">${eur(kosten(v))}</span>` : `<span class="unk">–</span>`}${v.cashback ? `<div class="sub">nach ${eur(v.cashback)} Cashback</div>` : ""}${v.betrag_offen && v.kaeufe.length > 1 ? `<div class="sub">+ ${v.betrag_offen} ohne Betrag</div>` : ""}</td>`,
      `<td class="r hide-s nowrap">${esc(day(v.gekauft_am || v.geaendert.slice(0, 10)))}</td>`, `<td class="hide-s">${esc(v.kategorie)}</td>`);
  } else {
    cells.push(`<td class="r">${preisZelle(v)}</td>`, `<td class="r hide-m nowrap">${kleineLinie(v)}<div class="sub">${seitText(v)}</div></td>`, `<td class="r">${zielZelle(v)}</td>`,
      `<td class="r hide-m nowrap">${v.kaufmonat ? `<span class="${v.kaufmonat < monatPlus(0) ? "old" : ""}">${esc(monat(v.kaufmonat, "short"))}</span>` : `<span class="unk">–</span>`}</td>`,
      `<td class="r hide-s nowrap">${v.wieder ? `<span class="${v.faellig ? "old" : ""}">${esc(day(v.wieder))}</span>` : `<span class="unk">–</span>`}</td>`,
      `<td class="hide-s">${esc(v.kategorie)}</td>`);
  }
  return `<tr>${cells.join("")}</tr>`;
}

function tableHtml(list, view, st) {
  const head = columns(view).map(([k, name, cls, t]) => {
    const on = st.sort === k;
    return `<th data-sort="${k}" class="${cls}" tabindex="0" aria-sort="${on ? (st.dir > 0 ? "ascending" : "descending") : "none"}"${t ? ` data-tip="${esc(t)}"` : ""}>${name}${on ? `<span class="sa">${st.dir > 0 ? "▲" : "▼"}</span>` : ""}</th>`;
  }).join("");
  return `<div class="scroll"><table><thead><tr><th class="cb"><input type="checkbox" data-selall aria-label="Alle auswählen"></th>${head}</tr></thead>
    <tbody>${list.map((v) => rowHtml(v, view)).join("")}</tbody></table></div>`;
}

function summe(list) {
  let known = 0, unknown = 0;
  for (const v of list) {
    const p = v.bester ? v.bester.gesamt : v.schaetz ?? v.ziel;
    if (p == null) unknown++; else known += p * v.rest;
  }
  return {known, unknown};
}

/* Preiswecker oben in der Liste: höchstens fünf, der Rest steht unter „Zu prüfen“ */
function weckerHtml() {
  const l = S.stand.vorhaben.filter((v) => v.klingelt).sort((a, b) => a.prio - b.prio || COLL.compare(a.titel, b.titel));
  if (!l.length) return "";
  return `<div class="banner ok wecker"><b>🔔 Zielpreis erreicht</b><ul>${l.slice(0, 5).map((v) => `<li><a href="#v/${v.id}">${esc(v.titel)}</a>
      <span>${eur(v.bester.gesamt)} bei ${esc(shopName(v.bester))}${altName(v, v.bester) ? ` (${esc(altName(v, v.bester))})` : ""}${zustandChip(v.bester.zustand)} · Ziel ${eur(v.ziel)}</span>
      <button class="small" data-act="wecker" data-id="${v.id}" data-tip="${esc(WECKER_TIP)}">Gesehen</button></li>`).join("")}</ul>
    ${l.length > 5 ? `<a href="#eingang" data-act="zuziel">alle ${l.length} ansehen</a>` : ""}</div>`;
}

function summeHtml(list, view) {
  if (view === "archiv") {
    const paid = list.filter((v) => v.status === "gekauft" && v.bezahlt != null);
    const cb = paid.reduce((s, v) => s + (v.cashback || 0), 0);
    return `<p class="sum">${list.length} Einträge · bezahlt bekannt: <b>${eur(paid.reduce((s, v) => s + kosten(v), 0))}</b>${cb ? ` nach ${eur(cb)} Cashback` : ""} (${paid.length} von ${list.filter((v) => v.status === "gekauft").length} gekauften Vorhaben)</p>`;
  }
  if (view === "eingang") return `<p class="sum">${list.length} Vorhaben zu prüfen</p>`;
  const {known, unknown} = summe(list.filter((v) => v.status === "aktiv"));
  return `<p class="sum" data-tip="Aktive Vorhaben: bester Preis, sonst Schätzpreis, sonst Zielpreis, mal Menge, die noch fehlt. Zurückgestellte zählen nicht.">${list.length} Einträge · Summe aktiv: <b>${eur(known)}</b>${unknown ? ` <span class="unk">+ ${unknown} ohne Preis</span>` : ""}</p>`;
}

function listeZeichnen(view) {
  const st = listState(view);
  const kats = [...new Set(S.stand.vorhaben.map((v) => v.kategorie || "—"))].sort(COLL.compare);
  const subs = view === "liste" ? [["aktiv", "Aktiv"], ["spaeter", "Zurückgestellt"], ["alle", "Beide"]]
    : view === "archiv" ? [["alle", "Alle"], ["gekauft", "Gekauft"], ["verworfen", "Verworfen"]]
    : [["alle", "Alle"], ...Object.entries(PRUEFGRUND).map(([k, [n]]) => [k, `${n} ${S.stand.vorhaben.filter((v) => v.pruefen.includes(k)).length}`])];
  const tags = [...new Set(S.stand.vorhaben.flatMap((v) => v.tags))].sort(COLL.compare);
  const her = [...new Set(S.stand.vorhaben.map((v) => v.herkunft || "—"))].sort(COLL.compare);
  // Ein gemerkter Filter, dessen Tag, Kategorie oder Herkunft es nicht mehr gibt, würde sonst unsichtbar alles ausblenden
  if (st.tag && !tags.includes(st.tag)) st.tag = "";
  if (st.kat && !kats.includes(st.kat)) st.kat = "";
  if (st.her && !her.includes(st.her)) st.her = "";
  const list = sorted(filtered(view, st), st);
  const nZiel = filtered(view, {...st, zielok: true}).length;
  const gefiltert = Object.keys(FILTER_LEER).some((k) => st[k]);
  const faellig = S.stand.vorhaben.filter((v) => v.faellig).length;
  const offen = filterOffen();
  const wirkt = [st.prio && ["prio", `Priorität ${["", "hoch", "mittel", "niedrig"][st.prio]}`], st.kat && ["kat", st.kat === "—" ? "ohne Kategorie" : st.kat], st.tag && ["tag", "#" + st.tag],
    st.her && ["her", st.her === "—" ? "von Hand" : st.her], st.zielok && view !== "archiv" && ["zielok", "Ziel erreicht"]].filter(Boolean);
  let body, klappbar = false;
  if (!list.length) {
    body = `<p class="hint">${gefiltert ? "Nichts passt zu den Filtern." : view === "eingang" ? "Nichts zu prüfen." : S.stand.vorhaben.length && view === "liste" ? "Hier steht gerade nichts." : view === "archiv" ? "Noch nichts gekauft oder verworfen." : "Noch keine Vorhaben. Oben eintippen oder einen Link einfügen, oder unter „Einlesen“ eine Liste übernehmen."}</p>`;
  } else if (st.gruppen) {
    const groups = new Map();
    const nachMonat = st.gruppen === "kaufmonat";
    const name = (k) => k === "—" ? (nachMonat ? "Ohne Kaufmonat" : "Ohne Kategorie") : nachMonat ? monat(k) : k;
    const geld = (l) => { const {known, unknown} = summe(l); return nachMonat ? ` · ${eur(known)}${unknown ? ` + ${unknown} ohne Preis` : ""}` : ""; };
    list.forEach((v) => { const k = v[st.gruppen] || "—"; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(v); });
    const zu = new Set(local.get("zu." + view, []));
    body = [...groups.keys()].sort((a, b) => (a === "—") - (b === "—") || COLL.compare(a, b)).map((k) =>
      `<details class="grp" data-grp="${esc(k)}"${zu.has(k) ? "" : " open"}><summary><b>${esc(name(k))}</b><span class="muted">${groups.get(k).length}${geld(groups.get(k))}</span></summary>${tableHtml(groups.get(k), view, st)}</details>`).join("");
    klappbar = groups.size > 1;
  } else {
    body = tableHtml(list, view, st);
  }
  $("#main").innerHTML = `
    ${view !== "archiv" ? `<form class="quick" data-form="schnell"><input name="text" placeholder="Neues Vorhaben oder Link einfügen und Enter …" aria-label="Neues Vorhaben" autocomplete="off"><button class="primary">Notieren</button></form>` : ""}
    ${view === "liste" ? weckerHtml() : ""}
    ${view === "liste" && faellig ? `<p class="banner">${faellig} Vorhaben ${faellig === 1 ? "ist" : "sind"} zur Wiedervorlage fällig: <a href="#eingang" data-act="zufaellig">ansehen</a></p>` : ""}
    <div class="filters">
      <input type="search" data-f="q" placeholder="Suchen …" value="${esc(st.q)}" aria-label="Suchen">
      ${subs.length ? `<span class="seg">${subs.map(([k, n]) => `<button data-act="sub" data-v="${k}" class="${st.sub === k ? "on" : ""}">${n}</button>`).join("")}</span>` : ""}
      <button class="gfbtn" data-act="filterauf" aria-expanded="${offen}" aria-controls="gfold">${REGLER}Filter${wirkt.length ? ` <span class="cnt">${wirkt.length}</span>` : ""}</button>
      <select data-f="gruppen" aria-label="Gruppieren">${[["", "Keine Gruppen"], ["kategorie", "Nach Kategorie"], ...(view === "archiv" ? [] : [["kaufmonat", "Nach Kaufmonat"]])].map(([k, n]) => `<option value="${k}"${st.gruppen === k ? " selected" : ""}>${n}</option>`).join("")}</select>
      ${klappbar ? foldIcons() : ""}
    </div>
    <div class="filters" id="gfold"${offen ? "" : " hidden"}>
      <select data-f="prio" aria-label="Priorität"><option value="0">jede Priorität</option>${[1, 2, 3].map((p) => `<option value="${p}"${st.prio === p ? " selected" : ""}>${["", "hoch", "mittel", "niedrig"][p]}</option>`).join("")}</select>
      <select data-f="kat" aria-label="Kategorie"><option value="">jede Kategorie</option>${kats.map((k) => `<option${st.kat === k ? " selected" : ""}>${esc(k)}</option>`).join("")}</select>
      ${tags.length ? `<select data-f="tag" aria-label="Tag"><option value="">jeder Tag</option>${tags.map((t) => `<option value="${esc(t)}"${st.tag === t ? " selected" : ""}>#${esc(t)}</option>`).join("")}</select>` : ""}
      ${her.length > 1 ? `<select data-f="her" aria-label="Herkunft"><option value="">jede Herkunft</option>${her.map((h) => `<option value="${esc(h)}"${st.her === h ? " selected" : ""}>${esc(h === "—" ? "von Hand" : h)}</option>`).join("")}</select>` : ""}
      ${view !== "archiv" ? `<label class="hint" data-tip="Bester Preis mit bekanntem Versand liegt beim oder unter dem Zielpreis"><input type="checkbox" data-f="zielok"${st.zielok ? " checked" : ""}> Ziel erreicht (${nZiel})</label>` : ""}
      ${view === "eingang" ? `<label class="hint">lange nicht angesehen: <select data-pruef aria-label="Frist">${[...new Set([0, 14, 30, 60, 90, 180, S.stand.pruef_tage])].sort((a, b) => a - b).map((t) => `<option value="${t}"${t === S.stand.pruef_tage ? " selected" : ""}>${t ? `ab ${t} Tagen` : "aus"}</option>`).join("")}</select></label>` : ""}
    </div>
    ${gefiltert ? `<div class="filters">${wirkt.map(([k, t]) => `<button class="chip" data-act="filtereins" data-k="${k}" data-tip="Diesen Filter entfernen">${esc(t)} ✕</button>`).join("")}<button class="link hint" data-act="filterweg">alle Filter zurücksetzen</button></div>` : ""}
    ${summeHtml(list, view)}
    <div id="tbl">${body}</div>
    <div id="bulk"></div>`;
  bulkZeichnen(view);
  foldSync();
}

function bulkZeichnen(view) {
  const box = $("#bulk");
  if (!box) return;
  const ids = [...SEL].filter((id) => S.byId.has(id));
  if (!ids.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="bulk"><b>${ids.length} ausgewählt</b>
    <select data-bulk="status"><option value="">Status setzen …</option>${Object.entries(S.stand.status).map(([k, n]) => `<option value="${k}">${n}</option>`).join("")}</select>
    <select data-bulk="prio"><option value="">Priorität …</option><option value="1">hoch</option><option value="2">mittel</option><option value="3">niedrig</option></select>
    <select data-bulk="kaufmonat"><option value="">Kaufmonat …</option><option value="-">ohne</option>${monatOptionen().map((m) => `<option value="${m}">${esc(monat(m))}</option>`).join("")}</select>
    <input data-bulk-kat list="katlist" placeholder="Kategorie …" size="14"><datalist id="katlist">${S.stand.kategorien.map((k) => `<option value="${esc(k)}">`).join("")}</datalist>
    <button class="small" data-act="bulkkat">setzen</button>
    <input data-bulk-tag list="taglist" placeholder="Tag …" aria-label="Tag" size="12"><datalist id="taglist">${[...new Set(S.stand.vorhaben.flatMap((v) => v.tags))].map((t) => `<option value="${esc(t)}">`).join("")}</datalist>
    <button class="small" data-act="bulktag" data-v="tag_dazu">dazu</button><button class="small" data-act="bulktag" data-v="tag_weg">weg</button>
    <button class="small" data-act="bulkdel" data-tip="Löscht die ausgewählten Vorhaben mit Links und Preisen">Löschen</button>
    <button class="link" data-act="selnone">Auswahl aufheben</button></div>`;
}

async function sammel(aktion, wert) {
  const ids = [...SEL].filter((id) => S.byId.has(id));
  if (!ids.length) return;
  if (aktion === "loeschen" && !confirm(`${ids.length} Vorhaben mit allen Links und Preisen löschen?`)) return;
  try {
    const r = await api("/api/vorhaben/sammel", {ids, aktion, wert});
    SEL.clear();
    await laden();
    zeichnen();
    hinweis(`${r.geaendert} Vorhaben ${aktion === "loeschen" ? "gelöscht" : "geändert"}`, "ok", 3500, r.zurueck);
  } catch (e) { fehler("Sammelaktion")(e); }
}
