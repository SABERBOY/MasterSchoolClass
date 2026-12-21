"""A8/B5/C4. Verify every recorded transition and expose win accounting in a common language."""
from kinetics import *
from donor_analysis import PAIRS,RAW,PAIR,PUSH,RULE
from b_build import LEX,NOISE,CONTEXTS,targeted,STATE,FULL
from c_joint import PRIMARY,EXTRA_PAIRS
from temporal import FIRST,LATER
from itertools import combinations

KIN=P/'physics'
METERED=('A3a','C0','C3local','C3real','C7')
COLUMNS=['gross','absorption','overkill','control','advantage','residual','ticks','blue_hits','red_hits','blue_covered',
         'red_covered','gross_blue','gross_red','prevented_blue','prevented_red','over_blue','over_red','spent','excess']
COUNTS=dict(A3a=2880,A1=9216,A5a=23040,A5b=4608,A6=124416,B1=69120,C0=1440,C3local=80640,C3real=20736,C7=16128)
TYPES=dict(A8=['A1','A5a','A5b'],A6detail=['A6'],B5=['B1'],C4=['C3local','C3real'])
AKEYS=list(dict.fromkeys([(S1,F0),(S1,S0),(F0,S0),(F1,S1),(F1,F0),(F0,RAW),(S0,RAW),(F0,PAIR),
        (S1,PAIR),(F1,RAW),(S1,PUSH),(S0,PUSH),(F0,PUSH),*PAIRS]))
BKEYS=[(x,STATE[i]) for i in range(2) for x in [FULL[i],LEX[i],NOISE[i],*[targeted(c,i) for c in CONTEXTS]]]
PAIRED=dict(A8=AKEYS,A6detail=[(FIRST,S0),(S1,LATER),(LATER,S0),(FIRST,S1),(S1,S0)],
            B5=BKEYS+[(FULL[i],x[i]) for i in range(2) for x in (LEX,NOISE)],C4=PRIMARY+EXTRA_PAIRS)

def scoreboard(x,c):
    if not x['blue']*x['red']:return int(x['blue']>x['red'])
    return int(F(F(F(x['blue'])-F(x['red']))+F(c))>0)

def identity(x,y):
    a=scoreboard(x,x['control']);b=scoreboard(y,y['control'])
    require_equal((a,b),(int(x['result']==1),int(y['result']==1)),'win identity')
    f=scoreboard(x,y['control']);h=scoreboard(y,x['control'])
    hp=((a-h)+(f-b))/2;control=((a-f)+(h-b))/2
    require_equal(hp+control,a-b,'order average')
    return dict(hits=a,base=b,gain=int(a>b),loss=int(a<b),hp_net=hp,control_net=control,
        discordant_orders=int(a-h!=f-b),hp_first=f-b,hp_second=a-h)

def details(v):
    return dict(n=len(v),**{k:mean(r[k] for r in v) for k in COLUMNS},
        residual_max=max(abs(r['residual']) for r in v),alternate_errors=sum(r['alt_errors'] for r in v))

def verify(stage,out,keep):
    src=P/stage;tasks=load(src/'schedule.json')
    dest=KIN/stage;metered=stage in METERED
    meter=records(P/(stage+'_meter')/'derived','matter') if metered else None
    rows=[];proof=[];edges=[]
    for i,t in enumerate(tasks):
        path=src/location(t)
        files=load(path/'replay/identical.json')
        for name in ('states','steps','games'):
            require_equal(normhash(path/'original'/(name+'.csv')),files[name],'source hash '+name)
        try:data=list(rebuild(path,t,edges))
        except ValueError as exc:raise ValueError(f'{stage}/{location(t)} failed to reconstruct') from exc
        check=grouped(data,['phase'])
        whole,early,late=[check[name,] for name in ('full','early','late')]
        for a,b,c in zip(whole,early,late,strict=True):
            require_equal((b['episode'],c['episode']),(a['episode'],a['episode']),'episode')
            for key in COLUMNS:need(abs(b[key]+c[key]-a[key])<1e-7,'timing '+key)
            require_equal(scoreboard(a,a['control']),int(a['result']==1),'final score')
            if meter:
                x=next(meter);require_equal((x['label'],x['episode'],x['digest']),(a['label'],a['episode'],a['digest']),'meter keys')
                for key in ['blue_hits','red_hits','blue_covered','red_covered','raw_blue','raw_red','spent','excess']:
                    require_equal(a[key],int(x[key]),'meter '+key)
        proof.append(dict(block=t['block'],method=t['kind'],games=len(whole),hits=sum(a['blue_hits']+a['red_hits'] for a in whole),
                 steps=sum(a['ticks']//5 for a in whole),alt_errors=sum(a['alt_errors'] for a in whole),
                 source=normhash(path/'replay/identical.json')))
        rows+=data
        if i%60==59:print('LOADED',stage,i+1,len(tasks),len(rows)//3,now(),flush=True)
    if meter:need(next(meter,None) is None,'trailing')
    require_equal(len(rows),COUNTS[stage]*3,'stage size')
    if edges:table(out/'thresholds.csv',edges)
    table(out/'audit.csv',proof)
    table(out/'periods.csv',rows)
    aggregate(out,'means',rows,details,{'':'profile label phase','_lag':'profile label phase lag','_opponent':'profile label phase opponent'})
    meta=dict(stage=stage,games=len(rows)//3,steps=sum(r['steps'] for r in proof),hits=sum(r['hits'] for r in proof),
           alternate_errors=sum(r['alt_errors'] for r in proof),max_residual=max(abs(r['residual']) for r in rows),
           meter=normhash(P/(stage+'_meter')/'derived/checks.json') if metered else None)
    write(out/'checks.json',meta)
    release(out,dest,keep)
    print('VERIFIED',meta,now(),flush=True)

def parts(v):
    return dict(n=len(v),**{k:mean(x[k] for x in v) for k in COLUMNS})

def victories(v):
    return dict(n=len(v),**{k:sum(r[k] for r in v) for k in ('hits','base','gain','loss','hp_net','control_net',
          'discordant_orders','hp_first','hp_second')})

def combine(name,out,keep):
    source=TYPES[name]
    report=[];bins=defaultdict(list);tally=[]
    for stage in source:
        for x in records(KIN/stage,'periods'):
            rowint(x,'seed scene lag result')
            for k in [*COLUMNS,'blue','red']:x[k]=float(x[k])
            bins[x['label'],x['phase']].append(x)
    for k,b in PAIRED[name]:
        for phase in ('full','early','late'):
            values=bins[k,phase]+bins[b,phase]
            if 'HardF' in (k,b):values=[d for d in values if d['profile'] in HELD]
            pairs=matched(values,k,b)
            rows=[]
            for x,y in pairs:
                r={m:x[m] for m in ['profile','episode','scene','seed','opponent','lag','label','phase']}
                rows.append(dict(**r,ref=b,**{m:x[m]-y[m] for m in COLUMNS}))
                if phase=='full':
                    score=identity(x,y)
                    tally.append(dict(**r,ref=b,**score,hp=x['blue']-x['red'],ref_hp=y['blue']-y['red'],
                       control=x['control'],ref_control=y['control'],advantage=x['advantage'],ref_advantage=y['advantage']))
            for scope in ['all','lag','opponent','seed']:
                cols=['profile']+([scope] if scope!='all' else [])
                for key,v in sorted(grouped(rows,cols).items()):
                    report.append(dict(label=k,ref=b,profile=key[0],phase=phase,scope=scope,value=key[-1] if scope!='all' else '',
                                       **parts(v)))
    table(out/'components.csv',report)
    table(out/'endpoints.csv',tally)
    aggregate(out,'wins',tally,victories,{'':'profile label ref','_lag':'profile label ref lag',
            '_opponent':'profile label ref opponent','_seed':'profile label ref seed','_scene':'profile label ref scene'})
    meta=dict(name=name,sources={k:normhash(KIN/k/'periods.csv') for k in source},comparisons=PAIRED[name],
        pairs=len(tally),values=len(report))
    write(out/'checks.json',meta)
    release(out,P/name,keep)
    print('ACCOUNTED',name,len(tally),len(report),now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=[*COUNTS,*TYPES]);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    (verify if a.stage in COUNTS else combine)(a.stage,fresh(a.out),a.keep)
