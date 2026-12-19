"""PW0/PW1. Real nonblocking clocks. Offline audit never opens the service."""
from pv import entrant
from budget import Budget,TraceWire,cost,DECISION,query,FILES,LAGS
from relay import stamps,player_id,gpu,location
from lab3 import *
from ledger import verify
from trial import SEED_ORDER,circle
from online_audit import pct,response
from g_wall import graphics,verify_timing,summary
from j_prime import compare_loading,startup,decisions,reference
from controls3 import adaptation
from effects import paired_block,CLUSTER_SEED
import time

PILOT=1021100
CLOCK=1021104
PRIME=1009000
EXTRA=1021120
def modes(k):
    if k=='Route58':return ['Fusion',k,'Route65','State']
    return ['Fusion',k,'Student','One' if k!='One' else 'State']
def selector(stage):
    if stage=='PW2':
        need(load(D/'P2s/derived/decision.json')['passed'],'qualified supplement')
        return 'Route58'
    return entrant()
def clock_backend(stage):
    if stage=='PW2':
        from middle import Mid
        return Mid()
    return Budget()
def protocol(stage,k):
    trial=stage=='PW0'
    need(stage in ('PW0','PW1','PW2') and (stage=='PW2')==(k=='Route58'),'wall stage')
    tasks=[];j=0
    for i in range(1 if trial else 8):
        scene=PILOT if trial else (EXTRA if stage=='PW2' else CLOCK)+i
        for seed in ([17] if trial else SEED_ORDER[i%len(SEED_ORDER)]):
            names=circle(modes(k),j)
            if (j//len(names))%2:names.reverse()
            j+=1
            for name in names:
                tasks.append(dict(stage=stage,block=f'b{j:02d}-s{seed}-{scene}',order=len(tasks)+1,job=name,kind=name,
                     setup='prepared',clock='wall',start=scene,n=1,seed=seed,profiles=[MAIN],arms=['Shield'],lags=[-1],
                     selectors=['Model'],prep_scene=PRIME,prep_count=1,common_warm=2))
    need(len(tasks)==(4 if trial else 96),'four modes')
    if not trial:
        need(set(Counter((t['kind'],(t['order']-1)%4) for t in tasks).values())=={6},'balanced')
    return tasks

def clock_player(path,z,recording=None):
    args=['--wire','shared','--timing','yes','--prime','prepared','--backend',z['backend']]
    args+=['--port',18472] if not recording else ['--replies',recording.resolve()]
    launch(path,'study-wall',z['start'],1,ROOT/f"results/ppo{z['seed']}/policy.bin",list(map(str,args)),DECISION)

def answers(src,dest,z):
    packets=lines(src/'rpc.jsonl')
    boot=packets[2];q=boot['query']
    require_equal(q,reference(z['seed'],'v9e')[0],'same opening as warm control')
    calls=list(records(src/'original','calls'))
    need(len(calls)==len(packets)-3,'clock ledger')
    recorded=[dict(episode=q['episode'],id=1,snap=0,tag=boot['reply']['tag'],receive=5)]
    for c,x in zip(calls,packets[3:]):
        q=x['query'];r=x['reply']
        require_equal((c['episode'],int(c['id']),int(c['snap']),c['tag']),(q['episode'],q['request_id'],q['snapshot_tick'],r['tag']),'pairing')
        recorded.append({k:c[k] for k in ('episode','id','snap','tag','receive')})
    table(dest,recorded)

def operate(path,t,policy):
    k=t['kind'];f=path/'plan.json'
    if not f.is_file():
        path.mkdir(parents=True,exist_ok=False)
        z=stamps(path,k,t['start'],1,t['seed'],[MAIN],['Shield'],[-1],['Model'])
        z.update(t);policy.prepare(z)
        write(f,z)
        with policy.open(path,k) as call:
            warm=[]
            for i in range(2):
                a=time.perf_counter()
                r=call(query(i),timeout=65)
                warm.append(1000*(time.perf_counter()-a))
                require_equal(r['backend'],z['backend'],'warm-up')
            write(path/'warm.json',dict(common_ms=warm,external_ms=0))
            with graphics(path/'original-gpu.csv'):clock_player(path/'original',z)
    z=load(f);require_equal({f:z[f] for f in t},t,'wall plan')
    policy.check_plan(z)
    require_equal(player_meta(path/'original','wall',t['seed'],t['start'],1)['assembly'],z['assembly'],'original')
    answers(path,path/'replies.csv',z)
    if not (path/'replay/runtime.json').is_file():
        with graphics(path/'replay-gpu.csv'):clock_player(path/'replay',z,path/'replies.csv')
    write(path/'replay/identical.json',compare(path/'original',path/'replay',FILES))
    compare_loading(path/'original',path/'replay')
    write(path/'done.json',dict(utc_end=now(),gpu=gpu()))

def live(out,stage):
    if stage!='PW0':need(load(D/'PW0/derived/receipt.json')['integrity'],'pilot first')
    design=protocol(stage,selector(stage));policy=clock_backend(stage)
    if not out.exists():fresh(out);write(out/'schedule.json',design)
    require_equal(load(out/'schedule.json'),design,'realtime design')
    for t in design:
        path=out/location(t)
        if not (path/'done.json').exists():
            print('START',t['order'],len(design),location(t),now(),flush=True)
            operate(path,t,policy)
        else:require_equal(load(path/'replay/identical.json'),compare(path/'original',path/'replay',FILES),'resume')
        print('CLOSED',t['order'],len(design),location(t),now(),flush=True)
    print('COMPLETE',len(design)*4,now(),flush=True)

def wall_block(src,t,policy,tmp,deep):
    path=src/location(t);s=t['seed'];k=t['kind']
    z=load(path/'plan.json');policy.check_plan(z)
    require_equal({f:z[f] for f in t},t,'wall schedule')
    require_equal((z['wire'],z['theta'],z['offload'],z['assembly']),('shared',THRESH,0,load(D/'routing/checks.json')['assembly']),'runtime')
    packets=lines(path/'rpc.jsonl');w=TraceWire(path,z,policy)
    boot=w.rows.pop((f'boot_{s}',1));require_equal(boot,packets[2],'first in Unity')
    answers(path,tmp,z);require_equal(normhash(tmp),normhash(path/'replies.csv'),'delivery schedule')
    a=path/'original';b=path/'replay'
    expected=compare(a,b,FILES) if deep else {f:normhash(a/(f+'.csv')) for f in FILES}
    require_equal(expected,load(b/'identical.json'),'replay')
    compare_loading(a,b)
    games=verify(a,s,t['start'],1,profiles=[MAIN],selectors=['Model'],arms=['Shield'],lags=[-1],shared=True,model=w.check,wall=True)[0]
    need(len(games)==4 and sum(x['issued'] for x in games)==len(w.rows),'all opponents')
    for g in games:need(g['E2']==g['continued_bad']==0,'execution')
    report=[];traces={}
    for mode in ('original','replay'):
        live=mode=='original'
        require_equal(player_meta(path/mode,'wall',s,t['start'],1)['assembly'],z['assembly'],'wall build')
        prep=startup(path,'prepared',s,mode,boot,packets[:2])
        parts=verify_timing(path,mode,games,w,s,k,t['start'])
        tr=Trace(a)
        steps=dict(seq(a,'steps'));sets={g['episode']:g for g in games}
        sim,events,frames,ai,sensors=parts
        for event in events:
            x=w.rows[event['episode'],event['id']]
            aa,bb,n,ms=cost(x)
            event.update(scene=t['start'],invocations=n if live else 0,
                source=x['reply']['source'] if live else 'Replay',executed=int(event['resolution']=='executed'),
                request_tokens=aa if live else 0,completion_tokens=bb if live else 0)
            need(event['tokens']==event['request_tokens']+event['completion_tokens'],'wall billing')
        requests={(x['episode'],x['snap']):x for x in events}
        deliveries={(x['episode'],x['receive']):x for x in events if x['receive']>=0}
        for entry in ai:
            key=entry['episode'],entry['tick']
            entry.update(scene=t['start'],submit=int(key in requests),receive=int(key in deliveries))
        for row in sim:
            ep=row['episode'];g=sets[ep];ss=steps[ep]
            cs=[event for event in events if event['episode']==ep]
            row.update({f:g[f] for f in ['scene','lag','profile','digest','advantage','rejected','drift','cooldown','hard','withdrawn',
                'blocked','eligible','proposal_steps','continued_bad','actual_switches','switches','first_switch']})
            row.update(label=k,win=int(g['result']==1),invocations=sum(r['invocations'] for r in cs),
               tokens=sum(r['tokens'] for r in cs),rpc_ms=sum((r['elapsed_rpc_ms'] or 0) for r in cs),
               timeout=sum(r['admission']=='timeout' for r in cs))
            row.update(response([dict(tick=x['tick'],active=x['tag'],micro_count=x['micro'],switched=x['switched'],
                blue_hp=float(tr.blue[int(x['post'])]),red_hp=float(tr.red[int(x['post'])])) for x in ss],g['ticks']))
        totals=summary(parts)
        report.append(dict(order=t['order'],seed=s,scene=t['start'],kind=k,mode=mode,under=int(totals['ai99']<.5),**totals,
              **decisions(parts),**prep,invocations=sum(e['invocations'] for e in events),
              warm_calls=(w.warm['invocations']+cost(boot)[2]) if live else 0,
              utc_start=z['utc_start'],utc_end=load(path/'done.json')['utc_end']))
        traces[mode]=parts
    return report,traces

def measured(parts):
    sim,events,frames,ai,sensors=parts
    d=summary(parts)
    us=[x for x in events if x['invocations']]
    issued=[x for x in ai if x['submit']]
    arrived=[x for x in ai if x['receive']]
    late=[x['handled_ms'] for x in events if x['receive']>=0]
    e=[x for x in events if x['elapsed_rpc_ms'] is not None]
    d.update(wins=sum(x['win'] for x in sim),win_fraction=mean(x['win'] for x in sim),
       under=int(d['ai99']<.5),continued_bad=sum(x['continued_bad'] for x in sim),
       timeouts=sum(x['timeout'] for x in sim),invocations=sum(x['invocations'] for x in sim),paid_requests=len(us),
       submit99=pct([a['ms'] for a in issued],.99),receive99=pct([a['ms'] for a in arrived],.99),
       coverage=sum(x['proposal_steps'] for x in sim)/sum(x['eligible'] for x in sim),
       rpc_game=sum(x['rpc_ms'] for x in sim)/len(sim) if e else None,
       rpc_min=600*sum(x['rpc_ms'] for x in sim)/sum(x['ticks'] for x in sim) if e else None,
       model_charge_ms=sum(x['model_ms'] for x in e) if e else None,
       rejected_ms=sum(x['model_ms'] for x in e if x['resolution']=='rejected') if e else None,
       unused_ms=sum(x['model_ms'] for x in e if not x['executed']) if e else None,
       rpc99=pct([x['elapsed_rpc_ms'] for x in e],.99),ready_over_500=sum(x['elapsed_rpc_ms']>500 for x in e),
       applied_p50=pct(late,.5),applied_p95=pct(late,.95),applied_p99=pct(late,.99),
       paid_rpc_p50=pct([x['elapsed_rpc_ms'] for x in us],.50),paid_rpc_p95=pct([x['elapsed_rpc_ms'] for x in us],.95),
       idle99=pct([a['ms'] for a in ai if not a['submit'] and not a['receive']],.99),
       frame_over_50=sum(x>50 for x in frames),frame_over_100=sum(x>100 for x in frames),
       peak_memory=max(x[1] for x in sensors))
    return d

def addparts(dest,parts):
    for x,y in zip(dest,parts):x.extend(y)

def wall_pairs(rows,k,names):
    index=defaultdict(dict)
    for r in rows:index[r['kind']][r['scene'],r['seed'],r['opponent']]=r
    for a,b in [(k,'Fusion')]+[(other,'Fusion') for other in names[2:]]+[(k,other) for other in names[2:]]:
        need(index[a].keys()==index[b].keys(),'equal real-time cells')
        pairs=[(x,index[b][u]) for u,x in sorted(index[a].items())]
        yield dict(label=a,ref=b,**paired_block(pairs,('win','coverage','tokens','tokens_min','rpc_ms','rpc_min','advantage',
               'p99_ai','p99_frame','overrun_ms')))

def save_clocks(src,dest,tasks,d):
    archive(src,dest)
    for t in tasks:
        p=src/location(t);q=dest/location(t)
        archive(p,q)
        archive(p/'original',q/'original');archive(p/'replay',q/'replay')
        compare(q/'original',q/'replay',FILES)
    archive(d,dest/'derived')
    equivalent(d,dest/'derived')

def wall_report(out,stage,base,keep):
    k=selector(stage);tasks=protocol(stage,k);src=base or D/stage
    require_equal(load(src/'schedule.json'),tasks,'frozen timing')
    data=out/'derived';data.mkdir()
    policy=clock_backend(stage);batches=[]
    allparts=defaultdict(lambda:[[] for _ in range(5)])
    byseed=defaultdict(lambda:[[] for _ in range(5)])
    for t in tasks:
        records0,parts=wall_block(src,t,policy,out/f"responses-{t['order']}.csv",bool(base))
        batches.extend(records0)
        for m,p in parts.items():
            addparts(allparts[t['kind'],m],p);addparts(byseed[t['kind'],m,t['seed']],p)
    table(data/'batches.csv',batches)
    summary0=[dict(kind=name,mode=m,**measured(p)) for (name,m),p in sorted(allparts.items())]
    table(data/'timing.csv',summary0)
    table(data/'timing_seed.csv',[dict(kind=name,mode=m,seed=s,**measured(p)) for (name,m,s),p in sorted(byseed.items())])
    for j,title in ((0,'games'),(1,'events'),(3,'decisions')):
        table(data/(title+'.csv'),[r for v in allparts.values() for r in v[j]])
    orig=[r for (name,m),v in allparts.items() if m=='original' for r in v[0]]
    table(data/'paired.csv',wall_pairs(orig,k,modes(k)))
    adaptation(data,orig)
    total=[r for r in summary0 if r['mode']=='original']
    stats=dict(integrity=True,games=len(orig),replay_games=sum(r['matches'] for r in summary0 if r['mode']=='replay'),
         requests=sum(r['issued'] for r in total),calls=sum(r['invocations'] for r in total),tokens=sum(r['tokens'] for r in total),
         warm_requests=3*len(tasks),warm_calls=sum(r['warm_calls'] for r in batches),warm_tokens=sum(r['common_tokens']+r['extra_tokens'] for r in batches),
         seconds=sum(r['with_service_warm_ms'] for r in batches)/1000,decisions=sum(r['decisions'] for r in total),
         frames=sum(r['frames'] for r in total),replay_frames=sum(r['frames'] for r in summary0 if r['mode']=='replay'),
         p99_pass={r['kind']:bool(r['under']) for r in total},entrant=k)
    need(stats['games']==stats['replay_games']==len(tasks)*4,'timing size')
    write(data/'receipt.json',stats);print('clock audit',stats,flush=True)
    if keep:
        need(base is not None,'collect before archiving')
        save_clocks(src,D/stage,tasks,data)
    if base is None:equivalent(data,src/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','report']);p.add_argument('stage',choices=['PW0','PW1','PW2'])
    p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='collect':live(a.out.resolve(),a.stage)
    else:wall_report(fresh(a.out),a.stage,a.source,a.keep)
