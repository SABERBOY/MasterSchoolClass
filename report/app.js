'use strict';
(() => {
 const $=id=>document.getElementById(id);
 const D=window.ARENA;
 const fail=e=>{$('error').hidden=false;$('error').textContent='无法加载实验数据。请确认同目录的 data.js 完整。 '+String(e?.message||e);};
 window.addEventListener('error',e=>fail(e.error||e));
 if(!D?.cases?.length){fail('');return}
 const pp={Push:'推进',Hold:'固守',Flank:'侧移',Surround:'包围',Retreat:'撤离',BT:'行为树',initial:'初始'};
 const opponent={Aggressive:'持续接近',Evasive:'拉开距离',Balanced:'阈值切换',Counter:'反应式切换'};
 const modes={Chase:'接近',Kite:'拉开',Pressure:'争夺中心'};
 const reasons={accepted:'接受',ended:'局末未交付',drift:'状态漂移',target:'目标退场',ttl:'TTL 到期',timeout:'超时',cooldown:'冷却中',cover:'保护区失效',path:'越过边界',order:'顺序错误'};
 const origin={llm:'模型',startup:'启动等待',fallback:'规则回退',B1:'手工规则',B2:'固定姿态',B3:'规则选择'};
 const arms={Full:'完整方案',A1:'仅 TTL',A2:'移除历史',A3:'移除门控',B4:'定时轮询',B1:'手工行为树',B2:'固定推进',B3:'规则选择器'};
 const desc={Full:'事件触发，使用可见历史与三级门控。',B4:'每 5 秒请求一次，使用历史与三级门控。',A1:'事件触发，只按 1.5 秒的 TTL 决定去留。',A2:'事件触发，保留三级门控，移除近期趋势。',A3:'事件触发，直接接收路由正确的返回。',B1:'按优先级执行手工行为树，不调用模型。',B2:'保持推进姿态，PPO 执行移动。',B3:'每 0.5 秒按当前读数选择姿态，PPO 执行移动。'};
 const fmt=(n,d=1)=>n==null?'—':Number(n).toFixed(d);
 Object.assign(arms,{rule:'同条件规则',push:'同条件固定推进'});
 Object.assign(origin,{rule:'脚本规则',push:'脚本推进'});
 Object.assign(desc,{
  rule:'脚本对照。在与模型相同的整数输入上运行规则，沿用 Full 的事件、等待和门控，不调用模型。',
  push:'脚本对照。每次都返回 Push，沿用 Full 的事件、等待和门控。被拒后仍可回退，与 B2 不同。'
 });
 const signed=(n,d=1)=>n==null?'—':(n>0?'+':'')+fmt(n,d);
 const pct=(x,d=1)=>x==null?'—':fmt(100*x,d)+'%';
 const secs=t=>t==null?'—':fmt(t/10)+' 秒';
 const unique=x=>Array.from(new Set(x));
 const sum=(a,k)=>a.reduce((s,r)=>s+Number(r[k]||0),0);
 const nfmt=v=>Number(v).toLocaleString('zh-CN',{maximumFractionDigits:0});
 const lagName=l=>+l===-1?'真实墙钟':+l===0?'原生决策':secs(+l);
 const tname=v=>v===0?'平局':v>0?'蓝方胜':'红方胜';
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const put=(id,html)=>{$(id).innerHTML=html};
 const set=(id,s)=>{$(id).textContent=s};
 function options(id,entries,value,lock=true){
   const el=$(id);el.replaceChildren(...entries.map(([v,t])=>new Option(t,v)));
   if(entries.some(([v])=>String(v)===String(value)))el.value=String(value);
   el.disabled=lock&&entries.length===1;
   return el.value;
 }
 const table=(head,rows)=>`<div class="table"><table><thead><tr>${head.map(k=>'<th scope="col">'+k+'</th>').join('')}</tr></thead><tbody>${rows.map(a=>'<tr>'+a.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`;
 const kpis=vals=>`<div class="kpis">${vals.map(([n,v])=>`<div><span>${n}</span><b>${v}</b></div>`).join('')}</div>`;
 const block=(title,content)=>`<article class="panel block"><h2>${title}</h2>${content}</article>`;
 const note=s=>`<div class="callout">${s}</div>`;
 const link=(path,text)=>`<a target="_blank" rel="noopener" href="../${encodeURI(path)}">${text}</a>`;
 const bars=rows=>`<div class="bars">${rows.map(([label,value,display,style=''])=>`<div class="bar"><span>${label}</span><div class="track"><div class="fill ${style}" style="width:${Math.max(0,Math.min(100,100*value))}%"></div></div><span>${display}</span></div>`).join('')}</div>`;
 let active,frame=0,timer=null,focus=-1;
 const samples=[];
 function sample(label,g,e){
   if(!g)return;
   samples.push({label,g,t:e?.execute??e?.receipt??e?.snap??0,i:e?g.requests.indexOf(e):-1});
 }
 const events=D.cases.filter(c=>c.dataset==='dev').flatMap(g=>g.requests.map(e=>({g,e})));
 const deferred=events.find(x=>x.g.arm==='Full'&&x.e.execute>x.e.receipt);
 if(deferred)sample('接受之后，延后半秒执行',deferred.g,deferred.e);
 const stale=events.find(x=>x.g.arm==='A3'&&x.e.cause==='target'&&x.g.lag===30);
 if(stale)sample('目标已退场，原建议仍执行',stale.g,stale.e);
 const ttl=events.find(x=>x.g.arm==='A1'&&x.e.verdict==='ttl');
 if(ttl)sample('3 秒延迟，TTL 拦下所有返回',ttl.g,ttl.e);
 const counterCases=events.filter(x=>x.g.arm==='Full'&&x.e.verdict!=='accepted'&&x.e.delta!=null).sort((a,b)=>b.e.delta-a.e.delta);
 for(const {g,e} of counterCases.filter(c=>c.e.delta>0))sample(`反例 · 采用建议高 ${fmt(e.delta,2)} 分`,g,e);
 const good=counterCases.at(-1);
 if(good)sample('回退规则避免短时损失',good.g,good.e);
 sample('真实墙钟下的首次请求',D.cases.find(c=>c.dataset==='wall'));
 sample('人工行为树的控制轨迹',D.cases.find(c=>c.arm==='B1'&&c.opp==='Counter'));
 const lateControl=D.cases.find(c=>c.arm==='push'&&c.requests.some(e=>e.cause&&e.execute>e.receipt));
 if(lateControl)sample('脚本反例 · 接收时有效，执行时失效',lateControl,lateControl.requests.find(e=>e.cause&&e.execute>e.receipt));
 options("example",[['','选择一个案例'],...samples.map((x,i)=>[i,x.label])],'',false);
 $('example').onchange=()=>{
  if($('example').value==='')return;
  const ex=samples[+$('example').value];load(ex.g,ex.t,ex.i);
 };
 function pause(){
  clearInterval(timer);timer=null;set("play",frame===active?.frames.length-1?'重播':'播放');
 }
 function play(){
  if(timer){pause();return}
  if(frame>=active.frames.length-1)frame=0;
  focus=-1;draw();set("play",'暂停');
  timer=setInterval(()=>{frame++;draw();if(frame===active.frames.length-1)pause()},500/Number($('speed').value));
 }
 function seek(f,i=-1){pause();frame=Math.max(0,Math.min(active.frames.length-1,f));focus=i;draw();pause()}
 function changePanel(id){
  pause();stopDuo();
  document.querySelectorAll('nav button').forEach(b=>{
    const k=b.dataset.panel;$(k).hidden=k!==id;
    if(k===id)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  });
 }
 document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>changePanel(b.dataset.panel));
 const keys=['dataset','scene','opp','arm','seed','lag'];
 const labels={dataset:k=>D.suites[k].title,seed:v=>v||'无训练',scene:v=>v,opp:v=>opponent[v],arm:v=>v+' · '+arms[v],lag:lagName};
 function load(desired={},tick=0,selected=-1){
  pause();let pool=D.cases;
  for(const key of keys){
   let values=unique(pool.map(c=>c[key]));
   if(key==='arm')values=Object.keys(arms).filter(k=>values.includes(k));
   if(['lag','scene','seed'].includes(key))values.sort((a,b)=>a-b);
   const want=desired[key]??$(key).value;
   const v=options(key,values.map(c=>[c,labels[key](c)]),want);
   pool=pool.filter(g=>String(g[key])===v);
  }
  if(pool.length!==1)throw Error('对局索引异常');
  active=pool[0];const g=active;
  $('seek').max=g.frames.length-1;
  set('outcome',tname(g.result));
  $('outcome').classList.toggle('bad',g.result<0);
  set('desc',desc[g.arm]+' 每处保护区初始容量为 '+g.capacity+'。');
  const exec=g.requests.filter(x=>x.execute!=null),invalid=exec.filter(x=>x.cause);
  put('counters',(g.requests.length?
     [['请求数',g.requests.length],['实际激活',exec.length],['快照失效',exec.length?pct(invalid.length/exec.length):'无分母']]:
     [['决策数',g.decisions.length],['姿态种类',unique(g.decisions.map(x=>x[0])).length],['对手切换',g.decisions.filter(x=>x[4]).length]])
     .map(([title,x])=>`<div><span>${title}</span><b>${x}</b></div>`).join(''));
  const list=g.requests.length?g.requests.map((e,i)=>{
   const time=e.receipt??g.frames.at(-1)[0];
   let status=e.cause?'失效激活':e.verdict==='accepted'&&e.execute==null?'未能执行':reasons[e.verdict]||e.verdict;
   return `<button type="button" class="event" data-i="${i}" data-t="${time}" aria-pressed="false">
    <span class="stamp">${fmt(time/10)} s</span><div><b>${pp[e.proposal]} · ${e.proposal}</b><br><small>快照 ${fmt(e.snap/10)} s　·　${e.tokens} tokens</small></div><strong class="${e.cause||e.verdict!=='accepted'?'bad':''}">${status}</strong></button>`;
  }):g.decisions.map((x,i)=>!i||x[0]!==g.decisions[i-1][0]||x[4]||i%10===0?
      `<button type="button" class="event" data-i="${i}" data-t="${i*5}"><span class="stamp">${fmt(i/2)} s</span><b>${pp[x[0]]}</b><strong>${x[4]?'对手切换':modes[x[2]]}</strong></button>`:'');
  put('events',list.join(''));
  $('events').scrollTop=0;
  put('files',g.requests.length?link(g.source+'/calls.csv','原始请求')+link(g.source+'/steps.csv','逐步记录')+link(g.verified+'/calls.csv','执行复核'):link(g.source+'/matches.csv','基线原始结果'));
  seek(tick/5,selected);
 }
 for(const k of keys)$(k).onchange=()=>{$('example').value='';load()};
 $('events').onclick=e=>{const b=e.target.closest('button');if(b)seek(+b.dataset.t/5,+b.dataset.i)};
 $('explain').onclick=e=>{const b=e.target.closest('button');if(b)seek(+b.dataset.t/5,+b.dataset.i)};
 $('seek').oninput=()=>seek(+$('seek').value);
 $('previous').onclick=()=>seek(frame-1);$('next').onclick=()=>seek(frame+1);$('play').onclick=play;
 $('speed').onchange=()=>{if(timer){pause();play()}};
 document.addEventListener('visibilitychange',()=>{if(document.hidden){pause();stopDuo()}});
 document.addEventListener('keydown',e=>{
  if($('match').hidden||['SELECT','INPUT','BUTTON','A'].includes(e.target.tagName))return;
  if(e.key===' '){e.preventDefault();play()}
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();seek(frame+(e.key==='ArrowRight'?1:-1))}
 });
 options('member',[[-1,'全部角色'],...Array.from({length:10},(_,j)=>[j,(j<5?'蓝队 ':'红队 ')+(j%5+1)])],-1);
 $('member').onchange=()=>draw();
 function pitch(g,i,event,destination='field'){
  const cur=g.frames[i],p=cur[5],pads=cur[4],emergency=g.frames[i+1]?.[7]||'';
  let svg=`<defs><pattern id="grid" x="0" y="0" width="60" height="60" patternUnits="userSpaceOnUse"><path d="M0 60 V0 H60" stroke="#314b5b" stroke-width="1" fill="none"/></pattern></defs>
   <rect x="-300" y="-240" width="600" height="480" rx="3" fill="#152d3e" stroke="#678593" stroke-width="2"/>
   <rect x="-300" y="-240" width="600" height="480" fill="url(#grid)"/>
   <path d="M0 -240V240" stroke="#648796" stroke-width="1.2" stroke-dasharray="4 7"/>
   <circle r="80" fill="#1c3949" stroke="#6d91a0" stroke-width="1.6"/>
   <circle r="4" fill="#80a0ae"/>`;
  pads.forEach((v,k)=>{
   const x=k<3?-120:120,y=120-(k%3)*120;
   svg+=`<g transform="translate(${x} ${y})"><circle r="37" fill="${v?'#174a4b':'#233c45'}" stroke="#426465" stroke-width="2"/>
    <circle r="37" fill="none" stroke="#58bca6" stroke-width="3" stroke-dasharray="${232.48*v/g.capacity} 233" transform="rotate(-90)"/>
    <text y="8" fill="${v?'#a2e1cb':'#6c8d92'}" font-size="21" text-anchor="middle">${v}</text></g>`;
  });
  for(let j=0;j<10;j++){
   const a=j*3,c=j<5?'#68d9ef':'#ff9573',x=20*p[a],y=-20*p[a+1],hp=p[a+2];
   if(!hp)continue;
   const points=g.frames.slice(Math.max(0,i-3),i+1).map(f=>[20*f[5][a],-20*f[5][a+1]].join(',')).join(' ');
   if(i)svg+=`<polyline points="${points}" fill="none" stroke="${c}" stroke-opacity=".4" stroke-width="3" stroke-linejoin="round" />`;
   svg+=`<g transform="translate(${x} ${y})"><title>${j<5?'蓝':'红'} ${j%5+1} · ${fmt(hp)} HP</title>
    ${emergency[j]==='1'?'<circle r="22" fill="none" stroke="#fff" stroke-width="2" stroke-dasharray="4 3"/>':''}
    ${j<5?`<circle r="14" fill="${c}" stroke="#0c202d" stroke-width="2"/>`:`<path d="M0 -18L17 0L0 18L-17 0Z" fill="${c}" stroke="#0c202d" stroke-width="2"/>`}
    <text font-family="Segoe UI,sans-serif" text-anchor="middle" font-weight="700" y="6" font-size="17" fill="#0d2232">${1+j%5}</text>
    <rect x="-14" y="${y<-215?20:-24}" width="28" height="4" rx="2" fill="#415866"/>
    <rect x="-14" y="${y<-215?20:-24}" width="${28*hp/100}" height="4" rx="2" fill="white"/></g>`;
  }
  const sel=+$('member').value;
  if(event&&event.proposal!=='Retreat'){
    let x,y,gone,isPad=event.proposal==='Hold';
    if(isPad && event.pad>=0){x=event.pad<3?-120:120;y=120-(event.pad%3)*120;gone=pads[event.pad]===0}
    else if(!isPad&&event.focus>=0){x=20*p[3*event.focus];y=-20*p[3*event.focus+1];gone=!p[3*event.focus+2]}
    if(x!=null)svg+=`<g transform="translate(${x} ${y})" stroke="#ffe39b" fill="none" stroke-width="2.5"><circle r="${isPad?43:20}" stroke-dasharray="7 5"/>${gone?'<path d="M-9 -9L9 9M-9 9L9 -9" stroke-width="4"/>':''}</g>`;
  }
  if(destination!=='field'){
    put(destination,svg.replace('id="grid"','id="'+destination+'grid"').replace('url(#grid)','url(#'+destination+'grid)'));
    return;
  }
  if(sel>=0){
    const [x,y,hp]=p.slice(sel*3,sel*3+3);
    svg+=`<g transform="translate(${x*20} ${-y*20})"><circle r="26" fill="none" stroke="#fff" stroke-width="3"/><circle r="13" fill="${!hp?'#8796a2':sel<5?'#68d9ef':'#ff9573'}"/><text text-anchor="middle" y="6" font-size="17" font-weight="bold" fill="#0d2232">${sel%5+1}</text></g>`;
    set('memberinfo',`位置 (${fmt(x,2)}, ${fmt(y,2)})　·　${fmt(hp,2)} HP　·　${!hp?'已退场，显示最后位置':!g.decisions[i]?'已结束':sel>=5?'对手脚本':emergency[sel]==='1'?'安全树抢占':g.arm==='B1'?'行为树':'PPO 执行'}`)
  }else set('memberinfo','位置重叠时，选择角色可单独查看坐标、HP 和当前控制方式。');
  put('field',svg);
 }
 function draw(){
  const g=active;const f=g.frames[frame];const [tick,z,mode,score,pads,p,hash]=f;
  const d=g.decisions[frame],last=frame===g.frames.length-1;
  for(let j=0;j<2;j++){
    const hp=p.slice(15*j,15*(j+1)).filter((v,i)=>i%3===2);
    set(j?'redhp':'bluehp',fmt(hp.reduce((a,b)=>a+b,0))+' HP');
    set(j?'redalive':'bluealive',hp.filter(x=>x>0).length+' / 5 在场')
  }
  set('time',fmt(tick/10)+' s');set('point','控制分 '+signed(score,2));
  set('posture',last?'已结束':pp[d[0]]);set('source',last?'—':origin[d[1]]);
  set('redmode',modes[d?d[2]:mode]+(d?.[4]?' · 切换':''));
  set('step',frame+' / '+(g.frames.length-1));set('identifier',g.id+'　·　'+hash);
  $('seek').value=frame;$('seek').setAttribute('aria-valuetext',secs(tick));
  $('previous').disabled=frame===0;$('next').disabled=last;
  let idx=focus;
  if(idx<0){
   if(g.requests.length)g.requests.forEach((e,i)=>{if((e.receipt??g.frames.at(-1)[0])<=tick)idx=i});
   else document.querySelectorAll('.event').forEach(el=>{if(+el.dataset.t<=tick)idx=+el.dataset.i});
  }
  document.querySelectorAll('.event').forEach(el=>{
   const sel=+el.dataset.i===idx;
   el.setAttribute('aria-pressed',String(sel));
   if(sel&&$('events').scrollHeight>$('events').clientHeight){
    const box=el.getBoundingClientRect(),parent=$('events').getBoundingClientRect();
    if(box.bottom>parent.bottom||box.top<parent.top)$('events').scrollTop+=box.top-parent.top-24;
   }
  });
  const e=g.requests[idx];
  pitch(g,frame,e);
  const title=last?tname(g.result)+' · '+(g.end==='clock'?'到时结算':g.end==='mutual'?'同时退场':'一队退场'):
   d[1]==='B1'?'安全树直接控制':`${d[3]} 名蓝队成员执行 PPO`;
  const jump=(t,title)=>t==null?'':`<button data-i="${idx}" data-t="${t}">${title} ${fmt(t/10)} s</button>`;
  if(e){
   const state=e.verdict!=='accepted'?reasons[e.verdict]:e.execute==null?'已接受，未激活':e.cause?'实际激活时'+reasons[e.cause]:'实际激活时前提有效';
   const branch=e.delta!=null?`<p>保持建议 2.5 秒，比逐步规则（起步${pp[e.rule]}）${Math.abs(e.delta)<.0001?'得分相同':(e.delta>0?'高 ':'低 ')+fmt(Math.abs(e.delta),2)+' 分'}。</p>`:'';
   const bind=e.proposal==='Retreat'?'无绑定对象':e.proposal==='Hold'?(e.pad>=0?'保护区 '+(e.pad+1):'无保护区'):'参考红队 '+(e.focus-4)+' 号';
   put('explain',`<strong>#${e.id}　${pp[e.proposal]} · ${state}</strong>
     <p>${bind}${e.receipt!=null&&e.execute>e.receipt?'　·　避险延后 '+secs(e.execute-e.receipt):''}</p>
     <p>${g.dataset==='matched'?'脚本回复，无模型推理':'推理 '+fmt(e.ms,0)+' ms'}　·　${e.receipt==null?'终局未到达':'漂移 '+fmt(e.drift,3)}</p>${branch}
     ${jump(e.snap,'快照')}${jump(e.receipt,'接收')}${jump(e.execute,'执行')}`);
  }else put('explain',`<strong>${title}</strong><p>${g.requests.length?'首条请求已经发出，等待返回时按规则选择姿态。':'此组不调用大模型。点击上方事件，或用左右方向键查看相邻决策。'}</p>`);
 }

 let duo=[],di=0,dl=0,dd=-1,dt=null;
 const gameById=new Map(D.cases.filter(g=>g.dataset==='dev'||g.dataset==='matched').map(g=>[g.id,g]));
 const duoOptions=[
  [97,'Balanced',15,'B3','规则组先恢复，最终获胜'],
  [97,'Aggressive',15,'B3','换一个对手，Full 获胜'],
  [17,'Aggressive',30,'B3','两组的轨迹最终相同'],
  [17,'Balanced',30,'A1','TTL 忽略所有迟到建议'],
  [97,'Counter',5,'A3','对照移除门控的结果'],
  [97,'Counter',5,'push','接收时有效，执行时失效'],
  [17,'Evasive',5,'push','同条件换为推进，Full 获胜'],
  [97,'Balanced',15,'rule','同样等待，规则改变胜负'],
  [17,'Evasive',30,'rule','建议不同，轨迹仍相同']
 ];
 options('duocase',[['','自选配对'],...duoOptions.map((x,i)=>[i,x[4]])],0,false);
 options('duoref',['B3','rule','push','B2','B4','A1','A2','A3'].map(x=>[x,labels.arm(x)]),'B3');
 options('duoseed',[17,43,97].map(x=>[x,x]),97);
 options('duoopp',Object.entries(opponent),'Balanced');
 options('duolag',[5,15,30].map(x=>[x,lagName(x)]),15);
 function stopDuo(){
  clearInterval(dt);dt=null;set('duoplay',di===dl?'重播':'播放')
 }
 function duoDraw(){
   $('duoseek').value=di;
   document.querySelectorAll('#duostages button').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.tick===di*5)));
   set('duotime',secs(di*5));
   $('duoseek').setAttribute('aria-valuetext',secs(di*5));
   $('duoprev').disabled=!di;$('duonext').disabled=di===dl;
   set('duohash',duo.some(g=>di>=g.frames.length)?'一局已结束':dd<0||di<dd?'轨迹摘要相同':'轨迹已分歧');
   for(const [j,g] of duo.entries()){
      const side=j?'right':'left',i=Math.min(di,g.frames.length-1),d=g.decisions[i],p=g.frames[i][5];
      const hp=team=>p.slice(team*15,team*15+15).filter((x,i)=>i%3===2).reduce((a,b)=>a+b,0);
      const e=g.requests.filter(x=>x.receipt!=null&&x.receipt<=i*5).at(-1);
      pitch(g,i,e,side+'field');
      put(side+'stats','<div class="stateline">'+[
       ['蓝方 HP',fmt(hp(0))],['红方 HP',fmt(hp(1))],['执行姿态',!d?'已结束':d[3]?pp[d[0]]:'全部抢占'],['来源',!d?tname(g.result):d[3]?origin[d[1]]:'安全树']
      ].map(([k,v])=>'<div><span>'+k+'</span><b>'+v+'</b></div>').join('')+'</div><p>'+(!d?secs(i*5)+' 终局，保留最后一帧。':'对手'+modes[d[2]]+(d[4]?'，刚刚换挡':'')+'　·　'+d[3]+' 名成员由 PPO 控制')+'</p>');
   }
 }
 function duoSeek(t){di=Math.min(dl,Math.max(0,t));stopDuo();duoDraw()}
 $('duostages').onclick=e=>{
   const target=e.target.closest('button');
   if(target)duoSeek(+target.dataset.tick/5);
 };
 function compareScript(r){
   const d=r.detail;
   $('duostages').hidden=!d;
   if(!d){put('duostages','');return ''}
   const special=r.reference==='push'&&r.full==='e97_1000000_3_5_Full';
   const controls=[[d.first_proposal_tick,'快照'],[d.first_receive_tick,'接收'],[d.first_effective_difference,'姿态不同'],[d.first_state_difference,'轨迹分歧']];
   const question=d.first_request==null?'本局所有提议相同':('建议首次不同　#'+d.first_request+'　'+d.full_tag+' / '+d.control_tag);
   put('duostages','<b>'+question+'</b>'+controls.filter(([t])=>t!=null).map(([t,title])=>
     '<button data-tick="'+t+'">'+title+' '+fmt(t/10)+' s</button>').join('')+'<span>'+
     (d.first_request==null?'两组的选择结果逐条一致。':'Full '+reasons[d.full_verdict]+'，脚本'+reasons[d.control_verdict]+'。')+'</span>');
   let extra='';
   if(special){
     extra+=block('参考角色从 13 HP 变为 0 HP',
       '<p>第五次请求，左侧真实模型给出 Retreat，右侧固定脚本给出 Push。两侧都在 12.5 秒被安全树完全接管。到 13.0 秒有两名蓝队成员可执行，右侧原参考红队 4 号已退场。金色叉号标出该位置。</p>'+
       table(['时间','红队 4 号 HP','红方在场','可执行 PPO','快照年龄','漂移分数'],D.dispatch.times.map(t=>
         [secs(t.tick),t.focus_hp,t.red_alive,t.eligible,secs(t.age),fmt(t.drift,4)]))+
       note('该反例来自固定脚本。180 局真实模型的 642 次激活中，没有出现接收有效、延后执行失效的转变。')+
       '<h3>在 13.0 秒从同一状态再试五种姿态</h3><p>每种保持 2.5 秒或至终局。规则组每半秒重选，起始为 Flank，得 44 分。分数为双方 HP 差加控制净分。</p>'+
       table(['姿态','沿用原对象','允许重选','停止时刻','终局','得分','减去规则'],D.dispatch.branches.map(x=>
        [x.proposal,x.bound_130?reasons[x.bound_130]:'有效',x.retarget_130?'失效':'有效',secs(x.end_tick),x.ended?'是':'否',fmt(x.score,2),signed(x.difference,2)]))+
       '<p>这里固定姿态，整局回放则允许接收新建议。两处结果可能不同。五条分支只来自一个起点。</p>'+
       link('results/dispatch/branches.csv','查看分支表')+'　'+link('results/dispatch/transitions.csv','查看状态变化计数'));
   }
   return extra;
 }
 function matchedTable(lag){
    return block('仅改变建议的来源 · '+lagName(lag),
     '<p>用相同的整数输入、事件触发、等待时长、门控和回退。两种脚本分别和同一批 12 局 Full 配对。轨迹不同后，各自按新状态继续决策。</p>'+
     table(['脚本','Full 胜','脚本胜','仅 Full 胜','仅脚本胜','建议不同','实际姿态不同','轨迹不同'],
       D.matched.filter(x=>x.lag===lag).map(x=>[arms[x.control],x.full_wins,x.control_wins,x.only_full,x.only_control,x.n-x.same_advice,x.effective_difference,x.state_difference]))+
     '<p>三档合计，Full 对固定推进有 29 / 36 对轨迹相同，另 7 对轨迹发生变化。脚本不消耗推理 tokens。全部对局共用一个开发场景。</p>'+
     link('results/matched/pairs.csv','72 个补充配对')+'　'+link('results/matched/summary.csv','按延迟分组'));
 }
 function duoLoad(){
   stopDuo();
   const r=D.duels.find(x=>x.train_seed===+$('duoseed').value&&x.opponent===$('duoopp').value&&x.reference===$('duoref').value&&x.lag===+$('duolag').value);
   if(!r)throw Error('找不到对应的两局');
   duo=[gameById.get(r.full),gameById.get(r.control)];
   dl=Math.max(...duo.map(g=>g.frames.length))-1;
   dd=duo[0].frames.findIndex((f,i)=>f[6]!==duo[1].frames[i]?.[6]);
   if(dd<0&&duo[1].frames.length>duo[0].frames.length)dd=duo[0].frames.length;
   if((dd===-1)!==!!r.same_path)throw Error('配对轨迹摘要不一致');
   $('duoseek').max=dl;
   $('duosplit').disabled=dd<0;
   set('duosplit',dd<0?'全程轨迹相同':'首次分歧 '+secs(5*dd));
   set('duotitle',labels.arm(r.reference));
   const val=(key,name)=>r[key+'_'+name+'_event']==null?'不适用':fmt(r[key+'_'+name+'_time_s'])+(r[key+'_'+name+'_event']?' 秒':' 秒 · 删失');
   const descTime=dd<0?'两局的状态摘要全程相同，调用成本与姿态来源仍可能不同。':'在 '+secs(5*dd)+' 首次记录到不同的状态摘要。回退一步可查看这段运动开始时的选择。';
   const extra=compareScript(r);
   put('duodata',block('这两局有哪些差异',note(descTime)+table(['组别','结果','时长','首次换挡','响应耗时','恢复耗时','激活 / 请求','总 tokens'],duo.map((g,j)=>{
     const k=j?'control':'full';
     return [g.arm,tname(g.result),secs(g.frames.at(-1)[0]),r[k+'_switch_s']==null?'未换挡':fmt(r[k+'_switch_s'])+' 秒',val(k,'response'),val(k,'recovery'),g.requests.length?g.requests.filter(x=>x.execute!=null).length+' / '+g.requests.length:'不调用',nfmt(g.tokens)]
   }))+'<p>同步显示每 0.5 秒决策点的起始状态和本步控制。先结束的一方停在最后一帧。响应与恢复分别从各自的第一次换挡起计。仅观察一对结果无法估计总体收益。</p><p>'+esc(desc[r.reference])+(r.reference==='B3'?' 此处为原生精度规则。首次实验中的模型使用整数距离。':'')+'</p>'+link('results/endpoints/paired_games.csv','原始 216 个配对引用'))+extra+matchedTable(r.lag));
   duoSeek(Math.max(0,dd-1));
 }
 $('duocase').onchange=()=>{
   if($('duocase').value==='')return;
   const x=duoOptions[+$('duocase').value];
   ['duoseed','duoopp','duolag','duoref'].forEach((k,i)=>{$(k).value=x[i]});
   duoLoad();
 };
 for(const id of ['duoseed','duoopp','duolag','duoref'])$(id).onchange=()=>{$('duocase').value='';duoLoad()};
 $('duoplay').onclick=()=>{
   if(dt){stopDuo();return}
   if(di===dl)di=0;
   set('duoplay','暂停');duoDraw();
   dt=setInterval(()=>{di++;duoDraw();if(di>=dl)stopDuo()},500);
 };
 $('duoseek').oninput=()=>duoSeek(+$('duoseek').value);
 $('duoprev').onclick=()=>duoSeek(di-1);
 $('duonext').onclick=()=>duoSeek(di+1);
 $('duosplit').onclick=()=>duoSeek(dd);
 ['duoleft','duoright'].forEach((id,j)=>$(id).onclick=()=>{
   const g=duo[j];changePanel('match');$('example').value='';load(g,Math.min(di,g.frames.length-1)*5);
   $('match').scrollIntoView({block:'start'});
 });
 function renderGate(changed=false){
   const k=$('cohort').value,src=D.suites[k],s=src.summary;
   const ls=unique(src.arms.map(x=>x.lag)).sort((a,b)=>a-b);
   const lag=+options("tier",ls.map(l=>[l,lagName(l)]),changed?ls[0]:$('tier').value);
   const part=s.measured?[{group:'Full',...s.measured}]:src.arms.filter(x=>x.lag===lag).sort((a,b)=>Object.keys(arms).indexOf(a.group)-Object.keys(arms).indexOf(b.group));
   const loose=$('criterion').value==='loose';
   let html=block('实际执行与代价 · '+lagName(lag),
     '<p>每行跨三个训练种子汇总。分母用实际激活次数，整队被抢占时从首次交给 PPO 的时刻算起。零激活局单列。</p>'+
     table(['组别','胜 / 局','接受 / 送达','失效 / 激活','失效率','零激活局','回退时间','每局 tokens','AI P99 (ms)'],
      part.map(x=>[x.group,`${x.wins} / ${x.games}`,`${x.accepted} / ${x.delivered}`,`${loose?x.relaxed_invalid:x.invalid} / ${x.activated}`,
       pct(loose?x.relaxed_fraction:x.invalid_fraction),x.zero_activation,pct(x.fallback_fraction),nfmt(x.tokens_per_match),fmt(x.ai_p99,4)]))+
     note(loose?'允许替换为任何存活目标或有效保护区，另检查侧移点边界。这里检验最低可执行条件。':'检查原快照中的目标、保护区和侧移点。对象变化并不一定导致低层动作失败。切换判据可比较两种解释。')+
     '<p>回退时间不含首次请求等待。接受率分母排除终局仍未送达的返回。AI P99 是每队决策区段，不含模型推理、渲染与写盘。</p>'+
     link(src.source+'/verified/by_arm.csv','查看各组原始汇总'));
   const warm=s.measured||s;
   const label=k==='warm'?'预热后的 6 局':'本批次全部延迟';
   html+=`<div class="grid"><article class="panel"><h2>${label}</h2>${kpis([['发起请求',nfmt(warm.issued)],['接受',warm.accepted],['拒绝',warm.rejected]])}
     ${bars([['实际激活',warm.activated/warm.issued,nfmt(warm.activated)],['未交付',warm.ended/warm.issued,nfmt(warm.ended),'third'],['被拒绝',warm.rejected/warm.issued,nfmt(warm.rejected),'second']])}
     <p>本批共 ${nfmt(warm.tokens)} tokens，拒绝的请求用了 ${nfmt(warm.tokens_rejected)} tokens。模拟每分钟 ${nfmt(warm.tokens_per_sim_min)} tokens。</p>
     </article><article class="panel"><h2>时钟与主线程预算</h2>
     ${table(['测量','结果'],[['队伍决策 P50',fmt(warm.ai_p50,4)+' ms'],['队伍决策 P99',fmt(warm.ai_p99,4)+' ms'],['≥ 0.5 ms',warm.over_budget+' / '+warm.decisions],['推理 P50',fmt(warm.inference_p50,2)+' ms'],['推理 P95',fmt(warm.inference_p95,2)+' ms'],['帧间隔 P99',fmt(warm.frame_p99,2)+' ms']])}
     <p>${k==='warm'?'预热局保留在日志与下表中，主表只显示随后两类对手。':lag===-1?'按真实返回在下一个决策点交付。':'按模拟时钟精确交付。若响应未到，仿真会停在交付点等待。'}</p></article></div>`;
   if(k==='warm'){
     html+=block('预热局与复测局',table(['样本','局数','决策数','超预算','AI P99 (ms)'],[['全量',s],['预热',s.warmup],['复测',s.measured]].map(([t,x])=>[t,x.games,x.decisions,x.over_budget,fmt(x.ai_p99,4)])));
   }
   if(src.branches.length){
    const title={all:'全部',precondition:'到达时前提失效',drift:'因漂移拒绝',others:'其余',invalid_executed_on_receipt:'前提失效仍获接受',full_rejected:'Full 拒绝'};
    const rows=src.branches.filter(x=>x.weight==='distinct');
    html+=block('短时分支 · 全部延迟','<p>固定同一段历史，比较随后 2.5 秒的建议姿态与逐步规则回退。计分为 HP 差加中心控制分。每行内部去重，行与行可能重叠。</p>'+
      table(['请求子集','不同起点与提议','提议更高','相同','提议更低','平均分差','首步动作相同'],rows.map(x=>[title[x.category],x.requests,x.better,x.tied,x.worse,signed(x.mean_delta,2),x.same_micro]))+
      link(src.source+'/branches/contrasts.csv','逐条配对记录'));
   }
   const th=D.transfer;
   html+=block('漂移阈值的外推检查','<p>在验证轨迹中，只统计仍具备客观前提、却被漂移分数拦下的候选。校准与复查分别使用不重叠的 16 个场景。统一阈值为 '+th.theta+'。</p>'+
     table(['模拟延迟','校准额外拒绝率','复查额外拒绝率','复查拒绝 / 条件有效'],[5,15,30].map(l=>{const r=th.results[l];return [lagName(l),pct(D.calibration.results[l].additional_rejection_fraction,2),pct(r.additional_rejection_fraction,2),nfmt(r.drift_rejected)+' / '+nfmt(r.valid)]})));
   if(k==='dev'){
     const ps=D.pairs.filter(x=>x.lag===lag&&x.seed==='All');
     const frontier=D.cost.filter(x=>x.lag===lag&&!x.dominated_by);
     html+=block('相同场景的配对胜负 · '+lagName(lag),'<p>每行是训练种子和对手都相同的 12 对。B2 与 B3 跨延迟复用。相同胜负可以来自不同路径。</p>'+
       table(['对照','Full 胜','对照胜','仅 Full 胜','仅对照胜','胜利状态相同','轨迹摘要相同'],ps.map(x=>[x.reference,x.full,x.control,x.gain,x.loss,x.same_win,x.same_path]))+
       note('若只比较胜局数与平均每局 token，在这档延迟的模型组内，没有被其他组同时比下去的有 '+frontier.map(x=>x.group).join('、')+'。这里没有权衡失效、回退或运行时间。')+
       link('results/endpoints/paired_games.csv','查看逐对记录')+'　'+link('results/endpoints/cost.csv','查看成本与胜局'));
     const r=D.recovery.filter(x=>x.opponent==='All');
     html+=matchedTable(lag);
     html+=block('换挡后的响应与恢复 · 全部延迟','<p>从对手首次换挡开始。首次有效姿态改变按控制来源分开。局末仍无改变的记录在响应时间分析中右删失。</p>'+
      table(['组别','换挡局','改变姿态','来自模型','来自回退','响应中位数 (s)','表现恢复','恢复时仍未改变¹'],
        r.map(x=>[x.group,x.switched,x.response_events,x.first_llm,x.first_fallback,fmt(x.response_median),x.recover_events,x.before_change]))+
      '<p>¹ 包括整局未改变姿态的情况。恢复要求连续两个 1 秒窗口的 HP 差变化均不为负，僵持也可能达标。响应中位数按 Kaplan–Meier 估计，横线表示观测期内未达到。</p>'+
      link('results/network/verified/recovery.csv','逐局时间及响应来源')+'　'+link('results/network/verified/recovery_summary.csv','分对手及不同恢复标准'));
   }
   put('gatebody',html);
 }
 options('cohort',Object.entries(D.suites).filter(([,v])=>!v.scripted).map(([k,v])=>[k,v.title]),'dev');
 $('cohort').onchange=()=>renderGate(true);$('tier').onchange=()=>renderGate();$('criterion').onchange=()=>renderGate();
 function renderPolicy(){
   const seed=$('training').value,align=D.align[seed],training=D.training[seed];
   const zs=['Surround','Push','Flank','Hold','Retreat'];
   const metric={Surround:'圆方差',Push:'径向进展',Flank:'侧向位移',Hold:'保护区占比',Retreat:'距离增量'};
   const mid=(z,t)=>D.middle.find(x=>x.train_seed==seed&&x.z===z&&x.origin_s===t).diff;
   let html=block('姿态响应 · 种子 '+seed,kpis([['训练步数',nfmt(training.steps)],['初态成组比较',128],['初筛通过',zs.filter(z=>align[z].passed).length+' / 5']])+
    table(['姿态','指标','减去','最低差值','初态差值','95% 区间','4 秒起点','8 秒起点'],zs.map(z=>{
     const a=align[z];return [pp[z]+' '+z,metric[z],pp[a.reference],fmt(a.threshold,2),fmt(a.difference,3),a.ci95.map(n=>fmt(n,3)).join(' 至 '),fmt(mid(z,4),3),fmt(mid(z,8),3)]
    }))+
    '<p>每个起点运行五个姿态各 2.5 秒。初态区间按场景成组重采样 4,000 次。中局从 B1 轨迹分支，使用另一个验证段，属于追加诊断。</p>'+
    link('results/checked/ppo'+seed+'/probe/alignment.csv','初态轨迹读数')+'　'+link('results/midgame/comparison.csv','中局比较'));
   const groups={...D.baseline['0'],...D.baseline[seed]};
   html+=block('开发基线 · 每组 32 个场景 × 4 个对手','<p>表中按胜局数显示。B1 与训练种子无关。B2、B3 采用上方选中的同一模型。</p>'+
    table(['组别','持续接近','拉开距离','阈值切换','反应式切换','胜 / 平 / 负','胜率','AI P99 (ms)'],Object.entries(groups).map(([g,r])=>[g,...Object.keys(opponent).map(o=>r[o].win+' / 32'),[r.All.win,r.All.draw,r.All.loss].join(' / '),pct(r.All.win_fraction),fmt(r.All.p99,4)])));
   const ep=D.endpoints.filter(x=>x.opponent==='All'&&x.seed==='All');
   html+=block('在场与恢复时间 · 汇总所有训练种子','<p>原始 896 局按轨迹摘要匹配补录。用初始 5 名成员计算平均在场时间，每 0.5 秒取一次人数。分位数由遇到换挡的局估计，未达到条件的局保留至局末。</p>'+
     table(['组别','胜率及探索性 95% 区间','每人平均在场 (s)','全队退场','换挡局','响应中位数 (s)','恢复中位数 (s)','恢复删失'],ep.map(x=>[x.group,pct(x.win_rate)+' 〔'+pct(x.lo)+'–'+pct(x.hi)+'〕',fmt(x.member_seconds,2),x.blue_zero,x.switched,fmt(x.response_median),fmt(x.recovery_median),x.recovery_censored]))+
     '<p>B1 没有姿态层，B2 姿态固定。获胜也会终止计时。这里的胜率区间按 32 个场景成组重采样，不能用于仅有一个场景的模型组。</p>'+
     link('results/endpoints/summary.csv','基线分层读数')+'　'+link('results/endpoints/baselines.csv','逐局终点'));
   html+=block('场景敏感性 · 另一批开发场景','<p>仅改变双方保护区容量。B1 每个容量 128 局，B2、B3 每个容量 384 局。此表固定汇总所有训练种子。</p>'+
    table(['保护区容量','B1 胜率','B2 胜率','B3 胜率','B3 在保护区时间占比'],[0,4,16,32].map(cap=>[cap===16?'16 · 原设置':cap,...['B1','B2','B3'].map(g=>pct(D.capacity[g][cap].rate)),pct(D.capacity.B3[cap].protected)]))+
    note('保护区容量改变了规则组的表现。原场景的胜率接近上限，很难再用胜率区分强策略。')+link('results/capacity/comparison.csv','查看按模型及对手拆分的结果'));
   const names={native:'原生',rounded:'整数',shared:'一位小数',event:'事件触发',delay5:'延迟 0.5 秒',delay15:'延迟 1.5 秒',delay30:'延迟 3 秒'};
   const agr=D.agreement;
   html+=block('规则对照 · 精度与调度','<p>以下 5,376 局只使用相同规则和三个 PPO，含 768 局原生复核。每格 384 局。整数和一位小数与原生比较，事件与一位小数比较，延迟加门控与事件比较。</p>'+
     table(['条件','容量 16 胜局','轨迹变化','每局调用','容量 4 胜局','轨迹变化','每局调用'],Object.entries(names).map(([id,label])=>[label,...[16,4].flatMap(cap=>{
        const x=D.precision.find(d=>d.capacity===cap&&d.condition===id);
        return [x.wins,x.changed,fmt(x.issued_per_match,2)];
     })]))+note('单独看第一轮的 '+agr.n+' 条模型请求，使用相同整数读数重算的规则与模型有 '+agr.agree+' 次给出同一姿态。模型有 '+agr.model.Push+' 次选择推进。重复快照未去重。')+
     link('results/precision/summary.csv','配对差值与探索区间')+'　'+link('results/precision/agreement.json','规则与模型选择分布'));
   const vals=Object.entries(D.validation);
   if(vals.length)html+=block('提示筛查 · 成对移除历史','<p>同一版本内保持当前状态不变，只改变近期趋势。各版本使用不同验证场景，不直接比较胜率。</p>'+table(['版本','主要建议','标签种类','改变决策','无保护区仍选 Hold¹','工程筛查'],vals.map(([name,s])=>{
    const [tag,n]=Object.entries(s.history.tags).sort((a,b)=>b[1]-a[1])[0],p=D.noPad[name];
    return [name.split('-')[1],pp[tag]+' '+n+' / 64',Object.keys(s.history.tags).length,s.changed+' / 64',p?((p.after.Hold||0)+' / '+p.n):'—',s.passed?'通过':'未通过']
   }))+'<p>¹ 对保护区最近的 16 个快照，把保护区距离改成 −1。这是额外构造的输入检查，与真实匹配对局分开。</p>');
   put('policybody',html);
 }
 function renderBT(){
   const order=D.order;
   let html=block('相同任务只改变条目顺序','<p>两臂各 25 项，使用相同的优先级编号、文本、例子、解码约束及检查器。按任务交替调用。两次输出都必须通过同一份规格。</p>'+
     table(['输入顺序','严格格式','原始全通过','剪枝后','限两步修复后','剪枝前后节点数','tokens'],[['ordered','顺序'],['shuffled','乱序']].map(([k,t])=>{
        const x=order[k];return [t,x.syntax+' / 25',x.raw_pass+' / 25',x.pruned_pass+' / 25',x.final_pass+' / 25',x.before+' → '+x.after,nfmt(x.tokens)];
     }))+note('原始输出中，只有顺序版通过的任务有 '+order.raw_pass['10']+' 项，两版都没通过的有 '+order.raw_pass['00']+' 项。语法约束无法保证优先级正确。')+
     link('results/smv-order/summary.csv','查看配对结果')+'　'+link('results/smv-order/01-shuffled.json','查看乱序请求与原始回答'));
   for(const [task,stats] of Object.entries(D.offline)){
     const name=task==='v1'?'按优先级给出的清单':'打乱顺序的带编号任务';
     html+=block(name,'<p>两组使用相同任务文本与本地模型。分母均为 25 项规格，解析失败仍留在总样本中。</p>'+
      table(['生成方式','严格格式','原始全通过','剪枝后','限两步修复后','剪枝前后节点总数','tokens'],Object.entries(stats).map(([arm,x])=>[arm==='free'?'自由生成':'模式约束',x.syntax+' / 25',x.raw_pass+' / 25',x.pruned_pass+' / 25',x.repaired_pass+' / 25',x.syntax?x.nodes_before+' → '+x.nodes_pruned:'无可解析树',nfmt(x.tokens)]))+
      (task==='v1'?'<p>此组达到上限，未观察到格式约束或剪枝带来的额外收益。</p>':'<p>这组的句式和例子也发生了变化。自由生成中 6 次达到长度上限，另有 '+D.fences.json+' 次去掉代码围栏后可解析为普通 JSON，其中 '+D.fences.schema+' 次符合指定结构。节点数只针对可解析树计算。</p>')+
      link('results/smv-'+task+'/summary.csv','逐项验证结果'));
   }
   const tags={redundant:'重复分支',swap:'交换优先级',omission:'删除兜底',wrong_action:'动作错配',three_faults:'三个错误'};
   html+=block('人工注错检查','<p>这些是专门构造的测试树，不计入模型产出率。每项对全部 128 个条件组合检查剪枝前后行为。</p>'+
     table(['注错方式','棵数','原始通过','修复后通过','比较次数'],Object.entries(tags).map(([v,name])=>{const p=D.stress.filter(x=>x.mutation===v);return [name,p.length,p.filter(x=>x.initial==='True').length,p.filter(x=>x.final==='True').length,sum(p,'trace')]})));
   const cn=['无行动条件','紧急避险','移交 PPO','留守保护区','靠近有效保护区','接近对手','低 HP 拉开','等待'];
   html+=block('在线各组共享的优先级树','<p>每个决策点从上向下重新判断，首个符合条件的分支生效。紧急状态有单独的进入和退出距离。</p>'+
    table(['优先级','条件','叶节点','行为'],D.registry.map((r,i)=>[i+1,r.guard,r.action,cn[i]]))+
    note('验证结论限于离散布尔条件、一步行为和回执的有限状态抽象，不能保证三维引擎的所有连续状态。')+
    link('results/smv-controls/canonical/pass0.smv','NuSMV 模型')+'　'+link('results/smv-controls/canonical/pass0.txt','检查器输出')+'　'+link('results/checked/audit/cases.csv','C# 真值表'));
   put('btbody',html);
 }
 $('training').onchange=renderPolicy;
 set('foot',nfmt(D.cases.length)+' 局可回放 · 日志与终局摘要已核对');
 renderGate(true);renderPolicy();renderBT();duoLoad();
 const initial=D.cases.find(g=>g.dataset==='dev'&&g.seed===17&&g.arm==='Full'&&g.opp==='Balanced'&&g.lag===15);
 load(initial,15);
 function openStory(){
   if(location.hash==='#deferred'){
     changePanel('match');$('example').value='0';$('example').onchange();
   }else if(location.hash==='#counterexample'||location.hash==='#matched-rule'){
     changePanel('pair');$('duocase').value=location.hash==='#counterexample'?'5':'7';$('duocase').onchange();
   }
 }
 openStory();window.addEventListener('hashchange',openStory);
 window.addEventListener('beforeunload',pause);
})();
