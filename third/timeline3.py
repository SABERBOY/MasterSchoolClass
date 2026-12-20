"""Read back the experimental sequence. Count shared P2 controls only once and match every aggregate."""
from lab3 import D,ArgumentParser,records,fresh,need,require_equal,savearchive,equivalent,table
from datetime import datetime,timezone

def utc(s):
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    need(t.tzinfo is not None,'clock must have a zone')
    return t.astimezone(timezone.utc)

def create(out):
    base=D/'overview'
    totals=list(records(base,'cohorts'))
    runs=[];periods=[]
    for cohort in totals:
        stage=cohort['stage'];control=cohort['kind']=='controlled'
        batches=list(records(D/stage/'derived','batches'))
        if stage=='P2s':batches=[b for b in batches if b['kind']=='Route58']
        if not control:batches=[b for b in batches if b['mode']=='original']
        for k,field in [('games','games' if control else 'matches'),('generations','invocations'),('requests','issued'),('tokens','tokens')]:
            require_equal(sum(int(b[field]) for b in batches),int(cohort[k]),stage+' '+k)
        item=[]
        for b in batches:
            start,end=(utc(b[f]) for f in (('start','end') if control else ('utc_start','utc_end')))
            need(start<end,stage+' time')
            r=dict(stage=stage,block=b['block'] if control else b['order'],job=b['job'] if control else b['kind'],
                   begin=start.isoformat(timespec='microseconds'),end=end.isoformat(timespec='microseconds'),
                   games=b['games' if control else 'matches'],requests=b['issued'],generations=b['invocations'],tokens=b['tokens'])
            item.append(r)
        runs.extend(item)
        periods.append(dict(stage=stage,batches=len(item),begin=min(r['begin'] for r in item),end=max(r['end'] for r in item),
                            **{k:cohort[k] for k in ('kind','games','model_games','requests','generations','tokens')}))
    runs.sort(key=lambda x:x['begin'])
    need(len({(x['stage'],x['block'],x['job']) for x in runs})==len(runs),'unique batch')
    table(out/'periods.csv',sorted(periods,key=lambda x:x['begin']))
    table(out/'sequence.csv',runs)
    print('matched',len(periods),'cohorts,',len(runs),'batches',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'timeline'
    create(out)
    if a.keep:
        need(not dest.exists(),'publish once')
        savearchive(out,dest)
    equivalent(out,dest)
