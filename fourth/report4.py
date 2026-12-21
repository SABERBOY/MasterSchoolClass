"""Single print source for the fourth-stage study. Print it with fourth/print4.cjs."""
from paper4 import *
import paper_a as why
import paper_b as when
import paper_c as transfer
import paper_d as final
import paper_o as setup
from argparse import ArgumentParser

def common():
    setup.design();setup.methods();setup.inference();setup.clocks()
    why.historical();why.fixed();why.order()
    why.factorial();why.mechanics();why.opening()
    why.recalibration();why.donors();why.scores()
    why.timing();why.training();why.history_pair()
    why.draws();why.pooled();why.accounting()
    when.information();when.treatment()

def tactics():
    when.overall();when.targeted_results();when.activation();when.single_action()
    when.replacing();when.replacement_results();when.phrasing()
    when.opening_replication();when.rule_replication();when.stored();when.reuse();when.strongest()

def cover(assembled):
    ranges={}
    for j,item in enumerate(assembled,2):
        ranges.setdefault(item['group'],[]).append((j,item['key']))
    headline='实时战术 NPC 的决策与迁移<br>纯状态策略与大语言模型的对照'
    lead='什么让纯状态策略赢得更多？哪些战术情境值得实时询问模型？当防护点换了位置、强度或容量，原有决策还能保留多少效果？'
    contents=[
        ('导读','研究结论','本阶段的证据和边界'),
        (O,'实验设计','配对单位、实际动作、时钟与成本'),
        (A,'A　机制','规则加分、实时匹配、训练历史与时机'),
        (B,'B　战术','六种情境、独立贡献与本地替代'),
        (C,'C　跨图','源图选型、留出验证、布局与资源复验'),
        (D4,'复核与限制','计数拆解、可复现证据与适用范围')]
    toc=[]
    for tag,title,txt in contents:
        if not tag in ranges:continue
        v=ranges[tag]
        start,key=v[0];end=v[-1][0]
        span=f'{start:02d} – {end:02d}' if start!=end else f'{start:02d}'
        toc.append(f'<a class="line" href="#{key}"><b>{title}</b><span>{txt}</span><strong>{span}</strong></a>')
    body='<div class="badge"><p><b>研究范围　</b>5 对 5 实时对抗　/　行为树与 PPO 微控　/　异步战术提议</p><p>保留三份微策略、四类对手和三档延迟，每个受控开局交叉 36 个条件。使用同一执行门控，逐项核对从提议、送达到首次实际执行的路径。</p></div>'
    body+=h('阅读路径')+'<div class="toc">'+''.join(toc)+'</div>'
    body+=h('论文题目')
    body+=p('Delay-Aware Asynchronous Large Language Model and Behavior Tree/Reinforcement Learning Coordination for Real-Time Tactical NPCs','small')
    body+=small('本册记录第四阶段开发实验。详细命令、异常与复跑按实施次序保存。页脚列出对应章节及相对于 proof4 的数据位置。')
    page('硕士论文实验记录','cover','第四阶段　　/　　2026 年 12 月',headline,lead,body,
        '吴昊　　·　　实验开发记录　　/　　从开题方案到逐局核对','cover')

def compile_pages(full=True):
    PAGES.clear()
    if full:overview()
    common()
    if full:tactics()
    transfer.layout()
    if full:principal()
    transfer.field_layout()
    if full:
        additional()
        final.inventory();final.repeated();final.safety();final.openings()
    final.constraints()
    cover(PAGES.copy())
    PAGES.insert(0,PAGES.pop())
    require_equal(len({r['key'] for r in PAGES}),len(PAGES),'page ids')
    if full:require_equal(list(dict.fromkeys(r['group'] for r in PAGES[1:])),['导读',O,A,B,C,D4],'chapters')

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('--check',action='store_true')
    p.add_argument('--preview',type=Path)
    a=p.parse_args()
    if a.preview:
        need(a.preview.resolve().is_relative_to(ROOT/'tmp') and not a.check,'preview under tmp only')
    compile_pages(not a.preview)
    emit(a.preview or SITE/'book.html',a.check)
