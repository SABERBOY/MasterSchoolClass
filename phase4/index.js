"use strict";
const homeCounts=DATA.totals;
const tagIndex={assessment:"评估",training:"采样",selection:"选型",branch:"干预",wiring:"接线"};
function cover4(){
 const z=DATA.scene,X=x=>240+16*x,Y=y=>192-16*y;
 const grid=Array.from({length:10},(_,j)=>j<5?`M${80*(j+1)} 0v384`:`M0 ${192+(j-7)*80}h480`);
 const spots=z.sites.map(([x,y],i)=>`<g transform="translate(${X(x)} ${Y(y)})">
  <title>点 ${i+1} · (${x}, ${y})</title>
  <circle r="${DATA.radius*16}" fill="#f1c377" fill-opacity=".16" stroke="#f1c377" stroke-width="1.6"/>
  <circle r="4.6" fill="#ffd493"/><path d="M-13 0h6M7 0h6M0 -13v6M0 7v6" stroke="#ffc969" stroke-width="1.5"/></g>`).join("");
 $("#indexGraphic").insertAdjacentHTML("afterbegin",`<svg viewBox="0 0 480 384" aria-label="前突布局，六个固定防护点的坐标与控制区" role="img">
 <path d="${grid.join(" ")}" fill="none" stroke="#406469" stroke-width=".82"/>
 <circle cx="240" cy="192" r="64" fill="#87ced6" fill-opacity=".08" stroke="#8fc9d0" stroke-width="1.3" stroke-dasharray="5 5"/>
 <path d="M232 192h16M240 184v16" stroke="white" stroke-width="1.5"/>
 <path d="M240 0V384M0 192H480" stroke="#73b5b5" opacity=".58"/>${spots}
 <g fill="#bbd9d5" font-size="13" font-family="Consolas, monospace"><text x="15" y="24">DELTA / 01</text><text x="464" y="365" text-anchor="end">30 × 24</text></g></svg>`)
}
function findings4(){
 const h=homeCounts;
 showKPIs("#scaleIndex",[
  ["受控原跑",n(h.games),"训练、选型、接线与评估分开"],
  ["局内真实生成",n(h.invocations),n(h.requests_with_model)+" 份五问请求"],
  ["受控干预分支",n(h.branches),n(h.opportunities)+" 个共同起点"],
  ["首用违规 E2",n(h.E2),n(h.executed)+" 份实际派发"]]);
 const pooled=DATA.pooled[0];
 const z=[["A","纯状态策略","纯状态的优势有多少来自规则加分？",
  `首批加分的纯状态 S+ 比未加分的融合 F0 多赢 54 局。两边都加分后，S+ 只多赢 10 局，差异不明确。扩大到 ${n(pooled.scenes)} 个开局后，加分相对 S0 平均改善 ${pp(pooled.win_delta)} 点。`,"mechanism"]];
 if(DATA.btest){
   const gain=DATA.btest.filter(r=>r.evidence==="positive"),bad=DATA.btest.filter(r=>r.evidence==="negative");
   const best=DATA.alternatives.filter(r=>r.lo>0);
   const accepted=Object.values(DATA.decision).filter(r=>r.passed);
   z.push(["B","战术情境","何时能确认本次问答有独立收益？",
     `与相同加分设置的状态组比，12 个情境比较中有 ${gain.length} 项明确改善、${bad.length} 项明确下降。固定融合器后，加分组的全程使用和近处防护超过情境均值，和状态代理的差异仍不明确。14 种用法里能确认超过各自最强本地参照的有 ${best.length} 种。`,"tactics"]);
   const delta=DATA.transfer.slice(0,2).map(r=>label(r.label)+" "+pp(r.delta)+" 点").join("，");
   const extra=Object.values(DATA.reading).filter(x=>x.passed).length;
   z.push(["C","跨图迁移","适配保护规则后，换图还能保留收益吗？",
     (accepted.length?accepted.map(v=>label(v.label)).join("、")+"达到本组迁移判据。":"两种适配方法均未达到全部迁移判据。")+
      "相对各自未适配版，三种留出布局等权后为"+delta+"。给模型补充地图信息的两种用法中有 "+extra+" 种通过各自判据。额外 24 种布局只检验本地方法。","maps"])
 }
 $("#threeAnswers").innerHTML=z.map(([idx,kind,title,detail,path])=>`<a class="indexRow" href="${linked(path)}">
  <span><b>${idx}</b>${kind}</span><div><h3>${title}</h3><p>${detail}</p></div><strong aria-hidden="true">→</strong></a>`).join("");
}
function effectsIndex(){
 const f=DATA.factor.map((r,i)=>({...r,title:i===4?"交互 · 两档模型增量之差":contrastName(r)}));
 const s=DATA.pooled.map(r=>({title:r.axis==="all"?"S+ − S0 · 全部":"微策略权重 "+r.value,delta:r.win_delta,lo:r.win_lo,hi:r.win_hi}));
 const all={
  A1:["A1　状态与模型","同一批 64 个开局，双方分别有或没有 0.02 规则加分。交互看的是模型增量随加分改变多少。",f,"13 项检验联合校正。这里列出五个开局级胜率结果。"],
  A11:["A11　加分与权重","合并五个不重叠的开局集合，同一对微策略和初始条件下比较 S+ 与 S0。",s,"按 992 个开局汇总，权重分层只作解释。"]
 };
 if(DATA.btest){
   all.B1=["B1　全程询问","比较全程融合与同一档规则加分的纯状态、直接阈值、无关历史分值。",DATA.bmain,"每种方法 3,456 局。18 项联合校正。"];
   all.when=["B1　按情境询问","只有符合发送条件时才启用融合选择器。没有进入该情境的对局仍计入分母。",DATA.btest,"每种方法 3,456 局。24 项联合校正。"];
   all.mean=["B3　与情境均值比较","同一融合器，五个实时分值与对应情境的五项历史均值比较。",DATA.substitutes.filter(r=>r.ref.startsWith("Mean")),"与代理比较共 28 项联合校正。只用均值仍会根据当前状态改变姿态。"];
   all.proxy=["B3　与状态代理比较","同一融合器，五个实时分值与本地预测的五项分值比较。",DATA.substitutes.filter(r=>r.ref.startsWith("Proxy")),"与均值比较共 28 项联合校正。代理在训练期利用了真实模型信息。"];
   all.C3=["C3　留出地图","前突先合并两档承伤，再与纵深、错位等权。图内只对开局重抽。",DATA.transfer,"10 项留出主比较联合校正。只适用于固定的三种新布局。"];
   all.C5=["C5　独立布局","每种坐标四种资源组合，保留 36 种条件。下图仅汇总 24 种新坐标，不包含原坐标。",DATA.stress.map(r=>({...r,lo:r.cross_lo,hi:r.cross_hi})),"交叉重抽 24 个开局和 24 个布局，重复 20,000 次。区间作描述，不作新的显著性判断。"];
   all.C7=["C7　向模型补充地图信息","对比原文、补充字段和本地读出。第四行检验补充文字的效果是否受固守规则影响。",DATA.visible,"七项联合校正。追加文字也改变了输入长度。"];
   all.C9=["C9　共同起点的选择","对同一时刻的真实分支，只改一次决策。资源融合只补资源信息，读图 F 再补位置。",DATA.combined.map((r,j)=>j===7?{...r,title:"位置增量差　融合 − 本地"}:r),"八项机会效用比较联合校正，与 C8 共享全部实问和分支。",{unit:"效用",digits:4,scale:1}]
 }
 chooseHook("#scopeIndex",Object.entries(all).map(([a,v])=>[a,v[0]]),key=>{
   const [,note,r,detail,opts]=all[key];
   $("#indexReading").textContent=note;$("#plotIndex").innerHTML=dots(r,opts);
   $("#indexUnit").textContent=detail+" 区间跨过零仍可能包含实际有用的正负收益。"
 })
}
function totals4(){
 const v=DATA.ledger,sum=(r,k)=>r.reduce((a,z)=>a+z[k],0);
 let active=[];
 toggleSet("#indexCategories",[["all","全部实验"],...Object.keys(DATA.portions).filter(k=>DATA.portions[k].games).map(k=>[k,k+" 部分"])],k=>{
  active=v.filter(r=>k==="all"||r.stage.startsWith(k)).sort((a,b)=>a.stage.localeCompare(b.stage,"en",{numeric:true}));
  const keys=["games","batches","issued","invocations","branches","replay_games","archived_games"];
  const r=active.map(y=>[y.stage,tagIndex[y.role],...keys.map(t=>n(y[t]))]);
  $("#countIndex").innerHTML=table(["阶段","用途","受控局","批次","提议","局内生成","分支","原答复复跑","存档后重演"],[["合计","",...keys.map(t=>n(sum(active,t)))],...r]);
  const long=["issued","delivered","accepted","executed","E1","E2","continued_bad","tokens","not_used_tokens"];
  $("#overheadIndex").innerHTML=table(["阶段","发出","送达","获准","首用","E1","E2","持续无效","局内词元","未用词元"],[
   ["合计",...long.map(t=>n(sum(active,t)))],...active.filter(x=>x.games>0).map(y=>[y.stage,...long.map(t=>n(y[t]))])]);
 });
 if(homeCounts.native_games){
   const c=homeCounts;
   $("#ledger details").insertAdjacentHTML("beforebegin",`<p class="note">另有原生模式 ${n(c.native_games)} 局和 C6 姿态分支 ${n(c.native_branches)} 条。B4 和 C8 文字干预分别用 ${n(c.b4_generations)} 和 ${n(c.c8_generations)} 次生成。含预热和启动核对的全部生成共 ${n(c.all_recorded_generations)} 次，${n(c.all_recorded_tokens)} 个词元。其中重复输入出现 ${n(c.repeated_bodies)} 次，与首次记录有差异的为 ${n(c.repeated_body_discrepancies)} 次。</p>`)
 }
 $("#exportLedger").onclick=()=>{
   const keys=Object.keys(v[0]),quote=x=>'"'+String(x??"").replaceAll('"','""')+'"';
   const body=[keys,...active.map(r=>keys.map(k=>r[k]))].map(r=>r.map(quote).join(",")).join("\r\n");
   const url=URL.createObjectURL(new Blob(["\ufeff",body,"\r\n"],{type:"text/csv;charset=utf-8"})),a=document.createElement("a");
   a.href=url;a.download="phase4-accounting.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 }
}
cover4();findings4();effectsIndex();totals4();
