"""Second implementation using only standard-library raw ledgers. No analysis modules, Unity or model needed."""
from raw_check4 import ROOT,P,check,same,close,norm,table,readcsv,jsonfile,signed_probability
from collections import defaultdict,Counter
from math import fsum
from argparse import ArgumentParser
from pathlib import Path
import shutil

S,PLUS,F,FP='StateLikeFusion','State','Fusion','FusionRule'
PRE=['A1','A2','A3b','A6','A10']

def ledger(stages):
    matches=defaultdict(dict);seen={}
    for name in stages:
        wanted={S:S,PLUS:PLUS}
        if name in ('A1','B1'):wanted.update({F:F,FP:FP})
        if name=='A10':wanted={'v00Q0':S,'v00Q1':PLUS}
        for r in readcsv(P/'independent'/name,'ledger'):
            if r['label'] not in wanted:continue
            s=int(r['scene']);b=matches[r['episode']];k=wanted[r['label']]
            same(seen.setdefault(s,(name,r['layout'])),(name,r['layout']),'scene code and pawn arrangement')
            check(k not in b,'one game per method')
            b[k]=(int(r['wins']),float(r['advantage']),r['digest'])
            b['stage']=name;b['scene']=s
            b['seed']=int(r['seed']);b['lag']=int(r['lag']);b['opponent']=r['opponent']
    same(len(seen),len(set(v[1] for v in seen.values())),'layouts distinct')
    same(set(Counter(r['scene'] for r in matches.values()).values()),{36},'balanced scenes')
    return list(matches.values())

def audit_pooled(src,rows):
    def group(v):
        if v=='all':return rows
        if v.startswith('without_'):return [q for q in rows if q['stage']!=v[8:]]
        return [r for r in rows if r['stage']==v]
    reviews=[]
    for r in readcsv(src,'contrasts'):
        chosen=group(r['scope'])
        if r['axis']!='all':
            keys=r['axis'].split('+')
            chosen=[t for t in chosen if '+'.join(str(t[b]) for b in keys)==r['value']]
        k,b=r['label'],r['ref'];n=len(chosen)
        tally=Counter(x[k][0]-x[b][0] for x in chosen)
        score=fsum(x[k][1]-x[b][1] for x in chosen)
        identical=sum(x[k][2]==x[b][2] for x in chosen)
        same((n,tally[1],tally[-1],identical),tuple(int(r[t]) for t in ('n','gain','loss','identical')),'paired tally')
        close((tally[1]-tally[-1])/n,r['win_delta'],'probability')
        check(abs(score/n-float(r['score_delta']))<1e-4,'score effect')
        reviews.append({key:r[key] for key in ['scope','label','ref','axis','value','n','gain','loss','identical']})
    breakdown=[]
    for r in readcsv(src,'points'):
        k,b=r['label'],r['ref']
        pattern={'gain':(1,0),'loss':(0,1),'neither':(0,0),'both_win':(1,1)}[r['cell']]
        chosen=group(r['scope'])
        here=[q[k][1]-q[b][1] for q in chosen if (q[k][0],q[b][0])==pattern]
        same(len(here),int(r['n']),'outcome partition')
        value=fsum(here)/len(chosen)
        check(abs(value-float(r['contribution']))<1e-4,'accounting')
        breakdown.append({key:r[key] for key in ('scope','label','ref','cell','n')}|{'contribution':value})
    return reviews,breakdown

def block_tests(rows,src):
    values=[(PLUS,S,'all'),(FP,F,'all'),(FP+'-'+PLUS,F+'-'+S,'all'),
            (PLUS,S,'lag5-30'),(PLUS,S,'seed17-43'),(FP,F,'lag5-30'),(FP,F,'seed17-43')]
    out=[];templates=list(readcsv(src,'tests'))
    same(len(templates),7,'test count')
    for (k,b,axis),r in zip(values,templates,strict=True):
        same((r['label'],r['ref'],r['axis']),(k,b,axis),'ordered hypotheses')
        diffs=Counter()
        for x in rows:
            if '-' in k:effect=x[FP][0]-x[PLUS][0]-x[F][0]+x[S][0]
            else:effect=x[k][0]-x[b][0]
            if axis=='lag5-30':effect*={5:1,15:0,30:-1}[x['lag']]
            if axis=='seed17-43':effect*={17:1,43:-1,97:0}[x['seed']]
            diffs[x['scene']]+=effect
        vals=[v/(36 if axis=='all' else 12) for v in diffs.values()]
        p,n=signed_probability(vals)
        z=fsum(vals)/len(vals)
        same((n,len(vals)),(int(r['nonzero']),int(r['scenes'])),'numbers of opening contrasts')
        close(p,r['p'],'exact ranks');close(z,r['delta'],'mean effect')
        out.append(dict(label=k,ref=b,axis=axis,delta=z,p=p))
    for x,r in zip(out,templates,strict=True):
        x['holm']=min(1.,max(z['p']*sum(y['p']>=z['p'] for y in out) for z in out if z['p']<=x['p']))
        close(x['holm'],r['holm'],'multiple comparisons')
        sign=(1 if float(r['lo'])>0 else -1 if float(r['hi'])<0 else 0) if x['holm']<.05 else 0
        same(sign,int(r['direction']),'threshold')
        same(int(sign==int(r['expected'])),int(r['replicated']),'replication')
    return out

def publish(stage,folder,keep):
    dest=P/'independent'/stage
    if keep:
        dest.mkdir(parents=True)
        for f in folder.glob('*.csv'):shutil.copyfile(f,dest/f.name)
    same({f.name for f in folder.glob('*.csv')},{f.name for f in dest.iterdir()},'full independent table list')
    for path in folder.glob('*.csv'):same(norm(path),norm(dest/path.name),'independent table')

def verify(stage,folder,keep,preview=None):
    check(folder.is_relative_to(ROOT/'tmp') or folder.is_relative_to(ROOT/'runs'),'output path')
    folder.mkdir(parents=True);base=preview or P/stage
    if stage=='A11':parts=PRE[:-1] if preview else PRE
    else:parts=['A1'] if preview else ['B1']
    v=ledger(parts)
    if not preview:same(len(v),35712 if stage=='A11' else 3456,'full panel')
    comparisons,accounts=audit_pooled(base,v)
    table(folder/'paired.csv',comparisons);table(folder/'accounts.csv',accounts)
    if stage=='B7':table(folder/'seven.csv',block_tests(v,base))
    if preview:check(not keep,'draft unpublished')
    else:publish(stage,folder,keep)
    print('COMPLETE',stage,len(v),len(comparisons),len(accounts),'preview' if preview else 'published')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['A11','B7']);p.add_argument('out',type=Path)
    p.add_argument('--preview',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();verify(a.stage,a.out.resolve(),a.keep,a.preview)
