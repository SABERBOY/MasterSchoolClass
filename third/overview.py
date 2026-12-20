"""Count delivered cohorts once. Separate game measurements from replays, interventions and warm-ups."""
from lab3 import *
MAIN_RUNS="M1b M2 N0 N1b N2 NX N3 P1b P1c P2 P2s PX Q Z".split()
WALL="PW0 PW1 PW1r PW2 PW2r".split()

def ledger(out,subset=False):
    totals=[];seen=set();known={}
    for name in MAIN_RUNS+WALL:
        if subset and name in ['Q','Z','PW1','PW1r','PW2','PW2r']:continue
        d=D/name/'derived';clock=name in WALL
        m=load(d/('receipt.json' if clock else 'unique.json' if name=='P2s' else 'summary.json'))
        games=list(records(d,'games'))
        if clock:games=[r for r in games if r['mode']=='original']
        if name=='P2s':
            counts=Counter()
            for r in games:
                if r['label']=='Route58':continue
                ref=known[r['label'],r['episode']]
                for field in ('ticks','digest','result','tokens','invocations','issued','executed'):
                    require_equal(r[field],ref[field],'shared control '+field)
                counts[r['label']]+=1
            require_equal(counts,Counter(Fusion=2304,Route65=2304),'de-duplicate P2s')
            games=[r for r in games if r['label']=='Route58']
        if name=='P2':known={(r['label'],r['episode']):r for r in games}
        n=len(games)
        require_equal(n,len({(r['label'],r['episode']) for r in games}),'unique games')
        charts={int(r['scene']) for r in games}
        if name in ('PW1r','PW2r','P2s'):need(charts<=seen,'repeated cohort')
        else:need(not charts.intersection(seen),'overlapping initial conditions')
        seen.update(charts)
        def s(f):return sum(int(x[f]) for x in games)
        require_equal((n,s('invocations'),s('tokens'),s('issued')),
              (m['games'],m['calls' if clock else 'invocations'],m['tokens'],m['requests' if clock else 'issued']),'usage '+name)
        if name!='P2s':require_equal(n,m['replay_games'],'review size')
        totals.append(dict(stage=name,kind='repeat' if name in ('PW1r','PW2r') else 'wall' if clock else 'controlled',
            start=min(charts),stop=max(charts),scenes=len(charts),games=n,replays=n,
            model_games=sum(int(x['invocations'])>0 for x in games),
            requests=s('issued'),generations=s('invocations'),tokens=s('tokens'),executed=s('executed'),ticks=s('ticks'),
            invalid=s('E2'),continued_bad=s('continued_bad'),warm_requests=m['warm_requests'],
            warm_calls=m['warm_calls' if clock else 'warm_invocations'],warm_tokens=m['warm_tokens']))
    def tally(z):
        return {k:sum(r[k] for r in z) for k in list(totals[0])[5:]}
    combined=summarize(totals,['kind'],tally)
    table(out/'cohorts.csv',totals);table(out/'categories.csv',combined)
    native=[]
    for name in ('N2','P2'):
        refs=list(records(D/name/'native/derived','references'))
        require_equal({r['method']:int(r['games']) for r in refs},{'B1':256,'B2':768,'B3':768},'instant references')
        native.extend(dict(stage=name,**r) for r in refs)
    table(out/'instant.csv',native)
    # An intervention may have many alternative branches but there is only one source state.
    arms={'M0':load(D/'M0/derived/summary.json')['branches'],'M0b':load(D/'M0b/derived/summary.json')['forks'],
       'M2':2*load(D/'M2b/derived/summary.json')['cases'],'M2b':load(D/'M2b/derived/summary.json')['forks'],
       'N0':load(D/'N0/derived/coverage.json')['branches']}
    for name in ['N2h','NXh','P2h']:arms[name]=sum(int(r['branches']) for r in records(D/name/'derived','coverage'))
    table(out/'interventions.csv',[dict(stage=k,branches=v) for k,v in arms.items()])
    scripts={k:load(D/k/'derived/summary.json')['games'] for k in ['M1a','M1c']}
    summary=dict(controlled=next(x for x in combined if x['kind']=='controlled'),
        wall_and_remeasurements=tally([r for r in totals if r['kind']!='controlled']),instant=sum(int(z['games']) for z in native),
        interventions=sum(arms.values()),script_fixtures=scripts,unique_scene_numbers=len(seen))
    print('cohorts',len(totals),summary,flush=True)
    write(out/'summary.json',summary)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    p.add_argument('--partial',action='store_true',help='author preview before remaining runs')
    a=p.parse_args();target=fresh(a.out);ledger(target,a.partial)
    if a.keep:
        need(not a.partial,'whole archive only');savearchive(target,D/'overview')
    if not a.partial:equivalent(target,D/'overview')
