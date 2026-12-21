"""B reader: match real calls to complete local substitutes and verified one-step branches."""
from evidence4 import *
from situations import CONTEXTS,STATE,FULL

def keyed(rs,*fields):
    k={tuple(r[f] for f in fields):r for r in rs}
    need(len(k)==len(rs),'duplicate '+','.join(fields))
    return k

def inspected():
    k='B1/derived/'
    v=dict(contexts=CONTEXTS,states=STATE,full=FULL,
        capacity=rows('B0/capacity'),identity=load(P/'B0/identity.json'),wire=rows('B0/wire'),
        main=rows(k+'main'),targeted=rows(k+'targeted'),differences=rows(k+'heterogeneity'),
        criteria=rows(k+'criteria'),nominated=load(P/k/'nomination.json'),
        exposure=rows(k+'exposure'),lagged=rows(k+'exposure_lag'),foes=rows(k+'exposure_opponent'),
        actors=rows(k+'exposure_seed'),cost=rows(k+'use'),kinds=groups('B1'))
    require_equal([len(v[f]) for f in ['main','targeted','differences','criteria','exposure','lagged','foes','actors','kinds']],
        [18,24,30,12,12,36,48,36,20],'B1 reader completeness')
    conditions=keyed(v['exposure'],'context','bonus')
    tests=keyed(v['targeted'],'label','unit')
    counts=keyed(v['kinds'],'label')
    for i,c in product(range(2),CONTEXTS):
        r=conditions[c,i]
        name=c+('Rule' if i else 'Only')
        g=counts[name,]
        need(r['unexposed']+r['entered']==r['pairs']==3456,'all contexts denominator')
        need(0<=r['dispatched_games']<=r['received_games']<=r['entered'] and r['dispatched_games']<=r['paid_dispatched'],'dispatch in context')
        need(r['entered']>=r['proposal_change']>=r['different_action']>=r['changed_world']>=r['gain']+r['loss'],'opportunity accounting')
        require_equal([g['wins'],g['tokens'],g['invocations']],[r['win'],r['paid_tokens'],5*r['paid']],'linked call and game')
        require_equal(r['win_delta'],r['win']-r['ref_win'],'paired wins')
        need(abs(r['itt']-tests[name,'scene']['delta'])<1e-9,'intent-to-treat difference')
        for f in ('lagged','foes','actors'):
            q=[x for x in v[f] if x['context']==c and x['bonus']==i]
            for field in ('entered','received_games','dispatched_games','paid','pairs','gain','loss','win_delta','changed_world','different_action','paid_tokens'):
                require_equal(sum(x[field] for x in q),r[field],'sum '+f+' '+field)
    return v

def branch_evidence(v):
    k='B2/derived/'
    v.update(support=rows(k+'support'),potential=rows(k+'results'),branches=rows(k+'changes'),branch_lags=rows(k+'changes_lag'),
           contrast7=rows('B7/tests'),b7points=rows('B7/points'),b7effects=rows('B7/contrasts'),
           physical=rows('B5/components',where=lambda r:r['scope']=='all'),
           before=rows('A1/derived/decisions'),transfer=rows('B6/held'))
    require_equal([len(v[f]) for f in ('support','potential','branches','contrast7')],[12,60,48,7],'B2 & B7')
    h=keyed(v['exposure'],'context','bonus')
    for r in v['support']:
        require_equal(r['entries'],h[r['context'],r['bonus']]['entered'],'same first call population')
        require_equal(r['entries'],sum(r[k] for k in ('matched','ended','preemption','precondition')),'first opportunity exclusions')
    return v

def words(v):
    k='B4/derived/'
    v.update(wordStats=load(P/k/'summary.json'),wordDecisions=rows(k+'tests'),interventions=rows(k+'responses'),
        byContext=rows(k+'responses_context'),byCell=rows(k+'responses_cell'))
    need(v['wordStats']['questions']==25*v['wordStats']['cases'] and len(v['wordDecisions'])==8,'text variants')
    return v

def alternatives(v):
    v.update(localApps=rows('local_routes/B3/application')+rows('local_routes/B8/application'),
             localDetails=rows('local_routes/B3/routes')+rows('local_routes/B8/routes'))
    require_equal(len(v['localApps']),42,'all local B3 and B8 decisions')
    for r in v['exposure']:
        k=r['context']+('Rule' if r['bonus'] else 'Only')
        for how in ('Mean','Proxy'):
            used=next(z for z in v['localDetails'] if z['label']==how+k and z['source']==how)
            require_equal(used['games'],r['entered'],'same number entering before first replacement')
    v.update(reuse=rows('B8reuse/volume'),vsProxy=rows('B3joint/tests'),vsBook=rows('B8joint/tests'),
        comparisons=rows('B9/comparisons'),best=rows('B9/best'),uncertainty=load(P/'B9/settings.json'))
    need(len(v['comparisons'])==60 and len(v['best'])==42 and v['uncertainty']['games']==214272,'full B9 coverage')
    h=keyed(v['comparisons'],'label','ref')
    for r in v['targeted']+v['main']+v['vsProxy']+v['vsBook']:
        if r.get('metric','win')!='win' or r.get('unit','scene')!='scene':continue
        k,b=r['label'],r['ref']
        if (k,b) in h:need(abs(r['delta']-h[k,b]['delta'])<1e-8,'matched score effect')
    for r in v['best']:
        z=[t for t in v['comparisons'] if t['label']==r['label'] and r['class_id'] in ('all',t['kind'])]
        require_equal([min(i[k] for i in z) for k in ('net','lo','hi')],[r[k] for k in ('net','lo','hi')],'best substitute')
    return v

def data():
    v=words(alternatives(branch_evidence(inspected())))
    stages=['B1','B3','B8']
    v.update(panels=dict(B1=panel('B1 / B3 / B8 · 同条件 62 种方法',stages,F0,S0,
          note='同一个开局含 36 个条件。此处可自由筛选，结果不可代替预先指定的联合比较。')),clock=clock_rows(stages))
    return v
