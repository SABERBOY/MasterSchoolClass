"""Before N1b, re-query game inputs while changing metadata that policies cannot see."""
from relay import *
from go3 import fixture,assembly
from n_collect import plan
from batch3 import signature,cost
from copy import deepcopy
from n_smoke import DEST as SMOKE

def paired_prompts():
    chosen={}
    for t in plan()[:3]:
        for x in lines(D/'N0'/location(t)/'rpc.jsonl')[2:]:
            k=signature(x['wire'])
            if k not in chosen:chosen[k]=x
    # deterministic, not based on output scores or game outcomes
    selected=[chosen[k] for k in sorted(chosen)[:64]]
    need(len(selected)==64,'prompt pool')
    for i,r in enumerate(selected):
        q=r['query']
        other=dict(q,episode='duplicate-'+str(i+1),request_id=q['request_id']+1000,
              snapshot_tick=(q['snapshot_tick']+55)%450,
              active=POSTURES[(POSTURES.index(q['active'])+1)%5])
        yield r,q,other

def challenge(y,policy,z):
    attempts=[]
    for key in ('value','winner','ranks','tokens','system','user','extra','source','route','probe_order','output'):
        x=deepcopy(y);r=x['reply']
        if key=='value':r['probes'][1]['value']+=.2
        if key=='winner':r['original']=POSTURES[(POSTURES.index(r['original'])+1)%5]
        if key=='ranks':r['ranks'][3]+=.0001
        if key=='tokens':r['prompt_tokens']+=1
        if key=='system':x['wire'][0]['messages'][0]['content']+=' x'
        if key=='user':x['wire'][4]['messages'][1]['content']+=' 0'
        if key=='extra':x['wire'][3]['private']=1
        if key=='source':r['source']='vllm'
        if key=='route':r['backend']='vllm'
        if key=='probe_order':r['probes'].reverse()
        if key=='output':r['tag']=POSTURES[(POSTURES.index(r['tag'])+1)%5]
        try:policy(x,z,2)
        except ValueError:attempts.append(key);continue
        raise ValueError('corrupted '+key)
    return attempts

def inspect(policy,k,out,testset):
    z=load(out/'plan.json');policy.check_plan(z)
    require_equal(z['kind'],k,'route')
    w=TraceWire(out,z,policy)
    require_equal(len(w.rows),len(testset)*2,'challenge count')
    changed=maxdiff=0;mix=Counter()
    for i,(origin,q,q2) in enumerate(testset):
        rows=[]
        for j,t in enumerate([q,q2]):
            key=t['episode'],t['request_id']
            require_equal(w.order[i*2+j],key,'RPC order')
            x=w.rows[key];r=x['reply'];require_equal(x['query'],t,'queries')
            rows.append(r);a,b,n,ms=cost(x)
            mix.update(input=a,output=b,invocations=n,requests=1)
            if k=='State':continue
            require_equal(x['wire'],origin['wire'],'real prompt identity')
            old=origin['reply']
            require_equal([r['original'],a,b],[old['tag'],old['prompt_tokens'],old['completion_tokens']],'raw record')
            maxdiff=max(maxdiff,max(abs(u['value']-v['value']) for u,v in zip(r['probes'],old['probes'])))
        for f in ['ranks','tag','original']:
            require_equal(rows[0][f],rows[1][f],'metadata influenced output')
        changed+=rows[0]['tag']!=rows[0]['original']
    need(maxdiff<=1e-8,'score stability')
    attempt=challenge(next(iter(w.rows.values())),policy,z) if k!='State' else []
    return dict(kind=k,observations=len(testset),duplicate_agreement=len(testset),input_changes=changed,
                max_difference=maxdiff if k!='State' else None,**mix,warm=dict(w.warm),detected=attempt)

def run(out,src,live):
    if live:
        require_equal(load(src/'receipt.json')['binary'],load(SMOKE/'receipt.json')['binary'],'binary changed')
        write(out/'receipt.json',load(src/'receipt.json'));src=out
    else:
        test,n=fixture(out)
        r=load(src/'receipt.json')
        require_equal((n,normhash(test)),(r['inputs'],r['tests']),'final models')
        p=out/'src';assembly(p)
        require_equal({k:normhash(p/k) for k in r['changes']},r['changes'],'sidecar source')
    policy=Policy(receipt=load(src/'receipt.json'))
    testset=list(paired_prompts())
    info=[]
    for k in KINDS:
        folder=src/k
        if live:
            folder.mkdir(parents=True,exist_ok=False)
            z=dict(kind=k)
            policy.prepare(z);write(folder/'plan.json',z)
            with policy.open(folder,k) as call:
                for j in range(2):call(query(j),timeout=60)
                for _,q,q2 in testset:
                    for t in (q,q2):call(t,timeout=60)
        info.append(inspect(policy,k,folder,testset))
        print('examined',info[-1],flush=True)
    write(out/'checks.json',info)
    if not live:require_equal(info,load(src/'checks.json'),'archive')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--build',type=Path)
    p.add_argument('--keep',action='store_true');a=p.parse_args();out=fresh(a.out)
    run(out,a.build or D/'rank',bool(a.build))
    if a.keep:
        need(a.build is not None,'new acquisition')
        savearchive(out,D/'rank')
