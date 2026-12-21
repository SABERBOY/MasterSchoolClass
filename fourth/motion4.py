"""Audit actions versus sampled physical digests for every co-observed policy pair."""
from kinetics import SHIFT,DIRECTIONS,LIMIT
from base4 import *
from itertools import combinations
from functools import lru_cache

PANELS={'A1':('A1','A5a','A5b'),'A2':('A2',),'A3a':('A3a',),'A3b':('A3b',),
        'A6':('A6','A7'),'A10':('A10',),'B1':('B1','B3','B8'),'C0':('C0',),'C1':('C1',),
        'C2':('C2',),'C3':('C3local','C3real'),'C7':('C7',),**{f'C5{i}':(f'C5{i}',) for i in range(7)}}
BASE=P/'motion'
from raw_check4 import ROUTE_CHECKS
PANELS.update({k:(k,) for k in ROUTE_CHECKS})

@lru_cache(maxsize=6)
def states_for(where):
    d={r['sid']:{k:x for k,x in r.items() if k!='sid'} for r in records(where,'states')}
    return {ep:[(r,d[r['pre']],d[r['post']]) for r in group] for ep,group in seq(where,'steps')}

def move_points(xy,act):
    delta=DIRECTIONS[int(act)]*SHIFT
    for _ in range(5):
        xy=np.clip(xy+delta,-LIMIT,LIMIT)
        yield xy.copy()

def verify(ep,a,b,paths,images):
    names=[a[0],b[0]]
    p,q=[states_for(paths[key])[ep] for key in names]
    require_equal(len(p),len(q),'equal sampled length')
    diffs=0
    for (r,x,y),(s,u,v) in zip(p,q):
        require_equal((x,y),(u,v),'sample identity')
        require_equal(r['tick'],s['tick'],'alignment')
        if r['actions']==s['actions']:continue
        prev=np.array(x['pawns'].split(),np.float32).reshape(10,3)
        after=np.array(y['pawns'].split(),np.float32).reshape(10,3)
        for j,(h,k) in enumerate(zip(r['actions'],s['actions'],strict=True)):
            if h==k:continue
            need(prev[j,2]>0,'live member')
            traces=[list(move_points(prev[j,:2],m)) for m in [h,k]]
            for z in traces:
                need(np.array_equal(z[-1],after[j,:2]),'both commands reach the recorded location')
            inc=[j for j,(x1,x2) in enumerate(zip(*traces),1) if not np.array_equal(x1,x2)]
            need(any(np.any(abs(pt)==LIMIT) for curve in traces for pt in curve),'convergence expected at boundary')
            rec=dict(episode=ep,left=paths[a[0]].parent.name,right=paths[b[0]].parent.name,
               left_folder=paths[a[0]].parent.parent.name,right_folder=paths[b[0]].parent.parent.name,
               tick=r['tick'],member=j+1,posture=r['tag'],reference=s['tag'],first=h,other=k,
               start_x=prev[j,0],start_y=prev[j,1],start_hp=prev[j,2],end_x=after[j,0],end_y=after[j,1],
               end_hp=after[j,2],intermediate_differences=len(inc),sampled=y['trace'],
               computed=' '.join(f'{j[0]:.9g},{j[1]:.9g}' for j in traces[0]),
               alternative=' '.join(f'{j[0]:.9g},{j[1]:.9g}' for j in traces[1]))
            images.append(rec);diffs+=1
    need(diffs,'actions differing')
    return diffs

def count(n):return n*(n-1)//2
def survey(stage,out,keep,src=None):
    need(not src or (len(PANELS[stage])==1 and not keep),'single-stage preview')
    examples=[];bypanel=[];unique=[];registry={}
    for k in PANELS[stage]:
        base=src or P/k
        registry[k]=(base,load(base/'schedule.json'))
    for seed in SEEDS:
        matched=defaultdict(list);paths={};totals=defaultdict(Counter)
        for k,(base,schedule) in registry.items():
            for t in schedule:
                if t['seed']!=seed:continue
                u=base/location(t)/'original'
                ref=len(paths);paths[ref]=u
                groups=seq(u,'steps')
                for game in records(u,'games'):
                    ep,v=next(groups)
                    require_equal((ep,len(v)*5),(game['episode'],int(game['ticks'])),'ordered steps')
                    acts=''.join(r['actions'] for r in v)
                    need(len(acts)==len(v)*5,'five actions per step')
                    matched[ep].append((ref,acts,game['digest'],t['kind']))
                need(next(groups,None) is None,'no unused steps')
        for ep,g in sorted(matched.items()):
            m=ep.split('_')[3]
            require_equal(len(g),len({e[3] for e in g}),'one policy result per cell')
            byhash=defaultdict(lambda:defaultdict(list));byactions={}
            for point in g:
                _,a,h,_=point
                require_equal(byactions.setdefault(a,h),h,'equal actions imply equal physical states')
                byhash[h][a].append(point)
            counts=totals[m];counts['cells']+=1;counts['games']+=len(g);counts['pairs']+=count(len(g))
            for h,values in byhash.items():
                weights=list(values.values());n=sum(map(len,weights))
                counts['same']+=count(n)
                counts['same_actions']+=sum(count(len(x)) for x in weights)
                for a,b in combinations(weights,2):
                    changes=verify(ep,a[0],b[0],paths,examples)
                    counts['converged']+=len(a)*len(b);counts['signatures']+=1;counts['changes']+=changes
                    unique.append(dict(profile=m,episode=ep,seed=seed,digest=h,pairs=len(a)*len(b),changes=changes,
                           methods=' '.join(sorted(r[3] for r in a)),others=' '.join(sorted(r[3] for r in b))))
        for m,t in sorted(totals.items()):
            require_equal(t['same'],t['same_actions']+t['converged'],'identity')
            bypanel.append(dict(stage=stage,profile=m,seed=seed,**{k:t[k] for k in
                ('cells','games','pairs','same','same_actions','converged','signatures','changes')}))
        print('CHECKED',stage,seed,len(matched),len(examples),now(),flush=True)
        states_for.cache_clear()
    table(out/'grid.csv',bypanel)
    if examples:
        table(out/'aliases.csv',unique);table(out/'movements.csv',examples)
    summary={k:sum(r[k] for r in bypanel) for k in list(bypanel[0])[3:]}
    require_equal(summary['changes'],len(examples),'movement changes')
    if not src:
        require_equal(summary['games'],sum(load(P/k/'derived/summary.json')['games'] for k in PANELS[stage]),'all original games')
    write(out/'summary.json',summary)
    if not src:release(out,BASE/stage,keep)
    print('COMPLETE',stage,summary,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=PANELS);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--source',type=Path)
    a=p.parse_args();survey(a.stage,fresh(a.out),a.keep,a.source)
