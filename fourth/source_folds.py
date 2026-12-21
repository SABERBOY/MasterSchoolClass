"""C1x. Diagnostic cross-fitting on the already observed source branch panel only."""
import os
# Keep BLAS reductions reproducible across review machines.
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['MKL_NUM_THREADS']='1'
from c_fit import *
import hashlib
import numpy as np

FIRST=1041000
DEST=P/'C1x'
VIEWS=('all_five','seen_four','unseen_four','unseen_geometry')
SPLITS={'Full':(),**{f'Drop{i}':(m,) for i,m in enumerate(TRAIN_MAPS)},'NewCoordinates':OLD}
EXTRA_USED={'Multi':0,'Resource':5,'Spatial':7}
REPORT=('regret','utility','win','changed','best','outside','fallback')
def mass(v):
    counts=Counter(v)
    groups=Counter((m,c) for m,c,e in counts)
    w=np.array([1./(len(groups)*groups[m,c]*counts[m,c,e]) for m,c,e in v])
    need(len(groups)>0 and abs(w.sum()-1.)<1e-10 and min(w)>0,'group mass')
    require_equal({k[1] for k in groups},set(TRAINERS),'sources')
    require_equal(len(groups),2*len({k[0] for k in groups}),'two collectors per map')
    return w

def variants(profile):
    drop='Drop'+str(TRAIN_MAPS.index(profile))
    return dict(all_five=['Full'],seen_four=[key for key in SPLITS if key.startswith('Drop') and key!=drop],
               unseen_four=[drop],unseen_geometry=['NewCoordinates' if profile in OLD else drop])

def inputs():
    base=P/'C1/derived'
    rows=[x for x in records(base,'potential') if int(x['usable'])]
    require_equal(len(rows),load(base/'coverage.json')['usable'],'eligible only')
    assert_input(rows)
    x=matrices(rows,OBS);extra=matrices(rows,EXTRA)
    u=matrices(rows,['u_'+z for z in TAGS]);won=matrices(rows,['win_'+z for z in TAGS])
    ids=[(r['profile'],r['collector'],r['episode']) for r in rows]
    # Audit the common weight calculation on the full panel before refitting.
    require_equal(weighting(rows)[0].tolist(),mass(ids).tolist(),'same declared weights')
    return rows,ids,x,extra,u,won

def assert_input(rows):
    need(len({r['case_id'] for r in rows})==len(rows),'unique eligible opportunities')
    require_equal({int(r['scene']) for r in rows},set(range(FIRST,FIRST+32)),'source openings')
    require_equal({r['profile'] for r in rows},set(TRAIN_MAPS),'source maps only')

def cross(rows,ids,x,extra,u):
    target=u-u.mean(1,keepdims=True)
    encoded={k:full_features(x,extra,k) for k in DIRECT}
    choices={};off={};ledger=[];models={}
    full=pick(predict(locked()[S0],x,None))
    active=x[:,5]>=0
    for label in DIRECT:
        for group in SPLITS:
            choices[label,group]=np.full(len(ids),-1,dtype=np.int8)
            off[label,group]=np.full(len(ids),False)
    scene=np.array([int(r['scene']) for r in rows])
    fold=(scene-FIRST)//8
    layout=np.array([r['profile'] for r in rows])
    for j in range(4):
        val=(fold==j);hold=set(scene[val])
        require_equal(hold,set(range(FIRST+8*j,FIRST+8*(j+1))),'same eight openings')
        for group,dropped in SPLITS.items():
            train=(fold!=j)&~np.isin(layout,list(dropped))
            need(not np.any(train&val) and not set(scene[train])&hold,'all replicas outside fold')
            require_equal(set(scene[train]),set(range(FIRST,FIRST+32))-hold,'24 training scenes')
            keep=set(TRAIN_MAPS)-set(dropped)
            require_equal(set(layout[train]),keep,'only allowed maps')
            idx=np.flatnonzero(train)
            weight=mass([ids[i] for i in idx])
            train_id=hashlib.sha256('\n'.join(rows[i]['case_id'] for i in idx).encode()).hexdigest()
            for k in DIRECT:
                scalar=encoded[k];a=EXTRA_USED[k]
                h=fit_model('State','ridge01',scalar[train],target[train],weight)
                tag=f'F{j}-{group}-{k}'
                models[tag]=h
                y=pick(raw_fit(scalar[val],h))
                choices[k,group][val]=np.where(active[val],y,full[val])
                lo=extra[train,:a].min(axis=0);hi=extra[train,:a].max(axis=0)
                outside=np.any((extra[val,:a]<lo)|(extra[val,:a]>hi),axis=1)
                off[k,group][val]=outside
                ledger.append(dict(fold=j,model=tag,label=k,split=group,excluded=' '.join(dropped),
                    test_start=FIRST+8*j,test_end=FIRST+8*j+7,maps=len(keep),scenes=24,n=len(idx),
                    held=int(val.sum()),training_ids=train_id,mass=float(weight.sum()),
                    parameters=len(h['linear']),extra_min=' '.join(map(str,lo)),extra_max=' '.join(map(str,hi))))
        print('FOLD',j,len(ledger),now(),flush=True)
    require_equal((len(choices),len(ledger),len(models)),(21,84,84),'all hypotheses')
    need(all(min(v)>=0 and max(v)<5 for v in choices.values()),'all fold predictions')
    return choices,off,fold,models,ledger

def evaluate(rows,ids,x,u,won,choices,off,fold):
    n=len(ids);i=np.arange(n)
    output=[];by_fold=[];macro=[]
    profile=np.asarray([z[0] for z in ids])
    best=u.max(1)
    def stats(label,splits):
        v=[]
        for sp in splits:
            pred=choices[label,sp]
            target=u[i,pred]
            v.append(np.column_stack([best-target,target,won[i,pred],pred!=choices[label,'Full'],
                                      target==best,off[label,sp],x[:,5]<0]))
        return np.mean(v,0)
    weights=mass(ids)
    def report(idx,arr):
        sub=weights[idx]/sum(weights[idx])
        return dict(n=int(sum(idx)),mass=float(weights[idx].sum()),
                    **dict(zip(REPORT,map(float,sub@arr[idx]))))
    for label in DIRECT:
        per={key:np.zeros((n,len(REPORT))) for key in VIEWS}
        for m in TRAIN_MAPS:
            mask=profile==m
            need(abs(weights[mask].sum()-.2)<1e-9,'balanced configurations')
            for view,splits in variants(m).items():
                grid=stats(label,splits)
                per[view][mask]=grid[mask]
                row=dict(label=label,profile=m,view=view,replicates=len(splits))
                output.append(dict(**row,**report(mask,grid)))
                for j in range(4):
                    by_fold.append(dict(**row,fold=j,**report(mask&(fold==j),grid)))
        for view in VIEWS:
            one=dict(label=label,view=view,**report(np.ones(n,dtype=bool),per[view]))
            for field in REPORT:
                need(abs(one[field]-mean(r[field] for r in output if r['label']==label and r['view']==view))<1e-9,'map macro')
            macro.append(one)
    return output,by_fold,macro

def run(out,keep):
    rows,ids,x,extra,u,won=inputs()
    choices,off,fold,models,ledger=cross(rows,ids,x,extra,u)
    output,by_fold,macro=evaluate(rows,ids,x,u,won,choices,off,fold)
    table(out/'predictions.csv',[dict(case_id=row['case_id'],fold=int(fold[i]),
        **{k+'_'+s:int(v[i]) for (k,s),v in choices.items()},
        **{k+'_'+s+'_outside':int(v[i]) for (k,s),v in off.items() if k!='Multi'})
        for i,row in enumerate(rows)])
    table(out/'by_map.csv',output);table(out/'by_fold.csv',by_fold);table(out/'macro.csv',macro)
    table(out/'fits.csv',ledger);write(out/'models.json',models)
    meta=dict(usable=len(rows),folds=4,groups=7,train=24,validation=8,heads=len(models),predictions=len(choices)*len(rows),
        labels=list(TAGS),diagnostic=True,additional_games=0,additional_branches=0,additional_calls=0,
        source=normhash(P/'C1/derived/potential.csv'),coefficients=normhash(out/'models.json'))
    write(out/'design.json',meta)
    release(out,DEST,keep)
    print('COMPLETE C1x',meta,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.keep)
