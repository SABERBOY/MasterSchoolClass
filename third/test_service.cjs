"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict"),{gunzipSync}=require("node:zlib");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
const justFile=fs.statSync(src).isFile();
fs.mkdirSync(out,{recursive:true});
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
const bind=(a,b)=>Object.fromEntries(a.map((x,i)=>[x,b[i]]));
const quant=(a,p)=>{if(!a.length)return null;const h=p*(a.length-1),i=Math.floor(h);
 return (a[i]*(1-h+i)+a[Math.ceil(h)]*(h-i))};
const numeric=v=>v==="—"?null:Number(v.replaceAll(",",""));
const total=(a,fn)=>a.reduce((s,z)=>s+Number(fn(z)),0);
async function main(){
 const browser=await chromium.launch(cfg),receipt=[];
 try{
  for(const [w,h,portable] of [[1390,1100,false],[830,1130,true],[390,844,false],[320,740,true]]){
   const file=justFile?src:portable?path.resolve(src,"../output/NPC-Phase3-Service.html"):path.join(src,"service.html");
   const payload=fs.readFileSync(file,"utf8").match(/const packed="([a-zA-Z0-9+/=]+)";/)[1];
   const d=JSON.parse(gunzipSync(Buffer.from(payload,"base64")).toString("utf8"));
   const data=d.data.map(([ep,scene,seed,opp,arms,paths],i)=>({
    ep,scene,seed,opp,i,ev:Object.fromEntries(d.methods.map(k=>[k,arms[k][1].map(a=>bind(d.question,a))])),
    paths:Object.fromEntries(d.pairs.map(k=>[k,{...bind(d.path,paths[k][0]),checks:paths[k][1].map(q=>bind(d.flag,q))}]))
   }));
   assert.equal(data.length,96);
   const page=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true});
   const errors=[];page.on("pageerror",e=>errors.push(e.message));
   page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("HTTP "+r.url())});
   page.setDefaultTimeout(10000);
   await page.goto(pathToFileURL(file).href);
   await page.locator("#reader").waitFor({state:"visible"});
   let cases=0;
   async function inspect(group,pair,route="Full"){
    const ui=await page.evaluate(()=>{
      const q=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];
      return {w:document.documentElement.scrollWidth,items:all("#game option").map(o=>+o.value),id:+q("#game").value,
       summary:all("#summary tbody tr").map(tr=>[...tr.cells].map(x=>x.textContent)),matches:all("#summary tr.match").length,
       table:all("#runs tbody tr").length,checked:all("#checks tbody tr").length,marked:all("#runs tbody tr.differ").length,
       choices:all("#differences tbody tr").map(x=>[x.cells[4].textContent,x.cells[8].textContent]),
       route:q("#route").value,pair:q("#pair").value,empty:!q("#empty").hidden,hidden:q("#detail").hidden,disabled:q("#save").disabled,
       link:q("nav a").href,fixed:all("#fixed tbody tr").length,hash:location.hash,invalid:/undefined|NaN|Infinity|失败/.test(document.body.innerText)}
    });
    cases++;
    assert(ui.w<=w+1,"unexpected page width "+ui.w+" at "+w);
    assert(!ui.invalid);assert.deepEqual(ui.items,group.map(r=>r.i));assert.equal(ui.pair,pair);
    assert.equal(ui.fixed,4);assert.equal(ui.empty,!group.length);assert.equal(ui.hidden,!group.length);
    if(!group.length){assert(ui.disabled);return ui}
    assert.equal(ui.route,route);assert.equal(ui.matches,2);assert.equal(ui.summary.length,4);
    let quantity=0;
    for(const [i,k] of d.methods.entries()){
     const events=group.flatMap(r=>r.ev[k]).filter(q=>route==="all"||q.source===route);
     const waits=events.map(q=>q.elapsed_rpc_ms).sort((x,y)=>x-y);
     const cells=ui.summary[i];
     assert.equal(cells[0],k);assert.equal(numeric(cells[1]),events.length);quantity+=events.length;
     for(const [j,p] of [.50,.95,.99,1].entries()){
      const ref=quant(waits,p),actual=numeric(cells[2+j]);
      if(ref===null)assert.equal(actual,null);else assert(Math.abs(ref-actual)<.00501,ref+" vs "+actual)
     }
     const delivery=total(events,q=>q.receive>=0),first=total(events,q=>q.receive===q.snap+5);
     assert.deepEqual(cells.slice(6,9).map(numeric),[waits.filter(x=>x>500).length,delivery,first]);
     for(const [j,count] of [events.length,delivery].entries()){
      const v=cells[9+j];
      if(!count)assert.equal(v,"—");else assert(Math.abs(numeric(v.replace("%",""))-100*first/count)<.00501)
     }
     assert.deepEqual(cells.slice(11).map(numeric),[events.length-delivery,total(events,x=>x.resolution==="rejected"),
       total(events,x=>x.activation>=0),total(events,x=>x.tokens)]);
    }
    assert.equal(ui.disabled,!quantity);
    const row=data[ui.id],p=row.paths[pair];
    assert.equal(ui.table,total(pair.split("-"),k=>row.ev[k].length));assert.equal(ui.checked,p.common);
    assert.equal(ui.marked,p.checks.some(q=>q.delivery_changed||q.selection_changed)?2:0);
    assert.equal(ui.choices.length,ui.marked?5:0);
    if(ui.marked)for(const side of [0,1])assert.equal(ui.choices.filter(x=>x[side]==="首选").length,1);
    return {...ui,quantity}
   }
   async function save(key,expected){
    const [dl]=await Promise.all([page.waitForEvent("download"),page.click("#"+key)]);
    const dest=path.join(out,w+"-"+dl.suggestedFilename());await dl.saveAs(dest);
    const text=fs.readFileSync(dest,"utf8");assert(text.startsWith("\ufeff"));
    assert.equal(text.trim().split(/\r?\n/).length,expected+1);
    assert(text.includes("first_boundary")&&text.includes("in_common_history")&&text.includes("selection_changed"))
   }
   const pair=d.pairs[0],init=await inspect(data,pair);
   await save("save",init.quantity);await save("tickets",init.table);
   await page.screenshot({path:path.join(out,"view-"+w+".png"),fullPage:true});
   await page.click("#next");assert.equal((await inspect(data,pair)).id,1);await page.click("#prev");
   assert.equal((await inspect(data,pair)).id,0);
   for(const id of d.pairs){
    await page.selectOption("#pair",id);await inspect(data,id);
    for(const route of ["Local","all","Full"]){
      await page.selectOption("#route",route);await inspect(data,id,route)
    }
    const by={score:p=>p.checks.some(v=>v.scores_changed),choice:p=>p.checks.some(v=>v.selection_changed),
       delivery:p=>p.delivery_change,changed:p=>p.action>=0,same:p=>p.same,gain:p=>p.gain,loss:p=>p.loss};
    for(const [name,fn] of Object.entries(by)){
     await page.selectOption("#condition",name);await inspect(data.filter(x=>fn(x.paths[id])),id);
    }
    await page.selectOption("#condition","all")
   }
   await page.click("#reset");
   // Each viewport covers 24 starts. Across all four we inspect every match for the primary contrast.
   const index=[1390,830,390,320].indexOf(w);
   for(const row of data.slice(index*24,(index+1)*24)){
    await page.selectOption("#game",String(row.i));
    assert.equal((await inspect(data,pair)).id,row.i)
   }
   const chosen=data[76];
   for(const key of ["scene","seed","opp"])await page.selectOption("#"+key,String(chosen[key]));
   await page.selectOption("#route","all");const state=await inspect([chosen],pair,"all");
   await save("save",state.quantity);
   await page.reload();await page.locator("#reader").waitFor({state:"visible"});
   assert.equal((await inspect([chosen],pair,"all")).hash,state.hash);
   await page.click("#reset");await inspect(data,pair);
   assert.deepEqual(errors,[]);
   receipt.push({w,h,cases,paid:init.quantity,pairs:init.items.length,offline:true,portable:justFile||portable});
   console.log("OK",w,cases,"states");await page.close()
  }
  fs.writeFileSync(path.join(out,"check.json"),JSON.stringify(receipt,null,2)+"\n")
 }finally{await browser.close()}
}
main().catch(e=>{console.error(e);process.exitCode=1});
