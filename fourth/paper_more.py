"""C supplementary trials. Figures tied to original cell tables."""
from paper4 import *
from atlas import TRAIN_MAPS,HELD,EVAL_MAPS

def native():
    x=load(P/'C6/derived/summary.json')
    meta=data('C6/derived/support');g=data('C6/derived/groups');checks=data('C6/derived/checks')
    v=[]
    require_equal((x['games'],x['maps'],x['branches'],x['passed']),(75264,109,322560,3196),'native trials')
    for q in TRAIN_MAPS+HELD:
        cells=[get(g,profile=q,method=k) for k in ('BT','Push','Rule')]
        require_equal([d['games'] for d in cells],[128,384,384],'native counts')
        v.append([M4[q],*[n(r['wins']) for r in cells],n(get(meta,profile=q)['passed']),
                  pp(min(r['effect'] for r in checks if r['profile']==q and r['z']=='Hold'))])
    body=heading('每种原生方法赢了几局','推进与规则各使用三份微策略，胜数按实跑局数统计')
    body+=tab('配置|行为树 / 128|推进 / 384|规则 / 384|通过 / 30|最小受护差',v,mark=[5,6,7,8],style='tight')
    body+=small('后四行为主验证的留出配置。前突图承伤 90% 时推进多赢 31 局，承伤 55% 时规则多赢 10 局。不同方法分母可能不同，行为树每开局和对手只真实运行一次。')
    body+=heading('从同一中局短暂强制五个姿态','每姿态 109 种配置 × 3 组权重 × 2 个时点')
    stats=[]
    for k,d in [('Surround','角分散度 ≥ 0.04'),('Push','接近距离 ≥ 1'),('Flank','横移距离 ≥ 1'),('Hold','受护率差 ≥ 20 个百分点'),('Retreat','脱离距离 ≥ 1')]:
        r=[z for z in checks if z['z']==k];require_equal(len(r),654,'cells')
        stats.append([cn(k),cn(r[0]['reference']),d,*[str(sum(q['passed'] for q in r if q['origin']==t))+' / 327' for t in (40,80)],
                      n(654-sum(q['passed'] for q in r))])
    body+=tab('姿态|参照|差值阈值|4 秒达标|8 秒达标|未达',stats,mark=[3],style='tight')
    body+=p('行为树先打到 4 秒或 8 秒。21,504 个中局均可测，分别由三份微策略执行五种姿态 2.5 秒，保留紧急接管。322,560 条分支中 94 条提前结束。只看全部走完的组，未达标由 74 项变为 75 项。')
    body+=box('主留出配置共 120 项全部达标。扩大到 109 种配置后，74 项失败中 73 项来自固守。剩余一项是每点容量 4 的 04 号布局，承伤 90%、权重 97、8 秒时包围仅增加 0.0375。')
    page(C,'native','C6   |   原生对照与姿态检查','角色能执行指定的战术姿态吗？',
        '在没有异步提议的情况下跑 75,264 局，分开看行为树、持续推进和即时规则。再用固定前史检验低层执行，避免把场地或资源限制都算给高层决策。',body,
        '第 135、168 节　·　C6 / derived / groups、support、checks　·　受护差为固守减推进的百分点','slim')

def charge():
    x=load(P/'C6x/derived/summary.json')
    a=data('independent/C6x/scores');b=data('C6x/derived/stock')
    require_equal((x['pairs'],x['branches'],x['controls']),(64512,516096,129024),'recharge branches')
    names=dict(normal='原样',refill='只补满',fixed='只暂停',both='补满并暂停')
    body=heading('654 个条件中，原先失败的 73 个能恢复多少？','按配置、权重、时点等权')
    body+=tab('处理|受护差|达标|恢复|新增失败|提前结束',[
        [names[q['mode']],pp(q['average']),n(q['passed']),n(q['restored']),n(q['lost']),n(q['early'])] for q in a],mark=[2,3])
    body+=small('受护差为固守减推进，单位为百分点。达标需至少 20 个百分点。提前结束单位为分支。单补满改善 7.65，单暂停改善 12.26，联合改善 16.43，交互为 −3.47 个百分点。')
    body+=heading('干预之前，防护点还剩多少？','在同一资源类别内按中局等权')
    body+=tab('起始情况|中局数|原样|只补满|只暂停|两项',[
        [t,n(r['roots']),*[pp(r[j]) for j in names]] for k,t in [('none','全部用尽'),('fewer','部分点用尽'),('partial','有消耗，均可用'),('intact','未发生消耗')]
        for r in [get(b,group=k)]],mark=[0],style='tight')
    body+=p('暂停会在每步结算后还原余量，双方已经发生的射击、减伤与伤亡都保留。它能防止继续消耗，无法重开此前用尽的位置。全部用尽的 58 个中局，只有联合处理后的平均差超过 20 个百分点。')
    r=value('C6x/derived/cells',profile='p16d90Delta',seed=97,origin=40)
    body+=heading('两种姿态的受护率都上升，差距反而缩小','前突 90，权重 97，第 4 秒')
    body+=tab('处理|固守受护率|推进受护率|两者之差|是否达标',[
        [names[j],pct(r[j+'_hold']),pct(r[j+'_push']),pp(r[j]),'是' if r[j+'_ok'] else '否'] for j in ('normal','both')])
    body+=box('联合干预修复了原有 73 项，也产生了上面这项新失败。只看阈值会漏掉推进受益更多的事实。改变余量会同时影响双方，受护差的变化不能推断胜率。','warn')
    page(C,'refill','C6x   |   事后诊断，保留原有前史','固守受限，是已经用尽还是快用尽？',
         '在原有 21,504 个中局上交叉一次补满与暂停消耗，每种处理都跑固守和推进。516,096 条短分支中，129,024 条原样对照的既有字段与 C6 逐项一致。',body,
         '第 167、170 节　·　C6x / derived / cells、stock　·　independent / C6x / scores','slim')
