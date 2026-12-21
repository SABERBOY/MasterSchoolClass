"use strict";
const {run}=require("./test_reader4.cjs");
run("replay",async({page,url,w,assert,inspect,snapshot})=>{
 const details=()=>page.evaluate(()=>({key:pair.key,frame,first:pair.first,split:pair.split,ceiling,total:DATA.examples.length,
    current:$$(".registers tr.current").length,colors:$$(".field svg").length,
    timer:timer!==null,conclusions:$$(".fieldtop .mark").map(x=>x.textContent),
    expected:pair.sides.map(x=>"终局 · "+result(x.outcome)),actions:$$(".actions code").map(x=>x.textContent)}));
 const tap=async id=>{await page.click("#"+id);return details()};
 await page.waitForSelector(".field svg");await inspect();const base=await details();
 assert.equal(base.current,2);assert.equal(base.colors,2);assert.equal(base.frame,0);
 if(await page.locator(".question").count()){
  const reading=page.locator(".question").first();
  await reading.locator(":scope > summary").click();
  assert.match(await reading.locator(":scope > p").innerText(),/^Blue /);
  await reading.locator("details summary").first().click();
  assert.match(await reading.locator("details p").first().innerText(),/Blue wants/);
  await inspect();await reading.locator(":scope > summary").click();
 }
 assert.equal((await tap("next")).frame,1);assert.equal((await tap("prev")).frame,0);
 await tap("play");await page.waitForFunction(()=>frame>0);assert.equal((await tap("play")).timer,false);
 if(base.first>=0){
  const jump=await tap("jump");assert.equal(jump.frame*5,jump.first);assert.notEqual(jump.actions[0],jump.actions[1]);
 }else assert(await page.isDisabled("#jump"));
 await inspect();await snapshot("jump");
 await page.locator(".unitdetail summary").click();
 await page.waitForSelector("#unitRows tbody tr");assert.equal(await page.locator("#unitRows tbody tr").count(),20);
 assert(await page.evaluate(()=>$$(".mini").every(x=>x.scrollWidth<=x.clientWidth+1)),"score cells overflow");
 await page.locator(".unitdetail summary").click();
 const ending=await tap("end");assert.equal(ending.frame,ending.ceiling);assert.deepEqual(ending.conclusions,ending.expected);
 await page.locator(".registers button").first().click();assert.equal((await details()).frame,0);
 await page.locator("#time").focus();await page.keyboard.press("ArrowRight");assert.equal((await details()).frame,1);
 if(await page.locator("#example option").count()>1){await page.selectOption("#example",{index:1});assert.notEqual((await details()).key,base.key)}
 else assert(await page.isDisabled("#example"));
 const all=await page.evaluate(thorough=>{
   const list=DATA.examples,signals=[];
   for(const x of list){
    const controls=[x.stage,compare(x),x.profile,x.key];
    if(!thorough&&signals.length&&signals.at(-1).stage===x.stage)continue;
    els.forEach((e,i)=>{if(e.value!==controls[i]){e.value=controls[i];e.dispatchEvent(new Event("change"))}});
    if(pair.key!==x.key)throw new Error("misrouted "+x.key);
    const times=[0,Math.max(0,x.first/5),ceiling,...(thorough?x.sides.flatMap(s=>s.calls.map(c=>c.snap/5)):[])];
    for(const t of new Set(times)){
     go(t);
     if(frame!==t||$$(".registers tr.current").length!==2)throw new Error("cursor "+x.key);
     for(const i of [0,1]){
      const q=x.sides[i].states[Math.min(t,x.sides[i].states.length-1)];
      if($$(".fieldtop .points")[i].textContent!==signed(score(q),1))throw new Error("score "+x.key);
      const c=x.sides[i].calls.findLast(y=>y.snap<=q.t),z=c.cover;
      const note=$$("#flow section")[i].querySelector(".atcall");
      if(!!z!==!!note)throw new Error("cover note "+x.key);
      if(z){
       const published=note.textContent;
       const active=x.sides[i].states[c.snap/5].q.filter(b=>b>0).length;
       if(!published.includes("可用 "+active+" 点")||!published.includes("减伤 "+(100-DATA.profiles[x.profile].damage)+"%"))throw new Error("values "+x.key);
       if((i?x.ref:x.label)==="Route"&&!published.includes(active&&z.guard_percent>=20?"资源特征":"状态加分 S+"))throw new Error("selector "+x.key);
      }
     }
     const answers=x.sides.map(s=>s.calls.findLast(c=>c.snap<=t*5)).filter(c=>c.question);
     const observed=$$(".question");
     if(observed.length!==answers.length||observed.some((q,i)=>q.querySelector("p").textContent!==answers[i].question||q.querySelectorAll("details").length!==5))throw new Error("question mismatch "+x.key);
     if(x.stage==="C7"&&answers.length===2&&(!answers[0].question.includes("Cover reduces")||answers.at(-1).question.includes("Cover reduces")))throw new Error("map field mismatch "+x.key);
     if(/undefined|NaN|Infinity/.test($(".theater").textContent))throw new Error("invalid number "+x.key);
    }
    signals.push({stage:x.stage,id:x.key,visited:new Set(times).size,queries:x.sides.reduce((a,s)=>a+s.invocations,0)});
   }return signals
 },w>1200);
 await inspect();await snapshot("last",".theater");
 const dest=all.at(-1).id;await page.goto(url+"?id="+dest+"&tick=5");
 assert.equal((await details()).key,dest);assert.equal((await details()).frame,1);
 if(w>1200)assert.equal(all.length,base.total);
 return {examples:base.total,checked:all.length,stops:all.reduce((a,v)=>a+v.visited,0),first:base.first,split:base.split};
}).catch(e=>{console.error(e);process.exitCode=1});
