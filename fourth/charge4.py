"""Matched 2 x 2 refill interventions on C6 prefixes. Each repeat runs a fresh headless Unity player."""
from charge_build import CHARGE_BUILD,CHARGE_EXE
from native4 import BATCHES,C6,info,register5
from base4 import *
from atlas import resources
from argparse import ArgumentParser
from itertools import product

REST=P/'C6x'
CHECKS=P/'C6xplay'
LABELS6=('Push','Hold')
CONDITIONS=('normal','refill','fixed','both')

def fingerprint():
    p=CHARGE_EXE.parent/'Charge_Data/Managed/Assembly-CSharp.dll'
    a=load(CHARGE_BUILD/'build.json')
    require_equal((sha(CHARGE_EXE),sha(p)),(a['exe'],a['assembly']),'diagnostic player')
    return a['assembly']

def jobs(out,first=False):
    return [(name,s,out) for name in (BATCHES[:1] if first else BATCHES) for s in (SEEDS[:1] if first else SEEDS)]

def fresh_game(folder,stage,s):
    _,_,a,n,maps=info(stage)
    res=play(folder,'bench',a,n,s,binary=CHARGE_EXE,fixed='no',middle='yes',profiles=','.join(maps))
    require_equal(res['assembly'],fingerprint(),'runtime approval')
    return player_meta(folder,'bench',s,a,n)

def names(stage):
    return ['middle-'+k for k in info(stage)[-1]]

def count_for(stage):
    _,_,_,n,maps=info(stage)
    return n*len(maps)*len(OPP)*2*2*4

def one(args):
    stage,s,out=args
    d=out/stage/f's{s}';t=now()
    first=fresh_game(d/'original',stage,s)
    second=fresh_game(d/'repeat',stage,s)
    tab=compare(d/'original',d/'repeat',names(stage))
    write(d/'batch.json',dict(stage=stage,seed=s,start=t,end=now(),assembly=first['assembly'],tables=tab,second=second,
         source=normhash(C6/stage/f's{s}'/'identical.json'),n=count_for(stage),queries=0))
    print('CLOSED',stage,s,count_for(stage),now(),flush=True)

def collect(out,workers):
    register5();fingerprint()
    proof=dict(original=normhash(C6/'derived/summary.json'),build=normhash(CHARGE_BUILD/'build.json'),
      plan=normhash(next((W/'notes').glob('167-*.md'))),modes=CONDITIONS,labels=LABELS6,sections=BATCHES,seeds=SEEDS)
    write(out/'plan.json',proof)
    threads(one,jobs(out),workers)
    print('COMPLETE C6x',sum(count_for(g)*3 for g in BATCHES),now(),flush=True)

def check_receipt(d,name,s,deep):
    _,_,a,n,_=info(name)
    v=load(d/'batch.json');r=player_meta(d/'original','bench',s,a,n)
    require_equal((v['stage'],v['seed'],v['assembly'],v['n'],v['queries'],v['source']),
               (name,s,r['assembly'],count_for(name),0,normhash(C6/name/f's{s}'/'identical.json')),'batch')
    require_equal(r['assembly'],load(CHARGE_BUILD/'build.json')['assembly'],'executable')
    require_equal(v['tables'],{k:normhash(d/'original'/(k+'.csv')) for k in names(name)},'archived rows')
    for key in ('timing','timeline','cells'):
        need(not any(records(d/'original',key)),'no duplicate native games')
    if deep:
        require_equal(player_meta(d/'repeat','bench',s,a,n),v['second'],'second runtime')
        require_equal(compare(d/'original',d/'repeat',names(name)),v['tables'],'repeat results')
    return v

def reexecute(args,live):
    g,s,out=args
    d=REST/g/f's{s}'
    meta=check_receipt(d,g,s,False)
    if live:
        y=out/g/f's{s}'
        fresh_game(y,g,s)
        require_equal(compare(d/'original',y,names(g)),meta['tables'],'archived playback')
    q=sum(1 for k in names(g) for _ in records(d/'original',k))
    require_equal(meta['n'],q,'all replayed interventions')
    return dict(stage=g,seed=s,assembly=meta['assembly'],inputs=normhash(d/'batch.json'),branches=q,
           tables=len(meta['tables']),queries=0)

def replay(out,workers,live,keep,sample):
    register5()
    need(not keep or (live and not sample),'full replay needed')
    v=threads(lambda args:reexecute(args,live),jobs(out/'scratch',sample),workers)
    if sample:
        require_equal({k:str(z) for k,z in v[0].items()},next(records(CHECKS,'jobs')),'archive sample')
    else:
        table(out/'derived/jobs.csv',v)
        require_equal(sum(r['branches'] for r in v),516096,'full check')
        release(out/'derived',CHECKS,keep)
    print('COMPLETE C6x replay',len(v),sum(r['branches'] for r in v),live,now(),flush=True)

def capacities(a):
    return tuple(map(int,a.split()))

def heads(stage):
    _,_,start,n,maps=info(stage)
    z={}
    for r in records(C6/stage/'s17/original','timeline'):
        name,s,j,k,arm=r['episode'].split('_')
        if arm!='B1' or r['tick'] not in ('35','75'):continue
        require_equal(name,'b0','root policy')
        key=k,int(s),OPP[int(j)],int(r['tick'])+5
        need(key not in z,'unique BT snapshot')
        z[key]=r['hash'],int(r['remaining'])
    require_equal(len(z),n*len(maps)*8,'source preconditions')
    return z

def classify(initial,left):
    if sum(left)==0:return 'none'
    if left==initial:return 'intact'
    if any(x and not y for x,y in zip(initial,left)):return 'fewer'
    return 'partial'

def rows6x(folder,stage,k,s,oldhead,common):
    orig=C6/stage/f's{s}/original'
    initial=resources(k)[0]
    _,_,a,n,_=info(stage)
    def item(r):
        return int(r['scenario']),r['opponent'],int(r['origin']),r['z']
    ref={item(r):r for r in records(orig,'middle-'+k) if r['z'] in LABELS6}
    require_equal(len(ref),n*16,'ordinary controls')
    rows={}
    for r in records(folder,'middle-'+k):
        j,o,t,z=item(r);m=int(r['mode']);key=(j,o,t,z,m)
        need(key not in rows and m in range(4),'one per intervention')
        old=ref[j,o,t,z]
        require_equal((r['prefix'],r['eligible'],r['train_seed'],r['active_n']),
          (old['prefix'],'1',str(s),old['active_n']),'unaltered history and live team')
        if m==0:require_equal({h:r[h] for h in old},old,'original branch, all fields')
        left,before,after=map(capacities,(r['remaining'],r['at_start'],r['at_end']))
        need(len(left)==len(before)==len(after)==6,'all sites')
        root=k,j,o,t
        require_equal((r['prefix'],sum(left)),oldhead[root],'actual native resource total')
        require_equal(common.setdefault(root,left),left,'six charges shared across conditions')
        need(all(0<=x<=y for x,y in zip(left,initial)),'pre-intervention stock')
        require_equal(before,initial if m%2 else left,'single refill')
        need(all(0<=x<=y for x,y in zip(after,before)),'nonincreasing charges')
        hit=int(r['blue_hits'])+int(r['red_hits'])
        if m>=2:require_equal(after,before,'restored after each resolution')
        else:need((sum(before)==sum(after))==(hit==0) and 0<=sum(before)-sum(after)<=hit,'observed charge drain')
        need(0<=hit<=50 and 0<=int(r['non_preempted'])<=int(r['active_n'])*5,'five combat decisions')
        need(0<=float(r['cover'])<=1 and r['ended'] in ('0','1') and len(r['trace'])==16,'branch endpoint')
        if not sum(before):
            need(float(r['cover'])==0 and hit==0,'impossible cover')
        if m%2 and initial==left:
            q=rows[j,o,t,z,m-1]
            require_equal({h:r[h] for h in q if h!='mode'},{h:q[h] for h in q if h!='mode'},'no stock to restore')
        rows[key]=r
    require_equal(len(rows),n*64,'all actions and modes')
    for j,o,t in product(range(a,a+n),OPP,(40,80)):
        left=common[k,j,o,t]
        nrow=dict(stage=stage,profile=k,seed=s,scene=j,opponent=o,origin=t,group=classify(initial,left),
             initial=sum(initial),remaining=sum(left),active=sum(x>0 for x in left),prefix=oldhead[k,j,o,t][0])
        for m,c in enumerate(CONDITIONS):
            push,hold=[rows[j,o,t,z,m] for z in LABELS6]
            for tag,r in [('push',push),('hold',hold)]:
                nrow[c+'_'+tag]=float(r['cover'])
                nrow[c+'_'+tag+'_hits']=int(r['blue_hits'])
            nrow[c]=float(hold['cover'])-float(push['cover'])
            nrow[c+'_ends']=int(push['ended'])+int(hold['ended'])
        yield nrow

def effect6(x):
    return dict(pairs=len(x),roots=len({(r['profile'],r['scene'],r['opponent'],r['origin']) for r in x}),
        **{k:float(np.mean([r[k] for r in x])) for c in CONDITIONS for k in [c,c+'_hold',c+'_push',c+'_hold_hits',c+'_push_hits']},
        interaction=float(np.mean([r['both']-r['fixed']-r['refill']+r['normal'] for r in x])),
        **{c+'_ends':sum(r[c+'_ends'] for r in x) for c in CONDITIONS})

def by_stratum(cells):
    return dict(checks=len(cells),
       **{c+'_mean':float(np.mean([r[c] for r in cells])) for c in CONDITIONS},
       **{c+'_passed':sum(r[c+'_ok'] for r in cells) for c in CONDITIONS},
       **{c+'_restored':sum(r[c+'_ok'] and not r['normal_ok'] for r in cells) for c in CONDITIONS[1:]},
       **{c+'_new_failure':sum((not r[c+'_ok']) and r['normal_ok'] for r in cells) for c in CONDITIONS[1:]})

def audit(out,source,keep,first):
    register5()
    folder=source or REST;plan=load(folder/'plan.json')
    require_equal(plan,dict(original=normhash(C6/'derived/summary.json'),build=normhash(CHARGE_BUILD/'build.json'),
             plan=normhash(next((W/'notes').glob('167-*.md'))),modes=list(CONDITIONS),labels=list(LABELS6),
             sections=list(BATCHES),seeds=list(SEEDS)),'scope')
    common={};starts={};grid=[];seen=[]
    for stage,s,_ in jobs(out,first):
        d=folder/stage/f's{s}';v=check_receipt(d,stage,s,source is not None)
        if stage not in starts:starts[stage]=heads(stage)
        recent=[r for k in info(stage)[-1] for r in rows6x(d/'original',stage,k,s,starts[stage],common)]
        require_equal(len(recent)*8,v['n'],'matched action counts')
        seen.append(dict(stage=stage,seed=s,pairs=len(recent),repeated=v['n'],assembly=v['assembly'],
              start=v['start'],end=v['end'],hash=normhash(d/'batch.json')))
        grid+=recent
        print('CHECKED',stage,s,len(recent),now(),flush=True)
    meta={(r['profile'],int(r['seed']),int(r['origin'])):r for r in records(C6/'derived','checks') if r['z']=='Hold'}
    cells=[]
    for (k,s,t),rs in sorted(grouped(grid,['profile','seed','origin']).items()):
        q=meta[k,s,t];r=effect6(rs)
        require_equal(r['pairs'],int(q['eligible']),'same members')
        need(abs(r['normal']-float(q['effect']))<1e-12 and float(q['threshold'])==.20,'same alignment gaps')
        good={m+'_ok':int(r[m]>=.20) for m in CONDITIONS}
        require_equal(good['normal_ok'],int(q['passed']),'original threshold')
        cap,rate=resources(k)
        cells.append(dict(profile=k,seed=s,origin=t,family='Field' if 'Field' in k else 'Atlas',capacity=sum(cap),
                  damage=rate,**r,**good))
    if first:
        need(not keep and source is not None,'no selection in pilot')
        print('TECHNICAL C6x',len(grid),len(grid)*8,now(),flush=True);return
    require_equal((len(grid),len(common),len(cells)),(64512,21504,654),'complete charge intervention')
    dest=out/'derived'
    table(dest/'pairs.csv',grid);table(dest/'jobs.csv',seen);table(dest/'cells.csv',cells)
    aggregate(dest,'strata',cells,by_stratum,{'':'family origin','_capacity':'capacity damage origin','_time':'origin','_seed':'seed'})
    aggregate(dest,'stock',grid,effect6,{'':'group','_origin':'group origin','_profile':'profile group'})
    summary=dict(states=len(common),pairs=len(grid),branches=len(grid)*8,controls=len(grid)*2,
          other=len(grid)*6,queries=0,batches=len(seen),**by_stratum(cells))
    write(dest/'summary.json',summary)
    if keep:
        need(source is not None and not REST.exists(),'new deposit')
        savearchive(source,REST,exclude=['repeat'])
        archive(dest,REST/'derived')
        equivalent(dest,REST/'derived')
    else:equivalent(dest,REST/'derived')
    print('COMPLETE C6x',summary,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('job',choices=['collect','audit','replay']);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--workers',type=int,choices=range(1,5),default=2)
    p.add_argument('--keep',action='store_true');p.add_argument('--first',action='store_true');p.add_argument('--live',action='store_true')
    q=p.parse_args();out=fresh(q.out)
    if q.job=='collect':collect(out,q.workers)
    elif q.job=='audit':audit(out,q.source,q.keep,q.first)
    else:replay(out,q.workers,q.live,q.keep,q.first)
