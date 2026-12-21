"""A3a. Obtain matched local training histories and real Unity continuations."""
from base4 import *
from relay import Policy,collect,dispatch,rank_check,no_generation
from k_collect import circle
from trial import SEED_ORDER
from potential import make_specs,value_data,archive_runs,launch_value,ACT
from reduce3 import export,publish
from choice import read_batch
from stress_build import SIDE
from n_collect import FIRST as TRAIN
from fit import fit_model,features

TARGET=P/'A3a'
RULE='SnapRule'
HOME=P/'origin'
MODELS=P/'refits'
TEST=1030500
CODES={(0,0,0):S0,(0,0,1):S1,(0,1,0):'VoteWin',(0,1,1):'VoteWinRule',
       (1,0,0):'LocalMix',(1,0,1):'LocalMixRule',(1,1,0):'LocalWin',(1,1,1):'LocalWinRule'}

def allocations(stage,base,n,width,labels,profiles=(MAIN,),gate='Shield'):
    need(n%width==0 and 1000000<=base<base+n<=1100000,'development range')
    plan=[]
    for i in range(n//width):
        start=base+i*width
        for seed in SEED_ORDER[i%len(SEED_ORDER)]:
            j=len(plan)//len(labels)
            order=circle(list(labels),j)
            if (j//len(labels))%2:order.reverse()
            for k in order:
                plan.append(dict(block=f'b{j+1:02d}-s{seed}-{start}',start=start,n=width,seed=seed,
                     stage=stage,job=k,kind=k,profiles=circle(list(profiles),j),
                     selectors=['Model'],lags=circle(list(LAGS),j),arms=[gate]))
    require_equal(sum(map(size_k,plan)),36*len(profiles)*n*len(labels),'panel')
    return plan

def plan():return allocations('A3a',TRAIN,80,16,[RULE])

def snapped():return dict(kind='State',method='ridge01',prior=.02,linear=[[0.]*5 for _ in range(66)])
def freeze(out,models):
    for k,m in models.items():write(out/(k+'.json'),m)
    write(out/'config.json',{k:normhash(out/(k+'.json')) for k in models})

class Local(Policy):
    def __init__(self,folder=HOME,port=18475):
        super().__init__(directory=folder,port=port)
        self.keys=load(folder/'config.json')
        self.modes={k:'local' for k in self.keys}
        for k,digest in self.keys.items():
            require_equal(normhash(self.path(k)),digest,k+' frozen')
            m=load(self.path(k));require_equal(m['kind'],'State','only local state')
            if k==RULE:require_equal(m,snapped(),'zero estimate')
            self.models[k]=m
    def frozen(self,k):return self.models[k]
    def properties(self,k):return dict(backend='local',model_revision=None,estimator=self.keys[k])
    def __call__(self,x,z,j):
        k=z['kind'];q=x['query'];r=x['reply']
        no_generation(x)
        need(r['source']=='State' and r['backend']=='local' and not x['error'],'no model')
        require_equal(r['original'],TAGS[int(prior(wireinput(q),None,'State').argmax())],'local rule')
        rank_check(self.models[k],q,None,r)
        if k==RULE:require_equal(r['tag'],r['original'],'visible heuristic')

def local_cases(path,t,ev,trace=Trace):
    tr=trace(path/'original');steps=dict(seq(path/'original','steps'))
    replies=lines(path/'rpc.jsonl')[2:]
    need(len(replies)==len(ev),'complete local responses')
    for x,e in zip(replies,ev):
        ep=e['episode'];q=x['query'];s=steps[ep];tick=e['receive']
        require_equal((q['episode'],q['request_id'],q['snapshot_tick'],x['reply']['tag']),
                      (ep,e['id'],e['snap'],e['tag']),'local inputs')
        if tick<0:e['eligible_at_receipt']='ended';continue
        j=tick//5;nowstep=s[j];i=int(nowstep['pre'])
        if not int(nowstep['micro']):e['eligible_at_receipt']='preemption';continue
        if any(semantic(tr,i,k) for k in TAGS):e['eligible_at_receipt']='precondition';continue
        e['eligible_at_receipt']='matched'
        require_equal((int(nowstep['tick']),tr.rule(i,True)),(tick,e['delivery_rule']),'decision layer')
        if e['admission']=='accepted':
            need(e['activation']==tick and int(nowstep['owner'])==e['id'] and nowstep['tag']==e['tag'],'used proposal')
        else:need(nowstep['tag']==e['delivery_rule'] and nowstep['source']=='fallback','receipt rule')
        yield dict(case_id=keyhash(t['stage'],t['kind'],ep,e['id']),block=t['block'],episode=ep,
              **{k:e[k] for k in ['seed','scene','opponent','profile','lag','snap','id','tag','snap_rule','delivery_rule','admission']},
              tick=tick,hash=tr.trace[i],prefix=''.join(str(TAGS.index(w['tag'])) for w in s[:j]),
              micro=int(nowstep['micro']),actions=nowstep['actions'],**qfields(q))

def expanded(folder,reference,start,n,points,live):
    for s in SEEDS:
        label=f'forks/s{s}'
        make_specs(folder/label,points,s)
        if not live:require_equal(normhash(folder/label/'specs.csv'),normhash(reference/label/'specs.csv'),'same prefix')
    if live:
        require_equal(sha(SIDE.parent/'Horizon_Data/Managed/Assembly-CSharp.dll'),load(D/'M1c/derived/summary.json')['assembly'],'horizon')
        threads(lambda s:launch_value(folder/f'forks/s{s}',s,start,n))
    idx={x['case_id']:x for x in points}
    need(len(idx)==len(points),'distinct IDs')
    directory=folder if live else reference
    results=[x for s in SEEDS for x in value_data(directory/f'forks/s{s}',s,start,n,idx,not live)]
    need(len(results)==len(points) and not idx,'full treatment support')
    return results

def audit(out,source,keep):
    tasks=plan();src=source or TARGET;p=Local()
    require_equal(load(src/'schedule.json'),tasks,'local schedule')
    g=[];ev=[];cases=[];cpu=[];batches=[];ends=[]
    for t in tasks:
        path=src/location(t)
        a,b,_,c,d=read_batch(path,t,source is not None,p)
        cases+=list(local_cases(path,t,b))
        g+=a;ev+=b;cpu+=c;batches.append(d)
        ends.extend(endrows(src,t))
    require_equal(check_layout(ends),80,'matched training layouts')
    base=[r for t in load(D/'N0/schedule.json') if t['split']=='fit' for r in endrows(D/'N0',t)]
    keys=['episode','scene','seed','opponent','profile','lag','layout','pads']
    require_equal(sorted(tuple(x[k] for k in keys) for x in ends),sorted(tuple(x[k] for k in keys) for x in base),'same N0 starts')
    need(len(ends)==2880 and all(e['invocations']==0 and e['tag']==e['snap_rule'] for e in ev),'rule only')
    dest=out/'derived'
    export(dest,g,ev,cpu,batches)
    data=expanded(out,TARGET,TRAIN,80,cases,source is not None)
    table(dest/'potential.csv',data)
    table(dest/'terminal.csv',ends)
    status=Counter(x['eligible_at_receipt'] for x in ev)
    meta=dict(requests=len(ev),outcomes=len(data),replayed_branches=len(data)*6,branches=len(data)*6,
              eligibility=dict(status),usable=sum(r['usable'] for r in data),
              represented=len({r['episode'] for r in data if r['usable']}))
    require_equal((meta['represented'],status['matched']),(2880,len(data)),'shared support')
    write(dest/'coverage.json',meta)
    if keep:
        need(source,'fresh player data required')
        publish(src,out,TARGET,tasks,True)
    elif (TARGET/'derived').is_dir():equivalent(dest,TARGET/'derived')
    print('COMPLETE',now(),meta,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['prepare','collect','audit'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.task=='prepare':
        out=fresh(a.out);freeze(out,{RULE:snapped()});release(out,HOME,a.keep)
    elif a.task=='collect':collect(a.out,plan(),Local(),dispatch)
    else:audit(fresh(a.out),a.source,a.keep)
