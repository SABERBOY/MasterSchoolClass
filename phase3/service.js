"use strict";
(async()=>{
 const e=id=>document.getElementById(id),raw=Uint8Array.from(atob(packed),v=>v.charCodeAt(0));
 const d=await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
 const bind=(fields,vals)=>Object.fromEntries(fields.map((k,i)=>[k,vals[i]]));
 const rekey=(o,fn)=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,fn(v)]));
 const rows=d.data.map(([ep,scene,seed,opp,arms,paths],i)=>({
   ep,scene:String(scene),seed:String(seed),opp,i,
   arms:rekey(arms,([game,events])=>({...bind(d.game,game),events:events.map(x=>bind(d.question,x))})),
   paths:rekey(paths,([path,checks,old,nxt])=>({...bind(d.path,path),checks:checks.map(x=>bind(d.flag,x)),old,nxt}))
 }));
 const titles={AS:"AS  串行",AC:"AC  并发",BS:"BS  串行",BC:"BC  并发"};
 const opps={Evasive:"回避",Aggressive:"进攻",Balanced:"均衡",Counter:"反制"};
 const tags={Push:"推进",Surround:"包围",Flank:"侧翼",Hold:"固守",Retreat:"撤退"};
 const verdict=x=>x===1?"胜":x===-1?"负":"平";
 const resolved={executed:"已用",rejected:"拒绝",ended:"终局未达",blocked:"执行前拦截",withdrawn:"撤销",no_member:"无人",replaced:"被替换"};
 const why={drift:"漂移",cooldown:"冷却",hard:"硬条件"};
 const src={startup:"起始姿态",fallback:"规则回退",proposal:"执行提议"};
 const num=(v,n=0)=>Number.isFinite(v)?v.toLocaleString("en-US",{minimumFractionDigits:n,maximumFractionDigits:n}):"—";
 const rate=(v,n)=>n?num(100*v/n,2)+"%":"—";
 const signed=(x,n=2)=>Number.isFinite(x)?(x>0?"+":x<0?"−":"")+num(Math.abs(x),n):"—";
 const sec=t=>t>=0?num(t/10,1):"—";
 const sum=(a,fn)=>a.reduce((s,x)=>s+Number(fn(x)),0);
 const quant=(a,p)=>{
  if(!a.length)return null;
  const v=p*(a.length-1),i=Math.floor(v),j=Math.ceil(v);
  return a[i]+(v-i)*(a[j]-a[i])
 };
 const table=(head,body,styles=[])=>`<table><thead><tr>${head.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead>
 <tbody>${body.map((line,i)=>`<tr class="${styles[i]||''}">${line.map(x=>`<td>${x}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
 const opts=(s,p)=>e(s).replaceChildren(...p.map(([x,label])=>new Option(label,String(x))));
 const methods=d.methods,ids=["pair","scene","seed","opp","condition","route","game"];
 const select=(s,v)=>{if([...e(s).options].some(o=>o.value===v))e(s).value=v};
 const requestState=new URLSearchParams(location.hash.slice(1));
 const bookmark=()=>history.replaceState(null,"","#"+new URLSearchParams(ids.map(k=>[k,e(k).value])));
 opts("pair",d.pairs.map((k,i)=>[k,k.split("-").reverse().join(" → ")+(i===0?"  主":"")]));
 for(const k of ["scene","seed","opp"]){
  let vals=[...new Set(rows.map(x=>x[k]))].sort((a,b)=>k==="opp"?a.localeCompare(b):Number(a)-Number(b));
  opts(k,[["all","全部"],...vals.map(v=>[v,k==="opp"?opps[v]:v])])
 }
 for(const k of ids.slice(0,-1))select(k,requestState.get(k));
 const allEvents=(cases,k,route)=>cases.flatMap(r=>r.arms[k].events.filter(q=>route==="all"||q.source===route));
 const describe=events=>{
  const n=events.length,waits=events.map(q=>q.elapsed_rpc_ms).sort((x,y)=>x-y);
  let first=sum(events,q=>q.receive===q.snap+5),delivered=sum(events,q=>q.receive>=0);
  return {n,first,delivered,ended:n-delivered,early:n?first/n:null,
    p50:quant(waits,.50),p95:quant(waits,.95),p99:quant(waits,.99),maximum:quant(waits,1),
    rejected:sum(events,q=>q.resolution==="rejected"),executed:sum(events,q=>q.activation>=0),
    tokens:sum(events,q=>q.tokens),calls:sum(events,q=>q.invocations),over500:sum(waits,x=>x>500),five_overlap:sum(events,q=>q.overlap)}
 };
 for(const k of methods)for(const route of ["Full","Local","all"]){
  const measurements=describe(allEvents(rows,k,route));
  for(const [field,v] of Object.entries(d.ref[k+"-"+route])){
   const observed=measurements[field];
   if(observed!==v&&(!Number.isFinite(observed)||!Number.isFinite(v)||Math.abs(observed-v)>1e-7))
    throw Error("数据复核未通过 "+k+" / "+route+" / "+field)
  }
 }
 const pairLabel=v=>v.split("-").reverse().join(" → ");
 const matches=(p,c)=>({
   all:true,score:p.checks.some(x=>x.scores_changed),choice:p.checks.some(x=>x.selection_changed),
   delivery:p.delivery_change,changed:p.action>=0,same:p.same,gain:p.gain,loss:p.loss
 })[c];
 const toCsv=(name,items)=>{
  const cell=v=>'"'+String(v??"").replaceAll('"','""')+'"';
  const lines=[Object.keys(items[0]),...items.map(x=>Object.values(x))];
  const href=URL.createObjectURL(new Blob(["\ufeff",lines.map(l=>l.map(cell).join(",")).join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}));
  const link=document.createElement("a");link.href=href;link.download=name+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(href),1000)
 };
 let selected=[],pair,base,nxt,route;
 function dump(cases,arms,path,filename){
  const items=[];
  for(const r of cases)for(const k of arms){
   const a=r.arms[k],p=r.paths[pair],eligible=k===base||k===nxt;
   for(const q of a.events)if(path==="all"||q.source===path){
    const prefix=eligible&&q.id<=p.common;
    items.push({episode:r.ep,scene:r.scene,weight:r.seed,opponent:r.opp,contrast:pair,method:k,
      result:a.result,ticks:a.ticks,...q,first_boundary:+(q.receive===q.snap+5),in_common_history:eligible?+prefix:"",
      comparison_action_tick:eligible?p.action:"",...Object.fromEntries(d.flag.map(x=>[x,prefix?p.checks[q.id-1][x]:""]))})
   }
  }
  if(items.length)toCsv(filename,items)
 }
 const badge=(heading,value,detail)=>`<div><span>${heading}</span><b>${value}</b><small>${detail}</small></div>`;
 function metrics(){
  const group=selected.map(r=>r.paths[pair]),ref=describe(allEvents(selected,base,"Full")),t=describe(allEvents(selected,nxt,"Full"));
  const avail=ref.n&&t.n;
  const obs=group.flatMap(p=>p.checks),changes=sum(obs,v=>v.selection_changed),scored=sum(obs,v=>v.scores_changed);
  const sub=avail?num(ref.p50,1)+" → "+num(t.p50,1)+" 毫秒":"付费样本不足";
  e("kpis").innerHTML=badge("付费中位等待差",avail?signed(t.p50-ref.p50)+" ms":"—",sub)+
   badge("首界 / 付费发出",avail?signed((t.early-ref.early)*100)+" 点":"—",rate(ref.first,ref.n)+" → "+rate(t.first,t.n))+
   badge("共同输入中首选改变",num(changes)+" / "+num(obs.length),num(scored)+" 次逐问记录变化")+
   badge("动作改变的对局",sum(group,x=>x.action>=0)+" / "+group.length,`增胜 ${sum(group,x=>x.gain)} · 失胜 ${sum(group,x=>x.loss)}`);
  const ci=(metric,f)=>{const a=d.effects.find(x=>x.pair===pair&&x.metric===metric);
   return `[${signed(a.low*f)}, ${signed(a.high*f)}]`};
  e("interval").textContent=selected.length===rows.length?
   `${pairLabel(pair)}。开局配对重抽的 95% 描述区间为等待差 ${ci("p50",1)} 毫秒，首界比例差 ${ci("first",100)} 个百分点。`:
   `${pairLabel(pair)}。当前是筛选后的样本描述，差值均为新配置减对照。首界差按百分点计。还原条件可读完整样本区间。`;
 }

 function measurements(){
  route=e("route").value;
  const stats=methods.map(k=>describe(allEvents(selected,k,route)));
  const ceiling=Math.max(525,Math.ceil(1.04*Math.max(...stats.map(x=>x.p99||0))/20)*20);
  const portion=x=>100*x/ceiling+"%";
  const colors=methods.map(k=>[base,nxt].includes(k)?"match":"");
  e("ruler").innerHTML=stats.map((x,i)=>{
   const values=x.n?[x.p50,x.p95-x.p50,x.p99-x.p95]:[];
   return `<div class="rulerow"><strong>${titles[methods[i]]}</strong><div class="ticks" aria-hidden="true">${values.map(y=>`<span style="width:${portion(y)}"></span>`).join("")}<i style="left:${portion(500)}"></i></div>
   <small>${x.n?`<b>${num(x.p50,2)}</b>　${num(x.p95,2)}　${num(x.p99,2)} ms`:"该路径无请求"}</small></div>`
  }).join("");
  e("summary").innerHTML=table(["配置","发出","P50 ms","P95 ms","P99 ms","最慢 ms","> 500 ms","送达","首界","首界 / 发出","首界 / 送达","未达","拒绝","执行","词元"],
   stats.map((x,i)=>[methods[i],num(x.n),...[x.p50,x.p95,x.p99,x.maximum].map(t=>num(t,2)),num(x.over500),num(x.delivered),num(x.first),rate(x.first,x.n),
     rate(x.first,x.delivered),num(x.ended),num(x.rejected),num(x.executed),num(x.tokens)]),colors);
  e("totals").innerHTML=table(["配置","局数","胜 / 平 / 负","全请求","付费","五路重叠","生成","总词元","模拟分钟","词元 / 分钟","实际执行"],
    methods.map(k=>{
     const g=selected.map(r=>r.arms[k]),y=describe(allEvents(selected,k,"all"));
     const mins=sum(g,r=>r.ticks)/600;
     return [k,g.length,[1,0,-1].map(v=>sum(g,x=>x.result===v)).join(" / "),num(y.n),num(y.calls/5),k[1]==="S"?"串行":num(y.five_overlap),
        num(y.calls),num(y.tokens),num(mins,2),num(y.tokens/mins),num(y.executed)]
    }),colors);
  e("save").disabled=stats.every(x=>!x.n);
  const ended=methods.flatMap(k=>allEvents(selected,k,route)).filter(q=>q.receive<0);
  e("lastStep").textContent=ended.length?
    "四组当前共有 "+num(ended.length)+" 条未送达，消耗 "+num(sum(ended,q=>q.tokens))+" 个词元。它们都发在终局前最后一步，下一次决策已不存在。实战发出请求时还不知道终局时刻。":
    "当前四组没有终局未送达的请求。";
 }
 function story(){
  bookmark();
  if(!selected.length)return;
  const r=rows[+e("game").value],p=r.paths[pair],a=r.arms[base],b=r.arms[nxt],i=p.common-1;
  const stop=i>=0&&(p.checks[i].delivery_changed||p.checks[i].selection_changed);
  const first=stop?`第 ${p.common} 次请求，${sec(a.events[i].snap)} 秒时发出。`:"逐次收件时刻与首选始终相同。";
  const state=stop?["首选","交付"].filter((_,j)=>[p.checks[i].selection_changed,p.checks[i].delivery_changed][j]).join("与")+"发生变化。":"";
  e("first").textContent=`${pairLabel(pair)} · ${r.scene} · 权重 ${r.seed} · ${opps[r.opp]}。${first}${state}${p.same?"两局世界轨迹相同。":"世界轨迹出现分歧。"}`;
  e("story").innerHTML=badge("能比较的共同输入",p.common+" 次",sum(p.checks,x=>x.scores_changed)+" 次逐问记录变化")+
    badge("首次成员动作差异",p.action<0?"未观察到":sec(p.action)+" 秒",p.split<0?"状态轨迹相同":sec(p.split)+" 秒时状态已分开")+
    badge("最终结果",verdict(a.result)+" → "+verdict(b.result),`模拟时长 ${sec(a.ticks)} / ${sec(b.ticks)} 秒`);
  const lookup=(v,key)=>v[key]||key;
  function run(k,x,act){
   const lines=x.events.map(q=>[q.id,sec(q.snap),q.source==="Full"?"五问":"本地",lookup(tags,q.tag),num(q.elapsed_rpc_ms,2),sec(q.receive),
    sec(q.activation),q.resolution==="rejected"&&why[q.admission]?why[q.admission]+"拒绝":lookup(resolved,q.resolution),num(q.tokens)]);
   const styles=x.events.map((_,j)=>j===i&&stop?"differ":j<=i?"on":"");
   const head=["序","发出","路径","首选","等待 ms","送达","首用","去向","词元"];
   const tip=act?`首次分歧时采用${lookup(tags,act[0])}（${lookup(src,act[1])}），成员动作编码为 ${act[2]}。`:"比较两局全部成员动作，未观察到差异。";
   return `<div class="run"><div class="runTitle"><b>${titles[k]} · ${verdict(x.result)}</b><span>${num(x.tokens)} 词元 · ${x.invocations} 次生成</span></div>
    <p class="outcome">${tip}</p><div class="scroll" tabindex="0">${table(head,lines,styles)}</div><code>${r.ep}</code></div>`
  }
  e("runs").innerHTML=run(base,a,p.old)+run(nxt,b,p.nxt);
  const focus=d.focused[pair+"/"+r.ep];
  e("specific").hidden=!focus;
  if(focus){
    const mark=x=>x?"首选":"";
    e("specificTitle").textContent="第 "+focus.which+" 次请求的五个候选";
    e("differences").innerHTML=table(["候选",base+" 回答",base+" 分值",base+" 排序分",base+" 选择",
     nxt+" 回答",nxt+" 分值",nxt+" 排序分",nxt+" 选择"],
     focus.details.map(([tag,y,v,s,c,yy,vv,ss,cc])=>[tags[tag],y,num(v,5),num(s,7),mark(c),yy,num(vv,5),num(ss,7),mark(cc)]));
    e("explain").textContent=(p.checks[i].selection_changed?"同一输入的最终首选变了。":"两边首选相同，实际交付时间改变了。")+
      "分值是 Y 与 N 的对数概率差。融合排序还使用可见的局面信息，按未舍入的排序分取最高者。"
  }else e("differences").replaceChildren();
  const changed=x=>x?"变":"同";
  e("checks").innerHTML=table(["序","路径","问题","学生路由","逐问记录","排序","首选","词元","交付"],
    p.checks.map((x,j)=>[j+1,a.events[j].source==="Full"?"五问":"本地",changed(x.input_changed),changed(x.route_changed),
      a.events[j].source==="Full"?changed(x.scores_changed):"—",changed(x.ranks_changed),changed(x.selection_changed),changed(x.usage_changed),changed(x.delivery_changed)]),
    p.checks.map((x,j)=>j===i&&stop?"differ":""));
  e("prev").disabled=e("game").selectedIndex===0;e("next").disabled=e("game").selectedIndex===selected.length-1;
 }
 function apply(keep=e("game").value){
  pair=e("pair").value;[nxt,base]=pair.split("-");
  selected=rows.filter(r=>["scene","seed","opp"].every(k=>e(k).value==="all"||r[k]===e(k).value)&&matches(r.paths[pair],e("condition").value));
  e("count").textContent=`${selected.length} / 96 个匹配组合 · 四组共 ${selected.length*4} 局`;
  e("empty").hidden=!!selected.length;e("overview").hidden=e("detail").hidden=!selected.length;
  opts("game",selected.map(r=>[r.i,`${r.scene} · ${r.seed} · ${opps[r.opp]} · ${r.paths[pair].action<0?"动作相同":"动作变化"}`]));
  select("game",keep);
  e("save").disabled=true;
  if(selected.length){metrics();measurements()}
  story()
 }
 const fixed=d.fixed;
 e("fixed").innerHTML=table(["配置","五问组数","平均 ms","P50 ms","P95 ms","P99 ms","分值变化 / 逐问","首选变化 / 组","词元"],
  methods.map(k=>{let v=fixed[k];return [k,num(v.n),...[v.mean_ms,v.ms50,v.ms95,v.ms99].map(x=>num(x,2)),num(v.changed_scores)+" / "+num(v.generations),num(v.changed_fusion)+" / "+num(v.n),num(v.tokens)]}));
 e("fixedNote").textContent=`从 AS 到 BC，平均等待缩短 ${rate(fixed.AS.mean_ms-fixed.BC.mean_ms,fixed.AS.mean_ms)}。两轮的 6 次首选变化对应 3 种题面。另在相同前史下回放，三处都改变了首步动作，均未改变胜负。`;
 e("save").onclick=()=>dump(selected,methods,route,`R3-${pair}-${route}`);
 e("tickets").onclick=()=>dump([rows[+e("game").value]],[base,nxt],"all",`R3-${pair}-pair-${e("game").value}`);
 for(const k of ids.slice(0,-2))e(k).onchange=()=>apply();
 e("route").onchange=()=>{measurements();bookmark()};
 e("game").onchange=story;
 for(const [key,step] of [["prev",-1],["next",1]])e(key).onclick=()=>{e("game").selectedIndex+=step;story()};
 e("reset").onclick=()=>{for(const k of ids.slice(0,-1))e(k).selectedIndex=0;apply("0")};
 apply(requestState.get("game"));e("status").hidden=true;e("reader").hidden=false
})().catch(err=>{document.getElementById("status").textContent="本地数据核对失败。"+err.message;console.error(err);throw err});
