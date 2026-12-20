"""Supplementary checks of paired wall times, regrouped on a serial reference, and H3 release positions."""
from collections import Counter
import numpy as np
from lab3 import D,need,load,require_equal,records,table,summarize,savearchive,equivalent,fresh,ArgumentParser

def restore(out):
    pairs=list(records(D/'H3/derived','pairs'))
    totals=load(D/'H3/derived/summary.json')
    need(len(pairs)==totals['pairs']['n'],'full H3')
    def split(rs):
        counts=Counter((r['fast_tag']==r['original'],r['pause_tag']==r['original']) for r in rs)
        ready=Counter((int(r['fast_full']),int(r['pause_full'])) for r in rs)
        a=sum(int(r['different']) for r in rs)
        b=sum(r['pause']=='PausedStudent' and int(r['fast_full']) for r in rs)
        c=sum(r['pause']=='PausedStudent' and int(r['fast_full']) and r['fast_tag']!=r['pause_tag'] for r in rs)
        return dict(n=len(rs),agreements_both=counts[1,1],fast_only=counts[1,0],pause_only=counts[0,1],neither=counts[0,0],
                    full_both=ready[1,1],full_fast=ready[1,0],full_pause=ready[0,1],full_neither=ready[0,0],
                    missed=b,changed_miss=c,different=a)
    for r in pairs:r['moment']=min(5,int(r['ordinal']))
    window=[r for r in pairs if r['moment'] in (2,3)]
    rows=summarize(pairs,['moment'],split)
    for name,sub in [('window',window),('pairs',pairs)]:
        m=split(sub)
        for key in ['n','different','missed','changed_miss']:require_equal(m[key],totals[name][key],key)
        rows.append(dict(moment=name,**m))
    table(out/'recovery.csv',rows)
    print('H3 matched histories',rows[-1],flush=True)

def timings(out):
    src=D/'R2/derived'
    samples=list(records(src,'requests'))
    earlier=list(records(src,'comparisons'))
    r={};scenes=sorted({int(v['scene']) for v in samples})
    for v in samples:
        label=v['server']+'-'+v['mode']
        key=int(v['scene']),v['case'],int(v['reverse'])
        g=r.setdefault(label,{})
        need(key not in g,'unique question and pass')
        g[key]=v
    expected=['A-serial','A-concurrent','B-serial','B-concurrent']
    need(sorted(r)==sorted(expected) and len(scenes)==24,'complete conditions')
    keys=sorted(r[expected[0]])
    need(len(keys)==1728 and all(sorted(z)==keys for z in r.values()),'pair universe')
    need(len({k[:2] for k in keys})==864 and set(Counter(k[0] for k in keys).values())=={72},'scene balance')
    draw=np.random.default_rng(93757).integers(0,24,(10000,24))
    weights=np.vstack([np.bincount(x,minlength=24) for x in draw])
    data=[];separate=[]
    for i,ref in enumerate(expected):
        for label in expected[i+1:]:
            def pair(z):return np.array([float(r[z][k]['ms']) for k in keys])
            x=pair(label);y=pair(ref)
            a=weights@x.reshape(24,72).sum(axis=1)
            b=weights@y.reshape(24,72).sum(axis=1)
            # Direct recomputation avoids inverting percentile endpoints in the published direction.
            def record(x,y):
                return dict(n=len(x),faster=int((x<y).sum()),equal=int((x==y).sum()),delta_ms=float((x-y).mean()),
                     median_delta_ms=float(np.median(x-y)),saving=float(1-x.sum()/y.sum()))
            effect=record(x,y)
            target,=[v for v in earlier if {v['label'],v['ref']}=={label,ref}]
            u,v,aa,bb=(x,y,a,b) if label==target['label'] else (y,x,b,a)
            z=record(u,v)
            for name in ['n','faster','delta_ms','median_delta_ms','saving']:
                need(abs(z[name]-float(target[name]))<1e-9,'aggregate '+name)
            for k,old in zip(('saving_lo','saving_hi'),np.percentile(1-aa/bb,[2.5,97.5])):
                need(abs(float(target[k])-old)<1e-9,'interval '+k)
            lo,hi=np.percentile(1-a/b,[2.5,97.5])
            l,h=np.percentile((a-b)/len(x),[2.5,97.5])
            data.append(dict(label=label,ref=ref,**effect,saving_lo=lo,saving_hi=hi,delta_lo=l,delta_hi=h))
            for reverse in (0,1):
                select=np.array([k[2]==reverse for k in keys])
                separate.append(dict(label=label,ref=ref,reverse=reverse,**record(x[select],y[select])))
    table(out/'wait.csv',data)
    table(out/'by_pass.csv',separate)
    print('R2 checked',len(data),'pairs of methods',len(keys),'per pair',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'endpoint_checks'
    restore(out);timings(out)
    if a.keep:
        need(not dest.exists(),'new archive')
        savearchive(out,dest)
    equivalent(out,dest)
