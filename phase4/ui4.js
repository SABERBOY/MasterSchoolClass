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
const shortLabels={StateLikeFusion:"S0",State:"S+",Fusion:"F0",FusionRule:"F+",SnapRule:"可见规则",OnlyPush:"持续推进",OnlyHold:"持续固守",OnlyRetreat:"持续撤退",OnlySurround:"持续包围",OnlyFlank:"持续侧翼",ScorePair:"五问校准",FirstBonus:"仅首次",LaterBonus:"仅后续",OtherBonus:"其余加分",HoldBonus:"固守加分",SequenceRaw:"借序列 · 五问",SequencePair:"借序列 · 校准",SequenceS0:"借序列 · S0",SequencePlus:"借序列 · S+",LocalMix:"本地历史 0",LocalMixRule:"本地历史 +",LocalFirst:"本地历史首次",LocalLater:"本地历史后续",Lex:"阈值 0",LexRule:"阈值 +",Placebo:"无关分值 0",PlaceboRule:"无关分值 +",v9e:"原始五问",GuardF:"适配 F",GuardS:"适配 S",HardF:"保留固守 F",HardS:"保留固守 S",StrongS:"强保护 S",Multi:"多图基础",Resource:"资源特征",Spatial:"空间特征"};
const actionsCN={Surround:"包围",Push:"推进",Flank:"侧翼",Hold:"固守",Retreat:"撤退",Rule:"动态规则"};
const contextCN={Distress:"承压",Lead:"大幅领先",Approach:"远距接敌",Cover:"近处防护",Close:"近战",Mid:"中距争夺"};
const enemyCN={Aggressive:"进攻",Evasive:"回避",Balanced:"均衡",Counter:"反制"};
const mapCN={base:"原图",thin:"稀缺资源",p16d90:"主图",p8d75Inner:"内移",p4d70Bend:"后撤",p16d90Delta:"前突 · 弱保护",p16d55Delta:"前突 · 强保护",p16d90Deep:"纵深",p6d70Stagger:"错位"};
function label(k){
 if(k in shortLabels)return shortLabels[k];
 for(const [a,b] of [["Proxy","代理 · "],["Mean","均值 · "]])if(k.startsWith(a))return b+label(k.slice(a.length));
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
