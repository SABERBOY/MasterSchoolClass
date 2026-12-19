"""NXh: stress histories with separate eligibility denominators and a prespecified cover flag."""
from history3 import *
from validation import WithControls,panel,nomination
from potential import values

def affected(rows):
    return dict(n=len(rows),games=len(set(x['episode'] for x in rows)),different=sum(x['changed'] for x in rows),
        wins=sum(x['win'] for x in rows),best=sum(x['best'] for x in rows),hold=sum(x['chosen']=='Hold' for x in rows),
        terminal_advantage=mean(x['final'] for x in rows),loss=mean(x['loss'] for x in rows),
        equal_game=mean(mean(x['loss'] for x in g) for g in grouped(rows,['episode']).values()))

def run(out,deep=False,keep=False):
    src=ROOT/'runs/t3-nx-fixed' if deep else D/'NX'
    dest=D/'NXh';policy=WithControls()
    design=[x for x in panel('NX',nomination()) if x['kind'] in ('Fusion','v9e')]
    points=intervention(out,src,design,policy,deep,dest)
    target=out/'derived'
    p={x['case_id']:x for x in points}
    models={k:policy.frozen(k) for k in ('Fusion','State')}
    seen=unseen_index(D/'N0/derived')
    rows=[]
    for x in contributions(points,('Fusion','v9e'),models,seen):
        r=p[x['case_id']];flag=int(r['snap_rule']=='Hold')
        rows.append(dict(**x,protect=flag))
        if x['label']=='Fusion':
            z='Hold' if flag else x['chosen']
            regret=max(r['u_'+t] for t in POSTURES)-r['u_'+z]
            rows.append(dict(rows[-1],label='Shelter',chosen=z,changed=int(z!=x['raw']),
                          best=int(regret<=1e-10),loss=regret,win=r['win_'+z],final=r['final_'+z],short=r['short_'+z]))
    table(target/'actions.csv',rows)
    aggregate(target,'cover',rows,affected,{'':'profile host label','_by_rule':'profile host protect label',
                                          '_lag':'profile host protect label lag'})
    compare_rows=[]
    for (profile,host),group in sorted(grouped(rows,['profile','host']).items()):
        for ref in ['Fusion','v9e','State','Rule','Push']:
            compare_rows.append(dict(profile=profile,host=host,**paired(group,'Shelter',ref)))
    table(target/'pairs.csv',holm(compare_rows))
    total=Counter((r['profile'],r['label']) for r in records(D/'NX/derived','events') if r['label'] in ('v9e','Fusion'))
    rows=[]
    for (profile,host),n in sorted(total.items()):
        group=[p for p in points if p['profile']==profile and p['split']==host]
        ticks=sum(int(g['delivered']) for g in records(D/'NX/derived','games') if g['profile']==profile and g['label']==host)
        rows.append(dict(profile=profile,host=host,total=n,delivered=ticks,matched=len(group),
                 ineligible=ticks-len(group),excluded_lease=sum(not v['usable'] for v in group),
                 selected=sum(v['usable'] for v in group),contributing_games=len(set(v['episode'] for v in group if v['usable']))))
    table(target/'retained.csv',rows)
    print('NXh',rows,flush=True)
    if keep:deposit3(out,dest)
    if not deep:equivalent(target,dest/'derived')
if __name__=='__main__':
    a=ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--keep',action='store_true');z=a.parse_args()
    run(fresh(z.out),z.keep,z.keep)
