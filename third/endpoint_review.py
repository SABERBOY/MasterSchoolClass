"""R2. Regenerate the matched five-query latency experiment from raw HTTP responses, offline."""
from lab3 import *
from endpoint3 import source,schedule,ORDER,DEST,spec,SENDS
from ranker import predict,pick,wireinput
from distill import Models
from itertools import combinations

def normalize(answer):
    require_equal([p['tag'] for p in answer['probes']],list(POSTURES),'original slots')
    votes=[];values=[];logs=[];charges=[]
    for p in answer['probes']:
        s={x['token']:x['logprob'] for x in p['scores']}
        require_equal(set(s),{'Y','N'},'choice distribution')
        need(p['raw'] in s and s[p['raw']]>=max(s.values())-1e-7,'greedy selection')
        v=s['Y']-s['N']
        need(abs(p['value']-v)<1e-8 and np.isfinite(v),'logprob difference')
        logs.append((s['Y'],s['N']));values.append(v)
        votes.append(p['raw']);charges.append((p['prompt_tokens'],p['completion_tokens']))
    return dict(votes=votes,logs=logs,values=values,charges=charges)

def unpack(x,known):
    need(len(x['responses'])==5 and x['end']>x['start'],'five complete responses')
    seen=[];probes=[];ids=[]
    for label,res in zip(POSTURES,x['responses']):
        need(x['start']<=res['start']<res['received']<=res['decoded']<=x['end'],'clock ordering')
        if seen and x['mode']=='serial':need(res['start']>=seen[-1],'serial execution')
        seen.append(res['decoded'])
        d=res['data'];require_equal(d['model'],'lab-qwen','model')
        need(len(d['choices'])==1 and d['id'] not in known,'unique response')
        ids.append(d['id']);known.add(d['id'])
        c=d['choices'][0];raw=c['message']['content']
        scores=c['logprobs']['content'][0]['top_logprobs']
        usage=d['usage'];a,b=usage['prompt_tokens'],usage['completion_tokens']
        need(a>0 and b>0 and a+b==usage['total_tokens'],'token accounting')
        s={p['token']:p['logprob'] for p in scores}
        need(len(scores)==2 and set(s)=={'Y','N'},'Y and N')
        probes.append(dict(tag=label,raw=raw,scores=scores,value=s['Y']-s['N'],prompt_tokens=a,completion_tokens=b))
    return normalize(dict(probes=probes))

def delta(v,ref):
    diffs=np.abs(np.asarray(v['values'])-ref['values'])
    return dict(changed_votes=sum(x!=y for x,y in zip(v['votes'],ref['votes'])),
       changed_scores=int((diffs!=0).sum()),max_abs=float(diffs.max()),
       changed_logpairs=sum(x!=y for x,y in zip(v['logs'],ref['logs'])),
       changed_usage=sum(x!=y for x,y in zip(v['charges'],ref['charges'])),
       changed_raw=int(v['v9e']!=ref['v9e']),changed_fusion=int(v['fusion']!=ref['fusion']))

def evaluate(m,rows,queries):
    values=np.asarray([i['values'] for i in rows])
    obs=np.asarray([wireinput(q)[0] for q in queries])
    choices=pick(predict(m.full,obs,values))
    for r,a,b in zip(rows,np.argmax(values,axis=1),choices):
        r.update(v9e=POSTURES[int(a)],fusion=POSTURES[int(b)])

def summary_delta(rs):
    return dict(n=len(rs),max_abs=max(x['max_abs'] for x in rs),
       **{k:sum(x[k] for x in rs) for k in ('changed_votes','changed_scores','changed_logpairs','changed_usage','changed_raw','changed_fusion')})

def summary_r(rs):
    a=[r['ms'] for r in rs]
    return dict(**summary_delta(rs),generations=5*len(rs),tokens=sum(x['tokens'] for x in rs),
        mean_ms=mean(a),ms50=float(np.percentile(a,50)),ms95=float(np.percentile(a,95)),ms99=float(np.percentile(a,99)),
        longest=max(a),late=sum(v>500 for v in a),overlap=sum(x['overlap'] for x in rs),avg_spread_ms=mean(x['spread'] for x in rs))

def comparisons(out,rows,cases,normalized):
    strata=grouped(rows,['server','mode'])
    pairs=[];groups=sorted(strata);n=24
    for (cfg,mode),lst in sorted(strata.items()):
        segs=sorted(set(x['leg'] for x in lst))
        need(len(segs)==2 and len(lst)==1728,'two repetitions')
        d=[delta(normalized[segs[1],mode,k],normalized[segs[0],mode,k]) for k in cases]
        pairs.append(dict(label=cfg+'-'+mode,ref=cfg+'-'+mode,scope='repeat',**summary_delta(d)))
    diff=[]
    for u,v in combinations(groups,2):
        # Indices 0 and 1 represent the forward and reverse passes within each condition.
        def collect(k):
            ar=sorted(strata[k],key=lambda r:(r['scene'],r['case'],r['reverse']))
            return ar,[(x['scene'],x['case'],x['reverse']) for x in ar]
        ref,xk=collect(u);cand,yk=collect(v);require_equal(xk,yk,'pairing')
        i='-'.join(v);j='-'.join(u)
        d=[delta(normalized[x['leg'],x['mode'],x['case']],normalized[y['leg'],y['mode'],y['case']]) for x,y in zip(cand,ref)]
        pairs.append(dict(label=i,ref=j,scope='within_pass',**summary_delta(d)))
        a=np.array([x['ms'] for x in cand]);b=np.array([x['ms'] for x in ref])
        need(len({r['scene'] for r in ref})==24 and all(len(z)==72 for z in grouped(ref,['scene']).values()),'24 balanced scenes')
        sel=np.random.default_rng(93757).integers(0,n,(10000,n))
        ca=a.reshape(n,72).sum(1)[sel].sum(1);cb=b.reshape(n,72).sum(1)[sel].sum(1)
        lo,hi=np.percentile(1-ca/cb,[2.5,97.5])
        x,y=np.percentile((ca-cb)/len(a),[2.5,97.5])
        diff.append(dict(label=i,ref=j,n=len(cand),delta_ms=float((a-b).mean()),delta_lo=float(x),delta_hi=float(y),
               median_delta_ms=float(np.median(a-b)),faster=int((a<b).sum()),saving=float(1-a.sum()/b.sum()),
               saving_lo=float(lo),saving_hi=float(hi)))
    table(out/'decisions.csv',pairs)
    table(out/'comparisons.csv',diff)

def audit(out,path):
    samples,warm=source()
    lookup={r[0]:r for r in samples+warm}
    m=Models();base={k:normalize(r[3]) for k,r in lookup.items()}
    evaluate(m,list(base.values()),[r[2] for r in lookup.values()])
    for k,b in base.items():
        r=lookup[k][3]
        require_equal((b['v9e'],b['fusion']),(r['original'],r['tag']),'archive argmax')
    counts=set();measured={};rows=[];primes=[]
    prev=None
    for i,server in enumerate(ORDER):
        folder=path/f'{i+1}{server}';plan=load(folder/'server.json')
        ready=load(folder/'ready.json');done=load(folder/'done.json');end=load(folder/'stopped.json')
        require_equal(plan['cmd'],spec(server),'configuration')
        need(ready['name']=='lab-qwen' and plan['utc']<=ready['utc']<end['utc']<=done['utc'],'server lifecycle')
        if prev:need(prev<=plan['utc'],'no simultaneous servers')
        prev=done['utc']
        script=list(schedule(samples,warm,i))
        require_equal(load(folder/'schedule.json'),script,'source schedule')
        data=lines(folder/'raw.jsonl')
        require_equal((len(data),done['n']),(1752,1752),'leg size')
        results=[];queries=[];clock=0
        for x,z in zip(data,script,strict=True):
            require_equal({k:x[k] for k in z},z,'planned request')
            need(ready['utc']<=x['utc']<=end['utc'] and x['start']>clock,'complete and ordered')
            clock=x['end']
            results.append(unpack(x,counts));queries.append(lookup[z['case']][2])
        evaluate(m,results,queries)
        for x,v in zip(data,results):
            k=x['case'];e=lookup[k][1]
            first=max(r['start'] for r in x['responses'])
            last=min(r['received'] for r in x['responses'])
            charges=v['charges']
            item=dict(server=server,leg=i+1,reverse=int(i>=2),mode=x['mode'],case=k,
               scene=int(e['scene']),seed=int(e['seed']),lag=int(e['lag']),opponent=e['opponent'],episode=e['episode'],id=e['id'],
               ms=(x['end']-x['start'])/1.e6,overlap=int(first<last),
               spread=(first-min(r['start'] for r in x['responses']))/1.e6,
               tokens=sum(a+b for a,b in charges),v9e=v['v9e'],fusion=v['fusion'],votes=''.join(v['votes']),**delta(v,base[k]))
            if x['prime']:primes.append(item)
            else:
                rows.append(item);measured[i+1,x['mode'],k]=v
    require_equal([len(rows),len(measured),len(primes),len(counts)],[6912,6912,96,35040],'complete experiment')
    table(out/'groups.csv',summarize(rows,['server','mode'],summary_r))
    table(out/'legs.csv',summarize(rows,['leg','server','mode'],summary_r))
    table(out/'warm.csv',summarize(primes,['leg','server','mode'],summary_r))
    table(out/'requests.csv',rows)
    comparisons(out,rows,[r[0] for r in samples],measured)
    print('R2 audit',summary_r(rows),'warm-up',summary_r(primes),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out')
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();folder=fresh(a.out)
    if a.keep:need(a.source is not None and not DEST.exists(),'keep once')
    audit(folder,a.source or DEST)
    if a.keep:
        savearchive(a.source,DEST)
        savearchive(folder,DEST/'derived')
    if a.keep or not a.source:equivalent(folder,DEST/'derived')
