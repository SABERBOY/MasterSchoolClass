"""Second playback from *deposited* files only. No backend or model. Optional Unity in the Windows bundle."""
from base4 import *
from atlas import ATLAS
from decision_build import DECISION
from stress_build import SIDE
from online import settings,FILES
from time import perf_counter

MATCHES=('A1','A2','A3a','A3b','A5a','A5b','A6','A7','A10','B1','B3','B8','C0','C1','C2','C3local','C3real','C7',*(f'C5{i}' for i in range(7)))
FORKS=('A0','A3a','A4','A9','B2','C1','C8')
from raw_check4 import ROUTE_CHECKS
MATCHES+=ROUTE_CHECKS
STAGES=list(dict.fromkeys((*MATCHES,*FORKS)))
SEAL=P/'playbacks'

def schedule(stage,full):
    if stage in MATCHES:
        q=load(P/stage/'schedule.json')
        for t in (q if full else [q[0]]):yield 'run',t
    if stage in FORKS:
        for s in (SEEDS if full else [SEEDS[0]]):yield 'forks',dict(seed=s,sample=0 if full else 40)

def responses(src):
    with raw(src/'rpc.jsonl') as f:
        for i,line in enumerate(f):
            x=json.loads(line)
            r=x['reply'];q=x['query']
            need(x['error']=='' and all(r[k]==q[k] for k in ('episode','request_id','snapshot_tick')) and r['tag'] in TAGS,'recorded reply')
            if i<2:
                require_equal(q['episode'],'hardware','primer')
                continue
            yield dict(episode=q['episode'],id=q['request_id'],tick=q['snapshot_tick'],tag=r['tag'])

def one(job):
    stage,mode,t,root,review=job
    uid=location(t) if mode=='run' else Path('forks')/f"s{t['seed']}"
    src=P/stage/uid
    out=root/stage/uid
    seed=t['seed']
    if mode=='run':
        z=load(src/'plan.json')
        require_equal({k:z[k] for k in t},t,'schedule')
        require_equal((z['clock'],z['wire'],z['arms'],z['selectors']),('controlled','shared',['Shield'],['Model']),'protocol')
        binary=ROOT/'build/field/Field.exe' if stage.startswith('C5') else ATLAS if stage.startswith('C') else DECISION
        if stage.startswith('C11'):binary=ROOT/'build/range/Range.exe'
        ref=src/'original';manifest=load(src/'replay/identical.json');names=FILES
        if not review:
            f=out.parent/(out.name+'-replies.csv')
            table(f,responses(src))
            kw=dict(replies=f.resolve(),**settings(z))
        games=load(src/'done.json')['n']
        require_equal(games,size_k(t),'games')
        n=0;packet=normhash(src/'rpc.jsonl')
    else:
        ref=src/'first';z=load(ref/'runtime.json')
        binary=ATLAS if stage in ('C1','C8') else SIDE
        manifest=load(src/'verified.json');names=['branches','endings']
        n=sum(6 for _ in records(src,'specs'));games=0
        packet=normhash(src/'specs.csv')
        if not review:
            f=out.parent/(out.name+'-specs.csv')
            f.parent.mkdir(parents=True,exist_ok=True)
            if t['sample']:
                rows=list(itertools.islice(records(src,'specs'),t['sample']))
                n=len(rows)*6;table(f,rows);packet=normhash(f)
            else:
                with raw(src/'specs.csv') as stream,f.open('x',encoding='utf8',newline='') as target:
                    shutil.copyfileobj(stream,target)
                require_equal(normhash(f),packet,'specifications')
            kw=dict(lease=25,branches=f.resolve())
    require_equal(manifest,{f:normhash(ref/(f+'.csv')) for f in names},'original and first repeat')
    require_equal(player_meta(ref,mode,seed,z['start'],z['n'])['assembly'],z['assembly'],'original version')
    if not review:
        play(out,mode,z['start'],z['n'],seed,binary=binary,wire='shared',**kw)
        if t.get('sample'):
            for k in names:require_equal(list(itertools.islice(records(ref,k),n)),list(records(out,k)),'fork sample')
            manifest={k:normhash(out/(k+'.csv')) for k in names}
        else:require_equal(compare(ref,out,names),manifest,'archive playback')
        require_equal(player_meta(out,mode,seed,z['start'],z['n'])['assembly'],z['assembly'],'same version')
    return dict(stage=stage,mode=mode,key=uid.as_posix(),seed=seed,games=games,branches=n,assembly=z['assembly'],
         packet=packet,**{k:manifest.get(k,'') for k in ('calls','steps','states','endings')},
         games_table=manifest.get('games',''),branches_table=manifest.get('branches',''))

def run(out,stages,full=False,keep=False,review=False,workers=2):
    need(not keep or full and not review,'preserve only completed full replays')
    need(1<=workers<=8 and len(set(stages))==len(stages),'worker and stage counts')
    start=now();clock=perf_counter();report=[]
    for stage in stages:
        need(stage in STAGES,'stage')
        target=SEAL/stage
        if keep:need(not target.exists(),'published '+stage)
        jobs=[(stage,m,t,out,review) for m,t in schedule(stage,full or review)]
        data=[];when=now()
        for j in range(0,len(jobs),workers*5):
            data.extend(threads(one,jobs[j:j+workers*5],workers))
            print('CHECKED',stage,len(data),len(jobs),now(),flush=True)
        result=out/'receipts'/stage
        table(result/'jobs.csv',data)
        totals=dict(stage=stage,batches=len(data),games=sum(r['games'] for r in data),branches=sum(r['branches'] for r in data),
                    generation=0,ledger=normhash(result/'jobs.csv'))
        report.append(totals)
        if keep:
            write(result/'timing.json',dict(start=when,stop=now(),workers=workers))
            archive(result,target)
        if full or review:
            require_equal(normhash(result/'jobs.csv'),normhash(target/'jobs.csv'),'preserved verification '+stage)
            old=load(target/'timing.json')
            need(old['stop']>old['start'] and old['workers']>=1,'provenance')
        print('PASS',totals,flush=True)
    table(out/'summary.csv',report)
    print('COMPLETE',len(stages),'stages',sum(r['games'] for r in report),'games',sum(r['branches'] for r in report),
        'branches',round(perf_counter()-clock,2),'seconds, zero queries.',start,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--stages',nargs='+',default=STAGES,choices=STAGES)
    p.add_argument('--review',action='store_true',help='verify retained records only, no Unity')
    p.add_argument('--full',action='store_true',help='all jobs, otherwise a small playable subset')
    p.add_argument('--keep',action='store_true');p.add_argument('--workers',type=int,default=2)
    a=p.parse_args();run(fresh(a.out),a.stages,a.full,a.keep,a.review,a.workers)
