"""Independent N2 primary confirmation and a separate resource-transfer panel."""
from choice import *
from ablate import WithControls,aux_labels,FREE,equal_method
from controls3 import specification,run_refs,reference_results,vs_native
from c_audit import archive_bench
from history3 import quality,deposit3

def nomination():
    info=load(D/'N1b/derived/decision.json')
    need(info['passed'] and info['selected'] in ('Score','Fusion'),'no eligible N1b candidate')
    require_equal(normhash(LOCK/'frozen.json'),info['fits'],'N1a fit')
    return info['selected']

def panel(stage,winner):
    refs=aux_labels(winner);need(len(refs)==3,'registered variants')
    if stage=='N2':
        design=matrix('N2',2081000,64,['v9e',winner,*refs,'v3','script'])
        need(sum(map(size_k,design))==18432,'N2 size')
    else:
        require_equal(stage,'NX','validation panel')
        design=matrix('NX',2081200,16,['v9e',winner,*refs,'script'],('base',THIN))
        need(sum(map(size_k,design))==8064,'NX size')
    return design

def native_spec(design):
    need(design[0]['stage']=='N2','N2 main references')
    return specification(2081000,64,[MAIN])

def acquire(out,design,policy):
    collect(out,design,policy,dispatch)
    if design[0]['stage']=='N2':
        p=out/'native'
        if not p.exists():run_refs(p,native_spec(design))
        else:require_equal(load(p/'cohort.json'),native_spec(design),'native resume')
    print('PANELS COMPLETE',now(),flush=True)

def pairlist(winner,transfer):
    labels=['v9e',*aux_labels(winner),'Rule','Push']+([] if transfer else ['v3'])
    return [(winner,b) for b in labels]+[(k,'v9e') for k in labels[1:]]

def controlled(src,out,design,policy,winner,deep):
    transfer=design[0]['stage']=='NX'
    primary={} if transfer else {(winner,k):['win','advantage'] for k in ('v9e',equal_method(winner))}
    pairs=pairlist(winner,transfer)
    g,ev=report(src,out,design,pairs,policy,primary=primary,deep=deep)
    if not transfer:
        base=reference_results(out/'native',src/'native',native_spec(design),deep)
        vs_native(out/'derived',g,base)
    checks=[]
    for profile in design[0]['profiles']:
        for k in [winner,*aux_labels(winner)]:
            z=quality_deltas(g,ev,k,'v9e',profile)
            checks.append(dict(**z,comparison='candidate' if k==winner else 'control'))
    table(out/'derived/quality.csv',checks)
    if not deep:equivalent(out/'derived',src/'derived')
    return g,ev

def nreport(out,src,stage,winner,deep,keep):
    design=panel(stage,winner)
    policy=WithControls()
    g,ev=controlled(src,out,design,policy,winner,deep)
    if keep:
        need(deep,'acquisition')
        publish(src,out,D/stage,design)
        if stage=='N2':archive_bench(src/'native',D/stage/'native',out/'native')

def fixed_history(out,src,deep,keep):
    k=nomination();design=panel('N2',k);policy=WithControls()
    dest=D/'N2h';base=D/'N2/derived'
    params={v:policy.frozen(v) for v in [k,*aux_labels(k)]}
    stats=quality(src,out,design,policy,k,None if deep else dest,params)
    v=next(x for x in stats if (x['host'],x['label'],x['ref'])==('v9e',k,'v9e'))
    lag_diff=defaultdict(dict)
    for r in records(out/'derived','history_lag'):
        if r['host']=='v9e':lag_diff[r['lag']][r['label']]=float(r['loss_game'])
    worst=max(by[k]-by['v9e'] for by in lag_diff.values())
    need(len(lag_diff)==3,'lag grid')
    received=next(r for r in records(base,'quality') if r['label']==k)
    fields='games wins ref_wins classes E2 continued_bad'.split()
    z={f:int(received[f]) for f in fields}
    for f in ('label','profile','ref'):z[f]=received[f]
    for f in ('win_delta','cover_delta','soft_delta','worst_lag','top'):z[f]=float(received[f])
    flags=criteria(z,v['regret_delta']<0 and worst<=.005+1e-12,tier=-.03)
    flags.update(regret_delta=v['regret_delta'],worst_regret_change=worst)
    # Keep operational qualification and calibrated statistical evidence distinct.
    tests=list(records(base,'tests'))
    for b in ['v9e',equal_method(k)]:
        a=next(r for r in tests if r['ref']==b and r['test']=='Wilcoxon' and r['metric']=='win')
        p=next(r for r in records(base,'pairs') if r['label']==k and r['ref']==b)
        flags['win_evidence_vs_'+b]=float(p['win_lo'])>0 and float(a['holm'])<.05
    decision=out/'decision.json';write(decision,flags)
    if keep:
        need(deep,'new observations');deposit3(out,dest)
        shutil.copyfile(decision,dest/'decision.json')
    elif not deep:require_equal(load(dest/'decision.json'),flags,'independent criteria')
    print('N2 evaluation',flags,flush=True)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=['collect','report','history']);p.add_argument('stage',choices=['N2','NX'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();k=nomination()
    if a.mode=='collect':acquire(a.out.resolve(),panel(a.stage,k),WithControls())
    elif a.mode=='report':nreport(fresh(a.out),a.source or D/a.stage,a.stage,k,bool(a.source),a.keep)
    else:
        need(a.stage=='N2','only N2')
        fixed_history(fresh(a.out),a.source or D/'N2',bool(a.source),a.keep)
