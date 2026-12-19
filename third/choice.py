"""N. Trace controlled closed-loop decisions to their first consequence and run locked checks."""
from relay import *
from effects import matched,labels,summary
from reduce3 import collect_data,publish,export,contrast
from batch3 import signature
from ranker import OBS,SCORES
from potential import qfields
from controls3 import adaptation,variation

FIELDS=('win','coverage','soft','fallback','advantage','rapid','tokens_min','rpc_min')
def quality_deltas(rows,ev,label,ref,profile=MAIN):
    games=[x for x in rows if x['profile']==profile and x['label'] in (label,ref)]
    by={k:summary(v) for k,v in grouped(games,['label','lag']).items()}
    agg={k:summary(v) for k,v in grouped(games,['label']).items()}
    x=agg[label,];b=agg[ref,]
    tiers=[labels([e for e in ev if e['profile']==profile and e['label']==label and e['lag']==lag]) for lag in LAGS]
    return dict(label=label,profile=profile,ref=ref,games=x['games'],wins=x['wins'],ref_wins=b['wins'],
       win_delta=x['win_fraction']-b['win_fraction'],cover_delta=x['step_coverage']-b['step_coverage'],
       soft_delta=x['soft_fraction']-b['soft_fraction'],worst_lag=min(by[label,k]['win_fraction']-by[ref,k]['win_fraction'] for k in LAGS),
       top=max(r['proposal_max'] for r in tiers),classes=min(r['proposal_classes'] for r in tiers),
       E2=x['E2'],continued_bad=x['continued_bad'])

def criteria(z,passed,overall=.005,tier=-.05,coverage=-.05,soft=.03):
    flags=dict(history_ok=bool(passed),win_ok=z['win_delta']>=overall-1e-12,lag_ok=z['worst_lag']>=tier-1e-12,
           feasible=z['E2']==z['continued_bad']==0,coverage_ok=z['cover_delta']>=coverage-1e-12,soft_ok=z['soft_delta']<=soft+1e-12,
           diversity_ok=z['top']<=.80 and z['classes']>=4)
    return dict(**z,**flags,passed=all(flags.values()))

def n1select(out,g,ev):
    hist=load(D/'N1a/check/decision.json')
    loss={r['label']:float(r['equal_game']) for r in records(D/'N1a/check','comparison') if r['lag']=='all'}
    eligible=[];rows=[]
    for k in KINDS:
        z=quality_deltas(g,ev,k,'v9e')
        z=criteria(z,hist[k]['passed'])
        rows.append(dict(**z,eligible=k!='State',check_loss=loss[k]))
        if z['passed'] and k!='State':eligible.append((-z['wins'],loss[k],0 if k=='Score' else 1,k))
    winners=[v[-1] for v in sorted(eligible)]
    decision=dict(passed=bool(winners),eligible=winners,selected=winners[0] if winners else None,
                  main=MAIN,reference='v9e',ablation='State',fits=normhash(LOCK/'frozen.json'))
    table(out/'criteria.csv',rows);write(out/'decision.json',decision)
    print('N1b decision',decision,flush=True)
    return decision

def view(path):
    t=Trace(path)
    result={}
    for ep,steps in seq(path,'steps'):
        for r in steps:
            for k in ('pre','post'):r[k]=t.trace[int(r[k])]
        result[ep]=steps
    return result

def first_change(x,y,steps,tickets):
    a,b=[(r['label'],r['episode']) for r in [x,y]]
    left,right=steps[a],steps[b]
    different_gates=x['arm']!=y['arm']
    owner_split=False
    ci=[{e['snap']:e for e in tickets[k]} for k in [a,b]]
    cr=[{e['receive']:e for e in tickets[k] if e['receive']>=0} for k in [a,b]]
    r={k:x[k] for k in ('profile','label','scene','seed','opponent','lag','episode','block','result')}
    r.update(ref=y['label'],reference=y['episode'],ref_result=y['result'],
          gain=int(x['result']==1 and y['result']!=1),loss=int(x['result']!=1 and y['result']==1),
          common=0,shared_requests=0,different_tags=0,first_tag=-1,proposal='',ref_proposal='',
          first_admission=-1,first_posture=-1,first_action=-1,first_split=-1,tag='',ref_tag='',actions='',
          ref_actions='',source='',ref_source='',pre='')
    for j,(u,v) in enumerate(zip(left,right)):
        t=j*5;r['common']+=1
        need(u['pre']==v['pre'] and u['micro']==v['micro'] and u['emergency']==v['emergency'],'common prefix')
        need((t in ci[0])==(t in ci[1]) and (t in cr[0])==(t in cr[1]),'aligned clock')
        if t in ci[0]:
            p,q=[d[t] for d in ci]
            require_equal((p['hash'],p['snap_rule']),(q['hash'],q['snap_rule']),'same information')
            r['shared_requests']+=1
            if p['invocations']==q['invocations']==5:
                require_equal((p['prompt_key'],p['score_key']),(q['prompt_key'],q['score_key']),'same votes')
            if p['tag']!=q['tag']:
                r['different_tags']+=1
                if r['first_tag']<0:r.update(first_tag=t,proposal=p['tag'],ref_proposal=q['tag'])
        if t in cr[0] and cr[0][t]['admission']!=cr[1][t]['admission'] and r['first_admission']<0:r['first_admission']=t
        if u['owner']!=v['owner']:owner_split=True
        if u['tag']!=v['tag'] and int(u['micro']) and r['first_posture']<0:r['first_posture']=t
        if u['actions']!=v['actions'] and r['first_action']<0:
            from_tag=r['first_tag']>=0 and r['first_tag']+x['lag']<=t
            from_gate=different_gates and (r['first_admission']>=0 or owner_split)
            need((from_tag or from_gate) and r['first_posture']>=0 and
                 u['tag']!=v['tag'] and int(u['micro'])>0,'action order')
            r.update(first_action=t,tag=u['tag'],ref_tag=v['tag'],actions=u['actions'],ref_actions=v['actions'],
                     source=u['source'],ref_source=v['source'],pre=u['pre'])
        if u['post']!=v['post']:
            need(r['first_action']>=0,'world split before action')
            r['first_split']=t+5
            break
    if r['first_split']<0:need(x['digest']==y['digest'] and x['result']==y['result'] and len(left)==len(right),'equal history')
    r['identical']=int(x['digest']==y['digest'])
    r['first_effect_delay']=(r['first_action']-r['first_tag'])/10 if r['first_action']>=0 and not different_gates else None
    return r

def paths_info(rows):
    a=[x for x in rows if x['first_effect_delay'] is not None]
    return dict(pairs=len(rows),**{k:sum(x[k] for x in rows) for k in ('shared_requests','different_tags','gain','loss','identical')},
        **{k:sum(x[k]>=0 for x in rows) for k in ('first_tag','first_admission','first_posture','first_action','first_split')},
        masked=sum(x['first_tag']>=0 and x['first_action']<0 for x in rows),
        mean_first_difference_to_action=mean(x['first_effect_delay'] for x in a) if a else None)

def paths(out,src,design,games,events,pairs):
    ledger=defaultdict(list)
    for e in events:ledger[e['label'],e['episode']].append(e)
    results=[]
    by_block=grouped(games,['block'])
    for (b,),tasks in sorted(grouped(design,['block']).items()):
        steps={}
        for t in tasks:
            for ep,rows in view(src/location(t)/'original').items():
                label=t['kind'] if t['kind']!='script' else ep.split('_')[-3]
                if t['stage']=='Q':label=t['job']
                need((label,ep) not in steps,'duplicate key')
                steps[label,ep]=rows
        for x,y in pairs:
            results+= [first_change(a,c,steps,ledger) for a,c in matched(by_block[b,],x,y)]
    table(out/'paths.csv',results)
    aggregate(out,'divergence',results,paths_info,{'':'profile label ref','_lag':'profile label ref lag'})

def choice_stats(rs):
    return dict(requests=len(rs),changed=sum(r['changed'] for r in rs),used=sum(r['executed'] for r in rs),
         used_changed=sum(r['executed'] and r['changed'] for r in rs),
         local=sum(r['invocations']==0 for r in rs),mean_margin=mean(r['margin'] for r in rs))

def reread(out,src,design,events):
    used={};scores={};reps=Counter();visible=Counter()
    labels_ledger={(e['label'],e['episode'],e['id']):e for e in events if e['method'] not in ('Rule','Push')}
    ranks=[]
    for t in design:
        if t['kind']=='script':continue
        k=t['job'] if t['stage']=='Q' else t['kind']
        for x in lines(src/location(t)/'rpc.jsonl')[2:]:
            q=x['query'];r=x['reply'];e=labels_ledger.pop((k,q['episode'],q['request_id']))
            h=signature(qfields(q))
            key=k,h
            if key in used:
                require_equal(used[key],r['tag'],'identical observation, different choice')
                reps[k]+=1
            used[key]=r['tag'];visible[k]+=1
            if e['invocations']==5:
                p=e['prompt_key']
                if p in scores:require_equal(scores[p],e['score_key'],'raw model consistency')
                scores[p]=e['score_key']
            if 'ranks' not in r:continue
            delta=sorted(r['ranks'])
            ranks.append(dict(**{c:e[c] for c in ('profile','label','lag','episode','id','source','tag','invocations','executed','admission')},
                         original=r['original'],changed=int(r['tag']!=r['original']),margin=delta[-1]-delta[-2],
                         vector=h,**dict(zip(POSTURES,r['ranks']))))
    need(not labels_ledger,'rank join')
    write(out/'consistency.json',dict(proposals=dict(visible),identical_inputs=dict(reps),
         five_vote_requests=sum(e['invocations']==5 for e in events),unique_prompts=len(scores),mismatch=0))
    table(out/'ranks.csv',ranks)
    aggregate(out,'revisions',ranks,choice_stats,{'':'profile label','_lag':'profile label lag',
         '_tag':'profile label original tag','_route':'profile label source'})

def n1b():
    pairs=[(k,'v9e') for k in ('Score','Fusion','State','Rule','Push','v3')]
    pairs+=[(k,y) for k in ('Score','Fusion') for y in ('State','Rule','Push','v3')]
    return pairs+[('Fusion','Score')]

def report(src,out,design,pairs,policy,primary=None,fields=FIELDS,deep=False):
    dest=out/'derived';g,ev,_,cpu,receipts=collect_data(src,design,deep,policy)
    export(dest,g,ev,cpu,receipts)
    adaptation(dest,g);variation(dest,g)
    reread(dest,src,design,ev)
    tests=primary or {}
    n=sum(len(fs)+('win' in fs) for fs in tests.values())
    contrast(dest,g,pairs,tests,fields,n*len(set(t['profile'] for t in g)))
    paths(dest,src,design,g,ev,pairs)
    return g,ev

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'N1b';src=a.source or dest;design=n1plan()
    g,ev=report(src,out,design,n1b(),Policy(),deep=bool(a.source));n1select(out/'derived',g,ev)
    if a.keep:
        need(a.source is not None,'new data')
        publish(src,out,dest,design)
    if a.source is None:equivalent(out/'derived',dest/'derived')
