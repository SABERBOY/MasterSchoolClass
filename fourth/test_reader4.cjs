"use strict";
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url"),{chromium}=require("playwright");
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking","--disable-component-update"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
fs.mkdirSync(out,{recursive:true});
async function check(page,w){
 const data=await page.evaluate(()=>({
    width:document.documentElement.scrollWidth,
    missing:/undefined|NaN|Infinity|\[object Object\]/.test(document.body.innerText),
    badPaths:[...document.querySelectorAll("svg [d],svg [points],svg [transform]")].filter(a=>/undefined|NaN|Infinity/.test(a.outerHTML)).length,
    names:[...document.querySelectorAll("nav [aria-current]")].map(x=>x.textContent),
    solo:typeof pair!=="undefined"&&pair?.stage==="Custom",
    forms:[...document.querySelectorAll("select")].filter(x=>!x.options.length||x.value==="").map(x=>x.id),
    anchors:[...document.querySelectorAll("a")].filter(a=>!a.href||!a.href.startsWith("file:")).map(x=>x.outerHTML)
 }));
 assert(data.width<=w+1,"width "+w+" overflow to "+data.width);
 assert.equal(data.missing,false);assert.equal(data.badPaths,0);assert.equal(data.names.length,data.solo?0:1);
 assert.deepEqual(data.forms,[]);assert.deepEqual(data.anchors,[]);
}
async function run(slug,action,settings={}){
 const file=fs.statSync(src).isFile(),suffix=slug==="index"?"":"-"+slug[0].toUpperCase()+slug.slice(1);
 const browser=await chromium.launch(cfg),receipts=[];
 try{
  for(const [w,h,one] of settings.sizes||[[1400,1030,false],[832,1100,true],[390,844,false],[320,740,true]]){
   const doc=file?src:one?path.resolve(src,"../output/NPC-Phase4"+suffix+".html"):path.join(src,slug+".html");
   const page=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true,offline:true,reducedMotion:"reduce"});
   const errors=[];
   page.on("pageerror",e=>errors.push(e.stack));page.on("request",r=>{if(/^https?:/.test(r.url()))errors.push("HTTP "+r.url())});
   page.on("console",msg=>{if(msg.type()==="error")errors.push(msg.text())});page.setDefaultTimeout(8000);
   const url=pathToFileURL(doc).href;
   await page.goto(url);assert.deepEqual(errors,[]);
   const snapshot=async(s,target)=>{const name=path.join(out,slug+"-"+w+"-"+s+".png");
    if(target)await page.locator(target).screenshot({path:name});else await page.screenshot({path:name,fullPage:true});};
   const stats=await action({page,url,w,h,assert,inspect:()=>check(page,w),snapshot});
   await check(page,w);assert.deepEqual(errors,[]);
   receipts.push({w,h,file:path.basename(doc),...stats,errors});await page.close();
   console.log(slug,"PASS",JSON.stringify(receipts.at(-1)));
  }
 }finally{await browser.close()}
 fs.writeFileSync(path.join(out,slug+".json"),JSON.stringify(receipts,null,2)+"\n");
}
module.exports={run};
