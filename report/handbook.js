'use strict';
(()=>{
  const d=window.ARENA,q=(id)=>document.querySelector('[data-table="'+id+'"]');
  const fixed=(x,n=1)=>x==null?'—':Number(x).toFixed(n);
  const pct=(x,n=1)=>fixed(x*100,n)+'%';
  const num=x=>Number(x).toLocaleString('en-US',{maximumFractionDigits:0});
  function table(key,labels,rows,dense=false){
    if(rows.flat().some(x=>x==null||String(x).includes('undefined')||String(x).includes('NaN')))throw Error('Incomplete '+key);
    q(key).innerHTML='<table class="numeric '+(dense?'dense':'')+'"><thead><tr>'+
     labels.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+
     rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>';
  }
  function bars(id,rows){
   document.getElementById(id).innerHTML=rows.map(([label,x,text,style])=>
     '<div class="bar '+(style||'')+'"><div>'+label+'</div><span><i style="width:'+Math.min(100,x*100)+'%"></i></span><b>'+text+'</b></div>').join('');
  }
  const seeds=[17,43,97];
  table('matched',['对照 · 各 36 局','对照胜','仅 Full 胜','仅对照胜','轨迹相同','轨迹不同'],d.matched.filter(x=>x.lag==='all').map(x=>
     [x.control==='rule'?'同条件规则':'固定推进',x.control_wins,x.only_full,x.only_control,x.n-x.state_difference,x.state_difference]),true);
  table('ticks',['时刻','红队 4 号 HP','红方人数','蓝方 PPO 人数','快照年龄','漂移'],d.dispatch.times.map(x=>
     [fixed(x.tick/10)+' 秒',x.focus_hp,x.red_alive,x.eligible,fixed(x.age/10)+' 秒',fixed(x.drift,4)]),true);
  table('dispatch',['姿态','原对象口径','允许重选','结束或截点','得分','减去规则'],d.dispatch.branches.map(x=>
     [x.proposal,x.bound_130?'失效':'有效',x.retarget_130?'失效':'有效',fixed(x.end_tick/10)+' 秒'+(x.ended?'终局':'截点'),fixed(x.score,2),(x.difference>0?'+':'')+fixed(x.difference,2)]),true);
  table('training',['种子','实际步数','训练时间','初态检查','B2 胜局','B3 胜局'],seeds.map(s=>[s,num(d.training[s].steps),fixed(d.training[s].seconds,1)+' 秒',
     Object.values(d.align[s]).filter(x=>x?.passed).length+' / 5',d.baseline[s].B2.All.win+' / 128',d.baseline[s].B3.All.win+' / 128']),true);
  table('alignment',['姿态','参照','最低差','种子 17','种子 43','种子 97'],['Surround','Push','Flank','Hold','Retreat'].map(k=>
      [k,d.align[17][k].reference,fixed(d.align[17][k].threshold,2),...seeds.map(s=>fixed(d.align[s][k].difference,3))]),true);
  const tree=['顺序清单 · 自由','顺序清单 · 约束','改写乱序 · 自由','改写乱序 · 约束','编号顺序 · 约束','编号乱序 · 约束'];
  const rows=[d.offline.v1.free,d.offline.v1.schema,d.offline.shuffled.free,d.offline.shuffled.schema,d.order.ordered,d.order.shuffled];
  table('trees',['每行 25 份规格','严格格式','原始通过','剪枝通过','修复后通过','节点总数'],rows.map((r,i)=>[tree[i],r.syntax,r.raw_pass,r.pruned_pass,r.repaired_pass??r.final_pass,r.syntax?(r.nodes_before??r.before)+' → '+(r.nodes_pruned??r.after):'不适用']),true);
  const lags=[5,15,30],arms=d.suites.dev.arms;
  bars('driftchart',lags.map((lag,i)=>{const value=d.transfer.results[lag].additional_rejection_fraction;
    return [fixed(lag/10)+' 秒',value/.3,pct(value,i===0?3:2),i===2?'bad':'']}));
  table('full',['延迟','接受 / 送达','实际激活','零激活局','启动等待','规则回退'],lags.map(lag=>{
    const r=arms.find(x=>x.lag===lag&&x.group==='Full');
    return [fixed(lag/10)+' 秒',r.accepted+' / '+r.delivered,r.activated,r.zero_activation,pct(r.startup_fraction,2),pct(r.fallback_fraction,2)];
  }));
  const all=['Full','A1','A3','A2','B4'].map(group=>{
     const groupRows=arms.filter(x=>x.group===group);
     return Object.fromEntries(['issued','delivered','activated','invalid','zero_activation','wins','tokens','games'].map(k=>[k,groupRows.reduce((a,r)=>a+r[k],0)]).concat([['group',group]]));
  });
  table('gates',['组别','发出','送达','失效 / 激活','失效率','零激活局','胜局'],all.map(x=>
    [x.group,x.issued,x.delivered,x.invalid+' / '+x.activated,pct(x.invalid/x.activated,2),x.zero_activation,x.wins]),true);
  table('pairs',['模型延迟','Full 胜','B3 胜','只 Full 胜','只 B3 胜','摘要相同'],d.pairs.filter(x=>x.seed==='All'&&x.reference==='B3').map(x=>
    [fixed(x.lag/10)+' 秒',x.full,x.control,x.gain,x.loss,x.same_path]));
  table('baselines',['方案','胜 / 平 / 负','胜率','95% 探索区间','人均在场'],d.endpoints.filter(x=>x.opponent==='All'&&x.seed==='All').map(x=>
    [x.group,[x.win,x.draw,x.loss].join(' / '),pct(x.win_rate,2),pct(x.lo)+' 至 '+pct(x.hi),fixed(x.member_seconds,2)+' 秒']),true);
  bars('capacitychart',[0,4,16,32].map(c=>['容量 '+c,d.capacity.B3[c].rate,d.capacity.B3[c].wins+' / 384',c===16?'':'gray']));
  table('prompt',['版本','主标签','标签种类','移除历史后改变','无保护区仍 Hold'],Object.entries(d.validation).map(([name,x])=>{
     const [tag,n]=Object.entries(x.history.tags).sort((a,b)=>b[1]-a[1])[0];
     return [name.split('-')[1],tag+' '+n+' / 64',Object.keys(x.history.tags).length,x.changed+' / 64',(d.noPad[name].after.Hold||0)+' / 16'];
  }),true);
  table('performance',['批次','决策点','P99 毫秒','最大毫秒','≥0.5 毫秒','推理 P95 毫秒'],[['固定延迟合并',d.suites.dev.summary],['真实冷启动',d.suites.wall.summary],['预热后复测',d.suites.warm.summary.measured]].map(([label,x])=>[label,num(x.decisions),fixed(x.ai_p99,4),fixed(x.ai_max,4),x.over_budget,fixed(x.inference_p95,2)]),true);
  table('cost',['组别','总请求','平均每局 tokens','每模拟分钟 tokens','胜 / 局'],all.filter(x=>x.group==='Full'||x.group==='B4').map(x=>{
     const time=d.cases.filter(c=>c.dataset==='dev'&&c.arm===x.group).reduce((a,c)=>a+c.frames.at(-1)[0],0);
     return [x.group,x.issued,num(x.tokens/x.games),num(x.tokens*600/time),x.wins+' / '+x.games];
  }),true);
})();
