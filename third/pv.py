"""P2 independent controlled measurement and PX transfer / exact shortcut."""
from economy import *
from budget import SPECIAL
from meter import probe_answers

def entrant():
    d=load(D/'P1b/derived/decision.json')
    require_equal(d['dev'],normhash(PL/'frozen.json'),'same student')
    need(d['admissible'] and d['selected']==d['eligible'][0] and d['selected'] in ELIGIBLE,'register a follow-up before validation')
    return d['selected']

def panel2(stage,k):
    if stage=='P2':
        methods=['Fusion',k,'Student',('One' if k!='One' else 'StateLikeFusion'),'State','v9e','script']
        plan=matrix('P2',2090000,64,methods)
        need(sum(map(size_k,plan))==18432 and len(plan)==336,'primary size')
        labels=[*methods[:-1],'Rule','Push']
        pairs=[(k,b) for b in labels if b!=k]+[('Fusion',b) for b in labels[2:]]
    else:
        require_equal(stage,'PX','cross map')
        plan=matrix('PX',1021200,16,['Shelter',SPECIAL,'Fusion',k],('base',MAIN,THIN))
        need(sum(map(size_k,plan))==6912 and len(plan)==48,'cross map size')
        pairs=[(k,'Fusion'),(SPECIAL,'Shelter'),(SPECIAL,'Fusion'),('Shelter','Fusion'),(k,SPECIAL)]
    return plan,pairs

def cfg2():return specification(2090000,64,[MAIN])
def collect2(stage,out):
    plan,_=panel2(stage,entrant())
    collect(out,plan,Budget(),dispatch)
    if stage=='P2':
        n=out/'native'
        if not n.exists():run_refs(n,cfg2())
        else:require_equal(load(n/'cohort.json'),cfg2(),'native resume')
    print('PANEL FINISHED',stage,now(),flush=True)

def assess2(out,src,plan,g,ev,k,deep):
    base=reference_results(out/'native',src/'native',cfg2(),deep)
    d=out/'derived';vs_native(d,g,base)
    active=[k,'State','Student']+(['One'] if k!='One' else [])
    ps=shared_inputs(src,plan,ev,active,d)
    scores=evaluate_economy(d,g,ev,ps,active,False)
    cmp=next(r for r in records(d,'pairs') if r['label']==k and r['ref']=='Fusion')
    s=next(r for r in records(d,'savings') if r['label']==k)
    decision=dict(label=k,reference='Fusion',screen=scores[0]['passed'],lower_win=float(cmp['win_lo']),
              lower_tokens_min_saving=float(s['tokens_min_lo']),lower_rpc_min_saving=float(s['rpc_min_lo']))
    decision['passed']=bool(decision['screen'] and decision['lower_win']>-.02 and
         min(decision['lower_tokens_min_saving'],decision['lower_rpc_min_saving'])>=.30)
    need(len(list(records(d,'tests')))==4,'four tests')
    write(d/'decision.json',decision);print('P2 acceptance',decision,flush=True)

def equal_hold(src,plan,out):
    pairs=[]
    for (b,),task in sorted(grouped(plan,['block']).items()):
        paths={t['kind']:src/location(t) for t in task}
        old,new=paths['Shelter'],paths[SPECIAL]
        # No estimator names are part of these Unity ledgers. All four files must match.
        checks=compare(old/'original',new/'original',FILES)
        a=lines(old/'rpc.jsonl')[2:];c=lines(new/'rpc.jsonl')[2:]
        need(len(a)==len(c),'one-to-one request stream')
        for x,y in zip(a,c):
            q=x['query'];r=x['reply'];s=y['reply']
            require_equal(q,y['query'],'same observations and metadata')
            require_equal(r['tag'],s['tag'],'same answer')
            skipped=r['source']=='ShelterHold'
            if skipped:
                need(s['source']=='HoldRule' and not y['wire'] and cost(y)[2]==0,'no generation')
            else:
                require_equal(x['wire'],y['wire'],'same question')
                require_equal((probe_answers(r),r['ranks']),(probe_answers(s),s['ranks']),'same scores')
            aa,ab,an,ams=cost(x);ca,cb,cn,cms=cost(y)
            pairs.append(dict(episode=q['episode'],profile=q['episode'].split('_')[3],id=q['request_id'],tag=r['tag'],skip=int(skipped),
               before_calls=an,after_calls=cn,before_tokens=aa+ab,after_tokens=ca+cb,before_ms=ams,after_ms=cms))
        write(out/('ledger_match_'+b+'.json'),checks)
    table(out/'paired_rpc.csv',pairs)
    def agg(rs):
        return dict(episodes=len(set(r['episode'] for r in rs)),requests=len(rs),skipped=sum(r['skip'] for r in rs),
             **{f:sum(r[f] for r in rs) for f in ('before_calls','after_calls','before_tokens','after_tokens','before_ms','after_ms')})
    rows=summarize(pairs,['profile'],agg)
    need(len(rows)==3 and all(r['episodes']==576 for r in rows),'shortcut samples')
    table(out/'equivalence.csv',rows)
    print('all gameplay and issue traces identical',len(pairs),flush=True)

def assessx(out,src,plan,g,ev,k):
    d=out/'derived'
    shared_inputs(src,plan,ev,[k],d);spent(d,ev)
    equal_hold(src,plan,d)
    stats=[]
    for (profile,),v in sorted(grouped(g,['profile']).items()):
        for ref,labels in [('Fusion',[k]),('Shelter',[SPECIAL])]:
            for row in relative([r for r in v if r['label'] in [ref,*labels]],ref):stats.append(dict(profile=profile,**row))
    table(d/'savings.csv',stats)

def results2(stage,out,base,keep):
    k=entrant();tasks,pairs=panel2(stage,k);src=base or D/stage;policy=Budget()
    tests={(k,'Fusion'):['win','tokens_min','rpc_min']} if stage=='P2' else {}
    g,ev=report(src,out,tasks,pairs,policy,primary=tests,fields=ECON,deep=bool(base))
    if stage=='P2':assess2(out,src,tasks,g,ev,k,bool(base))
    else:assessx(out,src,tasks,g,ev,k)
    if keep:
        need(base is not None,'raw data')
        publish(src,out,D/stage,tasks)
        if stage=='P2':archive_bench(src/'native',D/stage/'native',out/'native')
    if not base:equivalent(out/'derived',src/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','report']);p.add_argument('stage',choices=['P2','PX'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='collect':collect2(a.stage,a.out.resolve())
    else:results2(a.stage,fresh(a.out),a.source,a.keep)
