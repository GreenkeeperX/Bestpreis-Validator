"use strict";
/* Reiter Vorhaben, Eingang und Archiv: eine Tabelle, sortierbar über den ganzen gefilterten Bestand, unbekannte Werte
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
  ziel: (v) => v.ziel,
  abstand: (v) => v.abstand,
  wieder: (v) => v.wieder,
  geaendert: (v) => v.geaendert,
  bezahlt: (v) => v.bezahlt,
  gekauft_am: (v) => v.gekauft_am,
};

function listState(view) {
  const def = {q: "", prio: 0, kat: "", sort: view === "archiv" ? "gekauft_am" : "prio", dir: view === "archiv" ? -1 : 1,
               gruppen: false, sub: view === "archiv" ? "alle" : view === "liste" ? "aktiv" : ""};
  S.ls = S.ls || {};
  S.ls[view] = S.ls[view] || Object.assign(def, local.get("ls." + view, {}), {q: ""});
  return S.ls[view];
}
const saveState = (view) => { const {q, ...rest} = S.ls[view]; local.set("ls." + view, rest); };

function filtered(view, st) {
  const q = st.q.trim().toLocaleLowerCase("de");
  return S.stand.vorhaben.filter((v) => {
    if (view === "eingang" && v.status !== "eingang") return false;
    if (view === "liste" && !(st.sub === "alle" ? ["aktiv", "spaeter"] : [st.sub]).includes(v.status)) return false;
    if (view === "archiv" && (OFFEN.includes(v.status) || (st.sub !== "alle" && v.status !== st.sub))) return false;
    if (st.prio && v.prio !== st.prio) return false;
    if (st.kat && (v.kategorie || "—") !== st.kat) return false;
    if (q && ![v.titel, v.notiz, v.kategorie, ...v.links.map((l) => l.url + " " + l.shop)].join(" ").toLocaleLowerCase("de").includes(q)) return false;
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
  if (view === "archiv") return cols.concat([th("bezahlt", "Bezahlt", "r"), th("gekauft_am", "Datum", "r hide-s"), th("kategorie", "Kategorie", "hide-s")]);
  return cols.concat([th("preis", "Bester Preis", "r", "Jüngster Preis je Shop, davon der günstigste inkl. Versand"),
    th("ziel", "Ziel", "r", "Dein Zielpreis; darunter der Abstand des besten Preises"),
    th("wieder", "Wiedervorlage", "r hide-s", "An diesem Tag erscheint das Vorhaben unter „fällig“"),
    th("kategorie", "Kategorie", "hide-s")]);
}

function rowHtml(v, view) {
  const shops = v.links.slice(0, 4).map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(l.url)}">${esc(l.shop || "Link")}</a>`).join("")
    + (v.links.length > 4 ? `<span class="sub">+${v.links.length - 4}</span>` : "");
  const chips = [v.faellig ? `<span class="chip w" data-tip="Wiedervorlage ${esc(day(v.wieder))} erreicht">fällig</span>` : "",
    v.menge > 1 ? `<span class="chip">${v.menge}×</span>` : "",
    v.vorschlaege ? `<span class="chip w" data-tip="Der automatische Abruf hat einen Preis gefunden, der nicht eindeutig war: in den Einzelheiten übernehmen oder verwerfen">Vorschlag</span>` : ""].join(" ");
  const quick = view === "eingang" ? `<div class="row" style="margin-top:4px">
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="aktiv" data-tip="Übernehmen: willst du kaufen">✓ Aktiv</button>
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="spaeter" data-tip="Zurückstellen">Später</button>
      <button class="small" data-act="setstatus" data-id="${v.id}" data-v="verworfen" data-tip="Willst du nicht; ins Archiv">Verwerfen</button></div>` : "";
  const cells = [
    `<td class="cb"><input type="checkbox" data-sel="${v.id}" aria-label="Auswählen"${SEL.has(v.id) ? " checked" : ""}></td>`,
    `<td>${prioMark(v.prio)}</td>`,
    `<td class="t"><a class="name" href="#v/${v.id}" data-hc="${v.id}">${esc(v.titel)}</a> ${chips}<div class="shoplinks">${shops}</div>${quick}</td>`,
    `<td class="hide-s">${statusChip(v.status)}</td>`,
  ];
  if (view === "archiv") {
    cells.push(`<td class="r">${v.bezahlt != null ? `<span class="money">${eur(v.bezahlt)}</span>` : `<span class="unk">–</span>`}</td>`,
      `<td class="r hide-s nowrap">${esc(day(v.gekauft_am || v.geaendert.slice(0, 10)))}</td>`, `<td class="hide-s">${esc(v.kategorie)}</td>`);
  } else {
    cells.push(`<td class="r">${preisZelle(v)}</td>`, `<td class="r">${zielZelle(v)}</td>`,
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

function summeHtml(list, view) {
  if (view === "archiv") {
    const paid = list.filter((v) => v.status === "gekauft" && v.bezahlt != null);
    return `<p class="sum">${list.length} Einträge · bezahlt bekannt: <b>${eur(paid.reduce((s, v) => s + v.bezahlt, 0))}</b> (${paid.length} von ${list.filter((v) => v.status === "gekauft").length} Käufen)</p>`;
  }
  if (view === "eingang") return `<p class="sum">${list.length} ${list.length === 1 ? "Eintrag" : "Einträge"} zum Sichten</p>`;
  const act = list.filter((v) => v.status === "aktiv");
  let known = 0, unknown = 0;
  for (const v of act) {
    const p = v.bester ? v.bester.gesamt : v.ziel;
    if (p == null) unknown++; else known += p * v.menge;
  }
  return `<p class="sum" data-tip="Aktive Vorhaben: bester Preis, sonst Zielpreis, mal Menge. Zurückgestellte zählen nicht.">${list.length} Einträge · Summe aktiv: <b>${eur(known)}</b>${unknown ? ` <span class="unk">+ ${unknown} ohne Preis</span>` : ""}</p>`;
}

function listeZeichnen(view) {
  const st = listState(view);
  const list = sorted(filtered(view, st), st);
  const kats = [...new Set(S.stand.vorhaben.map((v) => v.kategorie || "—"))].sort(COLL.compare);
  const subs = view === "liste" ? [["aktiv", "Aktiv"], ["spaeter", "Zurückgestellt"], ["alle", "Beide"]]
    : view === "archiv" ? [["alle", "Alle"], ["gekauft", "Gekauft"], ["verworfen", "Verworfen"]] : [];
  const faellig = S.stand.vorhaben.filter((v) => v.faellig).length;
  let body;
  if (!list.length) {
    body = `<p class="hint">${S.stand.vorhaben.length ? "Nichts passt zu den Filtern." : view === "archiv" ? "Noch nichts gekauft oder verworfen." : "Noch keine Vorhaben. Oben eintippen oder einen Link einfügen, oder unter „Einlesen“ eine Liste übernehmen."}</p>`;
  } else if (st.gruppen) {
    const groups = new Map();
    list.forEach((v) => { const k = v.kategorie || "—"; if (!groups.has(k)) groups.set(k, []); groups.get(k).push(v); });
    const zu = new Set(local.get("zu." + view, []));
    body = [...groups.keys()].sort((a, b) => (a === "—") - (b === "—") || COLL.compare(a, b)).map((k) =>
      `<details class="grp" data-grp="${esc(k)}"${zu.has(k) ? "" : " open"}><summary><b>${esc(k === "—" ? "Ohne Kategorie" : k)}</b><span class="muted">${groups.get(k).length}</span></summary>${tableHtml(groups.get(k), view, st)}</details>`).join("")
      + (groups.size > 1 ? `<p class="hint"><button class="link" data-act="alleauf">alle aufklappen</button> · <button class="link" data-act="allezu">alle zuklappen</button></p>` : "");
  } else {
    body = tableHtml(list, view, st);
  }
  $("#main").innerHTML = `
    ${view !== "archiv" ? `<form class="quick" data-form="schnell"><input name="text" placeholder="Neues Vorhaben oder Link einfügen und Enter …" aria-label="Neues Vorhaben" autocomplete="off"><button class="primary">Notieren</button></form>` : ""}
    ${view === "liste" && faellig ? `<p class="banner">${faellig} Vorhaben ${faellig === 1 ? "ist" : "sind"} zur Wiedervorlage fällig (Chip „fällig“).</p>` : ""}
    <div class="filters">
      <input type="search" data-f="q" placeholder="Suchen …" value="${esc(st.q)}" aria-label="Suchen">
      ${subs.length ? `<span class="seg">${subs.map(([k, n]) => `<button data-act="sub" data-v="${k}" class="${st.sub === k ? "on" : ""}">${n}</button>`).join("")}</span>` : ""}
      <select data-f="prio" aria-label="Priorität"><option value="0">jede Priorität</option>${[1, 2, 3].map((p) => `<option value="${p}"${st.prio === p ? " selected" : ""}>${["", "hoch", "mittel", "niedrig"][p]}</option>`).join("")}</select>
      <select data-f="kat" aria-label="Kategorie"><option value="">jede Kategorie</option>${kats.map((k) => `<option${st.kat === k ? " selected" : ""}>${esc(k)}</option>`).join("")}</select>
      <label class="hint"><input type="checkbox" data-f="gruppen"${st.gruppen ? " checked" : ""}> nach Kategorie</label>
    </div>
    ${summeHtml(list, view)}
    <div id="tbl">${body}</div>
    <div id="bulk"></div>`;
  bulkZeichnen(view);
}

function bulkZeichnen(view) {
  const box = $("#bulk");
  if (!box) return;
  const ids = [...SEL].filter((id) => S.byId.has(id));
  if (!ids.length) { box.innerHTML = ""; return; }
  box.innerHTML = `<div class="bulk"><b>${ids.length} ausgewählt</b>
    <select data-bulk="status"><option value="">Status setzen …</option>${Object.entries(S.stand.status).map(([k, n]) => `<option value="${k}">${n}</option>`).join("")}</select>
    <select data-bulk="prio"><option value="">Priorität …</option><option value="1">hoch</option><option value="2">mittel</option><option value="3">niedrig</option></select>
    <input data-bulk-kat list="katlist" placeholder="Kategorie …" size="14"><datalist id="katlist">${S.stand.kategorien.map((k) => `<option value="${esc(k)}">`).join("")}</datalist>
    <button class="small" data-act="bulkkat">setzen</button>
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
    hinweis(`${r.geaendert} Vorhaben ${aktion === "loeschen" ? "gelöscht" : "geändert"}`);
  } catch (e) { fehler("Sammelaktion")(e); }
}
