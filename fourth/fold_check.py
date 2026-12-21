"""C1x independent audit. Read observed end states and reevaluate all folded regressions without NumPy."""
from common_check import INPUT,XTRA,reg,best
from raw_check4 import same,check,close,norm,P,ROOT,readcsv,table,jsonfile
from pathlib import Path
from collections import defaultdict,Counter
from statistics import fmean
from argparse import ArgumentParser
from math import fsum
import hashlib,shutil

LIVE=P/'C1x'
PLACES=['p16d90','base','thin','p8d75Inner','p4d70Bend']
PICKS=['Surround','Push','Flank','Hold','Retreat']
GROUPS=['Full']+['Drop'+str(i) for i in range(5)]+['NewCoordinates']
FIELDS=['regret','utility','win','changed','best','outside','fallback']
DIMS={'Multi':0,'Resource':5,'Spatial':7}

def prepare():
    bounds={}
    fits=list(readcsv(LIVE,'fits'))
    coefs=jsonfile(LIVE/'models.json')
    rows={}
    for v in readcsv(P/'C1/derived','potential'):
        if int(v['usable']):
            x=[float(v[k])/w for k,w in zip(INPUT,[500,500,5,5,20,6,100,8])]
            x+=[x[0]-x[1],x[2]-x[3]]
            e=[float(v[k]) for k in XTRA]
            g=x+[a/b for a,b in zip(e,[50,16,6,5,5,100,100])]
            key=v['case_id'];fold=(int(v['scene'])-1041000)//8
            check(key not in rows and 0<=fold<4,'training structure')
            rows[key]=(v['profile'],v['collector'],v['episode'],fold,e,g)
    same((len(fits),len(coefs)),(84,84),'parameter set')
    indices={(int(z['fold']),z['model']):z for z in fits}
    for j in range(4):
        for group in GROUPS:
            skip=[] if group=='Full' else PLACES[:3] if group=='NewCoordinates' else [PLACES[int(group[-1])]]
            training=[k for k,(m,_,_,f,_,_) in rows.items() if m not in skip and j!=f]
            vals=[rows[k][4] for k in training]
            low=list(map(min,zip(*vals)));high=list(map(max,zip(*vals)))
            bounds[j,group]=low,high
            digest=hashlib.sha256('\n'.join(training).encode()).hexdigest()
            for label,n in DIMS.items():
                tag=f'F{j}-{group}-{label}'
                z=indices[j,tag]
                same((int(z['n']),z['training_ids']),(len(training),digest),'only independent training opens')
                same([float(x) for x in z['extra_min'].split()],low[:n],'source minima')
                same([float(x) for x in z['extra_max'].split()],high[:n],'source maxima')
                same((coefs[tag]['prior'],len(coefs[tag]['linear'])),(0.,(n+11)*(n+12)//2),'fixed head')
    outcomes=defaultdict(dict)
    for seed in (17,43,97):
        for v in readcsv(P/f'C1/forks/s{seed}/first','endings'):
            k=v['case_id']
            if k not in rows:continue
            check(not int(v['invalid_steps']) and v['tag'] not in outcomes[k],'valid unique posture')
            won=int(v['result']=='1')
            u=.65*won+.35*(.5+min(500,max(-500,float(v['final_score'])))/1000)
            outcomes[k][v['tag']]=won,u
    same(set(outcomes),set(rows),'all selected outcomes')
    return rows,bounds,coefs,outcomes

def statistics(data):
    # First compute one mean per game, then one per collector, and finally one per map.
    games=defaultdict(list)
    for role,game,v in data:games[role,game].append(v)
    by=defaultdict(list)
    for (role,_),v in games.items():by[role].append(list(map(fmean,zip(*v))))
    same(set(by),{'SnapRule','LocalMix'},'both collectors')
    a=[list(map(fmean,zip(*v))) for v in by.values()]
    return list(map(fmean,zip(*a)))

def evaluate(rows,bounds,coefs,outcomes):
    fallback=jsonfile(P/'replacement/heads.json')['State']['linear']
    summary=defaultdict(list);predictions=0
    for item in readcsv(LIVE,'predictions'):
        uid=item['case_id'];m,c,ep,f,e,g=rows.pop(uid)
        same(int(item['fold']),f,'held opening fold')
        orig=PICKS.index(best(reg(g[:10],fallback))) if g[5]<0 else None
        j=PLACES.index(m);a='Drop'+str(j)
        sources={'all_five':['Full'],'seen_four':[s for s in GROUPS[1:6] if s!=a],
                 'unseen_four':[a],'unseen_geometry':['NewCoordinates' if j<3 else a]}
        actual=outcomes[uid]
        same(set(actual),set(PICKS+['Rule']),'every end state')
        optimum=max(actual[t][1] for t in PICKS)
        for label,n in DIMS.items():
            results={}
            for group in GROUPS:
                name=label+'_'+group
                model=coefs['F'+str(f)+'-'+group+'-'+label]['linear']
                direct=orig if orig is not None else PICKS.index(best(reg(g[:10+n],model)))
                same(int(item[name]),direct,'individual choice '+uid+' '+name)
                lo,hi=bounds[f,group]
                beyond=any(e[i]<lo[i] or e[i]>hi[i] for i in range(n))
                if n>0:same(int(item[name+'_outside']),int(beyond),'training support')
                won,u=actual[PICKS[direct]]
                results[group]=[optimum-u,u,won,int(direct!=int(item[label+'_Full'])),int(u==optimum),int(beyond),int(orig is not None)]
                predictions+=1
            for view,splits in sources.items():
                mean=list(map(fmean,zip(*(results[s] for s in splits))))
                summary[label,m,view].append((c,ep,mean))
        if predictions%105000==0:print('CHECKED',predictions,flush=True)
    check(not rows,'unmatched decisions')
    return {k:statistics(v) for k,v in summary.items()},predictions

def run(out,keep):
    check(out.is_relative_to(ROOT/'tmp') or out.is_relative_to(ROOT/'runs'),'review directory')
    out.mkdir(parents=True)
    report=jsonfile(LIVE/'design.json')
    values,n=evaluate(*prepare())
    same(n,report['predictions'],'all predicted labels')
    seen=set()
    for row in readcsv(LIVE,'by_map'):
        k=row['label'],row['profile'],row['view']
        check(k not in seen,'unique map contrast');seen.add(k)
        for t,z in zip(FIELDS,values[k]):close(row[t],z,'per map '+t)
    same(seen,set(values),'all source comparisons')
    lines=[]
    for row in readcsv(LIVE,'macro'):
        k,b=row['label'],row['view']
        rerun=[values[k,m,b] for m in PLACES]
        macro=dict(zip(FIELDS,map(fmean,zip(*rerun))))
        for t,z in macro.items():close(row[t],z,'macro '+t)
        lines.append(dict(label=k,view=b,**macro))
    same((len(values),len(lines)),(60,12),'source grid')
    table(out/'means.csv',lines)
    ref=P/'independent/C1x'
    if keep:
        ref.mkdir(parents=True);shutil.copyfile(out/'means.csv',ref/'means.csv')
    same(norm(out/'means.csv'),norm(ref/'means.csv'),'independent measures')
    print('COMPLETE source folds',n,len(values),len(lines))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(a.out.resolve(),a.keep)
