"""C10 / C11. New scene seeds and unseen conditions. No result, score or held trajectory access."""
from field_design import generate_fields,allocations,product,ArgumentParser,FIELD_IN
from atlas import *
from functools import lru_cache

INDEX=P/'route_index'
TRANSIT=P/'route_player'
RANGE_EXE=ROOT/'build/range/Range.exe'
ROUTES_ALL=('C10',*(f'C11{i}' for i in range(7)))
LOCAL_ARMS=(S0,S1,'StrongS','Resource','Spatial','Route')
PAIRS=[('Route',x) for x in [S1,'Resource','StrongS','Spatial',S0]]+[('Resource',S1),('Spatial','Resource'),('StrongS',S1)]
RANGES=tuple(product((2,10),(85,65)))
require_equal((len(set(PAIRS)),len(LOCAL_ARMS)),(8,6),'registered comparisons')

def parts11(stage):
    need(stage in ROUTES_ALL[1:],'new resource shard')
    j=int(stage[-1])
    return [0] if not j else list(range(4*j-3,4*j+1))
def code11(g,c,d):
    need(0<=g<=24 and (c,d) in RANGES,'registered capacity and protection')
    return f'p{c}d{d}Range{chr(g+65)}'
def keys11(g):return tuple(code11(g,c,d) for c,d in RANGES)
def settings(stage):
    if stage=='C10':return 1043200,96,8,LOCAL_ARMS,EVAL_MAPS
    return 1043300,24,24,LOCAL_ARMS,tuple(m for g in parts11(stage) for m in keys11(g))

@lru_cache(None)
def sample():
    earlier=generate_fields()[0]
    # Compare with the previous coordinate file, independently of any played scores.
    rawrows=list(records(FIELD_IN,'coords'))
    require_equal(normhash(FIELD_IN/'coords.csv'),load(FIELD_IN/'plan.json')['layout'],'previous geometry receipt')
    for r in rawrows:
        j=int(r['site'])
        if j<3:require_equal(earlier[int(r['geometry'])][j],(float(r['x']),float(r['y'])),'old world')
    geos,draws=generate_fields(seed=96901,reserved=earlier)
    known=set(earlier)|{tuple(map(tuple,sites(k)[:3].tolist())) for k in MAPS4}
    require_equal((geos[0],len(set(geos)),set(geos[1:])&known),(ORIGINAL,25,set()),'held coordinates')
    return geos,draws

def register11():
    coords,_=sample()
    entries={code11(j,c,d):(v,c,d) for j,v in enumerate(coords) for c,d in RANGES}
    require_equal(len(entries),100,'new worlds')
    for k,v in entries.items():
        require_equal(NEW.setdefault(k,v),v,'registry')
    return entries

def panels11():
    rng=np.random.Generator(np.random.PCG64(96903))
    jobs={}
    for name in ROUTES_ALL:
        a,n,w,arms,profiles=settings(name)
        todo=[]
        if name=='C10':
            todo=allocations(name,a,n,w,arms,profiles)
        else:
            for g in parts11(name):
                part=allocations(name,a,n,w,arms,keys11(g))
                for t in part:t['block']=f'g{g:02d}-'+t['block']
                rng.shuffle(part);todo.extend(part)
        require_equal(sum(map(size_k,todo)),n*36*len(profiles)*6,'total')
        require_equal(len({location(t) for t in todo}),len(todo),'paths')
        cells=Counter((m,t['seed'],t['kind'],t['start']) for t in todo for m in t['profiles'])
        require_equal(cells,Counter(product(profiles,SEEDS,arms,range(a,a+n,w))),'pairing')
        jobs[name]=todo
    require_equal(sum(map(size_k,jobs['C10'])),145152,'Atlas size')
    require_equal(sum(size_k(t) for k,v in jobs.items() if k!='C10' for t in v),518400,'Range size')
    return jobs

def assignments(stage):
    if stage!='C10':register11()
    plan=panels11()[stage];f=INDEX/(stage+'.json')
    require_equal(normhash(f),load(INDEX/'plan.json')['jobs'][stage],'registered jobs')
    require_equal(load(f),plan,'reconstructed jobs')
    return plan

def freeze(out,keep):
    coords,draws=sample()
    register11();points=[]
    for g,v in enumerate(coords):
        for c,d in RANGES:
            k=code11(g,c,d);xy=sites(k)
            need(np.array_equal(xy[:3],np.array(v)) and np.array_equal(xy[3:],xy[:3]*[-1,1]),'symmetry')
            require_equal(resources(k),((c,)*6,d),'parameters')
            nearest=min(float(np.linalg.norm(x-y)) for j,x in enumerate(xy) for y in xy[j+1:])
            need(nearest>2*RADIUS and (abs(xy)+RADIUS<=[15,12]).all(),'separation')
            for i,(x,y) in enumerate(xy):
                points.append(dict(geometry=g,shard='C11'+str((g+3)//4),profile=k,capacity=c,damage=d,site=i,x=float(x),y=float(y),minimum=nearest))
    table(out/'coords.csv',points);table(out/'draws.csv',draws)
    cfg=panels11()
    for k,v in cfg.items():write(out/(k+'.json'),v)
    path=next((W/'notes').glob('165-*.md'))
    meta=dict(protocol=normhash(path),seeds=[96901,96903,96905,96907],geometries=25,held=24,draws=len(draws),
        excluded=len(draws)-24,profiles=100,methods=LOCAL_ARMS,contrasts=PAIRS,shapes={k:settings(k)[:3] for k in cfg},
        batches=sum(map(len,cfg.values())),jobs={k:normhash(out/(k+'.json')) for k in cfg},layout=normhash(out/'coords.csv'),
        games=sum(size_k(t) for k,v in cfg.items() for t in v))
    write(out/'plan.json',meta);release(out,INDEX,keep)
    print('FROZEN',meta['draws'],meta['excluded'],meta['batches'],meta['games'],meta['layout'],now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();freeze(fresh(a.out),a.keep)
