"""Annotated C series browser. Use the source map summaries and frozen matched tests directly."""
from evidence4 import *
from geometry4 import maps,TRAIN_MAPS,EVAL_MAPS,HELD
from field_design import FIELD_METHODS,FIELD_CONTRASTS,SHARDS
from atlas import BLOCKS
from geo_policy import ZERO,ASK,OPTIONS
from c_joint import PRIMARY
from field_stats import SLICES

def unique(v,*keys):
    entries={tuple(r[k] for k in keys):r for r in v}
    require_equal(len(v),len(entries),'unique rows '+str(keys))
    return entries

def source():
    training=dict(eligibility=rows('C1/derived/eligibility'),support=rows('C1/derived/support'),
        counts=load(P/'C1/derived/coverage.json'),mix=rows('atlas_fit/mix'),fields=load(P/'atlas_fit/configuration.json'),
        initial=groups('C0'),arm=groups('C2'),selection=load(P/'C2/derived/selection.json'))
    g=training
    require_equal([len(g[k]) for k in ('eligibility','support','mix','initial','arm')],[10]*4+[60],'source width')
    require_equal(g['fields']['only_source'],list(TRAIN_MAPS),'no evaluation maps in fit')
    require_equal(g['counts']['usable'],sum(r['usable'] for r in g['support']),'usable training data')
    require_equal(g['fields']['n'],g['counts']['usable'],'fit size')
    assert_source=unique(g['arm'],'profile','label')
    chosen=g['selection']
    require_equal([v['method'] for v in chosen['criteria']],list(OPTIONS),'four fixed options')
    for v in chosen['criteria']:
        z=v['method']+'S'
        gaps={m:assert_source[m,z]['wins']-assert_source[m,S0]['wins'] for m in TRAIN_MAPS}
        require_equal(gaps,v['net'],'net wins')
        require_equal(min(gaps.values())*100>=-2*1152 and not v['invalid'],v['eligible'],'source eligibility')
    g.update(foldPlan=load(P/'C1x/design.json'),foldMeans=rows('C1x/macro'),foldMaps=rows('C1x/by_map'),
             pilot=rows('C0_meter/derived/counters'),supportGap=rows('source_support/joint'))
    require_equal(len(g['supportGap']),45,'support categories')
    require_equal([len(g[k]) for k in ('foldMeans','foldMaps','pilot')],[12,60,10],'diagnostic grid')
    require_equal(g['foldPlan']['usable'],g['counts']['usable'],'same training cases')
    return g

def held():
    v=dict(tests=rows('C3/tests'),details=rows('C3/layouts'),pairs=rows('C3/pairs'),
        change=rows('C3/shifts'),levels=rows('C3/levels'),effects=rows('C3/guard'),
        decision=load(P/'C3/decision.json'),check=load(P/'C3/checks.json'),
        routes=rows('C3local/derived/routing')+rows('C3real/derived/routing'),
        groups=groups('C3local')+groups('C3real'))
    by=unique(v['groups'],'profile','label')
    routes=unique(v['routes'],'profile','label')
    check=unique(v['levels'],'scope','label')
    paired=unique(v['pairs'],'profile','label','ref')
    need(v['check']['games']==101376 and len(by)==len(routes)==88,'seven map schedules')
    for (m,k),r in by.items():
        require_equal((r['games'],r['issued'],r['tokens']),(1152,routes[m,k]['requests'],routes[m,k]['tokens']),'calls and labels')
        need(abs(r['wins']/r['games']-check[m,k]['win'])<1e-9,'per map levels')
    require_equal([(d['label'],d['ref']) for d in v['tests']],PRIMARY,'confirmatory list')
    for k in (*ZERO,*ASK):
        macro=sum(sum(check[m,k]['win'] for m in b)/len(b) for b in BLOCKS)/3
        need(abs(macro-check['macro',k]['win'])<1e-9,'positions not number of variants')
    for d in v['tests']:
        k,b=d['label'],d['ref']
        need(abs(check['macro',k]['win']-check['macro',b]['win']-d['delta'])<1e-9,'primary delta')
    for x in v['effects']:
        m,k,b=x['profile'],x['label'],x['ref']
        y=paired[m,k,b]
        require_equal([y[f] for f in ('gain','loss','same')],[x[f] for f in ('gain','loss','same')],'intervention linkage')
        require_equal(x['triggers'],routes[m,k]['protected'],'real interventions')
        need(x['games']>=x['exposed']>=x['different_proposal']>=x['different_action']>=x['gain']+x['loss'],'effect ordering')
    for d in v['decision'].values():
        require_equal(d['passed'],d['source_eligible'] and d['positive'] and d['within_tolerance'] and not d['invalid'],'independent acceptance check')
    return v

def expanded():
    q=dict(layers=FIELD_METHODS,contrasts=FIELD_CONTRASTS,settings=load(P/'C5/settings.json'),slices=SLICES,
      groups=rows('C5/methods'),bands=rows('C5/bootstrap'),stability=rows('C5/stability'))
    need(q['settings']['games']==691200 and q['settings']['held']==663552,'stress size')
    g=unique(q['groups'],'profile','label')
    bands=unique(q['bands'],'label','ref','metric','setting','part')
    require_equal((len(g),len(bands),len(q['stability'])),(800,1440,240),'coverage')
    columns='label ref axis level profile n wins other gain loss net identical score'.split()
    grid=rows('C5/grid')
    require_equal(len(grid),13200,'group grid')
    for r in grid:
        require_equal(r['wins']-r['other'],r['gain']-r['loss'],'paired grid')
        if r['axis']=='all':
            a,b=g[r['profile'],r['label']],g[r['profile'],r['ref']]
            require_equal((a['wins'],b['wins'],a['games']),(r['wins'],r['other'],r['n']),'group wins')
    q.update(fields=columns,cells=[[r[c] for c in columns] for r in grid])
    for k,b in FIELD_CONTRASTS:
        raw=[r for r in grid if r['axis']=='all' and r['label']==k and r['ref']==b and int(r['geometry'])>0]
        require_equal(len(raw),96,'no anchor in held mean')
        value=sum(r['net'] for r in raw)/864/96
        need(abs(bands[k,b,'win','all','held']['delta']-value)<1e-9,'held equal weighting')
        for t in SLICES:
            delta=[bands[k,b,'win',t,j]['delta'] for j in ('held','anchor','shift')]
            need(abs(delta[0]-delta[1]-delta[2])<1e-8,'reference position')
    return q

def intervention():
    src='C6x/derived/'
    modes=['normal','refill','fixed','both']
    c=['profile','seed','origin','pairs','interaction']+[a+b for a in modes for b in ('','_hold','_push','_ok','_ends')]
    v=dict(modes=modes,counts=load(P/src/'summary.json'),scores=rows('independent/C6x/scores'),stock=rows(src+'stock'),
           fields=c)
    cells=rows(src+'cells',' '.join(c))
    v['cells']=[[r[k] for k in c] for r in cells]
    require_equal((len(cells),sum(r['pairs'] for r in cells)*8,len(v['stock'])),(654,516096,4),'charge intervention')
    for a in modes:
        for r in cells:
            need(abs(r[a+'_hold']-r[a+'_push']-r[a])<1e-9 and (r[a]>=.20)==bool(r[a+'_ok']),'posture differential')
        require_equal(sum(r[a+'_ok'] for r in cells),v['counts'][a+'_passed'],'passing cells')
    return v

def baselines():
    v=dict(summary=load(P/'C6/derived/summary.json'),arms=rows('C6/derived/groups'),support=rows('C6/derived/support'),
        gaps=rows('C6joint/gaps'),held=rows('C6joint/held'))
    cols='profile seed origin z reference states eligible all_complete effect complete_effect threshold passed'.split()
    tests=rows('C6/derived/checks')
    require_equal((len(tests),sum(t['passed'] for t in tests)),(3270,v['summary']['passed']),'low-level checks')
    v.update(fields=cols,cells=[[r[c] for c in cols] for r in tests])
    require_equal([len(v[k]) for k in ('arms','support','gaps','held')],[327,109,2664,96],'native comparisons')
    require_equal(sum(r['games'] for r in v['arms']),75264,'native independent games')
    require_equal(sum(r['attempts'] for r in v['support']),322560,'posture checks')
    for r in v['gaps']:
        need(abs(r['delta']-r['fraction']+r['native'])<1e-9,'reference delta')
    return v

def visible():
    from c_visible import FAMILY
    from common_maps import SIMPLE,INTERACTION
    j='C7joint/'
    v=dict(tests=rows(j+'tests'),decisions=load(P/j/'decision.json'),counts=load(P/j/'checks.json'),
        pairs=rows(j+'pairs'),levels=rows(j+'levels'),paths=rows(j+'divergence'),
        totals=rows(j+'divergence_all'),routes=rows('C7/derived/routing'))
    require_equal([(r['label'],r['ref']) for r in v['tests']],FAMILY,'C7 direct and interaction')
    q=unique(v['pairs'],'label','ref','profile')
    need(len(q)==42 and len(v['paths'])==14 and v['counts']['new_games']==16128,'C7 complement')
    for r in v['paths']:
        y=q[r['label'],r['ref'],r['profile']]
        require_equal((r['games'],r['gain'],r['loss']),(1152,y['gain'],y['loss']),'visible sampling')
        need(r['shared']>=r['paid']>=r['changed_scores']>=r['changed_tag'] and
            r['games']>=r['first_question']>=r['first_scores']>=r['first_tag']>=r['first_action']>=r['split']>=r['gain']+r['loss'],'first changes')
    t='C8/derived/'
    v.update(summary=load(P/t/'summary.json'),support=load(P/t/'support.json'),tests8=rows(t+'tests'),
         text=rows(t+'responses'),features=rows(t+'responses_maps'),textContext=rows(t+'responses_both'),
         tests9=rows('C9/tests'),common=rows('C9/maps'),local=rows('C9/maps_context'),
         c9=load(P/'C9/summary.json'),aggregate=rows('C9/held'),behavior=rows('C9/held_context'))
    a,b=v['summary'],v['c9']
    require_equal([b[k] for k in ('all_choices','usable','held','scenes')],[a[k] for k in ('cases','usable','held_cases','included')],'C8 and C9 share observations')
    require_equal(a['questions'],a['cases']*20,'four versions of five probes')
    need(v['support']['empty']+a['cases']==1344 and len(v['tests8'])==12 and len(v['tests9'])==8,'same exclusions')
    require_equal([(r['label'],r['ref']) for r in v['tests9']],[*SIMPLE,INTERACTION],'C9 registered comparisons')
    require_equal(sum(x['inputs']+x['outputs'] for x in v['text']),a['prompts']+a['outputs'],'all observed usage')
    for r in v['common']:
        need(r['cases']>=r['diff']>=max(r['moved'],r['gain']+r['loss']),'branch mechanism')
        terms=[x for x in v['local'] if all(x[k]==r[k] for k in ('label','ref','profile'))]
        for k in ('cases','guard','diff','moved','win','refwin','gain','loss'):
            require_equal(sum(t[k] for t in terms),r[k],'complete support in each map')
    return v

def data():
    out=maps()
    out.update(source=source(),target=held(),field=expanded(),native=baselines(),visible=visible(),charge=intervention())
    require_equal(out['field']['settings']['chosen'],out['source']['selection']['chosen'],'frozen rule')
    a=['C3local','C3real']
    out.update(panels=dict(
        C3=panel('C3 · 三种新布局与三个旧条件',a,'GuardF',F0,HELD[0],'每种策略和地图有 32 个相同开局。保留固守 F 只在留出条件运行。'),
        C7=panel('C7 · 向模型补充地图信息',[*a,'C7'],'MapF',F0,HELD[0],'两种读图策略与 C3 使用相同开局。七项主要比较另列，筛选结果仅作描述。'),
        C5=panel('C5 · 额外布局和资源组合',list(SHARDS),'GuardS',S0,out['stress'][1][0],'每种配置有 24 个相同开局，仅包含可本地运行的方法。'),
        C2=panel('C2 · 源图选型',['C2'],'StrongS',S0,TRAIN_MAPS[0],'只用五个源条件锁定规则，不在留出图修改。'),
        C1=panel('C1 · 两种收集器',['C1'],*out['source']['counts']['policy_routes'],TRAIN_MAPS[0],'两组收集的可干预时刻用于训练。')),
        clock=clock_rows(['C0','C1','C2',*a,'C7',*SHARDS]))
    return out
