"""Paired transient interventions on unseen histories. Equal weight per contributing game."""
from lab3 import *
from potential import anchors,launch_value,value_data,make_specs,archive_runs,ACT,OBS,SCORES
from batch3 import read_batch
from k_collect import location
from ranker import pick,predict,prior
from fit import LOCK,model_data
from effects import exact_rank,holm

def intervention(folder,src,design,policy,deep,reference=None):
    begin=min(t['start'] for t in design)
    n=max(t['start']+t['n'] for t in design)-begin
    points=[];events=[]
    for t in design:
        p=src/location(t)
        _,ev,_,_,_=read_batch(p,t,deep,policy)
        # A common episode identifier can appear in several independent arms.
        ctx=dict(t,stage=t['stage']+'-'+t['kind'],split=t['kind'])
        points+=list(anchors(p,ctx,ev));events+=ev
    support=sorted(set(x['seed'] for x in points))
    for s in support:
        f=folder/f'forks/s{s}'
        make_specs(f,points,s)
        if not deep:require_equal(normhash(f/'specs.csv'),normhash(reference/f'forks/s{s}/specs.csv'),'unchanged stimuli')
    base=folder if deep else reference
    if deep:threads(lambda s:launch_value(base/f'forks/s{s}',s,begin,n),jobs=support)
    index={x['case_id']:x for x in points};need(len(index)==len(points),'duplicate intervention')
    data=[v for s in support for v in value_data(base/f'forks/s{s}',s,begin,n,index,not deep)]
    need(not index and len(data)==len(points),'missing intervention')
    out=folder/'derived'
    table(out/'potential.csv',data)
    rows=[]
    for (host,),v in sorted(grouped(events,['label']).items()):
        counts=Counter(e['eligibility'] for e in v)
        points=[x for x in data if x['split']==host]
        need(len(points)==counts['matched'],'coverage')
        rows.append(dict(host=host,requests=len(v),games=len(set(x['episode'] for x in v)),
            **{k:counts[k] for k in ('ended','preemption','precondition','matched')},branches=6*len(points),
            retained=sum(x['usable'] for x in points),distinct=len(set(x['prompt_key'] for x in points if x['usable'])),
            retained_games=len(set(x['episode'] for x in points if x['usable']))))
    table(out/'coverage.csv',rows)
    print('history coverage',rows,flush=True)
    return data

def unseen_index(source):
    return {r['prompt_key'] for r in records(source,'potential') if r['split'] in ('fit','tune') and int(r['usable'])}

def contributions(points,hosts,models,pool):
    tags=list(POSTURES)
    for host in hosts:
        rows=[x for x in points if x['split']==host and x['usable']]
        oa=np.asarray([[float(x[k]) for k in OBS] for x in rows])
        z=np.asarray([[float(x[k]) for k in SCORES] for x in rows])
        pred={'v9e':z.argmax(axis=1),'Rule':prior(oa,None,'State').argmax(axis=1),
              'Push':np.full(len(rows),tags.index('Push'))}
        for k,m in models.items():pred[k]=pick(predict(m,oa,z))
        for i,x in enumerate(rows):
            need(tags[pred[host][i]]==x['tag'] and tags[pred['Rule'][i]]==x['snap_rule'],'observed policy reproduced')
            best=max(x['u_'+t] for t in tags)
            ref=tags[pred['v9e'][i]]
            for k,q in pred.items():
                t=tags[q[i]]
                yield dict(host=host,label=k,episode=x['episode'],case_id=x['case_id'],scene=x['scene'],id=x['id'],
                        seed=x['seed'],opponent=x['opponent'],lag=x['lag'],profile=x['profile'],
                        first=int(x['id']==1),admission=x['admission'],seen=int(x['prompt_key'] in pool),
                        chosen=t,raw=ref,changed=int(t!=ref),best=int(best-x['u_'+t]<=1e-10),
                        loss=best-x['u_'+t],win=x['win_'+t],short=x['short_'+t],final=x['final_'+t])

def describe(rows):
    games=grouped(rows,['episode'])
    return dict(decisions=len(rows),games=len(games),scenes=len(set(x['scene'] for x in rows)),
          changed=sum(x['changed'] for x in rows),best=sum(x['best'] for x in rows),
          wins=sum(x['win'] for x in rows),loss=mean(x['loss'] for x in rows),
          **{k+'_game':mean(mean(x[k] for x in es) for es in games.values()) for k in ('loss','win','final','short')})

def paired(rows,k,ref):
    grouped_cases=grouped([x for x in rows if x['label'] in (k,ref)],['case_id'])
    groups=defaultdict(list);flip=Counter()
    for rs in grouped_cases.values():
        z={x['label']:x for x in rs};a,b=z[k],z[ref]
        need(len(rs)==2 and a['episode']==b['episode'],'exact case pairing')
        groups[a['episode']].append((a,b))
        flip[a['win']-b['win']]+=1
    scenes=defaultdict(list)
    for g in groups.values():
        scenes[g[0][0]['scene']].append([mean(a[f]-b[f] for a,b in g) for f in ['loss','win','short','final']])
    out=dict(label=k,ref=ref,n_scenes=len(scenes),games=len(groups),decisions=len(grouped_cases),gain=flip[1],loss=flip[-1])
    ids=sorted(scenes);draw=np.random.default_rng(93757).integers(0,len(ids),(10000,len(ids)))
    counts=np.asarray([len(scenes[s]) for s in ids])
    total=np.asarray([np.sum(scenes[s],axis=0) for s in ids])
    for j,name in enumerate(['regret','win','short','final']):
        sums=total[:,j]
        d=float(sums.sum()/counts.sum())
        lo,hi=np.quantile(sums[draw].sum(axis=1)/counts[draw].sum(axis=1),[.025,.975])
        out.update({name+'_delta':d,name+'_lo':float(lo),name+'_hi':float(hi)})
    n,p=exact_rank(total[:,0]/counts)
    out.update(nonzero=n,p=p)
    return out

def summaries(out,points,hosts,models,selected,train):
    d=list(contributions(points,hosts,models,unseen_index(train)))
    table(out/'losses.csv',d)
    aggregate(out,'history',d,describe,{'':'host label','_lag':'host label lag','_actor':'host label seed',
              '_opponent':'host label opponent','_seen':'host label seen','_first':'host label first',
              '_status':'host label admission','_first_seen':'host label first seen'})
    comparisons=[(selected,'v9e'),(selected,'State'),('State','v9e'),('Rule','v9e'),('Push','v9e')]
    comparisons.extend((selected,k) for k in models if k not in (selected,'State'))
    stats=[]
    for (h,),v in sorted(grouped(d,['host']).items()):
        for k,ref in comparisons:
            stats.append(dict(host=h,**paired(v,k,ref)))
    table(out/'paired.csv',holm(stats))
    return stats

def deposit3(folder,destination):
    need(not destination.exists(),'existing history archive')
    archive(folder/'derived',destination/'derived')
    for f in sorted((folder/'forks').iterdir()):archive_runs(f,destination/'forks'/f.name)
    equivalent(folder/'derived',destination/'derived')

def quality(source,out,design,policy,selected,archive=None,models=None):
    sources=['v9e',selected]
    tasks=[t for t in design if t['kind'] in sources]
    data=intervention(out,source,tasks,policy,archive is None,archive)
    params=models if models is not None else {k:model_data(LOCK,k) for k in (selected,'State')}
    stats=summaries(out/'derived',data,sources,params,selected,D/'N0/derived')
    if archive:equivalent(out/'derived',archive/'derived')
    return stats
