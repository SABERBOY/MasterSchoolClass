"""C5. Arithmetic with the standard library on the independently recovered Unity outcomes.
No design or estimator implementation is imported from the main analysis."""
from raw_check4 import P,ROOT,ArgumentParser,Path,Counter,defaultdict,readcsv,table,check,same,close,norm,fsum
from itertools import product
from statistics import fmean

INPUT=P/'independent'
TARGET=INPUT/'C5'
KEYS=('StateLikeFusion','State','HardS','StrongS','GuardS','Multi','Resource','Spatial')
S0,S1,H,T,G,M,R,X=KEYS
TESTS=((G,S0),(G,S1),(G,H),(G,T),(X,M),(X,R),(X,S0),(X,S1),(R,M),(H,S0),(T,S0),(S1,S0))
COMBOS=('p4d90','p4d55','p16d90','p16d55')
GEO='ABCDEFGHIJKLMNOPQRSTUVWXY'
CUTS=(('seed',('17','43','97')),('opponent',('Aggressive','Evasive','Balanced','Counter')),('lag',('5','15','30')))
ALL=list(product(map(str,range(1043100,1043124)),*(v for k,v in CUTS)))
AXES={('all','all'):ALL}
for i,(k,values) in enumerate(CUTS,1):
    for w in values:AXES[k,w]=[t for t in ALL if t[i]==w]
FIELDS=('wins','other','gain','loss','identical','net','n')

def index(shard,spawn):
    stage='C5'+str(shard)
    sets=defaultdict(dict);tallies=defaultdict(Counter)
    levels='A' if not shard else GEO[4*shard-3:4*shard+1]
    for r in readcsv(INPUT/stage,'ledger'):
        same(r['stage'],stage,'shard')
        cell=r['profile'],r['label']
        v=sets[cell];t=(r['scene'],r['seed'],r['opponent'],r['lag'])
        same(spawn.setdefault(t[0],r['layout']),r['layout'],'identical initial geometry of pawns')
        check(t not in v,'repeated condition')
        w=int(r['wins']);v[t]=w,float(r['advantage']),r['digest']
        for k in ('issued','wins','executed','proposal_steps','E1','E2','eligible','invocations','tokens','continued_bad'):
            tallies[cell][k]+=int(r[k])
    required=set(product((a+'Field'+l for a in COMBOS for l in levels),KEYS))
    same(sets.keys(),required,'cell grid')
    combinations=set(ALL)
    for key,d in sets.items():
        same(d.keys(),combinations,'all openings and 36 rows per opening')
        same(sum(tallies[key][k] for k in ('invocations','tokens','E2','continued_bad')),0,'no inference or E2')
    return sets,tallies

def gains(data,a,b,idx):
    x,y=data[a],data[b]
    net=gain=loss=left=right=equal=0;delta=[]
    for t in idx:
        (w,u,l),(r,v,m)=x[t],y[t]
        left+=w;right+=r;net+=w-r;equal+=l==m;gain+=w>r;loss+=r>w;delta.append(u-v)
    same(net,gain-loss,'net wins')
    return dict(wins=left,other=right,gain=gain,loss=loss,identical=equal,net=net,n=len(idx),delta=net/len(idx),score=fmean(delta))

def metrics(rows):
    # A pair has the same 864 denominators at every resource setting.
    a,b,c,d=rows
    return dict(all=fmean(rows),cap4_d90=a,cap4_d55=b,cap16_d90=c,cap16_d55=d,
                strong4=b-a,strong16=d-c,capacity90=c-a,capacity55=d-b,
                capacity=fmean([c,d])-fmean([a,b]),strong=fmean([b,d])-fmean([a,c]),interaction=(d-b)-(c-a))

def macro(out,means):
    derived=[]
    for x in readcsv(P/'C5','bootstrap'):
        k,b=x['label'],x['ref'];m=x['metric'];s=x['setting'];part=x['part']
        vals=[]
        for g in GEO:
            q=[means[c+'Field'+g,k,m]-(means[c+'Field'+g,b,m] if b else 0) for c in COMBOS]
            vals.append(metrics(q)[s])
        y={'held':vals[1:],'anchor':[vals[0]],'shift':[v-vals[0] for v in vals[1:]]}[part]
        for c,w in [('delta',fmean(y)),('layout_min',min(y)),('layout_max',max(y))]:close(w,x[c],c)
        for name in ('cross','layout','scene'):check(float(x[name+'_lo'])<=float(x[name+'_hi']),'interval order')
        if part=='anchor':
            for suffix in ('lo','hi'):
                close(x['layout_'+suffix],y[0],'anchor location')
                close(x['scene_'+suffix],x['cross_'+suffix],'anchor with fixed coordinates')
        derived.append(dict(label=k,ref=b,metric=m,part=part,setting=s,estimate=fmean(y),minimum=min(y),maximum=max(y)))
    same((len(derived),len({tuple(list(r.values())[:5]) for r in derived})),(1440,1440),'macro evidence')
    table(out/'estimates.csv',derived)

def stability(out,means):
    entries=[]
    for x in readcsv(P/'C5','stability'):
        k,b=x['label'],x['ref'];name=x['scope'];part=x['part']
        def net(g,c):
            m=c+'Field'+g
            return round(864*means[m,k,'win'])-(round(864*means[m,b,'win']) if b else 0)
        parts=[z for z in COMBOS if name in ('conditions','geometry') or name[1:]==z[1:]]
        v=[]
        for g in GEO[1:]:
            row=[net(g,c)-(net('A',c) if part=='shift' else 0) for c in parts]
            v.extend(row if name=='conditions' else [sum(row)])
        denom=3456 if name=='geometry' else 864
        fields=dict(n=len(v),denominator=denom,positive=sum(y>0 for y in v),same=v.count(0),negative=sum(y<0 for y in v),
                    below=sum(y*50< -denom for y in v))
        for c,w in fields.items():same(int(x[c]),w,c)
        for c,w in [('mean',fmean(v)),('maximum',max(v)),('minimum',min(v))]:close(x[c],w/denom,c)
        entries.append(dict(label=k,ref=b,scope=name,part=part,**fields))
    same(len(entries),240,'stability checks')
    table(out/'counts.csv',entries)

def work(out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'audit path')
    out.mkdir(parents=True)
    grid={(x['profile'],x['label'],x['ref'],x['axis'],x['level']):x for x in readcsv(P/'C5','grid')}
    overview={(x['profile'],x['label']):x for x in readcsv(P/'C5','methods')}
    same((len(overview),len(grid)),(800,13200),'published grid')
    spawn={};means={};receipts=[]
    for u in range(7):
        data,total=index(u,spawn)
        checks=0;points=0
        for cell,stats in total.items():
            r=overview.pop(cell)
            for k,v in stats.items():
                if k!='invocations':same(v,int(r[k]),k)
            same(int(r['calls']),0,'no live questions')
            a=means[cell[0],cell[1],'advantage']=fmean(t[1] for t in data[cell].values())
            w=means[cell[0],cell[1],'win']=stats['wins']/864
            close(a,r['mean_advantage'],'terminal')
            close(w,r['win_fraction'],'fraction')
            points+=len(data[cell])
        for profile in sorted({c[0] for c in data}):
            for k,b in TESTS:
                for (axis,level),indices in AXES.items():
                    row=grid.pop((profile,k,b,axis,level))
                    derived=gains(data,(profile,k),(profile,b),indices)
                    for f in FIELDS:same(derived[f],int(row[f]),f)
                    for f in ('delta','score'):close(derived[f],row[f],f)
                    checks+=1
        receipts.append(dict(stage='C5'+str(u),games=points,cells=len(data),strata=checks,
                   ledger=norm(INPUT/('C5'+str(u))/'ledger.csv')))
        print('AUDIT',u,points,checks,flush=True)
        del data
    same((len(spawn),len(set(spawn.values())),len(grid),len(overview),sum(r['games'] for r in receipts)),(24,24,0,0,691200),'complete')
    table(out/'shards.csv',receipts);macro(out,means);stability(out,means)
    if keep:
        TARGET.mkdir()
        for x in out.glob('*.csv'):(TARGET/x.name).write_bytes(x.read_bytes())
    for x in out.glob('*.csv'):same(norm(x),norm(TARGET/x.name),x.name)
    print('COMPLETE standard library C5 independent point estimates, 691200 games, 13200 paired rows, 1440 macro checks, 240 stability rows')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();work(a.out.resolve(),a.keep)
