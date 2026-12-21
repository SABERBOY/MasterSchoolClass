"""C1 training outcomes. No prompts, target coordinates, or test outcomes used as inputs."""
from geo_policy import *
from potential import launch_value,utility,ACT,make_specs
from ranker import fit_model
from c_run import DESIGN

# Same branch consistency equations as third/potential.py, with the new approved assembly.
def value_data(folder,seed,start,n,idx,archived):
    for z in ('first','repeat'):
        require_equal(player_meta(folder/z,'forks',seed,start,n)['assembly'],assembly4(),'outcomes')
    f=folder/'first'
    files=['branches','endings']
    require_equal(load(folder/'verified.json'),
       {k:normhash(f/(k+'.csv')) for k in files} if archived else compare(f,folder/'repeat',files),'horizon')
    aa,bb=(records(f,name) for name in files)
    while True:
        rows=list(itertools.islice(aa,6))
        if not rows:break
        end=list(itertools.islice(bb,6))
        k=rows[0]['case_id'];x=idx.pop(k)
        need([r['tag'] for r in rows]==[z['tag'] for z in end]==ACT and x['seed']==seed,'all alternatives')
        need(all(x['case_id']==r['case_id']==z['case_id'] for r,z in zip(rows,end)),'pair routing')
        actions={};data={};bad=0
        for r,z in zip(rows,end):
            action=z['tag'];first=x['delivery_rule'] if action=='Rule' else action
            need(all(str(x[k])==r[k] for k in ('scene','profile','opponent','tick','hash','micro')) and
                 0<int(r['elapsed'])<=25 and r['first']==first and r['baseline']==rows[0]['baseline'],'start states')
            a=int(z['own_alive']);b=int(z['enemy_alive']);score=float(z['final_score']);h=int(z['ticks'])
            need(int(z['lease'])==25 and int(z['result'])==int(np.sign(a-b if not a*b else score)) and
                 z['finish']==('clock' if a*b else 'elimination' if a+b else 'mutual'),'end')
            need(x['tick']+int(r['elapsed'])<=h<=450 and (not a*b or h==450),'length')
            if int(r['elapsed'])<25:need(r['digest']==z['hash'] and float(r['score'])==score,'truncation')
            if action=='Rule':need(z['invalid_steps']=='0','rule infeasible')
            bad+=int(z['invalid_steps']);actions[action]=r['actions']
            won=int(z['result']=='1')
            for field,v in [('short',float(r['score'])),('final',score),('win',won),('u',utility(won,score))]:
                data[field+'_'+action]=v
        factual=x['tag'] if x['admission']=='accepted' else 'Rule'
        need(actions['Rule']==actions[x['delivery_rule']] and actions[factual]==x['actions'],'first action parity')
        yield dict(**x,invalid=bad,usable=int(not bad),same_first=len(set(actions.values()))==1,
                   distinct_actions=len(set(actions.values())),**data)

def eligibility(rs):
    n=Counter(r['eligible_at_receipt'] for r in rs)
    require_equal(len(rs),sum(n[k] for k in ('matched','ended','preemption','precondition')),'opportunity accounting')
    return dict(requests=len(rs),games=len({r['episode'] for r in rs}),**{k:n[k] for k in ('matched','ended','preemption','precondition')})

def available(rs):
    good=[r for r in rs if int(r['usable'])]
    return dict(cases=len(rs),usable=len(good),episodes=len({r['episode'] for r in good}),
       live=sum(int(r['nearest_charge'])>0 for r in good),invalid=sum(int(r['invalid'])>0 for r in rs),
       invalid_steps=sum(int(r['invalid']) for r in rs))

def resolve(out,points,ev,live):
    ref=P/'C1';dest=out/'derived'
    start,n=DESIGN['C1'][:2]
    build=bind(launch_value,SIDE=ATLAS)
    for s in SEEDS:
        p=f'forks/s{s}'
        make_specs(out/p,points,s)
        if not live:require_equal(normhash(out/p/'specs.csv'),normhash(ref/p/'specs.csv'),'original action prefixes')
    print('READY FOR FORKS',len(points),'points',now(),flush=True)
    if live:
        require_equal(sha(ATLAS.parent/'Atlas_Data/Managed/Assembly-CSharp.dll'),assembly4(),'same player')
        threads(lambda s:build(out/f'forks/s{s}',s,start,n))
    idx={r['case_id']:r for r in points};require_equal(len(idx),len(points),'unique cases')
    data=[r for s in SEEDS for r in value_data((out if live else ref)/f'forks/s{s}',s,start,n,idx,not live)]
    need(not idx and len(points)==len(data),'complete interventions')
    table(dest/'potential.csv',data)
    aggregate(dest,'eligibility',ev,eligibility,{'':'profile label','_lag':'profile label lag','_scene':'profile label scene'})
    aggregate(dest,'support',data,available,{'':'profile collector','_lag':'profile collector lag','_scene':'profile collector scene'})
    covered=available(data)
    require_equal(eligibility(ev)['matched'],covered['cases'],'branch count')
    write(dest/'coverage.json',dict(**covered,branches=6*len(points),replayed_branches=6*len(points),
        eligibility=eligibility(ev),policy_routes=list(TRAINERS),assembly=assembly4()))

def weighting(rows):
    m=Counter((r['profile'],r['collector'],r['episode']) for r in rows)
    nt=Counter((h,c) for h,c,_ in m)
    require_equal(set(nt),set(itertools.product(TRAIN_MAPS,TRAINERS)),'all source conditions represented')
    w=np.array([1./(len(nt)*nt[h,c]*m[h,c,ep]) for h,c,ep in
                 ((r['profile'],r['collector'],r['episode']) for r in rows)])
    need(abs(w.sum()-1)<1e-10 and min(w)>0,'proper distribution')
    mass=defaultdict(float)
    for a,q in zip(rows,w):mass[a['profile'],a['collector']]+=float(q)
    need(all(abs(q-.1)<1e-10 for q in mass.values()),'source balance')
    return w,[dict(profile=h,collector=c,games=nt[h,c],weight=mass[h,c]) for h,c in sorted(nt)]

def fit(out,keep):
    src=P/'C1/derived'
    data=[r for r in records(src,'potential') if int(r['usable'])]
    require_equal(len(data),load(src/'coverage.json')['usable'],'fitting sample')
    w,shares=weighting(data)
    table(out/'mix.csv',shares)
    x=matrices(data,OBS);a=matrices(data,EXTRA)
    y=matrices(data,['u_'+z for z in TAGS])
    target=y-y.mean(1,keepdims=True)
    outdata={}
    for key,cols in zip(DIRECT,[66,136,171]):
        v=full_features(x,a,key)
        h=fit_model('State','ridge01',v,target,w)
        require_equal(len(h['linear']),cols,'parameters')
        file=out/(key+'.json')
        write(file,h)
        outdata[key]=normhash(file)
    write(out/'configuration.json',dict(only_source=TRAIN_MAPS,n=len(data),lambda_l2=.01,potential=normhash(src/'potential.csv'),
        fields=list(OBS)+list(EXTRA),features=[10,15,17],weights='equal map, collector, represented game and decision within game',
        utility='center(.65*win+.35*(.5+clip(advantage,-500,500)/1000))',fallback=S0,heads=outdata))
    release(out,FITTED,keep)
    print('FITTED',len(data),outdata,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();fit(fresh(a.out),a.keep)
