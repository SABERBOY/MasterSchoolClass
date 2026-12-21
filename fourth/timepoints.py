"""Independent raw CPU percentile, switch/recovery, censoring and seed checks. Standard library only."""
from raw_check4 import ROOT,P,check,same,close,stream,readcsv,jsonfile,rows,total,single,table,norm
from pathlib import Path
from statistics import stdev
from collections import Counter,defaultdict
from argparse import ArgumentParser
from math import floor,ceil,fsum
from datetime import datetime,timezone
import shutil,hashlib,itertools

STAGES=('A1','A2','A3a','A3b','A5a','A5b','A6','A7','A10','B1','B3','B8','C0','C1','C2','C3local','C3real','C7',*(f'C5{i}' for i in range(7)))
MET=('response','recovery')
from raw_check4 import ROUTE_CHECKS
STAGES+=ROUTE_CHECKS
OUT=P/'timing'

def clock():return datetime.now(timezone.utc).isoformat()

def quantile(values,p):
    h=(len(values)-1)*p
    return values[floor(h)]+(h-floor(h))*(values[ceil(h)]-values[floor(h)])

def recover(steps,health):
    switches=[i for i,r in enumerate(steps) if r['switched']=='1']
    if not switches:return 0,-1,None,None
    j=switches[0];last=None;change=None;recovered=None
    for i,r in enumerate(steps):
        if int(r['micro'])==0:continue
        if i<=j:last=r['tag']
        elif last is not None and r['tag']!=last:change=i;break
    end=len(steps);v=[0.]+[health[x['post']] for x in steps]
    for a in range(j,end-3):
        b,c=a+2,a+4
        if v[a]<=v[b]+.00001 and v[b]<=v[c]+.00001:
            recovered=c;break
    def obs(k):
        return ((k if k is not None else end)-j,int(k is not None))
    return len(switches),5*j,obs(change),obs(recovered)

def endstat(v,info,metric,scope,level):
    z=[r[metric] for r in v if r[metric] is not None]
    counts=Counter(z);at=len(z);surv=legacy=1.;med=None;early=None;seen=terminal=0
    for t in sorted({q[0] for q in z}):
        hit=counts[t,1];stop=counts[t,0]
        surv*=(at-hit)/at
        # Match the historical ordering for its threshold field only. See medians.py for rational estimates.
        legacy*=1.-hit/at
        close(surv,legacy,'survivor algebra')
        if med is None and legacy<=.5:med=t/2
        if t<=6:seen+=hit;early=1.-surv
        if t<6:terminal+=stop
        at-=hit+stop
    same(at,0,'risk sets')
    events=sum(e for t,e in z)
    eligible=len(z);supported=z and (max(z)[0]>=6 or early==1)
    return dict(**info,scope=scope,level=level,metric=metric,matches=len(v),switches=eligible,
        unswitched=len(v)-eligible,events=events,censored=eligible-events,observed_by_tau=seen,terminal_before_tau=terminal,
        observed_fraction=seen/eligible if eligible else None,upper_if_unknown=(seen+terminal)/eligible if eligible else None,
        km_by_tau=(early or 0.) if supported else None,km_median_s=med)

def raw_health(p):
    state={}
    for r in readcsv(p,'states'):
        vals=r['pawns'].split()[2::3]
        state[r['sid']]=total(single(v) for v in vals[:5])-total(single(v) for v in vals[5:])
    return state

def raw_points(stage):
    root=P/stage;targets=root/'derived'
    def expected(r):
        return (int(r['switches']),int(r['first_switch']),*(None if r[k+'_event']=='' else
            (float(r[k+'_time_s'])*2,int(r[k+'_event'])) for k in MET))
    truth={(x['episode'],x['label']):expected(x) for x in readcsv(targets,'games')}
    n=len(truth);g=defaultdict(list);steps=defaultdict(list);manifest=[]
    for t in jsonfile(root/'schedule.json'):
        p=root/t['block']/t['job']/'original';rec=raw_health(p);digest=hashlib.sha256()
        ticks=games=0
        for r,(ep,seq),(ep2,cpu) in zip(readcsv(p,'games'),rows(p,'steps'),rows(p,'cpu'),strict=True):
            same((ep,ep2,len(seq)*5),(r['episode'],r['episode'],int(r['ticks'])),'time grid')
            x=recover(seq,rec);same(x,truth.pop((ep,t['kind'])),'endpoint '+ep);same(x[:2],(int(r['switches']),int(r['first_switch'])),'switches')
            profile,label,lag=r['profile'],t['kind'],r['lag']
            item=dict(response=x[2],recovery=x[3],win=int(r['result']=='1'),seed=int(r['seed']),lag=lag,opponent=r['opponent'])
            g[profile,label].append(item)
            values=steps[profile,label,lag]
            for i,(a,b) in enumerate(zip(seq,cpu,strict=True)):
                same((a['tick'],b['tick']),(str(i*5),str(i*5)),'timing matches decisions')
                ms=float(b['ai_ms']);check(ms>=0 and float(b['controlled_wait_ms'])>=0,'negative time')
                values.append(ms)
            ticks+=len(cpu);games+=1
            digest.update((ep+'|'+str(x)+'\n').encode())
        manifest.append(dict(stage=stage,block=t['block'],job=t['job'],games=games,steps=ticks,endpoints=digest.hexdigest()))
        if len(manifest)%100==0:print('BLOCKS',stage,len(manifest),clock(),flush=True)
    check(not truth,'all episodes');same(n,sum(x['games'] for x in manifest),'raw games reconciled')
    return g,steps,manifest

def verify(stage,out):
    g,cpu,manifest=raw_points(stage)
    src=P/stage/'derived'
    summary=P/'A3a_timing' if stage=='A3a' else src
    adapted={(r['profile'],r['label'],r['lag'],r['opponent'],r['metric']):r for r in readcsv(summary,'adaptation')}
    speed={(r['profile'],r['label'],r['lag']):r for r in readcsv(src,'cpu')}
    variations={(r['profile'],r['label'],r['lag']):r for r in readcsv(summary,'variation')}
    combined=[];events=[];burden=[]
    for (profile,label),data in sorted(g.items()):
        info=dict(stage=stage,profile=profile,label=label)
        for lag in ['all','5','15','30']:
            v=data if lag=='all' else [x for x in data if x['lag']==lag]
            values=sorted([t for key,q in cpu.items() if key[:2]==(profile,label) and (lag=='all' or key[2]==lag) for t in q])
            key=(profile,label,lag);truth=speed.pop(key)
            traits=dict(steps=len(values),ge_05=sum(m>=.5 for m in values),max_ms=max(values),p99_ms=quantile(values,.99),
                       p95_ms=quantile(values,.95),p50_ms=quantile(values,.50))
            for k,x in traits.items():close(x,truth[k],k)
            seeds=[]
            for s in (17,43,97):
                w=[q['win'] for q in v if q['seed']==s]
                same(len(w)*3,len(v),'seed balance');seeds.append(sum(w)/len(w))
            var=variations.pop(key)
            for s,x in zip((17,43,97),seeds):close(var['win_'+str(s)],x,'actor wins')
            close(stdev(seeds),var['sd_seeds'],'actor dispersion')
            burden.append(dict(**info,lag=lag,**traits,within_target=int(traits['p99_ms']<.5),sd_seeds=stdev(seeds),
                             win_17=seeds[0],win_43=seeds[1],win_97=seeds[2]))
            both=[r for r in v if r['response'] is not None]
            wins=Counter()
            for r in both:
                a,x=r['response'];b,y=r['recovery']
                if x and y:wins['same' if a==b else 'response_first' if a<b else 'recovery_first']+=1
                else:wins['only_response' if x else 'only_recovery' if y else 'neither']+=1
            same(sum(wins.values()),len(both),'switch decomposition')
            combined.append(dict(**info,lag=lag,games=len(v),switched=len(both),
              **{k:wins[k] for k in ['response_first','recovery_first','same','only_response','only_recovery','neither']}))
            for opp in ['all','Aggressive','Evasive','Balanced','Counter']:
                sub=v if opp=='all' else [q for q in v if q['opponent']==opp]
                for metric in MET:
                    truth=adapted.pop((*key,opp,metric))
                    stat=endstat(sub,info,metric,lag,opp)
                    for k,x in stat.items():
                        if k not in truth or k in ('label','profile','metric'):continue
                        if x is None:same(truth[k],'','missing '+k)
                        else:close(x,truth[k],k)
                    if lag=='all' or opp=='all':events.append(stat)
    check(not (adapted or speed or variations),'all summaries validated')
    for name,rows0 in [('batches',manifest),('sequence',combined),('events',events),('burden',burden)]:
        table(out/(name+'.csv'),rows0)
    print('VERIFIED',stage,len(g),'groups',sum(x['games'] for x in manifest),'games',sum(x['steps'] for x in manifest),'steps',flush=True)

def run(stage,out,keep):
    path=out.resolve()
    check(path.is_relative_to(ROOT/'runs') or path.is_relative_to(ROOT/'tmp'),'use new runs or tmp')
    path.mkdir(parents=True)
    verify(stage,path)
    dest=OUT/stage
    if keep:shutil.copytree(path,dest)
    same(sorted(x.name for x in path.iterdir()),sorted(x.name for x in dest.iterdir()),'timing files')
    for f in path.iterdir():same(norm(f),norm(dest/f.name),'raw summary '+f.name)
    print('COMPLETE',stage,clock(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=STAGES);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');v=p.parse_args()
    run(v.stage,v.out,v.keep)
