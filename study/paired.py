"""Paired descriptive estimands. Resample whole scenario blocks, never individual calls."""
from common import *

def bootstrap(x,seed=81321,rep=10000):
    arr=np.asarray(x,dtype=float)
    need(len(arr)>1 and np.isfinite(arr).all(),"cluster metric")
    draw=np.random.default_rng(seed).integers(0,len(arr),(rep,len(arr)))
    lo,hi=np.quantile(arr[draw].mean(axis=1),[.025,.975])
    return float(arr.mean()),float(lo),float(hi)

def contrast(pairs,functions):
    """Use this for balanced arrays of paired games. Effects are X minus Y."""
    need(all(str(a["scene"])==str(b["scene"]) for a,b in pairs),"paired scene")
    scenes=defaultdict(list)
    for a,b in pairs:scenes[int(a["scene"])].append((a,b))
    need(len(set(map(len,scenes.values())))==1,"unequal weights")
    def won(r):return int(int(r["result"])==1)
    result=dict(n=len(pairs),scenes=len(scenes),x_wins=sum(won(a) for a,b in pairs),
                y_wins=sum(won(b) for a,b in pairs),x_only=sum(won(a)>won(b) for a,b in pairs),
                y_only=sum(won(a)<won(b) for a,b in pairs),same_digest=sum(a["digest"]==b["digest"] for a,b in pairs))
    for key,calc in {"win":won,**functions}.items():
        delta,lo,hi=bootstrap([np.mean([calc(a)-calc(b) for a,b in v]) for k,v in sorted(scenes.items())])
        result[key+"_delta"]=delta;result[key+"_lo"]=lo;result[key+"_hi"]=hi
    return result
