"""Observed timing breakdown by route only. Failed batches and injected endpoints remain separate."""
from lab3 import *
from online_audit import pct

def classify_delay(r):
    if int(r['receive'])<0:return 'ended'
    lag=int(r['receive'])-int(r['snap'])
    need(lag>0 and lag%5==0 and float(r['elapsed_sim_s'])==lag/10,'processing boundary')
    return {5:'first',10:'second',15:'third'}.get(lag,'later')

def summarize_events(g):
    buckets=Counter(classify_delay(x) for x in g)
    delivered=len(g)-buckets['ended']
    dt=[float(x['elapsed_rpc_ms']) for x in g]
    return dict(sent=len(g),delivered=delivered,**{k:buckets[k] for k in ('first','second','third','later','ended')},
       first_ratio=buckets['first']/delivered if delivered else None,over500=sum(x>500 for x in dt),
       executed=sum(int(x['executed']) for x in g),p50=pct(dt,.5),p95=pct(dt,.95),p99=pct(dt,.99),
       maximum=max(dt),invocations=sum(int(x['invocations']) for x in g),tokens=sum(int(x['tokens']) for x in g))
def audit(out):
    main=[];sensitivity=[]
    old=list(records(D/'PW1r/derived','matches'))
    same={x['episode'] for x in old};short={x['episode'] for x in old if x['unbroken']=='1'}
    need(len(same)==40 and len(short)==36,'repeated starts')
    for stage in ('PW0','PW1','PW1r','PW2'):
        src=D/stage/'derived'
        events=[x for x in records(src,'events') if x['mode']=='original']
        for r in events:
            r['stage']=stage
            need((r['source']=='Local' or r['kind'] in ('State','Student'))==(int(r['invocations'])==0),'local accounting')
        totals={r['kind']:r for r in records(src,'timing') if r['mode']=='original' and r.get('phase',stage)==stage and r.get('scope','paired')=='paired'}
        for (label,),g in grouped(events,['kind']).items():
            info=summarize_events(g)
            expect=totals[label]
            for k,f in [('sent','issued'),('delivered','delivered'),('first','first_boundary'),('ended','ended'),('over500','ready_over_500'),
                    ('executed','activated'),('invocations','invocations'),('tokens','tokens')]:
                require_equal(info[k],int(expect[f]),k)
            for f,k in [('p50','elapsed_rpc_ms_p50'),('p95','elapsed_rpc_ms_p95'),('p99','rpc99')]:
                need(abs(float(expect[k])-info[f])<1e-7,'observed waiting times')
        main.extend(summarize(events,['stage','kind','source'],summarize_events))
        if stage in ('PW1','PW1r'):
            for name,keys in [('paired',same),('unbroken',short)]:
                part=[r for r in events if r['episode'] in keys]
                sensitivity.extend(dict(scope=name,**g) for g in summarize(part,['stage','kind','source'],summarize_events))
    table(out/'routes.csv',main);table(out/'matched.csv',sensitivity)
    print('COMPLETE',len(main),len(sensitivity),'route timing cells',sum(x['sent'] for x in main),'events')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);audit(out)
    if a.keep:savearchive(out,D/'delivery/derived')
    equivalent(out,D/'delivery/derived')
