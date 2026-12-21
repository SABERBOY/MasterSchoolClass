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
 if(await page.evaluate(()=>!!DATA.new)){
  await page.click('#factorMetric [data-id="advantage"]');
  await page.click('#infoFilter [data-id="win"]');
  await inspect();await snapshot("factor","#factor");
 }
 return inspectPanel(ctx)
}).catch(e=>{console.error(e);process.exitCode=1});
