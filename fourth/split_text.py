"""C8. Fixed opening strata, first encounter only, paired text changes, real physical branches."""
from c_fit import value_data,make_specs,launch_value
from c_run import *
from situations import context,CONTEXTS
from c_joint import balance
from disclose import supplement
from wording import SERVER,ENDPOINT,HTTPConnection,decode
from relay import REV
from batch3 import observation,probe_system,check_probe,signature
from fork3 import archive_runs
from raw_check4 import signed_probability
from itertools import zip_longest
import math,time

C8=P/'C8'
BASE=P/'C3local'
START=1043000
N=32
READOUTS=('Raw','Fusion')
TEXTS=('Original','Resource','Position','Both')
PAIRS=[('Resource','Original'),('Position','Original'),('Both','Original'),
       ('Both','Resource'),('Both','Position'),('Both+Original','Resource+Position')]

def stratify(points,eligible):
    by=grouped(points,['profile','scene','context'])
    counts=grouped(eligible,['profile','scene','context'])
    sample=np.random.default_rng(97101);order=np.random.default_rng(97103)
    support=[];cases=[]
    for m in EVAL_MAPS:
        for s in range(START,START+N):
            for k in CONTEXTS:
                cell=(m,s,k)
                choices=sorted(by.pop(cell,[]),key=lambda x:(x['episode'],x['id']))
                arr=counts.pop(cell,[])
                stats=Counter(r['eligible'] for r in arr)
                require_equal(len(choices),stats['matched'],'eligible opportunities')
                require_equal(len(arr),sum(stats[t] for t in ('matched','ended','preemption','precondition')),'eligibility criteria')
                uid=''
                if choices:
                    selected=choices[int(sample.integers(0,len(choices)))]
                    uid=selected['case_id']
                    cases.append(dict(**selected,order=' '.join(map(str,order.permutation(TEXTS)))))
                support.append(dict(profile=m,scene=s,context=k,entered=len(arr),not_entered=36-len(arr),
                    eligible=len(choices),ended=stats['ended'],preemption=stats['preemption'],
                    precondition=stats['precondition'],selected=uid))
    need(not by and not counts and len(support)==1344 and len(cases)==len({r['case_id'] for r in cases}),'strata')
    return cases,support

def read_queries(path):
    # Preserve a literal JSON -0 when serialized by Go. It has the same numeric
    # value as zero but a different signed rendering in the gap trend.
    with raw(path/'rpc.jsonl') as f:
        for i,line in enumerate(f):
            if i>=2:
                q=json.loads(line,parse_int=lambda v:-0.0 if v=='-0' else int(v))['query']
                yield q

def select():
    design=[t for t in tasks('C3local') if t['kind']==S0]
    require_equal(len(design),12,'source S0 only')
    events=[];pool=[];queries={};seen=set();games=set()
    control=Geo('C3local')
    for t in design:
        root=BASE/location(t)
        g,ev,_,_,_=read4(root,t,False,control)
        games.update(x['episode'] for x in g)
        actual={(u['episode'],u['id']):u for u in local_cases(root,t,ev,AtlasTrace)}
        for e,q in zip(ev,read_queries(root),strict=True):
            ep=e['episode'];ii=e['id'];status=e['eligible_at_receipt']
            k=context(wireinput(q)[0]);key=ep,k
            if key in seen:continue
            seen.add(key)
            events.append(dict(episode=ep,id=ii,profile=e['profile'],scene=e['scene'],context=k,
                               snap=e['snap'],receipt=e['receive'],eligible=status))
            if status!='matched':continue
            a=actual[ep,ii];uid=a['case_id']
            require_equal({z:q[z] for z in EXTRA},{z:e[z] for z in EXTRA},'public pre-decision values')
            need(uid not in queries,'unique intervention key')
            queries[uid]=q
            pool.append(dict(**a,context=k,**{z:e[z] for z in EXTRA}))
    need(len(games)==8064 and len(events)==len(seen),'first encounters')
    cases,support=stratify(pool,events)
    return cases,support,events,{r['case_id']:queries[r['case_id']] for r in cases}

def branches(out,source=None):
    cases,support,events,queries=select()
    dest=out/'derived'
    table(dest/'eligible.csv',events)
    table(dest/'strata.csv',support)
    table(dest/'selection.csv',cases)
    print('SELECTION',len(events),len(cases),len(support),now(),flush=True)
    start,n=DESIGN['C3local'][:2];require_equal((start,n),(START,N),'frozen scenes')
    for seed in SEEDS:
        p=f'forks/s{seed}'
        make_specs(out/p,cases,seed)
        if source:require_equal(normhash(out/p/'specs.csv'),normhash(source/p/'specs.csv'),'same prefixes')
    if source is None:
        require_equal(sha(ATLAS.parent/'Atlas_Data/Managed/Assembly-CSharp.dll'),assembly4(),'same physical assembly')
        run=bind(launch_value,SIDE=ATLAS)
        threads(lambda seed:run(out/f'forks/s{seed}',seed,start,n))
    index={x['case_id']:x for x in cases}
    data=[r for seed in SEEDS for r in value_data((source or out)/f'forks/s{seed}',seed,start,n,index,source==C8)]
    need(not index and len(data)==len(cases),'all measured outcomes')
    by={r['case_id']:r for r in data}
    ordered=[by[x['case_id']] for x in cases]
    table(dest/'potential.csv',ordered)
    support=dict(entries=len(events),eligible=sum(e['eligible']=='matched' for e in events),
               selected=len(cases),empty=1344-len(cases),branches=6*len(cases),replayed=6*len(cases),
               invalid_steps=sum(r['invalid'] for r in ordered),usable=sum(r['usable'] for r in ordered),
               source=normhash(BASE/'derived/audit.json'),assembly=assembly4())
    write(dest/'support.json',support)
    if source is not None and source!=C8:equivalent(dest,source/'derived')
    print('BRANCHES',support,now(),flush=True)
    return ordered,queries

def body(q,v,j):
    need(v in TEXTS and 0<=j<5,'question class')
    text=observation(q)
    if q['history'] and q['closing']==0 and math.copysign(1.,q['closing'])<0:
        text=text.replace('by +0.0.','by -0.0.')
    w=dict(logprobs=True,max_tokens=8,model='lab-qwen',seed=17,structured_outputs={'choice':['Y','N']},
           temperature=0,top_logprobs=2,messages=[dict(role='system',content=probe_system(j)),dict(role='user',content=text)])
    check_probe(q,w,j)
    w['messages'][1]['content']+=supplement(q,v in ('Resource','Both'),v in ('Position','Both'))
    return w

def requests(rows,queries):
    for i,r in enumerate(rows):
        uid=r['case_id'];q=queries[uid];seq=r['order'].split()
        require_equal(sorted(seq),sorted(TEXTS),'all text variants once')
        for version in seq:
            for j in range(5):
                yield dict(case_id=uid,case=i,variant=version,item=j,body=body(q,version,j))

def capture(out,rows,queries):
    m=healthy()['data'][0]
    need(Path(m['root']).resolve()==ROOT/'weights/qwen-awq' and m['max_model_len']==1024,'local model')
    client=HTTPConnection(SERVER,18471,timeout=65)
    start=now();tokens=calls=0
    try:
        with (out/'responses.jsonl').open('x',encoding='utf8',newline='\n') as f:
            for req in requests(rows,queries):
                payload=json.dumps(req['body'],ensure_ascii=False,separators=(',',':')).encode()
                tick=time.perf_counter()
                client.request('POST',ENDPOINT,body=payload,headers={'Content-Type':'application/json'})
                result=client.getresponse();data=result.read()
                elapsed=(time.perf_counter()-tick)*1000
                reply=json.loads(data)
                f.write(json.dumps(dict(request=req,status=result.status,reply=reply,ms=elapsed),ensure_ascii=False,separators=(',',':'))+'\n')
                f.flush()
                need(result.status==200,'non-200 '+str(result.status))
                a=decode(reply)
                tokens+=a['inputs']+a['outputs'];calls+=1
                if calls==20 or calls%500==0:print('RECEIVED',calls,len(rows)*20,tokens,now(),flush=True)
    finally:client.close()
    require_equal(calls,len(rows)*20,'all four texts')
    write(out/'session.json',dict(start=start,end=now(),cases=len(rows),calls=calls,tokens=tokens,model_revision=REV,
           endpoint=SERVER+':18471'+ENDPOINT,source=normhash(out/'derived/potential.csv'),launch=normhash(T/'serve.py')))

def replay_text(src,rows,queries):
    s=load(src/'session.json')
    require_equal((s['cases'],s['calls'],s['model_revision'],s['source'],s['launch'],s['endpoint']),
            (len(rows),len(rows)*20,REV,normhash(src/'derived/potential.csv'),normhash(T/'serve.py'),
            SERVER+':18471'+ENDPOINT),'session origin')
    n=0
    with raw(src/'responses.jsonl') as f:
        for line,want in zip_longest(f,requests(rows,queries)):
            need(line is not None and want is not None,'complete messages')
            actual=json.loads(line)
            require_equal(actual['request'],want,'unchanged prompt')
            need(actual['status']==200 and actual['ms']>=0,'online response')
            got=decode(actual['reply']);n+=got['inputs']+got['outputs']
            yield dict(case_id=want['case_id'],variant=want['variant'],tag=TAGS[want['item']],
                       item=want['item'],ms=actual['ms'],**got)
    require_equal(n,s['tokens'],'total cost')

def score(rows,calls):
    keyed=grouped(calls,['case_id','variant']);m=locked()[F0]
    for x in rows:
        uid=x['case_id'];obs=matrices([x],OBS)
        baseline=None
        for v in TEXTS:
            measured=keyed.pop((uid,v))
            require_equal([r['tag'] for r in measured],list(TAGS),'item order')
            z=np.array([r['score'] for r in measured])
            raw=int(z.argmax());fused=int(pick(predict(m,obs,z[None,:]))[0])
            if v=='Original':baseline=(z,raw,fused)
            row={k:x[k] for k in ('case_id','profile','episode','scene','seed','lag','context','id','usable','invalid')}
            row.update(variant=v,changed_components=int((z!=baseline[0]).sum()),mae=float(np.abs(z-baseline[0]).mean()),
                       inputs=sum(a['inputs'] for a in measured),outputs=sum(a['outputs'] for a in measured))
            for name,index,old in zip(READOUTS,[raw,fused],baseline[1:]):
                label=TAGS[index]
                row[name]=label;row[name+'_changed']=int(index!=old)
                for key in ('u','win','short','final'):
                    row[name+'_'+key]=x[key+'_'+label] if x['usable'] else None
                row[name+'_regret']=max(x['u_'+t] for t in TAGS)-x['u_'+label] if x['usable'] else None
            yield row
    need(not keyed,'no extra responses')

def describe(v):
    good=[r for r in v if r['usable']]
    out=dict(n=len(v),usable=len(good),changed_scores=sum(r['changed_components']>0 for r in v),
          mae=mean(r['mae'] for r in v),inputs=sum(r['inputs'] for r in v),outputs=sum(r['outputs'] for r in v))
    for name in READOUTS:
        out[name+'_changed']=sum(r[name+'_changed'] for r in v)
        out[name+'_changed_usable']=sum(r[name+'_changed'] for r in good)
        for tag in TAGS:out[name+'_'+tag]=sum(r[name]==tag for r in v)
        for k in ['u','win','regret','short','final']:
            out[name+'_'+k]=mean(r[name+'_'+k] for r in good) if good else None
    return out

def inference(scored):
    cells=grouped(scored,['scene','profile','context'])
    bundle=defaultdict(list)
    for (scene,profile,k),rr in cells.items():
        require_equal(len({x['case_id'] for x in rr}),1,'one case per cell')
        require_equal(len({x['usable'] for x in rr}),1,'shared eligibility')
        value={x['variant']:x for x in rr}
        require_equal((len(rr),set(value)),(4,set(TEXTS)),'four matched texts')
        if profile in HELD and rr[0]['usable']:bundle[scene,profile].append(value)
    included=[];denom=[]
    for s in range(START,START+N):
        count={m:len(bundle[s,m]) for m in HELD};keep=int(all(count.values()))
        denom.append(dict(scene=s,retained=keep,**count))
        if keep:included.append(s)
    need(included,'no complete held layouts')
    tests=[];clusters=[]
    for name in READOUTS:
        for k,b in PAIRS:
            def difference(cell):
                v=lambda y:cell[y][name+'_u']
                if k=='Both+Original':return v('Both')-v('Resource')-v('Position')+v('Original')
                return v(k)-v(b)
            vals=[];n=0
            for s in included:
                each={m:mean(difference(g) for g in bundle[s,m]) for m in HELD}
                d=balance(each,BLOCKS)
                vals.append(d)
                n+=sum(len(bundle[s,m]) for m in HELD)
                clusters.append(dict(method=name,label=k,ref=b,scene=s,delta=d,**each))
            test=estimate(vals)
            p,nz=signed_probability(vals)
            need(abs(p-test['p'])<1e-12 and nz==test['nonzero'],'exact independent signed rank')
            tests.append(dict(method=name,label=k,ref=b,cases=n,**test))
    require_equal(len(tests),12,'one family')
    for r in holm(tests):
        r['direction']=1 if r['holm']<.05 and r['lo']>0 and r['delta']>0 else -1 if r['holm']<.05 and r['hi']<0 and r['delta']<0 else 0
    return tests,clusters,denom

def aggregate_split(out,measured,calls):
    table(out/'calls.csv',calls);table(out/'scored.csv',measured)
    aggregate(out,'responses',measured,describe,{'':'variant','_maps':'profile variant','_context':'context variant',
                                                '_both':'profile context variant'})
    tests,clusters,denom=inference(measured)
    table(out/'tests.csv',tests);table(out/'clusters.csv',clusters);table(out/'inclusion.csv',denom)
    summary=dict(questions=len(calls),prompts=sum(r['inputs'] for r in calls),outputs=sum(r['outputs'] for r in calls),
        cases=len(measured)//4,usable=sum(int(r['usable']) for r in measured)//4,
        included=sum(r['retained'] for r in denom),excluded=[r['scene'] for r in denom if not r['retained']],
        held_cases=tests[0]['cases'],tests=len(tests),assembly=assembly4())
    write(out/'summary.json',summary)
    return summary

def run(out,live,source,keep):
    need(live==(source is not None),'must collect branches separately before live questions')
    cases,queries=branches(out,source if live else C8)
    if live:capture(out,cases,queries)
    calls=list(replay_text(out if live else C8,cases,queries))
    summary=aggregate_split(out/'derived',list(score(cases,calls)),calls)
    if keep:
        need(live and not C8.exists(),'new live questions only')
        archive(out,C8);archive(out/'derived',C8/'derived')
        for seed in SEEDS:archive_runs(source/f'forks/s{seed}',C8/f'forks/s{seed}')
        require_equal(normhash(out/'responses.jsonl'),normhash(C8/'responses.jsonl'),'raw response archive')
    elif not live:equivalent(out/'derived',C8/'derived')
    print('COMPLETE C8',summary,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true')
    p.add_argument('--branches',action='store_true')
    p.add_argument('--source',type=Path)
    a=p.parse_args()
    if a.branches:
        need(not a.live and not a.source and not a.keep,'branch generation only')
        branches(fresh(a.out))
    else:run(fresh(a.out),a.live,a.source,a.keep)
