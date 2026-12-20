"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]),small=process.argv.includes("--preview");
fs.mkdirSync(out,{recursive:true});
async function run(){
 const browser=await chromium.launch({headless:true,args:["--disable-gpu","--disable-background-networking"],
  executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const results=[];
 try{
  for(const w of [1390,830,390,320]){
   const page=await browser.newPage({viewport:{width:w,height:925},acceptDownloads:true});
   const errors=[];
   page.on("pageerror",e=>errors.push(e.message));
   page.on("console",m=>{if(m.type()==="error")errors.push(m.text())});
   page.on("request",r=>{if(!r.url().startsWith("file:")&&!r.url().startsWith("blob:"))errors.push(r.url())});
   await page.goto(pathToFileURL(src).href);
   const ready=()=>page.locator("#reader").waitFor({state:"visible",timeout:15000});
   await ready();
   const inspect=()=>page.evaluate(()=>({
     n:document.getElementById("pick").length,info:document.getElementById("count").textContent,
     pair:+document.getElementById("compare").value,hash:location.hash,route:document.querySelector("#route button[aria-pressed=true]")?.dataset.i,
     result:document.getElementById("single").innerText,ci:document.getElementById("ci").innerText,
     dif:Array.from(document.querySelectorAll("#dif strong"),x=>x.innerText),
     bad:[...document.querySelectorAll("button,.cell,.methodRow,.casegrid>div,#dif>div,#dif strong,.facts>div,.move,#topline,header,body")]
       .filter(u=>u.clientWidth&&u.scrollWidth>u.clientWidth+2).map(u=>u.outerHTML.slice(0,140))
   }));
   const first=await inspect();
   assert.equal(first.n,small?48:1152);assert.equal(first.route,"0");assert.deepEqual(first.bad,[]);
   await page.screenshot({path:path.join(out,w+".png"),fullPage:true});
   await page.click("#next");const next=await inspect();assert.notEqual(first.hash,next.hash);
   await page.click("#prev");assert.equal((await inspect()).hash,first.hash);
   let [download]=await Promise.all([page.waitForEvent("download"),page.click("#save")]);
   const file=path.join(out,"pairs-"+w+".csv");await download.saveAs(file);
   const lines=fs.readFileSync(file,"utf8").trim().split("\r\n");assert.equal(lines.length,first.n+1);
   function fields(r){return r.slice(1,-1).split('","')}
   const cols=fields(lines[0]),data=lines.slice(1).map(r=>{
     const values=fields(r);assert.equal(values.length,cols.length);return Object.fromEntries(cols.map((k,i)=>[k,values[i]]));
   });
   function rates(prefix){
    const sum=f=>data.reduce((s,r)=>s+(+r[prefix+f]),0);
    return [data.filter(x=>x[prefix+"result"]==="1").length/data.length,(sum("drift")+sum("cooldown"))/sum("delivered"),
    sum("proposal_steps")/sum("eligible"),600*sum("tokens")/sum("ticks"),600*sum("rpc_ms")/sum("ticks")];
   }
   const a=rates("new_"),b=rates("base_");
   for(let i=0;i<5;i++)assert(Math.abs((a[i]-b[i])*(i<3?100:1)-parseFloat(first.dif[i].replaceAll(",","").replace("−","-")))<(i<3?.0051:.0501));
   for(const [selector,expected] of [["#board button",[1,2,3,4]],["#route button",[1,11,12,0]]]){
    for(let i=0;i<4;i++){await page.locator(selector).nth(i).click();assert.equal((await inspect()).pair,expected[i])}
   }
   await page.selectOption("#kind","gain");
   const gained=(await inspect()).n;
   assert.equal(gained,data.filter(x=>x.new_result==="1"&&x.base_result!=="1").length);
   await page.selectOption("#kind","loss");
   assert.equal((await inspect()).n,data.filter(x=>x.new_result!=="1"&&x.base_result==="1").length);
   await page.selectOption("#kind","masked");await page.selectOption("#compare","1");
   assert.equal((await inspect()).n,0);assert(await page.isDisabled("#pick"));assert(await page.isDisabled("#prev"));
   await page.selectOption("#kind","all");
   const all=await page.evaluate(async()=>{
    const f=id=>document.getElementById(id);
    let n=0,m=0,bad=[];
    for(const profile of ["thin","p16d90"]){
     f("map").value=profile;
     for(let j=0;j<17;j++){
      f("compare").value=String(j);
      for(let i=0;i<5;i++){
       f("metric").value=String(i);f("metric").dispatchEvent(new Event("change"));
       n++;m+=f("pick").length;
       if(document.body.scrollWidth>innerWidth+1||/undefined|NaN|Infinity/.test(f("reader").innerText))bad.push([profile,j,i]);
      }
     }
    }
    return [n,m,bad];
   });
   assert.deepEqual(all,[170,170*first.n,[]]);
   await page.selectOption("#map","thin");await page.selectOption("#lag","30");
   await page.selectOption("#opp","Counter");await page.selectOption("#seed",small?"17":"97");
   const narrow=await inspect();assert.equal(narrow.n,small?4:32);assert.deepEqual(narrow.bad,[]);
   await page.click("#next");const bookmarked=await inspect();await page.reload();await ready();
   assert.equal((await inspect()).result,bookmarked.result);
   await page.click("#reset");assert.equal((await inspect()).hash,first.hash);
   if(!small){
    assert.match(first.ci,/95%/);
    const links=await page.locator("a").evaluateAll(t=>t.map(x=>x.getAttribute("href")));
    for(const link of links)assert(fs.existsSync(path.resolve(path.dirname(src),link)),link);
   }
   assert.deepEqual(errors,[]);
   results.push({w,views:all[0],n:first.n,dif:first.dif,bookmark:bookmarked.hash,errors});
   await page.close();console.log("PASS",w,all[0],first.n,first.dif);
  }
  fs.writeFileSync(path.join(out,"check.json"),JSON.stringify(results,null,2));
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
