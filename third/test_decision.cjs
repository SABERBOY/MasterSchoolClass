"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
fs.mkdirSync(out,{recursive:true});
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
async function main(){
 const browser=await chromium.launch(cfg),receipts=[];
 try{
  for(const [w,h,one] of [[1390,1100,false],[830,1130,true],[390,844,false],[320,740,true]]){
   const doc=fs.statSync(src).isFile()?src:one?fs.existsSync(path.join(src,"single.html"))?path.join(src,"single.html"):path.resolve(src,"../output/NPC-Phase3-Decision.html"):path.join(src,"decision.html");
   const page=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true});
   const errors=[];page.on("pageerror",e=>errors.push(e.message));page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("HTTP "+r.url())});
   await page.goto(pathToFileURL(doc).href);
   await page.locator("#work").waitFor({state:"visible",timeout:15000});
   const inspect=async()=>{const s=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,cols:document.querySelectorAll(".choice").length,
     actions:document.querySelectorAll(".arrows div").length,n:document.querySelector("#pos").max,info:document.querySelector("#ids").textContent,
     kpis:[...document.querySelectorAll("#totals b")].map(x=>x.textContent),body:document.body.innerText.includes("undefined")||document.body.innerText.includes("NaN")}));
     assert(s.scroll<=w+1,"overflow "+w+" vs "+s.scroll);assert(!s.body);assert.equal(s.cols,6);assert.equal(s.actions,5);return s};
   const count=await page.locator("#set option").count();const runs=[];
   for(let i=0;i<count;i++){
    if(i){await page.selectOption("#set",String(i));await page.locator("#work").waitFor({state:"visible"})}
    const a=await inspect();
    if(i===0)await page.screenshot({path:path.join(out,"first-"+w+".png"),fullPage:w>=800});
    if(i===count-1){
     assert.equal(a.n,"4622");assert.deepEqual(a.kpis,["4,622","864","170 / 117","0.05335","0.06202"]);
    }
    for(const [v,j] of [["gain",0],["loss",1]]){await page.selectOption("#change",v);const g=await inspect();
      assert.equal(Number(g.n),Number(a.kpis[2].split(" / ")[j].replaceAll(",","")));assert(await page.isEnabled("#next"));
      await page.click("#next");assert.equal(await page.inputValue("#pos"),"2");await page.click("#prev");
      await page.fill("#pos","3");await page.press("#pos","Tab");assert.equal(await page.inputValue("#pos"),"3");}
    await page.click("button.choice[data-j='5']");assert((await page.textContent("#detail")).includes("即时规则"));
    for(let j=0;j<5;j++){await page.click("button.choice[data-j='"+j+"']");await inspect()}
    const [dl]=await Promise.all([page.waitForEvent("download"),page.click("#save")]);
    const file=path.join(out,"n"+i+"-"+w+".json");await dl.saveAs(file);
    const r=JSON.parse(fs.readFileSync(file,"utf8"));assert.equal(r.record.y.length,6);assert.equal(r.record.y[r.record.sel.v9e][4],1);assert(r.record.y[r.record.sel.Fusion][4]!==1);
    await page.click("#reset");await page.fill("#jump",r.case_id);await page.click("#find");
    assert((await inspect()).info.includes(r.case_id));
    if(i===0&&w>=800)await page.screenshot({path:path.join(out,"loss-"+w+".png"),fullPage:true});
    await page.selectOption("#ref","StateLikeFusion");await page.selectOption("#lag","30");await page.selectOption("#seed","97");
    await page.selectOption("#opp","Counter");await page.selectOption("#seen","0");await inspect();
    await page.selectOption("#change","diff");await page.click("#reset");assert.equal((await inspect()).n,a.n);
    await page.fill("#jump","no-match");await page.press("#jump","Enter");assert((await page.textContent("#message")).includes("未找到"));
    runs.push({n:a.n,kpis:a.kpis,example:r.case_id});
   }
   assert.deepEqual(errors,[]);receipts.push({w,h,one:one||fs.statSync(src).isFile(),runs});await page.close();console.log("ok",w,runs.map(x=>x.n));
  }
 }finally{await browser.close()}
 fs.writeFileSync(path.join(out,"checks.json"),JSON.stringify(receipts,null,2)+"\n");
}
main().catch(e=>{console.error(e);process.exitCode=1});
