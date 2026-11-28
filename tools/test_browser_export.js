"use strict";
const assert=require("node:assert/strict");
const test=require("node:test");
const {safeProduct,collect}=require("./browser_export.js");
const G=new URL("https://geizhals.de/wishlists/test");
const I=new URL("https://www.idealo.de/merkzettel");
const A=new URL("https://www.amazon.de/hz/wishlist/ls/test");
const anchor=(url,title,selected=true,visible=true)=>({getAttribute:()=>url,innerText:title,selected,visible});
const g="/camera-a123.html";
const a="/dp/B012345678";
test("recognizes three German portals and retains bounded selectors",()=>{
    assert.equal(safeProduct(g+"?hloc=de",G),"https://geizhals.de"+g+"?hloc=de");
    assert.equal(safeProduct("/preisvergleich/OffersOfProduct/123_test.html",I),"https://www.idealo.de/preisvergleich/OffersOfProduct/123_test.html");
    assert.equal(safeProduct(a+"?th=1&psc=0",A),"https://www.amazon.de"+a+"?th=1&psc=0");
});
test("removes known tracking only; refuses unknown or duplicate selectors",()=>{
    assert.equal(safeProduct(a+"/ref=abc?tag=secret&ref_=secret&th=1",A),"https://www.amazon.de"+a+"?th=1");
    for(const tail of ["?tag=x&sessionId=secret","?th=1&th=0","?tag=x&tag=y","?th=abc","#private","?variant=blue","?auth=x"]){
        assert.equal(safeProduct(a+tail,A),null,tail);
    }
});
test("rejects off-domain, credentials, insecure and unsupported paths",()=>{
    for(const raw of ["//www.amazon.de"+a,"https://www.amazon.de.evil.example"+a,"https://www.amazon.de@evil.example"+a,"http://www.amazon.de"+a,"https://www.amazon.de:8443"+a,"/hz/wishlist/ls/123","javascript:alert(1)","/dp/short","/dp/B012345678\\bad"]){
        assert.equal(safeProduct(raw,A),null,raw);
    }
    assert.equal(safeProduct(a,new URL("https://evil.example")),null);
});
test("selection, visibility, duplicates and titles",()=>{
    const result=collect([anchor(g,"  Kamera \n Test  "),anchor(g,"duplicate"),anchor("/other-a124.html","unselected",false),anchor("/other-a125.html","hidden",true,false),anchor("/wishlists/123","private")],G,x=>x.selected,x=>x.visible);
    assert.deepEqual(result.rows,[{title:"Kamera Test",url:"https://geizhals.de"+g}]);
    assert.equal(result.duplicate,1);assert.equal(result.rejected,1);
    assert.deepEqual(JSON.parse(result.json),result.rows);
});
test("boundaries abort without silently truncating",()=>{
    const rows=Array.from({length:2001},(_,i)=>anchor("/x-a"+(i+1)+".html","x"));
    assert.equal(collect(rows.slice(0,2000),G,()=>true,()=>true).rows.length,2000);
    assert.throws(()=>collect(rows,G,()=>true,()=>true),/2.000/);
    assert.throws(()=>collect(Array(20001).fill(anchor(g,"x")),G,()=>true,()=>false),/Zu viele/);
    assert.throws(()=>collect(rows.slice(0,2000).map(x=>anchor(x.getAttribute(),"ä".repeat(500))),G,()=>true,()=>true),/1 MB/);
});
