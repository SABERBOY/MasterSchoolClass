"""R3: chronological receipts, common-prefix audits and scene-level paired wall-clock data."""
from fan3 import *
from clock_again import trace,pair
from liveclock import addparts,measured,pct
from datetime import datetime
from math import isclose

COMPARISONS=[('BC','BS'),('BC','AS'),('AC','AS'),('BS','AS')]

def paths(src,tasks):
    games=[];prompts=[]
    by_kind=defaultdict(dict)
    for t in tasks:
        states=trace(src/location(t));tab=by_kind[t['kind']]
        for ep,g in states.items():
            for x,_ in g[2]:
                for p in x['reply'].get('probes',[]):
                    p.pop('begin_ns',None);p.pop('end_ns',None)
            need(ep not in tab,'unique real-time game')
            tab[ep]=g
    for new,base in COMPARISONS:
        a,b=by_kind[new],by_kind[base]
        require_equal(a.keys(),b.keys(),'paired episodes')
        for ep in sorted(a):
            game,common=pair(new+'-'+base,b[ep],a[ep])
            games.append(game);prompts.extend(common)
            need(all(not (z['input_changed'] or z['route_changed']) for z in common),'common input and student route')
            need(all(z['selection_changed']==0 or z['scores_changed'] for z in common),'selector change')
    return games,prompts

def path_summary(g):
    k=('same','common','delivery_change','changed_action','gain','loss')
    return dict(games=len(g),**{x:sum(v[x] for v in g) for x in k})

def prompt_summary(g):
    k=('input_changed','scores_changed','selection_changed','route_changed','ranks_changed','usage_changed','delivery_changed')
    return dict(requests=len(g),paid=sum(r['issued_probes']==5 for r in g),
                 **{x:sum(v[x] for v in g) for x in k})

def one_position(x):
    return x['receive']==x['snap']+5

def waits(g):
    t=[v['elapsed_rpc_ms'] for v in g]
    received=sum(r['receive']>=0 for r in g)
    first=sum(one_position(r) for r in g)
    return dict(n=len(g),delivered=received,first=first,first_per_issued=first/len(g) if g else None,
           first_per_delivered=first/received if received else None,ended=len(g)-received,
           rejected=sum(r['resolution']=='rejected' for r in g),executed=sum(r['executed'] for r in g),
           p50=pct(t,.5),p95=pct(t,.95),p99=pct(t,.99),maximum=max(t) if t else None,over500=sum(v>500 for v in t),
           tokens=sum(v['tokens'] for v in g),calls=sum(v['invocations'] for v in g),
           five_overlap=sum(r.get('overlap',0) for r in g),sidecar_p50=pct([v['model_ms'] for v in g],.5))

def accounting(parts):
    events=[];grid=[]
    for kind in NAMES:
        series=parts[kind,'original'][1]
        for category in ('Full','Local','all'):
            block=[r for r in series if category=='all' or r['source']==category]
            info=waits(block)
            if category=='Full':need(info['calls']==5*len(block),'five per paid')
            if category=='Local':need(not info['calls'] and not info['tokens'],'no model payment')
            grid.append(dict(kind=kind,category=category,**info))
        require_equal(grid[-3]['n']+grid[-2]['n'],len(series),'two routes only')
        events.extend(series)
    return events,grid

def paired_stats(events,games,scenes,draw):
    # Resample actual waits within entire scene clusters. Paired methods use the same indices.
    xs=defaultdict(list);ys=defaultdict(list)
    for r in events:
        if r['source']=='Full':xs[r['kind'],r['scene']].append(r)
    for r in games:ys[r['kind'],r['scene']].append(r)
    stats={};details=[]
    for k in NAMES:
        waits_by_scene=[np.array([e['elapsed_rpc_ms'] for e in xs[k,s]],dtype=float) for s in scenes]
        parts=[]
        for s,z in zip(scenes,waits_by_scene):
            g=ys[k,s];paid=xs[k,s]
            need(len(g)==12,'three seeds and four opponents')
            parts.append([len(z),sum(one_position(r) for r in paid),sum(r['tokens'] for r in g)*600,
                          sum(r['ticks'] for r in g),sum(r['win'] for r in g),len(g)])
        p=np.array(parts,dtype=float)
        full=np.vstack([p.sum(0),p,p[draw].sum(axis=1)])
        def median(a):return float(np.median(a)) if a.size else np.nan
        meds=[median(np.concatenate(waits_by_scene)),*[median(z) for z in waits_by_scene]]
        # Identical multiplicities have identical medians. Cache by multiplicity, never by response or outcome.
        memo={}
        for row in draw:
            key=tuple(sorted(row))
            if key not in memo:memo[key]=median(np.concatenate([waits_by_scene[x] for x in key]))
            meds.append(memo[key])
        with np.errstate(invalid='ignore',divide='ignore'):
            stats[k]=dict(p50=np.array(meds),first=full[:,1]/full[:,0],tokens_min=full[:,2]/full[:,3],
                          win=full[:,4]/full[:,5],paid=full[:,0])
    rows=[]
    for new,base in COMPARISONS:
        for field in ('p50','first','tokens_min','win'):
            x,y=stats[new][field],stats[base][field]
            delta=x-y;sim=delta[len(scenes)+1:];valid=sim[np.isfinite(sim)]
            lo,hi=np.percentile(valid,[2.5,97.5]) if valid.size else (None,None)
            cases=delta[1:1+len(scenes)]
            def finite(x):return float(x) if np.isfinite(x) else None
            rows.append(dict(label=new,ref=base,field=field,new=finite(x[0]),base=finite(y[0]),difference=finite(delta[0]),
                      low=lo,high=hi,valid_draws=len(valid),above=int(sum(cases>0)),below=int(sum(cases<0)),
                      equal=int(sum(cases==0)),missing=int(sum(~np.isfinite(cases)))))
            for i,s in enumerate(scenes,1):
                details.append(dict(label=new,ref=base,scene=s,field=field,paid=int(stats[new]['paid'][i]),ref_paid=int(stats[base]['paid'][i]),
                             new=finite(x[i]),base=finite(y[i]),difference=finite(delta[i])))
    return rows,details

def check_services(src,tasks,batches):
    out=[];prev=None
    def iso(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
    for leg,cfg in enumerate(ORDER,1):
        d=src/f'{leg}{cfg}'
        a,b,c,e=[load(d/(s+'.json')) for s in ['server','ready','stopped','done']]
        require_equal(a['cmd'],spec(cfg),'capacity')
        need(b['name']=='lab-qwen' and e['batches']==24,'lifecycle')
        subset=[x for x in tasks if x['leg']==leg]
        clocks=[r for r in batches if r['mode']=='original' and r['order'] in {t['order'] for t in subset}]
        need(len(clocks)==24 and (prev is None or prev<=iso(a['utc'])),'isolated services')
        last=iso(b['utc']);need(iso(a['utc'])<last,'boot')
        for r in clocks:
            need(last<=iso(r['utc_start'])<iso(r['utc_end']),'batch ordering')
            last=iso(r['utc_end'])
        need(last<=iso(c['utc'])<=iso(e['utc']),'closed')
        prev=iso(e['utc'])
        out.append(dict(leg=leg,server=cfg,begin=a['utc'],ready=b['utc'],stop=c['utc'],complete=e['utc'],
            batches=len(clocks),games=sum(v['matches'] for v in clocks),
            calls=sum(v['invocations'] for v in clocks),tokens=sum(v['tokens'] for v in clocks)))
    return out

def evaluate(out,source=None,keep=False):
    src=source or WALL;policy=Service()
    tasks=sequence()
    require_equal(load(src/'schedule.json'),tasks,'real-time schedule')
    require_equal(load(FIXTURE/'schedule.json'),tasks,'registered schedule')
    d=out/'derived';d.mkdir()
    parts=defaultdict(lambda:[[] for i in range(5)])
    jobs=[];preflight=[]
    for t in tasks:
        index=t['order'];name=t['kind']
        block,p=wall_block(src,t,policy,out/f'q{index:02d}.csv',bool(source))
        jobs.extend(block)
        if (index-1)%24<2:preflight.extend(block)
        use=lines(src/location(t)/'rpc.jsonl')[3:]
        pay={(z['query']['episode'],z['query']['request_id']):z['reply'] for z in use}
        for r in p['original'][1]:
            a=pay.pop((r['episode'],r['id']))
            r['overlap']=times(a) if r['source']=='Full' and name[1]=='C' else 0
        need(not pay,'complete response ledger')
        for r in p['replay'][1]:r['overlap']=0
        for phase,v in p.items():addparts(parts[name,phase],v)
        if index%24==0:
            f=src/f"{t['leg']}{t['server']}/first_pair/batches.csv"
            tmp=out/f"first_{t['leg']}.csv"
            table(tmp,preflight)
            require_equal(normhash(tmp),normhash(f),'in-progress check')
            preflight=[]
            print('checked',index,'batches',flush=True)
    table(d/'batches.csv',jobs)
    services=check_services(src,tasks,jobs)
    table(d/'services.csv',services)
    for j,tab in ((0,'games'),(1,'events'),(3,'decisions')):
        table(d/(tab+'.csv'),[q for v in parts.values() for q in v[j]])
    timing=[dict(kind=k,mode=b,**measured(v)) for (k,b),v in sorted(parts.items())]
    table(d/'timing.csv',timing)
    original={x['kind']:x for x in timing if x['mode']=='original'}
    games=[r for k in NAMES for r in parts[k,'original'][0]]
    ev,groups=accounting(parts)
    table(d/'routes.csv',groups)
    scenes=sorted({v['start'] for v in tasks})
    draw=np.random.default_rng(93757).integers(0,len(scenes),(10000,len(scenes)))
    effects,detail=paired_stats(ev,games,scenes,draw)
    table(d/'effects.csv',effects);table(d/'by_scene.csv',detail)
    paired,common=paths(src,tasks)
    table(d/'paths.csv',paired);table(d/'common.csv',common)
    table(d/'path_summary.csv',summarize(paired,['kind'],path_summary))
    table(d/'common_summary.csv',summarize(common,['kind'],prompt_summary))
    for q in groups:
        k=q['kind'];total=original[k]
        if q['category']=='Full':
            require_equal(q['n'],total['paid_requests'],'paid')
            require_equal(q['p50'],total['paid_rpc_p50'],'median')
        if q['category']=='all':
            require_equal((q['delivered'],q['first'],q['executed'],q['tokens'],q['calls']),
                tuple(total[f] for f in ('delivered','first_boundary','activated','tokens','invocations')),'real-time totals')
    for r in effects:
        f=r['field']
        for col,method in [('new',r['label']),('base',r['ref'])]:
            ref=original[method];g=next(x for x in groups if x['kind']==method and x['category']=='Full')
            old=dict(p50=g['p50'],first=g['first_per_issued'],tokens_min=ref['tokens_per_minute'],win=ref['win_fraction'])[f]
            need(old==r[col] or isclose(old,r[col],abs_tol=1e-9),'independent totals')
    def total(k):return sum(x[k] for x in original.values())
    summary=dict(games=len(games),replay_games=sum(r['matches'] for r in timing if r['mode']=='replay'),
        requests=len(ev),full=total('paid_requests'),calls=total('invocations'),tokens=total('tokens'),
        decisions=total('decisions'),frames=total('frames'),E2=total('E2'),continued_bad=total('continued_bad'),
        warm_requests=3*len(tasks),warm_calls=sum(z['warm_calls'] for z in jobs),
        warm_tokens=sum(z['common_tokens']+z['extra_tokens'] for z in jobs),
        real_time_p99={x:v['ai99'] for x,v in original.items()},pairings=len(paired))
    need(summary['games']==summary['replay_games']==384 and summary['pairings']==384,'all operations')
    need(summary['calls']==summary['full']*5 and all(r['matches']==96 for r in timing),'balanced and complete')
    write(d/'summary.json',summary)
    print('R3 audit',summary,flush=True)
    if keep:
        need(source and not WALL.exists(),'new publication')
        savearchive(src,WALL);savearchive(d,WALL/'derived')
    if keep or not source:equivalent(d,WALL/'derived')

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('out');parser.add_argument('--source',type=Path);parser.add_argument('--keep',action='store_true')
    args=parser.parse_args()
    evaluate(fresh(args.out),args.source,args.keep)
