"""Build the offline lab index. Reconcile every displayed request with the P2/P2s game and cost ledgers."""
import argparse
from traces3 import STATIC,dump,compact,encoded
from lab3 import D,ROOT,records,need,require_equal,load
from pathlib import Path
from collections import defaultdict

ARMS=['Fusion','Route65','Route58','Student','One','State','v9e','Rule','Push']
OUTCOMES=['executed','rejected','ended','no_member','replaced','blocked_drift','blocked_timeout']
POSTURES=['Surround','Push','Flank','Hold','Retreat']
OPPONENTS=['Aggressive','Evasive','Balanced','Counter']
def key(r):
    return int(r['scene']),int(r['seed']),r['opponent'],int(r['lag'])

def pack():
    target=defaultdict(dict)
    primary=D/'P2/derived'
    extra=D/'P2s/derived'
    for d in [primary,extra]:
        def take(a):
            return a=='Route58' if d==extra else a!='Route58'
        ids={}
        for r in records(d,'games'):
            a=r['label'];k=key(r)
            need(r['profile']=='p16d90' and r['arm']=='Shield','cohort')
            pair=(a,r['episode'])
            need(pair not in ids,'repeat game')
            ids[pair]=k
            if not take(a):
                other=target[k][a]
                require_equal((other['id'],other['hash'],other['tokens'],other['us']),
                              (r['episode'],r['digest'],int(r['tokens']),round(float(r['rpc_ms'])*1000)),'shared control')
                continue
            need(a not in target[k],'duplicate key')
            target[k][a]=dict(id=r['episode'],hash=r['digest'],result=int(r['result']),ticks=int(r['ticks']),
                  n=int(r['issued']),tokens=int(r['tokens']),gens=int(r['invocations']),us=round(float(r['rpc_ms'])*1000),
                  unused=int(r['not_used_tokens']),gate=int(r['rejected_tokens']),ended=int(r['ended_tokens']),
                  actual=int(r['executed']),events=[],projection=[])
        for r in records(d,'events'):
            a=r['label']
            if not take(a):continue
            k=ids[a,r['episode']]
            require_equal(key(r),k,'event')
            lst=target[k][a]['events']
            require_equal(len(lst)+1,int(r['id']),'event order')
            lst.append([int(r['snap']),int(r['receive']),int(r['activation']),POSTURES.index(r['tag']),
                  OUTCOMES.index(r['resolution']),int(r['tokens']),int(r['invocations']),round(float(r['ms'])*1000)])
        for r in records(d,'projections'):
            a=r['label']
            if not take(a):continue
            k=ids['Fusion',r['episode']]
            require_equal(key(r),k,'projection key')
            p=target[k][a]['projection'];ix=int(r['id'])-1
            ev=target[k]['Fusion']['events'][ix]
            require_equal((len(p),ev[3],ev[5]),(ix,POSTURES.index(r['tag']),int(r['tokens'])),'teacher input')
            p.append([POSTURES.index(r['alternative']),int(r['projected_invocations']),r['margin']])
        for r in records(d,'paths'):
            if 'Fusion' not in [r['label'],r['ref']]:continue
            reverse=r['label']=='Fusion'
            a=r['ref'] if reverse else r['label']
            if not take(a):continue
            k=key(r);rec=target[k][a]
            require_equal(ids[r['ref'],r['reference']],k,'reference')
            require_equal(ids[r['label'],r['episode']],k,'candidate')
            need('path' not in rec,'duplicate path')
            rec['path']={f:int(r[f]) for f in ('first_tag','first_action','first_split','identical','shared_requests')}
            rec['path']['arms']=[r[('ref_' if isref else '')+'proposal'] for isref in (False,True)[::(-1 if reverse else 1)]]
        for r in records(d,'groups'):
            a=r['label']
            if not take(a):continue
            rows=[p[a] for p in target.values()]
            for field,name in [('n','issued'),('actual','executed'),('tokens','tokens'),('gens','invocations'),
                               ('gate','rejected_tokens'),('ended','ended_tokens'),('unused','not_used_tokens'),('ticks','ticks')]:
                require_equal(sum(x[field] for x in rows),int(r[name]),name)
            require_equal(sum(x['result']==1 for x in rows),int(r['wins']),'wins')
            require_equal(sum(x['us'] for x in rows),round(float(r['rpc_ms'])*1000),'timing')
        for r in records(d,'agreement'):
            a=r['label']
            if not take(a):continue
            y=[z[0]==e[3] for p in target.values() for z,e in zip(p[a]['projection'],p['Fusion']['events'],strict=True)]
            require_equal((len(y),sum(y)),(int(r['n']),int(r['same'])),'replayed agreement')
    need(len(target)==2304,'sample')
    for k,t in target.items():
        need(set(t)==set(ARMS),'complete panel')
        for a,r in t.items():
            e=r['events']
            if a!='Fusion':need('path' in r,'comparison')
            g=tuple(sum(x[i] for x in e) for i in (5,6,7))
            require_equal(g,(r['tokens'],r['gens'],r['us']),'actual cost')
            require_equal([len(e),sum(x[4]==0 for x in e)],[r['n'],r['actual']],'delivery')
            require_equal([sum(x[5] for x in e if x[4]==i) for i in (1,2)],[r['gate'],r['ended']],'waste')
            require_equal(sum(x[5] for x in e if x[4]),r['unused'],'unexecuted')
    games=[dict(scene=s,seed=w,opp=o,lag=l,by=v) for (s,w,o,l),v in sorted(target.items())]
    cuts=dict(Route65=load(D/'P1a/frozen/frozen.json')['cuts']['Route65'],Route58=load(D/'mid/receipt.json')['cut'])
    print('checked',len(games),'combinations',len(games)*len(ARMS),'unique games',
          sum(g['n'] for t in target.values() for g in t.values()),'requests',flush=True)
    return dict(arms=ARMS,games=games,opponents=OPPONENTS,cuts=cuts)

def build(destination,one):
    dataset='window.PANEL='+compact(encoded(pack()))+';\n'
    shell=(STATIC/'index.shell.html').read_text(encoding='utf8')
    css=(STATIC/'index.css').read_text(encoding='utf8')
    js=(STATIC/'index.js').read_text(encoding='utf8')
    dump(destination/'prices.js',dataset)
    dump(destination/'index.html',shell)
    if destination.resolve()!=STATIC.resolve():
        dump(destination/'index.css',css)
        dump(destination/'index.js',js)
    for k,v in [
            ('href="gate.html"','href="NPC-Phase3-Gate.html"'),
            ('href="decision.html"','href="NPC-Phase3-Decision.html"'),
            ('href="sensitivity.html"','href="NPC-Phase3-Robustness.html"'),
            ('href="joint.html"','href="NPC-Phase3-Joint.html"'),
            ('href="arrival.html"','href="NPC-Phase3-Arrival.html"'),
            ('href="service.html"','href="NPC-Phase3-Service.html"'),
            ('href="../output/pdf/','href="pdf/'),
            ('<a href="../third/README.md">复核指南</a>',''),
            ('<link rel="stylesheet" href="index.css">','<style>'+css+'</style>'),
            ('<script src="prices.js"></script>','<script>'+dataset+'</script>'),
            ('<script src="index.js"></script>','<script>'+js+'</script>')]:
        need(k in shell,k);shell=shell.replace(k,v)
    dump(one,shell)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:
        need(not args.out.exists(),'fresh output')
        build(args.out,args.out/'single.html')
    else:
        build(STATIC,ROOT/'output/NPC-Phase3.html')
