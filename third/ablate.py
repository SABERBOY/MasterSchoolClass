"""Additional local baselines selected on the N0 tune split before N1a inspection."""
from relay import *
from fit import fit_model,features,dataset,SPEC
from batch3 import store_batch

AUX=D/'ablations'
FREE='StateFree'
def equal_method(k):return 'StateLike'+k
def params():
    opts=[r for r in records(LOCK,'settings') if r['kind']=='State']
    least=min(opts,key=lambda r:(float(r['equal_game']),float(r['prior']),SPEC.index(r['method'])))
    require_equal((least['method'],float(least['prior'])),('ridge001',0.),'free best')
    specs={FREE:('ridge001',0.)}
    for k in ('Score','Fusion'):
        p=model_data(LOCK,k)
        specs[equal_method(k)]=(p['method'],p['prior'])
    return specs

def fit_controls(out):
    x=dataset('fit');p=features(x.obs,None,'State')
    info={}
    for name,(method,a) in params().items():
        m=dict(fit_model('State',method,p,x.y,x.w),prior=a)
        file=out/(name+'.json');write(file,m)
        info[name]=dict(digest=normhash(file),method=method,prior=a)
    write(out/'frozen.json',dict(fit_summary=normhash(LOCK/'frozen.json'),selected=info))
    print('trained',info,flush=True)

def aux_labels(winner):
    # Distinct specifications only. Give priority to the qualified State.
    seen=set();names=[]
    for name in ['State',FREE,equal_method(winner)]:
        key=normhash((LOCK if name=='State' else AUX)/(name+'.json'))
        if key not in seen:names.append(name);seen.add(key)
    return names

class WithControls(Policy):
    aliases=(FREE,'StateLikeFusion','StateLikeScore')
    modes=dict(Policy.modes,**{k:'local' for k in (FREE,'StateLikeFusion','StateLikeScore')})
    def __init__(self,*args,extra=AUX,**kwargs):
        super().__init__(*args,**kwargs)
        self.extra=extra
    def path(self,k):return self.extra/(k+'.json') if k in self.aliases else super().path(k)
    def frozen(self,k):
        if k not in self.aliases:return super().frozen(k)
        if k not in self.models:
            spec=load(self.extra/'frozen.json')
            require_equal(spec['fit_summary'],normhash(LOCK/'frozen.json'),'fitted cohort')
            m=model_data(self.extra,k)
            require_equal((m['kind'],m['method'],m['prior']),('State',*params()[k]),'pure state control')
            self.models[k]=m
        return self.models[k]
    def properties(self,k):
        a=super().properties(k)
        if k in self.aliases:a['estimator']=normhash(self.path(k))
        return a
    def __call__(self,x,z,j):
        k=z['kind']
        if k not in self.aliases:return super().__call__(x,z,j)
        q=x['query'];r=x['reply']
        need(r['source']=='State' and r['backend']=='local' and not x['error'],'state ablation')
        no_generation(x)
        require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'rule')
        rank_check(self.frozen(k),q,None,r)

def verify(out,live):
    fit_controls(out)
    if not live:
        for f in [*params().keys(),'frozen']:require_equal(normhash(out/(f+'.json')),normhash(AUX/(f+'.json')),'locked '+f)
    policy=WithControls(extra=out,port=18473)
    kinds=list(params())
    design=matrix('N0controls',1020000,4,kinds)[:len(kinds)]
    report=[]
    for t in design:
        p=(out if live else AUX)/location(t)
        if live:dispatch(p,t,policy)
        g,ev,_,_,usage=read_batch(p,t,live,policy)
        need(usage['invocations']==usage['tokens']==0 and len(ev)>0,'local controls')
        report.append(usage)
    table(out/'probes.csv',report)
    if live:
        archive(out,AUX)
        for t in design:store_batch(out/location(t),AUX/location(t))
    else:require_equal(normhash(out/'probes.csv'),normhash(AUX/'probes.csv'),'integration')
    print('controls checked',sum(z['games'] for z in report),sum(z['issued'] for z in report),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');a=p.parse_args()
    verify(fresh(a.out),a.keep)
