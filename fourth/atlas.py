"""Map registry and independent geometry reconstruction. No policy receives a map id."""
from base4 import *
from states import mag,ROUTES
from types import FunctionType
import ledger as ledger3

OLD=(MAIN,'base','thin')
ORIGINAL=((-6,-6),(-6,0),(-6,6))
DELTA=((-8,-5),(-3.5,0),(-8,5))
NEW={
    'p8d75Inner':(((-4,-5),(-4,0),(-4,5)),8,75),
    'p4d70Bend':(((-5,-7),(-8,0),(-5,7)),4,70),
    'p16d90Delta':(DELTA,16,90),
    'p16d55Delta':(DELTA,16,55),
    'p16d90Deep':(((-9,-6),(-9,0),(-9,6)),16,90),
    'p6d70Stagger':(((-3,-7.5),(-6,-1.5),(-8,5)),6,70)}
TRAIN_MAPS=OLD+tuple(NEW)[:2]
HELD=tuple(NEW)[2:]
MAPS4=TRAIN_MAPS+HELD
EVAL_MAPS=OLD+HELD
BLOCKS=(HELD[:2],HELD[2:3],HELD[3:])
EXTRA=('guard_percent','nearest_charge','live_count','blue_shelter','red_shelter','toward','radial')
ATLAS=ROOT/'build/atlas/Atlas.exe'
RECEIPT4=P/'atlas'
RADIUS=1.85

def resources(k):
    if k=='thin':return (0,1,0,0,1,0),55
    if k in NEW:return (NEW[k][1],)*6,NEW[k][2]
    if k=='base':return (16,)*6,55
    if k in ('last','spare','sameLast','sameSpare'):
        return (0,1,0,0,int(k.lower().endswith('spare')),0),55
    p=k[1:].split('d')
    return (int(p[0]),)*6,int(p[1]) if len(p)==2 else 55

def sites(k):
    v=NEW[k][0] if k in NEW else ORIGINAL
    return np.asarray([*v,*[(-x,y) for x,y in v]],np.float32)

def catalog():
    require_equal(len(set(MAPS4)),9,'maps')
    need(set(TRAIN_MAPS).isdisjoint(HELD),'holdout')
    require_equal(len({sites(k).tobytes() for k in HELD}),3,'new geometries')
    need(all(not np.array_equal(sites(k),sites(y)) for k in HELD for y in TRAIN_MAPS),'spatial holdout')
    for k in MAPS4:
        z=sites(k);q,damage=resources(k)
        d=min(float(np.linalg.norm(x-y)) for i,x in enumerate(z) for y in z[i+1:])
        require_equal(z.shape,(6,2),'site count')
        need(np.array_equal(z[:3]*[-1,1],z[3:]) and q[:3]==q[3:],'mirror')
        need(np.all(abs(z)+RADIUS<=[15,12]) and d>2*RADIUS,'bounds and separation')
        need(max(q)<=16 and min(q)>=0 and 0<damage<=100,'rules')
        for i,((x,y),c) in enumerate(zip(z,q)):
            yield dict(profile=k,role='old' if k in OLD else 'source' if k in TRAIN_MAPS else 'held',
                geometry='old' if k in OLD else ''.join(ch for ch in k.split('d',1)[1] if ch.isalpha()),
                site=i,x=float(x),y=float(y),capacity=c,damage=damage,minimum=d)

def bind(fn,**changes):
    """Reuse the frozen verifier with a geometry-aware trace. No ledger conditions are removed."""
    for name in changes:need(name in fn.__globals__ and name in fn.__code__.co_names,'unknown dependency '+name)
    v=FunctionType(fn.__code__,dict(fn.__globals__,**changes),fn.__name__,fn.__defaults__,fn.__closure__)
    v.__kwdefaults__=fn.__kwdefaults__
    return v

def scaled_projection(site,blue,red):
    from wire4 import distances
    # Vector2 subtraction yields two single-precision components. Dot rounds
    # once after both products. Match ObserveCover's separate 'float advance'
    # local before scaling. Fusing the division with the scale changes ties.
    dot=((site-blue).astype(np.float64)*(red-blue)).sum(1).astype(np.float32)
    return dot/np.maximum(distances(blue,red),np.float32(1e-5))*np.float32(10)

def view_focus(xy,live,blue):
    # Mirror Lab.View, including its live-enemy iteration order. Vector2
    # subtraction stores float components. sqrMagnitude rounds after addition.
    from kinetics import length2
    sqr=length2(xy[:,5:]-blue[:,None])
    sqr[~live[:,5:]]=np.inf
    return np.where(live[:,5:].any(1),sqr.argmin(1)+5,-1)

def changed_enough(hp_change,range_change):
    # Lab.Gate.Trigger takes two Math.Abs(float) arguments. Use the binary32
    # boundary at the end of each expression, before testing >= 50 and >= 4.
    return (np.abs(np.float32(hp_change))>=50)|(np.abs(np.float32(range_change))>=4)

class AtlasTrace(Trace):
    def __init__(self,folder):
        super().__init__(folder)
        from wire4 import distances
        self.trigger_range=distances(self.b,self.r).astype(float)
        self.focus=view_focus(self.xy,self.live,self.b)
        # State numbering is per batch. Unity clears hash reuse for each scene/style/profile.
        lookup={};idx=np.full(len(self.t),-1,int)
        for ep,rows in seq(folder,'steps'):
            k=ep.split('_')[3]
            code=lookup.setdefault(k,len(lookup))
            z=[int(r['pre']) for r in rows]+[int(rows[-1]['post'])]
            need(all(int(a['post'])==int(b['pre']) for a,b in zip(rows,rows[1:])),'state continuity')
            need(np.isin(idx[z],[-1,code]).all(),'alias across maps')
            idx[z]=code
        idx[0]=idx[1]
        need(np.all(idx>=0),'unreferenced raw state')
        self.lookup=tuple(lookup)
        self.mapcodes=idx
        self.points=np.stack([sites(k) for k in lookup])[idx]
        self.guard=np.array([100-resources(k)[1] for k in lookup])[idx]
        dist=((self.points-self.b[:,None,:])**2).sum(2)
        dist[self.pads<=0]=np.inf
        nearest=np.where(self.pads.any(1),dist.argmin(1),-1)
        gap=np.where(nearest==-1,-1,np.sqrt(dist.min(1)))
        if not set(lookup)&set(NEW):
            need(np.array_equal(self.pad,nearest) and np.array_equal(self.pad_d,gap),'old geometry parity')
        self.pad=nearest;self.pad_d=gap
        # Reconstruct visible cover from pre-action states at IEEE single precision.
        protected=np.zeros((len(idx),10),bool)
        for k in range(6):
            protected|=(((self.xy-self.points[:,k,None,:])**2).sum(2)<=np.float32(RADIUS)**2)&(self.pads[:,k,None]>0)
        self.cover=protected&self.live
        v=self.points[np.arange(len(idx)),nearest]
        align=scaled_projection(v,self.b,self.r)
        radial=mag(v)
        self.public=np.column_stack((self.guard,np.where(nearest<0,0,self.pads[np.arange(len(idx)),nearest]),
            (self.pads>0).sum(1),self.cover[:,:5].sum(1),self.cover[:,5:].sum(1),
            np.where(nearest<0,0,np.rint(align)),np.where(nearest<0,-1,np.rint(radial*10)))).astype(int)

    def trigger(self,t,i,previous,periodic):
        if previous is None:return True
        if periodic:return t%50==0
        dt=t-self.t[previous]
        if dt<20:return False
        if dt>=80 or self.nr[i]!=self.nr[previous] or self.nb[i]!=self.nb[previous]:return True
        return bool(changed_enough(self.hpnet[i]-self.hpnet[previous],self.trigger_range[i]-self.trigger_range[previous]))

    def touch(self,i,em):
        if (i,em) in self.cache:return self.cache[i,em]
        if self.pad[i]<0:return False
        use=((self.eligible[i]&~em)>>self.powers)&1
        start=self.xy[i,:5][use>0];end=self.points[i,self.pads[i]>0]
        need(len(start)>0,'no eligible hero')
        ds=abs(start[:,None,:].astype(float)-end[None,:,:]).reshape(-1,2)
        need(np.all(mag(ds-np.rint(ds/1.8)*1.8)<RADIUS),'unreachable disk')
        possible=bool(np.any(((ds[:,None,:]-ROUTES[None,:,:])**2).sum(-1)<=RADIUS**2))
        self.cache[i,em]=possible
        return possible

    def geometry(self,sid):
        return dict(zip(EXTRA,map(int,self.public[sid])))

verify4=bind(ledger3.verify,Trace=AtlasTrace)

if __name__=='__main__':
    rows=list(catalog());print('sites',len(rows),TRAIN_MAPS,HELD)
