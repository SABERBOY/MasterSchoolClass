"use strict";
(async()=>{
 const e=s=>document.getElementById(s);
 const bytes=Uint8Array.from(atob(packed),c=>c.charCodeAt(0));
 const d=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
 const bind=(a,b)=>Object.fromEntries(a.map((x,i)=>[x,b[i]]));
 const arm=([g,events,action])=>({...bind(d.game,g),events:events.map(v=>bind(d.questions,v)),action});
 const data=d.data.map(([methodpick,episode,scene,seed,opp,path,flags,a,b],i)=>({
   i,methodpick,episode,scene:String(scene),seed:String(seed),opp,...bind(d.path,path),flags:flags.map(x=>bind(d.flags,x)),runs:[arm(a),arm(b)]
 }));
 const rounds=["首轮","复测"],codes=["PW2","PW2r"];
 const opp={Evasive:"回避",Aggressive:"进攻",Balanced:"均衡",Counter:"反制"};
 const tags={Push:"推进",Surround:"包围",Flank:"侧翼",Hold:"固守",Retreat:"撤退"};
 const status={executed:"已用",drift:"漂移拒绝",cooldown:"冷却拒绝",ended:"终局未达",no_member:"无人",blocked_drift:"执行前漂移",replaced:"被替换",rejected:"拒绝",blocked:"未执行",withdrawn:"撤销"};
 const titles={Fusion:"完整五问",Full:"五问",Local:"学生",State:"状态"};
 const srcs={startup:"起始姿态",fallback:"规则回退",proposal:"使用提议"};
 const names=["首界","第二界","第三界","更晚","终局未达"];
 const colors=["#007568","#53a7a0","#436b99","#a35e27","#b7c3c6"];
 const num=(x,k=0)=>x.toLocaleString("en-US",{minimumFractionDigits:k,maximumFractionDigits:k});
 const pc=(v,n)=>n?num(100*v/n,2)+"%":"—";
 const time=t=>t<0?"—":num(t/10,1);
 const verdict=r=>r===1?"胜":r===-1?"负":"平";
 const sum=(a,f)=>a.reduce((s,x)=>s+f(x),0);
 const border=x=>x.receive<0?4:Math.min(3,(x.receive-x.snap)/5-1);
 const inOrder=r=>r.runs.map(g=>g.events[r.common-1].receive);
 const qualify=(r,v)=>{
  if(v==="early"||v==="late"){
   const [x,y]=inOrder(r).map(t=>t<0?Infinity:t);
   return !!r.delivery_change&&(v==="early"?y<x:y>x)
  }
  return v==="all"||(v==="action"?r.action>=0:v==="quiet"?r.delivery_change&&r.action<0:r[v]===1)
 };
 const opts=(s,p)=>e(s).replaceChildren(...p.map(([x,label])=>new Option(label,String(x))));
 const uniq=s=>[...new Set(data.map(x=>x[s]))].sort((a,b)=>Number(a)-Number(b));
 const filters=["methodpick","seed","opp","scene","condition"];
 for(const s of filters.slice(0,4)){
   const v=s==="methodpick"?d.arms:uniq(s);
   opts(s,[["all","全部"],...v.map(x=>[x,s==="opp"?opp[x]:x])])
 }
 const ids=[...filters,"route","game"],q=new URLSearchParams(location.hash.slice(1));
 const apply=(id,v)=>{if([...e(id).options].some(x=>x.value===v))e(id).value=v};
 for(const id of ids.slice(0,-1))apply(id,q.get(id));
 const saveUrl=()=>history.replaceState(null,"","#"+new URLSearchParams(ids.map(k=>[k,e(k).value])));
 const table=(head,rows)=>"<table><thead><tr>"+head.map(c=>"<th>"+c+"</th>").join("")+"</tr></thead><tbody>"+
   rows.map(([x,a])=>'<tr class="'+x+'">'+a.map(v=>"<td>"+v+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
 const pan=()=>document.querySelectorAll(".scroll").forEach(t=>t.toggleAttribute("data-pan",t.scrollWidth>t.clientWidth+1));
 const pct99=arr=>{const u=arr.map(x=>x.elapsed_rpc_ms).sort((a,b)=>a-b),i=.99*(u.length-1),l=Math.floor(i);
   return u[l]+(i-l)*(u[Math.ceil(i)]-u[l])};
 const stats=(rs,j)=>{
   const games=rs.map(x=>x.runs[j]),ev=games.flatMap(g=>g.events),tokens=sum(games,g=>g.tokens),ticks=sum(games,g=>g.ticks);
   const wins=sum(games,g=>Number(g.result===1)),first=sum(ev,x=>Number(border(x)===0)),delivered=sum(ev,x=>Number(x.receive>=0));
   return [rounds[j],num(wins)+" / "+num(games.length),num(ev.length),num(delivered),pc(first,delivered),num(sum(games,g=>g.executed)),
       num(pct99(ev),2),num(sum(games,g=>g.invocations)),num(tokens),num(600*tokens/ticks,1)]
 };
 const statsHead=["轮次","胜 / 局","发出","送达","首界 / 送达","首用","P99 毫秒","生成","词元","词元 / 分"];
 e("key").innerHTML=names.map((n,i)=>'<span style="--c:'+colors[i]+'">'+n+'</span>').join("");
 let rows=[];
 function plot(){
  const mode=e("route").value;
  e("chart").innerHTML=rounds.map((label,j)=>{
   const arr=rows.flatMap(r=>r.runs[j].events).filter(x=>mode==="all"||((mode==="paid")===(x.invocations>0)));
   if(!arr.length)return '<div class="item"><b>'+label+'</b>　该路径没有请求</div>';
   const nums=names.map((n,i)=>sum(arr,x=>Number(border(x)===i)));
   const bar=nums.map((v,i)=>v?'<span style="--c:'+colors[i]+';width:'+v*100/arr.length+'%" title="'+names[i]+' '+num(v)+' · '+pc(v,arr.length)+'"></span>':"").join("");
   const parts=nums.map((v,i)=>'<span>'+names[i]+' <b>'+num(v)+'</b></span>').join("");
   const paid=sum(arr,x=>Number(x.invocations>0)),onTime=sum(arr,x=>Number(x.elapsed_rpc_ms<=500));
   return '<div class="item"><div class="barCaption"><b>'+label+' · 首界 '+pc(nums[0],arr.length)+'</b><span>'+num(arr.length)+' 份请求　五问 '+num(paid)+'　往返 ≤ 500 ms '+num(onTime)+'</span></div><div class="bar">'+bar+'</div><div class="nums">'+parts+"</div></div>"
  }).join("")
 }
 const current=()=>rows.find(x=>String(x.i)===e("game").value);
 function detail(){
  const r=current();saveUrl();
  if(!r)return;
  const i=rows.indexOf(r);
  e("prev").disabled=i===0;e("next").disabled=i===rows.length-1;
  const [a,b]=inOrder(r),sel=r.flags.some(f=>!!f.selection_changed);
  const fmt=t=>t<0?"终局未达":time(t)+" 秒";
  const onset=r.delivery_change?"第 "+r.common+" 份请求首次出现交付差异，首轮"+fmt(a)+"，复测"+fmt(b)+"。":"两轮在共同历史上的送达时刻一致。";
  const how=r.action<0?"未见动作差异。":"首次不同的动作出现在第 "+time(r.action)+" 秒。";
  e("first").textContent=onset+how+(r.same?"两轮世界轨迹相同。":"世界状态从第 "+time(r.split)+" 秒起出现差异。");
  const sameScore=r.flags.filter(f=>f.scores_changed).length;
  const block=(head,v,m)=>"<div><small>"+head+"</small><b>"+v+"</b><small>"+m+"</small></div>";
  e("chain").innerHTML=block("可核对的共同输入",r.common+" 份",sameScore+" 份五问分值变化，"+(sel?"有不同首选":"首选相同"))+
   block("首次不同的微控动作",r.action<0?"未观察到":time(r.action)+" 秒",r.action<0?"在两段实际轨迹中核对":r.runs.map(x=>x.action[2]).join(" → "))+
   block("首轮 → 复测",r.runs.map(x=>verdict(x.result)).join(" → "),r.runs.map(x=>time(x.ticks)+" 秒").join(" → "));
  e("compare").textContent="场景 "+r.scene+"　权重 "+r.seed+"　"+opp[r.opp]+"型对手　"+r.methodpick+"　动作串按小队五名角色的固定顺序记录。";
  e("runs").innerHTML=r.runs.map((g,j)=>{
    const content=g.events.map((ev,i)=>{
      const cls=i>=r.common?"":r.flags[i].delivery_changed||r.flags[i].selection_changed?"differ":"on";
      const meaning=ev.resolution==="rejected"?ev.admission:ev.resolution;
      return [cls,[ev.id,time(ev.snap),titles[ev.source]||ev.source,tags[ev.tag],num(ev.elapsed_rpc_ms,1),time(ev.receive),ev.activation>=0?time(ev.activation):status[meaning]||meaning,num(ev.tokens)]]
    });
    const action=g.action?time(r.action)+" 秒　"+(srcs[g.action[1]]||g.action[1])+" · "+tags[g.action[0]]+"　动作 "+g.action[2]:"全程没有出现不同的动作";
    return '<div class="run"><div class="runTitle"><b>'+rounds[j]+" · "+codes[j]+"</b><span>"+verdict(g.result)+"　"+num(g.tokens)+" 词元</span></div><p class=\"outcome\">"+action+'</p><code>'+r.episode+'</code><p>发出 '+g.issued+" 份，首用 "+g.executed+" 份，执行覆盖 "+pc(g.proposal_steps,g.eligible)+"，AI P99 "+num(g.p99_ai,3)+' 毫秒</p><div class="scroll" tabindex="0">'+
      table(["序号","快照","路径","首选","往返","送达","首用或去向","词元"],content)+"</div></div>"
  }).join("");
  e("checks").innerHTML=table(["请求","输入","五问分值","选择","路径","排序值","用量","送达时刻"],r.flags.map((f,i)=>[
    Object.values(f).some(Boolean)?"differ":"",[i+1,...d.flags.map(k=>f[k]?"变化":k==="scores_changed"&&!r.runs[0].events[i].invocations?"本地":"相同")]]));
  pan()
 }
 function render(pick){
   rows=data.filter(r=>filters.slice(0,4).every(k=>e(k).value==="all"||e(k).value===r[k])&&qualify(r,e("condition").value));
   const n=rows.length;
   e("overview").hidden=e("detail").hidden=e("save").disabled=!n;e("empty").hidden=!!n;
   e("count").textContent="当前 "+n+" 对 / 384 对　"+new Set(rows.map(x=>x.scene)).size+" 个开局";
   opts("game",rows.map((x,i)=>[x.i,(i+1)+" / "+n+"　"+x.methodpick+"　"+x.scene+"　"+x.seed+"　"+opp[x.opp]+"　"+x.runs.map(x=>verdict(x.result)).join(" → ")]));
   if(!n){saveUrl();return}
   apply("game",pick);
   const changes=sum(rows,x=>x.delivery_change),acts=sum(rows,x=>Number(x.action>=0)),gain=sum(rows,x=>x.gain),loss=sum(rows,x=>x.loss);
   e("kpis").innerHTML=[["送达时刻不同",num(changes)+" 对",pc(changes,n)+" 的配对"],["首次动作分歧",num(acts)+" 对","世界轨迹相同 "+sum(rows,x=>x.same)+" 对"],
    ["复测新增胜局","+"+gain+" 局","首轮未胜，复测胜"],["复测失去胜局","−"+loss+" 局","首轮胜，复测未胜"]].map(
     ([k,v,a])=>"<div><span>"+k+"</span><b>"+v+"</b><small>"+a+"</small></div>").join("");
   plot();
   e("summary").innerHTML=table(statsHead,rounds.map((s,j)=>["",stats(rows,j)]));detail()
 }
 function csv(name,arr){
   const lines=arr.map(row=>row.map(x=>'"'+String(x).replaceAll('"','""')+'"').join(","));
   const url=URL.createObjectURL(new Blob(["\ufeff"+lines.join("\r\n")+"\r\n"],{type:"text/csv;charset=utf-8"}));
   const a=document.createElement("a");a.download=name+".csv";a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),15000)
 }
 e("save").onclick=()=>csv("PW2-pairs",[["method","episode","scene","seed","opponent",...d.path,...codes.flatMap(c=>d.game.map(k=>c+"_"+k))],
    ...rows.map(r=>[r.methodpick,r.episode,r.scene,r.seed,r.opp,...d.path.map(k=>r[k]),...r.runs.flatMap(g=>d.game.map(k=>g[k]))])]);
 e("tickets").onclick=()=>{
   const r=current();csv("PW2-"+r.methodpick+"-"+r.episode,[["method","episode","round","common_prefix",...d.questions,...d.flags],
     ...r.runs.flatMap((g,j)=>g.events.map((row,i)=>[r.methodpick,r.episode,codes[j],Number(i<r.common),...d.questions.map(k=>row[k]),...d.flags.map(k=>i<r.common?r.flags[i][k]:"")]))])
 };
 for(const id of filters)e(id).onchange=()=>render();
 e("route").onchange=()=>{plot();saveUrl()};
 e("game").onchange=detail;
 for(const [id,j] of [["prev",-1],["next",1]])e(id).onclick=()=>{e("game").selectedIndex+=j;detail()};
 e("reset").onclick=()=>{for(const id of ids.slice(0,-1))e(id).selectedIndex=0;render()};
 e("reader").hidden=false;
 if(d.preview)e("status").textContent="界面自测 · 首轮档案与自身比较，不计作第二次测量。";else e("status").hidden=true;
 e("checks").closest("details").ontoggle=pan;
 window.addEventListener("resize",pan);
 render(q.get("game"))
})().catch(err=>{document.getElementById("status").hidden=false;document.getElementById("status").textContent="记录打开失败。请使用支持本地 gzip 解压的浏览器或查看离线报告。"+err.message;throw err});
