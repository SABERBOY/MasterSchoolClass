"""A3b. Two behavior generators × two rewards × two deployment settings."""
from local_history import *
from fit import dataset,terms,pick
from ranker import prior
from a_report import validation
from choice import report,FIELDS
from effects import get_pairs
from itertools import combinations,product

PANEL=P/'A3b'
KEYS=['source','objective','bonus']
ARMS=[*CODES.values(),RULE]
DIRECT=[(CODES[1,0,1],S1),(CODES[0,1,1],S1)]
def panel():
    jobs=allocations('A3b',TEST,128,16,ARMS)
    require_equal((len(jobs),sum(map(size_k,jobs))),(216,41472),'locked panel')
    return jobs

def predictors(raw):
    obs=matrices(raw,OBS)
    utility=matrices(raw,['u_'+t for t in TAGS]);wins=matrices(raw,['win_'+t for t in TAGS])
    visits=Counter(x['episode'] for x in raw)
    require_equal(len(visits),2880,'all fit episodes included')
    weight=np.array([1/(len(visits)*visits[x['episode']]) for x in raw])
    return obs,utility,wins,weight

def fit(out,keep):
    old=dataset('fit').rows
    local=[r for r in records(TARGET/'derived','potential') if int(r['usable'])]
    require_equal({r['episode'] for r in old},{r['episode'] for r in local},'matched games')
    cohorts=[old,local]
    models={};summaries=[];by_lag=[]
    for host,raw in enumerate(cohorts):
        x,u,wins,w=predictors(raw)
        f=features(x,None,'State')
        for yi,reward in enumerate([u,wins]):
            y=reward-reward.mean(axis=1,keepdims=True)
            m=fit_model('State','ridge01',f,y,w)
            for pi,a in enumerate([0.,.02]):
                label=CODES[host,yi,pi]
                models[label]=dict(m,prior=a)
                if label in (S0,S1):require_equal(models[label],locked()[label],'reconstruct original '+label)
        keys=['blue_hp','red_hp','blue_alive','red_alive','distance','pad_distance','hp_swing','closing']
        summaries.append(dict(generator='Rule' if host else 'v9e',games=len(set(x['episode'] for x in raw)),
              decisions=len(raw),distinct=len(set(map(tuple,x))),win_best=float(w@wins.max(axis=1)),
              win_worst=float(w@wins.min(axis=1)),**{k:float(w@x[:,i]) for i,k in enumerate(keys)},
              **{t:int(sum(r['tag']==t for r in raw)) for t in TAGS}))
        for lag in LAGS:
            v=[r for r in raw if int(r['lag'])==lag]
            by_lag.append(dict(generator='Rule' if host else 'v9e',lag=lag,n=len(v),
              games=len({r['episode'] for r in v}),**{z:sum(r['tag']==z for r in v) for z in TAGS}))
    require_equal(len(models),8,'factorial')
    models[RULE]=snapped();freeze(out,models)
    table(out/'training.csv',summaries);table(out/'distribution.csv',by_lag)
    write(out/'origin.json',dict(vote=normhash(D/'N0/derived/potential.csv'),local=normhash(TARGET/'derived/potential.csv'),
        profile=MAIN,gate='Shield',first=TRAIN,last=TRAIN+79,penalty=.01,rule_bonus=.02,
        selectors={v:dict(zip(KEYS,k)) for k,v in CODES.items()}))
    print('REFIT paired 2880+2880',len(old),len(local),'reproduced S0 S+',flush=True)
    release(out,MODELS,keep)

def edges():
    result=[]
    for u,v in CODES.items():
        for i in range(3):
            if not u[i]:continue
            b=list(u);b[i]=0;result.append((v,CODES[tuple(b)]))
    require_equal(len(set(result)),12,'pairs')
    return result

def effects(rows):
    keys=sorted({x['scene'] for x in rows})
    v={}
    for (scene,label),rs in grouped(rows,['scene','label']).items():
        need(len(rs)==36,'balanced factorial')
        v[scene,label]=mean(x['win'] for x in rs)
    arrays={k:np.array([v[s,lab] for s in keys]) for k,lab in CODES.items()}
    for n in range(1,4):
        for dims in combinations(range(3),n):
            # Sum the 2^n signed corners, average over unmentioned factors.
            z=sum(np.prod([2*k[d]-1 for d in dims])*vec for k,vec in arrays.items())/(2**(3-n))
            q=estimate(z)
            yield dict(label='*'.join(KEYS[d] for d in dims),ref='factorial',unit='scene',test='Wilcoxon',
                       **q),z

def analyses(dest,g,ends):
    tests=[];details=[]
    for t,v in effects(ends):
        tests.append(t)
        for scene,d in zip(sorted({r['scene'] for r in ends}),v):details.append(dict(effect=t['label'],scene=scene,delta=d))
    table(dest/'factor_scene.csv',details)
    for a,b in DIRECT:
        pairs=matched(ends,a,b)
        diff=defaultdict(list);gain=loss=0
        for x,y in pairs:
            d=x['win']-y['win'];gain+=d>0;loss+=d<0
            diff[x['scene']].append(d)
        tests.append(dict(label=a,ref=b,unit='scene',test='Wilcoxon',**estimate([mean(v) for _,v in sorted(diff.items())])))
        tests.append(dict(label=a,ref=b,unit='game',test='McNemar',scenes=len(diff),nonzero=gain+loss,
                 delta=(gain-loss)/len(pairs),lo='',hi='',p=exact_binary(gain,loss)))
    require_equal(len(tests),11,'declared tests')
    for t in holm(tests):
        t['evidence']='supplementary' if t['unit']=='game' else 'positive' if t['holm']<.05 and t['lo']>0 else (
            'negative' if t['holm']<.05 and t['hi']<0 else 'insufficient')
    table(dest/'tests.csv',tests)
    for key in ['lag','seed','opponent']:
        rows=[]
        for (value,),sub in sorted(grouped(ends,[key]).items()):
            m={(s,k):mean(v['win'] for v in values) for (s,k),values in grouped(sub,['scene','label']).items()}
            for dim in range(3):
                vals=[]
                for s in sorted({s for s,k in m}):
                    vals.append(sum((2*k[dim]-1)*m[s,lab] for k,lab in CODES.items())/4)
                rows.append(dict(**{key:value},effect=KEYS[dim],delta=mean(vals)))
        table(dest/('factor_'+key+'.csv'),rows)

def audit(out,src,keep):
    tasks=panel();origin=src or PANEL;p=Local(MODELS);dest=out/'derived'
    pairs=edges()+[(k,RULE) for k in CODES.values()]
    g,ev=report(origin,out,tasks,pairs,p,fields=FIELDS,deep=bool(src))
    e=validation(origin,dest,tasks,g,ev,ARMS,128,())
    train={r['layout'] for r in records(TARGET/'derived','terminal')}
    need(train.isdisjoint(r['layout'] for r in e),'no train openings')
    table(dest/'breakdown.csv',contrasts(e,pairs));analyses(dest,g,e)
    write(dest/'config.json',dict(plans=normhash(origin/'schedule.json'),fits=normhash(MODELS/'config.json'),
                        training=normhash(MODELS/'origin.json'),methods={k:p.properties(k) for k in ARMS}))
    if keep:
        need(src is not None,'replay verification')
        publish(origin,out,PANEL,tasks)
    elif (PANEL/'derived').is_dir():equivalent(dest,PANEL/'derived')
    print('COMPLETE',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('task',choices=['fit','collect','audit','first'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.task=='fit':fit(fresh(a.out),a.keep)
    elif a.task=='collect':collect(a.out,panel(),Local(MODELS),dispatch)
    elif a.task=='first':
        from a_run import first
        first((a.source or PANEL).resolve(),fresh(a.out),panel(),Local(MODELS),DIRECT)
    else:audit(fresh(a.out),a.source,a.keep)
