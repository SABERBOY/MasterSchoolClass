"""C6. Compare native baselines and controlled arms after collapsing the repeated delay factor."""
from native4 import *

OUT=P/'C6joint'
GROUPS=('C3local','C3real',*SHARDS)
MARGINS=('win','advantage')
def contribution(field,entries):
    return math.fsum(float(x[field]) for x in entries)/len(entries)

def collapsed(groups,measures,levels=None):
    for k,v in groups.items():
        if levels:require_equal({r['lag'] for r in v},set(levels),'unique three delays')
        require_equal(len(v),3 if levels else 1,'cell size')
        yield (*k,*[contribution(m,v) for m in measures])

def evaluate(out,keep):
    register5()
    act=defaultdict(dict);controls=defaultdict(dict)
    methods=defaultdict(set)
    for r in records(C6/'derived','native'):
        p,k=r['profile'],r['method']
        q=int(r['scene']),r['opponent'],int(r['seed'])
        need(q not in controls[p,k],'one native result per condition')
        controls[p,k][q]=(int(r['win']),float(r['advantage']))
    for stage in GROUPS:
        matches=defaultdict(list)
        for r in records(P/stage/'derived','terminal'):
            p,k=r['profile'],r['label']
            q=int(r['scene']),r['opponent'],int(r['seed'])
            methods[p].add(k)
            matches[p,k,q].append(dict(lag=int(r['lag']),win=int(r['win']),advantage=float(r['advantage'])))
        for p,k,q,w,v in collapsed(matches,MARGINS,LAGS):
            need(q not in act[p,k],'one controlled mean')
            act[p,k][q]=(w,v)
    require_equal(len(methods),107,'all maps with native and controlled arms')
    # Every opening with a native result has a complete set of four opponents.
    gaps=[];entries=[]
    for p in sorted(methods):
        field='Field' in p
        begin,n=(1043100,24) if field else (1043000,32)
        def check_cells(k,v,bt):
            expected=set(product(range(begin,begin+n),OPP,(0,) if bt else SEEDS))
            require_equal(set(v),expected,'opening, opponent, seed '+p+' '+k)
            if not bt:return v
            return {(s,o):v[s,o,0] for s,o,_ in v}
        for k in sorted(methods[p]):
            panel=check_cells(k,act[p,k],False)
            for b in OBSERVED.values():
                native=check_cells(b,controls[p,b],b=='BT')
                # For BT all three PPO weights are averaged *before* subtraction. No BT row is sampled twice.
                obs=panel if b!='BT' else {(s,o):tuple(mean(panel[s,o,seed][i] for seed in SEEDS) for i in (0,1))
                                  for s,o in product(range(begin,begin+n),OPP)}
                require_equal(obs.keys(),native.keys(),'common support')
                cells=defaultdict(list)
                for unit in sorted(obs):
                    cells[unit[0]].append((obs[unit],native[unit]))
                batches=[]
                for scene,rows in sorted(cells.items()):
                    require_equal(len(rows),4 if b=='BT' else 12,'matching keys')
                    a,c,w,v=[mean(x[i][j] for x in rows) for j in [0,1] for i in [0,1]]
                    batches.append(dict(profile=p,label=k,ref=b,scene=scene,paired=len(rows),controlled=a,native=c,
                                       delta=a-c,score_delta=w-v))
                entries+=batches
                dif=[r['delta'] for r in batches]
                gaps.append(dict(profile=p,label=k,ref=b,scenes=n,matched=len(native),games=n*36,
                    fraction=mean(r['controlled'] for r in batches),native=mean(r['native'] for r in batches),
                    delta=mean(dif),low=min(dif),high=max(dif),score_delta=mean(r['score_delta'] for r in batches)))
        print('NATIVE',p,len(methods[p]),n,flush=True)
    require_equal((len(gaps),len(entries)),(3*(88+800),3*(88*32+800*24)),'complete native comparisons')
    table(out/'gaps.csv',gaps);table(out/'scenes.csv',entries)
    reference={(r['profile'],r['method']):int(r['wins'])/int(r['games']) for r in records(C6/'derived','groups')}
    main={(r['profile'],r['label']):int(r['wins'])/int(r['games']) for stage in GROUPS for r in records(P/stage/'derived','groups')}
    for r in gaps:
        need(abs(reference[r['profile'],r['ref']]-r['native'])<1e-10 and abs(main[r['profile'],r['label']]-r['fraction'])<1e-10,'balanced')
    rows=[]
    for k,b in product(FIELD_METHODS,OBSERVED.values()):
        for c,d in FIELD_FACTORS:
            v=[x for x in gaps if x['label']==k and x['ref']==b and x['profile'] in {fieldcode(i,c,d) for i in range(1,25)}]
            require_equal(len(v),24,'new geometries only')
            rows.append(dict(label=k,ref=b,capacity=c,damage=d,geometries=len(v),fraction=mean(x['fraction'] for x in v),
                native=mean(x['native'] for x in v),delta=mean(x['delta'] for x in v),low=min(x['delta'] for x in v),
                high=max(x['delta'] for x in v),positive=sum(x['delta']>1e-10 for x in v),negative=sum(x['delta']< -1e-10 for x in v)))
    table(out/'held.csv',rows)
    release(out,OUT,keep)
    print('COMPLETE native comparisons',len(entries),len(gaps),len(rows),now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();evaluate(fresh(a.out),a.keep)
