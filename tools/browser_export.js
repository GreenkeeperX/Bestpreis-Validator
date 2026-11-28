/* Local, user-triggered bookmarklet. No network or account storage access.
 * The code is also loaded as a pure helper in offline Node tests. */
(function () {
    "use strict";
    const portals = [
        {name:"Geizhals",hosts:["geizhals.de","www.geizhals.de"],path:/^\/(?:[^/]+-)?a[1-9][0-9]{0,14}\.html$/},
        {name:"Idealo",hosts:["idealo.de","www.idealo.de"],path:/^\/preisvergleich\/OffersOfProduct\/[1-9][0-9]{0,14}(?:_[^/]+)?\.html$/},
        {name:"Amazon",hosts:["amazon.de","www.amazon.de"],path:/^\/(?:[^/]+\/)?(?:dp|gp\/product)\/[A-Z0-9]{10}(?:\/ref=[a-zA-Z0-9_]+)?\/?$/}
    ];
    const MAX_ROWS=2000, MAX_BYTES=1000000, MAX_SCAN=20000;
    function provider(host) {
        return portals.find(p=>p.hosts.includes(host));
    }
    function safeProduct(raw, origin) {
        const p=provider(origin.hostname);
        if (!p || origin.protocol!=="https:" || origin.port || origin.username || origin.password) return null;
        if (typeof raw!=="string" || raw.length>2048 || /[\s\\\x00-\x1f\x7f]/u.test(raw)) return null;
        if (!(raw.startsWith("https://") || (raw.startsWith("/") && !raw.startsWith("//")))) return null;
        let u;
        try { u=new URL(raw,origin.origin); } catch (_) { return null; }
        if (u.protocol!=="https:" || u.username || u.password || u.port || !p.hosts.includes(u.hostname) || !p.path.test(u.pathname) || u.hash) return null;
        // Only known, bounded selector values may leave the current document.
        // Never silently drop an unknown parameter or fragment: skip the link.
        const seen=new Set();
        for (const [k,v] of [...u.searchParams]) {
            if (seen.has(k)) return null;
            seen.add(k);
            if (p.name==="Amazon" && /^(th|psc)$/.test(k) && /^[01]$/.test(v)) continue;
            if (p.name==="Geizhals" && k==="hloc" && /^(de|at|eu|pl|uk)$/.test(v)) continue;
            // Known tracking keys are omitted; their values are never exported.
            if (/^(utm_[a-z0-9_]+|tag|linkCode|ref_|ref|qid|sr)$/i.test(k)) {
                u.searchParams.delete(k);
                // Iteration uses a snapshot so every original parameter is checked.
            } else return null;
        }
        // Defense in depth: verify all retained parameters.
        const retained=new Set();
        for (const [k,v] of u.searchParams) {
            if (retained.has(k)) return null;
            retained.add(k);
            if (p.name==="Amazon" && /^(th|psc)$/.test(k) && /^[01]$/.test(v)) continue;
            if (p.name==="Geizhals" && k==="hloc" && /^(de|at|eu|pl|uk)$/.test(v)) continue;
            return null;
        }
        if (p.name==="Amazon") u.pathname=u.pathname.replace(/\/ref=[a-zA-Z0-9_]+\/?$/,"");
        return u.href.length<=2048?u.href:null;
    }
    function collect(anchors, origin, selected, visible) {
        const rows=[], seen=new Set();
        let scanned=0, rejected=0, duplicate=0;
        for (const a of anchors) {
            if (++scanned>MAX_SCAN) throw Error("Zu viele Links auf der Seite. Bitte einen kleineren Bereich markieren.");
            if (!selected(a) || !visible(a)) continue;
            const url=safeProduct(a.getAttribute("href"),origin);
            if (!url) { rejected++; continue; }
            if (seen.has(url)) { duplicate++; continue; }
            seen.add(url);
            // No aria-label, hidden attributes, page source or surrounding text.
            const title=(typeof a.innerText==="string"?a.innerText:"").trim().replace(/\s+/gu," ").slice(0,500)||url;
            rows.push({title,url});
            if (rows.length>MAX_ROWS) throw Error("Mehr als 2.000 Produktlinks. Bitte einen kleineren Bereich markieren.");
        }
        const json=JSON.stringify(rows);
        if (new TextEncoder().encode(json).length>MAX_BYTES) throw Error("Export größer als 1 MB. Bitte einen kleineren Bereich markieren.");
        return {rows,json,rejected,duplicate};
    }
    function run() {
        try {
            const origin=new URL(location.href), p=provider(origin.hostname);
            if (!p || origin.protocol!=="https:" || origin.port) { alert("Nur auf Geizhals.de, Idealo.de und Amazon.de ausführen."); return; }
            const selection=window.getSelection();
            const ranges=[];
            if (selection && !selection.isCollapsed) {
                for (let i=0;i<selection.rangeCount;i++) ranges.push(selection.getRangeAt(i));
            }
            if (!ranges.length && !confirm("Keine Textauswahl. Alle aktuell sichtbaren Produktlinks dieser Seite prüfen? Auch Empfehlungen können enthalten sein.")) return;
            const anchors=document.querySelectorAll("a[href]");
            const result=collect(anchors,origin,a=>!ranges.length||ranges.some(r=>r.intersectsNode(a)),
                a=>a.getClientRects().length>0 && getComputedStyle(a).visibility==="visible" && !a.closest("[hidden],[inert],[aria-hidden='true']"));
            if (!result.rows.length) { alert("Keine unterstützten Produktlinks gefunden."); return; }
            if (!confirm(p.name+": "+result.rows.length+" eindeutige Links, "+result.rejected+" nicht übernommen, "+result.duplicate+" doppelte. Bekannte Trackingparameter entfernt; unbekannte Parameter/Fragmente abgewiesen. Nur lokale JSON-Datei erzeugen? Bitte anschließend Vorschau prüfen.")) return;
            const blob=new Blob([result.json],{type:"application/json"});
            const url=URL.createObjectURL(blob);
            try {
                const link=document.createElement("a");
                link.href=url; link.download="bestpreis-"+p.name.toLowerCase()+"-links.json";
                document.body.appendChild(link);
                try { link.click(); } finally { link.remove(); }
            } finally { setTimeout(()=>URL.revokeObjectURL(url),1000); }
        } catch (_) { alert("Export abgebrochen. Bitte kleineren Bereich wählen oder Produktlinks manuell exportieren."); }
    }
    if (typeof module==="object" && module.exports) module.exports={safeProduct,collect};
    else run();
}());
