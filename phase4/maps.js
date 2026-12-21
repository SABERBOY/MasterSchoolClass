"use strict";
const allMaps=DATA.maps;
Object.assign(shortLabels,{ResourceF:"资源融合",ProxyFusion:"状态代理",MapF:"读图 F",GuardMapF:"读图适配 F"});
const fourTexts={Original:"原文",Resource:"仅加资源",Position:"仅加位置",Both:"同时加入"};
const prettyMap=k=>mapCN[k]||k;
const mapKind=z=>z.kind==="range"?(z.geometry===0?"复验基准":"新参数复验"):z.kind==="held"?"留出图":z.kind==="training"?"源图":z.geometry===0?"坐标基准":"布局复验";
const capMap=z=>z.capacity.reduce((a,b)=>a+b,0);
const tileName=(x,y)=>"("+x+", "+y+")";
const spatialDistance=(m,n)=>Math.hypot(m[0]-n[0],m[1]-n[1]);
function pitch4(key){
 const z=allMaps[key],X=x=>240+x*16,Y=y=>192-y*16;
 const grid=Array.from({length:10},(_,i)=>i<5?`M${80*(i+1)} 0v384`:`M0 ${192+(i-7)*80}h480`);
 const pads=z.sites.map(([x,y],i)=>{
   const c=z.capacity[i],tone=c?"#f5ca6f":"#b7cacf";
   return `<g transform="translate(${X(x)} ${Y(y)})"><title>防护点 ${i+1} · 坐标 ${tileName(x,y)} · ${c} 格</title>
   <circle r="${16*DATA.radius}" fill="${tone}" fill-opacity="${c?.25:0}" stroke="${tone}" stroke-width="1.8" ${c?"":'stroke-dasharray="3 4"'}/>
   <text fill="${c?"#fff0b7":tone}" y="6" font-size="20" text-anchor="middle" font-weight="650">${c}</text></g>`;
 }).join("");
 return `<div class="ground"><svg viewBox="0 0 480 384" role="img" aria-label="${prettyMap(key)} · ${capMap(z)} 格 · 承伤 ${z.damage}%">
  <path d="${grid.join(" ")}" fill="none" stroke="#467174" stroke-width=".85" opacity=".5"/>
  <circle cx="240" cy="192" r="64" fill="#75bfc7" fill-opacity=".17" stroke="#86cbd0" stroke-width="1.2" stroke-dasharray="6 4"/>
  <path d="M234 192h12M240 186v12" fill="none" stroke="#e0f3f2" stroke-width="1.5"/>${pads}</svg></div>
  <div class="map-stat"><div>使用范围<b>${mapKind(z)}</b></div><div>总格数<b>${n(capMap(z))}</b></div><div>承伤<b>${z.damage}%</b></div></div>`
}
function mapView4(){
 const k=$("#leftMap").value,j=$("#rightMap").value,z=allMaps[k],y=allMaps[j];
 $("#lPitch").innerHTML=pitch4(k);$("#rPitch").innerHTML=pitch4(j);
 const r=z.sites.map((v,i)=>spatialDistance(v,y.sites[i]));
 const moved=r.filter(a=>a>0).length,slots=z.capacity.filter((v,i)=>v!==y.capacity[i]).length;
 const code=[moved?"坐标":"",slots?"格数":"",z.damage!==y.damage?"承伤":""].filter(Boolean);
 const msg=code.length?"改变了"+code.join("、")+"。":"两个配置的几何与资源相同，仍需核对各实验是否使用同一批开局。";
 $("#deltaMap").textContent="从左到右，"+msg+` ${moved} 个点移动，${slots} 个点的格数变化，承伤变化 ${signed(y.damage-z.damage,0)} 个百分点。`;
 $("#positions").innerHTML=table(["防护点","左图坐标","右图坐标","移动距离","左 / 右格数","左 / 右距场心"],z.sites.map((v,i)=>[
   n(i+1),tileName(...v),tileName(...y.sites[i]),fmt(r[i],2),z.capacity[i]+" / "+y.capacity[i],
   fmt(Math.hypot(...v))+" / "+fmt(Math.hypot(...y.sites[i]))
 ]));
 $$("#examplesMap button").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.pair===k+"~"+j)))
}
function mapControls4(){
 const majors=DATA.training.concat(DATA.held);
 const all=majors.concat(DATA.stress.flat(),DATA.ranges.flat()).map(k=>[k,mapKind(allMaps[k])+" · "+prettyMap(k)]);
 const selected=(key,fallback)=>Object.hasOwn(allMaps,query4.get(key))?query4.get(key):fallback;
 options($("#leftMap"),all,selected("from",DATA.old[0]));
 options($("#rightMap"),all,selected("to",DATA.held[0]));
 const presets=[["只移动 · 前突",DATA.old[0],DATA.held[0]],["只移动 · 纵深",DATA.old[0],DATA.held[2]],
   ["只改承伤",DATA.held[0],DATA.held[1]],["只改容量",DATA.stress[1][0],DATA.stress[1][2]],
   ["位置和资源都变",DATA.old[0],DATA.held[3]],["新数值与新坐标",DATA.ranges[0][0],DATA.ranges[1][3]]];
 $("#examplesMap").innerHTML=presets.map(([v,k,j])=>`<button type="button" class="button" data-pair="${k}~${j}">${v}</button>`).join("");
 function move([k,j]){$("#leftMap").value=k;$("#rightMap").value=j;mapView4()}
 $("#examplesMap").onclick=e=>{const el=e.target.closest("button");if(el)move(el.dataset.pair.split("~"))};
 $("#reverseMap").onclick=()=>move([$("#rightMap").value,$("#leftMap").value]);
 for(const key of ["#leftMap","#rightMap"])$(key).onchange=mapView4;
 mapView4()
}
mapControls4();


const optionNames4={Strong:"仅强保护",Margin:"价值接近",Extend:"强保护与扩展",Forecast:"预测扩展"};
const legendKeys4={BT:"行为树",Push:"原生推进",Rule:"原生规则"};
const mapCols4=ids=>ids.map(k=>[k,prettyMap(k)]);
const mapPick4=(id,name)=>`<label class="mapPick"><span>${name}</span><select id="${id}"></select></label>`;
const interval4=(r,k="cross",scale=100,dec=2)=>"[ "+signed(scale*r[k+"_lo"],dec)+", "+signed(scale*r[k+"_hi"],dec)+" ]";
const ruleTitle4=k=>optionNames4[k]+" · "+k;
function source4(){
 const v=DATA.source,g=v.selection,hit=g.criteria.find(r=>r.method===g.chosen);
 const fits=v.eligibility.map(r=>{
  const s=v.support.find(y=>y.profile===r.profile&&y.collector===r.label);
  const mix=v.mix.find(y=>y.profile===r.profile&&y.collector===r.label);
  return [prettyMap(r.profile),label(r.label),n(r.requests),n(r.ended),n(r.preemption),n(r.precondition),n(r.matched),n(s.usable),n(mix.games),pct(mix.weight)]
 });
 return `<section class="paper pad chapter" id="training">
 <p class="eyebrow">C0 至 C2　源图上的训练与选择</p>
 <h2>${g.passed?"源图选中"+ruleTitle4(g.chosen):"四个候选未过关，按约定保留强保护诊断"}</h2>
 <p>五个源条件、两种收集器各占 10% 训练权重。从 ${n(v.counts.cases)} 个候选时刻分别实跑五种姿态与动态规则，共 ${n(v.counts.branches)} 条分支，保留 ${n(v.counts.usable)} 个完整时刻。每条分支另做重复核对。</p>
 <details><summary>预试中的保护与格数怎样核对？</summary>
 <p>逐批核对串行、三路并行及各自的回复复演。第二个播放器另外计数，逐发还原 215,333 次命中。每种方法在每个源配置有 144 局。一次受保护的命中可能和同一时间步的其他命中共用最后一格。</p>
 ${table(["源图","收集器","总命中","蓝受保护","红受保护","实扣","并发差额","耗尽局"],v.pilot.map(r=>[prettyMap(r.profile),label(r.label),...["checked_hits","blue_covered","red_covered","spent","excess","empty"].map(k=>n(r[k]))]))}
 <p class="note">受保护次数按受击方统计，双方合计等于实扣格数加并发差额。预试只有四个开局，供程序核对。</p></details>
 <details><summary>查看训练时刻筛选和三个直接输出头</summary>
 ${table(["源图","收集器","提议","已终局","抢占","不满足条件","可分支","可拟合","对应局","权重"],fits)}
 <p>多图基础沿用 66 列状态项。资源特征加减伤、余格、有效点数、双方在防护内的人数，共 136 列。空间特征再加防护点投影与距中心的距离，共 171 列。无有效点时都回到 S0。新增输入与容量变化在此同时发生。</p></details>
 <details><summary>单次决策在未见过的源图上会退化多少？</summary>
 <p>仅用 C1 实跑的分支诊断。32 个开局分为 4 折，每轮排除整批 8 个开局，再改变另外 24 个开局的训练地图。表中为相对于同一机会最佳固定姿态的效用损失，越低越好。</p>
 ${table(["方法","五种配置","四种 · 见过","四种 · 未见","布局未见","四种配置差"],["Multi","Resource","Spatial"].map(k=>{
  const r=["all_five","seen_four","unseen_four","unseen_geometry"].map(x=>v.foldMeans.find(y=>y.label===k&&y.view===x));
  return [label(k),...r.map(y=>fmt(y.regret,5)),signed(r[2].regret-r[1].regret,5)]
 }))}
 <p>“四种 · 见过”保留目标配置，每次去掉其余一种，再平均四份结果。“四种 · 未见”只去掉目标，末列正值代表未见时损失增大。隐藏整个原坐标布局会同时排除三种配置，训练量也会变小。这 84 个模型只用于诊断。</p>
 ${table(["被测配置","方法","四种 · 见过","四种 · 未见","差值","越界比例","回退比例"],v.foldMaps.filter(r=>r.view==="unseen_four").map(r=>{
  const a=v.foldMaps.find(s=>s.view==="seen_four"&&s.profile===r.profile&&r.label===s.label);
  return [prettyMap(r.profile),label(r.label),fmt(a.regret,5),fmt(r.regret,5),signed(r.regret-a.regret,5),pct(r.outside,1),pct(r.fallback,1)]
 }))}
 <p class="note">越界以未见该图时新增的资源或位置字段超出训练期范围为准，按时刻在各局的训练权重计。多图基础没有新增字段。回退表示没有有效防护点，直接沿用 S0。</p>
 <h3>单项没有越界，两项组合可能从未出现</h3>
 <p>事后核查原图的减伤比例与最近点剩余格数。拿掉原图，其余地图中只有稀缺图的减伤相同，且它只剩一格。下表逐方法显示保留原图和拿掉原图时的后悔值。加权影响相加等于该方法在原图的四配置差额。</p>
 ${table(["模型","配对字段","时刻数","加权占比","保留原图","拿掉原图","加权影响"],v.supportGap.filter(r=>r.profile==="base"&&r.cases).map(r=>[label(r.label),r.support==="pair_seen"?"见过组合":"只见过单项",n(r.cases),pct(r.mass,2),fmt(r.seen,5),fmt(r.absent,5),signed(r.contribution,5)]))}
 <p class="note">数据覆盖与损失一同变化，不能直接认定组合缺失是唯一原因。稀缺图虽然这对数值全都见过，隐藏该图后仍有损失。</p></details>
 <h3>五个源条件上的净胜局数</h3>
 <p class="note">每格与 S0 配对 1,152 局。只要有一个条件低于 −2 点或存在无效执行，就失去资格。通过后依次比较等权平均、最差一图、触发次数及预先锁定的顺序。最差一图和平均值为胜率差，单位是百分点。</p>
 ${table(["候选",...DATA.training.map(prettyMap),"平均","最差一图","触发","资格"],g.criteria.map(r=>[ruleTitle4(r.method),...DATA.training.map(m=>signed(r.net[m],0)),signedPoints(r.mean),signedPoints(r.worst),n(r.triggers),r.eligible?(r===hit?"选中":"通过"):"未通过"]))}
 <details><summary>四个候选如何决定固守</summary><p>都要求有活跃防护点。用 H 表示发送时规则原本选固守，用 M 表示空间特征给固守的分值减去另外四项中的最高分。</p>
 <ul><li>仅强保护要求 H 且减伤至少 20%。</li><li>价值接近要求 H 且 M ≥ −0.02。</li>
 <li>强保护与扩展满足仅强保护就触发。另允许双方距离 ≤ 10、最近点距离 &lt; 3.6、M ≥ 0.02。</li>
 <li>预测扩展满足价值接近就触发。另允许双方距离 ≤ 10、最近点距离 &lt; 5、M ≥ 0.02。</li></ul>
 <p>保留固守只看 H。适配版用冻结候选决定是否固守。触发时跳过问答，仍接受延迟和门控。未触发时分别沿用 S0 或 F0。留出结果不会用于重选。</p></details>
 <div class="row"><h3>选型中的全部 12 个本地对照</h3>${mapPick4("qualifierMap","源条件")}</div>
 <div id="qualifierRows"></div></section>`
}
function finalMaps4(){
 const a=DATA.target;
 const all=Object.values(a.decision);
 const summary=all.map(r=>[contrastName(r),r.source_eligible?"通过":"未过",r.positive?"通过":"未过",pp(r.weakest),n(r.invalid),r.passed?"达到":"未达到"]);
 const top=all.filter(r=>r.passed).map(r=>label(r.label));
 const heading=top.length?top.join("、")+"达到预设迁移判据":"两种适配方案都未满足全部判据";
 return `<section class="paper pad chapter" id="test">
 <p class="eyebrow">C3　冻结后在新开局检验</p><h2>${heading}</h2>
 <p>先平均前突布局的两种承伤，再让前突、纵深和错位各占三分之一。每个开局带 36 个匹配条件。区间按 32 个开局重抽，只适用于本次固定布局。</p>
 ${dots(a.tests)}
 <p class="note">主检验共 10 项，统一作 Holm 校正。图中着色表示校正后 p &lt; 0.05 且边际区间与点估计同向。正值有利于左侧。</p>
 <h3>按事先定义的工程判据复核</h3>
 ${table(["对照","源图资格","留出增益","最差条件，点","无效执行计数","综合判断"],summary)}
 <p class="note">最差条件检查四个目标和三个旧条件，共七个。下限为点估计 −2 个百分点。无效执行含 E2 和持续执行无效，两者均须为零。通过表示缓解本组条件的迁移问题，不能保证所有新地图都有效。</p>
 <div class="row"><h3>逐图原始计数与真实成本</h3>${mapPick4("targetMap","实战配置")}</div>
 <div id="targetRows"></div>
 <details><summary>比较留出布局等权结果与实际调用</summary>${table(["方法","胜率","终局优势","每局提议","实际派发","生成次数","每局词元","未用词元","软拒"],a.levels.filter(r=>r.scope==="macro").map(r=>[label(r.label),pct(r.win,2),signed(r.advantage),fmt(r.issued),fmt(r.executed),fmt(r.invocations),fmt(r.tokens,1),fmt(r.not_used_tokens,1),fmt(r.soft)]))}
 <p>显示每局均值。只保留固守的融合组仅在留出布局运行。若适配与仅强保护的判断完全相同，两次运行只作重复检查。</p></details>
 </section>
 <section class="paper pad chapter" id="diagnose"><p class="eyebrow">C3 / C4　区分判胜、交火与触发</p>
 <div class="row"><h2>把移动防护点和改变承伤拆开</h2>${mapPick4("mapContrast","预设与补充配对")}</div>
 <div id="mapDetails"></div>
 <h3>防护规则实际改变了几局？</h3>
 <p class="note">进入一次以上按一局算。触发后仍有提议不变、被抢占、没有派发或底层动作相同的情况。局数与提议次数请分开读。</p>
 ${mapPick4("protectPair","触发方案")}<div id="protectRows"></div>
 </section>`
}
function renderContrast4(value){
 const [k,b]=value.split("~"),a=DATA.target,has=r=>r.label===k&&r.ref===b;
 const p=a.pairs.filter(has),valueFor=m=>p.find(r=>r.profile===m);
 const rows=DATA.evaluation.map(valueFor).filter(Boolean);
 const z=a.details.filter(has),caption={macro:"三种留出布局等权",position:"只移位置的两图平均",Delta:"前突，两档承伤",Deep:"纵深",Stagger:"错位",strong_minus_weak:"前突 · 强减弱的增益差"};
 const bars=z.map(r=>({title:caption[r.scope],delta:r.delta,lo:r.lo,hi:r.hi}));
 $("#mapDetails").innerHTML=`<p>下表均为左减右，每行匹配 ${n(rows[0].n)} 局。转胜与失胜各计一次。保护列按蓝方、红方分别列出每局受保护的命中次数差。</p>
 ${table(["配置","转胜","失胜","胜率差，点","生命差","控制差","终局优势差","蓝方保护","红方保护","每局词元差"],rows.map(r=>[prettyMap(r.profile),n(r.gain),n(r.loss),signedPoints(r.win),signed(r.hp),signed(r.control),signed(r.advantage),signed(r.blue_covered),signed(r.red_covered),signed(r.tokens,1)]))}
 <h3>相同对照换个汇总范围</h3>${dots(bars,{heading:"汇总范围"})}
 <p class="note">上图为描述性区间。只移位置的两图都与主图容量和承伤相同。最后一行取前突布局中两种策略的胜率差，再计算强保护条件相对弱保护的变化。</p>
 <details><summary>单个策略换图后变化了多少</summary>
 ${table(["方法","参照地图","当前地图","胜率变化，点","优势变化","防护格消耗变化","词元变化"],a.change.filter(r=>[k,b].includes(r.label)).map(r=>[label(r.label),prettyMap(r.ref_map),prettyMap(r.profile),signedPoints(r.delta),signed(r.advantage),signed(r.spent),signed(r.tokens,1)]))}
 <p>保持同一种方法，当前地图减参照地图。仅在两图都有实测时列出。两种方法的胜率在同一张图上可能同时变动。</p></details>`
}
function heldInteractions4(){
 const a=DATA.target;
 chooseHook("#qualifierMap",mapCols4(DATA.training),k=>{$("#qualifierRows").innerHTML=countTable(DATA.source.arm.filter(r=>r.profile===k))});
 chooseHook("#targetMap",mapCols4(DATA.evaluation),k=>{$("#targetRows").innerHTML=countTable(a.groups.filter(r=>r.profile===k))},DATA.held[0]);
 const ids=rows=>Array.from(new Map(rows.map(r=>[r.label+"~"+r.ref,contrastName(r)])));
 chooseHook("#mapContrast",ids(a.pairs),renderContrast4,"GuardF~Fusion");
 chooseHook("#protectPair",ids(a.effects),k=>{
  const list=a.effects.filter(r=>r.label+"~"+r.ref===k);
  $("#protectRows").innerHTML=table(["配置","对数","触发局","提议改变局","动作改变局","触发次数","实际派发次数","转胜","失胜","节省词元"],list.map(r=>[prettyMap(r.profile),n(r.games),n(r.exposed),n(r.different_proposal),n(r.different_action),n(r.triggers),n(r.executed),n(r.gain),n(r.loss),n(r.base_tokens-r.tokens)]))
 },"GuardF~Fusion")
}


const stressFactors4={all:"四种资源等权",cap4_d90:"4 格 · 承伤 90%",cap4_d55:"4 格 · 承伤 55%",cap16_d90:"16 格 · 承伤 90%",cap16_d55:"16 格 · 承伤 55%",strong:"增强减伤",capacity:"增加容量",interaction:"容量与减伤交互",strong4:"4 格时增强减伤",strong16:"16 格时增强减伤",capacity90:"承伤 90% 时增容",capacity55:"承伤 55% 时增容"};
const fieldPart4={held:"24 个新布局",anchor:"原坐标",shift:"新布局减原坐标"};
function fieldBody4(){
 const d=DATA.field,s=d.settings;
 return `<section class="paper pad chapter" id="stress">
 <p class="eyebrow">C5　随机布局 × 成对资源条件</p><h2>在 24 种额外布局上检查稳定性</h2>
 <p>原坐标单列作参照。每个布局用同一批 24 个开局，每种配置每组 ${n(s.per_cell)} 局。这里只运行 8 个本地方法，不使用模型回答。每个条件的两组都实际跑过。</p>
 <div class="mapForm">${mapPick4("fieldContrast","比较方法")}${mapPick4("fieldSlice","对手、微策略或延迟")}</div>
 <div id="fieldSummary" aria-live="polite"></div>
 <div class="stressInteract"><div><div class="matrixButtons" id="matrixCells"></div>
 <div class="note">格内为胜率差，单位是百分点。青绿为正、橙红为负，颜色深度按绝对值截到 10 点。点击格子查看该配置。</div></div><div id="focusField"></div></div>
 <h3>将位置、强度和容量分开计算</h3>
 <p class="note">区间只使用全体对手、微策略和延迟。分层选择只影响上方矩阵。新布局与原坐标取相同开局，差值按对应位置配对。增强减伤指承伤从 90% 降至 55%，增容指单点 4 格变为 16 格。</p>
 <div class="mapForm">${mapPick4("fieldPart","数据范围")}${mapPick4("fieldMeasure","指标")}${mapPick4("fieldResample","重抽单位")}</div>
 <div id="fieldEstimate"></div>
 <p class="note">每次完整保留 36 个固定条件，独立抽取布局和开局，取交叉子矩阵。原坐标只有一个布局，单独抽布局时区间退化为点。20,000 次重抽的边际 95% 区间仅作描述。交互为 16 格的减伤增益减去 4 格的减伤增益。</p>
 <details><summary>按方法检查新布局和原坐标上的平均胜率</summary><div id="fieldLevels"></div></details>
 </section>`
}
function field4(){
 const j=DATA.field;
 const lookup=(k,b,part,metric="win")=>j.bands.filter(r=>r.label===k&&r.ref===b&&r.part===part&&r.metric===metric);
 const pack=j.cells.map(r=>Object.fromEntries(j.fields.map((k,i)=>[k,r[i]])));
 const dimensions=new Map(pack.map(r=>[r.axis+"~"+r.level,r.axis==="all"?"全部对手、权重、延迟":r.axis==="lag"?"延迟 "+fmt(r.level/10,1)+" 秒":r.axis==="seed"?"权重 "+r.level:"对手 · "+enemyCN[r.level]]));
 options($("#fieldContrast"),j.contrasts.map(([k,b])=>[k+"~"+b,label(k)+" − "+label(b)]),"GuardS~StateLikeFusion");
 options($("#fieldSlice"),[...dimensions],"all~all");
 options($("#fieldPart"),Object.entries(fieldPart4),"held");
 options($("#fieldMeasure"),[["win","胜率差，百分点"],["advantage","终局优势差，分"]]);
 options($("#fieldResample"),[["cross","开局与布局交叉"],["scene","只变开局"],["layout","只变布局"]]);
 let selected=DATA.stress[1][0];
 function draw(){
  const [k,b]=$("#fieldContrast").value.split("~"),part=$("#fieldPart").value,metric=$("#fieldMeasure").value,mode=$("#fieldResample").value;
  const qq=lookup(k,b,part,metric);
  $("#fieldEstimate").innerHTML=dots(qq.map(r=>({title:stressFactors4[r.setting],delta:r.delta,lo:r[mode+"_lo"],hi:r[mode+"_hi"]})),{heading:fieldPart4[part],scale:metric==="win"?100:1,unit:metric==="win"?"百分点":"分"})
 }
 function showMatrix(){
  const [k,b]=$("#fieldContrast").value.split("~"),key=$("#fieldSlice").value;
  const v=pack.filter(r=>r.label===k&&r.ref===b&&r.axis+"~"+r.level===key),by=new Map(v.map(r=>[r.profile,r]));
  const targets=DATA.stress.slice(1).flat().map(m=>by.get(m)),delta=r=>r.net/r.n;
  const low=targets.reduce((a,r)=>a.net<=r.net?a:r);
  const summ=targets.reduce((s,r)=>s+r.net,0)/(96*low.n),worse=targets.filter(r=>r.net*100< -2*r.n).length;
  const positive=targets.filter(r=>r.net>0).length;
  $("#fieldSummary").innerHTML=`<p>新布局平均差 <b>${pp(summ)}</b> 点。96 个条件中 ${n(positive)} 个为正，${n(worse)} 个低于 −2 点。每格含 ${n(low.n)} 对。<button type="button" class="fieldLink" id="showWeak">查看最差 · ${pp(delta(low))} 点</button></p>`;
  const title=["坐标","4 · 90","4 · 55","16 · 90","16 · 55"];
  const box=m=>{
   const r=by.get(m),hue=r.net>=0?"5,111,98":"179,68,35",alpha=.035+.24*Math.min(1,Math.abs(delta(r))/.1);
   const text=prettyMap(m)+"，胜率差 "+pp(delta(r))+" 个百分点";
   return `<button type="button" data-profile="${m}" aria-label="${text}" title="${text}" aria-pressed="${m===selected}" style="background:rgba(${hue},${alpha.toFixed(3)})">${pp(delta(r),1)}</button>`
  };
  $("#matrixCells").innerHTML=title.map(t=>`<b>${t}</b>`).join("")+DATA.stress.map((ids,i)=>`<b>${i?String(i).padStart(2,"0"):"原图"}</b>${ids.map(box).join("")}`).join("");
  function focus(m){
   selected=m;
   const r=by.get(m),probes=[k,b].map(z=>j.groups.find(s=>s.profile===m&&s.label===z));
   $$("#matrixCells button").forEach(x=>x.setAttribute("aria-pressed",String(x.dataset.profile===m)));
   $("#focusField").innerHTML=`<p class="eyebrow">${prettyMap(m)}</p>${pitch4(m)}
    <p aria-live="polite">${label(k)} 胜 ${n(r.wins)} 局，${label(b)} 胜 ${n(r.other)} 局。${n(r.gain)} 转胜，${n(r.loss)} 失胜，胜率差 ${signedPoints(delta(r))} 点，终局优势差 ${signed(r.score)} 分。</p>
    <p class="note">在本格 ${n(r.n)} 对中，${n(r.identical)} 对的世界摘要相同。是否选择相同底层动作另查动作表。</p>
    ${table(["全体条件","提议","实际派发","固守派发"],probes.map(z=>[label(z.label),n(z.issued),n(z.executed),n(z.hold_used)]))}
    <a href="#geometry" id="comparePosition">与相同资源的原坐标并排看</a>`;
   $("#comparePosition").onclick=()=>{
    const y=DATA.stress[0].find(q=>capMap(allMaps[q])===capMap(allMaps[m])&&allMaps[q].damage===allMaps[m].damage);
    $("#leftMap").value=y;$("#rightMap").value=m;mapView4()
   }
  }
  $("#matrixCells").onclick=e=>{const el=e.target.closest("button");if(el)focus(el.dataset.profile)};
  $("#showWeak").onclick=()=>{focus(low.profile);if(innerWidth<821)$("#focusField").scrollIntoView({block:"start"})};
  focus(selected);draw()
 }
 $("#fieldContrast").onchange=showMatrix;$("#fieldSlice").onchange=showMatrix;
 for(const id of ["#fieldPart","#fieldMeasure","#fieldResample"])$(id).onchange=draw;
 $("#fieldLevels").innerHTML=table(["本地方法","原坐标胜率","新布局胜率","移动差，点","交叉重抽区间","最差布局胜率"],j.layers.map(k=>{
   const q=Object.keys(fieldPart4).map(p=>lookup(k,null,p).find(r=>r.setting==="all"));
   return [label(k),pct(q[1].delta,2),pct(q[0].delta,2),signedPoints(q[2].delta),interval4(q[2]),pct(q[0].layout_min,2)]
 }));
 showMatrix()
}


function nativeBody4(){
 const z=DATA.native,s=z.summary;
 return `<section class="paper pad chapter" id="native">
 <p class="eyebrow">C6　原生对照和姿态验证</p>
 <h2>换图后，底层还能实现相同战术吗？</h2>
 <p>从相同的行为树前史到第 4 秒或第 8 秒。双方至少各存活两名成员才进入测试。可用 ${n(s.available)} / ${n(s.matches)} 个起点，分别用三份权重强制执行五种姿态 2.5 秒。紧急接管仍然生效。实际执行 ${n(s.branches)} 条分支。</p>
 <div class="mapForm">${mapPick4("nativeMap","配置")}${mapPick4("nativeAction","姿态")}</div>
 <div id="nativeRows"></div>
 <p class="note">每项至少需 80% 候选起点可测，还要达到对应姿态阈值。完整子集要求五项均走满窗口。未达标可能受地形、掩体耗尽、提前结束或微策略影响。</p>
 <h3>原生对照 · 不经过延迟和提议审核</h3><div id="nativeArms"></div>
 <p class="note">三种原生策略独立运行，共 ${n(s.games)} 局。行为树没有权重因素，每开局每对手一次。原生推进和即时规则各跑三份权重。保留原生分母，受控组先平均三档延迟，与行为树比时再平均三份权重。</p>
 ${mapPick4("nativeReference","原生参照")}<div id="nativePairs"></div>
 <details><summary>查看额外 24 个布局上各资源条件的原生参照差</summary><div id="nativeHeld"></div></details>
 </section>`
}
function native4(){
 const q=DATA.native,cases=q.cells.map(r=>Object.fromEntries(q.fields.map((k,i)=>[k,r[i]])));
 const metric={Push:"接近距离",Hold:"占护率",Flank:"横移距离",Surround:"角分散度",Retreat:"脱离距离"};
 options($("#nativeMap"),mapCols4(q.support.map(s=>s.profile)),DATA.held[0]);
 options($("#nativeAction"),Object.entries(actionsCN).filter(([k])=>k in metric),"Hold");
 options($("#nativeReference"),Object.entries(legendKeys4),"Rule");
 function update(){
  const m=$("#nativeMap").value,z=$("#nativeAction").value,ref=$("#nativeReference").value;
  const k=q.support.find(s=>s.profile===m),v=cases.filter(r=>r.profile===m&&r.z===z);
  $("#nativeRows").innerHTML=`<p>本配置有 <b>${k.passed} / 30</b> 项达标。${actionsCN[z]}相对${actionsCN[v[0].reference]}的${metric[z]}至少增加 ${v[0].threshold}，有 <b>${k[z]} / 6</b> 项达标。</p>
   ${table(["权重","起点","可测 / 候选","全部均差","完整起点","完整均差","达标"],v.map(r=>[r.seed,r.origin/10+" 秒",n(r.eligible)+" / "+n(r.states),signed(r.effect,3),n(r.all_complete),signed(r.complete_effect,3),r.passed?"是":"否"]))}`;
  $("#nativeArms").innerHTML=table(["原生策略","局数","胜","平","胜率","平均终局优势","占护比例"],q.arms.filter(r=>r.profile===m).map(r=>[legendKeys4[r.method],n(r.games),n(r.wins),n(r.draws),pct(r.win_fraction,2),signed(r.advantage),pct(r.shelter,2)]));
  const rows=q.gaps.filter(r=>r.profile===m&&r.ref===ref);
  $("#nativePairs").innerHTML=rows.length?table(["受控策略","原生匹配数","受控胜率","原生胜率","差，百分点","平均优势差"],rows.map(r=>[label(r.label),n(r.matched),pct(r.fraction,2),pct(r.native,2),signedPoints(r.delta),signed(r.score_delta)])):"<p>此配置只用于形成源图训练数据和选型，不与最终测试的开局配对。</p>";
  $("#nativeHeld").innerHTML=table(["方法","格数","承伤","受控胜率","原生胜率","差，百分点","正 / 负布局数"],q.held.filter(r=>r.ref===ref).map(r=>[label(r.label),n(r.capacity),r.damage+"%",pct(r.fraction,2),pct(r.native,2),signedPoints(r.delta),r.positive+" / "+r.negative]))
 }
 for(const k of ["#nativeMap","#nativeAction","#nativeReference"])$(k).onchange=update;
 update()
}
if(DATA.target){
 const s=DATA.native.summary;
 showKPIs("#mapSummary",[
  ["冻结后配对实战",n(DATA.target.check.games),"32 开局 · 新旧共七个条件"],
  ["布局压力复验",n(DATA.field.settings.games),"含单列的原坐标"],
  ["原生独立对照",n(s.games),"未重复计算模拟延迟"],
  ["姿态验证通过",pct(s.passed/s.checks,2),n(s.passed)+" / "+n(s.checks)+" 项"]]);
 $("#mapOutcomes").innerHTML=source4()+finalMaps4()+visibleBody4()+fieldBody4()+nativeBody4();
 heldInteractions4();visibleInteractions4();field4();native4()
}

function visibleBody4(){
 const q=DATA.visible,a=q.summary;
 const decisions=Object.entries(q.decisions).map(([k,v])=>[label(k),label(v.reference),v.positive?"通过":"未达",pp(v.worst),n(v.invalid),v.passed?"达到":"未达到"]);
 const names=(v)=>v==="Both+Original"?"资源 × 位置交互":fourTexts[v];
 const textResults=q.tests8.map(r=>({...r,title:(r.method==="Raw"?"最高分　":"融合　")+names(r.label)+(r.label==="Both+Original"?"":" − "+names(r.ref))}));
 return `<section class="paper pad chapter" id="visible">
  <p class="eyebrow">C7　给模型看相同的地图信息</p>
  <h2>把地图信息加到问题里，整局表现怎样变？</h2>
  <p>给原问题附加五个资源和两个位置字段，包括防护强度、剩余格数、有效点数、双方受护人数，以及最近点相对朝敌方向的投影和到中心的距离。保持原有融合系数和决策程序，只在原来需要询问时加文字。</p>
  <p>新实跑 ${n(q.counts.new_games)} 局，按同一开局与 C3 比较。七项检验统一校正，前突两档一起占三分之一。第四行检验直接在问题里加文字的效果会不会因保护规则而改变。</p>
  ${dots(q.tests)}
  ${table(["读图策略","原文参照","留出增益","最差配置，点","无效执行","综合判断"],decisions)}
  <p class="note">达到判据需校正后方向为正，七个配置最大降幅不超过 2 个百分点，且首次和持续执行均无无效。只检验这些固定配置。</p>
  <div class="row"><h3>从共同前史追踪到首次轨迹分离</h3>${mapPick4("visibleMap","实战配置")}</div>
  <div id="promptPath" aria-live="polite"></div>
  <p class="note">共享前史中的问题对比截至首次世界状态分离。先按每个问题检查去掉附加段后能否还原原文，再按局核对首次改选、底层动作与状态变化。成本统计使用整局全部请求。</p>
  <details><summary>哪些结果来自改变文字，哪些还更换了决策器？</summary>
  <p>读图 F 对 F0、读图适配 F 对适配 F，分别在相同程序内比较原文和添加字段的文字。读图适配 F 对读图 F 还改变了预先固守的条件。与空间特征或适配 S 比较时，输入表示、历史训练和回归系数也不同。</p></details>
 </section>
 <section class="paper pad chapter" id="common">
  <p class="eyebrow">C8 ／ C9　只在共同前史中改一次</p>
  <h2>资源信息和位置信息各有什么用？</h2>
  <p>用 S0 的实际记录，在七个配置、32 个开局和六种情境中各抽一个有资格的首遇。1,344 格中 ${n(q.support.empty)} 格为空。选中 ${n(a.cases)} 个机会，跑了 ${n(q.support.branches)} 条分支并复演。逐个机会打乱四版题面的次序，重新实问 ${n(a.questions)} 次，共用 ${n(a.prompts+a.outputs)} 词元。</p>
  <p>主比较纳入 ${n(a.included)} 个开局中 ${n(a.held_cases)} 个留出机会。每个纳入开局在四种留出条件中都有记录。先在各配置内对有效情境等权，再按布局与开局等权。效用单位是胜负与截断终局分合成的原始量，正值对左侧有利。</p>
  <details><summary>展开 C8 的 12 项题面比较</summary>
  ${dots(textResults,{unit:"效用",scale:1,digits:4})}
  <p>交互为两段都加，减去仅加资源和仅加位置，再加原文。12 项共同校正。直接取最高分和固定融合器在相同五问上计算。对题面有反应不代表有更高效用。</p></details>
  <h3>给出相近信息，与本地选择器相比</h3>
  ${dots(q.tests9.map((r,i)=>i===7?{...r,title:"加入位置的增量差　融合 − 本地"}:r),{unit:"效用",scale:1,digits:4})}
  <p class="note">C9 复用 C8 的全部实问和分支，八项重新成组校正。代理只根据旧状态预测五个分值。资源融合只补资源信息，读图 F 同时补资源与位置。最后一行比较两种系统各自从资源版加入位置的差额。</p>
  <div class="row"><h3>按配置与情境核对同一组机会</h3>
  ${mapPick4("opportunityMap","地图") }${mapPick4("opportunityContext","战术情境")}</div>
  <div id="opportunityRows" aria-live="polite"></div>
  <p class="note">这里直接按所选机会汇总。改选、首动作变化、胜负翻转的数量分别计算。即使第一次动作相同，后续轨迹也可能不同。只在收件后固定一个姿态至多 25 tick，后续使用动态规则。不能把单次结果加回整局胜率。</p>
 </section>`
}
function visibleInteractions4(){
 const q=DATA.visible;
 const maps=mapCols4([...DATA.held,...DATA.old]);
 options($("#visibleMap"),maps,DATA.held[0]);
 options($("#opportunityMap"),maps,DATA.held[0]);
 options($("#opportunityContext"),[["all","全部情境"],...Object.entries(contextCN)],"all");
 function path(){
  const m=$("#visibleMap").value,rs=q.paths.filter(r=>r.profile===m);
  const t=q.pairs.filter(r=>r.profile===m);
  $("#promptPath").innerHTML=table(["相对原文","局数","共享提议","其中实问","分值变动","原最高项变动","融合改选"],rs.map(r=>[label(r.label),...["games","shared","paid","changed_scores","changed_vote","changed_tag"].map(k=>n(r[k]))]))+
   table(["相对原文","实问局","分值变动局","提议改变局","动作差异局","轨迹分离局","转胜 / 失胜"],rs.map(r=>[label(r.label),...["first_question","first_scores","first_tag","first_action","split"].map(k=>n(r[k])),r.gain+" / "+r.loss]))+
   table(["配对方法","胜 / 参照胜","转胜 / 失胜","净胜率差，点","终局分差","每局生成差","每局词元差"],t.map(r=>[contrastName(r),n(r.hits)+" / "+n(r.base),n(r.gain)+" / "+n(r.loss),signedPoints(r.win),signed(r.advantage),signed(r.invocations),signed(r.tokens,1)]))
 }
 function one(){
  const m=$("#opportunityMap").value,c=$("#opportunityContext").value;
  const use=x=>x.profile===m&&(c==="all"||x.context===c);
  const ts=(c==="all"?q.features:q.textContext).filter(use);
  const pairs=(c==="all"?q.common:q.local).filter(use);
  const where=prettyMap(m)+" · "+(contextCN[c]||"全部情境");
  const out=$("#opportunityRows");
  if(!ts.length){out.innerHTML=`<p class="note">${where}没有符合筛选的起点，不能估计效果。</p>`;return}
  const r=ts[0];
  out.innerHTML=`<p><strong>${where}</strong>　抽中 ${r.n} 个，可用 ${r.usable} 个。</p>`+
   table(["题面","分值变化¹","直接改选¹","融合改选¹","融合胜率","融合后悔值","总词元"],Object.keys(fourTexts).map(k=>{
     const x=ts.find(y=>y.variant===k);
     return [fourTexts[k],n(x.changed_scores),n(x.Raw_changed),n(x.Fusion_changed),pct(x.Fusion_win,2),fmt(x.Fusion_regret,4),n(x.inputs+x.outputs)]
   }))+"<p class='note'>¹ 相对原文，在全部抽中起点计数。胜率和后悔值只用完整可行起点。</p>"+
   (pairs.length?table(["对照","可用数","改选","首动作改变","转胜 / 失胜","净百分点","效用差"],pairs.map(r=>[
     contrastName(r),r.cases,r.diff,r.moved,r.gain+" / "+r.loss,signedPoints(r.rate),signed(r.delta,4)
   ])):"<p>没有完整可用的干预对。</p>")
 }
 $("#visibleMap").onchange=path;
 for(const id of ["#opportunityMap","#opportunityContext"])$(id).onchange=one;
 path();one()
}

function charge4(){
 const q=DATA.charge,V=q.counts,v=q.cells.map(r=>Object.fromEntries(q.fields.map((k,i)=>[k,r[i]])));
 const names={normal:"原样",refill:"只补满",fixed:"只暂停",both:"补满并暂停"};
 const kinds={none:"已完全用尽",fewer:"部分位置用尽",partial:"均可用，有消耗",intact:"尚未消耗"};
 const list=Array.from(new Set(v.map(r=>r.profile)));
 $("#mapOutcomes").insertAdjacentHTML("beforeend",`<section class="paper pad chapter" id="charge">
 <p class="eyebrow">C6x　同一中局的资源干预　/　事后诊断</p>
 <h2>固守受限发生在消耗之前还是之后？</h2>
 <p>回到同一批 ${n(V.states)} 个中局，让双方在相同位置和生命值下重新开始。一次补满恢复原有点位的开局余量。暂停则在每步结算后恢复该步前的余量，保留战斗伤亡。两项都可以单独开启，原样以外均改变游戏规则。</p>
 ${table(["处理","受护率差，点","达标 / 654","恢复 / 73","新增未达 / 581","提前结束分支"],q.scores.map(r=>[names[r.mode],pp(r.average),n(r.passed),n(r.restored),n(r.lost),n(r.early)]))}
 <p class="note">平均受护率差按 654 个条件等权。每个条件要求固守减推进至少增加 20 个百分点。每个中局三份权重、两种姿态、四种处理，共 ${n(V.branches)} 条分支。${n(V.controls)} 条原样对照与 C6 逐项相同。阈值比较使用未四舍五入的结果。</p>
 <h3>逐个条件看两种姿态是否同时受益</h3>
 <div class="buttons" id="chargePresets"><button type="button" class="button" data-case="thin~17~80">稀缺资源 · 8 秒</button><button type="button" class="button" data-case="p16d90Delta~97~40">反例 · 受护差缩小</button></div>
 <div class="mapForm">${mapPick4("chargeMap","地图与资源")}${mapPick4("chargeSeed","微策略权重")}${mapPick4("chargeTime","干预时点")}</div>
 <div id="chargeRows" aria-live="polite"></div>
 <details><summary>按干预之前的可用资源分层</summary>
 ${table(["防护点状态","中局数",...Object.values(names)],Object.keys(kinds).map(k=>{const r=q.stock.find(t=>t.group===k);return [kinds[k],n(r.roots),...q.modes.map(a=>pp(r[a]))]}))}
 <p>本表按中局平均固守与推进的受护率差，单位为百分点。未发生消耗的中局补满前后逐项相同。只有 58 个中局已完全耗尽，暂停无法重开这些位置。</p></details></section>`);
 options($("#chargeMap"),mapCols4(list),"thin");
 options($("#chargeSeed"),[17,43,97],17);
 options($("#chargeTime"),[[40,"4 秒"],[80,"8 秒"]],80);
 const inputs=["#chargeMap","#chargeSeed","#chargeTime"].map($);
 function show(){
  const [m,s,t]=inputs.map(x=>x.value);
  const r=v.find(x=>x.profile===m&&x.seed===+s&&x.origin===+t);
  for(const b of $$("#chargePresets button"))b.setAttribute("aria-pressed",String(b.dataset.case===[m,s,t].join("~")));
  $("#chargeRows").innerHTML=table(["处理","固守受护率","推进受护率","差值，点","提前结束","达标"],q.modes.map(k=>[
   names[k],pct(r[k+"_hold"],2),pct(r[k+"_push"],2),pp(r[k]),n(r[k+"_ends"]),r[k+"_ok"]?"是":"否"
  ]))+`<p class="note">${n(r.pairs)} 个配对中局。补满与暂停的交互为 ${pp(r.interaction)} 个百分点。联合处理后固守受护率变化 ${pp(r.both_hold-r.normal_hold)}、推进变化 ${pp(r.both_push-r.normal_push)} 个百分点。这里只检查短期姿态区分度，不能直接推断胜率。</p>`
 }
 inputs.forEach(x=>x.onchange=show);
 $("#chargePresets").onclick=e=>{
  const b=e.target.closest("button");if(!b)return;
  b.dataset.case.split("~").forEach((val,i)=>inputs[i].value=val);show()
 };
 show()
}
if(DATA.charge)charge4();
