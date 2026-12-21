"""A10. Fixed, paired opening weights; only the state policies enter the new live panel."""
from refit import *
from wire4 import read_batch,collect_data
from controls3 import adaptation,variation
from statistics import median
from argparse import ArgumentParser
from itertools import groupby
import gc

FOLDER=P/'sample_models'
RESULT=P/'A10'
BEGIN=1033000
TOTAL=32
N_FITS=24
ROLES=['Q0','Q1','L0','L1']
MAPPING=dict(Q0=S0,Q1=S1,L0='LocalMix',L1='LocalMixRule')
FAMILIES=[*ROLES,'Pair','F0','F1']
def code(z,k):return f'v{z:02d}{k}'

def model_keys():
    return [code(i,k) for i in range(1+N_FITS) for k in ROLES]
def draws():
    random=np.random.Generator(np.random.PCG64(94901))
    return np.vstack([np.arange(80),random.integers(0,80,(N_FITS,80))])

def schedule10():
    random=np.random.Generator(np.random.PCG64(94903))
    v=allocations('A10',BEGIN,TOTAL,TOTAL,model_keys())
    plan=[]
    for _,raw in groupby(v,key=lambda t:t['block']):
        items=list(raw);require_equal(len(items),100,'complete block')
        plan.extend(items[i] for i in random.permutation(len(items)))
    require_equal((len(plan),sum(map(size_k,plan))),(300,115200),'finite sensitivity panel')
    return plan

def inputs(v):
    x,u,_,w=predictors(v)
    index=np.array([int(r['scene'])-TRAIN for r in v])
    require_equal(sorted(set(index)),list(range(80)),'paired training starts')
    return features(x,None,'State'),u-u.mean(axis=1,keepdims=True),w,index

def learned(a,b,fq,fs,c):
    x,y,w,ix=a;z,r,p,iy=b
    fw=w*c[ix];gw=p*c[iy]
    old=fit_model('State','ridge01',x,y,fw)
    local=fit_model('State','ridge01',z,r,gw)
    pair=fit_model('Score','ridge01',fs,y,fw)
    full=fit_model('Fusion','ridge01',fq,y,fw)
    return dict(Q0=old,Q1=dict(old,prior=.02),L0=local,L1=dict(local,prior=.02),
                Pair=pair,F0=full,F1=dict(full,prior=.02))

def evaluate(models,v):
    o=matrices(v,OBS);z=matrices(v,SCORES)
    u=matrices(v,['u_'+k for k in TAGS]);g=matrices(v,['win_'+k for k in TAGS])
    counts=Counter(r['episode'] for r in v)
    require_equal((len(v),len(counts)),(12330,2304),'A4 development moments')
    w=np.array([1./(len(counts)*counts[r['episode']]) for r in v])
    require_equal(len({r['case_id'] for r in v}),len(v),'unique interventions')
    pre={k:features(o if k!='Score' else None,z if k!='State' else None,k) for k in ('State','Score','Fusion')}
    bonus=.02*prior(o,None,'State')
    seen={}
    for i,fs in enumerate(models):
        for k,m in fs.items():
            score=terms(pre[m['kind']]) @ np.asarray(m['linear'])
            if m['prior']:score+=bonus
            pickidx=pick(score)
            if not i:
                if k=='F0':require_equal([TAGS[j] for j in pickidx],[r['tag'] for r in v],'F0 unchanged')
                seen[k]=pickidx
            choice=pickidx!=seen[k];at=(np.arange(len(v)),pickidx)
            yield dict(draw=i,role=k,events=len(v),games=len(counts),changed=int(choice.sum()),
               share=float(w@choice),loss=float(w@(u.max(1)-u[at])),win=float(w@g[at]),
               **{key:int((pickidx==j).sum()) for j,key in enumerate(TAGS)})

def fit10(out,keep):
    a=dataset('fit')
    b=[x for x in records(TARGET/'derived','potential') if int(x['usable'])]
    require_equal({r['episode'] for r in a.rows},{r['episode'] for r in b},'training keys')
    old=inputs(a.rows);pure=inputs(b)
    np.testing.assert_array_equal(old[1],a.y)
    np.testing.assert_array_equal(old[2],a.w)
    z=matrices(a.rows,SCORES);o=matrices(a.rows,OBS)
    full=features(o,z,'Fusion');scores=features(None,z,'Score')
    data=[];runs=[];bykey={}
    for i,x in enumerate(draws()):
        c=np.bincount(x,minlength=80)
        t=learned(old,pure,full,scores,c)
        if not i:
            for k,name in MAPPING.items():require_equal(t[k],load(MODELS/(name+'.json')),'original '+name)
            require_equal(t['F0'],locked()[F0],'original F0')
            require_equal(t['Pair'],load(P/'A4/derived/pair.json'),'original ScorePair')
        runs.append(t)
        for k in ROLES:bykey[code(i,k)]=t[k]
        data.append(dict(draw=i,unique=int((c>0).sum()),maximum=int(c.max()),
                   picks=' '.join(str(int(j)+TRAIN) for j in x),weights=' '.join(map(str,c.tolist()))))
    freeze(out,bykey);write(out/'transfer.json',[{k:t[k] for k in ('F0','F1','Pair')} for t in runs])
    table(out/'resamples.csv',data)
    trace=[r for r in records(P/'A4/derived','potential') if int(r['usable'])]
    table(out/'frozen_host.csv',evaluate(runs,trace))
    write(out/'plan.json',schedule10())
    write(out/'source.json',dict(seed=94901,order=94903,cohorts=80,n=N_FITS,penalty=.01,
                 material=normhash(P/'A4/derived/potential.csv'),labels=MAPPING,
                 paired=normhash(MODELS/'origin.json'),config=normhash(out/'config.json')))
    release(out,FOLDER,keep);print('COMPLETE A10 fit',len(bykey),len(runs)*7,now(),flush=True)

def get_run():
    p=Local(FOLDER,18486)
    t=schedule10()
    require_equal(load(FOLDER/'plan.json'),t,'setup fixed before play')
    require_equal(set(p.keys),set(model_keys()),'100 state policies')
    return t,p

def first(out,src):
    tasks,policy=get_run();t=tasks[0]
    require_equal(load(src/'schedule.json'),tasks,'plan')
    games,events,_,_,batch=read_batch(src/location(t),t,True,policy)
    require_equal((len(games),batch['warm_invocations'],sum(x['invocations'] for x in games)),(384,0,0),'local only')
    need(all(x['E2']==x['continued_bad']==0 for x in games),'invalid use')
    write(out/'wiring.json',dict(label=t['kind'],games=len(games),tickets=len(events),actors=t['seed']))
    print('A10 FIRST',len(games),'games + repeats',len(events),'tickets, 0 queries',now())

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['fit','collect','first'])
    p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--source',type=Path);a=p.parse_args()
    if a.task=='fit':fit10(fresh(a.out),a.keep)
    elif a.task=='first':first(fresh(a.out),a.source.resolve())
    else:
        tasks,policy=get_run()
        collect(a.out,tasks,policy,dispatch)
