"""C10 / C11. Independent paired tables and point estimates from the raw_check4 ledger.
Standard library only. The interval simulation is separately checked on synthetic panels.
"""
from field_check import INPUT,CUTS,FIELDS,gains
from raw_check4 import P,ROOT,Path,ArgumentParser,readcsv,jsonfile,table,signed_probability,norm,close,same,check
from collections import Counter,defaultdict
from itertools import product
from statistics import fmean

GEO='ABCDEFGHIJKLMNOPQRSTUVWXY'
COMBOS=('p2d85','p2d65','p10d85','p10d65')
OLD=('p16d90','base','thin','p16d90Delta','p16d55Delta','p16d90Deep','p6d70Stagger')
ARMS=('StateLikeFusion','State','StrongS','Resource','Spatial','Route')
S0,S1,T,R,X,Y=ARMS
TESTS=((Y,S1),(Y,R),(Y,T),(Y,X),(Y,S0),(R,S1),(X,R),(T,S1))
DIAGNOSTICS=TESTS+tuple((k,'') for k in ARMS)

def profiles(stage):
    if stage=='C10':return OLD
    i=int(stage[-1])
    subset='A' if not i else GEO[i*4-3:i*4+1]
    return tuple(c+'Range'+g for g in subset for c in COMBOS)

def frame(stage,spawn):
    base,n=(1043200,96) if stage=='C10' else (1043300,24)
    full=list(product(map(str,range(base,base+n)),*(v for k,v in CUTS)))
    axes={('all','all'):full}
    for j,(k,choices) in enumerate(CUTS,1):
        for s in choices:axes[k,s]=[q for q in full if q[j]==s]
    data=defaultdict(dict);sums=defaultdict(Counter)
    source=INPUT/stage
    for r in readcsv(source,'ledger'):
        same(r['stage'],stage,'shard')
        q=tuple(r[k] for k in ('scene','seed','opponent','lag'))
        same(spawn.setdefault(q[0],r['layout']),r['layout'],'fixed opening')
        key=r['profile'],r['label']
        check(q not in data[key],'no duplicate game')
        data[key][q]=int(r['wins']),float(r['advantage']),r['digest']
        for k in ('issued','wins','executed','E1','E2','invocations','tokens','continued_bad'):
            sums[key][k]+=int(r[k])
    same(data.keys(),set(product(profiles(stage),ARMS)),'full assignment')
    expected=set(full)
    for key,series in data.items():
        same(series.keys(),expected,'crossed panel')
        same(sums[key]['tokens']+sums[key]['invocations'],0,'local decision')
    return data,sums,axes

def base_effects(stage,data,sums,axes,overall,grid,means):
    for cell,z in sums.items():
        m,k=cell;x=overall.pop(cell)
        for a,v in z.items():
            if a in x:same(v,int(x[a]),a)
        n=len(data[cell])
        same(n,int(x['games']),'group count')
        means[m,k,'win']=z['wins']/n
        score=means[m,k,'score']=fmean(t[1] for t in data[cell].values())
        close(x['mean_advantage'],score,'advantage')
    count=0
    for index,m in enumerate(profiles(stage)):
        if stage=='C10':
            capacity=(96,96,2,96,96,96,36)[index]
            damage=(90,55,55,90,55,90,70)[index]
            geom=('old','old','old','1','1','2','3')[index]
        else:
            c,d=m.split('Range')[0][1:].split('d')
            capacity=6*int(c);damage=int(d);geom=str(GEO.index(m[-1]))
        if damage>80:same(data[m,Y],data[m,S1],'all weak routes reproduce S+')
        for k,b in TESTS:
            for (axis,level),idx in axes.items():
                row=grid.pop((m,k,b,axis,level))
                same((int(row['capacity_total']),int(row['damage']),row['geometry']),(capacity,damage,geom),'map identity')
                res=gains(data,(m,k),(m,b),idx)
                for f in FIELDS:same(res[f],int(row[f]),f)
                for f in ('delta','score'):close(res[f],row[f],f)
                count+=1
    return count

def compare_atlas(out,src,means,data):
    scenes={(r['label'],r['ref'],r['scene']):r for r in readcsv(src,'scenes')}
    stats={(r['label'],r['ref']):r for r in readcsv(src,'tests')}
    same((len(scenes),len(stats)),(768,8),'all atlas tests')
    results=[]
    for k,b in TESTS:
        a=[];u=[]
        # 3 equal locations, with the two Delta conditions at half weight.
        for s in map(str,range(1043200,1043296)):
            idx=list(product([s],*(v for h,v in CUTS)))
            diff=[gains(data,(m,k),(m,b),idx) for m in OLD[3:]]
            def average(field):
                x,y,z,t=[d[field] for d in diff]
                return fmean([fmean([x,y]),z,t])
            r=scenes.pop((k,b,s))
            a.append(average('delta'));u.append(average('score'))
            close(a[-1],r['win'],'scene win');close(u[-1],r['score'],'scene advantage')
        r=stats[k,b];prob,n=signed_probability(a)
        minimum=[round(means[m,k,'win']*3456)-round(means[m,b,'win']*3456) for m in OLD]
        worst=OLD[minimum.index(min(minimum))]
        below=sum(v*50< -3456 for v in minimum)
        same((int(r['scenes']),int(r['nonzero']),r['worst'],int(r['below'])),(96,n,worst,below),'support')
        res=dict(label=k,ref=b,nonzero=n,delta=fmean(a),score=fmean(u),p=prob,min7=min(minimum)/3456,below=below,worst=worst)
        for h in ('delta','score','min7'):close(res[h],r[h],h)
        same(prob,float(r['p']),'exact sign rank')
        results.append(res)
    lim=0.
    for j,e in enumerate(sorted(results,key=lambda z:z['p'])):
        r=stats[e['label'],e['ref']]
        lim=max(lim,min(1.,e['p']*(8-j)))
        same(lim,float(r['holm']),'family of eight')
        low,high=float(r['lo']),float(r['hi'])
        check(low<=high,'percentile order')
        sign=int(lim<.05)*(int(low>0)-int(high<0))
        same(int(r['direction']),sign,'two criteria')
        e.update(holm=lim,direction=sign)
    table(out/'tests.csv',results)
    return results[0]['direction']==1,results[0]['below']==0,results[1]['direction']==1

def at_range(vals):
    a,b,c,d=vals
    return dict(all=fmean(vals),cap2_d85=a,cap2_d65=b,cap10_d85=c,cap10_d65=d,
        strong=(b+d-a-c)/2,capacity=(c+d-a-b)/2,interaction=a-b-c+d,
        strong2=b-a,strong10=d-c,capacity85=c-a,capacity65=d-b)

def compare_range(out,src,means):
    tests={(x['label'],x['ref'],x['metric'],x['setting'],x['part']):x for x in readcsv(src,'tests')}
    counts={(x['label'],x['ref'],x['scope']):x for x in readcsv(src,'stability')}
    same((len(tests),len(counts)),(1008,98),'C11 breadth')
    estimates=[];rows=[]
    for k,b in DIAGNOSTICS:
        for metric in ['win','score']:
            aggregates=defaultdict(list);nets={}
            for g in GEO:
                m=[c+'Range'+g for c in COMBOS]
                v=[means[p,k,metric]-(means[p,b,metric] if b else 0) for p in m]
                if g!='A' and metric=='win':nets.update((p,round(z*864)) for p,z in zip(m,v))
                for h,val in at_range(v).items():aggregates[h].append(val)
            for h,(base,*new) in aggregates.items():
                for part,w in [('anchor',[base]),('held',new),('shift',[z-base for z in new])]:
                    r=tests[k,b,metric,h,part]
                    close(fmean(w),r['delta'],'balanced mean')
                    for style in ['cross','scene','layout']:
                        check(float(r[style+'_lo'])<=float(r[style+'_hi']),'interval order')
                    if part=='anchor':
                        for side in ['_lo','_hi']:
                            close(r['layout'+side],base,'fixed geometry')
                            close(r['scene'+side],r['cross'+side],'anchor resample')
                    estimates.append(dict(label=k,ref=b,metric=metric,setting=h,part=part,estimate=fmean(w)))
            if metric!='win':continue
            for scope in ['all','weak','strong']+['q'+c[1:] for c in COMBOS]:
                v={m:t for m,t in nets.items() if scope=='all' or
                   (scope=='weak' and 'd85' in m) or (scope=='strong' and 'd65' in m) or
                   (scope.startswith('q') and m.startswith('p'+scope[1:]))}
                r=counts[k,b,scope];a=list(v.values())
                z=dict(n=len(v),denominator=864,positive=sum(j>0 for j in a),negative=sum(j<0 for j in a),
                       same=a.count(0),below=sum(j*50< -864 for j in a))
                for h,t in z.items():same(t,int(r[h]),h)
                for h,t in [('min',min(a)),('max',max(a)),('mean',fmean(a))]:close(t/864,r[h],h)
                same((min(v,key=v.get),max(v,key=v.get)),(r['worst'],r['best']),'extremes')
                rows.append(dict(label=k,ref=b,scope=scope,**z))
    table(out/'tests.csv',estimates);table(out/'counts.csv',rows)
    above=lambda ref:float(tests[Y,ref,'win','all','held']['cross_lo'])>0
    return above(S1),int(counts[Y,S1,'all']['below'])<=9,above(R)

def work(phase,out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'scratch directory')
    out.mkdir(parents=True)
    old=phase=='C10';src=P/(phase+'joint');target=INPUT/src.name
    meta=jsonfile(src/'summary.json')
    grid={(x['profile'],x['label'],x['ref'],x['axis'],x['level']):x for x in readcsv(src,'profiles')}
    groups={(x['profile'],x['label']):x for x in readcsv(src,'groups')}
    totals=Counter();spawn={};receipts=[];means={}
    for stage in (['C10'] if old else [f'C11{j}' for j in range(7)]):
        data,sums,axes=frame(stage,spawn)
        strata=base_effects(stage,data,sums,axes,groups,grid,means)
        n=sum(map(len,data.values()))
        for z in sums.values():totals.update(z)
        totals['games']+=n
        receipts.append(dict(stage=stage,games=n,rows=strata,ledger=norm(INPUT/stage/'ledger.csv')))
        print('CHECKED',stage,n,strata,flush=True)
        if not old:del data
    same((len(grid),len(groups),len(spawn),len(set(spawn.values())),totals['games']),
         (0,0,96,96,145152) if old else (0,0,24,24,518400),'unique support')
    for h in ('games','invocations','tokens','E2','continued_bad'):same(totals[h],meta[h],h)
    table(out/'shards.csv',receipts)
    first,coverage,extra=compare_atlas(out,src,means,data) if old else compare_range(out,src,means)
    safe=not (totals['E2'] or totals['continued_bad'])
    row=dict(first=first,coverage=coverage,safe=safe,qualifies=first and coverage and safe,better_than_resource=extra)
    for key,h in row.items():same(h,meta[key],key)
    table(out/'decision.csv',[dict(phase=phase,**row)])
    if keep:
        target.mkdir()
        for x in out.glob('*.csv'):(target/x.name).write_bytes(x.read_bytes())
    for x in out.glob('*.csv'):same(norm(x),norm(target/x.name),x.name)
    print('COMPLETE',phase,totals['games'],'independent matches',row)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('phase',choices=['C10','C11']);p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();work(a.phase,a.out.resolve(),a.keep)
