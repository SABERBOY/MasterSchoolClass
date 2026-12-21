"""Registered map trials, old and held maps, fixed action families. No test-map selection."""
from geo_policy import *
from disclose import ADDED,Disclosure
from atlas_batch import dispatch4,read4,collect4
from trial import collect
from local_history import allocations,local_cases
from reduce3 import export,publish

DESIGN={
    'C0':(1040000,4,4,TRAINERS,TRAIN_MAPS),
    'C1':(1041000,32,8,TRAINERS,TRAIN_MAPS),
    'C2':(1042000,32,8,QUALIFY,TRAIN_MAPS),
    'C3local':(1043000,32,8,ZERO,EVAL_MAPS),
    'C3real':(1043000,32,4,ASK,EVAL_MAPS),
    'C7':(1043000,32,4,ADDED,EVAL_MAPS)}
TOTALS=dict(C0=1440,C1=11520,C2=69120,C3local=80640,C3real=20736,C7=16128)

def panels(stage):
    start,n,_,labels,maps=DESIGN[stage]
    return [(label,m) for label in labels for m in maps if label!='HardF' or m in HELD]

def tasks(stage):
    start,n,w,labels,maps=DESIGN[stage]
    jobs=allocations(stage,start,n,w,labels,maps)
    for t in jobs:
        if t['kind']=='HardF':t['profiles']=[k for k in t['profiles'] if k in HELD]
    check=Counter()
    for t in jobs:
        for h in t['profiles']:check[t['kind'],h]+=t['n']*12
    require_equal(check,Counter({k:n*36 for k in panels(stage)}),'panel counts')
    require_equal(sum(map(size_k,jobs)),TOTALS[stage],'declared size')
    require_equal(len(jobs),len(set(map(location,jobs))),'schedule keys')
    return jobs

def source_lanes(stage):
    need(stage in ('C0','C1','C2'),'local source batches only')
    plan=tasks(stage)
    groups=[[t for t in plan if t['seed']==s] for s in SEEDS]
    width=len(DESIGN[stage][3])
    for lane in groups:
        require_equal(len(lane),(1 if stage=='C0' else 4)*width,'development blocks per seed')
        for j in range(0,len(lane),width):
            block=lane[j:j+width]
            name=block[0]['block']
            require_equal(block,[t for t in plan if t['block']==name],'preserve all rotations')
    require_equal({location(t) for lane in groups for t in lane},{location(t) for t in plan},'one copy per batch')
    return plan,groups

def collect_source(stage,folder):
    """Run complete, ordered CPU blocks concurrently across seeds. No shared policy instance."""
    from concurrent.futures import ThreadPoolExecutor
    from trial import check_bridge,sha,BRIDGE
    plan,groups=source_lanes(stage)
    check_bridge(sha(BRIDGE))
    root=folder.resolve()
    if not root.exists():fresh(root);write(root/'schedule.json',plan)
    require_equal(load(root/'schedule.json'),plan,'unchanged source protocol')
    positions={location(t):j for j,t in enumerate(plan,1)}
    def execute(index):
        policy=Geo(stage,18540+index)
        for job in groups[index]:
            need(policy.properties(job['kind'])['backend']=='local','no online inference in CPU workers')
            pos=location(job);dest=root/pos
            if (dest/'done.json').exists():continue
            print('LOCAL START',positions[pos],len(plan),pos,policy.port,now(),flush=True)
            dispatch4(dest,job,policy)
            print('LOCAL CHECKED',positions[pos],len(plan),pos,policy.port,now(),flush=True)
    with ThreadPoolExecutor(max_workers=len(groups)) as pool:
        list(pool.map(execute,range(len(groups))))
    # Run the serial collector's normal resume validation over all conditions.
    def missing(*args):raise ValueError('incomplete source block')
    collect(root,plan,None,missing)

def inspect_end(origin,stage,design,g,ev,dest,trial=False):
    start,n,w,methods,maps=DESIGN[stage]
    term=[r for t in design for r in endrows(origin,t)]
    require_equal(check_layout(term),w if trial else n,'distinct starting configurations')
    old={r['layout'] for r in records(P/'A0/derived','terminals')}
    for k,items in DESIGN.items():
        if items[0]>=start:continue
        file=P/k/'derived'
        if file.exists():old.update(r['layout'] for r in records(file,'terminal'))
    need(old.isdisjoint(r['layout'] for r in term),'overlap with earlier maps')
    idx={(r['episode'],r['label']):r for r in term}
    need(len(term)==len(idx)==len(g)==sum(map(size_k,design)),'terminal keys')
    for r in g:
        y=idx.pop((r['episode'],r['label']))
        for k in ('result','digest','ticks','scene','seed','opponent','profile','lag','finish'):require_equal(r[k],y[k],'endpoint '+k)
        need(abs(r['advantage']-y['advantage'])<1e-4,'score')
        need(r['E2']==r['continued_bad']==0 and r['arm']=='Shield','execution contract')
        require_equal(tuple(map(int,y['pads'].split())),resources(r['profile'])[0],'resources')
    need(not idx,'endpoint missing')
    by=grouped(g,['label','profile'])
    if not trial:
        require_equal(set(by),set(panels(stage)),'panel names')
        for key,v in by.items():
            require_equal(len(v),n*36,'panel size')
            keys={(r['scene'],r['seed'],r['lag'],r['opponent']) for r in v}
            require_equal(keys,set(itertools.product(range(start,start+n),SEEDS,LAGS,OPP)),'crossed factors')
    for e in ev:
        ask=e['label'] in ASK+ADDED and e['source']!='Protect'
        require_equal(e['invocations'],5 if ask else 0,'invocations')
        need((e['tokens']>0)==ask,'tokens')
        if e['source']=='Protect':need(not e['no_pad'] and e['tag']=='Hold','intervention')
        if e['label']==RULE:require_equal(e['tag'],e['snap_rule'],'local rule')
        if e['label']==PUSH:require_equal(e['tag'],'Push','fixed posture')
        if e['label'] in DIRECT:require_equal(e['source']=='Base',bool(e['no_pad']),'empty charges fallback')
    table(dest/'terminal.csv',term)
    return term

def routing(ev):
    guard=[r for r in ev if r['source']=='Protect']
    return dict(requests=len(ev),protected=len(guard),used=sum(v['executed'] for v in guard),
        no_pad=sum(e['no_pad'] for e in ev),fallback=sum(e['source']=='Base' for e in ev),
        generated=sum(e['invocations']>0 for e in ev),calls=sum(e['invocations'] for e in ev),
        tokens=sum(e['tokens'] for e in ev),unapplied=sum(e['tokens'] for e in ev if not e['executed']),
        hold=sum(e['tag']=='Hold' for e in ev),hold_used=sum(e['tag']=='Hold' and e['executed'] for e in ev),
        rule_hold=sum(e['snap_rule']=='Hold' for e in ev))

def qualify(g,ev):
    rooms=grouped(g,['label','profile'])
    def wins(label,m):return sum(r['result']==1 for r in rooms[label,m])
    criterion=[]
    for key in OPTIONS:
        k=key+'S'
        effect={h:wins(k,h)-wins(S0,h) for h in TRAIN_MAPS}
        n=len(rooms[k,TRAIN_MAPS[0]]);require_equal(n,1152,'qualification size')
        triggers=sum(e['label']==k and e['source']=='Protect' for e in ev)
        unsafe=sum(r['E2']+r['continued_bad'] for r in g if r['label']==k)
        criterion.append(dict(method=key,eligible=min(effect.values())*100>=-2*n and unsafe==0,
             net=effect,sample=n,mean=sum(effect.values())/n/len(effect),worst=min(effect.values())/n,
             sum_wins=sum(effect.values()),worst_wins=min(effect.values()),triggers=triggers,invalid=unsafe))
    eligible=[c for c in criterion if c['eligible']]
    best=max(eligible,key=lambda c:(c['sum_wins'],c['worst_wins'],-c['triggers'],-OPTIONS.index(c['method']))) if eligible else None
    return dict(chosen=best['method'] if best else OPTIONS[0],passed=best is not None,criteria=criterion)

def review(stage,out,source,keep=False,trial=False):
    design=tasks(stage)
    origin=source or P/stage
    require_equal(load(origin/'schedule.json'),design,'declared map schedule')
    live=source is not None
    if trial:
        need(live and not keep,'technical preflight')
        design=design[:len(DESIGN[stage][3])]
    geo=Disclosure() if stage=='C7' else Geo(stage)
    dest=out/'derived'
    g=[];ev=[];cpu=[];batch=[];cases=[]
    for i,t in enumerate(design):
        place=origin/location(t)
        a,b,_,c,d=read4(place,t,live,geo)
        if stage=='C1':
            lookup={(e['episode'],e['id']):e for e in b}
            for x in local_cases(place,t,b,AtlasTrace):
                e=lookup[x['episode'],x['id']]
                cases.append(dict(**x,collector=t['kind'],**{f:e[f] for f in EXTRA}))
        g+=a;ev+=b;cpu+=c;batch.append(d)
        if (i+1)%10==0:print('LOADED',i+1,len(design),len(g),len(ev),now(),flush=True)
    need(len(ev)==sum(r['issued'] for r in g),'complete events')
    term=inspect_end(origin,stage,design,g,ev,dest,trial)
    export(dest,g,ev,cpu,batch)
    aggregate(dest,'routing',ev,routing,{'':'profile label','_lag':'profile label lag'})
    write(dest/'audit.json',dict(stage=stage,assembly=assembly4(),receipt=normhash(geo.directory/'receipt.json'),
       schedule=normhash(origin/'schedule.json'),scenes=check_layout(term),preliminary=trial,
       invocations=sum(e['invocations'] for e in ev),tokens=sum(e['tokens'] for e in ev),
       E2=sum(x['E2'] for x in g),continued_bad=sum(x['continued_bad'] for x in g)))
    if trial:
        print('TECHNICAL',stage,len(g),len(ev),len(cases),now(),flush=True);return
    from controls3 import adaptation,variation
    adaptation(dest,g);variation(dest,g)
    if stage=='C1':
        from c_fit import resolve
        resolve(out,cases,ev,live)
    if stage=='C2':
        assessment=qualify(g,ev)
        write(dest/'selection.json',assessment)
        print('SOURCE ONLY CHOICE',assessment,flush=True)
    if keep:
        need(live,'live data required')
        publish(origin,out,P/stage,design,stage=='C1')
    else:equivalent(dest,P/stage/'derived')
    print('COMPLETE',stage,len(g),len(ev),len(cases),now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['collect','audit'])
    p.add_argument('stage',choices=list(DESIGN));p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--first',action='store_true')
    p.add_argument('--by-seed',action='store_true',help='C0/C1/C2 only. One CPU-only worker per frozen micro-policy')
    a=p.parse_args()
    if a.by_seed:
        need(a.job=='collect','collection only')
        collect_source(a.stage,a.out)
    elif a.job=='collect':
        policy=Disclosure() if a.stage=='C7' else Geo(a.stage,18483 if a.stage=='C3real' else 18482)
        collect(a.out,tasks(a.stage),policy,dispatch4)
    else:review(a.stage,fresh(a.out),a.source,a.keep,a.first)
