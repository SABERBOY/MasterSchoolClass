function clockBrowser(bundle){
 const codebook={A1:"四策略",A2:"加分时机",A3a:"训练收集",A3b:"拟合目标",A5a:"固定与借用",A5b:"校准五问",A6:"时机复验",A7:"训练历史",A10:"重抽训练",B1:"定向实问",B3:"分值替代",B8:"历史查表",C0:"接线检查",C1:"源图采集",C2:"选择",C3local:"本地迁移",C3real:"在线迁移"};
 const data=bundle.values.map(v=>Object.fromEntries(bundle.fields.map((k,i)=>[k,v[i]])));
 const root=$("#runtime");
 const fields=["实验","地图配置","模拟延迟","查看指标"];
 root.innerHTML=`<div class="row"><div><p class="eyebrow">运行与控制</p><h2>对手换策略后，多久才有变化？</h2></div>
  <button class="button" id="clockSave">导出所选组</button></div>
 <div class="pairFields clockFields">${fields.map((v,i)=>`<label class="fld"><span>${v}</span><select id="clk${i}"></select></label>`).join("")}</div>
 <p id="clockNote" class="note"></p><div id="clockBody"></div><p id="clockFoot" class="note"></p>
 <details><summary>响应、恢复、删失与计算口径</summary>
 <p>起点是对手第一次切换。响应看我方下次实际执行不同姿态的时间。恢复要求双方净生命差在两个相邻的一秒比较中连续没有恶化，最早为两秒。二者单独计时，恢复可以更早出现。</p>
 <p>只用发生过对手切换的对局计算时间。至终局没看到事件时，在终局右删失。三秒内实见率除以发生过切换的局数，假设提前结束而未见事件的对局以后都能在三秒内发生，可得表内上界。KM 为 Kaplan–Meier 估计，按精确分数求首次到达 50% 的时间。随访不足或未到达的项目留空。切换本身受对局时长影响。</p>
 <p>每条延迟下，三份固定 PPO 权重使用相同场景和对手。标准差按三个胜率的样本标准差计算。CPU 统计覆盖每个决策步的控制段。并行采集时可能竞争资源。P99 小于 0.5 毫秒是控制段目标，无法代表整帧、模型服务或终端实时性能。</p>
 <p>胜率包含平局。门控与模型记录中，E1 指原对象失效，E2 是首次实际使用时不可执行。未用词元含拒绝、结束或没有实际执行的回答。局内账单不含预热，另见源数据。导出含当前实验、地图和延迟的全部指标。</p></details>`;
 const [stage,map,lag,view]=fields.map((_,i)=>$("#clk"+i));
 const labels={response:"姿态响应",recovery:"净生命差恢复",sequence:"事件顺序",seeds:"权重波动",cpu:"控制段 CPU",gate:"执行安全",bill:"模型工作量"};
 options(stage,bundle.stages.map(k=>[k,k+" · "+(codebook[k]||"布局复验")]));
 options(lag,[["all","全部"],[5,"0.5 秒"],[15,"1.5 秒"],[30,"3 秒"]]);
 options(view,Object.entries(labels));
 let group;
 function draw(){
  group=data.filter(r=>r.stage===stage.value&&r.profile===map.value&&String(r.lag)===lag.value);
  if(!group.length)throw Error("clock selection empty");
  const k=view.value,rows=[],method=x=>esc(label(x.label));
  let head,note,foot="可横向滚动查看各列。数据来自 proof4 下的 timing、precision 和相应实验的 derived 表。";
  if(["response","recovery"].includes(k)){
   head=["方法","全部局","对手已切换","事件","终局删失","3 秒内实见","假设上界","KM 3 秒","KM 中位秒"];
   note=labels[k]+"从对手第一次切换开始计时。只有出现切换的对局进入时间分析。上界是对随访不足的假设。";
   for(const r of group){
    const f=a=>r[k+"_"+a];
    rows.push([method(r),n(r.games),n(r.switched),n(f("events")),n(f("censored")),pct(f("observed_fraction")),pct(f("upper_if_unknown")),pct(f("exact_by3")),fmt(f("median"),1)]);
   }
  }else if(k==="sequence"){
   head=["方法","未切换","已切换","先响应","先恢复","同时","仅响应","仅恢复","均未观察"];
   note="先后顺序只比较两个事件都能观察到的部分。右侧三列保留观察不完整的对局。";
   for(const r of group)rows.push([method(r),...[r.games-r.switched,r.switched,r.response_first,r.recovery_first,r.same,r.only_response,r.only_recovery,r.neither].map(n)]);
  }else if(k==="cpu"){
   head=["方法","决策步","P50","P95","P99","最大","≥ 0.5 ms","P99 达标"];
   note="单位为毫秒。直接合并所有决策步取分位数，达标条件是 P99 严格小于 0.5。";
   for(const r of group)rows.push([method(r),n(r.steps),...[r.p50_ms,r.p95_ms,r.p99_ms,r.max_ms].map(x=>fmt(x,4)),n(r.ge_05),r.within_target?"是":"否"]);
  }else if(k==="seeds"){
   head=["方法","对局","胜","平","胜率","PPO 17","PPO 43","PPO 97","样本标准差"];
   note="三份微策略分别统计。标准差用百分点表示，固定权重间的波动无法直接外推到另一种架构。";
   for(const r of group)rows.push([method(r),n(r.games),n(r.wins),n(r.draws),...[r.win_fraction,r.win_17,r.win_43,r.win_97].map(x=>pct(x,2)),fmt(100*r.sd_seeds)]);
  }else if(k==="gate"){
   head=["方法","发出","接收","实际执行","E1","E2","持续失效步","控制覆盖","切换 / 分","快速切换 / 分"];
   note="控制覆盖是有效微操步中由提议控制的比例。切换率按模拟分钟计，紧急接管时的决策也计入原始记录。";
   for(const r of group)rows.push([method(r),...[r.issued,r.accepted,r.executed,r.E1,r.E2,r.continued_bad].map(n),pct(r.step_coverage),fmt(r.actual_switches_min),fmt(r.rapid_min)]);
  }else{
   head=["方法","局数","五问请求","模型生成","词元","词元 / 局","未用词元","未用占比","被拒词元"];
   note="每次完整请求生成五次。词元为实际输入与输出之和。使用历史五问拟合或查表的方法也可能在对局内零生成。";
   for(const r of group)rows.push([method(r),n(r.games),n(r.invocations/5),n(r.invocations),n(r.tokens),fmt(r.tokens_game,1),n(r.not_used_tokens),r.tokens?pct(r.not_used_tokens/r.tokens):"—",n(r.rejected_tokens)]);
  }
  $("#clockNote").textContent=note;$("#clockBody").innerHTML=table(head,rows);$("#clockFoot").textContent=foot;
 }
 function refresh(){
  const maps=[...new Set(data.filter(r=>r.stage===stage.value).map(r=>r.profile))];
  options(map,maps.map(k=>[k,mapCN[k]]),map.value);
  draw();
 }
 stage.addEventListener("change",refresh);
 for(const e of [map,view,lag])e.addEventListener("change",draw);
 $("#clockSave").addEventListener("click",()=>downloadCSV([stage.value,map.value,lag.value,"audit"].join("-")+".csv",[bundle.fields,...group.map(r=>bundle.fields.map(k=>r[k]))]));
 refresh();
}
clockBrowser(DATA.clock);
