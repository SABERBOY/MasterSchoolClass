"""Crossed map and scene resampling. Keep each 2x2 and 36-condition cell intact."""
import numpy as np

N=24
DRAWS=20000
SEED=95907
SLICES=('all','cap4_d90','cap4_d55','cap16_d90','cap16_d55','strong','capacity','interaction',
        'strong4','strong16','capacity90','capacity55')
def cell_slices(v):
    """v[i,j,q,d] where i=0 denotes the original geometry and q={4,16}, d={90,55}."""
    if v.shape!=(N+1,N,2,2) or not np.isfinite(v).all():raise ValueError('complete crossed matrix required')
    a,b,c,d=[v[:,:,x,y].astype(float) for x in (0,1) for y in (0,1)]
    return dict(zip(SLICES,[(a+b+c+d)/4,a,b,c,d,((b-a)+(d-c))/2,((c-a)+(d-b))/2,
                            (d-c)-(b-a),b-a,d-c,c-a,d-b],strict=True))

def sample_indices():
    rng=np.random.Generator(np.random.PCG64(SEED))
    return tuple(rng.integers(0,N,(DRAWS,N)) for _ in range(2))

def weights(x):
    if x.shape!=(DRAWS,N) or x.min()<0 or x.max()>=N:raise ValueError('index range')
    shifted=x+N*np.arange(DRAWS)[:,None]
    return np.bincount(shifted.ravel(),minlength=N*DRAWS).reshape(-1,N)

def weight_arrays():
    i,j=sample_indices()
    a,b=weights(i),weights(j)
    return a.astype(float),b.astype(float)

def intervals(records,mats):
    """Units preserved. A broadcast of the old coordinates resamples only the scene margin."""
    if len(records)!=len(mats) or not mats:raise ValueError('one matrix per estimate')
    a,b=weight_arrays()
    values=np.stack(mats,axis=0)
    if values.shape[1:]!=(N,N) or not np.isfinite(values).all():raise ValueError('24 layouts x 24 openings')
    joint=(a[:,:,None]*b[:,None,:]).reshape(DRAWS,-1)
    # Border roundoff should never change a plotted win-rate interval.
    def add(start,mode,reps):
        for j,(l,h) in enumerate(np.quantile(reps,[.025,.975],axis=0).T):
            records[start+j][mode+'_lo']=round(float(l),10)
            records[start+j][mode+'_hi']=round(float(h),10)
    for start in range(0,len(records),48):
        z=values[start:start+48]
        for j,item in enumerate(z):
            records[start+j]['delta']=round(float(item.mean()),10)
        add(start,'cross',joint @ z.reshape(len(z),-1).T/(N*N))
        add(start,'layout',a @ z.sum(axis=2).T/(N*N))
        add(start,'scene',b @ z.sum(axis=1).T/(N*N))
    return records

def decompose(original):
    for name,r in cell_slices(original).items():
        fixed=np.broadcast_to(r[:1],(N,N))
        target=r[1:]
        yield name,'held',target
        yield name,'anchor',fixed
        yield name,'shift',target-fixed
