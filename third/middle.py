"""P1c and supplementary P2s. A single midpoint registered before any P2 games."""
from pv import *
from distill import gap
from budget import config,acquire,paired_prompts,invalidate,AUTH,TraceWire,SETUP
from fit import dataset
from batch3 import store_batch
from k_collect import location
MID='Route58'
CENTER=D/'mid'
def derive(out,keep):
    agent=Models()
    t=dataset('tune');margins=gap(predict_mid(agent,t.obs))
    cut=float(np.round(np.quantile(margins,.58),10))
    need(agent.cuts['Route50']<cut<agent.cuts['Route65'],'middle cutoff')
    agent.cuts[MID]=cut;write(out/'config.json',config(agent))
    x=dataset('check');answers,_=agent.panel(x.obs,x.probe)
    z,nums=answers[MID];ref=answers['Fusion'][0]
    v=x.summarize(z)['equal_game'];base=x.summarize(ref)['equal_game']
    freeze=dict(label=MID,cut=cut,config=normhash(out/'config.json'),lock=normhash(PL/'frozen.json'),n=len(z),
       correct=int((z==ref).sum()),calls=int(nums.sum()),loss=v,delta=v-base,binary=load(SETUP/'receipt.json')['binary'])
    write(out/'receipt.json',freeze)
    if keep:archive(out,CENTER)
    require_equal(freeze,load(CENTER/'receipt.json'),'58 configuration')
    print(freeze,flush=True)
def predict_mid(m,obs):
    from ranker import predict
    return predict(m.student,obs,None)
class Mid(Budget):
    available=(*AUTH,MID)
    modes=dict(Budget.modes,Route58='hybrid')
    def __init__(self):
        super().__init__()
        self.more=CENTER/'config.json';self.alternative=load(CENTER/'receipt.json')
        a=self.alternative
        require_equal((a['binary'],a['lock'],a['config']),(self.budget['binary'],self.budget['lock'],normhash(self.more)),'fixed student')
        self.m.cuts[MID]=a['cut']
        require_equal(config(self.m),load(self.more),'extended config')
    def properties(self,k):
        p=super().properties(k)
        if k==MID:p['estimator']=self.alternative['config']
        return p
    def arguments(self,k):
        if k!=MID:return super().arguments(k)
        v=super().arguments(k)
        require_equal(v[4],self.file,'config slot')
        v[4]=self.more
        return v
def probe_mid(out,keep):
    ref=list(paired_prompts());policy=Mid()
    qs=[x for _,u,v in ref for x in (u,v)]
    source=out if keep else CENTER/'preflight'
    folder=source/'live'
    if keep:acquire(folder,MID,policy,qs)
    z=load(folder/'plan.json');policy.check_plan(z)
    w=TraceWire(folder,z,policy);counts=Counter();sources={}
    need(len(w.rows)==len(qs)==128,'preflight')
    for i,x in enumerate(w.rows.values()):
        orig=ref[i//2][0];q=x['query'];r=x['reply'];src=r['source']
        require_equal(q,qs[i],'fixed request')
        if i%2==0:prior=(r['tag'],r['ranks'],src,x['wire'])
        else:require_equal(prior,(r['tag'],r['ranks'],src,x['wire']),'metadata')
        if src=='Full':
            require_equal(x['wire'],orig['wire'],'teacher questions')
            require_equal(probe_answers(r),probe_answers(orig['reply']),'unchanged response')
        a,b,n,ms=cost(x);counts.update(requests=1,tokens=a+b,invocations=n)
        counts[src]+=1;sources[src]=x
    require_equal(sorted(sources),['Full','Local'],'both modes')
    checks=dict(**counts,warm=dict(w.warm),blocked=invalidate(sources,policy,z))
    write(out/'checks.json',checks)
    if keep:savearchive(out,CENTER/'preflight')
    require_equal(load(CENTER/'preflight/checks.json'),checks,'repeat probes')
    print(checks,flush=True)

def midplan():
    require_equal(entrant(),'Route65','frozen main nominee')
    s=matrix('P1c',1021300,12,['Fusion',MID])
    # Fix within-pair order, alternating across blocks.
    result=[]
    for i,rows in enumerate(grouped(s,['block']).values()):
        result.extend(sorted(rows,key=lambda t:t['kind'],reverse=i%2==1))
    need(len(result)==18 and sum(map(size_k,result))==864,'midpoint dev')
    return result

def expanded():
    jobs,_=panel2('P2',entrant())
    extra=[];combined=[]
    for task in jobs:
        if task['kind']=='Fusion':
            a=dict(task,kind=MID,stage='P2s',job=MID)
            extra.append(a)
            combined.extend([a,task] if len(extra)%2 else [task,a])
        else:combined.append(task)
    need(len(extra)==48 and len(combined)==384,'nested design')
    for t in extra:
        j=combined.index(t)
        need(any(x['block']==t['block'] and x['kind']=='Fusion' for x in combined[max(0,j-1):j+2]),'adjacency')
    return jobs,extra,combined

def integrated(src,plus):
    need(load(D/'P1c/derived/decision.json')['passed'],'development screening')
    need(load(D/'PW0/derived/receipt.json')['integrity'],'pilot')
    jobs,extra,order=expanded();policy=Mid()
    for path,schedule in [(src,jobs),(plus,extra)]:
        if not path.exists():fresh(path);write(path/'schedule.json',schedule)
        require_equal(load(path/'schedule.json'),schedule,'cohort')
    if not (plus/'order.json').exists():write(plus/'order.json',order)
    require_equal(load(plus/'order.json'),order,'integration schedule')
    counts=Counter();last=0.
    for i,t in enumerate(order,1):
        path=(plus if t['kind']==MID else src)/location(t)
        if not (path/'done.json').exists():
            print('START',i,len(order),location(t),size_k(t),now(),flush=True)
            dispatch(path,t,policy)
        else:
            require_equal(compare(path/'original',path/'replay',FILES),load(path/'replay/identical.json'),'resume')
            print('retained',location(t),flush=True)
        z=load(path/'plan.json');end=load(path/'done.json');policy.check_plan(z)
        require_equal({k:z[k] for k in t},t,'block')
        need(last<=instant(z['utc_start']) and end['n']==size_k(t),'order')
        last=instant(end['utc_end']);counts[t['stage']]+=size_k(t)
        print('CLOSED',i,len(order),location(t),dict(counts),now(),flush=True)
    require_equal(counts,Counter(P2=18432,P2s=2304),'unique games')
    if not (src/'native').exists():run_refs(src/'native',cfg2())
    else:require_equal(load(src/'native/cohort.json'),cfg2(),'native')
    print('COMPLETE',dict(counts),now(),flush=True)

def instant(t):return datetime.fromisoformat(t.replace('Z','+00:00')).timestamp()

class Join:
    """Original controls remain in P2. Delegate paths. No raw copy or replay of extra matches."""
    def __init__(self,core,plus,folder):
        self.core=core;self.plus=plus;self.schedule=folder/'projection.json'
        jobs,extra,order=expanded()
        require_equal(load(core/'schedule.json'),jobs,'original schedule')
        require_equal(load(plus/'schedule.json'),extra,'paired supplement')
        require_equal(load(plus/'order.json'),order,'combined order')
        self.tasks=[t for t in order if t['kind'] in (MID,'Fusion','Route65')]
        write(self.schedule,self.tasks)
        last=0.
        for t in order:
            path=self/location(t)
            z=load(path/'plan.json')
            need(last<=instant(z['utc_start']),'cross-stage overlap')
            last=instant(load(path/'done.json')['utc_end'])
    def __truediv__(self,p):
        if str(p)=='schedule.json':return self.schedule
        return (self.plus if Path(p).name==MID else self.core)/p

def score_extra(d,g,ev,ps,dev):
    h=[r for r in ps if r['label']==MID];same=mean(r['same'] for r in h)
    low=min(mean(r['same'] for r in h if r['lag']==lag) for lag in LAGS)
    delta=load(CENTER/'receipt.json')['delta']
    s=list(relative(g))
    table(d/'savings.csv',s)
    saved=next(q for q in s if q['label']==MID)
    cutoff=min(saved[f+'_saving'] for f in ('tokens','tokens_min','rpc_ms','rpc_min'))
    flags=criteria(quality_deltas(g,ev,MID,'Fusion'),same>=.985 and low>=.97 and delta<=.005+1e-12 and cutoff>=.3,
                   overall=-.02,tier=-.04,coverage=-.03,soft=.02)
    p=next(q for q in records(d,'pairs') if q['label']==MID and q['ref']=='Fusion')
    result=dict(**flags,agreement=same,lowest_lag=low,loss_delta=delta,min_saving=cutoff,
       lower_tokens_min_saving=saved['tokens_min_lo'],lower_rpc_min_saving=saved['rpc_min_lo'],lower_win=float(p['win_lo']),
       dev=dev,new_games=len([v for v in g if dev or v['label']==MID]))
    result['point_pass']=result['passed']
    if not dev:result['passed']=bool(result['point_pass'] and saved['tokens_min_lo']>=.30 and
                                     saved['rpc_min_lo']>=.30 and result['lower_win']>-.02)
    write(d/'decision.json',result)
    print('supplement',result,flush=True)

def audit_mid(out,stage,src,core,keep):
    dev=stage=='P1c';dest=D/stage;base=src or dest
    origin=base if dev else Join(core or D/'P2',base,out)
    tasks=midplan() if dev else origin.tasks
    pairs=[(MID,'Fusion')]+([] if dev else [(MID,'Route65'),('Route65','Fusion')])
    active=[MID]+([] if dev else ['Route65'])
    policy=Mid();d=out/'derived'
    g,ev=report(origin,out,tasks,pairs,policy,fields=ECON,deep=bool(src))
    ps=shared_inputs(origin,tasks,ev,active,d,policy.m);spent(d,ev)
    score_extra(d,g,ev,ps,dev)
    if not dev:
        own=[r for r in records(d,'batches') if r['kind']==MID]
        table(d/'new_batches.csv',own)
        write(d/'unique.json',{k:sum(int(r[k]) for r in own) for k in
            ('games','issued','tokens','invocations','warm_requests','warm_tokens','warm_invocations')})
    if keep:
        need(src is not None,'new run')
        publish(src,out,dest,tasks if dev else expanded()[1])
    if not src:equivalent(d,dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['lock','probe','collect','integrate','P1c','P2s'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--core',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='collect':
        need(load(CENTER/'preflight/checks.json')['requests']==128,'pretest')
        collect(a.out,midplan(),Mid(),dispatch)
    elif a.action=='integrate':integrated(a.core.resolve(),a.out.resolve())
    elif a.action=='lock':derive(fresh(a.out),a.keep)
    elif a.action=='probe':probe_mid(fresh(a.out),a.keep)
    else:audit_mid(fresh(a.out),a.action,a.source,a.core,a.keep)
