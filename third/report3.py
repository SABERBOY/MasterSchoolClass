"""Typeset a local, editable Chinese research report. For readers, phase3/book.html requires no dependencies."""
from lab3 import *
from html import escape
from traces3 import STATIC,dump
from functools import lru_cache

pages=[]

@lru_cache(maxsize=180)
def read(phase,tab):
    return list(records(D/phase/'derived',tab))
def find(phase,tab,/,**where):
    values=[r for r in read(phase,tab) if all(r[k]==str(v) for k,v in where.items())]
    need(len(values)==1,f'{phase} {tab} {where}')
    return values[0]
def n(x):return f'{int(x):,}'
def f(x,places=2):return f'{float(x):,.{places}f}'
def pct(x,d=2):return f'{float(x):.{d}%}'
def point(x):return f'{100*float(x):+.2f}'
def cell(z):return escape(str(z))
def tab(header,values,mark=(),style='',warn=()):
    title=header.split('|')
    def cells(x,key):
        need(len(x)==len(title),'columns '+str(x))
        return ''.join(f'<{key}>'+cell(v)+f'</{key}>' for v in x)
    body=''
    for i,r in enumerate(values):
        cl='key' if i in mark else 'caution' if i in warn else ''
        body+=f'<tr class="{cl}">'+cells(r.split('|') if isinstance(r,str) else r,'td')+'</tr>\n'
    return f'<table class="{style}"><thead><tr>'+cells(title,'th')+'</tr></thead><tbody>'+body+'</tbody></table>'

def stats(*values):
    return '<div class="stats">'+''.join(f'<section><span>{k}</span><strong>{v}</strong><small>{q}</small></section>' for k,v,q in values)+'</div>'
def cols(*args):
    return '<div class="'+('cols' if len(args)==2 else 'steps')+'">'+''.join(f'<section><h3>{k}</h3><p>{v}</p></section>' for k,v in args)+'</div>'
def forest(rows,lo,hi,bars):
    """Rows are names and estimates expressed in percentage points."""
    line=lambda x:178+274*(x-lo)/(hi-lo)
    text=lambda x,y,t,col='#344f5a',at='start',size=13:f'<text x="{x}" y="{y}" fill="{col}" text-anchor="{at}" font-size="{size}">{cell(t)}</text>'
    height=52+len(rows)*34
    el=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 674 {height}" role="img" aria-label="分组差异与百分之九十五场景簇区间">']
    el.append(text(0,15,'比较对象','#47626c'))
    el.append(text(670,15,'差值和区间（百分点）','#47626c','end'))
    for x in bars:
        color='#596e7b' if x==0 else '#d4e2df'
        width=1.35 if x==0 else 1
        el+= [f'<path d="M{line(x)} 23V{height-24}" stroke="{color}" stroke-width="{width}"/>',
              text(line(x),height-6,str(x),'#536971','middle',12)]
    for j,(k,v,a,b) in enumerate(rows):
        need(lo<=a<=v<=b<=hi,'chart bounds')
        y=39+34*j
        color='#006e61' if a>0 else '#9a4c20' if b<0 else '#456688'
        el+=[text(0,y+4,k,'#173642','start',13.5),f'<path d="M{line(a)} {y}H{line(b)} M{line(a)} {y-5}v10 M{line(b)} {y-5}v10" stroke="{color}" stroke-width="2.2"/>',
             f'<circle cx="{line(v)}" cy="{y}" r="5" fill="{color}" stroke="white" stroke-width="1.1"/>',
             text(670,y+4,f'{v:+.2f}  [{a:+.2f}, {b:+.2f}]',color,'end',13.7)]
    return '<figure class="chart">'+''.join(el)+'</svg></figure>'

def fx(label,row,field='win'):
    return (label,*[100*float(row[field+'_'+k]) for k in ('delta','lo','hi')])
def page(group,tag,title,lead,body,sources,cover=False):
    number=len(pages)+1
    name='cover' if cover else ''
    pages.append(f'''<article class="{name}" id="p{number}">
<header><span><i></i>实时战术 NPC　/　实验 03</span><span>{group}</span></header>
<main><p class="cap">{tag}</p>
<h1>{title}</h1><p class="lead">{lead}</p>
{body.strip()}</main>
<footer><span>{sources}</span><strong>{number:02d}　/　@TOTAL@</strong></footer></article>''')

def opening():
    page('研究摘要','硕士论文实验记录　·　第三阶段','战术指令何时放行，<br>何时值得再问',
      '一套五人小队、三份固定微策略。逐步更换收件门控、姿态选择和模型调用方式，分开测量决策后果与实际开销。', '''
<div class="banner">
<div><span>门控 · 软拒率相对降幅</span><b>45.05%</b><small>从 21.28% 降至 11.69%</small></div>
<div><span>决策 · 胜率差</span><b>+6.68 点</b><small>融合排序比原五问多胜 154 局</small></div>
<div><span>成本 · 词元降幅</span><b>32.59%</b><small>每模拟分钟少用约 6,374 词元</small></div>
</div>
<h2>结论适用到哪里</h2>
<p>主图中，保留即时规则的风险提示能减少不必要的回退，实际执行覆盖提高 9.19 个百分点。用可见状态和五个模型分值重新排序后，主图的选择和胜率都改善了。将容易判断的请求交给本地学生，能以较少的模型计算复现多数融合决策。</p>
<p>增加模型调用是否值得，取决于目标。只看胜负，纯状态方法和固定推进都有竞争力。换回原图，融合排序甚至落后于原五问。实机拥挤时，完成推理与赶上下一次决策也会成为两件不同的事。</p>
<div class="toc">
<div class="line"><b>实验设计</b><span>同一对局怎样比较，何时才算真正执行</span><strong>02 - 03</strong></div>
<div class="line"><b>门控与选择</b><span>独立验证、同局面干预和跨图退化</span><strong>04 - 07</strong></div>
<div class="line"><b>推理预算</b><span>筛选、独立复验、额外提问和确定性固守</span><strong>08 - 11</strong></div>
<div class="line"><b>组合与设备</b><span>联合试验、真实交付、限时回退与五问并发</span><strong>12 - 20</strong></div>
<div class="line"><b>论文边界</b><span>零调用对照、样本核算与复现方法</span><strong>21 - 25</strong></div>
</div>
<p class="small" style="margin-top:5mm">原开题项目　Delay-Aware Asynchronous Large Language Model and Behavior Tree/Reinforcement Learning Coordination for Real-Time Tactical NPCs</p>
''','研究阶段为开发和独立验证。正式测试场景尚未启用。',True)
    page('研究设计　/　01','开题 4.2 - 4.4　·　可归因的比较','对齐开局，把三个问题分开',
      '先固定五问模型改门控，锁定门控后改选择，锁定选择后降开销。三次主验证各换一批场景。最后在同一批开局重新组合，检验三步是否互相影响。',f'''
{cols(('低层执行','Unity 每 0.1 秒更新世界。行为树负责紧急接管和动作限制，有人可用时由条件 PPO 接手。'),('高层选择','每 0.5 秒检查一次。高层只看公开状态。每队同时最多一条请求在途，提议可能被终局截断。'),('真实计算','Go 侧车经 gRPC 接收请求，调用本机量化模型。受控延迟与真实时钟分开采集，回放不再发问。'))}
<h2>每个方案下怎样组成一对</h2>
<p>同场景编号、PPO 权重、对手、地图和延迟组成匹配键。三个训练种子为 17、43、97。对手分别为固定进攻、固定回避、按条件切换的均衡型和追踪持续损失的反制型。受控组统一在 0.5、1.5、3 秒后交付答案。胜率分母含平局。</p>
{tab('阶段|场景编号|地图|每格局数|比较的变化',[
'M2|2080000 - 2080031|主图、压力图|1,152|门控',
'N2|2081000 - 2081063|主图|2,304|姿态选择',
'NX|2081200 - 2081215|原图、压力图|576|迁移',
'P2 与 P2s|2090000 - 2090063|主图|2,304|计算预算',
'Q|1021600 - 1021631|主图、压力图|1,152|开发区组合复查'],[1,3])}
<p class="small">每格指单一地图、单一方案下的所有匹配键。补充方案使用同一组对照。即时 B1、B2、B3 不随模拟延迟复制，N2 和 P2 各另跑 1,792 局。</p>
<h2>地图与模型</h2>
<p>主图 p16d90 的六个保护区各有 16 格，保护时承伤降低 10%。原图保留六个区，减伤 45%。压力图 thin 只有两处各 1 格，其余四处为空。三图结论分开报告。</p>
<p>模型为 Qwen2.5-7B-Instruct-AWQ，温度 0，推理种子 17。原五问 v9e 对包围、推进、侧翼、固守和撤退分别询问是否适合。取每问首个词元的 log P(Y) − log P(N)，选择分值最高者。模型不能见地图编号、对手类别、权重、延迟或未来状态。</p>
<div class="note"><p><b>严格区分四份账。</b> 一次高层提议可能用 0、1 或 5 次生成。一次收件可能未实际使用。一局能提供多个分支起点。回放用于检查可重复性，不增加独立样本量。</p></div>
''','开题 4.2.2、4.2.3、4.3、4.4　·　记录 51、54、61、68、79、86')

def gates():
    page('M　/　门控设计','M0 - M1　·　验证前的诊断与选择','先确认拒绝是否真的必要',
      '原门控 Watch 在主图上拒绝了很多尚能执行的建议。把漂移高直接算作失效，会让任何提高漂移阈值的方案显得更好。判据因此落在角色实际行动时。',f'''
{cols(('E1 · 原绑定变化','发出时指向的对象或路径条件已经改变。角色还能换目标继续执行时，也可能触发这个较严的指标。'),('E2 · 最低可执行条件','按同一请求号定位首个真实微控步，检查当前目标、可用保护区或可达路径。随后仍逐步复核，另计撤回和持续失效。'))}
<h2>用旧历史拆开两个拒绝原因</h2>
<p>从第二阶段 K 提取 Watch 的 2,304 局，避免拿新验证集调门槛。每个可行动时刻都用同一前史分别施加原建议和即时规则，再延长到终局。先还原 720 局旧记录，随后重放 5,476 条短分支和 10,952 条延长分支。</p>
{tab('旧门控收件情况|主图|压力图',[
'实际送达|6,357|6,461','仅漂移 / 仅冷却 / 同时|776 / 253 / 308|751 / 268 / 413',
'漂移或冷却，去重|1,337|1,432','改为追踪实际用过的提议后|1,085|1,164'],[3])}
<h2>Shield 改了哪些判定</h2>
<p><b>硬约束。</b> 先看顺序、年龄与前提。年龄超过 35 tick 即 3.5 秒才超时，恰好 3.5 秒仍要继续检查。若行为树临时接管，第一次真正使用时复核。指令已经使用但前提消失时撤回。</p>
<p><b>情境与冷却。</b> 漂移达到 0.266 后，只有建议与本地即时规则冲突，且出现保护区固守、撤退、己方减员或生命差恶化至少 50 中任一情形，才以漂移拒绝。1.5 秒冷却从已用提议的姿态切换计时，避免被临时回退反复重置。</p>
<p class="small">漂移分数由双方生命变化、人数变化、队心移动、间距变化的归一量加权，权重为 0.30、0.25、0.25、0.20。门控使用规则先验，解释时必须保留这部分贡献。</p>
<div class="note"><p><b>开发区先验收。</b> 140 个边界用例覆盖三份权重。两轮脚本测试分别 11,520 和 21,504 局。后者识别出 8,932 次 4 秒超时与 9 次延后首次使用超时。七种门控再跑 6,048 局真实模型开发试验。Shield、Pulse、Context 通过，按预定顺序选 Shield。</p></div>
''','记录 51 - 59　·　third/unity/ThirdGate.cs　·　proof3/M0、M1a、M1c、M1b')
    cells=[];rows=[]
    for code,name in [(MAIN,'主图'),(THIN,'压力图')]:
        z=find('M2','pairs',profile=code,label='Shield',ref='Watch')
        rows.append(fx(name+' · 胜率',z))
        for method in ['Watch','Shield','Core']:
            r=find('M2','groups',profile=code,label=method)
            cells.append([name+' · '+method,n(r['wins']),pct(r['soft_fraction']),pct(r['step_coverage']),
               f(r['fallback_seconds_game']),n(r['withdrawn']),n(r['E2'])])
    page('M　/　独立验证','M2　·　6,912 局及逐局回放','少拦截之后，实际执行增加了',
      '主图每局回退从 3.10 秒缩短到 1.64 秒，实际覆盖从 69.92% 升至 79.10%。新门控相对旧门控只多胜 3 局。压力图多胜 100 局，效果随保护资源条件而变。',f'''
{tab('地图与门控|胜局|软拒率|实际覆盖|回退秒/局|撤回|首用 E2',cells,[1,4])}
<p class="small">每行 1,152 局。软拒率分母为全部送达，含被硬约束拒绝者。覆盖分母为有微控成员的决策步。回退时长不含启动。Core 仅保留硬约束与安全接管，作为宽松参照。</p>
<h2>在同一开局上比较 Shield 与 Watch</h2>
{forest(rows,-5,15,[-5,0,5,10,15])}
<p>按场景整簇重抽，主图转胜 42、失胜 39，胜率差的区间跨零。压力图转胜 160、失胜 60。主图三个延迟档净胜变化分别为 0、−8、+11 局。只看总胜率会漏掉 1.5 秒档的下降。</p>
<h2>为什么认为过度拒绝缓解了</h2>
<p>主图和压力图的软拒率分别相对降低 45.05% 和 87.66%，实际覆盖提升 9.19 和 17.06 个百分点。两图仍分别有 729 和 168 次漂移拒绝。Shield 冷却没有实际拦截，暂时不能把收益归因于冷却。两图均未发现持续最低条件失效。</p>
<p>主图 Shield 的 5,506 次接收中，真正用过 5,484 次。原绑定变化 E1 仍有 1,149 次。允许改目标之后，E1 与 E2 回答的是不同问题，不能据零 E2 声称所有意图都原样实现。</p>
<div class="warn"><p><b>还有错拒。</b> 在 Watch 历史的 2,679 个可比时刻直接改变决定，主图 Shield 仍会拒绝的 691 处若放行五步再改用规则，70 处转胜、46 处失胜。压力图 Core 比 Shield 多胜 10 局。当前证据支持工程筛选通过，未证明该门控达到最优。</p></div>
''','记录 60　·　M2 的 groups、pairs、tests 表　·　M2b 同历史分支')

def decisions():
    page('N　/　同局面实验','N0、N1　·　从原始提问到监督排序','把同一局面实际走六遍',
      '一次提议错在哪里，单看整局胜负回答不了。先用真实对局保存请求发出时的可见状态，再回到送达前的同一时刻，逐一执行五种姿态和一条即时规则。',f'''
{stats(('真实五问来源','4,320 局','120 个开发场景'),('可比较时刻','23,211','已排除未送达与无人接手'),('实际分支','139,266','每条另跑一次查一致性'))}
<h2>发出时预测，送达时检验</h2>
<p>每份请求只用蓝红双方总生命和人数、队伍间距、到有效保护区的距离，以及近两秒生命优势变化和接近量。历史中有 26,074 次提议，2,726 次终局未交付，137 次送达时无人微控。只在五种姿态都可执行时做共同比较。</p>
<p>保持一种姿态最多 2.5 秒，随后改由即时规则继续到终局。第六支从当前步就使用即时规则。所有分支都保留个人紧急接管。若任何固定姿态发生前提失效，该时刻整组只用于诊断。</p>
<div class="formula"><p><b>分支效用</b>　U = 0.65 × 是否获胜 + 0.35 × (0.5 + 截断后的终局优势 / 1,000)。终局优势限制在 ±500 内。<b>机会损失</b>为五个固定姿态中的最高 U 减去所选 U。先在每局内取均值，再对各局等权平均。分值越低，越接近该干预下能选出的最佳结果。</p></div>
<h2>重排五种姿态，保持模型权重不变</h2>
<p>前 80 个场景拟合，16 个调参，24 个做开发检查。三类输入各有 15 个配置。Fusion 联合八项状态与五个原分值，采用二次特征岭回归，正则 0.01，先验权重 0。原模型没有微调。检查区的 4,622 个时刻给出下面的结果。</p>
{tab('比较方法|输入|局均机会损失|最高提议占比',[
'v9e|原五问取最高|0.06202|37.1%','固定推进|不读状态|0.05286|100.0%',
'Score|仅模型分值|0.05519|71.5%','State|仅公开状态|0.05592|48.3%',
'Fusion|公开状态和分值|0.05335|67.0%'],[4],'tight')}
<p class="small">新开局 N1b 再实跑 6,048 局，每组 864 局。两种含模型的候选中，Fusion 胜 681，Score 胜 673，选前者验证。纯状态胜 682，延迟规则胜 685。筛选没有按目标胜率修改对照组。</p>
''','记录 61 - 69　·　N0/derived/coverage.json　·　N1a/frozen　·　N1b/derived')
    decisions=['v9e','Fusion','StateLikeFusion','State','StateFree','Rule','Push','v3']
    vals=[]
    for method in decisions:
        r=find('N2','groups',label=method)
        vals.append([method,n(r['wins'])+' / '+n(r['draws']),pct(r['win_fraction']),pct(r['step_coverage']),pct(r['soft_fraction'])])
    effects=[fx(k,find('N2','pairs',label='Fusion',ref=m)) for k,m in [
          ('相对原五问','v9e'),('相对同配置纯状态','StateLikeFusion'),('相对独立选出的状态组','State')]]
    page('N　/　独立验证','N2　·　18,432 局及 1,792 局即时参照','融合排序多赢了 154 局',
     '64 个新场景中，融合排序比原五问多胜 6.68 个百分点。把模型分值从同配置的排序器中移除，差值缩小到 1.00 点，区间跨零。尚不能把提升单独归因于语言模型。',f'''
{tab('主图 · 每行 2,304 局|胜 / 平|胜率|实际覆盖|软拒率',vals,[1],'tight')}
<p class="small">StateLikeFusion 沿用融合模型超参数，State 独立选参，StateFree 放开多样性筛选。Rule 和 Push 使用相同受控延迟。v3 直接回答姿态。即时选择器 B3 未施加此延迟，胜 635 / 768。</p>
<h2>Fusion 胜率减去各对照</h2>
{forest(effects,-4,10,[-4,0,5,10])}
<p>相对原五问，332 局从非胜变胜，178 局反向。场景配对符号秩检验经 Holm 校正后 p = 7.82 × 10⁻⁸。与同配置状态组比较则为 105 / 82，校正后 p = 0.322。Fusion 的每档首选均覆盖五类，最集中一档的最高单类为 61.13%。首用与持续 E2 均为零。</p>
<h2>哪种延迟下改善较明显</h2>
{tab('延迟|Fusion / 原五问胜局|转胜 / 失胜|胜率差和 95% 区间（点）|覆盖',[
'0.5 秒|609 / 593|93 / 77|+2.08 [−1.82, +6.12]|96.74%',
'1.5 秒|624 / 556|128 / 60|+8.85 [+5.47, +12.24]|86.11%',
'3.0 秒|659 / 589|111 / 41|+9.11 [+5.86, +12.37]|53.10%'],[],'tight')}
<p class="small">每档每组 768 局。3 秒档近半数可微控步处于启动或回退。更长延迟下的相对提高无法证明等待本身有益。三份权重的 Fusion 胜率为 78.78%、84.77%、82.81%，样本标准差 3.05 点。</p>
''','记录 68、70、71　·　N2 的 groups、pairs、tests、variation、paired_native 表')
    page('N　/　后果与迁移','N2h、NX、N3　·　反例与外推限制','同一种改动，有时转胜，有时失胜',
      '回到两种策略各自经历过的历史，融合排序的局均机会损失都低于原五问。换到保护资源更强的原图，实际整局结果却发生反转。',f'''
{tab('主图的来源历史|时刻|原五问|Fusion|损失差与 95% 区间',[
'原五问|12,482|0.07691|0.06213|−0.01478 [−0.01879, −0.01088]',
'融合排序|12,369|0.07159|0.06333|−0.00825 [−0.01183, −0.00473]'],[0],'tight')}
<p class="small">两组分别重现 74,892 和 74,214 条分支。每组 2,304 局，场景相同，不能相加为两倍独立样本。</p>
{cols(('第 3 个请求 · 4.5 秒送达','生命 378 对 369，队距 3.5，五人可以微控。原始包围最终优势 −89.2，负。改选推进后为 +84.8，胜。'),('第 4 个请求 · 7.0 秒送达','生命 241 对 237，队距 5.3，三人可以微控。原始固守最终优势 +48.0，胜。改选侧翼后为 −30.5，负。'))}
<p class="small" style="margin-top:2mm">取原五问历史最先出现的两种反例。场景 2081000、权重 17、进攻型、延迟 0.5 秒。每次都从原始历史独立复原，后例没有接续前例的改动。</p>
<h2>跨图复验的方向不同</h2>
{tab('独立验证|Fusion / 原五问|转胜 / 失胜|胜率差与 95% 区间（点）',[
'主图，2,304 局/组|1,892 / 1,738|332 / 178|+6.68 [+4.64, +8.77]',
'原图，576 局/组|518 / 553|15 / 50|−6.08 [−9.38, −3.13]',
'压力图，576 局/组|465 / 447|65 / 47|+3.13 [−2.26, +9.72]'],[],'tight',[1])}
<p>原图规则组已胜 566 / 576。迁移验证覆盖 8,064 局。针对原图保护机会，事后追加 10,368 局开发试验。即时规则给出固守就覆盖 Fusion 的 Shelter，相对 Fusion 在原图多胜 56 局，主图少胜 2 局，压力图多胜 31 局。压力图执行中撤回却从 8 次升到 102 次。</p>
<div class="warn"><p><b>反应快也可能恢复慢。</b> 在 N2 固定换挡的均衡型对手中，每组 576 局。换挡后 3 秒内出现姿态变化的比例从 48.09% 提高到 59.20%，持续恢复率却从 50.69% 降至 43.23%。未恢复就结束的局保留为右删失。不能把姿态变化等同于有效适应。</p></div>
''','记录 70 - 75　·　N2h、NX、NXh、N3　·　N2/derived/adaptation.csv')

def emit(destination):
    body='\n'.join(pages).replace('@TOTAL@',f'{len(pages):02d}')
    css=(STATIC/'paper.css').read_text(encoding='utf8')
    dump(destination,'<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8"><title>战术指令何时放行，何时值得再问 · 第三阶段实验报告</title>\n<style>'+
          css+'</style></head><body>\n'+body+'\n</body></html>\n')
    print('report',len(pages),destination)

def budget():
    ms=['Fusion','Student','One','Route10','Route25','Route50','Route65']
    choices=[]
    for label in ms:
        r=find('P1b','groups',label=label)
        hit=pct(find('P1b','agreement',label=label)['agreement'],3) if label!='Fusion' else '参照'
        choices.append([label,hit,n(r['wins']),n(r['invocations']),f(r['tokens_min'],0),f(r['rpc_ms_game'])])
    page('P　/　预算设计','P0、P1　·　先确定需要保留的能力','把容易判断的请求留在本地',
      '成本阶段的目标是用较少计算复现已选定的融合策略。若只按一批对局的最高胜率选方法，可能会选中固定推进或零调用方法，回答的是另一个问题。',f'''
<h2>先看原账单</h2>
<p>在 N1b 的 864 局 Fusion 中，5,161 次请求没有一次在同局出现完全相同的五问。21.87% 的词元对应从未实际执行的提议。已知终局和门控结果只能用来事后解释账单。先抽取 144 份请求真实重问，再比较以下算法。</p>
{cols(('Student','100 棵提升树只读八项公开状态，模仿融合模型的五维排序。学生本身不调用大模型。'),('One','真实询问一次包围，再结合公开状态，以二次岭回归估计全部姿态的排序。'),('Route','学生前两名分数相差很小时才询问全部五项，否则直接采用本地首选。分差并非概率。'))}
<h2>固定阈值后，换开局实跑</h2>
<p>只在 N0 的拟合与调参区选择学生和门槛。P1b 用 24 个新场景，每组 864 局。下表的一致率在完整教师的 5,140 份请求上复算，后三列用候选独立跑出的轨迹。共 8,640 局，表中节选七组。</p>
{tab('方法|首选一致|胜|生成次数|词元/模拟分|侧车毫秒/局',choices,[6],'tight',[5])}
<p class="small">沿用五条候选的开发标准。全部同输入至少 98.5% 一致，各档至少 97%。还要检查每局和每模拟分钟实耗、胜率、执行覆盖、多样性与有效性。Route50 为 5,059 / 5,140，按未舍入值未达标。</p>
<div class="note"><p><b>固定 Route65。</b> 只有它通过全部条件。分差不超过 0.0124155161 时调用五问。“65”来自调参区第 65 百分位，无法保证新场景恰有 65% 的请求付费。后加 Route58 在另一批 864 局通过，继续作为补充比较。</p></div>
''','记录 76 - 83　·　P1a/frozen、P1b/derived/criteria.csv、P1c、mid')
    rows=[]
    for x in ['Fusion','Route65','Route58','Student','One','State','v9e','Rule','Push']:
        src='P2s' if x=='Route58' else 'P2'
        r=find(src,'groups',label=x)
        hit=pct(find(src,'agreement',label=x)['agreement']) if x in ['Route65','Route58','Student','One','State'] else ('参照' if x=='Fusion' else '未复算')
        rows.append([x,n(r['wins']),pct(r['win_fraction']),hit,n(r['invocations']),f(r['tokens_min'],0)])
    page('P　/　独立验证','P2、P2s　·　20,736 局，复用对照只计一次','少用约三分之一词元，净少胜一局',
      '主路由相对完整融合的胜率差为 −0.043 个百分点，场景簇区间为 [−0.217, +0.087]。每模拟分钟词元和侧车用时的降幅下界均超过 30%，达到事先设定的工程条件。',f'''
{tab('方法|胜局|胜率|首选一致|生成次数|词元/模拟分',rows,[1],'tight')}
<p class="small">每行 2,304 局，主图、同门控。补充 Route58 单独新增 2,304 局。表内未重复其他对照。实际消耗按每种方法真实运行的总词元除以其模拟总分钟数，预热和回放排除。</p>
<h2>成本与行为都要核对</h2>
{tab('相对 Fusion|每模拟分钟词元降幅|每模拟分钟侧车用时降幅|转胜 / 失胜',[
'Route65|32.59% [31.56, 33.61]|32.60% [31.59, 33.60]|1 / 2',
'Route58|38.49% [37.35, 39.61]|38.57% [37.44, 39.68]|3 / 5'],[0],'tight')}
<p>Route65 在 Fusion 的 13,773 次输入中有 13,707 次选择相同。闭环运行时它实际发出 13,764 次提议，9,293 次全问，4,471 次完全本地。沿共同前史有 63 局提议不同，62 局五人动作发生改变，2,242 局全程状态一致。实际覆盖下降约 0.05 点。</p>
<p>权重 17、43、97 的胜率分别为 82.03%、89.45%、83.33%，样本标准差 3.96 点。Route58 的选择一致率略低，动作变化局数增至 103。其净胜率差为 −0.087 点，95% 区间 [−0.391, +0.174]。</p>
<div class="warn"><p><b>目标决定结论。</b> 若只看主图胜率，纯本地学生与 Route65 同为 1,957 胜，但相互比较有 57 局转胜和 57 局失胜。One 又多胜 12 局。无显著胜率差不能证明策略等价，也无法证明五问不可替代。</p></div>
''','记录 84 - 85　·　P2 的 groups、agreement、paths、savings　·　P2s/derived/unique.json')
    page('P　/　边际价值','P2h、R1　·　对原始推理记录的独立复核','省下的计算来自哪些请求',
      '主路由少用 3,700,160 个词元，其中被门控拒绝的部分少了 818,640 个。终局时仍未送达的部分仅少 14,903 个。下一步应判断能否事先识别这些请求。',f'''
{tab('实际账单|Fusion|Route65|One',[
'总词元|11,339,413|7,639,253|2,297,822','门控拒绝|1,122,153|303,513|227,856',
'终局未送达|1,211,405|1,196,502|247,576','从未执行合计|2,400,725|1,564,614|491,289',
'侧车秒/模拟分钟|5.622|3.789|1.132','单次付费中位毫秒|236.43|235.90|47.27'],[3],'tight')}
<p class="small">未执行合计已含拒绝、终局未送达和其他原因，不能再次累加。侧车为请求处理内部耗时。付费表示实际执行模型推理，未核算货币或电费。</p>
<h2>更容易分歧的时刻，五问有没有带来更多胜利</h2>
<p>在完整融合轨迹和原五问轨迹上分别做六支干预，共 147,666 条，逐条复跑。只看完整融合历史的 12,193 处可比时刻，Route65 会把 2,364 个师生分歧中的 2,299 个交给教师，覆盖 97.25%。</p>
{tab('完整融合历史|可比时刻|师生分歧|仅教师胜|仅学生胜',[
'会向模型询问|7,734|2,299|74|75','保留学生选择|4,459|65|2|2'],[0])}
<p>同一时刻换用学生或教师，教师独胜和学生独胜相近。原五问历史的付费子集中两者分别为 62 和 77。路由擅长复现教师决策，但这些分支未支持额外提问必然提升胜率。</p>
<h2>一条实际未通过的降本方案</h2>
<p>提前登记仅检查“任一方只剩一人便采用学生”。在 P1b 的 5,140 份完整历史上重算，预计再省 17.05% 词元。会跳过的 603 份中有 267 份原本被使用，86 份实际采用过的建议将改变。</p>
<div class="warn"><p><b>停止候选。</b> 首选一致率只有 95.74%，三个延迟档都低于 97%。该数字来自开发轨迹反事实计算，不能作为真实闭环节省量或胜率。没有在验证集上继续试阈值。</p></div>
''','记录 84、86、87、87b、87c　·　P2h/derived/tradeoff_65.csv　·　R1/derived')
    px=[];modes=[('base','原图'),(MAIN,'主图'),(THIN,'压力图')]
    for profile,name in modes:
        r=find('PX','equivalence',profile=profile)
        z=find('PX','savings',profile=profile,label='SkipHold')
        px.append([name,n(r['skipped'])+' / '+n(r['requests']),n(r['before_tokens']),n(r['after_tokens']),pct(z['tokens_min_saving']),pct(z['rpc_min_saving'])])
    page('PX　/　开发复验','PX　·　16 个新开局，三图各四种方法','确定会固守时，可以提前结束选择',
      '在已经采用固守覆盖规则的系统上，先算规则与先问模型得到的结果逐步相同。是否要采用该规则是另一个问题。按三图分别算，节省比例相差超过 26 个百分点。',f'''
{cols(('Shelter · 先支付','每次真实调用五问并计算融合排序。如果请求时的同精度即时规则给出固守，就用固守代替原建议。'),('SkipHold · 先判定','直接计算同一条即时规则。若已确定固守，立即返回。其余情况调用原五问，用同一融合排序。'))}
<h2>逐条验证相同，逐笔只计实耗</h2>
{tab('图|跳过 / 请求|原词元|新词元|词元降幅|耗时降幅',px,[1])}
<p>1,728 对的游戏结局、请求表、动作步骤和状态表全部相同。10,294 份提议中跳过 2,331 次五问，其他 7,963 次的原始问题、分值及排序均相同。两种降幅按每模拟分钟计。合计少生成 11,655 次、少用 1,894,816 词元。没有在该比较中改变交付 tick。</p>
<h2>若把强制固守加到原始 Fusion</h2>
{tab('每种 576 局|Fusion 胜|固守版胜|动作改变|覆盖变化|胜率差（点）',[
'原图|530|571|543|−0.04 点|+7.12','主图|517|514|553|+1.45 点|−0.52',
'压力图|494|525|194|−5.98 点|+5.38'],[],'tight',[2])}
<p>压力图的撤回由 14 次升至 133 次。两种固守实现相互等效，不意味着相对原始融合也等效。原图的 571 胜接近上限，不能据此推断通用适应能力。</p>
<h2>再看主路由的迁移</h2>
<p>不加固守时，Route65 在原图、主图、压力图的同输入一致率为 99.45%、99.76%、99.12%。每模拟分钟词元分别降低 29.29%、32.37%、36.80%。原图未达到 30% 的主图成本标准。</p>
<p class="small">每个地图 16 个新场景，所有 6,912 局另做同标签回放。相对 Fusion 的胜局变化为 −2、−1、+2 局。三图场景相同，不能把它们当 48 个独立初始条件。</p>
''','记录 75、79、88　·　PX 的 equivalence、paired_rpc、savings、pairs 与 divergence')

def sensitivity_page():
    values=[]
    def focus(stage,label,ref,metric,desc,sign):
        for_column=[]
        for axis in ('seed','opponent','lag','scene'):
            r=find('S','range',stage=stage,label=label,ref=ref,axis=axis,metric=metric)
            a,b=(float(r[k])*100 for k in ('low','high'))
            def fixed(x):return (f'{x:+.2f}' if sign else f'{x:.2f}').replace('-','−')
            for_column.append(fixed(a) if fixed(a)==fixed(b) else fixed(a)+' ~ '+fixed(b))
        values.append([desc,*for_column])
    focus('M2','Shield','Watch','soft_saving','M　软拒降幅',False)
    focus('M2','Shield','Watch','coverage_delta','M　覆盖差',True)
    focus('M2','Shield','Watch','win_delta','M　胜率差',True)
    focus('N2','Fusion','v9e','win_delta','N　对原五问',True)
    focus('N2','Fusion','StateLikeFusion','win_delta','N　对同配状态',True)
    focus('N2','Fusion','Rule','win_delta','N　对延迟规则',True)
    focus('P2','Route65','Fusion','tokens_saving','P　词元降幅',False)
    focus('P2','Fusion','v9e','win_delta','P　再比原五问',True)
    page('S　/　样本组成','补充分析　·　不增加独立局数','拿掉一份权重，优势还在吗',
      '同一个结果可能来自许多场景里很小的变化，也可能由某一位对手决定。逐一去掉一个条件，用保留的全部配对重算。表中是点估计范围，不能代替置信区间。',f'''
<h2>主图三批数据，共 412 次删组重算</h2>
{tab('比较|删一权重|删一对手|删一延迟|删一场景',values,[0,3,6],'tight',[4])}
<p class="small">两项降幅按百分比，其余均为百分点差。M 是 Shield 对 Watch。N 各行为 Fusion 与相应方法的胜率差。同配状态保留相同超参数，移除模型分值。P 比较 Route65 与 Fusion 的每模拟分钟词元，末行是 P2 上再比 Fusion 与原五问的胜率。范围两端舍入到同值时仅列一次。</p>
<h2>逐格看相同权重、相同对手、相同延迟</h2>
{cols(('门控效果','36 格里，软拒率 24 格下降，12 格相同。胜率 10 格升、8 格降、18 格不变。覆盖增加未必转化为净胜。'),('重排效果','对原五问有 27 格多胜，8 格少胜。对同配状态组，删去权重 17 后，+1.00 点的胜率差转为 −0.20 点。'),('预算效果','36 格每模拟分钟词元均下降，从 18.54% 到 44.28%。其中 24 格达到 30%。不能把总体门槛写成逐格保证。'))}
<div class="note"><p><b>统计单位。</b> 各格共用同一批起始场景。主区间以场景整簇重抽 10,000 次，保持配对。响应次数、微控成员和回放均不能当作新的独立对局。以上为主结果已知后的追加分析。</p></div>
''','记录 88d、88e　·　S/derived/range.csv、changes.csv　·　离线条件对照图')

def realtime():
    blocks=[('PW1',['Fusion','Route65','Student','One']),('PW2',['Fusion','Route58','Route65','State'])]
    full,local=[[r for r in read('delivery','routes') if r['stage']=='PW2' and r['source'] in sources]
                for sources in [('Fusion','Full'),('Local',)]]
    require_equal([sum(int(r[k]) for r in rows) for rows,k in [(full,'third'),(full,'delivered'),(local,'first'),(local,'delivered')]],
                  [1325,1325,369,369],'wall latency by backend')
    rows=[];over=[];counts=Counter()
    for k,names in blocks:
        for name in names:
            r=find(k,'timing',kind=name,mode='original')
            if float(r['ai99'])>=.5:over.append(len(rows))
            rows.append([k+' '+name,n(r['wins']),n(r['issued']),n(r['first_boundary'])+' / '+n(r['delivered']),
                         n(r['ready_over_500']),f(r['rpc99'],1),f(r['ai99'],3),f(r['frame99'],2)])
            counts.update({v:int(r[v]) for v in ('matches','decisions','frames','exceed','E2','activated')})
    page('PW　/　真实时钟','PW1、PW2　·　异步交付','主线程足够快，回复能及时到吗',
      '每批先做两次公共预热，再在加载界面完成首次交互并重置。收到时刻由真实运行决定。两轮各用八个新开局、三权重和四个对手，每种方法 96 局。',f'''
{stats(('独立计时对局',n(counts['matches']),'补测与先导另列'),('主线程 AI 样本',n(counts['decisions']),n(counts['exceed'])+' 次达到或超过 0.5 ms'),('引擎帧数',n(counts['frames']),'无图形输出，目标 60 帧/秒'))}
<h2>首个接收机会与真实经过时间</h2>
{tab('轮次与方法|胜|发出|首界 / 送达|超 500|往返 P99|AI P99|帧 P99',rows,[],'tight',over)}
<p>PW2 中，两个路由赶上首界的 369 次送达全部来自本地学生。三种方法实际送达的 1,325 份完整五问全部在第三界处理。相对 Fusion，Route65 和 Route58 每模拟分钟词元分别减少 27.04% 和 33.05%。</p>
<p class="small">时间列均为毫秒。“超 500”按发出至可见大于 500 毫秒计，在途至终局的也纳入。首界分母只含实际送达。轮换次序、预热消耗、各权重及具体批次见两组 batches 与 timing_seed。PW1 中止的一次尝试独列于下页。</p>
{cols(('间隔怎样形成','回复可能在数毫秒内就绪，仍要等待下一次 500 毫秒决策。AI 计时含观察、轮询、门控、微控和发送，包含系统抢占。'),('性能目标如何判','每一方法对所有决策计时取 P99，含首帧，目标小于 0.5 毫秒。本表 '+str(8-len(over))+' / 8 组达到目标。单个批次和最大值要另看。'))}
<div class="note"><p>两轮真实完成了 {n(counts['activated'])} 份提议的首次执行，E2 为 {n(counts['E2'])}。整机 GPU 读数含其他应用。路径变化会改变后续请求，不可把两轮不同开局的胜率差归因于单一硬件因素。</p></div>
''','记录 79、82、89、91　·　PW1、PW2 / derived / timing.csv 与 batches.csv')

def incident():
    pairs=[find('PW1r','pairs',scope='paired',kind=k) for k in ['Fusion','Route65','Student','One']]
    rows=[[r['kind'],n(r['n']),n(r['old_wins']),n(r['wins']),n(r['gain']),n(r['loss']),n(r['same'])] for r in pairs]
    h=load(D/'FG_live/derived/receipt.json')
    page('PW1r、FG　/　故障与复测','从超时到恢复　·　三个独立观察','总胜数相同，过程也相同吗',
      'PW1 第 95 批的一次请求超过外层 65 秒时限。该批的两局与第三局片段单列，确认 79 次局内生成，12,983 词元，另有一次用量未知。没有删去拥挤时段。',f'''
<h2>核对重启，再复测同一批对手</h2>
<p>保留前 94 批。原配置重启后，64 份旧输入、320 个分值与原始记录一致。按原顺序补齐第 95、96 批。另取首次出现持续高负载后的十个完整区组，保持开局、权重、对手和顺序，独立计时再跑 160 局。两次都处于高负载。</p>
{tab('PW1r 配对|局数|首次胜|再测胜|新增胜|失去胜|轨迹一致',rows,[1])}
<p class="small">同轨按逐局状态摘要计算。Route65 两次都赢了 36 局，其中 2 局新胜、2 局失胜。重新计时会改变接收边界。每轮内部按该轮送达时刻回放，四张离散表均相同。</p>
<p>Route65 首轮在 227 次送达中有 80 次赶上首界，复测降至 68 次。首轮 14 次付费请求及时赶到，复测没有一次。原版五问路径一贯占用更长时间，纯本地学生的 40 局则全部复现相同轨迹。</p>
<h2>整组最多等 350 毫秒，之后用学生</h2>
{cols(('受控故障 · FG','本地测试端注入服务不可用和延迟。36 局含 12 局纯本地。122 次受影响提议中 116 次赶上首界，6 次先到终局。相对学生的 24 对均同轨。没有模型生成。'),('低显存实测 · FGL','同一模型卸载 4 GiB。8 对后按方案停止，完整五问中位 25.95 秒，保护路径为 351 毫秒。8 次回退碰巧都与完整首选相同，8 次上游用量未知。'))}
<div class="warn"><p><b>扩大到 64 份，出现首选损失。</b> 恢复原配置，在实际高负载下重问 64 份应付费输入，全部截止。历史完整首选只保留 {n(h['equal'])} 份。确认 {n(h['confirmed'])} 次生成、{n(h['known_tokens'])} 词元，{n(h['unobserved'])} 次用量未知。下一步需要独立收齐每个已经发出的上游请求。</p></div>
''','记录 88b、88g、88h、89、89b、89c　·　PW1r / derived / pairs.csv 与 FG_live / derived / receipt.json')

def joint_page():
    start='Watch-v9e';end='Shield-Route65'
    records0=[]
    for name in [g+'-'+m for g in ('Watch','Shield') for m in ('v9e','Fusion','Route65','State')]:
        x,y=[find('Q','groups',profile=profile,label=name) for profile in MAPS]
        records0.append([name,n(x['wins']),pct(x['soft_fraction']),pct(x['step_coverage']),f(x['tokens_min'],0),
                         n(y['wins']),pct(y['soft_fraction']),pct(y['step_coverage'])])
    rows=[]
    for profile,desc in [(MAIN,'主图'),(THIN,'压力图')]:
        result=find('Q','pairs',profile=profile,label=end,ref=start)
        savings=find('Q','savings',profile=profile,label=end,ref=start)
        path=find('Q','chain',profile=profile,metric='win')
        rows.append([desc,*[point(path[x]) for x in ('gate','selector','routing','total')],
                      ' 至 '.join(point(result['win_'+x]) for x in ('lo','hi')),pct(savings['tokens_min_saving'])])
    primary=find('Q','pairs',profile=MAIN,label=end,ref=start)
    control=find('Q','pairs',profile=MAIN,label=end,ref='Shield-State')
    main_link=find('Q','interaction',profile=MAIN,method='Fusion',metric='win')
    page('Q　/　联合试验','2 种门控 × 4 种选择　·　另取 32 个开发开局','三个改动合起来怎样',
      '同一开局依次走过各组合，每种方法在每张图各 1,152 局。主图和压力图使用相同编号，分开分析。受控交付按模拟时刻执行。',f'''
<h2>每张图上分别只换一个因素</h2>
{tab('门控与选择|主图胜|软拒率|执行覆盖|词元 / 分|压力图胜|软拒率|执行覆盖',records0,[0,6],'tight')}
<p class="small">词元按主图每模拟分钟核算。State 直接用公开状态选姿态。各组合均以收到、首次执行和持续使用为三个不同环节。差值取未舍入数据。</p>
<h2>从 Watch 与 v9e 到 Shield 与 Route65</h2>
{tab('地图|改门控|改选择|改路由|合计|合计的 95% 区间|词元降幅',rows,[0],'tight')}
<p class="small">胜率变化单位为百分点。三段之和等于首尾差。词元降幅相对于起点，按各组总时长分别计算。</p>
{cols(('顺序会影响解释','主图使用 Fusion 后，换门控的胜率差相比 v9e 又变了 '+point(main_link['interaction'])+' 点。三段只对应上表这条路径，其他组合需要单算。'),('同样要看零调用','主图首尾比较新增 '+n(primary['gain'])+' 胜、失去 '+n(primary['loss'])+' 胜。若固定 Shield，Route65 与 State 的胜率差为 '+point(control['win_delta'])+' 点。'))}
<div class="warn"><p>第 60 批缺少完成标记，单独封存后原位重跑。重启前后 574 份交互除用时外相同。原有四表与重跑相符，只计完成的 96 局。两次侧车合计耗时分别为 327.37 秒与 100.78 秒，反映了实际时段差异。</p></div>
''','记录 86、89d–89g、90　·　Q / derived / groups、chain、pairs、interaction、savings')

def repeat_page():
    phase='PW2r'
    old=[];arrivals=[];heads=[];costs=[]
    for key in ('Fusion','Route65','Route58','State'):
        a,b=[
            next(z for z in read(phase,'rounds') if z['kind']==key and z['phase']==k) for k in ('PW2','PW2r')]
        old.append([key,n(a['wins'])+' → '+n(b['wins']),n(b['first'])+' / '+n(b['delivered']),n(b['ended']),
              f(b['p50'],1),f(b['p99'],1),f(b['ai99'],3),f(b['tokens_min'],0)])
        h=find(phase,'path_summary',kind=key)
        heads.append([key,*[n(h[fld]) for fld in ('common','delivery_change','changed_action','no_action','same','gain','loss')]])
        if key.startswith('Route'):
            s=next(x for x in read(phase,'savings') if x['phase']==phase and x['label']==key)
            costs.append(key+' 省 '+pct(s['tokens_min_saving']))
    def count(rows,k):return sum(int(r[k]) for r in rows)
    for k,label in [('PW2','首轮'),('PW2r','复测')]:
        group=[r for r in read(phase,'routes') if r['phase']==k and int(r['invocations'])]
        arrivals.append([label,*[n(count(group,c)) for c in ('sent','delivered','first','second','third','later','ended')]])
    common=read(phase,'common_summary')
    page('PW2r　/　同开局复测','配对时序　·　与上次的 384 局一一对齐','同一个答案，换个时刻收到',
      '按完全相同的顺序再跑一次。两轮都不加人为延迟。以下先比较所有发出的五问，再看各方法的全量结果，最后追到第一处交付差异。',f'''
<h2>完整五问走到了哪个边界</h2>
{tab('五问|发出|送达|首界|第二界|第三界|更晚|终局未达',arrivals,[1],'tight')}
<h2>各组复测，含本地分支</h2>
{tab('各 96 局|两轮胜局|首界 / 送达|未达|往返 P50|往返 P99|AI P99|词元 / 分',old,[1],'tight')}
<p class="small">耗时单位为毫秒，胜局箭头左为首轮、右为复测。相对本轮 Fusion，每模拟分钟{'，'.join(costs)}。本轮开局与首轮相同，不能增加独立样本数。</p>
<h2>交付变化有没有传到动作与结果</h2>
{tab('方法|共同请求|送达变|动作变|送达变动作同|世界同轨|增胜|失胜',heads,[],'tight')}
<p>对齐到首次交付或选择差异为止，共 {n(count(common,'n'))} 份请求可核对。输入变化 {n(count(common,'input_changed'))} 份，五问分值变化 {n(count(common,'scores_changed'))} 份，首选变化 {n(count(common,'selection_changed'))} 份。分歧后两条轨迹分别核算，避免把相同的请求序号误当成相同的输入。</p>
<div class="warn"><p>真实运行的两段时间没有随机分配负载。这里只能报告设备、时间和行为共同变化的情况。受控延迟试验和下一页的主动等待试验分别回答其他问题。</p></div>
''','记录 89e、91、91c　·　PW2r 的 rounds、routes、paired_paths、common 与 savings')

def wait_page():
    probes=[]
    for k in ('Route65','Fast','Patient'):
        v=find('H1','groups',warm=0,kind=k)
        probes.append([k,*[n(v[x]) for x in ('full','equal_full')],f(v['p50']),f(v['settled_p50']),
                       n(v['known_tokens']),n(v['backend_tokens'])])
    rounds=[]
    for k in ('Route65','Patient','Fast','Pause','Student'):
        v=find('H2','timing',kind=k)
        rounds.append([k,n(v['wins']),n(v['first_boundary'])+' / '+n(v['delivered']),*[
           n(v[x]) for x in ('deadline','skips','backend_calls','backend_tokens')],f(v['rpc99'],1),f(v['ai99'],3)])
    page('H　/　限时与恢复','H1、H2　·　固定请求与 120 局墙钟实测','回退之后，后台还花了多少',
      '每个候选都交给本机模型。代理在收到每一问后至少等 220 毫秒，五问合计至少 1.1 秒。Fast 限整组 350 毫秒，Patient 限 1,400 毫秒，截止时都用本地学生。',f'''
<h2>固定 64 份付费输入，轮换复问</h2>
{tab('策略|完成五问|首选相同|返回 P50|结清 P50|可见词元|后台词元',probes,[1],'tight')}
<p>完整路径和 Patient 的首选均复现 64 次。Fast 等待第二问时全部截止，15 份首选改变，另有 10,611 个词元未写回客户端。实省 59.56%，只看已返回分项会误算成 79.66%。</p>
<p class="small">时间单位为毫秒。64 个未写回的分项中，9 个在客户端回退前已到代理，55 个在其后才到。代理全部收齐才结束该次记录。这个比例不能回填之前未设代理的试验。</p>
<h2>每种 24 局，全部按原交付时刻再回放</h2>
{tab('策略|胜|首界 / 送达|截止|跳过|生成|后台词元|往返 P99|AI P99',rounds,[3],'tight')}
<p>Pause 与 Fast 有同一个截止时限。超时后仅在当局暂停接下来的两次付费请求。74 份跳过的请求逐一对上了 24,584 个省下的词元。两组模拟时长相同，每分钟用量下降 59.33%。</p>
{cols(('持续拥挤时','两种短时限策略和纯本地学生的四张行为表完全一致。只有学生从开始就没有调用模型。'),('多等一个时段','Patient 与 Route65 的四表及 610 个上游回复相同。各完成 122 份教师选择，其中 15 份赶不上终局。'))}
<p class="small">这些数据只涉及两个新开局。主动控制了最短响应时间。多一胜不能推出胜率改善，也无法从持续拥挤推断服务恢复时的行为。</p>
''','记录 91b、91d、91e　·　H1、H1_settle、H2、H2_pairs')

def state_page():
    rows=[]
    for k,display in [('Fusion','Fusion'),('StateLikeFusion','同配置状态'),('State','State'),('Route65','Route65')]:
        r=find('Z','groups',label=k);a=find('Z','cpu',label=k,lag='all')
        rows.append([display,n(r['wins']),n(r['draws']),pct(int(r['wins'])/int(r['games'])),pct(r['step_coverage']),
                     n(r['E1']),f(r['tokens_min'],0),f(a['p99_ms'],3)])
    scores=[
        fx('融合 − 同配置状态',find('Z','pairs',label='Fusion',ref='StateLikeFusion')),
        fx('路由 − State',find('Z','pairs',label='Route65',ref='State')),
        fx('融合 − State',find('Z','pairs',label='Fusion',ref='State')),
        fx('路由 − 融合',find('Z','pairs',label='Route65',ref='Fusion'))]
    page('Z　/　增量价值','开发复验　·　64 个新开局，另跑 9,216 局','在纯状态之上，五个分值有多大用处',
      '看过 Q 后，原样锁定四个方法，换开局复验。去掉五项评分的同配置状态组沿用 Fusion 的训练样本和正则设置。State 的系数与该组相同，额外给规则推荐的姿态加 0.02 分。',f'''
{tab('每组 2,304 局|胜|平|胜率|执行覆盖|E1|词元 / 分|AI P99',rows,[2],'tight')}
<p class="small">固定主图和 Shield。两种纯状态方法的模型调用都是零，仍有计算时间。AI P99 单位为毫秒。四组 E2 与持续失效均为零。</p>
<h2>两项预定的胜率比较，以及两项描述对照</h2>
{forest(scores,-5,3,[-5,-3,-1,0,1,3])}
<p>加入五项评分后，113 对增胜、105 对失胜。净增 8 胜，场景胜率检验调整后 p = 1。Route65 比 State 少赢 46 局。其均差重抽区间低于零，符号秩检验调整后 p = 0.318。两项都未满足方案中区间与检验须同时通过的条件，不能证明等价。</p>
<h2>为何多赢的一组，终局平均分反而低</h2>
<p>Route65 的终局优势均值比 State 高 6.35 分 [3.10, 9.56]，调整后 p = 0.0023。分解后，控制分高 9.09 分，双方余血差反而低 2.74 分。全部对局都以一方或双方全灭结束，控制分只抬高均分，没有直接决定胜负。</p>
<div class="note"><p>在这批数据上，Route65 相对 Fusion 每模拟分钟省 32.27% 词元，净少胜 10 局。若只要求胜率和低开销，State 应作为优先对照。主图与其他图的差异仍需保留。</p></div>
''','记录 90b–90e　·　Z / derived / pairs、tests、evaluation、savings　·　direct / outcomes')

def recovery_page():
    s=load(D/'H3/derived/summary.json')
    impact=find('HRh','impact',phase='H3',scope='window',gate='Shield')
    a=s['window'];b=s['pairs'];m=s['measurements'];episodes=s['episodes']
    stages=[]
    for stage,k in [('第一次',2),('第二次',3),('第三次',4)]:
        q=find('H3','missed',ordinal=k)
        stages.append([stage,*[n(q[x]) for x in ('n','fast_full','pause_full','missed','changed_miss','different')]])
    stages.append(['再往后',*[n(sum(int(q[x]) for q in read('H3','missed') if int(q['ordinal'])>4))
                for x in ('n','fast_full','pause_full','missed','changed_miss','different')]])
    totals=[]
    for k in ('Fast','Pause'):
        q=find('H3','groups',kind=k)
        totals.append([k,*[n(q[x]) for x in ('full','cut','skip','calls','hidden','backend')],f(q['p99'])])
    page('H3　/　限时与恢复','同输入复测　·　864 段开发历史','只慢一次，还要暂停两次吗',
      '每段历史首次需要完整教师时，让每问至少等 220 毫秒。此后取消额外等待，交替实测立即重试与暂停。两边使用相同的 350 毫秒时限。',f'''
{stats(('暂停节省的后台词元',pct(b['saving']),f"共省 {n(b['fast_tokens']-b['pause_tokens'])} 个"),
       ('前两次机会可完成',pct(a['fast_full']/a['n']),f"立即重试 {n(a['fast_full'])} / {n(a['n'])}"),
       ('完成而被跳过时首选变了',pct(a['changed_miss']/a['missed']),f"前两次 {n(a['changed_miss'])} / {n(a['missed'])}"))}
<h2>撤去额外等待后，按原应询问教师的顺序比较</h2>
{tab('机会|输入数|立即完成|暂停组完成|跳过且对照完成|其中首选变|两组首选变',stages,[0,1],'tight')}
<p>第三次机会，两组都重新发问 575 次，各完成 567 份。其中只有 559 份是双方同时完成的相同输入。按整段历史看，Fast 有 {n(episodes['fast_restored'])} 段恢复完整五问，Pause 有 {n(episodes['pause_restored'])} 段。289 段在第三次机会到来前已经结束。</p>
<h2>每组保留全部 5,140 份输入，含 1,595 份天然本地选择</h2>
{tab('方法|完整|截止|跳过|生成|未回写词元|后台词元|P99 毫秒',totals,[],'tight')}
<p>相对历史 Fusion，立即重试的首选一致率为 96.07%，暂停后降到 86.34%。两组共 {n(m['calls'])} 次真实生成，已返回的模型分值均能复现。两条路径共出现 {n(b['different'])} 次首选分歧。</p>
<p><b>这些变化能传到动作吗？</b> 前两次机会中 {n(impact['eligible'])} 个可比时点经 Shield 单次门控，{n(impact['action_changed'])} 处首动作不同。暂停相对立即重试的局部分支增胜 {n(impact['gain'])} 次、失胜 {n(impact['loss'])} 次。同一局可以多次干预。</p>
<div class="warn"><p>若重视及时恢复，应保留重试。若只求节约，可比较纯本地方案。分支在短窗后都改用即时规则，不能直接预测整局策略胜率。</p></div>
''','记录 91f、91g、92b　·　H3 / derived / missed、groups、pairs、episodes　·　HRh / derived / impact')

def closing():
    ledger=load(D/'overview/summary.json')
    supplement=load(D/'R3/derived/summary.json')
    extra=int(read('HRh','coverage')[0]['branches'])
    z=ledger['controlled'];w=ledger['wall_and_remeasurements']
    rows=list(records(D/'overview','cohorts'));roll=[]
    seen=set()
    for names in ('M1b M2','N0 N1b','N2 NX N3','P1b P1c','P2 P2s PX','Q Z','PW0 PW1 PW2','PW1r PW2r'):
        group=[r for r in rows if r['stage'] in names.split()]
        need(len(group)==len(names.split()) and not seen.intersection(names.split()),'unique stage')
        seen.update(names.split())
        roll.append([names.replace(' ',' · '),*[n(sum(int(r[x]) for r in group)) for x in ('games','model_games','requests','generations','tokens')]])
    need(len(rows)==len(seen),'all cohorts')
    page('核算　/　样本','去重与核验　·　14 项受控试验与 5 项实机测量','哪些数字可以相加',
      '按实际运行的对局计数。两种策略在同一开局各跑一次，计两局，但只贡献一个开局。一次回放也会走到终局，只记作核对。',f'''
{stats(('受控时钟',n(z['games'])+' 局',n(z['executed'])+' 份提议被实际使用'),
       ('真实时钟与同局复测',n(w['games'])+' 局','其中 544 局属于同开局复测'),
       ('另计的干预分支',n(ledger['interventions']+extra),f"含追加的 {n(extra)} 条 HRh 分支"))}
<h2>逐组汇总，模型局指局内实际发过生成请求</h2>
{tab('组别|对局|模型局|提议|真实生成|词元',roll,[],'tight')}
<p>受控组共 {n(z['requests'])} 份提议，{n(z['generations'])} 次生成，{n(z['tokens'])} 个词元。P2s 沿用 P2 的两组对照，只新增 2,304 局。两类时钟的正式游戏均未发现首用 E2 或持续最低条件失效。该结果受模拟前提和观测范围限制。</p>
<h2>不放入上表的计算</h2>
<p>并发实战 R3 另有 {n(supplement['games'])} 局、{n(supplement['calls'])} 次生成、{n(supplement['tokens'])} 个词元。干预分支共 {n(ledger['interventions'])} 条加 {n(extra)} 条 HRh，每条另有重放。主动延迟 H2 的 120 局单列，后台实际生成含超时后回报。</p>
<p>即时参照另有 {n(ledger['instant'])} 局。门控脚本试验为 11,520 和 21,504 局。固定输入复问、故障注入、端点、预热与中断副本均另计。用量按已知的实际计算登记，不能换算为整机能耗。</p>
<p class="small">在五批关键实验的 71,424 份起点中，256 个开局编号对应 256 套不同站位。它们共享同一生成过程。回放、相关分支、同一套站位的不同对手和权重均不作为独立开局。</p>
''','记录 90d、90e、93　·　overview / cohorts、interventions　·　scope / boundaries　·　layouts / positions')
    page('判断　/　适用范围','研究结论　·　工程验收与论文推断','按使用目标选择方法',
      '在同一仿真、固定权重和实验负载内，可以决定下一轮先用哪种控制器。换地图、换模型或换硬件时，仍需重新测量。',f'''
<h2>三项判断各有独立的参照物</h2>
{tab('问题|原先要求的关键条件|看到的结果',[
'减少错拒|两图软拒相对降幅至少 20%<br>覆盖至少多 1 点，回退减少|主图软拒降 45.05%，覆盖多 9.19 点<br>压力图降 87.66%，覆盖多 17.06 点',
'改善选择|高于原五问，区间下限大于 0<br>校正后场景胜率 p 低于 0.05|差值 +6.68 点，区间下限 +4.64 点<br>校正后 p 约为 7.82 × 10⁻⁸',
'降低成本|两项节省区间下限至少 30%<br>胜率差下限高于 −2 点|词元下限 31.56%，耗时下限 31.59%<br>胜率差下限 −0.22 点'],[],'tight').replace('&lt;br&gt;','<br>')}
<p class="small">“点”表示百分点。完整判据另含时延分层、覆盖、前提失效与类别限制。统计单位为开局，重抽 10,000 次保留组内全部匹配关系。区间取 2.5% 与 97.5% 分位。多项检验按预先划分的比较组分别实施 Holm 校正。</p>
<h2>三个可操作的选择</h2>
<p><b>保留高层模型行为。</b> 在主图优先用 Shield 与 Route65。它保留了绝大多数教师首选，同时减少运行时计算。追求更低预算可另看 Route58，不能把两个阈值都写成事先指定的主方案。</p>
<p><b>只看胜负和运行成本。</b> 保留 State 与固定推进的对照。State 不需要在线生成，在 Q 主图比同门控 Route65 多赢 50 局。它的开发数据仍来自前期模型实验。离线训练、标注和部署费用要分开讨论。</p>
<p><b>必须及时响应。</b> 将主线程耗时、五问延迟、首个可用决策边界和实际执行分别记录。持续慢响应下可先用本地学生。短时变慢后固定暂停会错过可用回答。</p>
<div class="warn"><p>正式测试区尚未启用。监督校准的收益无法单独归于语言模型。联合方案在主图的胜率差仍跨零。原图的方向相反，不能据此宣称跨图通用。</p></div>
''','判断规则见记录 52、68、77、79、81、90b　·　对照与反例见记录 60、71、73、84、90、90c、91g')
    page('复现　/　索引','本机离线档案　·　从汇总追到单次指令','从一份原始请求复查结论',
      '阅读包可离线查看图表。源数据包可以独立复算，Windows 包还可用原播放器回放。三个包均不含 Qwen 权重，核查既有证据无需启动推理服务。',f'''
<h2>先定位一次决定</h2>
<p>打开 output/NPC-Phase3.html。先看三个主结果，再选一局查看请求号、快照、实收、执行和计费。门控页可追到首步微策略动作，决策页能查看同一时刻的六种干预。稳健性页可去掉一种对手或种子，联合页逐格换方法。交付页比较两轮计时，并发页查看四种配置的等待与动作。</p>
<h2>从归档重算</h2>
{tab('用途|在项目根目录运行的命令',[
'核对文件|python -X utf8 third/integrity3.py',
'重算全部|python -X utf8 -u third/reconstruct3.py',
'另一套统计实现|python -X utf8 third/direct3.py tmp/raw-check',
'抽取播放器回放|python -X utf8 third/playback3.py tmp/mix --clock',
'全部受控回放|python -X utf8 third/archive_play.py tmp/full'],[],'tight')}
<p class="small">解压到较短且可写的路径。复算使用 Python 3.10 和 study/requirements-offline.txt 中三个依赖。最后两项需要 Windows 包及新的输出路径。全量回放耗时较长，使用已存回答和相同交付时点。实时时钟重放不用于重新估计模型延迟。</p>
<h2>逐级找到原始证据</h2>
<p><b>记录。</b> third/README.md 串起第 51 节以来的设计、筛选、中断与修复。proof3 下的阶段目录用 schedule.json 定位批次，用 plan.json 确认模型、执行器与参数。</p>
<p><b>单局。</b> 在批次原件中按 episode 和请求编号连接 rpc、calls、steps、states 与 games。检查原问答分值、终局未交付、接收和真正执行。大表按 gzip 压缩，脚本可直接读取。</p>
<p><b>复查。</b> derived 下的 groups 与 pairs 可还原每项差值。direct 从原件重算 29,952 局，复核 66 个效应和 24 项检验。archive_play 保存全部受控对局再次回放后四表一致的凭证。</p>
''','归档说明见 third/README.md　·　内容校验见 proof3/manifest.sha256　·　版本见 archive-version.txt')

def endpoint_page():
    groups=read('R2','groups');runs=[];checks=[]
    friendly={'A-serial':'A 依次发送','A-concurrent':'A 并发','B-serial':'B 依次发送','B-concurrent':'B 并发'}
    for method in friendly:
        cfg,mode=method.split('-')
        r=find('R2','groups',server=cfg,mode=mode)
        runs.append([friendly[method],f(r['ms50']),f(r['ms95']),f(r['ms99']),n(r['late']),n(r['tokens'])])
        checks.append([friendly[method],n(r['changed_votes']),n(r['changed_scores']),n(r['changed_raw']),n(r['changed_fusion']),n(r['changed_usage'])])
    measured=list(records(D/'endpoint_checks','wait'))
    comp,=[q for q in measured if q['ref']=='A-serial' and q['label']=='B-concurrent']
    changed=sum(int(r[k]) for r in groups for k in ['changed_votes','changed_logpairs','changed_scores','changed_usage','changed_raw','changed_fusion'])
    repeats=[q for q in read('R2','decisions') if q['scope']=='repeat']
    diff=sum(int(r['changed_scores']) for r in repeats)
    label='存在逐项差异，沿用原实验装置。' if changed else '这批观测逐项相同，换硬件后仍须复核。'
    ac,=[q for q in measured if q['ref']=='A-serial' and q['label']=='A-concurrent']
    warm_late=sum(int(r['late']) for r in read('R2','warm'))
    impact=find('HRh','impact',phase='R2',scope='forward',gate='Shield',method='Fusion')
    page('R2　/　端点基准','同题面配对　·　实测 34,560 次生成，预热另计','把五问一起发，能省多少等待',
      '每局取一份输入，共 864 份。原配置 A 限 1 条并行序列、每批 512 词元。配置 B 将两个上限一起改为 5 和 1,024。两者都禁用前缀缓存。',f'''
<h2>每格 1,728 份五问，客户端计到五份都已解码</h2>
{tab('服务与客户端|P50 毫秒|P95|P99|超过 500 毫秒|实耗词元',runs,[0,3],'tight')}
<p>从 A 依次发送换到 B 并发，累计等待降幅为 {pct(comp['saving'])}，按 24 个开局整簇重抽的 95% 区间为 [{pct(comp['saving_lo'])}, {pct(comp['saving_hi'])}]。同一输入下耗时差的中位数为 {f(comp['median_delta_ms'])} 毫秒，{n(comp['faster'])} 次更快。</p>
<p class="small">四个独立启动的服务依次为 A、B、B、A。前两段正序，后两段倒序，每份输入交替先发方式。并发指五个连接同时提交。测量不含 Unity 和 Go 侧车，也不能据此确定引擎内部的合批方式。</p>
<h2>与原始开发回答逐项比较</h2>
{tab('相异次数|Y/N|分值|原首选|融合首选|用量',checks,[],'tight')}
<p class="small">Y/N、分值与用量各以每行 8,640 问为分母。分值取两项对数概率差，首选以 1,728 份为分母。各配置内正反两轮同法重问，合计 {n(diff)} 问分值不同。</p>
<p>只改 A 的发问方式，逐问结果相同，累计等待缩短 {pct(ac['saving'])}。四次服务启动的预热共 {n(warm_late)} 份超过 500 毫秒。B 并发的六次融合首选变化对应三个题面，放回同一历史后有 {n(impact['action_changed'])} 处首动作变化，均未换胜。</p>
<div class="warn"><p>{label}四种配置都花了相同词元。不能把等待降幅与 P2 的词元降幅相乘。下一页在实战里核对首界交付。</p></div>
''','记录 87b、92、92b　·　R2 / derived / groups、decisions　·　HRh / derived / impact')

def service_pages():
    s=load(D/'R3/derived/summary.json')
    kinds=['AS','AC','BS','BC']
    def paid(k):return find('R3','routes',kind=k,category='Full')
    def diff(metric,k='BC',ref='BS'):return find('R3','effects',label=k,ref=ref,field=metric)
    def signed(v,scale=1):
        return (f'{float(v)*scale:+.2f}' if float(v) else '0.00').replace('-','−')
    def effect(q,m=1):
        return signed(q['difference'],m)+' ['+signed(q['low'],m)+', '+signed(q['high'],m)+']'
    main,first=diff('p50'),diff('first')
    rows=[];performance=[]
    for k in kinds:
        q=paid(k);t=find('R3','timing',mode='original',kind=k)
        rows.append([k,n(q['n']),*[f(q[r]) for r in ('p50','p95','p99','maximum')],n(q['over500']),n(q['first'])+' / '+n(q['n']),pct(q['first_per_issued'])])
        performance.append([k,n(t['issued']),n(t['invocations']),n(t['tokens']),f(t['tokens_per_minute'],0),
                            f(t['ai99'],3),f(t['frame99']),n(t['wins'])+' / 96'])
    page('R3　/　并发实战','原生时钟　·　384 局实测和 384 局逐条回放','等得更短，能赶上更早的决策吗',
      '主图 8 个新开发开局，每个开局使用 3 份权重、4 种对手。固定 Shield 和 Route65。A 为原容量，B 为扩容，S 逐问等待，C 同时发五问。主比较为 BC 减 BS。',f'''
{stats(('付费请求中位等待差',signed(main['difference'])+' ms',f"{main['below']} 个开局中位值下降"),
       ('付费首界比例差',signed(first['difference'],100)+' 点',f"{first['above']} 个开局比例提高"),
       ('付费五问次数',n(s['full']),f"另有 {n(s['requests']-s['full'])} 次本地选择"))}
<h2>等待从客户端发出计至答复可用，单位为毫秒</h2>
{tab('配置|付费|P50|P95|P99|最慢|超 500|首界 / 发出|比例',rows,[2,3],'tight')}
<p>以开局整簇配对重抽 10,000 次，付费中位等待差为 {effect(main)} 毫秒。首界交付比例差为 {effect(first,100)} 个百分点。这里对两边的等待分别取中位数，再相减。</p>
<p class="small">首界指发出后第一个半秒决策点。分母包括终局未送达。A、B、B、A 依次独立启动，各段串行和并发先后各半。区间仅描述 8 个开局，不能控制机器自然负载。</p>
<h2>按各组实际轨迹，含本地选择，预热单列</h2>
{tab('配置|发出|生成|词元|词元 / 分|AI P99|帧 P99|胜局',performance,[2,3],'tight')}
<p class="small">时长单位为毫秒。词元除以实际模拟分钟。每个付费请求均产生 5 次生成。共 {n(s['calls'])} 次、{n(s['tokens'])} 个词元，另有预热 {n(s['warm_calls'])} 次、{n(s['warm_tokens'])} 个词元。</p>
<div class="warn"><p>中位等待缩短 44.23%，首界交付率只多 0.18 个百分点，区间跨零。每组有 31 个五问发在终局前最后一步，回得再快也没有下一次决策机会。</p></div>
''','记录 92c 至 92e　·　R3 / derived / services、effects、routes、timing、by_scene、summary')
    pairs=['BC-BS','BC-AS','AC-AS','BS-AS']
    changes=[];traffic=[]
    for pair in pairs:
        k,ref=pair.split('-')
        path=find('R3','path_summary',kind=pair)
        com=find('R3','common_summary',kind=pair)
        require_equal(com['requests'],path['common'],'paired counts')
        changes.append([f"{ref} → {k}",n(path['common']),n(com['paid']),n(com['scores_changed']),n(com['selection_changed']),
                        n(path['delivery_change']),n(path['changed_action']),n(path['same']),path['gain']+' / '+path['loss']])
    for k in kinds:
        q=paid(k);t=find('R3','routes',kind=k,category='Local')
        traffic.append([k,n(q['delivered']),n(q['ended']),pct(q['first_per_delivered']),n(q['rejected']),n(q['executed']),
                        n(t['first'])+' / '+n(t['n']),n(t['executed'])])
    obs=find('R3','common_summary',kind=pairs[0])
    motion=find('R3','path_summary',kind=pairs[0])
    page('R3　/　动作核对','同一批实战　·　每次只对齐有共同前史的请求','六对动作改变，一对提前收到指令',
      '首选或交付时刻首次不同时，计入该请求后停止配对。两边独立跑到终局。',f'''
<h2>相同开局的四种比较，每行 96 对</h2>
{tab('对照 → 新|共同|付费|逐问变|首选变|交付变|动作变|同轨|增 / 失胜',changes,[0],'tight')}
<p class="small">前四个数值按请求统计，后四个按对局统计。逐问变指去掉用时后至少一问记录不同。同轨指世界状态轨迹一致。四行复用相同对局，不能相加。</p>
<p>服务 B 的 {n(obs['paid'])} 个共同五问中有 {n(obs['selection_changed'])} 个改变首选，交付时刻相同。另有 {n(motion['delivery_change'])} 个两边都选推进，等待从 517.56 降至 317.01 毫秒，早半秒生效。合计 {n(motion['changed_action'])} 对改变动作。</p>
<h2>每组独立记账，保留终局前没能到达的答复</h2>
{tab('配置|五问送达|未达|首界 / 已达|拒绝|执行|本地首界 / 发出|本地执行',traffic,[2,3],'tight')}
<p>执行指至少一次支配成员动作。首用失效 {n(s['E2'])} 次，持续失效 {n(s['continued_bad'])} 次。未达的 124 份共耗 101,689 个词元。终局时刻只能事后确定，不能预先扣除。</p>
{cols(('从原服务直接改到 B 并发',f"BC 减 AS，等待差 {effect(diff('p50','BC','AS'))} 毫秒，首界差 {effect(diff('first','BC','AS'),100)} 点。"),('只改原服务上的客户端',f"AC 减 AS，等待差 {effect(diff('p50','AC','AS'))} 毫秒，首界差 {effect(diff('first','AC','AS'),100)} 点。"))}
<div class="warn"><p>四组均为 80 胜、14 负、2 平，不能证明方法等效。复现主实验仍用原装置。</p></div>
''','记录 92e　·　R3 / derived / common、paths、routes、effects　·　fan_cases / differences、resolution')

def book(destination):
    pages.clear()
    opening();gates();decisions();budget();joint_page();realtime();incident();repeat_page()
    wait_page();recovery_page();endpoint_page();service_pages();state_page();sensitivity_page();closing()
    need(len(pages)==25,'full report')
    emit(destination)

if __name__=='__main__':
    book(STATIC/'book.html')
