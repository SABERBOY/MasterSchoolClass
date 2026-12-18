"""Paired estimands and exact finite signed-rank distributions using only numpy + stdlib."""
from lab3 import *
from ledger import totals,TALLY
CLUSTER_SEED=93757

def rate(rows,field,den=None):
    return sum(r[field] for r in rows)/(sum(r[den] for r in rows) if den else len(rows))

def summary(rows):
    t=totals(rows)
    for k in ('tokens','input_tokens','output_tokens','invocations','rejected_tokens','not_used_tokens','ended_tokens','ticks','rpc_ms',
              'rejected_ms','unused_ms','wait_ms','rapid','backtrack','fallback_runs','cpu_ge_05','preemptions'):
        t[k]=sum(g[k] for g in rows)
    t.update(soft=t['drift']+t['cooldown'],sim_seconds=t['ticks']/10,fallback_seconds=t['fallback']/2,
             mean_longest_fallback_s=rate(rows,'longest_fallback_s'),mean_advantage=rate(rows,'advantage'))
    for col in 'tokens invocations issued executed fallback_seconds actual_switches rapid backtrack rpc_ms ticks rejected_tokens not_used_tokens'.split():
        t[col+'_game']=t[col]/len(rows)
    for name,x,y in [('soft_fraction','soft','delivered'),('cost_rejected','rejected_tokens','tokens'),
                     ('cost_unused','not_used_tokens','tokens'),('rpc_ms_request','rpc_ms','issued'),
                     ('other_than_rule','first_other','executed'),('execution_rate','executed','issued')]:
        t[name]=proportion(t[x],t[y])
    for k in ('issued','invocations','tokens','rpc_ms','actual_switches','rapid','backtrack'):
        t[k+'_min']=60*t[k]/t['sim_seconds']
    for phase in ['response','recovery']:
        changed=[g for g in rows if g['switched']]
        events=[g for g in changed if g[phase+'_event']]
        t[phase+'_observed']=len(events);t[phase+'_censored']=len(changed)-len(events)
        t[phase+'_duration']=sum(r[phase+'_time_s'] for r in changed)
    return t

def labels(rows):
    out={}
    for k,rs in [('proposal',rows),('used',[r for r in rows if r['executed']]),('late',[r for r in rows if r['first']==0])]:
        counts=Counter(r['tag'] for r in rs)
        out[k]=len(rs)
        for z in POSTURES:out[k+'_'+z]=counts[z]
        out[k+'_max']=proportion(max(counts.values(),default=0),len(rs))
        out[k+'_classes']=len(counts)
        out[k+'_entropy']=-sum(n/len(rs)*math.log2(n/len(rs)) for n in counts.values())
    out['agreement']=mean(r['tag']==r['snap_rule'] for r in rows)
    out['all_no']=sum(r['probe_all_no'] for r in rows)
    out['calls_without_generation']=sum(r['invocations']==0 for r in rows)
    out['p50_rpc_ms'],out['p95_rpc_ms'],out['p99_rpc_ms']=map(float,np.quantile([r['ms'] for r in rows],[.5,.95,.99]))
    return out

def matched(rows,x,y):
    cells=defaultdict(dict)
    for r in rows:
        if r['label'] not in (x,y):continue
        k=tuple(r[c] for c in ('profile','scene','seed','opponent','lag'))
        need(r['label'] not in cells[k],'duplicate pair')
        cells[k][r['label']]=r
    need(cells and all(set(v)=={x,y} for v in cells.values()),'missing pair')
    return [(c[x],c[y]) for k,c in sorted(cells.items())]

def exact_binary(gain,loss):
    n=gain+loss
    return min(1.,(2*sum(math.comb(n,i) for i in range(min(gain,loss)+1)))/(2**n))

def exact_rank(ds):
    nz=sorted((abs(x),x>0) for x in (round(float(d),8) for d in ds) if x!=0)
    pos=0;ranks=[]
    for value,group in itertools.groupby(nz,lambda e:e[0]):
        group=list(group);r=2*len(ranks)+len(group)+1
        ranks.extend([r]*len(group));pos+=r*sum(up for _,up in group)
    ways=[1]
    for score in ranks:
        old=ways;ways=old+[0]*score
        for i,n in enumerate(old):ways[i+score]+=n
    n=len(nz)
    return n,min(1.,2*sum(ways[:min(pos,sum(ranks)-pos)+1])/(2**n))

def holm(tests):
    current=0.
    for i,t in enumerate(sorted(tests,key=lambda r:r['p'])):
        current=max(current,min(1.,t['p']*(len(tests)-i)))
        t.update(holm=current)
    return tests

def metric(g,k):
    if k=='win':return int(g['result']==1),1
    if k=='soft':return g['drift']+g['cooldown'],g['delivered']
    if k=='coverage':return g['proposal_steps'],g['eligible']
    if k=='fallback':return g['fallback'],g['decisions']
    if k=='tokens_min':return 600*g['tokens'],g['ticks']
    if k=='rpc_min':return 600*g['rpc_ms'],g['ticks']
    if k=='rpc_req':return g['rpc_ms'],g['issued']
    return g[k],1

def clusters(pairs,name):
    groups=grouped([{'scene':a['scene'],'x':a,'y':b} for a,b in pairs],['scene'])
    need(len(set(map(len,groups.values())))==1,'unbalanced cluster')
    arr=np.array([[sum(metric(r[z],name)[i] for r in g) for z in ['x','y'] for i in (0,1)]
                  for k,g in sorted(groups.items())],dtype=float)
    need(np.isfinite(arr).all() and (arr[:,[1,3]]>0).all(),'incomplete metrics')
    return arr

def diff(z):return z[...,0]/z[...,1]-z[...,2]/z[...,3]

def paired_block(pairs,fields=('win','coverage','soft','fallback','advantage'),tests=None,group=None):
    w=[(a['result']==1,b['result']==1) for a,b in pairs]
    result=dict(pairs=len(pairs),scenes=len({a['scene'] for a,b in pairs}),wins=sum(a for a,b in w),
           ref_wins=sum(b for a,b in w),gain=sum(a and not b for a,b in w),loss=sum(b and not a for a,b in w),
           identical=sum(a['digest']==b['digest'] for a,b in pairs))
    if tests is not None and 'win' in fields:
        tests.append(dict(**group,metric='win',test='McNemar',units='game',n=len(w),nonzero=result['gain']+result['loss'],
                       estimate=(result['gain']-result['loss'])/len(w),p=exact_binary(result['gain'],result['loss'])))
    n=result['scenes'];draw=np.random.default_rng(CLUSTER_SEED).integers(0,n,(10000,n))
    # Count multiplicities without reducing the variable-denominator ratios to a mean of ratios.
    weights=np.empty((10000,n),dtype=float)
    for i in range(n):weights[:,i]=(draw==i).sum(axis=1)
    for field in fields:
        a=clusters(pairs,field);v=diff(a);point=diff(a.sum(axis=0))
        lo,hi=np.quantile(diff(np.einsum('ij,jk->ik',weights,a)),[.025,.975])
        result.update({field+'_delta':float(point),field+'_lo':float(lo),field+'_hi':float(hi)})
        if tests is not None and field in ('win','soft','coverage','advantage','tokens_min','rpc_min'):
            m,p=exact_rank(v)
            tests.append(dict(**group,metric=field,test='Wilcoxon',units='scene',n=n,nonzero=m,
                              estimate=float(np.mean(v)),p=p))
    return result

def get_pairs(rows,pairset,fields,cols='profile',tests=None,primary=None):
    for group,g in sorted(grouped(rows,cols.split()).items()):
        for x,y in pairset:
            info=dict(zip(cols.split(),group),label=x,ref=y)
            pairs=matched(g,x,y)
            dest=[] if tests is not None and (x,y) in primary else None
            effect=paired_block(pairs,fields,dest,info)
            if dest is not None:tests.extend(row for row in dest if row['metric'] in primary[x,y])
            yield dict(**info,**effect)

def cpu_stats(cpus):
    groups=defaultdict(list)
    for profile,label,lag,cpu in cpus:
        groups[profile,label,lag]+=cpu;groups[profile,label,0]+=cpu
    for (profile,label,lag),arr in sorted(groups.items()):
        q=np.quantile(arr,[.5,.95,.99])
        yield dict(profile=profile,label=label,lag=lag or 'all',steps=len(arr),p50_ms=q[0],p95_ms=q[1],
                   p99_ms=q[2],max_ms=max(arr),ge_05=sum(a>=.5 for a in arr))
