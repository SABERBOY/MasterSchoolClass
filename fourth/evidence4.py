"""Small public tables plus compact sufficient statistics for browsing arbitrary matched comparisons."""
from base4 import *
from itertools import combinations,product
from collections import defaultdict
import re

COUNTS=('issued','delivered','accepted','executed','E1','E2','continued_bad','invocations','tokens','not_used_tokens','eligible','proposal_steps')
KEYS=('wins','draws','advantage',*COUNTS)
PAIR_KEYS=('gain','loss','identical')
NUM=re.compile(r'^[+-]?(?:0|[1-9]\d*)(?:\.\d*)?(?:[eE][+-]?\d+)?$')

def atom(x):
    if x=='':return None
    if NUM.fullmatch(x):
        return int(x) if re.fullmatch('[+-]?[0-9]+',x) else float(x)
    return x

def rows(key,cols=None,where=lambda x:True):
    path=Path(key)
    fields=cols.split() if cols else None
    return [{k:atom(x[k]) for k in (fields or x.keys())} for x in records(P/path.parent,path.name) if where(x)]

CORE='profile label games wins draws win_fraction mean_advantage issued delivered accepted executed E1 E2 continued_bad eligible proposal_steps step_coverage tokens not_used_tokens invocations'
def groups(key):return rows(key+'/derived/groups',CORE)

def panel(title,stages,left,right,initial=MAIN,note=''):
    data=matrix(stages)
    need(left!=right and {left,right}<=set(data['profiles'][initial]['labels']),'default contrast')
    return dict(title=title,left=left,right=right,map=initial,note=note,data=data)

def field_sets(stages):
    # Batch paths are unique per regime, but an episode ID repeats across policies.
    panels=defaultdict(lambda:defaultdict(dict))
    for stage in stages:
        for r in records(P/stage/'derived','games'):
            dest=panels[r['profile']][r['label']];key=(int(r['seed']),r['opponent'],int(r['lag']),int(r['scene']))
            need(key not in dest and r['episode']==f"s{key[0]}_{key[-1]}_{OPP.index(key[1])}_{r['profile']}_Model_Shield_{key[2]}",'unique match cell')
            dest[key]=(int(r['result']=='1'),int(r['result']=='0'),float(r['advantage']),*(int(r[k]) for k in COUNTS),r['digest'])
    return panels

def matrix(stage_names):
    cond=list(product(SEEDS,OPP,(5,15,30)));views={}
    refs={}
    for stage in stage_names:
        for row in rows(stage+'/derived/groups'):
            need((row['profile'],row['label']) not in refs,'unique summary key')
            refs[row['profile'],row['label']]=row
    for m,data in sorted(field_sets(stage_names).items()):
        labels=list(data);scenes=sorted({x[-1] for x in data[labels[0]]});length=len(scenes)
        ordered=[(*c,j) for c in cond for j in scenes]
        total=[];pairs=[];won=[];hashes=[]
        for k in labels:
            v=data[k]
            need(len(v)==len(ordered),'complete cell grid')
            raw=[v[p] for p in ordered]
            vals=np.asarray([x[:-1] for x in raw],float).reshape(len(cond),length,-1)
            need(vals.shape[2]==len(KEYS) and np.isfinite(vals).all(),'summary columns')
            dig=np.array([x[-1] for x in raw]).reshape(len(cond),length)
            won.append(vals[:,:,0].astype(bool));hashes.append(dig)
            total.append([[round(float(z),8) if j==2 else int(z) for j,z in enumerate(x)] for x in vals.sum(1)])
            ref=refs.pop((m,k))
            require_equal(ref['games'],len(ordered),'game count')
            for j,f in enumerate(KEYS):
                a=sum(x[j] for x in total[-1])
                if f=='advantage':need(abs(a/len(ordered)-ref['mean_advantage'])<1e-7,'score')
                else:require_equal(a,ref[f],f+' total')
        for i,j in combinations(range(len(labels)),2):
            gain=(won[i]&~won[j]).sum(1);loss=(won[j]&~won[i]).sum(1)
            same=(hashes[i]==hashes[j]).sum(1)
            need(np.array_equal(gain-loss,won[i].sum(1)-won[j].sum(1)) and np.all(gain+loss+same<=length),'gain loss identity')
            pairs.append(np.column_stack([gain,loss,same]).tolist())
        views[m]=dict(n=length,labels=labels,totals=total,pairs=pairs)
    need(not refs,'all group totals checked')
    return dict(stages=stage_names,cells=cond,metrics=KEYS,paired=PAIR_KEYS,profiles=views)

# Shared timing browser. First actual use, post-switch events and per-step CPU have different denominators.
BURDEN='steps ge_05 p50_ms p95_ms p99_ms max_ms within_target sd_seeds win_17 win_43 win_97'
SEQUENCE='switched response_first recovery_first same only_response only_recovery neither'
EVENTS='events censored observed_by_tau terminal_before_tau observed_fraction upper_if_unknown'
TOTALS='games wins draws win_fraction issued accepted executed E1 E2 continued_bad eligible proposal_steps step_coverage invocations tokens not_used_tokens rejected_tokens rpc_ms tokens_game rapid_min actual_switches_min'
def clock_rows(stages):
    index='stage profile label lag'
    fields=['median','exact_by3','legacy_changed',*EVENTS.split()]
    cols=[*index.split(),*BURDEN.split(),*SEQUENCE.split(),*TOTALS.split(),*[a+'_'+f for a in ('response','recovery') for f in fields]]
    require_equal(len(cols),len(set(cols)),'distinct columns')
    body=[]
    for stage in stages:
        def key(r):return (r['profile'],r['label'],str(r['lag']))
        m={};events={};detail={};timings={};totals={}
        for v in rows('precision/'+stage+'/medians',where=lambda x:x['opponent']=='all'):
            m[key(v),v['metric']]=v
        for v in rows('timing/'+stage+'/events',where=lambda x:x['level']=='all'):
            events[(v['profile'],v['label'],str(v['scope'])),v['metric']]=v
        for v in rows('timing/'+stage+'/sequence'):detail[key(v)]=v
        for v in rows('timing/'+stage+'/burden'):timings[key(v)]=v
        for v in rows(stage+'/derived/groups')+rows(stage+'/derived/groups_lag'):
            v.setdefault('lag','all');totals[key(v)]=v
        require_equal(set(timings),set(detail),'sequence')
        require_equal(set(timings),set(totals),'summary')
        require_equal(len(totals)*2,len(m),'all medians')
        for label,t in sorted(timings.items()):
            seq=detail[label];s=totals[label]
            require_equal((s['games'],s['cpu_ge_05']),(seq['games'],t['ge_05']),'CPU threshold')
            require_equal(t['steps'],s['decisions'],'all controller intervals')
            d={**t,**seq,**s}
            for a in ('response','recovery'):
                e=events.pop((label,a));r=m.pop((label,a))
                require_equal((r['switched'],r['events'],r['censored']),(seq['switched'],e['events'],e['censored']),'event count')
                for k in fields:d[a+'_'+k]=r[k] if k in ['median','exact_by3','legacy_changed'] else e[k]
            body.append([round(d[k],9) if isinstance(d[k],float) else d[k] for k in cols])
        need(not m and not events,'full linkage')
    return dict(fields=cols,values=body,stages=stages)
