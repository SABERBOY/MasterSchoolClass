"""H1, descriptive follow-up. Recover every service receipt relative to local return, on one monotonic clock."""
from delay_review import parse_http
from lab3 import *
ORIGIN=D/'H1'
DEST=D/'H1_settle'
def review(out):
    receipts={(r['kind'],int(r['index'])):r for r in records(ORIGIN/'derived','requests')}
    streams={k:iter(sorted(lines(ORIGIN/k/'upstream.jsonl'),key=lambda r:r['seq'])) for k in ['Route65','Fast','Patient']}
    seen=Counter();details=[]
    for a in lines(ORIGIN/'client.jsonl'):
        k=a['arm'];i=a['index'];r=receipts.pop((k,i))
        require_equal(a['position'],int(r['position']),'order')
        before=a['start'];return_at=a['ready'];end=a['drained']
        need(before<=return_at<=end,'client order')
        known=int(r['known_calls']);used=int(r['backend_calls'])
        sent=missed=0
        for j in range(used):
            u=next(streams[k]);seen[k]+=1
            require_equal(u['seq'],seen[k],'belongs to arm')
            need(before<=u['start']<=u['received']<=end and u['start']<=return_at,'within request')
            raw,lp,x,y=parse_http(u);amount=x+y
            if j<known:
                need(u['write_ok'] and u['released']<=return_at,'observed')
                sent+=amount;group='visible'
            else:
                missed+=amount
                group='observed_after_return' if u['received']>return_at else 'available_before_return'
            details.append(dict(kind=k,index=i,warm=int(not i),seq=u['seq'],candidate=j+1,group=group,tokens=amount,
                        write_ok=int(u['write_ok']),tag=r['tag'],teacher=r['same_input'],client_ms=(return_at-before)/1e6,
                        start_rel=(u['start']-return_at)/1e6,response_rel=(u['received']-return_at)/1e6,
                        release_rel=(u['released']-return_at)/1e6,settle_rel=(end-return_at)/1e6))
        require_equal((sent,missed),(int(r['known_tokens']),int(r['cancelled_tokens'])),'client and service usage')
    need(not receipts and all(next(x,None) is None for x in streams.values()),'every submission')
    def stats(g):
        return dict(calls=len(g),tokens=sum(r['tokens'] for r in g),writes=sum(r['write_ok'] for r in g),
            first_ms=min(r['response_rel'] for r in g),last_ms=max(r['response_rel'] for r in g),
            release_after=sum(r['release_rel']>0 for r in g),response_after=sum(r['response_rel']>0 for r in g))
    excluded=[r for r in details if not r['warm'] and r['group']!='visible']
    receipt=load(ORIGIN/'derived/receipt.json')
    require_equal((len(excluded),sum(r['tokens'] for r in excluded)),(receipt['cancelled_calls'],receipt['cancelled_tokens']),'total unobserved')
    groups=summarize(details,['warm','kind','group'],stats)
    for r in groups:
        if not r['warm'] and r['kind']=='Fast':print(r)
    table(out/'relative.csv',details);table(out/'groups.csv',groups)
    print('COMPLETE',len(details),'H1 line times, including warm-up')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();target=fresh(a.out)
    review(target)
    if a.keep:savearchive(target,DEST)
    equivalent(target,DEST)
