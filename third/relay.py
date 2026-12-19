"""Separate, authenticated modes for the decision player. Replay consumes no model."""
from trial import *
from n_collect import fixed_gate
from decision_build import DECISION
from go3 import BRANK
from fit import LOCK,KINDS,model_data
from ranker import inference,prior,wireinput
from batch3 import check_one,check_probe,TraceWire,read_batch
from contextlib import contextmanager
import grpc

BASELINE=('v3','v9e')
REV='b25037543e9394b818fdfca67ab2a00ecc7dd641'

def player(z):
    if z.get('stage')=='NX':
        from transfer import TRANSFER
        return TRANSFER
    return DECISION

def player_id(z=None):
    exe=player(z or {})
    a=load(D/('routing/checks.json' if exe==DECISION else 'transfer_build/checks.json'))
    require_equal(a['assembly'],sha(exe.parent/(exe.stem+'_Data/Managed/Assembly-CSharp.dll')),'decision player')
    need(a['games']==(13536 if exe==DECISION else 13920),'parity required')
    return a['assembly']

@contextmanager
def server(out,cmd,port):
    import socket
    with socket.socket() as sk:sk.bind(('127.0.0.1',port))
    argv=[str(x) for x in cmd]+['-port',str(port),'-audit',str(out/'rpc.jsonl')]
    with (out/'bridge.txt').open('x',encoding='utf8') as f:
        proc=subprocess.Popen(argv,stdout=f,stderr=f,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with grpc.insecure_channel(f'127.0.0.1:{port}') as ch:
                grpc.channel_ready_future(ch).result(timeout=15)
                need(proc.poll() is None,'bridge terminated')
                yield ch.unary_unary('/lab.Selector/Select',request_serializer=lambda q:json.dumps(q).encode(),
                                     response_deserializer=json.loads)
        finally:
            if proc.poll() is None:proc.terminate()
            proc.wait(15)

def raw_check(x,original):
    # Check the five uncalibrated votes against the stored ORIGINAL winner.
    # The observed backend, source, calibrated ranking and final label are checked separately.
    r=x['reply'];q=x['query']
    v=dict(x,reply=dict(r,tag=original,backend='vllm'))
    check_one(v,'v9e')
    for j,b in enumerate(x['wire']):check_probe(q,b,j)
    return [p['value'] for p in r['probes']]

def no_generation(x):
    r=x['reply']
    need(x['wire'] is None and 'probes' not in r and 'raw' not in r and 'scores' not in r,'unexpected prompt')
    need(r['prompt_tokens']==r['completion_tokens']==0,'local usage')

def rank_check(m,q,scores,r):
    label,values=inference(m,q,scores)
    need(len(r['ranks'])==5 and all(abs(a-b)<=1e-9 for a,b in zip(values,r['ranks'])),'recompute values')
    require_equal(label,r['tag'],'recompute label')

class Policy:
    modes={'script':'script','v3':'vllm','v9e':'vllm','State':'local','Score':'calibrated','Fusion':'calibrated'}
    def __init__(self,directory=LOCK,binary=BRANK,receipt=None,port=18472):
        self.directory=directory;self.binary=binary;self.port=port
        self.receipt=receipt if receipt is not None else load(D/'rank/receipt.json')
        self.models={}
    def frozen(self,k):
        if k not in self.models:
            m=model_data(self.directory,k);require_equal(m['kind'],k,'estimator kind')
            self.models[k]=m
        return self.models[k]
    def path(self,k):return self.directory/(k+'.json')
    def properties(self,k):
        b=self.modes[k]
        return dict(backend=b,model_revision=REV if b in ('vllm','calibrated','hybrid') else None,
                   estimator=normhash(self.path(k)) if k in KINDS else None)
    def check_plan(self,z):
        k=z['kind'];props=self.properties(k)
        require_equal({f:z[f] for f in props},props,'method, backend or lock')
        require_equal(z['launcher'],normhash(T/'serve.py'),'service arguments')
        if k in BASELINE:check_bridge(z['bridge'])
        elif k=='script':need(z['bridge'] is None,'script in engine')
        else:
            require_equal(z['bridge'],self.receipt['binary'],'sidecar')
            self.frozen(k)
    def arguments(self,k):
        if k in BASELINE:return [BRIDGE,'-prompt',k]
        return [self.binary,'-prompt','v9e','-decision',self.path(k)]
    def prepare(self,z):
        k=z['kind'];props=self.properties(k)
        z.update(props,launcher=normhash(T/'serve.py'),assembly=player_id(z))
        if k!='script':z['bridge']=sha(self.arguments(k)[0])
        self.check_plan(z)
        if z['model_revision'] is not None:
            info=healthy()['data'][0]
            need(Path(info['root']).resolve()==ROOT/'weights/qwen-awq' and info['max_model_len']==1024,'model')
    def open(self,out,k):
        return nullcontext() if k=='script' else server(out,self.arguments(k),self.port)
    def __call__(self,x,z,j):
        k=z['kind'];q=x['query'];r=x['reply'];b=self.modes[k]
        need(k in KINDS and r['source']==k and r['backend']==b and not x['error'],'rank route')
        if b=='local':
            no_generation(x)
            require_equal(r['original'],POSTURES[int(prior(wireinput(q),None,'State').argmax())],'visible rule')
            scores=None
        else:scores=raw_check(x,r['original'])
        rank_check(self.frozen(k),q,scores,r)

def replay(src,dest,policy,override=None):
    z=load(src/'plan.json');kw={}
    policy.check_plan(z)
    w=TraceWire(src,z,policy)
    if z['kind']!='script':
        rows=[]
        for ep,i in w.order:
            x=w.rows[ep,i]
            rows.append(dict(episode=ep,id=i,tick=x['query']['snapshot_tick'],tag=x['reply']['tag']))
        f=dest.with_name(dest.name+'-responses.csv')
        table(f,rows);kw['replies']=f.resolve()
    play(dest,'run',z['start'],z['n'],z['seed'],binary=override or player(z),wire='shared',**settings(z),**kw)
    write(dest/'identical.json',compare(src/'original',dest,FILES))

def dispatch(path,t,policy):
    path.mkdir(parents=True,exist_ok=False)
    k=t['kind'];live=k!='script'
    z=stamps(path,k,t['start'],t['n'],t['seed'],t['profiles'],t['arms'],t['lags'],t['selectors'])
    z.update(t);policy.prepare(z)
    write(path/'plan.json',z)
    with policy.open(path,k) as call:
        kw={}
        if live:
            for i in range(2):
                r=call(query(i),timeout=65)
                need(r['backend']==z['backend'] and r['tag'] in POSTURES,'warm-up')
            kw.update(port=policy.port,backend=z['backend'])
        play(path/'original','run',t['start'],t['n'],t['seed'],binary=player(z),wire='shared',timing='yes',**settings(z),**kw)
    replay(path,path/'replay',policy)
    for name in ('original','replay'):
        require_equal(player_meta(path/name,'run',t['seed'],t['start'],t['n'])['assembly'],z['assembly'],'decision assembly')
    require_equal(len(list(records(path/'original','games'))),size_k(t),'games')
    write(path/'done.json',dict(utc_end=now(),gpu=gpu(),n=size_k(t)))

def matrix(stage,start,n,kinds,profiles=(MAIN,)):
    jobs=[]
    for j,base in blocks(start,n):
        # Rotate methods, with adjacent rounds in reverse order, then rotate lag order.
        order=circle(list(kinds),j)
        if (j//len(kinds))%2:order.reverse()
        for k in order:
            jobs.append(dict(**base,stage=stage,job=k,kind=k,profiles=list(profiles),
                    selectors=['Rule','Push'] if k=='script' else ['Model'],lags=circle(list(LAGS),j),arms=[fixed_gate()]))
    return jobs

def n1plan():
    jobs=matrix('N1b',1020200,24,['v9e','Score','State','Fusion','v3','script'])
    need(len(jobs)==108 and sum(map(size_k,jobs))==6048,'N1b design')
    return jobs
if __name__=='__main__':
    collect(Path(sys.argv[1]),n1plan(),Policy(),dispatch)
