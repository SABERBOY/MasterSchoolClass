"""Summarize measured five-question work separately from local routes, timers and the simulation clock."""
from base4 import *
from argparse import ArgumentParser
from datetime import datetime

SCORED=('A1','A5b','B1','C3real','C7')
def profile(stage,out,keep):
    def utc(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
    source=P/stage
    jobs=load(source/'schedule.json')
    totals=load(source/'derived/summary.json')
    flights=[];order=[]
    n=sum(1 for _ in jobs)
    ends={400,720,1080,1440} if stage=='B1' else {i*n//4 for i in range(1,5)}
    stats=defaultdict(list);generated=Counter();earliest=None;last=None
    for j,t in enumerate(jobs,1):
        key=source/location(t)
        stamp=load(key/'plan.json');finish=load(key/'done.json')
        if not earliest:earliest=stamp['utc_start']
        if last:need(utc(last)<=utc(stamp['utc_start']),'successive batches must not overlap')
        last=finish['utc_end']
        require_equal(finish['n'],size_k(t),'batch')
        generated['games']+=finish['n']
        for i,row in enumerate(lines(key/'rpc.jsonl')):
            q,r=row['query'],row['reply']
            need(not row['error'] and (q['episode']=='hardware')==(i<2),'request log')
            probes=len(r.get('probes',[]));a=r['prompt_tokens'];b=r['completion_tokens']
            need(probes in (0,5) and bool(probes)==bool(a+b) and (a>0)==(b>0),'five questions or local')
            prefix='warm_' if i<2 else ''
            for name,v in zip(('requests','invocations','inputs','outputs','tokens'),(1,probes,a,b,a+b)):
                generated[prefix+name]+=v
            if i<2:continue
            duration=float(r['inference_ms']);need(duration>=0 and math.isfinite(duration),'service latency')
            kind=t['kind'];route='five' if probes else 'local'
            obs=(duration,a,b)
            for label in (kind,'all'):stats[label,route].append(obs)
            if probes:order.append(duration)
        if j in ends:
            series=np.quantile(order,[.5,.95,.99])
            flights.append(dict(stage=stage,blocks=j,utc_end=last,**dict(generated),five=len(order),
                median_ms=series[0],p95_ms=series[1],p99_ms=series[2]))
    for k in ('games','warm_requests','warm_invocations','warm_tokens','invocations','tokens'):
        require_equal(generated[k],totals[k],'controller totals '+k)
    require_equal((generated['requests'],5*len(order)),(totals['issued'],totals['invocations']),'paid observations')
    require_equal(flights[-1]['blocks'],len(jobs),'complete')
    roll=[]
    for (label,route),data in sorted(stats.items()):
        ms,inp,output=np.asarray(data,dtype=float).T
        cuts=np.quantile(ms,[.5,.95,.99])
        roll.append(dict(stage=stage,label=label,route=route,requests=len(data),inputs=int(inp.sum()),outputs=int(output.sum()),
              median_ms=cuts[0],p95_ms=cuts[1],p99_ms=cuts[2],max_ms=ms.max(),total_ms=ms.sum(),
              ge500=int((ms>=500).sum()),ge1500=int((ms>=1500).sum()),ge3000=int((ms>=3000).sum())))
    table(out/'milestones.csv',flights)
    table(out/'routes.csv',roll)
    proof=dict(stage=stage,start=earliest,stop=last,runtime_seconds=(utc(last)-utc(earliest)).total_seconds(),
      jobs=len(jobs),ledger=normhash(source/'schedule.json'),measured='Go inference_ms from request log; requests and times exclude warm-up in routes')
    write(out/'duration.json',proof)
    release(out,P/'service_times'/stage,keep)
    print('COMPLETE',stage,len(order),flights[-1],now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=SCORED);p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();profile(a.stage,fresh(a.out),a.keep)
