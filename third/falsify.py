"""Test independent rejection of corrupt metadata on private fixtures. Never edit the corpus."""
from lab3 import *
from preflight import verify,M1A_GATES,M1A_SCRIPTS
from batch3 import check_one,check_probe
from effects import exact_rank,exact_binary,paired_block
from copy import deepcopy

EP='s17_1010001_0_thin_Cycle_Shield_15'
def audit(folder):
    verify(folder,17,1010000,4,profiles=MAPS,selectors=M1A_SCRIPTS,arms=M1A_GATES,shared=True)

def observe(rows,layer,name,test):
    try:test()
    except ValueError as err:
        rows.append(dict(layer=layer,field=name,rejected=1,message=str(err)[:270]))
    else:rows.append(dict(layer=layer,field=name,rejected=0,message='no exception'))

def shadow(folder,rows):
    source=D/'M1a/s17/original'
    p=folder/'intentionally-invalid'
    p.mkdir(exist_ok=False)
    for f in source.iterdir():shutil.copyfile(f,p/f.name)
    audit(p)
    for name,key,target,field,change in [
       ('calls','id','7','activation',lambda r:'135'),
       ('calls','id','8','admission',lambda r:'drift'),
       ('calls','id','7','opportunity',lambda r:'135'),
       ('calls','id','7','withdrawn',lambda r:'150'),
       ('steps','tick','145','source',lambda r:'fallback'),
       ('steps','tick','145','micro',lambda r:'0'),
       ('steps','tick','145','owner',lambda r:'6'),
       ('steps','tick','145','tag',lambda r:'Surround'),
       ('calls','id','8','snap',lambda r:'135'),
       ('games','episode',EP,'result',lambda r:'0' if r['result']!='0' else '1')]:
        def items():
            count=0
            for r in records(source,name):
                if r['episode']==EP and r[key]==target:
                    count+=1;v=change(r);need(v!=r[field],'mutation no-op')
                    r[field]=v
                yield r
            require_equal(count,1,'test anchor')
        file=p/(name+'.csv')
        table(file,items())
        observe(rows,name,field,lambda:audit(p))
        # Restore exactly the single private fixture field before the next mutation.
        if (source/file.name).exists():shutil.copyfile(source/file.name,file)
        else:file.unlink()
    audit(p)
    equivalent(p,source)

def rpc(rows):
    with raw(E/'K/set01-s17-2070000/thin/rpc.jsonl') as f:
        for _ in range(3):valid=json.loads(next(f))
    def test(x):
        check_one(x,'v9e')
        for j,w in enumerate(x['wire']):check_probe(x['query'],w,j)
    test(valid)
    for k in ('route','tokens','probe','observation','system','temperature'):
        x=deepcopy(valid);r=x['reply'];w=x['wire'][0]
        if k=='route':r['request_id']+=1
        if k=='tokens':r['prompt_tokens']+=1
        if k=='probe':r['probes'][0]['value']+=1
        if k=='observation':w['messages'][1]['content']=w['messages'][1]['content'].replace('even contest','Blue has a big lead')
        if k=='system':w['messages'][0]['content']=x['wire'][1]['messages'][0]['content']
        if k=='temperature':w['temperature']=.2
        need(x!=valid,'changed RPC fixture')
        observe(rows,'inference',k,lambda:test(x))
    test(valid)

def arithmetic():
    tests=0
    for n in range(11):
        for k in range(n+1):
            p=sum(abs(sum(bits)*2-n)>=abs(k*2-n) for bits in itertools.product((0,1),repeat=n))/(2**n)
            require_equal(p,exact_binary(k,n-k),'McNemar')
            tests+=1
    rank_trials=0
    for src in itertools.combinations_with_replacement((-2,-1,0,1,2),6):
        ds=[x for x in src if x]
        ranks=[sum(abs(y)<abs(x) for y in ds)+(1+sum(abs(y)==abs(x) for y in ds))/2 for x in ds]
        value=abs(sum(np.sign(x)*r for x,r in zip(ds,ranks)))
        p=sum(abs(sum(x*y for x,y in zip(bits,ranks)))>=value for bits in itertools.product((-1,1),repeat=len(ds)))/(2**len(ds))
        require_equal((len(ds),p),exact_rank(src),'signed rank')
        rank_trials+=1
    pairs=[]
    for i in range(4):
        for k in (1,2):
            x=dict(result=1,digest='ok',scene=i,eligible=(i+2)*k,proposal_steps=i+k)
            pairs.append((x,dict(x,eligible=(i+3)*3,proposal_steps=i+2)))
    est=paired_block(pairs,('coverage',))
    values=[]
    for draw in np.random.default_rng(93757).integers(0,4,(10000,4)):
        rs=[pairs[2*i+k] for i in draw for k in (0,1)]
        ratios=[sum(p[j]['proposal_steps'] for p in rs)/sum(p[j]['eligible'] for p in rs) for j in (0,1)]
        values.append(ratios[0]-ratios[1])
    need(np.allclose(np.quantile(values,[.025,.975]),[est['coverage_lo'],est['coverage_hi']],atol=1e-14,rtol=0),'bootstrap')
    return dict(binary=tests,ranks=rank_trials,ratio_draws=len(values))

def run(out):
    dst=out/'derived'
    rows=[];rpc(rows);shadow(out,rows)
    table(dst/'mutations.csv',rows)
    score=dict(changes=len(rows),detected=sum(r['rejected'] for r in rows),**arithmetic())
    write(dst/'summary.json',score);print(score,flush=True)
    need(score['changes']==score['detected']==16,'undetected')
    return dst

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();dst=run(fresh(a.out))
    if a.keep:archive(dst,D/'M1a-check')
    elif (D/'M1a-check').exists():equivalent(dst,D/'M1a-check')
