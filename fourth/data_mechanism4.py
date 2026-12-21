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

def data():
    z=repeated()
    del z['panels']['A5a']
    extra=z['panels'].pop('A6')
    z['panels']=dict(A1=panel('A1 · 状态与融合',['A1'],S1,F0),**z['panels'],
        A5=panel('A5 · 姿态与校准',['A1','A5a','A5b'],S1,'v9e',note='包含 A1 原组。同一组不重复累计。'),A6=extra)
    z.update(new=groups('A1'),factor=rows('A1/derived/decisions'),a1pairs=rows('A1/derived/pairs'),
        correlated=rows('A5/tests'),a5=rows('A5/breakdown'),probes=groups('A5b'),
        physical=rows('A8/components',where=lambda x:x['scope']=='all'),wins=rows('A8/wins'),
        sim=rows('A9/derived/methods'),info=rows('A9/derived/limits'),reveals=rows('A9/derived/observable_gaps'),
        ambiguity=load(P/'A9/derived/settings.json'))
    require_equal([len(z[k]) for k in ('factor','a6','a7','correlated')],[9,4,10,12],'decision counts')
    return z
