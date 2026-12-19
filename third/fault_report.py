"""FG. Reconstruct all predictions including half-returned requests. No fixture goes into Qwen usage."""
from bounded import *
from serve import healthy
from relay import REV
from online_audit import pct

class AuditBound(Bound):
    """Local-only time can quantize to 0 us. Keep the archived acquisition program byte-exact."""
    def __call__(self,x,z,j):
        r=x['reply']
        if r['inference_ms']!=0 or r['source']!='Local':
            return super().__call__(x,z,j)
        q=x['query']
        need(not x['error'] and (z['kind']=='Student' or not triggered(self.m,q)),'local path')
        require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'local public rule')
        rank_check(self.m.student,q,None,r)
        no_generation(x)

def report(out,src,keep):
    base=src or D/STAGE
    design0=design();require_equal(load(base/'schedule.json'),design0,'fixed faults')
    d=out/'derived';d.mkdir();policy=AuditBound();batches=[];failure_rows=[]
    allparts=defaultdict(lambda:[[] for _ in range(5)])
    for t in design0:
        k=t['kind'];path=base/location(t)
        recs,parts=wall_block(base,t,policy,out/f"answers-{t['order']}.csv",bool(src))
        packets=lines(path/'rpc.jsonl')
        attempts=traffic(path,packets,k)
        warm=sum(bool(x['wire']) for x in packets[:3])
        faults=sum(bool(x['wire']) for x in packets[3:])
        require_equal(attempts,warm+faults,'no retries')
        need(faults==0 if k=='Student' else faults>0,'exercises fallback')
        for r in recs:
            r.update(warm_attempts=warm if r['mode']=='original' else 0,failed_http=faults if r['mode']=='original' else 0)
            batches.append(r)
        for mode,p in parts.items():addparts(allparts[k,mode],p)
        for x in packets[3:]:
            q=x['query'];r=x['reply']
            failure_rows.append(dict(order=t['order'],seed=t['seed'],kind=k,episode=q['episode'],id=q['request_id'],
                  source=r['source'],failed_http=int(bool(x['wire'])),tag=r['tag'],sidecar_ms=r['inference_ms']))
    table(d/'batches.csv',batches);table(d/'router.csv',failure_rows)
    table(d/'games.csv',[r for g in allparts.values() for r in g[0]])
    table(d/'events.csv',[r for g in allparts.values() for r in g[1]])
    timing=[];matches=[];cross=[]
    for t in design0:
        if t['kind']=='Student':continue
        a=base/location(t)/'original';b=a.parent.parent/'Student'/'original'
        checks={key:int(normhash(a/(key+'.csv'))==normhash(b/(key+'.csv'))) for key in FILES}
        cross.append(dict(kind=t['kind'],seed=t['seed'],**checks,all_equal=int(all(checks.values()))))
    table(d/'cross.csv',cross)
    for k in TYPES:
        for mode in ('original','replay'):
            p=allparts[k,mode];r=measured(p)
            err=[e for e in p[1] if e['source'] in ('DeadlineStudent','UnavailableStudent')]
            extra=[e['elapsed_rpc_ms'] for e in err]
            r.update(failed_http=len(err),failed_delivered=sum(e['receive']>=0 for e in err),
                failed_first=sum(e['elapsed_sim_s']==.5 for e in err),failed_over_500=sum(x>500 for x in extra),
                failed_p50=pct(extra,.5),failed_p95=pct(extra,.95),failed_max=max(extra,default=None))
            require_equal((r['matches'],r['E2'],r['continued_bad'],r['tokens'],r['invocations']),(12,0,0,0,0),'no model & safe execution')
            timing.append(dict(kind=k,mode=mode,**r))
        if k=='Student':continue
        index=lambda n:{(r['seed'],r['opponent']):r for r in allparts[n,'original'][0]}
        x,y=index('Student'),index(k)
        need(len(x)==len(y)==12 and x.keys()==y.keys(),'same encounters')
        for key,a in x.items():
            b=y[key];same=a['digest']==b['digest']
            if same:
                for f in ('ticks','result','issued','accepted','executed'):require_equal(a[f],b[f],'matching trajectories')
            matches.append(dict(kind=k,seed=key[0],opponent=key[1],reference=a['digest'],trajectory=b['digest'],
                             identical=int(same),before=a['result'],after=b['result']))
    table(d/'timing.csv',timing);table(d/'matched.csv',matches)
    real=[r for r in timing if r['mode']=='original']
    result=dict(games=sum(r['matches'] for r in real),replays=sum(r['matches'] for r in timing if r['mode']=='replay'),
            requests=sum(r['issued'] for r in real),attempts=sum(r['failed_http'] for r in real),
            warm_attempts=sum(r['warm_attempts'] for r in batches),warm_requests=len(design0)*3,model_calls=0,
            identical=sum(x['identical'] for x in matches),pairs=len(matches),p99_pass={r['kind']:bool(r['under']) for r in real},
            exact_tables=sum(sum(x[k] for k in FILES) for x in cross),tables=len(cross)*len(FILES),
            first=sum(r['failed_first'] for r in real),arrived=sum(r['failed_delivered'] for r in real),
            decisions=sum(x['decisions'] for x in real),frames=sum(x['frames'] for x in real),E2=sum(x['E2'] for x in real),
            local_zero_ms=sum(x['source']=='Local' and x['sidecar_ms']==0 for x in failure_rows))
    require_equal((result['games'],result['replays'],result['pairs'],result['requests'],result['attempts']),
                  (36,36,24,len(failure_rows),sum(r['failed_http'] for r in failure_rows)),'injection totals')
    write(d/'receipt.json',result);print('COMPLETE',result,flush=True)
    if keep:
        need(src is not None,'requires originals')
        save_clocks(base,D/STAGE,design0,d)
    if not src:equivalent(d,base/'derived')

def health(out,run,src,keep):
    policy=Budget();template=anchors(policy.m)
    path=out if run else src or D/'FG_live'
    if run:
        info=healthy()['data'][0]
        need(Path(info['root']).resolve()==ROOT/'weights/qwen-awq' and info['max_model_len']==1024,'lab deployment')
        write(out/'plan.json',dict(utc=now(),guard=sha(GUARD),revision=REV,inputs=len(template),server=info['id']))
        with server(out,arguments('Route65',18471),18472) as call:
            for q,_,_ in template:call(q,timeout=4)
    meta=load(path/'plan.json')
    require_equal((meta['guard'],meta['revision'],meta['server'],meta['inputs']),(load(LOCK/'receipt.json')['binary'],REV,'lab-qwen',64),'hardware arm')
    data=lines(path/'rpc.jsonl')
    need(len(data)==len(template)==64,'guard transactions')
    rows=[]
    for x,(q,b,w) in zip(data,template):
        r=x['reply'];n=bill(x);attempts=len(x['wire'])
        require_equal((x['query'],x['wire']),(q,w[:attempts]),'same paid probes')
        if r['source']=='Full':
            policy(x,dict(kind='Route65'),0)
            require_equal((n,attempts),(5,5),'all returned')
        else:
            need(n+1==attempts<=5 and r['source'] in ('DeadlineStudent','UnavailableStudent'),'abort')
            local_answer(policy.m,x)
        dx=max((abs(p['value']-b['probes'][j]['value']) for j,p in enumerate(r.get('probes',[]))),default=None)
        rows.append(dict(episode=q['episode'],id=q['request_id'],attempts=attempts,confirmed=n,
            incomplete=attempts-n,tokens=sum(cost(x)[:2]),source=r['source'],reference=b['tag'],actual=r['tag'],
            equal=int(r['tag']==b['tag']),max_score_change=dx,ms=r['inference_ms']))
    d=out/'derived'
    table(d/'transactions.csv',rows)
    total=lambda k:sum(r[k] for r in rows)
    t=[r['ms'] for r in rows]
    receipt=dict(inputs=len(rows),confirmed=total('confirmed'),unobserved=total('incomplete'),attempts=total('attempts'),
         known_tokens=total('tokens'),equal=total('equal'),sources=dict(Counter(r['source'] for r in rows)),
         max_diff=max((r['max_score_change'] for r in rows if r['max_score_change'] is not None),default=None),
         p50=pct(t,.50),p95=pct(t,.95),maximum=max(t))
    write(d/'receipt.json',receipt);print('COMPLETE',receipt,flush=True)
    if keep:need(run,'true run');savearchive(out,D/'FG_live')
    elif not run:equivalent(d,path/'derived')
