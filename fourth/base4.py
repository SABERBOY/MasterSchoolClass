"""Shared fourth-stage helpers. Earlier releases stay read only."""
from pathlib import Path
import sys
ROOT4=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT4/'third'))
from lab3 import *
from fit import LOCK,model_data
from ranker import pick,prior,predict,wireinput
from potential import OBS,SCORES,qfields
from effects import exact_rank,exact_binary,holm,CLUSTER_SEED,matched
from k_collect import location,size_k
from direct3 import terminal

W=ROOT/'fourth'
P=ROOT/'proof4'
S0='StateLikeFusion'
S1='State'
F0='Fusion'
F1='FusionRule'
LABELS=(S0,S1,F0,F1)
COMPARE=[(S1,S0),(F1,F0),(F0,S0),(F1,S1)]
SHORT=dict(zip(LABELS,['S0','S+','F0','F+']))
TAGS=tuple(POSTURES)
def locked():
    m={k:model_data(LOCK if k!=S0 else D/'ablations',k) for k in (S0,S1,F0)}
    require_equal(m[S1],dict(m[S0],prior=.02),'fixed rule bonus only')
    require_equal([(m[k]['method'],m[k]['prior'],len(m[k]['linear'])) for k in (S0,F0)],
                  [('ridge01',0.,66),('ridge01',0.,231)],'matched penalty and priors')
    return m

def matrices(rows,cols):
    return np.asarray([[float(r[c]) for c in cols] for r in rows],dtype=float)

def factorial(obs,scores):
    m=locked();bonus=.02*prior(obs,None,'State')
    a=predict(m[S0],obs,None);b=predict(m[F0],obs,scores)
    return {S0:a,S1:a+bonus,F0:b,F1:b+bonus}

def estimate(values,seed=CLUSTER_SEED,*,interval_only=False):
    v=np.array(values,dtype=float)
    need(len(v)>0 and np.isfinite(v).all(),'effect support')
    draw=np.random.default_rng(seed).integers(0,len(v),(10000,len(v)))
    a,b=np.quantile(v[draw].mean(axis=1),[.025,.975])
    if interval_only:return dict(delta=float(np.mean(v)),lo=float(a),hi=float(b))
    n,p=exact_rank(v)
    return dict(scenes=len(v),nonzero=n,delta=float(np.mean(v)),lo=float(a),hi=float(b),p=p)

def release(new,dest,keep):
    if keep:savearchive(new,dest)
    else:equivalent(new,dest)

def endrows(src,t):
    folder=src/location(t)/'original'
    steps=seq(folder,'steps');starts={};ends={}
    for g in records(folder,'games'):
        ep,ss=next(steps)
        need(ep==g['episode'] and (int(ss[-1]['tick'])+5)==int(g['ticks']),'step join')
        starts[ep]=ss[0]['pre'];ends[ep]=(ss[-1]['post'],g)
    need(next(steps,None) is None,'tail of steps')
    wanted=set(starts.values())|{v[0] for v in ends.values()}
    states={s['sid']:s for s in records(folder,'states') if s['sid'] in wanted}
    require_equal(len(states),len(wanted),'endpoint rows')
    for ep,(sid,g) in ends.items():
        a,b,c,score,why,res=terminal(states[sid])
        require_equal((why,res),(g['finish'],int(g['result'])),'terminal outcome')
        u=states[starts[ep]]
        need(u['tick']=='0' and float(u['control'])==0,'initial state')
        h=[float(v) for v in u['pawns'].split()]
        need(len(h)==30 and h[2::3]==[100.]*10 and all(map(math.isfinite,h)),'initial hp')
        yield dict(episode=ep,label=t['kind'],scene=int(g['scene']),profile=g['profile'],seed=int(g['seed']),
            opponent=g['opponent'],lag=int(g['lag']),result=res,win=int(res==1),hp=a-b,blue=a,red=b,control=c,
            advantage=score,finish=why,ticks=int(g['ticks']),digest=g['digest'],layout=keyhash(*h),pads=u['pads'])

def check_layout(rows,count=None):
    a=defaultdict(set)
    for x in rows:a[x['scene']].add(x['layout'])
    need(all(len(z)==1 for z in a.values()) and len(set.union(*a.values()))==len(a),'one-to-one layouts')
    if count:require_equal(len(a),count,'scene count')
    return len(a)

def byepisode(rows,fields):
    return {k:mean(mean(r[k] for r in v) for v in grouped(rows,['episode']).values()) for k in fields}

def contrasts(data,pairs):
    for k,b in pairs:
        rows=matched(data,k,b)
        flags=[x['win']-y['win'] for x,y in rows]
        out=dict(label=k,ref=b,games=len(rows),gain=flags.count(1),loss=flags.count(-1),
                 wins=sum(x['win'] for x,y in rows),ref_wins=sum(y['win'] for x,y in rows),
                 same=sum(x['digest']==y['digest'] for x,y in rows))
        for metric in ['win','hp','control','advantage','ticks']:
            clusters=defaultdict(list)
            for x,y in rows:clusters[x['scene']].append(x[metric]-y[metric])
            need(len(set(map(len,clusters.values())))==1,'balanced contrasts')
            # These descriptive rows expose only means and intervals. Tests use full estimates separately.
            q=estimate([mean(v) for _,v in sorted(clusters.items())],interval_only=True)
            for f in ('delta','lo','hi'):out[metric+'_'+f]=q[f]
        yield out
