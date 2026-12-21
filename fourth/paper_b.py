"""Tactical comparisons from fresh games, fixed interventions and frozen alternatives."""
from paper4 import *
from situations import CONTEXTS,STATE,FULL

def information():
    z=load(P/'B0/identity.json')
    need(z['requests']==67918 and z['observations']==z['prompts']==44809
       and sum(z[k] for k in ('duplicate_numerical','different_raw','variant_scores','unexpected_text'))==0,'B0 prompt mapping')
    cap=data('B0/capacity');w=data('B0/wire')
    lead='从第三阶段的五问请求中提取八个可见数值，逐条反查模型收到的文字。44,809 组不同数值恰好对应 44,809 种题面。相同题面反复询问，五个分值保持一致。'
    body=heading('重复出现的场景有多集中？','拟合记录取自 N0 的 80 个开局')
    body+=tab('旧数据|请求|不同题面|拟合期见过的请求|见过的不同题面',
      [[r['stage']+' · '+cn(r['method']),*[n(r[k]) for k in ('requests','unique_prompts','fit_seen','unique_fit_seen')]] for r in w],mark=[3])
    body+=p('Z 的 1,908 次历史重合只来自 28 种题面。检查全部 67,918 份请求，未发现正负零改变表述或相同数值额外携带了不同的战场信息。')
    body+=box('同样的输入可以有不同用法。模型的预训练知识可能提供更有用的特征。检验这一点既要看胜负，也要看可直接计算的特征能否达到相似结果。')
    body+=heading('统一回归方法，再换输入','15,418 个训练时刻，λ = 0.01，每局等权')
    body+=tab('未加分的选择器|设计列数|矩阵秩|有效自由度|推进次数',[
       [cn(r['label']),n(r['columns']),n(r['rank']),f(r['df']),n(r['Push'])] for r in cap],mark=[1])
    body+=cols(('阈值特征 Lex','把提示里表示落后、领先、距离、防护与短时变化的条件变成十项指示量，与连续状态变换共同拟合。'),
               ('无关分值 Placebo','将当前状态固定映射到训练池中的历史五项分值。保留分值形状和变换方式，打断与当前局面的对应。'))
    body+=small('三套 231 列的方案沿用相同目标和惩罚强度。实际矩阵秩与有效自由度不同，不能据此声称模型容量完全相同。')
    page(B,'input','B0   |   可见信息和容量','模型从提示里多看到了什么？',lead,body,
         '第 98、141 节　·　B0 / identity、wire、capacity、support')

def treatment():
    old=data('B0/contexts')
    lead='在发送前把每份请求划给一个情境。指定情境以外继续用纯状态方法。每次进入指定情境，切换到真实五问和对应的融合选择器。首次切换之前，要求两边逐步一致。'
    conditions=['我方生命低于敌方的 65%，或净生命差下降至少 30',
        '我方生命减敌方生命大于 70','双方距离大于 10',
        '存在活跃防护点，最近点距离小于 3.6','双方距离小于 5','以上条件均未触发']
    body=heading('从上到下命中第一行即停','右两列仅为旧 Z · S+ 的覆盖情况')
    body+=tab('情境|发送时只能使用当前与过去的观测|请求数|涉及局数',[
        [str(i+1)+'　'+CTXS[k],rule,n(get(old,context=k)['events']),n(get(old,context=k)['episodes'])] for i,(k,rule) in enumerate(zip(CONTEXTS,conditions))],style='left2')
    body+=small('净生命差按最近至多 2 秒取变化。一局可经过多个情境。旧图全部 2,304 局从远距接敌开始，这个条件也可能在后来再次出现。')
    body+=heading('新实战采用同一批 96 个开局','每种方法 96 × 3 份权重 × 4 对手 × 3 延迟 = 3,456 局')
    body+=tab('对照|问题|方法数|整局数',[
        ['B1 · 重新询问','切换至融合头有用吗？','20','69,120'],
        ['B3 · 替代分值','固定融合头还需要本次回答吗？','28','96,768'],
        ['B8 · 历史查表','遇到旧题面时能直接沿用吗？','14','48,384'] ],style='left2')
    body+=p('每套对照都分别尝试不加分与规则加 0.02，覆盖全程及六种定向使用。B1 另有纯状态、阈值特征和无关分值。214,272 局共用开局，不能当作 214,272 个独立样本。')
    body+=box('主比较保留从未进入该情境的对局。先比较定向与同规则的纯状态组，再直接比较两个情境的增益差。只看实际放行的请求会遗漏模型对门控及后续局面的影响。')
    body+=p('例如，一局刚刚失去 35 点净生命，仍领先 80 点，防护点在身边。按第一行归为承压。只有承压组和全程组会在这次请求调用模型，其他定向组按同档纯状态策略处理。')
    page(B,'treatment','B1 / B3 / B8   |   配对设计','一次只在一种战术情境启用模型',lead,body,
         '第 98、109、133、134、141 节　·　B0 / contexts　·　按发送时状态分类')

def stored():
    z=[r for r in data('local_routes/B8/routes') if r['label']=='all']
    detail=[r for r in data('local_routes/B8/origins') if r['source']=='Stored']
    hit=get(z,source='Stored')
    miss=get(z,source='Unseen')
    count=hit['issued']+miss['issued']
    need(len(detail)==8 and all(r['opening']==1 and r['tag']==r['rule']=='Push' for r in detail),'opening proposals')
    need(set(r['admission'] for r in detail)=={'accepted','drift'},'receipt outcomes')
    lead='把 A1 实际问过的五个分值存起来，遇到完全相同的文字才调用这条记录。新对局中反复命中的都是开局问题，接战后没有一次命中。'
    body=heading('如何确认是同一道题？','历史共 27,579 次真实五问，14,835 种题面')
    body+=p('固定权重、解码和五条系统提示，逐个检查用户文字。表内只有五个 Y−N 分值。命中时用旧分值和当前状态重新计算 F。未命中或情境外都用 S。整个实验不往表里写新答案。')
    body+=heading('B8 的 48,384 局查表实验','14 组，每组 3,456 局')
    body+=tab('路径|提议|送达|实际用到|至少使用一次的局数',[
        [label,*[n(get(z,source=k)[j]) for j in ['issued','received','executed','games_used']]]
        for k,label in [('Outside','范围外走状态'),('Stored','范围内命中'),('Unseen','范围内未命中')]],mark=[1])
    body+=small('同一局可以经过多条路径，右列不能相加。全部局内和预热生成都是零。A1 已经支付的历史推理成本仍需另计。')
    body+=box(f'{n(count)} 份进入查表范围的提议中，命中 {n(hit["issued"])} 份，占 {pct(hit["issued"]/count)}。其中 {n(hit["executed"])} 份实际控制角色，另外 {n(hit["issued"]-hit["executed"])} 份收到时已经出现状态漂移。')
    body+=heading('命中的答案会带来不同战术吗？','仅四种启用方式查到过旧题')
    body+=tab('命中组|时点|提议 / 当时规则|命中|使用|漂移拒绝',[
       [cn(k),'开局','推进 / 推进',n(get(data('local_routes/B8/routes'),label=k,source='Stored')['issued']),
        n(get(detail,label=k,admission='accepted')['requests']),n(get(detail,label=k,admission='drift')['requests'])]
       for k in ['BookFusion','BookFusionRule','BookApproachOnly','BookApproachRule']])
    body+=p('四组反复命中的是同一批条件。同一个初始状态能在延迟、对手和微策略间重复出现。每次命中都选了发送时规则也会推荐的推进，不能把命中次数解释成新策略的数量。')
    body+=small('B8 还保留一次日志故障。首批未清空未使用的文字模板，修正后从头重做。修正前后 192 局的四张行为表和 1,131 份含预热回复逐一核对，仅忽略耗时。故障批不另计局。')
    page(B,'lookup','B8   |   完整文字匹配','旧答案能覆盖哪些新局面？',lead,body,
        '第 133、142、145 节　·　local_routes / B8　·　book_event / check / identity','slim')

def replacing():
    z=load(P/'replacement/heads.json')
    source=load(P/'context/coefficients.json')
    for k in ['Fusion','State']:require_equal(source[k],z[k],'unchanged '+k)
    require_equal([len(z[k]['linear']) for k in ['Fusion','Proxy']],[231,66],'substitution inputs')
    v=z['Mean']
    require_equal([TAGS[int(np.argmax(v[k]))] for k in CONTEXTS],
      ['Retreat','Flank','Push','Hold','Surround','Flank'],'context-level strongest signal')
    lead='从 S 换到 F 同时改变了输入、回归系数和列数。要单独问当前这一次真实打分值不值得，可以固定 F 的全部系数，只换本次提供的五个数。'
    body=heading('两种不需要在线提问的分值','都只用 N0 拟合期的 15,418 个时刻')
    body+=cols(('Mean　只看是哪类情境','按原本的对局权重，在每类情境内求五个平均分值。所有同类局势共享一组常数，只保留粗略的战术倾向。'),
               ('Proxy　从状态预测分值','用纯状态的十项变换和 66 列二次项，拟合五个原始分值。不给它胜负或理想姿态标签，允许同一情境下的不同反应。'))
    body+=heading('同一情境内的平均 Y−N','末列仅指原始均分最高的动作')
    body+=tab('局势|包围|推进|侧翼|固守|撤退|最高项',[
       [CTXS[k],*[sign(x) for x in v[k]],cn(TAGS[int(np.argmax(v[k]))])] for k in CONTEXTS])
    body+=p('例如，承压时最高项为撤退，但平均值仍为负。它表示五项之中模型对撤退的反对最弱。保留这组均值就能传递一部分局面差别。')
    body+=box('替代组依然把当前状态与五个替代分值送进同一套 231 列的融合器。因此，均值向量固定并不等于动作固定。不能把上表的最高项直接当作角色的实际动作。')
    body+=heading('如何判断当次评分的贡献？','同一规则设置与同一启用范围内比较')
    body+=p('分别看原始分值差多远、融合后的首选是否改变、游戏中是否走出不同动作、最终净转胜多少。还要检查代理预测是否超出原有训练分数范围。')
    body+=small('替代组保留过去模型在拟合期提供的信息。胜负相近说明本次实问相对这些特定替代的增量尚不明确，不能据此断言历史模型训练没有用。')
    page(B,'replacing','B3   |   固定融合系数','只换当次评分，其他条件保持一致',lead,body,
         '第 109、141 节　·　replacement / heads、limits　·　context / coefficients','slim')

def overall():
    rows=[r for r in data('B1/derived/main') if r['unit']=='scene' and r['metric']=='win']
    require_equal(len(rows),6,'six questions')
    lead='换到 96 个新开局，把两边的规则加分统一。全程问模型，无加分时少赢 21 局，加分时多赢 4 局。两种方向都与 A1 中相应的比较相反。'
    body=heading('相同先验下的净胜率差','每种方法 3,456 局 · 按开局整体重抽')
    body+=dotrows([effect(label(r),r,adjusted=r['holm']) for r in rows])
    body+=small('F0、F+ 分别表示无加分和有加分的融合。阈值和无关分值与融合列数相同，使用相同历史重新拟合。图中只列主要胜率，校正还包括逐局和终局分检验，共 18 项。')
    vals=[]
    for r in rows:
        z=compare4('B1/derived/breakdown',r['label'],r['ref'])
        vals.append([label(r),n(z['wins'])+' / '+n(z['ref_wins']),n(z['gain']),n(z['loss']),
                      sign(z['hp_delta']),sign(z['control_delta']),sign(z['advantage_delta'])])
    body+=heading('把胜率变化拆成赢回与失去','后三列按全体逐局配对，单位为分')
    body+=tab('对比|两臂胜场|转胜|失胜|生命差|控制差|终局差',vals,mark=[0,3])
    body+=box('F0 对 S0 平均多保住 2.37 分生命，同时少 2.21 分控制。即使合计终局分略高，也没有转化成更多胜局。F+ 相对无关分值组的区间下端稍高于零，但开局检验未通过。')
    body+=p('全程 F0 共实际询问 20,816 次，F+ 为 20,397 次。全部实问加上定向调用一共产生 409,655 次生成。没有使用旧题面替换这批真实推理。')
    page(B,'b-global','B1   |   全程使用','五问融合没有稳定超过本地对照',lead,body,
       '第 150、151、153 节　·　B1 / derived / main、breakdown、groups　·　B5 / components','slim')

def targeted_results():
    rows=[r for r in data('B1/derived/targeted') if r['unit']=='scene']
    need(len(rows)==12 and all(r['evidence']=='insufficient' for r in rows),'all situations')
    lead='近战时启用并保留规则加分，22 局由非胜转胜、13 局从胜转为非胜，净多赢 9 局。这个点估计在 12 行中最高，仍不足以启动预定的独立复验。'
    body=heading('只在一个情境切换，减去同先验的状态组','0 与 + 分别表示不开和开启加分')
    body+=dotrows([effect(cn(r['label']),r,adjusted=r['holm']) for r in rows],step=26,labels='启用条件')
    body+=small('保留每组全部 3,456 局。12 个开局配对检验和 12 个逐局比较统一 Holm，不能看完结果只保留有利的情境。重抽区间为单项边际区间。')
    body+=heading('两个容易误读的结果','比较情境本身另有 30 个差中差检验')
    body+=cols(('近处防护 · 不加分','共 67 得、104 失。开局原始 p 为 0.0114，校正后为 0.2631。与中距争夺的差异是情境间最突出的一项，校正后 p 为 0.1934。'),
               ('大幅领先 · 加分','胜与非胜之间没有翻转，重抽自然全为零。它只描述目前观测到的对局，不能据此推断遇到其他对手时效果也必为零。'))
    body+=box('两种先验下都没有候选通过。B10 的触发条件没有满足，预留的 64 个新开局保持未用。后面的单次动作诊断也不会用于改选候选。')
    page(B,'targeted','B1   |   条件使用','六类情境中，哪一类值得单独调用？',lead,body,
         '第 98、143、151 节　·　B1 / derived / targeted、heterogeneity、nomination','slim')

def activation():
    r=data('B1/derived/exposure')
    lead='一局可不进入目标情境，也可多次进入。提议经过送达、门控和微操，才有机会改变实际行动。最后还要看行动是否足以改变胜负。'
    body=heading('从遇到情境到胜负变化','进入、改议、动作和得失按局，五问与执行按请求')
    z=[get(r,bonus=i,context=k) for i in (0,1) for k in CONTEXTS]
    body+=tab('情境|进入|五问|执行|曾改议|动作异|得胜|失胜',[
       [CTXS[x['context']]+(' +' if x['bonus'] else ' 0'),*[n(x[key]) for key in
        ('entered','paid','paid_dispatched','proposal_change','different_action','gain','loss')]] for x in z],mark=[3,7,9,10])
    body+=small('“执行”是五问这次请求最终至少控制一次微动作。即使选取的同一姿态得到执行，它也可能与状态组的实际动作一致。“曾改议”表示至少有一份提议不同。')
    body+=box('同样是净增零胜，加分时领先组没有一局改变是否获胜，近处防护组却有 64 得、64 失。后者存在抵消，前者没有观测到胜局翻转。')
    body+=heading('实际执行了 93.6% 的请求，为何胜局仍减少？','以近处防护无加分为例')
    body+=p('7,813 次真实五问中有 7,315 次进入实际控制，覆盖了大量战斗时刻。但前五秒微弱的终局分增量为 +0.28，余下过程为 −1.80。保护带来的减伤没有抵消原始受伤和控制方面的差距。')
    page(B,'expose','B1 / B5   |   实际使用','从改变提议到改变胜负有多远？',lead,body,
         '第 151、153 节　·　B1 / derived / exposure　·　B5 / components','slim')

def single_action():
    z=data('B2/derived/changes')
    u=[get(z,bonus=i,context=k,ref='State') for i in (0,1) for k in CONTEXTS]
    lead='按同一批实战前缀回到第一份提议到达的时点。分别执行五种姿态，至多 2.5 秒，之后全部交给动态规则。这样可以比较在同一局势下一次选择的后果。'
    body=heading('融合选择减去同先验状态选择','效用为 65% 胜利指示加 35% 标准化终局分')
    body+=tab('首遇|可比较|改选|得 / 失|胜率差〔点〕|效用差|效用边际 95% 区间',[
       [CTXS[r['context']]+(' +' if r['bonus'] else ' 0'),n(r['used']),n(r['different']),n(r['gain'])+' / '+n(r['loss']),
         pp(r['win_delta']),sign(r['u_delta'],4),interval(r,'u_',4,1)] for r in u],mark=[3,10,11])
    body+=small('24,968 条首遇中，1,527 条到达前终局，141 条完全被微操抢占，剩余 23,300 条的全部候选都可用。每个起点还跑动态规则，共 139,800 条分支，全量重复。')
    body+=heading('一次有利，反复启用会怎样？','本页只作固定前史的描述性诊断')
    body+=p('加分近战在首遇分支多赢 16 次，中距争夺多赢 11 次。整局定向启用分别多赢 9 局和少赢 2 局。无加分近处防护的变化更明显，首遇多赢 20 次，整局少赢 37 局。')
    body+=box('可干预时点的分母、门控与后续动作都变了。两行数字相减不能得到第二次调用的损失，也不能用一次姿态的好处替代对整局策略的检验。')
    page(B,'first-actions','B2   |   相同起点的六分支','只改一次姿态，有两处局部收益迹象',lead,body,
       '第 98、152 节　·　B2 / derived / support、potential、changes　·　开局重抽的描述性区间','slim')

def replacement_results():
    rows=data('B3joint/tests')
    winners=[r for r in rows if r['evidence']=='positive']
    require_equal([r['ref'] for r in winners],['MeanFusionRule','MeanCoverRule'],'direction')
    lead='只有两项达到预先设定的正向要求。保留规则加分，真实五问比相应的情境均值高 3.65 或 2.78 个百分点。换成状态代理，14 项比较均未通过。'
    body=heading('实问减替代的净胜局数','每列均有 3,456 个配对条件 · 四列合计 28 项')
    def net(k,other):
        r=compare4('B3joint/outcomes',k,other+k)
        return sign(r['gain']-r['loss'],0)
    listing=[]
    for name in ('All',*CONTEXTS):
        listing.append([CTXS.get(name,'全程'),*[net(FULL[j] if name=='All' else name+('Rule' if j else 'Only'),which)
                          for j in range(2) for which in ['Mean','Proxy']]])
    body+=tab('启用范围|无加分对均值|无加分对代理|加分对均值|加分对代理',listing,mark=[0,4])
    body+=heading('同处一类局势，分值要随状态变化吗？','胜率差，含未触发对局')
    effects=[get(rows,label=k,ref=other+k) for k in ['FusionRule','CoverRule'] for other in ['Mean','Proxy']]
    body+=dotrows([effect(('全程 +' if r['label']==F1 else '近处防护 +')+' 减 '+('均值' if r['ref'].startswith('Mean') else '代理'),r,
                              adjusted=r['holm']) for r in effects],labels='真实问答相对替代')
    body+=small('近战加分对代理多赢 18 局，开局 p 为 0.0079，调整后为 0.2045。没有因单项 p 值低而修改六种情境的部署方案。')
    body+=box('代理能针对局势改变分值，保留了粗粒度均值漏掉的一部分差异。在线五问比这套代理是否还多带来收益，现有样本仍不能确定。')
    body+=p('在 81,931 份实问上原位换分，代理的平均绝对误差为 2.225，大于均值的 1.594。代理却只使 16,990 份改选，均值使 19,034 份改选。分值更接近并不保证决策更接近。')
    page(B,'replacement-result','B3   |   原始评分的增量','实时评分超过情境均值的两种情形',lead,body,
        '第 148、154 节　·　B3joint / tests、outcomes、diagnostic_overall　·　校正范围 28 项','slim')

def opening_replication():
    z=load(P/'B6/settings.json')
    require_equal((z['full'],z['questions'],z['constant_label'],z['new_branches']),(96,45,96,0),'B6 overlap')
    lead='在 96 个新开局的 3,456 次首次远距接敌里，模型和状态方法仍然全部选推进。这些开局只呈现 45 种题面。同一开局的 36 种条件给出相同的五项分值。'
    body=heading('如果事先知道最优动作','上界只在本批数据内取最大值')
    limits=data('B6/limits')
    body+=tab('事后允许区分的条件|分组数|最高效用|最高胜率',[
       [name,n(get(limits,metric='u',known=k)['cells']),f(get(limits,metric='u',known=k)['best'],6),
          pct(get(limits,metric='win',known=k)['best'],3)]
       for k,name in [('text','相同题面同动作'),('scene+none','同开局同动作'),('scene+lag','开局与延迟'),
                      ('scene+lag+seed+opponent','每个条件独立选')]])
    body+=small('效用和胜率分别最大化，不要求同一动作同时最优。推进的效用为 0.713160，距同题面上限 0.005557。逐例事后挑选的上界高得多，但依赖已经看过真实后果。')
    body+=heading('旧开局训练好的条件查表，能把信息转为收益吗？','相对固定推进')
    names=['无条件','延迟','权重','对手','延迟与权重','延迟与对手','权重与对手','三者都知道']
    body+=tab('额外条件|改选|转胜 / 失胜|胜率差〔点〕|95% 区间|效用差',[
       [name,n(r['changed']),n(r['gain'])+' / '+n(r['loss']),pp(r['win_diff']),interval(r,'win_'),sign(r['u_diff'],4)]
       for name,r in zip(names,data('B6/held'),strict=True)],mark=[4,7])
    body+=box('延迟、权重和对手可以提高样本内可区分的上限。把 A9 学到的选择冻结后，三项条件都给出的查表多赢 26 局，区间仍跨零。这些额外编号没有交给实战方法。')
    page(B,'b-opening','B6   |   第一份观测的复验','首问的信息限制在新开局仍然存在',lead,body,
        '第 121、131、152 节　·　B6 / methods、limits、held　·　取自 B2 无加分远距组','slim')

def rule_replication():
    q=data('B7/tests')
    titles=['状态的加分效应','融合的加分效应','加分效应之差','状态 · 短减长等待','状态 · 权重 17 减 43','融合 · 短减长等待','融合 · 权重 17 减 43']
    require_equal([r['replicated'] for r in q],[0,0,0,0,1,1,1],'prespecified effects')
    lead='A1 里 S+ 比 F0 多赢 54 局。B1 同样是 S+ 领先，但 39 个净胜局的构成不同。更稳定的是加分对三份微策略的影响差异。'
    body=heading('A1 看到的七种现象，哪些能在 B1 再现？','预期方向与区间都要满足，七项共同校正')
    body+=dotrows([effect(title,r,adjusted=r['holm']) for title,r in zip(titles,q,strict=True)],step=28,labels='两组胜率变化之差')
    body+=small('第 3 行为融合加分效应减状态加分效应，原预期为负。第 4 至 7 行均是规则加分效应的差中差。短等待 0.5 秒，长等待 3 秒。')
    body+=heading('加分带来的胜率变化','按权重和等待时长分别汇总 · 单位为百分点')
    sub=data('B7/contrasts')
    look=[('seed',s) for s in (17,43,97)]+[('lag',s) for s in (5,15,30)]
    body+=tab('选择器|权重 17|43|97|0.5 秒|1.5 秒|3 秒',[
        [topic,*[pp(next(r for r in sub if r['label']==k and r['ref']==b and r['axis']==a and str(r['value'])==str(j))['win_delta']) for a,j in look]]
        for topic,k,b in [('状态',S1,S0),('融合',F1,F0)]])
    body+=box('权重 17 的两种选择器都因加分而多赢，权重 43 的两种选择器都少赢。能复现的是两份具体权重之间的差异。只有三份权重，不能外推整个训练分布。')
    body+=p('在 B1 中，S+ 减 S0 是 296 得、278 失，净多 18 局。F0 减 S0 少 21 局，故 S+ 比 F0 多 39 局。两项本身都没有通过开局级方向判断。')
    body+=small('状态和融合加分后，终局平均分分别下降 6.69、6.14。仅在两臂都获胜的局内，对全体均值差的贡献就分别为 −4.45、−4.53。加分可能改变赢下来的幅度，和赢下多少局分开读。')
    page(B,'rule-replication','B7   |   原发现复验','规则加分的效果取决于底层微策略',lead,body,
        '第 132、153 节　·　B7 / contrasts、tests、points　·　独立于 A，复用 B1 四组','slim')

def reuse():
    summary=load(P/'B8reuse/total.json')
    require_equal((summary['games'],summary['old_changed'],summary['changed']),(48384,0,17777),'verified reuse')
    first=get(data('B8reuse/volume_context'),context='Approach',first=1)
    lead='把已见题面的五个分值换成历史记录。遇到未见题面才读这次原始答复，重新生成提议并让 Unity 从头跑。48,384 局的指令、动作、状态和终局均与 B1 相同。'
    body=heading('同一份旧题库，两种不同用法','表内有 14,835 道不同题面')
    body+=cols(('B8 实战，旧题以外走状态','表中没有的新局势交给本地状态方法。14 个查表组与纯状态组胜场一致。真实五问减查表，14 个调整 p 值最小为 0.1601。'),
               ('本次回放，旧题以外用原答复','保持 B1 逐局已经询问过的新题分值，只有命中才读历史。每份提议的五项融合排名和最终标签都先重算，再对照。'))
    body+=heading('相同回答能替换多少真实工作量？','分母是 B1 中有调用的 14 个策略组')
    groups=[]
    for key,prefix in [('旧题','old_'),('新题','new_'),('全部已问','')]:
        req=summary[prefix+'calls']//5
        groups.append([key,n(req),n(summary[prefix+'calls']),n(summary[prefix+'tokens']),n(summary[prefix+'changed'])])
    body+=tab('题面|五问请求|生成次数|总词元|相对 S 改选',groups,mark=[0])
    body+=small('改选按当前实问输入和同一加分设置下的状态排名计数，含未送达和未使用请求。不问的 204,986 份提议不进上表。')
    body+=heading('为什么不能用开局命中率估计总节省？','不同问题有不同分母')
    body+=tab('统计口径|分子|分母|历史覆盖',[
       [name,n(a),n(b),pct(a/b)] for name,a,b in [
       ('已问的首份请求',first['old_requests'],first['calls']//5),
       ('开局后的实际五问',0,(summary['calls']-first['calls'])//5),
       ('所有实际生成',summary['old_calls'],summary['calls']),
       ('全部实问词元',summary['old_tokens'],summary['tokens'])]])
    body+=box('本次实战已支付全部推理。回放核实的是相同输入下可替换的工作量。它没有测量在线缓存吞吐或墙钟加速，也不包含构建这张历史表的额外成本。')
    page(B,'reuse','B8   |   历史分值回放','重复请求集中在第一步',lead,body,
         '第 133、155 节　·　B8joint / tests　·　B8reuse / jobs、volume_context、total','slim')

def strongest():
    info=load(P/'B9/settings.json')
    require_equal([info[k] for k in ('contrasts','scenes','draws','simultaneous_width_net')],[60,96,50000,63],'band check')
    lead='每个在线方案从固定的本地方法中取同批总胜率最高者作参照。14 个差值的近似同时范围全部包含零。当前数据还不能确认哪一类必须付出在线问答成本。'
    body=heading('在线胜局减去同范围本地对照','“同头”只含均值、代理和查表。最右列的单位为百分点')
    rows=data('B9/best')
    tabulated=[]
    for r in rows:
        if r['class_id']!='all':continue
        key=r['label']
        counts=[get(rows,label=key,class_id=x)['net'] for x in ('state','scores','all')]
        aliases=[]
        for s in r['ref'].split('|'):
            aliases.append(next((z for p,z in [('Mean','均值'),('Proxy','代理'),('Book','查表'),('Lex','阈值')] if s.startswith(p)),'状态'))
        title='、'.join(aliases) if len(aliases)<4 else '四者并列'
        tabulated.append([cn(key),*[sign(x,0) for x in counts],title,pp(r['delta'])+' '+interval(r)])
    require_equal(len(tabulated),14,'best comparison')
    body+=tab('在线用法|对 S|对同头最佳|对全部最佳|最高的本地组|差值与 95% 同时范围',tabulated,mark=[0,7,12],style='tight')
    body+=small('全程组还纳入同维数的阈值和无关分值。对照用固定策略的整体胜率，不能逐局挑赢家。表中 0 和 + 指是否保留规则加分。')
    body+=p('60 个预设差值共用同一份开局抽样，重抽 50,000 次。每次取最大绝对偏差，其第 95 百分位对应 63 局，即约 1.823 个百分点。这个统一宽度对少有变化的组尤其保守。')
    body+=box('加分近战相对 S 多赢 9 局，相对均值只多 4 局。只和某个偏弱的替代相比，容易把胜局差夸大为模型不可替代的价值。区间覆盖零也不证明等效。')
    page(B,'strongest','B9   |   同时比较固定替代','把在线问答和更强的参照放在一起',lead,body,
         '第 134、156 节　·　B9 / best、comparisons、settings　·　开局级共同重抽','slim')

def phrasing():
    base='B4/derived/'
    z=load(P/base/'summary.json')
    sums=data(base+'responses');tests=data(base+'tests')
    variants={'Original':'原文重问','Anonymous':'隐去名称','NameOnly':'只留名称','Rotate':'错配说明','Numbers':'去掉判断词'}
    sums=[get(sums,variant=k) for k in variants]
    require_equal((len(sums),len(tests),z['questions'],z['empty']+z['cases']),(5,8,27550,1152),'B4 intervention')
    lead='同一个起点，换掉动作名称、说明或对战局的文字提示。模型最看好的姿态会变多少？经过原来的融合器筛选，这种敏感性还剩多少？'
    body=p(f'每个开局、情境与先验的非空组合随机取一个 B2 起点。留下 {n(z["cases"])} 个，{z["empty"]} 个组合没有合格机会。逐点随机打乱五版题面，实问 {n(z["questions"])} 次。原文复问与 B1 相比，五项分值共差异 {z["source_score_mismatch"]} 项。')
    body+=heading('与原文相比的改选次数','每行均为同样的 '+n(z['cases'])+' 个机会')
    body+=tab('题面|分值绝对差¹|直接改选|直接最大占比|融合改选|融合最大占比|词元',[
        [variants[r['variant']],f(r['mae'],3),r['Raw_changed'],pct(r['Raw_largest'],1),r['Fusion_changed'],pct(r['Fusion_largest'],1),n(r['tokens'])] for r in sums])
    r=get(sums,variant='Rotate')
    body+=small('¹ 五项 Y−N 对数概率差的平均绝对改变量。最大占比指所选最多的单一姿态占该列全部机会的比例。去掉判断词仍给出原数值和字段含义。')
    body+=box(f'动作名称保持原位，适用说明循环移动 1 到 4 位。直接取最高分时，{r["name"]} 次仍选原来的名称，{r["description"]} 次跟随原说明移到新位置。这一冲突条件仅用于诊断。')
    a=get(sums,variant='NameOnly')
    require_equal([a['Raw_Hold'],a['Fusion_Hold']],[1102,156],'name-only collapse')
    body+=heading('只给动作名称，最高分全部落在固守','保留融合器仍然可以选择五种动作')
    body+=tab('只留名称|包围|推进|侧翼|固守|撤退',[[s,*[n(a[k+'_'+t]) for t in TAGS]] for k,s in [('Raw','直接最高分'),('Fusion','固定融合器')]])
    body+=p('删掉说明后，模型仍能给出五项分数，但只用相对大小会丢掉状态差别。融合器同时读状态、分值和交互项。仅凭它保留多种动作，无法确定是哪些量起了作用。')
    body+=small('原始响应已完整写入，生成会话摘要时因漏导入版本号报错。用原文件和本机服务回执恢复，时间经首末响应核对。未补问或抽换。')
    page(B,'phrasing','B4   |   文本干预','删去动作说明，最高分只剩固守',lead,body,
        '第 110、158 节　·　B4 / derived / responses、summary　·　完整实问记录已核对','slim')
    lead='同一处首遇有五种已经实跑的姿态终局。根据新题面的分值改选，追问文字变化是否真的会让这次选择变差。'
    body=heading('与原文重问作对照','开局等权效用差与边际 95% 区间')
    body+=tab('改动|取法|转胜 / 失胜|净百分点¹|平均后悔值¹|效用差 [95%]|校正 p',[
        [variants[t['variant']],'最高分' if t['method']=='Raw' else '融合',
        str(t['gain'])+' / '+str(t['loss']),pp((t['gain']-t['loss'])/z['cases']),
        f(get(sums,variant=t['variant'])[t['method']+'_regret'],4),sign(t['delta'],4)+' '+interval(t,d=4,scale=1),pval(t['holm'])] for t in tests],style='tight')
    a=get(sums,variant='Original')
    body+=small(f'¹ 按机会等权。原文直接与融合平均后悔值分别为 {f(a["Raw_regret"],4)} 和 {f(a["Fusion_regret"],4)}。效用差按开局等权，八项共同校正。这些起点没有新增整局，无法据此估计全程改问的收益。')
    cells=data(base+'responses_context')
    body+=heading('去掉状态判断词，融合器怎样变化？','两种加分条件合并，仅作情境描述')
    by=[]
    for x in CONTEXTS:
        a,b=[get(cells,variant=v,context=x) for v in ('Numbers','Original')]
        by.append([CTXS[x],n(a['n']),a['Raw_changed'],a['Fusion_changed'],sign((a['Fusion_win']-b['Fusion_win'])*a['n'],0),sign(a['Fusion_u']-b['Fusion_u'],4)])
    body+=tab('情境|机会|直接改选|融合改选|融合净转胜|融合效用差',by,style='tight')
    body+=box('去掉判断词或错配说明，都降低了固定融合器的单次效用。改写也让输入偏离原训练分布。结果说明这套读出依赖题面的组织，不能用来证明语言模型能够独立胜过状态方法。')
    page(B,'textutility','B4   |   文本与后果','八项比较中有五项效用下降',lead,body,
        '第 110、158 节　·　B4 / derived / responses_context、tests　·　B2 真实固定分支','slim')
