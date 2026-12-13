"use strict";
/* Einzelheiten eines Vorhabens (#v/ID): Preise je Shop mit Verlauf, Links, Angaben bearbeiten */
const SUCHE = [
  ["Geizhals", (q) => `https://geizhals.de/?fs=${q}`],
  ["Idealo", (q) => `https://www.idealo.de/preisvergleich/MainSearchProductCategory.html?q=${q}`],
  ["Amazon", (q) => `https://www.amazon.de/s?k=${q}`],
  ["mydealz", (q) => `https://www.mydealz.de/search?q=${q}`],
  ["Google Shopping", (q) => `https://www.google.com/search?tbm=shop&q=${q}`],
];

async function detailZeichnen(id) {
  let v;
  try { v = await api(`/api/vorhaben/${id}`); } catch (e) {
    $("#main").innerHTML = `<p class="banner err">${esc(e.message)}</p><p><a href="#liste">zur Liste</a></p>`;
    return;
  }
  if (S.view !== "detail" || S.arg !== id) return;     // inzwischen woanders hin gewechselt
  const shops = [...new Set([...v.links.map((l) => l.shop), ...v.verlauf.map((p) => p.shop)].filter(Boolean))];
  const q = encodeURIComponent(v.titel);
  const aktuell = v.preise.map((p) => {
    const isBest = v.bester && p.id === v.bester.id && !p.versand_offen && !p.veraltet;
    return `<tr><td><b>${esc(p.shop)}</b></td>
      <td class="r"><span class="money ${isBest ? "best" : p.veraltet ? "old" : ""}" data-tip="${esc(`${eur(p.betrag)} + ${p.versand == null ? "Versand unbekannt" : eur(p.versand) + " Versand"}${p.veraltet ? `\nÄlter als ${S.stand.veraltet_tage} Tage: prüfen` : ""}`)}">${isBest ? "★ " : p.versand_offen ? "≈ " : ""}${eur(p.gesamt)}</span></td>
      <td class="r hide-s">${eur(p.betrag)}</td><td class="r hide-s">${p.versand == null ? `<span class="unk" data-tip="Versand unbekannt">?</span>` : eur(p.versand)}</td>
      <td class="r nowrap ${p.veraltet ? "old" : ""}">${esc(day(p.am))}</td>
      <td>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener noreferrer">öffnen</a>` : ""}</td></tr>`;
  }).join("");
  const verlauf = v.verlauf.map((p) => `<tr><td class="nowrap">${esc(day(p.am))}</td><td>${esc(p.shop)}</td><td class="r">${eur(p.betrag)}</td>
      <td class="r">${p.versand == null ? `<span class="unk">?</span>` : eur(p.versand)}</td><td class="sub">${esc(p.notiz)}</td>
      <td><button class="x" data-act="preisweg" data-id="${p.id}" data-tip="Diesen Preis löschen">×</button></td></tr>`).join("");
  $("#main").innerHTML = `
    <p class="hint"><a href="#${v.status === "eingang" ? "eingang" : OFFEN.includes(v.status) ? "liste" : "archiv"}">← zurück</a></p>
    <div class="detail-head"><h2>${esc(v.titel)}</h2>${statusChip(v.status)} ${prioMark(v.prio)}
      <span class="grow"></span>
      ${Object.keys(S.stand.status).filter((s) => s !== v.status).map((s) => `<button class="small" data-act="setstatus" data-id="${v.id}" data-v="${s}">${esc(S.stand.status[s])}</button>`).join("")}</div>

    <div class="card"><h3 style="margin-top:0">Preise</h3>
      ${aktuell ? `<div class="scroll"><table><thead><tr><th>Shop</th><th class="r">Gesamt</th><th class="r hide-s">Preis</th><th class="r hide-s">Versand</th><th class="r">Stand</th><th></th></tr></thead><tbody>${aktuell}</tbody></table></div>
        <p class="hint">Je Shop zählt der jüngste Preis. ${v.ziel != null ? `Ziel ${eur(v.ziel)}${v.abstand != null ? (v.ziel_erreicht ? ` · <span class="goal-ok">✓ erreicht</span>` : v.abstand > 0 ? ` · <span class="over">+${eur(v.abstand)} darüber</span>` : " · ohne Versand erreicht") : ""}` : "Kein Zielpreis."}${v.tief != null ? ` · Tief bisher ${eur(v.tief)}` : ""}</p>`
        : `<p class="hint">Noch kein Preis. Unten eintragen, oder auf der Shopseite das Lesezeichen „Seite lesen“ nutzen (siehe Einlesen).</p>`}
      <form data-form="preis" class="form" style="margin-top:10px">
        <label>Shop<input name="shop" list="shoplist" required placeholder="z. B. Amazon"><datalist id="shoplist">${shops.map((s) => `<option value="${esc(s)}">`).join("")}</datalist></label>
        <label>Preis<input name="betrag" required inputmode="decimal" placeholder="129,99"></label>
        <label>Versand<input name="versand" inputmode="decimal" placeholder="leer = unbekannt" data-tip="0 für versandkostenfrei; leer heißt unbekannt"></label>
        <label>Datum<input name="am" type="date" value="${today()}" max="${today()}"></label>
        <label>Link<select name="url"><option value="">–</option>${v.links.map((l) => `<option value="${esc(l.url)}">${esc(l.shop)}: ${esc(l.url.slice(0, 60))}</option>`).join("")}</select></label>
        <label style="justify-content:flex-end"><button class="primary">Preis eintragen</button></label>
      </form>
      ${verlauf ? `<details class="grp" data-keep="verlauf"><summary><b>Verlauf</b><span class="muted">${v.verlauf.length} Preise</span></summary><div class="scroll"><table><tbody>${verlauf}</tbody></table></div></details>` : ""}
    </div>

    <div class="card"><h3 style="margin-top:0">Links</h3>
      ${v.links.length ? `<ul class="links">${v.links.map((l) => `<li><span class="shop">${esc(l.shop)}</span><a class="u" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(l.url)}">${esc(l.titel || l.url)}</a><button class="x" data-act="linkweg" data-id="${l.id}" data-tip="Link entfernen">×</button></li>`).join("")}</ul>` : `<p class="hint">Noch kein Link.</p>`}
      <form data-form="link" class="row" style="margin-top:8px"><input name="url" class="grow" placeholder="https://… (Shop, Preisvergleich, Test)" required><button>Link hinzufügen</button></form>
      <p class="hint" style="margin-top:8px">Suchen bei: ${SUCHE.map(([n, f]) => `<a href="${esc(f(q))}" target="_blank" rel="noopener noreferrer" data-tip="Öffnet die Suche nach dem Titel in einem neuen Tab (der Titel geht an diese Seite)">${n}</a>`).join(" · ")}</p>
    </div>

    <div class="card"><h3 style="margin-top:0">Angaben</h3>
      <form data-form="angaben" class="form">
        <label class="wide">Titel<input name="titel" value="${esc(v.titel)}" required maxlength="300"></label>
        <label>Status<select name="status">${Object.entries(S.stand.status).map(([k, n]) => `<option value="${k}"${k === v.status ? " selected" : ""}>${n}</option>`).join("")}</select></label>
        <label>Priorität<select name="prio">${[1, 2, 3].map((p) => `<option value="${p}"${p === v.prio ? " selected" : ""}>${["", "hoch", "mittel", "niedrig"][p]}</option>`).join("")}</select></label>
        <label>Kategorie<input name="kategorie" value="${esc(v.kategorie)}" list="katlist2" maxlength="80"><datalist id="katlist2">${S.stand.kategorien.map((k) => `<option value="${esc(k)}">`).join("")}</datalist></label>
        <label>Menge<input name="menge" type="number" min="1" max="9999" value="${v.menge}"></label>
        <label>Zielpreis<input name="ziel" inputmode="decimal" value="${eurIn(v.ziel)}" placeholder="leer = keiner" data-tip="Ab diesem Gesamtpreis (inkl. Versand) würdest du kaufen"></label>
        <label>Wiedervorlage<input name="wieder" type="date" value="${esc(v.wieder || "")}" data-tip="An diesem Tag erscheint das Vorhaben als „fällig“"></label>
        <label>Bezahlt<input name="bezahlt" inputmode="decimal" value="${eurIn(v.bezahlt)}" placeholder="nach dem Kauf"></label>
        <label>Gekauft am<input name="gekauft_am" type="date" value="${esc(v.gekauft_am || "")}"></label>
        <label class="wide">Notiz<textarea name="notiz" maxlength="5000">${esc(v.notiz)}</textarea></label>
      </form>
      <div class="row" style="margin-top:10px"><button class="primary" data-act="angabenspeichern" data-id="${v.id}">Speichern</button><span class="grow"></span>
        <button data-act="vorhabenweg" data-id="${v.id}" data-tip="Löscht das Vorhaben mit allen Links und Preisen">Vorhaben löschen</button></div>
      <p class="hint">Angelegt ${esc(day(v.angelegt))} · geändert ${esc(day(v.geaendert))}</p>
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
    await api("/api/preis/neu", {vorhaben: S.arg, shop: f.shop, betrag: f.betrag, versand: f.versand, am: f.am, url: f.url});
    await laden();
    hinweis("Preis eingetragen");
    detailZeichnen(S.arg);
  } catch (e) { fehler("Preis")(e); }
}

async function angabenSpeichern(id) {
  const form = $('form[data-form="angaben"]');
  if (!form.reportValidity()) return;
  const f = Object.fromEntries(new FormData(form));
  try {
    await api("/api/vorhaben/speichern", {id, titel: f.titel, status: f.status, prio: +f.prio, kategorie: f.kategorie, menge: +f.menge || 1,
      ziel: f.ziel, wieder: f.wieder || null, bezahlt: f.bezahlt, gekauft_am: f.gekauft_am || null, notiz: f.notiz});
    await laden();
    hinweis("Gespeichert");
    detailZeichnen(id);
  } catch (e) { fehler("Speichern")(e); }
}
