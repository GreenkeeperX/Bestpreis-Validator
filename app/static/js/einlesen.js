"use strict";
/* Reiter Einlesen: Text, Tabellen (CSV, aus Excel kopiert, .xlsx), Browser-Lesezeichen und das Lesezeichen
   „Seite lesen“. Erst Vorschau, dann nur die markierten Zeilen übernehmen. */
const EIN = {vorschau: null, datei: null};
const AKTION = {
  neu: ["neu", "chip go", "Wird ein neues Vorhaben im Eingang"],
  preis: ["Preis dazu", "chip", "Adresse gibt es schon; der gelesene Preis kommt als neuer Preis dazu"],
  vorhanden: ["schon da", "chip", "Adresse gibt es schon, ohne Preis: nichts zu tun"],
  doppelt: ["doppelt", "chip", "Dieselbe Adresse steht weiter oben in der Liste"],
  fehler: ["Fehler", "chip st", "Diese Zeile wird nicht übernommen"],
};

/* Läuft als Lesezeichen auf der fremden Seite, in deinem Browser (angemeldet, ohne Umweg über den Server).
   Liest eine Amazon-Wunschliste, Produktlisten bei Geizhals oder Idealo, oder den Preis einer Produktseite aus deren
   strukturierten Daten (JSON-LD). Öffnet dann die Kaufzentrale mit dem Ergebnis im Adressteil hinter # (geht nicht
   übers Netz). Ausweg bei sehr großen Listen: „Als Datei sichern“ und die Datei hier einlesen. */
function seiteLesen(TOOL) {
  (async () => {
    const W = (t) => new Promise((r) => setTimeout(r, t));
    const txt = (e) => ((e && (e.innerText || e.textContent)) || "").replace(/\s+/g, " ").trim();
    const H = location.hostname, items = [];
    const box = document.createElement("div");
    box.style.cssText = "position:fixed;z-index:2147483647;top:12px;right:12px;width:min(420px,90vw);background:#fff;color:#111;border:2px solid #c2410c;border-radius:8px;padding:12px;font:14px sans-serif";
    box.textContent = "Kaufzentrale: lese Seite …";
    document.body.appendChild(box);
    const euro = (s) => { const m = (s || "").match(/(\d{1,3}(?:[.\s ]\d{3})*,\d{2}|\d+,\d{2}|\d+,-)\s*€|€\s*(\d{1,3}(?:[.\s ]\d{3})*,\d{2}|\d+,\d{2})/); return m ? (m[1] || m[2]) : ""; };
    const productLink = /geizhals\./.test(H) ? /-a\d+\.html/ : /idealo\./.test(H) ? /\/preisvergleich\/OffersOfProduct\/\d+/ : null;
    if (/(^|\.)amazon\./.test(H) && /wishlist/.test(location.pathname)) {
      let n = -1;
      for (let i = 0; i < 40; i++) {
        const c = document.querySelectorAll("li[data-itemid]").length;
        if (c === n && document.querySelector("#endOfListMarker")) break;
        n = c; window.scrollTo(0, document.body.scrollHeight);
        box.textContent = `Kaufzentrale: lade Wunschliste … (${c})`;
        await W(1200);
      }
      document.querySelectorAll("li[data-itemid]").forEach((li) => {
        const a = li.querySelector("a[id^=itemName_]") || li.querySelector("h2 a,h3 a");
        if (!a) return;
        const dp = li.getAttribute("data-price");
        const off = li.querySelector(".a-price .a-offscreen");
        const preis = dp && +dp > 0 && isFinite(+dp) ? (+dp).toFixed(2).replace(".", ",") : euro(txt(off));
        items.push({titel: a.title || txt(a), url: a.href, preis, shop: "Amazon"});
      });
    } else if (productLink && document.querySelectorAll("a[href]").length && [...document.querySelectorAll("a[href]")].filter((a) => productLink.test(a.href)).length > 1 && !/-a\d+\.html|OffersOfProduct/.test(location.pathname)) {
      const seen = new Set();
      [...document.querySelectorAll("a[href]")].filter((a) => productLink.test(a.href)).forEach((a) => {
        const url = a.href.split("#")[0];
        if (seen.has(url) || !txt(a)) return;
        seen.add(url);
        let e = a, preis = "";
        for (let i = 0; i < 6 && e.parentElement && !preis; i++) {
          e = e.parentElement;
          const others = [...e.querySelectorAll("a[href]")].filter((x) => productLink.test(x.href) && x.href.split("#")[0] !== url);
          if (others.length) break;
          preis = euro(txt(e));
        }
        items.push({titel: txt(a), url, preis, shop: /geizhals/.test(H) ? "Geizhals" : "Idealo", notiz: preis ? "ab-Preis im Preisvergleich" : ""});
      });
    } else {
      let prod = null;
      const walk = (x) => {
        if (!x || prod) return;
        if (Array.isArray(x)) return x.forEach(walk);
        if (typeof x !== "object") return;
        const t = [].concat(x["@type"] || []);
        if (t.includes("Product") || t.includes("ProductGroup")) prod = x;
        else Object.values(x).forEach(walk);
      };
      document.querySelectorAll('script[type="application/ld+json"]').forEach((s) => { try { walk(JSON.parse(s.textContent)); } catch (e) { /* fremdes JSON */ } });
      let preis = "", titel = "";
      if (prod) {
        titel = prod.name || "";
        const offers = [].concat(prod.offers || []).flatMap((o) => o && o.offers ? [].concat(o.offers) : [o]).filter(Boolean);
        const eurOffers = offers.filter((o) => !o.priceCurrency || o.priceCurrency === "EUR");
        const nums = eurOffers.map((o) => +(o.price ?? o.lowPrice)).filter((n) => isFinite(n) && n > 0);
        if (nums.length) preis = Math.min(...nums).toFixed(2).replace(".", ",");
      }
      if (!preis) {
        const m = document.querySelector('meta[property="product:price:amount"],meta[itemprop="price"],[itemprop="price"][content]');
        const cur = document.querySelector('meta[property="product:price:currency"],meta[itemprop="priceCurrency"]');
        if (m && (!cur || cur.content === "EUR") && isFinite(+m.content) && +m.content > 0) preis = (+m.content).toFixed(2).replace(".", ",");
      }
      titel = titel || (document.querySelector('meta[property="og:title"]') || {}).content || document.title;
      const shop = /geizhals/.test(H) ? "Geizhals" : /idealo/.test(H) ? "Idealo" : "";
      items.push({titel: titel.trim().slice(0, 300), url: location.href.split("#")[0], preis, shop,
        notiz: shop && preis ? "ab-Preis im Preisvergleich" : ""});
    }
    const data = JSON.stringify({kind: "seite", at: new Date().toISOString(), items});
    box.textContent = "";
    const p = document.createElement("p");
    p.style.margin = "0 0 8px";
    const mitPreis = items.filter((i) => i.preis).length;
    p.textContent = items.length === 1 ? `Gelesen: ${items[0].titel.slice(0, 80)}${items[0].preis ? ", " + items[0].preis + " €" : ", ohne Preis"}.` : `${items.length} Artikel gelesen, ${mitPreis} mit Preis.`;
    const btn = (t, main, fn) => { const b = document.createElement("button"); b.textContent = t; b.onclick = fn; b.style.cssText = "margin:0 8px 6px 0;padding:6px 12px;border-radius:6px;font:600 13px sans-serif;cursor:pointer;" + (main ? "background:#c2410c;color:#fff;border:1px solid #c2410c" : "background:#f3f4f1;color:#1b2224;border:1px solid #9aa3a1"); return b; };
    box.append(p,
      btn("In Kaufzentrale übernehmen", true, () => { window.open(TOOL + "/#seite=" + encodeURIComponent(data), "_blank"); box.remove(); }),
      btn("Als Datei sichern", false, () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([data], {type: "application/json"})); a.download = "seite-lesen.json"; document.body.appendChild(a); a.click(); a.remove(); }),
      btn("Schließen", false, () => box.remove()));
  })();
}
const bookmarklet = () => "javascript:" + encodeURIComponent(`(${seiteLesen.toString()})(${JSON.stringify(location.origin)})`);

function einlesenZeichnen() {
  const v = EIN.vorschau;
  $("#main").innerHTML = `
    <div class="card"><h3 style="margin-top:0">Liste einlesen</h3>
      <p class="hint">Eine Adresse oder ein Vorhaben je Zeile, eine Tabelle (CSV oder aus Excel kopiert, Spalten wie Titel, Link, Preis, Zielpreis, Kategorie, Tags, Notiz), ein Lesezeichen-Export des Browsers (HTML) oder eine .xlsx-Datei. Neue Vorhaben landen im Eingang.</p>
      <textarea id="eintext" placeholder="https://www.amazon.de/dp/B0…&#10;Neuer Staubsauger&#10;Titel;Link;Preis&#10;…">${esc(EIN.text || "")}</textarea>
      <div class="drop" id="drop" style="margin-top:8px">${EIN.datei ? `Datei: <b>${esc(EIN.datei.name)}</b> <button class="x" data-act="dateiweg">×</button>` : `Datei hierher ziehen oder <label class="link" style="cursor:pointer;text-decoration:underline">auswählen<input type="file" id="einfile" accept=".csv,.tsv,.txt,.html,.htm,.xlsx,.json" hidden></label>`}</div>
      <div class="row" style="margin-top:8px"><label class="hint">Art <select id="einart"><option value="auto">automatisch</option><option value="text">Text mit Adressen</option><option value="tabelle">Tabelle</option><option value="lesezeichen">Lesezeichen-Export</option><option value="seite">Ergebnis „Seite lesen“</option></select></label>
        <button class="primary" data-act="vorschau">Vorschau</button></div>
    </div>
    ${v ? vorschauHtml(v) : ""}
    <div class="card"><h3 style="margin-top:0">Lesezeichen „Seite lesen“</h3>
      <p class="hint">Läuft in deinem Browser auf der fremden Seite, also mit deiner Anmeldung und ohne dass dieser Server die Seite abruft. Es liest:</p>
      <ul class="hint"><li>deine <b>Amazon-Wunschliste</b> (lädt alle Einträge, mit Preis),</li><li>Produktlisten bei <b>Geizhals</b> und <b>Idealo</b> (etwa deine Wunschliste oder Merkliste, mit ab-Preis),</li><li>eine einzelne <b>Produktseite</b> eines Shops: Titel und Preis aus den strukturierten Daten der Seite, wenn sie welche hat.</li></ul>
      <p class="hint">Erneut lesen frischt die Preise auf: bekannte Adressen bekommen nur einen neuen Preis, kein zweites Vorhaben.</p>
      <p><a class="bm" href="${esc(bookmarklet())}" data-act="nobm" data-tip="In die Lesezeichenleiste ziehen, dann auf der Shopseite anklicken">⠿ Seite lesen</a> <button class="small" data-act="bmcopy">Code kopieren</button></p>
      <details class="grp"><summary class="hint">So geht's (auch am Handy)</summary><ul class="hint">
        <li>Am Rechner: den Knopf in die Lesezeichenleiste ziehen.</li>
        <li>Ohne Ziehen: „Code kopieren“, ein beliebiges Lesezeichen anlegen, „Seite lesen“ als Namen und den Code als Adresse einfügen.</li>
        <li>Auf der Shopseite anklicken, dann „In Kaufzentrale übernehmen“. Die Vorschau erscheint hier.</li>
        <li>Die Leser für Amazon, Geizhals und Idealo folgen dem Aufbau dieser Seiten; ändern die Seiten ihn, liest das Lesezeichen weniger. Dann bitte melden.</li></ul></details>
    </div>`;
  if (v) $("#einart").value = v.art;
}

function vorschauHtml(v) {
  const rows = v.zeilen.map((z) => {
    const [label, cls, tip] = AKTION[z.aktion];
    const can = z.aktion === "neu" || z.aktion === "preis";
    return `<tr class="a-${z.aktion}"><td class="cb"><input type="checkbox" data-ein="${z.nr}"${can ? " checked" : " disabled"}></td>
      <td><span class="${cls}" data-tip="${esc(z.grund ? tip + ": " + z.grund : tip)}">${label}</span></td>
      <td class="t">${esc(z.titel)}${z.vorhanden ? `<div class="sub">bei <a href="#v/${z.vorhanden.id}">${esc(z.vorhanden.titel)}</a></div>` : ""}${z.grund ? `<div class="sub over">${esc(z.grund)}</div>` : ""}</td>
      <td>${z.url ? `<a href="${esc(z.url)}" target="_blank" rel="noopener noreferrer" data-tip="${esc(z.url)}">${esc(z.shop || "Link")}</a>` : ""}</td>
      <td class="r">${z.preis != null ? eur(z.preis) : `<span class="unk">–</span>`}</td>
      <td class="hide-s">${esc(z.kategorie || "")}</td></tr>`;
  }).join("");
  const n = v.zahl;
  return `<div class="card"><h3 style="margin-top:0">Vorschau <span class="hint">(${esc(v.art)})</span></h3>
    <p class="hint">${n.neu} neu · ${n.preis} mit neuem Preis · ${n.vorhanden} schon da · ${n.doppelt} doppelt · ${n.fehler} mit Fehler</p>
    <div class="scroll"><table><thead><tr><th class="cb"><input type="checkbox" data-einall checked aria-label="Alle"></th><th></th><th>Titel</th><th>Link</th><th class="r">Preis</th><th class="hide-s">Kategorie</th></tr></thead><tbody>${rows}</tbody></table></div>
    <div class="row" style="margin-top:10px"><label class="hint" data-tip="Steht bei jedem neuen Vorhaben; in der Liste kannst du danach filtern">Herkunft <input id="einher" value="${esc(v.herkunft)}" maxlength="120"></label><button class="primary" data-act="uebernehmen">Markierte übernehmen</button><button data-act="vorschauweg">Verwerfen</button></div></div>`;
}

async function vorschauHolen(body) {
  try {
    EIN.vorschau = await api("/api/einlesen/vorschau", body);
    einlesenZeichnen();
    if (!EIN.vorschau.zeilen.length) hinweis("Nichts zum Einlesen gefunden", "err");
  } catch (e) { fehler("Vorschau")(e); }
}

async function vorschau() {
  EIN.text = $("#eintext").value;
  const art = $("#einart").value;
  if (EIN.datei) return vorschauHolen({art, datei: EIN.datei.b64, name: EIN.datei.name});
  if (!EIN.text.trim()) return hinweis("Erst Text einfügen oder eine Datei wählen", "err");
  vorschauHolen({art, text: EIN.text});
}

function dateiLesen(file) {
  if (file.size > 5_000_000) return hinweis("Datei zu groß (höchstens 5 MB)", "err");
  const r = new FileReader();
  r.onload = () => { EIN.datei = {name: file.name, b64: String(r.result).split(",")[1] || ""}; EIN.text = $("#eintext").value; einlesenZeichnen(); };
  r.readAsDataURL(file);
}

async function uebernehmen() {
  const marked = new Set($$("input[data-ein]:checked").map((x) => +x.dataset.ein));
  const zeilen = EIN.vorschau.zeilen.filter((z) => marked.has(z.nr));
  if (!zeilen.length) return hinweis("Nichts markiert", "err");
  try {
    const r = await api("/api/einlesen/uebernehmen", {zeilen, herkunft: $("#einher").value});
    EIN.vorschau = null; EIN.datei = null; EIN.text = "";
    await laden();
    hinweis(`${r.neu} neu im Eingang, ${r.preis} Preise aktualisiert${r.uebersprungen ? `, ${r.uebersprungen} übersprungen` : ""}`, "ok", 6000);
    location.hash = r.neu ? "#eingang" : "#liste";
  } catch (e) { fehler("Übernehmen")(e); }
}

/* Ergebnis des Lesezeichens kommt über den Adressteil (#seite=…), nie übers Netz */
function seiteAusAdresse(raw) {
  history.replaceState(null, "", "#einlesen");
  let text;
  try { text = decodeURIComponent(raw); } catch (e) { return hinweis("Ergebnis des Lesezeichens ist unvollständig", "err"); }
  EIN.text = text;
  EIN.datei = null;
  vorschauHolen({art: "seite", text});
}
