"use strict";
const $=k=>document.getElementById(k);
const Opp={Aggressive:"进攻",Evasive:"回避",Balanced:"均衡切换",Counter:"反制切换"};
const Ax={seed:"权重",opponent:"对手",lag:"延迟",scene:"场景"};
const Metrics={
  win_delta:["胜率差","win","点","胜局 / 全部对局",1],
  soft_delta:["软拒率差","soft","点","软拒 / 送达", -1],
  coverage_delta:["执行覆盖率差","coverage","点","由提议接手 / 有人可微控",1],
  tokens_saving:["每模拟分钟词元降幅","tokens","%","词元 / 模拟分钟",1],
  rpc_saving:["每模拟分钟侧车耗时降幅","rpc","%","侧车毫秒 / 模拟分钟",1]
};
const short={StateLikeFusion:"同配置纯状态",Rule:"延迟规则",v9e:"原五问"};
const nick=k=>short[k]||k, lag=k=>Number(k)/10+" 秒";
const pairs=DATA.map(r=>r.stage+" · "+nick(r.name)+" 对 "+nick(r.base));
const add=(el,k,text)=>el.add(new Option(text,k));
pairs.forEach((t,i)=>add($("pair"),i,t));
const int=v=>v.toLocaleString("zh-CN");
const pct=(v,u="",sign=false)=>((v>1e-9&&sign)?"+":"")+(Math.abs(v)<1e-9?"0.00":(100*v).toFixed(2).replace("-","−"))+u;
const cls=(v,dir)=>Math.abs(v)<1e-9?"":v*dir>0?"good":"bad";
let ix=1,key="win_delta",selected="17/Aggressive/5";
function readHash(){
 const params=new URLSearchParams(location.hash.substring(1));
 if(params.has("arm")&&/^[0-5]$/.test(params.get("arm")))ix=Number(params.get("arm"));
 const allowed=DATA[ix].rows;
 if(Object.keys(Metrics).includes(params.get("metric"))&&allowed[0][params.get("metric")]!==null)key=params.get("metric");
 if(allowed.some(r=>r.mode==="cell"&&r.value===params.get("cell")))selected=params.get("cell");
}
function saveHash(){
 const loc=new URLSearchParams({arm:ix,metric:key,cell:selected});
 history.replaceState(null,"","#"+loc);
}
function line(a,b,c=""){return `<div><span>${a}</span><strong class="${c}">${b}</strong></div>`}
function part(a,b,c,z=""){return `<div><span>${a}</span><b class="${z}">${b}</b><small>${c}</small></div>`}
function where(v){
 const [s,o,l]=v.split("/");
 return "权重 "+s+"　"+Opp[o]+"　"+lag(l);
}
function detail(move=false){
 const it=DATA[ix],r=it.rows.find(x=>x.mode==="cell"&&x.value===selected);
 const [name,target,u,explanation,dir]=Metrics[key];
 const value=pre=>{
   const p=pre+"_";
   if(target==="win")return int(r[p+"wins"])+" / "+r.n+" · "+pct(r[p+"win"],"%");
   const den=target==="soft"?"delivered":target==="coverage"?"eligible":"ticks";
   if(den!=="ticks")return Math.round(r[p+target]*r[p+den])+" / "+r[p+den]+" · "+pct(r[p+target],"%");
   return r[p+target].toFixed(1)+" · "+(r[p+den]/600).toFixed(2)+" 分";
 };
 $("detail").innerHTML=`<p class="selected">${where(selected)}</p>`+
   line(name,pct(r[key],u,true),cls(r[key],dir))+
   line(nick(it.base),value("base"))+line(nick(it.name),value("new"))+
   `<p class="reading">${explanation}。${u==="%"?"末项为对应分支的模拟时长。":""}每种方法均有 ${r.n} 局。</p>`+
   line("新增胜局 / 失去胜局",r.gain+" / "+r.loss)+
   line("仍胜 / 仍未胜",r.retained+" / "+r.neither);
 for(const el of $("matrix").querySelectorAll("button"))el.setAttribute("aria-pressed",String(el.dataset.id===selected));
 if(move&&matchMedia("(max-width:900px)").matches)$("detail").scrollIntoView({block:"center"});
 saveHash();
}
function omit(){
 const v=$("omit").value,it=DATA[ix],rows=it.rows.filter(r=>r.mode==="omit"&&r.axis===v);
 const [name,t,u,e,dir]=Metrics[key];
 const desc=x=>v==="lag"?lag(x):v==="opponent"?Opp[x]:Ax[v]+" "+x;
 $("impact").innerHTML=line("保留全部",pct(it.rows[0][key],u,true),cls(it.rows[0][key],dir));
 const ordered=rows.slice().sort((a,b)=>a[key]-b[key]);
 for(const x of (v==="scene"?[ordered[0],ordered.at(-1)]:rows)){
   $("impact").innerHTML+=line("删 "+desc(x.value),pct(x[key],u,true),cls(x[key],dir));
 }
 $("impact").innerHTML+=`<p>每次保留 ${int(rows[0].n)} 对。${v==="scene"?"逐一删去 "+rows.length+" 个场景，此处列出最小、最大估计对应的两次。":""}</p>`;
}
function paint(init=false){
 const it=DATA[ix],a=it.rows[0],rs=it.rows.filter(r=>r.mode==="cell");
 if(!init)key=ix===0?"soft_delta":ix===4?"tokens_saving":"win_delta";
 const show=k=>a[k]!==null&&!(k==="rpc_saving"&&a.base_tokens===0);
 if(!show(key))key="win_delta";
 $("pair").value=String(ix);
 $("metric").replaceChildren();
 for(const [k,[title]] of Object.entries(Metrics))if(show(k))add($("metric"),k,title);
 $("metric").value=key;
 const [title,t,u,e,dir]=Metrics[key];
 const up=rs.filter(r=>dir*r[key]>1e-9).length,down=rs.filter(r=>dir*r[key]<-1e-9).length;
 const low=Math.min(...rs.map(r=>r[key])),high=Math.max(...rs.map(r=>r[key]));
 const max=Math.max(1e-10,Math.abs(low),Math.abs(high));
 $("summary").innerHTML=part("总体"+title,pct(a[key],u,true),int(a.n)+" 对同条件对局",cls(a[key],dir))+
   part("改善 / 不变 / 退化",up+" / "+(36-up-down)+" / "+down,"共 36 个条件组合")+
   part("各组合范围",pct(low,"",true)+" ~ "+pct(high,"",true),u==="点"?"单位为百分点":"单位为百分比");
 $("legend").textContent=(u==="点"?"表内为百分点差，新方法减基准。":"表内为百分比，1 减去新旧成本之比。")+"绿色为改善，棕色为退化。";
 const grid=$("matrix");
 grid.innerHTML=["对手","权重","0.5 秒","1.5 秒","3 秒"].map(v=>'<span class="hdr">'+v+'</span>').join("");
 let first=true;
 for(const [o,opp] of Object.entries(Opp)){
   for(const s of [17,43,97]){
     const space=s===17&&!first?"group":"";
     grid.insertAdjacentHTML("beforeend",`<span class="${space}">${s===17?opp:""}</span><strong class="${space}">${s}</strong>`);
     for(const l of [5,15,30]){
       const id=[s,o,l].join("/"),r=rs.find(row=>row.value===id),value=r[key];
       const b=document.createElement("button"),cl=cls(value,dir);
       b.textContent=pct(value,"",true);b.dataset.id=id;
       b.title=where(id)+"　"+title+" "+b.textContent+u;
       b.setAttribute("aria-label",b.title);b.className=space;
       const alpha=(.06+.24*Math.abs(value)/max).toFixed(3);
       b.style.background=cl?"rgba("+(cl==="good"?"11,148,108":"213,113,59")+","+alpha+")":"#e7ece9";
       b.onclick=()=>{selected=id;detail(true)};
       grid.appendChild(b);
     }
   }
   first=false;
 }
 detail();omit();
}
readHash();
for(const [key,n] of Object.entries(Ax))add($("omit"),key,"每次去掉一"+({seed:"份",lag:"档",opponent:"位",scene:"个"})[key]+n);
$("omit").value="opponent";
$("omit").onchange=omit;
$("pair").onchange=()=>{ix=Number($("pair").value);paint()};
$("metric").onchange=()=>{key=$("metric").value;paint(true)};
$("save").onclick=()=>{
 const it=DATA[ix],rows=it.rows.filter(r=>r.mode==="cell");
 const fields=Object.keys(rows[0]).filter(k=>!["value","mode","axis"].includes(k));
 const csv=[["stage","label","reference","seed","opponent","lag_ticks",...fields],...rows.map(r=>[it.stage,it.name,it.base,...r.value.split("/"),...fields.map(f=>r[f])])].map(r=>r.join(",")).join("\r\n");
 const a=document.createElement("a");a.href=URL.createObjectURL(new Blob(["\ufeff"+csv+"\r\n"],{type:"text/csv;charset=utf-8"}));
 a.download=[it.stage,it.name,it.base,"conditions.csv"].join("-");a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
paint(true);
