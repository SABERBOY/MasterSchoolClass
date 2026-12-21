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
 await page.waitForSelector("#focusField svg");
 await snapshot("study","#test");
 const checks=await page.evaluate(all=>{
   let n=0;
   const act=(sel,i)=>{
    const el=$(sel);el.selectedIndex=i;el.dispatchEvent(new Event("change"));n++;
    if(el.selectedIndex!==i||/NaN|undefined|Infinity|\[object Object\]/.test($("#mapOutcomes").textContent))throw Error(sel+" option "+i)
   };
   for(const id of ["#qualifierMap","#targetMap","#mapContrast","#protectPair","#visibleMap","#opportunityMap","#opportunityContext","#fieldContrast","#fieldSlice","#fieldMeasure","#fieldPart","#fieldResample","#nativeMap","#nativeAction","#nativeReference"]){
    const e=$(id);
    if(!e||!e.options.length)throw Error(id);
    const steps=all?Array.from(e.options.keys?.()||Array.from(e.options,(_,j)=>j)):[0,e.options.length-1];
    for(const j of steps){
     act(id,j);
     if($$("#nativeRows tbody tr").length!==6||$$("#matrixCells button").length!==100)throw Error("map counts");
     if(id==="#targetMap"&&$$("#targetRows tbody tr").length!==DATA.target.groups.filter(r=>r.profile===e.value).length)throw Error("map count");
     if(id==="#visibleMap"&&$$("#promptPath tbody tr").length!==10)throw Error("new panel coverage");
     if(id==="#fieldSlice"||id==="#fieldContrast"){
       const [k,b]=$("#fieldContrast").value.split("~");
       const z=DATA.field.cells.filter(r=>r[0]===k&&r[1]===b&&r[2]+"~"+r[3]===$("#fieldSlice").value);
       if(z.length!==100)throw Error("slice count");
       for(const r of z){
        const button=$('#matrixCells button[data-profile="'+r[4]+'"]');
        if(!button||button.textContent!==pp(r[10]/r[5],1))throw Error("value "+r[4])
       }
     }
    }
   }
   for(let m=0;m<7;m++){
     act("#opportunityMap",m);
     for(let c=0;c<7;c++){
       act("#opportunityContext",c);
       const t=$("#opportunityMap").value,k=$("#opportunityContext").value;
       const take=r=>r.profile===t&&(!c||k===r.context);
       const z=(c?DATA.visible.textContext:DATA.visible.features).filter(take);
       const u=(c?DATA.visible.local:DATA.visible.common).filter(take);
       const cells=$$("#opportunityRows tbody tr");
       if(z.length+u.length!==cells.length)throw Error("opportunity count");
       if(u.some((r,i)=>cells[z.length+i].cells[6].textContent!==signed(r.delta,4)))throw Error("utility mismatch")
     }
   }
   for(const cell of $$("#matrixCells button")){
     cell.click();const key=cell.dataset.profile;
     if(!$("#focusField").textContent.includes(prettyMap(key))||cell.getAttribute("aria-pressed")!=="true")throw Error("selection "+key)
   }
   $("#showWeak").click();
   return n
 },w>1200);
 await page.click("#common summary");
 assert.equal(await page.locator("#common .dotrow:not(.key)").count(),20);
 await inspect();await snapshot("prompt","#visible");await snapshot("once","#common");
 await page.click("#common summary");await snapshot("field","#stress");await snapshot("original","#native");
 await page.click("#comparePosition");
 assert(await page.evaluate(()=>{
   const a=allMaps[$("#leftMap").value],b=allMaps[$("#rightMap").value];
   return a.geometry===0&&a.damage===b.damage&&capMap(a)===capMap(b);
 }));
 return {count,checks,...await inspectPanel(ctx)};
}).catch(e=>{console.error(e);process.exitCode=1});
