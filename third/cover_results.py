"""Supplementary closed-loop generalization diagnostic, separate from validation and cost."""
from shelter import *
def comparisons():
    return [(k,v) for k in (NAME,'Fusion') for v in ('v9e','State','Rule','Push')]+[(NAME,'Fusion'),('State','v9e')]

def assess(g,ev,src,tasks,out):
    decisions=[]
    for profile in ['base',MAIN,THIN]:
        z=quality_deltas(g,ev,NAME,'Fusion',profile)
        threshold=.02 if profile=='base' else -.03
        ok=(z['win_delta']>=threshold-1e-12 and z['E2']==z['continued_bad']==0 and z['classes']>=4 and z['top']<=.80)
        decisions.append(dict(**z,minimum=threshold,passed=ok))
    table(out/'diagnostic.csv',decisions)
    mult=defaultdict(list)
    for r in ev:
        if r['label']==NAME:
            require_equal(r['source']=='ShelterHold',r['snap_rule']=='Hold','independent visible flag')
            mult[r['episode'],r['id']].append(r)
    records3=[]
    for t in tasks:
        if t['kind']!=NAME:continue
        for y in lines(src/location(t)/'rpc.jsonl')[2:]:
            q=y['query'];r=y['reply'];a,=mult.pop((q['episode'],q['request_id']))
            original=POSTURES[int(pick(np.array([r['ranks']]))[0])]
            changed=original!=r['tag']
            need(not changed or r['source']=='ShelterHold','unexpected override')
            records3.append(dict(**{f:a[f] for f in ['profile','episode','id','lag','source','executed','tokens','invocations']},
                         fusion=original,shelter=r['tag'],modified=int(changed),forced=int(r['source']=='ShelterHold')))
    need(not mult and all(r['invocations']==5 for r in records3),'full run')
    def byprofile(rows):
        return dict(proposals=len(rows),**{k:sum(x[k] for x in rows) for k in ('executed','tokens','invocations','modified','forced')},
                    used_changes=sum(r['modified']*r['executed'] for r in rows))
    table(out/'replacements.csv',records3)
    aggregate(out,'overrides',records3,byprofile,{'':'profile','_lag':'profile lag'})
    flags=dict(passed=all(r['passed'] for r in decisions),primary_unchanged='Fusion')
    write(out/'decision.json',flags)
    print('diagnostic',flags,flush=True)

def run(out,src,keep):
    dest=D/'N3';tasks=n3plan();base=src or dest
    g,ev=report(base,out,tasks,comparisons(),Cover(),deep=bool(src))
    assess(g,ev,base,tasks,out/'derived')
    if keep:
        need(src is not None,'fresh run')
        publish(src,out,dest,tasks)
    if not src:equivalent(out/'derived',dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--source',type=Path);a=p.parse_args();run(fresh(a.out),a.source,a.keep)
