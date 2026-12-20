"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict"),{gunzipSync}=require("node:zlib");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
const justFile=fs.statSync(src).isFile();
fs.mkdirSync(out,{recursive:true});
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
const obj=(names,row)=>Object.fromEntries(names.map((k,i)=>[k,row[i]]));
async function main(){
 const browser=await chromium.launch(cfg),receipts=[];
 try{
  for(const [w,h,one] of [[1390,1100,false],[830,1130,true],[390,844,false],[320,740,true]]){
   const doc=justFile?src:one?path.resolve(src,"../output/NPC-Phase3-Arrival.html"):path.join(src,"arrival.html");
   const payload=fs.readFileSync(doc,"utf8").match(/const packed="([a-zA-Z0-9+/=]+)";/)[1];
   const d=JSON.parse(gunzipSync(Buffer.from(payload,"base64")).toString("utf8"));
   const rows=d.data.map(x=>({...obj(d.path,x[5]),kind:x[0],a:x[7],b:x[8],flags:x[6]}));
   const page=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true});
   const errors=[];page.on("pageerror",e=>errors.push(e.message));page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("HTTP "+r.url())});
   page.setDefaultTimeout(7000);
   await page.goto(pathToFileURL(doc).href);
   await page.locator("#reader").waitFor({state:"visible"});
   let checked=0;
   const inspect=async(n)=>{
    const s=await page.evaluate(()=>({
      width:document.documentElement.scrollWidth,n:document.querySelectorAll("#game option").length,
      id:Number(document.querySelector("#game").value),
      totals:[...document.querySelectorAll("#kpis b")].map(x=>x.textContent),
      bars:[...document.querySelectorAll("#chart .nums b")].map(z=>Number(z.textContent.replaceAll(",",""))),
      note:document.querySelector("#first").textContent,h:location.hash,
      error:/undefined|NaN|Infinity|失败/.test(document.body.innerText),
      counts:[...document.querySelectorAll("#summary tr")].slice(1).map(tr=>[...tr.cells].map(x=>x.textContent)),
      active:document.querySelectorAll(".run table tbody tr").length,
      marked:document.querySelectorAll(".run table tbody tr.differ").length,
      checks:document.querySelectorAll("#checks tbody tr").length}));
    assert(s.width<=w+1,"overflow to "+s.width);assert(!s.error);assert.equal(s.n,n);
    if(n){
      const row=rows[s.id];
      assert.equal(s.active,row.a[1].length+row.b[1].length);
      assert.equal(s.checks,row.common);assert.equal(s.counts.length,2);
      assert.equal(s.marked,row.delivery_change||row.flags.some(r=>r[2])?2:0)
    }else{
      assert(await page.isVisible("#empty"));assert(await page.isDisabled("#save"));assert(!await page.isVisible("#detail"))
    }
    checked++;return s
   };
   const csv=async id=>{
    const [dl]=await Promise.all([page.waitForEvent("download"),page.click("#"+id)]);
    const target=path.join(out,w+"-"+dl.suggestedFilename());await dl.saveAs(target);
    const txt=fs.readFileSync(target,"utf8");assert(txt.startsWith("\uFEFF"));return txt.trim().split(/\r?\n/);
   };
   const init=await inspect(384);
   assert.equal(init.counts[0][2],"2,488");assert.equal(init.counts[0][3],"2,286");
   assert.deepEqual(init.bars.slice(0,5),[961,0,1325,0,202]);
   assert.equal(init.counts[1][2],rows.reduce((a,r)=>a+r.b[1].length,0).toLocaleString("en-US"));
   assert.equal(init.totals[0],rows.filter(x=>x.delivery_change).length+" 对");
   assert.equal(init.totals[1],rows.filter(x=>x.action>=0).length+" 对");
   await page.screenshot({path:path.join(out,w+"-top.png")});
   assert.equal((await csv("save")).length,385);
   await page.click("#next");const g=await inspect(384);assert.equal(g.id,1);
   assert.equal((await csv("tickets")).length,g.active+1);
   await page.click("#prev");assert.equal((await inspect(384)).id,0);
   await page.locator("#detail").scrollIntoViewIfNeeded();
   await page.screenshot({path:path.join(out,w+"-detail.png")});
   await page.click("summary");await inspect(384);await page.click("summary");
   for(const kind of d.arms){
    const sub=rows.filter(x=>x.kind===kind);
    await page.selectOption("#methodpick",kind);await inspect(96);
    for(const v of ["all","paid","free"]){
     await page.selectOption("#route",v);const a=await inspect(96);
     let count=0;
     for(const u of sub)for(const g of [u.a,u.b])for(const ev of g[1]){
      if(v==="all"||((v==="paid")===(ev.at(-1)===5)))count++;
     }
     assert.equal(a.bars.reduce((n,x)=>n+x,0),count)
    }
    await page.selectOption("#route","all");
    for(const v of ["action","quiet","early","late","same","gain","loss"]){
     const set=sub.filter(x=>{
      const old=x.a[1][x.common-1][4],next=x.b[1][x.common-1][4];
      if(v==="early")return next>=0&&(old<0||next<old);
      if(v==="late")return old>=0&&(next<0||next>old);
      if(v==="action")return x.action>=0;
      if(v==="quiet")return x.delivery_change&&x.action<0;
      return !!x[v]
     });
     await page.selectOption("#condition",v);await inspect(set.length)
    }
    await page.selectOption("#condition","all");
    await page.selectOption("#seed","43");await inspect(32);
    await page.selectOption("#opp","Evasive");await inspect(8);
    await page.selectOption("#scene","1021127");await inspect(1);
    await page.click("#reset")
   }
   await page.goto(pathToFileURL(doc).href+g.h);await page.reload();await page.locator("#reader").waitFor({state:"visible"});
   const a=await inspect(384);assert.equal(a.h,g.h);assert.equal(a.note,g.note);
   if(!d.preview)for(const f of await page.locator("a").evaluateAll(links=>links.map(k=>k.getAttribute("href"))))
     assert(fs.existsSync(path.resolve(path.dirname(doc),f)),f);
   assert.deepEqual(errors,[]);receipts.push({w,h,one:one||justFile,checked,case:g.h,events:g.active,totals:init.totals,bars:init.bars});
   await page.close();console.log("PASS",w,checked,init.totals);
  }
  fs.writeFileSync(path.join(out,"check.json"),JSON.stringify(receipts,null,2));
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
