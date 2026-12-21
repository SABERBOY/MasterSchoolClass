"""Mechanism pages. Tables are generated from deposited records, with explicit denominators."""
from paper4 import *

def factorial():
    src='A1/derived/'
    methods=[gp('A1',k) for k in LABELS]
    first=[r for r in data(src+'decisions') if r['metric']=='win']
    require_equal([v['wins'] for v in methods],[1865,1950,1896,1940],'A1 report')
    require_equal([r['evidence'] for r in first],['positive']+['insufficient']*4,'five decisions')
    intro='在第一批 64 个新开局中，纯状态加分版 S+ 比融合版 F0 多赢 54 局。这个差额同时包括加分和模型输入的差异。让双方获得相同的加分后，差距缩小到 10 局。'
    body=heading('四组配对实战','每组 2,304 局，平局计入分母')+tab(
        '选择器|规则加分|胜 / 平|胜率|平均终局优势|每局词元',
        [[cn(t['label']),'0.02' if t['label'] in [F1,S1] else '0',n(t['wins'])+' / '+n(t['draws']),pct(t['win_fraction']),
          f(t['mean_advantage'],3),f(t['tokens_game'],1)] for t in methods],mark=[1])
    body+=h('把 54 局拆成两笔账')+box('<b>S+ - F0 = (S+ - S0) - (F0 - S0)</b><br>纯状态加分净增 85 胜。无加分时加入五问净增 31 胜。相减得到 54 胜，折合 +2.34 个百分点。这个等式只按指定顺序分账。','formula')
    body+=heading('主比较和交互','每个点是左侧减右侧，三份权重共用相同开局')
    body+=dotrows([('交互' if i==4 else label(r),r['estimate'],r['lo'],r['hi'],r['holm']) for i,r in enumerate(first)],step=31)
    body+=small('交互为 (F+ - S+) - (F0 - S0)。区间按开局整簇重抽 10,000 次，逐项显示。右列为 13 项检验族中的校正值。颜色只标示校正后 p 小于 0.05 且区间同向排除零的行。')
    body+=cols(('从状态看模型','不加分时，真实五问相对 S0 转胜 108 局、失胜 77 局。加分后，相对 S+ 转胜 63 局、失胜 73 局。两个差值的方向都未能确认。'),
               ('从模型看规则','融合加分版比 F0 多赢 44 局，边际区间虽在零以上，校正后 p 为 0.1209。无法据此断言规则只对纯状态有效。'))
    page(A,'factor','A1   |   四组交叉对照','把同一条规则交给双方',intro,body,'第 94、130 节   /   A1/derived 下的 groups、pairs、decisions、tests','slim')

def mechanics():
    src='A1/derived/'
    v=load(P/src/'summary.json')
    t=[gp('A1',k) for k in LABELS]
    z=data(src+'divergence')
    need(sum(x['executed'] for x in t)==43354 and len(z)==5,'issued and paths')
    body=stats(('局内提议',n(v['issued']),'两份状态与两份融合策略'),('通过门控',n(sum(x['accepted'] for x in t)),'实际送达 49,122 份'),('实际首用',n(sum(x['executed'] for x in t)),'68 份晚于接收才首次用'))
    body+=h('先看提议如何传到底层')+tab('比较|提议有差|姿态有差|动作有差|同摘要|转胜|失胜',
      [[label(r),*[n(r[c]) for c in ('first_tag','first_posture','first_action','identical','gain','loss')]] for r in z],style='tight')
    body+=small('分母均为 2,304 对。提议有差在共同前史上比较。姿态有差只在至少一人接受微策略控制时计入。同摘要指每半秒记录的物理历史相同。转胜指比较组胜而参照组没有胜，失胜反之。')
    body+=h('再看使用条件和代价')+tab('选择器|送达|实际首用|原对象失效|控制覆盖|局内生成|未用词元比例',
      [[cn(r['label']),n(r['delivered']),n(r['executed']),n(r['E1']),pct(r['step_coverage']),n(r['invocations']),
        pct(r['not_used_tokens']/r['tokens']) if r['tokens'] else '无调用'] for r in t],style='tight')
    body+=p('在 S+ 对 S0 的 2,304 对里，2,295 对提议出现分歧，其中 152 对没有改变微动作。动作改变的 2,143 对里，229 对转胜、144 对失胜。其余动作变化没有跨过“获胜”这条界线。')
    body+=box('F0 与 F+ 合计产生 22,717,334 个局内词元。4,817,718 个词元对应全程未使用的回答，其中包含被拒绝回答的 2,265,030 个词元。两项不能相加。五问的原始答案、入选姿态与实际执行都单独留存。')
    page(A,'paths','A1   |   执行路径','什么样的差异能改变胜负？','一个不同的提议可能在送达前结束，也可能被门控拦住、被其他指令覆盖，或被紧急行为接管。先区分这些去向，再看战斗结果。',body,
        '第 130 节   /   A1/derived 下的 divergence、events、groups、summary','slim statpage')

def historical():
    summary=[]
    for k in ('N2','P2','Q'):
        r,a,b=[compare4('A4measures/actual',x,y,stage=k) for x,y in [(S1,'v9e'),(F0,'v9e'),(S1,F0)]]
        summary.append([k,n(r['pairs']),n(r['ref_wins']),n(r['wins']),n(a['wins']),pp(r['win_delta']),pp(b['win_delta'])])
    body=heading('旧开发数据重新配对','最后两列为胜率差，单位为百分点')+tab(
        '批次|每组局数|五问胜|S+ 胜|F0 胜|S+ - 五问|S+ - F0',summary)
    body+=small('主图 p16d90，统一使用 Shield。N2、P2 和 Q 的数据已用于形成假设，按批列出。不同批次可能共享开局，不合并为独立证据。')
    body+=h('原始五问没有直接针对最终结果训练')
    body+=p('模型依次判断包围、推进、侧翼、固守和撤退是否合适。原始策略对每项取 Y 与 N 的对数概率差，直接执行最高分提议的正常送审流程。分值反映模型对题面的回答倾向，不能直接读成某个姿态的取胜概率。')
    body+=p('状态策略先看同一时刻的五种实测后续结果，再用监督学习排出顺序。它能利用本环境里不同动作长期的得分倾向。融合器也接受这种监督，并多用五问分值。三者拥有相同的当前物理信息。')
    body+=h('怎样把第一个分歧和后面的影响分开')
    body+=cols(('原整局','在旧 Z 组，S+ 相对 S0 转胜 213 局，失胜 169 局，净增 44 胜。规则加分从开局到结束都可能介入，后续轨迹随之变化。'),
               ('单次干预','在两者首先选出不同姿态的 2,230 个可用起点，各执行一次分支干预。S+ 转胜 179 次、失胜 186 次，净少 7 胜。其后都用同一动态规则。'))
    body+=box('第一处分歧的单次替换没有重现整局收益。后续提议、门控和当前局面会共同变化。为区分这些因素，下面先固定分支起点，再逐项换掉完整控制器。')
    page(A,'historical','A0 / A4   |   历史追溯','先明确模型与谁比较','S+ 领先原始五问 3.99 至 7.55 个百分点。让五问分值也接受监督训练并加入状态后，三个旧批次的差值不再同向。',body,
        '第 95、100、102 节   /   A0/derived 的 historical、lease 及 A4measures/actual','slim')

def fixed():
    samples=[r for r in data('A4measures/comparison') if r['stage']=='Z']
    need(len(samples)==7 and {r['events'] for r in samples}=={12330},'common branches')
    vals=[get(samples,label=k) for k in ('v9e','ScorePair',S0,S1,F0,F1,'Rule')]
    body=stats(('原始请求','13,907','均有真实的五问记录'),('可比较时刻','12,330','覆盖 2,304 局'),('实跑分支','73,980','另有等量完整复跑'))
    body+=h('同一起点，执行五个姿态和一条动态规则')
    body+=p('取 Z 的 F0 历史。去掉到达前结束的 1,460 份和完全被抢占的 117 份。每一候选固定至多 2.5 秒，再交回动态规则直至终局。用实际终局效用最高的固定姿态减去选择器所选姿态的效用，得到后悔值。它越低，表示这次选择少损失了效用。')
    body+=tab('选择器|提议推进|提议固守|相对五问改选|后悔值|命中最优',
      [[cn(r['label']) if r['label']!='Rule' else '快照规则',n(r['Push']),n(r['Hold']),n(r['different']),f(r['loss'],6),pct(r['best'])] for r in vals],
      style='tight',mark=[1,2])
    body+=small('推进、固守和改选列是请求计数。后悔值先在局内平均，再对局等权。快照规则只读发出时的推荐，区别于每个控制步重新计算的动态规则。')
    body+=h('按固定顺序分解后悔值的改善')
    terms=[]
    for k,x,y in [('保留五问，只做校准',0,1),('同为 66 列，换成状态',1,2),('沿用状态系数，加规则先验',2,3)]:
        terms.append([k,cn(vals[x]['label']),cn(vals[y]['label']),sign(vals[x]['loss']-vals[y]['loss'],6)])
    body+=tab('替换步骤|起点|终点|少损失的效用',terms,style='tight')
    body+=box('这条替换顺序下，最大的一步来自对原有五项分值做校准。五问校准和 S0 的设计矩阵各有 66 列，仍可能具有不同的有效自由度。分支结果不能直接换算成整局胜率。')
    page(A,'fixed','A4   |   固定历史的姿态选择','同样的五个分数，换一种用法','只用原有五项模型分值训练排序器，后悔值从 0.07738 降至 0.06919。继续换成同列数的状态排序器，降至 0.06871。',body,
         '第 100、102 节   /   A4、A4measures 下的 comparison 和 effects','slim statpage')

def order():
    candidates=['ScorePair',S0,S1,F0,F1]
    v=[compare4('A4order/contrasts',k,'v9e',stage='Z') for k in candidates]
    values=[[cn(r['label']),sign(r['mix_delta'],6),sign(r['timing_delta'],6),sign(r['value_delta'],6)] for r in v]
    body=h('把同一局的提议顺序打乱，会怎样？')
    body+=p('对有 n 个可干预时刻的对局，记动作 a 总共出现 c(a) 次。随机重排后，每个时刻分到该动作的概率为 c(a) / n。将每个时刻的五个分支效用按这一概率加权，就得到所有排列的精确平均。这个平均保留了不同对局各自的动作比例。')
    body+=box('<b>实际效用 = 保留比例的重排期望 + 顺序项。</b> 顺序项是实际值超过重排期望的部分。比较两个方法时先分别计算两项，再作相减。','formula')
    body+=heading('相对原始五问的效用差','旧 Z 的 12,330 次机会，正值表示改善')+tab('选择器|比例项差|顺序项差|总差',values,mark=[1])
    body+=small('保留的比例项仍包含局与局之间的适配。顺序项也可能来自固定的对局进程。末位舍入会造成表内小差别。')
    s=v[1]
    body+=cols(('为何纯状态会更好',f'S0 更常选推进。比例项差的 95% 区间为 {interval(s,"mix_",5,1)}。它在这一批状态下更常使用整体效果好的姿态。'),
       ('为何还需保留模型对照',f'S0 的顺序项差为 {sign(s["timing_delta"],5)}，区间为 {interval(s,"timing_",5,1)}。原始五问按时刻分配动作的收益反而更大。'))
    body+=box('固定机会中，全部选推进的后悔值约为 0.06863，几乎等于 S0。若推进改变下一步局面，原来的起点就不再适用。下一个检验让两种策略各自生成完整轨迹。','warn')
    page(A,'order','A4x   |   追加机制分析','差别来自选得多，还是选得巧？','S0 在这批机会里选推进 10,358 次，原始五问只选 2,725 次。把姿态比例与使用顺序拆开后，纯状态在比例上更有利，在顺序上的优势没有成立。',body,
        '第 102 节   /   A4order 下的 means、contrasts 及逐局效用表','slim')

def draws():
    s=data('A10/derived/sensitivity')
    v=data('A10/derived/fixed')
    a=[get(s,role='generator'+str(j),scope='all') for j in (0,1)]
    need([r['positive'] for r in a]==[12,9] and all(r['n']==1152 and r['draws']==24 for r in a),'A10 draws')
    intro='原来的 80 个训练开局有放回抽取 80 个，两种历史共享每一份抽样。做 24 次，分别重拟合，再在相同的 32 个新开局上实战。两种训练历史都可能领先。'
    body=stats(('状态策略','100','原版及 24 份重抽各 4 组'),('实战','115,200','每版 1,152 局，均无推理'),('提议','677,691','实际首用 535,838 份'))
    body+=heading('重抽后，规则历史减问答历史','净增胜以局计，中位数可为半局')+tab(
        '规则加分|原版|最小|中位|最大|正 / 零 / 负|动作差异局数中位',
        [[['无','始终'][i],sign(r['original'],0),sign(r['low'],0),sign(r['median'],1),sign(r['high'],0),
          ' / '.join(n(r[k]) for k in ('positive','zero','negative')),f(r['actions'],1)] for i,r in enumerate(a)])
    body+=small('每次训练都对比同一组评价开局，训练素材也相互重叠。这些是敏感性范围。有效评价样本仍为 32 个开局。')
    body+=heading('在旧 Z 同一时刻，哪些选择最容易变化？','12,330 个时刻，先在局内平均，再对局等权')
    t=[]
    for k,title in [('Q0','问答历史 S0'),('Q1','问答历史 S+'),('L0','规则历史，无加分'),('L1','规则历史，加分'),('Pair','五问校准'),('F0','融合 F0'),('F1','融合 F+')]:
        r=get(v,role=k,metric='loss');t.append([title,pct(get(v,role=k,metric='share')['median']),*[f(r[q],5) for q in ('original','low','median','high')]])
    body+=tab('方法|改选比中位|原后悔值|重抽最低|中位|最高',t,mark=[0,1])
    body+=small('改选比比较同一方法重抽前后的姿态提议。在已实测的六分支上查结果，未重问模型。最后三行只做了固定历史比较。')
    body+=box('加分后，两个采集器的提议对训练权重的变化都不那么敏感。但哪一种历史的胜率更好，结论仍随抽样变号。不能从 24 个版本中挑出最高分来替换原策略。')
    page(A,'draws','A10   |   训练集敏感性','再换一批训练开局，结果还成立吗？',intro,body,
         '第 124、136、137 节   /   sample_models、A10/derived 的 fixed 和 sensitivity','slim')

def pooled():
    s=data('A11/contrasts')
    v=[get(s,scope=k,axis='all') for k in ('A1','A2','A3b','A6','A10','all','without_A1')]
    require_equal([r['wins']-r['other'] for r in v],[85,56,41,161,14,357,272],'same definitions')
    intro='五批采用同一状态预测器的实战，覆盖 992 个互不重复的开局。S+ 比 S0 多赢 357 局，差约 1.00 个百分点。首批的 3.69 个百分点高于其余各批。'
    body=heading('同一条加分规则在五批中的作用','每个开局含 36 个成对条件')+tab(
        '批次|开局|对数|转胜 / 失胜|胜率差|95% 区间|优势差',
        [[t,n(r['scenes']),n(r['n']),n(r['gain'])+' / '+n(r['loss']),pp(r['win_delta']),interval(r,'win_'),sign(r['score_delta'])]
          for t,r in zip(['A1','A2','A3b','A6','A10 原版','合并','去掉 A1'],v)],mark=[5])
    body+=small('胜率差和区间为百分点。逐批重算发送时的 422,515 份状态提议，无差异。依次删去一批，差值在 +0.81 到 +1.31 之间。合并复查在看到 A1 结果后提出。')
    body+=heading('把同一批对局拆开看','左侧为条件，右侧为 S+ 相对 S0 的胜率差')
    q=[effect(t,get(s,scope='all',axis=k,value=b),'win_') for k,x in [('seed',[(v,'微策略 '+str(v)) for v in (17,43,97)]),('lag',[(5,'延迟 0.5 秒'),(15,'延迟 1.5 秒'),(30,'延迟 3 秒')])] for b,t in x]
    body+=dotrows(q,labels='条件',step=27)
    body+=box('权重 17 获益最多，权重 43 方向相反。按延迟看，净增胜集中在 0.5 秒。以上分层重复使用相同对局，只描述固定权重下的波动。')
    page(A,'pooled','A11   |   加分的代表性','规则加分的收益有多稳定？',intro,body,
         '第 132、138 节   /   A11 的 contrasts、fitted 与 independent/A11 的 paired','slim')

def opening():
    z=data('A9/derived/methods')
    q=data('A9/derived/limits')
    flat=rows('A9/derived/potential',where=lambda r:r['scene']=='1030000' and r['seed']=='17' and r['opponent']=='Aggressive')
    require_equal([get(z,label=k)['Push'] for k in [*LABELS,'v9e','ScorePair','SnapRule']],[2304]*7,'opening')
    intro='64 个开局只呈现 37 种首问题面。2,304 个条件下，四种状态与融合版、原始五问、校准五问和可见规则，第一份提议全部是推进。'
    body=heading('同一个开局，只改变延迟','开局 1030000，权重 17，进攻对手')
    def result(i):return '胜' if i else '未胜'
    body+=tab('延迟|包围|推进|侧翼|固守|撤退',[[f(r['lag']/10,1)+' 秒',*[result(r['win_'+k]) for k in TAGS]] for r in sorted(flat,key=lambda r:r['lag'])],mark=[1,2])
    body+=p('三行的可见八项、文字和分值都一样。1.5 秒只有包围能赢，3 秒只有推进能赢。任意一个只读这些输入的确定性选择器，都不可能同时选中两行的获胜姿态。')
    body+=small('在首次送达处重建世界。每个条件执行五个姿态与动态规则，共 13,824 条分支，各跑两遍。表中“未胜”包含平局。时刻固定在首问，不以发生分歧为条件。')
    keys={'text':'相同题面','scene+none':'同一开局','scene+lag':'再分延迟','scene+seed':'再分微策略','scene+opponent':'再分对手','scene+lag+seed+opponent':'逐条区分'}
    t=[]
    for k,title in keys.items():
        v=get(q,metric='win',known=k);w=get(q,metric='u',known=k)
        t.append([title,n(v['cells']),n(v['conflicts']),n(round(v['best']*v['n'])),pct(v['best']),f(w['best'],5)])
    body+=heading('知道结果后，每组只准选择一种姿态','分别以胜率和效用为目标')+tab(
        '允许区分的信息|分组数|冲突条数|最多胜场|最高胜率|最高效用',t,mark=[0,5])
    body+=small('中间三行分别在开局上加一项。冲突条数统计组内没有共同最优胜负选择时涉及的全部记录，不能计作错误数。未把动态规则作为第六个固定姿态。')
    body+=box('全推进赢 1,983 次。每种题面只选一种姿态，即便提前知道答案，最多再多赢 22 次。逐条区分上限还高 10.55 个百分点。细分用到了部署时没有的信息，也包含样本内择优，不能作为上线预期。','warn')
    page(A,'opening','A9   |   首问的信息限制','同一道题，可以有相反的答案',intro,body,
         '第 121、131 节   /   A9/derived 下的 potential、methods、limits 和 reversals','slim')

def accounting():
    v=data('A11/points');z=data('A6detail/components')
    g=[get(v,scope='all',cell=k) for k in ('both_win','gain','loss','neither')]
    need(sum(x['n'] for x in g)==35712 and abs(sum(x['contribution'] for x in g)+6.312668)<1e-6,'accounts')
    intro='在 35,712 对中，近四分之三是两边都赢。加分版 S+ 在这些对局保留了更多生命，但控制分的损失超过了生命收益。再加上失胜时平均丢分较多，终局优势比 S0 低 6.31 分。'
    body=heading('将配对按胜负拆分','每行贡献 = 该组优势差 × 该组占比')+tab('双方结局|对数|占比|生命差变化|控制差变化|优势差|贡献',
        [[t,n(r['n']),pct(r['fraction']),*[sign(r[k]) for k in ('hp','control','score')],sign(r['contribution'],3)]
          for t,r in zip(('两边都赢','转胜','失胜','两边都未赢'),g)],mark=[0])
    body+=p('转胜和失胜两组相加，净多 357 胜，平均优势贡献却为 −1.086 分。淘汰和限时的判胜规则也有区别，优势分过零不能替代引擎的胜负标签。')
    body+=heading('单看大批量复验 A6，变化发生在什么时候？','20,736 对，S+ 减 S0')
    t=[]
    for key,caption in [('early','前 5 秒'),('late','之后'),('full','全局')]:
        r=get(z,label=S1,ref=S0,phase=key,scope='all')
        t.append([caption,*[sign(r[k],3) for k in ('gross','absorption','overkill','control','advantage')]])
    body+=tab('时段|命中伤害项|减伤项|过量项|控制项|总差',t,mark=[2])
    body+=small('先算双方差，再算策略差。原始命中伤害按红方所受减蓝方，名义减伤与超过剩余生命的部分按蓝方减红方。加上控制分，得到该时段对终局优势的贡献。')
    body+=cols(('前期保住生命','前 5 秒减伤贡献 +4.39 分，超过同期少拿的 2.34 分控制分。前 5 秒的合计仍然为正。'),
               ('后期差距拉大','后续的控制差为 −8.94 分，命中伤害项也转负。后半段的损失超过前期收益。'))
    body+=box('此处用赛后结果分组，帮助解释平均分的来源。部署时不能读取这些分组。独立按步骤复算 A6 的 18,734,954 次命中，最大分解余差小于 0.000066。')
    page(A,'account','A11 / A6   |   胜负与终局优势','赢得更多，为什么平均分反而更低？',intro,body,
         '第 115、126、138 节   /   A11 的 points、A6detail 的 components、physics/A6','slim')

def timing():
    x=data('A2/derived/tests');s=data('A6/derived/tests')
    arms=[S0,'FirstBonus','LaterBonus',S1,'HoldBonus','OtherBonus']
    title=['从不 S0','仅第一次可翻转','仅后续','一直 S+','仅固守','仅其他姿态']
    t=[]
    for k,name in zip(arms,title):
        a,b=[gp(m,k) for m in ['A2','A6']]
        require_equal([a['games'],b['games']],[6912,20736],'timing denominators')
        t.append([name,n(a['wins']),pct(a['win_fraction']),n(b['wins']),pct(b['win_fraction']),f(b['mean_advantage'])])
    body=heading('两次实战，每批内完全配对','A2 每组 6,912 局，A6 每组 20,736 局')
    body+=tab('使用时机|A2 胜|胜率|A6 胜|胜率|A6 优势',t,mark=[1,3])
    body+=small('第一次指给规则推荐项加 0.02 将改变首选的第一份提议。在发出时决定，送达前结束或被门控拒绝也算用掉。每次干预后继续沿自己的局面实战。')
    body+=heading('第一次可翻转和后续一起出现时，收益能否相加？','两批分别校正')
    names=['时机交互','姿态交互','仅首次减从不','仅首次减一直']
    t=[]
    for i,r in enumerate(s):
        if i<3:m=get(x,label=r['label'],ref=r['ref'],unit='scene');direction=1
        else:m=get(x,label=S1,ref='FirstBonus',unit='scene');direction=-1
        t.append([names[i],pp(m['delta']*direction,3),pval(m['holm']),pp(r['delta'],3),interval(r,d=3),pval(r['holm'])])
    body+=tab('比较|A2 差|Holm p|A6 差|A6 的 95% 区间|Holm p',t,mark=[0])
    body+=small('胜率差为百分点。时机交互 = 一直 − 仅后续 − 仅首次 + 从不。姿态交互把中间两项换成仅其他和仅固守。负值表示一起使用的收益低于分别使用的收益之和。')
    body+=box('A2 的时机交互在 20 项中校正后仍有证据。独立的 A6 将开局数从 192 增至 576，四项都未通过。仅首次相对一直，从较高 61 胜变为少 19 胜，不能据此把全程规则改为只加第一次。','warn')
    page(A,'time','A2 / A6   |   分离干预时机','首次加分的优势没有复现',
        '第一批中，单独在首次机会加分的胜率最高。换为三倍数量的新开局复验，首次与后续的交互从 −1.79 缩小到 −0.47 个百分点。',body,
        '第 96、105、106、125 节   /   A2 与 A6 的 derived 目录下的 groups 和 tests','slim')

def training():
    tests=data('A3b/derived/tests');hist=load(P/'A3a/derived/coverage.json')
    require_equal([hist['represented'],hist['usable'],hist['branches']],[2880,15205,91230],'rule training')
    body=cols(('问答采集器','复用原始五问 v9e 的真实训练历史，保留 15,418 个有完整分支的时刻。训练状态策略时去掉所有问答评分。'),
               ('规则采集器','从相同起点另跑 2,880 局。17,116 次请求中，1,821 次未及送达，90 次完全被抢占。保留 15,205 个时刻，实跑 91,230 条分支。'))
    body+=p('两边只用状态训练。对每个可用时刻，始终比较五个姿态。目标取原混合效用或改用是否获胜。加分为 0 或 0.02，共八组，另跑一次发送时规则。')
    body+=heading('在 128 个新开局测量','每组 4,608 局，所有组均无实时模型调用')
    t=[]
    for i,(a,b) in enumerate([(S0,S1),('VoteWin','VoteWinRule'),('LocalMix','LocalMixRule'),('LocalWin','LocalWinRule')]):
        x,y=(gp('A3b',k)['wins'] for k in (a,b))
        t.append([['问答','规则'][i//2],['混合效用','仅获胜'][i%2],n(x),n(y),sign(y-x,0)])
    body+=tab('训练历史|训练目标|无加分胜|加分胜|净增胜',t)
    body+=heading('三个因素的平均作用','各自对其余两个因素等权平均')
    body+=dotrows([effect(t,r,adjusted=r['holm']) for t,r in zip(['规则减问答','获胜减混合','加分减不加'],[get(tests,label=k,ref='factorial') for k in ('source','objective','bonus')])],step=30)
    body+=small('胜率差以开局为单位，11 项一并校正。发送时规则赢 3,660 局。历史改变也会改变可遇到的局面、有效时刻与训练标签，不能解释为只换了训练数据中的一列。')
    body+=box('八个单元使用同一种 66 列模型。三个主效应和交互都未达到预设标准。下一项固定混合效用，在同一批新开局上逐一比较四种加分时机。')
    page(A,'history','A3a / A3b   |   训练信息来源','纯状态是否借用了模型的经验？',
         '运行时不问模型，仍有可能从模型生成的训练轨迹获益。把训练采集器换成即时规则，再用实跑分支产生监督信号，可以检验这种依赖。',body,
         '第 97、99、108 节   /   A3a/derived 的 coverage、refits、A3b/derived 的 groups 和 tests','slim')

def history_pair():
    s=data('A7joint/tests');b=data('A7joint/bands')
    rows7=[];intervals=[]
    for title,x,y in zip(['从不','首次','后续','一直'],['LocalMix','LocalFirst','LocalLater','LocalMixRule'],[S0,'FirstBonus','LaterBonus',S1]):
        r=get(s,label=x,ref=y)
        a=gp('A7',x)['wins'];c=gp('A6',y)['wins']
        require_equal(a-c,r['net'],'same trials')
        rows7.append([title,n(a),n(c),sign(r['net'],0),pp(r['delta'],3),pval(r['holm'])])
        intervals.append(effect(title,get(b,label=x,ref=y)))
    body=heading('固定加分时机，只换训练历史','每组 20,736 局，差为规则历史减问答历史')
    body+=tab('规则加分|规则历史胜|问答历史胜|净增胜|胜率差，百分点|Holm p',rows7,mark=[0,1])
    body+=heading('四种时机的同时参考区间','共用同一批 576 个开局')
    body+=dotrows(intervals,labels='加分时机',step=28,precision=3)
    body+=small('10 项配对检验统一校正。此图单独给出四项的同时参考区间，100,000 次同索引重抽，各取 0.625% 与 99.375% 分位点。四个区间均落在 ±1 点内，未由此推断普遍等效。')
    t=[]
    for r in s[6:]:
        t.append([('首次' if r['label']=='LocalFirst' else '一直')+' − '+cn(r['ref']),sign(r['net'],0),pp(r['delta'],3),interval(r,d=3),pval(r['holm'])])
    body+=heading('对比直接执行发送时规则和持续推进','左侧都是规则历史训练的状态策略')
    body+=tab('策略差|净增胜|胜率差|95% 边际区间|Holm p',t)
    body+=box('首次和一直两个版本的胜率都超过持续推进，平均终局优势却分别低 2.39 和 6.40 分。规则生成训练样本可以得到有竞争力的策略。研究设计和超参选择仍用到了早期问答实验。')
    page(A,'trainpair','A6 / A7   |   同一批开局重新比较','换成规则采集器，胜率损失有多大？',
         '这批开局中，无加分和只加首次时反而多赢约半个百分点。只加后续和一直加分时，没有确认差异的方向。两边均未实时调用模型。',body,
         '第 107、127 节   /   A6 与 A7 的 groups、A7joint 的 tests、bands 和 divergence','slim')


def donors():
    tests=data('A5/tests');diff=data('A5/breakdown');gg=data('A5/groups')
    need(len(tests)==len(diff)==12 and sum(t['games'] for t in gg)==36864,'donor comparisons')
    require_equal([label(r) for r in tests if r['holm']<.05],[label(r) for r in diff if r['label']==S1],'four S+ differences')
    pairs=[]
    for t in tests:
        r=get(diff,label=t['label'],ref=t['ref'])
        need(r['wins']-r['ref_wins']==r['gain']-r['loss'] and abs(t['estimate']-r['win_delta'])<1e-8,'paired totals')
        title=label(r).replace('借序列·','借').replace('五问校准','校准').replace('原始五问','五问')
        pairs.append(effect(title,r,'win_',t['holm']))
    q=value('A5/divergence',label=S1,ref='SequencePlus')
    require_equal(q['first_action'],2100,'divergent actions')
    lead='将旧对局的姿态按原顺序移给新对局，保留相同的底层控制和审核。S+ 依照当下局面挑选姿态，比借用自己旧序列多赢 47 局，比一直提议推进多赢 94 局。'
    body=heading('整局胜率差','左减右，每组 2,304 局，12 项统一校正')
    body+=dotrows(pairs,step=27)
    body+=small('五问指原始最大分。校准指 ScorePair。借序列保留同种微策略与延迟下其他对局的发送顺序，超出原长度后重复末项。持续推进仍受收件审核和紧急接管约束。')
    body+=heading('看 S+ 多赢和少赢的两个方向','平局计未胜')
    t=[]
    for r in diff:
        if r['label']==S1:
            t.append([cn(r['ref']),n(r['ref_wins']),n(r['gain']),n(r['loss']),sign(r['gain']-r['loss'],0),sign(r['advantage_delta'])])
    body+=tab('参照方案|参照胜局|转胜|失胜|净胜|平均优势差',t,mark=[0])
    body+=box('S+ 与借 S+ 有 2,100 对出现底层动作差别。实时匹配的收益超出了这一次借序列对照，但没有严格保持门控后的姿态频率。S0 与借 S0 恰好各有 57 次转胜，净差为零。')
    page(A,'borrowed','A5   |   破坏提议与当前状态的匹配','固定动作或照着旧对局打，能否同样有效？',lead,body,
         '第 103、117、118、139 节　·　A5 / breakdown、tests、divergence')

def recalibration():
    v=data('A5b/derived/labels');gg=data('A5/groups')
    require_equal(sum(r['proposal'] for r in v),27778,'five questions')
    t=[];bars=[]
    tags=('Surround','Push','Flank','Hold','Retreat')
    palette=['#527491','#087a69','#a67c35','#9e4933','#626082']
    for i,(tag,name,color) in enumerate(zip(tags,['包围','推进','侧翼','固守','撤退'],palette)):
        x=104+111*i
        bars.extend([f'<rect x="{x}" y="3" width="13" height="13" fill="{color}"/>',text_at(x+19,15,name,13)])
    for i,k in enumerate(['v9e','ScorePair']):
        r=get(v,label=k)
        for j,(tag,caption) in enumerate([('proposal','提议'),('used','执行')]):
            y=30+35*(i*2+j)+8*i
            ident=('原始' if i==0 else '校准')+' · '+caption
            a=[r[tag+'_'+a] for a in tags]
            total=r[tag]
            require_equal(sum(a),total,'proposal mix')
            t.append([ident,n(total),*[n(b) for b in a]])
            x=104;bars.append(text_at(0,y+17,ident))
            for b,color in zip(a,palette):
                w=b/total*558
                bars.append(f'<rect x="{digit(x)}" y="{y}" width="{digit(w)}" height="25" fill="{color}"/>')
                if w>53:bars.append(text_at(x+w/2,y+17,pct(b/total,1),13,'middle','#fff',True))
                x+=w
    lead='校准只读取五个实时分值的变换。它把推进提议的比例从约两成提高到八成。在固定机会的干预中，平均后悔值下降。整局较量却仍有大量相互抵消的胜负变化。'
    body=heading('每份提议和每次实际派发分别计数','相同位置的两种选择，每组 2,304 局')
    body+=chart('五种姿态构成比例',179,bars)
    body+=tab('阶段|合计|包围|推进|侧翼|固守|撤退',t)
    body+=small('两组每次都重新询问模型。选择改变后进入不同的后续状态，提议总量和执行总量也会随之变化。')
    body+=heading('从整局结局看校准','推进频繁的三组平均终局优势很接近')
    k=['v9e','ScorePair','OnlyPush',S0,S1]
    body+=tab('策略|胜 / 平|胜率|终局优势|每局词元',
       [[cn(r['label']),n(r['wins'])+' / '+n(r['draws']),pct(r['win_fraction']),f(r['mean_advantage']),n(round(r['tokens_game']))] for r in [get(gg,label=a) for a in k]],mark=[1])
    d=value('A5/divergence',label='ScorePair',ref='v9e')
    require_equal([d[k] for k in ['first_action','gain','loss']],[2303,259,249],'reversals')
    body+=box('2,303 对出现底层动作差异。校准组转胜 259 局，失胜 249 局，净增 10 局。平均终局优势提高 19.92 分，整局胜率只高 0.43 个百分点，95% 区间为 [−1.78, +2.78]。')
    page(A,'calibration','A5b   |   相同问题，不同选择函数','校准改变了行动，赢的局数却变化很小',lead,body,
         '第 102、139 节　·　A5b / labels　·　A5 / groups、divergence、breakdown')

def scores():
    t=data('A8/components');z=data('A8/wins')
    need(len(z)==23 and not any(r['control_net'] or r['discordant_orders'] for r in z),'terminal accounting')
    labels=['v9e',F0,S0,'ScorePair','OnlyPush','SequencePlus','SnapRule']
    lead='S+ 相对原始五问，交火后的伤害差更有利。相对 F0，S+ 的生命差改善约 2.74 分，但控制分减少 9.32 分。判胜先看消灭，所以胜局数与平均总分可以向相反方向走。'
    full=[];time=[]
    for k in labels:
        early,late,r=[get(t,label=S1,ref=k,phase=a,scope='all') for a in ('early','late','full')]
        need(abs(early['advantage']+late['advantage']-r['advantage'])<1e-4,'time addition')
        w=get(z,label=S1,ref=k)
        full.append([cn(k),*[sign(r[c]) for c in ('gross','absorption','overkill','control','advantage')],sign(w['hp_net'],0)])
        time.append([cn(k),sign(early['advantage']),sign(late['advantage']),sign(r['advantage']-r['control']),n(w['gain']),n(w['loss'])])
    body=heading('把平均终局优势拆成四项','S+ 减参照组，每项均为每局分数，末列为净胜局数')
    body+=tab('参照组|原始伤害|减伤|过量|控制|优势差|净胜',full,mark=[0,1])
    body+=small('原始伤害计敌减我。减伤与过量计我减敌，过量指超过剩余生命的伤害。分项和存在舍入误差。')
    body+=heading('变化发生在交战早期还是后期？','达到终局之后，后续时段的新增量计零')
    body+=tab('参照组|前 5 秒|5 秒后|全局生命差变化|转胜|失胜',time,mark=[0,1])
    # Additional timing discussion follows in the larger A11 comparison.
    body+=box('这批 36,864 局中，36,632 局以一方被消灭结束，232 局同时消灭。对 23 种配对先换生命再换控制，或先换控制再换生命，控制的直接判胜贡献都为零。站位仍可能影响命中。')
    page(A,'outcome','A8   |   伤害结算与判胜','为什么多赢 54 局，却少了 6.58 分？',lead,body,
         '第 115、140 节　·　A8 / wins、components　·　按步复算，非因果中介检验')
