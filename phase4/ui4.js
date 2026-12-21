const DATA=JSON.parse(document.getElementById('payload').textContent);
const $=sel=>document.querySelector(sel), $$=sel=>Array.from(document.querySelectorAll(sel));
const esc=s=>String(s??"").replace(/[&<>"']/g,x=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[x]));
const cnInt=new Intl.NumberFormat("zh-CN",{maximumFractionDigits:0});
const n=v=>v==null||v===""?"—":cnInt.format(+v);
const fmt=(v,d=2)=>v==null||v===""?"—":(+v).toFixed(d).replace(/^-/,"−");
const signed=(v,d=2)=>v==null||v===""?"—":(+v>0?"+":"")+fmt(v,d);
const pct=(v,d=1)=>v==null||v===""?"—":fmt(100*+v,d)+"%";
const pp=(v,d=2)=>v==null||v===""?"—":signed(100*+v,d);
const pnum=v=>v==null||v===""?"—":+v<.0001?"<0.0001":fmt(v,4);
const polarity=v=>+v>0?"positive":+v<0?"negative":"";
const shortLabels={StateLikeFusion:"S0",State:"S+",Fusion:"F0",FusionRule:"F+",SnapRule:"可见规则",OnlyPush:"持续推进",OnlyHold:"持续固守",OnlyRetreat:"持续撤退",OnlySurround:"持续包围",OnlyFlank:"持续侧翼",ScorePair:"五问校准",FirstBonus:"仅首次",LaterBonus:"仅后续",OtherBonus:"其余加分",HoldBonus:"固守加分",SequenceRaw:"借序列 · 五问",SequencePair:"借序列 · 校准",SequenceS0:"借序列 · S0",SequencePlus:"借序列 · S+",LocalMix:"本地历史 0",LocalMixRule:"本地历史 +",LocalFirst:"本地历史首次",LocalLater:"本地历史后续",Lex:"阈值 0",LexRule:"阈值 +",Placebo:"无关分值 0",PlaceboRule:"无关分值 +",v9e:"原始五问",MapF:"读图 F",GuardMapF:"读图适配 F",GuardF:"适配 F",GuardS:"适配 S",HardF:"保留固守 F",HardS:"保留固守 S",StrongS:"强保护 S",Multi:"多图基础",Resource:"资源特征",Spatial:"空间特征"};
const actionsCN={Surround:"包围",Push:"推进",Flank:"侧翼",Hold:"固守",Retreat:"撤退",Rule:"动态规则"};
shortLabels.ResourceF="资源融合";
shortLabels.Route="按资源分流";
const contextCN={Distress:"承压",Lead:"大幅领先",Approach:"远距接敌",Cover:"近处防护",Close:"近战",Mid:"中距争夺"};
const enemyCN={Aggressive:"进攻",Evasive:"回避",Balanced:"均衡",Counter:"反制"};
const mapCN={base:"原图",thin:"稀缺资源",p16d90:"主图",p8d75Inner:"内移",p4d70Bend:"后撤",p16d90Delta:"前突 · 弱保护",p16d55Delta:"前突 · 强保护",p16d90Deep:"纵深",p6d70Stagger:"错位"};
for(let g=0;g<=24;g++)for(const c of [4,16])for(const d of [90,55]){
 const code="p"+c+"d"+d+"Field"+String.fromCharCode(65+g);
 mapCN[code]=(g?"布局 "+String(g).padStart(2,"0"):"基准坐标")+" · "+c+" 格 · 承伤 "+d+"%";
}
for(let g=0;g<=24;g++)for(const c of [2,10])for(const d of [85,65]){
 const code="p"+c+"d"+d+"Range"+String.fromCharCode(65+g);
 mapCN[code]=(g?"复验 "+String(g).padStart(2,"0"):"复验基准")+" · "+c+" 格 · 承伤 "+d+"%";
}
function label(k){
 if(k in shortLabels)return shortLabels[k];
 const fit=k.match(/^v(\d\d)(L|Q)(0|1)$/);
 if(fit)return (fit[2]==="Q"?"问答":"规则")+"历史 "+fit[1]+" · "+(fit[3]==="0"?"0":"+");
 for(const [a,b] of [["Proxy","代理 · "],["Mean","均值 · "],["Book","查表 · "]])if(k.startsWith(a))return b+label(k.slice(a.length));
 for(const c of Object.keys(contextCN)){
  if(k===c+"Only")return contextCN[c]+"五问 0";
  if(k===c+"Rule")return contextCN[c]+"五问 +";
 }
 return k;
}
function options(el,entries,current){
 const values=entries.map(x=>Array.isArray(x)?x:[x,x]);
 el.replaceChildren(...values.map(([id,v])=>new Option(v,id)));
 if(values.some(x=>String(x[0])===String(current)))el.value=current;
}
function table(head,rows){
 return `<div class="scroll" tabindex="0"><table><thead><tr>${head.map(x=>'<th scope="col">'+x+'</th>').join('')}</tr></thead><tbody>${rows.map(x=>'<tr>'+x.map((c,i)=>i===0?'<th scope="row">'+c+'</th>':'<td>'+c+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
}
function linked(slug,params={}){return DATA.links[slug]+(Object.keys(params).length?"?"+new URLSearchParams(params):"")}
const query4=new URLSearchParams(location.search);
for(const a of $$("[data-reader]"))a.href=linked(a.dataset.reader);

Object.assign(shortLabels,{VoteWin:"问答历史 · 胜负",VoteWinRule:"问答历史 · 胜负 +",LocalWin:"规则历史 · 胜负",LocalWinRule:"规则历史 · 胜负 +",Rule:"动态规则",Push:"固定推进"});
function armName(k){
 if(k.includes("-"))return "("+k.split("-").map(label).join(" − ")+")";
 return label(k);
}
function contrastName(r){return esc(armName(r.label)+" − "+armName(r.ref))}
function dots(rows,config={}){
 const unit=config.unit??"百分点",scale=config.scale??100,digits=config.digits??2;
 const show=v=>signed(v*scale,digits);
 const limits=Math.max(.01,...rows.flatMap(x=>[Math.abs(x.lo)*scale,Math.abs(x.hi)*scale]));
 const magnitude=10**Math.floor(Math.log10(limits));
 const bound=config.bound||Math.ceil(limits/magnitude)*magnitude;
 const left=x=>50+50*x*scale/bound;
 const adjusted=rows.some(x=>x.holm!=null);
 return `<div class="dotplot ${adjusted?"":"simple"}">
  <div class="dotrow key"><span>${config.heading||"比较组 − 参照组"}</span><div class="axis"><span>−${bound}</span><span>0</span><span>+${bound}</span></div><span>差值和 95% 区间 · ${unit}</span>${adjusted?"<span>Holm p</span>":""}</div>
  ${rows.map(x=>{
    const emphasized=x.holm!=null&&x.holm<.05&&x.lo*x.hi>0;
    const delta=x.delta??x.estimate;
    const hue=emphasized?polarity(delta):"";
    const detail=`${show(delta)} [${show(x.lo)}, ${show(x.hi)}]`;
    if(![delta,x.lo,x.hi].every(Number.isFinite))throw new Error("missing dotplot data");
    return `<div class="dotrow ${hue}"><span>${x.title||contrastName(x)}</span>
     <div class="dotrail" aria-hidden="true"><i style="left:${left(x.lo)}%;width:${left(x.hi)-left(x.lo)}%"></i><b style="left:${left(delta)}%"></b></div>
     <span class="num">${detail}</span>${adjusted?`<span class="num">${esc(pnum(x.holm))}</span>`:""}</div>`;
  }).join("")}</div>`;
}
function showKPIs(sel,kpis){
 $(sel).innerHTML=kpis.map(([a,b,c])=>`<div><span>${a}</span><strong>${b}</strong><small>${c}</small></div>`).join("");
}
function countTable(rs){
 return table(["方法","局数","胜","平","胜率","终局优势","提议","首用","局内生成","每局 token"],rs.map(r=>[
  esc(label(r.label)),n(r.games),n(r.wins),n(r.draws),pct(r.win_fraction,2),signed(r.mean_advantage),n(r.issued),n(r.executed),n(r.invocations),fmt(r.tokens/r.games,1)]));
}
function chooseHook(id,choices,render,defaultKey){
 const el=$(id);
 options(el,choices,defaultKey);
 el.addEventListener("change",()=>render(el.value));
 render(el.value);
}
function barRows(rows,cap,unit="",digits=1){
 return `<div class="simplebars">${rows.map(([k,v,cls])=>`<div class="barrow"><span>${k}</span><div class="bartrack"><div class="${cls||""}" style="width:${100*v/cap}%"></div></div><span class="num">${fmt(v,digits)}${unit}</span></div>`).join("")}</div>`;
}
function signedPoints(value){return `<span class="num ${polarity(value)}">${pp(value)}</span>`}
function toggleSet(root,items,render,initial){
 const el=$(root);
 el.innerHTML=items.map(([key,title])=>`<button type="button" class="button" data-id="${esc(key)}" aria-pressed="false">${esc(title)}</button>`).join("");
 function pick(key){
  for(const btn of el.children)btn.setAttribute("aria-pressed",String(btn.dataset.id===key));
  render(key);
 }
 el.onclick=e=>{const target=e.target.closest("button");if(target)pick(target.dataset.id)};
 pick(initial||items[0][0]);
}
