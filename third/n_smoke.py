"""Route controls on four fit scenes. Tiny heads are integration fixtures only."""
from relay import *
from batch3 import store_batch
from copy import deepcopy
from go3 import assembly
from fit import Sample
from n_collect import plan

DEST=D/'n_smoke'
def matrix0():
    return matrix('N0test',1020000,4,['State','script'])[:2]
def instantiate(folder,exe):
    return Policy(folder,exe,load(folder/'receipt.json'),port=18473)
def deploy(folder,src,exe):
    tests=load(src/'tests.json')
    need(len(tests)==9 and sum(len(t['cases']) for t in tests)==2295,'smoke fixtures')
    state=next(t['model'] for t in tests if t['model']['kind']=='State' and t['model']['method']=='boost')
    write(folder/'State.json',state)
    write(folder/'frozen.json',dict(selected={'State':dict(digest=normhash(folder/'State.json'))}))
    write(folder/'receipt.json',load(src/'receipt.json'))
    model=instantiate(folder,exe)
    for t in matrix0():dispatch(folder/location(t),t,model)

def reject(x,z,policy):
    changes=[('source','Fusion'),('original','false'),('backend','vllm'),('prompt_tokens',1),
       ('completion_tokens',1),('ranks',[0]*5),('tag','other')]
    cases=[]
    for field,value in changes+[('wire',[]),('estimator','bad'),('bridge','bad'),('model_revision',REV)]:
        y=deepcopy(x);plan=dict(z)
        if field=='wire':y[field]=value
        elif field in ('estimator','bridge','model_revision'):plan[field]=value
        else:y['reply'][field]=value
        try:policy.check_plan(plan);policy(y,plan,2)
        except ValueError as e:cases.append(dict(field=field,caught=str(e)));continue
        raise ValueError('accepted corruption '+field)
    return cases

def check(folder,src,out,live=False):
    model=instantiate(folder,None);rows=[]
    for t in matrix0():
        path=folder/location(t)
        g,e,_,_,r=read_batch(path,t,live,model)
        need(r['invocations']==r['warm_invocations']==r['tokens']==r['warm_tokens']==0,'no inference')
        rows.append(r)
        if t['kind']=='State':
            x=lines(path/'rpc.jsonl')[2]
            table(out/'mutations.csv',reject(x,load(path/'plan.json'),model))
        print('smoke',t['kind'],r['games'],r['issued'],r['tokens'],flush=True)
    table(out/'usage.csv',rows)

def regenerate(src,out):
    from go3 import fixture
    # Use the first fit block, including only its matched observations.
    t=plan()[0]
    table(out/'potential.csv',[r for r in records(src,'potential') if r['block']==t['block']])
    f,count=fixture(out,out)
    r=load(DEST/'receipt.json')
    require_equal((normhash(f),count),(r['tests'],r['inputs']),'nine test models')
    p=out/'src';assembly(p)
    require_equal({k:normhash(p/k) for k in r['changes']},r['changes'],'tested source')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--tiny',type=Path)
    p.add_argument('--exe',type=Path,default=ROOT/'build/rank-test/First.exe')
    p.add_argument('--keep',action='store_true');a=p.parse_args()
    out=fresh(a.out)
    if a.tiny:
        deploy(out,a.tiny,a.exe);check(out,None,out,True)
        if a.keep:
            archive(out,DEST)
            for t in matrix0():store_batch(out/location(t),DEST/location(t))
    else:
        check(DEST,None,out)
        for f in ['usage.csv','mutations.csv']:require_equal(normhash(out/f),normhash(DEST/f),f)
        regenerate(D/'N0/derived',out)
        print('N SMOKE VERIFIED')
