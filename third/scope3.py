"""Cross-check the deposit without pooling reading copies, interventions or new measurements."""
from lab3 import D,ArgumentParser,table,load,records,lines,fresh,need,require_equal,equivalent,savearchive
from timeline3 import utc
from overview import WALL

def summed(a,k):
    return sum(int(x[k]) for x in a)

def scope(out):
    cats=list(records(D/'overview','categories'))
    cohorts=list(records(D/'overview','cohorts'))
    periods=list(records(D/'timeline','periods'))
    sequence=list(records(D/'timeline','sequence'))
    need(len(periods)==len(cohorts)==19 and len(sequence)==2060,'primary study coverage')
    require_equal(sum(int(p['batches']) for p in periods),len(sequence),'batch coverage')
    cases=[]
    def add(name,kind,matches,copies,requests,calls,tokens,warm_calls,warm_tokens,unresolved=0):
        cases.append(dict(component=name,units=kind,games=matches,replays=copies,transactions=requests,
                          confirmed_generations=calls,confirmed_tokens=tokens,warm_generations=warm_calls,
                          warm_tokens=warm_tokens,unconfirmed=unresolved))
    for c in cats:
        series=[p for p in periods if c['kind']==p['kind']]
        for key in ('games','requests','generations','tokens'):require_equal(summed(series,key),int(c[key]),key)
        add(c['kind'],'game',*[int(c[k]) for k in 'games replays requests generations tokens warm_calls warm_tokens'.split()])
    late=load(D/'R3/derived/summary.json')
    add('R3','game',*[late[k] for k in 'games replay_games requests calls tokens warm_calls warm_tokens'.split()])
    for phase in ['H1','H2']:
        g=load(D/phase/'derived/receipt.json');w=g['warm']
        for a in (g,w):
            for k in ('calls','tokens'):require_equal(a['known_'+k]+a['cancelled_'+k],a['backend_'+k],phase+' backend')
        add(phase,'game' if phase=='H2' else 'fixed',g.get('games'),g.get('replays'),g['requests'],g['backend_calls'],
            g['backend_tokens'],w['backend_calls'],w['backend_tokens'])
    h=load(D/'H3/derived/summary.json')
    main,w=h['measurements'],h['warm']
    for rec in (main,w):require_equal(rec['known']+rec['hidden'],rec['backend'],'settled tokens')
    add('H3','fixed',None,None,main['queries'],main['calls'],main['backend'],w['calls'],w['backend'])
    grouped,warm=[list(records(D/'R2/derived',key)) for key in ('groups','warm')]
    add('R2','fixed',None,None,summed(grouped,'n'),summed(grouped,'generations'),summed(grouped,'tokens'),
        summed(warm,'generations'),summed(warm,'tokens'))
    g=load(D/'FG/derived/receipt.json')
    need(g['model_calls']==0,'no inference')
    add('FG','fixture',g['games'],g['replays'],g['requests'],0,0,0,0)
    g=load(D/'FG_live/derived/receipt.json')
    add('FG_live','lower_bound',None,None,g['inputs'],g['confirmed'],g['known_tokens'],None,None,g['unobserved'])
    p=load(D/'PW1_interrupted/derived/receipt.json')
    add('PW1_interrupted','excluded',None,None,p['issued'],p['confirmed_generations'],p['confirmed_tokens'],
        p['warm_generations'],p['warm_tokens'],p['generation_unknown'])
    p=load(D/'Q_interrupted/derived/receipt.json')
    need(p['unfinished'] and p['body']['requests']==p['body']['equal'],'same answers')
    b,w=p['body'],p['warm']
    add('Q_interrupted','excluded',None,None,b['requests'],b['calls'],b['tokens'],w['calls'],w['tokens'])
    table(out/'boundaries.csv',cases)
    interventions=list(records(D/'overview','interventions'))
    supplemental=list(records(D/'HRh/derived','coverage'))
    need(len(supplemental)==1 and int(supplemental[0]['matched'])*6==int(supplemental[0]['branches']),'six branches')
    require_equal((summed(interventions,'branches'),summed(supplemental,'branches')),(529566,27228),'isolated interventions')
    # Check actual intervals. Cohort start/end spans include long unscheduled gaps, in particular on PW1.
    copies=lines(D/'archive_play/checks.jsonl')
    require_equal(summed(copies,'games'),summed([x for x in cohorts if x['kind']=='controlled'],'replays'),'second playback')
    groups=[]
    windows=[(utc(r['begin']),utc(r['end'])) for r in copies]
    for phase in WALL+['R3','H2']:
        ticks=[(utc(b['utc_start']),utc(b['utc_end'])) for b in records(D/phase/'derived','batches') if b['mode']=='original']
        if phase in WALL:
            require_equal(ticks,[(utc(b['begin']),utc(b['end'])) for b in sequence if b['stage']==phase],'time sequence')
        need(ticks and all(x<y for x,y in ticks),'observed times')
        overlaps=[max(0,(min(d,b)-max(a,c)).total_seconds()) for a,b in ticks for c,d in windows if a<d and b>c]
        groups.append(dict(phase=phase,measured_batches=len(ticks),review_batches=len(windows),
                           overlapping_pairs=len(overlaps),overlap_seconds=sum(overlaps)))
    table(out/'overlap.csv',groups)
    print('boundaries',len(cases),'components',len(groups),'wall clock checks',sum(x['overlapping_pairs'] for x in groups),'overlaps')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'scope'
    scope(out)
    if a.keep:
        need(not dest.exists(),'publish once')
        savearchive(out,dest)
    equivalent(out,dest)
