"""B3. Only the five supplied numbers change, never the utility coefficients."""
from b_build import *
from batch3 import read_batch
from ranker import linear
from choice import publish,collect_data,export,adaptation,variation,reread
from a_report import validation
from bridge4 import RECEIPT
from situations import context

HERE=P/'replacement'
WIRE=ROOT/'build/proxy/Proxy.exe'
PANEL=P/'B3'
WHICH=['Mean','Proxy']

def cells():
    selected={k:c for k,c in arms().items() if c['choice'] in ('Fusion','Select')}
    return {how+k:dict(choice=how,trigger=c['trigger'],bonus=c['bonus'],backend='local')
            for how in WHICH for k,c in selected.items()}

def tasks():
    jobs=allocations('B3',STARTB,N_SCENES,16,list(cells()))
    require_equal((len(jobs),sum(map(size_k,jobs))),(504,96768),'B3 design')
    return jobs

def actual(name):
    return next(name[len(h):] for h in WHICH if name.startswith(h))

def source_for(c,obj):
    return c['choice'] if not c['trigger'] or context(obj)==c['trigger'] else 'State'

def solve(out):
    x=dataset('fit')
    z=x.probe;w=x.w;keys=np.asarray([context(o) for o in x.obs])
    m=components();means={}
    for k in CONTEXTS:
        use=keys==k
        need(use.any(),'empty stratum')
        means[k]=np.average(z[use],axis=0,weights=w[use]).round(12).tolist()
    # Retain the original, not utility-centered, Y-N values as targets.
    pred=dict(kind='State',method='ridge01',prior=0.,linear=linear(features(x.obs,None,'State'),z,w,.01))
    m.update(Mean=means,Proxy=pred)
    write(out/'heads.json',m)
    write(out/'limits.json',dict(lower=z.min(axis=0).tolist(),upper=z.max(axis=0).tolist(),n=len(x.i)))
    for k in ('State','Fusion'):require_equal(m[k],load(RSET/'coefficients.json')[k],'same '+k)
    return m

def replace(source,obs,m):
    if source=='Mean':return np.array([m[source][context(v)] for v in obs])
    require_equal(source,'Proxy','substitute')
    return predict(m['Proxy'],obs,None)

def scoring(method,obs,m):
    if method=='State':return predict(m['State'],obs,None)
    return predict(m['Fusion'],obs,replace(method,obs,m))

def fixture(out,cfg,m):
    x=dataset('fit')
    ids=np.random.default_rng(6719).choice(len(x.i),512,replace=False)
    o=x.obs[ids]
    vals={k:scoring(k,o,m) for k in ['State',*WHICH]}
    tests=[]
    for j,obj in enumerate(o):
        chosen=[source_for(c,obj) for c in cfg.values()]
        v=np.array([vals[k][j]+prior(o[j:j+1],None,'State')[0]*c['bonus'] for k,c in zip(chosen,cfg.values())])
        tests.append(dict(obs=obj.tolist(),probes=x.probe[ids[j]].tolist(),**{'class':context(obj)},
             source=chosen,values=v.tolist(),picks=pick(v).tolist()))
    info=dict(arms=list(cfg.values()),cases=tests)
    write(out/'fixture.json',info)
    return info

def prepare_local(out,exe,keep,offline=False):
    reg=solve(out);cfg=cells()
    for k,c in cfg.items():write(out/(k+'.json'),c)
    tests=fixture(out,cfg,reg)
    meta=dict(config={k:normhash(out/(k+'.json')) for k in cfg},heads=normhash(out/'heads.json'),
            reference=normhash(RSET/'coefficients.json'),fixture=normhash(out/'fixture.json'),
            checks=len(cfg)*len(tests['cases']),jobs=len(tasks()))
    if offline:
        original=load(HERE/'receipt.json')
        meta.update(binary=original['binary'],files=original['files'])
    else:
        src=out/'src';assembly(src)
        for f in ('context.go','context_test.go'):shutil.copyfile(W/'go'/f,src/f)
        edit(src/'context.go',[
          ('State, Fusion, Lex, Placebo head3','State, Fusion, Lex, Placebo, Proxy head3\n    Mean map[string][]float64'),
          ('if c.Trigger==class4(o){return "Fusion"}','if c.Trigger==class4(o){return c.Choice}'),
          ('case "Lex":r=regressors.Lex.value(lex4(o))','''case "Lex":r=regressors.Lex.value(lex4(o))
    case "Mean":r=regressors.Fusion.value(features3(o,regressors.Mean[class4(o)],"Fusion"))
    case "Proxy":r=regressors.Fusion.value(features3(o,regressors.Proxy.value(state3(o)),"Fusion"))''')])
        edit(src/'context_test.go',[('len(v.Arms)!=20','len(v.Arms)!=28'),
             ('scenario.Choice!="Placebo" || len(drawPool)==0','scenario.Choice!="Proxy" || len(regressors.Mean)!=6 || len(regressors.Proxy.Linear)!=66')])
        edit(src/'main.go',[
           ('flag.Parse()', '''conditions:=flag.String("conditions","","B3 arm")
    models:=flag.String("heads","","frozen B3 heads")
    flag.Parse()
    if *conditions!=""{
        if err:=readContext(*conditions,*models,"");err!=nil{log.Fatal(err)}
        if scenario.Choice!="Proxy" && scenario.Choice!="Mean"{log.Fatal("local only")}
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
        subprocess.run([str(GO),'fmt','main.go','context.go','context_test.go'],cwd=src,env=goenv(),check=True)
        f=out/'scratch'/'fixture.json';f.parent.mkdir()
        write(f,dict(**tests,config=str(out/('Proxy'+F0+'.json')),regressors=str(out/'heads.json'),pool=''))
        compile_go(src,exe,RECEIPT/'tests.json',dict(FOURTH_FIXTURE=str(f)))
        meta.update(binary=sha(exe),files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    write(out/'receipt.json',meta)
    if keep:
        need(not offline,'compiled')
        archive(out,HERE)
    else:equivalent(out,HERE)
    print('B3 ready',meta['checks'],meta['binary'],now(),flush=True)

class Substitute(Policy):
    def __init__(self):
        super().__init__(HERE,WIRE,load(HERE/'receipt.json'),18480)
        self.config=cells();self.models=load(HERE/'heads.json')
        self.modes={k:'local' for k in self.config}
        require_equal(self.receipt['heads'],normhash(HERE/'heads.json'),'same B3 coefficients')
        require_equal(self.receipt['reference'],normhash(RSET/'coefficients.json'),'B1 frozen')
        for k,c in self.config.items():
            require_equal(load(self.path(k)),c,'arm')
            require_equal(normhash(self.path(k)),self.receipt['config'][k],'configuration')
    def arguments(self,k):
        return [self.binary,'-prompt','v9e','-conditions',self.path(k),'-heads',HERE/'heads.json']
    def frozen(self,k):return self.config[k]
    def properties(self,k):
        return dict(backend='local',model_revision=None,estimator=self.receipt['config'][k],heads=self.receipt['heads'])
    def __call__(self,x,z,j):
        no_generation(x)
        c=self.config[z['kind']];q=x['query'];r=x['reply'];o=wireinput(q)
        k=source_for(c,o[0]);rule=prior(o,None,'State')
        require_equal((r['source'],r['backend'],r['original'],x['error']),(k,'local',TAGS[rule.argmax()],''),'local only')
        v=scoring(k,o,self.models)+c['bonus']*rule
        need(len(r['ranks'])==5 and np.max(abs(v[0]-r['ranks']))<1e-9,'substitute scores')
        require_equal(TAGS[pick(v)[0]],r['tag'],'substituted action')

def verify(out,src,keep,first):
    origin=(src or PANEL).resolve();plan=tasks();p=Substitute();dest=out/'derived'
    require_equal(load(origin/'schedule.json'),plan,'locked B3 design')
    if first:
        g=[];ev=[]
        for t in plan[:len(cells())]:
            a,b,*_=read_batch(origin/location(t),t,True,p)
            g+=a;ev+=b
        require_equal(len(g),28*192,'first block')
        need(all(x['invocations']==x['tokens']==0 for x in ev),'local responses only')
        reread(out,origin,plan[:len(cells())],ev)
        print('FIRST B3',len(g),len(ev),'no model',now(),flush=True)
        return
    g,ev,_,cpu,batches=collect_data(origin,plan,bool(src),p)
    export(dest,g,ev,cpu,batches)
    adaptation(dest,g);variation(dest,g)
    reread(dest,origin,plan,ev)
    validation(origin,dest,plan,g,ev,list(cells()),N_SCENES,())
    write(dest/'config.json',dict(plan=normhash(origin/'schedule.json'),
        methods={k:p.properties(k) for k in cells()},binary=p.receipt['binary']))
    if keep:
        need(src is not None,'raw reruns')
        publish(origin,out,PANEL,plan)
    else:equivalent(dest,PANEL/'derived')
    print('COMPLETE B3',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['build','collect','audit'])
    p.add_argument('out',type=Path);p.add_argument('--exe',type=Path,default=WIRE);p.add_argument('--keep',action='store_true')
    p.add_argument('--source',type=Path);p.add_argument('--offline',action='store_true');p.add_argument('--first',action='store_true')
    a=p.parse_args()
    if a.task=='build':prepare_local(fresh(a.out),a.exe.resolve(),a.keep,a.offline)
    elif a.task=='collect':collect(a.out,tasks(),Substitute(),dispatch)
    else:verify(fresh(a.out),a.source,a.keep,a.first)
