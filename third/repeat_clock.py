"""PW1r. Repeat the final ten PW1 blocks, preserving the actual first-run measurements."""
from liveclock import *

def design():
    p=protocol('PW1',selector('PW1'))
    require_equal(load(D/'PW1/schedule.json'),p,'first measurement')
    tasks=p[56:]
    need(len(tasks)==40 and tasks[0]['order']==57 and tasks[-1]['order']==96,'repetition cohort')
    return tasks

def collect(out):
    tasks=design()
    if not out.exists():fresh(out);write(out/'schedule.json',tasks)
    require_equal(load(out/'schedule.json'),tasks,'repetition order')
    policy=clock_backend('PW1')
    for i,t in enumerate(tasks,1):
        path=out/location(t)
        if not (path/'done.json').exists():
            print('START',i,len(tasks),location(t),now(),flush=True)
            operate(path,t,policy)
        else:require_equal(load(path/'replay/identical.json'),compare(path/'original',path/'replay',FILES),'resume')
        print('CLOSED',i,len(tasks),location(t),now(),flush=True)
    print('COMPLETE',len(tasks)*4,now(),flush=True)

# Each interval was specified after inspecting the original failure but before collecting the repeat.
INTERVALS={'early':(1,56),'late':(57,94),'resume':(95,96),'paired':(57,96),'unbroken':(57,92)}

def analyze(src,phase,memo,deep=False):
    require_equal(load(src/'schedule.json'),design() if phase=='PW1r' else protocol('PW1',selector('PW1')),'source')
    batches=[];allparts=defaultdict(lambda:[[] for _ in range(5)])
    policy=clock_backend('PW1')
    for t in load(src/'schedule.json'):
        i=t['order']
        records0,parts=wall_block(src,t,policy,memo/f'{phase}-{i}.csv',deep)
        batches.extend(records0)
        for scope,(lo,hi) in INTERVALS.items():
            if phase=='PW1r' and scope not in ('paired','unbroken'):continue
            if not lo<=i<=hi:continue
            for mode,rows in parts.items():addparts(allparts[scope,t['kind'],mode],rows)
    timings=[dict(phase=phase,scope=k,kind=name,mode=m,**measured(v)) for (k,name,m),v in sorted(allparts.items())]
    return batches,timings,allparts

def matching(a,b,out):
    details=[]
    for arm in modes(selector('PW1')):
        index=lambda v:{r['episode']:r for r in v}
        x=index(a['paired',arm,'original'][0]);y=index(b['paired',arm,'original'][0])
        need(len(x)==len(y)==40 and x.keys()==y.keys(),'closed pairs')
        s={r['episode'] for r in a['unbroken',arm,'original'][0]}
        need(s=={r['episode'] for r in b['unbroken',arm,'original'][0]} and len(s)==36,'sensitivity subset')
        for ep in sorted(x):
            t,r=x[ep],y[ep]
            for f in ['scene','seed','opponent','kind']:require_equal(t[f],r[f],f)
            details.append(dict(episode=ep,kind=arm,scene=t['scene'],seed=t['seed'],opponent=t['opponent'],unbroken=int(ep in s),
                before=t['result'],after=r['result'],gain=int(t['win']<r['win']),loss=int(t['win']>r['win']),
                same=int(t['digest']==r['digest']),rpc_before=t['rpc_ms'],rpc_after=r['rpc_ms'],paid_before=t['invocations'],
                paid_after=r['invocations'],tokens_before=t['tokens'],tokens_after=r['tokens']))
    def tally(z):
        return dict(n=len(z),old_wins=sum(r['before']==1 for r in z),wins=sum(r['after']==1 for r in z),
                   **{k:sum(r[k] for r in z) for k in ('gain','loss','same')})
    table(out/'matches.csv',details)
    table(out/'pairs.csv',[dict(scope=name,**v) for name in ('paired','unbroken') for v in
        summarize([r for r in details if name=='paired' or r['unbroken']],['kind'],tally)])

def report(out,base,keep):
    src=base or D/'PW1r'
    d=out/'derived';d.mkdir()
    _,older,a=analyze(D/'PW1','PW1',out)
    batches,newer,b=analyze(src,'PW1r',out,bool(base))
    table(d/'batches.csv',batches);table(d/'timing.csv',older+newer)
    matching(a,b,d)
    for j,title in ((0,'games'),(1,'events'),(3,'decisions')):
        table(d/(title+'.csv'),[row for (scope,_,_),v in b.items() if scope=='paired' for row in v[j]])
    sample=[r for r in newer if r['scope']=='paired' and r['mode']=='original']
    stats=dict(integrity=True,games=sum(x['matches'] for x in sample),
      replay_games=sum(x['matches'] for x in newer if x['scope']=='paired' and x['mode']=='replay'),
      requests=sum(x['issued'] for x in sample),calls=sum(x['invocations'] for x in sample),tokens=sum(x['tokens'] for x in sample),
      warm_requests=120,warm_calls=sum(x['warm_calls'] for x in batches),
      warm_tokens=sum(x['common_tokens']+x['extra_tokens'] for x in batches),
      p99_pass={x['kind']:bool(x['under']) for x in sample})
    need(stats['games']==stats['replay_games']==160,'scope')
    write(d/'receipt.json',stats)
    print('Repeated',stats,flush=True)
    if keep:
        need(base and not (D/'PW1r').exists(),'first deposit')
        save_clocks(src,D/'PW1r',design(),d)
    if not base:equivalent(d,D/'PW1r/derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','report'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='collect':collect(a.out.resolve())
    else:report(fresh(a.out),a.source,a.keep)
