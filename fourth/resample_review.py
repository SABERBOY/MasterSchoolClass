"""A10 closed-loop sensitivity report. Descriptive variation over training resamples; no independent-replicate claim."""
from resample import *
from statistics import median

def contrasts10():
    for i in range(N_FITS+1):
        for j in (0,1):
            yield i,'generator'+str(j),code(i,'L'+str(j)),code(i,'Q'+str(j))
        if i:
            for k in ROLES:yield i,'fit'+k,code(i,k),code(0,k)

def panel_trace(src,tasks,games,events):
    # One signature per episode, allowing exact path comparison without retaining over three million dictionaries.
    cols=defaultdict(dict);tags=defaultdict(list)
    for r in events:tags[r['label'],r['episode']].append((int(r['snap']),r['tag']))
    for r in games:
        name=r['label'];ep=r['episode']
        cols[name][ep]=dict(scene=r['scene'],seed=r['seed'],opponent=r['opponent'],lag=r['lag'],digest=r['digest'],
                 win=int(r['result']==1),advantage=float(r['advantage']),tags=tuple(tags.pop((name,ep))))
    need(not tags,'all ticket streams')
    for t in tasks:
        for ep,v in seq(src/location(t)/'original','steps'):
            x=cols[t['kind']][ep]
            x['actions']=''.join(s['actions'] for s in v)
            need(len(x['actions'])==len(v)*5,'five action digits')
    return cols

def comparison_trace(out,src,tasks,games,events):
    cols=panel_trace(src,tasks,games,events)
    data=[]
    for i,role,k,b in contrasts10():
        left,right=cols[k],cols[b]
        require_equal(sorted(left),sorted(right),'same conditions')
        for ep,a in sorted(left.items()):
            r=right[ep]
            changed=int(a['tags']!=r['tags'])
            different=int(a['actions']!=r['actions'])
            same=int(a['digest']==r['digest'])
            need(not different or changed,'motion without new proposal')
            # The engine records one digest per five physics ticks. Clipping at the edge
            # can bring different micro actions to the same recorded state (see note 136).
            need(same or different,'state difference without an action difference')
            if changed:
                pair=next(((x,y) for x,y in zip(a['tags'],r['tags']) if x!=y),None)
                need(pair is not None and pair[0][0]==pair[1][0] and pair[0][1]!=pair[1][1],'first divergence')
                lock=pair[0][0]+a['lag']
                require_equal(a['actions'][:lock],r['actions'][:lock],'no change before receipt')
            data.append(dict(draw=i,role=role,label=k,ref=b,episode=ep,scene=a['scene'],seed=a['seed'],opponent=a['opponent'],
                lag=a['lag'],proposals=changed,actions=different,identical=same,converged=int(same and different),
                win=a['win'],other=r['win'],
                gain=int(a['win']>r['win']),loss=int(a['win']<r['win']),delta=a['win']-r['win'],score=a['advantage']-r['advantage']))
    require_equal(len(data),146*1152,'all pairs')
    table(out/'changes.csv',data)
    def summarize10(v):
        d=dict(n=len(v),**{k:sum(r[k] for r in v) for k in ['win','other','gain','loss','proposals','actions','identical','converged']})
        require_equal(d['actions']-d['converged'],d['n']-d['identical'],'physical-state accounting')
        d.update(net=d['gain']-d['loss'],delta=mean(r['delta'] for r in v),score=mean(r['score'] for r in v))
        require_equal(d['net'],d['win']-d['other'],'accounted transitions')
        return d
    agg=[]
    for key in ('all','scene','seed','lag','opponent'):
        fields=['draw','role','label','ref']+([] if key=='all' else [key])
        for group,v in sorted(grouped(data,fields).items()):
            row=dict(zip(fields,group));val=row.pop(key,'all')
            agg.append(dict(**row,scope=key,level=val,**summarize10(v)))
    table(out/'cells.csv',agg)
    summaries=[]
    for (role,scope,level),v in sorted(grouped(agg,['role','scope','level']).items()):
        u=[r for r in v if r['draw']]
        require_equal(len(u),N_FITS,'all training resamples')
        net=[x['net'] for x in u];point=next((x['net'] for x in v if not x['draw']),None)
        summaries.append(dict(role=role,scope=scope,level=level,n=v[0]['n'],original=point,draws=len(u),
            low=min(net),high=max(net),median=median(net),positive=sum(x>0 for x in net),negative=sum(x<0 for x in net),
            zero=net.count(0),**{k:median(t[k] for t in u) for k in ('delta','score','proposals','actions','identical')}))
    table(out/'sensitivity.csv',summaries)
    return len(data)

def reused_trace(dest):
    v=list(records(FOLDER,'frozen_host'))
    summary=[]
    for (role,),rs in sorted(grouped(v,['role']).items()):
        base,=[x for x in rs if int(x['draw'])==0]
        for field in ['share','changed','loss','win','Push','Hold']:
            z=[float(x[field]) for x in rs if int(x['draw'])]
            require_equal(len(z),N_FITS,'A4 resampled fits')
            summary.append(dict(role=role,metric=field,original=float(base[field]),low=min(z),median=median(z),high=max(z)))
    table(dest/'fixed.csv',summary)

def run(dest,src,keep):
    design,p=get_run();origin=src or RESULT;d=dest/'derived'
    g,ev,_,cpu,batches=collect_data(origin,design,bool(src),p)
    summary=export(d,g,ev,cpu,batches);del cpu;gc.collect()
    require_equal((summary['games'],summary['invocations'],summary['warm_invocations']),(115200,0,0),'purely local')
    variation(d,g);adaptation(d,g)
    ends=validation(origin,d,design,g,ev,model_keys(),TOTAL,())
    layouts={t['layout'] for t in ends}
    for stage in ('A2','A3a','A3b','A6','A7'):
        need(layouts.isdisjoint(x['layout'] for x in records(P/stage/'derived','terminal')),'distinct layouts '+stage)
    print('CHECKED',len(ends),'new layouts',len(layouts),now(),flush=True)
    count=comparison_trace(d,origin,design,g,ev)
    del ev;gc.collect()
    reused_trace(d)
    write(d/'audit.json',dict(original_draw=0,training_samples=N_FITS,tests=0,scenes=TOTAL,conditions=36,
         policies=len(model_keys()),matched=count,model_set=normhash(FOLDER/'config.json'),schedule=normhash(origin/'schedule.json')))
    if keep:
        need(src is not None,'must run original')
        publish(origin,dest,RESULT,design)
    else:equivalent(d,RESULT/'derived')
    print('COMPLETE A10',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    p.add_argument('--keep',action='store_true');v=p.parse_args()
    run(fresh(v.out),v.source,v.keep)
