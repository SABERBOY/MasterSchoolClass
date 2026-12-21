"""Standard-library C7 replication from the independent per-game ledgers."""
from raw_check4 import P,ROOT,signed_probability,check,same,close,table,readcsv,jsonfile,norm,ArgumentParser
from collections import Counter,defaultdict
import shutil
from pathlib import Path

LAYOUTS={'p16d90Delta':1,'p16d55Delta':1,'p16d90Deep':2,'p6d70Stagger':2}
MAPS={'base','p16d90','thin',*LAYOUTS}
PAIRED=[('MapF','Fusion'),('GuardMapF','GuardF'),('GuardMapF','MapF'),
        ('GuardMapF-GuardF','MapF-Fusion'),('MapF','Spatial'),('GuardMapF','GuardS'),('GuardMapF','Spatial')]

def replay_tests(counts,totals,conclusions,poster,clusters):
    same(set(counts),{'MapF','GuardMapF','Fusion','GuardF','GuardS','Spatial'},'six labels')
    same([(x['label'],x['ref']) for x in poster],PAIRED,'seven prescribed contrasts')
    vectors={}
    per_map=[]
    for i,(arm,ref) in enumerate(PAIRED):
        if i==3:
            vectors[arm,ref]=[a-b for a,b in zip(vectors[PAIRED[1]],vectors[PAIRED[0]])]
            continue
        v=Counter()
        for m in sorted(MAPS):
            diff=0
            for s in range(1043000,1043032):
                net=counts[arm][m,s]-counts[ref][m,s]
                if m in LAYOUTS:v[s]+=net*LAYOUTS[m]
                diff+=net
            per_map.append(dict(label=arm,ref=ref,profile=m,net=diff,delta=diff/1152))
        vectors[arm,ref]=[t/216 for _,t in sorted(v.items())]
    rows=[]
    for x in poster:
        pair=(x['label'],x['ref'])
        v=vectors[pair]
        same(len(v),32,'panel size')
        for j,val in enumerate(v):
            close(val,clusters[(*pair,1043000+j)],'per-opening effect')
        d=sum(v)/32;p,n=signed_probability(v)
        close(x['delta'],d,'effect');close(x['p'],p,'signed probability')
        same(int(x['nonzero']),n,'effective clusters')
        rows.append(dict(label=pair[0],ref=pair[1],nonzero=n,delta=d,p=p))
    for x,r in zip(poster,rows):
        h=min(1.,max(t['p']*sum(u['p']>=t['p'] for u in rows) for t in rows if t['p']<=r['p']))
        sign=0
        if h<.05:
            if r['delta']>0 and float(x['lo'])>0:sign=1
            if r['delta']<0 and float(x['hi'])<0:sign=-1
        same(int(x['direction']),sign,'same decision');close(x['holm'],h,'Holm adjusted p')
        r.update(holm=h,direction=sign)
    for k,b in PAIRED[:2]:
        z=conclusions[k];mt=[r for r in per_map if r['label']==k and r['ref']==b]
        same(z['reference'],b,'text comparison')
        for u in mt:close(z['by_map'][u['profile']],u['delta'],'map effect')
        worst=min(u['net'] for u in mt);close(z['worst'],worst/1152,'minimum map')
        ok=next(r['direction'] for r in rows if (r['label'],r['ref'])==(k,b))==1
        same((z['positive'],z['invalid'],z['passed']),(ok,totals[k],ok and worst>=-23 and totals[k]==0),'rule')
    return rows,per_map

def run(out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'new audit directory')
    out.mkdir(parents=True)
    stage=P/'C7joint';dest=P/'independent/C7joint'
    counts=defaultdict(Counter);totals=Counter();seen=defaultdict(set);ids=defaultdict(set)
    for key,labels in [('C3real',{'Fusion','GuardF'}),('C3local',{'GuardS','Spatial'}),('C7',{'MapF','GuardMapF'})]:
        for r in readcsv(P/'independent'/key,'ledger'):
            k=r['label']
            if k not in labels:continue
            same(r['stage'],key,'source stage')
            cell=(int(r['scene']),int(r['seed']),r['opponent'],int(r['lag']),r['profile'])
            check(cell not in seen[k],'repeated game');seen[k].add(cell)
            ids[cell].add((r['episode'],r['layout']))
            counts[k][r['profile'],int(r['scene'])]+=int(r['wins'])
            totals[k]+=int(r['E2'])+int(r['continued_bad'])
    same(len(ids),8064,'unique conditions')
    check(all(len(x)==1 for x in ids.values()),'identical scene assignments')
    check(all(len(x)==8064 for x in seen.values()),'all paired')
    values={(r['label'],r['ref'],int(r['scene'])):float(r['delta']) for r in readcsv(stage,'clusters')}
    same(len(values),224,'all clusters')
    tests,maps=replay_tests(counts,totals,jsonfile(stage/'decision.json'),list(readcsv(stage,'tests')),values)
    lookup={(r['label'],r['ref'],r['profile']):r for r in readcsv(stage,'pairs')}
    same(len(lookup),42,'direct comparison table')
    for x in maps:
        y=lookup[x['label'],x['ref'],x['profile']]
        same(int(y['gain'])-int(y['loss']),x['net'],'net wins');close(y['win'],x['delta'],'effect')
    table(out/'tests.csv',tests);table(out/'maps.csv',maps)
    if keep:
        dest.mkdir(parents=True)
        for f in out.glob('*.csv'):shutil.copyfile(f,dest/f.name)
    for name in ('tests.csv','maps.csv'):same(norm(out/name),norm(dest/name),'independent values')
    print('COMPLETE C7 independent',len(ids)*6,len(tests),len(maps),flush=True)

if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('out',type=Path);parser.add_argument('--keep',action='store_true')
    a=parser.parse_args();run(a.out.resolve(),a.keep)
