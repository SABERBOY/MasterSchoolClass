"""Arithmetic behind the reader's high-level counts. Separate assignments, playbacks and branches."""
from evidence4 import *
from geometry4 import maps

def read_counts(path,preview=False):
    groups=rows(path/'accounting')
    subsets=rows(path/'subsets')
    keys='games batches issued delivered accepted executed E1 E2 continued_bad steps ge_05 tokens invocations replay_games branches archived_games archived_branches opportunities requests_with_model'.split()
    abc={r['scope']:r for r in subsets if r['scope'] in 'ABC'}
    totals={k:sum(r[k] for r in abc.values()) for k in keys}
    for k in keys:
        if k!='requests_with_model':require_equal(totals[k],sum(r[k] for r in groups),'grand total of '+k)
    if not preview:
        all_sums=load(P/'census/summary.json')
        require_equal({k:all_sums[k] for k in keys},totals,'all summary columns')
        totals=all_sums
    require_equal(totals['replay_games'],totals['games'],'two runs')
    require_equal(totals['games'],totals['archived_games'],'deposited support')
    require_equal(totals['opportunities']*6,totals['branches'],'six branches')
    return dict(ledger=groups,totals=totals,portions=abc)

def core():
    r=rows('A1/derived/decisions',where=lambda r:r['metric']=='win')
    a=rows('A11/contrasts',where=lambda r:r['scope']=='all' and r['axis'] in ('all','seed'))
    require_equal(len(r),5,'four simple differences and interaction')
    need(len(a)==4 and a[0]['gain']-a[0]['loss']==357,'pooled replicates')
    z=maps()
    return dict(factor=r,arms=groups('A1'),pooled=a,scene=z['maps'][z['held'][0]],radius=z['radius'])

def data():
    v=dict(**read_counts(P/'census'),**core())
    v.update(btest=rows('B1/derived/targeted',where=lambda r:r['unit']=='scene'),
        bmain=rows('B1/derived/main',where=lambda r:r['unit']=='scene' and r['metric']=='win'),
        nominate=load(P/'B1/derived/nomination.json'),alternatives=rows('B9/best',where=lambda r:r['class_id']=='all'),
        decision=load(P/'C3/decision.json'),transfer=rows('C3/tests'),stress=rows('C5/bootstrap',
            where=lambda r:r['ref'] and r['part']=='held' and r['metric']=='win' and r['setting']=='all'))
    require_equal([len(v[k]) for k in ('btest','bmain','alternatives','transfer','stress')],[12,6,14,10,12],'overview tests')
    v.update(substitutes=rows('B3joint/tests'),visible=rows('C7joint/tests'),reading=load(P/'C7joint/decision.json'),
             combined=rows('C9/tests'),questions=load(P/'consistency/proof.json'))
    require_equal([len(v[k]) for k in ('substitutes','visible','combined')],[28,7,8],'overview evidence')
    require_equal({r['label'] for r in v['substitutes'] if r['evidence']=='positive'},{'CoverRule','FusionRule'},'wins over matched means')
    need(all(r['ref'].startswith('Mean') for r in v['substitutes'] if r['evidence']=='positive'),'correct rival')
    return v
