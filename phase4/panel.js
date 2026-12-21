// The split tables are descriptive. Only the locked families have inferential markings.
function downloadCSV(name,rows){
 const enc=x=>'"'+String(x??"").replaceAll('"','""')+'"';
 const csv="\uFEFF"+rows.map(row=>row.map(enc).join(",")).join("\r\n")+"\r\n";
 const href=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
 const link=document.createElement("a");link.download=name;link.href=href;
 document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(href),1500);
}
function pairedBrowser(target,panels){
 const box=$(target);
 const names=Object.keys(panels);
 const labels=["对照实验","地图","比较方法 A","参照方法 B","微策略","对手","延迟"];
 box.innerHTML=`<div class="row"><div><p class="eyebrow">配对明细</p><h2>哪一边多赢了几局？</h2></div>
  <div class="switches"><button id="flip" class="button">交换 A 与 B</button><button id="resetPair" class="button">重置</button><button id="pullPair" class="button prime">导出 CSV</button></div></div>
 <p class="note fieldHint">自选对照只用于探索。每行条件都在两个方法下完整跑过，平局计入非胜。</p>
 <div class="pairFields">${labels.map((x,j)=>`<label class="fld"><span>${x}</span><select id="field${j}"></select></label>`).join("")}</div>
 <div id="pairHead"></div><div id="pairTable"></div><p id="pairOrigin" class="note"></p>`;
 const [study,map,a,b,seed,opp,lag]=labels.map((x,j)=>$("#field"+j));
 let exportData,suffix;
 function loadStudy(reset=false){
  const p=panels[study.value];
  options(map,Object.keys(p.data.profiles).map(x=>[x,mapCN[x]]),reset?p.map:map.value);
  options(seed,[["*","全部权重"],[17,"17"],[43,"43"],[97,"97"]],reset?"*":seed.value);
  options(opp,[["*","全部对手"],...Object.entries(enemyCN)],reset?"*":opp.value);
  options(lag,[["*","全部延迟"],[5,"0.5 秒"],[15,"1.5 秒"],[30,"3 秒"]],reset?"*":lag.value);
  loadMap(true);
 }
 function loadMap(reset=false){
  const p=panels[study.value],k=p.data.profiles[map.value];
  const entries=k.labels.map(x=>[x,label(x)]);
  options(a,entries,reset?p.left:a.value);
  options(b,entries,reset?p.right:b.value);
  refresh(a);
 }
 function refresh(origin){
  const p=panels[study.value],d=p.data,r=d.profiles[map.value],N=r.labels.length;
  if(a.value===b.value)(origin===b?a:b).value=r.labels.find(k=>k!==a.value);
  const includes=d.cells.map((x,j)=>[seed,opp,lag].every((e,i)=>e.value==="*"||String(x[i])===e.value)?j:-1).filter(j=>j>=0);
  const sum=(src,keys)=>Object.fromEntries(keys.map((key,i)=>[key,includes.reduce((s,j)=>s+src[j][i],0)]));
  const ia=r.labels.indexOf(a.value),ib=r.labels.indexOf(b.value),i=Math.min(ia,ib),j=Math.max(ia,ib);
  const total=r.n*includes.length,first=sum(r.totals[ia],d.metrics),second=sum(r.totals[ib],d.metrics);
  const pair=sum(r.pairs[i*(2*N-i-1)/2+j-i-1],d.paired);
  if(ib<ia)[pair.gain,pair.loss]=[pair.loss,pair.gain];
  const delta=first.wins-second.wins;
  if(pair.gain-pair.loss!==delta)throw new Error("unmatched counts");
  const facts=[["每组对局",n(total)],["A 独胜",n(pair.gain)],["B 独胜",n(pair.loss)],["胜率差 · 百分点",pp(delta/total)],["轨迹相同",n(pair.identical)]];
  $("#pairHead").innerHTML=facts.map(([x,y])=>`<div><span>${x}</span><strong>${y}</strong></div>`).join("");
  const list=[
    ["胜率",v=>v.wins/total,"rate"],["获胜局",v=>v.wins],["平局",v=>v.draws],["平均终局优势",v=>v.advantage/total,2],
    ["局内提议",v=>v.issued],["送达",v=>v.delivered],["接收",v=>v.accepted],["实际首用",v=>v.executed],
    ["提议实际控制占比",v=>v.proposal_steps/v.eligible,"rate"],
    ["首用原对象失效 E1",v=>v.E1],["首用不可执行 E2",v=>v.E2],["继续执行无效步",v=>v.continued_bad],
    ["局内生成",v=>v.invocations],["每局生成",v=>v.invocations/total,2],["局内 token",v=>v.tokens],
    ["每局 token",v=>v.tokens/total,1],["未使用的提议 token",v=>v.not_used_tokens]];
  const values=list.map(([k,f,mode])=>[k,f(first),f(second),mode]);
  const rows=values.map(([k,u,v,mode])=>{
   const show=x=>mode==="rate"?pct(x,2):mode?fmt(x,mode):n(x);
   const gap=mode==="rate"?pp(u-v)+" 点":signed(u-v,mode||0);
   return [k,show(u),show(v),gap];
  });
  $("#pairTable").innerHTML=table(["统计量","A · "+label(a.value),"B · "+label(b.value),"A − B"],rows);
  $("#pairOrigin").textContent=`每组 ${n(r.n)} 个开局 × ${n(includes.length)} 种条件。来自 proof4 下 ${d.stages.join("、")} 的逐局记录。份额差以百分点计。调用和 token 均不含预热。${p.note||""}`;
  exportData=[["实验",p.title],["原始表",d.stages.join(" ")],["地图",map.value],["微策略",seed.value],["对手",opp.value],["延迟 tick",lag.value],["开局",r.n],["每组对局",total],
    ["仅 A 胜",pair.gain],["仅 B 胜",pair.loss],["同一轨迹摘要",pair.identical],[],["量","A "+a.value,"B "+b.value,"A-B","比例单位"],
    ...values.map(([key,u,v,t])=>[key,u,v,u-v,t==="rate"?"0 至 1":""])];
  suffix=[study.value,map.value,a.value,b.value,seed.value,opp.value,lag.value].join("-").replaceAll("*","all");
 }
 const clear=()=>{options(study,names.map(x=>[x,panels[x].title]),names[0]);loadStudy(true)};
 study.onchange=()=>loadStudy();map.onchange=()=>loadMap();
 [a,b,seed,opp,lag].forEach(el=>el.onchange=()=>refresh(el));
 $("#flip").onclick=()=>{const temp=a.value;a.value=b.value;b.value=temp;refresh()};
 $("#resetPair").onclick=clear;$("#pullPair").onclick=()=>downloadCSV("NPC-"+suffix+".csv",exportData);
 clear();
}
