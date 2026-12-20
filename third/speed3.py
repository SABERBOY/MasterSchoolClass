"""Q. Retain the full schedule and distinguish generation work from observed service delay."""
from lab3 import *
from joint import joint_design,CHAIN
from online_audit import pct
from economy import relative
DEST=D/'Q_time'
def integer(row):
    out=dict(row)
    for f in ('scene','lag','seed','tokens','ticks','invocations','result'):out[f]=int(out[f])
    out['rpc_ms']=float(row['rpc_ms'])
    return out

def sample(out,src,dev=False):
    batches=list(records(src,'batches'))
    plan=joint_design()
    if dev:plan=plan[:24]
    require_equal([(r['block'],r['job']) for r in batches],[(r['block'],r['job']) for r in plan],'sequence')
    series=grouped(list(records(src,'events')),['block','job'])
    timings=[]
    for t,b in zip(plan,batches):
        data=series.pop((t['block'],t['job']))
        ms=[float(r['ms']) for r in data if int(r['invocations'])==5]
        require_equal((len(data),len(ms)*5,sum(int(r['tokens']) for r in data)),
             tuple(int(b[k]) for k in ('issued','invocations','tokens')),'full request totals')
        need(abs(sum(float(r['ms']) for r in data)-float(b['ms']))<1e-4,'observable timing')
        timings.append(dict(order=len(timings)+1,block=t['block'],method=t['job'],utc_start=b['start'],utc_end=b['end'],
               issued=len(data),queries=len(ms),local=len(data)-len(ms),median=pct(ms,.5),p95=pct(ms,.95),
               peak=max(ms,default=None),over500=sum(x>500 for x in ms),tokens=int(b['tokens']),total_ms=b['ms']))
    need(not series,'no unmatched requests')
    table(out/'batches.csv',timings)
    ledger=[integer(r) for r in records(src,'games')]
    scopes={'first4':range(1021600,1021604)}
    if not dev:scopes.update(next28=range(1021604,1021632),all32=range(1021600,1021632))
    totals=[];comp=[]
    for scope,scenes in scopes.items():
        for m in MAPS:
            start,end=CHAIN[0],CHAIN[-1]
            scope_rows=[r for r in ledger if r['scene'] in scenes and r['profile']==m and r['label'] in [start,end]]
            cells=[]
            for k in [start,end]:
                sub=[r for r in scope_rows if r['label']==k]
                keys={(r['scene'],r['seed'],r['opponent'],r['lag']) for r in sub}
                require_equal(len(sub),len(scenes)*36,'balanced')
                require_equal(len(sub),len(keys),'unique pairs')
                total=lambda f:sum(r[f] for r in sub)
                minutes=total('ticks')/600
                cells.append(dict(scope=scope,profile=m,method=k,games=len(sub),wins=sum(r['result']==1 for r in sub),
                       minutes=minutes,tokens=total('tokens'),generations=total('invocations'),ms=total('rpc_ms'),
                       tokens_min=total('tokens')/minutes,full_min=total('invocations')/5/minutes,rpc_min=total('rpc_ms')/minutes))
            measured,=list(relative(scope_rows,start))
            a,b=cells
            comp.append(dict(scope=scope,profile=m,win_delta=(b['wins']-a['wins'])/a['games'],
                 full_min_saving=1-b['full_min']/a['full_min'],**measured))
            totals+=cells
    table(out/'compare.csv',comp);table(out/'volumes.csv',totals)
    if not dev:
        for r in comp:
            if r['scope']!='all32':continue
            ref,=[x for x in records(src,'savings') if x['profile']==r['profile'] and x['label']==r['label']]
            for f in ['tokens_min_saving','rpc_min_saving','invocations_saving']:
                need(abs(r[f]-float(ref[f]))<1e-9,'global ratio')
    print('checked Q',len(timings),'batches',len(ledger),'games',len(comp),'comparisons',flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--preview',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    if a.preview:need(not a.keep,'no partial deposit')
    sample(out,a.preview or D/'Q/derived',bool(a.preview))
    if a.keep:savearchive(out,DEST)
    if not a.preview:equivalent(out,DEST)
