// Local smoke and viewport regression. No web calls or live services.
const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const {pathToFileURL}=require('url');
const {chromium}=require('playwright');
const root=path.resolve(__dirname,'..'),out=path.join(root,'logs','browser');
fs.mkdirSync(out,{recursive:true});
const url=pathToFileURL(path.join(root,'report','index.html')).href;
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.LAB_BROWSER||'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',args:['--disable-gpu','--disable-background-networking']});
 let errors=[],logs=[];
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1024}});
  page.on('pageerror',e=>errors.push(e.message));
  page.on('console',m=>{if(m.type()==='error') errors.push(m.text())});
  page.on('request',r=>{if(!r.url().startsWith('file:'))errors.push('External request')});
  await page.goto(url,{waitUntil:'load'});
  const value=id=>page.locator('#'+id).inputValue();
  const text=id=>page.locator('#'+id).textContent();
  const select=(id,v)=>page.selectOption('#'+id,String(v));
  assert.deepEqual(errors,[]);
  assert.equal(await value('arm'),'Full');
  assert.equal(await value('lag'),'15');
  assert.equal(await value('seed'),'17');
  assert.match(await text('identifier'),/e17_1000000_2_15_Full/);
  await page.screenshot({path:path.join(out,'start.png'),fullPage:true});
  assert.equal(await value('seek'),'3');
  await page.click('#next');assert.equal(await value('seek'),'4');
  await page.click('#previous');assert.equal(await value('seek'),'3');
  await select('member',7);assert.match(await text('memberinfo'),/对手脚本/);
  await select('member',-1);
  await select('example',0);assert.equal(await value('seed'),'97');
  assert.equal(await value('seek'),'26');
  assert.match(await text('explain'),/执行 13.0 s/);
  await page.locator('#explain button').nth(1).click();assert.equal(await value('seek'),'25');
  await select('example',1);assert.match(await text('explain'),/目标退场/);
  await select('example',2);assert.equal(await value('arm'),'A1');
  assert.match(await text('counters'),/无分母/);
  await select('example',3);assert.match(await text('explain'),/高 17.45 分/);
  await page.locator('#events button').first().click();
  await select('arm','B1');assert.equal(await value('seed'),'0');assert.equal(await value('lag'),'0');
  await select('arm','B2');await select('seed','43');await select('opp','Evasive');
  assert.match(await text('identifier'),/e43_1000000_1_0_B2/);
  await select('speed','4');await page.click('#play');
  await page.waitForFunction(()=>Number(document.getElementById('seek').value)>=2);
  await page.click('#play');assert.equal(await text('play'),'播放');
  await select('dataset','wall');assert.equal(await value('lag'),'-1');assert.equal(await value('arm'),'Full');
  const n=await page.evaluate(()=>window.ARENA.cases.length);
  assert.equal(n,292);
  for (let id of await page.evaluate(()=>Object.keys(window.ARENA.suites))){
    await select('dataset',id);
    assert.ok((await text('identifier')).includes('_'));
  }
  await select('dataset','dev');await select('example',0);
  await page.click('[data-panel="gate"]');await select('tier',30);
  const strict=await text('gatebody');
  assert.ok(strict.includes('12 / 47'));
  assert.match(strict,/换挡后的响应/);
  assert.match(strict,/仅 Full 胜/);
  await select('criterion','loose');assert.ok((await text('gatebody')).includes('0 / 47'));
  if((await page.locator('#cohort option[value="warm"]').count())){
   await select('cohort','warm');assert.match(await text('gatebody'),/0.2137/);
   await select('cohort','dev');
  }
  await page.click('[data-panel="policy"]');await select('training',97);
  assert.match(await text('policybody'),/1,200,210/);
  assert.match(await text('policybody'),/5,376/);
  assert.match(await text('policybody'),/13.55/);
  assert.match(await text('policybody'),/v6d/);
  await page.click('[data-panel="bt"]');
  assert.match(await text('btbody'),/21 \/ 25/);
  assert.match(await text('btbody'),/19 次去掉/);
  await page.click('[data-panel="pair"]');
  assert.match(await text('duodata'),/216 个配对/);
  await page.click('#duosplit');
  assert.equal(await text('duohash'),'轨迹已分歧');
  await page.click('#duoprev');
  assert.equal(await text('duohash'),'轨迹摘要相同');
  await select('duocase',2);
  assert.ok(await page.locator('#duosplit').isDisabled());
  await select('duocase',0);
  await page.click('#duoright');
  assert.equal(await value('arm'),'B3');
  assert.equal(await value('seed'),'97');
  assert.equal(await value('opp'),'Balanced');
  await page.click('[data-panel="pair"]');
  const checked=await page.evaluate(()=>{
   const id=k=>document.getElementById(k);
   let count=0;
   for(const r of window.ARENA.duels){
    id('duoseed').value=r.train_seed;id('duoopp').value=r.opponent;
    id('duolag').value=r.lag;id('duoref').value=r.reference;
    id('duoref').dispatchEvent(new Event('change'));
    if(id('duosplit').disabled!==Boolean(r.same_path))throw Error('wrong pairs');
    const text=id('duodata').textContent;
    if(!text.includes(r.reference)||text.includes('undefined')||text.includes('NaN'))throw Error('bad pair text');
    count++;
   }
   return count;
  });
  assert.equal(checked,288);
  await select('duocase',5);
  assert.equal(await value('duoref'),'push');
  assert.match(await text('duodata'),/13 HP 变为 0 HP/);
  assert.match(await text('duodata'),/49.75/);
  for(const tick of [120,125,130,135]){
    await page.locator('#duostages [data-tick="'+tick+'"]').click();
    assert.equal(await value('duoseek'),String(tick/5));
    assert.equal(await text('duohash'),tick===135?'轨迹已分歧':'轨迹摘要相同');
    if(tick===125)assert.match(await text('rightstats'),/全部抢占/);
    if(tick===130)assert.match(await text('rightstats'),/脚本推进/);
  }
  await page.click('#duoright');
  assert.equal(await value('dataset'),'matched');
  assert.match(await text('explain'),/脚本回复/);
  assert.match(await text('explain'),/目标退场/);
  await page.click('[data-panel="pair"]');
  await select('duocase',7);assert.equal(await value('duoref'),'rule');
  assert.match(await text('duostages'),/Push \/ Hold/);
  await select('duocase',8);assert.ok(await page.locator('#duosplit').isDisabled());
  await page.click('[data-panel="match"]');
  await select('example',0);
  await page.click('[data-panel="pair"]');
  await select('duocase',0);await page.click('#duosplit');
  await page.click('#duoplay');await page.waitForFunction(()=>document.getElementById('duoplay').textContent==='暂停');
  await page.click('#duoplay');
  for(const w of [1440,1024,820,768,430,390,360,320]){
    await page.setViewportSize({width:w,height:900});
    for(const key of ['match','pair','counterexample','gate','policy','bt']){
      await page.click('[data-panel="'+(key==='counterexample'?'pair':key)+'"]');
      if(key==='pair')await select('duocase',0);
      if(key==='counterexample')await select('duocase',5);
      const report=await page.evaluate(()=>({
       overflow:document.documentElement.scrollWidth-innerWidth,
       empty:[...document.querySelectorAll('section:not([hidden]) select')].filter(x=>x.options.length===0).map(x=>x.id),
       error:!document.getElementById('error').hidden,
       left:document.querySelector('header').getBoundingClientRect().left
      }));
      logs.push({width:w,page:key,...report});
      assert.ok(report.overflow<=1,'page overflow '+JSON.stringify(logs.at(-1)));
      assert.deepEqual(report.empty,[]);assert.ok(!report.error);
      if([1440,390].includes(w))await page.screenshot({path:path.join(out,key+'-'+w+'.png'),fullPage:true});
    }
  }
  assert.deepEqual(errors,[]);
  const hrefs=await page.locator('a').evaluateAll(nodes=>nodes.map(n=>n.href));
  for(const href of hrefs)assert.ok(fs.existsSync(require('node:url').fileURLToPath(href)),href);
  for(const [hash,id,v] of [['counterexample','duoref','push'],['deferred','seek','26'],['matched-rule','duoref','rule']]){
    await page.goto(url+'#'+hash);
    await page.waitForFunction(([id,v])=>document.getElementById(id).value===v&&document.getElementById(id).closest('section').hidden===false,[id,v]);
  }
  assert.deepEqual(errors,[]);
  const summary={browser:browser.version(),verified_pages:logs.length,recordings:n,pairs:checked,links:hrefs.length,layouts:logs,errors};
  fs.writeFileSync(path.join(out,'status.json'),JSON.stringify(summary,null,2));
  console.log('playwright ok',n,'replays',logs.length,'layouts');
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
