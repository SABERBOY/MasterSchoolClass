"""C5. Additional randomized geometry stress design, separate from Atlas selection."""
from atlas import *
from local_history import allocations
from argparse import ArgumentParser
from itertools import product

FIELD_IN=P/'field_index'
FIELD_BUILD=P/'field_player'
FIELD_EXE=ROOT/'build/field/Field.exe'
SHARDS=tuple('C5'+str(i) for i in range(7))
FIELD_START=1043100
FIELD_N=24
FIELD_METHODS=(S0,S1,'HardS','StrongS','GuardS','Multi','Resource','Spatial')
FIELD_FACTORS=tuple(product((4,16),(90,55)))
FIELD_CONTRASTS=[
    ('GuardS',k) for k in [S0,S1,'HardS','StrongS']
]+[('Spatial',k) for k in ['Multi','Resource',S0,S1]]+[('Resource','Multi')]+[(k,S0) for k in ['HardS','StrongS',S1]]
assert len(FIELD_CONTRASTS)==12

def parts(k):
    a=SHARDS.index(k)
    return [0] if not a else list(range(4*a-3,4*a+1))

def fieldcode(g,c,d):
    need(0<=g<=24 and (c,d) in FIELD_FACTORS,'field id')
    return f'p{c}d{d}Field{chr(65+g)}'

def fieldkeys(g):return tuple(fieldcode(g,c,d) for c,d in FIELD_FACTORS)
def profiles5(shard):return tuple(m for g in parts(shard) for m in fieldkeys(g))

def generate_fields(seed=95901,reserved=()):
    rng=np.random.Generator(np.random.PCG64(seed))
    seen={tuple(map(tuple,sites(k)[:3].tolist())) for k in MAPS4}
    seen.update(reserved)
    output=[ORIGINAL];trials=[]
    while len(output)<=24:
        v=tuple((int(rng.integers(-18,-5))/2,int(rng.integers(lo,hi+1))/2) for lo,hi in [(-18,-10),(-3,3),(10,18)])
        full=np.array([*v,*[(-x,y) for x,y in v]],np.float64)
        nearest=min(float(np.linalg.norm(x-y)) for j,x in enumerate(full) for y in full[j+1:])
        why='duplicate' if v in seen else 'overlap' if nearest<=2*RADIUS else 'edge' if (abs(full)+RADIUS>[15,12]).any() else ''
        trials.append(dict(draw=1+len(trials),coords=' '.join(f'{x:g},{y:g}' for x,y in v),distance=nearest,excluded=why,
                           geometry=None if why else len(output)))
        if not why:
            output.append(v);seen.add(v)
    return output,trials

def register5():
    out,_=generate_fields()
    entries={fieldcode(j,c,d):(v,c,d) for j,v in enumerate(out) for c,d in FIELD_FACTORS}
    require_equal(len(entries),100,'unique conditions')
    need(not set(entries)&set(MAPS4),'disjoint map names')
    for k,v in entries.items():require_equal(NEW.setdefault(k,v),v,'stable field')
    return entries

def field_schedule():
    rng=np.random.Generator(np.random.PCG64(95903))
    jobs={}
    for key in SHARDS:
        todo=[]
        for g in parts(key):
            tasks=allocations(key,FIELD_START,FIELD_N,FIELD_N,FIELD_METHODS,fieldkeys(g))
            for t in tasks:t['block']=f"g{g:02d}-"+t['block']
            rng.shuffle(tasks)
            todo.extend(tasks)
        checks=Counter()
        for t in todo:
            require_equal(size_k(t),1152,'batch size')
            for k in t['profiles']:checks[k,t['seed'],t['kind']]+=1
        require_equal(checks,Counter(product(profiles5(key),SEEDS,FIELD_METHODS)),'match grid')
        require_equal(len(set(map(location,todo))),len(todo),'batch id')
        jobs[key]=todo
    require_equal(sum(size_k(t) for v in jobs.values() for t in v),691200,'all cells')
    return jobs

def design(out,keep=False):
    original=list(catalog())
    configs=register5()
    require_equal(original,list(catalog()),'primary map list unchanged')
    coords,trials=generate_fields()
    require_equal(len(set(coords)),25,'24 distinct new geometries and original')
    require_equal(set(coords[1:])&{tuple(map(tuple,sites(k)[:3])) for k in MAPS4},set(),'disjoint geometry')
    points=[]
    for g,v in enumerate(coords):
        for c,d in FIELD_FACTORS:
            k=fieldcode(g,c,d)
            xy=sites(k);q,r=resources(k)
            need(np.array_equal(xy[:3],np.array(v)) and np.array_equal(xy[3:],xy[:3]*[-1,1]),'mirror')
            require_equal((q,r),((c,)*6,d),'capacity and incoming damage')
            dist=min(float(np.linalg.norm(x-y)) for j,x in enumerate(xy) for y in xy[j+1:])
            need(dist>2*RADIUS and (abs(xy)+RADIUS<=[15,12]).all(),'disjoint discs')
            for pos,(x,y) in enumerate(xy):
                points.append(dict(geometry=g,shard=SHARDS[(g+3)//4],profile=k,capacity=c,damage=d,site=pos,
                                   x=float(x),y=float(y),minimum=dist))
    table(out/'coords.csv',points);table(out/'draws.csv',trials)
    cfg=field_schedule()
    for k,v in cfg.items():write(out/(k+'.json'),v)
    meta=dict(geometries=25,held=24,draws=len(trials),excluded=len(trials)-24,profiles=len(configs),points=len(points),
              methods=FIELD_METHODS,contrasts=FIELD_CONTRASTS,scenes=FIELD_N,batches=sum(map(len,cfg.values())),
              jobs={k:normhash(out/(k+'.json')) for k in cfg},layout=normhash(out/'coords.csv'),games=691200)
    write(out/'plan.json',meta);release(out,FIELD_IN,keep)
    print('FROZEN',meta['draws'],meta['excluded'],meta['profiles'],meta['batches'],meta['layout'],now())

def list5(stage):
    cfg=field_schedule()[stage];f=FIELD_IN/(stage+'.json')
    require_equal(normhash(f),load(FIELD_IN/'plan.json')['jobs'][stage],'immutable assignment')
    require_equal(load(f),cfg,'reconstructed allocation')
    register5()
    return cfg

if __name__=='__main__':
    a=ArgumentParser();a.add_argument('out',type=Path);a.add_argument('--keep',action='store_true')
    z=a.parse_args();design(fresh(z.out),z.keep)
