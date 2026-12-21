"""Map definitions and transfer results are kept separate from discovery in the source conditions."""
from paper4 import *
from geometry4 import maps as registry
from atlas import TRAIN_MAPS,HELD,EVAL_MAPS,BLOCKS

def pitch(z,left,top,width,accent):
    p=width/30
    def loc(x,y):return left+(x+15)*p,top+(12-y)*p
    a,b=loc(0,0)
    elements=[f'<rect x="{left}" y="{top}" width="{width}" height="{p*24}" fill="#f6f8f7" stroke="#b9cdca"/>',
        f'<path d="M{left} {b}H{left+width}M{a} {top}V{top+p*24}" stroke="#d9e4e2" stroke-width=".85"/>',
        f'<circle cx="{a}" cy="{b}" r="{p*4}" fill="#e0e8ef" stroke="#668298" stroke-dasharray="3,2"/>']
    for (x,y),c in zip(z['sites'],z['capacity']):
        a,b=loc(x,y)
        elements.append(f'<circle cx="{a}" cy="{b}" r="{1.85*p}" fill="{accent if c else "#e1e5e4"}" fill-opacity=".78" stroke="{accent if c else "#888f88"}"/>')
        elements.append(f'<circle cx="{a}" cy="{b}" r="{1.85*p*.19}" fill="white"/>')
    return elements

def layout():
    q=registry()
    z=q['maps']
    keys=[MAIN,*TRAIN_MAPS[-2:],HELD[0],*HELD[2:]]
    captions=['主图 · 原有坐标','内移 · 源图','后撤 · 源图','前突 · 两档承伤','纵深 · 只改坐标','错位 · 同时改资源']
    lines=[]
    for i,(k,title) in enumerate(zip(keys,captions)):
        x=16+i%3*225;y=194*(i//3)+5
        color='#06786d' if i<3 else '#aa541f'
        lines.extend([text_at(x+95,y+15,title,14,'middle',color,True),*pitch(z[k],x,y+29,190,color)])
    intro='原图、稀缺资源图与主图的防护点坐标相同。只调容量和承伤，测不到对新空间的适应。这里加入两种训练布局，另把三种新布局留到选型完成之后。'
    body=heading('六种空间布局，按真实坐标等比例绘制','上排为源图，下排为留出布局')
    body+=chart('六种主要布局的可用点位与中心控制区',388,lines)
    body+=small('场地横向 30、纵向 24。彩色圆为半径 1.85 的防护区，中心蓝灰虚线圆为半径 4 的控制区。各图均按中轴镜像。第一格代表三种源条件的点位，稀缺图仅两侧中点有余量。')
    body+=heading('四种留出条件只在冻结后使用','承伤越低，防护越强。容量为单点初始格数')
    body+=tab('条件|容量|承伤|左半场坐标（右半场镜像）',[[M4[k],n(z[k]['capacity'][0]),n(z[k]['damage'])+'%',
        '　'.join('('+digit(x)+', '+digit(y)+')' for x,y in z[k]['sites'][:3])] for k in HELD])
    body+=box('前突 90 和纵深对比主图，只移动防护点。前突 55 对比前突 90，只改承伤。错位同时变更坐标、容量与承伤。主分析先平均两幅前突，再按三种布局等权。')
    page(C,'layout','C0–C3   |   跨图问题的定义','先把位置变化与资源变化分开',intro,body,
         '第 101、104、111、112 节   /   atlas/maps 和 Arena/Assets/Lab/World.cs，坐标可在地图读本核对','slim')

def field_layout():
    q=registry();z=q['maps']
    lines=[]
    for i,k in enumerate(q['stress']):
        x=10+i%5*135;y=i//5*110+4
        color='#335e80' if not i else '#06786d'
        lines.extend([*pitch(z[k[0]],x,y+16,111,color),text_at(x+55.5,y+10,'基准' if i==0 else f'{i:02d}',11.7,'middle',color,True)])
    body=heading('一个基准与 24 种新布局','每格都测试 4 种资源组合')
    body+=chart('C5 所有几何布局，左上为原始坐标，其余按生成顺序编号',551,lines)
    body+=p('在左半场低、中、高三个带各抽一点，再左右镜像。排除与既有图重复、防护区相交或超出边界的候选。每种布局分别交叉 4 或 16 格、承伤 90% 或 55%，共 100 个配置。')
    body+=small('每个配置使用同一批 24 个开局与 8 个本地控制器，每个开局有 36 个成对条件。基准不并入新布局均值。全程不再拟合，不用这些结果挑选主实验的控制器。')
    body+=box('此处扩展的是固定场地内的对称防护点分布。中心控制区、视野、障碍设置、队伍规模和动作空间都没有变化。这一轮没有在新布局上运行语言模型。','warn')
    page(C,'geometries','C5   |   新布局压力复验','再换 24 种布局，尽量排除巧合',
       '三种留出布局仍可能碰巧适合某一条规则。另用预先固定的随机程序生成一批布局，让容量与防护强度在每一张图上都完整交叉。',body,
       '第 128、129 节   /   field_index 的 coords、draws 与 plan，生成种子 95901','slim')

def method():
    from geo_policy import OPTIONS,DIRECT
    require_equal(OPTIONS,('Strong','Margin','Extend','Forecast'),'declared four selectors')
    require_equal(DIRECT,('Multi','Resource','Spatial'),'feature sets')
    lead='用源图数据做两类调整。第一类把可见的资源和几何信息交给决策器。第二类只在特定条件下保留固守，其余时刻沿用原来的选择器。'
    body=heading('第一类，重新拟合五个姿态的价值','同一批有效源图分支，λ = 0.01')
    body+=tab('选择器|输入差别|变量数|二次展开后列数',[
        ['多图基础','纯状态的十个变换','10','66'],
        ['资源特征','再加减伤、余量、有效点数与双方受护人数','15','136'],
        ['空间特征','再加朝敌方向投影和防护点距圆心距离','17','171']],style='left2')
    body+=p('使用发出提议时的最近有效防护点。没有可用点时三者都回退到 S0。模型提示不加新文字。新增字段假定双方位置和防护资源公开，不读取对手身份、地图名或未来。')
    body+=small('变量与列数同时增加。这三组可以说明加入某一组信息和参数后的表现，不能单独识别每个字段或每个新增参数的贡献。')
    body+=heading('第二类，何时在发出提议前确定固守？','有可用防护点才会触发')
    body+=p('H 表示状态规则建议固守。M 是空间特征头的固守预测值减去另外四项的最大值，保留十位小数。下列扩展条件要求双方距离 ≤ 10，且 M ≥ 0.02。')
    body+=tab('条件|触发固守的条件|角色',[
        ['Hard','H','不参与选型的对照'],
        ['Strong','H 且减伤至少 20%','候选一'],
        ['Margin','H 且 M ≥ −0.02','候选二'],
        ['Extend','满足 Strong，或满足扩展条件且距防护点 < 3.6','候选三'],
        ['Forecast','满足 Margin，或满足扩展条件且距防护点 < 5','候选四']],style='left2')
    body+=box('源图统一从 S0 开始试四个条件，选定后分别移植到 S0 和 F0。触发时直接提议固守，模型组省去本次五问。所有提议仍须等待同样的延迟，并在收件时复核。')
    body+=p('举例说明。若规则未推荐固守，双方距离 8，M 为 0.03，防护点距我方 4，则仅 Forecast 触发。将距离 4 改为 3，Extend 也触发。')
    body+=small('从未触发时要核对投递及胜负。完全相同的策略即使各跑一次也不能充当两份独立的改进证据。')
    page(C,'methods-transfer','C1 / C2   |   两条适配路径','公开的地图信息怎样进入决策？',lead,body,
        '第 104、112 节　·　c_fit.py、geo_policy.py　·　选择前不读取目标图成绩','slim')

def pilot():
    z=load(P/'C0_meter/derived/checks.json')
    r=load(P/'physics/C0/checks.json')
    ref=data('source_repeat/derived/identity')
    require_equal((z['games'],z['replay_tables'],z['hits'],r['hits'],r['steps'],sum(e['requests'] for e in ref)),
                  (1440,24,215333,215333,42762,8575),'C0 independent counters')
    lead='先运行五个允许用于训练的源配置。验证点位改变后，角色确实会在新位置获得保护，也检查并行采集会不会改变原有决策。'
    body=heading('同一批预试开局，多套程序交叉验证','4 个开局 × 5 个配置 × 2 种方法 × 36 个条件')
    body+=cols(('串行与三路并行','两种方式各实跑 1,440 局，逐批原回复复演。8,575 份局内提议的输入与结果、动作和状态表都一致。随后从归档文件再次重演通过。'),
               ('带计数器的播放器','单独构建播放器，核对每一次是否在保护内、扣格数及剩余量。对齐 24 张原始表。再独立重建 42,762 个底层控制步和所有命中。'))
    body+=heading('格数是怎样消耗的？','每行 288 局，按受击方计受保护命中次数')
    rows0=data('C0_meter/derived/counters')
    v=[]
    for key in [*TRAIN_MAPS,None]:
        q=[x for x in rows0 if key is None or x['profile']==key]
        t=[sum(x[y] for x in q) for y in ('checked_hits','blue_covered','red_covered','spent','excess','covered','empty')]
        require_equal(t[1]+t[2],t[3]+t[4],'simultaneous protection')
        v.append([M4.get(key,'合计'),*map(n,t)])
    body+=tab('源配置|总命中|蓝受护|红受护|实耗格|并发差额|有保护局|耗尽局',v,mark=[5])
    body+=box('例如最后一格尚可用，同一步发生三次命中。三次都先按受护计算，随后只扣一格，并发差额为二。本批 30,367 次受保护命中，等于 28,069 格实际消耗加 2,298 次并发差额。')
    body+=p('稀缺图 288 局里有 161 局耗尽全部防护。原图和主图没有一局耗尽。中部后撤图有 14 局从未获得保护。余量、防护强度和相对位置都值得在决策时区分。')
    body+=small('总命中包含受保护和未受保护两部分。被保护一次并不意味着避免等量的实际生命损失，还要看承伤比例与溢出。反复运行用于查错，只有原来的 4 个预试开局。')
    page(C,'pilot','C0   |   源图预试','移动防护点，核对每一次保护',lead,body,
        '第 111、114、147、159 节　·　C0_meter、physics / C0、source_repeat　·　两种收集器合并','slim')

def training():
    z=load(P/'C1/derived/coverage.json')
    supp=data('C1/derived/support');eq=data('C1/derived/eligibility')
    fit=load(P/'atlas_fit/configuration.json')
    w=data('atlas_fit/mix')
    require_equal((z['branches'],z['replayed_branches'],z['usable']),(6*z['cases'],6*z['cases'],fit['n']),'source coverage')
    need(len(w)==10 and all(abs(d['weight']-.1)<1e-9 for d in w),'equal training mix')
    lead='两种本地收集器按不同方式访问战局。一个直接使用可见规则，另一个使用纯规则轨迹拟合的状态策略。训练集不询问语言模型。'
    body=heading('从比赛到候选动作的终局效用','32 个独立开局，11,520 局及等量复跑')
    body+=p(f'每份收到的提议先检查机会是否还存在。对通过检查的 {n(z["cases"])} 个时刻，还原该时刻以前的真实行动，再跑五种固定姿态和一个动态规则。共 {n(z["branches"])} 条分支，原样复跑全部分支。')
    v=[]
    for key in [*TRAIN_MAPS,None]:
        def statistic(rs,t):return n(sum(x[t] for x in rs if not key or x['profile']==key))
        v.append([M4.get(key,'合计'),*[statistic(eq,y) for y in ('requests','ended','preemption','precondition','matched')],
                statistic(supp,'invalid'),statistic(supp,'usable')])
    body+=heading('逐步列出未能提供学习目标的原因','计数单位为提议时刻')
    body+=tab('源配置|发出|已终局|全抢占|条件不全|入分支|中途失效|可拟合',v,mark=[5])
    body+=small('全抢占指收件时所有可控角色均被微操占用。条件不全包括没有可用防护点。中途失效指固定干预期间任一姿态失去可行性。提前正常终局仍计入。')
    body+=heading('怎样避免机会多的地图支配训练？','10 个地图与收集器组合各占 10%')
    body+=tab('源配置|可见规则局数|规则历史局数|可见规则时刻|规则历史时刻|拟合权重',[
       [M4[key],*[n(get(w,profile=key,collector=k)['games']) for k in ('SnapRule','LocalMix')],
        *[n(get(supp,profile=key,collector=k)['usable']) for k in ('SnapRule','LocalMix')],'20%'] for key in TRAIN_MAPS])
    body+=box('只用有效机会。同一格里逐局等权，局内逐机会等权。五姿态终局效用减去该时刻五项平均值，得到相对目标。动态规则留作核对，不作为第六种可选标签。')
    page(C,'training','C1   |   源图采集','每个训练目标都来自真实终局',lead,body,
        '第 112、162 节　·　C1 / derived / coverage、support、eligibility　·　atlas_fit / mix','slim')

def folds():
    z=load(P/'C1x/design.json')
    r=data('C1x/macro');by=data('C1x/by_map')
    direct=['Multi','Resource','Spatial']
    require_equal((z['heads'],z['usable']*21,len(r),len(by)),(84,z['predictions'],12,60),'folded source coverage')
    lead='在同一批已实跑的单次决策上，比较只换开局和同时隐藏地图。每轮排除整批 8 个开局，其他 24 个开局按原方法拟合。所有模型仅用于解释。'
    names={'all_five':'五图 · 见过','seen_four':'四图 · 见过','unseen_four':'四图 · 未见','unseen_geometry':'布局未见'}
    body=heading('未见开局上的加权后悔值','越小越好，平均每个源配置占 20%')
    tabular=[]
    for k in direct:
        v=[get(r,label=k,view=x) for x in names]
        tabular.append([cn(k),*[f(x['regret'],5) for x in v],sign(v[2]['regret']-v[1]['regret'],5)])
    body+=tab('选择器|五图 · 见过|四图 · 见过|四图 · 未见|布局未见|四图差',tabular)
    body+=p('中间两列都用四种配置训练。四图见过指保留被评估图，分别去掉其他一种图，再平均四次真实终局结果。四图未见指只拿掉被评估图。末列为未见减见过，正值表示后悔值升高。')
    body+=small('最严格的一列排除相同布局的全部配置。评估原坐标时只剩两图训练。评估内移和后撤时仍用四图。前者的变化也含有样本量缩小的影响。')
    body+=heading('固定四配置训练，逐图对照','三列差值均为未见减见过的后悔值')
    tabular=[]
    for m in TRAIN_MAPS:
        gaps=[]
        for k in direct:
            a=[get(by,label=k,view=t,profile=m) for t in ['seen_four','unseen_four']]
            gaps.append(sign(a[1]['regret']-a[0]['regret'],5))
        tabular.append([M4[m],*gaps,pct(a[1]['outside'],1),pct(a[1]['fallback'],1)])
    body+=tab('评估图|多图基础差|资源特征差|空间特征差|空间越界¹|回退比例',tabular)
    body+=small('¹ 空间读出的七项附加输入中，至少一项超出该折拟合时的最小至最大范围。这里使用与后悔值相同的权重。未越界不保证这种组合出现过。')
    q=value('source_support/joint',profile='base',label='Spatial',support='pair_absent')
    require_equal(q['cases'],12149,'observed combination gap')
    body+=box('原图最值得注意。七项新增字段分别看没有越界，但隐藏原图后，其他四图只有稀缺图有同样的减伤，且每点仅一格。原图 12,376 个机会中，12,149 个减伤与余量组合从未见过。这个事后排查能说明覆盖不足，不能单独确定损失的原因。')
    body+=small(f'共拟合 {n(z["heads"])} 个诊断模型，核对 {n(z["predictions"])} 个选择。复用同一份 C1 终局，均不部署。')
    page(C,'source-folds','C1x   |   只用五个源配置','没有见过开局，还是没有见过地图？',lead,body,
        '第 161、162 节　·　C1x / by_map、macro、fits　·　independent / C1x / means','slim')

def selection():
    from geo_policy import OPTIONS,QUALIFY
    names=dict(Strong='仅强保护',Margin='价值接近',Extend='强保护与扩展',Forecast='预测扩展')
    s=load(P/'C2/derived/selection.json')
    a=groups('C2');r=data('C2/derived/routing')
    require_equal([x['method'] for x in s['criteria']],list(OPTIONS),'all candidates')
    title=('源图选出“'+names[s['chosen']]+'”' if s['passed'] else '没有候选满足源图资格')
    lead='使用另一组 32 个开局，五种源配置、12 个本地方法，共 69,120 局。每种配置和方法 1,152 局。没有查询语言模型，未读取留出图成绩。'
    body=heading('以 S0 为参照的实际净转胜局数','平均与最差为胜率差，单位是百分点')
    body+=tab('候选|主图|原图|稀缺|内移|后撤|平均|最差|触发|资格',[
        [names[x['method']],*[sign(x['net'][m],0) for m in TRAIN_MAPS],pp(x['mean']),pp(x['worst']),n(x['triggers']),
         '未过' if not x['eligible'] else '选中' if x['method']==s['chosen'] else '通过'] for x in s['criteria']],
         mark=[OPTIONS.index(s['chosen'])] if s['passed'] else [],style='tight')
    body+=small('各图的最低容忍点估计为 −2 个百分点，且不得有实际执行无效。按平均增胜、最差图、触发更少、固定顺序依次打破平局。若全部未过，则仅保留强保护诊断。')
    body+=heading('同一批开局的全体对照','每格为获胜局数，末两列为五图累计')
    v=[]
    for k in QUALIFY:
        entries=[get(a,profile=m,label=k) for m in TRAIN_MAPS]
        routes=[get(r,profile=m,label=k) for m in TRAIN_MAPS]
        require_equal(sum(y['games'] for y in entries),5760,'method total')
        v.append([names.get(k[:-1],cn(k)),*[n(y['wins']) for y in entries],
                  n(sum(y['protected'] for y in routes)),n(sum(y['used'] for y in routes))])
    body+=tab('方法|主图|原图|稀缺|内移|后撤|预选固守|实际派发¹',v,mark=[0,QUALIFY.index(s['chosen']+'S')],style='tight')
    body+=small('¹ 只计预先触发后送到角色的固守。该批均为本地组。表内规则、固定推进和三种直接输出头只作对照。')
    if s['chosen']=='Strong' and s['passed']:
        b=compare4('source_pairs/pairs','StrongS',S0,profile='all')
        e=compare4('source_pairs/pairs','ExtendS','StrongS',profile='all')
        require_equal((b['net'],e['net']),(276,0),'paired selection')
        body+=p(f'仅强保护相对 S0 转胜 {n(b["wins_gained"])} 局、失胜 {n(b["wins_lost"])} 局。扩展版多触发 107 次，虽有 {n(e["different"])} 局轨迹摘要不同，但各图净胜差均为零。依预定次序选触发较少者。')
    page(C,'selected','C2   |   源图资格与锁定',title,lead,body,
        '第 112、163、164 节　·　C2 / derived / selection、groups、routing　·　source_pairs / pairs','slim')
