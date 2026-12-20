"""Independent spot checks of the R3 clock and bootstrap estimators, before live collection."""
from fan_report import *
from statistics import median as raw_median
from copy import deepcopy

def test(out,keep=False):
    data=D/'PW2/derived'
    ev=[x for x in records(data,'events') if x['kind']=='Route65' and x['mode']=='original']
    games=[x for x in records(data,'games') if x['kind']=='Route65' and x['mode']=='original']
    for r in games+ev:
        for k in ('tokens','scene','ticks','win','snap','receive','executed','invocations'):
            if k in r:r[k]=int(r[k])
        for k in ('elapsed_rpc_ms','model_ms'):
            if k in r:r[k]=float(r[k])
    old=next(x for x in records(data,'timing') if x['kind']=='Route65' and x['mode']=='original')
    paid=[r for r in ev if r['source']=='Full']
    w=waits(paid)
    require_equal(w['p50'],float(old['paid_rpc_p50']),'historical median')
    require_equal(w['calls'],int(old['invocations']),'historical use')
    require_equal((waits(ev)['first'],waits(ev)['delivered']),(int(old['first_boundary']),int(old['delivered'])),'header')
    scenes=sorted({r['scene'] for r in games})
    need(len(scenes)==8,'bootstrap clusters')
    draw=np.array([[0]*8,[7]*8,list(range(8)),*[list(map(int,z)) for z in np.random.default_rng(1337).integers(0,8,(197,8))]])
    def transform(kind,r):
        v=dict(r,kind=kind)
        if kind=='BC':
            if 'elapsed_rpc_ms' in v:
                v['elapsed_rpc_ms']+=r['scene']%27
                v['receive']=v['snap']+5 if r['id']=='1' else v['receive']
            else:
                v['win']=int(not r['win'])
                v['tokens']+=3
        return v
    installed=[transform(n,r) for n in NAMES for r in games]
    new=[transform(n,r) for n in NAMES for r in ev if not (n=='BC' and r['scene']==scenes[0])]
    contrasts,cells=paired_stats(new,installed,scenes,draw)
    def ref(data,label,indices):
        return [r for j in indices for r in data if r['kind']==label and r['scene']==scenes[j]]
    def simple(label,indices):
        event=[r for r in ref(new,label,indices) if r['source']=='Full']
        g=ref(installed,label,indices)
        return dict(p50=raw_median(r['elapsed_rpc_ms'] for r in event) if event else None,
          first=sum(r['receive']==r['snap']+5 for r in event)/len(event) if event else None,
          tokens_min=600*sum(r['tokens'] for r in g)/sum(r['ticks'] for r in g),win=mean(r['win'] for r in g))
    data0=[(simple('BC',v),simple('BS',v)) for v in [range(8),*draw]]
    tested=[]
    for r in contrasts:
        if (r['label'],r['ref'])==('BC','BS'):
            k=r['field']
            nums=[a[k]-b[k] for a,b in data0 if a[k] is not None and b[k] is not None]
            n=len(nums)-1
            require_equal(n,r['valid_draws'],'defined samples')
            require_equal(n,199 if k in ('p50','first') else 200,'empty branch accounted')
            require_equal([float(x) for x in np.percentile(nums[1:],[2.5,97.5])],[r['low'],r['high']],'repetition')
            require_equal(nums[0],r['difference'],'point comparison')
            tested.append(k)
    require_equal(len(tested),4,'four estimator checks')
    # Same game must have absolutely no divergence. Scores alone and an arrival intervention must be noticed.
    sample=next(t for t in load(D/'PW2/schedule.json') if t['kind']=='Route65')
    logs=trace(D/'PW2'/location(sample))
    u=next(w for w in logs.values() if any(x[0]['reply'].get('probes') for x in w[2]))
    identical,questions=pair('test',u,u)
    need(identical['same'] and not any(r['scores_changed'] for r in questions),'self pair')
    changed=deepcopy(u)
    z=next(x for x in changed[2] if x[0]['reply'].get('probes'))
    z[0]['reply']['probes'][1]['value']-=.5
    result,answers=pair('test',u,changed)
    need(sum(x['scores_changed'] for x in answers)==1 and result['same'],'notice score')
    changed=deepcopy(u);it=changed[2][0]
    changed[2][0]=(it[0],it[1]+5)
    result,answers=pair('test',u,changed)
    need(len(answers)==1 and result['delivery_change'],'stop after delivery split')
    write(out/'checks.json',dict(status='historical_only',requests=len(ev),full=len(paid),fields=tested,draws=len(draw),
         no_paid=1,path_checks=3,inference=0))
    dest=D/'fan_stats'
    if keep:savearchive(out,dest)
    equivalent(out,dest)
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('out');parser.add_argument('--keep',action='store_true')
    p=parser.parse_args();test(fresh(p.out),p.keep)
