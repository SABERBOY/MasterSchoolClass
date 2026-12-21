"""B1. Treatment at each visible context, honest intention-to-treat and exposure denominators."""
from b_build import *
from choice import paths,reread,adaptation,variation,FIELDS
from wire4 import read_batch
from reduce3 import export,publish,contrast
from effects import get_pairs,paired_block,clusters,diff
from itertools import combinations
from a_report import validation

TARGET=P/'B1'
DIRECT=[(FULL[i],x[i]) for i in (0,1) for x in (STATE,LEX,NOISE)]
TRIALS=[(targeted(c,i),STATE[i]) for i in (0,1) for c in CONTEXTS]
PAIRS=DIRECT+TRIALS
def exposure_rate(block):
    # Ratio within exposed pairs, including all clusters on every draw.
    counts=[];num=[]
    for _,v in sorted(grouped(block,['scene']).items()):
        counts.append(sum(r['entered'] for r in v))
        num.append(sum(r['win_delta'] for r in v))
    a,b=np.array(num),np.array(counts)
    need(np.all(abs(a)<=b),'exposure support')
    j=np.random.default_rng(CLUSTER_SEED).integers(0,len(a),(10000,len(a)))
    v=b[j].sum(1)>0
    if not b.sum():return dict(exposed_delta=None,lo=None,hi=None,missing_draws=len(j))
    lo,hi=np.quantile(a[j][v].sum(1)/b[j][v].sum(1),[.025,.975])
    return dict(exposed_delta=a.sum()/b.sum(),lo=lo,hi=hi,missing_draws=int((~v).sum()))
def opportunity(src,tasks,g,ev):
    config=arms()
    for t in tasks:
        k=t['kind']
        for x in lines(src/location(t)/'rpc.jsonl')[2:]:
            q=x['query'];r=x['reply'];o=tuple(qfields(q).values());c=context(o)
            e=ev[k,q['episode']][q['request_id']-1]
            need(e['id']==q['request_id'] and e['snap']==q['snapshot_tick'],'input join')
            e.update(context=c,original=r['original'],**dict(zip(OBS,o)))
            require_equal(r['source'],access(config[k],c),'real conditional decision')
            require_equal(e['invocations'],5 if r['source']=='Fusion' else 0,'actual probes')

def events_for(g,ev):
    part=defaultdict(list)
    for e in ev:part[e['label'],e['episode']].append(e)
    for row in g:
        events=part[row['label'],row['episode']]
        need(len(events)==row['issued'] and [x['id'] for x in events]==list(range(1,1+len(events))),'all requests')
    return part

def exposures(g,stats):
    cfg=arms()
    for k,ref in TRIALS:
        c=cfg[k]['trigger'];i=int(ref==S1)
        for x,y in matched(g,k,ref):
            ep=x['episode']
            require_equal(ep,y['episode'],'corresponding episodes')
            a,b=[stats[u,ep] for u in (k,ref)]
            eligible=[e for e in a if e['context']==c]
            before=[e for e in b if e['context']==c]
            need(bool(eligible)==bool(before),'shared first opportunity')
            common=before[0]['id'] if before else len(b)
            require_equal(common,eligible[0]['id'] if eligible else len(a),'trigger index')
            for j in range(common):
                for col in ('snap','hash','context','snap_rule','receive','delivery_rule',*OBS):
                    require_equal(a[j][col],b[j][col],'same first opportunity: '+col)
                if j==common-1 and eligible:continue
                for col in ('tag','admission','resolution','activation'):
                    require_equal(a[j][col],b[j][col],'same earlier delivery: '+col)
            if not eligible:need(x['digest']==y['digest'] and x['tokens']==0,'untreated control')
            need(sum(e['invocations'] for e in a)==5*len(eligible),'paid only when activated')
            paid_ids={e['id'] for e in eligible}
            differences=[p['id'] for p,q in zip(a,b) if p['tag']!=q['tag']]
            if differences:need(differences[0] in paid_ids,'no unrelated early changes')
            changed=bool(differences)
            if not changed:need(x['digest']==y['digest'] and len(a)==len(b),'no trajectory change')
            e=eligible[0] if eligible else None
            yield dict(**{h:x[h] for h in ['block','episode','label','seed','scene','opponent','profile','lag']},
                ref=ref,context=c,bonus=i,entered=int(bool(e)),paid=len(eligible),paid_tokens=x['tokens'],
                paid_received=sum(v['receive']>=0 for v in eligible),paid_dispatched=sum(v['executed'] for v in eligible),
                paid_rejected=sum(v['resolution']=='rejected' for v in eligible),first_id=e['id'] if e else -1,
                first_snap=e['snap'] if e else -1,first_hash=e['hash'] if e else '',first_tag=e['tag'] if e else '',
                reference_tag=before[0]['tag'] if e else '',first_different=int(bool(e and e['tag']!=before[0]['tag'])),
                first_received=e['receive'] if e else -1,first_admission=e['admission'] if e else '',
                first_activation=e['activation'] if e else -1,proposal_change=int(changed),
                changed_world=int(x['digest']!=y['digest']),win=int(x['result']==1),ref_win=int(y['result']==1),
                win_delta=int(x['result']==1)-int(y['result']==1),advantage_delta=x['advantage']-y['advantage'])

def decision_table(dest,prefix,rows):
    result=[]
    for t in holm(rows):
        flag='insufficient'
        if t['unit']=='game':flag='supplementary'
        elif t['holm']<.05:
            if t['lo']>0:flag='positive'
            elif t['hi']<0:flag='negative'
        result.append(dict(**t,evidence=flag))
    table(dest/(prefix+'.csv'),result)
    return result

def analyzed(dest,g,full=True):
    decisions=[]
    for family,pairs,variables in [('main',DIRECT,('win','advantage')),('targeted',TRIALS,('win',))]:
        tests=[]
        for k,b in pairs:
            v=matched(g,k,b);u=[int(a['result']==1)-int(z['result']==1) for a,z in v]
            p,q=u.count(1),u.count(-1)
            tests.append(dict(label=k,ref=b,metric='win',unit='game',test='McNemar',
              scenes=len({x['scene'] for x,y in v}),nonzero=p+q,delta=(p-q)/len(u),lo='',hi='',p=exact_binary(p,q)))
            for f in variables:
                tests.append(dict(label=k,ref=b,metric=f,unit='scene',test='Wilcoxon',**estimate(diff(clusters(v,f)))))
                need(abs(tests[-1]['delta']-(sum(u)/len(u) if f=='win' else mean(x['advantage']-y['advantage'] for x,y in v)))<1e-8,
                     'equal cells')
        require_equal(len(tests),18 if family=='main' else 24,'adjustment plan')
        decisions+=decision_table(dest,family,tests)
    h=[]
    for i in (0,1):
        for a,b in combinations(CONTEXTS,2):
            k,m=targeted(a,i),targeted(b,i)
            d=diff(clusters(matched(g,k,m),'win'))
            u,v=[diff(clusters(matched(g,n,STATE[i]),'win')) for n in [k,m]]
            need(np.max(abs(d-(u-v)))<1e-9,'contrast of paired effects')
            h.append(dict(label=k,ref=m,metric='win',unit='scene',test='Wilcoxon',**estimate(d)))
    require_equal(len(h),30,'between settings')
    decision_table(dest,'heterogeneity',h)
    rows=[]
    for t in decisions:
        if t['unit']!='scene' or t['metric']!='win' or (t['label'],t['ref']) not in TRIALS:continue
        k=t['label'];ref=t['ref']
        v=[x for x in g if x['label']==k]
        need(all(x['continued_bad']==x['E2']==0 for x in v),'execution')
        p=matched(g,k,ref)
        weakest=min(mean(int(x['result']==1)-int(y['result']==1) for x,y in p if x['lag']==lag) for lag in LAGS if any(x['lag']==lag for x in v))
        flag=t['evidence']=='positive' and weakest>=-.03-1e-12
        rows.append(dict(label=k,ref=ref,evidence=t['evidence'],net=sum(int(x['result']==1)-int(y['result']==1) for x,y in p),
              worst_lag=weakest,tokens=sum(x['tokens'] for x in v),eligible=int(flag)))
    table(dest/'criteria.csv',rows)
    if full:
        write(dest/'nomination.json',{ref:next((r['label'] for r in sorted(rows,key=lambda x:(-x['net'],x['tokens']))
            if r['ref']==ref and r['eligible']),None) for ref in STATE})

def counts(rs):
    return dict(pairs=len(rs),unexposed=sum(1-x['entered'] for x in rs),
        received_games=sum(x['paid_received']>0 for x in rs),
        dispatched_games=sum(x['paid_dispatched']>0 for x in rs),
        **{f:sum(x[f] for x in rs) for f in ('entered','paid','paid_received','paid_dispatched','paid_rejected',
               'paid_tokens','first_different','proposal_change','changed_world','win','ref_win','win_delta')},
        different_action=sum(x['first_action']>=0 for x in rs),
        gain=sum(x['win_delta']==1 for x in rs),loss=sum(x['win_delta']==-1 for x in rs),
        itt=mean(x['win_delta'] for x in rs),**exposure_rate(rs))
def route_counts(rs):
    paid=[e for e in rs if e['invocations']]
    return dict(issued=len(rs),paid=len(paid),generated=sum(e['invocations'] for e in rs),
               tokens=sum(e['tokens'] for e in rs),used=sum(e['executed'] for e in rs),
               calls_used=sum(e['executed'] for e in paid),not_received=sum(e['receive']<0 for e in rs),
               differs_from_vote=sum(e['tag']!=e['original'] for e in paid),
               differs_from_rule=sum(e['tag']!=e['snap_rule'] for e in rs))

def run(out,source,check,keep):
    origin=(source or TARGET).resolve()
    design=plan();p=ContextPolicy();dest=out/'derived'
    require_equal(load(origin/'schedule.json'),design,'fixed schedule')
    if check:design=design[:20]
    g=[];ev=[];batches=[];cpu=[]
    for t in design:
        a,b,_,c,d=read_batch(origin/location(t),t,source is not None,p)
        g.extend(a);ev.extend(b);cpu.extend(c);batches.append(d)
    need(len(g)==(960 if check else 69120) and len(ev)==sum(x['issued'] for x in g),'B1 size')
    stats=events_for(g,ev)
    opportunity(origin,design,g,stats)
    X=list(exposures(g,stats));del stats
    export(dest,g,ev,cpu,batches)
    aggregate(dest,'use',ev,route_counts,{'':'label context','_lag':'label context lag'})
    reread(dest,origin,design,ev)
    paths(dest,origin,design,g,ev,PAIRS)
    idx={(r['episode'],r['label']):r for r in records(dest,'paths') if (r['label'],r['ref']) in TRIALS}
    for x in X:
        y=idx.pop((x['episode'],x['label']))
        need((int(y['first_tag'])>=0)==bool(x['proposal_change']),'changed proposals')
        need((int(y['first_split'])>=0)==bool(x['changed_world']),'world change')
        if x['first_different']:require_equal(int(y['first_tag']),x['first_snap'],'first intervention')
        x.update(first_action=int(y['first_action']),first_split=int(y['first_split']),
                 first_change=int(y['first_tag']),new_action=y['tag'],ref_action=y['ref_tag'])
    need(not idx,'joined exposures')
    table(dest/'opportunities.csv',X)
    aggregate(dest,'exposure',X,counts,{'':'bonus context','_lag':'bonus context lag',
                     '_opponent':'bonus context opponent','_seed':'bonus context seed'})
    if check:
        print('FIRST BLOCK',len(g),len(ev),len(X),'exposure rows',flush=True)
        return
    adaptation(dest,g);variation(dest,g)
    contrast(dest,g,PAIRS,{},FIELDS,0)
    ends=[r for t in design for r in endrows(origin,t)]
    require_equal(check_layout(ends),N_SCENES,'layout coverage')
    old={r['layout'] for stage in ['A0','A1','A2','A3a','A3b'] for r in records(P/stage/'derived','terminals' if stage=='A0' else 'terminal')}
    need(old.isdisjoint(z['layout'] for z in ends),'no prior layouts')
    idx={(r['episode'],r['label']):r for r in ends}
    for x in g:
        r=idx.pop((x['episode'],x['label']))
        require_equal((x['digest'],x['result'],x['ticks']),(r['digest'],r['result'],r['ticks']),'terminal')
        need(x['E2']==x['continued_bad']==0 and x['arm']=='Shield' and x['profile']==MAIN,'fixed gate')
    need(not idx,'all endpoints')
    table(dest/'terminal.csv',ends)
    table(dest/'breakdown.csv',contrasts(ends,PAIRS))
    analyzed(dest,g)
    write(dest/'config.json',dict(schedule=normhash(origin/'schedule.json'),service=p.receipt['binary'],
                source=normhash(RSET/'receipt.json'),methods={k:p.properties(k) for k in arms()}))
    if keep:
        need(source,'fresh replays required');publish(origin,out,TARGET,design)
    elif (TARGET/'derived').is_dir():equivalent(dest,TARGET/'derived')
    print('COMPLETE',now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--first',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.source,a.first,a.keep)
