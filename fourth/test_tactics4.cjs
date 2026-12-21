"use strict";
const {run}=require("./test_reader4.cjs");
const {inspectPanel}=require("./test_panel4.cjs");
run("tactics",async ctx=>{
 const {page,w,assert,inspect,snapshot}=ctx;
 await page.waitForSelector("#sceneSet button",{timeout:6000});
 await inspect();
 const num=async(k,n)=>assert.equal(await page.locator(k).count(),n,k);
 await num("#sceneSet button",6);
 await num("#matrix button",30);
 await num("#replicate .dotrow:not(.key)",7);
 await num("#transfer tbody tr",8);
 await num("#matches tbody tr",6);
 await snapshot("start","#treat");
 await page.click('#policy [data-id="1"]');
 await page.click('#sceneSet [data-id="Lead"]');
 await page.click('#breakSet [data-id="foes"]');
 await num("#layers tbody tr",4);
 await page.selectOption("#judge","Raw");
 await page.selectOption("#readout","Raw");
 await num("#single tbody tr",6);await num("#effects tbody tr",5);
 await num("#wordEffects .dotrow:not(.key)",4);
 await num("#wordAll tbody tr",5);
 await num("#parts tbody tr",3);
 await inspect();
 const choices=await page.evaluate(full=>{
   const read=(s,t)=>{if(!s)throw Error("bad "+t)};
   const click=sel=>$(sel).click();
   let pairCount=0,checks=0;
   for(const i of ["0","1"]){
     click('#policy [data-id="'+i+'"]');
     for(const c of scenes){
       click('#sceneSet [data-id="'+c+'"]');
       const x=exposed(c),o=$("#seePair"),u=new URL(o.href);
       read($("#focus").value===c&&u.searchParams.get("pair")===bArm(c)+"~"+DATA.states[+i],"pair URL");
       read($("#sceneTitle").innerText.includes(scope4(c)),"trigger");
       read($$("#matches tbody tr").length===4,"local competitor count");
       read($$("#steps strong").map(z=>z.innerText).join("/")===
        [x.pairs,x.entered,x.first_different,x.proposal_change,x.different_action,x.gain+x.loss].map(n).join("/"),"denominators");
       if(full){
        for(const b of $$("#breakSet button"))b.click();
        for(const name of ["#judge","#readout"])for(const el of $$(name+" option")){
          const select=$(name);select.value=el.value;select.dispatchEvent(new Event("change"));
          read(!/undefined|NaN/.test($("#onetime").textContent+$("#text").textContent),"slices");
        }
       }
       checks++;
     }
     for(const p of $$("#matrix button")){
       p.click();const [a,b]=p.dataset.ij.split("-").map(Number);
       read(Math.abs(compareCell(a,b).delta-(exposed(scenes[a]).itt-exposed(scenes[b]).itt))<1e-9,"difference");
       read($$("#matrix button[aria-pressed=true]").length===1,"active cell");pairCount++;
     }
     for(const b of $$("#pool button")){
       b.click();read($$("#envelope tbody tr").length===7,"joint intervals");
     }
   }
   return [checks,pairCount];
 },w>1200);
 assert.deepEqual(choices,[12,60]);
 await page.selectOption("#focus","All");await num("#matches tbody tr",6);
 await inspect();await snapshot("contrast","#contrast");await snapshot("substitute","#joint");
 return inspectPanel(ctx);
}).catch(e=>{console.error(e);process.exitCode=1});
