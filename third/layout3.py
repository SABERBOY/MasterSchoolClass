"""Return to tick zero in all principal cohorts. Check full positions and preserve phase identity."""
from lab3 import *
from k_collect import location
from effects import matched,paired_block
STUDIES={'M2':32,'N2':64,'P2':64,'Q':32,'Z':64}
PATTERNS={MAIN:'16 16 16 16 16 16',THIN:'0 1 0 0 1 0'}
TARGET=D/'layouts'
def observe(folder):
    # State IDs can point to a row shared by several strategies in a batch.
    states={}
    for row in records(folder,'states'):
        if row['tick']!='0':continue
        need(row['sid'] not in states and float(row['control'])==0.,'unambiguous initial state')
        states[row['sid']]=row
    starts={}
    for x in records(folder,'steps'):
        if x['tick']=='0':
            ep=x['episode'];need(ep not in starts,'duplicate start');starts[ep]=x['pre']
    for g in records(folder,'games'):
        r=states[starts.pop(g['episode'])]
        require_equal(r['pads'],PATTERNS[g['profile']],'six initial pad values')
        xyz=r['pawns'].split()
        need(len(xyz)==30 and all(float(s)==100 for s in xyz[2::3]),'ten intact participants')
        coords=tuple(float(z) for j,z in enumerate(xyz) if j%3!=2)
        need(all(math.isfinite(z) for z in coords),'initial positions')
        yield int(g['scene']),g['profile'],coords
    need(not starts,'all starts used')

def by_scene(stage,preview=False):
    root=D/stage;tasks=load(root/'schedule.json')
    if preview:tasks=tasks[:2]
    areas=defaultdict(set);plays=Counter()
    for t in tasks:
        folder=root/location(t)/'original'
        for scene,kind,coords in observe(folder):
            need(t['start']<=scene<t['start']+t['n'] and kind in t['profiles'],'correct block')
            areas[scene].add(coords);plays[scene,kind]+=1
    rows=[]
    for scene,points in sorted(areas.items()):
        need(len(points)==1,'different positions for one scene')
        coords,=points
        key=hashlib.sha256(json.dumps(coords,separators=(',',':')).encode()).hexdigest()
        rows.append(dict(stage=stage,scene=scene,main=plays[scene,MAIN],thin=plays[scene,THIN],fingerprint=key,
                         **{f'p{j//2+1}_{"xy"[j%2]}':v for j,v in enumerate(coords)}))
    if not preview:
        n=STUDIES[stage];require_equal(len(rows),n,'cohort')
        summary=load(root/'derived/summary.json')
        require_equal(sum(plays.values()),summary['games'],'every episode')
        for r in rows:
            require_equal(r['main'],{'M2':108,'N2':288,'P2':288,'Q':288,'Z':144}[stage],'main count')
            require_equal(r['thin'],{'M2':108,'Q':288}.get(stage,0),'thin count')
    return rows

def paired(stage):
    if stage=='M2':return
    games=[]
    for row in records(D/stage/'derived','games'):
        if row['profile']!=MAIN or row['arm']!='Shield':continue
        r=dict(row,label=row['label'].removeprefix('Shield-'))
        for k in ('scene','seed','lag','ticks','result','proposal_steps','eligible','drift','cooldown','delivered','tokens'):r[k]=int(r[k])
        r['advantage']=float(r['advantage'])
        games.append(r)
    choices={g['label'] for g in games}
    for a,b in [('Fusion','v9e'),('Fusion','StateLikeFusion'),('Fusion','State'),('State','StateLikeFusion'),
                ('Route65','State'),('Route65','Fusion')]:
        if not {a,b}<=choices:continue
        pairs=matched(games,a,b)
        need(len(pairs)==36*STUDIES[stage],'matched pairs')
        data=paired_block(pairs,('win','coverage','soft','advantage','tokens_min'))
        aa,bb=(('Shield-'+a,'Shield-'+b) if stage=='Q' else (a,b))
        for previous in records(D/stage/'derived','pairs'):
            if (previous['profile'],previous['label'],previous['ref'])!=(MAIN,aa,bb):continue
            for k,v in data.items():
                if k in previous:need(abs(v-float(previous[k]))<1e-6,'cohort consistency '+stage+' '+k)
        yield dict(stage=stage,role='validation' if stage in ('N2','P2') else 'development',label=a,ref=b,**data)

def review(out,preview):
    rows=[];measures=[]
    for stage in STUDIES:
        if preview and stage=='Z':continue
        result=by_scene(stage,preview);rows+=result
        if not preview:measures.extend(paired(stage))
        print('checked',stage,len(result),'scene numbers',flush=True)
    table(out/'positions.csv',rows)
    count=len(rows)
    summary=dict(scenes=count,identifiers=len({r['scene'] for r in rows}),layouts=len({r['fingerprint'] for r in rows}),
                 main=sum(r['main'] for r in rows),thin=sum(r['thin'] for r in rows),settings=PATTERNS,
                 distinct_main={k:len({r['fingerprint'] for r in rows if r['stage']==k}) for k in STUDIES})
    write(out/'summary.json',summary)
    print('opening check',summary,flush=True)
    require_equal(count,summary['identifiers'],'new scene numbers')
    if not preview:
        require_equal(count,sum(STUDIES.values()),'all cohorts')
        table(out/'replications.csv',measures)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true');p.add_argument('--preview',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    need(not (a.keep and a.preview),'only publish complete comparisons')
    review(out,a.preview)
    if a.keep:savearchive(out,TARGET)
    if not a.preview:equivalent(out,TARGET)
