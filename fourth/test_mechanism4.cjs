"use strict";
const {run}=require("./test_reader4.cjs");
const {inspectPanel}=require("./test_panel4.cjs");
run("mechanism",async ctx=>{
 const {page,w,assert,inspect,snapshot}=ctx;
 await inspect();
 await page.waitForSelector("#oldPlot .dotrow");
 await snapshot("historic","#selection");
 await page.click('#oldFilter [data-id="Q"]');
 assert.match(await page.locator("#oldMessage").innerText(),/1,152/);
 await page.selectOption("#host","N2~v9e");await page.selectOption("#mixSelect",{index:0});
 assert.match(await page.locator("#support").innerText(),/原始五问/);
 await page.click('#fireFilter [data-id="borrow"]');
 assert.equal(await page.locator("#fireTable tbody tr").count(),5);
 await inspect();
 if(await page.evaluate(()=>!!DATA.replication)){
  assert.equal(await page.locator("#timingPlot .dotrow:not(.key)").count(),8);
  assert.match(await page.locator("#timeTrace").innerText(),/18,804/);
  const effect=["+142","−19","+117","+44","+161"].sort(),observed=[];
  for(let j=0;j<5;j++){
   await page.selectOption("#timeContrast",{index:j});
   observed.push((await page.locator("#timeTrace").innerText()).match(/净胜差 (.+?) 局/)[1]);
  }
  assert.deepEqual(observed.sort(),effect);
  await page.click('#trainFilter [data-id="A3"]');
  assert.equal(await page.locator("#trainingDetail tbody tr").count(),9);
  await page.click('#trainFilter [data-id="A7"]');
  await inspect();await snapshot("training","#training");
 }
 if(await page.evaluate(()=>!!DATA.sensitivity)){
  for(let j=0;j<11;j++){
   await page.selectOption("#resampleScope",{index:j});
   assert.equal(await page.locator(".fitstrip i").count(),48);
  }
  await inspect();await snapshot("refits","#refits");
 }
 if(await page.evaluate(()=>!!DATA.new)){
  await page.click('#factorMetric [data-id="advantage"]');
  await page.click('#infoFilter [data-id="win"]');
  assert.equal(await page.locator("#opposite option").count(),174);
  assert.equal(await page.locator("#allForks tbody tr").count(),36);
  await page.selectOption("#opposite",{index:173});
  await page.locator("#missing details summary").first().click();
  for(const v of [4,5,6,3])await page.click('#outcomeType [data-id="'+v+'"]');
  await inspect();await snapshot("factor","#factor");
 }
 if(await page.evaluate(()=>!!DATA.pooled)){
  for(let j=0;j<6;j++)await page.selectOption("#poolCut",{index:j});
  await page.selectOption("#marginSelect",{index:1});
  assert.equal(await page.locator("#accountTable tbody tr").count(),4);
  await inspect();
 }
 if(await page.evaluate(()=>!!DATA.correlated)){
  assert.equal(await page.locator("#donorPlot .dotrow:not(.key)").count(),12);
  assert.equal(await page.locator("#donorPath tbody tr").count(),12);
  const t=await page.locator("#kinPair option").count();
  for(let i=0;i<t;i++)await page.selectOption("#kinPair",{index:i});
  assert.equal(await page.locator("#kinRows tbody tr").count(),3);
  await inspect();await snapshot("sequence","#sequence");
 }
 return inspectPanel(ctx)
}).catch(e=>{console.error(e);process.exitCode=1});
