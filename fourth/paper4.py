"""Editable HTML, shared text styles, selectors and data-bound figures for the printed dossier."""
from evidence4 import *
from report3 import cell,cols,stats,tab
from html import escape
from functools import lru_cache

SITE=ROOT/'phase4'
A='A　纯状态策略的优势'
B='B　战术场景中的模型增量'
C='C　跨地图迁移'
O='实验设计'
D4='复核与限制'
SECTIONS={O:'01',A:'02',B:'03',C:'04',D4:'05'}
CTXS=dict(Distress='承压',Lead='大幅领先',Approach='远距接敌',Cover='近处防护',Close='近战',Mid='中距争夺')
NAMES={**SHORT,**dict(v9e='原始五问',ScorePair='五问校准',SnapRule='可见规则',OnlyPush='持续推进',OnlyHold='持续固守',
    OnlyRetreat='持续撤退',OnlySurround='持续包围',OnlyFlank='持续侧翼',FirstBonus='仅首次',LaterBonus='仅后续',OtherBonus='非固守加分',
    HoldBonus='固守加分',SequenceRaw='借序列·五问',SequenceS0='借序列·S0',SequencePlus='借序列·S+',SequencePair='借序列·校准',
    LocalMix='规则历史 0',LocalMixRule='规则历史 +',Lex='阈值 0',LexRule='阈值 +',Placebo='无关分值 0',PlaceboRule='无关分值 +',
    MapF='读图 F',GuardMapF='读图适配 F',GuardF='适配 F',GuardS='适配 S',HardF='保留固守 F',HardS='保留固守 S',StrongS='强保护 S',Multi='多图基础',Resource='资源特征',Spatial='空间特征',
    Surround='包围',Push='推进',Flank='侧翼',Hold='固守',Retreat='撤退',Rule='规则',Route='按资源分流')}
M4=dict(base='原图',thin='稀缺',p16d90='主图',p8d75Inner='内移',p4d70Bend='后撤',p16d90Delta='前突 90',p16d55Delta='前突 55',p16d90Deep='纵深',p6d70Stagger='错位')
ENEMIES=dict(Aggressive='进攻',Evasive='回避',Balanced='均衡',Counter='反制')

def cn(key):
    if key in NAMES:return NAMES[key]
    for name in CTXS:
        if key in (name+'Only',name+'Rule'):return CTXS[name]+(' +' if key.endswith('Rule') else ' 0')
    for k,tag in [('Book','查表'),('Proxy','代理'),('Mean','均值')]:
        if key.startswith(k):return tag+'·'+cn(key[len(k):])
    return key

def n(v):return f'{int(v):,}' if v is not None else '缺'
def f(v,p=2):return f'{float(v):,.{p}f}' if v is not None else '未达'
def sign(v,p=2):return f'{float(v):+,.{p}f}' if round(float(v),p)!=0 else f(0,p)
def pct(v,p=2):return f'{float(v):.{p}%}' if v is not None else '缺'
def pp(v,p=2):return sign(float(v)*100,p)
def pval(v):return '<0.0001' if v<.0001 else f(v,4)
def label(r):return cn(r['label'])+' - '+cn(r['ref'])
def interval(r,tag='',d=2,scale=100):
    return '['+', '.join(sign(r[tag+k]*scale,d) for k in ('lo','hi'))+']'
def get(rs,**where):
    found=[r for r in rs if all(r[k]==v for k,v in where.items())]
    need(len(found)==1,'expected one row '+str(where)+' got '+str(len(found)))
    return found[0]
@lru_cache(maxsize=150)
def data(key):return rows(key)
def value(key,**where):return get(data(key),**where)
def compare4(key,k,b,**where):return value(key,label=k,ref=b,**where)
def gp(stage,k,**terms):return value(stage+'/derived/groups',label=k,**terms)
def box(s,kind='note'):return f'<div class="{kind}"><p>{s}</p></div>'
def h(t):return '<h2>'+t+'</h2>'
def p(t,kind=''):return f'<p class="{kind}">{t}</p>'
def small(t):return p(t,'small')
def heading(a,b):return f'<div class="figure-title"><b>{a}</b><span>{b}</span></div>'
def digit(x):return f'{x:.3f}'.rstrip('0').rstrip('.')
def text_at(x,y,t,size=13,anchor='start',color='#254653',bold=False):
    return f'<text x="{digit(x)}" y="{digit(y)}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{600 if bold else 400}">{cell(t)}</text>'
def chart(name,H,pieces,width=674):
    return f'<figure class="chart"><svg role="img" aria-label="{escape(name,quote=True)}" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {H}">'+''.join(pieces)+'</svg></figure>'
def dotrows(entries,unit='百分点',scale=100,step=30,labels='策略差',precision=2,colors=False):
    """Entries are (title, delta, lower, upper[, adjusted probability])."""
    entries=list(entries)
    need(len({len(x) for x in entries})==1,'common columns for effect plot')
    has_p=len(entries[0])==5
    left=164;right=409 if has_p else 463
    maximum=max(.01,max(abs(v*scale) for z in entries for v in z[1:4]))
    order=10**math.floor(math.log10(maximum))
    cap=math.ceil(maximum/order*2)/2*order
    pos=lambda x:left+(right-left)*(.5+.5*x/cap)
    H=55+len(entries)*step;end=H-24
    out=[text_at(2,15,labels,12.5,color='#4b646e'),text_at(592 if has_p else 671,15,'差值及 95% 区间（'+unit+'）',12.5,'end','#4b646e')]
    if has_p:out.append(text_at(671,15,'Holm p',12.5,'end','#4b646e'))
    for j in [-2,-1,0,1,2]:
        x=pos(cap*j/2)
        out.append(f'<path d="M{x} 24V{end}" stroke="{("#8aa39f" if not j else "#d8e5e1")}" stroke-width="{(1.45 if not j else .9)}"/>')
        if j%2==0:out.append(text_at(x,H-6,digit(cap*j/2),12,'middle','#547270'))
    for i,(title,delta,a,b,*rest) in enumerate(entries):
        need(a<=b and all(math.isfinite(v) for v in [delta,a,b]),'finite interval')
        y=24+step*(i+.5)
        col='#3f6580'
        direct=(rest and rest[0]<.05) or colors
        if direct and a>0:col='#067260'
        if direct and b<0:col='#9b4413'
        l,r,m=(pos(v*scale) for v in (a,b,delta))
        out.extend([text_at(2,y+4,title,13),
         f'<path d="M{l} {y}H{r} M{l} {y-4.5}v9 M{r} {y-4.5}v9" stroke="{col}" stroke-width="2"/>',
         f'<circle cx="{m}" cy="{y}" r="4.6" fill="{col}" stroke="white"/>',
         text_at(592 if has_p else 671,y+4,sign(delta*scale,precision)+'  ['+sign(a*scale,precision)+', '+sign(b*scale,precision)+']',13,'end',col)])
        if rest:out.append(text_at(671,y+4,pval(rest[0]),13,'end',col))
    return chart(labels+'，'+unit,H,out)

def effect(title,r,tag='',adjusted=None):
    return (title,*[r[tag+k] for k in ('delta','lo','hi')],*([adjusted] if adjusted is not None else []))

PAGES=[]
def page(group,key,tag,title,lead,body,sources,style=''):
    need(key not in [x['key'] for x in PAGES],'page ids')
    PAGES.append(dict(group=group,key=key,tag=tag,title=title,lead=lead,body=body,sources=sources,style=style))

def emit(target,check=False):
    total=len(PAGES);parts=[]
    need(total>0,'pages')
    for i,q in enumerate(PAGES,1):
        tag=q['group']
        parts.append(f'''<article id="{q['key']}" class="{q['style']}">
<header><span><i></i>实时战术 NPC　/　第四阶段</span><span>{tag}</span></header>
<main><p class="cap">{q['tag']}</p><h1>{q['title']}</h1><p class="lead">{q['lead']}</p>
{q['body'].strip()}</main>
<footer><span>{q['sources']}</span><strong>{i:02d}　/　{total:02d}</strong></footer></article>''')
    css=(SITE/'paper.css').read_text(encoding='utf8')
    html='''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>实时战术 NPC 的状态决策、语言模型增量与地图迁移 | 第四阶段实验报告</title>
<style>'''+css+'</style></head><body>\n'+'\n'.join(parts)+'\n</body></html>\n'
    if check:require_equal(html,target.read_text(encoding='utf8'),'print source')
    else:
        target.parent.mkdir(exist_ok=True,parents=True)
        target.write_text(html,encoding='utf8',newline='\n')
    print('REPORT',target,total,'sheets',now(),flush=True)
