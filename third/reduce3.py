"""Crossed block audit, paired comparisons, independent selection and phase-three archive."""
from lab3 import *
from trial import mplan,location,size_k
from ledger import PRIORITY
from batch3 import read_batch,store_batch
from effects import summary,labels,get_pairs,cpu_stats,holm
from fork3 import paired_forks,byrelease,archive_runs
from pathways import pathways
from functools import partial

def collect_data(src,design,deep,extra=None):
    require_equal(load(src/'schedule.json'),design,'intended design')
    g=[];ev=[];shadow=[];cpu=[];receipts=[]
    for t in design:
        a,b,c,d,f=read_batch(src/location(t),t,deep,extra)
        g.extend(a);ev.extend(b);shadow.extend(c);cpu.extend(d);receipts.append(f)
    need(len(g)==sum(map(size_k,design)) and len(ev)==sum(x['issued'] for x in g),'ledger')
    require_equal(len(g),len({(x['episode'],x['method']) for x in g}),'unique')
    return g,ev,shadow,cpu,receipts

def export(out,g,ev,cpu,receipts):
    table(out/'games.csv',g);table(out/'events.csv',ev);table(out/'batches.csv',receipts)
    table(out/'cpu.csv',cpu_stats(cpu))
    aggregate(out,'groups',g,summary,{'':'profile label','_lag':'profile label lag','_seed':'profile label seed',
                '_opponent':'profile label opponent','_scene':'profile label scene','_opponent_lag':'profile label opponent lag'})
    aggregate(out,'labels',ev,labels,{'':'profile label','_lag':'profile label lag'})
    eq=dict(games=len(g),batches=len(receipts),replay_games=len(g),
            **{k:sum(r[k] for r in receipts) for k in ('issued','invocations','tokens','warm_requests','warm_invocations','warm_tokens')})
    write(out/'summary.json',eq)
    print('RECONCILED',eq,flush=True)
    return eq

def contrast(out,g,contrasts,primary,fields,ntests):
    tests=[]
    for key in ('','lag','seed','opponent'):
        name='pairs'+('_'+key if key else '')+'.csv'
        table(out/name,get_pairs(g,contrasts,fields,'profile '+key,None if key else tests,primary))
    require_equal(len(tests),ntests,'declared family')
    if tests:table(out/'tests.csv',holm(tests))

def decide_m(stage,arms,g,pairs):
    dev=stage=='M1b'
    cap=.05 if dev else .03
    tier=.12 if dev else .07
    total={k:summary(v) for k,v in grouped(g,['profile','label']).items()}
    lg={k:summary(v) for k,v in grouped(g,['profile','label','lag']).items()}
    candidates=[a for a in PRIORITY if a in arms]
    gatecheck=[];accepted=[]
    for label in candidates:
        ok=True
        for profile in MAPS:
            x,b=total[profile,label],total[profile,'Watch']
            soft=1-x['soft_fraction']/b['soft_fraction']
            coverage=x['step_coverage']-b['step_coverage']
            fallback=x['fallback_fraction']-b['fallback_fraction']
            win=x['win_fraction']-b['win_fraction']
            worst=min(lg[profile,label,k]['win_fraction']-lg[profile,'Watch',k]['win_fraction'] for k in LAGS)
            alt=[r for r in pairs if r['profile']==profile and r[label]]
            changed=sum(r['different'] for r in alt)
            checks=dict(zero=x['E2']==x['continued_bad']==0,active=x['drift']>0,real=changed>0,
                        soft_ok=soft>=.20-1e-12,coverage_ok=coverage>=.01-1e-12,
                        fallback_ok=fallback<0,overall_ok=win>=-cap-1e-12,tier_ok=worst>=-tier-1e-12)
            passed=all(checks.values());ok &= passed
            gatecheck.append(dict(profile=profile,label=label,relative_soft_drop=soft,coverage_delta=coverage,fallback_delta=fallback,
                              win_delta=win,worst_lag_delta=worst,released=len(alt),changed=changed,**checks,passed=passed))
        if ok:accepted.append(label)
    trial=(accepted or candidates)[0]
    confirmed=bool(accepted) and (dev or load(D/'M1b/derived/decision.json')['passed'])
    decision=dict(stage=stage,priority=candidates,passed=confirmed,qualifying=accepted,trial=trial,
                  selected=trial if confirmed else 'Watch',overall_guard=cap,tier_guard=tier)
    return gatecheck,decision

def publish(source,folder,dest,design,forks=False):
    need(not dest.exists(),'archive exists')
    archive(source,dest)
    for t in design:store_batch(source/location(t),dest/location(t))
    if forks:
        for s in SEEDS:archive_runs(folder/f'forks/s{s}',dest/f'forks/s{s}')
    archive(folder/'derived',dest/'derived')
    equivalent(folder/'derived',dest/'derived')
    print('DEPOSITED',dest,flush=True)

def mreport(stage,source,folder,keep,archive_source):
    design=mplan(stage);arms=design[0]['arms']
    out=folder/'derived'
    g,ev,shadows,cpu,receipts=collect_data(source,design,not archive_source)
    export(out,g,ev,cpu,receipts)
    pathways(out,source,design,g,ev)
    p=paired_forks(shadows,folder/'forks',design[0]['start'],12 if stage=='M1b' else 32,source/'forks' if archive_source else None)
    byrelease(out,p,arms)
    gates,locked=decide_m(stage,arms,g,p)
    table(out/'criteria.csv',gates)
    write(out/'decision.json',locked)
    print('DECISION',locked,flush=True)
    groups=[(a,'Watch') for a in arms if a!='Watch']
    if stage=='M1b':
        groups.extend([('Shield','Owned'),('Shield','Context'),('Pulse','Shield'),('Owned','Dispatch')])
        primary={}
    else:
        primary={(locked['trial'],'Watch'):('win','coverage','soft')}
        groups.append((locked['trial'],'Core'))
    contrast(out,g,groups,primary,('win','coverage','soft','fallback','advantage','rapid','tokens_min','rpc_min'),8 if primary else 0)
    if archive_source:equivalent(out,source/'derived')
    elif keep:publish(source,folder,D/stage,design,True)

if __name__=='__main__':
    ap=ArgumentParser();ap.add_argument('stage',choices=['M1b','M2']);ap.add_argument('out',type=Path)
    ap.add_argument('--source',type=Path);ap.add_argument('--keep',action='store_true')
    a=ap.parse_args();mreport(a.stage,a.source or D/a.stage,fresh(a.out),a.keep,not a.source)
