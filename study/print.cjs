"use strict";
const {chromium}=require("playwright"),path=require("node:path"),fs=require("node:fs");
const {pathToFileURL}=require("node:url"),assert=require("node:assert/strict");
const root=path.resolve(__dirname,"..");
const src=path.resolve(process.argv[2]||path.join(root,"phase2/book.html"));
const out=path.resolve(process.argv[3]||path.join(root,"output/pdf/NPC第二阶段实验报告.pdf"));
const tmp=path.join(root,"tmp/pdfs/second");
for(const dir of [path.dirname(out),tmp])fs.mkdirSync(dir,{recursive:true});
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
async function render(){
 const browser=await chromium.launch({headless:true,executablePath:fs.existsSync(chrome)?chrome:undefined,
   args:["--disable-gpu","--disable-background-networking"]});
 try{
  const page=await browser.newPage({viewport:{width:1020,height:1300}});
  const errors=[];
  page.on("request",r=>{if(!r.url().startsWith("file:"))errors.push("nonlocal resource")});
  page.on("pageerror",e=>errors.push(String(e)));
  await page.emulateMedia({media:"print"});
  await page.goto(pathToFileURL(src).href,{waitUntil:"load"});
  await page.evaluate(()=>document.fonts.ready);
  const layout=await page.evaluate(()=>[...document.querySelectorAll("article")].map((p,i)=>{
   const rect=n=>n.getBoundingClientRect();
   let m=p.querySelector("main"),f=p.querySelector("footer"),h=p.querySelector("h1");
   let over=[...p.querySelectorAll("h1,h2,h3,table,td,th,div,pre,p,footer,header,span")].filter(e=>{
     let r=rect(e);return r.right>rect(m).right+2||r.left<rect(m).left-2||e.scrollWidth>e.clientWidth+1
   }).map(e=>e.innerText.slice(0,22));
   return {page:i+1,title:h.innerText,gap:Math.round(rect(f).top-rect(m).bottom),length:m.innerText.length,over}
  }));
  fs.writeFileSync(path.join(tmp,"layout.json"),JSON.stringify(layout,null,2));
  for(const p of layout)console.log(p.page,p.title,p.gap,p.length,...p.over);
  assert.equal(errors.length,0);
  if(!process.argv.includes("--inspect")){
    assert.equal(layout.length,18);
    for(const p of layout)assert(p.gap>12&&!p.over.length,"Overflow on page "+p.page)
  }
  await page.pdf({path:out,format:"A4",printBackground:true,preferCSSPageSize:true,outline:true,tagged:true,
    margin:{top:0,bottom:0,left:0,right:0}});
  console.log("Printed",out,fs.statSync(out).size)
 }finally{await browser.close()}
}
render().catch(e=>{console.error(e);process.exitCode=1});
