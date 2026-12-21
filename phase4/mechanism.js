const S0="StateLikeFusion",S1="State",F0="Fusion",F1="FusionRule";
const ofLabel=(rows,k)=>rows.find(x=>x.label===k);
const pairFor=(rows,k,r)=>rows.find(x=>x.label===k&&x.ref===r);
const winPoints=(r)=>({...r,delta:r.win_delta,lo:r.win_lo,hi:r.win_hi});
const label4=k=>k==="Rule"?"发送时规则":label(k);
const curveLabel=r=>label4(r.label)+" − "+label4(r.ref);
function old(k){
 const rows=DATA.old.filter(x=>x.stage===k),base=rows[0],cross=rows[2];
 $("#oldPlot").innerHTML=dots(rows.map(winPoints));
 $("#oldMessage").innerHTML=`<strong>${k} · 每组 ${n(base.pairs)} 局。</strong> S+ 比原始五问多赢 ${n(base.gain-base.loss)} 局。保留五问分值并结合状态后，S+ 对 F0 的胜率差为 ${pp(cross.win_delta)} 个百分点。两个差值都包含 S+ 的额外规则加分。`;
}
toggleSet("#oldFilter",["N2","P2","Q"].map(x=>[x,x]),old);
function host(value){
 const [stage,host]=value.split("~");
 const keep=x=>x.stage===stage&&x.host===host;
 const rows=DATA.scored.filter(keep),support=rows[0];
 $("#support").textContent=`${stage} 上 ${n(support.games)} 局，${n(support.events)} 份可用机会。原始轨迹来自${label(host)}。在完全相同的送达前缀上查各个候选的真实终局。`;
 const fn=x=>x.label==="v9e"?"alt":x.label==="Rule"?"mute":"";
 $("#lossBars").innerHTML=barRows(rows.map(x=>[label4(x.label),x.loss,fn(x)]),Math.max(...rows.map(x=>x.loss))*1.05,"",5);
 $("#freqBars").innerHTML=barRows(rows.map(x=>[label4(x.label),100*x.Push/x.events,fn(x)]),100,"%",1);
 const mix=DATA.mix.filter(keep);
 const render=index=>{
  const r=mix[+index];
  $("#mixPlot").innerHTML=dots([["mix","姿态构成差"],["timing","局内时机差"],["value","合计效用差"]].map(([p,title])=>({title,delta:r[p+"_delta"],lo:r[p+"_lo"],hi:r[p+"_hi"]})),{unit:"效用",scale:1,digits:5,heading:curveLabel(r)});
  $("#mixNote").textContent=`构成差 ${signed(r.mix_delta,5)}，时机差 ${signed(r.timing_delta,5)}。正值有利于比较方。对照的是同一批可用机会，后续转回统一规则。`;
 };
 const sel=$("#mixSelect");options(sel,mix.map((r,j)=>[j,curveLabel(r)]),mix.findIndex(r=>r.label===S0&&r.ref==="v9e"));
 sel.onchange=()=>render(sel.value);render(sel.value);
}
chooseHook("#host",[["Z~Fusion","Z · F0"],["N2~v9e","N2 · 原始五问"],["N2~Fusion","N2 · F0"]],host);
function fixed(){
 const rows=DATA.fixed.filter(r=>r.label.startsWith("Only")||r.label==="SnapRule").sort((a,b)=>b.wins-a.wins);
 $("#fixedTable").innerHTML=countTable(rows);
 toggleSet("#fireFilter",[["constant","持续提议"],["borrow","借序列"]],k=>{
  const a=DATA.fire.filter(x=>x.label==="SnapRule"||x.label.startsWith(k==="constant"?"Only":"Sequence"));
  $("#fireTable").innerHTML=table(["方法","蓝方受护次数","原始伤害差","防护差","过量修正","控制分","平均终局优势"],a.map(r=>[label(r.label),fmt(r.blue_covered),...[r.gross,r.absorption,r.overkill,r.control,r.advantage].map(x=>signed(x))]));
 });
 $("#scriptTable").innerHTML=table(["借用来源","局数","截断局","延伸局","计划条数","实发条数","推进","固守"],DATA.scripts.map(x=>[label(x.label),...[x.games,x.clipped,x.padded,x.planned,x.issued,x.Push,x.Hold].map(n)]));
}
fixed();
const lease=DATA.lease[0],zr=DATA.anchor.filter(x=>x.stage==="Z"),z=pairFor(zr,S1,S0);
$("#firstNote").textContent=`在 Z 组，S+ 相对 S0 的整局差是 ${signed(z.gain-z.loss,0)} 胜。只在第一次分歧强制执行 2.5 秒再回到规则，${n(lease.used)} 个合格时刻中转胜 ${n(lease.gain)}、失胜 ${n(lease.loss)}。两者的作用时间和分母不同。`;
function overview(){
 const ref=DATA.old[0],loss=ofLabel(DATA.scored,"v9e"),cal=ofLabel(DATA.scored,"ScorePair"),push=ofLabel(DATA.fixed,"OnlyPush");
 showKPIs("#summary",[
  ["N2 · S+ 对原始五问",pp(ref.win_delta)+" 点","整局胜率差"],
  ["Z · 原始五问",fmt(loss.loss,5),"每局等权后悔值"],
  ["Z · 只校准分值",fmt(cal.loss,5),"同一批时刻的后悔值"],
  ["A5 · 持续提议推进",pct(push.win_fraction,2),n(push.games)+" 局 · 含门控与接管"]
 ]);
}
overview();
