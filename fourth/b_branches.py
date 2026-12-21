"""B2. First shared class exposures: one controlled intervention with real query labels."""
from b_report import TARGET as B1
from b_build import *
from potential import archive_runs
from local_history import expanded,local_cases
from batch3 import read_batch
from collections import defaultdict

DEST=P/'B2'
POLICIES=['Fusion','State','Lex','Placebo','Raw']
def acquire(src):
    policy=ContextPolicy()
    exposures={(r['label'],r['episode']):r for r in records(src/'derived','opportunities') if int(r['entered'])}
    points=[];ledger=[]
    need(len(exposures)>0,'first arrival cohort')
    for t in plan():
        k=t['kind'];arm=arms()[k]
        if not arm['trigger']:continue
        p=src/location(t);g,ev,_,_,_=read_batch(p,t,False,policy)
        cases={(x['episode'],x['id']):x for x in local_cases(p,t,ev)}
        seen=set()
        for e,x in zip(ev,lines(p/'rpc.jsonl')[2:]):
            ep=e['episode'];q=x['query'];r=x['reply'];v=tuple(qfields(q).values())
            if context(v)!=arm['trigger'] or ep in seen:continue
            seen.add(ep);item=exposures.pop((k,ep))
            require_equal((int(item['first_id']),item['first_tag'],item['first_hash'],int(item['first_received'])),
                       (e['id'],e['tag'],e['hash'],e['receive']),'first exposure')
            need(e['invocations']==5 and e['source']=='Fusion','real vote at first treatment')
            status=e['eligible_at_receipt']
            uid=keyhash(t['stage'],k,ep,e['id'])
            info=dict(case_id=uid,label=k,context=arm['trigger'],bonus=int(bool(arm['bonus'])),episode=ep,scene=e['scene'],seed=e['seed'],
                opponent=e['opponent'],lag=e['lag'],id=e['id'],snap=e['snap'],eligible=status,reference=item['reference_tag'],
                proposal=r['tag'],vote=r['original'],receipt=e['receive'],admission=e['admission'],used=e['activation'])
            ledger.append(info)
            if status!='matched':continue
            a=cases[ep,e['id']]
            require_equal(a['case_id'],uid,'same branch ID')
            a.update(arm=k,context=arm['trigger'],bonus=info['bonus'],reference=info['reference'],vote=info['vote'],
                     **dict(zip(SCORES,[v['value'] for v in r['probes']])),prompt_key=e['prompt_key'])
            points.append(a)
    need(not exposures and len(points)==sum(e['eligible']=='matched' for e in ledger),'coverage')
    return points,ledger

def effects(rows):
    c=components();pool=np.asarray(load(BTARGET/'pool.json'))
    x=matrices(rows,OBS);z=matrices(rows,SCORES)
    bonus=matrices(rows,['bonus'])*.02*prior(x,None,'State')
    choices={k:pick(ranks(k,x,z,c,pool)+bonus) for k in POLICIES[:-1]}
    choices['Raw']=np.argmax(z,axis=1)
    processed=[]
    for i,r in enumerate(rows):
        selected={k:TAGS[int(v[i])] for k,v in choices.items()}
        require_equal((selected['Fusion'],selected['State'],selected['Raw']),
                      (r['tag'],r['reference'],r['vote']),'first-opportunity controls')
        best=max(r['u_'+a] for a in TAGS)
        processed.append(dict(**r,**{k+'_choice':v for k,v in selected.items()},best=best))
    return processed

def range_ratio(rs,f):
    if not rs:return None,None,None
    by=grouped(rs,['scene'])
    groups=[by.get((s,),[]) for s in range(STARTB,STARTB+N_SCENES)]
    need(sum(map(len,groups))==len(rs),'eligibility rows')
    v=np.array([[sum(f(x) for x in vals),len(vals)] for vals in groups])
    draw=np.random.default_rng(CLUSTER_SEED).integers(0,len(v),(10000,len(v)))
    num,den=v[draw].sum(1).T
    num,den=num[den>0],den[den>0]
    lo,hi=np.quantile(num/den,[.025,.975])
    return v[:,0].sum()/v[:,1].sum(),lo,hi

def result(v,k):
    tag=k+'_choice'
    def field(x,c):return x[c+'_'+x[tag]]
    good=[r for r in v if r['usable']]
    return dict(total=len(v),used=len(good),scenes=len({r['scene'] for r in good}),
                changed_vs_state=sum(r[tag]!=r['reference'] for r in good),
                loss=mean(r['best']-field(r,'u') for r in good) if good else None,
                win=mean(field(r,'win') for r in good) if good else None,
                final=mean(field(r,'final') for r in good) if good else None,
                short=mean(field(r,'short') for r in good) if good else None,
                **{z:sum(r[tag]==z for r in good) for z in TAGS})

def compared(v,k):
    r=[x for x in v if x['usable']]
    out=dict(total=len(v),used=len(r),scenes=len({x['scene'] for x in r}),
             different=sum(x['tag']!=x[k+'_choice'] for x in r))
    def diff(x,m):return x[m+'_'+x['tag']]-x[m+'_'+x[k+'_choice']]
    for m in ['win','u','short','final']:
        a,b,c=range_ratio(r,lambda x:diff(x,m))
        out.update({m+'_delta':a,m+'_lo':b,m+'_hi':c})
    out.update(gain=sum(diff(x,'win')>0 for x in r),loss=sum(diff(x,'win')<0 for x in r))
    return out

def run(out,live,keep):
    pts,events=acquire(B1)
    dest=out/'derived'
    table(dest/'coverage.csv',events)
    def fn(v):
        c=Counter(x['eligible'] for x in v)
        return dict(entries=len(v),**{k:c[k] for k in ['matched','ended','preemption','precondition']})
    table(dest/'support.csv',summarize(events,['bonus','context'],fn))
    print('collected',len(events),len(pts),'eligible',flush=True)
    v=expanded(out,DEST,STARTB,N_SCENES,pts,live)
    rows=effects(v)
    table(dest/'potential.csv',rows)
    table(dest/'results.csv',[dict(bonus=b,context=c,label=k,**result(u,k))
        for (b,c),u in sorted(grouped(rows,['bonus','context']).items()) for k in POLICIES])
    table(dest/'changes.csv',[dict(bonus=b,context=c,ref=k,**compared(u,k))
        for (b,c),u in sorted(grouped(rows,['bonus','context']).items()) for k in POLICIES[1:]])
    table(dest/'changes_lag.csv',[dict(bonus=b,context=c,lag=l,**compared(u,'State'))
        for (b,c,l),u in sorted(grouped(rows,['bonus','context','lag']).items())])
    for e in events:
        if e['eligible']=='matched':need(e['receipt']>=0,'must be delivered')
    summary=dict(exposures=len(events),coverage=dict(Counter(x['eligible'] for x in events)),points=len(rows),
        branches=6*len(rows),repeated=6*len(rows),usable=sum(r['usable'] for r in rows),
        data=normhash(B1/'derived/opportunities.csv'))
    write(dest/'summary.json',summary)
    if keep:
        need(live,'fresh')
        archive(dest,DEST/'derived')
        for s in SEEDS:archive_runs(out/f'forks/s{s}',DEST/f'forks/s{s}')
    elif (DEST/'derived').is_dir():equivalent(dest,DEST/'derived')
    print('COMPLETE',now(),summary,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.live,a.keep)
