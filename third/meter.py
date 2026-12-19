"""P0. Reconcile the live dev cost and repeat a stratified panel of real game requests."""
from relay import *
from batch3 import cost,signature
from online_audit import pct
DEST=D/'P0'
N1=D/'N1b'

def panel(out):
    require_equal(n1plan(),load(N1/'schedule.json'),'N1b design')
    src=N1/'derived';w=Policy()
    history={(r['episode'],int(r['id'])):r for r in records(src,'events') if r['label']=='Fusion'}
    matches={r['episode']:r for r in records(src,'games') if r['label']=='Fusion'}
    need(len(matches)==864,'complete reference')
    rows=[];parts=defaultdict(list);seen=set();within=set();warm=Counter()
    for t in n1plan():
        if t['kind']!='Fusion':continue
        path=N1/location(t)
        z=load(path/'plan.json');w.check_plan(z)
        rpc=TraceWire(path,z,w);warm.update(rpc.warm)
        for k,x in rpc.rows.items():
            e=history.pop(k);q=x['query'];u=matches[k[0]];sig=signature(x['wire'])
            a,b,n,ms=cost(x)
            require_equal((sig,a+b,n,ms),(e['prompt_key'],int(e['tokens']),5,float(e['ms'])),'cost trace')
            require_equal(q['snapshot_tick'],int(e['snap']),'same clock')
            split=tuple(e[f] for f in ('seed','opponent','lag'))
            parts[split].append((keyhash(*k),sig,x))
            repeat=(k[0],sig)
            rows.append(dict(**{f:e[f] for f in ('episode','id','scene','seed','opponent','lag','resolution','executed','admission','snap')},
                       prompt=sig,repeat=int(repeat in within),cross=int(sig in seen),input=a,output=b,tokens=a+b,invocations=n,ms=ms,
                       remaining_ticks=int(u['ticks'])-int(e['snap'])))
            within.add(repeat);seen.add(sig)
    need(not history and len(parts)==36,'strata exhausted')
    for (ep,),rs in grouped(rows,['episode']).items():
        g=matches[ep]
        require_equal([sum(r[f] for r in rs) for f in ['input','output','tokens','invocations']],
                      [int(g[f]) for f in ['input_tokens','output_tokens','tokens','invocations']],'per-game usage')
        need(abs(sum(r['ms'] for r in rs)-float(g['rpc_ms']))<1e-7,'time')
    table(out/'calls.csv',rows)
    def totals(rs):
        return dict(requests=len(rs),**{f:sum(r[f] for r in rs) for f in ['input','output','tokens','invocations','ms','repeat','cross']},
                 **{f'p{p}':pct([r['ms'] for r in rs],p/100) for p in (50,95,99)})
    aggregate(out,'spent',rows,totals,{'':'resolution','_lag':'lag resolution','_admission':'admission'})
    full=totals(rows)
    info=dict(**full,games=len(matches),simulation_s=sum(int(g['ticks']) for g in matches.values())/10,
         unique_prompts=len(seen),warm=dict(warm),within_tokens=sum(r['repeat']*r['tokens'] for r in rows),
         ended_tokens=sum(r['tokens'] for r in rows if r['resolution']=='ended'),
         unused_tokens=sum(r['tokens'] for r in rows if r['executed']=='0'),
         rejected_tokens=sum(r['tokens'] for r in rows if r['resolution']=='rejected'))
    write(out/'reference.json',info)
    print('reference',info,flush=True)
    # Order determined by immutable call identity. No score, timing or outcome used.
    test=[(group,x) for group in sorted(parts) for _,_,x in sorted(parts[group],key=lambda r:r[0])[:4]]
    need(len(test)==144,'calibration sample')
    return test

def acquire(path,k,policy,items):
    path.mkdir(parents=True,exist_ok=False)
    z=dict(kind=k,started=now(),gpu=gpu());policy.prepare(z)
    write(path/'plan.json',z)
    with policy.open(path,k) as call:
        for i in range(2):call(query(i),timeout=65)
        for i,x in enumerate(items):
            r=call(x,timeout=65)
            need(r['backend']==z['backend'] and r['tag'] in POSTURES,'live mode')
    write(path/'end.json',dict(finished=now(),gpu=gpu()))

def probe_answers(r):
    return [{k:v for k,v in p.items() if k!='ms'} for p in r['probes']]

def run(out,keep=False,resume=False):
    data=out/'derived';test=panel(data)
    base=out if keep else DEST
    policy=Policy();path=base/'rerun'
    if keep and not resume:acquire(path,'Fusion',policy,[x['query'] for _,x in test])
    z=load(path/'plan.json');policy.check_plan(z)
    wires=TraceWire(path,z,policy);need(len(wires.rows)==len(test),'sampling')
    rows=[]
    for (s,x),y in zip(test,wires.rows.values()):
        require_equal((x['query'],x['wire']),(y['query'],y['wire']),'frozen questions')
        require_equal(probe_answers(x['reply']),probe_answers(y['reply']),'votes excluding elapsed time')
        for f in ('tag','original','ranks','prompt_tokens','completion_tokens'):
            require_equal(x['reply'][f],y['reply'][f],f)
        a,b,n,ms=cost(y);old=cost(x)[-1]
        rows.append(dict(seed=s[0],opponent=s[1],lag=s[2],episode=x['query']['episode'],id=x['query']['request_id'],
                         calls=n,tokens=a+b,old_ms=old,current_ms=ms,difference=ms-old))
    table(data/'repeat.csv',rows)
    summary=dict(n=len(rows),calls=sum(r['calls'] for r in rows),tokens=sum(r['tokens'] for r in rows),
                  warm=dict(wires.warm),started=z['started'],finished=load(path/'end.json')['finished'],
                  **{f:dict(mean=mean(r[f] for r in rows),p50=pct([r[f] for r in rows],.50),p95=pct([r[f] for r in rows],.95))
                  for f in ('old_ms','current_ms','difference')})
    write(data/'live.json',summary)
    print('live',summary,flush=True)
    if keep:savearchive(out,DEST)
    else:equivalent(data,DEST/'derived')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--resume',action='store_true')
    a=p.parse_args()
    if a.resume:
        need(a.keep and a.out.resolve().is_relative_to(ROOT/'runs') and
             (a.out/'rerun/end.json').is_file() and not DEST.exists(),'completed calibration required')
    run(a.out.resolve() if a.resume else fresh(a.out),a.keep,a.resume)
