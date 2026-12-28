"use strict";
/* Reiter Einstellungen: Sicherung und Export, Legende, Neuigkeiten */
async function einstellungenZeichnen() {
  let sich = {sicherungen: [], keep: 14}, anm = {aktiv: false}, qu = null;
  try { [sich, anm, qu] = await Promise.all([api("/api/sicherungen"), api("/api/anmeldung"), api("/api/quellen")]); } catch (e) { fehler("Einstellungen")(e); }
  if (S.view !== "einstellungen") return;
  const last = sich.sicherungen[0];
  const ageDays = last ? Math.floor((Date.now() - new Date(last.name.replace(/^kaufzentrale-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2}).*/, "$1-$2-$3T$4:$5:$6"))) / 864e5) : null;
  $("#main").innerHTML = `
    ${qu ? quellenKarte(qu) : ""}
    <details class="card grp" open data-keep="sich"><summary><b>Sicherung</b> <span class="${last && ageDays <= 2 ? "goal-ok" : "old"}">${last ? `letzte ${ago(ageDays)}` : "noch keine"}</span></summary>
      <p class="hint">Einmal am Tag (wenn es Vorhaben gibt) und vor jedem Update der Datenbank entsteht eine Kopie im Datenordner unter <code>backups/</code>; die letzten ${sich.keep} bleiben. Eine Kopie auf einem anderen Gerät ersetzt das nicht: ab und zu herunterladen.</p>
      <div class="row"><button data-act="sichern">Jetzt sichern</button><a class="btn" href="/api/export.csv" data-tip="Alle Vorhaben als Tabelle (für Excel, Semikolon getrennt)">Export CSV</a><a class="btn" href="/api/export.json" data-tip="Alle Vorhaben mit Links und allen Preisen">Export JSON</a></div>
      ${sich.sicherungen.length ? `<table style="margin-top:8px"><tbody>${sich.sicherungen.map((b) => `<tr><td><a href="/api/sicherung/${esc(b.name)}">${esc(b.name)}</a></td><td class="r">${(b.bytes / 1024).toFixed(0)} KB</td><td class="r"><button class="small" data-act="restore" data-name="${esc(b.name)}" data-tip="Alle Daten auf diesen Stand setzen; der jetzige wird vorher gesichert">Wiederherstellen</button></td></tr>`).join("")}</tbody></table>` : ""}
      <p class="hint">Wiederherstellen setzt alle Vorhaben, Links und Preise zurück. Der jetzige Stand wird vorher gesichert; Passwort, angemeldete Geräte und Ruhezeiten der Shops bleiben. Eine heruntergeladene Datei einspielen: siehe README.</p>
    </details>
    ${anm.aktiv ? anmeldungKarte() : ""}
    <details class="card grp" open><summary><b>Farben und Zeichen</b></summary>${legendeHtml()}</details>
    <details class="card grp"><summary><b>Was ist neu?</b> <span class="muted">Version ${esc(S.stand.version)}</span></summary>
      <ul>${S.stand.neuigkeiten.map(([ver, d, t]) => `<li><b>${esc(ver)}</b> <span class="muted">${esc(day(d))}</span>: ${esc(t)}</li>`).join("")}</ul></details>`;
}

function legendeHtml() {
  return `<dl class="legend">
    <dt><span class="best">★ 129,99 €</span></dt><dd>Bester Preis: jüngster Preis je Shop, davon der günstigste mit bekanntem Versand, nur Neuware. Gold gibt es nur dafür.</dd>
    <dt><span>≈ 129,99 €</span></dt><dd>Versand unbekannt: Gesamtpreis ist unsicher.</dd>
    <dt><span class="old">129,99 €</span></dt><dd>Violett: älter als ${S.stand.veraltet_tage} Tage, prüfen. Auch: Eingang, fällige Wiedervorlage, lange nicht angesehen.</dd>
    <dt><span class="goal-ok">✓ erreicht</span></dt><dd>Grün: bester Preis liegt beim oder unter deinem Zielpreis.</dd>
    <dt><span class="chip go">🔔 Ziel erreicht</span></dt><dd>Preiswecker: meldet sich, bis du ihn abhakst; danach erst wieder, wenn der Preis noch weiter fällt oder zwischendurch über dem Ziel lag.</dd>
    <dt><span class="deal">−12 %</span> <span class="over">+5 %</span></dt><dd>Bester Preis gegenüber dem Preis bei Aufnahme: blau günstiger, rot teurer.</dd>
    <dt><span class="over">+12,00 €</span></dt><dd>Rot: so viel liegt der beste Preis über dem Ziel. Auch Fehler.</dd>
    <dt><span class="muted">⟳</span> <span class="unk">nicht lieferbar</span></dt><dd>Automatisch abgerufener Preis; ein Shop, der „nicht lieferbar“ meldet, zählt nicht als bester Preis.</dd>
    <dt><span class="chip w">Vorschlag</span></dt><dd>Der Abruf hat einen Preis gefunden, war sich aber nicht sicher. In den Einzelheiten übernehmen oder verwerfen.</dd>
    <dt><span class="chip">Gebraucht</span> <span class="chip">B-Ware</span></dt><dd>Keine Neuware: zählt nur als bester Preis, wenn es keinen Neupreis gibt, und wird nie golden.</dd>
    <dt><span class="unk">–</span></dt><dd>Grau: unbekannt. Unbekannt ist nie 0 € und steht beim Sortieren immer zuletzt.</dd>
    <dt>${prioMark(1)} ${prioMark(2)} ${prioMark(3)}</dt><dd>Priorität hoch, mittel, niedrig.</dd>
  </dl>`;
}

/* Automatischer Abruf: Zustand je Shop und Verbindungstest (wie im eShopKompass) */
function quellenKarte(qu) {
  const zeit = (iso) => iso ? `<span data-tip="${esc(new Date(iso).toLocaleString("de-DE"))}">${esc(seit(iso))}</span>` : `<span class="unk">–</span>`;
  const status = (q) => q.aus ? `<span class="unk">abgeschaltet</span>`
    : q.ruht ? `<span class="old" data-tip="${esc(q.grund)}">ruht ${esc(seit(q.ruhe_bis).replace(/^in /, "noch "))}</span>`
    : q.status === "ok" ? `<span class="goal-ok">✓ ok</span>`
    : q.status ? `<span class="over" data-tip="${esc(q.grund)}">${q.status === "gesperrt" ? "gesperrt" : "Fehler"}</span>` : `<span class="unk">neu</span>`;
  const rows = qu.quellen.map((q) => `<tr><td><b>${esc(q.host)}</b></td><td>${status(q)}</td><td class="r">${zeit(q.erfolg)}</td>
    <td class="r hide-s">${zeit(q.versuch)}</td><td class="r hide-s">${q.links}</td><td class="sub hide-s">${esc(q.grund)}</td>
    <td><button class="small" data-act="quelleaus" data-host="${esc(q.host)}" data-v="${q.aus ? 0 : 1}" data-tip="${q.aus ? "Wieder automatisch abrufen" : "Diesen Shop nie automatisch abrufen (etwa wenn er Abrufe ablehnt); das Lesezeichen geht weiter"}">${q.aus ? "einschalten" : "abschalten"}</button></td></tr>`).join("");
  return `<details class="card grp" open data-keep="quellen"><summary><b>Automatischer Abruf</b> ${qu.an ? `<span class="goal-ok">an</span>` : `<span class="unk">aus</span>`}
      <span class="muted">${qu.faellig} ${qu.faellig === 1 ? "Link" : "Links"} fällig${qu.laeuft ? " · ruft gerade ab" : ""}</span></summary>
    <p class="hint">Jeder Link offener Vorhaben wird etwa alle ${qu.stunden} Stunden abgerufen, beim selben Shop mit mindestens ${qu.abstand} Sekunden Abstand. Lehnt ein Shop ab (403, 429 oder eine Prüfseite), ruht er 24 Stunden; nach wiederholten Fehlern 1, 6 oder 24 Stunden. Die Kaufzentrale meldet sich ehrlich als <code>${esc(qu.kennung)}</code> und umgeht keine Sperre. Für gesperrte Shops bleibt das Lesezeichen „Seite lesen“.${qu.an ? "" : " Abgeschaltet über <code>ABRUF=aus</code>."}</p>
    <form data-form="abruftest" class="row"><input name="url" class="grow" required placeholder="Verbindungstest: Adresse einer Produktseite"><button>Testen</button></form>
    <div id="abruftest"></div>
    ${rows ? `<div class="scroll" style="margin-top:8px"><table><thead><tr><th>Shop</th><th>Status</th><th class="r">Letzter Erfolg</th><th class="r hide-s">Letzter Versuch</th><th class="r hide-s">Links</th><th class="hide-s">Grund</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`
      : `<p class="hint">Noch kein Shop abgerufen.</p>`}
  </details>`;
}

async function abrufTest(form) {
  const box = $("#abruftest");
  const knopf = $("button", form);
  knopf.disabled = true;
  box.innerHTML = `<p class="hint">Rufe ab …</p>`;
  try {
    const r = await api("/api/abruf/test", {url: form.url.value});
    if (!r.ok) {
      box.innerHTML = `<p class="banner err">${esc(r.host)}: ${esc(r.fehler)}</p>`;
    } else {
      const e = r.ergebnis;
      const kand = e.kandidaten.map((k) => `<tr><td>${esc(LESER[k.methode] || k.methode)}</td><td class="r">${k.waehrung === "EUR" ? eur(k.betrag) : `${(k.betrag / 100).toFixed(2)} ${esc(k.waehrung)}`}${k.art === "ab" ? " (ab)" : ""}</td><td class="r">${k.versand == null ? `<span class="unk">?</span>` : eur(k.versand)}</td></tr>`).join("");
      const urteil = r.zustand === "ok" ? `<span class="goal-ok">✓ eindeutig: ${eur(r.kandidat.betrag)}</span>`
        : r.zustand === "pruefen" ? `<span class="old">Vorschlag ${eur(r.kandidat.betrag)}: ${esc(r.grund)}</span>` : `<span class="unk">kein Preis: ${esc(r.grund)}</span>`;
      box.innerHTML = `<div class="testbox"><b>${esc(e.titel || r.host)}</b><br>${urteil}
        <div class="hint">${r.ms} ms · ${Math.round(r.bytes / 1024)} KB${r.ende !== r.url ? ` · weitergeleitet nach ${esc(r.ende)}` : ""}${e.ean ? ` · EAN ${esc(e.ean)}` : ""}${e.verfuegbar === false ? " · nicht lieferbar" : e.verfuegbar ? " · lieferbar" : ""}${e.hinweise.length ? ` · ${esc(e.hinweise.join("; "))}` : ""}</div>
        ${kand ? `<table style="margin-top:6px"><thead><tr><th>Leser</th><th class="r">Preis</th><th class="r">Versand</th></tr></thead><tbody>${kand}</tbody></table>` : ""}
        <p class="hint">Der Test speichert keinen Preis.</p></div>`;
    }
  } catch (e) { box.innerHTML = `<p class="banner err">${esc(e.message)}</p>`; }
  knopf.disabled = false;
}
