"""R3. Side-by-side Route65 clients with serial vs. concurrent five-question teachers."""
from lab3 import *
from budget import Budget,prepare,PBIN,SETUP,check_probe,gap,wireinput,rank_check,predict,signature
from go3 import compile_go,edit
from relay import server,REV,player_id
from endpoint3 import spec,exclusive,free,ORDER
from serve import healthy
from liveclock import operate,wall_block,PRIME,SEED_ORDER,FILES
from k_collect import location
from argparse import ArgumentParser
from copy import deepcopy

FAN=ROOT/'build/fan/Fan.exe'
LOCK_FAN=D/'fan'
WALL=D/'R3'
FIXTURE=D/'fan_check'
NAMES=['AS','AC','BS','BC']

def build(out,install):
    prepare(out,False)
    src=out/'src'
    for name in ['fan.go','fan_test.go']:shutil.copyfile(T/'go'/name,src/name)
    edit(src/'probe.go',[('type Probe struct {','''type Probe struct {
	BeginNS int64 `json:"begin_ns"`
	EndNS int64 `json:"end_ns"`''')])
    edit(src/'budget.go',[('wire, err = s.probe(ctx, q, "v9e", r)','wire, err = s.fanProbe(ctx, q, r)')])
    if install:
        compile_go(src,FAN,out/'tests.json',dict(BUDGET_CASES=str(out/'route.json'),BUDGET_PLAN=str(out/'config.json')))
    receipt=dict(parent=normhash(SETUP/'receipt.json'),sources={p.name:normhash(p) for p in sorted(src.glob('*.go'))},
                 binary=sha(FAN) if install else load(LOCK_FAN/'receipt.json')['binary'],tests=normhash(out/'tests.json'),
                 routes=normhash(out/'route.json'),plan=normhash(out/'config.json'))
    if install:
        LOCK_FAN.mkdir(parents=True);write(LOCK_FAN/'receipt.json',receipt)
    require_equal(load(LOCK_FAN/'receipt.json'),receipt,'concurrent client derivation')
    print('R3 client',receipt['binary'],flush=True)

def sequence():
    plan=[]
    for leg,cfg in enumerate(ORDER,1):
        start=1024000 if leg<3 else 1024004
        pairs=[(start+j,s) for j in range(4) for s in SEED_ORDER[(start-1024000+j)%len(SEED_ORDER)]]
        if leg%2==0:pairs.reverse()
        for index,(scene,s) in enumerate(pairs):
            for code in ('SC' if index%2==0 else 'CS'):
                method=cfg+code
                plan.append(dict(stage='R3',block=f'b{leg}-{index+1:02d}-s{s}-{scene}',order=len(plan)+1,job=method,
                    kind=method,server=cfg,leg=leg,setup='prepared',clock='wall',start=scene,n=1,seed=s,
                    profiles=[MAIN],arms=['Shield'],lags=[-1],selectors=['Model'],prep_scene=PRIME,prep_count=1,common_warm=2))
    need(len(plan)==len({(t['kind'],t['start'],t['seed']) for t in plan})==96,'clock assignments')
    for letter in NAMES:
        a=[t for t in plan if t['kind']==letter]
        require_equal(Counter(t['order']%2 for t in a),Counter({0:12,1:12}),'balanced client position')
    require_equal(sorted({x['start'] for x in plan}),list(range(1024000,1024008)),'development scenes')
    old=list(records(D/'overview','cohorts'))
    need(not any(int(r['start'])<=z['start']<=int(r['stop']) for r in old for z in plan),'new scene ids')
    return plan

def command(k,port=18471):
    need(k in NAMES,'serial/concurrent')
    return [FAN if k[1]=='C' else PBIN,'-prompt','v9e','-llm',port,'-budget',SETUP/'config.json','-router','Route65']

def times(r):
    a=r['probes']
    return int(max(p['begin_ns'] for p in a)<min(p['end_ns'] for p in a))

class Service(Budget):
    def identity(self,k):
        receipt=load((LOCK_FAN if k[1]=='C' else SETUP)/'receipt.json')
        return dict(backend='hybrid',model_revision=REV,estimator=self.budget['config'],budget_mode='Route65',
                    bridge=receipt['binary'],launcher=normhash(T/'endpoint3.py'),settings=spec(k[0]),fan=(k[1]=='C'))
    def prepare(self,z):
        k=z['kind']
        info=healthy()['data'][0]
        need(Path(info['root']).resolve()==ROOT/'weights/qwen-awq' and info['max_model_len']==1024,'service')
        z.update(self.identity(k),assembly=player_id(z))
        require_equal(z['bridge'],sha(command(k)[0]),'client')
        self.check_plan(z)
    def check_plan(self,z):
        k=z['kind'];p=self.identity(k)
        require_equal({v:z[v] for v in p},p,'timing plan')
        need(z['server']==k[0]==ORDER[z['leg']-1],'server configuration')
    def open(self,out,k):
        return server(out,command(k),18472)
    def __call__(self,x,z,j):
        k=z['kind'];q=x['query'];r=x['reply']
        if k[1]=='S' or r['source']!='Full':
            return super().__call__(x,dict(kind='Route65'),j)
        obs=wireinput(q)
        margin=gap(predict(self.m.student,obs,None))[0]
        need(margin<=self.m.cuts['Route65'] and r['backend']=='hybrid' and not x['error'],'student gate')
        need(len(x['wire'])==len(r['probes'])==len(POSTURES)==5,'all five transmitted')
        vals=[]
        for i,(w,p) in enumerate(zip(x['wire'],r['probes'])):
            check_probe(q,w,i)
            require_equal([m['role'] for m in w['messages']],['system','user'],'message roles')
            need(all(set(m)=={'role','content'} for m in w['messages']),'no extra fields')
            terms={v['token']:v['logprob'] for v in p['scores']}
            require_equal(set(terms),{'Y','N'},'two choices')
            need(len(p['scores'])==2 and p['tag']==POSTURES[i] and p['raw'] in terms,'slot')
            need(terms[p['raw']]>=max(terms.values())-1e-7,'greedy')
            need(abs(terms['Y']-terms['N']-p['value'])<1e-8 and p['ms']>0,'score')
            # Concurrent intervals may overlap. The serial sum check is retained in the AS/BS path.
            need(0<=p['begin_ns']<p['end_ns']<=(r['inference_ms']+.002)*1e6,'clock bounds')
            need(0<p['ms']<=(p['end_ns']-p['begin_ns'])/1e6+.001,'individual clock')
            vals.append(p['value'])
        for name in ('prompt_tokens','completion_tokens'):
            need(all(p[name]>0 for p in r['probes']),'positive usage')
            require_equal(r[name],sum(p[name] for p in r['probes']),'complete charge')
        require_equal(r['original'],POSTURES[int(np.argmax(vals))],'original argmax')
        rank_check(self.m.full,q,vals,r)

def batchcheck(out,tasks,policy,dest):
    dest.mkdir(exist_ok=False,parents=True)
    rows=[]
    for t in tasks:
        batches,_=wall_block(out,t,policy,dest/f"responses-{t['order']}.csv",True)
        rows+=batches
        print('CHECKED',t['order'],t['job'],batches[0]['matches'],'games',flush=True)
    table(dest/'batches.csv',rows)

def run(out):
    policy=Service()
    plan=sequence()
    require_equal(load(FIXTURE/'schedule.json'),plan,'planned experiment')
    require_equal(load(FIXTURE/'derived/summary.json')['passed'],True,'offline integration')
    checks=load(D/'fan_stats/checks.json')
    need(checks['draws']==200 and checks['path_checks']==3,'paired timing coverage')
    if not out.exists():
        fresh(out);write(out/'schedule.json',plan)
    require_equal(load(out/'schedule.json'),plan,'schedule')
    for leg,cfg in enumerate(ORDER,1):
        service=out/f'{leg}{cfg}'
        tasks=[t for t in plan if t['leg']==leg]
        if (service/'done.json').is_file():
            for t in tasks:
                p=out/location(t)
                require_equal(compare(p/'original',p/'replay',FILES),load(p/'replay/identical.json'),'resume')
            continue
        free();service.mkdir(exist_ok=False)
        print('SERVICE',leg,cfg,now(),flush=True)
        with exclusive(service,cfg):
            for i,t in enumerate(tasks):
                p=out/location(t)
                print('START',t['order'],len(plan),location(t),now(),flush=True)
                operate(p,t,policy)
                print('CLOSED',t['order'],len(plan),location(t),now(),flush=True)
                if i==1:batchcheck(out,tasks[:2],policy,service/'first_pair')
        write(service/'done.json',dict(utc=now(),batches=len(tasks)))
        print('RELEASED',leg,cfg,now(),flush=True)
    free()
    print('COMPLETE R3 384 games + 384 replays',now(),flush=True)

if __name__=='__main__':
    a=ArgumentParser();a.add_argument('mode',choices=['build','collect']);a.add_argument('out')
    a.add_argument('--install',action='store_true')
    p=a.parse_args()
    if p.mode=='build':build(fresh(p.out),p.install)
    else:
        need(not p.install,'separate build first')
        run(Path(p.out).resolve())
