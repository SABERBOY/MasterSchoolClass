"""B. Frozen runtime policy family. Equal settings and actual model calls."""
from situations import *
from go3 import compile_go,edit,GO,goenv
from bridge4 import source as assembly
from relay import Policy,raw_check,no_generation
from local_history import allocations
from trial import collect
from relay import dispatch

RSET=P/'context'
BEXE=ROOT/'build/context/Context.exe'
STARTB=1031000
N_SCENES=96

def targeted(name,i):return name+('Rule' if i else 'Only')
def arms():
    z={}
    for i in (0,1):
        for method,names in [('State',STATE),('Fusion',FULL),('Lex',LEX),('Placebo',NOISE)]:
            z[names[i]]=dict(choice=method,trigger='',bonus=.02*i,backend='calibrated' if method=='Fusion' else 'local')
        for name in CONTEXTS:
            z[targeted(name,i)]=dict(choice='Select',trigger=name,bonus=.02*i,backend='hybrid')
    return z
def access(c,g):
    if not c['trigger']:return c['choice']
    return 'Fusion' if g==c['trigger'] else 'State'

def plan():
    result=allocations('B1',STARTB,N_SCENES,4,list(arms()))
    require_equal((len(result),sum(map(size_k,result))),(1440,69120),'B1')
    return result
def components():
    meta=load(BTARGET/'support.json')
    for k in ['lex','placebo','pool']:require_equal(normhash(BTARGET/(k+'.json')),meta[k],'B0 '+k)
    m=locked()
    return dict(State=m[S0],Fusion=m[F0],Lex=load(BTARGET/'lex.json'),Placebo=load(BTARGET/'placebo.json'))

def ranks(source,o,z,parts,pool):
    if source=='State':return predict(parts[source],o,None)
    if source=='Lex':return raw_fit(lex_features(o),parts[source])
    if source=='Placebo':z=pool[sample_indices(o,len(pool))]
    need(z.shape==(len(o),5),'vote representation')
    return predict(parts[source],o,z)

def fixtures(out,config,reg):
    x=dataset('fit')
    ids=np.random.default_rng(817309).choice(len(x.i),512,replace=False)
    edges=[[260,400,4,5,4.9,0,0,0],[259,400,3,5,11.,1.,0,0],[370,300,4,3,10.,3.6,0,-.1],
           [371,300,4,3,10.,3.6,-29,0],[410,300,5,3,11.,-1,-30,0],[300,300,3,3,10.1,1.,0,0],
           [300,300,3,3,5,3.5,0,0],[300,300,3,3,4.9,3.6,30,.1],[300,300,3,3,5,3.6,0,-.1]]
    o=np.concatenate([x.obs[ids],np.asarray(edges)],axis=0)
    z=np.concatenate([x.probe[ids],x.probe[:len(edges)]],axis=0)
    pool=np.asarray(load(BTARGET/'pool.json'));pr=prior(o,None,'State')
    source={k:ranks(k,o,z,reg,pool) for k in reg}
    checks=[]
    for j,obs in enumerate(o):
        g=context(obs);chosen=[access(a,g) for a in config.values()]
        v=[(source[label][j]+pr[j]*a['bonus']).tolist() for label,a in zip(chosen,config.values())]
        checks.append(dict(obs=obs.tolist(),probes=z[j].tolist(),**{'class':g},source=chosen,values=v,
                       picks=pick(np.asarray(v)).tolist()))
    info=dict(arms=list(config.values()),cases=checks)
    write(out/'fixture.json',info)
    return info

def prepare(out,exe,keep,offline):
    cfg=arms();reg=components()
    for k,c in cfg.items():write(out/(k+'.json'),c)
    write(out/'coefficients.json',reg)
    checks=fixtures(out,cfg,reg)
    result=dict(inputs=len(checks['cases']),methods=len(cfg),decisions=len(cfg)*len(checks['cases']),
        jobs=len(plan()),config={k:normhash(out/(k+'.json')) for k in cfg},
        regressors=normhash(out/'coefficients.json'),pool=normhash(BTARGET/'pool.json'),
        fixture=normhash(out/'fixture.json'))
    if not offline:
        src=out/'src';assembly(src)
        files=['context.go','context_test.go']
        for f in files:shutil.copyfile(W/'go'/f,src/f)
        edit(src/'main.go',[
           ('flag.Parse()', '''conditions:=flag.String("conditions","","prespecified B arm")
    models:=flag.String("heads","","frozen B heads")
    pool:=flag.String("pool","","placebo pool")
    flag.Parse()
    if *conditions!=""{
        if err:=readContext(*conditions,*models,*pool);err!=nil{log.Fatal(err)}
    }'''),
           ('} else if head.Kind!="" {','''} else if scenario.Choice!="" {
        var err error
        b,err=s.contextHead(ctx,*q,r)
        if err!=nil{
            failure=err.Error()
            r.MS=float64(time.Since(started).Microseconds())/1000
            return nil,status.Error(codes.Unavailable,failure)
        }
    } else if head.Kind!="" {''')])
        subprocess.run([str(GO),'fmt','main.go',*files],cwd=src,env=goenv(),check=True)
        f=out/'scratch'/'tests.json'
        f.parent.mkdir()
        write(f,dict(**checks,config=str(out/'Placebo.json'),regressors=str(out/'coefficients.json'),pool=str(BTARGET/'pool.json')))
        compile_go(src,exe,P/'bridge/tests.json',dict(FOURTH_FIXTURE=str(f)))
        result.update(binary=sha(exe),files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    else:
        meta=load(RSET/'receipt.json')
        result.update(binary=meta['binary'],files=meta['files'])
    write(out/'receipt.json',result)
    if keep:
        need(not offline,'must build')
        archive(out,RSET)
    else:equivalent(out,RSET)
    print('B parity',result['decisions'],result['binary'],flush=True)

class ContextPolicy(Policy):
    def __init__(self,port=18472):
        super().__init__(RSET,BEXE,load(RSET/'receipt.json'),port)
        self.config=arms()
        self.modes={k:v['backend'] for k,v in self.config.items()}
        self.pool=np.asarray(load(BTARGET/'pool.json'))
        self.models=components()
        require_equal(self.models,load(RSET/'coefficients.json'),'same heads')
        require_equal((normhash(RSET/'coefficients.json'),normhash(BTARGET/'pool.json')),
                     (self.receipt['regressors'],self.receipt['pool']),'same build')
        for k,c in self.config.items():
            require_equal(load(self.path(k)),c,'arm')
            require_equal(normhash(self.path(k)),self.receipt['config'][k],'locked arm')
    def arguments(self,k):
        return [self.binary,'-prompt','v9e','-conditions',self.path(k),'-heads',RSET/'coefficients.json','-pool',BTARGET/'pool.json']
    def frozen(self,k):return self.config[k]
    def properties(self,k):
        return dict(super().properties(k),estimator=self.receipt['config'][k],regressors=self.receipt['regressors'],
                    empirical_pool=self.receipt['pool'] if k in NOISE else None)
    def __call__(self,x,z,j):
        c=self.config[z['kind']];q=x['query'];r=x['reply'];o=wireinput(q)
        method=access(c,context(o[0]))
        need(r['source']==method and r['backend']==c['backend'] and not x['error'],'payment route')
        if method=='Fusion':s=np.asarray([raw_check(x,r['original'])])
        else:
            no_generation(x);s=None
            require_equal(r['original'],TAGS[prior(o,None,'State')[0].argmax()],'visible rule record')
        v=ranks(method,o,s,self.models,self.pool)+prior(o,None,'State')*c['bonus']
        need(len(r['ranks'])==5 and np.max(abs(v[0]-r['ranks']))<1e-9,'recomputed B scores')
        require_equal(TAGS[pick(v)[0]],r['tag'],'B policy')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['build','collect'])
    p.add_argument('out',type=Path);p.add_argument('--exe',type=Path,default=BEXE)
    p.add_argument('--keep',action='store_true');p.add_argument('--offline',action='store_true')
    a=p.parse_args()
    if a.action=='build':prepare(fresh(a.out),a.exe.resolve(),a.keep,a.offline)
    else:collect(a.out,plan(),ContextPolicy(),dispatch)
