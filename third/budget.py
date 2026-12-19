"""P. Strictly separate local, one-question and five-question execution."""
from shelter import Cover
from relay import *
from distill import Models,ELIGIBLE,LEARNERS,ROUTES,SPECIAL,PL,gap,single
from go3 import assembly,edit,compile_go,parity
from fit import dataset
from ranker import pick,predict
from batch3 import signature,cost
from rank_check import paired_prompts
from meter import acquire,probe_answers
from copy import deepcopy
PBIN=ROOT/'build/budget/Budget.exe'
SETUP=D/'budget'
AUTH=(*LEARNERS,SPECIAL)
def prep(out):
    folder=out/'src'
    assembly(folder,('budget.go','budget_test.go'))
    edit(folder/'main.go',[
        ('flag.Parse()', '''planFile:=flag.String("budget","","fixed students, teacher and margins")
        name:=flag.String("router","","inference route")
        flag.Parse()
        if *planFile!=""{
            if *headPath!=""{log.Fatal("ambiguous model")}
            if err:=loadPlan(*planFile,*name); err!=nil{log.Fatal(err)}
        }'''),
        ('} else if head.Kind!="" {','''} else if route!="" {
        var err error
        b,err=s.applyBudget(ctx,*q,r)
        if err!=nil {
            failure=err.Error()
            r.MS=float64(time.Since(started).Microseconds())/1000
            return nil,status.Error(codes.Unavailable,failure)
        }
    } else if head.Kind!="" {''')])
    return {f.name:normhash(f) for f in sorted(folder.glob('*.go'))}

def config(models):
    return dict(student=models.student,one=models.one,full=models.full,index=models.index,cuts=models.cuts)

def route_of(k,margin,rule,m):
    if k=='One':return 'Probe'
    if k==SPECIAL:return 'HoldRule' if rule=='Hold' else 'Full'
    if k=='Student':return 'Local'
    return 'Full' if margin<=m.cuts[k] else 'Local'

def prepare(out,build):
    m=Models();files=prep(out)
    lock=out/'config.json';write(lock,config(m))
    x=dataset('fit')
    cases=[];limit=255
    margins=gap(predict(m.student,x.obs[:limit],None))
    for k in AUTH:
        for i in range(limit):
            cases.append(dict(mode=k,obs=x.obs[i].tolist(),margin=float(margins[i]),
                 source=route_of(k,margins[i],POSTURES[x.rule[i]],m)))
    tests=out/'tests.json';routes=out/'route.json'
    write(routes,cases)
    n=parity(tests,x,[m.student,m.full,m.one],limit)
    if build:
        compile_go(out/'src',PBIN,tests,dict(BUDGET_CASES=str(routes),BUDGET_PLAN=str(lock)))
        binary=sha(PBIN)
    else:binary=load(SETUP/'receipt.json')['binary']
    receipt=dict(sources=files,binary=binary,config=normhash(lock),n=n,routing=len(cases),
                tests=normhash(tests),routes=normhash(routes),lock=normhash(PL/'frozen.json'))
    if build:
        SETUP.mkdir(exist_ok=False,parents=True)
        shutil.copyfile(lock,SETUP/'config.json');write(SETUP/'receipt.json',receipt)
    require_equal(load(SETUP/'receipt.json'),receipt,'budget build')
    print('prepared',binary,n,len(cases),flush=True)

def check_single(x,j):
    r=x['reply'];q=x['query']
    need(len(x['wire'])==len(r.get('probes',[]))==1,'only one generation')
    w=x['wire'][0];check_probe(q,w,j)
    require_equal([m['role'] for m in w['messages']],['system','user'],'roles')
    need(all(set(m)=={'role','content'} for m in w['messages']),'extra input')
    p=r['probes'][0]
    need(p['tag']==POSTURES[j] and p['raw'] in ('Y','N') and p['ms']>0,'question')
    lp={s['token']:s['logprob'] for s in p['scores']}
    need(set(lp)=={'Y','N'} and len(p['scores'])==2 and abs(lp['Y']-lp['N']-p['value'])<1e-8,'log probabilities')
    need(lp[p['raw']]>=max(lp.values())-1e-7,'answer')
    for k in ('prompt_tokens','completion_tokens'):need(r[k]==p[k]>0,'usage')
    scores=[0.]*5;scores[j]=p['value']
    return scores

class Budget(Cover):
    available=AUTH
    modes=dict(Cover.modes,**{k:('local' if k=='Student' else 'hybrid') for k in AUTH})
    def __init__(self):
        super().__init__()
        self.budget=load(SETUP/'receipt.json');self.file=SETUP/'config.json'
        self.m=Models()
        require_equal(self.budget['lock'],normhash(PL/'frozen.json'),'trained budget')
        require_equal(load(self.file),config(self.m),'budget heads')
        require_equal(self.budget['config'],normhash(self.file),'config file')
    def properties(self,k):
        p=super().properties(k)
        if k in self.available:p.update(estimator=self.budget['config'],budget_mode=k)
        return p
    def arguments(self,k):
        if k not in self.available:return super().arguments(k)
        return [PBIN,'-prompt','v9e','-budget',self.file,'-router',k]
    def check_plan(self,z):
        k=z['kind']
        if k not in self.available:return super().check_plan(z)
        props=self.properties(k)
        require_equal({f:z[f] for f in props},props,'policy')
        require_equal(z['bridge'],self.budget['binary'],'cost sidecar')
        require_equal(z['launcher'],normhash(T/'serve.py'),'model service')
    def __call__(self,x,z,j):
        k=z['kind']
        if k not in self.available:return super().__call__(x,z,j)
        r=x['reply'];q=x['query'];m=self.m
        need(not x['error'] and r['backend']==self.modes[k],'budget backend')
        obs=wireinput(q);rule=POSTURES[int(prior(obs,None,'State').argmax())]
        if k in m.cuts or k=='Student':
            values=predict(m.student,obs,None)
            margin=gap(values)[0]
        else:margin=None
        src=route_of(k,margin,rule,m)
        require_equal(r['source'],src,'independent inference decision')
        if src!='Full':require_equal(r['original'],rule,'reference rule')
        if src=='Full':
            scores=raw_check(x,r['original'])
            rank_check(m.full,q,scores,r)
        elif src=='Probe':rank_check(m.one,q,check_single(x,m.index),r)
        else:
            no_generation(x)
            if src=='Local':
                need(len(r['ranks'])==5 and np.max(np.abs(np.asarray(r['ranks'])-values[0]))<=1e-9,'student values')
                require_equal(r['tag'],POSTURES[int(pick(values)[0])],'local pick')
            else:require_equal((r['ranks'],r['tag']),([0,0,0,1,0],'Hold'),'rule shortcut')
        require_equal(cost(x)[2],{'Full':5,'Local':0,'HoldRule':0,'Probe':1}[src],'generation ledger')

PRE=SETUP/'probes'
def invalidate(routes,w,z):
    used=[]
    for src,y in routes.items():
        for f in ['source','tag','tokens','ranks','backend','wire','original']+(['scores','value'] if y['wire'] else []):
            x=deepcopy(y);r=x['reply']
            if f=='tag' or f=='original':r[f]=POSTURES[(POSTURES.index(r[f])+1)%5]
            elif f=='tokens':r['prompt_tokens']+=1
            elif f=='ranks':r['ranks'][0]+=.04
            elif f in ('backend','source'):r[f]='bad'
            elif f=='wire':
                if x['wire']:x['wire'][0]['messages'][0]['content']+='?'
                else:x['wire']=[]
            elif f=='scores':r['probes'][0]['scores'][0]['logprob']+=.1
            elif f=='value':r['probes'][0]['value']+=.1
            try:w(x,z,2)
            except ValueError:used.append(src+'-'+f);continue
            raise ValueError('mutation survived '+f+' '+src)
    return used

def exercise(out,keep):
    refs=list(paired_prompts());w=Budget()
    inputs=[a for _,q,q2 in refs for a in (q,q2)]
    dest=out if keep else PRE
    collection=[]
    for mode in AUTH:
        path=dest/mode
        if keep and not (path/'end.json').exists():acquire(path,mode,w,inputs)
        z=load(path/'plan.json');require_equal(z['kind'],mode,'pretest');w.check_plan(z)
        tx=TraceWire(path,z,w)
        require_equal(len(tx.rows),len(inputs),'probes')
        bysource={};counts=Counter();times=[]
        for i,x in enumerate(tx.rows.values()):
            r=x['reply'];ref=refs[i//2][0];require_equal(x['query'],inputs[i],'unchanged input')
            src=r['source'];bysource[src]=x
            a,b,n,ms=cost(x);counts.update(requests=1,tokens=a+b,invocations=n);counts[src]+=1;times.append(ms)
            if i%2==0:previous=x
            else:
                require_equal((previous['wire'],previous['reply']['ranks'],previous['reply']['tag'],previous['reply']['source']),
                              (x['wire'],r['ranks'],r['tag'],src),'metadata changed result')
            if n:
                idx=range(5) if n==5 else [w.m.index]
                require_equal([ref['wire'][j] for j in idx],x['wire'],'identical question(s)')
                require_equal([probe_answers(ref['reply'])[j] for j in idx],probe_answers(r),'identical votes')
        expect=['Local'] if mode=='Student' else ['Probe'] if mode=='One' else ['Full','HoldRule'] if mode==SPECIAL else ['Full','Local']
        require_equal(sorted(bysource),expect,'route coverage')
        blocked=invalidate(bysource,w,z)
        result=dict(mode=mode,**counts,mean_ms=mean(times),warm=dict(tx.warm),mutations=blocked)
        collection.append(result)
        print('measured',mode,counts,len(blocked),'mutations blocked',flush=True)
    write(out/'checks.json',collection)
    if keep:savearchive(out,PRE)
    require_equal(collection,load(PRE/'checks.json'),'probe checks')
    print('all routes checked',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['build','probe']);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    if a.resume:need(a.keep and a.out.resolve().is_relative_to(ROOT/'runs') and a.action=='probe','resume live preflight')
    out=a.out.resolve() if a.resume else fresh(a.out)
    (prepare if a.action=='build' else exercise)(out,a.keep)
