"""C9. Same first opportunities and actual branch outcomes as C8, comparing decision systems."""
from split_text import C8,SEEDS,START,N,HELD,EVAL_MAPS,BLOCKS,balance,CONTEXTS,context
from geo_policy import *
from substitution import scoring
from raw_check4 import signed_probability
from collections import defaultdict,Counter

DEST=P/'C9'
SIMPLE=[(F0,S0),(F0,'ProxyFusion'),('ResourceF','Resource'),('MapF','Spatial'),
        ('GuardF','GuardS'),('GuardMapF','GuardS'),('Spatial','Resource')]
INTERACTION=('MapF-ResourceF','Spatial-Resource')
TEXT={'Original':F0,'Resource':'ResourceF','Both':'MapF'}
NAMES=(S0,'ProxyFusion','Resource','Spatial',F0,'ResourceF','MapF','GuardS','GuardF','GuardMapF')

def ranks(v,head,prior_heads):
    obs=matrices(v,OBS);a=matrices(v,EXTRA)
    need([context(o) for o in obs]==[r['context'] for r in v],'tactical partition')
    require_equal([TAGS[i] for i in pick(prior(obs,None,'State'))],[r['snap_rule'] for r in v],'visible rule')
    require_equal(prior_heads['Fusion'],head[F0]['Fusion'],'fixed fusion')
    require_equal(prior_heads['State'],head[S0]['S0'],'fixed state')
    labels={}
    for k in (S0,'Resource','Spatial','GuardS'):
        sources,y=decisions(head[k],obs,a,None)
        labels[k]=[TAGS[i] for i in pick(y)]
    protected=[int(s=='Protect') for s in sources]
    labels['ProxyFusion']=[TAGS[i] for i in pick(scoring('Proxy',obs,prior_heads))]
    for k in ('GuardS','GuardF'):
        require_equal(head[k]['guard'],head['GuardS']['guard'],'common policy')
    require_equal(labels[S0],[r['tag'] for r in v],'original S0')
    return labels,protected

def choose(cases,scored):
    models=policies([S0,'Resource','Spatial','GuardS',F0,'GuardF'],'selected')
    prior_heads=load(P/'replacement/heads.json')
    choices,protect=ranks(cases,models,prior_heads)
    observed={(r['case_id'],r['variant']):r for r in scored}
    require_equal(len(observed),4*len(cases),'one observation for each text')
    for v,k in TEXT.items():
        choices[k]=[observed[r['case_id'],v]['Fusion'] for r in cases]
    for source,target in [(S0,'GuardS'),(F0,'GuardF'),('MapF','GuardMapF')]:
        sequence=['Hold' if g else j for g,j in zip(protect,choices[source],strict=True)]
        if target in choices:require_equal(sequence,choices[target],'local protection path')
        choices[target]=sequence
    require_equal(set(choices),set(NAMES),'all decisions')
    for i,r in enumerate(cases):
        yield {**{k:r[k] for k in ('case_id','profile','scene','context','episode','seed','lag','id','opponent')},
               'usable':int(r['usable']),'guard':protect[i],**{k:choices[k][i] for k in NAMES}}

def controlled():
    original=list(records(C8/'derived','potential'))
    scored=list(records(C8/'derived','scored'))
    actions=defaultdict(dict)
    for s in SEEDS:
        for r in records(C8/f'forks/s{s}/first','branches'):
            v=actions[r['case_id']]
            need(r['tag'] not in v,'unique action')
            v[r['tag']]=r['actions']
    decisions=list(choose(original,scored))
    require_equal(len(actions),len(decisions),'real branches')
    rows=[]
    for x,d in zip(original,decisions,strict=True):
        a=actions.pop(x['case_id'])
        require_equal(set(a),set((*TAGS,'Rule')),'all counterfactuals')
        if not d['usable']:continue
        best=max(float(x['u_'+t]) for t in TAGS)
        for k,b in SIMPLE:
            t,u=d[k],d[b]
            left,right=[float(x['u_'+label]) for label in (t,u)]
            win,bwin=[int(x['win_'+label]) for label in (t,u)]
            rows.append(dict(case_id=d['case_id'],profile=d['profile'],scene=int(d['scene']),context=d['context'],
                 label=k,ref=b,guard=d['guard'],choice=t,original=u,diff=int(t!=u),
                 moved=int(a[t]!=a[u]),win=win,refwin=bwin,gain=int(win>bwin),loss=int(win<bwin),
                 regret=best-left,reference_regret=best-right,utility=left,refutility=right,delta=left-right))
    need(not actions,'unmatched branches')
    return decisions,rows

def outcome(rows):
    v=dict(cases=len(rows),scenes=len({r['scene'] for r in rows}))
    for k in ['guard','diff','moved','win','refwin','gain','loss']:
        v[k]=sum(r[k] for r in rows)
    for k in ['regret','reference_regret','utility','refutility','delta']:
        v[k]=mean(r[k] for r in rows)
    v['rate']=(v['gain']-v['loss'])/len(rows)
    need(v['cases']>=v['diff']>=max(v['moved'],v['gain']+v['loss']),'choice consistency')
    require_equal(v['gain']-v['loss'],v['win']-v['refwin'],'win changes')
    return v

def compare_cases(clustered,scenes):
    add={};clusters=[];tests=[]
    for k,b in [*SIMPLE,INTERACTION]:
        seq=[];n=0
        for s in scenes:
            if (k,b)==INTERACTION:
                values={}
                for m in HELD:
                    # Both systems were compared with the corresponding local readout.
                    values[m]=add['MapF','Spatial',s,m]-add['ResourceF','Resource',s,m]
            else:
                values={m:mean(r['delta'] for r in clustered[k,b,s,m]) for m in HELD}
                for m in HELD:add[k,b,s,m]=values[m]
            delta=balance(values,BLOCKS)
            seq.append(delta)
            n+=sum(len(clustered[F0,S0,s,m]) for m in HELD)
            clusters.append(dict(label=k,ref=b,scene=s,delta=delta,**values))
        result=estimate(seq)
        p,m=signed_probability(seq)
        need(abs(p-result['p'])<1e-12 and m==result['nonzero'],'independent sign ranks')
        tests.append(dict(label=k,ref=b,cases=n,**result))
    require_equal(len(tests),8,'registered size')
    for r in holm(tests):
        r['direction']=1 if r['holm']<.05 and r['lo']>0 else -1 if r['holm']<.05 and r['hi']<0 else 0
    return tests,clusters

def run(out,keep):
    meta=load(C8/'derived/summary.json')
    picked,rows=controlled()
    require_equal((len(picked),sum(r['usable'] for r in picked)),(meta['cases'],meta['usable']),'shared C8 support')
    require_equal(len(rows),len(SIMPLE)*meta['usable'],'all paired policies')
    screens=list(records(C8/'derived','inclusion'))
    selected=[int(r['scene']) for r in screens if int(r['retained'])]
    size=grouped(rows,['label','ref','scene','profile'])
    for r in screens:
        for m in HELD:
            for k,b in SIMPLE:require_equal(len(size.get((k,b,int(r['scene']),m),[])),int(r[m]),'C8 denominator')
    require_equal([int(r['scene']) for r in screens],list(range(START,START+N)),'scene ordering')
    tests,clusters=compare_cases(size,selected)
    require_equal({r['cases'] for r in tests},{meta['held_cases']},'same inferred cells')
    table(out/'decisions.csv',picked);table(out/'pairs.csv',rows)
    table(out/'tests.csv',tests);table(out/'clusters.csv',clusters)
    aggregate(out,'maps',rows,outcome,{'':'profile label ref','_context':'profile context label ref'})
    used=[r for r in rows if r['profile'] in HELD and r['scene'] in selected]
    aggregate(out,'held',used,outcome,{'':'label ref','_context':'context label ref'})
    tally=dict(all_choices=len(picked),usable=meta['usable'],held=meta['held_cases'],scenes=len(selected),
         guard=load(SELECTION)['chosen'],source=normhash(C8/'derived/summary.json'),
         protection=sum(r['guard'] for r in picked),tests=len(tests),
         new_games=0,new_branches=0,new_generations=0)
    write(out/'summary.json',tally)
    release(out,DEST,keep)
    print('COMPLETE C9',tally,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    run(fresh(a.out),a.keep)
