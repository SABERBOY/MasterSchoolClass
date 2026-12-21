"""Outside Unity, rebuild each step's motion, hits, damage and possession. All input via retained tables."""
from atlas import *
from wire4 import distances
from itertools import groupby

F=np.float32;U=np.uint32
SHIFT=F(F(3.6)/10)
DIRECTIONS=np.array([[0,0],[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1],[0,-1],[1,-1]],np.float32)
DIRECTIONS[2::2]/=F(math.sqrt(2))
LIMIT=np.asarray([15,12],np.float32)
XY={h:sites(h) for h in MAPS4}

def random_field(scene,tick,code):
    seed=np.asarray(scene,dtype=U)[:,None]
    time=np.asarray(tick,dtype=U)[:,None]
    v=seed*U(0x9e3779b1) ^ ((time+U(1))*U(0x85ebca6b)) ^ (np.arange(10,dtype=U)*U(32)+U(code))
    v=(v^(v>>16))*U(0x7feb352d)
    v=(v^(v>>15))*U(0x846ca68b)
    return ((v^(v>>16))>>8).astype(F)*F(1/16777216)

def exact(found,expected,name):
    if np.array_equal(found,expected):return
    loc=tuple(np.argwhere(found!=expected)[0])
    raise ValueError((name,loc,found[loc],expected[loc],np.count_nonzero(found!=expected)))

def length2(delta):
    # World.Nearest compares Vector2.sqrMagnitude. Round after the sum and, at a tie,
    # retain the first live enemy. Rounding each square separately changes rare hits.
    return (delta[...,0].astype(float)**2+delta[...,1].astype(float)**2).astype(F)
def nearest(src,dest,mask):
    d=length2(src[:,:,None]-dest[:,None])
    return np.where(mask[:,None],d,F(np.inf)).argmin(axis=2)

def move(prev,live,initial,scenes,times,modes,actions):
    # Rebuild the opponent from its recorded mode, keeping the blue moves fixed to the executed microactions.
    row=np.arange(len(prev))[:,None]
    team=prev[:,5:]
    toward=prev[row,nearest(team,prev[:,:5],live[:,:5])]-team
    dist=np.sqrt(length2(toward))
    unit=toward/np.where(dist>1e-5,dist,F(1))[...,None]
    unit[dist<=1e-5]=0
    side=np.stack([-unit[:,:,1],unit[:,:,0]],axis=2)
    along=(np.arange(5,10)+(times//30+scenes)[:,None])%2==0
    side*=np.where(along,F(1),F(-1))[...,None]
    chase=(modes=='Chase');kite=(modes=='Kite');pressure=(modes=='Pressure')
    need(np.all(chase|kite|pressure),'red posture')
    gap=np.where(chase,F(2.5),np.where(kite,F(8.6),F(5.5)))
    direction=unit*(dist-gap[:,None])[...,None]
    direction[kite]+=side[kite]*F(1.4)
    direction[pressure]-=team[pressure]*F(.32)
    direction[(chase[:,None]&(dist<F(3.2)))|~live[:,5:]]=0
    dot=direction[:,:,0,None]*DIRECTIONS[:,0]+direction[:,:,1,None]*DIRECTIONS[:,1]
    red=np.where(length2(direction)<F(.01),0,dot.argmax(2))
    step=DIRECTIONS[np.concatenate([actions,red],axis=1)]*SHIFT
    step[~live]=0
    x=prev.copy();control=initial.copy()
    for _ in range(5):
        x=np.clip(x+step,-LIMIT,LIMIT)
        seen=live&(length2(x)<16)
        inside=seen[:,:5].sum(1)-seen[:,5:].sum(1)
        control+=np.sign(inside).astype(F)*F(.25)
    return x,control

def fire(x,live,old,points,charges,factor,scenes,t,diagnostics=None):
    row=np.arange(len(x))[:,None]
    other=np.concatenate([5+nearest(x[:,:5],x[:,5:],live[:,5:]),nearest(x[:,5:],x[:,:5],live[:,:5])],axis=1)
    target=x[row,other]
    d=distances(target.reshape(-1,2),x.reshape(-1,2)).reshape(live.shape)
    # Compare before rounding the product and difference to float32. The two
    # literals and the distance are float32, but the comparison uses intermediate precision.
    threshold=float(F(.90))-float(F(.033))*d.astype(np.float64)
    hit=live&(d<=F(10))&(random_field(scenes,t,2)<=threshold)
    if diagnostics is not None:
        diagnostics['targets']=np.where(hit,other,-1)
        naive=live&(d<=F(10))&(random_field(scenes,t,2)<=F(.90)-F(.033)*d)
        diagnostics['rounding']=np.argwhere(hit!=naive)
        diagnostics['gap']=random_field(scenes,t,2)-threshold
    raw=(5+np.floor(4*random_field(scenes,t,3))).astype(np.int16)*hit
    applies=length2(target[:,:,None]-points[:,None])<=F(F(1.85)*F(1.85))
    applies&=(charges[:,None]>0)&hit[:,:,None]
    sheltered=applies.any(2)
    required=applies.sum(1)
    spent=np.minimum(required,charges)
    shielded=raw*sheltered
    # Preserve the product through addition, round once when the accumulator is written.
    # The alternative of rounding the product separately is tested on the same trajectories.
    amount=raw*np.where(sheltered,factor[:,None],F(1)).astype(np.float64)
    damaged=np.zeros_like(old);alt=np.zeros_like(old)
    alt_amount=amount.astype(F)
    # Consecutive shooters can hit the same pawn. Accumulate in shooter order at single precision.
    for i in range(10):
        damaged[row[:,0],other[:,i]]+=amount[:,i]
        alt[row[:,0],other[:,i]]+=alt_amount[:,i]
    overflow=np.maximum(damaged-old,0)
    after=np.maximum(old-damaged,0)
    fields=dict(spent=spent.sum(1),excess=(required-spent).sum(1),
                alt_errors=(np.maximum(old-alt,0)!=after).sum(1))
    for s,team in enumerate(('blue','red')):
        # hit, raw and shielded arrays are indexed by shooter. Excess damage by target.
        shooters=slice(5,None) if s==0 else slice(None,5)
        targets=slice(None,5) if s==0 else slice(5,None)
        fields[team+'_hits']=hit[:,shooters].sum(1)
        fields[team+'_covered']=sheltered[:,shooters].sum(1)
        fields['raw_'+team]=shielded[:,shooters].sum(1)
        fields['gross_'+team]=raw[:,shooters].sum(1)
        fields['over_'+team]=overflow[:,targets].astype(float).sum(1)
    return after,charges-spent,fields

def components(p):
    actual=p['gross_red']-p['gross_blue']
    absorption=p['prevented_blue']-p['prevented_red']
    over=p['over_blue']-p['over_red']
    v=actual+absorption+over+p['control']
    return dict(gross=actual,absorption=absorption,overkill=over,residual=p['advantage']-v)

def step_hashes(initial,loc,hp,targets,control,modes,left):
    # Unity records the selected victim (-1 on miss) with each pawn, then
    # control, numeric red mode and all six post-step charge counts.
    value=np.asarray(initial,dtype=np.uint64)
    def mix(field):
        nonlocal value
        mask=field.astype(np.float32).view(np.uint32)
        value=(value^mask)*np.uint64(1099511628211)
    for j in range(10):
        for key in (loc[:,j,0],loc[:,j,1],hp[:,j],targets[:,j]):mix(key)
    mix(control)
    mix(np.select([modes=='Chase',modes=='Kite',modes=='Pressure'],[0,1,2],-1))
    for v in left.T:mix(v)
    return value

def rebuild(path,t,edge_report=None):
    unit=path/'original';games=list(records(unit,'games'))
    a=Trace(unit)
    group=list(seq(unit,'steps'))
    require_equal([r['episode'] for r in games],[k for k,_ in group],'game order')
    counts=np.array([len(v) for _,v in group])
    start=np.cumsum(counts)-counts
    steps=[v for _,e in group for v in e]
    keys=np.repeat(np.arange(len(games)),counts)
    ids=np.array([[r['pre'],r['post'],r['tick']] for r in steps],int)
    prev,post,tick=ids.T
    exact(a.t[prev],tick,'time')
    exact(a.t[post],tick+5,'next time')
    exact(a.t[prev[start]],np.zeros(len(start)),'starts')
    names=[r['profile'] for r in games]
    scenes=np.array([int(r['scene']) for r in games])[keys]
    modes=np.asarray([r['mode'] for r in steps])
    acts=(np.frombuffer(''.join(r['actions'] for r in steps).encode(),dtype=np.uint8)-48).reshape(-1,5)
    live=a.live[prev];loc,control=move(a.xy[prev],live,a.ctrl[prev],scenes,tick,modes,acts)
    exact(loc,a.xy[post],'positions')
    exact(control,a.ctrl[post],'control')
    profiles=np.stack([XY[n] for n in names])[keys]
    perc=np.array([resources(n)[1] for n in names])
    mult=np.array(perc/100,F)[keys]
    evidence={}
    hp,left,fields=fire(loc,live,a.hp[prev],profiles,a.pads[prev],mult,scenes,tick+5,evidence)
    exact(hp,a.hp[post],'hit point status')
    exact(left,a.pads[post],'charges')
    series=np.array([int(q,16) for q in a.trace],dtype=np.uint64)
    exact(series[prev[start]],np.full(len(start),14695981039346656037,np.uint64),'initial digest')
    exact(step_hashes(series[prev],loc,hp,evidence['targets'],control,modes,left),series[post],'victims and step hash')
    if edge_report is not None:
        for i,j in evidence['rounding']:
            edge_report.append(dict(episode=steps[i]['episode'],label=t['kind'],tick=int(tick[i]+5),slot=int(j),
                difference=float(evidence['gap'][i,j]),target=int(evidence['targets'][i,j]),verified=a.trace[post[i]]))
    fields['control']=control-a.ctrl[prev]
    fields['ticks']=np.full(len(prev),5,dtype=int)
    fields['prevented_blue']=fields['raw_blue']*(100-perc[keys])/100.
    fields['prevented_red']=fields['raw_red']*(100-perc[keys])/100.
    for name,condition in [('full',np.ones(len(tick),bool)),('early',tick<50),('late',tick>=50)]:
        totals={k:np.add.reduceat(vals*condition,start) for k,vals in fields.items()}
        first=start+(name=='late')*np.minimum(10,counts)
        last=start+(np.minimum(10,counts) if name=='early' else counts)
        # The first state of a phase is the start of the match or its 5 second endpoint.
        left=np.where(first==start,prev[start],post[np.maximum(first-1,0)])
        right=post[last-1]
        blue=a.blue[right];red=a.red[right]
        adv=(blue-red+a.ctrl[right]).astype(float)-(a.blue[left]-a.red[left]+a.ctrl[left]).astype(float)
        for j,g in enumerate(games):
            v={k:x[j].item() for k,x in totals.items()}
            h=dict(label=t['kind'],phase=name,**{k:g[k] for k in ('episode','profile','opponent','digest')},
                    **{k:int(g[k]) for k in ('scene','seed','lag','result')},blue=float(blue[j]),red=float(red[j]),
                    advantage=float(adv[j]),**v)
            h.update(components(h))
            need(abs(h['residual'])<.001,'numerical conservation '+g['episode'])
            if name=='full':
                require_equal(h['ticks'],int(g['ticks']),'finished')
                require_equal(int(np.sign(h['advantage'] if min(h['blue'],h['red'])>0 else h['blue']-h['red'])),h['result'],'win check')
            yield h

if __name__=='__main__':
    import sys
    name=sys.argv[1]
    task=load(P/name/'schedule.json')[0]
    data=list(rebuild(P/name/location(task),task))
    print('VERIFIED',len(data),data[0])
