"""P1a. Freeze cheaper ways of imitating an already frozen, score-assisted teacher."""
from fit import dataset,model_data,LOCK
from ranker import *

PL=D/'P1a/frozen'
PERC=(10,25,50,65)
ROUTES=tuple(f'Route{p}' for p in PERC)
ELIGIBLE=('One',*ROUTES)
LEARNERS=('Student',*ELIGIBLE)
SPECIAL='SkipHold'
FITOPTIONS=dict(iterations=100,depth=5,minimum=24,step=.1,bins=32)
def teacher():
    require_equal(load(D/'N1b/derived/decision.json')['selected'],'Fusion','primary')
    return model_data(LOCK,'Fusion')

def single(p,index):
    need(0<=index<5,'probe number')
    f=np.zeros_like(p)
    f[:,index]=p[:,index]
    return f

def gap(v):
    a=np.sort(v,axis=1)
    return np.round(a[:,-1]-a[:,-2],10)

def fidelity(x,z,ref):
    eq=(z==ref)
    return dict(n=len(z),matched=int(eq.sum()),pooled=float(eq.mean()),equal_game=float(np.average(eq,weights=x.w)),
           **{f'lag{lag}':float(eq[x.lag==lag].mean()) for lag in LAGS})

def candidates(tr,tu,mode):
    islocal=mode=='Student'
    kind='State' if islocal else 'Fusion'
    v=predict(teacher(),tr.obs,tr.probe)
    ref=pick(predict(teacher(),tu.obs,tu.probe))
    for j in ([-1] if islocal else range(5)):
        xin=features(tr.obs,None if islocal else single(tr.probe,j),kind)
        tune=features(tu.obs,None if islocal else single(tu.probe,j),kind)
        for target,y in enumerate((v,np.eye(5)[pick(v)])):
            for order,method in enumerate(SPEC if islocal else SPEC[:2]):
                if method=='boost':
                    model=dict(kind=kind,method=method,prior=0.,**boosted(xin,y,tr.w,**FITOPTIONS))
                else:model=fit_model(kind,method,xin,y,tr.w)
                pred=pick(raw_fit(tune,model))
                f=fidelity(tu,pred,ref)
                info=dict(mode=mode,method=method,target=('scores','top')[target],index=j,question=POSTURES[j] if j>=0 else '',**f)
                yield (-f['equal_game'],int(method=='boost'),target,order,j),info,model

def train(out):
    tr=dataset('fit');tu=dataset('tune')
    require_equal((len(tr.i),len(tu.i)),(15418,3171),'partitions')
    need(set(tr.scene).isdisjoint(tu.scene),'held out')
    opts=[];chosen={}
    for mode in ('Student','One'):
        results=sorted(candidates(tr,tu,mode),key=lambda a:a[0])
        need(len(results)==(6 if mode=='Student' else 20),'candidate count')
        opts.extend([dict(**r[1],rank=i+1) for i,r in enumerate(results)])
        key,info,model=results[0];path=out/(mode+'.json')
        write(path,model)
        chosen[mode]=dict(**info,digest=normhash(path))
        print('fit',chosen[mode],flush=True)
    table(out/'tuning.csv',opts)
    margins=gap(predict(load(out/'Student.json'),tu.obs,None))
    cuts={k:float(np.round(np.quantile(margins,p/100),10)) for k,p in zip(ROUTES,PERC)}
    need(list(cuts.values())==sorted(set(cuts.values())) and min(cuts.values())>=0,'ordered routing')
    write(out/'frozen.json',dict(selected=chosen,teacher=normhash(LOCK/'Fusion.json'),cuts=cuts,
               fit=len(tr.i),tune=len(tu.i),boost=FITOPTIONS,source=normhash(D/'N0/derived/potential.csv')))
    print('thresholds',cuts,flush=True)

class Models:
    def __init__(self,folder=PL):
        self.lock=load(folder/'frozen.json')
        require_equal(self.lock['teacher'],normhash(LOCK/'Fusion.json'),'locked Fusion')
        self.full=teacher();self.cuts=self.lock['cuts']
        self.student=model_data(folder,'Student');self.one=model_data(folder,'One')
        self.index=self.lock['selected']['One']['index']
        self.state=model_data(LOCK,'State')
    def panel(self,obs,probe):
        full=predict(self.full,obs,probe);ref=pick(full)
        s=predict(self.student,obs,None);z=pick(s);delta=gap(s)
        one=pick(predict(self.one,obs,single(probe,self.index)))
        local=pick(predict(self.state,obs,None));zero=np.zeros(len(z),dtype=int)
        actions=dict(Fusion=(ref,zero+5),State=(local,zero),Student=(z,zero),One=(one,zero+1))
        for k in self.cuts:
            ask=delta<=self.cuts[k]
            actions[k]=(np.where(ask,ref,z),ask.astype(int)*5)
        return actions,delta

def check(out):
    x=dataset('check')
    need(len(x.i)==4622,'history count')
    actions,margins=Models().panel(x.obs,x.probe)
    ref=actions['Fusion'][0];base=x.summarize(ref)['equal_game']
    stats=[];rows=[]
    for k,(z,n) in actions.items():
        f=fidelity(x,z,ref);loss=x.summarize(z)['equal_game']
        stats.append(dict(label=k,**f,projected_calls=int(n.sum()),relative_calls=float(n.sum()/(5*len(n))),
                          loss=loss,loss_delta=loss-base))
        for r in x.bylag(z,dict(label=k)):
            m=np.ones(len(z),bool) if r['lag']=='all' else x.lag==r['lag']
            rows.append(dict(**r,agreement=float((ref[m]==z[m]).mean()),projected_calls=int(n[m].sum())))
    table(out/'comparison.csv',stats);table(out/'quality.csv',rows)
    table(out/'cases.csv',[dict(episode=r['episode'],id=r['id'],margin=margins[i],
        **{k:POSTURES[z[i]] for k,(z,n) in actions.items()},
        **{'calls_'+k:n[i] for k,(z,n) in actions.items()}) for i,r in enumerate(x.rows)])
    print('checked',[(r['label'],r['matched'],round(r['loss_delta'],6)) for r in stats],flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['train','check']);p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    target=PL if a.action=='train' else PL.parent/'check'
    (train if a.action=='train' else check)(out)
    if a.keep:savearchive(out,target)
    equivalent(out,target)
