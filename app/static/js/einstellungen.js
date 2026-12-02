"use strict";
/* Reiter Einstellungen: Sicherung und Export, Legende, Neuigkeiten */
async function einstellungenZeichnen() {
  let sich = {sicherungen: [], keep: 14}, anm = {aktiv: false};
  try { [sich, anm] = await Promise.all([api("/api/sicherungen"), api("/api/anmeldung")]); } catch (e) { fehler("Sicherungen")(e); }
  if (S.view !== "einstellungen") return;
  const last = sich.sicherungen[0];
  const ageDays = last ? Math.floor((Date.now() - new Date(last.name.replace(/^kaufzentrale-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2}).*/, "$1-$2-$3T$4:$5:$6"))) / 864e5) : null;
  $("#main").innerHTML = `
    <details class="card grp" open data-keep="sich"><summary><b>Sicherung</b> <span class="${last && ageDays <= 2 ? "goal-ok" : "old"}">${last ? `letzte ${ago(ageDays)}` : "noch keine"}</span></summary>
      <p class="hint">Einmal am Tag (wenn es Vorhaben gibt) und vor jedem Update der Datenbank entsteht eine Kopie im Datenordner unter <code>backups/</code>; die letzten ${sich.keep} bleiben. Eine Kopie auf einem anderen Gerät ersetzt das nicht: ab und zu herunterladen.</p>
      <div class="row"><button data-act="sichern">Jetzt sichern</button><a class="btn" href="/api/export.csv" data-tip="Alle Vorhaben als Tabelle (für Excel, Semikolon getrennt)">Export CSV</a><a class="btn" href="/api/export.json" data-tip="Alle Vorhaben mit Links und allen Preisen">Export JSON</a></div>
      ${sich.sicherungen.length ? `<table style="margin-top:8px"><tbody>${sich.sicherungen.map((b) => `<tr><td><a href="/api/sicherung/${esc(b.name)}">${esc(b.name)}</a></td><td class="r">${(b.bytes / 1024).toFixed(0)} KB</td></tr>`).join("")}</tbody></table>` : ""}
      <p class="hint">Wiederherstellen: Container stoppen, die gewünschte Datei als <code>kaufzentrale.db</code> in den Datenordner legen, starten (siehe README).</p>
    </details>
    ${anm.aktiv ? anmeldungKarte() : ""}
    <details class="card grp" open><summary><b>Farben und Zeichen</b></summary>${legendeHtml()}</details>
    <details class="card grp"><summary><b>Was ist neu?</b> <span class="muted">Version ${esc(S.stand.version)}</span></summary>
      <ul>${S.stand.neuigkeiten.map(([ver, d, t]) => `<li><b>${esc(ver)}</b> <span class="muted">${esc(day(d))}</span>: ${esc(t)}</li>`).join("")}</ul></details>`;
}

function legendeHtml() {
  return `<dl class="legend">
    <dt><span class="best">★ 129,99 €</span></dt><dd>Bester Preis: jüngster Preis je Shop, davon der günstigste mit bekanntem Versand. Gold gibt es nur dafür.</dd>
    <dt><span>≈ 129,99 €</span></dt><dd>Versand unbekannt: Gesamtpreis ist unsicher.</dd>
    <dt><span class="old">129,99 €</span></dt><dd>Violett: älter als ${S.stand.veraltet_tage} Tage, prüfen. Auch: Eingang, fällige Wiedervorlage.</dd>
    <dt><span class="goal-ok">✓ erreicht</span></dt><dd>Grün: bester Preis liegt beim oder unter deinem Zielpreis.</dd>
    <dt><span class="over">+12,00 €</span></dt><dd>Rot: so viel liegt der beste Preis über dem Ziel. Auch Fehler.</dd>
    <dt><span class="unk">–</span></dt><dd>Grau: unbekannt. Unbekannt ist nie 0 € und steht beim Sortieren immer zuletzt.</dd>
    <dt>${prioMark(1)} ${prioMark(2)} ${prioMark(3)}</dt><dd>Priorität hoch, mittel, niedrig.</dd>
  </dl>`;
}
