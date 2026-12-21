"""A7. Trace the no-teacher trajectories and compare on the exact A6 opening panel."""
from independence import *
from choice import first_change,view,paths_info
from itertools import groupby

JOINT=P/'A7joint'
RELATED=list(zip(LT,REF))
REFERENCES=[(k,b) for k in (LT[1],LT[3]) for b in (RULE,PUSH)]
COMPARE7=RELATED+REFERENCES
INTERNAL=[(LT[1],LT[0]),(LT[3],LT[2]),(LT[2],LT[0]),(LT[3],LT[1])]+REFERENCES

def timing(g,ev):
    by=grouped([r for r in ev if r['label'] in LT],['episode','label'])
    games={(x['episode'],x['label']):x for x in g}
    z={x['episode'] for x in g}
    out=[]
    for ep in sorted(z):
        data=[by[ep,k] for k in LT]
        row=dict(episode=ep,first=-1,snap=-1,receive=-1,tag='',change='',action=-1)
        for v in zip(*data):
            if v[0]['tag']==v[1]['tag']:
                require_equal(len({e['tag'] for e in v}),1,'no flip')
                continue
            need(v[0]['tag']==v[2]['tag'] and v[3]['tag']==v[1]['tag']==v[0]['snap_rule'],'first flip ordering')
            for f in ['hash','id','snap','receive','delivery_rule']:require_equal(len({e[f] for e in v}),1,'common first '+f)
            row.update(first=v[0]['id'],snap=v[0]['snap'],receive=v[0]['receive'],tag=v[0]['tag'],
                       change=v[1]['tag'],action=v[1]['activation'])
            break
        if row['first']==-1:
            need(len({games[ep,k]['digest'] for k in LT})==1 and len(set(map(len,data)))==1,'never eligible')
        out.append(row)
    return out

def local(out,src,keep,first):
    tasks=assignments();origin=(src or A7).resolve();policy=TimeLocal();dest=out/'derived'
    require_equal(load(origin/'schedule.json'),tasks,'exact schedule')
    if first:
        g=[];ev=[]
        for t in tasks[:6]:
            a,b,*_=read_batch(origin/location(t),t,True,policy)
            g.extend(a);ev.extend(b)
        paths(out,origin,tasks[:6],g,ev,INTERNAL)
        n=timing(g,ev)
        need(len(g)==1728 and len(n)==288 and all(x['invocations']==0 for x in g),'checked first')
        print('FIRST A7',len(g),len(ev),len(n),len(n)*len(INTERNAL),'no calls',flush=True)
        return
    g,ev,_,cpu,batches=collect_data(origin,tasks,bool(src),policy)
    export(dest,g,ev,cpu,batches)
    del cpu;gc.collect()
    adaptation(dest,g);variation(dest,g)
    ends=validation(origin,dest,tasks,g,ev,CELLS,N,())
    train={r['layout'] for r in records(P/'A3a/derived','terminal')}
    need(train.isdisjoint(x['layout'] for x in ends),'no fitting layout reused')
    r=timing(g,ev);need(len(r)==36*N,'support')
    table(dest/'first.csv',r)
    print('FIRST OPPORTUNITIES',len(r),flush=True)
    paths(dest,origin,tasks,g,ev,INTERNAL)
    del ev;gc.collect()
    write(dest/'config.json',dict(plan=normhash(origin/'schedule.json'),setting=normhash(SETTING/'receipt.json'),
            N=N,matched=36*N,never=sum(x['first']==-1 for x in r)))
    if keep:
        need(src is not None,'must verify reruns')
        publish(origin,out,A7,tasks)
    else:equivalent(dest,A7/'derived')
    print('COMPLETE A7',now(),flush=True)

def joined(root):
    for r in records(root/'derived','terminal'):
        for f in ('scene','seed','lag','win','result','ticks'):r[f]=int(r[f])
        for f in ('advantage','hp','control'):r[f]=float(r[f])
        yield r

def ingest(source):
    for block,it in groupby(records(source/'derived','events'),key=lambda x:x['block']):
        rows=defaultdict(list)
        for r in it:
            if r['label'] not in (LT+REF):continue
            e={k:r[k] for k in ('snap_rule','hash','tag','admission')}
            e.update({k:int(r[k]) for k in ('snap','receive','invocations')})
            rows[r['label'],r['episode']].append(e)
        yield block,rows

def paired_paths(out,rows):
    jobs={(r['block'],r['kind']):(root,r) for root in [DEST,A7] for r in load(root/'schedule.json')}
    lookup={x['episode']:x['block'] for x in records(A7/'derived','games')}
    for r in rows:r.update(block=lookup[r['episode']],arm='Shield')
    matches=grouped(rows,['block']);streams=[ingest(root) for root in [DEST,A7]]
    result=[]
    for (block,),group in sorted(matches.items()):
        data={};steps={}
        for stream in streams:
            name,v=next(stream);require_equal(name,block,'blocks with same start')
            data.update(v)
        for k in LT+REF:
            root,t=jobs[block,k]
            for ep,ss in view(root/location(t)/'original').items():steps[k,ep]=ss
        require_equal(len(data),8*288,'all matched time arms')
        for k,b in RELATED:
            result.extend(first_change(x,y,steps,data) for x,y in matched(group,k,b))
    need(all(next(stream,None) is None for stream in streams),'unmatched tail')
    require_equal(len(result),4*36*N,'all paths')
    table(out/'paths.csv',result)
    aggregate(out,'divergence',result,paths_info,{'':'label ref','_lag':'label ref lag'})

def confirm(rows):
    z={(k,s):sum(r['win'] for r in v) for (k,s),v in grouped(rows,['label','scene']).items()}
    y={k:np.array([z[k,s] for s in range(START,START+N)]) for k in LT+REF+(RULE,PUSH)}
    def interaction(labels):
        a,b,c,d=labels
        return y[d]-y[c]-y[b]+y[a]
    terms={(k,b):y[k]-y[b] for k,b in RELATED}
    terms[LT[3]+'-'+LT[2],LT[1]+'-'+LT[0]]=interaction(LT)
    terms['LocalTiming','OriginalTiming']=interaction(LT)-interaction(REF)
    terms.update({(k,b):y[k]-y[b] for k,b in REFERENCES})
    require_equal(len(terms),10,'test family')
    stats=[];details=[]
    for (k,b),v in terms.items():
        s=estimate(v/36)
        stats.append(dict(label=k,ref=b,unit='scene',test='Wilcoxon',metric='win',net=int(v.sum()),**s))
        details.extend(dict(label=k,ref=b,scene=i+START,net=int(x)) for i,x in enumerate(v))
    for t in holm(stats):
        t['direction']='uncertain'
        if t['holm']<.05 and t['lo']*t['hi']>0:t['direction']='positive' if t['lo']>0 else 'negative'
    random=np.random.default_rng(CLUSTER_SEED)
    v=np.stack([terms[p] for p in RELATED],axis=1)
    chunks=[]
    for _ in range(100):
        sub=random.integers(0,N,(1000,N));chunks.append(v[sub].sum(1)/(N*36))
    lo,hi=np.quantile(np.concatenate(chunks),[.00625,.99375],axis=0)
    bands=[]
    for i,(k,b) in enumerate(RELATED):
        edge=float(max(abs(lo[i]),abs(hi[i])))
        bands.append(dict(label=k,ref=b,draws=100000,clusters=N,delta=stats[i]['delta'],
                  lo=float(lo[i]),hi=float(hi[i]),largest_abs=edge,
                  within_half=int(edge<=.005),within_one=int(edge<=.01),within_two=int(edge<=.02)))
    return stats,details,bands

def joint(out,keep):
    rows=[*joined(DEST),*joined(A7)]
    check_layout(rows,N)
    require_equal(len(rows),N*36*12,'all arms')
    require_equal(load(CONFIG/'receipt.json')['binary'],load(SETTING/'receipt.json')['binary'],'same compiled program')
    stats,details,bands=confirm(rows)
    table(out/'tests.csv',stats);table(out/'by_scene.csv',details);table(out/'bands.csv',bands)
    table(out/'breakdown.csv',contrasts(rows,COMPARE7))
    # Game-level marginal variance of paired changes and dispersion across independent openings.
    for key in ('lag','seed','opponent'):
        v=[]
        for (value,),g in sorted(grouped(rows,[key]).items()):
            for r in contrasts(g,COMPARE7):
                pairs=matched(g,r['label'],r['ref'])
                v.append(dict(**{key:value},**r,
                     paired_variance=float(np.var([x['win']-y['win'] for x,y in pairs],ddof=1))))
        table(out/(key+'.csv'),v)
    paired_paths(out,rows)
    write(out/'settings.json',dict(schedule6=normhash(DEST/'schedule.json'),schedule7=normhash(A7/'schedule.json'),
                           groups=len(set(r['label'] for r in rows)),cases=36*N))
    release(out,JOINT,keep)
    print('COMPLETE JOINT',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['audit','joint']);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--first',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.task=='joint':joint(fresh(a.out),a.keep)
    else:local(fresh(a.out),a.source,a.keep,a.first)
