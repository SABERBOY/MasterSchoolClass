"""A5a/b. Follow fixed and borrowed requests through the identical scheduling and safety path."""
from donors import *
from a_report import validation
from batch3 import read_batch
from choice import adaptation,variation,export,reread,first_change,view,paths_info
from reduce3 import collect_data,publish
from effects import get_pairs
from a_run import schedule

SOURCES=['A1',OFF,ON]
PAIRS=[p for k,v in BORROW.items() for p in [(k,v),(k,PUSH)]]+[(PAIR,RAW),(S0,PAIR),(S1,RAW),(S1,RULE)]
ALL=P/'A5'

def account(out,policy,g,ev):
    prescribed={z['episode']:z for z in records(PRESET,'assignments')}
    seqs=grouped(ev,['label','episode'])
    ledger=[]
    for row in g:
        k=row['label'];ep=row['episode']
        rr=seqs.pop((k,ep));need(len(rr)==row['issued'],'all requests')
        if k not in BORROW.values():continue
        planned=policy.models[k]['book'][ep]
        donor=prescribed[ep]
        require_equal((int(donor['seed']),int(donor['lag']),int(donor['n'])),(row['seed'],row['lag'],len(planned)),'source')
        req=[TAGS.index(r['tag']) for r in rr]
        need(req==(planned+[planned[-1]]*len(req))[:len(req)],'consume donor in order')
        ledger.append(dict(label=k,episode=ep,donor=donor['donor'],planned=len(planned),issued=len(rr),
                   used=min(len(rr),len(planned)),discarded=max(0,len(planned)-len(rr)),
                   extended=max(0,len(rr)-len(planned)),**{tag:req.count(i) for i,tag in enumerate(TAGS)}))
    require_equal(len(ledger),len(g)*4//10,'scripts')
    need(not seqs,'no missing donor assignments')
    table(out/'pairs.csv',ledger)
    def counts(v):
        return dict(games=len(v),clipped=sum(r['discarded']>0 for r in v),padded=sum(r['extended']>0 for r in v),
                    **{f:sum(r[f] for r in v) for f in ['planned','issued','used','discarded','extended',*TAGS]})
    aggregate(out,'scripts',ledger,counts,{'':'label'})

def audit(stage,out,src,first,keep):
    origin=(src or P/stage).resolve();plan=design(stage);p=Comparison();dest=out/'derived'
    require_equal(load(origin/'schedule.json'),plan,'fixed')
    if first:
        need(not keep,'first block not published')
        plan=[t for t in plan if t['block']==plan[0]['block']]
        groups=[read_batch(origin/location(t),t,True,p) for t in plan]
        g=[x for r in groups for x in r[0]];ev=[x for r in groups for x in r[1]]
        cpu=[x for r in groups for x in r[3]];receipts=[r[4] for r in groups]
    else:g,ev,_,cpu,receipts=collect_data(origin,plan,bool(src),p)
    export(dest,g,ev,cpu,receipts)
    if stage==OFF:account(dest,p,g,ev)
    else:reread(dest,origin,plan,ev)
    if first:
        need(all(r['E2']==r['continued_bad']==0 for r in g),'safety')
        print('FIRST CONTROL BLOCK',stage,len(g),len(ev),sum(e['invocations'] for e in ev),flush=True)
        return
    adaptation(dest,g);variation(dest,g)
    validation(origin,dest,plan,g,ev,ARMS[stage],64,ARMS[ON])
    write(dest/'settings.json',dict(stage=stage,config=normhash(PRESET/'receipt.json'),
                        methods={k:p.properties(k) for k in ARMS[stage]},plan=normhash(origin/'schedule.json')))
    if keep:
        need(src is not None,'live only')
        publish(origin,out,P/stage,plan)
    else:equivalent(dest,P/stage/'derived')
    print('COMPLETE',stage,now(),flush=True)

def combine(out,keep):
    registry={'A1':schedule(),OFF:design(OFF),ON:design(ON)}
    terms=[];tickets=defaultdict(list);games=[];reports=[];votes={};sources=[];directions=[]
    def convert(row,ints='',floats=''):
        return {**row,**{k:int(row[k]) for k in ints.split()},**{k:float(row[k]) for k in floats.split()}}
    for k in SOURCES:
        a=P/k/'derived'
        require_equal(load(P/k/'schedule.json'),registry[k],'commensurable')
        terms.extend(convert(x,'scene seed lag win ticks result','advantage hp control') for x in records(a,'terminal'))
        games.extend(convert(x,'scene seed lag result ticks') for x in records(a,'games'))
        for r in records(a,'events'):
            e=convert(r,'id snap receive invocations')
            tickets[e['label'],e['episode']].append(e)
            if e['invocations']==5:
                key=e['prompt_key']
                if key in votes:require_equal(votes[key],e['score_key'],'cross-host score audit')
                votes[key]=e['score_key']
        summary=list(records(a,'groups'));reports+=summary
        sources.append(dict(stage=k,groups=normhash(a/'groups.csv'),events=normhash(a/'events.csv'),
                            terminals=normhash(a/'terminal.csv')))
    require_equal(len(terms),16*2304,'full support')
    require_equal(len(tickets),len(terms),'all have requests')
    check_layout(terms,64)
    table(out/'groups.csv',reports)
    idx=grouped(games,['block'])
    for (b,),v in sorted(idx.items()):
        steps={}
        for stage,designs in registry.items():
            for t in designs:
                if t['block']!=b:continue
                for ep,rows in view(P/stage/location(t)/'original').items():steps[t['kind'],ep]=rows
        need(len(v)==len(steps)==16*48,'complete matched blocks')
        for x,y in PAIRS:
            directions.extend(first_change(a,c,steps,tickets) for a,c in matched(v,x,y))
    require_equal(len(directions),len(PAIRS)*2304,'matched')
    table(out/'paths.csv',directions)
    aggregate(out,'divergence',directions,paths_info,{'':'label ref','_lag':'label ref lag'})
    tests=[]
    a=list(get_pairs(terms,PAIRS,('win','advantage'),tests=tests,primary={p:('win',) for p in PAIRS}))
    effects=list(contrasts(terms,PAIRS))
    family=[x for x in tests if x['test']=='Wilcoxon']
    require_equal(len(family),12,'registered contrasts')
    for x,y in zip(a,effects):
        for k in ('label','ref','gain','loss','wins','ref_wins'):require_equal(x[k],y[k],'match '+k)
        for k in ('win','advantage'):need(abs(x[k+'_delta']-y[k+'_delta'])<1e-9,'paired effect')
    table(out/'tests.csv',holm(family))
    table(out/'breakdown.csv',effects)
    table(out/'strata.csv',[dict(by=key,level=val,**r) for key in ('seed','opponent','lag')
            for (val,),v in sorted(grouped(terms,[key]).items()) for r in contrasts(v,PAIRS)])
    write(out/'link.json',dict(sources=sources,all_games=len(terms),new_games=12*2304,distinct_prompts=len(votes)))
    release(out,ALL,keep)
    print('COMPLETE combined',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=[OFF,ON,'all']);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--first',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    if a.stage=='all':combine(out,a.keep)
    else:audit(a.stage,out,a.source,a.first,a.keep)
