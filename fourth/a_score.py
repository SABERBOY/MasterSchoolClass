"""A4. Match the representation size before using the stronger deployment comparator."""
from base4 import *
from potential import anchors,archive_runs
from local_history import expanded
from fit import dataset,fit_model,features,raw_fit
from batch3 import read_batch
from economy import Budget
Z=D/'Z';DEST=P/'A4'
PAIR='ScorePair'
METHODS=('v9e',PAIR,S0,S1,F0,F1,'Rule')
PATH=[(PAIR,'v9e'),(S0,PAIR),(S1,S0),(S1,'v9e'),(F0,S0),(F1,S1)]

def prepare(out):
    x=dataset('fit');a=features(None,x.probe,'Score')
    m=fit_model('Score','ridge01',a,x.y,x.w)
    require_equal((len(m['linear']),m['method'],m['prior']),(66,'ridge01',0.),'matched basis')
    z=np.sort(x.probe,axis=1);cuts=np.quantile(z[:,-1]-z[:,-2],[.25,.50,.75])
    write(out/'pair.json',m)
    write(out/'settings.json',dict(issues=len(x.i),games=len(set(x.gid)),columns=66,cuts=cuts.tolist(),
                  estimator=normhash(out/'pair.json'),training=normhash(D/'N0/derived/potential.csv')))
    return m,cuts

def collect(out,live):
    p=Budget();todos=[];ev=[]
    for t in load(Z/'schedule.json'):
        if t['kind']!=F0:continue
        a=Z/location(t)
        _,e,*_=read_batch(a,t,False,p)
        todos.extend(anchors(a,dict(t,stage='A4',split=F0),e));ev.extend(e)
    need(len(ev)==13907 and len({e['episode'] for e in ev})==2304,'Z-F0')
    print('verified real observations',len(ev),'six-way inputs',len(todos),flush=True)
    rows=expanded(out,DEST,1023000,64,todos,live)
    d=out/'derived';table(d/'potential.csv',rows)
    meta=dict(requests=len(ev),received=sum(e['receive']>=0 for e in ev),eligibility=dict(Counter(e['eligibility'] for e in ev)),
            points=len(rows),usable=sum(x['usable'] for x in rows),games=len({x['episode'] for x in rows if x['usable']}),
            branches=6*len(rows),repeated=6*len(rows),earlier_generations=sum(e['invocations'] for e in ev),new_generations=0)
    write(d/'support.json',meta);print('A4 matched interventions',meta,flush=True)
    return rows

def run(out,live,keep):
    out.joinpath('derived').mkdir()
    model,cuts=prepare(out/'derived')
    rows=collect(out,live)
    if keep:
        need(live,'fresh branches')
        archive(out/'derived',DEST/'derived')
        for s in SEEDS:archive_runs(out/f'forks/s{s}',DEST/f'forks/s{s}')
    elif (DEST/'derived').is_dir():equivalent(out/'derived',DEST/'derived')
    print('COMPLETE',now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.live,a.keep)
