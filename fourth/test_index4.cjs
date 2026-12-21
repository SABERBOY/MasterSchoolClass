"use strict";
const {run}=require("./test_reader4.cjs");
const fs=require("node:fs");
run("index",async ({page,w,assert,inspect,snapshot})=>{
 await page.waitForSelector("#plotIndex .dotrow");await inspect();
 await snapshot("overview",".introIndex");
 await snapshot("summary","#conclusions");
 const info=await page.evaluate(()=>{
  const select=$("#scopeIndex"),rows=[],s=DATA.totals;
  if($("#scaleIndex strong").textContent!==n(s.games))throw Error("totals");
  const plotRows=()=>$$('#plotIndex .dotrow:not(.key)').length;
  for(let j=0;j<select.options.length;j++){
   select.selectedIndex=j;select.dispatchEvent(new Event("change"));rows.push(plotRows());
   if(/undefined|Infinity|NaN/.test($("#effectsIndex").textContent))throw Error("plot "+j);
  }
  if(rows.join(",")!==(DATA.btest?"5,4,6,12,14,14,10,12,7,8":"5,4"))throw Error("plots "+rows);
  for(const el of $$("#indexCategories button")){
   el.click();
   const list=DATA.ledger.filter(z=>el.dataset.id==="all"||z.stage.startsWith(el.dataset.id));
   const totals=$$("#countIndex tbody tr");
   if(totals.length!==list.length+1||totals[0].children[2].textContent!==n(list.reduce((t,x)=>t+x.games,0)))throw Error("ledger")
  }
  $("#indexCategories button").click();
  if($$("#threeAnswers a").length!==(DATA.btest?3:1))throw Error("answers");
  return {rows,stages:DATA.ledger.length,owned:s.games}
 });
 const wait=page.waitForEvent("download");await page.click("#exportLedger");
 const csv=fs.readFileSync(await (await wait).path(),"utf8");
 assert.equal(csv.trim().split(/\r?\n/).length,info.stages+1);
 assert(csv.includes("archived_branches")&&csv.includes("not_used_tokens"));
 await page.click("#ledger summary");await inspect();await snapshot("read","#effectsIndex");
 return info;
}).catch(e=>{console.error(e);process.exitCode=1});
