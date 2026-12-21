const stageNames={A1:"A1　状态与融合",A2:"A2　首次与后续",A5:"A5　提议与校准",A6:"A6　时机复验",A7:"A7　训练来源",B1:"B1　按场景调用",B3:"B3　分数替换",C3:"C3　地图迁移"};
stageNames.Custom="自选对照";
stageNames.B8="B8　历史题面";
stageNames.A10="A10　左上角反例";
stageNames.C5="C5　坐标与资源";
stageNames.C7="C7　模型可见的地图信息";
stageNames.C10="C10　分流与新开局";
stageNames.C11="C11　新位置与新强度";
const reasons={gain:"仅左侧胜",loss:"仅右侧胜",changed:"胜负指标同 · 状态摘要异",equal:"采样摘要相同",edge:"动作不同 · 同到边界"};
const ways={accepted:"接收",cooldown:"切换冷却",drift:"变化过大",cover:"缺少防护",target:"没有目标",timeout:"超时",path:"路径越界",ended:"局终未到",order:"失序"};
const ends={executed:"已用",replaced:"被覆盖",ended:"未到",no_member:"无人可用",rejected:"拒绝"};
const currentNames={startup:"初始规则",proposal:"提议",fallback:"即时回退"};
const tone=["#087266","#a4522d"],letter=["A","B"];
const els=["cohort","contrast","layout","example"].map(x=>$("#"+x));
const [cohort,contrast,layout,example]=els,bar=$("#time"),start=$("#play");
const compare=z=>z.label+"~"+z.ref,when=t=>t<0?"—":fmt(t/10,1);
const choice=y=>actionsCN[y]||y,way=k=>ways[k]||k;
const closeName=k=>ends[k]||("首用拦截 · "+way(k.replace("blocked_","")));
const result=n=>["负","平","胜"][n+1];
const count=(q,key)=>[0,1].map(team=>Array.from({length:5},(_,i)=>q.p[(team*5+i)*3+2]).reduce((a,b)=>a+(key==="live"?+(b>0):b),0));
const score=q=>{const [a,b]=count(q);return a-b+q.c};
const selectors=[z=>z.stage,compare,z=>z.profile,z=>z.key];
const descriptions=[z=>stageNames[z.stage],z=>label(z.label)+"  /  "+label(z.ref),z=>mapCN[z.profile],z=>reasons[z.reason]];
let pair=null,frame=0,ceiling=0,timer=null;
function selectPair(change=-1){
 pause();
 const link=DATA.examples.find(x=>x.key===query4.get("id"));
 const defaults=link?selectors.map(fn=>fn(link)):[query4.get("stage"),query4.get("pair"),query4.get("map"),null];
 let available=DATA.examples;
 for(let i=0;i<els.length;i++){
  const sel=els[i],key=selectors[i];
  if(i>change){
   const choices=new Map(available.map(z=>[key(z),descriptions[i](z)]));
   options(sel,Array.from(choices),change<0?defaults[i]:sel.value);sel.disabled=choices.size<2;
  }
  available=available.filter(z=>key(z)===sel.value);
 }
 pair=available[0];ceiling=Math.max(...pair.sides.map(s=>s.states.length))-1;
 bar.max=ceiling;
 $("#jump").disabled=pair.first<0;
 $("#meta").innerHTML=[["开局",pair.scene],["微策略",pair.seed],["对手",enemyCN[pair.opponent]],["延迟",when(pair.lag)+" 秒"],["受护伤害",DATA.profiles[pair.profile].damage+"%"]].map(([k,v])=>"<span>"+k+"<b>"+v+"</b></span>").join("");
 $("#marks").innerHTML=Array.from(new Set(pair.sides.flatMap(s=>s.calls.map(c=>c.snap)))).map(t=>`<span style="left:${100*t/(ceiling*5)}%"></span>`).join("");
 $("#registers").innerHTML=pair.sides.map(register).join("");
 $("#endNote").innerHTML=pair.sides.map((s,i)=>{
  const q=s.states.at(-1),[a,b]=count(q,"live");
  return `<span style="color:${tone[i]}"><b>${letter[i]}　${label(i?pair.ref:pair.label)}</b>　${when(q.t)} 秒 · ${a+b===0?"同时全灭":!a||!b?"单方全灭":"到时"} · ${result(s.outcome)} · 优势 ${signed(score(q),2)}</span>`;
 }).join("");
 $("#evidence").innerHTML=`<p>${pair.stage==="A10"?"第 136 节的诊断反例。第 12 秒起，蓝方 5 号实际向上或左上移动，前四个 0.1 秒小步的纵坐标不同。两者在第 12.5 秒都到达左上角，同在该步阵亡。小步位置按运动方程重算，画面只显示真实采样点。":pair.stage==="Custom"?"这是按指定局号提取的原始记录。":pair.stage==="A2"?"这两个例子来自实验记录第 106 节。":"在每个对比、地图与结局类型内，取预定哈希最小的配对。优先展示双方各自独胜的例子，缺少时补入同胜负指标的例子。"}共 ${n(pair.total)} 对，${n(pair.exposed)} 对满足筛选条件，其中 ${n(pair.pool)} 对属于“${reasons[pair.reason]}”。${pair.exposed<pair.total?"按场景调用时，只展示左侧实际询问过模型的例子。":""}此处只解释具体过程，不能从单例估计整体效果。</p>
 <p>局号 <code>${esc(pair.episode)}</code>　·　${pair.first<0?"两侧微动作相同":"首个不同动作在 "+when(pair.first)+" 秒"}　·　${pair.split<0?"轨迹摘要一致":"首个不同轨迹摘要在 "+when(pair.split)+" 秒"}</p>${pair.sides.map((s,i)=>`<p>${letter[i]} <code>proof4/${esc(s.origin)}/</code>　参见 original 内的 steps、states、calls 和同批 rpc 记录。最后一步的轨迹摘要为 <code>${s.states.at(-1).d}</code>。</p>`).join("")}`;
 if(pair.stage==="Custom"){
  $("#evidence p").textContent="这一对由命令行指定，两边的开局、对手、微策略、地图、延迟与首个世界状态一致。仅用于单局诊断。";
  els.forEach(e=>e.disabled=true);
 }
 go(change<0&&query4.has("tick")?Math.floor(Number(query4.get("tick"))/5):0);
}
function register(s,i){
 const name=label(i?pair.ref:pair.label);
 const rows=s.calls.map(c=>[`<button type="button" data-snap="${c.snap}" aria-label="定位到 ${letter[i]} 第 ${c.id} 次发送，${when(c.snap)} 秒">${when(c.snap)}</button>`,contextCN[c.mode],choice(c.tag),when(c.receive),way(c.admission),when(c.activation),closeName(c.resolution),n(c.probes.length)]);
 return `<section><h3><span class="letter">${letter[i]}</span>${name}</h3>${table(["发出","情境","姿态","到达","门控","首用","结果","生成"],rows)}
 <p class="note infonote">全局 ${n(s.calls.length)} 次提议，${n(s.invocations)} 次生成，共 ${n(s.tokens)} token。</p></section>`;
}
function draw(s,i){
 const q=s.states[Math.min(frame,s.states.length-1)];
 const [blue,red]=count(q),[bLive,rLive]=count(q,"live");
 const adv=score(q),who=label(i?pair.ref:pair.label);
 const X=x=>260+16*x,Y=y=>212-16*y;
 const map=DATA.profiles[pair.profile];
 const zones=map.sites.map(([x,y],j)=>`<g transform="translate(${X(x)} ${Y(y)})" opacity="${q.q[j]===0?.42:1}"><title>防护点 ${j+1} · 余 ${q.q[j]} 格</title><circle r="29.6" fill="#f3c463" fill-opacity="${q.q[j]?".13":"0"}" stroke="#f3c463" stroke-width="1.6" ${q.q[j]?"":'stroke-dasharray="3 5"'}/><text y="5" font-size="17" font-weight="650" fill="#f8d789" text-anchor="middle">${q.q[j]}</text></g>`).join("");
 const units=Array.from({length:10},(_,j)=>{
  const [x,y,hp]=q.p.slice(j*3,j*3+3);
  if(hp<=0)return "";
  const color=j<5?"#4fc2ff":"#ff946e";
  const name=(j<5?"蓝":"红")+(j%5+1);
  const act=j<5&&q.a?Number(q.a[j]):0;
  return `<g transform="translate(${X(x)} ${Y(y)})">
   <title>${name}　生命 ${fmt(hp,1)}　位置 (${fmt(x,1)}, ${fmt(y,1)})</title>
   ${act?`<path transform="rotate(${(1-act)*45})" d="M14 -4L23 0L14 4Z" fill="${color}" stroke="#102d34"/>`:""}
   <circle r="12" fill="#0d2632" stroke="#061f25" stroke-width="1.4"/>
   <circle r="11.7" fill="none" transform="rotate(-90)" stroke="${color}" stroke-width="2.6" pathLength="100" stroke-dasharray="${Math.min(hp,100)} 100"/>
   <circle r="8.6" fill="${color}"/><text text-anchor="middle" fill="#0c2c37" y="4.1" font-size="11.5" font-weight="700">${j%5+1}</text>
  </g>`;
 }).join("");
 return `<section class="field"><div class="fieldtop"><span class="letter">${letter[i]}</span><h3>${who}</h3><span class="points ${polarity(adv)}" title="当前优势">${signed(adv,1)}</span>
 <span class="mark ${!q.a&&s.outcome<0?"warm":""}">${q.a?(q.micro?choice(q.tag):"全员接管"):"终局 · "+result(s.outcome)}</span></div>
 <svg viewBox="0 0 520 424" role="img" aria-label="${who} 在 ${when(q.t)} 秒的位置，蓝方存活 ${bLive}，红方存活 ${rLive}">
 <defs><pattern id="mesh${i}" width="48" height="48" x="20" y="20" patternUnits="userSpaceOnUse"><path fill="none" d="M0 48V0H48" stroke="#34525a" stroke-width="1.1"/></pattern></defs>
 <rect x="20" y="20" width="480" height="384" stroke="#6d858c" stroke-width="1.5" fill="url(#mesh${i})"/>
 <path d="M260 20V404M20 212H500" stroke="#7c989f" opacity=".6" stroke-dasharray="3 6"/>
 <circle cx="260" cy="212" r="64" fill="#35555b" fill-opacity=".4" stroke="#94b8ba" stroke-width="1.4" stroke-dasharray="5 4"/>${zones}${units}</svg>
 <div class="fieldbottom">${[["蓝方生命",fmt(blue,1)],["红方生命",fmt(red,1)],["控制分",signed(q.c,2)],["蓝 / 红存活",bLive+" / "+rLive]].map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join("")}</div></section>`;
}
function snapshotNote(c,method){
 if(!c.cover)return "";
 const z=c.cover, live=z.live_count;
 const how={Protect:"直接固守",Base:"纯状态 S0",Plus:"状态加分 S+",Multi:"多图基础",Resource:"资源特征",Spatial:"空间特征",Fusion:"实时五问融合",OnlyPush:"持续推进",SnapRule:"可见规则",LocalMix:"规则历史拟合"};
 const why=method==="Route"?(z.guard_percent<20?"弱保护":live?"强保护且有余量":"强保护已耗尽"):"";
 return `<div class="note atcall"><b>提议来自${esc(how[c.source]||c.source)}</b>${why?" · "+why:""}<br>场上减伤 ${z.guard_percent}%，可用 ${live} 点${live?"，最近点余 "+z.nearest_charge+" 格":""}，蓝 / 红受护 ${z.blue_shelter} / ${z.red_shelter} 人。${live?"最近点前向投影 "+signed(z.toward/10,1)+"，离中心 "+fmt(z.radial/10,1)+"。":""}</div>`;
}
function flow(s,i){
 const q=s.states[Math.min(frame,s.states.length-1)],c=s.calls.findLast(x=>x.snap<=q.t);
 const at=$$("#registers section")[i];
 at.querySelectorAll("tbody tr").forEach((tr,j)=>tr.classList.toggle("current",j===c.id-1));
 const waiting=c.receive<0?("待送达"+(q.a?"":" · 局终")):c.receive>q.t?"待送达":
  (c.admission!=="accepted"?"拒绝 · "+way(c.admission):q.t<c.closed?"接收 · 待微策略":"接收 · "+closeName(c.resolution));
 const t=q.a?`<b>${choice(q.tag)}　</b>${currentNames[q.source]}${q.owner?" #"+q.owner:""}`:"已到终局";
 const live=q.urgent?[...q.urgent].reduce((n,x,j)=>n+ +(x==="1"&&q.p[3*j+2]>0),0):0;
 const mini=c.probes.length===5?`<p class="note">该次五问原始分数</p><div class="mini">${DATA.postures.map((p,k)=>`<div><span>${choice(p)}</span><strong>${fmt(c.probes[k],2)}</strong></div>`).join("")}</div>`:"";
 const values=c.values.length===5?`<p class="note">该次选取分数 · 选中项着色</p><div class="mini">${DATA.postures.map((p,k)=>`<div class="${p===c.tag?"chosen":""}"><span>${choice(p)}</span><strong title="${c.values[k]}">${fmt(c.values[k],3)}</strong></div>`).join("")}</div>`:"";
 return `<section>
  <h3>${letter[i]}　${t}</h3>
  <div class="actions">${q.a?`<code>${q.a}</code> <span>微策略 ${q.micro} 人 · 紧急 ${live} 人</span>`:"已停止决策"}</div>
  <div class="trend"><b>#${c.id}　${when(c.snap)} 秒发出${choice(c.tag)}</b><br><span class="note">${contextCN[c.mode]} · ${waiting} · ${c.probes.length} 次生成</span></div>
  <div class="note">发出时双方生命 ${n(c.obs[0])} / ${n(c.obs[1])}，相距 ${fmt(c.obs[4],1)}。同期规则会选择${choice(c.rule)}。</div>
  ${snapshotNote(c,i===0?pair.label:pair.ref)}${mini}${values}
  ${c.question?`<details class="question"><summary>查看实际题面与五项回答</summary><p lang="en">${esc(c.question)}</p>
   ${DATA.systems.map((system,j)=>`<details><summary>${choice(DATA.postures[j])} · ${esc(c.answers[j])}</summary><p lang="en">${esc(system)}</p></details>`).join("")}</details>`:""}</section>`;
}
function unitRows(s,i){
 const q=s.states[Math.min(frame,s.states.length-1)];
 const rows=Array.from({length:10},(_,j)=>{
  const [x,y,h]=q.p.slice(j*3,j*3+3);
  return ['<span class="mark '+(j<5?"":"warm")+'">'+(j<5?"蓝":"红")+(j%5+1)+'</span>',fmt(x,2),fmt(y,2),fmt(h,2),
     j>=5||!q.a||h<=0?"—":("·→↗↑↖←↙↓↘"[+q.a[j]]+" "+(q.urgent[j]==="1"?"接管":"微策略"))];
 });
 return "<section><h3>"+letter[i]+"　"+when(q.t)+" 秒</h3>"+table(["成员","横坐标","纵坐标","生命","动作与来源"],rows)+"</section>";
}
function unitView(){
 if($(".unitdetail").open)$("#unitRows").innerHTML=pair.sides.map(unitRows).join("");
}
function chart(){
 const width=Math.max(320,$("#advChart").clientWidth),height=215,left=48,right=24,bottom=32,top=15;
 const max=Math.max(25,Math.ceil(Math.max(...pair.sides.flatMap(s=>s.states.map(q=>Math.abs(score(q)))))/25)*25);
 const X=i=>left+(width-left-right)*i/ceiling,Y=a=>top+(height-top-bottom)*(.5-.5*a/max);
 const row=a=>`<path d="M${left} ${Y(a)}H${width-right}" stroke="${a?"#dbe3df":"#98a9a5"}" stroke-dasharray="${a?"2 5":"0"}"/><text x="${left-10}" y="${Y(a)+5}" text-anchor="end">${signed(a,0)}</text>`;
 const ticks=Array.from(new Set(Array.from({length:width<500?4:7},(_,j)=>Math.floor(ceiling*j/(width<500?3:6)))));
 const path=pair.sides.map((s,i)=>`<polyline fill="none" stroke="${tone[i]}" stroke-width="2.5" ${i?'stroke-dasharray="6 4"':""} points="${s.states.map((q,j)=>X(j)+","+Y(score(q))).join(" ")}"/>`).join("");
 const dots=pair.sides.map((s,i)=>frame<s.states.length?`<circle cx="${X(frame)}" cy="${Y(score(s.states[frame]))}" r="4" fill="${tone[i]}" stroke="white"/>`:"").join("");
 $("#advChart").innerHTML=`<svg role="img" aria-label="A 为实线，B 为虚线。每半秒记录蓝方优势，竖线指当前时刻。" viewBox="0 0 ${width} ${height}"><g fill="#526b6c" font-size="13">
 ${[max,0,-max].map(row).join("")}${ticks.map(t=>`<text text-anchor="middle" x="${X(t)}" y="${height-7}">${when(t*5)} s</text>`).join("")}
 <path d="M${X(frame)} ${top}V${height-bottom}" stroke="#445f63" stroke-dasharray="2 2"/>
 ${path}${dots}</g></svg>`;
}
function seek(value){
 frame=Math.min(ceiling,Math.max(0,Math.round(Number(value)||0)));
 bar.value=frame;
 $("#stamp").textContent=when(frame*5)+" / "+when(ceiling*5)+" s";
 bar.setAttribute("aria-valuetext",when(frame*5)+" 秒");
 $("#prev").disabled=frame===0;$("#next").disabled=$("#end").disabled=frame===ceiling;
 if(frame===ceiling)pause();
 $("#diffFlag").textContent=pair.first<0?"全局同动作":frame*5<pair.first?"首个不同动作在 "+when(pair.first)+" 秒":frame*5===pair.first?"本步动作首次不同":"首个不同动作已过";
 $("#diffFlag").classList.toggle("warm",frame*5===pair.first);
 $("#fields").innerHTML=pair.sides.map(draw).join("");
 $("#flow").innerHTML=pair.sides.map(flow).join("");
 chart();unitView();
}
function pause(){clearInterval(timer);timer=null;start.textContent=frame===ceiling?"重播":"播放";}
function go(t){pause();seek(t);pause()}
function toggle(){
 if(timer!==null){pause();return}
 if(frame===ceiling)seek(0);
 start.textContent="暂停";timer=setInterval(()=>seek(frame+1),500);
}
start.addEventListener("click",toggle);
bar.addEventListener("input",()=>go(+bar.value));
$("#prev").addEventListener("click",()=>go(frame-1));
$("#next").addEventListener("click",()=>go(frame+1));
$("#end").addEventListener("click",()=>go(ceiling));
$("#jump").addEventListener("click",()=>go(pair.first/5));
$("#registers").addEventListener("click",event=>{
 const hit=event.target.closest("[data-snap]");if(!hit)return;
 go(+hit.dataset.snap/5);$("#fields").scrollIntoView({block:"nearest"});
});
window.addEventListener("resize",()=>chart());
$(".unitdetail").addEventListener("toggle",unitView);
document.addEventListener("visibilitychange",()=>{if(document.hidden)pause()});
els.forEach((el,i)=>el.addEventListener("change",()=>selectPair(i)));
selectPair();pause();
