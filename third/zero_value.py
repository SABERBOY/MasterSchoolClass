"""Z. One frozen state ablation and a deployment comparison, each on the same 64 new starts."""
from economy import *
from overview import MAIN_RUNS
MATCHED='StateLikeFusion'
METHODS=['Fusion',MATCHED,'State','Route65']
PRIMARY=[('Fusion',MATCHED),('Route65','State')]
COMPS=PRIMARY+[('Fusion','State'),('State',MATCHED),('Route65','Fusion'),('Route65',MATCHED)]
FIRST=1023000
TARGET=D/'Z'

def schedule():
    tasks=matrix('Z',FIRST,64,METHODS)
    require_equal((sum(map(size_k,tasks)),len(tasks)),(9216,192),'replication size')
    require_equal(Counter((t['kind'],j%4) for j,t in enumerate(tasks)),Counter({(k,p):12 for k in METHODS for p in range(4)}),'rotation')
    zone=set(range(FIRST,FIRST+64))
    for stage in MAIN_RUNS:
        if stage=='Z':continue
        for t in load(D/stage/'schedule.json'):
            need(not zone.intersection(range(t['start'],t['start']+t['n'])),'no train/test reuse')
    return tasks

def verify_models():
    policy=Budget()
    state,peer,fuse=[policy.frozen(k) for k in ['State',MATCHED,'Fusion']]
    require_equal(state,dict(peer,prior=.02),'state controls differ only by fixed prior')
    require_equal((fuse['prior'],fuse['method']),(peer['prior'],peer['method']),'matched penalty and prior')
    require_equal((peer['method'],peer['prior']),('ridge01',0.),'original settings')
    models={}
    for k in METHODS:
        ref=D/('P2' if k=='Route65' else 'N2')
        t=next(t for t in load(ref/'schedule.json') if t['kind']==k)
        props=policy.properties(k);z=load(ref/location(t)/'plan.json')
        require_equal({x:z[x] for x in props},props,k+' frozen')
        policy.check_plan(z)
        models[k]=dict(**props,bridge=z['bridge'],assembly=z['assembly'])
    return models

def check_execution(g,events,full=True):
    for k in METHODS:
        v=[x for x in g if x['label']==k]
        require_equal(len(v),2304 if full else 48,'panel')
        require_equal(len({(x['scene'],x['lag'],x['seed'],x['opponent']) for x in v}),len(v),'pair keys')
        counts={x['invocations'] for x in events if x['label']==k}
        require_equal(counts,{0,5} if k=='Route65' else {5} if k=='Fusion' else {0},'paid branches')
        need(all(x['arm']=='Shield' and x['profile']==MAIN and x['E2']==x['continued_bad']==0 for x in v),'execution')
        if k in ('State',MATCHED):need(not sum(x['tokens'] for x in v),'local only')

def first_block(src,out):
    plan=schedule();tasks=plan[:4];policy=Budget()
    require_equal(load(src/'schedule.json'),plan,'same schedule')
    g=[];ev=[];cpu=[];batches=[]
    for t in tasks:
        a,b,_,c,d=read_batch(src/location(t),t,src.resolve()!=TARGET.resolve(),policy)
        g.extend(a);ev.extend(b);cpu.extend(c);batches.append(d)
    check_execution(g,ev,False)
    export(out,g,ev,cpu,batches)
    reread(out,src,tasks,ev)
    paths(out,src,tasks,g,ev,COMPS)
    print('verified first',len(g),len(ev),'calls and',sum(1 for _ in records(out,'paths')),'paths')

def tests(d):
    rs=list(records(d,'tests'));need(len(rs)==6,'six adjustments')
    result=[]
    for a,b in PRIMARY:
        totals,=[x for x in records(d,'pairs') if (x['label'],x['ref'])==(a,b)]
        effect,=[x for x in rs if (x['label'],x['ref'],x['metric'],x['units'])==(a,b,'win','scene')]
        require_equal((int(totals['pairs']),int(totals['scenes']),int(effect['n'])),(2304,64,64),'independent clusters')
        good=float(totals['win_lo'])>0 and float(effect['holm'])<.05
        poor=float(totals['win_hi'])<0 and float(effect['holm'])<.05
        result.append(dict(label=a,ref=b,**{k:totals[k] for k in ['gain','loss','win_delta','win_lo','win_hi']},holm=effect['holm'],
                           evidence='positive' if good else 'negative' if poor else 'insufficient'))
    return result

def audit(out,source,keep):
    tasks=schedule();src=source or TARGET
    locked=verify_models()
    contrasts={pair:['win','advantage'] for pair in PRIMARY}
    g,ev=report(src,out,tasks,COMPS,Budget(),primary=contrasts,fields=ECON,deep=bool(source))
    check_execution(g,ev)
    d=out/'derived';write(d/'config.json',locked)
    for t in tasks:
        p=load(src/location(t)/'plan.json')
        require_equal({k:p[k] for k in locked[t['kind']]},locked[t['kind']],'same binary')
    table(d/'savings.csv',list(relative(g)))
    results=tests(d);table(d/'evaluation.csv',results);print('Z',results,flush=True)
    if keep:
        need(source is not None,'collect first')
        publish(src,out,TARGET,tasks)
    elif not source:equivalent(d,TARGET/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['plan','collect','first','report'])
    p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');p.add_argument('--source',type=Path)
    a=p.parse_args();design=schedule();models=verify_models()
    if a.action=='plan':
        out=fresh(a.out);write(out/'schedule.json',design);write(out/'config.json',models)
        print('verified Z schedule',len(design),list(models))
    if a.action=='collect':collect(a.out,design,Budget(),dispatch)
    if a.action=='first':first_block(a.source or TARGET,fresh(a.out))
    if a.action=='report':audit(fresh(a.out),a.source,a.keep)
