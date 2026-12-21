"""Prospective C10 / C11 contrasts. Match full games by starting positions and all treatment factors."""
from route_layout import *
from route_head import CHOOSER
from field_report import COND,SECTIONS
import field_stats as crossed

AXES=('all','cap2_d85','cap2_d65','cap10_d85','cap10_d65','strong','capacity','interaction',
      'strong2','strong10','capacity85','capacity65')
draws=bind(crossed.sample_indices,SEED=96907)
steps=bind(crossed.weight_arrays,sample_indices=draws)
cross_interval=bind(crossed.intervals,weight_arrays=steps)
summands=bind(crossed.cell_slices,SLICES=AXES)
decompose=bind(crossed.decompose,cell_slices=summands)

def schemas(phase):
    if phase=='C10':return ('C10',),tuple(EVAL_MAPS),1043200,96
    require_equal(phase,'C11','study')
    return ROUTES_ALL[1:],tuple(k for g in range(25) for k in keys11(g)),1043300,24

def decision_paths(src):
    by=defaultdict(Counter);seen=set();empty=set()
    for r in records(src,'events'):
        if r['label']!='Route':continue
        k=r['profile'];ep=r['episode'];paid=int(r['invocations'])
        valid=int(r['live_count'])>0;g=int(r['guard_percent'])>=20
        resource=g and valid
        require_equal((r['source'],int(r['no_pad']),paid),('Resource' if resource else 'Plus',int(not valid),0),'visible route')
        if int(r['id'])==1:need(ep not in seen and valid,'initial live point')
        if ep in empty:need(not valid,'no midgame refill')
        z=by[k]
        z['issued']+=1;z['executed']+=int(r['executed'])
        z['opens']+=int(r['id'])==1
        if not valid and ep not in empty:
            empty.add(ep);z['empty_games']+=1
            if g:z['rerouted_games']+=1
        task='resource' if resource else 'exhausted' if g else 'weak'
        z[task]+=1;z[task+'_used']+=int(r['executed'])
        seen.add(ep)
    keys=['opens','issued','executed','empty_games','rerouted_games','resource','resource_used','weak','weak_used','exhausted','exhausted_used']
    for k,z in sorted(by.items()):
        require_equal(z['resource']+z['exhausted']+z['weak'],z['issued'],'all routed')
        require_equal(z['resource_used']+z['weak_used']+z['exhausted_used'],z['executed'],'all used')
        yield dict(profile=k,**{c:z[c] for c in keys})

def load_panel(phase):
    cases,maps,start,n=schemas(phase)
    pos={p:i for i,p in enumerate(maps)}
    places={p:i for i,p in enumerate(COND)}
    shape=(len(LOCAL_ARMS),len(maps),n,36)
    wins=np.full(shape,-1,np.int8);points=np.full(shape,np.nan);finger=np.zeros(shape,np.uint64)
    spawns={};route=[];meta=[];counter=Counter()
    if phase=='C11':register11()
    for stage in cases:
        src=P/stage/'derived';plan=assignments(stage);proof=RECEIPT4 if stage=='C10' else TRANSIT
        require_equal(load(P/stage/'schedule.json'),plan,'frozen trial plan')
        a=load(src/'audit.json')
        require_equal((a['assembly'],a['schedule'],a['receipt']),(load(proof/'build.json')['assembly'],
            normhash(P/stage/'schedule.json'),normhash(CHOOSER/'receipt.json')),'deployment identity')
        need(not any(a[c] for c in ('invocations','tokens','preliminary')),'no model and no subset')
        expected=set(settings(stage)[-1])
        for r in records(src,'terminal'):
            k=r['profile'];s=int(r['scene']);q=(int(r['seed']),r['opponent'],int(r['lag']))
            need(k in expected and start<=s<start+n,'development opening')
            i=LOCAL_ARMS.index(r['label']),pos[k],s-start,places[q]
            require_equal(r['episode'],f's{q[0]}_{s}_{OPP.index(q[1])}_{k}_Model_Shield_{q[2]}','treatment mapping')
            require_equal(spawns.setdefault(s,r['layout']),r['layout'],'shared true starting positions')
            need(wins[i]==-1,'duplicate')
            wins[i]=int(r['win']);points[i]=float(r['advantage']);finger[i]=int(r['digest'],16)
        arm={r['profile']:r for r in decision_paths(src)}
        require_equal(set(arm),expected,'every profile routed')
        route+=list(arm.values())
        for r in records(src,'groups'):
            i=LOCAL_ARMS.index(r['label']);k=r['profile']
            for col in ['games','E2','continued_bad','invocations','tokens']:counter[col]+=int(r[col])
            if r['label']=='Route':
                require_equal([int(r[c]) for c in ('games','issued','executed')],[arm[k][c] for c in ('opens','issued','executed')],'route decision audit')
            require_equal((int(r['games']),int(r['wins'])),(n*36,int(wins[i,pos[k]].sum())),'condition total')
            meta.append({c:r[c] for c in 'profile label games wins draws mean_advantage E1 E2 continued_bad issued executed'.split()})
        print('READ',phase,stage,len(arm),counter['games'],now(),flush=True)
    need(len(spawns)==len(set(spawns.values()))==n and np.isin(wins,[0,1]).all() and np.isfinite(points).all(),'complete grid')
    need(counter['games']==wins.size and len(meta)==len(maps)*len(LOCAL_ARMS),'all games')
    for j,k in enumerate(maps):
        if resources(k)[1]>80:
            for data in [wins,points,finger]:
                need(np.array_equal(data[-1,j],data[1,j]),'weak protection reproduces baseline')
    return wins,points,finger,route,meta,dict(counter)

def per_map(phase,w,p,f):
    _,maps,_,n=schemas(phase)
    for k,b in PAIRS:
        i,j=LOCAL_ARMS.index(k),LOCAL_ARMS.index(b)
        for axis,level,indices in SECTIONS:
            l=w[i][...,indices];r=w[j][...,indices]
            n1=l.sum((1,2));n2=r.sum((1,2))
            gains=(l>r).sum((1,2));losses=(l<r).sum((1,2))
            identical=(f[i][...,indices]==f[j][...,indices]).sum((1,2))
            score=(p[i]-p[j])[...,indices].mean((1,2))
            need(np.array_equal(n1-n2,gains-losses),'gain-loss balance')
            for h,m in enumerate(maps):
                denom=n*len(indices);cap,d=resources(m)
                geom=h//4 if phase=='C11' else ('old' if m not in HELD else next(a for a,g in enumerate(BLOCKS,1) if m in g))
                yield dict(label=k,ref=b,profile=m,axis=axis,level=level,geometry=geom,capacity_total=sum(cap),damage=d,n=denom,
                    wins=int(n1[h]),other=int(n2[h]),identical=int(identical[h]),gain=int(gains[h]),loss=int(losses[h]),
                    net=int(n1[h]-n2[h]),delta=float(n1[h]-n2[h])/denom,score=float(score[h]))

def balanced(x):
    # rows follow EVAL_MAPS, with both Delta conditions together receiving one third.
    need(x.shape==(7,96,36),'Atlas crossed grid')
    v=x[3:].mean(2)
    return (v[0]+v[1]+2*v[2]+2*v[3])/6

def primary(w,p):
    tests=[];samples=[]
    for k,b in PAIRS:
        i,j=LOCAL_ARMS.index(k),LOCAL_ARMS.index(b)
        a=balanced(w[i]-w[j])
        u=balanced(p[i]-p[j])
        z=estimate(a,seed=96905)
        d=(w[i]-w[j]).mean((1,2))
        tests.append(dict(label=k,ref=b,**z,score=float(u.mean()),min7=float(d.min()),
                          worst=EVAL_MAPS[int(np.argmin(d))],below=int((d<-.02).sum())))
        samples.extend(dict(scene=1043200+t,label=k,ref=b,win=float(a[t]),score=float(u[t])) for t in range(96))
    holm(tests)
    for r in tests:r['direction']=1 if r['lo']>0 and r['holm']<.05 else -1 if r['hi']<0 and r['holm']<.05 else 0
    return tests,samples

def additional(w,p):
    tests=[];mats=[];stability=[]
    for k,b in [*PAIRS,*[(a,'') for a in LOCAL_ARMS]]:
        i=LOCAL_ARMS.index(k);j=LOCAL_ARMS.index(b) if b else None
        for metric,arr in [('win',w),('score',p)]:
            y=arr[i] if j is None else arr[i]-arr[j]
            z=y.reshape(25,2,2,24,36).mean(-1).transpose(0,3,1,2)
            for name,component,mat in decompose(z):
                tests.append(dict(label=k,ref=b,metric=metric,setting=name,part=component))
                mats.append(mat)
            if metric=='win':
                maps=schemas('C11')[1]
                nets=y.sum((1,2)).astype(int)[4:]
                need(len(nets)==96,'held profile count')
                order=[('all',np.arange(96)),('weak',np.arange(0,96,2)),('strong',np.arange(1,96,2))]
                order+= [(f'q{c}d{d}',np.arange(l,96,4)) for l,(c,d) in enumerate(RANGES)]
                for scope,index in order:
                    q=nets[index]
                    stability.append(dict(label=k,ref=b,scope=scope,n=len(index),denominator=864,
                      min=float(q.min()/864),max=float(q.max()/864),worst=maps[4+index[int(np.argmin(q))]],
                      best=maps[4+index[int(np.argmax(q))]],mean=float(q.sum()/(864*len(index))),
                      positive=int((q>0).sum()),same=int((q==0).sum()),negative=int((q<0).sum()),
                      below=int((q*100< -2*864).sum())))
    require_equal((len(tests),len(stability)),(1008,98),'full diagnostic')
    cross_interval(tests,mats)
    return tests,stability

def row(items,**want):
    selected,=[v for v in items if all(v[k]==x for k,x in want.items())]
    return selected

def report(phase,out,keep):
    w,p,f,flow,meta,tally=load_panel(phase)
    table(out/'groups.csv',meta);table(out/'routing.csv',flow)
    cells=list(per_map(phase,w,p,f))
    table(out/'profiles.csv',cells)
    old=phase=='C10'
    tests,extra=primary(w,p) if old else additional(w,p)
    table(out/'tests.csv',tests);table(out/('scenes.csv' if old else 'stability.csv'),extra)
    require_equal(len(cells),8*(7 if old else 100)*11,'subgroups')
    risk=tally['E2']+tally['continued_bad']
    def direction(b):
        if old:
            return bool(row(tests,label='Route',ref=b)['direction']==1)
        return bool(row(tests,label='Route',ref=b,metric='win',part='held',setting='all')['cross_lo']>0)
    first=direction(S1)
    if old:
        primary_ok=row(tests,label='Route',ref=S1)['below']==0
    else:
        guard=row(extra,label='Route',ref=S1,scope='all')
        primary_ok=guard['below']*10<=guard['n']
    summary=dict(phase=phase,policy=normhash(CHOOSER/'receipt.json'),**tally,
        resource=sum(r['resource'] for r in flow),resource_used=sum(r['resource_used'] for r in flow),
        exhausted=sum(r['exhausted'] for r in flow),rerouted_games=sum(r['rerouted_games'] for r in flow),
        weak=sum(r['weak'] for r in flow),first=first,coverage=primary_ok,safe=risk==0,
        better_than_resource=direction('Resource'),qualifies=first and primary_ok and risk==0)
    write(out/'summary.json',summary)
    release(out,P/(phase+'joint'),keep)
    print('COMPLETE',summary,now(),flush=True)

def conclusion(out,keep):
    a,b=[load(P/(k+'joint')/'summary.json') for k in ('C10','C11')]
    require_equal(a['policy'],b['policy'],'same split and weights')
    result=dict(versus_state=a['qualifies'] and b['qualifies'],
         independent=a['better_than_resource'] and b['better_than_resource'],games=a['games']+b['games'],
         calls=a['invocations']+b['invocations'],inputs={k:normhash(P/(k+'joint')/'summary.json') for k in ('C10','C11')})
    require_equal((result['games'],result['calls']),(663552,0),'zero-query validation set')
    write(out/'decision.json',result)
    release(out,P/'route_assessment',keep)
    print('COMPLETE routing',result,now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('phase',choices=['C10','C11','joint']);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true')
    x=p.parse_args()
    if x.phase=='joint':conclusion(fresh(x.out),x.keep)
    else:report(x.phase,fresh(x.out),x.keep)
