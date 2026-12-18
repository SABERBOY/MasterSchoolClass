"""Deterministic multi-output action models. No scenario or time identifiers enter predict()."""
from lab3 import *
from potential import OBS,SCORES
from functools import lru_cache

KINDS=('Score','State','Fusion')
SPEC=('ridge001','ridge01','boost')
PRIORS=(0.,.005,.02,.06,.16)

def features(obs,probe,kind):
    n=len(obs) if obs is not None else len(probe)
    parts=[]
    if kind!='Score':
        need(obs.shape==(n,8),'visible vector')
        a=obs/np.array([500,500,5,5,20,6,100,8],float)
        parts+=[a,(a[:,0]-a[:,1])[:,None],(a[:,2]-a[:,3])[:,None]]
    if kind!='State':
        need(probe.shape==(n,5),'five v9e values')
        parts+=[np.clip(probe,-32.,32.)/16,np.tanh(probe/8)]
    x=np.column_stack(parts)
    need(kind in KINDS and np.isfinite(x).all(),'stable features')
    return x

def prior(obs,probe,kind):
    if kind=='State':
        b,r,_,_,d,p,_,_=obs.T
        index=np.select([(b*100<r*65)&(d<5),(d>10)|(b>r+70),(p>=0)&(p<3.6),d<5],[4,1,3,0],default=2)
        return np.eye(5)[index]
    heat=np.exp((probe-probe.max(axis=1,keepdims=True))/4)
    return heat/heat.sum(axis=1,keepdims=True)

def terms(x):
    d=x.shape[1]
    return np.column_stack([np.ones(len(x)),x]+[x[:,i]*x[:,j] for i in range(d) for j in range(i,d)])

def coeff(a):return a.round(12).tolist()
def linear(x,y,w,lam):
    t=terms(x)
    lhs=(t*w[:,None]).T @ t
    lhs[1:,1:]+=np.eye(len(lhs)-1)*lam
    rhs=(t*w[:,None]).T @ y
    return coeff(np.linalg.solve(lhs,rhs))

def boundaries(x,bins):
    cuts=[];binned=[]
    for f in x.T:
        unique=np.unique(f)
        pos=np.searchsorted(unique,np.quantile(f,np.arange(1,bins)/bins),side='right')
        mid=sorted({(unique[j]+unique[j-1])/2 for j in pos if 0<j<len(unique)})
        cut=np.array([m for m in mid if not np.any(abs(unique-m)<1e-11)],dtype=float)
        cuts.append(cut);binned.append(np.searchsorted(cut,f,side='left'))
    return cuts,np.array(binned)

def build_tree(x,cuts,binned,g,w,depth,minimum,step):
    def node(ids,remaining):
        grad=g[ids];wt=w[ids]
        count=wt.sum();total=grad.sum(axis=0)
        rank=np.dot(total,total)/count
        result={'value':coeff(step*total/count)}
        if not remaining or len(ids)<2*minimum:return result
        best=rank+1e-14;pair=None
        for j,cut in enumerate(cuts):
            if not len(cut):continue
            which=binned[j,ids];m=len(cut)+1
            leaf=np.bincount(which,minlength=m).cumsum()[:-1]
            valid=(leaf>=minimum)&(leaf<=len(ids)-minimum)
            if not valid.any():continue
            lw=np.bincount(which,weights=wt,minlength=m).cumsum()[:-1][valid]
            a=np.column_stack([np.bincount(which,weights=col,minlength=m).cumsum()[:-1][valid] for col in grad.T])
            gain=(a*a).sum(axis=1)/lw+((total-a)**2).sum(axis=1)/(count-lw)
            i=int(gain.argmax())
            if gain[i]>best+1e-14:
                best=gain[i];pair=j,float(cut[valid][i])
        if pair is None:return result
        j,c=pair;left=x[ids,j]<=c
        return dict(feature=j,cut=c,left=node(ids[left],remaining-1),right=node(ids[~left],remaining-1))
    return node(np.arange(len(x)),depth)

def add_tree(current,x,tree):
    def visit(ids,t):
        if not len(ids):return
        if 'value' in t:
            current[ids]+=np.asarray(t['value']);return
        low=x[ids,t['feature']]<=t['cut']
        visit(ids[low],t['left']);visit(ids[~low],t['right'])
    visit(np.arange(len(x)),tree)

def boosted(x,y,w,iterations=48,depth=3,minimum=64,step=.1,bins=16):
    cuts,binned=boundaries(x,bins)
    base=coeff(w@y);yhat=np.tile(base,(len(y),1));trees=[]
    for _ in range(iterations):
        tree=build_tree(x,cuts,binned,(y-yhat)*w[:,None],w,depth,minimum,step)
        add_tree(yhat,x,tree);trees.append(tree)
    return dict(base=base,trees=trees)

def fit_model(kind,method,x,y,w):
    need(np.isfinite(y).all() and abs(w.sum()-1)<1e-8,'weights')
    p=dict(kind=kind,method=method,prior=0.)
    if method=='boost':p.update(boosted(x,y,w))
    else:p.update(linear=linear(x,y,w,{'ridge001':.001,'ridge01':.01}[method]))
    return p

def raw_fit(x,model):
    if 'linear' in model:
        return terms(x) @ np.asarray(model['linear'])
    ans=np.tile(model['base'],(len(x),1))
    for tr in model['trees']:add_tree(ans,x,tr)
    return ans

def predict(model,obs,probe):
    kind=model['kind']
    y=raw_fit(features(obs,probe,kind),model)
    if model['prior']:y+=model['prior']*prior(obs,probe,kind)
    return y

def pick(r):
    return np.argmax(np.round(r,10),axis=1)

def wireinput(q):
    return np.array([[one(q[k]) if k in ('distance','pad_distance','closing') else q[k] for k in OBS]],dtype=float)
def inference(model,q,probe):
    a=predict(model,wireinput(q) if model['kind']!='Score' else None,
              np.asarray([probe]) if model['kind']!='State' else None)
    return POSTURES[int(pick(a)[0])],a[0].tolist()
