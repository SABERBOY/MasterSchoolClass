"""N0. Full six-way paired action labels based on the visible state at submission."""
from lab3 import *
from n_collect import plan,partition,FIRST,N,SPLITS
from reduce3 import export,publish
from batch3 import read_batch
from k_collect import location
from fork3 import specs,archive_runs
from stress_build import SIDE
from collections import OrderedDict

OBS=('blue_hp','red_hp','blue_alive','red_alive','distance','pad_distance','hp_swing','closing')
SCORES=tuple('probe_'+z for z in POSTURES)
ACT=[*POSTURES,'Rule']
def qfields(q):
    return {k:(one(q[k]) if k in ('distance','pad_distance','closing') else q[k]) for k in OBS}
def state_inputs(x):
    r=x['reply'];ps=r['probes']
    need([p['tag'] for p in ps]==list(POSTURES),'score order')
    return dict(**qfields(x['query']),**{k:p['value'] for k,p in zip(SCORES,ps)})

def anchors(src,t,events):
    path=src/'original';tr=Trace(path);steps=dict(seq(path,'steps'))
    rpc=lines(src/'rpc.jsonl')[2:]
    need(len(rpc)==len(events),'raw requests')
    for e,x in zip(events,rpc):
        ep=e['episode'];cc=steps[ep];id=e['id'];tick=e['receive']
        q=x['query'];r=x['reply']
        need((ep,id,e['snap'],e['tag'])==(q['episode'],q['request_id'],q['snapshot_tick'],r['tag']),'vector')
        if tick<0:
            e.update(eligibility='ended',case_id='');continue
        j=tick//5;s=cc[j];i=int(s['pre'])
        if int(s['micro'])==0:
            e.update(eligibility='preemption',case_id='');continue
        if any(semantic(tr,i,z) for z in POSTURES):
            e.update(eligibility='precondition',case_id='');continue
        uid=keyhash(t['stage'],ep,id)
        e.update(eligibility='matched',case_id=uid)
        need(int(s['tick'])==tick and tr.rule(i,True)==e['delivery_rule'],'time')
        used=e['activate'] if 'activate' in e else e['activation']
        if e['admission']=='accepted':
            need(used==tick and int(s['owner'])==id and s['tag']==e['tag'],'observed action')
        else:need(e['delivery_rule']==s['tag'] and s['source']=='fallback','rule')
        fields=('seed','scene','opponent','lag','profile','id','tag','snap','snap_rule','delivery_rule','admission','executed','prompt_key')
        yield dict(case_id=uid,block=t['block'],split=t['split'],episode=ep,**{k:e[k] for k in fields},tick=tick,
            micro=int(s['micro']),hash=tr.trace[i],prefix=''.join(str(POSTURES.index(v['tag'])) for v in cc[:j]),
            actions=s['actions'],**state_inputs(x))

def make_specs(folder,anchors,seed):
    table(folder/'specs.csv',(specs(x,'values','|'.join(ACT)) for x in anchors if x['seed']==seed))

def launch_value(folder,seed,start,n):
    for label in ('first','repeat'):
        play(folder/label,'forks',start,n,seed,binary=SIDE,wire='shared',lease=25,branches=(folder/'specs.csv').resolve())
    write(folder/'verified.json',compare(folder/'first',folder/'repeat',['branches','endings']))

def utility(win,score):
    return .65*int(win)+.35*(.5+max(-500.,min(500.,score))/1000)

def value_data(folder,seed,start,n,idx,archived):
    for z in ('first','repeat'):
        require_equal(player_meta(folder/z,'forks',seed,start,n)['assembly'],load(D/'M1c/derived/summary.json')['assembly'],'outcomes')
    f=folder/'first'
    files=['branches','endings']
    require_equal(load(folder/'verified.json'),
       {k:normhash(f/(k+'.csv')) for k in files} if archived else compare(f,folder/'repeat',files),'horizon')
    aa,bb=(records(f,name) for name in files)
    while True:
        rows=list(itertools.islice(aa,6))
        if not rows:break
        end=list(itertools.islice(bb,6))
        k=rows[0]['case_id'];x=idx.pop(k)
        need([r['tag'] for r in rows]==[z['tag'] for z in end]==ACT and x['seed']==seed,'all alternatives')
        need(all(x['case_id']==r['case_id']==z['case_id'] for r,z in zip(rows,end)),'pair routing')
        actions={};data={};bad=0
        for r,z in zip(rows,end):
            action=z['tag'];first=x['delivery_rule'] if action=='Rule' else action
            need(all(str(x[k])==r[k] for k in ('scene','profile','opponent','tick','hash','micro')) and
                 0<int(r['elapsed'])<=25 and r['first']==first and r['baseline']==rows[0]['baseline'],'start states')
            a=int(z['own_alive']);b=int(z['enemy_alive']);score=float(z['final_score']);h=int(z['ticks'])
            need(int(z['lease'])==25 and int(z['result'])==int(np.sign(a-b if not a*b else score)) and
                 z['finish']==('clock' if a*b else 'elimination' if a+b else 'mutual'),'end')
            need(x['tick']+int(r['elapsed'])<=h<=450 and (not a*b or h==450),'length')
            if int(r['elapsed'])<25:need(r['digest']==z['hash'] and float(r['score'])==score,'truncation')
            if action=='Rule':need(z['invalid_steps']=='0','rule infeasible')
            bad+=int(z['invalid_steps']);actions[action]=r['actions']
            won=int(z['result']=='1')
            for field,v in [('short',float(r['score'])),('final',score),('win',won),('u',utility(won,score))]:
                data[field+'_'+action]=v
        factual=x['tag'] if x['admission']=='accepted' else 'Rule'
        need(actions['Rule']==actions[x['delivery_rule']] and actions[factual]==x['actions'],'first action parity')
        yield dict(**x,invalid=bad,usable=int(not bad),same_first=len(set(actions.values()))==1,
                   distinct_actions=len(set(actions.values())),**data)

def diagnostics(rows):
    return dict(n=len(rows),games=len(set(r['episode'] for r in rows)),usable=sum(r['usable'] for r in rows),
         invalid=sum(bool(r['invalid']) for r in rows),unique_prompts=len({r['prompt_key'] for r in rows}),
         same_action=sum(r['same_first'] for r in rows),mean_options=mean(r['distinct_actions'] for r in rows))

def values(rows,index):
    diff=[max(r['u_'+z] for z in POSTURES)-r['u_'+index(r)] for r in rows]
    data=defaultdict(list)
    for r,d in zip(rows,diff):data[r['episode']].append(d)
    return dict(n=len(rows),best=sum(d<=1e-10 for d in diff),mean_regret=mean(diff),equal_game=mean(mean(v) for v in data.values()),
         wins=sum(r['win_'+index(r)] for r in rows),
         mean_final=mean(r['final_'+index(r)] for r in rows),mean_short=mean(r['short_'+index(r)] for r in rows))

def report(src,out,design,deep=True,smoke=False):
    g=[];ev=[];data=[];cpus=[];rr=[]
    if not smoke:require_equal(load(src/'schedule.json'),design,'N0 schedule')
    for t in design:
        base=src/location(t)
        a,b,_,d,row=read_batch(base,t,deep)
        data.extend(anchors(base,t,b))
        g+=a;ev+=b;cpus+=d;rr.append(row)
    use=sorted(set(x['seed'] for x in data));start=min(t['start'] for t in design);n=max(t['start']+t['n'] for t in design)-start
    if not smoke:need(len(g)==4320 and len(set((r['episode'],r['method']) for r in g))==len(g),'balanced N0')
    src_fork=(out if deep else src)/'forks'
    for s in use:
        p=out/f'forks/s{s}';make_specs(p,data,s)
        if not deep:require_equal(normhash(p/'specs.csv'),normhash(src_fork/p.name/'specs.csv'),'case order')
    if deep:threads(lambda s:launch_value(src_fork/f's{s}',s,start,n),jobs=use)
    idx={x['case_id']:x for x in data};need(len(idx)==len(data),'case IDs')
    results=[r for s in use for r in value_data(src_fork/f's{s}',s,start,n,idx,not deep)]
    need(not idx,'complete six-way outcomes')
    dest=out/'derived'
    export(dest,g,ev,cpus,rr)
    table(dest/'potential.csv',results)
    aggregate(dest,'cases',results,diagnostics,{'':'split','_lag':'split lag','_seed':'split seed'})
    excluded=Counter(e['eligibility'] for e in ev)
    require_equal(excluded['matched'],len(results),'denominators')
    bysplit=grouped(results,['split'])
    baseline=[]
    for (split,),v in sorted(bysplit.items()):
        if split!='fit':continue
        v=[x for x in v if x['usable']]
        for name,func in [('v9e',lambda r:r['tag']),('snap_rule',lambda r:r['snap_rule']),('at_receipt',lambda r:r['delivery_rule']),
                          ('dynamic_rule',lambda r:'Rule'),('oracle',lambda r:max(POSTURES,key=lambda z:r['u_'+z]))]+[(z,lambda x,z=z:z) for z in POSTURES]:
            baseline.append(dict(split=split,method=name,**values(v,func)))
    table(dest/'fit_baselines.csv',baseline)
    meta=dict(requests=len(ev),eligibility=dict(excluded),matched=len(results),used=sum(x['usable'] for x in results),branches=len(results)*6,
             rerun_branches=len(results)*6,fit=sum(x['split']=='fit' and x['usable'] for x in results))
    write(dest/'coverage.json',meta);print('POTENTIAL',meta,flush=True)
    if not deep:equivalent(dest,src/'derived')
def keep(src,out):
    dest=D/'N0'
    publish(src,out,dest,plan())
    for s in SEEDS:archive_runs(out/f'forks/s{s}',dest/f'forks/s{s}')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--smoke',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    if a.smoke:need(a.source and not a.keep,'smoke input')
    report(a.source or D/'N0',out,plan()[:1] if a.smoke else plan(),bool(a.source),a.smoke)
    if a.keep:keep(a.source,out)
