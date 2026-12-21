"use strict";
const allMaps=DATA.maps;
const prettyMap=k=>mapCN[k]||k;
const mapKind=z=>z.kind==="held"?"留出图":z.kind==="training"?"源图":z.geometry===0?"坐标基准":"布局复验";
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
 const all=majors.concat(DATA.stress.flat()).map(k=>[k,mapKind(allMaps[k])+" · "+prettyMap(k)]);
 const selected=(key,fallback)=>Object.hasOwn(allMaps,query4.get(key))?query4.get(key):fallback;
 options($("#leftMap"),all,selected("from",DATA.old[0]));
 options($("#rightMap"),all,selected("to",DATA.held[0]));
 const presets=[["只移动 · 前突",DATA.old[0],DATA.held[0]],["只移动 · 纵深",DATA.old[0],DATA.held[2]],
   ["只改承伤",DATA.held[0],DATA.held[1]],["只改容量",DATA.stress[1][0],DATA.stress[1][2]],
   ["位置和资源都变",DATA.old[0],DATA.held[3]]];
 $("#examplesMap").innerHTML=presets.map(([v,k,j])=>`<button type="button" class="button" data-pair="${k}~${j}">${v}</button>`).join("");
 function move([k,j]){$("#leftMap").value=k;$("#rightMap").value=j;mapView4()}
 $("#examplesMap").onclick=e=>{const el=e.target.closest("button");if(el)move(el.dataset.pair.split("~"))};
 $("#reverseMap").onclick=()=>move([$("#rightMap").value,$("#leftMap").value]);
 for(const key of ["#leftMap","#rightMap"])$(key).onchange=mapView4;
 mapView4()
}
mapControls4();
