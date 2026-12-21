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
