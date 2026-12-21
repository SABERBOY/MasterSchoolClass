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
