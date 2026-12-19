"""Post hoc design sensitivity. All numerators are summed inside each retained arm."""
from effects import matched
from lab3 import *
import itertools
PAIRS={'M2':[('Shield','Watch')],'N2':[('Fusion',b) for b in ('v9e','StateLikeFusion','Rule')],
       'P2':[('Route65','Fusion'),('Fusion','v9e')]}
DIMS=('seed','opponent','lag','scene')
NUMS='wins draws drift cooldown delivered proposal_steps eligible ticks tokens rpc_ms E2'.split()
FIELDS=('win_delta','soft_delta','soft_saving','coverage_delta','tokens_saving','rpc_saving')
def vector(row):
    return [int(row['result']=='1'),int(row['result']=='0')]+[float(row[q]) for q in NUMS[2:]]

def totals(values,n):
    r=dict(zip(NUMS,values));d={'wins':int(r['wins']),'draws':int(r['draws']),'delivered':int(r['delivered']),
       'eligible':int(r['eligible']),'ticks':int(r['ticks']),'win':r['wins']/n,
       'soft':(r['drift']+r['cooldown'])/r['delivered'],'coverage':r['proposal_steps']/r['eligible'],
       'tokens':r['tokens']*600/r['ticks'],'rpc':r['rpc_ms']*600/r['ticks']}
    need(r['E2']==0 and r['wins']+r['draws']<=n,'valid outcome')
    return d

def reductions(a,b,k):
    return 1-a[k]/b[k] if b[k]>0 else None

def panel(phase,rows,x,y,summary):
    pairs=matched(rows,x,y);n=len(pairs)
    shape=(3,4,3,32 if phase=='M2' else 64)
    settings=np.array([[r[q] for q in DIMS] for r,b in pairs])
    levels=[sorted(set(settings[:,j])) for j in range(4)]
    require_equal(tuple(len(g) for g in levels),shape,'factor levels')
    require_equal(set(itertools.product(*levels)),set(map(tuple,settings)),'complete crossed design')
    require_equal(int(np.prod(shape)),n,'exactly once')
    v=np.array([[vector(a),vector(b)] for a,b in pairs])
    result=np.array([[int(a['result']),int(b['result'])] for a,b in pairs])
    key=dict(stage=phase,label=x,ref=y)
    def one(mode,axis,name,idx):
        size=int(idx.sum())
        a,b=[totals(p,size) for p in v[idx].sum(axis=0)]
        ra,rb=result[idx].T
        gain=int(((ra==1)&(rb!=1)).sum());loss=int(((ra!=1)&(rb==1)).sum())
        same_win=int(((ra==1)&(rb==1)).sum())
        require_equal(gain-loss,a['wins']-b['wins'],'net transitions')
        info=dict(**key,mode=mode,axis=axis,value=name,n=size,gain=gain,loss=loss,retained=same_win,neither=size-gain-loss-same_win,
                win_delta=a['win']-b['win'],soft_delta=a['soft']-b['soft'],soft_saving=reductions(a,b,'soft'),
                coverage_delta=a['coverage']-b['coverage'],tokens_saving=reductions(a,b,'tokens'),rpc_saving=reductions(a,b,'rpc'))
        for tag,arm in [('new',a),('base',b)]:
            for f,z in arm.items():info[tag+'_'+f]=z
        return info
    for label,p in zip((x,y),v.sum(axis=0)):
        check=summary[label]
        for field,z in zip(NUMS,p):
            need(abs(z-float(check[field]))<1e-5,phase+'/'+label+' '+field)
    tab=[one('all','all','all',np.ones(n,dtype=bool))]
    for j,dim in enumerate(DIMS):
        for z in levels[j]:
            idx=settings[:,j]!=z
            need(int(idx.sum())==n-n//shape[j],'single omission')
            tab.append(one('omit',dim,z,idx))
    for block in itertools.product(*levels[:3]):
        idx=(settings[:,:3]==block).all(axis=1)
        need(int(idx.sum())==shape[-1] and len(set(settings[idx,3]))==shape[-1],'one per opening')
        tab.append(one('cell','seed_opponent_lag','/'.join(block),idx))
    change=[]
    for start,finish in itertools.product([-1,0,1],repeat=2):
        hits=(result[:,1]==start)&(result[:,0]==finish)
        change.append(dict(**key,before=start,after=finish,games=int(hits.sum())))
    need(sum(r['games'] for r in change)==n,'outcome matrix')
    return tab,change

def compress_detail(rs):
    for key,items in grouped(rs,['stage','label','ref','mode','axis']).items():
        if key[3]=='all':continue
        for metric in FIELDS:
            yes=[r for r in items if r[metric] is not None]
            if not yes:continue
            lo=min(yes,key=lambda r:r[metric]);hi=max(yes,key=lambda r:r[metric])
            yield dict(stage=key[0],label=key[1],ref=key[2],mode=key[3],axis=key[4],metric=metric,
               count=len(yes),undefined=len(items)-len(yes),positive=sum(r[metric]>1e-12 for r in yes),
               negative=sum(r[metric]<-1e-12 for r in yes),zero=sum(abs(r[metric])<=1e-12 for r in yes),
               low=lo[metric],high=hi[metric],where_low=lo['value'],where_high=hi['value'])

def audit(out):
    raw=[];changes=[]
    for stage,labels in PAIRS.items():
        d=D/stage/'derived'
        names={k for pair in labels for k in pair}
        rows=[r for r in records(d,'games') if r['profile']==MAIN and r['label'] in names]
        summary={r['label']:r for r in records(d,'groups') if r['profile']==MAIN}
        for x,y in labels:
            tab,transition=panel(stage,rows,x,y,summary)
            raw.extend(tab);changes.extend(transition)
    table(out/'changes.csv',changes);table(out/'details.csv',raw)
    table(out/'all.csv',[r for r in raw if r['mode']=='all'])
    table(out/'range.csv',compress_detail(raw))
    print('COMPLETE',len(raw),Counter(r['mode'] for r in raw),len(changes),'transition cells')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);audit(out)
    if a.keep:savearchive(out,D/'S/derived')
    equivalent(out,D/'S/derived')
