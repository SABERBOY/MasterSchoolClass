// Render the editable local handbook with the same browser that tests the replay page.
const {chromium}=require('playwright');
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict');
const {pathToFileURL}=require('node:url');
const root=path.resolve(__dirname,'..'),out=path.join(root,'output','pdf');
const tmp=path.join(root,'tmp','pdfs');
for(const dir of [out,tmp]) fs.mkdirSync(dir,{recursive:true});
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.LAB_BROWSER||'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',args:['--disable-gpu','--disable-background-networking']});
 try{
   const p=await browser.newPage({viewport:{width:1080,height:1330}});
   let errors=[];
   p.on('pageerror',e=>errors.push(String(e)));
   p.on('console',x=>{if(x.type()==='error')errors.push(x.text())});
   p.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External request')});
   await p.emulateMedia({media:'print'});
   await p.goto(pathToFileURL(path.join(__dirname,'handbook.html')).href,{waitUntil:'load'});
   await p.evaluate(()=>document.fonts.ready);
   const pages=await p.evaluate(()=>Array.from(document.querySelectorAll('.page')).map((el,j)=>{
      const body=el.querySelector('main'),section=body.getBoundingClientRect(),foot=el.querySelector('footer').getBoundingClientRect();
      const over=[...el.querySelectorAll('td,th,p,pre,h1,h2,h3,header,footer,.bar,div')].filter(x=>x.scrollWidth>x.clientWidth+1).map(x=>[x.className,x.textContent.slice(0,39)]);
      return {n:j+1,title:el.querySelector('h1').textContent,gap:Math.round(foot.top-section.bottom),length:body.textContent.length,over,
        photos:[...el.querySelectorAll('img')].filter(x=>!x.naturalWidth).map(x=>x.src),empty:[...el.querySelectorAll('[data-table]')].filter(x=>!x.childElementCount).length};
   }));
   fs.writeFileSync(path.join(tmp,'layout.json'),JSON.stringify(pages,null,2));
   console.log(pages.map(x=>[x.n,x.title,x.gap,x.over.length]).join('\n'));
   assert.deepEqual(errors,[]);
   assert.ok(pages.length===11);
   for (const x of pages)assert.ok(x.gap>=12&&x.over.length===0&&!x.photos.length&&!x.empty,'page '+JSON.stringify(x));
   const target=path.join(out,'NPC实验手册.pdf');
   await p.pdf({path:target,format:'A4',printBackground:true,preferCSSPageSize:true,tagged:true,outline:true,margin:{top:0,left:0,right:0,bottom:0}});
   console.log('PDF',target,fs.statSync(target).size);
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
