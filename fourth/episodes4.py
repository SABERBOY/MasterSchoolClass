"""Select illustrative pairs by fixed predicates. Save the enacted movements, proposals and matching raw origins."""
from atlas import *
from b_build import STATE,FULL,CONTEXTS,targeted
from situations import context
from donors import PAIR,RAW,PUSH
from temporal import FIRST
from argparse import ArgumentParser
from typing import NamedTuple
from field_design import register5,fieldkeys
from route_layout import register11,keys11
from batch3 import probe_system

class Selection(NamedTuple):
    stage:str;left:str;actor:str;right:str;control:str;map:str;exposure:bool=False

def scopes():
    yield Selection('A2','A2',FIRST,'A2',S0,MAIN)
    for k,z in [(S1,F0),(S1,S0),(F0,S0),(F1,S1),(F1,F0)]:
        yield Selection('A1','A1',k,'A1',z,MAIN)
    for a,x,b,y in [('A1',S1,'A5b',RAW),('A5b',PAIR,'A5b',RAW),('A1',S0,'A5b',PAIR),
                    ('A1',S1,'A5a',PUSH),('A5b',RAW,'A5a','SequenceRaw')]:
        yield Selection('A5',a,x,b,y,MAIN)
    yield Selection('A6','A6',FIRST,'A6',S1,MAIN)
    yield Selection('A7','A7','LocalMixRule','A6',S1,MAIN)
    yield Selection('A10','A10','v16L0','A10','v16Q0',MAIN)
    for i in (0,1):
        for name in CONTEXTS:
            k=targeted(name,i)
            yield Selection('B1','B1',k,'B1',STATE[i],MAIN,True)
            yield Selection('B3','B1',k,'B3','Proxy'+k,MAIN,True)
            yield Selection('B8','B1',k,'B8','Book'+k,MAIN,True)
        yield Selection('B1','B1',FULL[i],'B1',STATE[i],MAIN)
        yield Selection('B3','B1',FULL[i],'B3','Proxy'+FULL[i],MAIN)
        yield Selection('B8','B1',FULL[i],'B8','Book'+FULL[i],MAIN)
    for m in EVAL_MAPS:
        for k,r in [('GuardF',F0),('GuardS',S0),('GuardF','GuardS'),('Spatial','Multi')]:
            yield Selection('C3','C3real' if k=='GuardF' else 'C3local',k,'C3real' if r==F0 else 'C3local',r,m)
        for k,r in [('MapF',F0),('GuardMapF','GuardF')]:
            yield Selection('C7','C7',k,'C3real',r,m)
    # Fixed display slice. Both sets of 100 configurations remain available via inspect4.
    for g in [0,1,8,16,24]:
        shard='C5'+str((g+3)//4)
        for m in fieldkeys(g):
            for k,r in [('GuardS',S0),('Spatial','Multi')]:
                yield Selection('C5',shard,k,shard,r,m)
    for m in EVAL_MAPS:
        for r in (S1,'Resource'):
            yield Selection('C10','C10','Route','C10',r,m)
    for g in [0,1,8,16,24]:
        shard='C11'+str((g+3)//4)
        for m in keys11(g):
            for r in (S1,'Resource'):
                yield Selection('C11',shard,'Route',shard,r,m)

def index(stages,episode=None,keys=None):
    stack=defaultdict(dict)
    for stage in sorted(stages):
        for x in records(P/stage/'derived','games'):
            if episode is not None and x['episode']!=episode:continue
            if keys is not None and (stage,x['label'],x['profile']) not in keys:continue
            v=stack[stage,x['label'],x['profile']]
            ep=x['episode']
            need(ep not in v,'unique episode')
            v[ep]=[int(x['result']),x['digest'],x['block'],x['job'],int(x['invocations']),int(x['tokens'])]
    return stack

def select(spec,stack):
    a=stack[spec.left,spec.actor,spec.map];b=stack[spec.right,spec.control,spec.map]
    need(a and a.keys()==b.keys(),'complete display pair')
    groups=defaultdict(list)
    for ep,x in a.items():
        y=b[ep]
        if spec.exposure and not x[4]:continue
        d=int(x[0]==1)-int(y[0]==1)
        category='gain' if d>0 else 'loss' if d<0 else 'equal' if x[1]==y[1] else 'changed'
        groups[category].append(ep)
    if spec.stage=='A10':
        ep='s17_1033030_0_p16d90_Model_Shield_5'
        need(ep in groups['equal'],'recorded corner case')
        return [dict(stage=spec.stage,label=spec.actor,ref=spec.control,profile=spec.map,episode=ep,
              reason='edge',pool=1,total=len(a),exposed=len(a),sides=[(spec.left,ep,*a[ep]),(spec.right,ep,*b[ep])])]
    result=[]
    for direction in ('gain','loss','changed','equal'):
        if not groups[direction] or len(result)>=2:continue
        chosen=min(groups[direction],key=lambda ep:keyhash('illustrate-v1',*spec,ep))
        if spec.stage=='A2' and direction in ['gain','loss']:
            chosen=f"s17_{1030202 if direction=='gain' else 1030205}_1_p16d90_Model_Shield_15"
            need(chosen in groups[direction],'reported example')
        result.append(dict(stage=spec.stage,label=spec.actor,ref=spec.control,profile=spec.map,episode=chosen,
            reason=direction,pool=len(groups[direction]),total=len(a),exposed=sum(map(len,groups.values())),
            sides=[(name,chosen,*v[chosen]) for name,v in [(spec.left,a),(spec.right,b)]]))
    return result

def call(row,x):
    q=x['query'];r=x['reply']
    rowint(row,'id snap receive activation closed withdrawn opportunity')
    require_equal((row['episode'],row['id'],row['snap'],row['tag']),(q['episode'],q['request_id'],q['snapshot_tick'],r['tag']),'trace call')
    f=wireinput(q)
    item={k:row[k] for k in ('id','tag','snap','receive','activation','withdrawn','opportunity','admission','resolution','closed')}
    if 'guard_percent' in q:
        item['cover']={name:int(q[name]) for name in ('guard_percent','live_count','nearest_charge','blue_shelter','red_shelter','toward','radial')}
    if r.get('probes'):
        msg=[w['messages'] for w in x['wire']]
        require_equal([w[0]['content'] for w in msg],[probe_system(j) for j in range(5)],'five system questions')
        require_equal(len({w[1]['content'] for w in msg}),1,'shared observation')
        item.update(question=msg[0][1]['content'],answers=[v['raw'] for v in r['probes']])
    return dict(**item,source=r.get('source',r['backend']),obs=f[0].tolist(),mode=context(f[0]),rule=TAGS[int(prior(f,None,'State').argmax())],
        probes=[round(v['value'],6) for v in r.get('probes',[])],values=[round(v,7) for v in r.get('ranks',[])],
        tokens=r['prompt_tokens']+r['completion_tokens'])

def retrieve(folder,epkeys):
    src=P/folder;unit=src/'original'
    steps={ep:v for ep,v in seq(unit,'steps') if ep in epkeys}
    replies=defaultdict(list)
    with raw(src/'rpc.jsonl') as f:
        for line in f:
            r=json.loads(line)
            ep=r['query']['episode']
            if ep in epkeys:replies[ep].append(r)
    actions={ep:[call(x,r) for x,r in zip(cs,replies[ep],strict=True)] for ep,cs in seq(unit,'calls') if ep in epkeys}
    wanted={x[m] for group in steps.values() for x in group for m in ['pre','post']}
    raw_s={r['sid']:r for r in records(unit,'states') if r['sid'] in wanted}
    require_equal(wanted,set(raw_s),'physical snapshots')
    def state(sid):
        t=raw_s[sid];h=list(map(float,t['pawns'].split()))
        need(len(h)==30,'ten pawns')
        return dict(t=int(t['tick']),p=[round(u,5) for u in h],c=float(t['control']),q=list(map(int,t['pads'].split())),d=t['trace'])
    packed={}
    for ep,(result,digest,block,job,inv,tokens) in epkeys.items():
        v=steps[ep];z=[state(x['pre']) for x in v]+[state(v[-1]['post'])]
        for q,x in zip(z,v):
            q.update(a=x['actions'],tag=x['tag'],source=x['source'],owner=int(x['owner']),micro=int(x['micro']),
                     urgent=x['emergency'],mode=x['mode'])
        require_equal((z[-1]['d'],sum(c['tokens'] for c in actions[ep]),sum(len(c['probes']) for c in actions[ep])),
                     (digest,tokens,inv),'selected totals')
        require_equal([u['t'] for u in z],list(range(0,len(z)*5,5)),'frame cadence')
        packed[ep]=dict(outcome=result,tokens=tokens,invocations=inv,origin=folder.as_posix(),states=z,calls=actions[ep])
    return packed

def cases(groups):
    specs=[z for z in scopes() if z.stage in groups]
    keep={(stage,key,z.map) for z in specs for stage,key in [(z.left,z.actor),(z.right,z.control)]}
    stack=index({v[0] for v in keep},keys=keep)
    chosen=[t for z in specs for t in select(z,stack)]
    del stack
    return pack(groups,chosen)

def pack(groups,chosen):
    used=sorted(set(x['profile'] for x in chosen))
    if any('Field' in k for k in used):register5()
    if any('Range' in k for k in used):register11()
    by=defaultdict(dict)
    for x in chosen:
        for name,ep,result,digest,block,job,n,tok in x['sides']:
            by[Path(name)/block/job][ep]=(result,digest,block,job,n,tok)
    loaded={k:retrieve(k,v) for k,v in sorted(by.items())}
    for x in chosen:
        ep=x['episode'];seed,scene,enemy,m,_,_,lag=ep.split('_')
        sides=[loaded[Path(name)/block/job][ep] for name,_,_,_,block,job,_,_ in x['sides']]
        for label,side in zip((x['label'],x['ref']),sides):
            for c in side['calls']:
                if 'cover' not in c:continue
                z=c['cover'];active=sum(1 for k in side['states'][c['snap']//5]['q'] if k>0)
                require_equal((z['live_count'],z['guard_percent']),(active,100-resources(m)[1]),'source state and cover')
                if label=='Route':
                    require_equal(c['source'],'Resource' if active and z['guard_percent']>=20 else 'Plus','case route')
        p,q=[a['states'] for a in sides]
        require_equal((p[0]['p'],p[0]['q']),(q[0]['p'],q[0]['q']),'same start')
        first=next((a['t'] for a,b in zip(p,q) if a.get('a')!=b.get('a')),-1)
        split=next((a['t'] for a,b in zip(p,q) if a['d']!=b['d']),-1)
        if x['stage']=='A10':
            require_equal((first,split,p[24]['a'],q[24]['a'],p[25]['d']),(120,-1,'00003','00004','7c27752223a21ba1'),'edge case')
        need(split<0 or 0<=first<split,'physical order')
        x.update(sides=sides,first=first,split=split,scene=int(scene),seed=int(seed[1:]),lag=int(lag),
             opponent=OPP[int(enemy)],key=keyhash(x['stage'],x['label'],x['ref'],ep))
    require_equal(len(set(x['key'] for x in chosen)),len(chosen),'distinct illustrations')
    return dict(groups=groups,postures=TAGS,systems=[probe_system(i) for i in range(5)],profiles={m:dict(sites=sites(m).tolist(),damage=resources(m)[1]) for m in used},
                examples=chosen)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path)
    p.add_argument('--groups',nargs='+',default=list(dict.fromkeys(x.stage for x in scopes())))
    a=p.parse_args();out=fresh(a.out);data=cases(a.groups);write(out/'cases.json',data)
    print('LINKED',len(data['examples']),now())
