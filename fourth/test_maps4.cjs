"use strict";
const {run}=require("./test_reader4.cjs");
const {inspectPanel}=require("./test_panel4.cjs");
run("maps",async ctx=>{
 const {page,w,assert,snapshot,inspect}=ctx;
 const options=page.locator("#leftMap option");
 await page.waitForSelector("#lPitch svg",{timeout:5000});await inspect();
 assert.equal(await options.count(),109);
 await snapshot("layout","#geometry");
 for(let j=0;j<5;j++)await page.locator("#examplesMap button").nth(j).click();
 await page.click("#reverseMap");await page.click("#geometry summary");
 await inspect();await snapshot("sites","#geometry");
 const count=await page.evaluate(()=>{
  let checked=0;
  for(const key of Object.keys(allMaps)){
   const el=$("#rightMap"),z=allMaps[key];el.value=key;el.dispatchEvent(new Event("change"));
   const spots=$$("#rPitch g"),details=$$("#positions tbody tr");
   if(spots.length!==6||details.length!==6)throw Error("count "+key);
   for(let j=0;j<6;j++){
    const spot=spots[j],s=z.sites[j],tr=spot.transform.baseVal.getItem(0).matrix,c=spot.querySelector("circle"),q=spot.querySelector("text");
    if(tr.e!==240+s[0]*16||tr.f!==192-s[1]*16||c.getAttribute("r")!=="29.6"||q.textContent!==String(z.capacity[j]))throw Error("geometry "+key);
    if(details[j].children[2].textContent!==tileName(...s))throw Error("table "+key);
    checked++
   }
  }
  return checked
 });
 assert.equal(count,654);await inspect();
 await page.click("#geometry summary");
 if(!(await page.evaluate(()=>!!DATA.panels)))return {count};
 return {count,...await inspectPanel(ctx)};
}).catch(e=>{console.error(e);process.exitCode=1});
