"""PW2r. Reuse exactly the registered PW2 schedule; compare only common-history proposals."""
from liveclock import *
from economy import relative
from delivery3 import summarize_events,classify_delay
from choice import view
from copy import deepcopy
ORIG=D/'PW2';RERUN=D/'PW2r'
TYPES=['Fusion','Route58','Route65','State']

def trace(folder):
    games={v['episode']:v for v in records(folder/'original','games')}
    seqs=view(folder/'original')
    logs=lines(folder/'rpc.jsonl')[3:]
    ticket=defaultdict(list)
    for c,x in zip(records(folder/'original','calls'),logs,strict=True):
        q=x['query'];r=x['reply'];ep=q['episode']
        require_equal((c['episode'],int(c['id']),int(c['snap']),c['tag']),(ep,q['request_id'],q['snapshot_tick'],r['tag']),'request identity')
        ticket[ep].append((x,int(c['receive'])))
    return {ep:(g,seqs[ep],ticket[ep]) for ep,g in games.items()}

def proposals(x,y):
    obs=[];first=-1;after=-1;before=-1
    for (a,old),(b,new) in zip(x,y):
        require_equal(a['query'],b['query'],'common history')
        q=a['query'];p=a['reply'];r=b['reply']
        oldp,newp=[u.get('probes',[]) for u in [p,r]]
        def pure(v):return [{k:val for k,val in s.items() if k!='ms'} for s in v]
        z=dict(id=q['request_id'],snap=q['snapshot_tick'],tag=p['tag'],repeated=r['tag'],source=p['source'],repeated_source=r['source'],
               issued_probes=len(oldp),repeated_probes=len(newp),input_changed=int(a['wire']!=b['wire']),
               scores_changed=int(pure(oldp)!=pure(newp)),selection_changed=int(r['tag']!=p['tag']),
               route_changed=int(r['source']!=p['source']),ranks_changed=int(p['ranks']!=r['ranks']),
               usage_changed=int(any(p[k]!=r[k] for k in ('prompt_tokens','completion_tokens'))),
               ms=p['inference_ms'],repeated_ms=r['inference_ms'],received=old,repeated_received=new,delivery_changed=int(old!=new))
        obs.append(z)
        if old!=new or r['tag']!=p['tag']:
            arrived=[v for v in (old,new) if v>=0]
            first=min(arrived,default=-1);after=new;before=old
            break
    if first<0:require_equal(len(obs),len(x),'complete original');require_equal(len(obs),len(y),'complete repeat')
    return obs,first,before,after

def pair(kind,u,v):
    old,aa,x=u;new,bb,y=v
    for k in ('episode','scene','seed','opponent','profile','arm','lag'):require_equal(old[k],new[k],k)
    item={k:old[k] for k in ['episode','scene','seed','opponent']}
    item['kind']=kind
    obs,at,before,after=proposals(x,y)
    action=split=-1
    for i,(a,b) in enumerate(zip(aa,bb)):
        require_equal((a['pre'],a['tick']),(b['pre'],b['tick']),'state until split')
        if a['actions']!=b['actions'] and action<0:
            action=i*5
            need(0<=at<=action,'unexplained action change')
        if a['post']!=b['post']:
            need(action>=0,'unexplained state change');split=(i+1)*5;break
    same=int(old['digest']==new['digest'])
    require_equal(same,int(split<0),'complete game trajectory')
    if same:require_equal((old['result'],len(aa)),(new['result'],len(bb)),'same trajectory')
    t,u=[int(a['result']) for a in (old,new)]
    changed=int(any(p['delivery_changed'] for p in obs))
    g=dict(**item,old=t,new=u,gain=int(t!=1 and u==1),loss=int(t==1 and u!=1),same=same,
           common=len(obs),delivery_change=changed,tick=at,old_arrival=before,new_arrival=after,action=action,split=split,
           changed_action=int(action>=0),delivered_to_action=int(changed and action>=0),no_action=int(changed and action<0))
    return g,[dict(**item,**o) for o in obs]

def reconcile(source,out,self_test=False):
    plan=protocol('PW2',selector('PW2'))
    require_equal(load(ORIG/'schedule.json'),plan,'original schedule')
    require_equal(load(source/'schedule.json'),plan,'repeated schedule')
    matches=[];questions=[]
    for t in plan:
        a=trace(ORIG/location(t));b=trace(source/location(t))
        require_equal(a.keys(),b.keys(),'original keys')
        for ep in sorted(a):
            g,events=pair(t['kind'],a[ep],b[ep])
            matches.append(g);questions.extend(events)
    need(len(matches)==384,'sample')
    fields=['input_changed','scores_changed','selection_changed','route_changed','ranks_changed','usage_changed','delivery_changed']
    def tally(r,k):return sum(i[k] for i in r)
    def summary(g):
        return dict(n=len(g),**{k:tally(g,k) for k in ['gain','loss','same','common','delivery_change','changed_action','delivered_to_action','no_action']})
    def counters(g):
        return dict(n=len(g),**{k:tally(g,k) for k in fields},paid=sum(r['issued_probes']>0 for r in g))
    table(out/'paired_paths.csv',matches);table(out/'common.csv',questions)
    stats=summarize(matches,['kind'],summary);use=summarize(questions,['kind'],counters)
    table(out/'path_summary.csv',stats);table(out/'common_summary.csv',use)
    if self_test:
        need(len(questions)==2488 and summary(matches)['same']==384 and all(tally(questions,k)==0 for k in fields),'self pairing')
        g,steps,qs=trace(ORIG/location(plan[0]))[matches[0]['episode']]
        altered=deepcopy(qs)
        altered[0]=(altered[0][0],5)
        changed=proposals(qs,altered)
        require_equal((len(changed[0]),changed[1:]),(1,(5,15,5)),'cut at earlier arrival')
        altered[0][0]['reply']['probes'][0]['value']+=.5
        need(proposals(qs,altered)[0][0]['scores_changed']==1,'score comparison')
        print('PASS self-test: 384 games, 2488 requests, earlier delivery and changed score detected',flush=True)
    print('paths',stats,'common costs',use,flush=True)

def summarize_rounds(d,first,second):
    games=[];routes=[];savings=[];tests=[];cells={}
    for phase,where in [('PW2',first),('PW2r',second)]:
        rows=[g for g in records(where,'games') if g['mode']=='original']
        events=[r for r in records(where,'events') if r['mode']=='original']
        timing={g['kind']:g for g in records(where,'timing') if g['mode']=='original'}
        grouped_events=grouped(events,['kind','episode'])
        for g in rows:
            for k in ['seed','scene','lag','result','issued','ticks','tokens','invocations','eligible','proposal_steps']:g[k]=int(g[k])
            for k in ['rpc_ms','advantage','p99_ai','p99_frame']:g[k]=float(g[k])
            z=grouped_events.pop((g['kind'],g['episode']))
            g['first_count']=sum(classify_delay(x)=='first' for x in z)
            require_equal((g['issued'],g['tokens'],g['invocations']),(len(z),sum(int(x['tokens']) for x in z),
                  sum(int(x['invocations']) for x in z)),'per game usage')
            cells[phase,g['kind'],g['episode']]=g
        need(not grouped_events and len(rows)==384,'game set')
        for k in TYPES:
            ev=[e for e in events if e['kind']==k]
            u=summarize_events(ev);m=timing[k]
            for field,summary_key in [('sent','issued'),('executed','activated'),('first','first_boundary'),('tokens','tokens'),
                                       ('over500','ready_over_500'),('delivered','delivered'),('invocations','invocations')]:
                require_equal(u[field],int(m[summary_key]),'timing by route')
            games.append(dict(phase=phase,kind=k,**u,wins=m['wins'],ai99=m['ai99'],frame99=m['frame99'],
                  gpu50=m['gpu50'],ai_target=m['under'],tokens_min=m['tokens_per_minute'],
                  first_percent_of_issued=u['first']/u['sent']))
        routes.extend(dict(phase=phase,**r) for r in summarize(events,['kind','source'],summarize_events))
        savings.extend(dict(phase=phase,**r) for r in relative(rows))
    need(len(cells)==768,'distinct game labels')
    for k in TYPES:
        episodes=sorted(ep for phase,kind,ep in cells if phase=='PW2' and kind==k)
        pairs=[(cells['PW2r',k,ep],cells['PW2',k,ep]) for ep in episodes]
        tests.append(dict(kind=k,**paired_block(pairs,
              ('win','coverage','advantage','tokens_min','rpc_min','p99_ai','p99_frame','first_count'))))
    table(d/'rounds.csv',games);table(d/'routes.csv',routes);table(d/'savings.csv',savings);table(d/'repeated.csv',tests)

def review(out,src,keep=False,self_test=False):
    source=ORIG if self_test else src or RERUN
    wall_report(out,'PW2',source,False)
    d=out/'derived'
    if self_test:equivalent(d,ORIG/'derived')
    reconcile(source,d,self_test)
    summarize_rounds(d,ORIG/'derived',d)
    if self_test:
        for t in records(d,'repeated'):
            for k,v in t.items():
                if k.endswith(('_delta','_lo','_hi')):need(float(v)==0,'self match effect')
        require_equal([r['tokens_min_saving'] for r in records(d,'savings') if r['phase']=='PW2'],
                      [r['tokens_min_saving'] for r in records(d,'savings') if r['phase']=='PW2r'],'same schedule')
    elif keep:
        need(src is not None and not RERUN.exists(),'collect once')
        save_clocks(source,RERUN,protocol('PW2',selector('PW2')),d)
    elif not src:equivalent(d,RERUN/'derived')
    print('COMPLETE',('test' if self_test else 'repeat'),len(snapshot(d)),'verified PW2r tables',flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--source',type=Path)
    p.add_argument('--keep',action='store_true');p.add_argument('--self-test',action='store_true')
    a=p.parse_args()
    need(not (a.self_test and (a.keep or a.source)),'choose one operation')
    review(fresh(a.out),a.source,a.keep,a.self_test)
