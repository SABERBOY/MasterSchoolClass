"""Exercise the shipped Unity players with previously collected answers, without model services."""
from lab3 import *
from relay import replay,player
from middle import Mid
from online import replay_batch,FILES
from k_collect import location,size_k
from stress_build import SIDE
from liveclock import clock_player,compare_loading,answers
from overview import MAIN_RUNS

def choose(stage,job):
    tasks=load(D/stage/'schedule.json')
    return next(t for t in tasks if t['job']==job)

def unity(out,stage,t,policy):
    p=D/stage/location(t);dest=out/stage/location(t)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if stage in ('M2','M1b','N0'):
        replay_batch(p,dest,NEW)
    else:replay(p,dest,policy)
    require_equal(compare(p/'original',dest,FILES),load(p/'replay/identical.json'),'simulation reproduced')
    require_equal(load(p/'plan.json')['assembly'],load(dest/'runtime.json')['assembly'],'Unity runtime')
    games=sum(1 for _ in records(dest,'games'))
    require_equal(games,size_k(t),'playback size')
    return dict(stage=stage,key=location(t).as_posix(),games=games,branches=0)

def forked(out,s,n=40):
    parent=out/f'branches{s}';src=D/f'N2h/forks/s{s}'
    first=list(itertools.islice(records(src,'specs'),n))
    table(parent/'specs.csv',first)
    dest=parent/'rerun';meta=load(src/'first/runtime.json')
    play(dest,'forks',meta['start'],meta['n'],s,binary=SIDE,wire='shared',lease=25,branches=parent/'specs.csv')
    require_equal(meta['assembly'],load(dest/'runtime.json')['assembly'],'branch binary')
    for k in ('branches','endings'):
        rows=list(itertools.islice(records(src/'first',k),6*n))
        require_equal(rows,list(records(dest,k)),'all six results')
        need(len(rows)==6*n,'branch count')
    return dict(stage='N2h',key=str(s),games=0,branches=6*n)

def clocks(out,stage):
    t=choose(stage,'BC') if stage=='R3' else load(D/stage/'schedule.json')[1]
    p=D/stage/location(t);dest=out/stage
    z=load(p/'plan.json')
    f=out/(stage+'-answers.csv');answers(p,f,z)
    require_equal(normhash(f),normhash(p/'replies.csv'),'arrival script')
    clock_player(dest,z,f)
    require_equal(compare(p/'original',dest,FILES),load(p/'replay/identical.json'),'wall clock actions')
    compare_loading(p/'original',dest)
    return dict(stage=stage,key=location(t).as_posix(),games=4,branches=0)

def exercise(out,all_runs,clock,demo):
    agent=Mid()
    cases=[('M2','p16d90'),('N2','Fusion'),('NX','State'),('N3','Shelter'),
            ('P2','Route65'),('P2','One'),('P2s','Route58'),('PX','SkipHold'),('Q','Watch-Route65'),('Q','Shield-State'),
            ('Z','StateLikeFusion')]
    roster=[(stage,choose(stage,key)) for stage,key in cases if not demo or stage not in ('PX','Q','Z')]
    if all_runs:
        roster=[(s,t) for s in MAIN_RUNS for t in load(D/s/'schedule.json')]
    checks=[]
    for stage,t in roster:
        checks.append(unity(out,stage,t,agent))
        print('MATCH',checks[-1],flush=True)
    for s in SEEDS:checks.append(forked(out,s))
    if clock:
        for pc in (['PW0'] if demo else ['PW1','PW2','R3']):
            checks.append(clocks(out,pc))
            print('CLOCK',checks[-1],flush=True)
    table(out/'verified.csv',checks)
    print('COMPLETE',len(checks),'checks',sum(r['games'] for r in checks),'games',
          sum(r['branches'] for r in checks),'branches. New model calls: 0',flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--clock',action='store_true')
    p.add_argument('--full',action='store_true');p.add_argument('--in-progress',action='store_true')
    a=p.parse_args();exercise(fresh(a.out),a.full,a.clock,a.in_progress)
