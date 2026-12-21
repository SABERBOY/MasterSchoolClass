"""A2. Each temporal arm must first reach the exact same decision opportunity."""
from temporal import *
from a_report import validation,cross
from choice import read_batch,export,paths,adaptation,variation
from reduce3 import collect_data,publish,contrast

TARGET=P/'A2'
def first_opportunities(src,design,g,ev):
    game={(x['label'],x['episode']):x for x in g}
    proposals={(x['label'],x['episode'],x['id']):x for x in ev}
    seen={};flips=[];timed={};events=defaultdict(list)
    model=configs()[S0]
    for t in design:
        k=t['kind']
        items=lines(src/location(t)/'rpc.jsonl')[2:]
        obs=matrices([qfields(x['query']) for x in items],OBS)
        base=predict(model,obs,None);a=prior(obs,None,'State')
        z=pick(base);p=pick(base+.02*a)
        for i,x in enumerate(items):
            q=x['query'];ep=q['episode'];id=q['request_id'];key=k,ep
            r=proposals.pop((k,ep,id));flip=p[i]!=z[i]
            require_equal(r['tag'],x['reply']['tag'],'recorded decision')
            sched=(k==S1 or k==HONLY and r['snap_rule']=='Hold' or k==HEX and r['snap_rule']!='Hold'
                   or k==FIRST and key not in seen or k==LATER and key in seen)
            need(r['tag']==TAGS[p[i] if sched else z[i]] and r['invocations']==0,'timing policy')
            if flip:need(TAGS[p[i]]==r['snap_rule'],'trigger')
            if key not in seen:
                events[key].append((r['id'],r['snap'],r['hash'],r['snap_rule'],TAGS[z[i]],TAGS[p[i]]))
            if flip and key not in seen:seen[key]=r
            if k==S0 and flip and ep not in timed:
                timed[ep]=dict(id=id,trigger=r['snap_rule'],base=TAGS[z[i]],margin=float(base[i,z[i]]-base[i,p[i]]))
    need(not proposals,'complete')
    for ep in sorted(g['episode'] for g in game.values() if g['label']==S0):
        a=events[S0,ep]
        for k in CONDITIONS:require_equal(events[k,ep],a,'same observations up to first flip')
        base=game[S0,ep]
        info={k:base[k] for k in ['episode','scene','opponent','seed','lag']}
        info.update(timed.get(ep,dict(id=-1,trigger='none',base='',margin=None)))
        if ep in timed:
            x=seen[S0,ep];info.update(snap=x['snap'],hash=x['hash'],first_receipt=x['receive'])
            for k in CONDITIONS:
                w=seen[k,ep]
                require_equal((w['receive'],w['delivery_rule']),(x['receive'],x['delivery_rule']),'aligned receipt')
            for left,right in [(FIRST,S1),(LATER,S0)]:
                for f in ('tag','admission','activation','resolution'):
                    require_equal(seen[left,ep][f],seen[right,ep][f],'same resolution before next reply')
        else:
            need(len({game[k,ep]['digest'] for k in CONDITIONS})==1,'never triggered, same world')
            info.update(snap=-1,hash='',first_receipt=-1)
        for k in CONDITIONS:
            g0=game[k,ep];r=seen.get((k,ep))
            info[k+'_win']=int(g0['result']==1)
            info[k+'_choice']=r['tag'] if r else ''
            info[k+'_use']=r['activation'] if r else -1
        flips.append(info)
    return flips

def v_summary(rows):
    return dict(n=len(rows),received=sum(r['first_receipt']>=0 for r in rows),
            different_use=sum(r[S1+'_use']!=r[S0+'_use'] for r in rows),
            **{k:sum(r[k+'_win'] for r in rows) for k in CONDITIONS})
def audit_first(src,out):
    tasks=plans();require_equal(load(src/'schedule.json'),tasks,'schedule')
    g=[];ev=[];p=Timed();design=tasks[:6]
    for t in design:
        a,b,*_=read_batch(src/location(t),t,src.is_relative_to(ROOT/'runs'),p)
        g+=a;ev+=b
    r=first_opportunities(src,design,g,ev)
    paths(out,src,design,g,ev,SIMPLE)
    need(len(g)==864 and len(r)==144 and all(x['invocations']==0 for x in g),'block size')
    print('verified first temporal block',len(g),len(ev),len(r),len(SIMPLE)*len(r),'no generations',flush=True)

def macro(out,v):
    a=[]
    for name,(x,y) in DIMENSIONS.items():
        a.extend(dict(dimension=name,**r) for r in cross(v,[(S1,y),(x,S0)]))
    table(out/'interaction.csv',a)
    tests=[]
    for k,b in SIMPLE:
        r=matched(v,k,b)
        gain=sum(x['win']>y['win'] for x,y in r)
        loss=sum(x['win']<y['win'] for x,y in r)
        q=defaultdict(list)
        for x,y in r:q[x['scene']].append(x['win']-y['win'])
        u=estimate([mean(g) for _,g in sorted(q.items())])
        tests.append(dict(label=k,ref=b,metric='win',unit='scene',test='Wilcoxon',**u))
        tests.append(dict(label=k,ref=b,metric='win',unit='game',test='McNemar',scenes=len(q),nonzero=gain+loss,
                     delta=(gain-loss)/len(r),lo='',hi='',p=exact_binary(gain,loss)))
    for x in a:
        if x['metric']=='win':tests.append(dict(label=x['label'],ref=x['ref'],metric='win',unit='scene',test='Wilcoxon',
            **{k:x[k] for k in ('scenes','nonzero','delta','lo','hi','p')}))
    require_equal(len(tests),20,'Holm family')
    for r in holm(tests):
        r['evidence']='supplementary' if r['unit']!='scene' else 'positive' if r['holm']<.05 and r['lo']>0 else (
             'negative' if r['holm']<.05 and r['hi']<0 else 'insufficient')
    table(out/'tests.csv',tests)

def run(src,out,keep):
    origin=src or TARGET;design=plans();p=Timed();dest=out/'derived'
    g,ev,_,cpu,batches=collect_data(origin,design,bool(src),p)
    export(dest,g,ev,cpu,batches)
    adaptation(dest,g);variation(dest,g)
    ends=validation(origin,dest,design,g,ev,CONDITIONS,192,())
    r=first_opportunities(origin,design,g,ev)
    require_equal(len(r),6912,'complete tasks')
    table(dest/'first.csv',r)
    aggregate(dest,'trigger',r,v_summary,{'':'trigger','_lag':'trigger lag','_opponent':'trigger opponent','_seed':'trigger seed'})
    paths(dest,origin,design,g,ev,SIMPLE)
    contrast(dest,g,SIMPLE,{},('win','coverage','soft','advantage','rapid'),0)
    table(dest/'breakdown.csv',contrasts(ends,SIMPLE))
    macro(dest,ends)
    write(dest/'config.json',dict(schedule=normhash(origin/'schedule.json'),methods={k:p.properties(k) for k in CONDITIONS},
         binary=p.receipt['binary'],opportunities=len(r),no_change=sum(x['id']==-1 for x in r)))
    if keep:
        need(src is not None,'must verify replays')
        publish(origin,out,TARGET,design)
    elif (TARGET/'derived').is_dir():equivalent(dest,TARGET/'derived')
    print('COMPLETE',now(),flush=True)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--first',action='store_true')
    p.add_argument('--keep',action='store_true');a=p.parse_args();out=fresh(a.out)
    if a.first:audit_first((a.source or TARGET).resolve(),out)
    else:run(a.source,out,a.keep)
