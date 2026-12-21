"""C0-C3 decision programs. Fit-free programs and source-trained programs share one executable."""
from atlas import *
from atlas_batch import assembly4,checked_player
from go3 import GO,edit,compile_go,goenv
from ranker import features,raw_fit
from relay import Policy,raw_check,no_generation,REV,healthy
from local_history import RULE,MODELS
from donors import PUSH
from bridge4 import RECEIPT,source as assembly

COLD=P/'atlas_base'
FITTED=P/'atlas_fit'
HEADS=P/'atlas_heads'
SELECTION=P/'C2/derived/selection.json'
DEPLOY=P/'atlas_selected'
EXE=ROOT/'build/layout/Layout.exe'
LOCAL='LocalMix'
DIRECT=('Multi','Resource','Spatial')
OPTIONS=('Strong','Margin','Extend','Forecast')
TRAINERS=(RULE,LOCAL)
BASES=(S0,S1,RULE,PUSH)
QUALIFY=(*BASES,'HardS',*(c+'S' for c in OPTIONS),*DIRECT)
ZERO=(*BASES,'HardS','StrongS',*DIRECT,'GuardS')
ASK=(F0,'GuardF','HardF')
SCALES=np.array([50,16,6,5,5,100,100],dtype=float)

def full_features(x,a,k):
    j={'Multi':0,'Resource':5,'Spatial':7}[k]
    return np.column_stack([features(x,None,'State'),(a/SCALES)[:,:j]])

def base_programs(fit):
    m=locked()
    params=dict(S0=m[S0],Plus=m[S1],Fusion=m[F0],LocalMix=load(MODELS/(LOCAL+'.json')))
    if fit:
        for key in DIRECT:
            f=FITTED/(key+'.json')
            require_equal(normhash(f),load(FITTED/'configuration.json')['heads'][key],key+' calibration')
            params[key]=load(f)
    return params

def kinds(chosen=None):
    base={S0:'Base',S1:'Plus',RULE:RULE,PUSH:PUSH,LOCAL:LOCAL,F0:'Fusion',**{k:k for k in DIRECT}}
    z={k:(v,'') for k,v in base.items()}
    z.update({s+'S':('Base',s) for s in ('Hard',*OPTIONS)})
    z['HardF']=('Fusion','Hard')
    if chosen:
        need(chosen in OPTIONS,'registered choice')
        z['GuardF']=('Fusion',chosen)
        z['GuardS']=('Base',chosen)
    return z

def policies(keys,mode):
    if mode=='source':ok=TRAINERS
    elif mode=='qualified':ok=QUALIFY
    else:
        require_equal(mode,'selected','phase')
        ok=ZERO+ASK
    need(all(k in ok for k in keys),'candidate registry')
    parts=base_programs(mode!='source')
    chosen=load(SELECTION)['chosen'] if mode=='selected' else None
    z=kinds(chosen)
    return {k:dict(kind=z[k][0],guard=z[k][1],backend=('hybrid' if z[k][1] else 'calibrated')
               if z[k][0]=='Fusion' else 'local',**parts) for k in keys}

def margin(o,a,m):
    y=raw_fit(full_features(o,a,'Spatial'),m['Spatial'])
    return np.round(y[:,3]-np.max(y[:,[0,1,2,4]],axis=1),10)

def protective(rule,x,a,m):
    v=(x[:,5]>=0)
    h=prior(x,None,'State')[:,3]>0
    b=h&(a[:,0]>=20)
    if rule=='':return np.zeros(len(x),dtype=bool)
    if rule=='Hard':return v&h
    if rule=='Strong':return v&b
    gap=margin(x,a,m);favor=h&(gap>=-.02)
    if rule=='Margin':return v&favor
    close=(x[:,4]<=10)&(gap>=.02)
    if rule=='Extend':return v&(b|(close&(x[:,5]<3.6)))
    require_equal(rule,'Forecast','rule')
    return v&(favor|(close&(x[:,5]<5)))

def decisions(m,x,a,z):
    guard=protective(m['guard'],x,a,m)
    k=m['kind'];paths=np.full(len(x),k,dtype='<U12')
    if k in DIRECT:
        y=raw_fit(full_features(x,a,k),m[k])
        backup=x[:,5]<0
        if backup.any():
            y[backup]=predict(m['S0'],x[backup],None)
            paths[backup]='Base'
    elif k=='Fusion':
        need(z is not None or guard.all(),'missing probes')
        y=predict(m['Fusion'],x,z) if z is not None else np.zeros((len(x),5))
    elif k in ('Base','Plus',LOCAL):y=predict(m['S0' if k=='Base' else k],x,None)
    elif k==RULE:y=prior(x,None,'State')
    else:
        require_equal(k,PUSH,'constant action')
        y=np.tile(np.eye(5)[1],(len(x),1))
    y[guard]=np.eye(5)[3];paths[guard]='Protect'
    return list(map(str,paths)),y

def go_sources(src):
    assembly(src)
    files=['atlas.go','atlas_test.go']
    for file in files:shutil.copyfile(W/'go'/file,src/file)
    fields='\n'.join('    '+k.title().replace('_','')+' *int `json:"'+k+',omitempty"`' for k in EXTRA)
    edit(src/'main.go',[
         ('type Query struct {','type Query struct {\n'+fields),
         ('flag.Parse()', '''atlasPath:=flag.String("atlas","","map transfer configuration")
    flag.Parse()
    if *atlasPath!=""{if err:=openAtlas(*atlasPath);err!=nil{log.Fatal(err)}}'''),
         ('} else if head.Kind!="" {','''} else if atlas.Kind!="" {
        var err error
        b,err=s.atlasSelect(ctx,*q,r)
        if err!=nil{
            failure=err.Error()
            r.MS=float64(time.Since(started).Microseconds())/1000
            return nil,status.Error(codes.Unavailable,failure)
        }
    } else if head.Kind!="" {''')])
    subprocess.run([str(GO),'fmt','main.go',*files],cwd=src,env=goenv(),check=True)

def examples(out,progs,score=decisions):
    # Synthetic numeric boundaries only. No measured outcomes enter the parity fixture.
    r=np.random.default_rng(6395);n=512
    x=np.column_stack([r.integers(1,501,n),r.integers(1,501,n),r.integers(1,6,n),r.integers(1,6,n),
       r.integers(0,243,n)/10,r.integers(0,123,n)/10,r.integers(-250,251,n),r.integers(-70,71,n)/10])
    x[::11,5]=-1
    a=np.column_stack([r.choice([10,20,25,30,45],n),r.integers(1,17,n),r.integers(1,7,n),
                     np.minimum(x[:,2],r.integers(0,6,n)),np.minimum(x[:,3],r.integers(0,6,n)),
                     r.integers(-60,61,n),r.integers(20,90,n)])
    a[x[:,5]<0,1:]=[0,0,0,0,0,-1]
    z=r.normal(0,10,(n,5))
    values=[score(m,x,a,z) for m in progs.values()]
    cases=[dict(obs=x[i].tolist(),cover=a[i].tolist(),scores=z[i].tolist(),
           path=[h[i] for h,y in values],values=[y[i].tolist() for h,y in values],
           picks=pick(np.stack([y[i] for h,y in values])).tolist()) for i in range(n)]
    write(out/'fixture.json',cases)
    return cases

def freeze(out,mode,keep,offline):
    keys=dict(source=TRAINERS,qualified=QUALIFY,selected=ZERO+ASK)[mode]
    place=dict(source=COLD,qualified=HEADS,selected=DEPLOY)[mode]
    models=policies(keys,mode)
    for k,m in models.items():write(out/(k+'.json'),m)
    cases=examples(out,models)
    proof=dict(phase=mode,programs={k:normhash(out/(k+'.json')) for k in models},
               assembly=assembly4(),n=len(cases)*len(models),fixture=normhash(out/'fixture.json'))
    if mode=='selected':proof['qualifier']=normhash(SELECTION)
    if offline:
        receipt=load(place/'receipt.json')
        proof.update(binary=receipt['binary'],files=receipt['files'])
    else:
        src=out/'src';go_sources(src)
        exe=EXE if mode=='source' else ROOT/('build/layout-'+mode)/'Layout.exe'
        test=out/'scratch'/'map-checks.json';test.parent.mkdir()
        write(test,dict(programs=[str(out/(k+'.json')) for k in models],cases=cases))
        compile_go(src,exe,RECEIPT/'tests.json',dict(ATLAS_TESTS=str(test)))
        proof.update(binary=sha(exe),files={p.name:normhash(p) for p in sorted(src.glob('*.go'))})
    if mode!='source':
        for key in ['assembly','binary','files']:require_equal(proof[key],load(COLD/'receipt.json')[key],'same runtime '+key)
    write(out/'receipt.json',proof)
    if keep:
        need(not offline,'cross language check required')
        archive(out,place)
    else:equivalent(out,place)
    print('FROZEN',mode,proof['n'],proof['binary'],now(),flush=True)

class Geo(Policy):
    def __init__(self,stage,port=18482):
        prefix='source' if stage in ('C0','C1') else 'qualified' if stage=='C2' else 'selected'
        path={'source':COLD,'qualified':HEADS,'selected':DEPLOY}[prefix]
        super().__init__(path,EXE,load(path/'receipt.json'),port)
        self.stage=stage;self.models=policies(list(self.receipt['programs']),prefix)
        self.modes={k:m['backend'] for k,m in self.models.items()}
        for k,m in self.models.items():
            require_equal(m,load(self.path(k)),'exact head')
            require_equal(normhash(self.path(k)),self.receipt['programs'][k],'program hash')
    def frozen(self,k):return self.models[k]
    def arguments(self,k):return [self.binary,'-prompt','v9e','-atlas',self.path(k)]
    def properties(self,k):
        backend=self.modes[k]
        return dict(backend=backend,estimator=self.receipt['programs'][k],
                    model_revision=REV if backend!='local' else None)
    def check_plan(self,z):
        super().check_plan(z)
        require_equal(z['stage'],self.stage,'right phase')
        require_equal(z['assembly'],assembly4(),'controlled study')
        require_equal(z['arms'],['Shield'],'same execution gate')
        need(set(z['profiles'])<=set(TRAIN_MAPS if self.stage in ('C0','C1','C2') else EVAL_MAPS),'map roles')
    def prepare(self,z):
        checked_player(z)
        z.update(self.properties(z['kind']),launcher=normhash(T/'serve.py'),assembly=assembly4(),bridge=sha(self.binary))
        self.check_plan(z)
        if z['model_revision'] is not None:
            info=healthy()['data'][0]
            need(Path(info['root']).resolve()==ROOT/'weights/qwen-awq' and info['max_model_len']==1024,'local model')
    def __call__(self,x,z,j):
        m=self.models[z['kind']];q=x['query'];r=x['reply']
        o=wireinput(q);s=None
        if j<2:
            require_equal(q['episode'],'hardware','warm-ups only')
            a=np.zeros((1,len(EXTRA)))
        else:
            need(q['episode']!='hardware' and all(type(q[k])==int for k in EXTRA),'valid numeric fields')
            a=matrices([q],EXTRA)
        if r['source']=='Fusion':s=np.array([raw_check(x,r['original'])])
        else:
            no_generation(x)
            require_equal(r['original'],TAGS[prior(o,None,'State').argmax()],'unpaid baseline')
        label,y=decisions(m,o,a,s)
        require_equal((r['source'],r['tag'],r['backend'],x['error']),(label[0],TAGS[pick(y)[0]],m['backend'],''),'atlas contract')
        need(len(r['ranks'])==5 and np.max(abs(y[0]-r['ranks']))<1e-9,'atlas values')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('mode',choices=['source','qualified','selected'])
    p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');p.add_argument('--offline',action='store_true')
    a=p.parse_args();freeze(fresh(a.out),a.mode,a.keep,a.offline)
