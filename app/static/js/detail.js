"use strict";
/* Einzelheiten eines Vorhabens (#v/ID): Preise je Shop mit Verlauf, Links, Angaben bearbeiten */
const SUCHE = [
  ["Geizhals", (q) => `https://geizhals.de/?fs=${q}`],
  ["Idealo", (q) => `https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q=${q}`],
  ["Amazon", (q) => `https://www.amazon.de/s?k=${q}`],
  ["mydealz", (q) => `https://www.mydealz.de/search?q=${q}`],
  ["Google Shopping", (q) => `https://www.google.com/search?tbm=shop&q=${q}`],
];

const SUCHE_EAN = SUCHE.filter(([n]) => n !== "mydealz");
const suchLinks = (liste, q, was) => liste.map(([n, f]) => `<a href="${esc(f(encodeURIComponent(q)))}" target="_blank" rel="noopener noreferrer" data-tip="Öffnet die Suche in einem neuen Tab (${was} geht an diese Seite)">${n}</a>`).join(" · ");

/* Angebotsliste einer Vergleichsseite, so wie sie beim letzten Abruf war */
function angeboteListe(l) {
  if (!l.p_angebote.length) return "";
  const n = l.p_angebote.length;
  return `<details class="grp angebote"><summary>${n} ${n === 1 ? "Angebot" : "Angebote"}</summary><div class="scroll"><table><thead><tr><th>Händler</th><th class="r">Gesamt</th><th class="r">Preis</th><th class="r">Versand</th></tr></thead><tbody>
    ${l.p_angebote.map((a) => `<tr><td>${esc(a.shop)}${a.lieferbar === false ? ` <span class="unk">nicht lieferbar</span>` : ""}</td><td class="r">${a.versand == null ? "≈ " : ""}${eur(a.betrag + (a.versand || 0))}</td><td class="r">${eur(a.betrag)}</td><td class="r">${a.versand == null ? `<span class="unk" data-tip="Versand unbekannt">?</span>` : eur(a.versand)}</td></tr>`).join("")}</tbody></table></div></details>`;
}

const altOptionen = (v, akt) => `<option value="">Vorhaben selbst</option>${v.alternativen.map((a) => `<option value="${a.id}"${a.id === akt ? " selected" : ""}>${esc(a.name)}</option>`).join("")}`;

function alternativenKarte(v) {
  const rows = v.alternativen.map((a) => `<tr${a.zaehlt ? "" : ` class="aus"`}><td><b>${esc(a.name)}</b> <button class="x" data-act="altname" data-id="${a.id}" data-name="${esc(a.name)}" data-tip="Umbenennen" aria-label="Umbenennen">✎</button></td>
    <td class="r">${a.bester ? `<span class="money">${a.bester.versand_offen ? "≈ " : ""}${eur(a.bester.gesamt)}</span><div class="sub">${esc(a.bester.shop)}</div>` : `<span class="unk">–</span>`}</td>
    <td class="r hide-s">${a.tief90 ? eur(a.tief90.gesamt) : `<span class="unk">–</span>`}</td>
    <td class="r"><label class="hint nowrap" data-tip="Ohne Haken ist die Alternative ausgeschieden: ihre Preise zählen nicht und werden nicht mehr abgerufen"><input type="checkbox" data-altzaehlt="${a.id}"${a.zaehlt ? " checked" : ""}> zählt</label></td>
    <td class="r"><button class="x" data-act="altweg" data-id="${a.id}" data-name="${esc(a.name)}" data-tip="Alternative mit ihren Links und Preisen löschen" aria-label="Löschen">×</button></td></tr>`).join("");
  return `<div class="card"><h3 style="margin-top:0">Alternativen</h3>
    ${rows ? `<div class="scroll"><table><thead><tr><th>Produkt</th><th class="r">Bester Preis</th><th class="r hide-s">Tief ${S.stand.tief_tage} Tage</th><th></th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="hint">Das Vorhaben zählt einmal, mit dem besten Preis aller Alternativen, die zählen.</p>` : `<p class="hint">Mehrere Produkte oder Varianten kommen infrage? Jede bekommt hier eigene Links und Preise; das Vorhaben zählt trotzdem einmal.</p>`}
    <form data-form="alternative" class="row" style="margin-top:8px"><input name="name" required maxlength="120" placeholder="Name, z. B. Modell oder Farbe"><input name="url" class="grow" placeholder="https://… (auf Wunsch gleich mit Link)"><button>Alternative hinzufügen</button></form></div>`;
}

function kaeufeKarte(v) {
  const ke = v.kaeufe.find((k) => k.id === kaufEdit) || null;
  if (!ke) kaufEdit = null;
  const rows = v.kaeufe.map((k) => `<tr><td class="nowrap">${esc(day(k.am))}</td><td class="r">${k.menge}×</td><td>${esc([k.artikel, k.shop].filter(Boolean).join(" · "))}${k.notiz ? `<div class="sub">${esc(k.notiz)}</div>` : ""}</td>
    <td class="r">${k.betrag == null ? `<span class="unk" data-tip="Noch kein Betrag eingetragen">?</span>` : eur(k.betrag)}</td><td class="r">${k.cashback ? `− ${eur(k.cashback)}` : `<span class="unk">–</span>`}</td>
    <td class="r">${k.betrag == null ? `<span class="unk">?</span>` : `<b>${eur(k.betrag - (k.cashback || 0))}</b>${k.menge > 1 ? `<div class="sub">${eur(Math.round((k.betrag - (k.cashback || 0)) / k.menge))} je Stück</div>` : ""}`}</td>
    <td class="nowrap r"><button class="x" data-act="kaufedit" data-id="${k.id}" data-tip="Diesen Kauf bearbeiten" aria-label="Kauf bearbeiten">✎</button><button class="x" data-act="kaufweg" data-id="${k.id}" data-tip="Diesen Kauf löschen" aria-label="Kauf löschen">×</button></td></tr>`).join("");
  const w = ke || {menge: v.rest || 1, am: today(), shop: "", artikel: "", notiz: "", betrag: null, cashback: null};
  const offen = ke || (v.kaeufe.length && v.rest > 0);
  return `<div class="card"><div class="row"><h3 style="margin:0">Käufe</h3>${v.menge > 1 || v.gekauft ? `<span class="muted">${v.gekauft} von ${v.menge} gekauft${v.rest ? `, <b>noch ${v.rest}</b>` : ""}</span>` : ""}</div>
    ${rows ? `<div class="scroll"><table><thead><tr><th>Datum</th><th class="r">Menge</th><th>Was und wo</th><th class="r">Bezahlt</th><th class="r">Cashback</th><th class="r">Kosten</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>
      ${v.kaeufe.length > 1 && v.bezahlt != null ? `<p class="hint">Zusammen <b>${eur(kosten(v))}</b>${v.cashback ? ` nach ${eur(v.cashback)} Cashback` : ""}${v.betrag_offen ? ` + ${v.betrag_offen} ohne Betrag` : ""}</p>` : ""}` : ""}
    <details class="grp" data-kauf${offen ? " open" : ""}><summary><b>${ke ? `Kauf vom ${esc(day(ke.am))} bearbeiten` : "Kauf eintragen"}</b></summary>
    <form data-form="kauf" class="form${ke ? " edit" : ""}">
      <label>Menge<input name="menge" type="number" min="1" max="9999" value="${w.menge}" required></label>
      <label>Bezahlt gesamt<input name="betrag" inputmode="decimal" value="${eurIn(w.betrag)}" placeholder="leer = unbekannt" data-tip="Für die ganze Menge, inklusive Versand und vor Cashback"></label>
      <label>Cashback<input name="cashback" inputmode="decimal" value="${eurIn(w.cashback)}" placeholder="leer = keins" data-tip="Betrag, den du zurückbekommst; wird von den Kosten abgezogen"></label>
      <label>Shop<input name="shop" list="shoplist" maxlength="80" value="${esc(w.shop)}"></label>
      <label>Datum<input name="am" type="date" value="${esc(w.am)}" max="${today()}" required></label>
      <label>Was<input name="artikel" list="altlist" maxlength="120" value="${esc(w.artikel)}" placeholder="falls es mehrere gab"><datalist id="altlist">${v.alternativen.map((a) => `<option value="${esc(a.name)}">`).join("")}</datalist></label>
      <label class="wide">Notiz<input name="notiz" maxlength="5000" value="${esc(w.notiz)}"></label>
      <div class="row wide"><button class="primary">${ke ? "Kauf ändern" : "Kauf eintragen"}</button>${ke ? `<button type="button" data-act="kaufeditweg">Abbrechen</button>` : ""}<span class="hint">Ist die ganze Menge gekauft, wandert das Vorhaben ins Archiv.</span></div>
    </form></details></div>`;
}

async function kaufEintragen(form) {
  const f = Object.fromEntries(new FormData(form));
  try {
    const r = await api("/api/kauf/speichern", {...(kaufEdit ? {id: kaufEdit} : {vorhaben: S.arg}), ...f, menge: +f.menge || 1});
    await laden();
    hinweis(r.fertig ? "Alles gekauft, steht jetzt im Archiv" : kaufEdit ? "Kauf geändert" : r.rest ? `Kauf eingetragen, noch ${r.rest}` : "Kauf eingetragen", "ok", 3500, r.zurueck);
    kaufEdit = null;
    detailZeichnen(S.arg);
  } catch (e) { fehler("Kauf")(e); }
}

/* Verlauf des besten Preises, groß: Stufen über die ganze Zeit, Zielpreis gestrichelt. Die Werte stehen auch im „Verlauf“ darunter */
function grosseLinie(v) {
  if (v.linie.length < 2) return "";
  const werte = v.linie.map((p) => p.gesamt), mitZiel = v.ziel != null && v.ziel > Math.min(...werte) * 0.6 && v.ziel < Math.max(...werte) * 1.4;
  const s = stufen(v.linie, v.linie[0].am, today(), mitZiel ? [v.ziel] : []);
  const text = `Bester Preis von ${day(v.linie[0].am)} bis heute, zwischen ${eur(Math.min(...werte))} und ${eur(Math.max(...werte))}`;
  return `<div class="verlauf"><div class="achse"><span>${eur(s.hi)}</span><span>${eur(s.lo)}</span></div>
    <div class="flaeche" role="img" aria-label="${esc(text)}"><svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
      ${mitZiel ? `<line class="ziel" x1="0" x2="100" y1="${s.y(v.ziel)}" y2="${s.y(v.ziel)}"/>` : ""}<path d="${s.pfad}"/></svg>
      ${mitZiel ? `<span class="zieltext${s.y(v.ziel) < 50 ? " unten" : ""}" style="top:${s.y(v.ziel)}%">Ziel</span>` : ""}<i style="top:${s.teile.at(-1).y}%"></i>
      ${s.teile.map((p) => `<b style="left:${p.x}%;width:${Math.max(0.5, p.x2 - p.x)}%" data-tip="${esc(`${p.offen ? "≈ " : ""}${eur(p.gesamt)} bei ${p.shop}\n${p.ende ? `${day(p.am)} bis ${day(p.ende)}` : `seit ${day(p.am)}`}`)}"></b>`).join("")}</div>
    <div class="zeit"><span>${esc(day(v.linie[0].am))}</span><span>heute</span></div></div>`;
}
function kennzahlen(v) {
  const z = (name, p, extra = "") => p ? `<div><span class="muted">${name}</span><b>${p.offen ? "≈ " : ""}${eur(p.gesamt)}</b><span class="sub">${esc(p.shop)} · ${esc(day(p.am))}${extra}</span></div>` : "";
  const seit_ = seitText(v);
  return v.start ? `<div class="zahlen">${z("Bei Aufnahme", v.start, seit_ ? ` · seitdem ${seit_}` : "")}
    ${v.tief90 ? z(`Tief der letzten ${S.stand.tief_tage} Tage`, v.tief90) : ""}
    ${v.tief != null && (!v.tief90 || v.tief < v.tief90.gesamt) ? `<div><span class="muted">Tief insgesamt</span><b>${eur(v.tief)}</b><span class="sub">${esc(day(v.tief_am))}</span></div>` : ""}</div>` : "";
}

let kaufEdit = null;       // Nummer des Kaufs, der gerade im Formular steht
let preisEdit = null;      // Nummer des Preises, der gerade im Formular steht

async function detailZeichnen(id) {
  let v;
  try { v = await api(`/api/vorhaben/${id}`); } catch (e) {
    $("#main").innerHTML = `<p class="banner err">${esc(e.message)}</p><p><a href="#liste">zur Liste</a></p>`;
    return;
  }
  if (S.view !== "detail" || S.arg !== id) return;     // inzwischen woanders hin gewechselt
  const shops = [...new Set([...v.links.map((l) => l.shop), ...v.verlauf.map((p) => p.shop)].filter(Boolean))];
  const pe = v.verlauf.find((p) => p.id === preisEdit) || null;
  if (!pe) preisEdit = null;
  const urls = v.links.map((l) => [l.url, l.shop]);
  if (pe && pe.url && !urls.some(([u]) => u === pe.url)) urls.push([pe.url, pe.shop]);
  const stift = (p) => `<button class="x" data-act="preisedit" data-id="${p.id}" data-tip="Diesen Preis bearbeiten" aria-label="Preis bearbeiten">✎</button>`;
  const aktuell = v.preise.map((p) => {
    const isBest = belegt(v, p);
    return `<tr><td><b>${esc(p.shop)}</b>${zustandChip(p.zustand)}${p.haendler ? `<div class="sub">Angebot von ${esc(p.haendler)}</div>` : ""}${altName(v, p) ? `<div class="sub">${esc(altName(v, p))}</div>` : ""}</td>
      <td class="r"><span class="money ${isBest ? "best" : p.veraltet ? "old" : ""}" data-tip="${esc(`${eur(p.betrag)} + ${p.versand == null ? "Versand unbekannt" : eur(p.versand) + " Versand"}${p.veraltet ? `\nÄlter als ${S.stand.veraltet_tage} Tage: prüfen` : ""}`)}">${isBest ? "★ " : p.versand_offen ? "≈ " : ""}${eur(p.gesamt)}</span></td>
      <td class="r hide-s">${eur(p.betrag)}</td><td class="r hide-s">${p.versand == null ? `<span class="unk" data-tip="Versand unbekannt">?</span>` : p.versand_regel ? `<span data-tip="Nach der Versandregel des Shops (Einstellungen → Automatischer Abruf)">${eur(p.versand)}*</span>` : eur(p.versand)}</td>
      <td class="r nowrap ${p.veraltet ? "old" : ""}">${p.nicht_lieferbar ? `<span class="unk" data-tip="Der Shop meldet: nicht lieferbar. Zählt nicht als bester Preis.">nicht lieferbar</span> ` : ""}${p.quelle === "abruf" ? `<span class="muted" data-tip="${esc(`Automatisch abgerufen, gelesen aus: ${LESER[p.methode] || p.methode || "?"}`)}">⟳</span> ` : ""}${esc(day(p.am))}</td>
      <td>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">öffnen</a>` : ""} ${stift(p)}</td></tr>`;
  }).join("");
  const verlauf = v.verlauf.map((p) => `<tr><td class="nowrap">${esc(day(p.am))}</td><td>${esc(shopName(p))}${zustandChip(p.zustand)}${altName(v, p) ? ` <span class="sub">${esc(altName(v, p))}</span>` : ""}</td><td class="r">${eur(p.betrag)}</td>
      <td class="r">${p.versand == null ? `<span class="unk">?</span>` : eur(p.versand)}</td><td class="sub">${esc(p.notiz)}</td>
      <td class="nowrap">${stift(p)}<button class="x" data-act="preisweg" data-id="${p.id}" data-tip="Diesen Preis löschen">×</button></td></tr>`).join("");
  $("#main").innerHTML = `
    <p class="hint"><a href="#${v.status === "eingang" ? "eingang" : OFFEN.includes(v.status) ? "liste" : "archiv"}">← zurück</a></p>
    <div class="detail-head"><h2>${esc(v.titel)}</h2>${statusChip(v.status)} ${prioMark(v.prio)}
      <span class="grow"></span>
      ${Object.keys(S.stand.status).filter((s) => s !== v.status).map((s) => `<button class="small" data-act="setstatus" data-id="${v.id}" data-v="${s}">${esc(S.stand.status[s])}</button>`).join("")}</div>

    <div class="card"><div class="row"><h3 style="margin:0">Preise</h3><span class="grow"></span>${v.links.length ? `<button class="small" data-act="jetztpruefen" data-id="${v.id}" data-tip="Alle Links dieses Vorhabens nach vorn in die Warteschlange. Ein ruhender Shop wartet trotzdem.">Jetzt abrufen</button>` : ""}</div>
      ${aktuell ? `<div class="scroll"><table><thead><tr><th>Shop</th><th class="r">Gesamt</th><th class="r hide-s">Preis</th><th class="r hide-s">Versand</th><th class="r">Stand</th><th></th></tr></thead><tbody>${aktuell}</tbody></table></div>
        <p class="hint">Je Shop zählt der jüngste Preis, Neuware vor Gebrauchtem. ${v.ziel != null ? `Ziel ${eur(v.ziel)}${v.abstand != null ? (v.ziel_erreicht ? ` · <span class="goal-ok">✓ erreicht</span>` : v.abstand > 0 ? ` · <span class="over">+${eur(v.abstand)} darüber</span>` : " · ohne Versand erreicht") : ""}` : "Kein Zielpreis."}${v.klingelt ? ` <button class="small" data-act="wecker" data-id="${v.id}" data-tip="${esc(WECKER_TIP)}">🔔 Gesehen</button>` : v.wecker != null && v.ziel_erreicht ? ` <span class="muted" data-tip="${esc(WECKER_TIP)}">(Preiswecker abgehakt)</span>` : ""}</p>
        ${kennzahlen(v)}${grosseLinie(v)}`
        : v.preise_aus.length ? `<p class="hint">Alle Preise gehören zu ausgeschiedenen Alternativen.</p>` : `<p class="hint">Noch kein Preis. Unten eintragen, oder auf der Shopseite das Lesezeichen „Seite lesen“ nutzen (siehe Einlesen).</p>`}
      <form data-form="preis" class="form${pe ? " edit" : ""}" style="margin-top:10px">
        ${pe ? `<b class="wide">Preis vom ${esc(day(pe.am))} bei ${esc(pe.shop)} bearbeiten</b>` : ""}
        <label>Shop<input name="shop" list="shoplist" required placeholder="z. B. Amazon" value="${esc(pe ? pe.shop : "")}"><datalist id="shoplist">${shops.map((s) => `<option value="${esc(s)}">`).join("")}</datalist></label>
        <label>Preis<input name="betrag" required inputmode="decimal" placeholder="129,99" value="${pe ? eurIn(pe.betrag) : ""}"></label>
        <label>Versand<input name="versand" inputmode="decimal" placeholder="leer = unbekannt" value="${pe ? eurIn(pe.versand) : ""}" data-tip="0 für versandkostenfrei; leer heißt unbekannt"></label>
        <label>Datum<input name="am" type="date" value="${pe ? pe.am : today()}" max="${today()}"></label>
        <label>Zustand<select name="zustand">${Object.entries(S.stand.zustand).map(([k, n]) => `<option value="${k}"${pe && pe.zustand === k ? " selected" : ""}>${n}</option>`).join("")}</select></label>
        <label>Link<select name="url"><option value="">–</option>${urls.map(([u, s]) => `<option value="${esc(u)}"${pe && pe.url === u ? " selected" : ""}>${esc(s)}: ${esc(u.slice(0, 60))}</option>`).join("")}</select></label>
        ${v.alternativen.length ? `<label>Gehört zu<select name="alternative">${altOptionen(v, pe && pe.alternative)}</select></label>` : ""}
        <label style="justify-content:flex-end"><button class="primary">${pe ? "Preis ändern" : "Preis eintragen"}</button></label>
        ${pe ? `<label style="justify-content:flex-end"><button type="button" data-act="preiseditweg">Abbrechen</button></label>` : ""}
      </form>
      ${verlauf ? `<details class="grp" data-keep="verlauf"><summary><b>Verlauf</b><span class="muted">${v.verlauf.length} Preise</span></summary><div class="scroll"><table><tbody>${verlauf}</tbody></table></div></details>` : ""}
    </div>

    ${alternativenKarte(v)}

    <div class="card"><h3 style="margin-top:0">Links</h3>
      ${v.links.length ? `<ul class="links">${v.links.map((l) => `<li><span class="shop">${esc(l.shop)}</span><a class="u" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(l.url)}">${esc(l.titel || l.url)}</a>${v.alternativen.length ? `<select class="klein" data-linkalt="${l.id}" aria-label="Gehört zu" data-tip="Zu welcher Alternative die Seite gehört; ihre Preise gehen mit">${altOptionen(v, l.alternative)}</select>` : ""}<button class="x" data-act="linkweg" data-id="${l.id}" data-tip="Link entfernen">×</button><div class="sub abruf">${abrufZeile(l)}${angeboteListe(l)}</div></li>`).join("")}</ul>` : `<p class="hint">Noch kein Link.</p>`}
      <form data-form="link" class="row" style="margin-top:8px"><input name="url" class="grow" placeholder="https://… (Shop, Preisvergleich, Test)" required><button>Link hinzufügen</button></form>
      <p class="hint" style="margin-top:8px">Suchen bei: ${suchLinks(SUCHE, v.titel, "der Titel")}${v.ean ? `<br>Nach EAN ${esc(v.ean)}: ${suchLinks(SUCHE_EAN, v.ean, "die EAN")}` : ""}</p>
    </div>

    ${kaeufeKarte(v)}

    <div class="card"><h3 style="margin-top:0">Angaben</h3>
      <form data-form="angaben" class="form">
        <label class="wide">Titel<input name="titel" value="${esc(v.titel)}" required maxlength="300"></label>
        <label>Status<select name="status">${Object.entries(S.stand.status).map(([k, n]) => `<option value="${k}"${k === v.status ? " selected" : ""}>${n}</option>`).join("")}</select></label>
        <label>Priorität<select name="prio">${[1, 2, 3].map((p) => `<option value="${p}"${p === v.prio ? " selected" : ""}>${["", "hoch", "mittel", "niedrig"][p]}</option>`).join("")}</select></label>
        <label>Kategorie<input name="kategorie" value="${esc(v.kategorie)}" list="katlist2" maxlength="80"><datalist id="katlist2">${S.stand.kategorien.map((k) => `<option value="${esc(k)}">`).join("")}</datalist></label>
        <label>Tags<input name="tags" value="${esc(v.tags.join(", "))}" placeholder="mit Komma, z. B. Umzug, Bad" maxlength="800"></label>
        <label>Menge<input name="menge" type="number" min="1" max="9999" value="${v.menge}"></label>
        <label>Zielpreis<input name="ziel" inputmode="decimal" value="${eurIn(v.ziel)}" placeholder="leer = keiner" data-tip="Ab diesem Gesamtpreis (inkl. Versand) würdest du kaufen"></label>
        <label>Schätzpreis<input name="schaetz" inputmode="decimal" value="${eurIn(v.schaetz)}" placeholder="leer = keiner" data-tip="Was es je Stück etwa kostet. Zählt in der Summe, solange noch kein Preis erfasst ist"></label>
        <label>Kaufmonat<select name="kaufmonat"><option value="">–</option>${monatOptionen(v.kaufmonat).map((m) => `<option value="${m}"${m === v.kaufmonat ? " selected" : ""}>${esc(monat(m))}</option>`).join("")}</select></label>
        <label>Wiedervorlage<input name="wieder" type="date" value="${esc(v.wieder || "")}" data-tip="An diesem Tag erscheint das Vorhaben als „fällig“"></label>
        <label class="wide">Notiz<textarea name="notiz" maxlength="5000">${esc(v.notiz)}</textarea></label>
      </form>
      <div class="row" style="margin-top:10px"><button class="primary" data-act="angabenspeichern" data-id="${v.id}">Speichern</button><span class="grow"></span>
        <button data-act="vorhabenweg" data-id="${v.id}" data-tip="Löscht das Vorhaben mit allen Links und Preisen">Vorhaben löschen</button></div>
      <p class="hint">Angelegt ${esc(day(v.angelegt))} · geändert ${esc(day(v.geaendert))}${v.herkunft ? ` · Herkunft: ${esc(v.herkunft)}` : ""}${v.ean ? ` · EAN ${esc(v.ean)}` : ""}</p>
      ${v.gleiche_ean.length ? `<p class="hint"><span class="old">Gleiche EAN</span> wie ${v.gleiche_ean.map((x) => `<a href="#v/${x.id}">${esc(x.titel)}</a>`).join(", ")}: vielleicht doppelt erfasst.</p>` : ""}
    </div>`;
  const ver = $('details[data-keep="verlauf"]');
  if (ver) {
    ver.open = local.get("verlauf.auf", false);
    ver.addEventListener("toggle", () => local.set("verlauf.auf", ver.open));
  }
}

async function preisEintragen(form) {
  const f = Object.fromEntries(new FormData(form));
  try {
    const felder = {shop: f.shop, betrag: f.betrag, versand: f.versand, am: f.am, url: f.url, zustand: f.zustand};
    if ("alternative" in f && (f.alternative || !f.url || preisEdit)) felder.alternative = +f.alternative || null;      // sonst entscheidet der Link
    const r = preisEdit ? await api("/api/preis/aendern", {id: preisEdit, ...felder}) : await api("/api/preis/neu", {vorhaben: S.arg, ...felder});
    await laden();
    hinweis(preisEdit ? "Preis geändert" : "Preis eingetragen", "ok", 3500, r.zurueck);
    preisEdit = null;
    detailZeichnen(S.arg);
  } catch (e) { fehler("Preis")(e); }
}

async function angabenSpeichern(id) {
  const form = $('form[data-form="angaben"]');
  if (!form.reportValidity()) return;
  const f = Object.fromEntries(new FormData(form));
  try {
    const r = await api("/api/vorhaben/speichern", {id, titel: f.titel, status: f.status, prio: +f.prio, kategorie: f.kategorie, menge: +f.menge || 1,
      ziel: f.ziel, schaetz: f.schaetz, kaufmonat: f.kaufmonat || null, wieder: f.wieder || null, notiz: f.notiz, tags: f.tags});
    await laden();
    hinweis("Gespeichert", "ok", 3500, r.zurueck);
    detailZeichnen(id);
  } catch (e) { fehler("Speichern")(e); }
}

/* Stand des automatischen Abrufs für einen Link: eine Zeile unter dem Link */
function abrufZeile(l) {
  const wann = l.p_versuch ? ` <span class="muted" data-tip="${esc(new Date(l.p_versuch).toLocaleString("de-DE"))}">${esc(seit(l.p_versuch))}</span>` : "";
  const leser = l.p_methode ? ` aus ${esc(LESER[l.p_methode] || l.p_methode)}` : "";
  const ruht = l.q_ruht ? ` · <span class="old" data-tip="Nach einer Sperre oder wiederholten Fehlern pausiert der Shop; siehe Einstellungen → Quellen">Shop ${l.q_aus ? "abgeschaltet" : `ruht bis ${esc(new Date(l.q_ruhe_bis).toLocaleString("de-DE", {day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit"}))}`}</span>` : "";
  switch (l.p_zustand) {
    case "ok": return `<span class="goal-ok">✓</span> ${l.p_betrag != null ? `${eur(l.p_betrag)}${l.p_art === "ab" ? " (Bestpreis laut Vergleichsseite)" : ""}${leser}` : esc(l.p_grund)}${wann}${ruht}`;
    case "pruefen": return `<span class="old">Vorschlag ${eur(l.p_betrag)}</span>${l.p_methode === "muster" ? "" : leser} · ${esc(l.p_grund)}${wann}
      <button class="small" data-act="vorschlag" data-id="${l.id}" data-v="1" data-tip="Preis übernehmen. Dieser Leser gilt danach für den Link.">Übernehmen</button>
      <button class="small" data-act="vorschlag" data-id="${l.id}" data-v="0">Verwerfen</button>${ruht}`;
    case "nichts": return `<span class="unk">kein Preis</span> · ${esc(l.p_grund)}${wann}${ruht}`;
    case "gesperrt": case "fehler": return `<span class="over">${l.p_zustand === "gesperrt" ? "gesperrt" : "Fehler"}</span> · ${esc(l.p_grund)}${wann}${ruht}`;
    case "verworfen": return `<span class="unk">Vorschlag verworfen</span>${wann}${ruht}`;
    default: return `<span class="unk">${l.p_faellig === "" ? "in der Warteschlange" : "noch nicht abgerufen"}</span>${ruht}`;
  }
}
