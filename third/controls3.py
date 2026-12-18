"""Native references once per real cell, and censored post-switch endpoints."""
from lab3 import *
from c_audit import verify_batch,archive_bench
from c_collect import harvest
from decision_build import DECISION
from effects import paired_block
from supplement import endpoint as latency

def adaptation(out,games):
    full=[];steps=[]
    for dims in ('profile label','profile label lag','profile label opponent','profile label lag opponent'):
        for key,g in sorted(grouped(games,dims.split()).items()):
            info=dict(profile='all',label='all',lag='all',opponent='all')
            info.update(zip(dims.split(),key))
            for k in ('response','recovery'):
                if k=='response' and info['label']=='B1':continue
                summary,raw=latency(g,k,3)
                full.append(dict(**info,**summary))
                if info['lag']=='all' and info['opponent']!='all':
                    steps.extend(dict(**info,metric=k,**r) for r in raw)
    table(out/'adaptation.csv',full)
    if steps:table(out/'survival.csv',steps)

def specification(start,n,profiles):
    return dict(start=start,n=n,profiles=list(profiles),fixed=False,middle=False)

def run_refs(out,cfg):
    spec=specification(cfg['start'],cfg['n'],cfg['profiles'])
    require_equal(spec,cfg,'native design')
    harvest(out,**cfg,binary=DECISION)

def reference_results(out,src,cfg,deep=False):
    require_equal(load(src/'cohort.json'),cfg,'cohort')
    units=[];timing=[]
    for s in SEEDS:
        z,t,_,_,_=verify_batch((src,out,s,cfg,deep))
        require_equal(load(src/f'run/seed{s}/runtime.json')['assembly'],load(D/'routing/checks.json')['assembly'],'native build')
        units+=z;timing+=t
    n=cfg['n'];profiles=cfg['profiles']
    require_equal(len(units),len(profiles)*n*4*7,'native sample')
    need(len({g['episode'] for g in units})==len(units) and set(g['method'] for g in units)=={'B1','B2','B3'},'unique controls')
    for g in units:g.update(label=g['method'],lag=0)
    def counts(rs):
        return dict(games=len(rs),wins=sum(x['result']==1 for x in rs),draws=sum(x['result']==0 for x in rs),
            mean_advantage=mean(x['advantage'] for x in rs),win_fraction=mean(x['result']==1 for x in rs),
            mean_duration=mean(x['ticks']/10 for x in rs),mean_switches=mean(x['shifts'] for x in rs))
    aggregate(out,'references',units,counts,{'':'profile method','_seed':'profile method seed',
        '_opponent':'profile method opponent','_seed_opponent':'profile method seed opponent'})
    table(out/'timing.csv',timing)
    adaptation(out,units)
    if not deep:equivalent(out,src/'derived')
    return units

def vs_native(out,games,units):
    idx={(g['method'],g['profile'],g['seed'],g['scene'],g['opponent']):g for g in units}
    need(len(idx)==len(units),'no duplicate native')
    rows=[]
    for (profile,label,lag),v in sorted(grouped(games,['profile','label','lag']).items()):
        for ref in ('B1','B2','B3'):
            for seed in (SEEDS if ref=='B1' else ('all',)):
                # B1 has no policy seed. For B1 report separate comparisons
                # for each trained policy. Never stack a B1 run three times.
                ps=[(g,idx[ref,profile,0 if ref=='B1' else g['seed'],g['scene'],g['opponent']]) for g in v
                      if seed=='all' or g['seed']==seed]
                need(len(ps)==len(set(b['episode'] for _,b in ps)),'baseline re-use within a comparison')
                rows.append(dict(profile=profile,label=label,lag=lag,ref=ref,seed=seed,
                                 **paired_block(ps,('win','advantage'))))
    table(out/'paired_native.csv',rows)

def variation(out,games):
    rows=[]
    for keys in ('profile label','profile label lag'):
        for key,rs in sorted(grouped(games,keys.split()).items()):
            info=dict(profile='',label='',lag='all');info.update(zip(keys.split(),key))
            by=grouped(rs,['seed']);need(len(by)==3,'all actor weights')
            wins=[mean(x['result']==1 for x in by[s,]) for s in SEEDS]
            scenes=grouped(rs,['scene'])
            cluster=[mean(x['result']==1 for x in v) for _,v in sorted(scenes.items())]
            m,lo,hi=bootstrap(cluster,93757)
            need(abs(m-mean(wins))<1e-12,'balanced')
            rows.append(dict(**info,games=len(rs),scenes=len(scenes),win=m,lo=lo,hi=hi,
                       sd_seeds=float(np.std(wins,ddof=1)),**{f'win_{s}':v for s,v in zip(SEEDS,wins)}))
    table(out/'variation.csv',rows)

def example(src,out,live):
    from n_smoke import matrix0,instantiate,DEST
    from batch3 import read_batch
    from k_collect import location
    cfg=specification(1020000,4,[MAIN])
    if live:run_refs(src,cfg)
    units=reference_results(out/'native',src,cfg,live)
    games=[]
    policy=instantiate(DEST,None)
    for t in matrix0():
        games+=read_batch(DEST/location(t),t,False,policy)[0]
    # Only one weight in the integration fixture.
    ix={(g['scene'],g['opponent']):g for g in units if g['seed']==17 and g['method']=='B2'}
    ps=[(g,ix[g['scene'],g['opponent']]) for g in games if g['label']=='Push' and g['lag']==5]
    need(len(ps)==16 and len(set(v['episode'] for _,v in ps))==16,'unique B2')
    write(out/'pilot.json',paired_block(ps,('win','advantage')))
    print('native smoke OK',len(units),len(ps),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true');a=p.parse_args()
    out=fresh(a.out);dest=D/'control_smoke'
    example(out/'runs' if a.keep else dest,out,a.keep)
    if a.keep:
        archive_bench(out/'runs',dest,out/'native')
        shutil.copyfile(out/'pilot.json',dest/'pilot.json')
    else:require_equal(load(out/'pilot.json'),load(dest/'pilot.json'),'native smoke')
