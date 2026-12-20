"""Keep the interrupted Q60 separately. Compare all retained controller inputs and the four discrete logs."""
from joint import *
from copy import deepcopy
FAILED=D/'Q_interrupted'
def remove_time(blob):
    r=deepcopy(blob)
    v=r['reply']
    v.pop('inference_ms')
    for w in v.get('probes',[]):w.pop('ms')
    return r
def compare_retry(old,base,out):
    t=joint_design()[59];new=base/location(t)
    require_equal(location(t).as_posix(),'b08-s97-1021608/Watch-Route65','target')
    require_equal(load(base/'schedule.json'),joint_design(),'protocol')
    z=load(old/'plan.json');current=load(new/'plan.json')
    require_equal({k:z[k] for k in t},t,'failed batch')
    for leaf in ('done.json','original/runtime.json','original/complete.txt','replay'):
        need(not (old/leaf).exists(),'original had no completion for '+leaf)
    extra=Budget();extra.check_plan(z)
    def stable(r):return {k:v for k,v in r.items() if k not in ('utc_start','gpu')}
    require_equal(stable(z),stable(current),'fixed conditions')
    require_equal(load(D/'resume4/derived/summary.json'),dict(inputs=64,generations=320,tokens=52719,labels_equal=64,score_change_max=0.0),'anchor check')
    need(z['utc_start']<load(D/'resume4/plan.json')['utc']<current['utc_start'],'restart order')
    w=TraceWire(old,z,extra)
    # The controlled release stores the original, the replay metadata and the four
    # digests. Live collection additionally has the second copy of the four logs.
    g,ev,*_=read_batch(new,t,base.resolve()!=(D/'Q').resolve(),extra)
    left=lines(old/'rpc.jsonl');right=lines(new/'rpc.jsonl')
    require_equal((len(w.rows),len(g),len(ev),len(left),len(right)),(572,96,572,574,574),'batch')
    rows=[]
    for j,(a,b) in enumerate(zip(left,right)):
        same=remove_time(a)==remove_time(b)
        q=a['query'];u=cost(a);v=cost(b)
        rows.append(dict(index=j,warm=int(j<2),episode=q['episode'],id=q['request_id'],source=a['reply']['source'],
             equal=int(same),tag=a['reply']['tag'],repeated_tag=b['reply']['tag'],calls=u[2],tokens=u[0]+u[1],
             new_calls=v[2],new_tokens=v[0]+v[1],ms=u[3],new_ms=v[3]))
    table(out/'requests.csv',rows)
    n={k:len(list(records(old/'original',k))) for k in FILES}
    def fingerprints(folder):return {k:normhash(folder/'original'/(k+'.csv')) for k in FILES}
    a,b=fingerprints(old),fingerprints(new)
    def roll(z):
        return dict(requests=len(z),**{f:sum(x[f] for x in z) for f in ('equal','tokens','calls','new_tokens','new_calls','ms','new_ms')})
    summary=dict(order=60,unfinished=True,raw_rows=n,earlier=z['utc_start'],retry=current['utc_start'],completed=load(new/'done.json')['utc_end'],
         same_files=[k for k in FILES if a[k]==b[k]],first_hashes=a,current_hashes=b,body=roll(rows[2:]),warm=roll(rows[:2]))
    write(out/'receipt.json',summary)
    print('retained',n,'identical',summary['same_files'],'measurements',summary['body'],'warm',summary['warm'])
    need(len(summary['same_files'])==4 and all(x['equal'] for x in rows),'discrepancy: review raw tables before archiving')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--source',type=Path);p.add_argument('--failed',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    compare_retry(a.failed or FAILED,a.source or D/'Q',out)
    if a.keep:
        need(a.failed and a.source and not FAILED.exists(),'new deposit')
        savearchive(a.failed,FAILED);savearchive(out,FAILED/'derived')
    if not a.failed or a.keep:equivalent(out,FAILED/'derived')
