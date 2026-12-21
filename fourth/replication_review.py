"""Prospective A6. The first two rows are difference-in-differences, not gains from a single cell."""
from replicate import *
from effects import clusters,diff

COMP=[((S1,LATER),(FIRST,S0)),((S1,HEX),(HONLY,S0)),((FIRST,S0),),((FIRST,S1),)]
def signed_sum(v):
    """Exact tail for a whole-opening sum, conditional on unsigned integer net wins."""
    counts=Counter(abs(int(x)) for x in v if x)
    total=sum(i*j for i,j in counts.items());cut=(total-abs(sum(v)))//2
    a=[1]+[0]*cut
    for val,count in sorted(counts.items()):
        parts=[comb(count,i) for i in range(count+1)]
        a=[sum(a[j-i*val]*parts[i] for i in range(min(j//val,count)+1)) for j in range(cut+1)]
    return min(1.,2*sum(a)/2**sum(counts.values()))

def locked_tests(ends):
    scenes=sorted({r['scene'] for r in ends});points=[]
    data={(k,s):sum(x['win'] for x in v) for (k,s),v in grouped(ends,['label','scene']).items()}
    tests=[]
    for comp in COMP:
        a,b=comp[0]
        net=[data[a,s]-data[b,s] for s in scenes]
        if len(comp)==2:
            c,d=comp[1];net=[x-data[c,s]+data[d,s] for s,x in zip(scenes,net)]
            a,b=a+'-'+b,c+'-'+d
        t=estimate([d/36 for d in net])
        tests.append(dict(label=a,ref=b,unit='scene',test='Wilcoxon',metric='win',**t,
            positive=sum(x>0 for x in net),zero=net.count(0),negative=sum(x<0 for x in net),
            net=sum(net),sum_p=signed_sum(net)))
        points.extend(dict(label=a,ref=b,scene=s,net=x,delta=x/36) for s,x in zip(scenes,net))
    for i,t in enumerate(holm(tests)):
        direction=1 if i>=2 else -1
        t['supports']=int(t['holm']<.05 and min(direction*t['lo'],direction*t['hi'])>0)
    require_equal(len(tests),4,'replication tests')
    return tests,points

def interaction_strata(v):
    for dim in ('lag','seed','opponent'):
        for (key,),sample in sorted(grouped(v,[dim]).items()):
            for name,(x,y) in DIMENSIONS.items():
                row=next(cross(sample,[(S1,y),(x,S0)]))
                yield dict(by=dim,level=key,dimension=name,n=len(sample)//6,**row)

def first(src,out):
    v=design()
    require_equal(load(src/'schedule.json'),v,'intact plan')
    g=[];ev=[];p=Timed()
    for t in v[:6]:
        a,b,*_=read_batch(src/location(t),t,True,p)
        g+=a;ev+=b
    r=first_opportunities(src,v[:6],g,ev)
    paths(out,src,v[:6],g,ev,SIMPLE)
    need(len(g)==1728 and len(r)==288 and all(x['invocations']==0 for x in g),'first replication block')
    print('FIRST REPLICATION',len(g),len(ev),len(r),len(SIMPLE)*len(r),'no generations',flush=True)

def full(src,out,keep):
    tasks=design();p=Timed();dest=out/'derived';origin=src or DEST
    g,ev,_,cpu,batches=collect_data(origin,tasks,bool(src),p)
    export(dest,g,ev,cpu,batches)
    del cpu;gc.collect()
    adaptation(dest,g);variation(dest,g)
    ends=validation(origin,dest,tasks,g,ev,CONDITIONS,N,())
    old={r['layout'] for r in records(P/'A2/derived','terminal')}
    need(old.isdisjoint(r['layout'] for r in ends),'new opening positions')
    r=first_opportunities(origin,tasks,g,ev)
    require_equal(len(r),36*N,'first opportunity accounting')
    table(dest/'first.csv',r)
    aggregate(dest,'trigger',r,v_summary,{'':'trigger','_lag':'trigger lag','_opponent':'trigger opponent','_seed':'trigger seed'})
    print('OPPORTUNITIES',len(r),flush=True)
    paths(dest,origin,tasks,g,ev,SIMPLE)
    del ev;gc.collect()
    for row in records(dest,'paths'):
        if row['label']==FIRST and row['ref']==S0 and int(row['first_tag'])<0:
            need(int(row['identical'])==1,'no flip')
    table(dest/'breakdown.csv',contrasts(ends,[*SIMPLE,(FIRST,S1)]))
    table(dest/'strata.csv',interaction_strata(ends))
    table(dest/'interaction.csv',[dict(dimension=name,**q) for name,(x,y) in DIMENSIONS.items()
         for q in cross(ends,[(S1,y),(x,S0)])])
    tests,points=locked_tests(ends)
    table(dest/'tests.csv',tests);table(dest/'by_scene.csv',points)
    examples=[]
    for k,b in [(FIRST,S0),(FIRST,S1)]:
        for direction in [1,-1]:
            example=next(t for t in r if t[k+'_win']-t[b+'_win']==direction)
            examples.append(dict(label=k,ref=b,sign=direction,**example))
    table(dest/'examples.csv',examples)
    write(dest/'config.json',dict(opportunities=len(r),no_change=sum(x['id']==-1 for x in r),
         schedule=normhash(origin/'schedule.json'),methods={k:p.properties(k) for k in CONDITIONS},binary=p.receipt['binary']))
    print('INFERENCE COMPLETE',len(tests),len(points),now(),flush=True)
    if keep:
        need(src is not None,'must verify repeat')
        publish(origin,out,DEST,tasks)
    else:equivalent(dest,DEST/'derived')
    print('COMPLETE A6',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    p.add_argument('--first',action='store_true');p.add_argument('--keep',action='store_true');a=p.parse_args()
    if a.first:first(a.source.resolve(),fresh(a.out))
    else:full(a.source,fresh(a.out),a.keep)
