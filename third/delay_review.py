"""H1/H2. Reconcile the submitting client against every final upstream generation."""
from delay import *

def parse_http(v):
    need(v['status']==200 and not v.get('error') and v['path']=='/v1/chat/completions','successful upstream')
    need(v['start']<=v['received']<=v['released']<=v['end'] and v['released']-v['start']>=FLOOR,'actual floor')
    require_equal(type(v['write_ok']),bool,'downstream write state')
    data=v['body'];u=data['usage'];a=u['prompt_tokens'];b=u['completion_tokens']
    need(a>0 and b>0 and u.get('total_tokens',a+b)==a+b,'backend tokens')
    item,=data['choices'];tag=item['message']['content']
    lp={s['token']:s['logprob'] for s in item['logprobs']['content'][0]['top_logprobs']}
    need(item['finish_reason']=='stop' and set(lp)=={'Y','N'} and tag in lp and lp[tag]>=max(lp.values())-1e-7,'legal answer')
    return tag,lp,a,b

def rejoin(root,xs):
    rs=sorted(lines(root/'upstream.jsonl'),key=lambda v:v['seq'])
    d=load(root/'drained.json')
    require_equal((d['issued'],d['completed'],d['failures']),(len(rs),len(rs),[]),'drained and complete')
    require_equal([r['seq'] for r in rs],list(range(1,len(rs)+1)),'sequence')
    bills=[];k=0
    for x in xs:
        q=x['query'];r=x['reply'];questions=x['wire'] or [];ps=r.get('probes',[])
        late=int(r['source']=='DeadlineStudent')
        require_equal(len(questions),len(ps)+late,'observed and cancelled probes')
        a=b=discard=0
        for j,w in enumerate(questions):
            u=rs[k];k+=1
            check_probe(q,w,j)
            require_equal(signature(w),u['question'],'sent question')
            raw,lp,n,m=parse_http(u);a+=n;b+=m
            if j<len(ps):
                p=ps[j]
                require_equal((p['raw'],{s['token']:s['logprob'] for s in p['scores']},p['prompt_tokens'],p['completion_tokens']),
                    (raw,lp,n,m),'client sample paired with original server response')
                need(p['ms']>=FLOOR/1e6-3 and u['write_ok'],'delivered after wait')
            else:discard+=n+m
        require_equal(a+b-discard,sum(cost(x)[:2]),'account for cancelled work')
        bills.append(dict(backend_calls=len(questions),backend_tokens=a+b,cancelled_calls=late,cancelled_tokens=discard,
                         known_calls=len(ps),known_tokens=sum(cost(x)[:2]),skips=int(r['source']=='PausedStudent')))
    require_equal(k,len(rs),'every upstream question')
    return bills

BILL=['backend_calls','backend_tokens','cancelled_calls','cancelled_tokens','known_calls','known_tokens','skips']
def tally(v):
    return {k:sum(r[k] for r in v) for k in BILL}

def fixed(src,d,real=True):
    p=Slow();pairs=anchors(p.m);plan=load(src/'plan.json')
    require_equal((plan['methods'],plan['live']),({k:properties(p,k) for k in FIXED},real),'genuine service configuration')
    xs={};bills={};done=load(src/'done.json')
    for k in FIXED:
        root=src/k;z=dict(kind=k)
        xs[k]=lines(root/'rpc.jsonl');need(len(xs[k])==65,'one warm and 64 formal inputs')
        for j,x in enumerate(xs[k]):p(x,z,j)
        bills[k]=rejoin(root,xs[k])
        require_equal(tally(bills[k])['backend_calls'],done['counts'][k],'final count')
    clients=lines(src/'client.jsonl');need(len(clients)==195,'full receipt')
    rows=[];last=0
    for i,(q,ref,w) in enumerate([pairs[0]]+pairs):
        complete=xs['Route65'][i]['reply']
        for pos,k in enumerate(ordering(max(0,i-1))):
            x=xs[k][i];r=x['reply'];a=clients[i*3+pos];b=bills[k][i]
            require_equal((x['query'],x['wire']),(q,w[:len(x['wire'])]),'same questions')
            require_equal([a[f] for f in ('index','position','arm','source','tag')],[i,pos,k,r['source'],r['tag']],'issued order')
            need(last<=a['start']<a['ready']<=a['drained'],'only one request');last=a['drained']
            delta=max((abs(y['value']-ref['probes'][j]['value']) for j,y in enumerate(r.get('probes',[]))),default=None)
            rows.append(dict(kind=k,index=i,warm=int(i==0),position=pos,episode=q['episode'],id=q['request_id'],source=r['source'],
                 historical=ref['tag'],same_input=complete['tag'],tag=r['tag'],equal_history=int(r['tag']==ref['tag']),
                 equal_full=int(r['tag']==complete['tag']),max_diff=delta,sidecar_ms=r['inference_ms'],
                 client_ms=(a['ready']-a['start'])/1e6,settled_ms=(a['drained']-a['start'])/1e6,**b))
    table(d/'requests.csv',rows)
    def per(g):
        dt=[x['client_ms'] for x in g]
        return dict(n=len(g),full=sum(x['source']=='Full' for x in g),deadline=sum(x['source']=='DeadlineStudent' for x in g),
             equal_history=sum(x['equal_history'] for x in g),equal_full=sum(x['equal_full'] for x in g),
             max_diff=max((x['max_diff'] for x in g if x['max_diff'] is not None),default=None),
             p50=pct(dt,.50),p95=pct(dt,.95),maximum=max(dt),over500=sum(x>500 for x in dt),over1500=sum(x>1500 for x in dt),
             settled_p50=pct([x['settled_ms'] for x in g],.50),**tally(g))
    groups=summarize(rows,['warm','kind'],per)
    table(d/'groups.csv',groups)
    for r in groups:
        if not r['warm']:print(r,flush=True)
    write(d/'receipt.json',dict(inputs=64,requests=192,**tally([x for x in rows if not x['warm']]),
          warm=tally([x for x in rows if x['warm']]),live=real))
    print('COMPLETE H1',len(rows),'including repeats and primes',flush=True)

def pair_paths(base,tasks,parts,d):
    g={k:{(r['scene'],r['seed'],r['opponent']):r for r in parts[k,'original'][0]} for k in MODES}
    comparisons=[('Pause','Fast'),('Patient','Route65'),('Fast','Student'),('Pause','Student'),('Fast','Route65'),('Student','Route65')]
    games=[];cross=[];aggregates=[]
    for x,y in comparisons:
        need(len(g[x])==len(g[y])==24 and g[x].keys()==g[y].keys(),'same encounters')
        comp=dict(kind=x,ref=y)
        for key,a in sorted(g[x].items()):
            b=g[y][key]
            games.append(dict(**comp,episode=a['episode'],scene=key[0],seed=key[1],opponent=key[2],
                identical=int(a['digest']==b['digest']),result=a['result'],baseline=b['result'],
                gain=int(a['win']>b['win']),loss=int(a['win']<b['win']),
                tokens=a['backend_tokens'],base_tokens=b['backend_tokens'],ticks=a['ticks'],base_ticks=b['ticks']))
        for t in tasks:
            if t['kind']!=x:continue
            z=base/location(t)
            e={f:int(normhash(z/'original'/(f+'.csv'))==normhash(z.parent/y/'original'/(f+'.csv'))) for f in FILES}
            cross.append(dict(**comp,block=t['block'],**e,all_equal=int(all(e.values()))))
        rows=games[-24:]
        sums=lambda k:sum(r[k] for r in rows)
        token_ratio=sums('tokens')/sums('base_tokens') if sums('base_tokens') else None
        aggregates.append(dict(**comp,matches=len(rows),same=sums('identical'),gain=sums('gain'),loss=sums('loss'),
            exact_blocks=sum(r['all_equal'] for r in cross[-6:]),tokens=sums('tokens'),base_tokens=sums('base_tokens'),
            saving=1-token_ratio if token_ratio is not None else None,
            minute_saving=1-token_ratio*sums('base_ticks')/sums('ticks') if token_ratio is not None else None))
    table(d/'matches.csv',games);table(d/'pairs.csv',aggregates);table(d/'cross.csv',cross)
    print('primary pairs',aggregates[:2],flush=True)

def wall_report(out,base,keep):
    src=base or D/'H2';tasks=hdesign();policy=Slow()
    require_equal(load(src/'schedule.json'),tasks,'H2 protocol')
    d=out/'derived';d.mkdir()
    batches=[];upstream=[]
    panels=defaultdict(lambda:[[] for _ in range(5)])
    for t in tasks:
        path=src/location(t);k=t['kind']
        record,parts=wall_block(src,t,policy,out/f"answers-{t['order']}.csv",bool(base))
        batches.extend(record)
        xs=lines(path/'rpc.jsonl');bills=rejoin(path,xs)
        by_id={};by_ep=defaultdict(list)
        for j,(x,billrow) in enumerate(zip(xs,bills)):
            q=x['query'];r=x['reply']
            if j>=3:
                by_id[q['episode'],q['request_id']]=billrow;by_ep[q['episode']].append(billrow)
            upstream.append(dict(order=t['order'],kind=k,seed=t['seed'],scene=t['start'],episode=q['episode'],id=q['request_id'],
                   warm=int(j<3),source=r['source'],tag=r['tag'],sidecar_ms=r['inference_ms'],**billrow))
        for e in parts['original'][1]:
            data=by_id.pop((e['episode'],e['id']))
            require_equal((data['known_calls'],data['known_tokens']),(e['invocations'],e['tokens']),'visible costs')
            e.update(data)
        need(not by_id,'all events')
        for g in parts['original'][0]:g.update(tally(by_ep[g['episode']]))
        for mode,q in parts.items():addparts(panels[k,mode],q)
    table(d/'batches.csv',batches);table(d/'backend.csv',upstream)
    table(d/'warm.csv',summarize([r for r in upstream if r['warm']],['kind'],tally))
    timing=[]
    for k in MODES:
        parts=panels[k,'original']
        m=measured(parts);g,events=parts[:2]
        require_equal((m['matches'],m['E2'],m['continued_bad']),(24,0,0),'completed games')
        require_equal(tally(g),tally(events),'backend accounting')
        delivered=[e for e in events if e['receive']>=0]
        count=Counter(e['source'] for e in events)
        timing.append(dict(kind=k,**m,**tally(g),backend_min=600*tally(g)['backend_tokens']/sum(r['ticks'] for r in g),
              completed=count['Full'],deadline=count['DeadlineStudent'],local=count['Local'],
              first_three=sum(e['elapsed_sim_s']<=1.5 for e in delivered),strictly_third=sum(e['elapsed_sim_s']==1.5 for e in delivered)))
    table(d/'timing.csv',timing)
    for j,f in enumerate(['games','events']):table(d/(f+'.csv'),[r for k in MODES for r in panels[k,'original'][j]])
    pair_paths(src,tasks,panels,d)
    body=[r for r in upstream if not r['warm']];warm=[r for r in upstream if r['warm']]
    require_equal(len(warm),90,'preparation')
    result=dict(games=sum(x['matches'] for x in timing),replays=sum(len(panels[k,'replay'][0]) for k in MODES),
          requests=len(body),warm_requests=len(warm),**tally(body),warm=tally(warm),E2=sum(x['E2'] for x in timing),
          decisions=sum(x['decisions'] for x in timing),frames=sum(x['frames'] for x in timing))
    require_equal((result['games'],result['replays']),(120,120),'size')
    write(d/'receipt.json',result)
    if keep:
        need(base is not None,'collect first')
        save_clocks(src,D/'H2',tasks,d)
    elif not base:equivalent(d,src/'derived')
    print('COMPLETE H2',result,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['H1','H2']);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    if a.stage=='H1':
        assemble(fresh(out/'check'),False)
        target=D/'H1';derived=out/'derived';derived.mkdir()
        fixed(a.source or target,derived)
        if a.keep:
            need(a.source is not None,'live required');savearchive(a.source,target);savearchive(derived,target/'derived')
        if a.keep or not a.source:equivalent(derived,target/'derived')
    else:wall_report(out,a.source,a.keep)
