"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]),out=path.resolve(process.argv[3]);
fs.mkdirSync(out,{recursive:true});
const cfg={headless:true,args:["--disable-gpu","--disable-background-networking"]};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))cfg.executablePath=chrome;
async function main(){
 const browser=await chromium.launch(cfg),records=[];
 try{
 for(const [w,h,doc] of [[1390,1150,"index.html"],[820,1000,"single.html"],[390,844,"index.html"],[320,740,"single.html"]]){
  const p=await browser.newPage({viewport:{width:w,height:h},acceptDownloads:true});
  p.setDefaultTimeout(12000);
  const issues=[];
  p.on("console",m=>{if(m.type()==="error")issues.push(m.text())});
  p.on("pageerror",e=>issues.push(e.message));
  p.on("request",r=>{if(/^https?:/.test(r.url()))issues.push(r.url())});
  const actual=fs.statSync(src).isFile()?src:fs.existsSync(path.join(src,'gate.html'))?
    (doc==='index.html'?path.join(src,'gate.html'):path.resolve(src,'../output/NPC-Phase3-Gate.html')):path.join(src,doc);
  await p.goto(pathToFileURL(actual).href);
  const wait=()=>p.waitForFunction(()=>document.querySelectorAll(".chart").length===2&&!document.querySelector("#pair").hidden);
  const width=async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"overflow "+w);
  await wait();await width();
  const count=await p.locator('#game option').count();
  assert.equal(count,await p.evaluate(()=>MCERT.allPairs.length/2));
  const first=await p.locator('#left .match').innerText();
  await p.click('#next');await wait();assert.notEqual(await p.locator('#left .match').innerText(),first);
  await p.click('#prev');await wait();assert.equal(await p.locator('#left .match').innerText(),first);
  await p.selectOption('#outcome','change');await wait();
  const tick=await p.locator('#events button').nth(3).getAttribute('data-at');
  assert.equal(await p.locator('#scrub').inputValue(),String(Number(tick)/5));
  await p.click('#back');await p.click('#forward');
  assert.equal(await p.locator('#scrub').inputValue(),String(Number(tick)/5));
  await p.click('#play');await p.waitForFunction(t=>Number(document.querySelector('#scrub').value)*5>t,Number(tick));
  if(await p.locator('#play').textContent()==='暂停')await p.click('#play');
  await p.locator('.req button').first().click();await width();
  assert.equal(await p.locator('.req[open] .scores b').count(),5);
  await p.locator('#events button').nth(3).click();
  const [download]=await Promise.all([p.waitForEvent('download'),p.click('#download')]);
  const obj=JSON.parse(fs.readFileSync(await download.path(),'utf8'));
  assert.equal(obj.pair.first_action,Number(tick));
  for(const g of Object.values(obj.games)){assert(g.steps.length>0 && g.calls.length>0);assert(obj.states[g.final]);for(const v of g.steps)assert(obj.states[v[0]])}
  await p.evaluate(()=>window.scrollTo(0,0));
  await p.screenshot({path:path.join(out,'gate-'+w+'.png'),fullPage:w<=390});
  await p.selectOption('#arm','Core');await wait();
  assert.match(await p.locator('#left .match').innerText(),/_Core_/);
  await p.selectOption('#outcome','');await p.selectOption('#lag','30');await p.selectOption('#opp','Counter');await wait();
  if(await p.locator('#map option').count()>2){
   await p.selectOption('#map','thin');await p.selectOption('#seed','97');await wait();
   assert.match(await p.locator('#left .match').innerText(),/s97_.*_3_thin_Model_Core_30/);
  }
  await p.click('#reset');await wait();assert.equal(await p.locator('#game option').count(),count);
  await width();assert.deepEqual(issues,[]);
  records.push({w,h,doc:path.basename(actual),count,tick:Number(tick),exported:Object.keys(obj.games).length});
  console.log('pass',w,path.basename(actual),count);await p.close();
 }
 }finally{await browser.close()}
 fs.writeFileSync(path.join(out,'passes.json'),JSON.stringify(records,null,2))
}
main().catch(e=>{console.error(e);process.exitCode=1});
