"""Repeat the source-only C0 pilot across three CPU workers, then compare the actual sidecar responses."""
from c_run import *
from relay import FILES

DEST=P/'source_repeat'
def compare_sources(out,source,keep):
    primary=P/'C0'
    more=source or DEST
    plan=tasks('C0')
    for root in (primary,more):require_equal(plan,load(root/'schedule.json'),'same C0 assignments')
    details=[]
    for i,t in enumerate(plan):
        a,b=(x/location(t) for x in (primary,more))
        p,q=(load(x/'plan.json') for x in (a,b))
        def setting(z):return {k:v for k,v in z.items() if k not in ('gpu','utc_start')}
        require_equal(setting(p),setting(q),'same procedure except time')
        other=compare(a/'original',b/'original',FILES)
        require_equal(other,load(b/'replay/identical.json'),'new batch replay')
        require_equal(other,load(a/'replay/identical.json'),'single-worker replay')
        x,y=(lines(d/'rpc.jsonl') for d in (a,b))
        require_equal(len(x),len(y),'same number of calls')
        for u,v in zip(x,y):
            no_generation(v);no_generation(u)
            require_equal(u['query'],v['query'],'identical gRPC input')
            need(not u['error'] and not v['error'],'responses succeeded')
            def reply(j):return {k:s for k,s in j['reply'].items() if k!='inference_ms'}
            require_equal(reply(u),reply(v),'identical gRPC result')
        g,e,_,_,_=read4(b,t,source is not None,Geo('C0'))
        need(len(g)==size_k(t) and len(e)==len(y)-2 and all(ev['invocations']==ev['tokens']==0 for ev in e),'counts')
        details.append(dict(block=t['block'],seed=t['seed'],method=t['kind'],games_verified=len(g),requests=len(e),
            warm=2,first=p['utc_start'],other=q['utc_start'],end=load(b/'done.json')['utc_end'],**other))
    intervals=[(v['other'],v['end']) for v in details[::2]]
    need(max(a for a,b in intervals)<min(b for a,b in intervals),'the first three source jobs must overlap')
    check=out/'derived'
    table(check/'identity.csv',details)
    count=sum(x['games_verified'] for x in details)
    require_equal(count,TOTALS['C0'],'all C0 games')
    if keep:
        need(source is not None and not DEST.exists(),'fresh live preflight')
        publish(source,out,DEST,plan)
    else:equivalent(check,DEST/'derived')
    print('COMPLETE',count,'games checked',sum(x['requests'] for x in details),'requests; no new match observations',now())
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();compare_sources(fresh(a.out),a.source,a.keep)
