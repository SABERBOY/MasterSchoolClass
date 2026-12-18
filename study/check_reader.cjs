"use strict";
const fs=require("node:fs"),path=require("node:path"),{pathToFileURL}=require("node:url");
const {chromium}=require("playwright"),assert=require("node:assert/strict");
const src=path.resolve(process.argv[2]||"phase2"),out=path.resolve(process.argv[3]||"tmp/reader");
const pre=process.argv.includes("--pre");
fs.mkdirSync(out,{recursive:true});
const config={args:["--disable-gpu","--disable-background-networking"],headless:true};
const chrome=process.env.CHROME_PATH||"C:/Program Files/Google/Chrome/Application/chrome.exe";
if(fs.existsSync(chrome))config.executablePath=chrome;
async function run(){
 const browser=await chromium.launch(config);
 try {
  for(const [w,h] of [[1390,980],[810,1040],[390,844],[320,740]]){
   const page=await browser.newPage({viewport:{width:w,height:h},deviceScaleFactor:1});
   const errs=[];
   page.setDefaultTimeout(15000);
   page.on("pageerror",e=>{console.error(e);errs.push(e.message)});
   page.on("request",r=>{if(!/^(file:|blob:)/.test(r.url()))errs.push("Nonlocal URL")});
   await page.goto(pathToFileURL(src.endsWith(".html")?src:path.join(src,"index.html")).href);
   await page.waitForSelector("#field svg");
   if(src.endsWith(".html")&&w===1390){
     const pdf=fs.readFileSync(path.resolve(__dirname,"../output/pdf/NPC第二阶段实验报告.pdf"));
     const expected=require("node:crypto").createHash("sha256").update(pdf).digest("hex");
     const embedded=await page.evaluate(async()=>{
       const url=document.querySelector("a.read").href;
       if(!url.startsWith("blob:"))throw Error("missing PDF");
       const response=await fetch(url);
       const data=await response.arrayBuffer();
       return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data))).map(x=>x.toString(16).padStart(2,"0")).join("")
     });
     assert.equal(embedded,expected)
   }
   const text=id=>page.locator(id).innerText();
   async function screen(tab){
    assert.equal(errs.length,0,errs.join(" | "));
    assert.doesNotMatch(await text("#pane"),/undefined|NaN|Infinity/);
    const problem=await page.evaluate(()=>[document.documentElement.scrollWidth,document.documentElement.clientWidth]);
    assert(problem[0]<=problem[1]+1,tab+" overflow "+JSON.stringify(problem));
    await page.screenshot({path:path.join(out,w+"-"+tab+".png"),fullPage:true})
   }
   const switchTo=async tab=>{
     await page.click(`.tabs a[href="#${tab}"]`);
     await page.waitForFunction(t=>document.querySelector(".tabs a[aria-current]").hash==="#"+t,tab)
   };
   assert.match(await text("#ticket"),/固守/);
   assert.match(await text("#ticket"),/条件已经消失/);
   await screen("A");
   await page.click("#prev");assert.match(await text("#ticket"),/安全树接管/);
   await page.click("#next");
   await page.selectOption("#xarm","Full");assert.match(await text("#ticket"),/复查拦截/);
   await page.click('#example [data-key="spare"]');assert.match(await text("#ticket"),/首次执行/);
   await page.click('#example [data-key="old"]');assert.match(await text("#ticket"),/原焦点已消失/);
   await page.click("#prev");assert.match(await text("#ticket"),/13\.00/);
   await page.click("#prev");assert.match(await text("#ticket"),/28\.00/);
   await page.selectOption("#stress","thin");assert.match(await text("#auditA"),/5,281/);
   await switchTo("B");await page.waitForSelector("#btable td");
   await screen("B");
   await page.click('#stage [data-key="proposed"]');assert.match(await text("#v9e"),/884/);
   await page.click("#none");assert.match(await text("#score"),/全否/);
   await page.click("#different");const tag=await text("#score .choice");
   await page.click('#history [data-key="1"]');assert.notEqual(await text("#score .choice"),tag);
   await page.click("#wording");await page.selectOption("#snap","63");assert(await page.locator("#nextB").isDisabled());
   if(await page.evaluate(()=>!!window.LAB.I)){
    await page.selectOption("#imap","dedup");
    assert.equal(await page.locator("#itable table").first().locator("tbody tr").count(),5);
    assert.equal(await page.locator("#iinputs pre").count(),2);
    await page.selectOption("#imap","visible");
    assert.equal(await page.locator("#icase option").count(),412);
    assert.equal(await page.locator("#itable tbody tr").first().locator("td").nth(1).innerText(),"412");
    await page.selectOption("#imode","numeric_current");
    assert.doesNotMatch(await page.locator("#iinputs pre").last().innerText(),/Last up|Balance:/);
    if(await page.locator("#ichange").isEnabled())await page.click("#ichange");
    await page.selectOption("#imap","p16d90");await page.click("#inext");
    assert.doesNotMatch(await text("#iinputs"),/undefined|NaN|Infinity/);
   }
   if(await page.evaluate(()=>!!window.LAB.L)){
    await page.click('footer a[href="#L"]');await page.waitForSelector("#llive pre");
    await page.waitForFunction(()=>location.hash==="#L"&&document.getElementById("imap").value==="all"&&
       document.getElementById("digits").getBoundingClientRect().top>=0);
    assert(await page.evaluate(()=>getComputedStyle(document.querySelector("nav.tabs")).position!=="sticky"||
       document.querySelector("#digits").getBoundingClientRect().top>=document.querySelector("nav.tabs").getBoundingClientRect().bottom));
    assert.equal(await page.locator("#lfirst tbody tr").count(),4);
    assert.equal(await page.locator("#lcase option").count(),432);
    assert.match(await text("#llive"),/407,337,5,5,2.9,0.3/);
    await page.click("#lchange");
    assert.match(await text("#llive"),/472,442,5,5,8\.7,0\.2/);
    assert.match(await text("#llive"),/00000/);assert.match(await text("#llive"),/20188/);
    await page.selectOption("#lmode","numeric");await page.selectOption("#lgroup","visible");
    assert.equal(await page.locator("#lcase option").count(),412);
    assert.match(await text("#llive"),/Separation 2.9/);
    assert.doesNotMatch(await text("#lscores"),/undefined|NaN|Infinity/);
   }
   await switchTo("C");await page.waitForSelector("#matrix button");
   assert.match(await text("#thresholds"),/76\.69%/);await screen("C");
   await page.click('[data-map="p4"]');assert.match(await text("#middle"),/27 \/ 30/);
   assert(await page.locator('#cohort [data-key="confirmation"]').isDisabled());
   await page.click('[data-map="base"]');await page.click('#cohort [data-key="confirmation"]');
   assert.match(await text("#thresholds"),/98\.44%/);
   if(!pre){
    await switchTo("D");await page.waitForSelector("#field svg");
    if(await page.evaluate(()=>!!window.LAB.followup)){
      await page.click("#extraD summary");await page.click("#budgetD summary");
      assert.equal(await page.locator("#extraD tbody tr").count(),8);
      const bill=await page.locator("#budgetD table").evaluateAll(tables=>tables.map(t=>[...t.tBodies[0].rows].map(r=>
        [...r.cells].map(c=>c.innerText.replaceAll(",","")))));
      assert.deepEqual(bill.map(t=>t.length),[2,6]);
      assert.deepEqual(bill[0].map(r=>r[0]),["每局首条","后续"]);
      const sum=(index,k)=>bill[index].reduce((s,r)=>s+Number(r[k]),0);
      assert.equal(sum(0,1),sum(1,1));assert.equal(sum(0,4),sum(1,2));
      assert.equal(sum(0,2),Number(bill[1][0][1]));assert.equal(sum(0,5),Number(bill[1][0][2]));
    }
    await screen("D");
    await page.selectOption("#dlag","30");await page.selectOption("#darm","A1");
    await page.waitForFunction(()=>document.querySelector("#ticket code.large, #ticket .muted code")&&document.querySelector("#ticket").innerText.includes("_A1_30"));
    assert.match(await text("#dmetrics"),/零执行/);
    await page.selectOption("#dopp","Counter");await page.selectOption("#dmap","p4");
    await page.selectOption("#darm","Rule");await page.waitForFunction(()=>document.querySelector("#ticket").innerText.includes("_Rule_Watch_30"));
    await page.click("#calllist button");await page.click("#next");
    await page.click("#stale");
    await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("60502 / 00000"));
    assert.match(await text("#ticket"),/条件已经消失/);await screen("witness");
    await page.click("#stopped");
    await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("22222 / 00000"));
    assert.match(await text("#ticket"),/拒绝接收/);
    await page.click("#withdraw");
    await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("已撤回"));
    await page.click("#handoff");await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("16700 / 01100"));
    assert.match(await text("#ticket"),/8bedf85d1f2868e4/);
    await page.click("#prev");assert.match(await text("#ticket"),/23703 \/ 00101/);
    await page.selectOption("#dopp","all");
    if(await page.evaluate(()=>!!window.LAB.D.contact)){
     await page.click("#touchD summary");assert.equal(await page.locator("#touchD td").nth(5).innerText(),"1");
    }
    if(w===1390){
     assert.equal(await page.evaluate(async()=>await verifyReader()),await page.evaluate(()=>3024+(window.LAB.H?2880:0)+(window.LAB.F?13824:0)+(window.LAB.K?24192:0)));
     if(src.endsWith(".html"))assert.equal(await page.evaluate(async()=>{
      const a=document.querySelector(".read");
      if(!a.href.startsWith("blob:"))return "";
      const data=await (await fetch(a.href)).blob();
      return await data.slice(0,5).text()
     }),"%PDF-");
    }
    const avail=await page.evaluate(()=>Object.keys(window.LAB));
    if(avail.includes("E")){
      await switchTo("E");
      await page.selectOption("#efilter","0");await page.waitForSelector("#field svg");
      assert.equal(await page.locator("#ebranch tbody tr").count(),6);
      assert.match(await text("#ticket"),/首次执行/);await screen("E");
      await page.selectOption("#emap","p4");await page.selectOption("#elag","30");await page.click("#enext");
      await page.waitForFunction(()=>document.querySelector("#ticket").innerText.includes("_p4_Model_A3_30"));
      await page.selectOption("#efilter","2");await page.waitForFunction(()=>document.getElementById("emeta").innerText.includes("不同"));
        await page.click("#erevisit");
        await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("57f27f129a331b01"));
        assert.match(await text("#ebranch"),/55\.25/);assert.match(await text("#ebranch"),/83\.50/);
        await page.click('a[href="#stale"]');
        await page.click('a[href="#reask"]');
        await page.waitForFunction(()=>document.getElementById("ticket")?.innerText.includes("57f27f129a331b01"));
        assert.match(await text("#emeta"),/固守.*侧移/);await screen("reask");
    }
    if(avail.includes("F")){
      await switchTo("F");await page.waitForSelector("#fresults td");
      assert.equal(await page.locator("#fresults tbody tr").count(),6);
      assert.equal(await page.locator("#fpaired tbody tr").count(),9);
      assert.equal(await page.locator("#fmaps table").count(),2);
      await page.waitForSelector("#flive svg");
      assert.equal(await page.locator("#flive svg").count(),2);
      assert.equal(await page.locator("#fpcase option").count(),384);
      await screen("F");
      await page.click("#fpnext");await page.waitForSelector("#flive svg");
      const previous=await page.locator("#fpcase option:checked").innerText();
      await page.click("#flipmap");await page.waitForSelector("#flive svg");
      assert.equal(await page.inputValue("#fmap"),"base");
      assert.equal(previous.split(" · ").slice(0,3).join("/"),(await page.locator("#fpcase option:checked").innerText()).split(" · ").slice(0,3).join("/"));
      await page.selectOption("#fcompare","v3");await page.selectOption("#ftype","3");
      await page.waitForSelector("#flive svg");assert.match(await text("#fmatch"),/动作第一次分开/);
      await page.click("#fnext");await page.click("#fledger summary");
      assert.equal(await page.locator("#fledger table").count(),3);
      await page.locator("#fmarks button").last().click();assert(await page.locator("#fnext").isDisabled());
      await page.selectOption("#ftype","0");
      await page.selectOption("#fmap","base");await page.selectOption("#flag","30");
      await page.selectOption("#fopp","Counter");await page.click('#fstage [data-key="executed"]');
      assert.equal(await page.locator("#fpaired tbody tr").count(),5);assert.match(await text("#fmaps"),/全部/);
      for(const m of ["Push","Flank","Hold","Rule"]){
       await page.selectOption("#fcompare",m);await page.waitForSelector("#flive svg");
       assert.equal(await page.locator("#fpcase option").count(),96);
       assert.doesNotMatch(await page.locator("#fboth").textContent(),/undefined|NaN|Infinity/);
      }
      for(const k of ["1","2","3","4","5"]){
       await page.selectOption("#ftype",k);
       const n=await page.locator("#fpcase option").count();
       if(n>0)await page.waitForSelector("#flive svg");
       else assert.match(await text("#fchooser"),/没有配对/);
      }
    }
    if(avail.includes("G")){
      await switchTo("G");await page.waitForSelector("#gtrace td");
      assert.equal(await page.locator("#gsum table").count(),2);await screen("G");
      await page.selectOption("#gseed","97");await page.selectOption("#gmodel","v3");await page.selectOption("#gopp","Aggressive");
      assert.equal(await page.locator("#gtrace td").first().innerText(),"97");
      assert.equal(await page.locator("#gsum table").first().locator("tbody tr").count(),4);
      assert.equal(await page.locator("#gsum table").last().locator("tbody tr").count(),2);
      assert.equal(await page.locator("#gsum table").first().getByText(/回放/).count(),2);
      if(avail.includes("J")){
       await page.click('footer a[href="#J"]');await page.waitForSelector("#jtotals td");
       assert.equal(await page.locator("#jtotals tbody tr").count(),4);
       assert.equal(await page.locator("#jcost table").first().locator("tbody tr").count(),6);
       assert.equal(await page.locator("#jcost table").last().locator("tbody tr").count(),12);
       assert.equal(await page.locator("#jslip tbody tr").count(),2);
       assert.match(await text("#jslip"),/3\.74 毫秒/);assert.match(await text("#jslip"),/496\.38 毫秒/);
       assert.match(await text("#jslip"),/30000/);
       await screen("J");
       await page.selectOption("#jmode","replay");await page.selectOption("#jseed","43");await page.selectOption("#jmodel","v3");
       assert.equal(await page.locator("#jcost table").first().locator("tbody tr").count(),2);
       assert.equal(await page.locator("#jcost table").last().locator("tbody tr").count(),4);
       assert.doesNotMatch(await text("#prime"),/undefined|NaN|Infinity/);
      }
    }
    if(avail.includes("K")){
      await switchTo("K");await page.waitForSelector("#kbodies #fseek");
      assert.equal(await page.locator("#kpair option").count(),11);
      assert.equal(await page.locator("#kpcase option").count(),384);
      assert.equal(await page.locator("#kboard table").first().locator("tbody tr").count(),5);
      assert.equal(await page.locator("#kboard table").last().locator("tbody tr").count(),6);
      assert.equal(await page.locator("#kbodies #fledger table").count(),4);
      assert.match(await text("#kView"),/73\.18%/);
      await page.click("#kboard details:first-of-type summary");await page.click("#kboard details:last-of-type summary");
      await screen("K");
      await page.click("#fledger summary");
      await page.locator("#fledger [data-jump]").first().click();
      assert.equal(await page.locator("#fseek").inputValue(),"0");
      await page.click("#fledger summary");
      await page.locator("#fmarks button").last().click();assert(await page.locator("#fnext").isDisabled());
      await page.selectOption("#kmap","thin");await page.waitForSelector("#fseek");
      assert.equal(await page.locator("#kpair option").count(),6);
      await page.selectOption("#kopp","Counter");await page.selectOption("#kpair","Core|A3");
      await page.waitForFunction(()=>document.querySelector("#fledger")?.textContent.includes("_thin_Model_Core_30"));
      assert.equal(await page.locator("#kpcase option").count(),96);
      await page.selectOption("#kfilter","3");
      const selected=await page.locator("#kpcase option").count();
      if(selected)await page.waitForFunction(()=>document.getElementById("fmatch")?.innerText.includes("动作第一次分开"));
      await page.selectOption("#kfilter","4");
      assert.equal(await page.locator("#kpcase option").count()+selected,96);
      await page.selectOption("#kfilter","0");await page.selectOption("#klag","5");
        await page.selectOption("#kopp","all");
        for(const choice of ["6","7","8","9","10"]){
         await page.selectOption("#kfilter",choice);
         const count=await page.locator("#kpcase option").count();
         const expected=await page.evaluate(id=>{
            const data=window.LAB.K,indices=["Core","A3"].map(x=>data.orders.thin.indexOf(x));
            return data.catalog.filter(r=>r[2]==="thin"&&r[3]===5&&indices.some(k=>r[9][k].some(e=>e[0]===id))).length
         },+choice-6);
         assert.equal(count,expected);
         if(count){
           await page.waitForSelector("#fissues .active");
           assert.match(await text("#flive"),new RegExp(["等待中失效","提出时已失效","后续执行失效","已撤回","整局无提议执行"][+choice-6]));
         }else assert.match(await text("#kchoose"),/没有满足/);
        }
        await page.selectOption("#kfilter","0");
      await page.selectOption("#kmap","base");await page.selectOption("#kpair","Watch|Rule");
      await page.waitForFunction(()=>document.querySelector("#fledger")?.textContent.includes("_base_Rule_Watch_5"));
      assert.equal(await page.locator("#kpair option").count(),5);
      assert.equal(await page.locator("#fledger table").count(),3);
      await page.click('#kphase [data-key="executed"]');await page.click("#kpnext");
      await page.waitForSelector("#fseek");assert.equal(await page.locator("#kmodel .hrow").count(),10);
      await screen("K-base");
      await page.click("#kloss");
      await page.waitForFunction(()=>document.getElementById("flive")?.textContent.includes("40e271c16057e582"));
      await page.waitForFunction(()=>document.getElementById("kexample").getBoundingClientRect().top>=0);
      assert(await page.evaluate(()=>getComputedStyle(document.querySelector("nav.tabs")).position!=="sticky"||
        document.querySelector("#kexample").getBoundingClientRect().top>=document.querySelector("nav.tabs").getBoundingClientRect().bottom));
      assert.equal(await page.locator("#kpcase option").count(),4);
      assert.equal(await page.locator("#fseek").inputValue(),"55");
      assert.match(await text("#flive"),/#3 · 等待中失效/);
      await page.locator("#fmarks button").nth(2).click();
      assert.equal(await page.locator("#fseek").inputValue(),"45");
      assert.equal((await text("#flive")).split("76c827b3c51a5ca2").length,3);
      assert.match(await text("#flive"),/67433/);
      assert.match(await text("#flive"),/50000/);
      await screen("K-incident");
    }
    if(avail.includes("H")){
      await switchTo("H");await page.waitForSelector("#hstats td");
      for(const el of ["#hcompare","#huse"]){
       await page.click(el+" summary");assert.equal(await page.locator(el+" tbody tr").count(),5);
      }
      assert.doesNotMatch(await text("#hstats"),/NaN|undefined|Infinity/);
      await page.selectOption("#hkind","all");await page.waitForSelector("#field svg");
      assert.match(await text("#ticket"),/_thin_Model_A3_15/);await screen("H");
      await page.selectOption("#hlag","30");await page.selectOption("#harm","A1");
      await page.waitForFunction(()=>document.getElementById("ticket").innerText.includes("_thin_Model_A1_30"));
      await page.selectOption("#hkind","withdraw");assert.match(await text("#hpick"),/没有对应事件/);
      assert.equal(await page.locator("#hbody").isVisible(),false);
      for(const [btn,hash,action] of [["spent","e5ad371eb05b6643","00504"],["continued","9b38d6aeeeb04a48","06602"],["revoked","9b38d6aeeeb04a48","66433"]]){
        await page.click("#"+btn);
        await page.waitForFunction(h=>document.getElementById("ticket").innerText.includes(h),hash);
        assert((await text("#ticket")).includes(action+" / "));
        assert((await text("#hwhy")).length>10)
      }
    }
   }
   assert.doesNotMatch(await text("#pane"),/undefined|NaN|Infinity/);
   assert.deepEqual(errs,[]);await page.close();console.log("OK",w,h)
  }
 } finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1});
