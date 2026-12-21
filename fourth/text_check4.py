"""Recreate the B4 / C8 utility comparisons using only stdlib, recorded probabilities and Unity endings."""
from raw_check4 import P,ROOT,signed_probability,check,same,close,table,readcsv,jsonfile,norm,stream,ArgumentParser
from collections import defaultdict
from pathlib import Path
from math import fsum,tanh
from statistics import fmean
from itertools import islice
import json,shutil

HELD={'p16d90Delta':1,'p16d55Delta':1,'p16d90Deep':2,'p6d70Stagger':2}
LABELS=['Surround','Push','Flank','Hold','Retreat']
READOUTS=['Raw','Fusion']
INPUT='blue_hp red_hp blue_alive red_alive distance pad_distance hp_swing closing'.split()

def choose(r,prob,model):
    values=[float(r[k]) for k in INPUT]
    h,e,_,_,gap,pad,_,_=values
    if h*100<e*65 and gap<5:rule=4
    elif gap>10 or h>e+70:rule=1
    elif 0<=pad<3.6:rule=3
    elif gap<5:rule=0
    else:rule=2
    x=[z/t for z,t in zip(values,[500,500,5,5,20,6,100,8])]
    x.extend((x[0]-x[1],x[2]-x[3]))
    x.extend(min(2.,max(-2.,v/16)) for v in prob)
    x.extend(tanh(v/8.) for v in prob)
    feat=[1.,*x]+[a*b for i,a in enumerate(x) for b in x[i:]]
    same(len(feat),len(model),'fitted terms')
    g=[fsum(a*v[k] for a,v in zip(feat,model)) for k in range(5)]
    if int(r.get('bonus',0)):g[rule]+=.02
    return [LABELS[max(range(5),key=lambda k:prob[k])],LABELS[max(range(5),key=lambda k:round(g[k],10))]]

def recorded(stage):
    config=jsonfile(P/stage/'session.json')
    n=tokens=0
    with stream(P/stage/'responses.jsonl') as f:
        while True:
            batch=[json.loads(s) for s in islice(f,5)]
            if not batch:break
            same([x['request']['item'] for x in batch],list(range(5)),'ordered probes')
            observed=[];prompt=answer=0
            for x in batch:
                req=x['request'];r=x['reply']
                same(x['status'],200,'service')
                same(req['case_id'],batch[0]['request']['case_id'],'case')
                same(req['variant'],batch[0]['request']['variant'],'text')
                c,=r['choices'];item=c['logprobs']['content'][0]
                lp={y['token']:y['logprob'] for y in item['top_logprobs']}
                same(set(lp),{'Y','N'},'binary probes')
                same(c['message']['content'],item['token'],'selected token')
                observed.append(lp['Y']-lp['N'])
                used=r['usage']
                prompt+=used['prompt_tokens'];answer+=used['completion_tokens']
                tokens+=used['total_tokens'];n+=1
            yield req['case_id'],req['variant'],observed,prompt,answer
    same((tokens,n),(config['tokens'],config['calls']),'token ledger')

def rebuild(stage):
    panel=P/('B2' if stage=='B4' else 'C8')
    ids={r['case_id'] for r in readcsv(P/stage/'derived','selection')}
    base={r['case_id']:r for r in readcsv(panel/'derived','potential') if r['case_id'] in ids}
    same(set(base),ids,'measured interventions')
    end=defaultdict(dict)
    for seed in (17,43,97):
        for r in readcsv(panel/f'forks/s{seed}/first','endings'):
            k=r['case_id']
            if k in ids:
                tag=r['tag'];check(tag not in end[k],'unique branch')
                won=int(r['result']=='1');points=min(500.,max(-500.,float(r['final_score'])))
                end[k][tag]=(int(r['invalid_steps']),won,.65*won+.35*(.5+points/1000))
    same(set(end),ids,'branch keys')
    for uid,z in end.items():
        same(set(z),set(LABELS+['Rule']),'all alternatives')
        same(int(base[uid]['usable']),int(all(d[0]==0 for d in z.values())),'candidate quality')
    coeff=jsonfile(ROOT/'proof3/N1a/frozen/Fusion.json')
    same((coeff['prior'],coeff['kind'],len(coeff['linear'])),(0.,'Fusion',231),'unchanged model')
    ledger={(r['case_id'],r['variant']):r for r in readcsv(P/stage/'derived','scored')}
    new=defaultdict(dict);evidence=[]
    for uid,v,probes,prompt,answer in recorded(stage):
        r=base[uid];check((uid,v) in ledger,'unique observation')
        row=ledger.pop((uid,v))
        same((int(row['inputs']),int(row['outputs'])),(prompt,answer),'per-probe count')
        choices=choose(r,probes,coeff['linear'])
        ok=int(r['usable']);record=dict(case_id=uid,text=v,usable=ok,inputs=prompt,outputs=answer)
        for label,choice in zip(READOUTS,choices):
            same(choice,row[label],'independent readout')
            record[label]=choice
            if ok:
                _,win,u=end[uid][choice]
                close(row[label+'_u'],u,'utility')
                same(int(row[label+'_win']),win,'win')
                new[uid][v,label]=u
        evidence.append(record)
    check(not ledger,'exhaustive replies')
    return base,new,evidence

def contrasts(stage,data,new):
    versions=['Anonymous','NameOnly','Rotate','Numbers'] if stage=='B4' else ['Resource','Position','Both']
    factors=[(v,'Original',[(1,v),(-1,'Original')]) for v in versions]
    if stage=='C8':
        for k in ('Resource','Position'):factors.append(('Both',k,[(1,'Both'),(-1,k)]))
        factors.append(('Both+Original','Resource+Position',[(1,'Both'),(1,'Original'),(-1,'Resource'),(-1,'Position')]))
    results=[]
    for meth in READOUTS:
        for k,b,spec in factors:
            diffs=defaultdict(list)
            for uid,x in new.items():
                r=data[uid]
                if stage=='C8' and r['profile'] not in HELD:continue
                diffs[int(r['scene']),r['profile']].append(fsum(sign*x[name,meth] for sign,name in spec))
            if stage=='C8':
                values=[fsum(w*fmean(diffs[s,m]) for m,w in HELD.items())/6 for s in range(1043000,1043032)
                        if all(diffs[s,m] for m in HELD)]
            else:values=[fmean(v) for v in diffs.values()]
            p,n=signed_probability(values)
            results.append(dict(method=meth,label=k,ref=b,scenes=len(values),nonzero=n,delta=fmean(values),p=p))
    for r in results:
        r['holm']=min(1.,max(q['p']*sum(z['p']>=q['p'] for z in results) for q in results if q['p']<=r['p']))
    return results

def run(stage,out,keep):
    check(out.is_relative_to(ROOT/'runs') or out.is_relative_to(ROOT/'tmp'),'new working folder')
    out.mkdir(parents=True)
    dest=P/'independent'/stage
    base,values,evidence=rebuild(stage)
    tests=contrasts(stage,base,values)
    final={(r['method'],r.get('label',r.get('variant')),r['ref']):r for r in readcsv(P/stage/'derived','tests')}
    same(len(final),8 if stage=='B4' else 12,'test family')
    for e in tests:
        t=final.pop((e['method'],e['label'],e['ref']))
        for k in ('scenes','nonzero','delta','p','holm'):close(t[k],e[k],'cluster comparison '+k)
        sign=1 if e['holm']<.05 and float(t['lo'])>0 and e['delta']>0 else -1 if e['holm']<.05 and float(t['hi'])<0 and e['delta']<0 else 0
        e['direction']=sign
        same(t['direction'],{-1:'negative',1:'positive',0:'uncertain'}[sign] if stage=='B4' else str(sign),'direction')
    check(not final,'all effects')
    table(out/'tests.csv',tests);table(out/'decisions.csv',evidence)
    if keep:
        dest.mkdir(parents=True)
        for f in out.glob('*.csv'):shutil.copyfile(f,dest/f.name)
    for f in out.glob('*.csv'):same(norm(f),norm(dest/f.name),'replication')
    print('COMPLETE independent prompts',stage,len(base),len(values),len(evidence)*5,len(tests),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['B4','C8']);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(a.stage,a.out.resolve(),a.keep)
