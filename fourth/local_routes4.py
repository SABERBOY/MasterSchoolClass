"""Observed routing within each local B arm. No outcome-based conditioning or new comparisons."""
from base4 import *
from collections import Counter,defaultdict
from argparse import ArgumentParser

def audit(stage,out,keep):
    root=P/stage/'derived'
    study=stage=='B8'
    expected=('Outside','Stored','Unseen') if study else ('State','Mean','Proxy')
    stats=defaultdict(Counter);origins=Counter()
    used=defaultdict(set);games=defaultdict(set)
    for r in records(root,'events'):
        method,src=r['label'],r['source'];ep=r['episode']
        need(src in expected and int(r['tokens'])==int(r['invocations'])==0,'local only')
        sent=int(r['receive'])>=0
        live=int(r['executed'])
        need((int(r['activation'])>=0)==bool(live) and (not live or sent),'actual dispatch')
        origins[method,src,int(r['snap'])==0,r['admission'],r['tag'],r['snap_rule'],live]+=1
        for label in (method,'all'):
            k=label,src
            stats[k].update(issued=1,received=int(sent),used=live)
            games[k].add(ep if label==method else (method,ep))
            if live:used[k].add(ep if label==method else (method,ep))
    summary=[]
    for r in records(root,'groups'):
        label=r['label']
        section=[stats[label,x] for x in expected]
        for name,ref in [('issued','issued'),('received','delivered'),('used','executed')]:
            require_equal(sum(t[name] for t in section),int(r[ref]),stage+label+name)
        outside=section[0]['issued']
        requested=sum(t['issued'] for t in section[1:])
        conditional=sum(t['used'] for t in section[1:])
        if 'Fusion' in label:need(outside==0,'full application')
        if not study:need(section[1]['issued']*section[2]['issued']==0,'no shared replacement')
        summary.append(dict(label=label,all_requests=int(r['issued']),outside=outside,eligible=requested,applied=conditional,
             **{src:stats[label,src]['issued'] for src in expected[1:]}))
    detail=[]
    for key,d in sorted(stats.items()):
        label,src=key
        if not d['issued']:continue
        detail.append(dict(label=label,source=src,games=len(games[key]),issued=d['issued'],received=d['received'],
            executed=d['used'],games_used=len(used[key])))
    require_equal(len(summary),14 if study else 28,'studied arms')
    require_equal(sum(origins.values()),sum(x['all_requests'] for x in summary),'all routing splits')
    table(out/'origins.csv',[dict(label=m,source=src,opening=int(start),admission=a,tag=t,rule=s,
        executed=live,requests=num) for (m,src,start,a,t,s,live),num in sorted(origins.items())])
    table(out/'routes.csv',detail)
    table(out/'application.csv',summary)
    release(out,P/'local_routes'/stage,keep)
    print('LOCAL',stage,[r for r in detail if r['label']=='all'],flush=True)
if __name__=='__main__':
    a=ArgumentParser();a.add_argument('stage',choices=['B3','B8']);a.add_argument('out',type=Path)
    a.add_argument('--keep',action='store_true')
    args=a.parse_args();audit(args.stage,fresh(args.out),args.keep)
