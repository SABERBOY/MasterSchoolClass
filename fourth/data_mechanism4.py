"""Mechanism chapter. No hand transcription of any plotted series."""
from evidence4 import *

def historical():
    anchor=rows('A0/derived/historical',where=lambda x:x['by']=='all')
    measured=rows('A4measures/comparison')
    mix=rows('A4order/contrasts')
    need(all(abs(r['value_delta']-r['mix_delta']-r['timing_delta'])<1e-10 for r in mix),'value decomposition')
    out=dict(anchor=anchor,lease=rows('A0/derived/lease',where=lambda x:x['scope']=='all'),flips=rows('A0/derived/flips'),
        old=rows('A4measures/actual'),scored=measured,mix=mix,
        a2=rows('A2/derived/tests'),a3=rows('A3b/derived/tests'),a3groups=groups('A3b'),
        prior=groups('A2'),fixed=groups('A5a'),scripts=rows('A5a/derived/scripts'),
        fire=rows('physics/A5a/means',where=lambda x:x['phase']=='full'),
        panels=dict(A2=panel('A2 · 加分时机',['A2'],'FirstBonus',S0),
             A3b=panel('A3b · 训练来源',['A3b'],'LocalMixRule',S1),
             A5a=panel('A5a · 持续提议与借序列',['A5a'],'OnlyPush','OnlyHold')))
    need(len(out['a2'])==20 and len(out['a3'])==11 and len(measured)==21 and len(out['lease'])==1,'historical tables')
    return out

def repeated(withFits=True):
    z=historical()
    z['panels']['A6']=panel('A6 / A7 · 时机与来源复验',['A6','A7'],'LocalMixRule',S1)
    z.update(replication=groups('A6'),local=groups('A7'),a6=rows('A6/derived/tests'),a7=rows('A7joint/tests'),
        bands=rows('A7joint/bands'),timeline=rows('A6detail/components',where=lambda x:x['scope']=='all'),
        switches=rows('A7joint/divergence'),sixSteps=rows('A6/derived/divergence'))
    if withFits:
        z.update(sensitivity=rows('A10/derived/sensitivity',where=lambda x:x['scope']!='scene'),
            hostFits=rows('A10/derived/fixed'),freshFits=rows('A10/derived/cells','draw role scope level n net delta',
                 where=lambda x:x['scope']!='scene' and x['role'].startswith('generator')))
        require_equal((len(z['freshFits']),len(z['hostFits'])),(50*11,42),'all refits')
    return z

def main_tables(withFits=True):
    z=repeated(withFits)
    z['panels']=dict(A1=panel('A1 · 状态与融合',['A1'],S1,F0),**z['panels'])
    z.update(new=groups('A1'),factor=rows('A1/derived/decisions'),a1pairs=rows('A1/derived/pairs'),
        pathways=rows('A1/derived/divergence'),sim=rows('A9/derived/methods'),info=rows('A9/derived/limits'),
        reveals=rows('A9/derived/observable_gaps'),ambiguity=load(P/'A9/derived/settings.json'),
        openingPairs=rows('A9/derived/reversals'),actions=list(TAGS))
    names=(*TAGS,'Rule')
    idx={};starts={}
    for r in records(P/'A9/derived','potential'):
        require_equal(int(r['usable']),1,'full A9 support')
        vals={k:atom(r[k]) for k in OBS}
        require_equal(vals,starts.setdefault(r['scene'],vals),'same eight visible fields')
        idx[r['episode']]=[int(r['seed']),r['opponent'],int(r['lag']),
             *[[round(float(r[k+'_'+a]),7) for a in names] for k in ['win','u','short','final']]]
    require_equal((len(idx),len(starts)),(2304,64),'complete opening inputs')
    for r in z['openingPairs']:
        a,b=idx[r['first']],idx[r['second']]
        require_equal(sum(x!=y for x,y in zip(a[:3],b[:3])),1,'one changed condition')
        i,j=TAGS.index(r['a']),TAGS.index(r['b'])
        require_equal((a[3][i],a[3][j],b[3][i],b[3][j]),(1,0,0,1),'reversal in matched conditions')
    z.update(openingGrid=idx,openingStarts=starts)
    if withFits:
        z.update(pooled=rows('A11/contrasts'),actualPoints=rows('A11/points'),stability=load(P/'A11/stability.json'),
                 spread=rows('A11/histogram'))
    z.update(clock=clock_rows(['A1','A2','A3a','A3b','A5a','A6','A7']+(['A10'] if withFits else [])))
    return z

def data():
    z=main_tables()
    z.update(clock=clock_rows(['A1','A2','A3a','A3b','A5a','A5b','A6','A7','A10']))
    del z['panels']['A5a']
    extra=z['panels'].pop('A6')
    z['panels']=dict(**z['panels'],
        A5=panel('A5 · 姿态与校准',['A1','A5a','A5b'],S1,'v9e',note='包含 A1 原组。同一组不重复累计。'),A6=extra)
    z.update(correlated=rows('A5/tests'),a5=rows('A5/breakdown'),probes=groups('A5b'),
        physical=rows('A8/components',where=lambda x:x['scope']=='all'),wins=rows('A8/wins'),
        donorDivergence=rows('A5/divergence'))
    require_equal([len(z[k]) for k in ('factor','a6','a7','correlated')],[9,4,10,12],'decision counts')
    return z
