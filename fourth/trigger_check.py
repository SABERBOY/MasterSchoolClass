"""Verify the binary decision at every control step. Only current state and the previous
observed issue are used to predict a new issue. Equality at every step establishes by
induction that the predicted and observed schedule are identical, including non-issues.
"""
from playback4 import MATCHES
from atlas import *
from wire4 import distances
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser

def probe(file):
    q=np.fromfile(file,'<f4').reshape(-1,7)
    require_equal(q.shape,(1000001,7),'trigger probes')
    b,r,d,x,y,g,truth=q.T
    hp=x.astype(float)-y-b+r
    gap=g.astype(float)-d
    for name,a in [('extended',hp),('each',x-y-b+r),('end',np.float32(hp))]:
        print(name,'hp',np.count_nonzero((np.abs(a[:500001])>=50)!=truth[:500001]))
    for name,h in [('extended',gap),('end',np.float32(gap))]:
        print(name,'distance',np.count_nonzero((np.abs(h[500001:])>=4)!=truth[500001:]))
    need(np.array_equal(changed_enough(hp,gap),truth),'all compiled thresholds')
    print('MATCH',len(q),q[0].tolist())

def witness():
    prev,now=(119.10000610351562,77.69999694824219),(104.10000610351562,12.69999885559082)
    v=now[0]-now[1]-prev[0]+prev[1]
    need(v<50 and changed_enough(v,1.54) and not changed_enough(v-.0000001,1.54),'HP boundary')
    need(changed_enough(0,-4.) and not changed_enough(0,-3.999999),'range boundary')

def verify(args):
    stage,index,place=args;folder=place/'original'
    with raw(folder/'states.csv') as f:
        next(f)
        data=[s.split(',',3) for s in f]
    xyz=np.fromstring(' '.join(s[2] for s in data),dtype='f',sep=' ').reshape(-1,10,3)
    tick=np.asarray([int(s[1]) for s in data])
    def team(group):
        a=xyz[:,group];ok=a[:,:,2]>0
        count=ok.sum(1)
        hp=np.add.accumulate(a[:,:,2],axis=1)[:,-1]
        xy=np.add.accumulate(a[:,:,:2]*ok[:,:,None],axis=1)[:,-1]/np.maximum(1,count[:,None]).astype('f')
        return count,hp.astype(float),xy
    nb,b,bpos=team(slice(0,5));nr,r,rpos=team(slice(5,None))
    hp=b-r
    gap=distances(bpos,rpos).astype(float)
    legacy=np.sqrt(np.square(bpos-rpos).sum(1)).astype(float)
    with raw(folder/'calls.csv') as f:
        reader=csv.reader(f);next(reader)
        requests={(row[0],row[2]) for row in reader}
    num=len(requests)
    rows=[];episodes=[];past=-1;game='';lag=0;games=0
    with raw(folder/'steps.csv') as f:
        next(f)
        for line in f:
            ep,t,pre,_=line.split(',',3)
            if ep!=game:
                need(t=='0','first step')
                game=ep;lag=int(ep.rsplit('_',1)[-1]);games+=1
                need(lag in (5,15,30) and '_Model_Shield_' in ep,'controlled match')
                past=int(pre)-1
            j=int(pre)-1;present=(ep,t) in requests
            rows.append((int(t),j,past,lag,present));episodes.append(ep)
            if present:
                requests.remove((ep,t))
                past=j
    need(not requests,'unlinked ticket')
    t,i,j,lag,logged=np.asarray(rows,dtype=np.int32).T
    need(np.array_equal(tick[i],t),'pre clock')
    age=t-tick[j]
    free=(age>=lag)&(age>=20)
    other=(age>=80)|(nb[i]!=nb[j])|(nr[i]!=nr[j])
    diff=hp[i]-hp[j];dg=gap[i]-gap[j]
    # Exact midpoints below 50 and 4 in binary32. A tie goes to even at both cutoffs.
    boundary=(np.abs(diff)>=50.-2.**-19)|(np.abs(dg)>=4.-2.**-23)
    need(np.array_equal(boundary,changed_enough(diff,dg)),'independent real-valued midpoints')
    expected=(t==0)|(free&(other|boundary))
    if not np.array_equal(expected,logged):
        k=int(np.flatnonzero(expected!=logged)[0])
        raise ValueError((stage,index,episodes[k],int(t[k]),int(logged[k]),float(diff[k]),float(dg[k]),int(age[k])))
    old=(t==0)|(free&(other|(np.abs(diff)>=50)|(np.abs(legacy[i]-legacy[j])>=4)))
    changed=[]
    for k in np.flatnonzero(old!=logged):
        changed.append(dict(stage=stage,batch=index,episode=episodes[k],previous=int(tick[j[k]]),tick=int(t[k]),
          age=int(age[k]),lag=int(lag[k]),previous_sid=int(j[k]+1),sid=int(i[k]+1),
          previous_blue=b[j[k]],previous_red=r[j[k]],blue=b[i[k]],red=r[i[k]],difference=diff[k],
          rounded=float(np.float32(diff[k])),old_gap=legacy[i[k]]-legacy[j[k]],new_gap=dg[k],old=int(old[k]),issue=int(logged[k])))
    return dict(stage=stage,batch=index,games=games,steps=len(rows),issued=num,legacy=len(changed),mismatches=0),changed

def run(out,stages,live,keep,workers):
    need(not keep or (not live and stages==MATCHES),'complete audit')
    witness();jobs=[]
    for stage in stages:
        src=ROOT/('runs/t4-'+stage.lower()) if live else P/stage
        jobs.extend((stage,i,src/location(t)) for i,t in enumerate(load(src/'schedule.json'),1))
    rows=[];diffs=[]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for i,(x,d) in enumerate(pool.map(verify,jobs,chunksize=4),1):
            rows.append(x);diffs.extend(d)
            if i%200==0:print('SCANNED',i,len(jobs),len(diffs),now(),flush=True)
    totals=[]
    for s in stages:
        z=[x for x in rows if x['stage']==s]
        q={k:sum(x[k] for x in z) for k in ['games','steps','issued','legacy','mismatches']}
        if not live:
            meta=load(P/s/'derived/summary.json')
            require_equal([q['games'],q['issued']],[meta['games'],meta['issued']],'scope')
            require_equal(q['steps'],sum(int(x['decisions']) for x in records(P/s/'derived','groups')),'all control steps')
        totals.append(dict(stage=s,batches=len(z),**q))
    table(out/'batches.csv',rows);table(out/'totals.csv',totals)
    if diffs:table(out/'diagnostics.csv',diffs)
    if not live and stages==MATCHES:release(out,P/'triggers',keep)
    print('COMPLETE',len(stages),len(rows),sum(r['steps'] for r in totals),'steps',len(diffs),'old differences',now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path,nargs='?');p.add_argument('--probe',type=Path)
    p.add_argument('--stages',choices=MATCHES,nargs='+');p.add_argument('--live',action='store_true')
    p.add_argument('--keep',action='store_true');p.add_argument('--workers',type=int,choices=range(1,5),default=1)
    a=p.parse_args()
    if a.probe:probe(a.probe)
    else:run(fresh(a.out),tuple(a.stages or MATCHES),a.live,a.keep,a.workers)
