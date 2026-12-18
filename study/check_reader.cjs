"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]||"phase2"),out=path.resolve(process.argv[3]||"tmp/reader");
const pre=process.argv.includes("--pre");
fs.mkdirSync(out,{recursive:true});
const config={args:["--disable-gpu","--disable-background-networking"],headless:true};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))config.executablePath=chrome;
async function run(){
 const browser=await chromium.launch(config);
 try {
  for(const [w,h] of [[1390,980],[810,1040],[390,844],[320,740]]){
   const page=await browser.newPage({viewport:{width:w,height:h},deviceScaleFactor:1});
   const errs=[];
   page.setDefaultTimeout(5500);
   page.on("pageerror",e=>{console.error(e);errs.push(e.message)});
   page.on("request",r=>{if(!r.url().startsWith("file:"))errs.push("Nonlocal URL")});
   await page.goto(pathToFileURL(src.endsWith(".html")?src:path.join(src,"index.html")).href);
   await page.waitForSelector("#field svg");
   const text=id=>page.locator(id).innerText();
   async function screen(tab){
    assert.equal(errs.length,0,errs.join(" | "));
    const problem=await page.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth]);
    assert(problem[0]<=problem[1]+1,tab+" overflow "+JSON.stringify(problem));
    await page.screenshot({path:path.join(out,w+"-"+tab+".png"),fullPage:true})
   }
   const switchTo=async tab=>{
     await page.click(`.tabs a[href="#${tab}"]`);
     await page.waitForFunction(t=>document.querySelector(".tabs a[aria-current]").hash==="#"+t,tab)
   };
   assert.match(await text("#ticket"),/固守/);
   assert.match(await text("#ticket"),/条件已经消失/);
   await screen("A");
   await page.click("#prev");assert.match(await text("#ticket"),/安全树接管/);
   await page.click("#next");
   await page.selectOption("#xarm","Full");assert.match(await text("#ticket"),/复查拦截/);
   await page.click('#example [data-key="spare"]');assert.match(await text("#ticket"),/首次执行/);
   await page.click('#example [data-key="old"]');assert.match(await text("#ticket"),/原焦点已消失/);
   await page.click("#prev");assert.match(await text("#ticket"),/13\.00/);
   await page.click("#prev");assert.match(await text("#ticket"),/28\.00/);
   await page.selectOption("#stress","thin");assert.match(await text("#auditA"),/5,281/);
   await switchTo("B");await page.waitForSelector("#btable td");
   await screen("B");
   await page.click('#stage [data-key="proposed"]');assert.match(await text("#v9e"),/884/);
   await page.click("#none");assert.match(await text("#score"),/全否/);
   await page.click("#different");const tag=await text("#score .choice");
   await page.click('#history [data-key="1"]');assert.notEqual(await text("#score .choice"),tag);
   await page.click("#wording");await page.selectOption("#snap","63");assert(await page.locator("#nextB").isDisabled());
   await switchTo("C");await page.waitForSelector("#matrix button");
   assert.match(await text("#thresholds"),/76\.69%/);await screen("C");
   await page.click('[data-map="p4"]');assert.match(await text("#middle"),/27 \/ 30/);
   assert(await page.locator('#cohort [data-key="confirmation"]').isDisabled());
   await page.click('[data-map="base"]');await page.click('#cohort [data-key="confirmation"]');
   assert.match(await text("#thresholds"),/98\.44%/);
   if(!pre){
    await switchTo("D");await page.waitForSelector("#field svg");
    await screen("D");
    await page.selectOption("#dlag","30");await page.selectOption("#darm","A1");
    await page.waitForFunction(()=>document.querySelector("#ticket code.large, #ticket .muted code")&&document.querySelector("#ticket").innerText.includes("_A1_30"));
    assert.match(await text("#dmetrics"),/零执行/);
    await page.selectOption("#dopp","Counter");await page.selectOption("#dmap","p4");
    await page.selectOption("#darm","Rule");await page.waitForFunction(()=>document.querySelector("#ticket").innerText.includes("_Rule_Watch_30"));
    await page.click("#calllist button");await page.click("#next");
    if(w===1390){
     assert.equal(await page.evaluate(async()=>await verifyReader()),3024);
     if(src.endsWith(".html"))assert(await page.evaluate(()=>document.querySelector(".read").href.startsWith("blob:")));
    }
   }
   assert.deepEqual(errs,[]);await page.close();console.log("OK",w,h)
  }
 } finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
