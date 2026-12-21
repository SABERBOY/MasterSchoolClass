"use strict";
// The model and every alternative saw the same schedule. Unexposed matches stay in the denominator.
const scenes=DATA.contexts;
const desc4={Distress:"生命不足对方 65%，或净生命差降幅至少 30",Lead:"生命领先超过 70",Approach:"双方距离大于 10",Cover:"最近有效防护点近于 3.6",Close:"双方距离小于 5",Mid:"其余情境"};
const priors=["不加分","规则加分 0.02"],variantCN={Original:"原题",Anonymous:"去名称",NameOnly:"只留名称",Rotate:"说明错配",Numbers:"数值简写"};
const inCell=(a,k)=>a.find(r=>Object.entries(k).every(([key,v])=>r[key]===v));
const reference4={State:"纯状态",Lex:"阈值",Placebo:"无关分值",Raw:"原始五问"};
let bonus4=0,region4=scenes.includes(query4.get("context"))?query4.get("context"):"Cover";
let layer4="lagged",pool4="all",matrixId=[0,1];
const bArm=(name=region4,i=bonus4)=>name==="All"?DATA.full[i]:name+(i?"Rule":"Only");
const exposed=(name=region4)=>inCell(DATA.exposure,{context:name,bonus:bonus4});
const rate4=(x,y)=>y?pct(x/y,2):"—";
const range4=(x,a,b)=>x==null?"—":pp(x)+" ["+pp(a)+", "+pp(b)+"]";
const win4=r=>r.metric==="win"&&r.unit==="scene";
const sceneID=k=>scenes.find(x=>k===bArm(x));
const both4=k=>k===DATA.full[bonus4]||!!sceneID(k);
const scope4=k=>k==="All"?"全程":contextCN[k];
const value4=(k,cls=pool4)=>inCell(DATA.best,{label:k,class_id:cls});
const bar4=(caption,x,size)=>`<div><span>${caption}</span><strong>${n(x)}</strong><i><b style="width:${x/size*100}%"></b></i></div>`;

function selected4(){
 const x=exposed(),k=bArm();
 $("#sceneSet").innerHTML=scenes.map((name,i)=>{
  const t=exposed(name);
  return `<button type="button" aria-pressed="${region4===name}" data-id="${name}"><span>0${i+1} · ${pct(t.entered/t.pairs)} 触发</span><b>${scope4(name)}</b><small>${desc4[name]}</small><strong>${pp(t.itt)} 点</strong></button>`
 }).join("");
 $("#sceneTitle").textContent=scope4(region4)+" · "+priors[bonus4]+" · 净增 "+signed(x.win_delta,0)+" 胜";
 const replay=$("#seePair");
 replay.href=linked("replay",{stage:"B1",pair:k+"~"+DATA.states[bonus4],map:"p16d90"});
 $("#steps").innerHTML=[["全部配对",x.pairs],["实际触发",x.entered],["首份改选",x.first_different],
   ["任一次改选",x.proposal_change],["微动作变化",x.different_action],["胜与未胜互换",x.gain+x.loss]].map(([caption,amount])=>bar4(caption,amount,x.pairs)).join("");
 $("#impact").innerHTML=table(["转胜","失胜","全体胜率差","仅触发者差 [95% 区间]","五问请求","送达","实际首用","每局词元"],[
  [n(x.gain),n(x.loss),signedPoints(x.itt),range4(x.exposed_delta,x.lo,x.hi),n(x.paid),n(x.paid_received),n(x.paid_dispatched),fmt(x.paid_tokens/x.pairs,1)]
 ])+`<p class="note">${n(x.unexposed)} 局未触发。${n(x.entered)} 局实际触发中，${n(x.received_games)} 局至少收到一份该情境的模型提议，${n(x.dispatched_games)} 局真正用过。每份五问请求对应五次生成。</p><p class="note">首份改选指第一次进入该情境便选了另一姿态。各条长度的分母一致。实际动作变化后，${n(x.changed_world)} 对在半秒采样的状态摘要中有差异。</p>`;
 stratified4();
}
function stratified4(){
 const title={lagged:"延迟",actors:"微策略",foes:"对手"};
 const fields={lagged:"lag",actors:"seed",foes:"opponent"};
 const name=v=>layer4==="lagged"?fmt(v/10,1)+" 秒":layer4==="foes"?enemyCN[v]:"权重 "+v;
 const rs=DATA[layer4].filter(x=>x.context===region4&&x.bonus===bonus4);
 const k=fields[layer4];if(k!=="opponent")rs.sort((a,b)=>a[k]-b[k]);
 $("#layers").innerHTML=table([title[layer4],"配对","触发局数","实际用到局数","五问请求","改选局数","微动作差","转胜 / 失胜","胜率差，点","每局词元"],rs.map(t=>[
    name(t[k]),n(t.pairs),n(t.entered),n(t.dispatched_games),n(t.paid),n(t.proposal_change),n(t.different_action),n(t.gain)+" / "+n(t.loss),signedPoints(t.itt),fmt(t.paid_tokens/t.pairs,1)
 ]));
}
function compareCell(a,b){
 const k=bArm(scenes[a]),ref=bArm(scenes[b]),f=inCell(DATA.differences,{label:k,ref});
 if(f)return f;
 const r=inCell(DATA.differences,{label:ref,ref:k});
 return {...r,label:k,ref,delta:-r.delta,lo:-r.hi,hi:-r.lo}
}
function readDifference(i,j){
 matrixId=[i,j];const r=compareCell(i,j);
 $$("#matrix button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.ij===i+"-"+j)));
 $("#matrixRead").textContent=scope4(scenes[i])+" 减 "+scope4(scenes[j])+"　"+range4(r.delta,r.lo,r.hi)+" 个百分点，Holm p = "+pnum(r.holm)+"。"+(r.evidence==="insufficient"?"尚不足以确认方向。":"差异方向通过预设标准。");
}
function between4(){
 const g=DATA.targeted.filter(r=>win4(r)&&both4(r.label));
 $("#specific").innerHTML=dots(g.map(r=>({...r,title:scope4(sceneID(r.label))})),{heading:"相对 "+label(DATA.states[bonus4])+" 的胜率变化"});
 const levels=scenes.map(scope4),peak=Math.max(.001,...DATA.differences.map(x=>Math.abs(x.delta)));
 const content=levels.map((name,i)=>[name,...levels.map((col,j)=>{
   if(i===j)return "—";
   const v=compareCell(i,j).delta;
   const wash="rgba("+(v>=0?"37,147,123":"207,110,47")+","+(Math.abs(v)*.28/peak+.02)+")";
   return `<button type="button" style="--wash:${wash}" data-ij="${i}-${j}" aria-label="${name}减${col}，${pp(v)} 个百分点">${pp(v)}</button>`
 })]);
 $("#matrix").innerHTML=table(["行 − 列",...levels],content);
 readDifference(...matrixId);
 const k=DATA.nominated[DATA.states[bonus4]];
 const verdict=k?"入围独立复验的策略为 "+label(k)+"。入围本身不足以推荐部署。":"这项加分设置下没有策略同时过关。";
 $("#selection").innerHTML=`<p class="note"><b>复验门槛</b>　${verdict} 要求正向胜率证据、任一档延迟降幅不超过 3 点，首用与续用均无失效。各行最差延迟的差值如下。</p>`+table(levels,[scenes.map(a=>signedPoints(inCell(DATA.criteria,{label:bArm(a)}).worst_lag))]);
}
function replace4(){
 const value=$("#focus").value,k=bArm(value),which=DATA.comparisons.filter(t=>t.label===k);
 const ts=[...DATA.main,...DATA.targeted,...DATA.vsProxy,...DATA.vsBook].filter(win4);
 const budget=value4(k),book=inCell(DATA.reuse,{label:k});
 const paths={Mean:"情境均值",Proxy:"状态预测",State:"情境外用状态",Stored:"命中问答表",Unseen:"未命中用状态",Outside:"情境外用状态"};
 const apps=DATA.localDetails.filter(r=>["Mean"+k,"Proxy"+k,"Book"+k].includes(r.label));
 $("#localUsage").innerHTML=table(["替代方案","实际路径","涉及局数","提议","已送达","用到次数","用到局数"],apps.map(r=>[
  label(r.label),paths[r.source],n(r.games),n(r.issued),n(r.received),n(r.executed),n(r.games_used)]));
 const lines=which.map(r=>{
   const t=inCell(ts,{label:k,ref:r.ref});
   const title=r.ref.startsWith("Book")?"查表后回退 S":r.ref.startsWith("Proxy")?"代理分值":r.ref.startsWith("Mean")?"情境均值":label(r.ref);
   return [title,n(r.wins)+" / "+n(r.other),n(r.gain)+" / "+n(r.loss),n(r.identical),signedPoints(r.delta),range4(t.delta,t.lo,t.hi),esc(pnum(t.holm))]
 });
 $("#matches").innerHTML=`<p class="note">${scope4(value)} · ${priors[bonus4]} · 真实五问共 ${n(budget.requests)} 次，局内生成 ${n(budget.invocations)} 次。下表均为真实组减对应替代，区间按开局重抽，校正值来自各自原比较族。</p>`+
 table(["本地对照","真实胜 / 替代胜","转胜 / 失胜","同摘要","差，点","差 [边际 95%]","Holm p"],lines);
 $("#bookStats").innerHTML=table(["B1 真实五问","A1 旧题","未命中","旧题占比","对应词元","新题相对 S 改选"],[
  [n(book.calls/5),n(book.old_requests),n(book.new_requests),rate4(book.old_calls,book.calls),n(book.old_tokens),n(book.new_changed)]
 ])+`<p class="note">表中旧题与新题沿 B1 实际轨迹计算。另把旧题分值替换为历史答案，新题保留本次回答，逐局重演核对。以上旧题词元是潜在可省量，B1 仍全部实问。B8 的未命中改走纯状态，后续轨迹可以不同。</p>`;
}
function best4(){
 const which=["All",...scenes].map(k=>({...value4(bArm(k)),title:scope4(k)})),u=DATA.uncertainty;
 $("#envelope").innerHTML=dots(which,{heading:"真实减本地最佳"})+
   table(["触发范围","最佳固定对照","对照数","净增胜","差，点","去掉一个开局后的范围"],which.map(t=>[
    t.title,t.ref.split("|").map(label).join("、"),n(t.candidates),signed(t.net,0),signedPoints(t.delta),pp(t.drop_one_lo)+" 至 "+pp(t.drop_one_hi)
   ]));
 $("#uncertainty").textContent="最佳指在整批中胜局最多的固定方法，不按单局挑选。评分替代限定为均值、代理、查表三种。对 60 条差值按同一索引重抽 "+n(u.draws)+" 次后，取最大绝对偏差的 95% 分位点，同时带半宽 "+fmt(100*u.half_width,2)+" 个百分点。区间为补充精度分析。";
}

function full4(){
 const ts=DATA.main.filter(r=>r.unit==="scene"&&r.label===DATA.full[bonus4]);
 $("#core").innerHTML=`<p class="layer-title">全程问答 · ${priors[bonus4]} · 胜率差</p>`+dots(ts.filter(win4))+
   '<p class="layer-title">同一批对局 · 终局优势差</p>'+dots(ts.filter(r=>r.metric==="advantage"),{scale:1,unit:"分"})+
   '<p class="note">两种加分下的 6 项对照各做 3 项检验，合计 18 项校正。优势与胜率可以反向。下表的设计列数相同，正则化后的有效自由度仍可能不同。</p>';
 $("#capacity").innerHTML=table(["基础头","训练时刻","设计列数","矩阵秩","有效自由度"],DATA.capacity.map(t=>[label(t.label),n(t.rows),n(t.columns),n(t.rank),fmt(t.df)]));
 $("#fullTable").innerHTML=countTable(DATA.kinds.filter(r=>!DATA.contexts.some(c=>[bArm(c,0),bArm(c,1)].includes(r.label))));
 const titles=["S+ 减 S0","F+ 减 F0","加分与问答交互","状态 · 延迟差","状态 · 权重差","融合 · 延迟差","融合 · 权重差"];
 $("#replicate").innerHTML=dots(DATA.contrast7.map((r,i)=>({...r,title:titles[i]})));
}
function first4(){
 const ref=$("#judge").value;
 const selected=DATA.branches.filter(r=>r.bonus===bonus4&&r.ref===ref);
 const lines=scenes.map(context=>inCell(selected,{context}));
 const one=r=>inCell(DATA.support,{bonus:bonus4,context:r.context});
 $("#single").innerHTML=table(["情境","首次触发","共同可行","改选","转胜 / 失胜","胜率差 [95%]，点","效用差 [95%]"],lines.map(r=>[
   scope4(r.context),n(one(r).entries),n(r.used),n(r.different),n(r.gain)+" / "+n(r.loss),range4(r.win_delta,r.win_lo,r.win_hi),
   r.u_delta==null?"—":signed(r.u_delta,4)+" ["+signed(r.u_lo,4)+", "+signed(r.u_hi,4)+"]"
 ]));
 const q=inCell(DATA.support,{context:region4,bonus:bonus4}),a=inCell(lines,{context:region4});
 $("#excluded").innerHTML=`<p class="note">${scope4(region4)} · ${priors[bonus4]}。${n(q.entries)} 次首次触发中，${n(q.ended)} 次未送达，${n(q.preemption)} 次完全被抢占，${n(q.precondition)} 次未过前置条件。${n(q.matched)} 个起点实跑分支，其中 ${n(a.used)} 个五选项均可行。效用差与胜率差分别计量，均为融合减${reference4[ref]}。</p>`;
 const keys=["Surround","Push","Flank","Hold","Retreat"];
 const w=DATA.potential.filter(r=>r.context===region4&&r.bonus===bonus4);
 $("#effects").innerHTML=table([scope4(region4)+" · 首份","胜率","后悔值",...keys.map(k=>actionsCN[k])],w.map(r=>[
   r.label==="Fusion"?"融合":reference4[r.label],pct(r.win,2),fmt(r.loss,5),...keys.map(k=>n(r[k]))
 ]));
 const modes={early:"前 5 秒",late:"之后",full:"全局"},parts=DATA.physical.filter(t=>t.label===bArm()&&t.ref===DATA.states[bonus4]);
 $("#parts").innerHTML=table(["时段","原始伤害","防护减伤","过量伤害","控制","合计"],parts.map(t=>[modes[t.phase],...["gross","absorption","overkill","control","advantage"].map(k=>signed(t[k],3))]));
 const cols={none:"统一选择",lag:"延迟",seed:"权重",opponent:"对手"};
 $("#transfer").innerHTML='<p>只取无加分、开局时远距接敌的一次完整机会。按 A1 已冻结的分组与选择，在 B2 按条件查表，对照 A1 冻结的统一选择。此项使用额外信息来检验题面限制，与 B8 文本查表不同。</p>'+
 table(["附加信息","机会","改选","转胜 / 失胜","胜率差 [95%]，点","效用差"],DATA.transfer.map(t=>[
   t.known.split("+").map(x=>cols[x]).join(" + "),n(t.n),n(t.changed),n(t.gain)+" / "+n(t.loss),range4(t.win_diff,t.win_lo,t.win_hi),signed(t.u_diff,4)
 ]));
}
function words4(){
 const info=DATA.wordStats,name=$("#readout").value,isRaw=name==="Raw";
 $("#language").textContent="每个开局、情境和加分设置最多取一个可行时刻，共 "+n(info.cases)+" 个。原题与四种改写共 "+n(info.questions)+" 次生成。重问原题，相对 B1 有 "+n(info.source_score_mismatch)+" 个分值不一致，原始选择改变 "+n(info.raw_mismatch)+" 次，融合改变 "+n(info.fusion_mismatch)+" 次。";
 const modelRows=rs=>table(["问法","时刻","分值平均绝对差","改选数","最多姿态占比","分支胜率","平均后悔值","总词元"],rs.map(t=>[
   variantCN[t.variant],n(t.n),fmt(t.mae,4),n(t[name+"_changed"]),pct(t[name+"_largest"]),pct(t[name+"_win"],2),fmt(t[name+"_regret"],5),n(t.tokens)
 ]));
 $("#wordAll").innerHTML=modelRows(DATA.interventions);
 $("#wordEffects").innerHTML=dots(DATA.wordDecisions.filter(r=>r.method===name).map(t=>({...t,title:variantCN[t.variant]+" − 原题"})),{unit:"效用",scale:1,digits:4,heading:isRaw?"直接取最高分":"经融合后选择"});
 $("#wordTitle").textContent=scope4(region4)+" · "+priors[bonus4]+" · "+(isRaw?"原始五问":"融合");
 const cell=DATA.byCell.filter(t=>t.bonus===bonus4&&t.context===region4);
 $("#wordCell").innerHTML=cell.length?modelRows(cell):"<p>本格没有可用的完整时刻。</p>"
}
function all4(){
 selected4();between4();replace4();best4();full4();first4();words4();
}
function init4(){
 const summary=DATA.uncertainty;
 showKPIs("#summary",[["开局",n(summary.scenes),"每种方法 3,456 局"],["闭环实战",n(summary.games),"62 组共用相同条件"],["模型与本地比较",n(summary.contrasts),"控制后的成对胜率差"],["文本干预生成",n(DATA.wordStats.questions),"单列，未计入实战成本"]]);
 options($("#judge"),Object.entries(reference4),"State");
 options($("#readout"),[["Fusion","融合排序"],["Raw","直接取最高分"]],"Fusion");
 options($("#focus"),["All",...scenes].map(k=>[k,scope4(k)]),query4.has("context")?region4:"All");
 $("#judge").onchange=first4;$("#readout").onchange=words4;$("#focus").onchange=replace4;
 $("#sceneSet").onclick=e=>{
   const t=e.target.closest("button");if(!t)return;
   region4=t.dataset.id;$("#focus").value=region4;all4();
   $("#sceneSet [aria-pressed=true]").focus({preventScroll:true});
 };
 $("#matrix").onclick=e=>{const t=e.target.closest("button");if(t)readDifference(...t.dataset.ij.split("-").map(Number))};
 toggleSet("#breakSet",[["lagged","按延迟"],["actors","按权重"],["foes","按对手"]],x=>{layer4=x;stratified4()});
 toggleSet("#pool",[["all","全部对照"],["scores","三种替代"]],x=>{pool4=x;best4()});
 toggleSet("#policy",priors.map((x,i)=>[String(i),x]),x=>{bonus4=+x;all4()},query4.get("bonus")==="1"?"1":"0");
}
init4();
