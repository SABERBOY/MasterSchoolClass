"""P. Controlled inference budgets. Live acquisition and independent, no-server evaluation."""
from validation import *
from budget import Budget,ELIGIBLE,ROUTES,LEARNERS,PL,PRE,signature
from online_audit import pct
from effects import clusters,CLUSTER_SEED
from distill import Models
from batch3 import cost

ECON=FIELDS+('tokens','rpc_ms','invocations','rejected_tokens','not_used_tokens')
def design1():
    s=matrix('P1b',1021000,24,['Fusion','Student','State','One',*ROUTES,'script'])
    need(sum(map(size_k,s))==8640 and len(s)==162,'dev budget size')
    return s

def primary1():
    return [(k,'Fusion') for k in (*LEARNERS,'State','Rule','Push')]+[
        (k,'Student') for k in ELIGIBLE]+[('Student','State'),('One','State')]

def dev_acquire(out):
    checks=load(PRE/'checks.json')
    require_equal([r['mode'] for r in checks],[*LEARNERS,'SkipHold'],'probe pass')
    need(all(r['requests']==128 and r['mutations'] for r in checks),'preflight')
    collect(out,design1(),Budget(),dispatch)

def shared_inputs(src,tasks,events,active,out,models=None):
    """Compare every physically generated question that occurred more than once.
    Compute candidates on all teacher observations separately; never use as a cost observation.
    """
    from meter import probe_answers
    full={(e['episode'],e['id']):e for e in events if e['label']=='Fusion'}
    texts={};seen_one=set();seen_five=set();n=0
    host=[];obs=[];probe=[];tok=[]
    for t in tasks:
        k=t['kind']
        if k=='script':continue
        for x in lines(src/location(t)/'rpc.jsonl')[2:]:
            q=x['query'];r=x['reply']
            if r.get('probes'):
                probes=probe_answers(r)
                for w,p in zip(x['wire'],probes):
                    h=signature(w);data=signature(p)
                    if h in texts:require_equal(texts[h],data,'identical question has different answer')
                    texts[h]=data;n+=1
                    (seen_one if len(probes)==1 else seen_five).add(h)
            if k=='Fusion':
                e=full.pop((q['episode'],q['request_id']))
                host.append(e);obs.append(wireinput(q)[0]);probe.append([p['value'] for p in r['probes']])
                tok.append([p['prompt_tokens']+p['completion_tokens'] for p in r['probes']])
    need(not full and host and n==sum(e['invocations'] for e in events),'all charges')
    comparison=dict(invocations=n,distinct=len(texts),one_questions=len(seen_one),common=len(seen_one&seen_five),
         distinct_full_questions=len(seen_five),different_answers=0,host=len(host))
    write(out/'overlap.json',comparison)
    m=models or Models();tab,delta=m.panel(np.asarray(obs),np.asarray(probe));ref=tab['Fusion'][0]
    require_equal([POSTURES[z] for z in ref],[e['tag'] for e in host],'teacher labels')
    costs=np.array(tok)
    def rowinfo(rows):
        sz=len(rows);correct=sum(x['same'] for x in rows)
        return dict(n=sz,same=correct,agreement=correct/sz,errors=sz-correct,
           projected_invocations=sum(x['projected_invocations'] for x in rows),
           projected_tokens=sum(x['projected_tokens'] for x in rows),
           full_tokens=sum(x['tokens'] for x in rows))
    ps=[]
    for k in active:
        z,nums=tab[k]
        for i,e in enumerate(host):
            ps.append(dict(label=k,**{f:e[f] for f in ('profile','scene','episode','id','lag','seed','opponent','tag','tokens','admission','executed')},
                 alternative=POSTURES[z[i]],same=int(z[i]==ref[i]),margin=delta[i],
                 projected_invocations=int(nums[i]),projected_tokens=int(costs[i,m.index] if nums[i]==1 else e['tokens'] if nums[i] else 0)))
    table(out/'projections.csv',ps)
    aggregate(out,'agreement',ps,rowinfo,{'':'profile label','_lag':'profile label lag','_execution':'profile label executed',
          '_scene':'profile label scene','_source':'profile label projected_invocations','_tag':'profile label tag'})
    return ps

def operating(rows):
    n=len(rows)
    used=[x for x in rows if x['executed']]
    rc=[x for x in rows if x['invocations']>0]
    return dict(requests=n,executed=len(used),paid=len(rc),paid_fraction=len(rc)/n,
            generated=sum(r['invocations'] for r in rows),tokens=sum(r['tokens'] for r in rows),
            ms=sum(r['ms'] for r in rows),unexecuted_tokens=sum(r['tokens'] for r in rows if not r['executed']),
            **{f'ms_p{p}':pct([r['ms'] for r in rows],p/100) for p in (50,90,95,99)},
            **{f'paid_ms_p{p}':pct([r['ms'] for r in rc],p/100) for p in (50,95,99)})

def spent(out,events):
    aggregate(out,'cost',events,operating,{'':'profile label','_route':'profile label source','_resolution':'profile label resolution',
         '_lag':'profile label lag','_admission':'profile label admission','_warm_excluded':'profile label first'})

def relative(rows,ref='Fusion'):
    n=len(set(g['scene'] for g in rows))
    draw=np.random.default_rng(CLUSTER_SEED).integers(0,n,(10000,n))
    weights=np.array([(draw==i).sum(axis=1) for i in range(n)],dtype=float).T
    labels=sorted(set(r['label'] for r in rows)-{ref})
    for k in labels:
        pairs=matched(rows,k,ref)
        info=dict(label=k,ref=ref,scenes=n,pairs=len(pairs))
        for field in ('tokens','tokens_min','rpc_ms','rpc_min','invocations'):
            a=clusters(pairs,field)
            def rate(z):
                need(np.all(z[...,2]>0),'reference paid')
                return 1-z[...,0]*z[...,3]/(z[...,2]*z[...,1])
            lo,hi=np.quantile(rate(np.einsum('ij,jk->ik',weights,a)),[.025,.975])
            info.update({field+'_saving':float(rate(a.sum(axis=0))),field+'_lo':float(lo),field+'_hi':float(hi)})
        yield info

def evaluate_economy(out,g,ev,ps,active,dev):
    spent(out,ev)
    savings=list(relative(g));table(out/'savings.csv',savings)
    validation={r['label']:float(r['loss_delta']) for r in records(PL.parent/'check','comparison')}
    scores=[];choices=[]
    for k in active:
        q=quality_deltas(g,ev,k,'Fusion')
        h=[r for r in ps if r['label']==k]
        total=mean(r['same'] for r in h)
        low=min(mean(r['same'] for r in h if r['lag']==lag) for lag in LAGS)
        s=next(r for r in savings if r['label']==k)
        least=min(s[f+'_saving'] for f in ('tokens','tokens_min','rpc_ms','rpc_min'))
        flags=criteria(q,total>=.985 and low>=.97 and validation[k]<=.005+1e-12 and least>=.3,overall=-.02,tier=-.04,coverage=-.03,soft=.02)
        usage=summary([t for t in g if t['label']==k])['tokens_min']
        scores.append(dict(**flags,eligible=k in ELIGIBLE,agreement=total,min_lag=low,
                          loss_delta=validation[k],minimum_saving=least,tokens_min=usage))
        if k in ELIGIBLE and flags['passed']:choices.append((usage,-total,ELIGIBLE.index(k),k))
    table(out/'criteria.csv',scores)
    candidates=[x[-1] for x in sorted(choices)]
    if dev:
        decision=dict(eligible=candidates,selected=candidates[0] if candidates else None,
                 dev=normhash(PL/'frozen.json'),primary='Fusion',admissible=bool(candidates))
        print('dev screening',decision,flush=True);write(out/'decision.json',decision)
    return scores

def screening(out,base,keep):
    tasks=design1();dest=D/'P1b';src=base or dest;policy=Budget()
    g,ev=report(src,out,tasks,primary1(),policy,fields=ECON,deep=bool(base))
    active=(*LEARNERS,'State');d=out/'derived'
    ps=shared_inputs(src,tasks,ev,active,d)
    evaluate_economy(d,g,ev,ps,active,True)
    if keep:
        need(base is not None,'acquisition')
        publish(src,out,dest,tasks)
    if not base:equivalent(d,dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();screening(fresh(a.out),a.source,a.keep)
