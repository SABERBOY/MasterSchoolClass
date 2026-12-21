"""Rebuild the focus id of every issued proposal directly from the stored particles."""
from playback4 import MATCHES
from atlas import *
from route_layout import register11
from field_design import register5
from kinetics import length2
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser

def probe(file):
    q=np.fromfile(file,'<f4').reshape(-1,9)
    require_equal(q.shape,(1000001,9),'probe cases')
    v=q[:,2:6].reshape(-1,2,2)-q[:,None,:2]
    for k,ds in [('legacy',(v*v).sum(-1)),('production',length2(v))]:
        errors=int(np.count_nonzero(ds!=q[:,6:8]))
        miss=[int(np.count_nonzero(5+4*ds[p].argmin(1)!=q[p,8])) for p in [slice(0,1),slice(1,None,2),slice(2,None,2)]]
        print(k,'squared distance differences',errors,'different focus, recorded / random / nearby',miss)
        if k=='production':require_equal((errors,miss),(0,[0,0,0]),'C# comparison')
    print('recorded',q[0].tolist())

def setup():
    register5();register11()

def witness():
    b=np.array([[7.563965320587158,-5.636035919189453]],np.float32)
    a=np.zeros((1,10,2),np.float32)
    a[0,5]=[-2.1816234588623047,-1.3455816507339478]
    a[0,9]=[-2.1816234588623047,-1.345582127571106]
    live=np.zeros((1,10),bool);live[0,[5,9]]=True
    require_equal(int(view_focus(a,live,b)[0]),9,'recorded witness')
    a[0,5]=a[0,9]
    require_equal(int(view_focus(a,live,b)[0]),5,'first tie')
    live[0,5]=False
    require_equal(int(view_focus(a,live,b)[0]),9,'only live rival')
    live[0,9]=False
    require_equal(int(view_focus(a,live,b)[0]),-1,'no rival')

def verify(args):
    stage,index,place=args
    folder=place/'original'
    with raw(folder/'calls.csv') as file:
        p=csv.reader(file);header=next(p);a=list(p)
    require_equal([header[i] for i in (0,1,2,3,11,12)],'episode id snap tag focus pad'.split(),'columns')
    waiting={(r[0],r[2]):j for j,r in enumerate(a)}
    require_equal(len(waiting),len(a),'one request per step')
    sids=[0]*len(a)
    with raw(folder/'steps.csv') as file:
        next(file)
        for line in file:
            ep,t,sid,_=line.split(',',3)
            j=waiting.pop((ep,t),None)
            if j is not None:sids[j]=int(sid)
    need(not waiting and min(sids)>0,'all requested views')
    want=set(sids);states={}
    with raw(folder/'states.csv') as file:
        next(file)
        for line in file:
            s=line.split(',',1);i=int(s[0])
            if i in want:states[i]=s[1].split(',',3)
    require_equal(set(states),want,'all snapshots')
    need(all(r[2]==states[i][0] for i,r in zip(sids,a)),'snapshot clock')
    xyz=np.fromstring(' '.join(states[i][1] for i in sids),dtype=np.float32,sep=' ').reshape(-1,10,3)
    live=xyz[:,:,2]>0
    xy=xyz[:,:,:2]
    ctr=np.zeros((len(sids),2),np.float32)
    for i in range(5):
        ctr+=np.where(live[:,i,None],xy[:,i],np.float32(0))
    ctr/=np.maximum(1,live[:,:5].sum(1)).astype(np.float32)[:,None]
    # Iterate by increasing rival id, unlike the production argmin on an array.
    best=np.full(len(sids),np.inf,np.float32);focus=np.full(len(sids),-1)
    for i in range(5,10):
        dx,dy=(xy[:,i]-ctr).astype(np.float64).T
        sqr=np.float32(dx*dx+dy*dy)
        better=live[:,i]&(sqr<best)
        best[better]=sqr[better];focus[better]=i
    need(np.array_equal(focus,view_focus(xy,live,ctr)),'independent focus loop')
    expected=np.array([int(r[11]) for r in a])
    if not np.array_equal(focus,expected):
        j=np.flatnonzero(focus!=expected)[0]
        raise ValueError((stage,index,a[j],sids[j],int(focus[j])))
    delta=xy[:,5:]-ctr[:,None]
    naive=np.where(live[:,5:],(delta*delta).sum(2),np.inf)
    legacy=np.where(live[:,5:].any(1),naive.argmin(1)+5,-1)
    old=np.flatnonzero(legacy!=focus)
    locations={k:sites(k) for k in {r[0].split('_')[3] for r in a}}
    pads=np.asarray([locations[r[0].split('_')[3]] for r in a])
    active=np.fromstring(' '.join(states[i][2] for i in sids),dtype=np.int16,sep=' ').reshape(-1,6)>0
    ds=pads-ctr[:,None]
    def near(d):return np.where(active.any(1),np.where(active,d,np.inf).argmin(1),-1)
    actual=near(length2(ds))
    need(np.array_equal(actual,np.array([int(r[12]) for r in a])),'pad identities')
    changes=[]
    for j in old:
        r=a[j];left=int(legacy[j]);right=int(focus[j])
        d=length2(delta[j])
        changes.append(dict(stage=stage,batch=index,episode=r[0],request=r[1],tick=r[2],tag=r[3],
            received=r[4],admission=r[5],resolution=r[8],pad=r[12],sid=sids[j],legacy=left,logged=right,
            old_a=float(naive[j,left-5]),old_b=float(naive[j,right-5]),new_a=float(d[left-5]),new_b=float(d[right-5])))
    return dict(stage=stage,batch=index,requests=len(sids),unique_source_states=len(states),
          legacy_focus=len(old),legacy_pad=int(np.count_nonzero(actual!=near((ds*ds).sum(2)))),focus_errors=0,pad_errors=0),changes

def run(out,stages,live,keep,workers):
    need(not keep or (not live and stages==MATCHES),'full evidence required')
    witness();setup();jobs=[]
    for k in stages:
        src=ROOT/('runs/t4-'+k.lower()) if live else P/k
        for i,t in enumerate(load(src/'schedule.json'),1):
            jobs.append((k,i,src/location(t)))
    rows=[];differences=[]
    with ProcessPoolExecutor(max_workers=workers,initializer=setup) as pool:
        for i,(r,change) in enumerate(pool.map(verify,jobs,chunksize=4),1):
            rows.append(r);differences+=change
            if i%200==0:print('SCANNED',i,len(jobs),len(differences),now(),flush=True)
    totals=[]
    for k in stages:
        z=[q for q in rows if q['stage']==k]
        t={name:sum(q[name] for q in z) for name in list(rows[0])[2:]}
        if not live:require_equal(t['requests'],load(P/k/'derived/summary.json')['issued'],'all issued '+k)
        totals.append(dict(stage=k,batches=len(z),**t))
    table(out/'batches.csv',rows);table(out/'totals.csv',totals)
    if differences:table(out/'diagnostics.csv',differences)
    if not live and stages==MATCHES:release(out,P/'focus',keep)
    print('COMPLETE',len(stages),len(rows),sum(q['requests'] for q in totals),
        'different under old arithmetic',len(differences),'remaining 0',now(),flush=True)

if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    p=ArgumentParser();p.add_argument('out',type=Path,nargs='?');p.add_argument('--probe',type=Path)
    p.add_argument('--stages',choices=MATCHES,nargs='+');p.add_argument('--live',action='store_true')
    p.add_argument('--keep',action='store_true');p.add_argument('--workers',type=int,choices=range(1,5),default=1)
    arg=p.parse_args()
    if arg.probe:probe(arg.probe)
    else:run(fresh(arg.out),tuple(arg.stages or MATCHES),arg.live,arg.keep,arg.workers)
