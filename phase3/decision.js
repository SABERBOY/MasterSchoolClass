"use strict";
(()=>{
 const $=id=>document.getElementById(id);
 const value=id=>$(id).value, P=window.NROWS, L=["包围","推进","侧翼","固守","撤退","即时规则"],names=["Surround","Push","Flank","Hold","Retreat","Rule"];
 const O={Aggressive:"进攻型",Evasive:"回避型",Balanced:"均衡型",Counter:"反制型"};
 const R={v9e:"原五问",State:"纯状态",StateFree:"纯状态 · 无上限",StateLikeFusion:"纯状态 · 同参数",Rule:"发出时规则",Push:"固定推进"};
 const fmt=n=>n.toLocaleString("zh-CN"),fix=(n,d=2)=>Number(n).toFixed(d),sign=(n,d=2)=>(n>0?"+":"")+fix(n,d),seconds=t=>fix(t/10,1)+" 秒";
 const options=(id,entries)=>$(id).replaceChildren(...entries.map(([k,v])=>new Option(v,k)));
 const opt=(id,a)=>options(id,[["","全部"],...a]);
 const rank=y=>y[4]===1?"胜":y[4]===-1?"负":"平";
 const best=r=>Math.max(...r.y.slice(0,5).map(a=>a[6])),mark=d=>d>0?"good":d<0?"bad":"";
 const delta=(r,k)=>Number(r.y[r.sel.Fusion][4]===1)-Number(r.y[r.sel[k]][4]===1);
 const ids=["lag","seed","opp","seen"],filters=[...ids,"ref","change"];
 options("set",P.map((s,i)=>[i,s.title]));
 const start=location.hash.slice(1).split("/");
 if(start.length===2&&P[Number(start[0])])$("set").selectedIndex=Number(start[0]);
 opt("lag",[[5,"0.5 秒"],[15,"1.5 秒"],[30,"3.0 秒"]]);opt("opp",Object.entries(O));opt("seed",[17,43,97].map(n=>[n,n]));
 opt("seen",[[0,"未见过"],[1,"见过"]]);options("ref",Object.entries(R));
 opt("change",[["gain","转胜"],["loss","失胜"],["move","改选但胜负指示相同"],["same","相同提议"],["diff","全部改选"]]);
 const total=(label,n,cls="")=>`<div><span>${label}</span><b class="${cls}">${n}</b></div>`;
 let rows=[],show=[],pos=0,selected=0,entry,version=0;
 async function load(){
   const ticket=++version,s=P[Number(value("set"))];$("work").hidden=true;
   $("conditions").textContent="正在解压本地记录…";
   $("totals").hidden=true;
   try{
    if(!s.rows){
     const bytes=Uint8Array.from(atob(s.blob),c=>c.charCodeAt(0));
     const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
     s.rows=await new Response(stream).json();
    }
    if(ticket!==version)return;
    rows=s.rows;if(rows.length!==s.n)throw Error("条数不符");
    $("scope").textContent=fmt(rows.length)+" 个时刻";
    $("totals").hidden=false;
    apply(true);
    const id=location.hash.slice(1).split("/").at(-1);if(id&&rows.some(r=>r.uid===id))find(id);
   }catch(e){$("conditions").textContent="无法读入本地数据，请用近期的桌面版 Chrome 或 Edge 打开完整文件。"+e.message;throw e}
 }
 function apply(reset=false){
   $("message").textContent="";
   if(reset)filters.forEach(id=>$(id).selectedIndex=0);
   const k=value("ref"),c=value("change"),f=ids.map(id=>[id,value(id)]).filter(x=>x[1]!=="");
   show=rows.filter(r=>{
     if(!f.every(([id,v])=>String(r[id])===v))return false;
     const same=r.sel[k]===r.sel.Fusion,d=delta(r,k);
     return !c||(c==="same"&&same)||(c==="diff"&&!same)||(c==="gain"&&d>0)||(c==="loss"&&d<0)||(c==="move"&&!same&&!d);
   });
   const gs=new Map();let gain=0,loss=0;
   show.forEach(r=>{
     const x=gs.get(r.ep)||[0,0,0],a=best(r);
     x[0]++;x[1]+=a-r.y[r.sel.Fusion][6];x[2]+=a-r.y[r.sel[k]][6];gs.set(r.ep,x);
     const d=delta(r,k);gain+=d>0;loss+=d<0;
   });
   const ave=i=>gs.size?fix([...gs.values()].reduce((s,x)=>s+x[i]/x[0],0)/gs.size,5):"—";
   $("totals").innerHTML=total("局面数",fmt(show.length))+total("涉及对局",fmt(gs.size))+total("转胜 / 失胜",fmt(gain)+" / "+fmt(loss))+
      total("Fusion 损失",ave(1),"good")+total(R[k]+"损失",ave(2));
   $("conditions").textContent=show.length?"损失越小越好，按局等权。转胜与失胜按时刻计，以 Fusion 相对"+R[k]+"的胜局变化为准。":"没有符合条件的时刻，可调整筛选项或重置。";
   $("work").hidden=!show.length;
   $("pos").max=show.length;
   if(show.length)choose(0);
 }
 function find(id){
  if(!id)return;
  let i=show.findIndex(r=>r.uid===id||String(r.scene)===id);
  if(i<0&&rows.some(r=>r.uid===id||String(r.scene)===id)){
   apply(true);i=show.findIndex(r=>r.uid===id||String(r.scene)===id);
   $("message").textContent="已清除筛选并定位到当前历史的首条匹配记录。";
  }
  if(i<0){$("message").textContent="当前历史未找到该编号。请检查所选历史和完整编号。";return}
  choose(i);
 }
 function choose(i){
  if(!show.length)return;
  pos=Math.min(show.length-1,Math.max(0,Number.isFinite(i)?Math.trunc(i):0));entry=show[pos];
  $("prev").disabled=!pos;$("next").disabled=pos>=show.length-1;$("pos").value=pos+1;$("count").textContent="/ "+fmt(show.length);
  const r=entry,k=value("ref"),a=r.sel.Fusion,b=r.sel[k],f=r.y[a],ref=r.y[b],d=delta(r,k),u=f[6]-ref[6];
  $("match").textContent=`场景 ${r.scene}  ·  ${O[r.opp]}  ·  权重 ${r.seed}  ·  请求 ${r.id}  ·  延迟 ${seconds(r.lag)}`;
  const host=P[Number(value("set"))].host==="v9e"?"原五问":"Fusion",pass=r.gate==="accepted";
  $("admit").textContent=host+"轨迹  ·  "+(pass?"已接收":"回退（"+({drift:"漂移",cooldown:"冷却",cover:"保护区",timeout:"超时"}[r.gate]||r.gate)+"）");
  $("admit").className=pass?"":"stopped";
  $("comparison").innerHTML=`${R[k]}选<b>${L[b]}</b>（${rank(ref)}），Fusion 选<b>${L[a]}</b>（${rank(f)}）。<b class="${mark(u)}">${d>0?"改选转胜":d<0?"改选失胜":a===b?"相同选择":"胜局指示相同"}，效用差 ${sign(u,5)}</b>`;
  $("time").textContent=seconds(r.tick);
  $("actual").textContent=`原轨迹当步为${L[r.actual]}，${r.micro} 人微控。蓝红总生命 ${fix(r.arr[0],1)} / ${fix(r.arr[1],1)}，队距 ${fix(r.arr[2],1)}。`;
  const q=r.q;
  $("features").innerHTML=[["发出时刻",seconds(r.snap)],["队距",fix(q[4],1)],["蓝方生命",q[0]],["红方生命",q[1]],["蓝方人数",q[2]],["红方人数",q[3]],["最近保护区",q[5]<0?"无":fix(q[5],1)],["生命差变化",sign(q[6],0)],["接近量",sign(q[7],1)],["问题重合",r.seen?"见过":"未见过"]].map(([a,b])=>`<div><b>${a}</b>${b}</div>`).join("");
  $("ids").textContent=`时刻编号 ${r.uid}　·　起点摘要 ${r.h}　·　对局 ${r.ep}`;
  $("explain").textContent="下划线或浅绿色底表示各列最高值。最佳效用只比较五条固定姿态。短窗为至多 2.5 秒后的优势。即时规则可在窗口内重新选择。原轨迹后续可能再次调用模型，这里只比较本次行动。";
  selected=a;detail();
 }
 function detail(){
  const r=entry,y=r.y[selected],codes=y[0],optimum=best(r);
  $("board").innerHTML=board(r.w,[0,0,0,0,0,0,codes]);
  const heads=["首个姿态","原五问","Fusion","短窗","终局优势","结果","效用"];
  const headsHTML=`<div class="labels">${heads.map(k=>"<span>"+k+"</span>").join("")}</div>`;
  const lines=r.y.map((v,j)=>{
   const marks=[];if(j===r.sel[value("ref")])marks.push("对照");if(j===r.sel.Fusion)marks.push("融合");
   if(j===5)marks.push("首步"+L[r.ruleAt]);
   const high=j<5&&Math.abs(v[6]-optimum)<1e-10;
   const items=[L[j]+(marks.length?`<em>${marks.join(" · ")}</em>`:""),j<5?fix(r.raw[j]):"—",j<5?fix(r.fit[j],4):"—",sign(v[2],1),sign(v[3],1),rank(v),fix(v[6],4)+`<i class="${high?"high":""}" style="width:${v[6]*100}%"></i>`];
   return `<button class="choice${j===selected?" selected":""}" aria-pressed="${j===selected}" data-j="${j}">${items.map((it,i)=>`<span data-caption="${heads[i]}" class="${i===1&&j===r.sel.v9e||i===2&&j===r.sel.Fusion||i===6&&high?"peak":i===5?mark(v[4]):""}">${it}</span>`).join("")}</button>`;
  });
  $("table").innerHTML=headsHTML+lines.join("");
  const moves=["·","→","↗","↑","↖","←","↙","↓","↘"];
  const arrows=[...codes].map((c,i)=>{
   const alive=r.w[0][i*3+2]>0,bt=r.emergency[i]==="1";
   return `<div class="${bt?"bt":""}">${i+1}号 ${alive?bt?"接管":"微控":"出局"}<strong>${alive?moves[Number(c)]:"–"}</strong></div>`;
  }).join("");
  $("detail").innerHTML=`<div class="detailtop"><b>${L[selected]} · 蓝方首步</b><span>${selected===5?"随时可重选":"实际保持 "+seconds(y[1])}</span></div><div class="arrows">${arrows}</div>${seconds(y[5])} 终局，蓝红存活 ${y[7]} / ${y[8]}。${selected===5?"即时规则不进入最佳姿态的计算。":"机会损失 "+fix(optimum-y[6],5)+"。"}`;
 }
 $("table").addEventListener("click",e=>{const t=e.target.closest("button");if(t){selected=Number(t.dataset.j);detail();$("table").querySelector(".selected").focus({preventScroll:true})}});
 $("set").onchange=load;$("reset").onclick=()=>{$("jump").value="";apply(true)};
 filters.forEach(id=>$(id).onchange=()=>apply());
 $("pos").onchange=()=>choose(Number(value("pos"))-1);$("prev").onclick=()=>choose(pos-1);$("next").onclick=()=>choose(pos+1);
 $("find").onclick=()=>find(value("jump").trim());$("jump").onkeydown=e=>{if(e.key==="Enter")$("find").click()};
 $("save").onclick=()=>{
  const obj={history:P[Number(value("set"))].title,case_id:entry.uid,episode:entry.ep,record:entry,
   fields:{q:"blueHP redHP blueAlive redAlive gap pad hpSwing closing",raw:"Qwen Y minus N log probability",fit:"Fusion predicted centered utility",sel:"zero-based action",actions:names,arr:"blueHP redHP gap control",w:"10 x (x,y,hp) then 6 charges",y:"actions elapsedTicks shortScore finalScore result endTick utility blueAlive redAlive",clock:"10 ticks per second"}};
  const blob=new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}),url=URL.createObjectURL(blob),el=document.createElement("a");el.href=url;el.download="decision-"+entry.uid+".json";el.click();setTimeout(()=>URL.revokeObjectURL(url),2500);
 };
 load();
})();
