"use strict";
const {A,B,C,D,E,F,G,H,I,J,K,L,labels,pads}=window.LAB;
const $=id=>document.getElementById(id),pane=$("pane");
const post={Surround:"围合",Push:"推进",Flank:"侧移",Hold:"固守",Retreat:"后撤",Rule:"即时规则"};
const groups={Legacy:"旧判据 · 接收",Bound:"旧判据 · 首查",Receipt:"仅接收",Full:"接收与首查",Watch:"持续复查",B4:"5 秒轮询",A1:"仅 TTL",A2:"无历史",A3:"无门控",Rule:"同调度规则",Push:"同调度推进",B1:"手工行为树",B2:"固定推进",B3:"原生规则"};
const players={v3:"旧版单次生成",v9e:"分项评分",Rule:"同调度规则",Push:"同调度推进",Flank:"同调度侧移",Hold:"同调度固守"};
const reason={accepted:"通过",ended:"终局未到达",cooldown:"冷却",drift:"漂移",ttl:"超龄",cover:"无有效保护区",target:"目标丢失",path:"路径越界",blocked_cover:"首次复查无区",blocked_drift:"首次复查漂移",blocked_timeout:"首次复查超时",blocked_target:"首次复查无目标",executed:"实际执行",rejected:"接收拒绝",replaced:"被替换",no_member:"无人接手"};
const maps={base:"16 格 · 减伤 45%",p4:"4 格 · 减伤 45%",p16d90:"16 格 · 减伤 10%"};
const opp={Aggressive:"进攻型",Evasive:"回避型",Balanced:"平衡型",Counter:"反制型"};
const sources={startup:"启动规则",proposal:"提议",fallback:"回退规则"};
const escalator=["#306bbb","#b85c26","#007a68","#7656b2","#b33757"];
const num=x=>x==null?"—":x.toLocaleString("en-US"),dec=(x,n=2)=>x==null?"—":(+x).toFixed(n);
const pct=(v,k=1)=>v==null?"—":dec(100*v,k)+"%",pp=v=>v==null?"—":(v>0?"+":"")+dec(v*100,2);
const frac=(n,d)=>d?num(n)+" / "+num(d):"—";
const tm=t=>t>=0&&t!=null?dec(t/10,1)+" s":"—";
const sign=x=>(x>0?"+":"")+dec(x);
const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const txt=(s,b=false)=>`<div class="note ${b?"warn":""}">${s}</div>`;
const pill=(s,b=false)=>`<span class="pill ${b?"warn":""}">${s}</span>`;
const box=s=>`<section class="box stack">${s}</section>`;
const title=(t,u)=>`<div><h2>${t}</h2><p>${u}</p></div>`;
const kpis=rows=>`<div class="kpis">${rows.map(([l,v,c,f])=>`<div class="${f||""}"><p>${l}</p><strong>${v}</strong><p>${c}</p></div>`).join("")}</div>`;
const stats=rows=>`<div class="stats">${rows.map(([s,v,k])=>`<div><small>${s}</small><strong class="${k||""}">${v}</strong></div>`).join("")}</div>`;
const select=(id,name,items,v)=>`<label>${name}<select id="${id}">${items.map(([k,t])=>`<option value="${esc(k)}" ${String(k)===String(v)?"selected":""}>${esc(t)}</option>`).join("")}</select></label>`;
const tabs=(id,items,v)=>`<div class="buttons" id="${id}">${items.map(([k,t])=>`<button type="button" data-key="${k}" aria-pressed="${String(k)===String(v)}" class="${String(k)===String(v)?"active":""}">${t}</button>`).join("")}</div>`;
function bind(id,cb){$(id).querySelectorAll("[data-key]").forEach(b=>b.onclick=()=>{
  $(id).querySelectorAll("button").forEach(t=>{t.classList.toggle("active",t===b);t.setAttribute("aria-pressed",String(t===b))});cb(b.dataset.key)
})}
const table=(head,rows,hl=()=>false)=>`<div class="scroll" tabindex="0"><table><thead><tr>${head.map(h=>`<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.map((r,i)=>`<tr class="${hl(r,i)?"hl":""}">${r.map(x=>`<td>${x??"—"}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
const nums=arr=>arr.map(i=>[i,String(i)]);
let current=0;
function field(f,focus,place=-1){
 const [tick,p,q,control]=f,X=x=>206+x*13,Y=y=>166-y*13;
 const pos=(x,y)=>`translate(${X(x)} ${Y(y)})`;
 const color=i=>i<5?"#79bcff":"#ff9a84", hp=i=>p[3*i+2],sum=a=>a.reduce((s,i)=>s+hp(i),0);
 let marks="",rings="",pawns="";
 for(let i=-4;i<=4;i++)marks+=`<path d="M${X(i*3)} 10V322M11 ${Y(i*3)}H401" stroke="#234553" stroke-width=".8"/>`;
 pads.forEach(([x,y],i)=>{rings+=`<g transform="${pos(x,y)}"><circle r="24.05" fill="${q[i]?"#18534f":"#1b3b47"}" stroke="${q[i]?"#5dc7a4":"#61777e"}" stroke-width="1.2" stroke-dasharray="${q[i]?"none":"3 3"}"/><text y="-28" fill="${q[i]?"#91ead3":"#80959c"}" text-anchor="middle" font-size="12">${q[i]}</text></g>`});
 if(place>=0)rings+=`<circle transform="${pos(...pads[place])}" r="27" stroke="#ffda80" stroke-width="2" stroke-dasharray="4 3" fill="none"/>`;
 for(let i=0;i<10;i++){
   if(!hp(i)&&focus!==i)continue;
   const id=hp(i)?i:"×",x=p[i*3],y=p[i*3+1];
   pawns+=`<g transform="${pos(x,y)}"><title>${i} 号 · HP ${hp(i)} · (${x}, ${y})</title>
   ${focus===i?'<circle r="15" fill="none" stroke="#ffda80" stroke-width="2" stroke-dasharray="3,2"/>':""}
   <circle r="9" fill="${hp(i)?color(i):"#5e4143"}" stroke="#112f3b" stroke-width="1.5"/>
   <text y="3.85" fill="${hp(i)?"#0f2430":"#ffd6c1"}" text-anchor="middle" font-size="12" font-weight="700">${id}</text>
   ${hp(i)?`<path d="M-8 -11h16" stroke="#456674" stroke-width="2.2"/><path d="M-8 -11h${16*hp(i)/100}" stroke="${color(i)}" stroke-width="2.2"/>`:""}</g>`
 }
 return `<div class="bar"><span style="color:#93cafe">蓝队 <b>${dec(sum([0,1,2,3,4]),1)}</b> HP</span><b>${tm(tick)}</b><span style="color:#ffb49f">红队 <b>${dec(sum([5,6,7,8,9]),1)}</b> HP</span></div>
 <svg role="img" aria-label="第 ${tick} tick 的角色与保护区位置" viewBox="0 0 412 332">
 <rect x="11" y="10" width="390" height="312" rx="4" stroke="#45626b" fill="#123341"/>${marks}<path d="M206 10V322M11 166H401" stroke="#47707b" stroke-dasharray="3 5"/>${rings}${pawns}</svg>
 <div class="key"><span>0–4 蓝方</span><span>5–9 红方</span><span>圈上方为剩余格数</span><span>控制分 ${sign(control)}</span></div>`
}
function timeline(item,at=0,id=1,advanced=false){
 const data=item.frames,calls=item.calls,g=item.meta,total=data.length-1;
 let chosen=id;
 $("timeline").innerHTML=`<div class="bar"><h3>${g.scene} · ${opp[g.opponent]}</h3>${pill(g.selector==="Model"?"真实模型":"脚本对照")}</div>
 <div class="field" id="field"></div>
 <div class="timebar"><button type="button" id="prev" aria-label="上一个决策">‹</button><input type="range" id="seek" min="0" max="${total}" value="${at}" aria-label="按半秒拖动决策时刻"><button type="button" id="next" aria-label="下一个决策">›</button></div>
 <div class="bar" id="jumps"></div>
 <p class="muted">显示决策前的实际位置。坐标和 HP 保留两位小数，重合时标记可能遮挡。金色圈为所查请求的原焦点或原位置。</p>`;
 const refresh=()=>{
  const i=+$("seek").value,f=data[i],t=f[0],c=calls[chosen-1],last=i===total,tag=f[5],count=f[8];
  $("prev").disabled=i<=0;$("next").disabled=last;
  $("field").innerHTML=field(f,["Retreat","Hold"].includes(c.tag)?-1:c.focus,c.tag==="Hold"?c.pad:-1);
  $("jumps").innerHTML=[["snap","提出"],["receive","接收"],["opportunity","首次机会"]].map(([key,name])=>`<button class="${t===c[key]?"active":""}" data-jump="${c[key]}" ${c[key]<0?"disabled":""}>${name} ${tm(c[key])}</button>`).join("");
  $("jumps").querySelectorAll("button").forEach(b=>b.onclick=()=>seek(+b.dataset.jump/5));
  const issue=f[2].filter(x=>x>0).length,health=f[1][c.focus*3+2],empty=f[1].filter((v,i)=>i>=17&&i%3===2&&v>0).length;
  const bad=c.tag==="Hold"?!issue:c.tag==="Retreat"?false:!empty;
  const timing=t<c.snap?"尚未提出":t===c.snap?"已提出":c.receive<0||t<c.receive?"等待回包":c.admission!=="accepted"?"拒绝接收":c.activation===t?"首次执行":c.opportunity===t?"复查拦截":c.withdrawn>=0&&t>=c.withdrawn?"已撤回":c.activation<0&&t>=c.closed?(reason[c.resolution]||c.resolution):last?"终局":f[7]===chosen?(count?"继续执行":"安全树接管"):"控制权已转移";
  const caption=last?"终局已结算，不再产生新动作。":!count?"此时无成员调用 PPO。标签可以已经改变，本步仍由安全树接管。":f[7]===chosen&&bad?"此时已有成员调用 PPO，但指令需要的条件已经消失。":t===c.opportunity&&c.activation<0?"首次可执行时检查未通过，本步改用当前规则。":(health===0&&c.tag!=="Hold"&&c.tag!=="Retreat"&&empty)?"原焦点已消失。PPO 只接收姿态，可对当前存活成员重新选点。":c.tag==="Hold"&&!issue?"所有保护区均已耗尽，固守缺少有效位置。":"姿态是队伍的控制输入。只有带请求编号且有成员进入 PPO，才算这条提议实际执行。";
  const label=last?"终局":count?post[tag]+" · "+tag:"未调用 PPO";
  $("ticket").innerHTML=`<div class="bar"><h3>请求 #${c.id} · ${post[c.tag]}</h3>${pill(timing,t===c.opportunity&&c.activation<0||t===c.activation&&bad)}</div>
   ${stats([["当前实际姿态",label],["进入 PPO 的成员",last?"—":count+" 人"],["原焦点 "+c.focus+" 号 HP",dec(health)],["有效保护区",issue+" / 6"]])}
   ${txt(caption,!last&&!!count&&t>=c.snap&&bad)}
   <div class="detail"><span>本步来源</span><b>${last?"—":sources[f[6]]+(f[7]?" #"+f[7]:"")}</b>
    <span>本步动作 / 紧急标记</span><code>${last?"—":f[10]+" / "+f[9]}</code>
    <span>这条请求最终如何接收</span><b>${reason[c.admission]||c.admission}</b>
    <span>最终首次结果</span><b>${reason[c.resolution]||c.resolution} ${tm(c.activation)}</b>
    <span>撤回时刻</span><b>${tm(c.withdrawn)}</b></div>
    ${c.ratings?`<details><summary>真实五项评分 · ${num(c.tokens)} 词元 · ${dec(c.ms)} ms</summary>${plot(c.ratings,c.tag)}</details>`:""}
    <details><summary>逐人位置与状态</summary>${table(["成员","横坐标","纵坐标","HP","抢占"],Array.from({length:10},(_,j)=>[j,...f[1].slice(3*j,3*j+3).map(v=>dec(v)),!last&&j<5&&f[1][j*3+2]>0?f[9][j]==="1"?"是":"否":"—"]))}</details>
    <div class="hr"></div><div class="muted">实际轨迹摘要 <code>${f[4]}</code><br><code>${g.episode}</code></div>`;
    if(advanced)$("nowcall").textContent="当前查看 #"+c.id+"，时刻 "+tm(t)
 };
 function seek(t){$("seek").value=Math.min(total,Math.max(0,t));refresh()}
 $("seek").oninput=refresh;$("prev").onclick=()=>seek(+$("seek").value-1);$("next").onclick=()=>seek(+$("seek").value+1);
 if(advanced){
  $("calllist").innerHTML=table(["请求","姿态","提出","到达","接收","首次结果","激活","E2","撤回"],calls.map(c=>[`<button data-id="${c.id}">#${c.id} ↗</button>`,post[c.tag],tm(c.snap),tm(c.receive),reason[c.admission]||c.admission,reason[c.resolution]||c.resolution,tm(c.activation),c.activation<0?"—":(data[c.activation/5][11]?"失效":"有效"),tm(c.withdrawn)]));
  $("calllist").querySelectorAll("button").forEach(b=>b.onclick=()=>{chosen=+b.dataset.id;seek(calls[chosen-1].snap/5);$("timeline").scrollIntoView({block:"start"})})
 }
 seek(at)
}

const timepanes=`<div class="row asym">${box('<div id="timeline" class="timeline"></div>')}${box('<div class="stack" id="ticket"></div>')}</div>`;
function aPage(){
 const prior=A.prior["Qwen-v3"];
 const bot={early:"到达前耗尽",during:"等待中耗尽",intact:"未耗尽"};
 pane.innerHTML=title("A　失效发生在接收前，还是执行前？","旧档按同一批实际执行重算。下方三种情形来自脚本对照。切换判据可比较同一初态。")
 +kpis([["旧模型实际执行",num(prior.executed)+" 次",num(prior.issued)+" 条请求"],["E1 · 原对象或路径",frac(prior.E1,prior.executed),"原始绑定条件变化","caution"],
 ["E2 · 当前执行前提",frac(prior.E2,prior.executed),"可重新选择当前目标","good"],["等待中耗尽", "9 / 64","专设 1v1 交接场景"]])
 +(K?`<div class="line"><strong>从真实对局开始</strong><a href="#kloss">同一条固守何时该撤回</a><a href="#K">独立场景的门控与胜率</a>${L?'<a href="#L">固定局面重问模型</a>':""}</div>`:"")
 +box(`<div class="bar">${tabs("example",[["last","最后一格用完"],["spare","还有备用区"],["old","原焦点消失"]],"last")}<div class="line" id="filters"></div></div><p id="caseNote"></p>`)
 +timepanes
 +box(`<div class="bar"><h3>让脚本只在有保护区时提出固守</h3>${select("stress","资源条件",[["base","六区各 16 格"],["p4","六区各 4 格"],["thin","两区各 1 格"]],"p4")}</div>
 <p>每行各 2,304 局。提议时均满足前提，E2 只计首次执行。持续失效按有资格继续调用的决策步统计。</p><div id="auditA"></div>`)
 +txt("E1 追踪原对象、原保护区和未投影的原路径。E2 追踪当前姿态对存活成员和有效保护区的最低要求。可执行性不能说明决策收益，且此处的无障碍场地允许重新选点。")
 +box('<h3>真实模型会遇到同样的问题吗？</h3><p>试着核对一局 5 对 5 的真实请求。12 秒时模型看到最后一个有效保护区，半秒后这个区已经耗尽。</p><div class="line"><a href="#stale">看无门控如何执行</a><a href="#stopped">看持续复查如何拦截</a><a href="#withdraw">另看激活后的撤回</a></div>');
 let which="last",arm="Receipt",scene=1004305;
 function render(){
  const old=which==="old",name=old?"base":which==="last"?"sameLast":"sameSpare";
  const item=old?A.base[`s97_1000000_3_base_Push_${arm}_5`]:A.alt[`s17_${scene}_1_${name}_Hold_${arm}_5`];
  timeline(item,old?26:2,old?5:1);
  const moment=A.options.find(x=>x.scene===scene).loss;
  $("caseNote").textContent=old?"旧反例 #5 在 12.5 秒已接收，到 13 秒才有两名成员进入 PPO。试着切到旧判据首查，观察同一请求会怎样处理。":
    `原保护区${bot[moment]}。${which==="spare"?"另一侧另有一格可用。":"其余五区均无余量。"}0 秒提出，0.5 秒到达，1 秒首次有成员可接手。此处为固定残局初始状态，之后由游戏自行推进。`
 }
 function filter(){
  $("filters").innerHTML=(which!=="old"?select("xscene","场景",A.options.map(x=>[x.scene,x.scene+" · "+bot[x.loss]]),scene):"")
   +select("xarm","判据",["Legacy","Bound","Receipt","Full","Watch","A1","A3"].map(k=>[k,groups[k]]),arm);
  if($("xscene"))$("xscene").onchange=e=>{scene=+e.target.value;render()};
  $("xarm").onchange=e=>{arm=e.target.value;render()};render()
 }
 bind("example",k=>{which=k;arm=k==="old"?"Legacy":k==="last"?"Receipt":"Full";filter()});filter();
 function stress(){
  let g=A.batches.filter(r=>r.profile===$("stress").value);
  $("auditA").innerHTML=table(["判据","E2 / 首次执行","持续失效 / 继续执行","撤回数","回退占比","零执行局","胜局"],g.map(r=>[groups[r.arm],frac(r.E2,r.executed),frac(r.continued_bad,r.continued_total),num(r.withdrawn),pct(r.fallback_fraction,2),r.zero,num(r.wins)]),(r,i)=>g[i].arm==="Watch")
 }
 $("stress").onchange=stress;stress()
}
function plot(scores,tag){
 let max=Math.max(...scores.map(x=>Math.abs(x[2])),.001);
 return `<div class="graph score">${scores.map(([k,b,x])=>`<div class="hrow ${k===tag?"choice":""}"><span>${post[k]} · ${b}</span><div class="track"><div class="fill" style="left:${50+Math.min(0,x)/max*50}%;width:${Math.abs(x)/max*50}%;background:${x<0?"#bf7443":"#007a68"}"></div></div><b>${sign(x)}${k===tag?" ✓":""}</b></div>`).join("")}</div>`
}
function bPage(){
 let mode="executed",show=0,history=0;
 const selected=B.loop.find(x=>x.method==="v9e"),old=B.loop.find(x=>x.method==="v3");
 pane.innerHTML=title("B　选择变多了，动作也会跟着变吗？","先看真实闭环中的四组控制器，再逐条检查独立验证快照。快照分支与闭环比赛分开计数。")
 +kpis([["旧版执行最多的标签",pct(old.executed_dominant),"推进 · "+frac(old.executed_Push,old.executed),"caution"],
 ["评分版执行最多的标签",pct(selected.executed_dominant),"固守 · "+frac(selected.executed_Hold,selected.executed),"good"],
 ["反序后相同",frac(B.validation.selected.reverse_same,64),"改写措辞后 "+frac(B.validation.wording_same,64)],["中位推理时长",dec(selected.p50_ms,1)+" ms","旧版 "+dec(old.p50_ms,1)+" ms"]])
 +box(`<div class="bar"><h3>原图闭环 · 各 144 局</h3>${tabs("stage",[["proposed","提出"],["accepted","接收通过"],["executed","实际执行"]],mode)}</div>
 <div class="row"><div id="v3" class="stack"></div><div id="v9e" class="stack"></div></div><div id="btable"></div>
 <p class="muted">同一请求只计一次首次执行。五项评分每次将五个独立的 Y/N 判断交给同一个模型，选最高对数概率差。脚本走相同触发、延迟与回退。</p>`)
 +box(`<div class="bar"><h3>回到 64 个独立快照</h3>${tabs("history",[["0","含历史"],["1","去历史"]],"0")}</div>
 <div class="bar"><div class="line">${select("snap","快照",B.details.map((r,i)=>[i,"#"+(i+1)+" · "+r.scene+" · "+tm(r.tick)]),0)}<button id="prevB" aria-label="前一快照">‹</button><button id="nextB" aria-label="后一快照">›</button></div><div class="line"><button id="none">找五项全否</button><button id="different">找历史改变</button><button id="wording">找措辞改变</button></div></div>`)
 +`<div class="row"><section id="score" class="box stack"></section><section id="branch" class="box stack"></section></div>`
 +txt("评分本身没有校准成胜率，全部为 N 时也会选相对最高者。2.5 秒局部分数只用于事后核对，没有提供给模型。快照中历史改变了 2/64 条选择，不能据此认定记忆已经带来稳定增益。",true);
 function redraw(){
   for(const row of [old,selected]){
    const total=row[mode==="proposed"?"issued":mode];
    $(row.method).innerHTML=`<h4>${players[row.method]} · ${num(total)} 条</h4><div class="graph">${labels.map((tag,i)=>{let n=row[mode+"_"+tag];return `<div class="hrow"><span>${post[tag]}</span><div class="track"><div class="fill" style="left:0;width:${100*n/total}%;background:${escalator[i]}"></div></div><b>${n} · ${pct(n/total)}</b></div>`}).join("")}</div>`
   }
   $("btable").innerHTML=table(["控制器","提出","接收通过","执行","本列最高份额","零执行局","胜局","词元 / 局","中位 ms"],B.loop.map(r=>[players[r.method],r.issued,r.accepted,r.executed,pct(r[mode+"_dominant"]),r.zero,r.wins,num(Math.round(r.tokens_per_game)),dec(r.p50_ms)]),(r,i)=>B.loop[i].method==="v9e")
 }
 function sample(i){
   show=i;$("snap").value=i;$("prevB").disabled=!i;$("nextB").disabled=i===63;
   const d=B.details[i],s=d.answers[history],q=s.query;
   const negative=s.scores.every(x=>x[1]==="N");
   $("score").innerHTML=`<div class="bar"><h3>${opp[d.opponent]} · ${tm(d.tick)}</h3>${pill(negative?"五项全否":"选出"+post[s.tag],negative)}</div>
    ${stats([["蓝方 / 红方 HP",q.blue_hp+" / "+q.red_hp],["间距 / 保护区距离",dec(q.distance,1)+" / "+dec(q.pad_distance,1)]])}
    <p class="muted">左侧为负，右侧为正。勾选项的 log P(Y) − log P(N) 最高。</p>
    ${plot(s.scores,s.tag)}<p>共 ${s.tokens} 词元，耗时 ${dec(s.ms)} ms。旧版有历史选择 <b>${post[d.old_tag]}</b>。</p>
    <details><summary>模型实际收到的文字</summary><pre>${esc(s.observation)}</pre>${B.questions.map((q,i)=>`<details><summary>${post[labels[i]]} 的独立问题</summary><pre>${esc(q)}</pre></details>`).join("")}</details>`;
   $("branch").innerHTML=`<h3>同一起点的 6 条 Unity 轨迹</h3><p>蓝红生命差加控制分，数值越高对蓝方越有利。共 ${d.eligible} 个成员在首步进入 PPO。</p>
   ${table(["分支","首步编码","时长","终点分数"],d.branches.map(x=>[post[x.tag],`<code>${x.actions}</code>`,tm(x.elapsed),sign(x.score)]),(r,j)=>d.branches[j].tag===s.tag)}
   <div class="muted">即时规则每半秒重选，五个固定姿态保持到窗口结束或提前终局。编码依成员槽位排列。</div>
   ${stats([["移除历史",post[d.no_history_tag]],["调整措辞",post[d.wording]],["查询顺序反转",post[d.reversed_tag]],["原文重复",post[d.repeat]]])}`
 }
 bind("stage",k=>{mode=k;redraw()});redraw();
 bind("history",k=>{history=+k;sample(show)});sample(0);
 $("snap").onchange=e=>sample(+e.target.value);$("prevB").onclick=()=>sample(show-1);$("nextB").onclick=()=>sample(show+1);
 function find(test){
   for(let n=1;n<=64;n++){const i=(show+n)%64;if(test(B.details[i]))return sample(i)}
 }
 $("none").onclick=()=>find(x=>x.answers[history].scores.every(s=>s[1]==="N"));
 $("different").onclick=()=>find(x=>x.selected_tag!==x.no_history_tag);
 $("wording").onclick=()=>find(x=>x.selected_tag!==x.wording);
 if(I)promptPanel()
 if(L)precisionPanel()
}

function cPage(){
 let config="p16d90",cohort="confirmation";
 const get=(z,m)=>C.confirmation.methods.find(x=>x.profile===z&&x.method===m);
 const old=get("base","B3"),weak=get("p16d90","B3"),delta=C.confirmation.versus_original.find(x=>x.profile==="p16d90"&&x.method==="B3");
 const fail={overall:"总体胜率",styles:"分对手胜率",actors:"分权重胜率",alignment:"姿态检查",exposure:"保护命中",switch:"对手切换"};
 pane.innerHTML=title("C　规则组为何接近满分？","用九种对称设置筛查，冻结候选后另取 64 个场景配对验证。此处没有使用任何模型胜负选地图。")
 +kpis([["原图 · 验证",pct(old.rate,2),frac(old.wins,old.n)+" 胜","caution"],["减伤 10% · 验证",pct(weak.rate,2),frac(weak.wins,weak.n)+" 胜","good"],["配对差 / 百分点",pp(delta.win_delta),"区间 "+pp(delta.win_lo)+" 至 "+pp(delta.win_hi)],["新设置姿态检查","30 / 30","3 权重 × 2 时点 × 5 姿态"]])
 +`<div class="row">${box(`<div class="bar"><h3>原生规则 B3 · 开发筛查</h3>${pill("每格 768 局")}</div><div class="matrix" id="matrix"></div>
 <p class="muted">点击单元格查看筛查结果。每区可用格数自上而下递减，每次命中的减伤幅度从左到右降低。绿色为通过全部条件的配置。</p>
 <div class="hr"></div><p>优先减少改动因素，再保留较大容量。最后选中 16 格、10% 减伤，双方保持同一规则。</p>`)}
 ${box(`<div class="bar"><h3>当前配置</h3>${tabs("cohort",[["screen","开发筛查"],["confirmation","独立验证"]],cohort)}</div><div class="stack" id="thresholds"></div>`)}</div>
 <div class="row"><section id="bench" class="box stack"></section><section id="middle" class="box stack"></section></div>`
 +txt("环境配对应使用这里的同场景验证。整合页在不同地图上使用了不同的场景号，跨地图的模型胜率不能直接相减。规则组离开满分区后，固定推进和固定侧移仍是重要对照。");
 function draw(){
  const rows=C[cohort],r=rows.eligibility.find(x=>x.profile===config),matrix=C.screen.eligibility;
  const unit=rows.methods.filter(x=>x.profile===config),u=unit.find(x=>x.method==="B3");
  $("cohort").lastElementChild.disabled=!["base","p16d90"].includes(config);
  $("cohort").querySelectorAll("button").forEach(b=>{b.classList.toggle("active",b.dataset.key===cohort);b.setAttribute("aria-pressed",String(b.dataset.key===cohort))});
  $("matrix").innerHTML=`<span>格数</span><span>减伤 45%</span><span>减伤 25%</span><span>减伤 10%</span>`+[16,8,4].map(m=>`<span>${m} 格</span>`+[55,75,90].map(x=>{
    const a=matrix.find(v=>v.capacity===m&&v.damage_pct===x);
    return `<button class="${a.eligible?"ok":a.rate>.85?"high":""} ${a.profile===config?"selected":""}" aria-pressed="${a.profile===config}" aria-label="${m} 格，减伤 ${100-x}%，胜率 ${pct(a.rate,2)}" data-map="${a.profile}"><b>${pct(a.rate,1)}</b><small>${a.eligible?"全部通过":a.passes<30?a.passes+"/30 姿态":"胜率过高"}</small></button>`
  }).join("")).join("");
  $("matrix").querySelectorAll("button").forEach(b=>b.onclick=()=>{config=b.dataset.map;cohort="screen";draw()});
  const label=cohort==="screen"?"开发":"验证",s=`${r.capacity} 格，减伤 ${100-r.damage_pct}%`;
  $("thresholds").innerHTML=`<div class="bar"><h4>${s} · ${label}段</h4>${pill(r.eligible?"通过":"未通过",!r.eligible)}</div>
    ${stats([["胜局 / 对局",frac(u.wins,u.n)],["实际胜率",pct(u.rate,2)],["平局 / 负局",u.draws+" / "+(u.n-u.wins-u.draws)],["固守最小优势",dec(r.min_cover,3),r.min_cover<.2?"caution":"good"]])}
    <p>总体胜率要求 55% 至 85%，且各对手、权重和换挡率均需达标。固守的保护占比至少比推进高 0.20。</p>
    ${r.eligible?txt("所有条件均通过。三权重各自的胜率为 "+[17,43,97].map(k=>pct(r["seed"+k])).join("、")+"。"):txt("未通过的项目包括"+r.failures.split("|").map(x=>fail[x]).join("、")+"。"+(!["base","p16d90"].includes(config)?"这个配置没有进入独立验证。":""),true)}
    <details><summary>逐对手和权重</summary>${table(["对手","胜率","换挡局 / 总局"],rows.profile_method_opponent.filter(y=>y.method==="B3"&&y.profile===config).map(y=>[opp[y.opponent],pct(y.rate,2),frac(y.switched,y.n)]))}<p>权重 17、43、97 依次为 ${[17,43,97].map(k=>pct(r["seed"+k],2)).join("、")}。</p></details>`;
  $("bench").innerHTML=`<h3>${label}段 · 各控制器</h3><p class="muted">${s}。B1 每个场景和对手只运行一次。胜率分母含平局。</p>
    ${table(["控制器","胜 / 总局","胜率","蓝 / 红受保护命中¹"],unit.map(y=>[groups[y.method]||("固定"+post[y.method]),frac(y.wins,y.n),pct(y.rate,2),dec(y.blue_hits,1)+" / "+dec(y.red_hits,1)]),(r,i)=>unit[i].method==="B3")}
    <p class="muted">¹ 每局平均次数。蓝红受到同样的减伤比例，实际利用频次仍有差别。</p>`;
  const rowsMid=rows.middle.filter(x=>x.profile===config);
  const names={Surround:"围合角分散",Push:"推进进展",Flank:"侧向位移",Hold:"固守保护占比",Retreat:"后撤间距"};
  $("middle").innerHTML=`<div class="bar"><h3>${label}段 · 五姿态仍然可辨吗？</h3>${pill(r.passes+" / 30",r.passes<30)}</div>
    <p>从同一时刻的同一起点分叉，分别保持 2.5 秒。显示各时点三权重中最小的平均差。</p>
    ${table(["指标","4 秒","8 秒","门槛"],labels.map(z=>[names[z],...[40,80].map(t=>{
       const a=rowsMid.filter(y=>y.z===z&&y.origin===t),m=Math.min(...a.map(y=>y.effect));
       return `<b class="${m>=a[0].threshold?"good":"caution"}">${dec(m,3)}</b>`}),"≥ "+dec(rowsMid.find(y=>y.z===z).threshold,2)]))}
    <p class="muted">围合、侧移和固守均相对推进。推进与后撤均相对固守。每个权重和时点的每个指标都需独立达标。</p>`
 }
 bind("cohort",v=>{cohort=v;draw()});draw()
}

function render(){
 const part=location.hash.slice(1);
 const stage=part==="kloss"?"K":["I","L"].includes(part)?"B":part==="J"?"G":part==="reask"?"E":["stale","stopped","withdraw","handoff"].includes(part)?"D":["spent","continued","revoked"].includes(part)?"H":["A","B","C","D","E","F","G","H","K"].includes(part)?part:"A";
 current++;
 document.querySelectorAll("nav a").forEach(a=>{
  if(a.hash==="#"+stage)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current")
 });
 if(!window.LAB[stage]){pane.innerHTML=txt("采集检查中");return}
 ({A:aPage,B:bPage,C:cPage,D:dPage,E:ePage,F:fPage,G:gPage,H:hPage,K:kPage})[stage]();
}
window.addEventListener("hashchange",()=>{render();if(!["#I","#J","#L","#kloss"].includes(location.hash))window.scrollTo(0,0)});
const mapNames={base:"原图",p4:"低容量诊断",p16d90:"入选环境"};
window.LAB_TRACE=window.LAB_TRACE||{};
const cache=new Map();
async function archiveTrace(index){
 if(!cache.has(index)){
  const loading=(async()=>{
   if(!window.LAB_TRACE[index])await new Promise((res,rej)=>{
    const s=document.createElement("script");s.src="traces/block"+index+".js";s.onload=res;s.onerror=()=>rej(Error("缺少轨迹文件 "+index));document.head.append(s)
   });
   const binary=Uint8Array.from(atob(window.LAB_TRACE[index]),c=>c.charCodeAt(0));
   if(!("DecompressionStream" in window))throw Error("请使用支持本地 gzip 的新版 Chrome 或 Edge");
   const bytes=new Blob([binary]).stream().pipeThrough(new DecompressionStream("gzip"));
   return JSON.parse(await new Response(bytes).text())
  })();
  cache.set(index,loading);
  if(cache.size>3)cache.delete(cache.keys().next().value);
 }
 return await cache.get(index)
}
async function verifyReader(){
 let count=0;
 for(let i=1;i<=(H?42:18);i++){
   const block=await archiveTrace(i);
   for(const [ep,idx,map,lag,o,seed,scene,arm,result,ticks] of (i>18?H:D).catalog.filter(x=>x[1]===i)){
    const u=block[ep],g=u.meta;
    if(u.frames.length!==ticks/5+1||u.calls.length!==g.issued||u.frames.at(-1)[4]!==g.digest||
     g.profile!==map||g.lag!==lag||g.opponent!==o||g.seed!==seed||g.scene!==scene||g.result!==result||
     (g.selector==="Model"?g.arm:g.selector)!==arm)throw Error(ep);
    count++
   }
 }
 if(F)for(let i=43;i<=66;i++){
  const block=await archiveTrace(i);
  if(block.length!==96)throw Error("交叉实验索引不完整");
  for(const [idx,position,p,lag,o,seed,scene,wins,diff] of F.catalog.filter(r=>r[0]===i)){
   const pack=block[position];
   if(pack.length!==6)throw Error("对照不齐全");
   for(const [j,u] of pack.entries()){
    const g=u.meta;
    if(u.frames.length!==g.ticks/5+1||u.calls.length!==g.issued||u.frames.at(-1)[4]!==g.digest||
       g.profile!==p||g.lag!==lag||g.opponent!==o||g.seed!==seed||g.scene!==scene||g.result!==wins[j]||
       g.arm!=="Watch"||(j<2?"Model":F.order[j])!==g.selector)throw Error(g.episode);
    if(j>0){
      const a=pack[0].frames,b=u.frames;
      function first(value,start=0){
        for(let k=0;k<Math.max(a.length,b.length)-1;k++){
          if(k+1>=a.length||k+1>=b.length||value(a[k+start])!==value(b[k+start]))return (k+start)*5
        }
        return -1
      }
      const v=[first(f=>f[8]?f[5]:null),first(f=>f[10]),first(f=>f[4],1)];
      if(v.some((t,k)=>diff[j-1][k]!==t))throw Error("配对时间不一致 "+g.episode)
    }
    count++
   }
  }
 }
 if(K)for(let idx=67;idx<=90;idx++){
   const block=await archiveTrace(idx),catalog=K.catalog.filter(c=>c[0]===idx);
   if(block.length!==144||catalog.length!==144)throw Error("验证集缺少配对");
   for(const [,pos,p,lag,o,s,scene,wins,diffs,marks] of catalog){
     const group=block[pos],order=K.orders[p],comparisons=K.contrasts[p];
     if(order.length!==group.length||diffs.length!==comparisons.length)throw Error("验证组不全");
     for(const [j,u] of group.entries()){
       const g=u.meta,k=order[j],sc=["Rule","Push","Flank","Hold"].includes(k),arm=(sc||k==="v3")?"Watch":k;
       if(g.profile!==p||g.seed!==s||g.opponent!==o||g.scene!==scene||g.lag!==lag||g.arm!==arm||
         g.result!==wins[j]||g.selector!==(sc?k:"Model")||g.digest!==u.frames.at(-1)[4]||
         u.frames.length!==1+g.ticks/5||u.calls.length!==g.issued||
           u.calls.some(c=>((c.ratings?.length||0)!==(sc||k==="v3"?0:5))))throw Error("K 轨迹 "+g.episode);
         const points=[];
         for(const c of u.calls.filter(v=>v.activation>=0)){
           if(c.withdrawn>=0)points.push([3,c.withdrawn,c.id]);
           for(const f of u.frames.slice(c.activation/5,-1)){
             if(c.id!==f[7]||!f[8]||!f[11])continue;
             points.push([f[0]===c.activation?Number(!!c.at_issue):2,f[0],c.id])
           }
         }
         if(u.calls.every(c=>c.activation<0))points.push([4,0,0]);
         if(JSON.stringify(points.sort())!==JSON.stringify(marks[j].slice().sort()))throw Error("K 事件索引 "+g.episode);
       count++
     }
     for(const [i,[x,y]] of comparisons.entries()){
       const a=group[order.indexOf(x)].frames,b=group[order.indexOf(y)].frames;
       const diff=(f,z=0)=>{
        for(let j=z;j<Math.max(a.length,b.length)-1+z;j++){
         if(j>=Math.min(a.length,b.length)-1+z||f(a[j])!==f(b[j]))return j*5
        }
        return -1
       };
       const v=[diff(f=>f[8]?f[5]:null),diff(f=>f[10]),diff(f=>f[4],1)];
       if(v.some((t,k)=>t!==diffs[i][k])||(v[1]>=0&&a[v[1]/5][4]!==b[v[1]/5][4]))throw Error("K 配对复算失败 "+scene)
     }
   }
 }
 return count
}
function dPage(){
 const which=[["Watch","持续复查"],["A1","仅 TTL"],["A3","无门控"],["A2","无历史"],["B4","5 秒轮询"],["Rule","同调度规则"],["Push","同调度推进"]];
 const titleMap=Object.keys(maps).map(k=>[k,mapNames[k]+" · "+maps[k]]);
 const modelKey=x=>x.method==="v9e"?x.arm:x.method;
 const t=D.totals;
 pane.innerHTML=title("D　整合对照 · 逐局核对","同一组内按场景、权重、对手和模拟延迟配对。原图与低容量各有 2 个场景，入选环境有另外 8 个场景。")
 +kpis([["真实模型",num(t.live)+" 局",num(t.actual_requests)+" 次队伍请求"],["同调度脚本",num(t.scripts)+" 局","规则与固定推进"],["原生对照",num(t.native)+" 局","B1、B2、B3 不注入延迟"],["相同记录复跑",num(t.episode_replays)+" 局","重复不计入样本","good"]])
 +box(`<div class="bar">${select("dmap","环境",titleMap,"p16d90")}${select("dlag","模拟延迟",[[5,"0.5 秒"],[15,"1.5 秒"],[30,"3.0 秒"]],15)}${select("dopp","对手",[["all","全部"],...Object.entries(opp)],"all")}</div>
 <div id="dtable"></div><p class="muted">表中失效为实际首次执行时 E2。没有执行时显示横线。覆盖率以有成员调用 PPO 的决策为分母，回退占比以全部决策为分母。点击组名可查看分解和逐局回放。</p>
 <div id="dpaired"></div>`)
 +box(`<div class="bar"><h3>从提出到执行</h3>${select("darm","控制器",which,"Watch")}</div><div class="stack" id="dmetrics"></div>`)
 +box(`<div class="bar"><h3 id="liveexample">按原始记录逐步回放</h3><span id="nowcall" class="muted"></span></div>
 <div class="line"><button id="stale">真实失效 #4</button><button id="stopped">同一时刻拦截 #4</button><button id="withdraw">激活后撤回 #2</button><button id="handoff">区内交还 #4</button><a href="#reask">看失效例的六个分支</a></div>
 <div id="caseD"></div><div id="pick" class="line"></div>`)
 +timepanes
 +box('<h3>整局请求记录</h3><p class="muted">点击请求跳至提出时刻。首次机会指通过接收后，首次有成员可以进入 PPO 的时刻。未执行时 E2 留空。</p><div id="calllist"></div>')
 +txt("这里的模拟交付延迟由预设 tick 决定。推理时间是本机实测，AI 区段只计主线程决策，不含区段之间的等待。两场景或八场景的观察未覆盖封存测试。",true);
 let subset,sel,lag,profile,op,arm,inc,items,selectedGame,jump,serial=0;
 const match=r=>r.profile===profile&&r.lag===lag&&(op==="all"||r.opponent===op);
 const ord=r=>which.findIndex(([a])=>a===modelKey(r));
 function summary(){
  profile=$("dmap").value;lag=+$("dlag").value;op=$("dopp").value;arm=$("darm").value;
  subset=D[op==="all"?"profile_method_arm_lag":"profile_method_arm_opponent_lag"].filter(match).sort((x,y)=>ord(x)-ord(y));
  $("dtable").innerHTML=table(["组别","胜 / 总局","胜率","提出","执行","失效 / 执行","覆盖率","回退占比","词元 / 局"],subset.map(r=>{
   const id=modelKey(r);return [`<button data-arm="${id}">${groups[id]}</button>`,frac(r.wins,r.games),pct(r.win_fraction),r.issued,r.executed,frac(r.E2,r.executed),pct(r.step_coverage),pct(r.fallback_fraction),num(Math.round(r.tokens_per_game))]
  }),(x,i)=>modelKey(subset[i])===arm);
  $("dtable").querySelectorAll("button").forEach(b=>b.onclick=()=>{$("darm").value=b.dataset.arm;summary()});
  const rows=D.paired.filter(r=>r.profile===profile&&r.lag===lag);
  const native=D.paired_native.filter(r=>r.profile===profile&&r.lag===lag);
  $("dpaired").innerHTML=op!=="all"?txt("当前只看一种对手。切换到全部对手可查看同一地图与延迟下完整配对差。"):
   `<details><summary>完整组与各对照的配对胜负 · 以场景为单位重抽</summary>
    ${table(["对照","仅完整组胜","仅对照胜","差值 / 百分点","描述区间","对照独立对局"],[...rows,...native].map(r=>[groups[r.y.startsWith("v9e_")?r.y.split("_")[1]:r.y.split("_")[0]],r.x_only,r.y_only,pp(r.win_delta),pp(r.win_lo)+" 至 "+pp(r.win_hi),r.y_distinct||r.n]))}
    <p class="muted">比较方向为完整组减去对照。B1 的同一局作为三个权重的共同参照，差值按配对计，独立对局按唯一记录计。B1–B3 跨时延重复引用，分母不能累加。场景仅 ${rows[0].scenes} 个，区间只描述该样本。</p></details>`;
  sel=subset.find(r=>modelKey(r)===arm);
  inc=D[op==="all"?"incidence_lag":"incidence_lag_opponent"].filter(match).find(r=>modelKey(r)===arm);
  const r=sel,q=inc;
  $("dmetrics").innerHTML=stats([["提出 → 到达 → 接收通过 → 首次执行",[r.issued,r.delivered,r.accepted,r.executed].join(" → ")],["零执行局 / 全部对局",frac(r.zero,r.games),r.zero?"caution":"good"],["E1 / E2 失效数",r.executed?r.E1+" / "+r.E2:"—"],["持续失效 / 继续执行",frac(r.continued_bad,r.continued_total)]])
   +(!r.executed?txt("本层没有指令实际执行。失效率没有分母，比赛的胜负仍保留。",true):"")
   +table(["提出时已无效 / 提出","到达前丢失 / 有效提出且到达","失效执行中提出已坏","到达前丢失后执行","等待中丢失后执行","激活后撤回"],[[frac(q.issue_bad,q.issued),frac(q.receipt_loss,q.available_delivered),q.bad_when_issued_and_executed,q.prior_loss,q.wait_loss,q.withdrawn]])
   +table(["已切换局","响应 / 删失","恢复 / 删失","每局回退时长","AI 区段 P99","推理中位 / P95","五项全否"],[[r.switch_matches,r.switch_matches?r.responses+" / "+q.response_censored:"—",r.switch_matches?r.recoveries+" / "+q.recovery_censored:"—",dec(q.avg_fallback_s)+" s",dec(r.ai_p99,3)+" ms",r.p50_ms?dec(r.p50_ms,1)+" / "+dec(r.p95_ms,1)+" ms":"—",r.invocations?frac(r.all_no,r.issued):"—"]])
   +`<details><summary>每种标签的提出、接受和首次执行次数</summary>${table(["姿态","提出","接收通过","执行"],labels.map(z=>[post[z],r["proposed_"+z],r["accepted_"+z],r["executed_"+z]]))}
    <p>已执行请求中，相邻两条姿态相同 ${q.repeats} 次，改变 ${q.effective_changes} 次。切换后响应以首次实际姿态变化为准，恢复使用两个连续 1 秒窗。</p></details>`;
  const touch=D.contact?.find(a=>a.profile===profile&&a.lag===lag&&a.method===r.method&&a.arm===r.arm);
  if(op==="all"&&touch?.n)$("dmetrics").insertAdjacentHTML("beforeend",`<details id="touchD"><summary>固守有没有带人走进保护区？</summary>
    ${table(["执行固守","执行时有区","执行成员已在区内","有区且均在外","实际跨入","区内交还","未接触即中断","五步未接触"],[[touch.n,touch.valid_n,touch.already,touch.outside,touch.entry,touch.handoff,touch.truncated,touch.full_no_hit]])}
    <p>后四列只分解“有区且均在外”。最多跟踪同一张票据五步。首次接触时区分本步从区外走入和接手时已在区内。终局、换令或撤回可能缩短窗口。<a href="#handoff">走到一次安全树区内交还</a>。</p></details>`);
  if(window.LAB.followup){
    const fit=a=>a.stage==="D"&&a.profile===profile&&a.lag===lag&&a.method===r.method&&a.arm===r.arm;
    const exp=window.LAB.expenses.find(fit);
    const head=window.LAB.openings.find(fit);
    const entry=window.LAB.followup.filter(a=>fit(a)&&(op==="all"||a.opponent===op));
    $("dmetrics").insertAdjacentHTML("beforeend",`<details id="extraD"><summary>首次换挡之后的三秒 · 计入未等到结果的对局</summary>
     ${table(["对手","指标","换挡局 / 总局","事件 / 删失","三秒内实见","极端上界","KM 估计","KM 中位秒"],entry.map(a=>[opp[a.opponent],a.metric==="response"?"响应":"恢复",frac(a.switches,a.matches),a.switches?a.events+" / "+a.censored:"—",pct(a.observed_fraction),pct(a.upper_if_unknown),pct(a.km_by_tau),dec(a.km_median_s,1)]))}
     <p>换挡后仍未观察到事件即终局，记为右删失。上界假定三秒前终局的未知情况都能在三秒内出现事件。Kaplan–Meier 估计依赖删失假设。无换挡或随访不足的估计留空。</p></details>`);
    if(exp.tokens&&op==="all")$("dmetrics").insertAdjacentHTML("beforeend",`<details id="budgetD"><summary>词元总额 ${num(exp.tokens)} · 未执行部分 ${pct(exp.unused_fraction)}</summary>
       ${table(["阶段","提出","执行","漂移拒绝","词元","进入执行的词元"],[["每局首条","first"],["后续","later"]].map(([s,k])=>[s,head[k+"_requests"],head[k+"_executed"],head[k+"_drift"],num(head[k+"_tokens"]),num(head[k+"_applied_tokens"])]))}
       <p>这里按实际的费用分拆开局与后续。把第一条拿掉会改变后续状态，这项统计没有模拟跳过开局的策略。</p>
       ${table(["请求结局","请求数","词元","占全部"],[["executed","进入执行"],["rejected","接收时拒绝"],["ended","终局前未达"],["replaced","由新回复替代"],["no_member","无成员执行"],["blocked","首次复查拦截"]].map(([k,label])=>[label,exp[k+"_count"],num(exp[k+"_tokens"]),pct(exp[k+"_tokens"]/exp.tokens)]))}
       <p>每次队伍请求只计一处，已经激活后又撤回的请求归入进入执行。热身另计。</p></details>`);
  }
  items=D.catalog.filter(([ep,b,p,l,o,s,sc,m])=>p===profile&&l===lag&&(op==="all"||o===op)&&m===arm)
   .sort((a,b)=>a[6]-b[6]||a[5]-b[5]||a[4].localeCompare(b[4]));
  if(items.length!==sel.games)throw Error("样本数量不吻合");
  const prev=selectedGame?items.findIndex(x=>x[6]===selectedGame[6]&&x[5]===selectedGame[5]&&x[4]===selectedGame[4]):0;
  $("pick").innerHTML=select("episode","场景 · 权重 · 对手 · 结局",items.map((x,j)=>[j,[x[6],x[5],opp[x[4]],["负","平","胜"][x[8]+1],tm(x[9])].join(" · ")]),Math.max(prev,0))
      +'<button id="prevD" aria-label="上一局">‹</button><button id="nextD" aria-label="下一局">›</button>';
  $("episode").onchange=()=>one(+$("episode").value);
  $("prevD").onclick=()=>one(+$("episode").value-1);$("nextD").onclick=()=>one(+$("episode").value+1);
  one(Math.max(prev,0))
 }
 async function one(j){
  $("episode").value=j;$("prevD").disabled=j<=0;$("nextD").disabled=j===items.length-1;
  const key=++serial,gen=current,probe=jump;jump=null;
  $("caseD").innerHTML=probe?txt(probe.info,probe.mode==="stale"):"";
  selectedGame=items[j];const [ep,block]=selectedGame;
  $("nowcall").textContent="读取本地轨迹…";$("calllist").replaceChildren();$("ticket").replaceChildren();$("timeline").replaceChildren();
  try{
   const data=await archiveTrace(block);
   if(key===serial&&gen===current){
    const u=data[ep];
    if(probe){
     const c=u.calls[probe.id-1],f=u.frames[probe.at];
     const mismatch=probe.mode==="handoff"?f[4]!=="8bedf85d1f2868e4"||c.activation!==120||f[9]!=="01100"||f[10]!=="16700":
       probe.id===4?f[4]!=="57f27f129a331b01"||c.admission!==(probe.mode==="stale"?"accepted":"cover"):c.withdrawn!==115;
     if(c.tag!=="Hold"||mismatch)throw Error("反例前史不一致")
    }
    timeline(u,probe?.at||0,probe?.id||1,true);
    if(probe)$("liveexample").scrollIntoView({block:"start"})
   }
  }catch(e){if(key===serial&&gen===current)$("nowcall").textContent=e.message}
 }
 for(const id of ["dmap","dlag","dopp","darm"])$(id).onchange=summary;
 function example(mode){
  if(mode==="handoff"){
   $("dmap").value="p16d90";$("dopp").value="Aggressive";$("dlag").value="30";$("darm").value="A3";
   selectedGame=D.catalog.find(r=>r[0]==="s43_1007001_0_p16d90_Model_A3_30");
   jump={mode,at:25,id:4,info:"此例与低容量失效例属于不同场景。退一步看 12.0 秒，第 4 号队员已在保护区，紧急标记末位为 1。12.5 秒末位变 0，他开始接受固守指令并原地不动。13.0 秒首次计为这张票据的接触，期间没有人从区外跨入。"};
   summary();return
  }
  const revoke=mode==="withdraw";
  $("dmap").value="p4";$("dopp").value=revoke?"Counter":"Evasive";$("dlag").value=revoke?"30":"5";$("darm").value=mode==="stale"?"A3":"Watch";
  selectedGame=D.catalog.find(r=>r[2]==="p4"&&r[4]===$("dopp").value&&r[5]===(revoke?43:17)&&r[6]===1003001);
  jump={mode,at:revoke?23:25,id:revoke?2:4,info:revoke?"这是另一个对局。请求 #2 在 6 秒进入 PPO，当时仍有保护区。11.5 秒条件消失，持续复查撤回并回退。":"12.5 秒，两组前史相同，最后一个保护区刚好耗尽。"+(mode==="stale"?"无门控仍执行固守，五人动作 60502。":"因缺少有效区拦截，改为规则侧移，五人动作 22222。")+"两组均获胜。按钮可切换同一时刻。"};
  summary()
 }
 const presets=["stale","stopped","withdraw","handoff"];
 for(const id of presets)$(id).onclick=()=>example(id);
 if(presets.includes(location.hash.slice(1)))example(location.hash.slice(1));else summary()
}

const delays=[[5,"0.5 秒"],[15,"1.5 秒"],[30,"3.0 秒"]];
const goFilters=(prefix,map="p16d90")=>select(prefix+"map","环境",Object.keys(mapNames).filter(x=>prefix!=="f"||x!=="p4").map(k=>[k,mapNames[k]+" · "+maps[k]]),map)+select(prefix+"lag","模拟延迟",delays,15);
function scrollButtons(prefix,fn,n,initial=0){
 const el=$(prefix+"case"),left=$(prefix+"prev"),right=$(prefix+"next");
 function move(nr){
  el.selectedIndex=Math.min(n-1,Math.max(0,nr));left.disabled=el.selectedIndex<=0;right.disabled=el.selectedIndex>=n-1;
  fn(el.selectedIndex)
 }
 el.onchange=()=>move(el.selectedIndex);left.onclick=()=>move(el.selectedIndex-1);right.onclick=()=>move(el.selectedIndex+1);move(initial)
}
function paginate(prefix){
 return `<button id="${prefix}prev" aria-label="上一条">‹</button><button id="${prefix}next" aria-label="下一条">›</button>`
}
function ePage(){
 const {stats:s,coverage,branches}=E.summary,index=new Map(D.catalog.map(x=>[x[0],x]));
 pane.innerHTML=title("E　再问一次，模型会改主意吗？","D 中全部 432 局无门控模型对局。冻结每次真正执行前的状态，再问同一个模型。所有新回答只用于离线比较。")
 +kpis([["实际执行",frac(s.calls,coverage.issued),"每张票据计一次"],["重问改选",frac(s.changed,s.calls),"首步动作改变 "+num(s.action_changed)+" 次"],["可执行却改选",num(s.valid_changed)+" 次","改选与失效分开统计","caution"],["同起点短窗分支",num(branches),"五种固定姿态与规则"]])
 +box(`<div class="bar"><h3>按地图与时延查看</h3><div class="line">${goFilters("e")}</div></div><div class="stack" id="esummary"></div>
 <div class="line"><button id="erevisit">定位失效的固守 #4</button><a href="#stale">看当时的真实执行</a><a href="#stopped">看同一时刻拦截</a></div>`)
 +box(`<div class="line">${select("efilter","查找",[[1,"重问改选"],[2,"改选且首步改变"],[3,"原目标或位置改变"],[4,"原提议已失效"],[0,"全部实际执行"]],1)}<div class="line" id="epick"></div></div><div id="emeta"></div>`)
 +`<div id="ebody" class="stack"><div class="row">${box('<h3>提出时评分</h3><div id="eold"></div>')}${box('<h3>执行时重问</h3><div id="enew"></div>')}</div>${box('<h3>相同起点的六个分支</h3><div id="ebranch" class="stack"></div>')}${timepanes}</div>`
 +txt("以终点的蓝红生命差加中心控制分比较。重问与原提议使用同一套新鲜状态分支评估，未计第二次等待，不能将分差解释为线上改用重问后的战绩。",true);
 let revision=0;
 function refresh(){
  const p=$("emap").value,l=+$("elag").value,what=+$("efilter").value;revision++;
  const match=r=>r.profile===p&&r.lag===l;
  const t=E.bylag.find(match);
  $("esummary").innerHTML=stats([["原绑定失效 / 执行",frac(t.E1,t.calls)],["当前失效 / 执行",frac(t.E2,t.calls)],["重问改选 / 执行",frac(t.changed,t.calls)],["首步动作改变",frac(t.action_changed,t.calls)]])
   +table(["比较方向","原较高","相同","原较低","平均分差","中位数","每局等权均值"],[["重问","old_minus_new"],["即时规则","old_minus_rule"]].map(([label,k])=>["原提议 − "+label,t[k+"_pos"],t[k+"_same"],t[k+"_neg"],sign(t[k+"_avg"]),sign(t[k+"_median"]),sign(t[k+"_equal_game"])]));
  const subset=E.items.filter(r=>match(r)&&[true,r.changed,r.different_actions,r.E1,r.E2][what]);
  $("ebody").style.display=subset.length?"":"none";
  if(!subset.length){$("epick").innerHTML="";$("emeta").innerHTML=txt("这个分层没有对应记录。可切换条件查看其他请求。");return}
  $("epick").innerHTML=select("ecase","记录 · 共 "+num(subset.length)+" 条",subset.map((r,i)=>{
    const g=index.get(r.episode);return [i,`${g[6]} · ${g[5]} · ${opp[g[4]]} · #${r.id} · ${tm(r.tick)}`]
  }),0)+paginate("e");
  scrollButtons("e",async i=>{
   const r=subset[i],t=++revision,gen=current;
   const rec=index.get(r.episode),change=r.fresh!==r.tag;
   $("emeta").innerHTML=stats([["原提议 → 重问",post[r.tag]+" → "+post[r.fresh]],["原指令的最低条件",r.E2?"已失效":"成立",r.E2?"caution":"good"],
     ["首步动作",r.different_actions?"不同":"相同"],["状态漂移",dec(r.drift,3)]]);
   $("enew").innerHTML=plot(r.ratings,r.fresh)+`<p class="muted">执行前 ${tm(r.tick)} · ${r.tokens} 词元 · ${dec(r.ms,1)} ms</p>`;
   const label=k=>[(k===r.tag?"原提议":""),(k===r.fresh?"重问":"")].filter(Boolean).join(" + ");
   $("ebranch").innerHTML=table(["姿态","来源","首步动作","窗口","终点分","相对原提议"],r.branches.map(([k,score,act,dt])=>[post[k]+(k==="Rule"?"（先"+post[r.immediate]+"）":""),label(k)||"对照",`<code>${act}</code>`,tm(dt),dec(score),sign(score-r.branches.find(v=>v[0]===r.tag)[1])]),(v,j)=>r.branches[j][0]===r.fresh)
     +txt(change?`重问减原提议为 ${sign(-r.old_minus_new)} 分。下方回放仍显示原始对局，停在真正执行前。`:"两次选择相同，短窗分支完全相同。下方显示原始对局。");
   try{
    const b=await archiveTrace(rec[1]);if(gen!==current||revision!==t)return;
    const u=b[r.episode],c=u.calls[r.id-1];
    if(c.tag!==r.tag||c.activation!==r.tick)throw Error("重问编号与轨迹不同");
    $("eold").innerHTML=plot(c.ratings,c.tag)+`<p class="muted">提出于 ${tm(c.snap)} · ${c.tokens} 词元 · ${dec(c.ms,1)} ms</p>`;
    timeline(u,r.tick/5,r.id)
   }catch(err){if(gen===current&&revision===t)$("emeta").textContent=err.message}
  },subset.length)
 }
 for(const id of ["emap","elag","efilter"])$(id).onchange=refresh;
 const revisit=()=>{
  $("emap").value="p4";$("elag").value="5";$("efilter").value="4";refresh()
 };
 $("erevisit").onclick=revisit;
 if(location.hash==="#reask")revisit();else refresh()
}

function fPage(){
 const methods=["v3","v9e","Rule","Push","Flank","Hold"];
 const get=(p,m)=>F.rates.find(c=>c.profile===p&&c.method===m);
 const range=r=>pp(r.win_lo)+" 至 "+pp(r.win_hi);
 pane.innerHTML=title("F　同场景交叉 · 分开看模型和地图","32 个开发场景、3 份权重、4 类对手和 3 档延迟。两个模型与同调度脚本都用持续复查。每个场景的全部配对一起重抽。")
 +kpis(["base","p16d90"].flatMap(p=>["v3","v9e"].map(m=>{
    const r=get(p,m);return [mapNames[p]+" · "+players[m],pct(r.rate,2),frac(r.wins,r.n)+" 胜",m==="v9e"?"good":""]
 })))
 +box(`<div class="bar"><div class="line">${goFilters("f")}${select("fopp","对手",[["all","全部"],...Object.entries(opp)],"all")}</div>${tabs("fstage",[["proposed","提出"],["accepted","接收通过"],["executed","首次执行"]],"proposed")}</div>
 <div id="flabel" class="row"></div><div id="fresults"></div>
 <p class="muted">最高份额指当前统计时点最常出现的姿态在全部对应请求中占比。提议固定为某个标签的脚本也可能回退，实际操作仍由同一执行器决定。</p>`)
 +box('<h3>五项评分减各对照</h3><div id="fpaired" class="stack"></div>')
 +box(`<div class="bar"><h3>同一起点，并排查两条轨迹</h3><span class="muted" id="flinks"></span></div>
 <div class="line">${select("fcompare","与评分版对照",["Rule","v3","Push","Flank","Hold"].map(m=>[m,players[m]]),"Rule")}
 ${select("ftype","筛选",[[0,"全部配对"],[1,"仅评分胜"],[2,"仅对照胜"],[3,"动作不同"],[4,"动作相同"],[5,"姿态不同、动作相同"]],0)}</div>
 <div class="line" id="fchooser"></div><div id="fboth" class="stack"></div>`)
 +box('<h3>地图变化怎样影响各组？</h3><div id="fmaps" class="stack"></div>')
 +txt("三档延迟都用同一组场景。95% 区间为按场景重抽的描述性区间。原生规则不注入等待，单独计数。不能把不同延迟、权重和对手当作重复采集的新场景。",true);
 let mode="proposed";
 const pairRefresh=pairedViewer();
 function refresh(){
  const p=$("fmap").value,l=+$("flag").value,o=$("fopp").value,all=o==="all";
  const match=r=>r.profile===p&&r.lag===l&&(all||r.opponent===o);
  const data=F[all?"profile_method_arm_lag":"profile_method_arm_opponent_lag"].filter(match);
  const row=m=>data.find(r=>r.method===m);
  const groups=["v3","v9e"].map(row);
  $("flabel").innerHTML=groups.map(r=>{
    const total=r[mode==="proposed"?"issued":mode];
    return `<section class="stack"><h4>${players[r.method]} · ${num(total)} 条</h4><div class="graph">${labels.map((k,j)=>{
     const n=r[mode+"_"+k],rate=total?n/total:0;return `<div class="hrow"><span>${post[k]}</span><div class="track"><div class="fill" style="left:0;width:${100*rate}%;background:${escalator[j]}"></div></div><b>${n} · ${total?pct(rate):"—"}</b></div>`
    }).join("")}</div></section>`
  }).join("");
  $("fresults").innerHTML=table(["控制器","胜 / 总局","胜率","平局","最高份额","零执行局","回退","词元 / 局","中位 ms"],methods.map(m=>{
    const r=row(m);return [players[m],frac(r.wins,r.games),pct(r.win_fraction,2),r.draws,pct(r[mode+"_dominant"]),r.zero,pct(r.fallback_fraction),num(Math.round(r.tokens_per_game)),dec(r.p50_ms)]
  }),(r,i)=>i===1);
  const native={native_B2:"原生推进",native_B3:"原生规则",native_Flank:"原生侧移",native_Hold:"原生固守"};
  const paired=F[all?"paired_lag":"paired_opponent"].filter(match),refs=all?F.paired_native.filter(match):[];
  $("fpaired").innerHTML=table(["对照","配对数","仅评分胜","仅对照胜","差值 / 百分点","95% 区间","动作不同","平均优势分差"],[...paired,...refs].map(r=>[players[r.y]||native[r.y]||r.y,r.n,r.x_only,r.y_only,pp(r.win_delta),range(r),r.action_different,sign(r.advantage_delta)]))
    +`<p>${all?"上五行同调度。原生组没有注入延迟，每档引用同一批原生对照，未在此表对齐原生动作。":"已按对手筛选。切回全部对手可见原生对照与配对地图效应。"}</p>`;
  pairRefresh();
  if(!all){$("fmaps").innerHTML=txt("两图的配对差按全部对手计算。请将对手切回“全部”查看。");return}
  const effects=F.map_effects.filter(r=>r.lag===l);
  $("fmaps").innerHTML=`<p>固定 ${tm(l)} 延迟。每行保留相同的场景、对手、权重和选择器，只改双方减伤 45% → 10%。</p>`
   +table(["选择器","原图胜局","入选环境胜局","配对数","差值 / 百分点","95% 区间"],effects.map(r=>[players[r.method],r.y_wins,r.x_wins,r.n,pp(r.win_delta),range(r)]),(r,i)=>effects[i].method==="v9e")
   +`<details><summary>差中差 · 换图后，评分相对于每个对照的胜率差改变了多少？</summary>${table(["对照","原图差","入选环境差","差中差 / 百分点","95% 区间"],F.interaction.filter(r=>r.lag===l).map(r=>[players[r.y],pp(r.base),pp(r.selected),pp(r.difference),pp(r.lo)+" 至 "+pp(r.hi)]))}</details>`
 }
 bind("fstage",k=>{mode=k;refresh()});
 for(const id of ["fmap","flag","fopp"])$(id).onchange=()=>refresh();
 refresh()
}

function pairedViewer(){
 const run=current,verdict=v=>["负","平","胜"][v+1];
 let revision=0,preserved="";
 function choose(){
  const p=$("fmap").value,l=+$("flag").value,o=$("fopp").value,kind=+$("ftype").value;
  const other=$("fcompare").value,j=F.order.indexOf(other);
  const group=F.catalog.filter(r=>r[2]===p&&r[3]===l&&(o==="all"||r[4]===o));
  const cases=group.filter(r=>{
   const a=r[7][0]===1,b=r[7][j]===1,[tag,act]=r[8][j-1];
   return [true,a&&!b,b&&!a,act>=0,act<0,tag>=0&&act<0][kind]
  }).sort((a,b)=>a[6]-b[6]||a[5]-b[5]||a[4].localeCompare(b[4]));
  const key=r=>r.slice(4,7).join("/");
  const initial=Math.max(0,cases.findIndex(t=>key(t)===preserved));
  revision++;
  $("flinks").textContent=`${mapNames[p]} · ${tm(l)} · ${frac(cases.length,group.length)} 对`;
  $("fchooser").innerHTML=cases.length?select("fpcase","配对",cases.map((r,i)=>[i,`${r[6]} · ${r[5]} · ${opp[r[4]]} · ${verdict(r[7][0])} / ${verdict(r[7][j])}`]),initial)+paginate("fp")+'<button id="flipmap">同一配对换图</button>':"此条件下没有配对。可选择全部配对或更换控制器。";
  if(!cases.length){$("fboth").innerHTML="";return}
  $("flipmap").onclick=()=>{
   $("ftype").value="0";$("fmap").value=p==="base"?"p16d90":"base";$("fmap").onchange()
  };
  scrollButtons("fp",async idx=>{
   const rev=++revision,r=cases[idx],el=$("fboth");preserved=key(r);
   el.innerHTML="<p>正在读取本地轨迹</p>";
   try{
    const set=(await archiveTrace(r[0]))[r[1]];
    if(rev!==revision||run!==current)return;
    drawPair(el,set[0],set[j],other,r[8][j-1]);
   }catch(e){if(rev===revision&&run===current)el.innerHTML=txt(esc(e.message),true);console.error(e)}
  },cases.length,initial)
 }
 $("fcompare").onchange=choose;$("ftype").onchange=choose;
 return choose
}
const incidentsK=["等待中失效","提出时已失效并执行","后续执行失效","已撤回","整局无提议执行"];
function drawPair(el,x,y,other,diff,custom=null,eventRows=null,target=-1){
 const [tag,action,state]=diff,end=Math.max(x.meta.ticks,y.meta.ticks);
 const related=eventRows?eventRows.flatMap((events,i)=>events.map(([k,t,id])=>({i,k,t,id}))).sort((a,b)=>a.t-b.t):[];
 const toTime=(t,label=tm(t))=>t<0?"—":`<button type="button" data-jump="${t}">${label}</button>`;
 const start=related.find(e=>e.k===target)?.t??(action>=0?action:tag>=0?tag:Math.max(x.calls[0].receive,0));
 const names=custom||["分项评分",players[other]],items=[x,y];
 el.innerHTML=`<div class="line" id="fmarks">${[["起点",0],["首次姿态不同",tag],["首次动作不同",action],["首次轨迹不同",state],["结束",end]].map(([s,t])=>`<button type="button" data-at="${t}" ${t<0?"disabled":""}>${s} ${t>=0?tm(t):"· 无"}</button>`).join("")}</div>
 ${related.length?`<div class="line" id="fissues">${related.map(({i,k,t,id})=>toTime(t,`${i?"右":"左"}${id?" #"+id:""} · ${incidentsK[k]}${id?" "+tm(t):""}`)).join("")}</div>`:""}
 <div class="timebar"><button id="fback" aria-label="两局同步后退半秒">‹</button><input id="fseek" aria-label="两局同步查看时刻" type="range" min="0" max="${end}" step="5" value="${start}"><button id="fnext" aria-label="两局同步前进半秒">›</button></div>
 <div id="flive" class="row"></div><div id="fmatch"></div>
 <p class="muted">两局共用地图、训练权重、场景、对手和延迟。${custom?"两侧控制器按上方选项配对。":"门控保持一致。"}姿态只计有成员进入微策略的时刻。动作串为该步五人动作，轨迹比较用结算后摘要。先结束的一侧停在终点。${custom?"":"换图会保留配对并清除胜负筛选。"}</p>
 <details id="fledger"><summary>展开两局全部请求和真实模型评分</summary><div class="stack">${items.map((u,i)=>`<div><h4>${names[i]} · ${u.meta.episode}</h4>
 ${table(["编号","提出","建议","接收","处理","首次执行","首次 E2","末状态","词元","推理 ms"],u.calls.map(c=>[c.id,toTime(c.snap),post[c.tag],toTime(c.receive),reason[c.admission],toTime(c.activation),c.activation<0?"—":u.frames[c.activation/5][11]?pill(c.at_issue?"提出已失效":"等待中失效",true):"有效",c.withdrawn>=0?toTime(c.withdrawn,"撤回 "+tm(c.withdrawn)):reason[c.resolution],num(c.tokens),dec(c.ms)]))}
 ${!u.calls[0]?.ratings?"":table(["编号",...labels.map(k=>post[k])],u.calls.map(c=>[c.id,...c.ratings.map(([z,v,s])=>v+" "+sign(s)+(c.tag===z?" ✓":""))]))}</div>`).join("")}</div></details>`;
 const slider=$("fseek");
 function draw(t){
  const at=Math.min(end,Math.max(0,t));slider.value=String(at);
  $("fback").disabled=at===0;$("fnext").disabled=at===end;
  $("fmarks").querySelectorAll("button").forEach(b=>b.classList.toggle("active",+b.dataset.at===at));
    el.querySelectorAll("[data-jump]").forEach(b=>b.classList.toggle("active",+b.dataset.jump===at));
  $("flive").innerHTML=items.map((u,k)=>{
   const g=u.meta,f=u.frames[Math.min(at,g.ticks)/5],done=at>=g.ticks;
   const who=done?"终局":(sources[f[6]]||f[6])+(f[7]?" #"+f[7]:"");
   const note=done?"已结束":!f[8]?"安全树接管":post[f[5]]+" · "+f[8]+" 人";
   return `<div class="stack"><div class="bar"><h4>${names[k]}</h4>${pill(["负","平","胜"][g.result+1]+" · "+tm(g.ticks),g.result<0)}</div>
    <div class="field">${field(f,-1)}</div>
    ${stats([["本步控制来源",who],["实际姿态",note],["本步动作",done?"—":f[10]],["执行 / 提出",frac(u.calls.filter(c=>c.activation>=0).length,g.issued)]])}
     ${related.filter(e=>e.i===k&&(e.t===at||e.k===4)).map(e=>txt((e.id?"#"+e.id+" · ":"")+incidentsK[e.k]+(e.k===4?"，不计首次失效率。":e.k===3?"，已切换控制权。":"，"+(reason[f[11]]||"不满足执行前提")+"。"),e.k<3)).join("")}
     <p class="muted">前史 <code>${f[4]}</code></p></div>`
  }).join("");
  const common=items.every(u=>at<=u.meta.ticks)&&x.frames[at/5][4]===y.frames[at/5][4];
  $("fmatch").innerHTML=txt(`同步时刻 ${tm(at)}。${at===action?"此时前史仍相同，这一步的动作第一次分开。可再前进半秒核对位置和血量。":common?"截至本步开始，两条轨迹的摘要相同。":at>Math.min(x.meta.ticks,y.meta.ticks)?"一局已经结束，另一局仍继续到自己的终点。":"此前轨迹已经不同，后续收到的请求不再保证来自相同输入。"}`,!common)
 }
 slider.oninput=()=>draw(+slider.value);$("fback").onclick=()=>draw(+slider.value-5);$("fnext").onclick=()=>draw(+slider.value+5);
 el.querySelectorAll("[data-jump]").forEach(b=>b.onclick=()=>{
   draw(+b.dataset.jump);
   if(b.closest("#fledger"))$("fmarks").scrollIntoView({block:"start"})
 });
 $("fmarks").querySelectorAll("button").forEach(b=>b.onclick=()=>draw(+b.dataset.at));draw(start)
}

function gPage(){
 const c=G.groups.filter(r=>r.mode==="original");
 const get=m=>c.find(r=>r.kind===m);
 pane.innerHTML=title("G　真实时钟 · 回包跟得上决策吗？","入选环境的 1 个开发场景。Unity 在无图形 Windows 进程中按实际时钟运行。六个模型进程各有四局，再用原始回包时刻等速回放。")
 +kpis(["v3","v9e"].flatMap(m=>{
    const r=get(m);return [[players[m]+" · AI P99",dec(r.ai99,3)+" ms",frac(r.exceed,r.decisions)+" 次 ≥ 0.5 ms",r.ai99<.5?"good":"caution"],
        ["首个边界领回 / 已交付",frac(r.first_boundary,r.delivered),num(r.ended)+" 条未在终局前交付"]]
 }))
 +box(`<div class="bar"><h3>AI 主线程与实际帧间隔</h3>${select("gseed","PPO 权重",[["all","全部"],...nums([17,43,97])],"all")}</div><div id="gsum" class="stack"></div>
 <p>严格读数包含每个进程首次决策。敏感性读数仅去掉各进程首个决策。帧间隔不等于单队 AI 耗时。“回放”从文件交付，保留真实收到的 tick，不再次推理。</p>`)
 +box(`<div class="bar"><h3>逐条看真实在线请求</h3><div class="line">${select("gmodel","模型",[["v9e",players.v9e],["v3",players.v3]],"v9e")}${select("gopp","对手",Object.entries(opp),"Balanced")}</div></div>
 <div class="stack" id="gtrace"></div>`)
 +txt("回放省去了网络调用和服务开销，在线与回放的差值还含序列化、线程调度与系统状态。这里没有渲染或多队并发，不能推断完整游戏帧率。",true)
 +(J?'<section id="prime" class="box stack"></section>':"");
 function refresh(){
  const seed=$("gseed").value,model=$("gmodel").value,o=$("gopp").value;
  const match=r=>seed==="all"||r.seed===+seed;
  const totals=seed==="all"?G.groups:G.versions_by_seed.filter(match);
  const live=totals.filter(r=>r.mode==="original");
  $("gsum").innerHTML=table(["测量","决策步","AI P50","严格 P99","去首步 P99","最大","≥ 0.5 ms","帧间隔 P99","GPU P95"],totals.map(r=>{
    return [players[r.kind]+(r.mode==="original"?" · 在线":" · 回放"),r.decisions,dec(r.ai50,3),dec(r.ai99,3),dec(r.ai99_without_first,3),dec(r.max_ai,3),r.exceed,dec(r.frame99),dec(r.gpu95,0)+"%"]
  }),(r,i)=>totals[i].mode==="original")
  +table(["在线测量 · ms","推理 P50","推理 P95","往返 P50","往返 P95","未执行词元 / 全部","词元 / 模拟分"],live.map(r=>[players[r.kind],dec(r.model_ms_p50),dec(r.model_ms_p95),dec(r.elapsed_rpc_ms_p50),dec(r.elapsed_rpc_ms_p95),frac(r.unused_tokens,r.tokens),num(Math.round(r.tokens_per_minute))]));
  const filter=r=>r.mode==="original"&&r.kind===model&&r.opponent===o&&match(r);
  const calls=G.events.filter(filter),samples=G.cpu.filter(filter);
  $("gtrace").innerHTML=table(["权重","请求","提出","接收","推理 ms","往返 ms","返回后等待 ms","首次结果","词元"],calls.map(r=>[r.seed,r.id,tm(r.snap),tm(r.receive),dec(r.model_ms),dec(r.elapsed_rpc_ms),dec(r.post_return_ms),reason[r.resolution]||r.resolution,r.tokens]))
   +`<h4>耗时最高的决策步</h4>${table(["权重","决策时刻","主线程 ms","调度滞后 ms","进程首步"],samples.toSorted((a,b)=>b.ms-a.ms).slice(0,8).map(r=>[r.seed,tm(r.tick),dec(r.ms,4),dec(r.lag_ms,2),r.first?"是":"否"]))}`
 }
 for(const id of ["gseed","gmodel","gopp"])$(id).onchange=refresh;
 refresh();if(J)primePanel()
}

function primePanel(){
 const label={cold:"冷启动",prepared:"加载预热"},q=J.pairs;
 const yes=k=>frac(q.filter(t=>t[k]).length,q.length);
 $("prime").innerHTML=title("J　把首次调用放在加载期会怎样？","在新场景 1009001 使用同一构建。两组各跑 24 局，前两条都在服务端热身。第三条内容相同，冷启动组由外部发送，预热组在 Unity 临时世界运行两步。正式对局从第 0 秒起全部计时。")
  +stats([["开局状态相同",yes("same_first_state")],["首步动作相同",yes("same_first_action")],["所有提议与交付时刻相同",frac(q.filter(r=>r.same_tags&&r.same_times).length,q.length)],["终局轨迹相同",yes("same_digest")]])
  +`<div class="bar"><h3>同一程序，不同启动顺序</h3><div class="line">${select("jmode","计时方式",[["original","真实在线"],["replay","等速回放"]],"original")}${select("jseed","PPO 权重",[["all","合并三份"],...nums([17,43,97])],"all")}</div></div>
  <div id="jtotals" class="stack"></div><p>单队 AI 严格 P99 取所有决策步，含每个进程首步。合并时汇集每一步重新排序，逐权重还需单独核对。通过条件为小于 0.5 毫秒。回放不再请求模型。</p>
  <div class="bar"><h3>把启动开销加回来</h3>${select("jmodel","模型",[["v9e",players.v9e],["v3",players.v3]],"v9e")}</div><div class="stack" id="jcost"></div>`
  +txt("在线组的第三次请求发生在临时世界或外部。临时世界计入程序时间，外部准备时间单独加回。在线总秒数还包括两次公共热身，不含模型服务启动。回放只计本次程序时间。",true)
  +`<div class="bar"><h3>为什么差几毫秒，却晚半秒才执行？</h3></div><div class="stack" id="jslip">
     <p>固定看唯一一次跨过首个边界的在线请求。权重 ${J.slip[0].seed}，${players[J.slip[0].kind]}，${opp[J.slip[0].opponent]}，第 ${J.slip[0].id} 条。以下是局内毫秒数。两次均在 10 秒提出固守。</p>`
  +table(["启动","发出","10.5 秒轮询结束","请求完成","接收秒","10.5 秒控制号","动作码","11 秒控制号"],J.slip.map(t=>[
    label[t.setup],dec(t.issued_ms,4),dec(t.poll_end,4),dec(t.ready_ms,4),dec(t.receive/10,1),"#"+t.owner,`<code>${t.actions}</code>`,"#"+t.next
  ]),(r,i)=>J.slip[i].ready_ms>J.slip[i].poll_end)
  +`<p>预热组完成时已过轮询 ${dec(J.slip[1].ready_ms-J.slip[1].poll_end,2)} 毫秒，到本次处理结束又花 ${dec(J.slip[1].handled_ms-J.slip[1].ready_ms,2)} 毫秒。其间第 2 条也在固守，所以两侧控制号不同，四名执行者的动作相同。单次延迟差不能归因于预热。</p></div>`;
 function compute(){
  const seed=$("jseed").value,model=$("jmodel").value,mode=$("jmode").value;
  const fit=r=>r.mode===mode&&(seed==="all"||r.seed===+seed);
  const sort=(x,y)=>x.kind.localeCompare(y.kind)||x.setup.localeCompare(y.setup);
  const totals=(seed==="all"?J.groups:J.versions_by_seed).filter(fit).toSorted(sort);
  $("jtotals").innerHTML=table(["模型","启动方式","步数","P99 毫秒","最大毫秒","≥ 0.5 毫秒","达标权重","首个边界 / 交付","GPU P95"],totals.map(r=>
    [players[r.kind],label[r.setup],r.decisions,`<b class="${r.under?"good":"caution"}">${dec(r.ai99,4)}</b>`,dec(r.max_ai,4),r.exceed,seed==="all"?frac(r.seed_pass,3):r.under?"通过":"未通过",frac(r.first_boundary,r.delivered),num(r.gpu95)+"%"]),(r,i)=>totals[i].setup==="prepared");
  const cells=J.versions_by_seed.filter(r=>fit(r)&&r.kind===model);
  $("jcost").innerHTML=table(["次序","权重","启动方式","首次发出 ms","首次接收 ms","其他超限","准备时间 ms","准备词元","总秒数"],cells.map(r=>[
    r.order,r.seed,label[r.setup],dec(r.first_submit,4),dec(r.first_receive,4),r.other_slow,dec(r.setup==="prepared"?r.load_ms:r.extra_client_ms,2),num(r.extra_tokens),dec(r.with_service_warm_ms/1000,3)
  ]),(r,i)=>cells[i].setup==="prepared")
  +'<p>“准备时间”给出外部第三条往返或临时世界加载至第二步结束的用时。首次发出、首次接收均指正式对局该步的主线程耗时。回放冷启动直接进入实战。</p>'
  +table(["权重","对手","开局观察","标签序列","交付 tick","动作序列","冷热轨迹摘要"],q.filter(v=>v.kind===model&&(seed==="all"||v.seed===+seed)).map(v=>[
    v.seed,opp[v.opponent],...["same_initial","same_tags","same_times","same_actions"].map(k=>v[k]?"相同":"不同"),v.same_digest?`<code>${v.cold}</code>`:`<code>${v.cold}<br>${v.prepared}</code>`
  ]))+'<p class="muted">轨迹表对照两次真实在线运行。每一批再独立回放，完整核对四张原始表。</p>'
 }
 for(const id of ["jseed","jmode","jmodel"])$(id).onchange=compute;
 compute();if(location.hash==="#J")$("prime").scrollIntoView({block:"start"})
}

function hPage(){
 const gates=["Watch","Full","Receipt","A1","A3"],names={all:"全部对局",origin:"提出时就不可用",stale:"等待期间失效",follow:"持续执行时失效",withdraw:"已激活后撤回",blocked:"到达时因缺区被拒"};
 const index=new Map(H.catalog.map(x=>[x[0],x]));
 const of=(gate,field)=>H.exposure_total.find(r=>r.arm===gate)[field];
 pane.innerHTML=title("H　资源稀缺时，真实提议怎样失效？","独立压力组。五对五，只有两个区各一格，受击后自然耗尽。全部使用同一 v9e。每组 576 局，无需依靠脚本指定固守。")
  +kpis([["无门控 · 仍选固守 / 无区",frac(of("A3","no_pad_Hold"),of("A3","no_pad")),"原始输入中已经无区"],
  ["无门控 · 等待期间失效",frac(of("A3","lost_use"),of("A3","executed_good_hold")),"提出有效且执行的固守","caution"],
  ["仅查到首次 · 后续失效",num(of("Full","tickets_invalid"))+" 条",num(of("Full","bad_cont_decisions"))+" 个后续决策步"],
  ["持续复查 · 撤回",num(of("Watch","withdrawn"))+" 条",num(of("Watch","bad_cont_decisions"))+" 个后续失效步"]])
  +box(`<div class="bar"><h3>分母分别按请求、票据与决策步统计</h3>${select("hlag","延迟",delays,15)}</div><div id="hstats" class="stack"></div>`)
  +box(`<div class="bar"><h3 id="stressCase">按失效过程查原始轨迹</h3><span id="nowcall" class="muted"></span></div>
  <div class="line"><button id="spent">8.5 秒 · 同名新指令</button><button id="continued">3.5 秒 · 持续失效</button><button id="revoked">3.5 秒 · 撤回</button></div>
  <div id="hwhy"></div><div class="line">${select("harm","控制器",gates.map(k=>[k,groups[k]]),"A3")}${select("hkind","查看",Object.entries(names),"stale")}</div><div class="line" id="hpick"></div>
  <p class="muted">选择事件时停在对应的决策时刻。查看全部对局可手动切换任意请求。</p>`)
  +`<div class="stack" id="hbody">${box('<div id="calllist"></div>')}${timepanes}</div>`
  +txt("这是刻意减少可用位置的机制压力测试，不能替代姿态合格的新图，胜负不与正常环境合并。",true);
 const presets={
   spent:[15,"A3","stale","s97_1009107_3_thin_Model_A3_15",4,85,"e5ad371eb05b6643","00504","7 秒还有最后一格，第 3 条固守正在执行。8 秒时已经耗尽。8.5 秒第 4 条仍为固守，但请求号已换，必须另记首次执行失效。"],
   continued:[5,"Full","follow","s17_1009100_0_thin_Model_Full_5",2,35,"9b38d6aeeeb04a48","06602","2.5 秒激活时有区。3.5 秒无区后仍由固守接管。比较同一时刻的撤回，核对前史和五人动作。"],
   revoked:[5,"Watch","withdraw","s17_1009100_0_thin_Model_Watch_5",2,35,"9b38d6aeeeb04a48","66433","与只查到首次的对照有相同前史。3.5 秒撤回固守，交给即时规则围合。2.5 秒首次执行的有效性不受影响。"]
 };
 let revision=0;
 function refresh(preset){
   const example=typeof preset==="string"?presets[preset]:null;
   if(example){$("hlag").value=example[0];$("harm").value=example[1];$("hkind").value=example[2]}
   revision++;
   const lag=+$("hlag").value,gate=$("harm").value,which=$("hkind").value;
   const find=(name,k)=>H[name].find(r=>r.arm===k&&r.lag===lag);
   $("hstats").innerHTML=table(["控制器","提出即无效","送到时丢失 / 有效固守送达","失效 / 首次执行","其中延迟失效","撤回","后续失效条数","后续失效步 / 继续执行","回退占比"],gates.map(k=>{
    const r=find("exposure_lag",k),u=find("incidence_lag",k),v=find("profile_method_arm_lag",k);
    return [groups[k],u.issue_bad,frac(r.lost_arrival,r.delivered_good_hold),frac(u.E2,u.executed),r.lost_use,r.withdrawn,r.tickets_invalid,frac(r.bad_cont_decisions,r.all_cont_decisions),pct(v.fallback_fraction)]
   }),(r,i)=>gates[i]===gate)
   +`<details><summary>同一组 A3 输入上，哪些条件会阻止执行？</summary>${table(["条件","触发 / 实际执行","其中 E2 失效","其中仍可执行","其中延迟失效"],H.checks.filter(r=>r.lag===lag&&!r.check.startsWith("first_")).map(r=>[({ttl:"1.5 秒寿命",receipt:"接收时缺区",drift:"接收漂移",cooldown:"接收冷却",use_timeout:"首次超时",drift_use:"首次漂移",blocked:"整套检查任一项"})[r.check],frac(r.positive,r.total),r.invalid,r.still_valid,r.stale]))}<p>各条件可重叠，控制历史固定在真实 A3。此次计算不能代替改变门控之后的实际轨迹。</p></details>`;
   const paired=H.paired.filter(v=>v.lag===lag);
   $("hstats").insertAdjacentHTML("beforeend",`<details id="hcompare"><summary>同场景配对 · 改变了多少动作和胜负？</summary>
    ${table(["配对方向","动作分歧局 / 配对","每局首次失效差","每局后续失效步差","回退差 pp","仅左胜","仅右胜","胜率差 pp","描述区间 pp"],paired.map(r=>[
      groups[r.x]+" − "+groups[r.y],frac(r.different,r.n),dec(r.bad_first_delta,3),dec(r.bad_cont_steps_delta,3),pp(r.fallback_delta),r.x_only,r.y_only,pp(r.win_delta),pp(r.win_lo)+" 至 "+pp(r.win_hi)
    ]))}<p>两组使用相同场景、对手、权重与延迟，计算左减右。动作分歧是任一时刻至少有一人动作不同。以 16 个场景重抽 10,000 次得到描述区间，pp 为百分点。回退差先按每局计算占比，再对配对取平均。</p></details>`);
   $("hstats").insertAdjacentHTML("beforeend",`<details id="huse"><summary>查看各组输入、入区、胜负与词元</summary>
    ${table(["控制器","无区仍选守 / 无区","有效固守执行","跨入 / 起点区外","零执行局","胜 / 平 / 负","词元 / 局","中位推理 ms"],gates.map(k=>{
       const v=find("profile_method_arm_lag",k),r=find("exposure_lag",k),c=find("contact",k);
       return [groups[k],frac(r.no_pad_Hold,r.no_pad),r.executed_good_hold,c?frac(c.entry,c.outside):"—",v.zero,[v.wins,v.draws,v.games-v.wins-v.draws].join(" / "),num(Math.round(v.tokens_per_game)),dec(v.p50_ms)]
    }))}<p>激活时若所有实际执行成员均在区外且有有效区，跟踪该票据最多五步。跨入只记首次接触时确有执行成员从区外进入的票据。仅 TTL 组在三秒延迟时若全被拒绝，执行数为零，相关比率留空。</p></details>`);
   const pool=which==="all"?H.catalog.filter(x=>x[3]===lag&&x[7]===gate).map(x=>[x[0],x[1],lag,gate,which,0,1]):H.examples.filter(x=>x[2]===lag&&x[3]===gate&&x[4]===which);
   $("hbody").style.display=pool.length?"":"none";
   $("hwhy").replaceChildren();
   if(!pool.length){$("hpick").innerHTML=txt("此组合没有对应事件。选择“全部对局”可核查原始记录。");$("nowcall").textContent="";return}
   $("hpick").innerHTML=select("hcase","记录 · 共 "+num(pool.length)+" 条",pool.map(([ep,x,l,a,k,t,j],i)=>{
     const g=index.get(ep);return [i,`${g[6]} · ${g[5]} · ${opp[g[4]]}${k==="all"?"":" · #"+j+" · "+tm(t)}`]
   }),0)+paginate("h");
   const initial=example?pool.findIndex(r=>r[0]===example[3]&&r[6]===example[4]&&r[5]===example[5]):0;
   if(initial<0)throw Error("缺少指定的原始演示记录");
   scrollButtons("h",async i=>{
     const [ep,idx,,,,tick,j]=pool[i],gen=current,n=++revision;
     $("hwhy").innerHTML=example&&i===initial?txt(example[8]):"";
     for(const name of ["calllist","timeline","ticket"])$(name).replaceChildren();
     $("nowcall").textContent="读取本地轨迹…";
     try{
       const b=await archiveTrace(idx);if(gen!==current||revision!==n)return;
       const f=b[ep].frames[tick/5];
       if(example&&i===initial&&(f[4]!==example[6]||f[10]!==example[7]))throw Error("压力案例时点有误");
       timeline(b[ep],tick/5,j,true);
       if(example&&i===initial)$("stressCase").scrollIntoView({block:"start"})
     }catch(err){if(gen===current&&revision===n)$("nowcall").textContent=err.message}
   },pool.length,initial)
 }
 for(const k of ["hlag","harm","hkind"])$(k).onchange=refresh;
 for(const k of Object.keys(presets))$(k).onclick=()=>refresh(k);
 refresh(location.hash.slice(1))
}
function promptPanel(){
 const conditions={full:"完整提示",current:"去历史",numeric:"去分档",numeric_current:"去分档与历史",wording:"调换 Y/N 说明"};
 pane.insertAdjacentHTML("beforeend",box(`<div class="bar"><h3 id="ling">I　删去人工分档后还会这样选吗？</h3>${select("imap","来源",[["all","全部执行状态"],...Object.entries(mapNames),["dedup","相同前史去重"],["visible","可见输入去重"]],"all")}</div>
 <p>从 E 中每局至多取一张票据。固定执行状态与五个动作说明，逐项删去设计者的优劣、远近与趋势描述，原始数字保持不变。每个条件都重新运行真实模型。可见输入去重时，从完全相同的五份模型请求中固定选取编号最小的一份。</p>
 <div id="itable" class="stack"></div><div class="hr"></div>
 <div class="line">${select("imode","与完整提示比较",Object.entries(conditions).slice(1),"numeric")}<div class="line" id="ipick"></div></div>
 <div id="iinputs" class="stack"></div>`));
 const keys=Object.keys(conditions);
 const seen=new Set(),all=I.items.filter(r=>{
  const h=E.items.find(a=>a.id===r.id&&a.episode===r.episode);
  const k=[r.profile,r.scene,r.opponent,r.seed,r.tick,h.hash].join("_");if(seen.has(k))return false;seen.add(k);return true
 });
 if(all.length!==I.dedup[0].n)throw Error("前史去重数量不同");
 function choices(){
  const map=$("imap").value,key=$("imode").value,group=map==="all"?"total":["dedup","visible"].includes(map)?map:"by_map";
  const pick=r=>group!=="by_map"||r.profile===map;
  const records=I[group].filter(pick),pairs=I[group+"_pairs"].filter(pick);
  $("itable").innerHTML=table(["条件","记录数",...labels.map(k=>post[k]),"最大份额","全否","与规则同选","词元 / 条"],keys.map(k=>{
   const r=records.find(t=>t.mode===k);return [conditions[k],r.n,...labels.map(t=>r[t]),pct(r.dominant),r.all_no,r.rule_same,dec(r.mean_tokens,1)]
  }),(r,j)=>keys[j]===key)+table(["比较方向","标签不同","首步改变","较高 / 相同 / 较低","短窗均值差"],pairs.map(r=>[conditions[r.x]+" − "+conditions[r.y],r.different,r.actions,[r.wins,r.ties,r.losses].join(" / "),sign(r.advantage_delta)]))
  +txt("数值分档与历史的对比使用相同的原始局面。分数取五姿态各自 2.5 秒的终点。短窗更高并不保证整局更优。");
  const candidates=(map==="dedup"?all:map==="visible"?I.items.filter(r=>r.representative):I.items).filter(pick);
  if(candidates.length!==records[0].n)throw Error("展示的源状态数不一致");
  $("ipick").innerHTML=select("icase","执行时刻",candidates.map((r,i)=>[i,r.scene+" · "+r.seed+" · "+opp[r.opponent]+" · "+tm(r.tick)+" · "+tm(r.lag)]),0)+paginate("i")+'<button id="ichange">下一次改选</button>';
  scrollButtons("i",i=>{
   const r=candidates[i];
   $("iinputs").innerHTML=`<div class="row">${["full",key].map(k=>{
    const z=r.values[k];
    return `<section class="stack"><h4>${conditions[k]} · ${post[z[0]]} · ${z[3]} 词元</h4><pre>${esc(z[10])}\n${esc(z[9])}</pre>
     ${plot(labels.map((tag,j)=>[tag,z[11][j],z[4+j]]),z[0])}
     <div>动作 <code>${z[1]}</code>　终点分 ${sign(z[2])}</div></section>`
   }).join("")}</div><p class="muted">${r.episode} · 请求 #${r.id}。两列只展示回答说明与观察，动作问题相同。</p>`;
  },candidates.length);
  const diff=r=>r.values.full[0]!==r.values[key][0];
  $("ichange").disabled=!candidates.some(diff);
  $("ichange").onclick=()=>{
    for(let j=1;j<=candidates.length;j++){
     const i=($("icase").selectedIndex+j)%candidates.length;
     if(diff(candidates[i])){$("icase").selectedIndex=i;$("icase").onchange();return}
    }
  }
 }
 $("imap").onchange=choices;$("imode").onchange=choices;choices();
 if(location.hash==="#I")$("ling").scrollIntoView({block:"start"})
}
function precisionPanel(){
 const choices={direct0:"直接 · 整数",direct1:"直接 · 小数",numeric0:"去分档 · 整数",numeric1:"去分档 · 小数",full:"完整评分"};
 const tones={total:"全部状态",visible:"相同输入去重"};
 pane.insertAdjacentHTML("beforeend",box(`<div class="bar"><h3 id="digits">L　模型看到整数还是一位小数？</h3>${select("lgroup","统计范围",Object.entries(tones),"total")}</div>
 <p>F 与 K 各取两图的同场对战。只在时刻、队员、血量、电量、控制分、前史、此前动作和共享观测都相同的请求上比较。两版的输入文字仍有区别。即时规则用同一状态求值。</p>
 <div id="lfirst"></div><h4>在 I 的同一批局面重新提问</h4><div class="stack" id="lscores"></div>
 <div class="line">${select("lmode","改变精度的方法",[["direct","单次生成"],["numeric","去分档的五项评分"]],"direct")}<div class="line" id="lpick"></div></div>
 <div id="llive"></div>`));
 function show(){
   const scope=$("lgroup").value,which=$("lmode").value;
   const filtered=scope==="visible";
   const source=L.states.filter(r=>!filtered||r.common);
   const promptRows=L["prefixes/total"+(filtered?"_unique":"")];
   const main=(r,m)=>post[r[m+"_main"]]+" "+pct(r[m+"_share"],2);
   $("lfirst").innerHTML=table(["来源","请求","前史匹配 / 全部","统计对数","旧版最高","评分最高","规则最高","两版同选"],promptRows.map(r=>[
     r.stage,"#"+r.id,frac(r.matched,r.total),num(r.n),main(r,"v3"),main(r,"v9e"),main(r,"rule"),num(r.agree)
   ]))+`<p class="muted">去重时，上表按每批每次请求保留两版共同输入的一份。下表按固定的一位小数显示条件取代表，整数可能再合并不同观察。</p>`;
   $("lscores").innerHTML=table(["条件","独特输入",...labels.map(k=>post[k]),"最高份额","同规则"],Object.keys(choices).map(k=>{
     const r=L[scope].find(t=>t.mode===k);return [choices[k],r.unique,...labels.map(z=>r[z]),pct(r.dominant,2),r.rule_same]
   }))+table(["左减右","改选 / 记录","首步动作不同","短窗高 / 同 / 低","分数均差"],L[scope+"_pairs"].slice(0,3).map(r=>[
     choices[r.x]+" − "+choices[r.y],frac(r.changed,r.n),r.action_changed,[r.higher,r.same,r.lower].join(" / "),sign(r.mean_score_delta)
   ]))+txt("每对仅将队间距、保护区距离、两秒内间距缩短量从整数改为一位小数。第三行另查分档。首步与短窗分数来自相同的 E 分支。")
   $("lpick").innerHTML=select("lcase","局面",source.map((r,i)=>[i,r.scene+" · "+r.seed+" · "+opp[r.opponent]+" · "+tm(r.tick)+" · "+tm(r.lag)]),0)+paginate("l")+'<button id="lchange">下一次改选</button>';
   scrollButtons("l",i=>{
     const r=source[i];
     $("llive").innerHTML=`<div class="row">${["0","1"].map(end=>{
       const k=which+end,[z,a,s,t,obs]=r.values[k];
       return `<section class="stack"><h4>${choices[k]} · ${post[z]} · ${t} 词元</h4><pre>${esc(obs)}</pre><div>首步 <code>${a}</code>　终点分 ${sign(s)}</div></section>`
     }).join("")}</div><p class="muted">${r.episode} · 请求 #${r.request}。只展示最终观察文本。选择器内部使用的系统说明与示例在一对内保持相同。</p>`
   },source.length);
   const changed=r=>r.values[which+"0"][0]!==r.values[which+"1"][0];
   $("lchange").disabled=!source.some(changed);
   $("lchange").onclick=()=>{
     for(let j=1;j<=source.length;j++){
       const i=($("lcase").selectedIndex+j)%source.length;
       if(changed(source[i])){$("lcase").selectedIndex=i;$("lcase").onchange();return}
     }
   }
 }
 $("lgroup").onchange=show;$("lmode").onchange=show;show();
 if(location.hash==="#L")$("digits").scrollIntoView({block:"start"})
}
function kPage(){
 const session=current,code={...players,Watch:"完整复查",NoDrift:"关漂移",NoCooldown:"关冷却",Core:"两项都关",A3:"无门控"};
 const grid=[["p16d90","新图 · 减伤 10%"],["thin","双区各 1 格 · 诊断"],["base","原图 · 减伤 45%"]];
 const gates=["Watch","NoDrift","NoCooldown","Core","A3"],yy=k=>["负","平","胜"][k+1],pick=s=>$(s).value;
 const interval=(r,k="win",convert=pp)=>convert(r[k+"_lo"])+" 至 "+convert(r[k+"_hi"]);
 const native=K.native,base=native.methods.filter(r=>r.method==="B3"),effect=native.versus_original.find(k=>k.method==="B3"&&k.profile==="p16d90");
 const key=r=>[r[4],r[5],r[6]].join("/");
 const witness=location.hash==="#kloss";
 let mode="proposed",saved=witness?"Aggressive/43/2070023":"",revision=0,last=witness?"Core|A3":"Watch|NoDrift";
 pane.innerHTML=title("K　独立验证 · 哪一项检查改变了决策？","固定 32 个新验证场景、3 份权重、4 类对手。不改提示、阈值、对手或胜负规则。三档模拟延迟分别比较。原生规则不加延迟，每个配对只跑一次。")
 +kpis([["新验证场景","32","2070000–2070031"],["真实模型参与","14,976 局","直接生成和五项评分"],["同调度脚本","9,216 局","四个强对照"],["原生对局","4,864 局","独立计数，另查五姿态"]])
 +`<div class="stack" id="kView">`
 +box(`<div class="bar"><div class="line">${select("kmap","环境",grid,"p16d90")}${select("klag","模拟延迟",delays,30)}</div><span class="muted">每个控制器 384 局</span></div>
 <div id="kboard" class="stack"></div>`)
 +box(`<div class="bar"><h3 id="kexample">配对重放 · 从第一次动作不同处查起</h3><span class="muted" id="kmatches"></span></div>
 <div class="line"><a id="kloss" href="#kloss">看同名固守 #2 撤回与 #3 首次失效</a> <span class="muted">4.0 秒提出，4.5 秒保护耗尽，5.5 秒接收。点击左、右事件可跳转。</span></div>
 <div class="line"><div id="kcomp"></div>${select("kfilter","配对范围",[[0,"全部"],[1,"仅左方胜"],[2,"仅右方胜"],[3,"动作不同"],[4,"动作相同"],[5,"姿态不同但动作相同"],...incidentsK.map((s,i)=>[i+6,"任一侧 · "+s])],0)}
 ${select("kopp","回放对手",[["all","全部"],...Object.entries(opp)],"all")}</div><div id="kchoose" class="line"></div><div id="kbodies" class="stack"></div>`)
 +box(`<div class="bar"><h3>模型最高标签占比</h3>${tabs("kphase",[["proposed","提出"],["accepted","接收通过"],["executed","首次执行"]],mode)}</div><div id="kmodel" class="stack"></div>`)
 +box(`<h3>只改双方减伤 · 原生规则 B3</h3><p>以下两图共用每组 384 局，独立于上面的延迟选项。以完整场景为单位重抽 10,000 次。</p>
 ${table(["环境","胜 / 局","平","规则胜率","推进胜","侧移胜","固守胜","姿态达标","工程条件"],["base","p16d90"].map(p=>{
 const r=base.find(k=>k.profile===p),u=native.eligibility.find(k=>k.profile===p);
 return [mapNames[p],frac(r.wins,r.n),r.draws,pct(r.rate,2),...["B2","Flank","Hold"].map(m=>native.methods.find(v=>v.method===m&&v.profile===p).wins),frac(u.passes,30),u.eligible?"通过":"未通过"]
 }),(_,i)=>i===1)}
 ${txt("新图减原图为 "+pp(effect.win_delta)+" 个百分点，描述区间 "+interval(effect)+"。仅原图胜 "+effect.y_only+" 局，仅新图胜 "+effect.x_only+" 局。独立验证不用于重新选择地图。")}
 <details><summary>两图在第 4 和第 8 秒的姿态检验</summary>
 ${table(["地图","时点","权重","姿态","对照","合格起点","均值差","最低要求","结果"],native.middle.map(r=>[mapNames[r.profile],tm(r.origin),r.seed,post[r.z],post[r.reference],frac(r.eligible,r.states),dec(r.effect,3),dec(r.threshold,2),r.passed?"通过":"未通过"]))}</details>`)
 +"</div>";
 function showModel(){
   const p=pick("kmap"),l=+pick("klag");
   const applicable=p!=="thin",methods=applicable?["v3","v9e"]:["v9e"];
   const units=methods.map(m=>K.profile_method_arm_lag.find(r=>r.profile===p&&r.lag===l&&r.arm==="Watch"&&r.method===m));
   $("kmodel").innerHTML=`<p>${grid.find(g=>g[0]===p)[1]}，${tm(l)}。使用完整复查。过线只看提出时，至少四类且最大标签不超过 80%。${applicable?"":"稀缺图只做机制诊断，没有旧版对照。"}</p>`
    +`<div class="row">${units.map(r=>{
      const total=r[["issued","accepted","executed"][["proposed","accepted","executed"].indexOf(mode)]];
      const line=r.proposed_distinct>=4&&r.proposed_dominant<=.8;
      return `<div><h4>${players[r.method]} · ${num(total)} 条 · 最高 ${pct(r[mode+"_dominant"],2)}</h4>
      <div class="graph">${labels.map((k,j)=>{
        const n=r[mode+"_"+k],rate=total?n/total:0;
        return `<div class="hrow"><span>${post[k]}</span><div class="track"><div class="fill" style="left:0;width:${100*rate}%;background:${escalator[j]}"></div></div><b>${n} · ${total?pct(rate):"—"}</b></div>`
      }).join("")}</div><p class="muted">${applicable?"提议分布"+(line?"达标":"未达标")+"。":""}无区仍选固守 ${frac(r.no_pad_Hold,r.no_pad)}。${r.method==="v9e"?"五项全否 "+num(r.all_no)+" 条。":""}</p></div>`
    }).join("")}</div>`
    +(applicable?table(["评分减对照","仅评分胜","仅对照胜","差 / 百分点","95% 描述区间","动作不同","摘要相同"],K.paired_lag.filter(r=>r.profile===p&&r.lag===l).map(r=>[
      players[r.y],r.x_only,r.y_only,pp(r.win_delta),interval(r),r.action_different,r.same_digest
    ])):"")
 }
 function showPair(){
   const p=pick("kmap"),l=+pick("klag"),o=pick("kopp"),f=+pick("kfilter");
   last=pick("kpair");
   const [x,y]=last.split("|"),ix=K.orders[p].indexOf(x),iy=K.orders[p].indexOf(y),j=K.contrasts[p].findIndex(v=>v.join("|")===last);
   const group=K.catalog.filter(r=>r[2]===p&&r[3]===l&&(o==="all"||r[4]===o));
   const cases=group.filter(r=>{
     const a=r[7][ix]===1,b=r[7][iy]===1,[tag,act]=r[8][j];
     if(f>=6)return [ix,iy].some(k=>r[9][k].some(e=>e[0]===f-6));
     return [true,a&&!b,b&&!a,act>=0,act<0,tag>=0&&act<0][f]
   }).sort((a,b)=>a[6]-b[6]||a[5]-b[5]||a[4].localeCompare(b[4]));
   const initial=Math.max(0,cases.findIndex(v=>key(v)===saved));
   revision++;
   $("kmatches").textContent="筛选后 "+frac(cases.length,group.length)+" 对";
   $("kchoose").innerHTML=cases.length?select("kpcase","场景、权重、对手、胜负",cases.map((r,i)=>[i,`${r[6]} · ${r[5]} · ${opp[r[4]]} · ${yy(r[7][ix])} / ${yy(r[7][iy])}`]),initial)+paginate("kp"):"没有满足这个筛选条件的配对。";
   if(!cases.length){$("kbodies").innerHTML="";return}
   scrollButtons("kp",async i=>{
     const rev=++revision,r=cases[i],el=$("kbodies");
     saved=key(r);el.innerHTML="<p>正在读取本地轨迹</p>";
     try{
       const a=(await archiveTrace(r[0]))[r[1]];
       if(rev!==revision||session!==current)return;
       const name=k=>(gates.includes(k)?"评分 · ":"")+code[k];
       drawPair(el,a[ix],a[iy],y,r[8][j],[name(x),name(y)],[r[9][ix],r[9][iy]],f-6)
     }catch(e){if(rev===revision&&session===current)el.innerHTML=txt(esc(e.message),true);console.error(e)}
   },cases.length,initial)
 }
 function refresh(){
   const p=pick("kmap"),l=+pick("klag"),noGate=p==="base";
   const now=r=>r.profile===p&&r.lag===l;
   const get=(file,arm)=>K[file].find(r=>now(r)&&r.method==="v9e"&&r.arm===arm);
   const subset=K.gate_pairs.filter(now);
   let view=noGate?txt("原图保留完整复查，用来对比模型方法与脚本。要拆开漂移和冷却，请切换到新图或双区诊断。")
        :p==="thin"?txt("双区各 1 格用于检验失效，削弱了固守的保护机会。该组不能替代普通场景的发生率或胜率。",true):"";
   if(!noGate){
     const stats=K.gate_interaction.find(now);
     view+=`<h3>同一个模型，依次关闭两种检查</h3><p>前四组都查请求次序、超时和执行前提，持续检查已生效票据。最后一组放行上层提议，保留低层安全树。</p>`
     +table(["评分版","漂移","冷却","E2 / 首次执行","失效 / 后续步","撤回","零执行局","回退步占比","胜 / 局"],gates.map((k,i)=>{
       const t=get("profile_method_arm_lag",k);
       return [code[k],[0,2].includes(i)?"开":"关",i<2?"开":"关",frac(t.E2,t.executed),frac(t.continued_bad,t.continued_total),t.withdrawn,t.zero,pct(t.fallback_fraction,2),frac(t.wins,t.games)]
     }),(_,i)=>i===0)
     +`<details><summary>按票据查失效发生的时间</summary>${table(["组别","提出","已收","接收通过","提出已失效且执行","等待中失效且执行","有效固守 / 提出固守","执行时丢失 / 有效提出且执行的固守"],gates.map(k=>{
         const r=get("profile_method_arm_lag",k),t=get("exposure",k);return [code[k],num(r.issued),num(r.delivered),num(r.accepted),r.issued_bad,r.stale,frac(t.good_hold,t.hold),frac(t.lost_use,t.executed_good_hold)]
      }))}<p>E2 只在实际执行时计一次。丢失原目标后仍可改选不计 E2。没有可用分母时显示横线。持续阶段按步另记。</p></details>`
     +`<details><summary>开局漂移与后续预算</summary>${table(["组别","开局推进","首条漂移拒绝","首条执行","后续漂移拒绝","后续冷却拒绝","词元 / 局","未激活成本占比"],gates.map(k=>{
        const r=get("opening",k),b=get("cost",k);return [code[k],r.first_push,r.first_drift,r.first_executed,r.later_drift,r.later_cooldown,dec(b.tokens_per_game,0),pct(b.unused_fraction,2)]
     }))}<p>开局指每一局的第 1 条。词元数包含全部请求。撤回前已执行的请求按进入执行统计。</p></details>`
     +`<h3>固定另一项，分别看胜负和回退</h3>`
     +table(["左减右","动作不同","仅左胜","仅右胜","胜率差","95% 描述区间","回退差","换姿态次数差"],subset.map(r=>[
       code[r.x]+" − "+code[r.y],r.different,r.x_only,r.y_only,pp(r.win_delta),interval(r),pp(r.fallback_delta),sign(r.shifts_delta)
     ]),(_,i)=>i<2)
     +`<p class="muted">胜率差和平均每局回退比例差为百分点。按 32 个完整场景重抽。前两行各只改变一项。与无门控的对照还涉及其他检查。胜率交互为 ${pp(stats.win_delta)} 个百分点，区间 ${interval(stats)}。它等于在冷却开启和关闭时，开启漂移的两项效果之差。</p>`
   }else{
     view+=table(["方法","提出","执行","零执行局","回退","胜 / 局","胜率"],K.profile_method_arm_lag.filter(now).map(t=>[
       players[t.method],num(t.issued),num(t.executed),t.zero,pct(t.fallback_fraction),frac(t.wins,t.games),pct(t.win_fraction,2)
     ]))
   }
   $("kboard").innerHTML=view;
   const list=K.contrasts[p].map(([x,y])=>[x+"|"+y,(x==="Watch"&&!gates.includes(y)?"分项评分":code[x])+" 对 "+code[y]]);
   $("kcomp").innerHTML=select("kpair","左、右控制器",list,list.some(t=>t[0]===last)?last:list[0][0]);
   $("kpair").onchange=showPair;showPair();showModel()
 }
 for(const id of ["kmap","klag"])$(id).onchange=refresh;
 $("kopp").onchange=showPair;$("kfilter").onchange=showPair;
 $("kloss").onclick=e=>{if(location.hash==="#kloss"){e.preventDefault();render()}};
 if(witness){
   $("kmap").value="thin";$("klag").value="15";$("kfilter").value="6";
 }
 bind("kphase",s=>{mode=s;showModel()});refresh();
 if(witness)$("kexample").scrollIntoView({block:"start"})
}
render();
