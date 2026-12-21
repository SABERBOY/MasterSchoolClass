"""A9/B6. What can and cannot be distinguished from the first visible message?"""
from a_run import schedule,A1,Crossing
from base4 import *
from potential import anchors,archive_runs
from local_history import expanded
from wire4 import read_batch
from itertools import permutations,combinations,product
from argparse import ArgumentParser

AP=P/'A9'
BP=P/'B6'
GROUPS=('lag','seed','opponent')
SUBS=[x for i in range(4) for x in combinations(GROUPS,i)]
ORDER=list(permutations(GROUPS))
EPS=1e-10
def name(keys):
    return '+'.join(k for k in GROUPS if k in keys) or 'none'

def acquire(src,first=False):
    tasks=schedule();require_equal(load(src/'schedule.json'),tasks,'match A1')
    policy=Crossing();points=[];trace=[]
    for t in tasks:
        if t['kind']!=F0:continue
        loc=src/location(t)
        g,ev,*_=read_batch(loc,t,src.is_relative_to(ROOT/'runs'),policy)
        item=list(anchors(loc,dict(t,stage='A9',split=F0),ev))
        points.extend(q for q in item if q['id']==1)
        valid=[e for e in ev if e['id']==1]
        require_equal(len(valid),len(g),'one initial request')
        for e in valid:
            need(e['snap']==0 and e['invocations']==5 and e['prompt_key'],'actual opening scores')
            trace.append({k:e[k] for k in ('episode','case_id','prompt_key','seed','scene','opponent','lag','snap','receive',
                                             'eligibility','admission','activation','tag','invocations')})
        if first:break
    require_equal({x['case_id'] for x in points},{x['case_id'] for x in trace if x['eligibility']=='matched'},'support')
    require_equal(len(trace),48 if first else 2304,'panel')
    print('STARTS',len(trace),len(points),sum(x['invocations'] for x in trace),now(),flush=True)
    return points,trace

def obs(x):
    return tuple(float(x[k]) for k in OBS)
def levels(row,keys):
    return tuple(str(row[k]) for k in keys)
def key(row,keys):
    return '|'.join(levels(row,keys)) or 'all'

def partition(v,columns):
    parts=defaultdict(list)
    for r in v:parts[key(r,columns)].append(r)
    return sorted(parts.items())

def optim(v,measure):
    # Enumerate ties and the intersection of best actions. No hidden tie breaking by elapsed time.
    results=[[float(r[measure+'_'+tag]) for tag in TAGS] for r in v]
    scores=[math.fsum(s)/len(v) for s in zip(*results)]
    top=max(scores)
    tied=[tag for tag,x in zip(TAGS,scores) if top-x<=EPS]
    common=[tag for i,tag in enumerate(TAGS) if all(max(x)-x[i]<=EPS for x in results)]
    oracle=mean(max(x) for x in results)
    floor=mean(min(x) for x in results)
    need(top<=oracle+EPS and top>=floor-EPS,'group optimum')
    return dict(n=len(v),best=top,oracle=oracle,lost=oracle-top,floor=floor,has_common=int(bool(common)),
         common='|'.join(common),maxima='|'.join(tied),choice=TAGS[scores.index(top)],**dict(zip(TAGS,scores)))

def ambiguity(v):
    cuts=[];summary=[];values={}
    for metric in ('u','win'):
        for what,cols in [('observable',OBS),('text',('prompt_key',))]+[('scene+'+name(k),('scene',*k)) for k in SUBS]:
            if cols==OBS:
                grouped_obs=defaultdict(list)
                for r in v:grouped_obs[str(obs(r))].append(r)
                groups=sorted(grouped_obs.items())
            else:groups=partition(v,cols)
            rows=[dict(metric=metric,known=what,cell=k,**optim(a,metric)) for k,a in groups]
            cuts+=rows
            f=lambda k:math.fsum(r['n']*r[k] for r in rows)/len(v)
            values[metric,what]=f('best')
            summary.append(dict(metric=metric,known=what,n=len(v),cells=len(rows),
               common=sum(r['has_common'] for r in rows),conflicts=sum(r['n'] for r in rows if not r['has_common']),
               best=f('best'),oracle=f('oracle'),lost=f('lost')))
    increments=[];contributions=[]
    for metric in ('u','win'):
        start=values[metric,'scene+none'];end=values[metric,'scene+'+name(GROUPS)]
        for order in ORDER:
            keys=[];last=start
            for i,tag in enumerate(order):
                keys.append(tag);val=values[metric,'scene+'+name(keys)]
                need(val+EPS>=last,'conditioning reduces regret')
                increments.append(dict(metric=metric,sequence='>'.join(order),step=i+1,added=tag,old=last,new=val,gain=val-last))
                last=val
        for k in GROUPS:
            diffs=[x['gain'] for x in increments if x['metric']==metric and x['added']==k]
            contributions.append(dict(metric=metric,factor=k,mean=mean(diffs),min=min(diffs),max=max(diffs),
                                      total=end-start))
        need(abs(sum(r['mean'] for r in contributions if r['metric']==metric)-(end-start))<EPS,'six orders')
    return summary,cuts,increments,contributions

def balanced(rows,n):
    need(len({r['episode'] for r in rows})==len(rows),'one opening per episode')
    complete=[];detail=[]
    expected=set(product((5,15,30),SEEDS,OPP))
    for (s,),v in sorted(grouped(rows,['scene']).items()):
        units={(int(r['lag']),int(r['seed']),r['opponent']) for r in v}
        need(len(units)==len(v) and units.issubset(expected),'conditions')
        valid=[x for x in v if int(x['usable'])]
        tokens={x['prompt_key'] for x in v}
        visible={obs(x) for x in v}
        scores={tuple(float(x[k]) for k in SCORES) for x in v}
        ok=len(valid)==36 and len(visible)==len(tokens)==1
        detail.append(dict(scene=s,eligible=len(v),usable=len(valid),observations=len(visible),questions=len(tokens),
          vectors=len(scores),raw_tags=len({TAGS[int(np.argmax(z))] for z in scores}),submitted=len({r['tag'] for r in v}),included=int(ok)))
        if ok:complete+=valid
    need(len(detail)<=n and len(complete)>0,'balanced support for descriptive ceilings')
    return complete,detail

def current(v):
    model=load(P/'A4/derived/pair.json')
    o=matrices(v,OBS);z=matrices(v,SCORES)
    chosen={k:pick(s) for k,s in factorial(o,z).items()}
    chosen.update(v9e=z.argmax(axis=1),ScorePair=pick(predict(model,None,z)),SnapRule=prior(o,None,'State').argmax(axis=1))
    for i,tag in enumerate(TAGS):chosen['Only'+tag]=np.full(len(v),i)
    rows=[];trace=[]
    for k,indices in chosen.items():
        tags=[TAGS[i] for i in indices]
        if k==F0:require_equal(tags,[x['tag'] for x in v],'F0 original labels')
        if k=='SnapRule':require_equal(tags,[x['snap_rule'] for x in v],'prior')
        t=Counter(tags)
        rec=dict(label=k,n=len(v),**{z:t[z] for z in TAGS})
        for d in ('u','win','final','short'):
            cur=[float(x[d+'_'+tag]) for x,tag in zip(v,tags)]
            rec[d]=mean(cur)
            rec[d+'_regret']=mean(max(float(x[d+'_'+z]) for z in TAGS)-a for x,a in zip(v,cur))
            need(rec[d+'_regret']>=-EPS,'nonnegative regret')
        rows.append(rec)
    for j,r in enumerate(v):
        trace.append(dict(episode=r['episode'],case_id=r['case_id'],**{k:TAGS[y[j]] for k,y in chosen.items()}))
    return rows,trace

def fit(v):
    return [dict(known=name(f),cell=key0,**optim(rs,'u')) for f in SUBS for key0,rs in partition(v,f)]

def counterexamples(v):
    out=[]
    for (s,),rs in sorted(grouped(v,['scene']).items()):
        for k in GROUPS:
            found=False
            for _,g in partition(rs,[x for x in GROUPS if x!=k]):
                for a,b in combinations(sorted(g,key=lambda r:r['episode']),2):
                    ca=[z for z in TAGS if int(a['win_'+z])>int(b['win_'+z])]
                    cb=[z for z in TAGS if int(b['win_'+z])>int(a['win_'+z])]
                    if ca and cb:
                        z,y=ca[0],cb[0]
                        out.append(dict(scene=s,factor=k,first=a['episode'],second=b['episode'],prompt=a['prompt_key'],
                             a=z,b=y,first_a=a['win_'+z],first_b=a['win_'+y],second_a=b['win_'+z],second_b=b['win_'+y],
                             common='|'.join(t for t in TAGS if int(a['win_'+t]) and int(b['win_'+t]))))
                        found=True;break
                if found:break
    return out

def publish_measurements(d,rows,n):
    complete,counts=balanced(rows,n)
    table(d/'openings.csv',counts)
    ceilings,cells,increments,shares=ambiguity(complete)
    table(d/'limits.csv',ceilings);table(d/'partitions.csv',cells)
    table(d/'increments.csv',increments);table(d/'observable_gaps.csv',shares)
    policies,trace=current(complete)
    table(d/'methods.csv',policies);table(d/'choices.csv',trace)
    examples=counterexamples(complete)
    if examples:table(d/'reversals.csv',examples)
    return complete,dict(full=len(complete)//36,eligible=len(rows),usable=sum(int(r['usable']) for r in rows),
           scenes=n,questions=len({r['prompt_key'] for r in rows}),observations=len({obs(r) for r in rows}),
           repeated_scenes=sum(x['questions']==1 for x in counts),reversals=len(examples),
           constant_vectors=sum(x['vectors']==1 for x in counts),constant_label=sum(x['submitted']==1 for x in counts))

def develop(out,live,keep):
    d=out/'derived';pts,trace=acquire(P/'A1')
    table(d/'eligibility.csv',trace)
    result=expanded(out,AP,A1,64,pts,live)
    table(d/'potential.csv',result)
    complete,meta=publish_measurements(d,result,64)
    table(d/'frozen.csv',fit(complete))
    meta.update(branches=6*len(result),repeated=6*len(result),new_generations=0,
         used_generations=5*len(trace),filtering=dict(Counter(r['eligibility'] for r in trace)),estimator=normhash(d/'frozen.csv'))
    write(d/'settings.json',meta)
    if keep:
        need(live,'fresh')
        archive(d,AP/'derived')
        for s in SEEDS:archive_runs(out/f'forks/s{s}',AP/f'forks/s{s}')
    else:equivalent(d,AP/'derived')
    print('COMPLETE A9',meta,now(),flush=True)

def compare_frozen(v,locked):
    matrix={(r['known'],r['cell']):r['choice'] for r in locked};missing=Counter()
    need(len(matrix)==len(locked) and ('none','all') in matrix,'frozen choices')
    for f in SUBS:
        absent=[r for r in v if (name(f),key(r,f)) not in matrix]
        if absent:missing[name(f)]=len(absent)
    acts=[];stats=[]
    for f in SUBS:
        label=name(f)
        if label in missing:continue
        rec=[]
        for r in v:
            decide=matrix[label,key(r,f)];base=matrix['none','all']
            row=dict(known=label,episode=r['episode'],scene=int(r['scene']),case_id=r['case_id'],choice=decide,ref=base)
            for k in ('win','u'):
                row[k]=float(r[k+'_'+decide]);row[k+'_diff']=row[k]-float(r[k+'_'+base])
            rec.append(row)
        acts+=rec
        groups=sorted(grouped(rec,['scene']).items());n=len(groups)
        need(n>0 and all(len(g)==36 for _,g in groups),'full evaluation conditions')
        info=dict(known=label,n=len(rec),scenes=n,gain=sum(r['win_diff']>0 for r in rec),loss=sum(r['win_diff']<0 for r in rec),
                 changed=sum(r['choice']!=r['ref'] for r in rec),**{k:sum(r['choice']==k for r in rec) for k in TAGS})
        draws=np.random.default_rng(CLUSTER_SEED).integers(0,n,(10000,n))
        for key0 in ('u','win'):
            values=np.array([mean(x[key0+'_diff'] for x in g) for _,g in groups])
            l,h=np.quantile(values[draws].mean(1),[.025,.975])
            info[key0]=mean(x[key0] for x in rec);info[key0+'_diff']=float(values.mean())
            info[key0+'_lo']=float(l);info[key0+'_hi']=float(h)
        stats.append(info)
    return acts,stats,dict(missing)

def validate(out,keep):
    d0=AP/'derived';d=P/'B2/derived'
    require_equal(normhash(d0/'frozen.csv'),load(d0/'settings.json')['estimator'],'fit lock')
    rows=[r for r in records(d,'potential') if r['context']=='Approach' and r['bonus']=='0' and r['snap']=='0']
    support=[r for r in records(d,'coverage') if r['context']=='Approach' and r['bonus']=='0' and r['snap']=='0']
    require_equal({r['case_id'] for r in support if r['eligible']=='matched'},{r['case_id'] for r in rows},'matched B6')
    need(len(support)==3456 and all(r['id']=='1' for r in rows),'opening coverage')
    need({r['scene'] for r in rows}.isdisjoint(r['scene'] for r in records(d0,'eligibility')),'unseen scenes')
    complete,meta=publish_measurements(out,rows,96)
    acts,stats,missing=compare_frozen(complete,list(records(d0,'frozen')))
    table(out/'predictions.csv',acts);table(out/'held.csv',stats)
    meta.update(source=normhash(d/'potential.csv'),frozen=normhash(d0/'frozen.csv'),missing=missing,filtering=dict(Counter(x['eligible'] for x in support)),
                new_generations=0,new_branches=0)
    write(out/'settings.json',meta)
    release(out,BP,keep);print('COMPLETE B6',meta,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['A9','B6','first'])
    p.add_argument('out',type=Path);p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true')
    p.add_argument('--source',type=Path);a=p.parse_args()
    if a.task=='first':
        pts,trace=acquire(a.source.resolve(),True)
        table(fresh(a.out)/'eligibility.csv',trace)
    else:
        need(not a.source,'use final A1')
        if a.task=='A9':develop(fresh(a.out),a.live,a.keep)
        else:
            need(not a.live,'frozen held-out application')
            validate(fresh(a.out),a.keep)
