"""A1. Locked full-loop factorial. No selection of policies on these outcomes."""
from a_run import *
from choice import FIELDS
from wire4 import report
from reduce3 import publish
from effects import get_pairs,clusters,diff
from bridge4 import evaluated

def cross(rows,pairs):
    a,b=pairs
    t,u=[matched(rows,x,y) for x,y in pairs]
    require_equal([x['episode'] for x,_ in t],[x['episode'] for x,_ in u],'cross cells')
    for f in ('win','advantage','hp','control','ticks'):
        v=diff(clusters(t,f));w=diff(clusters(u,f))
        yield dict(metric=f,label=a[0]+'-'+a[1],ref=b[0]+'-'+b[1],**estimate(v-w))

def primary(dest,g,ends,comparisons,interaction):
    tests=[]
    check=list(get_pairs(g,comparisons,('win','advantage'),tests=tests,
                         primary={p:('win','advantage') for p in comparisons}))
    h=list(cross(ends,interaction))
    table(dest/'interaction.csv',h)
    f=h[0]
    tests.append(dict(profile=MAIN,label=f['label'],ref=f['ref'],metric='win',test='Wilcoxon',units='scene',
           n=f['scenes'],nonzero=f['nonzero'],estimate=f['delta'],p=f['p']))
    require_equal(len(tests),len(comparisons)*3+1,'test family')
    table(dest/'tests.csv',holm(tests))
    decisions=[]
    for z in tests:
        if z['units']!='scene':continue
        if z['label']==f['label']:u=f
        else:
            r,=[r for r in check if (r['label'],r['ref'])==(z['label'],z['ref'])]
            u={s:r[z['metric']+'_'+s] for s in ('delta','lo','hi')}
        need(abs(z['estimate']-u['delta'])<1e-9,'balanced estimand')
        good=z['holm']<.05 and u['lo']>0
        poor=z['holm']<.05 and u['hi']<0
        decisions.append(dict(**z,lo=u['lo'],hi=u['hi'],evidence='positive' if good else 'negative' if poor else 'insufficient'))
    table(dest/'decisions.csv',decisions)
    for q in decisions:print(q['label'],q['ref'],q['metric'],q['estimate'],q['holm'],q['evidence'])

def validation(src,dest,tasks,g,ev,labels,scenes,scored=(F0,F1),maps=(MAIN,)):
    ends=[r for t in tasks for r in endrows(src,t)]
    require_equal(check_layout(ends),scenes,'unique layouts')
    old={x['layout'] for x in records(P/'A0/derived','terminals')}
    need(old.isdisjoint(x['layout'] for x in ends),'historical duplicate')
    table(dest/'terminal.csv',ends)
    idx={(r['episode'],r['label']):r for r in ends}
    require_equal(len(idx),len(g),'end keys')
    for r in g:
        y=idx.pop((r['episode'],r['label']))
        for k in ('result','digest','ticks','scene','seed','opponent','profile','lag','finish'):require_equal(r[k],y[k],'endpoint '+k)
        need(abs(r['advantage']-y['advantage'])<1e-4,'score')
        need(r['E2']==r['continued_bad']==0 and r['arm']=='Shield','execution contract')
    need(not idx,'missing end')
    for k in labels:
        for m in maps:
            v=[x for x in g if x['label']==k and x['profile']==m]
            require_equal(len(v),36*scenes,'arm sample')
            require_equal(len(set((x['scene'],x['seed'],x['lag'],x['opponent']) for x in v)),len(v),'design')
        rates={e['invocations'] for e in ev if e['label']==k}
        require_equal(rates,{5} if k in scored else {0},'generation count')
    require_equal(len(g),len(maps)*scenes*36*len(labels),'panel')
    return ends

def run(src,out,keep):
    origin=src or P/'A1';design=schedule();p=Crossing()
    dest=out/'derived'
    g,ev=report(origin,out,design,PAIRS,p,fields=FIELDS,deep=bool(src))
    ends=validation(origin,dest,design,g,ev,LABELS,64)
    primary(dest,g,ends,COMPARE,[(F1,S1),(F0,S0)])
    table(dest/'breakdown.csv',contrasts(ends,PAIRS))
    signatures={}
    for k in LABELS:signatures[k]=p.properties(k)
    write(dest/'config.json',dict(methods=signatures,schedule=normhash(origin/'schedule.json'),
          parity=normhash(P/'bridge/receipt.json'),preflight=normhash(P/'check1/derived/summary.json')))
    if keep:
        need(src is not None,'raw required')
        publish(origin,out,P/'A1',design)
    elif (P/'A1/derived').is_dir():equivalent(dest,P/'A1/derived')
    print('COMPLETE',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(a.source,fresh(a.out),a.keep)
