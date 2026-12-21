"""C5. Analyse all preassigned maps, methods and resource combinations without selection."""
from field_design import *
from field_stats import decompose,intervals,SEED,DRAWS,N
from geo_policy import SELECTION,DEPLOY
from itertools import product

DEST=P/'C5'
COND=tuple(product(SEEDS,OPP,LAGS))
FACTOR={fieldcode(g,c,d):(g,i,j) for g in range(25) for i,c in enumerate((4,16)) for j,d in enumerate((90,55))}
IDS={v:k for k,v in FACTOR.items()}
METHODS=FIELD_METHODS
LAYERS=[(m,'') for m in METHODS]+FIELD_CONTRASTS
EXPECTED=(len(METHODS),25,N,2,2,36)

def read_panel(dest):
    register5()
    condition={v:i for i,v in enumerate(COND)}
    y=np.full(EXPECTED,-1,dtype=np.int8);points=np.full(EXPECTED,np.nan);dig=np.zeros(EXPECTED,dtype=np.uint64)
    starts={};routes={};headers=[];checks=[]
    legacy={r['layout'] for r in records(P/'C3local/derived','terminal')}
    for stage in SHARDS:
        path=P/stage/'derived'
        audit=load(path/'audit.json')
        require_equal(audit['receipt'],normhash(DEPLOY/'receipt.json'),'identical selected profiles')
        require_equal(audit['assembly'],load(FIELD_BUILD/'build.json')['assembly'],'same field build')
        require_equal(audit['schedule'],normhash(P/stage/'schedule.json'),'source job hashes')
        require_equal(load(P/stage/'schedule.json'),list5(stage),'pre-declared run grid')
        need(not any(audit[k] for k in ('E2','continued_bad','invocations','tokens','preliminary')),'full safe local shard')
        local={};count=0
        for r in records(path,'terminal'):
            k=r['label'];m=r['profile'];g,i,j=FACTOR[m];s=int(r['scene']);seen=r['layout']
            require_equal(starts.setdefault(s,seen),seen,'common pawn start')
            q=int(r['seed']),r['opponent'],int(r['lag'])
            idx=METHODS.index(k),g,s-FIELD_START,i,j,condition[q]
            need(m in profiles5(stage) and y[idx]==-1 and 0<=idx[2]<N,'exactly one game per key')
            require_equal(r['episode'],f"s{q[0]}_{s}_{OPP.index(q[1])}_{m}_Model_Shield_{q[2]}",'cell identity')
            y[idx]=int(r['win']);points[idx]=float(r['advantage']);dig[idx]=int(r['digest'],16)
            cnt=local.setdefault((k,m),Counter());cnt['n']+=1;cnt['wins']+=int(r['win']);count+=1
        for r in records(path,'routing'):
            code=r['label'],r['profile'];need(code not in routes,'once per routing rule')
            routes[code]={k:int(v) for k,v in r.items() if k not in ['label','profile']}
        for r in records(path,'groups'):
            key=k,m=r['label'],r['profile'];u=local.pop(key)
            require_equal((u['n'],u['wins'],int(r['issued'])),(864,int(r['wins']),routes[key]['requests']),'groups')
            region=FACTOR[m][0];c,d=resources(m)
            headers.append(dict(geometry=region,shard=stage,capacity=c[0],damage=d,
              **{t:r[t] for t in ['label','profile','games','wins','draws','win_fraction','mean_advantage','issued',
                'executed','eligible','proposal_steps','E1','E2','continued_bad']},
              **routes[key]))
        need(not local,'all local records')
        checks.append(dict(stage=stage,n=count,schedule=audit['schedule'],receipt=audit['receipt'],
             archive=normhash(path/'terminal.csv'),assembly=audit['assembly']))
        print('PANEL',stage,count,now(),flush=True)
    require_equal((len(starts),len(set(starts.values())),len(headers),len(routes),y.size),(24,24,800,800,691200),'all measurements')
    need(legacy.isdisjoint(starts.values()) and (y>=0).all() and np.isfinite(points).all(),'unique new spawns and complete scores')
    if load(SELECTION)['chosen']=='Strong':
        for v in [y,points,dig]:need(np.array_equal(v[METHODS.index('GuardS')],v[METHODS.index('StrongS')]),'same Strong')
        for m in FACTOR:require_equal(routes['GuardS',m],routes['StrongS',m],'routing identity')
    table(dest/'shards.csv',checks);table(dest/'methods.csv',headers)
    return y,points,dig,routes

SECTIONS=[('all','all',np.arange(36))]+[
    (key,j,np.asarray([pos for pos,row in enumerate(COND) if row[a]==j]))
    for a,(key,levels) in enumerate((('seed',SEEDS),('opponent',OPP),('lag',LAGS))) for j in levels]

def per_condition(y,points,dig):
    # Separate macro cells are NOT extra independent observations.
    for k,b in FIELD_CONTRASTS:
        a,l=METHODS.index(k),METHODS.index(b)
        for axis,j,ix in SECTIONS:
            first,second=y[a][...,ix],y[l][...,ix]
            agree=(dig[a]==dig[l])[...,ix]
            gap=(points[a]-points[l])[...,ix]
            wins=first.sum(axis=(1,-1));refwins=second.sum(axis=(1,-1))
            means=gap.mean(axis=(1,-1));ties=agree.sum(axis=(1,-1))
            gained=(first>second).sum(axis=(1,-1));lost=(second>first).sum(axis=(1,-1))
            denom=first.shape[1]*len(ix)
            need(np.array_equal(gained-lost,wins-refwins),'paired net benefit')
            for key,m in IDS.items():
                g,u,v=key
                yield dict(label=k,ref=b,axis=axis,level=j,profile=m,geometry=g,damage=(90,55)[v],capacity=(4,16)[u],
                    n=denom,wins=int(wins[key]),other=int(refwins[key]),identical=int(ties[key]),
                    gain=int(gained[key]),loss=int(lost[key]),net=int(wins[key]-refwins[key]),
                    delta=float((wins[key]-refwins[key])/denom),score=round(float(means[key]),10))

def distribution(out,y,points):
    summary=[];mats=[];cover=[]
    for label,ref in LAYERS:
        i=METHODS.index(label)
        for key,data in [('win',y),('advantage',points)]:
            v=data[i].mean(axis=-1)
            if ref:v=v-data[METHODS.index(ref)].mean(axis=-1)
            for name,part,values in decompose(v):
                collapsed=values.mean(axis=1)
                summary.append(dict(label=label,ref=ref,metric=key,setting=name,part=part,
                    layout_min=round(float(collapsed.min()),10),layout_max=round(float(collapsed.max()),10)))
                mats.append(values)
            if key!='win':continue
            for part,vals in [('held',v[1:]),('shift',v[1:]-v[:1])]:
                # A layout here denotes the average over the four resource cells.
                # Threshold comparisons use integer win differences at their own denominator.
                nets=np.rint(vals.mean(axis=1)*864).astype(int)
                slices=[('geometry',nets.sum(axis=(1,2)),3456),('conditions',nets.ravel(),864)]
                slices.extend((f'q{c}d{d}',nets[:,j//2,j%2],864) for j,(c,d) in enumerate(FIELD_FACTORS))
                for mode,z,denom in slices:
                    low=int(np.argmin(z));high=int(np.argmax(z))
                    def code(t):
                        if mode=='conditions':return fieldkeys(t//4+1)[t%4]
                        if mode=='geometry':return str(t+1)
                        return next(k for k in fieldkeys(t+1) if k.startswith('p'+mode[1:]+'Field'))
                    cover.append(dict(label=label,ref=ref,part=part,scope=mode,n=len(z),denominator=denom,
                      mean=round(float(z.mean()/denom),10),minimum=float(z[low]/denom),worst=code(low),
                      maximum=float(z[high]/denom),best=code(high),positive=int((z>0).sum()),same=int((z==0).sum()),
                      negative=int((z<0).sum()),below=int((z*100< -2*denom).sum())))
    require_equal((len(summary),len(cover)),(1440,240),'crossings and factors')
    results=intervals(summary,mats)
    table(out/'bootstrap.csv',results);table(out/'stability.csv',cover)
    for r in results:
        if r['setting']=='all' and r['part']=='held' and r['metric']=='win':
            x,=[x for x in cover if (x['label'],x['ref'],x['part'],x['scope'])==(r['label'],r['ref'],'held','conditions')]
            need(abs(r['delta']-x['mean'])<1e-9,'cells equal average')
    return results,cover

def illustrations(y):
    # First matching case, in predeclared map, scene, condition order. Retain all denominators.
    out=[]
    for k,b in FIELD_CONTRASTS:
        a=y[METHODS.index(k)];r=y[METHODS.index(b)];v=a-r
        def event(title,idx,left,right):
            g,s,t=map(int,idx)
            seed,name,lag=COND[t]
            def vals(key):return int(a[g,s,key[0],key[1],t]),int(r[g,s,key[0],key[1],t])
            def ref(key):return IDS[g,key[0],key[1]]
            return dict(label=k,ref=b,axis=title,geometry=g,scene=FIELD_START+s,seed=seed,opponent=name,lag=lag,
                  first=ref(left),second=ref(right),first_win=vals(left)[0],first_base=vals(left)[1],
                  second_win=vals(right)[0],second_base=vals(right)[1])
        for title,i,j in [('damage4',(0,0),(0,1)),('damage16',(1,0),(1,1)),('capacity90',(0,0),(1,0)),('capacity55',(0,1),(1,1))]:
            both=v[1:,:,i[0],i[1],:]*v[1:,:,j[0],j[1],:]<0
            found=np.argwhere(both)
            if len(found):
                x=found[0].copy();x[0]+=1
                out.append(dict(**event(title,x,i,j),available=len(found)))
        for role,val in [('gain',1),('loss',-1)]:
            found=np.argwhere(v[1:]==val)
            if len(found):
                g,s,i,j,t=found[0]
                out.append(dict(**event(role,(g+1,s,t),(i,j),(i,j)),available=len(found)))
    return out

def publish_all(out,keep):
    y,z,dig,route=read_panel(out)
    rows=list(per_condition(y,z,dig));require_equal(len(rows),13200,'all pairs with strata')
    table(out/'grid.csv',rows)
    results,cover=distribution(out,y,z)
    examples=illustrations(y)
    if examples:table(out/'examples.csv',examples)
    chosen=load(SELECTION)
    info=dict(seed=SEED,draws=DRAWS,chosen=chosen['chosen'],qualified=chosen['passed'],qualifier=normhash(SELECTION),
      layouts=24,anchor=1,scenes=N,per_cell=N*36,games=y.size,held=int(y[:,1:].size),
      methods=len(METHODS),contrasts=len(FIELD_CONTRASTS),summaries=len(results),counts=len(cover),examples=len(examples))
    write(out/'settings.json',info);release(out,DEST,keep)
    print('COMPLETE C5',info,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    args=p.parse_args();publish_all(fresh(args.out),args.keep)
