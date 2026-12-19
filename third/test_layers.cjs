"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
fs.mkdirSync(out,{recursive:true});
async function run(){
 const browser=await chromium.launch({headless:true,args:["--disable-gpu","--disable-background-networking"],
 executablePath:process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe"});
 const results=[];
 try{
 for(const w of [1390,830,390,320]){
   const page=await browser.newPage({viewport:{width:w,height:900},acceptDownloads:true});
   const errors=[];
   page.on("pageerror",e=>errors.push(e.message));
   page.on("request",r=>{if(!r.url().startsWith("file:")&&!r.url().startsWith("blob:"))errors.push(r.url())});
   await page.goto(pathToFileURL(src).href);
   await page.locator("#matrix button").first().waitFor({timeout:12000});
   await page.screenshot({path:path.join(out,w+".png"),fullPage:true});
   assert.match(await page.locator("#summary").textContent(),/\+6\.68点/);
   let total=0,views=0;
   for(let i=0;i<6;i++){
     await page.selectOption("#pair",String(i));
     const ks=await page.locator("#metric option").evaluateAll(xs=>xs.map(x=>x.value));
     assert.equal(ks.length,i===2||i===3?3:5);
     for(const key of ks){
       await page.selectOption("#metric",key);
       const p=await page.evaluate(([i,key])=>{
         const rs=DATA[i].rows.filter(r=>r.mode==="cell"),bs=[...document.querySelectorAll("#matrix button")];
         const bad=bs.filter(b=>{
           let r=rs.find(x=>x.value===b.dataset.id);
           return !r||Math.abs(Number(b.textContent.replace("−","-"))-100*r[key])>.005001||b.scrollWidth>b.clientWidth+1||b.clientHeight<40;
         });
         const invalid=/undefined|null|NaN|Infinity/.test(document.body.innerText);
         return [bs.length,bad.map(x=>x.dataset.id),document.documentElement.scrollWidth,invalid];
       },[i,key]);
       assert.deepEqual(p,[36,[],w,false]);total+=p[0];views++;
     }
     for(const k of ["opponent","scene","seed","lag"]){
       await page.selectOption("#omit",k);
       assert.equal(await page.locator("#impact div").count(),1+({opponent:4,seed:3,lag:3,scene:2})[k]);
     }
   }
   await page.selectOption("#pair","4");
   await page.locator('[data-id="43/Balanced/5"]').click();
   assert.match(await page.locator("#detail").textContent(),/\+18\.54%/);
   const mark=page.url();
   await page.reload();
   assert.equal(page.url(),mark);assert.match(await page.locator("#detail").textContent(),/\+18\.54%/);
   const [dl]=await Promise.all([page.waitForEvent("download"),page.locator("#save").click()]);
   await dl.saveAs(path.join(out,w+".csv"));
   const lines=fs.readFileSync(path.join(out,w+".csv"),"utf8").trim().split(/\r?\n/);
   assert.equal(lines.length,37);assert(lines[1].startsWith("P2,Route65,Fusion,"));
   assert.equal(await page.locator('#matrix button[aria-pressed="true"]').count(),1);
   assert(fs.existsSync(path.resolve(path.dirname(src),await page.locator("header a").getAttribute("href"))));
   assert.deepEqual(errors,[]);results.push({w,views,total,case:mark.split("#")[1]});await page.close();
 }
 }finally{await browser.close()}
 fs.writeFileSync(path.join(out,"receipt.json"),JSON.stringify(results,null,2)+"\n");
 console.log("COMPLETE",JSON.stringify(results));
}
run().catch(e=>{console.error(e);process.exitCode=1});
