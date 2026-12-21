"""A1. Cross receipt-identical local vs scored decisions with the same visible rule bonus."""
from base4 import *
from bridge4 import Crossing
from relay import matrix,collect,dispatch
from choice import paths,reread,export
from wire4 import read_batch

A1=1030000
PAIRS=COMPARE+[(S1,F0)]
def schedule(stage='A1'):
    need(stage=='A1','panel id')
    jobs=matrix(stage,A1,64,[F1,S0,S1,F0])
    require_equal((len(jobs),sum(map(size_k,jobs))),(192,9216),'size')
    require_equal(Counter((j['kind'],i%4) for i,j in enumerate(jobs)),
                  Counter({(k,p):12 for k in LABELS for p in range(4)}),'presentation balance')
    require_equal({k for j in jobs for k in j['arms']},{'Shield'},'gate')
    zone=set(range(A1,A1+64))
    for f in sorted(D.glob('*/schedule.json')):
        tasks=load(f)
        if not isinstance(tasks,list):continue
        for t in tasks:
            if isinstance(t,dict) and isinstance(t.get('start'),int):
                need(zone.isdisjoint(range(t['start'],t['start']+t.get('n',1))),'overlap '+f.parent.name)
    return jobs

def first(src,out,tasks,policy,comparisons):
    require_equal(load(src/'schedule.json'),tasks,'schedule')
    block=tasks[0]['block'];design=[t for t in tasks if t['block']==block]
    g=[];ev=[];cpu=[];batches=[]
    for t in design:
        a,b,_,c,d=read_batch(src/location(t),t,src.is_relative_to(ROOT/'runs'),policy)
        g.extend(a);ev.extend(b);cpu.extend(c);batches.append(d)
    export(out,g,ev,cpu,batches)
    reread(out,src,design,ev)
    paths(out,src,design,g,ev,comparisons)
    print('checked first block',len(g),'games',len(ev),'requests',sum(1 for _ in records(out,'paths')),'path pairs')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','first','check'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    a=p.parse_args();design=schedule();policy=Crossing()
    if a.action=='first':first((a.source or P/'A1').resolve(),fresh(a.out),design,policy,PAIRS)
    elif a.action=='collect':
        confirm=load(P/'check1/derived/summary.json')
        need(confirm['labels_equal']==64 and confirm['score_change_max']<1e-6,'score verification')
        collect(a.out,design,policy,dispatch)
    else:print('schedule',len(design),sum(map(size_k,design)),'commitment',policy.receipt['binary'])
