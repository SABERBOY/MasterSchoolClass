"""C6. Native zero-delay controls and posture alignment at the same BT-generated middle states."""
from field_design import *
from geo_policy import SELECTION
from c_audit import inspect_mid,TESTS
from itertools import product
from statistics import stdev

C6=P/'C6'
BATCHES=('Atlas',*SHARDS)
OBSERVED={'B1':'BT','B2':'Push','B3':'Rule'}
PRINCIPAL=['cells','timeline']

def info(stage):
    if stage=='Atlas':return ATLAS,RECEIPT4,1043000,32,MAPS4
    return FIELD_EXE,FIELD_BUILD,FIELD_START,FIELD_N,profiles5(stage)

def sources(maps):return PRINCIPAL+['middle-'+k for k in maps]
def job(path,stage,seed):
    binary,pack,start,count,profiles=info(stage)
    a=play(path,'bench',start,count,seed,binary=binary,fixed='no',middle='yes',profiles=','.join(profiles))
    req=load(pack/'build.json')
    require_equal(a['assembly'],req['assembly'],'same player')
    player_meta(path,'bench',seed,start,count)
    return a

def collect_one(args):
    stage,s,out=args
    p=out/stage/f's{s}';t=now()
    _,_,start,n,profiles=info(stage)
    for name in ['original','repeat']:job(p/name,stage,s)
    files=compare(p/'original',p/'repeat',sources(profiles))
    need(all(sum(1 for _ in records(p/d,'timing'))==sum(1 for _ in records(p/d,'timeline'))
             for d in ['original','repeat']),'timing sizes')
    write(p/'identical.json',files)
    write(p/'batch.json',dict(stage=stage,seed=s,start=start,n=n,profiles=list(profiles),locked=normhash(SELECTION),
             begin=t,end=now(),queries=0,second=load(p/'repeat/runtime.json')))
    print('CLOSED',stage,s,len(files),now(),flush=True)

def run(out,workers):
    register5()
    need(SELECTION.is_file(),'C2 must be complete')
    jobs=[(k,s,out) for k in BATCHES for s in SEEDS]
    write(out/'plan.json',dict(selection=normhash(SELECTION),batches=[(k,s) for k,s,_ in jobs]))
    threads(collect_one,jobs,workers)
    print('COMPLETE C6 native',len(jobs),now(),flush=True)

def profile(p):
    q,r=resources(p)
    return q[0],sum(q),r

def mainlines(path,seed,start,n,profiles,filter_old=False):
    methods=list(OBSERVED) if seed==17 else ['B2','B3']
    expected=set(product(profiles,methods,range(start,start+n),OPP))
    cpu=defaultdict(list);heads={};units=[]
    clock=seq(path,'timing');timeline=seq(path,'timeline')
    for g in records(path,'cells'):
        kt,times=next(clock);k,steps=next(timeline)
        require_equal((kt,k),(g['episode'],)*2,'ordered timeline')
        m=g['method'];p=g['profile']
        if filter_old and (m not in methods or p not in profiles):continue
        rowint(g,'capacity seed scene result ticks bl rl switches first_switch protected_blue protected_red raw_blue raw_red remaining sheltered live_steps')
        s=g['scene'];o=g['opponent'];a=g['seed']
        expected.remove((p,m,s,o))
        cap,left,dam=profile(p)
        require_equal((g['capacity'],round(100*float(g['damage'])),a,k),(cap,dam,0 if m=='B1' else seed,
            f'b{a}_{s}_{OPP.index(o)}_{p}_{m}'),'condition')
        need(g['ticks']%5==0 and 5<=g['ticks']<=450 and len(steps)==len(times)==g['ticks']//5,'step count')
        blue=red=500.;nb=nr=5;pb=pr=0;control=0;switch=[];used=[];length=0
        for j,(r,t) in enumerate(zip(steps,times)):
            tick=5*j
            require_equal((int(t['tick']),int(r['tick'])),(tick,tick),'cadence')
            ms=float(t['ai_ms']);need(0<=ms<10000 and nb>0 and nr>0,'cpu')
            cpu[p,m].append(ms)
            v=r['active'];count=int(r['micro'])
            need(0<=count<=nb and v in (['BT'] if m=='B1' else ['Push'] if m=='B2' else TAGS),'native method')
            if count:used.append(v)
            if r['switched']=='1':switch.append(tick)
            if o in ('Aggressive','Evasive'):
                require_equal(r['mode'],'Chase' if o=='Aggressive' else 'Kite','fixed opponent')
            if o=='Balanced':require_equal(r['mode'],'Kite' if switch else 'Pressure','single change')
            x,y,z,u,b=[int(r[key]) for key in ['bl','rl','protected_blue','protected_red','remaining']]
            ab,ar,f=[float(r[key]) for key in ['blue_hp','red_hp','control']]
            need(0<=x<=nb and 0<=y<=nr and 0<=ab<=blue and 0<=ar<=red and abs(control-f)<=1.251,'world bounds')
            need(0<=b<=left and 0<=z-pb<=nr and 0<=u-pr<=nb and left-b<=z-pb+u-pr and
                ((left==b)==(z-pb+u-pr==0)),'charges vs sheltered impacts')
            blue,red,control=ab,ar,f;nb,nr,pb,pr,left=x,y,z,u,b;length+=x
            if m=='B1' and tick+5 in (40,80):heads[p,s,o,tick+5]=(r['hash'],nb,nr)
        if o=='Balanced':need(len(switch)<=1 and (switch or g['ticks']<=100),'missing switch')
        if o in ('Aggressive','Evasive'):need(not switch,'unexpected switch')
        require_equal((g['switches'],g['first_switch']),(len(switch),switch[0] if switch else -1),'switch')
        require_equal((nb,nr,pb,pr,left,length,steps[-1]['hash']),(g['bl'],g['rl'],g['protected_blue'],
            g['protected_red'],g['remaining'],g['live_steps'],g['digest']),'resources and hash')
        require_equal((blue,red,control),tuple(float(g[k]) for k in ['blue','red','control']),'score components')
        need((not nb*nr or g['ticks']==450) and 0<=g['sheltered']<=length,'finished')
        for c in ('blue','red'):need(5*g['protected_'+c]<=g['raw_'+c]<=8*g['protected_'+c],'damage bounds')
        margin=float(np.float32(np.float32(np.float32(blue)-np.float32(red))+np.float32(control)))
        res=int(np.sign(nb-nr if not nb*nr else margin))
        require_equal((g['result'],g['finish']),(res,'clock' if nb*nr else 'elimination' if nb+nr else 'mutual'),'victor')
        out=dict(profile=p,method=OBSERVED[m],seed=a,scene=s,opponent=o,win=int(res==1),draw=int(res==0),
                 ticks=g['ticks'],advantage=margin,control=control,blue_hits=pb,red_hits=pr,
                 blue_saved=g['raw_blue']*(100-dam)/100,red_saved=g['raw_red']*(100-dam)/100,
                 sheltered=g['sheltered'],live=length,spent=profile(p)[1]-left,switches=len(switch),steps=len(steps),
                 shifts=sum(x!=y for x,y in zip(used,used[1:])),digest=g['digest'])
        units.append(out)
    need(not expected and next(clock,None) is next(timeline,None) is None,'full native grid')
    return units,heads,cpu

def mid(path,p,s,start,n,heads,seen):
    z,valid=inspect_mid(path,p,s,start,n)
    require_equal([(v['z'],v['reference'],v['metric'],v['threshold']) for v in z],TESTS*2,'same criteria')
    support=defaultdict(Counter)
    for r in records(path,'middle-'+p):
        k=p,int(r['scenario']),r['opponent'],int(r['origin'])
        usable=int(r['eligible']);key=(r['prefix'],usable)
        require_equal(seen.setdefault(k,key),key,'common BT root across actors')
        if k in heads:
            sid,blue,red=heads[k]
            require_equal(key,(sid,int(min(blue,red)>=2)),'actual BT history')
        else:need(not usable,'game over')
        require_equal(usable,int(k in valid),'root inclusion')
        if not usable:
            need(not r['trace'] and not r['ended'],'missing outcome, no imputation')
            continue
        flag=support[int(r['origin']),r['z']]
        need(2<=int(r['active_n'])<=5 and 0<=int(r['non_preempted'])<=int(r['active_n'])*5,'micro calls')
        need(0<=float(r['cover'])<=1 and len(r['trace'])==16 and r['ended'] in ('0','1'),'complete interventions')
        need(all(math.isfinite(float(r[v])) for v in ['spread','progress','lateral','cover','disengage']),'finite endpoints')
        flag['asks']+=1;flag['member_calls']+=int(r['non_preempted']);flag['ends']+=int(r['ended'])
        flag['no_member']+=int(int(r['non_preempted'])==0)
    for v in z:
        row=support[v['origin'],v['z']]
        require_equal(row['asks'],v['eligible'],'branch count')
        v.update(passed=int(v['passed']),**{k:row[k] for k in ('member_calls','ends','no_member')})
    return z

def describe(v):
    games=len(v)
    z=dict(games=games,wins=sum(r['win'] for r in v),draws=sum(r['draw'] for r in v),
           switched=sum(r['switches']>0 for r in v),win_fraction=mean(r['win'] for r in v),
           **{c:mean(r[c] for r in v) for c in ['advantage','ticks','control','blue_hits','red_hits','spent',
                    'blue_saved','red_saved','switches','shifts']},
           shelter=sum(r['sheltered'] for r in v)/sum(r['live'] for r in v),steps=sum(r['steps'] for r in v))
    d=[mean(r['win'] for r in group) for _,group in sorted(grouped(v,['seed']).items())]
    z.update(actors=len(d),sd=stdev(d) if len(d)>1 else None)
    return z

def release_data(out,src,keep,first):
    register5()
    origin=src or C6
    design=load(origin/'plan.json')
    require_equal(design,dict(selection=normhash(SELECTION),batches=[[k,s] for k in BATCHES for s in SEEDS]),'selection')
    dest=out/'derived'
    games=[];alignment=[];timing=[];cases=[];keys={};heads={};lines=[]
    for stage in (BATCHES[:1] if first else BATCHES):
        binary,player,start,n,profiles=info(stage)
        assembly=load(player/'build.json')['assembly']
        for seed in SEEDS:
            d=origin/stage/f's{seed}';f=d/'original'
            meta=load(d/'batch.json')
            require_equal((meta['stage'],meta['seed'],meta['start'],meta['n'],meta['profiles'],meta['queries'],meta['locked']),
                        (stage,seed,start,n,list(profiles),0,design['selection']),'unmodified job')
            require_equal(player_meta(f,'bench',seed,start,n)['assembly'],assembly,'player')
            require_equal(load(d/'identical.json'),{k:normhash(f/(k+'.csv')) for k in sources(profiles)},'replayed all maps')
            if src:
                require_equal(player_meta(d/'repeat','bench',seed,start,n),meta['second'],'repeat metadata')
                require_equal(compare(f,d/'repeat',sources(profiles)),load(d/'identical.json'),'repeat fingerprint')
            g,h,cpu=mainlines(f,seed,start,n,profiles)
            need(not heads.keys()&h.keys(),'new BT episodes')
            heads.update(h)
            events=[]
            for name in profiles:events.extend(mid(f,name,seed,start,n,heads,keys))
            games+=g;alignment+=events
            for (p,m),t in sorted(cpu.items()):
                v=np.quantile(t,[.5,.95,.99])
                timing.append(dict(profile=p,method=OBSERVED[m],seed=seed if m!='B1' else 0,steps=len(t),
                    p50=float(v[0]),p95=float(v[1]),p99=float(v[2]),maximum=max(t),ge05=sum(x>=.5 for x in t)))
            lines.append(dict(stage=stage,seed=seed,start=meta['begin'],end=meta['end'],assembly=assembly,
                    games=len(g),branches=sum(y['eligible'] for y in events),checks=len(events),
                    repeated=normhash(d/'identical.json')))
            print('INSPECTED',stage,seed,len(g),len(events),now(),flush=True)
    expected=(8064,2304,270) if first else (75264,21504,3270)
    require_equal((len(games),len(keys),len(alignment)),expected,'complete census')
    require_equal(sum(r['eligible'] for r in alignment),15*sum(x[1] for x in keys.values()),'same windows for fifteen branches')
    require_equal(sum(r['steps'] for r in games),sum(r['steps'] for r in timing),'cpu samples')
    if first:
        need(not keep and src is not None,'wiring only')
        print('FIRST C6',expected,'no generation',now(),flush=True)
        return
    for (p,),group in sorted(grouped(alignment,['profile']).items()):
        require_equal(len(group),30,'per map')
        cases.append(dict(profile=p,checks=len(group),passed=sum(r['passed'] for r in group),
           attempts=sum(r['states'] for r in group),eligible=sum(r['eligible'] for r in group),
           ended=sum(r['ends'] for r in group),no_member=sum(r['no_member'] for r in group),
           **{tag:sum(r['passed'] for r in group if r['z']==tag) for tag in TAGS}))
    table(dest/'native.csv',games);table(dest/'cpu.csv',timing);table(dest/'batches.csv',lines)
    table(dest/'checks.csv',alignment);table(dest/'support.csv',cases)
    aggregate(dest,'groups',games,describe,{'':'profile method','_seed':'profile method seed',
        '_scene':'profile method scene','_opponent':'profile method opponent'})
    stats=dict(games=len(games),matches=len(keys),available=sum(x[1] for x in keys.values()),
      checks=len(alignment),passed=sum(r['passed'] for r in alignment),branches=sum(r['eligible'] for r in alignment),
      attempts=sum(r['states'] for r in alignment),maps=len(cases),queries=0,batches=len(lines),steps=sum(r['steps'] for r in timing),
      clusters_above=sum(r['p99']>=.5 for r in timing),clusters=len(timing))
    require_equal((stats['maps'],stats['attempts'],stats['batches']),(109,322560,24),'panel size')
    write(dest/'summary.json',stats)
    if keep:
        need(src is not None and not C6.exists(),'new C6 runs')
        savearchive(src,C6,exclude=['repeat'])
        archive(dest,C6/'derived')
    else:equivalent(dest,C6/'derived')
    print('COMPLETE C6',stats,now(),flush=True)

def repeat_one(options):
    stage,seed,out,live=options
    _,pack,start,n,profiles=info(stage)
    path=C6/stage/f's{seed}';f=path/'original'
    receipt=load(path/'identical.json');names=sources(profiles)
    require_equal(receipt,{k:normhash(f/(k+'.csv')) for k in names},'archive receipt')
    if live:
        q=out/stage/f's{seed}';job(q,stage,seed)
        require_equal(compare(f,q,names),receipt,'archive playback')
        require_equal(sum(1 for _ in records(q,'timing')),sum(1 for _ in records(f,'timing')),'same instrumented steps')
    return dict(stage=stage,seed=seed,assembly=load(pack/'build.json')['assembly'],
        inputs=normhash(path/'batch.json'),receipt=normhash(path/'identical.json'),
        checked=len(names),games=sum(1 for _ in records(f,'cells')),
        branches=sum(int(t['eligible']) for name in profiles for t in records(f,'middle-'+name)))

def recheck(out,workers,keep,live=False,first=False):
    register5()
    need(not keep or (not first and live),'full live replays')
    names=BATCHES if not first else ('Atlas','C50')
    jobs=[(k,s,out/'scratch',live) for k in names for s in (SEEDS[:1] if first else SEEDS)]
    rows=threads(repeat_one,jobs,workers)
    meta=load(C6/'derived/summary.json')
    dest=out/'derived';table(dest/'jobs.csv',rows)
    if not first:
        for key in ['games','branches']:require_equal(sum(r[key] for r in rows),meta[key],key)
        release(dest,P/'C6play',keep)
    print('COMPLETE C6 replay',len(rows),sum(x['games'] for x in rows),sum(x['branches'] for x in rows),live,now(),flush=True)

def old():
    units=[];tests=[];keys={};heads={}
    for s in SEEDS:
        path=ROOT/f'evidence/C/screen/run/seed{s}'
        g,h,t=mainlines(path,s,1006000,64,[MAIN],True)
        heads.update(h)
        units+=g;tests+=mid(path,MAIN,s,1006000,64,heads,keys)
    require_equal((len(units),len(tests),sum(r['passed'] for r in tests),len(keys)),(1792,30,30,512),'old checks')
    print('OLD cohort C','native',len(units),'checks',len(tests),'roots',len(keys),'executed',sum(x['eligible'] for x in tests))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','audit','replay','old']);p.add_argument('out',type=Path,nargs='?')
    p.add_argument('--keep',action='store_true');p.add_argument('--live',action='store_true');p.add_argument('--first',action='store_true')
    p.add_argument('--workers',type=int,choices=range(1,7),default=2);p.add_argument('--source',type=Path)
    a=p.parse_args()
    if a.action=='old':old()
    elif a.action=='collect':run(fresh(a.out),a.workers)
    elif a.action=='audit':release_data(fresh(a.out),a.source,a.keep,a.first)
    else:recheck(fresh(a.out),a.workers,a.keep,a.live,a.first)
