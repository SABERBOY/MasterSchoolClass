"""Build third-stage sidecars without touching the frozen sidecar. All deps are local."""
from lab3 import *
from fit import dataset,fit_model,features,KINDS,SPEC,predict,pick,model_data,LOCK
from build3 import edit
GO=ROOT/'.tools/go/bin/go.exe'
BRANK=ROOT/'build/rank/Ranks.exe'
def goenv():
    return dict(os.environ,GOFLAGS='-p=4',CGO_ENABLED='0',GOTELEMETRY='off',GOPATH=str(ROOT/'.tools/gopath'),
                GOCACHE=str(ROOT/'.tools/gocache'),GOPROXY='off',GOTOOLCHAIN='local',LAB_EVIDENCE=str(E))

def assembly(p,addons=()):
    src=ROOT/'sidecar';p.mkdir(exist_ok=False,parents=True)
    for file in sorted(src.iterdir()):
        if file.is_file() and file.suffix in ('.go','.mod','.sum'):shutil.copyfile(file,p/file.name)
    for name in ('ranker.go','ranker_test.go',*addons):shutil.copyfile(T/'go'/name,p/name)
    edit(p/'main.go',[
        ('Probes  []Probe  `json:"probes,omitempty"`','''Probes  []Probe  `json:"probes,omitempty"`
    Source string `json:"source,omitempty"`
    Original string `json:"original,omitempty"`
    Ranks []float64 `json:"ranks,omitempty"`'''),
        ('flag.Parse()', '''headPath:=flag.String("decision","","locked action model")
    flag.Parse()
    if *headPath!=""{if err:=loadHead(*headPath);err!=nil{log.Fatal(err)}}'''),
        ('} else if probeVariant(template) {','''} else if head.Kind!="" {
        var err error
        b,err=s.applyHead(ctx,*q,r)
        if err!=nil{
            failure=err.Error()
            r.MS=float64(time.Since(started).Microseconds())/1000
            return nil,status.Error(codes.Unavailable,failure)
        }
    } else if probeVariant(template) {''')])

def parity(path,x,candidates,limit=255):
    out=[]
    for model in candidates:
        y=predict(model,x.obs[:limit],x.probe[:limit]);z=pick(y)
        tests=[dict(obs=x.obs[i].tolist(),probes=x.probe[i].tolist(),expected=y[i].tolist(),pick=int(z[i])) for i in range(len(z))]
        out.append(dict(model=model,cases=tests))
    write(path,out)
    return sum(len(r['cases']) for r in out)

def fixture(directory,source=None):
    path=directory/'tests.json'
    if source:
        x=dataset('fit',source)
        models=[dict(fit_model(kind,method,features(x.obs,x.probe,kind),x.y,x.w),prior=.02)
                   for kind in KINDS for method in SPEC]
    else:
        x=dataset('fit');models=[model_data(LOCK,k) for k in KINDS]
    count=parity(path,x,models)
    return path,count

def compile_go(folder,exe,testfile,envx=None):
    need(not exe.exists() and exe.is_relative_to(ROOT/'build'),'new output')
    exe.parent.mkdir(parents=True,exist_ok=True)
    env=dict(goenv(),THIRD_FIXTURES=str(testfile))
    env.update(envx or {})
    for args in (['version'],['mod','verify'],['test','-count=1','-v','./...'],['build','-trimpath','-buildvcs=false','-o',str(exe),'.']):
        r=subprocess.run([str(GO),*args],cwd=folder,env=env,text=True,encoding='utf8',stderr=subprocess.STDOUT,stdout=subprocess.PIPE)
        print(r.stdout,flush=True)
        need(r.returncode==0,'Go '+args[0])
        if args[0]=='version':need('go1.27.5 windows/amd64' in r.stdout,'compiler pin')
    print('tool',exe,sha(exe),flush=True)

def run(folder,exe,src):
    p=folder/'src';assembly(p)
    test,count=fixture(folder,src)
    compile_go(p,exe,test)
    out=dict(inputs=count,tests=normhash(test),binary=sha(exe),version='go1.27.5 windows/amd64',
             changes={n:normhash(p/n) for n in ('main.go','ranker.go','ranker_test.go')})
    write(folder/'receipt.json',out)
if __name__=='__main__':
    ap=ArgumentParser();ap.add_argument('folder',type=Path);ap.add_argument('--fixture',type=Path);ap.add_argument('--out',type=Path,default=BRANK)
    a=ap.parse_args();run(fresh(a.folder),a.out.resolve(),a.fixture)
