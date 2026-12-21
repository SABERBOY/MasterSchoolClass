"""Descriptive C1x follow-up. Observed reduction and nearest-charge combinations in each source training fold."""
from source_folds import *

def followup(out,keep):
    rows,ids,x,extra,u,won=inputs()
    predictions=list(records(DEST,'predictions'))
    require_equal([r['case_id'] for r in predictions],[r['case_id'] for r in rows],'one prediction per opportunity')
    masks={};examples=[]
    fold=np.array([int(v['fold']) for v in predictions])
    prof=np.array([s[0] for s in ids])
    joint=[tuple(map(int,s[:2])) for s in extra]
    for m in TRAIN_MAPS:
        part='Drop'+str(TRAIN_MAPS.index(m))
        for j in range(4):
            train=(fold!=j)&(prof!=m)
            fit={joint[t] for t in np.flatnonzero(train)}
            strength,charges=map(set,zip(*fit))
            for i in np.flatnonzero((prof==m)&(fold==j)):
                a,b=joint[i]
                masks[i]='pair_seen' if (a,b) in fit else 'pair_absent' if a in strength and b in charges else 'single_absent'
                if masks[i]=='pair_absent':
                    need(a in strength and b in charges and (a,b) not in fit,'support gap')
            r=next(v for v in records(DEST,'fits') if v['split']==part and v['label']=='Resource' and int(v['fold'])==j)
            require_equal(int(r['n']),int(train.sum()),'same training sample')
            examples.append(dict(profile=m,fold=j,fit_rows=int(train.sum()),unique=len(fit),
                       observed=' '.join(f'{g}/{c}' for g,c in sorted(fit))))
    require_equal(set(masks),set(range(len(rows))),'one category per opportunity')
    outrows=[]
    weights=mass(ids)
    for m in TRAIN_MAPS:
        sel=prof==m
        split=variants(m)
        for label in DIRECT:
            def loss(names):
                return np.mean([u.max(1)-u[np.arange(len(rows)),[int(r[label+'_'+s]) for r in predictions]] for s in names],0)
            base=loss(split['seen_four']);absent=loss(split['unseen_four'])
            summaries=[]
            for group in ('pair_seen','pair_absent','single_absent'):
                mask=sel & np.asarray([masks[i]==group for i in range(len(rows))])
                w=weights[mask];den=w.sum()
                r=dict(profile=m,label=label,support=group,cases=int(mask.sum()),mass=float(den/weights[sel].sum()),
                    seen=float(w@base[mask]/den) if den else None,absent=float(w@absent[mask]/den) if den else None,
                    contribution=float(w@(absent-base)[mask]/weights[sel].sum()))
                outrows.append(r);summaries.append(r)
            s={v['view']:float(v['regret']) for v in records(DEST,'by_map') if v['label']==label and v['profile']==m}
            need(abs(sum(r['mass'] for r in summaries)-1)<1e-9,'coverage')
            need(abs(sum(r['contribution'] for r in summaries)-s['unseen_four']+s['seen_four'])<1e-9,'additive components')
    table(out/'joint.csv',outrows);table(out/'training.csv',examples)
    release(out,P/'source_support',keep)
    print('COMPLETE source support',Counter(masks.values()),now())
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();followup(fresh(a.out),a.keep)
