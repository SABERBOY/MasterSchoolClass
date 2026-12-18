'use strict';
(()=>{
const $=id=>document.getElementById(id),h=window.MCERT,opts=(id,list)=>{$(id).replaceChildren(...list.map(([val,txt])=>new Option(txt,val)))};
const labels=['Surround','Push','Flank','Hold','Retreat'],cn=['围合','推进','侧移','守点','后撤'],map={p16d90:'补充图',thin:'压力图'},opp={Aggressive:'进攻型',Evasive:'回避型',Balanced:'均衡型',Counter:'反制型'};
const act=['·','→','↗','↑','↖','←','↙','↓','↘'],tactic=s=>cn[labels.indexOf(s)]||s;
const src={proposal:'提议',fallback:'回退',startup:'启动规则'},why={accepted:'接收',cover:'无可用保护区',target:'无目标',drift:'漂移',cooldown:'冷却',order:'顺序',timeout:'超时',ended:'终局未送达'};
const resolution={executed:'已执行',ended:'未送达',rejected:'拒绝',replaced:'已替换',no_member:'无人接手',blocked_timeout:'首用超时',blocked_cover:'首用前失效',blocked_drift:'首用漂移'};
const val=id=>$(id).value,sec=t=>t<0?'无':(t/10).toFixed(1)+' s',result=z=>z===1?'胜':z===-1?'负':'平';
const filters=['arm','map','lag','seed','opp','outcome'],all=[['','全部']],stops=[['first_admission','收件差异'],['first_hold','归属差异'],['first_posture','姿态差异'],['first_action','动作差异'],['first_split','状态差异']];
const desc={Watch:'原门控',Core:'仅保留硬条件',Shield:'情境复核与提议冷却',Owned:'提议冷却',Context:'情境复核',Dispatch:'实际动作冷却',Pulse:'放行后持续复核'};
$('scope').textContent=h.stage==='M2'?'M2  ·  '+h.episodes.toLocaleString('zh-CN')+' 局':'开发预览';
opts('arm',[h.candidate,'Core'].map(k=>[k,k]));
opts('map',all.concat(Object.entries(map).filter(([k])=>h.allPairs.some(r=>r.profile===k))));
opts('lag',all.concat([5,15,30].map(t=>[t,sec(t)])));
opts('seed',all.concat([...new Set(h.allPairs.map(r=>r.seed))].sort((a,b)=>a-b).map(x=>[x,'PPO '+x])));
opts('opp',all.concat(Object.entries(opp)));
opts('outcome',[['','全部配对'],['change','动作有变化'],['owner','归属变、动作未变'],['same','轨迹相同'],['gain','由非胜转胜'],['loss','由胜转非胜']]);
let subset=[],current=null,db=null,loaded=-1,index=0,last=0,timer=0,serial=0;
function stop(){if(timer)clearInterval(timer);timer=0;$('play').textContent='播放'}
function filter(){
 stop();serial++;
 const mode=val('outcome');
 subset=h.allPairs.filter(r=>r.label===val('arm')&&[['map','profile'],['seed','seed'],['lag','lag'],['opp','opponent']].every(([k,f])=>!val(k)||String(r[f])===val(k))&&
 (!mode||({change:r.first_action>=0,owner:r.first_hold>=0&&r.first_action<0,same:r.first_split<0,gain:r.gain,loss:r.loss})[mode]));
 $('size').textContent=subset.length.toLocaleString('zh-CN');
 opts('game',subset.map((r,i)=>[i,`${i+1} / ${subset.length}　${r.scene}　${map[r.profile]}　${sec(r.lag)}　权重 ${r.seed}　${opp[r.opponent]}　${result(r.result)} / ${result(r.ref_result)}`]));
 $('empty').hidden=!!subset.length;$('pair').hidden=!subset.length;$('empty').textContent='这一组合没有配对。可以更改任一条件，或清除筛选。';
 $('game').disabled=!subset.length;
 $('identity').textContent='';
 if(subset.length)select();else $('prev').disabled=$('next').disabled=true;
}
async function expand(i){
 const s=atob(window.MBLOCKS[i]);
 const bytes=Uint8Array.from(s,c=>c.charCodeAt(0));
 const decoded=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 return JSON.parse(await new Response(decoded).text());
}
async function select(){
 stop();const n=Number(val('game')),ticket=++serial,r=subset[n];
 $('prev').disabled=n===0;$('next').disabled=n===subset.length-1;
 $('pair').hidden=true;
 try{
  const data=loaded===r.block?db:await expand(r.block);
  if(serial!==ticket)return;
  db=data;loaded=r.block;current=r;
  $('identity').textContent=[r.scene,map[r.profile],sec(r.lag),'权重 '+r.seed,opp[r.opponent],r.label+' '+result(r.result),'Watch '+result(r.ref_result)].join(' · ');
  const v=[db.games[r.episode],db.games[r.reference]];
  last=Math.max(...v.map(x=>x.steps.length));
  $('scrub').max=last;
  $('events').replaceChildren(...stops.map(([k,name])=>{
    const button=document.createElement('button');
    button.innerHTML=`<span>${name}</span><b>${sec(r[k])}</b>`;button.disabled=r[k]<0;button.dataset.at=r[k];button.onclick=()=>jump(r[k]);return button;
  }));
  $('ledger').innerHTML=v.map((g,i)=>`<div><div class="listtitle">${i?'Watch':r.label} · ${g.calls.length} 条提议</div>${g.calls.map(request).join('')}</div>`).join('');
  document.querySelectorAll('#ledger button').forEach(b=>b.onclick=ev=>{ev.preventDefault();jump(Number(b.dataset.t));b.closest('details').open=true});
  $('empty').hidden=true;$('pair').hidden=false;
  jump([r.first_action,r.first_admission,r.first_hold,r.lag].find(t=>t>=0));
 }catch(e){if(serial!==ticket)return;$('empty').hidden=false;$('empty').textContent='无法读取本地压缩记录。请使用支持 DecompressionStream 的浏览器重新打开完整文件。';console.error(e)}
}
function request(c){
 const time=c.at<0?c.issue:c.at;
 return `<details class="req" data-start="${c.issue}" data-at="${time}" data-use="${c.use}"><summary>
 <button data-t="${time}" title="跳到这一条">#${c.id}　${sec(time)}</button><b>${tactic(c.tag)}</b>
 <span class="tag ${c.end==='executed'?'':'warn'}">${why[c.admit]||c.admit}</span>
 <span>${c.use>=0?'首用 '+sec(c.use):resolution[c.end]||c.end}${c.withdraw>=0?' · 已撤回':''}</span></summary>
 <p>发出 ${sec(c.issue)}　送达 ${sec(c.at)}　首个机会 ${sec(c.check)}　撤回 ${sec(c.withdraw)}</p>
 <p>漂移 ${c.drift??'—'}　送达时规则 ${tactic(c.rule)||'—'}　${c.tokens} 词元　${c.ms.toFixed(1)} ms</p>
 <div class="scores">${c.scores.map((x,i)=>`<span class="${c.tag===labels[i]?'chosen':''}">${cn[i]}<b>${x.toFixed(2)}</b></span>`).join('')}</div>
 </details>`
}
function board(d,step){
 const [p,pads]=d;
 let s=`<svg class="chart" viewBox="-15.6 -12.48 31.2 24.96" role="img" aria-label="该时刻的场地和队员位置"><rect x="-15" y="-12" width="30" height="24" rx=".3" fill="#f4f9f7" stroke="#c1d5d0" stroke-width=".09"/>`;
 for(let i=-12;i<=12;i+=3)s+=`<path d="M${i} -12v24 M-15 ${i}h30" stroke="#e3ece9" stroke-width=".055"/>`;
 s+='<circle cx="0" cy="0" r="4" fill="#e7efef" stroke-dasharray=".36 .26" stroke-width=".08" stroke="#7c9da2"/>';
 pads.forEach((charge,i)=>{
  const x=i<3?-6:6,y=6-(i%3)*6;
  s+=`<circle cx="${x}" cy="${y}" r="1.85" stroke="${charge?'#58ac9c':'#cdd8d5'}" fill="${charge?'#d9f1e8':'#eef3f1'}" stroke-width=".09"/><text x="${x}" y="${y+.24}" text-anchor="middle" font-size=".8" fill="${charge?'#196355':'#7a9191'}">${charge||'×'}</text>`;
 });
 for(let i=9;i>=0;i--){
  const x=p[3*i],y=-p[3*i+1],hp=p[3*i+2],color=i<5?'#2e65b7':'#c95345';if(hp<=0)continue;
  const code=step&&i<5?Number(step[6][i]):0;
  if(code)s+=`<path d="M.45 0 H1.35 M1.08 -.23 L1.35 0 1.08 .23" fill="none" stroke-width=".13" stroke="${color}" transform="translate(${x} ${y}) rotate(${-45*(code-1)})"/>`;
  s+=`<g transform="translate(${x} ${y})"><title>${i<5?'我方':'对手'} ${i%5+1} · ${hp} HP</title><circle r=".49" fill="${color}" stroke="white" stroke-width=".095"/><text text-anchor="middle" y=".19" font-size=".56" font-weight="bold" fill="white">${i%5+1}</text><path d="M-.52 -.67 h1.04" stroke="#d2dedd" stroke-width=".13"/><path d="M-.52 -.67 h${1.04*hp/100}" stroke="${color}" stroke-width=".13"/></g>`;
 }
 return s+'</svg>';
}
function draw(which,ep,label){
 const g=db.games[ep],z=g.steps[index],d=db.states[z?z[0]:g.final],tick=Math.min(index,g.steps.length)*5;
 const actions=Array.from({length:5},(_,i)=>{const alive=d[0][3*i+2]>0,em=z&&z[5][i]==='1';
  return `<span class="${em?'em':''}">${i+1}　${!alive?'离场':!z?'终局':em?'接管':'微控'}<i>${z&&alive?act[z[6][i]]:'—'}</i></span>`}).join('');
 const arrives=g.calls.find(c=>c.at===tick),first=g.calls.find(c=>c.use===tick),withdraw=g.calls.find(c=>c.withdraw===tick);
 const who=z&&z[3]?' · #'+z[3]:'';
 const note=[arrives?`#${arrives.id} ${tactic(arrives.tag)} · ${why[arrives.admit]||arrives.admit}`:'',first?'首次执行 #'+first.id:'',withdraw?'撤回 #'+withdraw.id:''].filter(Boolean).join('　')||(z?'本步无新收件或首用':'终局 · '+sec(tick));
 $(which).innerHTML=`<div class="bar"><div class="smallgroup"><strong>${label}</strong><span class="small">${desc[label]}</span></div><span class="out ${g.result===1?'':g.result===-1?'loss':'draw'}">最终${result(g.result)}</span></div>
 <div class="stat"><b>蓝 ${d[4]}</b><span>控制分 ${d[2]}</span><b>红 ${d[5]}</b></div>
 ${board(d,z)}
 <div class="data"><b>${z?tactic(z[1]):'比赛已结束'}</b><span>${z?src[z[2]]+who:'终局状态'}</span><span class="tag">${z?z[4]+' 人微控':sec(tick)}</span></div>
 <div class="picks">${actions}</div><div class="line">${note}</div>
 <div class="match">${ep}<br>状态 ${d[3]}</div>`;
}
function frame(i){
 if(!current||!db)return;
 index=Math.min(last,Math.max(0,i));$('scrub').value=index;
 $('time').value=sec(index*5)+' / '+sec(last*5);
 $('back').disabled=index===0;$('forward').disabled=index===last;
 for(const b of $('events').children)b.classList.toggle('active',Number(b.dataset.at)===index*5);
 document.querySelectorAll('.req').forEach(b=>b.classList.toggle('current',[b.dataset.at,b.dataset.use].map(Number).includes(index*5)));
 draw('left',current.episode,current.label);draw('right',current.reference,'Watch');
 if(index===last)stop();
}
function jump(t){stop();frame(t/5)}
$('play').onclick=()=>{if(timer){stop();return}if(index===last)frame(0);$('play').textContent='暂停';timer=setInterval(()=>frame(index+1),500)};
$('back').onclick=()=>jump((index-1)*5);$('forward').onclick=()=>jump((index+1)*5);$('scrub').oninput=()=>jump(Number(val('scrub'))*5);
for(const id of filters)$(id).onchange=filter;
$('game').onchange=select;
$('prev').onclick=()=>{$('game').selectedIndex--;select()};
$('next').onclick=()=>{$('game').selectedIndex++;select()};
$('reset').onclick=()=>{for(const id of filters)$(id).selectedIndex=0;filter()};
$('download').onclick=()=>{
 const a=document.createElement('a'),games={},states={};
 for(const key of [current.episode,current.reference]){
  const g=games[key]=db.games[key];
  for(const s of [g.final,...g.steps.map(x=>x[0])])states[s]=db.states[s];
 }
 const usage={units:'one tick = 0.1 s',steps:['pre_state','tag','source','owner','micro','emergency','actions','opponent_mode'],states:['10 x (x,y,hp)','pads','control','digest','blue','red'],scores:labels};
 const u=URL.createObjectURL(new Blob([JSON.stringify({usage,pair:current,games,states},null,2)],{type:'application/json'}));
 a.href=u;a.download=current.episode+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),5000);
};
filter();
})();
