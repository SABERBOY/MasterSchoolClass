"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
const justFile=fs.statSync(src).isFile();
fs.mkdirSync(out,{recursive:true});
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
async function main(){
 const browser=await chromium.launch(cfg),receipts=[];
 try{
  for(const [w,h,one] of [[1390,1100,false],[830,1130,true],[390,844,false],[320,740,true]]){
   const doc=justFile?src:one?path.resolve(src,"../output/NPC-Phase3.html"):path.join(src,"index.html");
   const page=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true});
   const errors=[];page.on("pageerror",e=>errors.push(e.message));page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("HTTP "+r.url())});
   page.setDefaultTimeout(7000);
   await page.goto(pathToFileURL(doc).href);
   await page.locator("#reader").waitFor({state:"visible"});
   const inspect=async()=>{
    const s=await page.evaluate(()=>({
     width:document.documentElement.scrollWidth,n:document.querySelectorAll("#game option").length,
     totals:[...document.querySelectorAll("#kpis b")].map(x=>x.textContent),
     head:document.querySelector("#first").textContent,
     k:document.querySelector("#game").selectedIndex,h:location.hash,
     error:/undefined|NaN|Infinity/.test(document.body.innerText),
     rows:[...document.querySelectorAll("#summary tbody tr")].map(tr=>[...tr.cells].map(x=>x.textContent)),
     active:document.querySelectorAll(".run table tbody tr").length}));
    assert(s.width<=w+1,"viewport "+w+" overflow to "+s.width);assert(!s.error);assert.equal(s.rows.length,9);return s
   };
   const read=async id=>{
    const [dl]=await Promise.all([page.waitForEvent("download"),page.click("#"+id)]);
    const target=path.join(out,w+"-"+dl.suggestedFilename());await dl.saveAs(target);
    const txt=fs.readFileSync(target,"utf8");assert(txt.startsWith("\uFEFF"));return txt.trim().split(/\r?\n/);
   };
   const snap=await inspect();assert.equal(snap.n,2304);assert.deepEqual(snap.totals,["省 32.59%","-0.04 点","99.52%","46,465"]);
   assert.equal(snap.rows[0][6],"11,339,413");assert.equal(snap.rows[1][6],"7,639,253");
   assert.equal((await read("save")).length,2305);
   await page.click("#more summary");await inspect();
   await page.screenshot({path:path.join(out,w+"-index.png"),fullPage:true});
   await page.click("#next");assert.equal((await inspect()).k,1);
   await page.click("#prev");await page.click("#jump");assert((await inspect()).head.includes("首次动作分歧"));
   await page.selectOption("#outcome","gain");const g=await inspect();assert.equal(g.n,1);
   const ev=await read("events");assert.equal(ev.length,g.active+1);assert(ev[1].includes("Fusion"));assert(ev.at(-1).includes("Route65"));
   await page.selectOption("#outcome","loss");assert.equal((await inspect()).n,2);
   await page.selectOption("#outcome","mask");assert.equal((await inspect()).n,1);
   await page.selectOption("#outcome","same");assert.equal((await inspect()).n,2242);
   await page.selectOption("#outcome","action");assert.equal((await inspect()).n,62);
   await page.selectOption("#arm","Route58");assert.equal((await inspect()).n,103);
   await page.selectOption("#outcome","all");const alt=await inspect();assert.equal(alt.totals[0],"省 38.49%");assert.equal(alt.totals[2],"99.18%");
   await page.selectOption("#lag","30");await page.selectOption("#seed","97");await page.selectOption("#opp","Counter");
   assert.equal((await inspect()).n,64);
   await page.selectOption("#arm","State");await page.selectOption("#outcome","last");
   assert(await page.isVisible("#empty"));assert(await page.isDisabled("#save"));assert(!await page.isVisible("#detail"));
   await page.click("#reset");
   for(const opt of ["Student","State","One","v9e","Rule","Push"]){
    await page.selectOption("#arm",opt);const x=await inspect();assert.equal(x.n,2304);
    assert.equal(await page.isVisible("#projection"),["Student","State","One"].includes(opt));
   }
   await page.goto(pathToFileURL(doc).href+g.h);await page.reload();await page.locator("#reader").waitFor({state:"visible"});
   const reload=await inspect();assert.equal(reload.head,g.head);assert.equal(reload.h,g.h);
   const links=await page.locator("a").evaluateAll(links=>links.map(k=>k.getAttribute("href")));
   for(const f of links)if(!f.startsWith("#")&&(process.argv.includes("--final")||!/(pdf|\.md)$/.test(f)))assert(fs.existsSync(path.resolve(path.dirname(doc),f)),f);
   assert.deepEqual(errors,[]);receipts.push({w,h,one:one||justFile,case:g.h,events:ev.length-1,links});await page.close();
   console.log("PASS",w,g.h,ev.length-1);
  }
  fs.writeFileSync(path.join(out,"check.json"),JSON.stringify(receipts,null,2));
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
