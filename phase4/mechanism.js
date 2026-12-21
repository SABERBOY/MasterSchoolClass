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

const timeLabels=["时间交互","姿态交互","仅首次 − S0","仅首次 − S+"];
const pairedTraining=["从不","首次","后续","一直"];
function repeated(){
 const orig=DATA.a2.filter(r=>r.unit==="scene"),repeat=DATA.a6;
 const timeRows=[];
 for(const [j,r] of repeat.entries()){
  let a=pairFor(orig,r.label,r.ref);
  if(!a){
   const neg=pairFor(orig,r.ref,r.label);
   a={...neg,delta:-neg.delta,lo:-neg.hi,hi:-neg.lo};
  }
  timeRows.push({...a,title:timeLabels[j]+" · A2"},{...r,title:timeLabels[j]+" · A6"});
 }
 $("#timingSummary").innerHTML='<div class="inset">时间交互从 '+pp(timeRows[0].delta,3)+' 变为 '+pp(timeRows[1].delta,3)+' 个百分点。改用 576 个新开局后，四项检验均未通过校正。A2 在 20 项中校正，A6 在预定的 4 项中校正。</div>';
 $("#timingPlot").innerHTML=dots(timeRows);
 $("#firstTime").innerHTML=countTable(DATA.prior);
 $("#nextTime").innerHTML=countTable(DATA.replication);
 const phases={early:"前 5 秒",late:"随后",full:"整局"};
 const contrasts=DATA.timeline.filter(x=>x.phase==="full");
 chooseHook("#timeContrast",contrasts.map((x,i)=>[String(i),curveLabel(x)]),k=>{
  const a=contrasts[+k],reverse=pairFor(DATA.sixSteps,a.ref,a.label);
  const b=pairFor(DATA.sixSteps,a.label,a.ref)||{...reverse,gain:reverse.loss,loss:reverse.gain};
  const cells=Object.keys(phases).map(key=>DATA.timeline.find(r=>r.phase===key&&r.label===a.label&&r.ref===a.ref));
  $("#scoreTime").innerHTML=table(["时段","原始伤害差","防护差","过量修正","控制分","优势差"],cells.map(r=>[phases[r.phase],...[r.gross,r.absorption,r.overkill,r.control,r.advantage].map(x=>signed(x,3))]));
  $("#timeTrace").textContent=`${n(b.pairs)} 局中，${n(b.first_tag)} 局提议不同，${n(b.first_action)} 局微动作不同。转胜 ${n(b.gain)}、失胜 ${n(b.loss)}，净胜差 ${signed(b.gain-b.loss,0)} 局。时段分与胜负均保留全部配对局。`;
 },String(contrasts.findIndex(r=>r.label==="FirstBonus"&&r.ref===S0)));
 const variables={source:"规则历史 − 问答历史",objective:"胜负目标 − 混合效用",bonus:"加分 − 不加分","source*objective":"历史 × 目标","source*bonus":"历史 × 加分","objective*bonus":"目标 × 加分","source*objective*bonus":"三项交互"};
 toggleSet("#trainFilter",[["A7","复验 · 576 个开局"],["A3","探索 · 128 个开局"]],v=>{
  const a7=v==="A7";
  const sets=a7?DATA.a7:DATA.a3.filter(x=>x.unit==="scene");
  const titles=[...pairedTraining.map(x=>x+"加分 · 换历史"),"规则历史时间交互","两种历史的交互差","规则首次 − 可见规则","规则首次 − 持续推进","规则一直 − 可见规则","规则一直 − 持续推进"];
  $("#trainChart").innerHTML=dots(sets.map((r,i)=>({...r,title:a7?titles[i]:(variables[r.label]||contrastName(r))})));
  if(a7){
   $("#trainingDetail").innerHTML=table(["规则历史 − 问答历史","总配对","提议不同","实际动作不同","转胜","失胜","净胜差"],sets.slice(0,4).map((r,i)=>{
    const b=pairFor(DATA.switches,r.label,r.ref);
    return [pairedTraining[i]+"加分",...[b.pairs,b.first_tag,b.first_action,b.gain,b.loss].map(n),signed(b.gain-b.loss,0)]
   }));
  }else $("#trainingDetail").innerHTML=countTable(DATA.a3groups);
  $("#trainNote").textContent=a7?"固定拟合结果后，规则历史在从不加分和仅首次加分时略占优。后续或一直加分时方向不确定。10 项检验共同校正。":"两类历史各自与两种目标和两种加分交叉，另有发送时规则作参照。主效应平均掉另两个因素。9 项开局检验加 2 项逐局检验共同校正，均未过门槛。";
 });
 $("#trainBands").innerHTML=table(["加分时机","差值，百分点","四项同时区间","落入 ±0.5","落入 ±1","落入 ±2"],DATA.bands.map((r,i)=>[pairedTraining[i],pp(r.delta,3),"["+pp(r.lo,3)+", "+pp(r.hi,3)+"]",...[r.within_half,r.within_one,r.within_two].map(x=>x?"是":"否")]));
}
if(DATA.replication)repeated();

function drawRefits(){
 const roles=["generator0","generator1"];
 const trials=DATA.sensitivity.filter(x=>roles.includes(x.role));
 const arm=v=>v===roles[0]?"从不加分":"一直加分";
 const fieldName=x=>x.scope==="all"?"全部条件":x.scope==="seed"?"PPO "+x.level:x.scope==="lag"?"延迟 "+fmt(x.level/10,1)+" 秒":"对手 · "+enemyCN[x.level];
 const names={Q0:"S0",Q1:"S+",L0:"规则历史 0",L1:"规则历史 +",F0:"F0",F1:"F+",Pair:"五问校准"};
 const fields=trials.filter(x=>x.role===roles[0]);
 const key=x=>x.scope+":"+x.level;
 chooseHook("#resampleScope",fields.map(x=>[key(x),fieldName(x)]),v=>{
  const summaries=trials.filter(x=>key(x)===v);
  const actual=DATA.freshFits.filter(x=>key(x)===v&&x.draw);
  if(summaries.length!==2||actual.length!==48)throw Error("抽样覆盖");
  const m=Math.max(1,...actual.map(x=>Math.abs(x.net)),...summaries.map(x=>Math.abs(x.original)));
  const bound=Math.ceil(m/5)*5;
  const px=x=>4+92*(bound+x)/(2*bound);
  $("#fitSpread").innerHTML=summaries.map((r,i)=>{
   const pts=actual.filter(x=>x.role===r.role).sort((a,b)=>a.net-b.net);
   const lanes=[];
   const marks=pts.map(x=>{
    const c=px(x.net);
    let row=lanes.findIndex(last=>c-last>4.1);
    if(row<0)row=lanes.length;
    lanes[row]=c;
    return `<i class="${polarity(x.net)}" style="left:${c}%;bottom:${8+row*12}px" title="第 ${x.draw} 份训练抽样，净胜差 ${signed(x.net,0)} 局"></i>`;
   });
   return `<div class="fitbox"><h3>${arm(r.role)}</h3><div><div class="fitstrip" style="height:${Math.max(50,lanes.length*12+14)}px">
    <b style="left:${px(r.original)}%" title="原训练集，净胜差 ${signed(r.original,0)} 局"></b>${marks.join("")}</div>
    <div class="fitticks"><span>−${bound}</span><span>0</span><span>+${bound}</span></div></div></div>`;
  }).join("");
  $("#fitRanges").innerHTML=table(["规则历史 − 问答历史","每对局数","原净胜差","最小 / 中位 / 最大","正 / 零 / 负次数","微动作不同局数中位"],summaries.map(x=>[
    arm(x.role),n(x.n),signed(x.original,0),[signed(x.low,0),signed(x.median,1),signed(x.high,0)].join(" / "),[x.positive,x.zero,x.negative].join(" / "),fmt(x.actions,1)]));
  $("#fitText").textContent=`横轴为净胜局数，金色线标出未重抽时的差。每个版本有相同的 ${n(summaries[0].n)} 局条件。多次重抽共用原训练集和评价开局，范围只表示敏感性，不能当作置信区间。`;
 },"all:all");
 function ranges(r,fn){return [r.low,r.median,r.high].map(x=>fn(x)).join(" / ")}
 $("#hostFits").innerHTML=table(["方法","原版后悔值","抽样后悔值 · 最小 / 中位 / 最大","相对原版改变提议的局等权比例"],Object.entries(names).map(([k,title])=>{
  const grab=m=>DATA.hostFits.find(x=>x.role===k&&x.metric===m),l=grab("loss");
  return [title,fmt(l.original,5),ranges(l,v=>fmt(v,5)),ranges(grab("share"),v=>pct(v))];
 }));
}
if(DATA.sensitivity)drawRefits();
else $("#refits").remove();

function factorView(){
 const rows=[S0,S1,F0,F1].map(k=>ofLabel(DATA.new,k));
 $("#factorTable").innerHTML=countTable(rows);
 const old=pairFor(DATA.a1pairs,S1,F0),clean=pairFor(DATA.a1pairs,F0,S0),same=pairFor(DATA.a1pairs,F1,S1),plus=pairFor(DATA.a1pairs,S1,S0);
 const d=r=>r.gain-r.loss;
 if(d(old)!==d(plus)-d(clean)||d(old)!==d(pairFor(DATA.a1pairs,F1,F0))-d(same))throw Error("分解不闭合");
 toggleSet("#factorMetric",[["win","胜率"],["advantage","终局优势"]],key=>{
  const source=DATA.factor.filter(r=>r.metric===key);
  const isWin=key==="win";
  $("#factorPlot").innerHTML=dots(source.map(r=>r.label.includes("-")?{...r,title:"交互 · 加分后 − 加分前"}:r),
      {unit:isWin?"百分点":"分",scale:isWin?100:1});
  $("#factorNote").textContent=isWin?
   `S+ 比 F0 多赢 ${d(old)} 局。纯状态加分带来的净胜差为 ${signed(d(plus),0)} 局，减去无加分时模型带来的 ${signed(d(clean),0)} 局，恰好得到 ${d(old)}。双方都加分后，F+ 相对 S+ 为 ${signed(d(same),0)} 局。两种同条件的模型差异均未达预设门槛。`:
   `加分使纯状态平均终局优势变化 ${signed(plus.advantage_delta)} 分，融合变化 ${signed(pairFor(DATA.a1pairs,F1,F0).advantage_delta)} 分。加分可能让更多对局刚好获胜，同时缩小平均分差。`;
 });
}
if(DATA.new)factorView();

function flowTable(rows){
 return table(["比较 − 参照","配对局","提议不同","姿态不同","微动作不同","轨迹相同","转胜","失胜","净胜差"],rows.map(r=>[
  contrastName(r),...[r.pairs,r.first_tag,r.first_posture,r.first_action,r.identical,r.gain,r.loss].map(n),signed(r.gain-r.loss,0)]));
}
if(DATA.pathways)$("#factorFlow").innerHTML=flowTable(DATA.pathways);
const tagText=y=>actionsCN[y]||y;
function partialInfo(){
 const base=DATA.sim.find(x=>x.label===F0),h=DATA.ambiguity,players=DATA.sim.filter(y=>!y.label.startsWith("Only"));
 if(!players.every(x=>x.Push===h.usable))throw Error("首问选择");
 $("#obsNote").textContent=`${h.scenes} 个开局 × 36 种条件，只有 ${h.questions} 种题面。七种决策器在 ${n(h.usable)} 个时刻均选推进。从原始送达前缀分出五姿态和动态规则，真实运行 ${n(h.branches)} 条分支及等量复验。上界只在五个姿态中计算。`;
 const fac={lag:"延迟",opponent:"对手",seed:"PPO"};
 function keyTitle(k){
  if(k==="observable")return "八项可见值";
  if(k==="text")return "相同题面";
  if(k==="scene+none")return "同一开局";
  return "开局 + "+k.split("+").slice(1).map(x=>fac[x]).join("、")
 }
 toggleSet("#infoFilter",[["u","混合效用"],["win","胜率"]],key=>{
  const r=DATA.info.filter(x=>x.metric===key),u=r[0],print=key==="win"?v=>pct(v,2):v=>fmt(v,5);
  $("#hiddenTable").innerHTML=table(["按哪些信息分格","分格数","共同最优格","无共同解的样本数","格内固定上界","逐条事后最优","差距"],
    r.map(x=>[keyTitle(x.known),n(x.cells),n(x.common),n(x.conflicts),print(x.best),print(x.oracle),print(x.lost)]));
  $("#obsDetail").textContent=`实际选推进得到 ${print(base[key])}，每个题面事后各挑一个姿态最多 ${print(u.best)}，每个条件都预知结局则为 ${print(u.oracle)}。共同最优指存在一个姿态能让格内所有样本同时达到各自的最大值。无共同解的样本数不能当作错误数。表中额外信息只用于诊断。`;
 });
 const actions=[...DATA.actions,"Rule"],rowName=([s,e,g])=>"PPO "+s+" · "+enemyCN[e]+" · "+fmt(g/10,1)+" 秒";
 function lines(keys,metric,attention=[]){
  return table(["送达条件",...actions.map(tagText)],keys.map(k=>{
   const x=DATA.openingGrid[k];
   return [rowName(x),...x[metric].map((v,i)=>{
    const tag=attention.includes(actions[i]);
    const value=metric===3?(v?"胜":"未胜"):metric===4?fmt(v,4):signed(v,1);
    return tag?`<b class="${v?'positive':'negative'}">${value}</b>`:value
   })]
  }));
 }
 let type=3,selected=0;
 const rs=DATA.openingPairs;
 function all(){
  const r=rs[selected],all=Object.keys(DATA.openingGrid).filter(k=>k.split("_")[1]===String(r.scene));
  if(all.length!==36)throw Error("36 种初始条件");
  all.sort((a,b)=>{const x=DATA.openingGrid[a],y=DATA.openingGrid[b];return x[0]-y[0]||x[1].localeCompare(y[1])||x[2]-y[2]});
  $("#allForks").innerHTML=lines(all,type);
 }
 chooseHook("#opposite",rs.map((r,j)=>[String(j),r.scene+" · 改变"+fac[r.factor]]),v=>{
  selected=+v;
  const r=rs[selected],o=DATA.openingStarts[r.scene];
  $("#oppInput").textContent=`第 ${selected+1} / ${rs.length} 例。蓝红方总生命 ${o.blue_hp} / ${o.red_hp}，存活 ${o.blue_alive} / ${o.red_alive}，间距 ${fmt(o.distance,1)}，最近防护点 ${fmt(o.pad_distance,1)}，生命差变化 ${o.hp_swing}，接近量 ${fmt(o.closing,1)}。两行使用同一题面。`;
  $("#oppositeTable").innerHTML=lines([r.first,r.second],3,[r.a,r.b]);
  $("#oppOutput").textContent=`仅改变${fac[r.factor]}，${tagText(r.a)}和${tagText(r.b)}的胜负互换。${r.common?"两种条件都能获胜的姿态还有"+r.common.split("|").map(tagText).join("、")+"。":"五姿态中没有一个能在这两个条件都赢。"}每个开局每项因素最多列一例，未胜包括平局。`;
  all();
 });
 toggleSet("#outcomeType",[["3","胜负"],["4","混合效用"],["5","短窗优势"],["6","终局优势"]],v=>{type=Number(v);all()});
 $("#singleRuns").innerHTML=table(["姿态","胜率","效用","平均后悔值","短窗优势","终局优势"],DATA.sim.filter(x=>x.label.startsWith("Only")).map(r=>[
   tagText(r.label.slice(4)),pct(r.win,2),fmt(r.u,5),fmt(r.u_regret,5),signed(r.short),signed(r.final)]));
}
if(DATA.openingGrid)partialInfo();

function representView(){
 const tabs=[["series","五个实验批次"],["without","依次排除一批"],["lag","按延迟"],["seed","按底层权重"],["opponent","按对手"],["seed+lag","按权重和延迟"]];
 const names={A1:"主对照",A2:"时机",A3b:"训练来源",A6:"时机复验",A10:"原版重拟合",all:"五批合并",without_A1:"不含 A1"};
 const scopeName=k=>k==="all"||k==="without_A1"?names[k]:k.startsWith("without_")?"不含 "+k.slice(8):k+" · "+names[k];
 function titleof(x){
  if(x.axis==="all")return scopeName(x.scope);
  if(x.axis==="opponent")return enemyCN[x.value];
  const v=String(x.value).split("+");
  return [x.axis.includes("seed")?"PPO "+v[0]:"",x.axis.includes("lag")?fmt(+v.at(-1)/10,1)+" 秒":""].filter(Boolean).join(" · ");
 }
 chooseHook("#poolCut",tabs,k=>{
  const rs=DATA.pooled.filter(x=>k==="series"?x.axis==="all"&&!x.scope.startsWith("without"):k==="without"?x.axis==="all"&&(x.scope==="all"||x.scope.startsWith("without")):x.axis===k&&x.scope==="all");
  $("#poolPlot").innerHTML=dots(rs.map(r=>({...winPoints(r),title:titleof(r)+" · "+n(r.scenes)+" 簇"})),{heading:"S+ − S0",digits:3});
 });
 const s=DATA.stability;
 $("#sampleNote").textContent=`A1 为 ${pp(s.observed)} 个百分点，其余 ${n(s.others)} 个开局为 ${pp(s.reference)} 点。从后者重抽 64 个开局，${n(s.draws)} 次中 ${n(s.at_or_above)} 次达到或超过 A1。该比例用于描述幅度，不能当作新检验的 p 值。`;
 const choices=DATA.actualPoints.filter(r=>r.cell==="both_win"),cells={both_win:"两方均胜",gain:"转胜",loss:"失胜",neither:"两方均未胜"};
 chooseHook("#marginSelect",choices.map((r,i)=>[i,scopeName(r.scope)+" · "+curveLabel(r)]),v=>{
  const a=choices[+v],rows=DATA.actualPoints.filter(r=>r.scope===a.scope&&r.label===a.label&&r.ref===a.ref);
  $("#accountTable").innerHTML=table(["按胜负分组","局数","占比","比较方得分","参照方得分","组内差","对整体的贡献"],rows.map(r=>[
   cells[r.cell],n(r.n),pct(r.fraction),signed(r.advantage),signed(r.baseline),signed(r.score),signed(r.contribution,3)]));
  $("#accountNote").textContent=`对所有局的平均终局优势差为 ${signed(a.all_delta,3)} 分。最后一列等于组内平均差乘该组占比。分组在赛后进行，只用于核对合计。`;
 });
}
if(DATA.pooled)representView();else $("#margins").remove();

function donorStudy(){
 const series=DATA.a5.map(r=>({...winPoints(r),holm:pairFor(DATA.correlated,r.label,r.ref).holm}));
 $("#donorPlot").innerHTML=dots(series);
 const k=pairFor(DATA.a5,"ScorePair","v9e"),s=pairFor(DATA.a5,S0,"ScorePair");
 const q=pairFor(DATA.a5,S1,"v9e"),p=pairFor(DATA.a1pairs,S1,S0);
 if(k.gain-k.loss+s.gain-s.loss+p.gain-p.loss!==q.gain-q.loss)throw new Error("decomposition");
 const f=r=>signed(r.gain-r.loss,0);
 $("#donorNote").textContent=`从原始五问换成五问校准，净胜差 ${f(k)} 局。接着换成 S0，净胜差 ${f(s)} 局。最后加上规则得到 S+，净胜差 ${f(p)} 局。三项之和等于 S+ 相对原始五问的 ${f(q)} 局。该顺序是对照组间的算术分解，不能单独证明中介效应。`;
 $("#donorPath").innerHTML=flowTable(DATA.donorDivergence);
 chooseHook("#kinPair",DATA.wins.map((r,i)=>[i,curveLabel(r)]),v=>{
  const r=DATA.wins[+v],p=DATA.physical.filter(x=>x.label===r.label&&x.ref===r.ref);
  const t={full:"整场",early:"前 5 秒",late:"其后"};
  $("#kinRows").innerHTML=table(["时间","原始伤害差","防护差","过量修正","控制分","平均优势差","蓝方受护次数差"],
   p.map(x=>[t[x.phase],...[x.gross,x.absorption,x.overkill,x.control,x.advantage,x.blue_covered].map(y=>signed(y,3))]));
  if(r.hp_net+r.control_net!==r.hits-r.base)throw new Error("winning identity");
  $("#kinCount").textContent=`配对 ${n(r.n)} 局，转胜 ${n(r.gain)} 局，失胜 ${n(r.loss)} 局。净胜差 ${signed(r.hits-r.base,0)} 局中，生命结局贡献 ${signed(r.hp_net,1)}，控制分贡献 ${signed(r.control_net,1)}。交换次序影响其中 ${n(r.discordant_orders)} 局的归属。`;
 },String(DATA.wins.findIndex(x=>x.label===S1&&x.ref==="v9e")));
}
if(DATA.correlated)donorStudy();else $("#donorResults").remove();
