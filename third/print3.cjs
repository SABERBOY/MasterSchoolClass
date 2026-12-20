"use strict";
// Typeset the editable local Chinese study. These layout checks precede a separate PDF raster review.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {chromium}=require("playwright"),{pathToFileURL}=require("node:url");
const root=path.resolve(__dirname,".."),tmp=path.join(root,"tmp/pdfs/t3");
const src=path.resolve(process.argv[2]||path.join(root,"phase3/book.html"));
const out=path.resolve(process.argv[3]||path.join(root,"output/pdf/NPC第三阶段实验报告.pdf"));
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
async function render(){
 for(const p of [tmp,path.dirname(out)])fs.mkdirSync(p,{recursive:true});
 const browser=await chromium.launch({headless:true,args:["--disable-gpu","--disable-background-networking"],executablePath:fs.existsSync(chrome)?chrome:undefined});
 try{
  const page=await browser.newPage({viewport:{width:1020,height:1280}});
  const warnings=[];
  page.on("pageerror",e=>warnings.push(e.message));
  page.on("request",r=>{if(!r.url().startsWith("file:"))warnings.push(r.url())});
  await page.emulateMedia({media:"print"});
  await page.goto(pathToFileURL(src).href);
  await page.evaluate(()=>document.fonts.ready);
  const layout=await page.evaluate(()=>[...document.querySelectorAll("article")].map((p,i)=>{
   const m=p.querySelector("main"),f=p.querySelector("footer"),r=e=>e.getBoundingClientRect();
   const over=[...p.querySelectorAll("main h1,main h2,main h3,main p,main table,main tr,main td,main th,main div,main pre,main section,header,footer")].filter(e=>{
    const b=r(e);
    return (b.width>1&&(b.left<r(m).left-2||b.right>r(m).right+2))||e.scrollWidth>e.clientWidth+1
   }).map(e=>e.innerText.slice(0,20));
   return {page:i+1,title:p.querySelector("h1").innerText,gap:Math.floor(r(f).top-r(m).bottom),over,
      n:m.innerText.length,errors:/undefined|NaN|Infinity|待填写|占位符|TODO/.test(p.innerText)};
  }));
  assert.deepEqual(warnings,[]);
  for(const p of layout)console.log(p.page,p.gap,p.n,p.title.replaceAll("\n",""),...p.over);
  fs.writeFileSync(path.join(tmp,"layout.json"),JSON.stringify(layout,null,2));
  if(!process.argv.includes("--inspect")){
   assert.equal(layout.length,25);
   for(const p of layout)assert(p.gap>=12&&!p.over.length&&!p.errors,"Check page "+p.page);
  }
  await page.pdf({path:out,format:"A4",printBackground:true,preferCSSPageSize:true,tagged:true,outline:true,
     margin:{left:0,right:0,top:0,bottom:0}});
  console.log("PDF",fs.statSync(out).size,"bytes",layout.length,"pages")
 }finally{await browser.close()}
}
render().catch(e=>{console.error(e);process.exitCode=1});
