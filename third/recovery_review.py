"""H3. Independent counter, history, timing and billing audit for fault and released requests."""
from recovery3 import *

def answer(u,v):
    need(u['status']==200 and not u.get('error') and u['path']=='/v1/chat/completions','confirmed upstream')
    require_equal(u['floor'],v.floor,'formal delay')
    need(u['start']<=u['received']<=u['released']<=u['end'] and u['released']-u['start']>=v.floor,'response time floor')
    a=u['body'];usage=a['usage']
    one,=a['choices'];label=one['message']['content'];probs=one['logprobs']['content'][0]['top_logprobs']
    lp={z['token']:z['logprob'] for z in probs}
    need(one['finish_reason']=='stop' and set(lp)=={'Y','N'} and label in lp and lp[label]>=max(lp.values())-1e-7,'candidate')
    x,y=usage['prompt_tokens'],usage['completion_tokens']
    need(x>0 and y>0 and usage.get('total_tokens',x+y)==x+y,'receipt')
    return (label,lp,x,y)

def known(probe):
    return (probe['raw'],{g['token']:g['logprob'] for g in probe['scores']},probe['prompt_tokens'],probe['completion_tokens'])

def choice(p,k,x,v,left):
    q=x['query'];r=x['reply'];ep=q['episode']
    require_equal(q,v.q,'frozen history')
    need(not x['error'] and r['backend']=='hybrid' and r['inference_ms']>=0,'sidecar result')
    for f in ('episode','request_id','snapshot_tick'):require_equal(q[f],r[f],f)
    use=v.ordinal!=0
    skip=k=='Pause' and use and left[ep]>0
    n=len(x['wire'] or [])
    require_equal(x['wire'] or [],v.wire[:n],'same prompt')
    if skip:left[ep]-=1
    bypass='PausedStudent' if skip else 'Local'
    if not use or skip:
        require_equal(r['source'],bypass,'counter and local')
        no_generation(x);rank_check(p.m.student,q,None,r)
    elif r['source']=='Full':
        need(not v.floor,'forced completion impossible')
        Budget.__call__(p,x,dict(kind='Route65'),1)
    else:
        require_equal(r['source'],'DeadlineStudent','only deadline fallback')
        need(r['inference_ms']>=FAST_MS-10,'premature fallback')
        m=bill(x)
        need(0<=m<n==m+1<=5 and (not v.floor or m<2),'partial and last candidate')
        rank_check(p.m.student,q,None,r)
        if k=='Pause':left[ep]=2
    if r['source']!='Full':
        require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'public rule')
    return n

def bundle(root,b,seq,p,live):
    plan=load(root/'plan.json');finish=load(root/'done.json')
    require_equal((plan['block'],plan['n'],plan['live']),(b,len(seq),live),'real block')
    clients=lines(root/'client.jsonl');track={};events={};tx={};actual=Counter()
    ins=[warm(seq),*seq];need(len(clients)==2*len(ins),'client ledger')
    for k in PAIR:
        path=root/k
        events[k]=lines(path/'rpc.jsonl')
        need(len(events[k])==len(ins),'request archive')
        service=sorted(lines(path/'upstream.jsonl'),key=lambda u:u['seq'])
        stamp=load(path/'drained.json')
        require_equal((stamp['issued'],stamp['completed'],stamp['failures'],finish['counts'][k]),
                      (len(service),len(service),[],len(service)),'settlement')
        tx[k]=iter(service);track[k]=Counter()
    previous=0;outputs=[]
    for i,v in enumerate(ins):
        for position,k in enumerate(order(b,i)):
            client=clients[2*i+position];x=events[k][i];r=x['reply']
            require_equal((client['index'],client['position'],client['arm'],client['source'],client['tag']),
                          (i,position,k,r['source'],r['tag']),'order')
            start,ready,end=(client[f] for f in ['start','ready','drained'])
            need(previous<=start<ready<=end,'client overlap');previous=end
            before=track[k][v.q['episode']]
            sent=choice(p,k,x,v,track[k])
            after=track[k][v.q['episode']]
            probes=r.get('probes',[]);known_bill=sum(cost(x)[:2])
            amount=hidden=changed=0
            for j in range(sent):
                u=next(tx[k]);actual[k]+=1
                require_equal((u['index'],u['seq'],u['question']),(i,actual[k],signature(v.wire[j])),'candidate identity')
                need(start<=u['start']<=u['end']<=end,'timing scope')
                raw=answer(u,v);fee=raw[-1]+raw[-2]
                amount+=fee;changed+=int(raw!=known(v.teacher['probes'][j]))
                if j<len(probes):
                    require_equal(raw,known(probes[j]),'successful candidate')
                    need(u['write_ok'] and u['released']<=ready,'arrived')
                else:hidden+=fee
            require_equal((amount-hidden,sent-len(probes)),(known_bill,int(r['source']=='DeadlineStudent')),'all computation')
            full=r['source']=='Full'
            score_diff=0 if not full else int(any(abs(a-c)>1e-9 for a,c in zip(r['ranks'],v.teacher['ranks'])))
            if full and not changed:require_equal((score_diff,r['tag']),(0,v.teacher['tag']),'teacher ranking')
            point=v.ordinal;band='warm' if point<0 else ['local','first_slow','after1','after2','retry'][min(4,point)]
            outputs.append(dict(kind=k,block=b,index=i,warm=int(i==0),position=position,episode=v.q['episode'],
                id=v.q['request_id'],scene=v.event.get('scene',''),seed=v.event.get('seed',''),opponent=v.event.get('opponent',''),
                lag=v.event.get('lag',''),ordinal=point,band=band,before=before,after=after,source=r['source'],tag=r['tag'],
                original=v.teacher['tag'],same=int(r['tag']==v.teacher['tag']),full=int(full),cut=int(r['source']=='DeadlineStudent'),
                skip=int(r['source']=='PausedStudent'),calls=sent,backend=amount,known=known_bill,hidden=hidden,probe_change=changed,
                rank_change=score_diff,client=(ready-start)/1e6,settled=(end-start)/1e6,model_ms=r['inference_ms']))
    need(all(next(it,None) is None for it in tx.values()),'no unaccounted generation')
    return outputs

def groups(g):
    waits=[v['client'] for v in g]
    return dict(queries=len(g),histories=len({r['episode'] for r in g}),
          **{k:sum(x[k] for x in g) for k in ('full','cut','skip','same','calls','known','hidden','backend','probe_change','rank_change')},
          over500=sum(x>500 for x in waits),p50=pct(waits,.5),p95=pct(waits,.95),p99=pct(waits,.99),maximum=max(waits))
def individual(rows):
    for (ep,),group in sorted(grouped(rows,['episode']).items()):
        a,b=[[r for r in group if r['kind']==k] for k in PAIR]
        for x,y in zip(a,b,strict=True):
            for f in ('scene','opponent','seed','lag','ordinal','band','id','original'):
                require_equal(x[f],y[f],'same input')
            need(x['full']+x['cut']+int(x['band']=='local')==1,'fast decisions')
            in_window=int(x['ordinal'] in (2,3))
            yield dict(episode=ep,id=x['id'],scene=x['scene'],seed=x['seed'],opponent=x['opponent'],lag=x['lag'],
                band=x['band'],ordinal=x['ordinal'],early=in_window,fast=x['source'],pause=y['source'],
                fast_tag=x['tag'],pause_tag=y['tag'],original=x['original'],different=int(x['tag']!=y['tag']),
                missed=int(x['full'] and y['skip']),changed_miss=int(x['full'] and y['skip'] and x['tag']!=y['tag']),
                fast_full=x['full'],pause_full=y['full'],fast_tokens=x['backend'],pause_tokens=y['backend'])
def paired(g):
    d={k:sum(r[k] for r in g) for k in ('missed','changed_miss','different','fast_full','pause_full','fast_tokens','pause_tokens')}
    return dict(n=len(g),episodes=len({r['episode'] for r in g}),**d,saving=1-d['pause_tokens']/d['fast_tokens'] if d['fast_tokens'] else None)
def streams(g):
    paid=[r for r in g if r['ordinal']>0]
    def restore(k):return min([r['ordinal']-1 for r in paid if r[k+'_full']],default=-1)
    return dict(queries=len(g),paid=len(paid),fast_restored=restore('fast'),pause_restored=restore('pause'))
def episodes(g):
    return dict(n=len(g),**{'has_'+str(k):sum(r['paid']>=k+1 for r in g) for k in range(4)},
                **{k+'_restored':sum(r[k+'_restored']>=0 for r in g) for k in ('fast','pause')})
def audit(out,root,keep):
    p=Slow();blocks=series(p);plan=design(p,blocks,True)
    src=root or HERE
    require_equal(plan,load(src/'schedule.json'),'schedule')
    rows=[]
    for b,(name,part) in enumerate(blocks):
        rows+=bundle(src/name,b,part,p,True)
        print('reconciled',name,len(part),flush=True)
    d=out/'derived';formal=[r for r in rows if not r['warm']];priming=[r for r in rows if r['warm']]
    need(len(formal)==10280 and len(priming)==2*18,'all records')
    paired_rows=list(individual(formal));scope=[r for r in paired_rows if r['early']]
    need(len(scope)==1647 and all(x['pause']=='PausedStudent' for x in scope),'first two opportunities')
    stream=summarize(paired_rows,['episode'],streams)
    brief=dict(pairs=paired(paired_rows),window=paired(scope),episodes=episodes(stream),
               measurements=groups(formal),warm=groups(priming))
    table(d/'requests.csv',rows);table(d/'pairs.csv',paired_rows);table(d/'episodes.csv',stream)
    table(d/'groups.csv',summarize(formal,['kind'],groups))
    table(d/'phases.csv',summarize(formal,['kind','band'],groups))
    table(d/'timing.csv',summarize(formal,['block','kind'],groups))
    table(d/'missed.csv',summarize(paired_rows,['ordinal'],paired))
    table(d/'warm.csv',summarize(priming,['kind'],groups))
    write(d/'summary.json',brief)
    print('COMPLETE H3',brief,flush=True)
    if keep:
        need(root and not HERE.exists(),'publish once')
        savearchive(src,HERE);savearchive(d,HERE/'derived')
    if keep or root is None:equivalent(d,HERE/'derived')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();audit(fresh(a.out),a.source,a.keep)
