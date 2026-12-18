"""Fit on 80 development scenes. Frozen output is required to inspect the next 24."""
from ranker import *
from n_collect import partition,FIRST
from effects import exact_rank,holm
from potential import qfields
import time
BASE=D/'N0/derived'
LOCK=D/'N1a/frozen'

class Sample:
    def __init__(self,rows):
        self.rows=rows
        def array(keys):return np.asarray([[float(r[k]) for k in keys] for r in rows])
        self.obs=array(OBS);self.probe=array(SCORES)
        self.u,self.win,self.short,self.final=(array([m+'_'+z for z in POSTURES]) for m in ['u','win','short','final'])
        self.y=self.u-self.u.mean(axis=1,keepdims=True)
        self.best=self.u.max(axis=1)
        self.orig=np.array([POSTURES.index(r['tag']) for r in rows])
        self.rule=np.array([POSTURES.index(r['snap_rule']) for r in rows])
        self.lag=np.array([int(r['lag']) for r in rows])
        self.scene=np.array([int(r['scene']) for r in rows])
        self.seed=np.array([int(r['seed']) for r in rows])
        self.gid=np.array([r['episode'] for r in rows])
        self.i=np.arange(len(rows));freq=Counter(self.gid)
        self.w=np.array([1/(freq[g]*len(freq)) for g in self.gid])
        need(np.isclose(self.w.sum(),1) and (self.probe.argmax(axis=1)==self.orig).all(),'raw choice')
        need((prior(self.obs,None,'State').argmax(axis=1)==self.rule).all(),'visible rule')
        need(np.isfinite(self.u).all() and (self.u>=0).all() and (self.u<=1).all(),'targets')

    def summarize(self,z,j=None):
        j=self.i if j is None else j
        n=len(j);a=z[j];index=(j,a)
        loss=self.best[j]-self.u[index]
        dist=Counter(a)
        return dict(n=n,games=len(set(self.gid[j])),best=int((loss<=1e-10).sum()),
             regret=float(loss.mean()),equal_game=float(np.average(loss,weights=self.w[j])),
             wins=int(self.win[index].sum()),short=float(self.short[index].mean()),final=float(self.final[index].mean()),
             changed=int((a!=self.orig[j]).sum()),classes=len(dist),dominant=max(dist.values())/n,
             **{t:int(dist[i]) for i,t in enumerate(POSTURES)})
    def bylag(self,z,info):
        for lag in (*LAGS,0):
            yield dict(**info,lag=lag or 'all',**self.summarize(z,None if not lag else self.i[self.lag==lag]))

def dataset(name,source=BASE):
    subset=[];all_episodes=set()
    for r in records(source,'potential'):
        if r['split']!=name:continue
        need(partition(r['scene'])==name and r['profile']==MAIN,'active partition')
        all_episodes.add(r['episode'])
        if int(r['usable']):subset.append(r)
    data=Sample(subset)
    need(all_episodes==set(data.gid),'empty episode after safety filter')
    return data

def assess(tune,fits,fit,kind):
    a=features(fit.obs,fit.probe,kind)
    b=features(tune.obs,tune.probe,kind);mix=prior(tune.obs,tune.probe,kind)
    for method in SPEC:
        model=fit_model(kind,method,a,fit.y,fit.w)
        fits[kind,method]=model
        raw=raw_fit(b,model)
        for strength in PRIORS:
            z=pick(raw+strength*mix)
            yield list(tune.bylag(z,dict(kind=kind,method=method,prior=strength)))

def diverse(rs):return all(x['classes']>=4 and x['dominant']<=.80 for x in rs if x['lag']!='all')

def fit_all(out):
    train=dataset('fit');tune=dataset('tune')
    require_equal((len(set(train.scene)),len(set(tune.scene))),(80,16),'partition size')
    need(set(train.scene).isdisjoint(tune.scene),'leak')
    rows=[];reports=[];fits={}
    table(out/'tune_reference.csv',list(tune.bylag(tune.orig,dict(kind='v9e')))+list(tune.bylag(tune.rule,dict(kind='Rule'))))
    report={}
    for kind in KINDS:
        options=[]
        for rs in assess(tune,fits,train,kind):
            summary=dict(**rs[-1],diverse=diverse(rs))
            options.append(summary);reports.append(summary);rows.extend(rs)
        best=min(options,key=lambda m:(not m['diverse'],m['equal_game'],m['prior'],SPEC.index(m['method'])))
        model=dict(fits[kind,best['method']],prior=best['prior'])
        write(out/(kind+'.json'),model)
        chosen=pick(predict(model,tune.obs,tune.probe))
        require_equal(tune.summarize(chosen)['equal_game'],best['equal_game'],'choice')
        print(kind,best,flush=True)
        report[kind]=dict(method=best['method'],prior=best['prior'],eligible=best['diverse'],
                          digest=normhash(out/(kind+'.json')))
    actions=train.w@train.y
    constant=np.full(len(tune.i),int(np.argmax(actions)),dtype=int)
    table(out/'constant.csv',tune.bylag(constant,dict(best_training_tag=POSTURES[constant[0]])))
    table(out/'settings.csv',reports);table(out/'per_lag.csv',rows)
    write(out/'frozen.json',dict(selected=report,training_times=len(train.i),tune_times=len(tune.i),
        fit_scenes=sorted(set(map(int,train.scene))),tune_scenes=sorted(set(map(int,tune.scene))),inputs=normhash(BASE/'potential.csv')))

def model_data(path,kind):
    info=load(path/'frozen.json')
    require_equal(normhash(path/(kind+'.json')),info['selected'][kind]['digest'],'locked')
    return load(path/(kind+'.json'))

def evaluate(out,src=LOCK):
    meta=load(src/'frozen.json');need(normhash(BASE/'potential.csv')==meta['inputs'],'training data changed')
    x=dataset('check');need(len(set(x.scene))==24 and set(x.scene).isdisjoint(meta['fit_scenes']+meta['tune_scenes']),'new scenes')
    pred={'v9e':x.orig,'Rule':x.rule,'Push':np.full(len(x.i),1),'Oracle':x.u.argmax(axis=1)}
    for k in KINDS:
        m=model_data(src,k)
        pred[k]=pick(predict(m,x.obs,x.probe))
    rows=[];cases=[];decision={};tests=[];seeds=[]
    for k,z in pred.items():
        block=list(x.bylag(z,dict(label=k)));rows+=block
        for s in SEEDS:seeds.append(dict(label=k,seed=s,**x.summarize(z,x.i[x.seed==s])))
        if k not in KINDS:continue
        base=list(x.bylag(x.orig,{}))
        worst=max(a['equal_game']-b['equal_game'] for a,b in zip(block[:-1],base[:-1]))
        good=block[-1]['equal_game']<base[-1]['equal_game']
        distribution=diverse(block) and meta['selected'][k]['eligible']
        decision[k]=dict(passed=distribution and good and worst<=.005+1e-12,distribution=distribution,
                        improved=good,worst_increase=worst)
        for ref in ['v9e','State']:
            if ref==k:continue
            delta=[]
            for scene in sorted(set(x.scene)):
                mask=x.i[x.scene==scene]
                value=x.summarize(z,mask)['equal_game']-x.summarize(pred[ref],mask)['equal_game']
                delta.append(value)
            d,lo,hi=bootstrap(delta,93757);n,p=exact_rank(delta)
            tests.append(dict(label=k,ref=ref,metric='regret',n=len(delta),mean=d,lo=lo,hi=hi,nonzero=n,p=p))
    for i,r in enumerate(x.rows):
        cases.append(dict(case_id=r['case_id'],episode=r['episode'],id=r['id'],lag=r['lag'],
               **{k:POSTURES[z[i]] for k,z in pred.items()},
               **{k+'_loss':x.best[i]-x.u[i,z[i]] for k,z in pred.items()}))
    table(out/'comparison.csv',rows);table(out/'weights.csv',seeds);table(out/'cases.csv',cases)
    table(out/'descriptive.csv',holm(tests));write(out/'decision.json',decision)
    print('fixed-history check',decision,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('mode',choices=['frozen','check']);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');a=p.parse_args();out=fresh(a.out)
    if a.mode=='frozen':fit_all(out)
    else:evaluate(out)
    dest=D/'N1a'/a.mode
    if a.keep:archive(out,dest)
    elif dest.exists():equivalent(out,dest)
