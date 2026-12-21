"""Provenance and accounting pages, also used for checking the scope of summary claims."""
from paper4 import *

def inventory():
    s=load(P/'census/summary.json')
    d={r['scope']:r for r in data('census/subsets')}
    need(sum(d[k]['games'] for k in 'ABC')==s['games']==s['archived_games']==s['replay_games'],'game census')
    need(s['archived_branches']==s['branches']==s['opportunities']*6,'fork census')
    lead='同一场比赛可以出现在多张表和多次重演中。先按实验任务数一次原跑，再按用途区分接线、采样、选型和评估。分支检验与模型重问均不增加独立的整局样本。'
    keys=('games','batches','issued','invocations','branches')
    body=heading('受控比赛和单次机会','生成计五个候选的实际问答次数，未加预热')
    tabdata=[[title,*[n(v[k]) for k in keys]] for title,v in [('A 状态机制',d['A']),('B 战术情境',d['B']),('C 跨图',d['C']),('三部分合计',s)]]
    body+=tab('实验|受控局|批次|提议|局内生成|干预分支',tabdata,mark=[3])
    body+=p(f'其中接线 {n(d["wiring"]["games"])} 局，训练收集 {n(d["training"]["games"])} 局，源图选型 {n(d["selection"]["games"])} 局，评估 {n(d["assessment"]["games"])} 局。所有受控局逐批按原回复复跑，存入压缩档后再用独立播放器执行。')
    body+=heading('对局以外的工作','保留真实成本，重复执行与独立样本分开计数')
    body+=tab('任务|原始数量|口径',[
       ['共同前史的机会',n(s['opportunities']),'每个机会实跑五种姿态加动态规则'],
       ['原生组',n(s['native_games']),'无模拟延迟，每种所需条件只跑一次'],
       ['姿态分支',n(s['native_branches']),'C6 强制换入姿态，排除不可测起点'],
       ['补给干预',n(s['refill_other']),'C6x 新条件，剔除重复基准分支'],
       ['复用问答重演',n(s['question_replays']),'B8 重现 B1 的同组路径，不新增问答']],style='prose')
    body+=heading('实际模型工作量','输入和输出词元合计，含单独核对与预热')
    k=[('比赛中','invocations','tokens'),('预热','warm_invocations','warm_tokens'),
       ('服务核对','service_generations','service_tokens'),('文字干预','text_generations','text_tokens'),
       ('合计','all_recorded_generations','all_recorded_tokens')]
    body+=tab('来源|生成次数|词元数',[[a,n(s[b]),n(s[c])] for a,b,c in k],mark=[4],style='tight')
    body+=small('批内模型提议每份五次生成。统计不包括复用的前三阶段历史、未作新推理的分支、同一回复的多次重放及软件单元测试。')
    page(D4,'inventory','复核   |   01','实际执行了多少场比赛和推理？',lead,body,
        'census / accounting、subsets、summary　·　C6 / derived / summary　·　B4 / session','slim')

def safety():
    s=load(P/'census/summary.json');d=data('census/subsets')
    t=[get(d,scope=c) for c in 'ABC']+[s]
    lead='先按每个实验的真实询问和派发逐笔复核，再汇总到同一张表。方法数、局长、触发条件与工作负载均不同，不能直接把 A、B、C 的总量当作方法排名。'
    body=heading('从发送到实际控制','每份提议只算一次首用')
    body+=tab('部分|发出|送达|获准|首用|E1|E2|持续无效',[
        [k,*[n(r[h]) for h in ['issued','delivered','accepted','executed','E1','E2','continued_bad']]] for k,r in zip(['A','B','C','合计'],t)],mark=[3],style='tight')
    body+=p(f'全部 {n(s["eligible"])} 个有资格的决策步中，{n(s["proposal_steps"])} 步由已提议的姿态控制，覆盖率 {pct(s["proposal_steps"]/s["eligible"],2)}。原对象失效可能发生在送达时，不能把它当成一次执行违规。')
    body+=heading('模型生成用在了哪里？','不含预热、文字干预及服务核对')
    body+=tab('部分|问答请求|局内词元|拒绝词元|未用词元|未用比例',[
       [k,n(r['requests_with_model']),n(r['tokens']),n(r['rejected_tokens']),n(r['not_used_tokens']),
        pct(r['not_used_tokens']/r['tokens'],2)] for k,r in zip(['A','B','C','合计'],t)],mark=[3])
    body+=small('部分未实际执行的提议在审核时被拒绝。两列有重叠，不能相加。采用五问的对照和完全本地的方法均按受控延迟接收。')
    body+=heading('底层 CPU 计时','按实验、配置、方法分层，合并延迟')
    body+=tab('部分|记录步数|≥ 0.5 ms 步数|比例|P99 未达标 / 组数',[
      [k,n(r['steps']),n(r['ge_05']),pct(r['ge_05']/r['steps'],3),n(r['bad_p99'])+' / '+n(r['bands'])] for k,r in zip(['A','B','C','合计'],t)],mark=[3])
    body+=box('上述时间对应底层控制。请求推理耗时、整局墙钟时长和模拟等待是不同量。模型按单序列实问，同机有并行 CPU 任务。各延迟的响应、恢复、删失与权重离散情况见离线交互页。')
    page(D4,'safety','复核   |   02','哪些提议实际生效，付出了多少成本？',lead,body,
        'census / subsets　·　timing、precision、independent 下的原始累计与分层结果','slim')

def constraints():
    intro='这是硕士论文实验开发阶段的实测记录。所有策略比较均有确定的适用条件。正式测试数据仍保留，方案按实施前后的本地文件和提交顺序追踪，没有外部预注册。'
    body=heading('哪些结论可以使用','与开题报告第 4.2 至 4.4 节对应')
    body+=tab('问题|证据支持的范围|尚不能推出的结论',[
      ['状态与规则','相同底层策略和门控内的差异','一般游戏中纯状态一定更好'],
      ['问答特征','同输入、同规则下的整局增量','仅凭改写敏感性证明语义推理'],
      ['战术条件','按发送状态切换整套选择器','把六种情境增益加成全程效果'],
      ['地图变化','固定布局及指定生成器的表现','任意地形、地图尺寸和掩体规则'],
      ['推理成本','实际调用、词元与本机耗时','另一台设备或商业部署的时延']],style='prose')
    body+=h('保留未通过的检查')
    body+=p('一条控制路径中，获准可以早于实际派发。一次物理轨迹摘要相同，也可能出现不同动作。动作比较保留了边界反例。数值还原分别检查了伤害累加的精度和命中阈值的取整。')
    body+=p('查表组首批日志含未发送的请求模板。保留该批原件后修正日志并重新从第一批运行。旧批不进入正式计数。构建警告、失败检查与复跑结果见按次记录。')
    body+=heading('如何独立复核','数据包内从 fourth / REPRODUCE.md 开始')
    body+=cols(('先检查关键结果','打开交互页面按条件筛选，记下阶段、方法、地图和开局。在 proof4 的原始批次查请求、收件、动作、世界和终局。'),
               ('再选择重建深度','精简 Python 环境可重算统计与报告。Windows 包可让播放器再次执行。重做模型生成需要另备同版模型和服务。'))
    body+=box('优先保留全部已测条件，包括负结果。新的正式比较应在查看新终局前锁定样本、基线、指标和允许的退化范围，并报告模型在强本地替代之上的增量。')
    page(D4,'limits','复核   |   04','结论的适用范围与复核入口',intro,body,
        '第 94、111、117、126、136、142 节　·　fourth / notes、REPRODUCE.md','slim')

def openings():
    z=data('openings/panels');checked=data('openings/seeds')
    total=sum(r['games'] for r in z)
    need(len(set(r['scene'] for r in checked))==len(set(r['digest'] for r in checked))==len(checked),'worlds')
    require_equal(total,load(P/'census/summary.json')['games'],'games and initial states')
    blocks=['A1','A2','A3a','A3b','A6','A10','B','C0','C1','C2','C3','C5','C10','C11']
    titles=['四组与增补','初次及以后','训练轨迹','训练目标','固定时机复验','训练重抽','战术与替代','源图接线','多图拟合','源域选型','留出验证','布局复验']
    titles+=['分流复验','容量与布局']
    contents=[]
    for code,title in zip(blocks,titles):
        batch=[r for r in z if r['panel']==code]
        v=batch[0]
        member='、'.join(r['stage'] for r in batch)
        if code=='C5':member='C50 – C56'
        if code=='C11':member='C110 – C116'
        if code=='C3':member='C3、C7'
        contents.append([member,title,str(v['first'])+' – '+str(v['last']),n(v['openings']),n(sum(r['games'] for r in batch))])
    lead=f'{n(total)} 局受控比赛用了 {n(len(checked))} 个不同开局。对每场比赛按编号重算十名角色的位置和生命值，逐一匹配实际记录。相同编号内配对，独立复验另取编号。'
    body=heading('编号复用与样本数量','不含原生组、重放、支线干预和历史诊断')
    body+=tab('共用开局的任务|用途|场景编号|开局|对局',contents,mark=[2,6],style='tight')
    body+=p('A3a 有意复用上阶段 80 个拟合开局，比较不同策略产生的训练记录。其余受控开局与第三阶段可读任务表无编号或初态交叉。相同起点不要求地图资源相同。')
    changes=sum(r['early_rounding_changed'] for r in checked)
    body+=heading('数值检查','按角色顺序把 x、y、生命值编码成 30 个单精度数')
    body+=p(f'初始偏移的乘积如果先舍入到单精度，{n(changes)} 个开局会出现末位差异。依照实际运行行为保留中间精度到坐标写入时再舍入，全部吻合。两种计算都保留以便复查。')
    body+=box('同一开局内的条件共同重抽。C5、C11 还同时重抽布局。')
    page(D4,'opens','复核   |   03','如何区分配对与重复计算？',lead,body,
        '第 146 节　·　openings / panels、seeds　·　independent 下各组 ledger','slim')

def repeated():
    z=load(P/'consistency/proof.json')
    s=load(P/'census/summary.json')
    require_equal((z['generations'],z['tokens']),(s['all_recorded_generations'],s['all_recorded_tokens']),'same totals')
    data0=data('consistency/comparisons')
    lead='把每道是非题实际发出的完整消息、参数和解码限制一起比较。只有请求体相同才检查答复是否一致。所有原始调用仍然计入总成本。'
    body=heading('逐题对照真实记录','包含服务校对、预热、局内和题面实验')
    buf=[]
    for r in data0:
        name='服务核对' if r['stage'].startswith('check') else r['stage']
        buf.append([name,n(r['bodies']),n(r['unique_here']),n(r['new_global']),n(r['seen_global']),n(r['tokens'])])
    body+=tab('批次|生成数|批内不同题|此前未见¹|重复出现¹|总词元',buf)
    body+=small('¹ 依上表顺序建立索引，相同请求体第一次出现算一条新题，此后每次算重复。第五列包含批内重复及以前批次见过的题目。一个决策通常提五道题，题目数不能当作独立对局数。')
    body+=box(f'逐题共核对 {n(z["generations"])} 次生成，找到 {n(z["unique_inputs"])} 种不同的请求体，重复出现 {n(z["repeated"])} 次。重复中有 {n(z["different_records"])} 条在答案、两项对数概率或计量上与第一次出现不同。')
    body+=heading('分别检查四类差异','同一题可以在不止一列出现')
    body+=tab('范围|Y / N 答案|分值差 Y−N|概率对|词元数',[
        ['合计',*[n(sum(r[k] for r in data0)) for k in ('changed_answer','changed_score','changed_pair','changed_tokens')]]])
    body+=p('每道题分别核对结构化限制、消息顺序与措辞。完整请求体相同只说明给到模型的输入相同，背后的角色位置、动作和后续战况可以不同。')
    body+=small('这一检查使用已经存下的原始回答，不增加生成。统计与检查共用同一批资料，只能说明固定模型、运行栈和本次记录中的重复性，不推断换设备、换模型或随机采样时仍会一致。')
    page(D4,'consistency','复核   |   完整输入与响应','重复遇到相同的问题，答案会变吗？',lead,body,
        'consistency / proof、streams、comparisons　·　census / summary　·　按完整请求体精确匹配','slim')
