"""A11/B7. Matched reference strategy across disjoint opening sets and independent factorial replication."""
from base4 import *
from itertools import product
from relay import no_generation
from argparse import ArgumentParser
from statistics import stdev

SIZES={'A1':64,'A2':192,'A3b':128,'A6':576,'A10':32,'B1':96}
LOCKED=tuple(SIZES)[:-1]
PAIRS11=COMPARE+[(S1,F0)]
POOL='A11'
REPEAT='B7'
OBSERVED=tuple(product(SEEDS,OPP,LAGS))

def ref_inc(stage):
    z={S0:S0,S1:S1}
    if stage=='A10':z={'v00Q0':S0,'v00Q1':S1}
    return z

def check_targets(stage,actual,m):
    lookup=ref_inc(stage)
    trace=[]
    for t in load(P/stage/'schedule.json'):
        if t['kind'] not in lookup:continue
        name=lookup[t['kind']];seen=[];ranks=[];tags=[]
        with raw(P/stage/location(t)/'rpc.jsonl') as source:
            for j,line in enumerate(source):
                row=json.loads(line)
                if j<2:require_equal(row['query']['episode'],'hardware','primer');continue
                no_generation(row);q=row['query'];r=row['reply']
                key=(name,q['episode']);seq=actual.get(key)
                need(seq is not None and not row['error'],'request linkage')
                seq['check']+=1
                require_equal(q['request_id'],seq['check'],'monotonic request')
                require_equal((r['episode'],r['request_id'],r['snapshot_tick']),(q['episode'],q['request_id'],q['snapshot_tick']),'echo')
                seen.append(wireinput(q)[0]);ranks.append(r['ranks']);tags.append(r['tag'])
        z=predict(m[name],np.array(seen),None)
        eligible=np.array(ranks)
        diff=float(abs(z-eligible).max())
        need(diff<1e-9,'unchanged deployed predictor '+stage)
        require_equal(tags,[TAGS[int(x)] for x in pick(z)],'full rank and tag identity')
        trace.append(dict(stage=stage,group=t['block'],job=t['job'],name=name,observed=len(tags),error=round(diff,12)))
    need(all(r['check']==r['issued'] for (k,_),r in actual.items() if k in (S0,S1)),'all original state requests')
    return trace

def get_panel(stage,reference,preview):
    names=ref_inc(stage);path=P/stage
    if stage in ('A1','B1'):names.update({F0:F0,F1:F1})
    base=path/'derived'
    idx={};hist={};opens={}
    for r in records(base,'terminal'):
        if r['label'] not in names:continue
        label=names[r['label']];ep=r['episode']
        key=label,ep
        need(key not in idx,'unique pair key')
        require_equal(r['profile'],MAIN,'original map')
        scene=int(r['scene'])
        require_equal(opens.setdefault(scene,r['layout']),r['layout'],'same spawn')
        idx[key]=dict(stage=stage,scene=scene,label=label,episode=ep,seed=int(r['seed']),lag=int(r['lag']),
              opponent=r['opponent'],result=int(r['result']),win=int(r['win']),advantage=float(r['advantage']),
              hp=float(r['hp']),control=float(r['control']),digest=r['digest'],check=0)
    n=SIZES[stage];require_equal((len(opens),len(set(opens.values()))),(n,n),'opening count')
    for k in names.values():
        allkeys={(x['scene'],x['seed'],x['opponent'],x['lag']) for (a,_),x in idx.items() if a==k}
        require_equal(allkeys,{(s,*z) for s in opens for z in OBSERVED},'exact crossed controls')
    for r in records(P/'independent'/stage,'ledger'):
        if r['label'] not in names:continue
        key=names[r['label']],r['episode'];x=idx[key]
        require_equal((x['win'],x['digest']),(int(r['wins']),r['digest']),'independent terminal')
        need('issued' not in x and abs(x['advantage']-float(r['advantage']))<1e-4,'independent advantage')
        x.update(issued=int(r['issued']),executed=int(r['executed']))
    need(all('issued' in x for x in idx.values()),'independent data coverage')
    trace=check_targets(stage,idx,reference)
    print('VERIFIED',stage,n,len(idx),sum(q['observed'] for q in trace),now(),flush=True)
    for (label,ep),r in idx.items():hist.setdefault(ep,{})[label]=r
    return sorted(hist.values(),key=lambda g:g[S0]['episode']),opens,trace

def compare(panels,left,ref):
    for pair in panels:
        a,b=pair[left],pair[ref]
        cell=('both_win' if b['win'] else 'gain') if a['win'] else ('loss' if b['win'] else 'neither')
        yield dict(stage=a['stage'],label=left,ref=ref,cell=cell,**{k:a[k] for k in ('scene','episode','lag','opponent','seed')},
         win=a['win'],other=b['win'],delta=a['win']-b['win'],tie=int(a['result']==0),other_tie=int(b['result']==0),
         advantage=a['advantage'],baseline=b['advantage'],score=a['advantage']-b['advantage'],
         hp=a['hp']-b['hp'],control=a['control']-b['control'],identical=int(a['digest']==b['digest']))

def accounting(scope,g):
    u=grouped(g,['cell'])
    total=mean(r['score'] for r in g)
    amount=0.
    for c in ['both_win','gain','loss','neither']:
        rows=u.get((c,),[])
        fraction=len(rows)/len(g);effect=sum(r['score'] for r in rows)/len(g)
        item=dict(scope=scope,label=g[0]['label'],ref=g[0]['ref'],cell=c,n=len(rows),fraction=fraction,
                  contribution=effect,all_delta=total,ties=sum(r['tie'] for r in rows),other_ties=sum(r['other_tie'] for r in rows))
        for k in ('advantage','baseline','score','hp','control'):
            x=[r[k] for r in rows]
            item[k]=float(np.mean(x)) if x else None
            if k in ('advantage','baseline','score'):
                for key,q in [('q10',.1),('median',.5),('q90',.9)]:item[k+'_'+key]=float(np.quantile(x,q)) if x else None
        if rows:need(abs(item['hp']+item['control']-item['score'])<1e-4,'terminal decomposition')
        amount+=effect
        yield item
    need(abs(amount-total)<1e-7,'contributions close')

def scene_means(v,field='delta'):
    by=grouped(v,['scene'])
    size={len(g) for g in by.values()}
    require_equal(len(size),1,'balanced observations per opening')
    return np.asarray([mean(r[field] for r in items) for _,items in sorted(by.items())])

def descript(scope,rs,axis='all',value='all'):
    z=dict(scope=scope,label=rs[0]['label'],ref=rs[0]['ref'],axis=axis,value=value,n=len(rs),
           scenes=len(set(r['scene'] for r in rs)),gain=sum(r['cell']=='gain' for r in rs),
           loss=sum(r['cell']=='loss' for r in rs),identical=sum(r['identical'] for r in rs),
           wins=sum(r['win'] for r in rs),other=sum(r['other'] for r in rs))
    for k,f in [('win','delta'),('score','score')]:
        vals=scene_means(rs,f)
        info=estimate(vals,interval_only=True)
        z.update({k+'_'+field:v for field,v in info.items()})
        z[k+'_sd']=stdev(vals)
    need(abs(z['win_delta']*z['n']-(z['gain']-z['loss']))<1e-6 and z['wins']-z['other']==z['gain']-z['loss'],'close')
    return z

def strata(scope,rows):
    yield descript(scope,rows)
    for keys in (('seed',),('lag',),('opponent',),('seed','lag')):
        for x,u in sorted(grouped(rows,keys).items()):
            yield descript(scope,u,'+'.join(keys),'+'.join(map(str,x)))

def sample(base,other):
    rng=np.random.default_rng(95921)
    x=scene_means(base);y=scene_means(other)
    v=rng.choice(y,(100000,len(x))).mean(axis=1)
    obs=float(x.mean())
    ref=np.rint(v*len(x)*36).astype(int)
    target=round(obs*len(x)*36)
    a=rng.choice(x,(10000,len(x))).mean(axis=1)
    b=rng.choice(y,(10000,len(y))).mean(axis=1)
    stats=dict(seed=95921,A1=len(x),others=len(y),observed=obs,reference=float(y.mean()),
        gap=obs-float(y.mean()),draws=len(v),at_or_above=int((ref>=target).sum()),at_or_below=int((ref<=target).sum()),
        tied=int((ref==target).sum()),draw_range=np.quantile(v,[.025,.5,.975]).tolist(),gap_range=np.quantile(a-b,[.025,.975]).tolist())
    need(stats['at_or_above']+stats['at_or_below']==stats['draws']+stats['tied'],'all draws')
    return stats, [dict(net=int(val),frequency=int(freq)) for val,freq in sorted(Counter(ref).items())]

def pooled(out,keep=False,preview=False):
    groups=LOCKED[:-1] if preview else LOCKED
    m=locked();trace=[];units=[];positions={};values=[];by=[];records11=[];counts=[]
    for stage in groups:
        grid,starts,read=get_panel(stage,m,preview)
        need(set(starts).isdisjoint(positions) and set(starts.values()).isdisjoint(positions.values()),'no reused scene or layout')
        positions.update(starts);trace.extend(read)
        for pair in PAIRS11 if stage=='A1' else [(S1,S0)]:
            v=list(compare(grid,*pair))
            if pair==(S1,S0):
                units.extend(v)
                by+=list(strata(stage,v))
            counts+=list(accounting(stage,v))
            records11.extend(v)
    require_equal((len(positions),len(units)),(sum(SIZES[k] for k in groups),sum(SIZES[k] for k in groups)*36),'all scenes')
    by+=list(strata('all',units))
    counts+=list(accounting('all',units))
    for phase in groups:
        other=[x for x in units if x['stage']!=phase]
        by.append(descript('without_'+phase,other))
        if phase=='A1':
            by.extend(list(strata('without_A1',other))[1:])
            counts+=list(accounting('without_A1',other))
            custom,dist=sample([x for x in units if x['stage']==phase],other)
    table(out/'fitted.csv',trace);table(out/'contrasts.csv',by)
    table(out/'points.csv',counts);table(out/'changes.csv',records11)
    table(out/'histogram.csv',dist);write(out/'stability.json',custom)
    print('POOL',len(positions),len(units),sum(r['delta'] for r in units),sum(r['observed'] for r in trace),now(),flush=True)
    if preview:
        need(not keep,'preview only')
    else:
        require_equal(len(positions),992,'full evidence')
        release(out,P/POOL,keep)
    print('COMPLETE',POOL,'preview' if preview else 'full',now(),flush=True)

def seven(data):
    tests=[];traces=[]
    def record(label,ref,key,d,expect):
        tests.append(dict(label=label,ref=ref,axis=key,expected=expect,**estimate(d)))
        traces.extend(dict(label=label,ref=ref,axis=key,scene=s,delta=v) for s,v in zip(scenes,d))
    scenes=sorted(set(x['scene'] for x in data[S1,S0]))
    original=scene_means(data[S1,S0]);fusion=scene_means(data[F1,F0])
    record(S1,S0,'all',original,1)
    record(F1,F0,'all',fusion,1)
    inter=scene_means(data[F1,S1])-scene_means(data[F0,S0])
    need(abs(inter-(fusion-original)).max()<1e-10,'factorial identity')
    record(F1+'-'+S1,F0+'-'+S0,'all',inter,-1)
    for k,b in ((S1,S0),(F1,F0)):
        for axis,i,j in [('lag',5,30),('seed',17,43)]:
            a,c=[scene_means([r for r in data[k,b] if r[axis]==x]) for x in (i,j)]
            record(k,b,f'{axis}{i}-{j}',a-c,1)
    holm(tests)
    for t in tests:
        t['direction']=1 if t['holm']<.05 and t['lo']>0 else -1 if t['holm']<.05 and t['hi']<0 else 0
        t['replicated']=int(t['direction']==t['expected'])
    return tests,traces

def replication(out,keep=False,preview=False):
    stage='A1' if preview else 'B1'
    grid,starts,trace=get_panel(stage,locked(),preview)
    if not preview:
        for k in LOCKED:
            for r in records(P/k/'derived','terminal'):
                need(int(r['scene']) not in starts and r['layout'] not in starts.values(),'new B1 scenes')
    changes={p:list(compare(grid,*p)) for p in PAIRS11}
    terms=[item for rs in changes.values() for item in rs]
    tests,traces=seven(changes)
    require_equal(len(terms),5*SIZES[stage]*36,'five paired arms')
    require_equal(len(tests),7,'family')
    table(out/'fitted.csv',trace);table(out/'changes.csv',terms)
    table(out/'contrasts.csv',[r for rs in changes.values() for r in strata(stage,rs)])
    table(out/'points.csv',[q for rs in changes.values() for q in accounting(stage,rs)])
    table(out/'tests.csv',tests);table(out/'by_scene.csv',traces)
    if preview:
        need(not keep,'preview only')
        desc=list(records(P/'A1/derived','decisions'))
        for t in tests[:3]:
            b,=[x for x in desc if (x['label'],x['ref'],x['metric'])==(t['label'],t['ref'],'win')]
            for key in ('lo','hi','p','estimate'):
                need(abs(t['delta' if key=='estimate' else key]-float(b[key]))<1e-10,'A1 reference '+key)
    else:release(out,P/REPEAT,keep)
    print('COMPLETE',REPEAT,'preview' if preview else 'full',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=[POOL,REPEAT]);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--preview',action='store_true')
    a=p.parse_args();(pooled if a.task==POOL else replication)(fresh(a.out),a.keep,a.preview)
