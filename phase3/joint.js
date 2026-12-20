"use strict";
(async()=>{
 const el=id=>document.getElementById(id);
 const bytes=Uint8Array.from(atob(packed),x=>x.charCodeAt(0));
 const data=await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"))).json();
 const {labels,pairs,chain,game,path,bounds}=data;
 const opps={Aggressive:"进攻",Evasive:"回避",Counter:"反制",Balanced:"均衡"};
 const tags={Push:"推进",Surround:"包围",Flank:"侧翼",Hold:"固守",Retreat:"撤退"};
 const sources={fallback:"回退",proposal:"提议"};
 const names=["胜率","软拒率","执行覆盖","词元 / 分钟","侧车毫秒 / 分钟"];
 const reduced=[false,true,false,true,true];
 const notes=["胜局除以全部局数，平局仍在分母中。","漂移和冷却导致的拒绝之和除以实际送达提议数。","有效提议接手的决策步除以有人可微控的步数。",
 "全部确认输入与输出词元之和除以本组模拟分钟数。未计预热。","逐次侧车时长之和除以本组模拟分钟数，包含本地分支，不代表独占显卡速度。"];
 const kv=(keys,row)=>Object.fromEntries(keys.map((k,i)=>[k,row[i]]));
 const rows=data.rows.map(([map,scene,seed,opp,lag,g,p],id)=>({id,map,scene,seed,opp,lag,g:g.map(x=>kv(game,x)),p:p.map(x=>kv(path,x))}));
 const opt=(id,arr)=>el(id).replaceChildren(...arr.map(([v,t])=>new Option(t,String(v))));
 const param=["map","seed","opp","lag","metric","compare","kind","pick"],q=new URLSearchParams(location.hash.slice(1));
 const comma=(x,n=0)=>x.toLocaleString("en-US",{minimumFractionDigits:n,maximumFractionDigits:n});
 const fmt=(x,m)=>m<3?comma(x*100,2)+"%":comma(x,1);
 const delta=(x,m)=>{let y=m<3?x*100:x;return (y>=0?"+":"−")+comma(Math.abs(y),m<3?2:1)+(m<3?" 点":"")};
 const tone=(x,m)=>Math.abs(x)<1e-10?"":(x>0)!==reduced[m]?"improve":"worse";
 const title=i=>labels[i].replace("-"," · ");
 const line=r=>r.scene+" · "+r.seed+" · "+opps[r.opp]+" · "+r.lag/10+" 秒";
 const clock=t=>t<0?"—":(t/10).toFixed(1)+" 秒";
 const value=v=>v===1?"胜":v===-1?"负":"平";
 const encode=x=>String(x).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
 const setHash=()=>history.replaceState(null,"","#"+new URLSearchParams(param.map(k=>[k,el(k).value])).toString());
 function sync(id,v){
  if(v!==null&&Array.from(el(id).options).some(o=>o.value===v))el(id).value=v;
 }
 for(const key of ["seed","opp","lag"]){
  const items=[...new Set(rows.map(r=>r[key]))].sort((a,b)=>typeof a==="number"?a-b:a.localeCompare(b));
  opt(key,[["","全部"],...items.map(x=>[x,key==="opp"?opps[x]:key==="lag"?x/10+" 秒":x])]);
 }
 opt("compare",pairs.map(([x,y],i)=>[i,labels[x]+" 对 "+labels[y]]));
 const steps=[[chain[1],chain[0]],[chain[2],chain[1]],[chain[3],chain[2]],[chain[3],chain[0]]];
 const jumps=steps.map(([x,y])=>pairs.findIndex(([a,b])=>x===a&&y===b));
 let active,selectable,stats,metric,cmp,left,right;
 const sum=(xs,f)=>xs.reduce((n,x)=>n+f(x),0);
 function measure(i){
  const total=f=>sum(active,r=>r.g[i][f]),minutes=total("ticks")/600;
  const numerator=[sum(active,r=>+(r.g[i].result===1)),total("drift")+total("cooldown"),total("proposal_steps"),total("tokens"),total("rpc_ms")];
  const denominator=[active.length,total("delivered"),total("eligible"),minutes,minutes];
  return numerator.map((a,k)=>({a,b:denominator[k],v:a/denominator[k]}));
 }
 function renderBoard(){
  const m=metric;const max=Math.max(...stats.map(g=>g[m].v),1);
  const slot=(i,j)=>{
   const {a,b,v}=stats[i][m];const unit=m<3?comma(a)+" / "+comma(b):comma(b,2)+" 分钟";
   return `<div class="cell ${j===1?"two":""}"><i class="bar" style="width:${100*v/max}%"></i><b>${fmt(v,m)}</b><small>${unit}</small></div>`;
  };
  const heads=["选择器","Watch","Shield","换门控的差"].map((s,i)=>`<div style="text-align:${i===3?"right":"left"}">${s}</div>`).join("");
  el("board").innerHTML='<div class="methodRow key">'+heads+'</div>'+labels.slice(0,4).map((label,i)=>{
   const diff=stats[i+4][m].v-stats[i][m].v;
   return `<div class="methodRow"><button data-i="${i+1}" aria-pressed="${cmp===i+1}">${label.split("-")[1]}</button>${slot(i,0)}${slot(i+4,1)}<div class="diff ${tone(diff,m)}">${delta(diff,m)}</div></div>`;
  }).join("");
  el("direction").textContent=names[m]+(m===1?" · 越低表示拦截越少":reduced[m]?" · 数值越低，开销越少":" · 数值越高，比例越大");
  el("what").textContent=notes[m]+" 同一指标共用横条尺度。";
  el("route").innerHTML=steps.map(([a,b],i)=>{
   const d=stats[a][m].v-stats[b][m].v;
   return `<button data-i="${jumps[i]}" aria-pressed="${jumps[i]===cmp}"><span>${["01 换门控","02 换决策","03 换路由","合计变化"][i]}</span><b class="${jumps[i]===cmp?"":tone(d,m)}">${delta(d,m)}</b><small>${["Watch → Shield","v9e → Fusion","Fusion → Route65","起点 → 新组合"][i]}</small></button>`;
  }).join("");
 }
 function renderPair(){
  const m=metric;
  el("dif").innerHTML=names.map((name,i)=>{
   const v=stats[left][i].v,b=stats[right][i].v;
   return `<div class="${m===i?"on":""}"><span>${name}</span><strong class="${tone(v-b,i)}">${delta(v-b,i)}</strong><small>${fmt(b,i)} → ${fmt(v,i)}</small></div>`;
  }).join("");
  const all=["lag","seed","opp"].every(k=>!el(k).value);
  if(all&&!data.small){
   const [base,lo,hi]=bounds[el("map").value+"_"+cmp][m];
   if(Math.abs(stats[left][m].v-stats[right][m].v-base)>1e-5)throw Error("配对值核对失败");
   el("ci").textContent=names[m]+"差的 95% 场景簇区间为 "+delta(lo,m)+" 至 "+delta(hi,m)+"。按 32 个开局整簇重抽 10,000 次，作描述性比较。";
  }else el("ci").textContent="范围筛选后显示点估计。只有完整地图汇总提供场景簇区间。";
  const count=(fn)=>sum(active,r=>+!!fn(r.p[cmp],r.g[left],r.g[right]));
  const summary=[["新增胜局",count((z,a,b)=>a.result===1&&b.result!==1)],["失去胜局",count((z,a,b)=>b.result===1&&a.result!==1)],
    ["全局同轨",count(z=>z.identical)],["提议不同",count(z=>z.first_tag>=0)],["审批不同",count(z=>z.first_admission>=0)],["动作不同",count(z=>z.first_action>=0)]];
  el("progression").innerHTML=summary.map(([s,v])=>`<div><span>${s}</span><b>${comma(v)}</b></div>`).join("");
 }
 function showCase(){
  const sel=el("pick"),num=sel.selectedIndex,r=selectable[num],n=selectable.length;
  el("prev").disabled=num<=0;el("next").disabled=num+1>=n;sel.disabled=!n;
  el("range").textContent=r?`案例 ${num+1} / ${n}。此筛选只影响案例，导出与汇总仍为 ${active.length} 对。`:"当前范围没有这样的配对。可换一种案例范围。";
  el("single").replaceChildren();
  setHash();if(!r)return;
  const z=r.p[cmp],titles=["提议不同","审批不同","接手姿态不同","动作不同","状态分离"];
  const stamps=path.slice(0,5).map((k,i)=>`<div><span>${titles[i]}</span><b>${clock(z[k])}</b></div>`).join("");
  function details(i,pre){
   const a=r.g[i],tag=z[pre+"tag"],votes=z[pre+"proposal"];
   const choice=votes?tags[votes]:"无分歧";
   const action=tag?`${tags[tag]}（${sources[z[pre+"source"]]||z[pre+"source"]}） <code>${z[pre+"actions"]}</code>`:"无分歧";
   return `<div><strong>${title(i)}　${value(a.result)}</strong><p>${clock(a.ticks)} · ${comma(a.tokens)} 词元 · ${a.invocations} 次生成</p>
    <p>送达 ${a.delivered} / 发出 ${a.issued}，其中软拒 ${a.drift+a.cooldown}，硬拒 ${a.hard}。首次执行 ${a.executed} 条，覆盖 ${a.proposal_steps} / ${a.eligible} 步。</p>
    <p>首次不同的建议　${choice}</p><p>首次不同的动作　${action}</p><p class="sub">${encode(a.episode)}</p></div>`;
  }
  el("single").innerHTML=`<div class="facts">${stamps}</div><p class="sub">共同历史中 ${z.shared_requests} 次可比提议，${z.different_tags} 次首选不同。横线表示未见分歧。五位动作码依成员次序记录。</p><div class="casegrid">${details(right,"ref_")}${details(left,"")}</div>
  <p>${z.identical?"两局的状态轨迹摘要相同。":"两局的状态轨迹摘要不同。"}${z.first_tag!==-1&&z.first_action===-1?"建议发生变化，但没有传到实际动作。":""}</p>
  <details><summary>查找原始文件与状态摘要</summary><p>在数据包 proof3/Q 下查看各目录内的 original。动作分歧前状态摘要为 <code>${z.pre||"无动作分歧"}</code>。</p>
  ${[right,left].map(i=>`<p><code>${r.g[i].block}/${labels[i]}/original</code><br>轨迹　<code>${r.g[i].digest}</code></p>`).join("")}</details>`;
 }
 function cases(id){
  const mode=el("kind").value;
  selectable=active.filter(r=>{
   const x=r.g[left].result===1,y=r.g[right].result===1,z=r.p[cmp];
   return {all:true,gain:x&&!y,loss:y&&!x,action:z.first_action>=0,masked:z.first_tag>=0&&z.first_action<0,same:!!z.identical}[mode];
  });
  opt("pick",selectable.map(r=>[r.id,line(r)+" · "+value(r.g[right].result)+"→"+value(r.g[left].result)]));
  sync("pick",id);showCase();
 }
 function render(id){
  const check=(r,k)=>!el(k).value||String(r[k])===el(k).value;
  active=rows.filter(r=>["map","opp","lag","seed"].every(k=>check(r,k)));
  metric=+el("metric").value;cmp=+el("compare").value;[left,right]=pairs[cmp];
  stats=labels.map((_,i)=>measure(i));
  el("count").textContent=`${new Set(active.map(x=>x.scene)).size} 个开局 · 每格 ${comma(active.length)} 局 · 合计 ${comma(active.length*8)} 局`;
  renderBoard();renderPair();cases(id);
 }
 function download(){
  const cols=["profile","scene","seed","opponent","lag","label","ref",...game.map(k=>"new_"+k),...game.map(k=>"base_"+k),...path];
  const rows=active.map(r=>[r.map,r.scene,r.seed,r.opp,r.lag,labels[left],labels[right],...game.map(k=>r.g[left][k]),...game.map(k=>r.g[right][k]),...path.map(k=>r.p[cmp][k])]);
  const text=[cols,...rows].map(row=>row.map(v=>'"'+String(v).replaceAll('"','""')+'"').join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob(["\ufeff"+text+"\r\n"],{type:"text/csv;charset=utf-8"}));
  const link=document.createElement("a");link.href=url;link.download="Q-"+el("map").value+"-"+labels[left]+"-vs-"+labels[right]+".csv";link.click();setTimeout(()=>URL.revokeObjectURL(url),3000);
 }
 function restore(p){
  for(const k of param.slice(0,-1)){el(k).selectedIndex=0;sync(k,p.get(k))}
  render(p.get("pick"));
 }
 for(const k of param.slice(0,6))el(k).onchange=()=>render(el("pick").value);
 for(const key of ["board","route"])el(key).onclick=e=>{
  const i=e.target.closest("button")?.dataset.i;if(!i)return;
  el("compare").value=i;render(el("pick").value);el(key).querySelector('[data-i="'+i+'"]').focus({preventScroll:true});
 };
 el("save").onclick=download;el("kind").onchange=()=>cases(el("pick").value);el("pick").onchange=showCase;
 el("prev").onclick=()=>{el("pick").selectedIndex--;showCase()};
 el("next").onclick=()=>{el("pick").selectedIndex++;showCase()};
 el("reset").onclick=()=>restore(new URLSearchParams());
 window.addEventListener("hashchange",()=>restore(new URLSearchParams(location.hash.slice(1))));
 el("status").hidden=!data.small;
 if(data.small)el("status").textContent="仅供内部检验 · 第一组未完整样本";
 restore(q);el("reader").hidden=false;
})().catch(e=>{document.getElementById("status").hidden=false;document.getElementById("status").textContent="未能还原数据，请用支持 gzip 的现代浏览器打开或查阅报告。";console.error(e)});
