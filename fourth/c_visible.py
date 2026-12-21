"""C7 supplementary panel. C3 comparisons and selection remain untouched."""
from c_joint import ingest,changes,comparison,vectors,balance,across,COST
from c_run import *
from disclose import MATCH,VISIBLE,simplified

ADD_PAIRS=[('MapF',F0),('GuardMapF','GuardF'),('GuardMapF','MapF'),
           ('MapF','Spatial'),('GuardMapF','GuardS'),('GuardMapF','Spatial')]
MASK=['MapF','GuardMapF',F0,'GuardF','Spatial','GuardS']
INTERACTION=('GuardMapF-GuardF','MapF-Fusion')
FAMILY=ADD_PAIRS[:3]+[INTERACTION]+ADD_PAIRS[3:]
JOINT=P/'C7joint'

def tests_from_net(sequence):
    require_equal(set(sequence),set(ADD_PAIRS),'six direct comparisons')
    vals={}
    for pair,data in sequence.items():
        require_equal(set(data),set(range(1043000,1043032)),'all 32 starts')
        for v in data.values():require_equal(set(v),set(HELD),'held maps')
        vals[pair]=[balance(data[i],BLOCKS) for i in sorted(data)]
    vals[INTERACTION]=[y-x for x,y in zip(vals[ADD_PAIRS[0]],vals[ADD_PAIRS[1]])]
    tests=[dict(label=k,ref=b,**estimate(vals[k,b])) for k,b in FAMILY]
    holm(tests)
    for r in tests:
        r['direction']=int(r['holm']<.05)*int((1 if r['lo']>0 and r['delta']>0 else -1 if r['hi']<0 and r['delta']<0 else 0))
    return tests,[dict(label=k,ref=b,scene=i+1043000,delta=z) for k,b in FAMILY for i,z in enumerate(vals[k,b])]

def decide(tests,pairs,rows):
    result={}
    for k,b in ADD_PAIRS[:2]:
        v={x['profile']:x['win'] for x in pairs if (x['label'],x['ref'])==(k,b)}
        require_equal(set(v),set(EVAL_MAPS),'all seven configurations')
        worst=min(v.values())
        invalid=sum(x['E2']+x['continued_bad'] for x in rows if x['label']==k)
        direct=next(x['direction'] for x in tests if (x['label'],x['ref'])==(k,b))
        result[k]=dict(reference=b,by_map=v,worst=worst,invalid=invalid,positive=direct==1,
                       passed=bool(direct==1 and worst>=-.02 and invalid==0))
    return result

def prefix_trace(left,right,la,lb):
    """Where does a change in the text enter otherwise identical decisions?"""
    ep=left['episode']
    require_equal(ep,right['episode'],'same episode')
    u={x['query']['snapshot_tick']:x for x in la[1]}
    v={x['query']['snapshot_tick']:x for x in lb[1]}
    need(len(u)==len(la[1]) and len(v)==len(lb[1]),'one ticket per step')
    path=dict(shared=0,paid=0,changed_scores=0,changed_vote=0,changed_tag=0,
              first_question=-1,first_scores=-1,first_tag=-1,first_action=-1,split=-1)
    for i,(a,b) in enumerate(zip(la[0],lb[0])):
        t=i*5
        require_equal((a['pre'],a['micro'],a['emergency'],int(a['tick'])),(b['pre'],b['micro'],b['emergency'],t),'common motion')
        require_equal(t in u,t in v,'common observations')
        if t in u:
            x,y=u[t],v[t]
            # Active posture can differ before the world has moved. It is not a feature of either fusion.
            visible=lambda z:{k:c for k,c in z['query'].items() if k!='active'}
            require_equal(visible(x),visible(y),'equal visible status at shared tick')
            m,n=x['reply'],y['reply']
            require_equal(m['source'],n['source'],'same selector and guard')
            path['shared']+=1
            if m['source']=='Fusion':
                path['paid']+=1
                if path['first_question']<0:path['first_question']=t
                require_equal(simplified(x)['wire'],y['wire'],'same questions except appendix')
                need(x['wire']!=y['wire'],'extension present')
                s=[r['value'] for r in m['probes']];z=[r['value'] for r in n['probes']]
                require_equal((len(s),len(z)),(5,5),'complete scores')
                path['changed_vote']+=m['original']!=n['original']
                if s!=z:
                    path['changed_scores']+=1
                    if path['first_scores']<0:path['first_scores']=t
                else:require_equal(m['tag'],n['tag'],'same scores yield the same choice')
            else:
                require_equal((m['source'],m['tag'],n['tag']),('Protect','Hold','Hold'),'matched guard')
            if m['tag']!=n['tag']:
                need(path['first_scores']>=0,'scores differ before first proposal change')
                path['changed_tag']+=1
                if path['first_tag']<0:path['first_tag']=t
        if a['actions']!=b['actions'] and path['first_action']<0:
            need(path['first_tag']>=0 and path['first_tag']+left['lag']<=t and int(a['micro'])>0 and a['tag']!=b['tag'],'receipt before dispatch')
            path['first_action']=t
        if a['post']!=b['post']:
            need(path['first_action']>=0,'motion after action')
            path['split']=t+5
            break
    if path['split']<0:
        require_equal((len(la[0]),left['digest'],left['result']),(len(lb[0]),right['digest'],right['result']),'outcome without change')
    return dict(**{k:left[k] for k in ('label','episode','scene','seed','lag','opponent','profile')},ref=right['label'],
                **path,gain=int(left['win']>right['win']),loss=int(left['win']<right['win']),
                token_increase=left['tokens']-right['tokens'],question_increase=(left['invocations']-right['invocations'])//5)

def histories(stage,t):
    root=P/stage/location(t)
    trace={s['sid']:s['trace'] for s in records(root/'original','states')}
    data=defaultdict(list)
    for x in lines(root/'rpc.jsonl')[2:]:data[x['query']['episode']].append(x)
    paired={}
    for ep,steps in seq(root/'original','steps'):
        for r in steps:
            for k in ('pre','post'):r[k]=trace[r[k]]
        need(ep not in paired,'distinct histories')
        paired[ep]=(steps,data.pop(ep))
    need(not data and len(paired)==336,'complete prefix sample')
    return paired

def paths_visible(rows):
    source={(t['kind'],t['start'],t['seed']):t for t in tasks('C3real') if t['kind'] in MATCH.values()}
    index={(r['label'],r['episode']):r for r in rows}
    for plan in tasks('C7'):
        k=plan['kind'];b=MATCH[k];control=source.pop((b,plan['start'],plan['seed']))
        actual=histories('C7',plan);reference=histories('C3real',control)
        require_equal(list(actual),list(reference),'matching games in matching order')
        for ep,a in actual.items():yield prefix_trace(index[k,ep],index[b,ep],a,reference[ep])
    need(not source,'all reference batches aligned')

def path_stats(v):
    return dict(games=len(v),**{k:sum(r[k] for r in v) for k in
                ('shared','paid','changed_scores','changed_vote','changed_tag','gain','loss','token_increase','question_increase')},
                **{k:sum(r[k]>=0 for r in v) for k in ('first_question','first_scores','first_tag','first_action','split')})

def run(out,keep):
    roots=['C3local','C3real','C7']
    data=[r for stage in roots for r in ingest(stage) if r['label'] in MASK]
    require_equal(len(data),6*7*1152,'complete panel')
    require_equal(check_layout(data),32,'shared openings')
    for (ep,),v in grouped(data,['episode']).items():
        need(len(v)==len(MASK) and set(r['label'] for r in v)==set(MASK)
             and len({(r['layout'],r['pads']) for r in v})==1,'same spawn and resources')
    deltas=list(changes(data,ADD_PAIRS));by=grouped(deltas,['label','ref'])
    tests,clusters=tests_from_net({pair:vectors(v) for pair,v in by.items()})
    aggregate(out,'pairs',deltas,comparison,{'':'label ref profile','_lag':'label ref profile lag',
                       '_seed':'label ref profile seed','_opponent':'label ref profile opponent'})
    pairs=summarize(deltas,['label','ref','profile'],comparison)
    write(out/'decision.json',decide(tests,pairs,data))
    table(out/'tests.csv',tests);table(out/'clusters.csv',clusters)
    table(out/'levels.csv',bind(across,ZERO=tuple(MASK),ASK=())(data))
    paths=list(paths_visible(data))
    require_equal(len(paths),TOTALS['C7'],'two text comparisons')
    table(out/'paths.csv',paths)
    aggregate(out,'divergence',paths,path_stats,{'':'label ref profile','_all':'label ref','_lag':'label ref profile lag'})
    write(out/'checks.json',dict(games=len(data),new_games=len(paths),pairs=len(deltas),starts=32,tests=len(tests),
          receipts=[normhash(k/'receipt.json') for k in [DEPLOY,VISIBLE]],
          sources={stage:normhash(P/stage/'derived/audit.json') for stage in roots},
          counters={stage:normhash(P/(stage+'_meter')/'derived/checks.json') for stage in roots}))
    release(out,JOINT,keep)
    print('COMPLETE C7 joint',len(data),len(paths),now(),flush=True)

if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('out',type=Path);parser.add_argument('--keep',action='store_true')
    a=parser.parse_args();run(fresh(a.out),a.keep)
