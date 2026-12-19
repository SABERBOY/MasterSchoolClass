"""PW1. Keep the first failed attempt distinct from the 96 paired, verified batches."""
from liveclock import *

def evidence(src,out):
    p=src/'try01';a=p/'original';event=load(p/'incident.json')
    plan=load(p/'plan.json')
    order=protocol('PW1',selector('PW1'))[94]
    require_equal({f:plan[f] for f in order},order,'scheduled game')
    require_equal((event['order'],event['complete_orders'],event['tail']),(95,94,'Fusion'),'interrupted')
    need('DeadlineExceeded' in event['error'] and not (a/'complete.txt').is_file(),'RPC failure')
    rows=lines(p/'rpc.jsonl')
    require_equal([x['query']['episode'] for x in rows[:3]],['hardware','hardware','boot_17'],'warm')
    need(not any(x['error'] for x in rows[:-1]) and 'context canceled' in rows[-1]['error'],'last packet')
    game=list(records(a,'games'));calls=list(records(a,'calls'))
    delivered=list(records(a,'delivery'));actions=list(records(a,'decision'))
    samples=list(records(a,'cpu'));frames=list(records(a,'frames'));steps=list(records(a,'steps'))
    require_equal([len(z) for z in [game,calls,delivered,actions,samples,frames,steps]],[2,14,15,107,107,3210,107],'censored prefix')
    def key(x):return (x['episode'],int(x['id']))
    awaiting=[(x['episode'],int(x['submitted'])) for x in actions if int(x['submitted'])>0]
    require_equal(awaiting,[(x['query']['episode'],x['query']['request_id']) for x in rows[3:]],'all issued')
    require_equal([key(x) for x in delivered],awaiting[:-1],'all returned')
    require_equal([key(x) for x in calls],awaiting[:-2],'closed games')
    require_equal([int(x['issued']) for x in game],[7,7],'counts')
    require_equal([x['episode'] for x in game],list(dict.fromkeys(ep for ep,_ in awaiting))[:2],'finished')
    for c,d in zip(calls,delivered):
        require_equal(c['receive'],d['receive'],'delivery tick')
    led=[]
    for i,x in enumerate(rows):
        q=x['query'];r=x['reply'];ps=r['probes']
        require_equal(len(x['wire']),5,'questions')
        known=[p for p in ps if p['raw'] in ('Y','N')]
        n=len(known)
        require_equal(n,5-int(bool(x['error'])),'charged responses')
        for z in ('prompt_tokens','completion_tokens'):
            require_equal(r[z],sum(p[z] for p in known),'recorded usage')
        led.append(dict(episode=q['episode'],id=q['request_id'],snap=q['snapshot_tick'],warm=int(i<3),rpc_error=int(bool(x['error'])),
           responses=n,incomplete=5-n,confirmed_tokens=r['prompt_tokens']+r['completion_tokens'],
           rpc_ms=r['inference_ms'],latency_ms=(float(delivered[i-3]['ready_ms'])-float(delivered[i-3]['issued_ms'])) if 3<=i<len(rows)-1 else None))
    table(out/'cost.csv',led)
    table(out/'episodes.csv',[dict(episode=ep,complete=int(ix<2),issued=sum(1 for k in awaiting if k[0]==ep),
              steps=sum(v['episode']==ep for v in steps),frames=sum(v['episode']==ep for v in frames),
              returned=sum(v['episode']==ep for v in delivered)) for ix,ep in enumerate(dict.fromkeys(x[0] for x in awaiting))])
    panel=np.asarray([list(map(float,v[1:])) for v in csv.reader((p/'original-gpu.csv').read_text(encoding='utf8').splitlines())])
    require_equal(len(panel[0]),4,'GPU sensors')
    ms=[float(x['ai_ms']) for x in samples]
    summary=dict(warm=3,warm_generations=sum(g['responses'] for g in led[:3]),warm_tokens=sum(g['confirmed_tokens'] for g in led[:3]),
      issued=len(awaiting),returned=len(delivered),rpc_failures=1,final_rpc_ms=led[-1]['rpc_ms'],
      max_returned_ms=max(g['latency_ms'] for g in led[3:-1]),steps=len(actions),frames=len(frames),ai99=pct(ms,.99),max_ai=max(ms),
      peak_memory=int(panel[:,1].max()),gpu50=float(np.median(panel[:,0])),completed_games=len(game),started=len(set(x[0] for x in awaiting)),
      scheduled=4,confirmed_generations=sum(g['responses'] for g in led[3:]),confirmed_tokens=sum(g['confirmed_tokens'] for g in led[3:]),
      generation_unknown=sum(g['incomplete'] for g in led[3:]))
    need(summary['final_rpc_ms']>=65000 and not rows[-1]['reply']['tag'],'no completed label')
    write(out/'receipt.json',summary);print(summary,flush=True)
if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'PW1_interrupted'
    evidence(a.source or dest,out)
    if a.keep:
        need(a.source and not dest.exists(),'new incident')
        savearchive(a.source,dest);savearchive(out,dest/'derived')
    equivalent(out,dest/'derived')
