"""FGL: CPU-offload endpoint diagnostic, never mixed into the default deployment series."""
from bounded import *
from endpoint3 import exclusive,spec,PORT
from budget import PBIN
from g_wall import gpu_samples
from relay import REV
from statistics import median

TARGET=D/'FGL'
def order(i):return ('Full','Guard') if i%2==0 else ('Guard','Full')

def requests(d,anchors0,p):
    for a in order(0):(d/a).mkdir()
    with server(d/'Full',p.arguments('Route65'),18472) as full, server(d/'Guard',arguments('Route65',PORT),18473) as guard:
        elapsed=[]
        with (d/'client.jsonl').open('x',encoding='utf8',newline='\n') as f:
            for i,(q,ref,w) in enumerate([anchors0[0]]+anchors0):
                for k in order(max(0,i-1)):
                    t=now();st=time.perf_counter_ns()
                    r=(full if k=='Full' else guard)(q,timeout=65)
                    ms=(time.perf_counter_ns()-st)/1e6
                    need(r['source'] in ('Full','DeadlineStudent','UnavailableStudent'),'positive paid sample')
                    wait=1 if r['source']!='Full' else 0
                    f.write(json.dumps(dict(index=i,arm=k,utc=t,client_ms=ms,wait=wait,tag=r['tag'],source=r['source']))+'\n')
                    f.flush()
                    if k=='Full' and i:elapsed.append(ms)
                    if wait:time.sleep(wait)
                if i%8==0:
                    print('CLOSED',i,64,now(),median(elapsed) if elapsed else 'warm',flush=True)
                    if i==8 and median(elapsed)>5000:break
    write(d/'done.json',dict(utc=now(),n=len(elapsed)))

def launch_session(d,p,anchors0):
    before=gpu()
    free=int(before.splitlines()[-1].split(',')[-2].strip().split()[0])
    need(3584<=free<6656,'offload series only for insufficient dedicated memory')
    write(d/'runtime.json',dict(created=now(),free_mib=free,before=before,teacher=sha(PBIN),guard=sha(GUARD),rev=REV))
    try:
        with exclusive(d,'A',low_memory_probe=True):
            with graphics(d/'active-gpu.csv'):requests(d,anchors0,p)
    except Exception as e:
        write(d/'stopped_early.json',dict(error=type(e).__name__,detail=str(e)[:400],utc=now()))
        raise

def audit(d,out,p,anchors0):
    args=spec('A')
    args[args.index('--cpu-offload-gb')+1]='4'
    spec0=load(d/'server.json')
    require_equal(args,spec0['cmd'],'offloaded endpoint')
    z=load(d/'runtime.json')
    require_equal((z['teacher'],z['guard'],z['rev']),(p.budget['binary'],load(LOCK/'receipt.json')['binary'],REV),'fixed sidecars')
    n=load(d/'done.json')['n']
    need(spec0['utc']<load(d/'ready.json')['utc']<load(d/'done.json')['utc']<load(d/'stopped.json')['utc'],'ordering')
    rows=[];log=lines(d/'client.jsonl');branches={k:lines(d/k/'rpc.jsonl') for k in order(0)}
    need(n in (8,64) and len(log)==2*(n+1) and all(len(v)==n+1 for v in branches.values()),'balanced')
    run=[anchors0[0]]+anchors0[:n]
    for i,(q,b,w) in enumerate(run):
        pair=log[2*i:2*i+2]
        require_equal(tuple(r['arm'] for r in pair),order(max(0,i-1)),'counterbalance')
        teacher=branches['Full'][i]['reply']
        for position,c in enumerate(pair):
            k=c['arm'];x=branches[k][i];r=x['reply']
            require_equal((c['index'],c['tag'],c['source'],c['wait']),(i,r['tag'],r['source'],int(r['source']!='Full')),'client')
            need(c['client_ms']>0 and r['backend']=='hybrid' and not x['error'],'successful RPC')
            require_equal(x['query'],q,'anchor')
            m=bill(x);tx=len(x['wire'])
            require_equal(x['wire'],w[:tx],'identical prompts')
            if r['source']=='Full':
                p(x,dict(kind='Route65'),i)
                require_equal((m,tx),(5,5),'complete')
            else:
                need(k=='Guard' and r['source'] in ('DeadlineStudent','UnavailableStudent') and m+1==tx<=5,'nonblocking')
                local_answer(p.m,x)
                if r['source']=='DeadlineStudent':need(r['inference_ms']>=330,'deadline')
            diffs=[];different=0
            for j,z0 in enumerate(r.get('probes',[])):
                a=b['probes'][j];diffs.append(abs(a['value']-z0['value']))
                different+=int(a['raw']!=z0['raw'])
                for field in ('prompt_tokens','completion_tokens'):require_equal(a[field],z0[field],'usage')
            rows.append(dict(index=i,arm=k,position=position,warm=int(i==0),episode=q['episode'],id=q['request_id'],
                source=r['source'],history=b['tag'],full=teacher['tag'],actual=r['tag'],agrees_history=int(r['tag']==b['tag']),
                agrees_full=int(r['tag']==teacher['tag']),attempts=tx,confirmed=m,unknown=tx-m,known_tokens=sum(cost(x)[:2]),
                max_change=max(diffs,default=None),different_answers=different,client_ms=c['client_ms'],sidecar_ms=r['inference_ms']))
    checkpoint=median(r['client_ms'] for r in rows if 1<=r['index']<=8 and r['arm']=='Full')
    require_equal(checkpoint>5000,n==8,'resource stop')
    table(out/'transactions.csv',rows)
    def summarize1(v):
        c=[r['client_ms'] for r in v];s=[r['sidecar_ms'] for r in v]
        counts=Counter(r['source'] for r in v)
        return dict(n=len(v),**{k:sum(r[k] for r in v) for k in ('attempts','confirmed','unknown','known_tokens','agrees_history','agrees_full','different_answers')},
            complete=counts['Full'],deadline=counts['DeadlineStudent'],unavailable=counts['UnavailableStudent'],
            max_change=max((r['max_change'] for r in v if r['max_change'] is not None),default=None),
            client50=pct(c,.5),client95=pct(c,.95),client_max=max(c),over_500=sum(x>500 for x in c),
            sidecar50=pct(s,.5),sidecar95=pct(s,.95),sidecar_max=max(s))
    main=summarize([r for r in rows if not r['warm']],['arm'],summarize1)
    warm=summarize([r for r in rows if r['warm']],['arm'],summarize1)
    table(out/'groups.csv',main);table(out/'warm.csv',warm)
    samples=gpu_samples(d,'active')
    receipt=dict(n=n,preview_ms=checkpoint,offload_gib=4,samples=len(samples),gpu50=median(x[0] for x in samples),
                 peak_mib=max(x[1] for x in samples),matched=True,main=main,warm=warm)
    write(out/'receipt.json',receipt)
    print('COMPLETE',main,checkpoint,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','report']);p.add_argument('out')
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();folder=fresh(a.out);backend=Budget();base=anchors(backend.m)
    if a.action=='collect':
        launch_session(folder,backend,base)
    else:
        audit(a.source or TARGET,folder,backend,base)
        if a.keep:
            need(a.source is not None,'live only');savearchive(a.source,TARGET);savearchive(folder,TARGET/'derived')
        equivalent(folder,TARGET/'derived')
