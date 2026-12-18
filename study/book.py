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
         '<div class="strip"><b>本轮的判断</b>'+p("以第一名成员实际调用微策略为准。独立验证的稀缺图里，无门控 6,376 次首用中有 5 次失效，4 次发生在等待中。新图评分版赢 849 局，同调度规则赢 859 局，各 1,152 局。")+"</div>",
         '<div class="outline">'+bands+"</div>",
         h("三项修改放在一起，效果如何？"),
         p("第 10–15 页核对受控延迟、执行时重新询问、同场景交叉与真实时钟。第 16–19 页检验资源耗尽、人工分档与历史、响应和加载期预热。第 20–23 页在新验证场景复查三项判断，并分开检验漂移和冷却。第 24 页核对输入精度，第 25 页给出复现办法。"),
         note("本轮为工程预实验。环境筛选使用原生规则胜率和姿态检查，未依据大模型战绩选图。未打开封存测试集，未对正式假设作显著性宣称。",True),cls="cover")
    page("如何复做一场配对实验","方法　·　样本与读数",
        "一次配对固定训练权重、场景、对手和模拟延迟。对照只改变计划中的条件。另一进程复跑用于核对一致性，不增加样本。","方案见 docs/01、18、22、27、29、32、34、36、38、40、42、44、46",
        steps(("① 固定执行器","蓝方五名成员共用一份 PPO。权重 17、43、97 分开运行，同一安全树负责紧急接管。"),
              ("② 冻结观察","记录双方生命、人数、间距和保护区。可选不超过两秒的趋势，不给对手类型或未来切换。"),
              ("③ 交付与执行","10 Hz 模拟，0.5 秒决策。每队至多一个在途请求。固定 0.5、1.5、3 秒三档交付。")),
        h("各批次的用途，独立验证 K 见第 20 页"),
        table(["批次","主要输入","对局或输入规模","作用"],[
            ["A","脚本与旧档","88,320 局脚本","判定边界、持续失效、交接"],
            ["B","真模型与脚本","3,294 条离线决策，576 局","语义、顺序和动作变化"],
            ["C","原生方法","53,504 局","九格筛查和独立验证"],
            ["D","模型与同调度脚本","3,360 局，含原生对照","整合三项改动及消融"],
            ["E","D 的无门控子集","432 局来源，不增对局数","执行时重新问，重跑分支"],
            ["F","两种方法 × 两图","18,688 局，含脚本与原生","分开模型与地图变化"],
            ["G","真实时钟","24 局真实，24 局等速回放","回包、帧间隔和推理成本"],
            ["H","真实模型，双区各 1 格","2,880 局","压力诊断，单独报告"],
            ["I","执行时相同输入","每局至多一个状态","分档、历史、措辞影响"],
            ["J","同一构建，冷热对照","48 局真实，48 局等速回放","实战首步与加载成本"]],cls="left narrow",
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
            ["E2 当前可行","进攻可改选活目标，固守仍有可用区","该选择一定比回退更有利"],
            ["持续失效","已激活后，继续执行时是否丧失前提","再增加一次新的首次失效"],
            ["漂移与冷却","漂移 ≥0.266 或切换间隔不足 1.5 秒","客观失效标签"]],cls="left narrow"),
        p("PPO 接收当前观察与姿态编码，没有收到原对象的绑定编号。无障碍凸地图上的侧移参考点可投影到边界。撤退无需目标。若地图日后增加障碍或强绑定命令，需重新定义并检验路径前提。"),
        nums(("旧模型真实请求",count(prior["issued"]),"单一开发场景，180 局"),
            ("原绑定失效",frac(prior["E1"],prior["executed"]),"39 次焦点，1 次保护区"),
            ("当前姿态失效",frac(prior["E2"],prior["executed"]),"其中 4 次接收后延后执行")),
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
        nums(("仅原图获胜",str(vs["y_only"])+" 局","B3 同条件配对"),("仅新图获胜",str(vs["x_only"])+" 局","B3 同条件配对"),("胜率差 / 百分点",pp(vs["win_delta"]),f"[{pp(vs['win_lo'],3)}, {pp(vs['win_hi'],3)}]")),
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


def requery():
    base="E/derived/"
    summary=load(E/(base+"summary.json"))
    c=summary["coverage"];g=summary["stats"]
    def summary_row(pr,l):
        v=unique(base+"profile_lag",profile=pr,lag=l)
        return [mapname[pr],f"{l*.1:.1f} s",v["calls"],v["E1"],v["E2"],v["changed"],v["action_changed"],
                pct(v["changed_rate"],1),fmt(-v["old_minus_new_avg"])]
    case=unique(base+"decisions",episode="s17_1003001_1_p4_Model_A3_5",id=4)
    need(case["E2"]=="cover" and case["tag"]=="Hold","real stale case")
    page("重新问时改选，原指令就失效了吗？","E　·　执行时刻冻结状态",
         "D 中 432 局无门控模型对局全部纳入。回到每张已执行票据第一次进入 PPO 前，给同一模型看当时可见的观察，再独立评估五个姿态。","E/derived/profile_lag、decisions、summary　·　研究记录 33",
         nums(("真正执行 / 提出",frac(c["executed"],c["issued"]),f"未交付 {c['ended']} 条，另有 {c['no_member']} 条无人接手"),
             ("仍可执行却改选",count(g["valid_changed"])+" 次","不计为 E2 失效"),
             ("同状态分支",count(summary["branches"]),"每条五姿态和即时规则")),
         table(["环境","延迟","执行","E1","E2","改选","动作变","改选率","重问分差"],
             [summary_row(pr,l) for pr in ("base","p4","p16d90") for l in LAGS],(6,7,8),cls="narrow",
             cap="动作变为第一步五人动作不同。分差为重问所选姿态减去原姿态的 2.5 秒终点分，正数支持重问。保持相同起点，均不再等第二次回包。"),
         h("具体看一次真正的固守失效"),
         p(f"每区 4 格的开发场景 1003001、权重 17、回避型对手。#4 在 12 秒提出固守，12.5 秒保护区刚好耗尽。无门控仍执行固守，持续复查改用侧移。两组都赢了。重问选了{zname[case['fresh']]}，该分支终点分 {fmt(case['new_score'])}，原提议 {fmt(case['old_score'])}，即时规则 {fmt(case['rule_score'])}。"),
         p(f"合并三种不同环境仅作核对。重问比原提议分数高、相同、低各 {count(g['old_minus_new_neg'])}、{count(g['old_minus_new_same'])}、{count(g['old_minus_new_pos'])} 次。逐票据平均差 {fmt(-g['old_minus_new_avg'])}，每局等权 {fmt(-g['old_minus_new_equal_game'])}，起点去重后 {fmt(-g['old_minus_new_equal_state'])}。"),
         note("改选衡量决策是否随局面变化。前提消失衡量能否执行。短窗得分衡量一个局部后果。三者不可互相代替，也没有在对局中免费取得一次新的预测。",True),cls="tight")


def crossed():
    base="F/derived/";maps=("base","p16d90")
    summary=load(E/(base+"summary.json"))
    methods=["v3","v9e","Rule","Push","Flank","Hold"]
    def unit(m,pr="p16d90",l=None):
        by=dict(profile=pr,method=m)
        if l is not None:by["lag"]=l
        return unique(base+"profile_method_arm"+("_lag" if l is not None else ""),**by)
    def cell(pr,m):
        r=unit(m,pr)
        return [mapname[pr],mname[m],count(r["issued"]),count(r["accepted"]),count(r["executed"]),r["zero"],r["proposed_distinct"],
            pct(r["proposed_dominant"],1),pct(r["executed_dominant"],1)]
    def lag_stat(k):
        r=[unit(m,p,l) for p in maps for l in LAGS for m in [k]]
        return (sum(x["proposed_dominant"]<=.8 and x["proposed_distinct"]>=4 for x in r),sum(x["no_pad"] for x in r),sum(x["no_pad_Hold"] for x in r))
    t=unit("v9e");s=unit("v3")
    dist=[(mapname[pr]+" · "+m,unit(m,pr),"executed_") for pr in maps for m in methods[:2]]
    page("扩到 32 个场景，重新检查偏好","F　·　模型与环境交叉",
         "两个模型都在相同的 32 个开发场景、3 个训练权重、4 类对手和 3 档延迟下对战。地图间只改减伤。每个版本在每张地图各 1,152 局。","F/derived/profile_method_arm、profile_method_arm_lag　·　研究记录 35",
           nums(("实际模型对局",count(summary["live"]),"发出的模型请求均真实生成"),
              ("同延迟脚本",count(summary["scripts"]),"含侧移和固守"),
              ("原生对照",count(summary["native"]),"不注入延迟，单独统计")),
         h("同一条指令依次经过提出、接收通过、实际执行"),
         table(["地图","方法","提出","接受","执行","零执行局","类数","提出最高","执行最高"],[cell(pr,m) for pr in maps for m in methods[:2]],(1,3),cls="narrow",
            cap="类数按原始提议统计。零执行指整局没有任何提议进入 PPO，仍计入胜负。"),
         h("五个标签实际执行的构成"),
         distributions(dist),
         p(f"两张地图各三档延迟中，按提出至少四类且最高占比不超过 80% 计算，旧版 {lag_stat('v3')[0]}/6 个分层过线，评分版 {lag_stat('v9e')[0]}/6 个。评分版中，发出时已无可用区的请求共 {lag_stat('v9e')[1]} 次，其中 {lag_stat('v9e')[2]} 次提议固守。无样本时不能判定识别率。"),
         p(f"新图评分版提出后撤 {t['proposed_Retreat']} 次，执行 {t['executed_Retreat']} 次。五项全部回答 N 的请求有 {count(t['all_no'])} 条，最高项并列 {count(t['ties'])} 条。每个请求推理中位从 {fmt(s['p50_ms'])} 增至 {fmt(t['p50_ms'])} ms。"),
         note("单次生成与五项评分同时改变了解码、动作说明、分档和调用次数。请把它们视为两套完整方法。分档与历史的独立对照在第 17 页。"),cls="tight")
    def native(p,m):return unique(base+"native_rates",profile=p,method=m)
    def row(m):
        a,b=[unit(m,p) for p in maps];r=unique(base+"rates",profile=maps[1],method=m)
        return [mname[m],count(a["wins"]),count(b["wins"]),b["draws"],b["games"]-b["wins"]-b["draws"],pct(a["win_fraction"]),pct(b["win_fraction"]),
          f"{pct(r['lo'],1)}–{pct(r['hi'],1)}"]
    def comparison(p,m):
        r=unique(base+"paired_total",profile=p,y=m)
        return [mapname[p],mname[m],r["x_only"],r["y_only"],pp(r["win_delta"]),ci(r),count(r["action_different"])]
    old=native("base","B3");new=native("p16d90","B3")
    page("同一地图里，模型和强对照差几局？","F　·　配对比较",
         "同一行的两张地图各有 1,152 局。下表始终使用同一门控、同一延迟和同一回退。固定脚本只固定提议，回退时仍可选择其他姿态。","F/derived/paired_total、native_rates、interaction　·　研究记录 35",
         table(["方法","原图胜","新图胜","新图平","新图负","原图胜率","新图胜率","新图 95% 区间"],[row(m) for m in methods],(1,),cls="narrow"),
         h("五项评分减各对照，单位为百分点"),
         table(["环境","对照","仅评分胜","仅对照胜","胜率差","95% 描述区间","动作不同"],
               [comparison(p,m) for p in maps for m in methods if m!="v9e"],(1,6),cls="narrow",
               cap="以场景为单位重抽，三档延迟等权。差值为两侧独胜局之差除以全部配对数。动作不同并不保证胜负改变。"),
         p(f"无注入时延的原生 B3 另跑，原图 {frac(old['wins'],old['n'])}（{pct(old['rate'])}），新图 {frac(new['wins'],new['n'])}（{pct(new['rate'])}）。三档延迟均引用同一组原生记录。"),
         note("只看原生 B3 会混入更新时机和回退差异。主表保留同调度规则与三种固定姿态，分层及换图前后的差中差可在交互页 F 逐一核对。"),cls="tight compact")


def wall():
    name="G/derived/groups"
    def item(v,k):return unique(name,kind=v,mode=k)
    live=[item(v,"original") for v in ["v3","v9e"]]
    dual=[item(v,k) for v in ["v3","v9e"] for k in ["original","replay"]]
    def source(r):return mname[r["kind"]]+("实测" if r["mode"]=="original" else "回放")
    page("真实回包如何赶上半秒决策？","G　·　单机实时时钟",
         "在新图场景 1009000 中按真实时间运行 24 局。两版各 12 局，另开程序按相同标签和实测接收时间等速回放。所有流程均为无图形 Windows x64。","G/derived/groups、versions_by_seed、cpu、events　·　研究记录 37",
         steps(("模型准备","使用相同本地服务。每批预热两条。每个权重与模型用一个新的程序进程。"),
               ("异步决策","不注入固定时延。只处理已完成的回包。每队一个在途请求，终局后排空。"),
               ("同轨迹参照","四表一致才进行计时对照。实测与回放的耗时分开保留。")),
         h("对照开题目标，单队主线程 AI P99 严格小于 0.5 ms"),
         table(["条件","决策步","P50","严格 P99","去首步 P99","最大","≥ 0.5 次数","帧间隔 P99"],
           [[source(r),count(r["decisions"]),fmt(r["ai50"],3),fmt(r["ai99"],3),fmt(r["ai99_without_first"],3),fmt(r["max_ai"],3),r["exceed"],fmt(r["frame99"])] for r in dual],(0,2),cls="narrow",
           cap="均为毫秒，排除场景加载、物理结算与遥测写盘。严格读数含首次决策，另列去掉各进程首步后的值。回放不进行网络调用。"),
         h("从真实推理到主线程处理"),
         table(["在线版","队伍请求","终局未到","首边界 / 交付","实际执行","推理 P50","往返 P95","可能漏领"],
            [[mname[r["kind"]],r["issued"],r["ended"],frac(r["first_boundary"],r["delivered"]),r["activated"],fmt(r["model_ms_p50"]),fmt(r["elapsed_rpc_ms_p95"]),r["possible_missed"]] for r in live],cls="narrow",
            cap="首边界指提出后第一个 0.5 秒决策时刻。可能漏领为计时戳已在轮询之前但未在该步处理的次数。无提前交付。"),
         p("在本批中，"+"，".join(f"{mname[r['kind']]}的严格 P99 为 {fmt(r['ai99'],3)} ms，{'达到' if r['ai99']<.5 else '未达到'}参考目标" for r in live)+"。主线程分位数与整条请求的推理时延衡量的是两个不同环节。"),
         p(f"旧版每局 {count(live[0]['tokens_per_match'])} 词元，评分版 {count(live[1]['tokens_per_match'])} 词元。GPU 每半秒采样，在线两组 P95 使用率分别为 {count(live[0]['gpu95'])}% 和 {count(live[1]['gpu95'])}%。采样无法重建每个短峰值。"),
         note("仅一个开发场景，没有渲染或多队争用。回放与在线的差异还包含编码、反序列化和线程调度，不能单独归因于显卡。",True),cls="tight")

def scarcity():
    base="H/derived/"
    gates=["Watch","Full","Receipt","A1","A3"]
    def get(k,name="exposure_total"):return unique(base+name,arm=k)
    def outcomes(k):
        a=get(k);b=get(k,"incidence_total")
        return [aname[k],frac(a["no_pad_Hold"],a["no_pad"]),a["good_hold"],frac(a["lost_arrival"],a["delivered_good_hold"]),
            frac(a["lost_use"],a["executed_good_hold"]),frac(b["E2"],b["executed"]),b["zero"]]
    def cont(k):
        a=get(k);b=get(k,"profile_method_arm")
        return [aname[k],frac(a["tickets_invalid"],a["tickets_continued"]),a["bad_after_good_first"],frac(a["bad_cont_decisions"],a["all_cont_decisions"]),
               a["withdrawn"],pct(b["fallback_fraction"],1),b["wins"]]
    a=get("A3");w=get("Watch");f=get("Full")
    page("用真实模型检验保护区耗尽","H　·　独立压力对照",
         "保留 5 对 5，六区中只开两个，每个仅有一格，受击后自然耗尽。16 个开发场景 × 3 份权重 × 4 类对手 × 3 档延迟，每个门控 576 局。","H/derived/exposure_total、incidence_total、paired、checks　·　研究记录 41",
         h("第一次用上指令时，能否找到保护区？"),
         table(["检查方式","无区选守 / 无区","有效固守","到达前丢失","执行时丢失","E2 / 全部执行","零执行局"],[outcomes(k) for k in gates],(0,4),cls="narrow",
           cap="有效固守指提出时仍有可用区。两列丢失的分母分别为这些提议中送达及执行的数量。E2 另包含提出时已不可行却仍执行的情况。"),
         h("已经执行以后，何时撤回？"),
         table(["检查方式","失效 / 继续票据","首次有效后丢失","后续失效 / 步","撤回","回退占比","胜局"],
            [cont(k) for k in gates],(0,1),cls="narrow",
            cap="失效票据只要出现过一次后续失效就记一条。同一张票据可能对应多个决策步。已撤回的票据保留首次执行记录。"),
         p(f"无门控的 3 次首次失效中，2 次发出时已无区，{count(a['lost_use'])} 次在回包前耗尽。另有 {count(a['bad_after_good_first'])} 条首次仍有效，随后失效。"),
         p(f"只复查到首次有 {count(f['bad_cont_decisions'])} 个后续失效步。持续复查撤回 {count(w['withdrawn'])} 条，后续失效步降至 {count(w['bad_cont_decisions'])}。"),
         p("1.5 秒档 Watch 的 68 条有效固守有 6 条到达时已无区，62 条被冷却拒绝。3 秒档 Watch 与 A3 首次失效均为零，胜局却是 136 与 167，各 192 局。Watch 这一档的首条推进全部被漂移拦截。"),
         note("资源稀缺会削弱固守本身的战术意义。该实验用于说明门控机制和代价，不能放进新图或原图的正常胜率估计。",True),cls="tight")


def wording():
    ab="I/derived/"
    titles={"full":"完整","current":"删历史","numeric":"删分档","numeric_current":"两者都删","wording":"换措辞"}
    s=load(E/(ab+"summary.json"))
    def row(v):
        r=unique(ab+"total",mode=v)
        return [titles[v],*[r[z] for z in POSTURES],pct(r["dominant"],1),r["all_no"],r["rule_same"],count(r["mean_tokens"])]
    def pair(t):
        return [titles[t["x"]]+" − "+titles[t["y"]],t["different"],t["actions"],t["wins"],t["ties"],t["losses"],fmt(t["advantage_delta"])]
    c=unique(ab+"total",mode="full")
    x=unique(ab+"visible_pairs",x="full",y="numeric")
    page("标签分散有多少依赖人工描述？","I　·　模型输入敏感性",
         "原始数值以外，提示还会注明距离远近、实力优劣、保护区是否接近与近期趋势。删去这些分档文字或历史，再让同一本地模型对五项分别评分。","I/derived/total、total_pairs、dedup_pairs　·　研究记录 43",
         nums(("同一批执行状态",count(s["states"]),"每局至多一条，按哈希选取"),
              ("正式底层生成",count(s["scored_items"]),"五种文本条件，均为真模型"),
              ("原提示再次同选",frac(c["same_as_E"],s["states"]),"与 E 的执行时重问比较")),
         h("每次保留相同的五种动作语义"),
         table(["条件","围","进","侧","守","退","最高占比","全否","同规则","词元 / 条"],[row(m) for m in titles],(0,),cls="narrow",
            cap="同规则按相同观察精度的即时规则首选标签计数。换措辞只调换 Y 和 N 的介绍次序，含义不变。删分档保留原输入的所有数值和正负号。"),
         h("同状态配对，追到五人实际动作"),
         table(["比较方向","标签异","首步异","左较高","相同","左较低","平均分差"],
            [pair(v) for v in readback(ab+"total_pairs")],(1,),cls="narrow",
            cap="分数来自 E 的同一前史分支，窗口为 2.5 秒或到终局。先去掉历史再去掉分档，和先去掉分档再去掉历史分开列。"),
         p(f"按完整前史有 {count(s['unique'])} 个起点，按模型实际输入去重后有 {count(s['visible'])} 个。对去重输入删除分档，仍有 {count(x['different'])} 次改选、{count(x['actions'])} 次首步变化。只去掉历史的影响相对较小。"),
         note("这批受 A3 访问的状态限制。删分档同时改变了文本长度和语义线索，不能从中分离每个词的作用。没有修改线上版本或重新选择模型。",True),cls="tight")


def reproduce():
    page("从一条指令复现到整组数据","附录　·　操作与证据",
         "本页命令在 Windows x64 项目根目录执行。用短路径解压后打开 PowerShell 7。先核对原始记录，再按需重跑模拟或重新推理。","docs/31 第二阶段复现指南　·　evidence/manifest.sha256　·　study/verify.py",
         h("第一次查看，先跟随第 4 条请求"),
         workflow("用浏览器打开 phase2/index.html，进入“判定失效”，在页尾选择“看无门控如何执行”。也可以直接打开单文件版。无需下载权重或启动推理服务。",
                  "在每区 4 格的 1003001 场景，定位 12.0 秒的固守提议。从发出走到 12.5 秒，对照无门控与持续复查的电量、前史摘要、控制来源和首步动作。",
                  "再看撤回示例。在 6 秒查找原区丢失时可用的替代区，前进至 11.5 秒，检查最后一个可用区耗尽时谁接管。把首次执行和后续执行分开计数。"),
         h("从记录出发进行四层复核"),
         table(["目的","执行入口","要求"],[
             ["文件核对","python study/integrity.py","仅标准库"],
             ["指标与图表","python study/verify.py","安装离线依赖"],
             ["受控对局","python study/verify.py --only-replay --full","Windows 包"],
             ["补充重跑","python study/reproduce.py","Windows 包"]],cls="left narrow",
             cap="用 Python 3.10 环境和 study/requirements-offline.txt。若报告不一致，先看新建的 runs 子目录和首个不一致文件。命令不会覆盖发布的结果。"),
         h("怎样核对真实模型"),
         p("已有回复可直接复算选择、门控、动作与后果。安装 Go 依赖后，加 --go 可重建归档中的 Go 请求。I 使用独立 Python 请求，五份完整消息和响应也逐项留存。"),
         p("如需再问模型，按指南第 5–7 节核对权重、服务版本、卸载量和显卡负载。每批保存新的日志，先核对覆盖与错误，再看结果。计时保留新实测值。"),
         p("阶段归档的 286 份推理记录合计 162,081 次选择、680,081 次生成和 115,476,860 个词元。预热与一次失败启动另计 323,166 个词元。按 evidence/Accounting 核对。"),
         note("报告中的“新图”只把双方保护区减伤从 45% 改为 10%。六区各 4 格与双区各 1 格均属诊断条件。正式测试区 3000000–3099999 全程未启用。"),cls="tight")


def followup():
    def metric(op,k):
        r=unique("Synthesis/followup",stage="D",profile="p16d90",method="v9e",arm="Watch",
                 opponent=op,lag="all",metric=k)
        return ["均衡型" if op=="Balanced" else "反制型","响应" if k=="response" else "恢复",
            frac(r["switches"],r["matches"]),r["events"],r["censored"],frac(r["observed_by_tau"],r["switches"]),
            pct(r["upper_if_unknown"],1),pct(r["km_by_tau"],1),fmt(r["km_median_s"],1)]
    allb=unique("Synthesis/rpc_total")
    def costrow(stage,m,gate):
        r=unique("Synthesis/cost_total",stage=stage,profile="p16d90",method=m,arm=gate)
        return [stage+" · "+(mname[m] if stage=="F" else aname[gate]),count(r["requests"]),count(r["executed_count"]),
                count(r["tokens_per_game"]),count(r["tokens_per_sim_min"]),pct(r["unused_fraction"],1),count(r["zero_activation"])]
    touch=unique("Contact/D/main",profile="p16d90",method="v9e",arm="Watch")
    page("换挡后多快响应，花了多少词元？","补充　·　观察时间与推理成本",
         "用 D 新图持续复查组说明观察时间。响应看对手首次换挡后微策略何时实际换姿态。恢复看首次有连续两个一秒窗的生命差都不下降。","Synthesis/followup、curves、cost_total、rpc_total　·　Contact/D/main　·　研究记录 39",
         h("没有发生换挡的局，保留在总局数中"),
         table(["对手","端点","换挡 / 局","达到","删失","3 秒内实见","极端上界","KM 估计","中位秒"],
             [metric(o,m) for o in ("Balanced","Counter") for m in ("response","recovery")],cls="narrow",
             cap="每种对手 72 局。进攻型和回避型无换挡，两个端点都不适用。KM 为 Kaplan–Meier 估计，终局未观察到事件记右删失。上界假设 3 秒前终局的未知情况都能及时达到。"),
         p("对手是否切换与双方状态有关，终局也可能是战术结果。三秒实见比例按全部换挡局计算。KM 估计依赖删失条件，只作为敏感性读数。"),
         h("新图控制器的实际请求成本"),
         table(["批次与方法","提出","执行","词元 / 局","词元 / 分","未执行词元占比","零执行局"],
             [costrow("D","v9e",k) for k in ("Watch","A3","A2","B4")]+[costrow("F",m,"Watch") for m in ("v3","v9e")],(0,5),cls="narrow",
             cap="每个 D 组 288 局，每个 F 组 1,152 局。分指模拟分钟。未执行包含拒绝、终局未到、替换、无人可用和首次复查拦截。激活后被撤回仍计执行。"),
         p(f"A–J 归档合计 {count(allb['requests'])} 次实验选择请求，{count(allb['inferences'])} 次底层生成和 {count(allb['tokens'])} 个词元。另有 {count(allb['warm_inferences'])} 次预热生成。不同任务分别统计，脚本与回放不消耗模型词元。"),
         note(f"在 D 新图持续复查组中，开始时还在区外的 {count(touch['outside'])} 条固守，有 {count(touch['hit_outside'])} 条在短窗内实际进区。先前所指区域已消失、仍可转移的 {count(touch['retarget'])} 条中，有 {count(touch['hit_retarget'])} 条接触到有效区。两类可重叠。"),cls="tight")


def priming():
    root="J/derived/"
    s=load(E/(root+"summary.json"))
    match=s["matched"]
    labels={"cold":"冷启动","prepared":"预热"}
    live=[unique(root+"groups",kind=v,mode="original",setup=x) for v in ("v3","v9e") for x in labels]
    def clocks(a):
        return [mname[a["kind"]]+" · "+labels[a["setup"]],count(a["decisions"]),fmt(a["ai99"],4),fmt(a["max_ai"],4),
            a["exceed"],frac(a["seed_pass"],3),frac(a["first_boundary"],a["delivered"])]
    def start(a):
        return [mname[a["kind"]]+" · "+labels[a["setup"]],count(a["extra_tokens"]),fmt(a["extra_client_ms"]),
            fmt(a["load_ms"]) if a["setup"]=="prepared" else "—",fmt(a["total_ms"]/1000,3),fmt(a["with_service_warm_ms"]/1000,3)]
    page("把第一次调用放到加载期","J　·　启动成本与正式决策",
         "G 未达严格预算，最慢的两步集中在首发与首收。补验换用开发场景 1009001，同一程序分别冷启动和加载预热。每组各 24 局，全部等速回放。","J/derived/groups、versions_by_seed、pairs　·　研究记录 45",
         steps(("共同热身","两次常规热身后，再发一条相同的准备请求。冷启动组由外部发出。"),
              ("预热条件","Unity 建临时世界，两步发出、接收并执行。清空世界、历史和票据。"),
              ("正式对局","三个权重各四局，冷热次序轮换。从开局起保留全部主线程决策。")),
         h("正式对局的全部决策，毫秒"),
         table(["在线条件","步数","严格 P99","最大","≥ 0.5 次数","达标权重","首边界 / 交付"],[clocks(x) for x in live],(1,3),cls="narrow",
            cap="达标要求 P99 小于 0.5 毫秒。每版合并各步重算分位数，另按单个权重检查。首边界为发出后 0.5 秒。"),
         h("每行三次启动，合计开销"),
         table(["条件","准备词元","准备往返 ms","临时世界 ms","含准备秒","再含热身秒"],[start(x) for x in live],(1,3),cls="narrow",
             cap="准备词元和往返只算第三条。预热组的临时世界时间包含往返，已在进程时间内。冷启动组额外计外部准备往返。还需另计两次常规热身。模型服务始终已启动。"),
         p(f"冷热 24 对中，{match['same_first_state']} 对初态相同，{match['same_first_action']} 对首步动作相同，{match['same_tags']} 对提议序列相同，{match['same_times']} 对交付时刻相同，{match['same_digest']} 对终局轨迹摘要相同。"),
         p("唯一交付差异出现在权重 17 的评分版。预热组第 3 条完成时，10.5 秒的轮询已过 3.74 毫秒，等到 11 秒才执行。这半秒内第 2 条也是固守，控制号不同但动作相同。"),
         note("预热会占用加载时间和模型预算。G 的冷启动结果单独保留。单机单场景的时钟实验不能推出多队同时推理、开启渲染或其他硬件上的表现。",True),cls="tight")

def validation_plan(origin="K/native/derived/"):
    u=load(E/"Kdev/revised/preflight.json")
    loc={"Watch":"完整","NoDrift":"关漂移","NoCooldown":"关冷却","Core":"两项都关","A3":"无门控"}
    def original(m,p):return unique(origin+"methods",method=m,profile=p)
    def native(m):
        x,y=[original(m,p) for p in ("base","p16d90")]
        return [mname[m],count(y["n"]),x["wins"],y["wins"],y["draws"],pct(x["rate"]),pct(y["rate"]),pp(y["rate"]-x["rate"])]
    b=unique(origin+"versus_original",method="B3",profile="p16d90")
    new=unique(origin+"eligibility",profile="p16d90")
    page("在 32 个独立场景复查三项判断","K　·　固定方法与原生基线",
        "先固定验证场景 2070000–2070031。新程序用开发段原始回复重演 216 局，四张表一致，再用 720 局脚本检查开关。保持之前的地图与提议方法。","Kdev/revised/preflight　·　K/native/derived/methods、eligibility、versus_original　·　方案 46",
        nums(("模型实战","14,976 局","原图、新图、稀缺诊断分开"),
             ("同调度脚本","9,216 局","完整门控，原图与新图"),
             ("原生控制器","4,864 局","不注入延迟，不重复引用计数")),
        h("开关能否分开控制？"),
        table(["开发脚本","局数","漂移拒绝","冷却拒绝","首次失效","后续失效步","撤回"],
          [[loc[r["arm"]],r["games"],r["drift"],r["cooldown"],r["bad_first"],r["bad_follow"],r["withdrawn"]] for r in u["checks"]],(1,2),cls="narrow",
          cap="前四组都查执行前提，末组保留安全树。本表用脚本检查机制，不估计模型失效率。"),
        h("独立验证 · 同一场景换图"),
        table(["原生控制","每图局数","原图胜","新图胜","新图平","原图胜率","新图胜率","差值"],
             [native(m) for m in ("B1","B2","B3","Surround","Flank","Hold","Retreat")],(2,),cls="narrow",
             cap="差值为新图减原图，单位百分点。每个场景、对手和权重配对一次，手工树不依赖权重。胜率分母含平局。"),
        p(f"B3 仅原图胜 {b['y_only']} 局，仅新图胜 {b['x_only']} 局，差 {pp(b['win_delta'])} 个百分点，95% 描述区间 {ci(b)}。"),
        note(f"新图复核了 {new['passes']}/30 项姿态条件。六个时点与权重组合中，固守对推进的最小保护差为 {fmt(new['min_cover'],3)}，要求至少 0.20。新图再次通过 C 的全部工程条件。"),cls="tight")

def validation_gates():
    root="K/derived/"
    gates=("Watch","NoDrift","NoCooldown","Core","A3")
    labels=dict(zip(gates,("完整","关漂移","关冷却","两项都关","无门控")))
    maps=("p16d90","thin")
    label={"p16d90":"新图","thin":"双区"}
    def entry(p,a):
        t=unique(root+"profile_method_arm_lag",profile=p,arm=a,method="v9e",lag=30)
        c=unique(root+"opening",profile=p,arm=a,method="v9e",lag=30)
        return [label[p],labels[a],c["first_drift"],frac(t["E2"],t["executed"]),frac(t["continued_bad"],t["continued_total"]),
            t["zero"],pct(t["fallback_fraction"],1),t["wins"]]
    def diff(p,lag,y):
        return unique(root+"gate_pairs",profile=p,lag=lag,x="Watch",y=y)
    effects=[]
    for p,lag in itertools.product(maps,LAGS):
        a,b=[diff(p,lag,y) for y in gates[1:3]]
        effects.append([label[p],fmt(lag/10,1),pp(a["win_delta"]),ci(a),pp(b["win_delta"]),ci(b)])
    page("漂移与冷却，哪一项改变了结果？","K　·　模型门控对照",
        "完整组与关漂移组都开冷却。完整组与关冷却组都开漂移。每格各 384 局，全部保留零执行局。两张图分开解读。","K/derived/profile_method_arm_lag、opening、gate_pairs、gate_interaction　·　记录 47",
        h("三秒延迟，先看有多少指令实际生效"),
        table(["环境","门控","首条漂移拒绝","E2 / 首用","失效 / 后续步","零执行局","回退","胜局"],
            [entry(p,a) for p,a in itertools.product(maps,gates)],(0,5),cls="narrow",
            cap="E2 查首次执行当时的最低前提。回退为全部决策步中使用回退的比例。双区为资源稀缺诊断。两项都关仍保留次序、超时和执行前提。"),
        h("完整减各单项关闭组，胜率差为百分点"),
        table(["图","秒","减关漂移","95% 描述区间","减关冷却","95% 描述区间"],effects,(2,5),cls="narrow",
            cap="按初始场景整组重抽 10,000 次。差值为正表示保留对应检查后胜率更高。完整与无门控仍同时改变多个条件。"),
        note("双区三秒档，关掉漂移后仍有 364 条首令被冷却拦下。两项都关才有 384 条首令执行，胜率交互为 +15.36 个百分点。无门控 5 次首用失效均在较短延迟，详见记录 47。"),cls="tight")

def validation_model():
    root="K/derived/"
    maps=("base","p16d90")
    methods=("v3","v9e")
    def take(p,m,lag=None):
        extra={"lag":lag} if lag else {}
        return unique(root+"profile_method_arm"+("_lag" if lag else ""),profile=p,arm="Watch",method=m,**extra)
    def group(p,m):
        r=take(p,m)
        return [mapname[p]+" · "+m,count(r["issued"]),count(r["executed"]),r["zero"],pct(r["proposed_dominant"]),
                 pct(r["executed_dominant"]),fmt(r["p50_ms"]),count(r["tokens_per_game"])]
    def profile(p,lag):
        rows=[take(p,k,lag) for k in methods]
        def pairs(r):return [r["proposed_distinct"],pct(r["proposed_dominant"]),pct(r["executed_dominant"])]
        return [mapname[p],fmt(lag/10,1),*pairs(rows[0]),*pairs(rows[1])]
    def passes(m):
        cells=[take(p,m,l) for p,l in itertools.product(maps,LAGS)]
        return sum(r["proposed_distinct"]>=4 and r["proposed_dominant"]<=.8 for r in cells)
    b=take(maps[1],"v9e")
    page("模型还会集中选择同一个标签吗？","K　·　原图与新图复核",
        "完整组内比较两种方法。每张图各 1,152 局，每档各 384 局。只对提出分布执行原先条件，至少四类且最高占比不超过 80%。","K/derived/profile_method_arm、profile_method_arm_lag、cost　·　研究记录 47",
        h("汇总时保留零执行局"),
        table(["图与版本","提出","执行","零执行局","提出最高","执行最高","耗时 ms","词元 / 局"],
            [group(p,m) for p,m in itertools.product(maps,methods)],(1,3),cls="narrow",
            cap="耗时为每条队伍请求的服务时间中位数。一次 v3 生成一个标签，一次 v9e 依次为五个候选评分。执行均按票据计一次。"),
        h("新图 · 从提出到执行，五个姿态各占多少"),
        distributions([(lab,take("p16d90",m),step) for lab,m,step in [("直接提出","v3","proposed_"),("评分提出","v9e","proposed_"),("直接执行","v3","executed_"),("评分执行","v9e","executed_")]]),
        h("逐档检查最高标签，左右为旧版与评分版"),
        table(["环境","秒","旧类别","旧提出","旧执行","评分类别","评分提出","评分执行"],
              [profile(p,l) for p,l in itertools.product(maps,LAGS)],cls="narrow",
              cap="类别数按提出计算。执行最高的标签可能不同。"),
        p(f"6 个分层中，旧版 {passes('v3')} 个通过，评分版 {passes('v9e')} 个通过。新图评分有 {count(b['all_no'])} 条五项全否，{count(b['ties'])} 条最高分并列。"),
        note("新图评分有 364 条超过 500 ms，P95 为 561.74 ms。人工分档的作用见第 17 页。"),cls="tight")

def validation_match():
    root="K/derived/";profile="p16d90"
    others=["v3","Rule","Push","Flank","Hold"]
    budget_item=unique(root+"budget",kind="total")
    def row(m):
        b=unique(root+"rates",profile=profile,method=m)
        r=unique(root+"profile_method_arm",profile=profile,method=m,arm="Watch")
        return [mname[m],b["wins"],r["draws"],wdl_lost(r),pct(b["rate"]),pct(b["lo"])+"–"+pct(b["hi"]),fmt(r["advantage_mean"])]
    def wdl_lost(r):return r["games"]-r["wins"]-r["draws"]
    def pair(m):
        a=unique(root+"paired_total",profile=profile,y=m)
        return [mname[m],a["x_only"],a["y_only"],pp(a["win_delta"]),ci(a),count(a["action_different"]),a["same_digest"]]
    def single(l):
        rows=[unique(root+"paired_lag",profile=profile,y=m,lag=l) for m in others[:2]]
        return [fmt(l/10,1),rows[0]["x_wins"],rows[0]["y_wins"],rows[1]["y_wins"],pp(rows[1]["win_delta"]),ci(rows[1])]
    page("在相同调度下，胜率相差几局？","K　·　控制器配对",
         "只看新图，所有行共用持续复查、相同延迟和回退规则。每行 1,152 局，同一评分版跨行引用。固定提议的脚本在等待和回退时也会用到规则。","K/derived/rates、paired_total、paired_lag、budget　·　研究记录 47",
         table(["方法","胜","平","负","胜率","95% 描述区间","终局均分"],[row(m) for m in ["v9e",*others]],(0,),cls="narrow",
            cap="终局分数为蓝红生命差加控制分。按游戏条件判胜负。所有胜率的分母保留平局。"),
         h("五项评分减各对照"),
         table(["对照","仅评分胜","仅对照胜","差值","95% 描述区间","动作不同","摘要相同"],[pair(m) for m in others],(1,),cls="narrow",
              cap="差值为胜率差，单位百分点。动作不同指至少一处实际动作编码不同。轨迹摘要相同不等于所有提议都相同。"),
         h("分开查看三档延迟，每格 384 局"),
         table(["延迟秒","评分胜","旧版胜","同调度规则胜","评分减规则","95% 描述区间"],[single(l) for l in LAGS],cls="narrow"),
         p(f"K 单列成本。{count(budget_item['requests'])} 次队伍模型请求，{count(budget_item['inferences'])} 次底层生成，{count(budget_item['tokens'])} 个词元。另有 {count(budget_item['warm_inferences'])} 次热身生成。"),
         note("与旧版相比，F 新图领先 10 局，在 K 新图落后 48 局。与同调度规则相比，两批分别少赢 8 局和 10 局。评分缓解了标签集中，未带来稳定的胜率优势。",True),cls="tight")

def precision():
    loc="L/derived/"
    dnames={"direct0":"直接 · 整数","direct1":"直接 · 小数","numeric0":"去分档 · 整数","numeric1":"去分档 · 小数","full":"完整评分"}
    def request(t):
        def high(m):return zname[t[m+"_main"]]+" "+pct(t[m+"_share"],1)
        return [t["stage"],t["id"],frac(t["n"],t["total"]),high("v3"),high("v9e"),high("rule"),count(t["agree"])]
    def profile(m):
        t=unique(loc+"total",mode=m)
        return [dnames[m],t["unique"],*[t[k] for k in POSTURES],pct(t["dominant"]),t["rule_same"]]
    def contrast(r):
        def simple(a):return dnames[a].split(" · ")[0]
        return [simple(r["x"]) if r["x"]!="full" else "增加分档",r["changed"],r["action_changed"],r["higher"],r["same"],r["lower"],fmt(r["mean_score_delta"],3)]
    page("显示精度能解释多少标签偏好？","L　·　同一局面的补充诊断",
         "从同一前史上配对两版请求，再把相同的 432 个局面交给模型重复判断。每次仅改变队间距、区距和间距缩短量的显示精度，或单独加入分档。","L/derived/prefixes/total、total、total_pairs、states　·　研究记录 50",
         h("实战中，同一时刻两版各自倾向哪一项？"),
         table(["批次","请求","匹配 / 全部","旧版最高","评分最高","即时规则最高","同选"],[request(r) for r in readback(loc+"prefixes/total")],(1,3),cls="narrow",
           cap="两图合计。匹配要求共享观测、前史、动作到请求之前均相同。同选指两版模型提出相同标签。即时规则对同一状态直接求值。"),
         h("固定 I 的 432 个状态，逐一重问"),
         table(["条件","独特输入","围合","推进","侧移","固守","后撤","最大份额","同规则"],[profile(m) for m in dnames],(1,4),cls="narrow",
           cap="直接法使用原 v3 示例。去分档法使用五项独立评分，去掉状态所属档位的文字，保留数值和历史。完整评分同时使用一位小数与人工分档。"),
         h("小数减整数，以及完整评分减去分档小数"),
         table(["变化","改选","动作不同","较高","持平","较低","短窗均差"],[contrast(r) for r in readback(loc+"total_pairs")[:3]],cls="narrow",
           cap="使用 E 的同起点分支，首步动作按五人编码比较。分数是最多 2.5 秒后的局部读数。未新增对局。"),
         note("旧版改用一位小数后推进更多。评分版保持数值不动，加入人工分档就有 359 条改选。短窗分数不代表整局胜负。",True),cls="tight")

if __name__=="__main__":
    early();integration();requery();crossed();wall();scarcity();wording();followup();priming()
    validation_plan();validation_gates();validation_model();validation_match();precision();reproduce()
    need(len(pages)==25,"report length")
    typeset(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"phase2/book.html")
