"""C9 independent verification. Only standard library, raw C8 responses, prefixes, endings and frozen parameters."""
from text_check4 import (P,ROOT,LABELS,INPUT,HELD,recorded,choose,ArgumentParser,Path,
                     jsonfile,readcsv,check,close,same,signed_probability,table,norm)
from math import fsum
from statistics import fmean
from collections import defaultdict
import shutil

ROOT9=P/'C9'
XTRA='guard_percent nearest_charge live_count blue_shelter red_shelter toward radial'.split()
PAIRS=[('Fusion','StateLikeFusion'),('Fusion','ProxyFusion'),('ResourceF','Resource'),
       ('MapF','Spatial'),('GuardF','GuardS'),('GuardMapF','GuardS'),('Spatial','Resource')]
CROSS=('MapF-ResourceF','Spatial-Resource')

def reg(x,coeff):
    expanded=[1.,*x]
    for j,u in enumerate(x):expanded.extend([u*v for v in x[j:]])
    same(len(expanded),len(coeff),'degree two')
    return [fsum(a*t for a,t in zip(expanded,terms)) for terms in zip(*coeff)]

def best(x):return LABELS[max(range(5),key=lambda i:round(x[i],10))]

def local(row,head):
    primary=[float(row[k]) for k in INPUT]
    b,r,_,_,gap,pad,swing,_=primary
    k='Distress' if b*100<r*65 or swing<=-30 else 'Lead' if b>r+70 else 'Approach' if gap>10 else (
       'Cover' if 0<=pad<3.6 else 'Close' if gap<5 else 'Mid')
    same(row['context'],k,'context')
    x=[a/b for a,b in zip(primary,[500,500,5,5,20,6,100,8])]
    x+=[x[0]-x[1],x[2]-x[3]]
    extra=[float(row[k])/b for k,b in zip(XTRA,[50,16,6,5,5,100,100])]
    s0=best(reg(x,head['State']))
    same(s0,row['tag'],'source decision')
    vals=reg(x+extra,head['Spatial'])
    m=round(vals[3]-max(vals[:3]+vals[4:]),10)
    hold=row['snap_rule']=='Hold'
    protect=hold and int(row['guard_percent'])>=20
    margin=hold and m>=-.02
    nearby=gap<=10 and m>=.02
    apply=pad>=0 and {'Strong':protect,'Margin':margin,'Extend':protect or (nearby and pad<3.6),
                       'Forecast':margin or (nearby and pad<5)}[head['chosen']]
    proxy=choose(row,reg(x,head['Proxy']),head['Fusion'])[1]
    return dict(StateLikeFusion=s0,ProxyFusion=proxy,
            Resource=best(reg(x+extra[:5],head['Resource'])) if pad>=0 else s0,
            Spatial=best(vals) if pad>=0 else s0,GuardS='Hold' if apply else s0),apply

def heads():
    h={k:d['linear'] for k,d in jsonfile(P/'replacement/heads.json').items() if k in ('Fusion','State','Proxy')}
    for k in ('Resource','Spatial'):h[k]=jsonfile(P/f'atlas_fit/{k}.json')['linear']
    h['chosen']=jsonfile(P/'C2/derived/selection.json')['chosen']
    return h

def reconstruct():
    panel=P/'C8'
    h=heads();choices={};applied={}
    complete={r['case_id']:r for r in readcsv(ROOT9,'decisions')}
    source={r['case_id']:r for r in readcsv(panel/'derived','selection')}
    for key,r in source.items():
        choices[key],applied[key]=local(r,h)
    observed=set()
    for key,v,prob,_,_ in recorded('C8'):
        check((key,v) not in observed,'unique observed text')
        observed.add((key,v))
        if v=='Position':continue
        k={'Original':'Fusion','Resource':'ResourceF','Both':'MapF'}[v]
        act=choose(source[key],prob,h['Fusion'])[1]
        choices[key][k]=act
        if k in ('Fusion','MapF'):
            choices[key]['GuardF' if k=='Fusion' else 'GuardMapF']='Hold' if applied[key] else act
    same(len(observed),4*len(source),'observed prompts')
    ends=defaultdict(dict);initial=defaultdict(dict)
    for s in (17,43,97):
        folder=panel/f'forks/s{s}/first'
        for r in readcsv(folder,'branches'):
            key=r['case_id'];tag=r['tag']
            same(r['hash'],source[key]['hash'],'branch start')
            check(tag not in initial[key],'duplicate first')
            initial[key][tag]=r['actions']
        for r in readcsv(folder,'endings'):
            key=r['case_id'];tag=r['tag']
            check(tag not in ends[key],'duplicate end')
            win=int(r['result']=='1');pts=min(500.,max(-500.,float(r['final_score'])))
            ends[key][tag]=(win,.65*win+.35*(.5+pts/1000),int(r['invalid_steps']))
    cells={}
    for uid,r in source.items():
        result=complete.pop(uid)
        for field in ['profile','scene','episode','context','opponent','id','lag','seed']:same(result[field],r[field],field)
        same(set(ends[uid]),set(LABELS+['Rule']),'branch tags')
        same(set(initial[uid]),set(ends[uid]),'first actions')
        valid=all(e[2]==0 for e in ends[uid].values())
        same((int(result['guard']),int(result['usable'])),(int(applied[uid]),int(valid)),'switch and outcome support')
        same(len(choices[uid]),10,'decision count')
        for k,x in choices[uid].items():same(x,result[k],'independent choice '+k)
        if not valid:continue
        key=int(r['scene']),r['profile'],r['context']
        check(key not in cells,'one first encounter')
        cells[key]=uid
    check(not complete,'complete decision file')
    matched={(k,b,i) for k,b in PAIRS for i in cells.values()}
    for row in readcsv(ROOT9,'pairs'):
        k,b,i=row['label'],row['ref'],row['case_id']
        matched.remove((k,b,i))
        a,c=[choices[i][label] for label in (k,b)]
        same((a,c),(row['choice'],row['original']),'paired decision')
        same(int(row['moved']),int(initial[i][a]!=initial[i][c]),'first action')
        x,y=ends[i][a],ends[i][c]
        close(x[1]-y[1],row['delta'],'measured utility')
        same(x[0]-y[0],int(row['gain'])-int(row['loss']),'win')
    check(not matched,'complete pairs')
    return cells,choices,ends

def tests(cells,choices,ends):
    eligible=defaultdict(list)
    for (s,m,_),uid in cells.items():
        if m in HELD:eligible[s,m].append(uid)
    openings=[s for s in range(1043000,1043032) if all(eligible[s,m] for m in HELD)]
    measured={(r['label'],r['ref'],int(r['scene'])):r for r in readcsv(ROOT9,'clusters')}
    reference={(r['label'],r['ref']):r for r in readcsv(ROOT9,'tests')}
    summary=[]
    for k,b in [*PAIRS,CROSS]:
        def effect(uid):
            def u(key):return ends[uid][choices[uid][key]][1]
            if (k,b)==CROSS:return (u('MapF')-u('ResourceF'))-(u('Spatial')-u('Resource'))
            return u(k)-u(b)
        v=[];n=0
        for s in openings:
            row=measured.pop((k,b,s))
            diff=0.
            for m,w in HELD.items():
                y=fmean(effect(uid) for uid in eligible[s,m])
                close(row[m],y,'map average')
                diff+=w*y
                n+=len(eligible[s,m])
            v.append(diff/6)
            close(row['delta'],diff/6,'layout mean')
        p,nz=signed_probability(v)
        summary.append(dict(label=k,ref=b,cases=n,scenes=len(openings),delta=fmean(v),nonzero=nz,p=p))
    cur=0
    for j,t in enumerate(sorted(summary,key=lambda x:x['p'])):
        key=t['label'],t['ref'];row=reference.pop(key)
        cur=max(cur,min(1,(8-j)*t['p']))
        t['holm']=cur
        for field in 'cases scenes delta nonzero p holm'.split():close(row[field],t[field],field)
        t['direction']=int(cur<.05 and float(row['lo'])>0)-int(cur<.05 and float(row['hi'])<0)
        same(t['direction'],int(row['direction']),'conclusion')
    check(not reference and not measured,'all eight comparisons')
    return summary

def run(out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'new review directory')
    out.mkdir(parents=True)
    v,c,e=reconstruct()
    r=tests(v,c,e)
    table(out/'tests.csv',r)
    dest=P/'independent/C9'
    if keep:
        dest.mkdir(parents=True)
        shutil.copyfile(out/'tests.csv',dest/'tests.csv')
    same(norm(out/'tests.csv'),norm(dest/'tests.csv'),'reproduction')
    print('COMPLETE C9 stdlib',len(c),len(v),r[0]['cases'],r[0]['scenes'],len(r))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(a.out.resolve(),a.keep)
