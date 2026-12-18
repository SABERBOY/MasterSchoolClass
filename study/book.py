"""Typeset the local Chinese field report from the published data. No network and no plot screenshots."""
from display import rows
from common import *
from html import escape
from functools import lru_cache
import argparse

readback=lru_cache(None)(rows)
def unique(name,**key):
    a=[x for x in readback(name) if all(x[k]==v for k,v in key.items())]
    need(len(a)==1,f"{name} {key}")
    return a[0]
def fmt(x,n=2):return f"{x:,.{n}f}" if x is not None else "—"
def count(x):return fmt(x,0)
def pct(x,n=2):return fmt(100*x,n)+"%" if x is not None else "—"
def pp(x,n=2):return (f"{x*100:+.{n}f}").replace("-","−") if x else ("0.00" if x==0 else "—")
def frac(x,y):return f"{count(x)}/{count(y)}" if y else "—"
def ci(r,k="win"):return f"[{pp(r[k+'_lo'])}, {pp(r[k+'_hi'])}]"
def p(s,cls=""):return f'<p class="{cls}">{s}</p>'
def h(s):return "<h2>"+s+"</h2>"
def note(s,warn=False):return '<div class="note'+(" warn" if warn else "")+'">'+s+"</div>"
def table(head,body,highlight=(),cls="",cap=""):
    buffer=['<figure><table class="'+cls+'"><thead><tr>'+''.join(f"<th>{v}</th>" for v in head)+"</tr></thead><tbody>"]
    for j,row in enumerate(body):
        need(len(row)==len(head),"columns")
        tag=' class="em"' if j in highlight else ""
        buffer.append("<tr"+tag+">"+"".join(f'<td>{x if x is not None else "—"}</td>' for x in row)+"</tr>")
    buffer.append("</tbody></table>"+(f"<figcaption>{cap}</figcaption>" if cap else "")+"</figure>")
    return "".join(buffer)
def steps(*panels):
    return '<div class="steps">'+"".join('<div><b>'+a+"</b><span>"+b+"</span></div>" for a,b in panels)+"</div>"
def nums(*items):
    return '<div class="tiles'+(' four' if len(items)==4 else '')+'">'+"".join('<div><span>'+k+"</span><b>"+v+"</b><small>"+s+"</small></div>" for k,v,s in items)+"</div>"
def workflow(*items):
    return '<div class="work">'+"".join(f"<i>{i}</i><p>{x}</p>" for i,x in enumerate(items,1))+"</div>"
zname=dict(Surround="围合",Push="推进",Flank="侧移",Hold="固守",Retreat="后撤")
mname=dict(B1="B1 手工树",B2="B2 固定推进",B3="B3 原生规则",v9e="五项评分",v3="单次生成",Push="推进",Rule="同调度规则",Flank="侧移",Hold="固守",Surround="围合",Retreat="后撤")
aname=dict(Legacy="旧版",Bound="绑定复查",Receipt="仅接收",Full="加首次复查",Watch="持续复查",A1="仅 TTL",A3="无门控",B4="5 秒轮询",A2="去历史")
mapname=dict(base="原图",p4="六区各 4",thin="双区各 1",p16d90="新图")
colors=["#306bbb","#b65c23","#057e70","#7753ad","#ad3852"]
def distributions(arr):
    panels=['<figure><div class="legend">'+''.join(f'<span><i style="background:{c}"></i>{zname[tag]} {tag}</span>' for tag,c in zip(POSTURES,colors))+'</div>']
    for name,r,base in arr:
        c=[r[base+z] for z in POSTURES];n=sum(c)
        bars="".join(f'<i style="background:{color};width:{100*k/n:.5f}%"></i>' for color,k in zip(colors,c))
        panels.append(f'<div class="dist"><span>{name}</span><div class="rail">{bars}</div><b>{pct(max(c)/n,1)}</b></div>')
    return "".join(panels)+'<figcaption>各色长度为该标签份额，右列给出每行最高标签占比。每张实际执行的请求只计一次。</figcaption></figure>'
def page(name,tag,lead,source,*bits,cls=""):
    pages.append((name,tag,lead,source,"".join(bits),cls))
pages=[]

def early():
    before=unique("C/confirmation/derived/methods",profile="base",method="B3")
    after=unique("C/confirmation/derived/methods",profile="p16d90",method="B3")
    loop="Loop/derived/profile_method_arm"
    old=unique(loop,method="v3");rank=unique(loop,method="v9e")
    prior=load(E/"A/checks/prior.json")["Qwen-v3"]
    point=[("A","先核对执行权","第 3–5 页","旧档 642 次执行中，40 次失去了原对象，但没有一次失去当前姿态的最低条件。专设交接试验中，首次复查拦住 9 次真正的等待中失效，也保留了 9 次可转用备用区的请求。"),
           ("B","再检查单标签偏好","第 6–7 页",f"原图闭环中，实际执行最多的标签由推进 {pct(old['executed_dominant'],1)} 变为固守 {pct(rank['executed_dominant'],1)}。五项独立评分能改变动作，也增加了推理时间与每局词元。仅换顺序就改变选择的版本全部保留。"),
           ("C","最后检查胜率上限","第 8–9 页",f"减伤从 45% 对称调至 10%，容量和决策逻辑保持。独立验证中，规则组胜率从 {pct(before['rate'])} 降至 {pct(after['rate'])}。五姿态检查仍全部通过，固定推进和侧移仍很强。")]
    bands="".join(f'<div class="entry"><b>{k}</b><div><h3>{title}</h3><small>{pg}</small></div><p>{what}</p></div>' for k,title,pg,what in point)
    page("延迟下的指令、模型选择<br>与规则组胜率","第二阶段　·　研究摘要",
         "五人游戏队伍的异步大模型、行为树与条件 PPO 协同实验","开题报告 §4.2–4.4　·　开发与验证数据　·　2026 年 12 月 18 日",
         '<div class="strip"><b>本轮的判断</b>'+p("按第一次实际调用微策略的时刻判定失效。把原对象丢失、姿态不可执行和结果较差分别记录。保留原图与旧模型，作为解释改动代价的对照。")+"</div>",
         '<div class="outline">'+bands+"</div>",
         h("接下来怎样判断三项修改能否一起使用"),
         p("第 10–15 页核对受控延迟、执行时重新询问、同场景交叉与真实时钟。第 16–19 页检验资源耗尽、人工分档与历史、响应时间和解读边界。第 20 页给出复现办法。"),
         note("本轮为工程预实验。环境筛选使用原生规则胜率和姿态检查，未依据大模型战绩选图。未打开封存测试集，未对正式假设作显著性宣称。",True),cls="cover")
    page("如何复做一场配对实验","方法　·　样本与读数",
        "一次配对固定训练权重、场景、对手和模拟延迟。对照只改变计划中的条件。另一进程复跑用于核对一致性，不增加样本。","方案与分区见 docs/01、18、22、27、29、32、34、36、38、40",
        steps(("① 固定执行器","蓝方五名成员共用一份 PPO。权重 17、43、97 分开运行，同一安全树负责紧急接管。"),
              ("② 冻结观察","记录双方生命、人数、间距和保护区。可选不超过两秒的趋势，不给对手类型或未来切换。"),
              ("③ 交付与执行","10 Hz 模拟，0.5 秒决策。每队至多一个在途请求。固定 0.5、1.5、3 秒三档交付。")),
        h("每一批承担不同任务"),
        table(["批次","主要输入","对局或输入规模","作用"],[
            ["A","脚本与旧档","88,320 局脚本","判定边界、持续失效、交接"],
            ["B","真模型与脚本","3,294 条离线决策，576 局","语义、顺序和动作变化"],
            ["C","原生方法","53,504 局","九格筛查和独立验证"],
            ["D","模型与同调度脚本","3,360 局，含原生对照","整合三项改动及消融"],
            ["E","D 的无门控子集","432 局来源，不增对局数","执行时重新问，重跑分支"],
            ["F","两种方法 × 两图","18,688 局，含脚本与原生","分开模型与地图变化"],
            ["G","真实时钟","24 局真实，24 局等速回放","回包、帧间隔和推理成本"],
            ["H","真实模型，双区各 1 格","2,880 局","压力诊断，单独报告"],
            ["I","执行时相同输入","每局至多一个状态","分档、历史、措辞影响"]],cls="left narrow",
            cap="表内不含热身、边界用例、旧版兼容性复核和额外分支。每一阶段单独分析。统一复现记录使用 Windows x64，Unity 6000.6.4f1，本地 Qwen2.5-7B-Instruct-AWQ。"),
        h("统计口径"),
        p("进攻、回避、平衡和反制四类对手都纳入。先根据终局判断胜、平、负，胜率分母包括平局。原生手工树 B1 不依赖训练权重，每个场景和对手只跑一次。B2、B3 按权重各跑一次，不因有三档延迟重复记数。"),
        p("对配对差值，按场景整块重抽 10,000 次，取第 2.5 和 97.5 百分位。权重与对手组合一起保留。场景只有 2 或 8 个时区间很不稳定，只作方向提示。"),
        note("训练、开发、验证和封存测试场景号互不重叠。开发用于找反例，验证用于筛查或复核。这里的阈值与流程有本地版本记录，未经外部预注册。"))
    contact=unique("Contact/Loop/main",method="v9e")
    page("拿到回包后，谁真的在执行？","A　·　控制权与判据",
        "同一标签可能来自旧请求、新请求、启动规则或回退。要追踪控制权，必须同时看票据编号和是否真的有成员进入 PPO。","A/checks/repro　·　A/checks/prior.csv　·　研究记录 21",
        h("还原一次真实发生的安全树抢占"),
        steps(("12.0 s · 提出","第 5 条推进请求发出。原焦点为 8 号，生命值 28。此时仍由上一条提议控制。"),
              ("12.5 s · 接收","原焦点剩 13 点。第 5 条已通过接收，但五人都由安全树接管，PPO 调用人数为 0。"),
              ("13.0 s · 执行","两人进入 PPO。8 号已离场，红方仍有两人存活。姿态可以指向其他存活对象。")),
        p("这是脚本推进的历史反例。复跑摘要为 7e47c549d8a0a9fc。旧绑定版首次复查拦下该请求，可重选版保留。两条路径都获胜，一局结果无法决定判据是否正确。"),
        h("冻结两个执行端点"),
        table(["读数","在首次真实执行前检查什么","不能推出什么"],[
            ["E1 原绑定","原焦点或原区仍在，旧侧移路径不过界","原对象消失后一定无法行动"],
            ["E2 当前可行","移动类可选存活对象，固守有有效区","该选择一定比回退更有利"],
            ["持续失效","已激活后，继续执行时是否丧失前提","再增加一次新的首次失效"],
            ["漂移与冷却","综合变化量和距上次改姿态的时间","客观失效标签"]],cls="left narrow"),
        p("PPO 接收当前观察与姿态编码，没有收到原对象的绑定编号。无障碍凸地图上的侧移参考点可投影到边界。撤退无需目标。若地图日后增加障碍或强绑定命令，需重新定义并检验路径前提。"),
        nums(("旧模型真实请求",count(prior["issued"]),"单一开发场景，180 局"),
            ("原绑定失效",frac(prior["E1"],prior["executed"]),"39 次焦点，1 次保护区"),
            ("当前姿态失效",frac(prior["E2"],prior["executed"]),"真实执行，4 次曾等待")),
        note("这里的 0 反映旧数据对 E2 暴露很低。在本地图，红方全灭即终局，E2 对固守时保护区是否全部耗尽最敏感。",True),
        h("实际到达保护区是另一项观测"),
        p(f"在 B 的原图新模型中，{contact['n']} 张固守票据里有 {contact['hit']} 张在控制期间的前 2.5 秒内接触保护区，含 {contact['already']} 张起点已有成员在区内。原区消失但可改选的 {contact['retarget']} 张中，{contact['hit_retarget']} 张接触到其他区。其余不能直接标成失效。"))
    hand="AX/derived/same/by_first"
    def handrow(name,profile,arm):
        r=unique(hand,profile=profile,arm=arm,loss="during")
        return [name,r["n"],r["accepted"],r["exec"],r["stale"],r["blocked"]]
    page("保护区在等待中耗尽时怎么办？","A　·　受控反例",
        "先用可预知正确答案的边界用例核对门控，再用游戏原有规则让资源自行耗尽。两个试验各有不同的证据作用。","A/checks/cases　·　AX/derived/handoff、same　·　方案 19、20",
        nums(("边界检查","133 / 133","19 类状态 × 7 个门控"),("交接实验","2 × 2,688 局","两次均完整保留"),("唯一初态","64 个 / 批","跨权重共用同一前史")),
        h("第一次尝试遇到冷却干扰"),
        p("以 1v1 残局开始，蓝方安全树先接手。启动规则改为撤退，虽无人调用 PPO，改姿态冷却已开始。带完整接收检查的首条请求全部因冷却被拒。无门控轨迹有 39 个场景在等待中丢失原区。保留失败，不缩短冷却。"),
        h("第二次让启动姿态相同"),
        p("蓝方生命 18、红方 25。只设一个剩 1 格的保护区，另一条件增加一个备用区。0 秒提出固守，0.5 秒回包，1 秒首次有成员可接手。初态之后不改血量或资源。64 个场景中，46 个到达前已耗尽，9 个等待中耗尽，9 个完整。"),
        table(["等待中丢失原区","场景","接受","实际执行","失效执行","首次拦截"],[
            handrow("无备用 · 仅接收","sameLast","Receipt"),handrow("无备用 · 首查","sameLast","Full"),
            handrow("无备用 · 持续复查","sameLast","Watch"),handrow("有备用 · 首查","sameSpare","Full"),
            handrow("有备用 · 持续复查","sameSpare","Watch")],(1,3),cap="同一场景内的全部权重和门控在首次执行前具有相同的游戏前史。这里按 9 个唯一场景计，不能再乘以 3。"),
        h("如何避免错算"),
        p("先由请求编号确认归属，再检查首个实际微策略回调。已被替换、到终局无人接手、接收拒绝和执行前被拦截，各有自己的结局。失效率只除以确实执行的请求数。"),
        note("从 9 次失效执行降到 0 次时，这个子集的执行分母也变成 0。这里应说“成功阻挡 9 次”，不能写成“失效率降为 0%”。"))
    arm="AX/derived/available/profile_arm"
    cmp="AX/derived/available/paired"
    def exposure(profile):
        m=lambda k:unique(arm,profile=profile,arm=k)
        d=unique(cmp,profile=profile)
        return [mapname[profile],frac(m("A3")["E2"],m("A3")["executed"]),frac(m("A1")["E2"],m("A1")["executed"]),m("Full")["continued_bad"],m("Watch")["withdrawn"],pp(d["fallback_delta"])]
    page("用有效提议测出延迟带来的损失","A　·　大样本脚本和局部分支",
        "把“提出时就不成立”剔出延迟损失的分子，同时保留它在全部执行失败中的份额。随后更换脚本，只允许提出当时可行的指令。","A/derived/profile_arm、by_cause　·　AX/derived/available",
        h("第一批　48,384 局脚本给出的误差来源"),
        p("32 场景、3 权重、4 对手、3 延迟、3 脚本、2 种资源量和 7 种门控交叉。299,894 条请求中有 189,440 次首次执行。压力图无门控的 5,518 次 E2 中，4,774 次提出时就无有效保护区，只有 744 次是在之后才失去条件。"),
        h("第二批　34,560 局仅在有区时提出固守"),
        table(["资源","无门控 E2 / 执行","TTL E2 / 执行","首查后¹","撤回²","回退差³"],[exposure(x) for x in ("base","p4","thin")],cls="narrow",
            cap="每个资源与门控组合各 2,304 局。¹ 仅首查后的持续失效步数。² 持续复查撤回的指令数。³ 持续复查减仅首查，逐局计算回退比例，成对求均值，单位为百分点。"),
        p("持续复查组共 27,404 次首次执行、95,835 次继续执行，均满足 E2。六区各 4 格时，持续复查比只在首次检查多赢 8 局，差 +0.35 个百分点，描述区间 [−0.09, +0.78]。双区各 1 格时差 +3.91，区间 [+2.65, +5.16]，回退时间也更多。"),
        h("第三步　同一前史分两支，比较 2.5 秒内的结果"),
        table(["分支起点","状态数","均值差","中位差","较高 / 相同 / 较低"],[[("真实失去保护" if r["kind"]=="lost" else "只失去原绑定"),r["n"],fmt(r["mean"],3),fmt(r["median"]),f'{r["positive"]} / {r["zero"]} / {r["negative"]}'] for r in readback("A/derived/fork_summary")],
          cap="每类每权重固定哈希排序抽 128 个起点。差值为固定原提议减去每半秒重选的规则。分数为蓝红生命差加控制分，提前结束保留终态。"),
        note("真实失去保护的 384 条前史中仍有 132 条原提议局部分数更高。即使判定与拦截完全正确，也不能保证每次回退都获益。",True))

    screens=readback("B/screen-results/screen")+readback("B8/results/screen")+readback("B9/screen-results/screen")
    core=[s for s in screens if s["version"] in ("v3","v7h","v7a","v8c","v8a","v8d","v9c","v9e")]
    page("标签变分散后，顺序测试仍会失败","B　·　模型选择的筛查",
        "温度 0、推理种子 17、同一份本地 7B 量化权重。先改变编码与表达方式，再检查是否抵抗顺序变化。演示标签或动作语义由研究者事先写入。","B/screen-results　·　B8/results　·　B9/screen-results、val-results",
        h("同一筛查集的部分版本"),
        table(["版本","围合","推进","侧移","固守","后撤","去历史改变","无区仍固守"],[[r["version"],*[r[k] for k in POSTURES],f'{r["changed"]}/64',f'{r["constructed_hold"]}/16'] for r in core],(len(core)-1,),cls="narrow",
        cap="每版原始 64 个快照，不同版本重复使用同一筛查集。无区列是只改变保护区读数的反事实。v7h 使用汉字，v7a 使用字母。其余版本和原始回包均保留。"),
        p("汉字版在另 64 条观察上，最大标签只占 39.06%，但选项倒序后仅 34 条仍选同一姿态。卡片版 v8c 循环移动两格后只剩 1 条相同。它们的多样性不足以支持后续实验。"),
        h("改用每个动作单独做一次判断"),
        p("每个队伍请求分为五个独立问题。每题只允许 Y 和 N，计算 log P(Y) − log P(N)，由 Go 取分差最大的姿态。同分按固定枚举顺序。没有强制配额，也没有用规则删除候选。所有选项回答 N 时仍取相对最高，另计全否次数。"),
        nums(("重复原文一致","64 / 64","v9e 独立检查"),("倒序查询一致","64 / 64","五项独立输入"),("改写措辞一致","48 / 64","刚好达到事先门槛")),
        note("独立样本 25/64 条五项全否，去掉历史只改变 2 条。全否时选择最高项属于预先规定的排序，不能说模型对这个动作给出了肯定回答。",True))
    branch=load(E/"B9/forks/outcomes.json")
    names={"old":"旧版 v3","no_history":"去掉历史","reversed":"倒序询问","Rule":"即时规则"}
    comparison=[[names[r["y"]],r["tag_changed"],r["action_changed"],f'{r["better"]}/{r["same"]}/{r["worse"]}',fmt(r["mean"]),fmt(r["median"])] for r in branch["comparisons"]]
    page("新选择是否改变了实际行动？","B　·　分支和闭环",
        "先在同一状态分叉，再让模型完整控制比赛。独立快照检验动作差异，闭环检验控制权、资源成本和胜负。","B9/forks/details.csv　·　Loop/derived/profile_method_arm、paired",
        h("64 个状态各分六支，五项评分减去对应方法"),
        table(["对照","标签不同","动作不同","高 / 平 / 低","平均差","中位差"],comparison,(0,),cls="narrow",
               cap="前史恢复后各分支重新运行。首步动作按全部成员动作编码比较。终点分数取 2.5 秒或提前终局，差的绝对值不超过 0.0001 算平。"),
        h("原图四个开发场景，每组 144 局"),
        distributions([("旧版提出",old,"proposed_"),("新版提出",rank,"proposed_"),("旧版执行",old,"executed_"),("新版执行",rank,"executed_")]),
        table(["控制器","胜局","提出","接受","执行","零执行局","词元 / 局","推理中位 ms"],
           [[mname[r["method"]],r["wins"],r["issued"],r["accepted"],r["executed"],r["zero"],count(r["tokens_per_game"]),fmt(r["p50_ms"])] for r in readback(loop)],tuple(i for i,r in enumerate(readback(loop)) if r["method"]=="v9e"),cls="narrow",
           cap="脚本规则和固定推进都用同一事件触发、模拟延迟及回退。这两组与原生低延迟 B2 和 B3 分开。"),
        p("新版实际执行的 624 条里，围合 63、推进 80、侧移 225、固守 251、后撤 5。新版相对旧版有 25 局独胜、4 局独负，相对同调度规则有 0 局独胜、7 局独负。"),
        note("单标签集中度下降，后撤仍很少，推理中位数约为旧版的 3.9 倍。原图这四个场景不足以支持模型优于同调度规则。",True))
    elig="C/screen/derived/eligibility"
    matrix=['<div class="matrix"><div class="axis">每区格数</div>']
    for k in [45,25,10]:matrix.append(f'<div class="axis">减伤 {k}%</div>')
    for cap in [16,8,4]:
        matrix.append(f'<div class="axis">{cap} 格</div>')
        for damage in [55,75,90]:
            r=unique(elig,capacity=cap,damage_pct=damage)
            style="ok" if r["eligible"] else ("warm" if r["rate"]>.85 else "")
            subtitle="通过全部条件" if r["eligible"] else ("胜率偏高" if r["rate"]>.85 else "姿态通过 27/30")
            if r["profile"]=="p16d90":style+=" sel";subtitle="通过，锁定复核"
            matrix.append(f'<div class="{style}"><b>{pct(r["rate"])}</b><small>{subtitle}</small></div>')
    matrix.append("</div>")
    page("降低胜率上限，保留规则组能力","C　·　九组对称条件",
        "原图保护区每次受击减伤 45%，每区 16 格。只交叉格数与减伤，蓝红双方同步改变。保留相同的规则、权重、对手、起点、精度和胜负。","C/screen/derived/eligibility.csv、methods.csv、middle.csv　·　方案 27",
        h("先检查原生 B3 的开发胜率"),
        "".join(matrix),
        p("每格使用相同的 64 个场景、三权重和四类对手，共 768 局 B3。加上其他原生控制器，九格共 43,776 局，另有 69,120 个中局分支。旧版 1,792 个摘要在新实现下全部复现。","small"),
        h("先定合格范围，再选改动最少的设置"),
        workflow("总体胜率在 55% 至 85%，各对手在 35% 至 95%，各训练权重在 40% 至 92%。平衡型换挡至少 80%，反制型至少 25%。",
            "要求保护区仍有效。三个权重、两个时点和五个姿态的 30 个差值必须全部达标，两个时点各至少 80% 的起点可用。",
            "满足全部条件后，优先少改参数，再保留更多格数。16 格和 8 格、减伤 10% 都合格。锁定 16 格，只减少保护强度。"),
        h("为什么没有选择更低容量"),
        p("仅把容量改为 4 格时 B3 已降至 82.42%。但该条件下，第 8 秒三个权重的固守保护优势为 0.154、0.155、0.152，均低于 0.20。所有 4 格条件都未通过 30 项姿态检查。"),
        note("保留原图作为高保护参照。低容量继续用于观察资源耗尽时的失效，不把它当作主对照环境。新环境的选择没有使用模型胜负。"))
    val="C/confirmation/derived"
    vs=unique(val+"/versus_original",profile="p16d90",method="B3")
    methods=["B1","B2","B3","Surround","Flank","Hold","Retreat"]
    results=[]
    for method in methods:
        b,c=(unique(val+"/methods",profile=z,method=method) for z in ["base","p16d90"])
        results.append([mname[method] if method.startswith("B") else "固定"+mname[method],frac(b["wins"],b["n"]),frac(c["wins"],c["n"]),c["draws"],c["n"]-c["wins"]-c["draws"],pct(c["rate"])])
    ctests=[]
    for z,metric in zip(POSTURES,["围合的角分散","推进的径向进展","侧移的横向位移","固守的保护比例","后撤的距离增量"]):
        group=[r for r in readback(val+"/middle") if r["profile"]=="p16d90" and r["z"]==z]
        need(len(group)==6 and all(d["passed"] for d in group),"middle")
        ctests.append([metric,zname[group[0]["reference"]],fmt(group[0]["threshold"]),fmt(min(x["effect"] for x in group),3),fmt(max(x["effect"] for x in group),3)])
    page("换一批场景，规则胜率仍然下降","C　·　独立环境验证",
        "冻结减伤 10% 后，用 2006000–2006063 新场景重做原图与候选的配对。共 9,728 局和 15,360 个中局候选分支，不从验证结果重新选图。","C/confirmation/derived/methods、middle、versus_original",
        table(["控制器","原图胜局","新图胜局","新图平","新图负","新图胜率"],results,(2,),cls="narrow",
         cap="分母含平局。B1 每场景与对手一次，其余按三个训练权重各一次。三份权重的新图规则胜局依次为 199、198、192，分母各为 256。"),
        nums(("仅原图获胜",str(vs["y_only"])+" 局","B3 同条件配对"),("仅新图获胜",str(vs["x_only"])+" 局","B3 同条件配对"),("胜率差 / 百分点",pp(vs["win_delta"]),ci(vs))),
        p("B3 的蓝方每局名义减免量从 82.82 降至 22.74，红方从 17.21 降至 2.32。该数值未扣除低生命时的截断，路径还会随对局变化，不能把它直接换算成胜率。"),
        h("保留姿态语义，检查六个条件中最弱的平均差"),
        table(["测量","参照","最低要求","最小均值差","最大均值差"],ctests,cls="narrow",
          cap="同一手工树前史在第 4 秒和第 8 秒分叉。每时点 × 权重各 256 份起点。新图 1,536 份前史中 4 份有分支提前结束，保留终态，并在原表另列完整分支估计。"),
        note("固定侧移与固定推进在独立验证中都超过原生 B3。下一步需要对照这两个方法，避免只选择较弱的基准。"),cls="tight")

def typeset(out):
    allpages=[]
    for i,(title,tag,lead,source,content,cls) in enumerate(pages,1):
        kicker='<div class="kicker">硕士论文实验记录　 /　 SECOND PILOT</div>' if i==1 else ""
        allpages.append(f'''<article class="{cls}">
<header><span><i></i>实时 NPC 协同研究　 /　 实验 02</span><em>{tag}</em></header>
<main><div>{kicker}<h1>{title}</h1><p class="lead">{lead}</p></div>{content}</main>
<footer><span>{source}</span><b>{i:02d}　/　{len(pages):02d}</b></footer></article>''')
    out.parent.mkdir(exist_ok=True,parents=True)
    out.write_text('''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>延迟下的指令、模型选择与规则组胜率 · 第二阶段实验报告</title>
<link rel="stylesheet" href="paper.css"></head><body>
'''+"\n".join(allpages)+"\n</body></html>\n",encoding="utf8",newline="\n")
    if out.parent.resolve()!=(ROOT/"phase2").resolve():shutil.copyfile(ROOT/"phase2/paper.css",out.parent/"paper.css")
    print("pages",len(pages))


def integration():
    meta=load(E/"D/derived/summary.json")
    def one(name,profile="p16d90",lag=None):
        by=dict(profile=profile,method=name if name in ("Rule","Push") else "v9e",arm="Watch" if name in ("Rule","Push") else name)
        if lag is not None:by["lag"]=lag
        return unique("D/derived/profile_method_arm"+("_lag" if lag is not None else ""),**by)
    def label(name):return aname.get(name,mname.get(name,name))
    methods=["Watch","A1","A3","A2","B4","Rule","Push"]
    groups=[]
    for name in methods:
        t=one(name)
        groups.append([label(name),frac(t["wins"],t["games"]),t["draws"],pct(t["win_fraction"],1),
            frac(t["E2"],t["executed"]),pct(t["step_coverage"],1),pct(t["fallback_fraction"],1),count(t["tokens_per_game"])])
    page("三项改动合在一起后发生了什么？","D　·　模拟时延与消融",
        "用同一评分模型和执行器，依次替换门控、历史或触发。另有同样延迟的规则与推进脚本，以及无注入延迟的原生基线。","D/derived/profile_method_arm、native_rates、paired　·　研究记录 30",
        nums(("实际推理",count(meta["live"])+" 局",count(meta["actual_requests"])+" 次队伍请求"),
            ("同调度脚本",count(meta["scripts"])+" 局","与模型共用检查与回退"),
            ("原生参照",count(meta["native"])+" 局","不因三档时延重复计数")),
        h("新图八场景，每个控制器 288 局"),
        table(["控制器","胜 / 局","平","胜率","E2 / 执行","覆盖","回退","词元 / 局"],groups,(0,),cls="narrow",
            cap="覆盖为有成员进入微策略的决策中，实际使用提议的比例。回退为所有决策中因拦截或撤回而使用规则的比例，另有启动阶段。这里先合并三档延迟，下一页分开看。"),
        h("同一地图内对照，保留原图和低容量失败项"),
        table(["场景","控制器","首次执行","E1 / E2","持续失效 / 步","零执行局","胜 / 局"],
          [[mapname[pr],label(m),count(q["executed"]),str(q["E1"])+" / "+str(q["E2"]),frac(q["continued_bad"],q["continued_total"]),q["zero"],frac(q["wins"],q["games"])]
            for pr in ("base","p4","p16d90") for m in ["Watch","A3"] for q in [one(m,pr)]],(4,5),cls="narrow"),
        note("原图和低容量各用同样的两个旧开发场景。新图使用另外八个开发场景。三组样本不可直接相减估计换图作用。同场景地图比较见第 13–14 页。",True),cls="tight")
    def cell(m,l):
        t=one(m,lag=l)
        return [f"{l/10:.1f} s",label(m),t["issued"],t["accepted"],t["executed"],frac(t["E2"],t["executed"]),t["zero"],pct(t["fallback_fraction"],1),t["wins"]]
    y=["v9e_A3","v9e_A1","Rule_Watch"]
    pairs=[]
    for lag in LAGS:
        for method in y:
            r=unique("D/derived/paired",profile="p16d90",lag=lag,y=method)
            pairs.append([f"{lag/10:.1f} s",label(method[4:] if method.startswith("v9e_") else "Rule"),r["x_only"],r["y_only"],
                          pp(r["win_delta"]),ci(r),r["action_different"]])
    page("零次失效要先查执行分母","D　·　新图的三个时延",
        "每行对应 8 场景 × 3 个训练权重 × 4 类对手，共 96 局。TTL 仅按到达年龄检查。无门控仍保留全员共用的低层安全树。","D/derived/incidence_lag、paired　·　共用判定见研究记录 21",
        table(["延迟","控制器","提出","接受","执行","E2 / 执行","零执行局","回退","胜"],[cell(m,l) for l in LAGS for m in methods[:3]],(0,3,6),cls="narrow",
            cap="寿命阈值为 1.5 秒，等于阈值时放行。到了 3 秒时没有一条 TTL 提议激活。此处用横线表示无分母。"),
        h("持续复查减各对照，配对胜负只数单侧获胜"),
        table(["延迟","对照","仅复查胜","仅对照胜","差 / 百分点","95% 描述区间","动作不同"],pairs,cls="narrow",
            cap="按完整场景重抽。动作不同指同一局的实际动作序列至少一处不同，可能伴随时长改变。比率仅用于这批场景。"),
        note("主图中所有敌方成员离场就会终局，多个保护区又可以相互替代。零失效时应同时报告无门控的暴露情况，不能仅凭完整组的零记录主张有效。"),cls="tight")
