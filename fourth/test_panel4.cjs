"use strict";
const fs=require("node:fs");
async function inspectPanel({page,snapshot,w,assert,inspect}){
 await page.waitForSelector("#pairTable table");
 const state=()=>page.evaluate(()=>({
    T:$$('#pairHead strong').map(x=>+x.textContent.replaceAll(",","").replace("−","-")),
    visible:$("#pairTable").innerText,
    options:$$('#field0 option').map(x=>x.value),
    rows:$$('#pairTable tbody tr').length,
    total:DATA.panels[$("#field0").value].data.profiles[$("#field1").value].n
 }));
 const base=await state();assert.equal(base.T[0],36*base.total);assert.equal(base.rows,17);
 const tested=await page.evaluate(()=>{
  let tests=0;
  function choose(field,n){
   const el=$("#field"+field);el.selectedIndex=n;
   el.dispatchEvent(new Event('change'));
  }
  for(let i=0;i<$("#field0").options.length;i++){
   choose(0,i);
   for(let k=0;k<$("#field1").options.length;k++){
    choose(1,k);
    const data=DATA.panels[$("#field0").value].data.profiles[$("#field1").value];
    const size=data.labels.length;
    for(let a=0;a<size;a++){
     choose(2,a);choose(3,(a+1)%size);
     const [N,g,l]=Array.from(document.querySelectorAll("#pairHead strong")).map(x=>+x.textContent.replaceAll(",",""));
     const wins=u=>data.totals[u].reduce((s,v)=>s+v[0],0);
     if(g-l!==wins(a)-wins((a+1)%size)||N!==36*data.n)throw new Error("matrix comparison "+i+"/"+k+"/"+a);
     tests++;
    }
   }
  }
  return tests
 });
 await page.click("#resetPair");assert.equal((await state()).visible,base.visible);
 await page.selectOption("#field4","17");await page.selectOption("#field5","Evasive");await page.selectOption("#field6","15");
 const one=await state();assert.equal(one.T[0],base.total);
 await page.click("#flip");const swapped=await state();assert.deepEqual([one.T[1],one.T[2]],[swapped.T[2],swapped.T[1]]);
 const [f]=await Promise.all([page.waitForEvent("download"),page.click("#pullPair")]);
 const content=fs.readFileSync(await f.path(),"utf8");
 assert(content.startsWith("\ufeff"));assert(content.includes('"Evasive"')&&content.includes('"首用不可执行 E2"')&&content.includes('"每组对局","'+base.total+'"'));
 await inspect();await snapshot("panel","#comparison");
 await page.click("#resetPair");
 return {tables:base.options,tests:tested,csv:f.suggestedFilename()};
}
module.exports={inspectPanel};
