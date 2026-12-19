"use strict";
(()=>{
 const el=id=>document.getElementById(id),fmt=new Intl.NumberFormat("zh-CN");
 const num=x=>fmt.format(x),pct=(v,n=2)=>(v*100).toFixed(n)+"%",ppm=v=>(v>0?"+":"")+(v*100).toFixed(2)+" 点";
 const sec=t=>t<0?"—":(t/10).toFixed(1),seconds=t=>sec(t)+" 秒",win=x=>x.result===1,flag=x=>x.result===1?"胜":x.result===0?"平":"负";
 const names=["包围","推进","侧翼","固守","撤退"];
 const states=["已执行","门控拒绝","终局未收","无成员","被替换","首用拦截","首用超时"];
 const captions=["已执行","门控拒绝","终局未收","其他未用"],colors=["#087869","#bf6533","#576ea1","#a7913d"];
 const opponents={Aggressive:"进攻",Evasive:"回避",Balanced:"均衡",Counter:"反制"};
 const label={Fusion:"完整融合",Route65:"主路由",Route58:"补充路由",One:"单问",State:"纯状态",Student:"本地学生",v9e:"原五问",Rule:"延迟规则",Push:"延迟推进"};
 const notes={
  Fusion:"每个请求都用真实五问和公开状态进行融合排序。",
  Student:"用公开状态模仿完整排序值，所有请求均在本地处理。",
  State:"只根据公开状态学习分支效用，无需调用大模型。",
  One:"真实询问一次包围是否合适，再结合状态估计五种姿态的排序。",
  v9e:"五个姿态各问一次，直接比较原始分值。",
  Rule:"由引擎规则在请求时选择，经相同的逻辑延迟和门控后执行。",
  Push:"每个请求都建议推进，经过相同的逻辑延迟和门控。"
 };
 const compare=r=>r.by[arm],base=r=>r.by.Fusion;
 const gain=r=>win(compare(r))&&!win(base(r)),loss=r=>!win(compare(r))&&win(base(r));
 const outcomes={
  all:["全部组合",()=>true],
  gain:["由非胜转胜",gain],
  loss:["胜变为非胜",loss],
  action:["实际动作不同",r=>compare(r).path.first_action>=0],
  mask:["提议不同，动作相同",r=>compare(r).path.first_tag>=0&&compare(r).path.first_action<0],
  same:["状态轨迹相同",r=>compare(r).path.identical],
  excess:["词元用量增加",r=>compare(r).tokens>base(r).tokens],
  last:["终局仍有付费请求",r=>compare(r).ended>0]
 };
 const options=(k,arr)=>el(k).replaceChildren(...arr.map(([v,t])=>new Option(t,v)));
 const row=(cells,style="",tag="td")=>"<tr class='"+style+"'>"+cells.map(x=>"<"+tag+">"+x+"</"+tag+">").join("")+"</tr>";
 const table=(id,headers,rows)=>el(id).innerHTML="<thead>"+row(headers,"","th")+"</thead><tbody>"+rows.join("")+"</tbody>";
 const sum=(data,f)=>data.reduce((v,r)=>v+f(r),0);
 const plain=a=>["Push","Rule"].includes(a);
 const toMs=v=>(v/1000).toFixed(2);
 let data,games,arm,rows,position;
 function totals(a){
  const rec=rows.map(r=>r.by[a]),s=k=>sum(rec,x=>x[k]);
  const ticks=s("ticks"),tokens=s("tokens"),us=s("us"),unused=s("unused"),gate=s("gate"),ended=s("ended");
  const n=rec.length,original=sum(rec,x=>x.projection.length);
  let agree=0;
  if(original)for(const r of rows)r.by[a].projection.forEach((x,i)=>{if(x[0]===base(r).events[i][3])agree++});
  return {a,n,won:sum(rec,win),draw:sum(rec,x=>x.result===0),tokens,us,cost:tokens*600/ticks,spent:us*0.0006/ticks,
   slices:[tokens-unused,gate,ended,unused-gate-ended],requests:s("n"),calls:s("gens"),used:s("actual"),paid:sum(rec,x=>sum(x.events,e=>e[6]>0)),
   agree,original};
 }
 function renderSummary(){
  const all=data.arms.map(totals),f=all[0],t=all.find(x=>x.a===arm);
  const kpi=(k,v,info)=>"<div><span>"+k+"</span><b>"+v+"</b><small>"+info+"</small></div>";
  const cost=o=>num(Math.round(o.cost)),rel=(x,y)=>x<=y?"省 "+pct(1-x/y):"增 "+pct(x/y-1);
  const agre=x=>x.original?pct(x.agree/x.original):"—";
  el("kpis").innerHTML=kpi("每模拟分钟词元",rel(t.cost,f.cost),cost(f)+" → "+cost(t))+
   kpi("胜率差 · 百分点",ppm((t.won-f.won)/f.n),num(f.won)+" → "+num(t.won)+" 胜")+
   kpi("相同输入首选一致",agre(t),t.original?num(t.agree)+" / "+num(t.original):"无同输入复算")+
   kpi("实际生成次数",num(t.calls),"完整组 "+num(f.calls)+" 次");
  el("footnote").textContent="箭头方向为 Fusion → "+arm+"。本组每模拟分钟侧车用时 "+f.spent.toFixed(3)+" 秒 → "+
    (plain(arm)?"未使用侧车":t.spent.toFixed(3)+" 秒")+"。胜率差均以平局计非胜。";
  const high=Math.max(f.tokens,t.tokens);
  el("key").innerHTML=captions.map((n,i)=>'<span style="--c:'+colors[i]+'">'+n+"</span>").join("");
  el("bars").innerHTML=[f,t].map(o=>'<div class="item"><div class="barCaption"><b>'+o.a+'</b><span>'+num(o.tokens)+
    ' 词元 · '+num(o.paid)+' / '+num(o.requests)+' 次调用模型</span></div><div class="bar" aria-hidden="true">'+
    o.slices.map((v,i)=>'<span title="'+captions[i]+" "+num(v)+'" style="--c:'+colors[i]+';width:'+pct(v/high,5)+'"></span>').join("")+
    '</div><div class="nums">'+o.slices.map((v,i)=>"<span>"+captions[i]+" "+num(v)+"</span>").join("")+"</div></div>").join("");
  const items=[
   ["共同前史中提议不同",sum(rows,r=>compare(r).path.first_tag>=0)+" 局"],
   ["实际动作改变",sum(rows,outcomes.action[1])+" 局"],
   ["全局状态轨迹相同",sum(rows,outcomes.same[1])+" 局"],
   ["转胜 / 失胜",sum(rows,gain)+" / "+sum(rows,loss)+" 局"],
   ["平局数 · 完整 / 所选",f.draw+" / "+t.draw+" 局"]
  ];
  el("outcomes").innerHTML=items.map(([s,x])=>"<div>"+s+"<b>"+x+"</b></div>").join("");
  table("summary",["方法","胜率","胜 / 平","一致率","模型请求","生成次数","词元总数","词元/模拟分","侧车秒/模拟分","实际执行"],
    all.map(o=>row([o.a+" · "+label[o.a],pct(o.won/o.n),num(o.won)+" / "+o.draw,o.a==="Fusion"?"参照":agre(o),num(o.paid),
     num(o.calls),num(o.tokens),cost(o),plain(o.a)?"—":o.spent.toFixed(3),num(o.used)+" / "+num(o.requests)],o.a===arm?"on":"")));
 }
 function setFilters(reset=false,key=""){
  if(reset)for(const id of ["arm","lag","seed","opp","outcome"])el(id).selectedIndex=0;
  arm=el("arm").value;
  const sel=id=>el(id).value;
  const f=outcomes[sel("outcome")][1];
  rows=games.filter(g=>["lag","seed","opp"].every(k=>sel(k)==="all"||String(g[k])===sel(k))&&f(g));
  const route=arm.startsWith("Route");
  el("method").textContent=arm+" · "+(route?"本地学生前两名分差不超过 "+data.cuts[arm]+" 时启用五问。数字表示调参分位，实际模型调用占比随局面变化。"+(arm==="Route58"?"该方案在主筛选后追加。":""):notes[arm]);
  el("count").textContent=num(rows.length)+" / 2,304 组配对";
  el("save").disabled=!rows.length;
  el("detail").hidden=el("totals").hidden=!rows.length;
  el("empty").hidden=!!rows.length;
  if(!rows.length){el("game").replaceChildren();return}
  options("game",rows.map((r,i)=>[i,(i+1)+" · "+r.scene+" · "+r.seed+" · "+opponents[r.opp]+" · "+seconds(r.lag)+" · "+flag(base(r))+" → "+flag(compare(r))]));
  el("jump").disabled=!rows.some(outcomes.action[1]);
  renderSummary();
  choose(Math.max(0,rows.findIndex(r=>locator(r)===key)));
 }
 const locator=r=>[arm,r.scene,r.seed,r.opp,r.lag].join("-");
 function fillRun(r,a){
  const v=r.by[a],id="table"+a;
  const shell=document.createElement("article");shell.className="run";
  shell.innerHTML='<div class="runTitle"><b>'+a+" · "+flag(v)+'</b><span>'+num(v.tokens)+" 词元 · "+v.gens+" 次生成</span></div>"+
   '<p>'+seconds(v.ticks)+" · 已执行 "+v.actual+" / "+v.n+" · "+(plain(a)?"无侧车":"侧车 "+toMs(v.us)+" ms")+"</p>"+
   '<div class="scroll" tabindex="0" role="region" aria-label="'+a+' 实际请求"><table id="'+id+'"></table></div>'+
   "<code>"+v.id+"<br>轨迹 "+v.hash+"</code>";
  el("runs").appendChild(shell);
  table(id,["发出 s","送达","首用","姿态","处置","生成","词元","耗时 ms"],v.events.map(e=>
    row([sec(e[0]),sec(e[1]),sec(e[2]),names[e[3]],states[e[4]],e[6],num(e[5]),plain(a)?"—":toMs(e[7])],
    e[0]===compare(r).path.first_tag?"differ":"")));
 }
 function indicate(){
  document.querySelectorAll(".scroll").forEach(frame=>frame.toggleAttribute("data-pan",frame.scrollWidth>frame.clientWidth+1));
 }
 function choose(i){
  position=(i+rows.length)%rows.length;
  const r=rows[position],p=compare(r).path,v=compare(r),f=base(r);
  el("game").selectedIndex=position;
  el("prev").disabled=el("next").disabled=rows.length<=1;
  el("jump").disabled=!rows.some((g,j)=>j!==position&&outcomes.action[1](g));
  try{history.replaceState(null,"","#"+locator(r))}catch{}
  let msg="场景 "+r.scene+"，权重 "+r.seed+"，"+opponents[r.opp]+"对手，延迟 "+seconds(r.lag)+"。";
  msg+=p.first_tag<0?"共同前史中提议相同。":"首个不同提议发于 "+seconds(p.first_tag)+"（橙色行）。";
  msg+=p.first_action<0?"两组动作一致。":"首次动作分歧在 "+seconds(p.first_action)+"。";
  msg+=p.first_split<0?"状态轨迹相同。":"从 "+seconds(p.first_split)+" 起状态分开，后续请求分列记录。";
  el("first").textContent=msg;
  el("runs").replaceChildren();fillRun(r,"Fusion");fillRun(r,arm);
  requestAnimationFrame(indicate);
  el("projection").hidden=!v.projection.length;
  if(v.projection.length){
   const isRoute=arm.startsWith("Route");
   el("replay").textContent="以下只在完整组发出请求的时刻重新选择，使用同一输入和已有分值。橙色行表示首选不同。这里的生成数为估算，不计入上方的实耗。";
   table("project",["发出 s","Fusion",arm,"首选一致","预计生成次数",...(isRoute?["学生分差"]:[])],
     v.projection.map(([tag,n,m],j)=>{
      const a=f.events[j],same=a[3]===tag;
      return row([sec(a[0]),names[a[3]],names[tag],same?"是":"否",n,...(isRoute?[m]:[])],same?"":"differ");
     }));
  }
 }
 function exportCsv(headers,list,name){
  const quote=x=>'"'+String(x).replaceAll('"','""')+'"';
  const lines=[headers,...list].map(arr=>arr.map(quote).join(","));
  const uri=URL.createObjectURL(new Blob(["\uFEFF",lines.join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8;"}));
  const a=document.createElement("a");a.href=uri;a.download=name+".csv";a.click();setTimeout(()=>URL.revokeObjectURL(uri),2000);
 }
 function exportPairs(){
  const fields=["id","result","ticks","tokens","gens","us","gate","ended","unused","n","actual","hash"];
  const head=["scene","seed","opponent","lag_ticks","arm",...["Fusion",arm].flatMap(a=>fields.map(k=>a+"_"+k)),
    "first_tag_tick","first_action_tick","first_split_tick","same","n_replayed"];
  exportCsv(head,rows.map(r=>{
   const t=compare(r),p=t.path;
   return [r.scene,r.seed,r.opp,r.lag,arm,...[base(r),t].flatMap(x=>fields.map(k=>x[k])),p.first_tag,p.first_action,p.first_split,
    t.projection.length?t.projection.filter((e,j)=>e[0]===base(r).events[j][3]).length:"",t.projection.length];
  }),"P2-"+arm+"-"+rows.length);
 }
 function exportRuns(){
  const r=rows[position];
  const tags=["Surround","Push","Flank","Hold","Retreat"],res=["executed","rejected","ended","no_member","replaced","blocked_drift","blocked_timeout"];
  exportCsv(["arm","episode","id","snap","receive","activation","tag","resolution","tokens","invocations","us"],
   ["Fusion",arm].flatMap(a=>r.by[a].events.map((e,j)=>[a,r.by[a].id,j+1,...e.slice(0,3),tags[e[3]],res[e[4]],...e.slice(5)])),"P2-"+locator(r));
 }
 async function main(){
  const zipped=Uint8Array.from(atob(window.PANEL),c=>c.charCodeAt(0));delete window.PANEL;
  const stream=new Blob([zipped]).stream().pipeThrough(new DecompressionStream("gzip"));
  data=await new Response(stream).json();games=data.games;
  if(games.length!==2304)throw new Error("组合数不完整");
  options("arm",data.arms.slice(1).map(a=>[a,a+" · "+label[a]]));
  options("opp",[["all","全部对手"],...data.opponents.map(a=>[a,opponents[a]])]);
  options("lag",[["all","全部延迟"],...[5,15,30].map(x=>[x,seconds(x)])]);
  options("seed",[["all","全部权重"],...[17,43,97].map(x=>[x,x])]);
  options("outcome",Object.entries(outcomes).map(([k,[v]])=>[k,v]));
  const key=location.hash.slice(1),initial=key.split("-")[0];
  if(data.arms.slice(1).includes(initial))el("arm").value=initial;
  for(const k of ["arm","opp","lag","seed","outcome"])el(k).onchange=()=>setFilters(false);
  el("reset").onclick=()=>setFilters(true);
  el("game").onchange=()=>choose(el("game").selectedIndex);
  el("prev").onclick=()=>choose(position-1);el("next").onclick=()=>choose(position+1);
  el("jump").onclick=()=>{for(let i=1;i<rows.length;i++)if(outcomes.action[1](rows[(position+i)%rows.length])){choose(position+i);break}};
  el("save").onclick=exportPairs;el("events").onclick=exportRuns;
  addEventListener("resize",indicate);
  el("more").addEventListener("toggle",indicate);
  setFilters(false,key);
  el("status").hidden=true;el("reader").hidden=false;
 }
 main().catch(error=>{el("status").textContent="本地数据加载失败。请使用支持 gzip 解压的现代浏览器，或查看实验报告。"+error.message;console.error(error)});
})();
