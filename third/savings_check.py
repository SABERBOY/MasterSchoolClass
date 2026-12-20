"""H2 descriptive diagnostic. Only compare full streams if all four trajectory tables match."""
from delay_review import *
ORIGIN=D/'H2'
TARGET=D/'H2_pairs'
def streams(folder):
    upstream=iter(sorted(lines(folder/'upstream.jsonl'),key=lambda x:x['seq']))
    qs=lines(folder/'rpc.jsonl')
    for i,x in enumerate(qs):
        actual=[]
        for req in x['wire'] or []:
            v=next(upstream)
            require_equal(signature(req),v['question'],'prompt signature')
            answer,probs,a,b=parse_http(v)
            actual.append([v['question'],answer,probs,a,b])
        if i>=3:yield x['query'],x['reply'],actual
    need(next(upstream,None) is None,'all generations')
def analysis(out):
    tasks=hdesign();require_equal(load(ORIGIN/'schedule.json'),tasks,'schedule')
    events={(r['kind'],r['episode'],int(r['id'])):r for r in records(ORIGIN/'derived','events')}
    rows=[];flow=[]
    for t in tasks:
        k=t['kind']
        for f,other in (('Pause','Fast'),('Pause','Student'),('Fast','Student'),('Patient','Route65')):
            if k!=f:continue
            a=ORIGIN/location(t);b=a.parent/other
            need(all(normhash(a/'original'/(v+'.csv'))==normhash(b/'original'/(v+'.csv')) for v in FILES),'same trajectory')
            pending=Counter()
            for (q,r,x),(u,s,y) in zip(streams(a),streams(b),strict=True):
                require_equal(q,u,'same queries along this matched trajectory')
                ep=q['episode'];n=q['request_id']
                require_equal((r['tag'],r['ranks']),(s['tag'],s['ranks']),'same ranking')
                e=events[k,ep,n];z=events[other,ep,n]
                require_equal((e['receive'],e['executed']),(z['receive'],z['executed']),'receipt and use')
                def bill(payload,row):
                    tokens=sum(y[-1]+y[-2] for y in payload)
                    require_equal((len(payload),tokens),(int(row['backend_calls']),int(row['backend_tokens'])),'true use')
                    return tokens
                paid,ref=bill(x,e),bill(y,z)
                if f=='Pause' and other=='Fast':
                    state=pending[ep]
                    if s['source']=='DeadlineStudent':
                        expected='PausedStudent' if state else 'DeadlineStudent'
                        pending[ep]=state-1 if state else 2
                    else:
                        require_equal(s['source'],'Local','unexpected context')
                        expected='Local'
                    require_equal(r['source'],expected,'bypass after a timeout')
                    flow.append(dict(episode=ep,id=n,before=state,after=pending[ep],source=expected,execution=int(e['executed']),
                              delivered=int(int(e['receive'])>=0),skipped=int(expected=='PausedStudent'),avoided=ref-paid))
                if x and y:require_equal(x,y,'same upstream data')
                if other=='Route65':require_equal(x,y,'complete answers')
                rows.append(dict(kind=k,other=other,episode=ep,id=n,tag=r['tag'],route=r['source'],base=s['source'],
                            used=e['executed'],calls=len(x),other_calls=len(y),tokens=paid,other_tokens=ref))
    def info(g):
        return dict(requests=len(g),games=len({r['episode'] for r in g}),calls=sum(x['calls'] for x in g),
                    other_calls=sum(x['other_calls'] for x in g),tokens=sum(x['tokens'] for x in g),
                    other_tokens=sum(x['other_tokens'] for x in g),used=sum(int(x['used']) for x in g))
    stats=summarize(rows,['kind','other'],info)
    x,=[r for r in stats if r['other']=='Fast']
    require_equal(sum(r['avoided'] for r in flow if r['skipped']),x['other_tokens']-x['tokens'],'every avoided generation')
    need(all((r['avoided']>0)==bool(r['skipped']) for r in flow),'only bypass changes usage')
    print('H2 aligned',stats)
    table(out/'aligned.csv',rows);table(out/'counters.csv',flow);table(out/'groups.csv',stats)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);analysis(out)
    if a.keep:savearchive(out,TARGET)
    equivalent(out,TARGET)
