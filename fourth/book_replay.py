"""B8. Reconstruct B1 answers from A1 records and actual novel queries, and replay them in Unity."""
from book4 import *
from playback4 import FILES,settings,DECISION

DEST=P/'B8reuse'
BASE=P/'B1'

def swap(event,arm,db):
    q=event['query'];r=event['reply']
    for k in ('episode','request_id','snapshot_tick'):require_equal(q[k],r[k],'reply identity')
    o=wireinput(q);gate=context(o[0]);c=branches()[arm]
    eligible=access(c,gate)=='Fusion'
    tag=TAGS[pick(predict(db['State'],o,None)+c['bonus']*prior(o,None,'State'))[0]]
    route,v,k,_=lookup_rule(q,c,db)
    if eligible:
        if route=='Unseen':
            # The only route using current scores. Never augment the dictionary across B1.
            a=np.array([[p['value'] for p in r['probes']]],dtype=float)
            v=(predict(db['Fusion'],o,a)+c['bonus']*prior(o,None,'State'))[0]
            k=int(pick(v[None,:])[0])
        else:require_equal(route,'Stored','hit')
        # The comparison below is strictly after both the rank vector and the decision are fixed.
        require_equal(len(r['probes']),5,'paid questions')
        if route=='Stored':
            require_equal([p['value'] for p in r['probes']],db['Rows'][observation(q)],'same scores as A1')
        require_equal([b['messages'][0]['content'] for b in event['wire']],db['Systems'],'system texts')
        require_equal([b['messages'][1]['content'] for b in event['wire']],[observation(q)]*5,'user texts')
    else:
        no_generation(event);require_equal(route,'Outside','no call')
    require_equal(TAGS[k],r['tag'],'reconstructed decision')
    need(not event['error'] and len(r['ranks'])==5 and np.max(abs(v-r['ranks']))<1e-9,'identical five calibrated scores')
    return dict(episode=q['episode'],id=q['request_id'],tick=q['snapshot_tick'],tag=TAGS[k]),dict(
        label=arm,context=gate,first=int(q['snapshot_tick']==0),route=route,requests=1,
        calls=5*int(eligible),tokens=r['prompt_tokens']+r['completion_tokens'],changed=int(tag!=TAGS[k]))

def replay(job):
    root,t,db,where,live=job
    uid=location(t);src=root/uid;ref=src/'original';out=where/uid
    z=load(src/'plan.json')
    require_equal({k:z[k] for k in t},t,'plan')
    require_equal((z['clock'],z['wire'],z['arms'],z['selectors']),('controlled','shared',['Shield'],['Model']),'protocol')
    answers=[];rows=[]
    for x in lines(src/'rpc.jsonl')[2:]:
        answer,item=swap(x,t['kind'],db);answers.append(answer);rows.append(item)
    answers_path=out.parent/(out.name+'-answers.csv')
    table(answers_path,answers)
    manifest=load(src/'replay/identical.json')
    require_equal(manifest,{k:normhash(ref/(k+'.csv')) for k in FILES},'B1 receipt')
    args=('run',z['start'],z['n'],z['seed'])
    if live:
        play(out,*args,binary=DECISION,wire='shared',replies=answers_path.resolve(),**settings(z))
        require_equal(compare(ref,out,FILES),manifest,'replacement playback')
        require_equal(player_meta(out,'run',z['seed'],z['start'],z['n'])['assembly'],z['assembly'],'same assembly')
    n=load(src/'done.json')['n'];require_equal(n,size_k(t),'games')
    receipt=dict(job=uid.as_posix(),label=t['kind'],games=n,requests=len(rows),assembly=z['assembly'],
         packet=normhash(src/'rpc.jsonl'),answers=normhash(answers_path),**{k+'_sha':manifest[k] for k in FILES})
    return receipt,rows

def volume(rows):
    d={k:sum(x[k] for x in rows) for k in ('requests','calls','tokens','changed')}
    for pre,choice in [('old','Stored'),('new','Unseen')]:
        items=[x for x in rows if x['route']==choice]
        d.update({pre+'_'+k:sum(x[k] for x in items) for k in ('requests','calls','tokens','changed')})
    require_equal([d['new_'+k]+d['old_'+k] for k in ('calls','tokens','changed')],[d[k] for k in ('calls','tokens','changed')],'cost')
    return d

def run(out,workers,first,live,keep):
    need(1<=workers<=6 and (not keep or (live and not first and not DEST.exists())),'preserve only full live check')
    db=load(INDEX/'index.json')
    require_equal(db['Systems'],[probe_system(i) for i in range(5)],'five questions')
    require_equal(load(INDEX/'receipt.json')['model'],REV,'fixed model')
    root=P/'A1' if first else BASE
    tasks=[t for t in load(root/'schedule.json') if t['kind'] in branches()]
    if first:tasks=tasks[:2]
    else:require_equal(tasks,[x for x in plan() if x['kind'] in branches()],'entire real panel')
    jobs=[(root,t,db,out/'scratch',live) for t in tasks]
    log=[];events=[];save=out/'derived';begin=now()
    for i in range(0,len(jobs),workers*6):
        for info,v in threads(replay,jobs[i:i+workers*6],workers):log.append(info);events+=v
        print('B8 REUSE',len(log),len(jobs),now(),flush=True)
    table(save/'jobs.csv',log)
    aggregate(save,'volume',events,volume,{'':'label','_part':'label context first','_context':'context first','_full':'context label'})
    d=volume(events);d.update(games=sum(r['games'] for r in log),jobs=len(log),index=normhash(INDEX/'index.json'),
            index_bytes=len((INDEX/'index.json').read_bytes().replace(b'\r\n',b'\n')),revision=REV,ledger=normhash(save/'jobs.csv'))
    if first:
        require_equal((d['new_calls'],d['old_calls']),(0,d['calls']),'A1 all present')
    else:
        require_equal((d['jobs'],d['games']),(1008,48384),'B1 real arms')
        need(d['new_calls']>0 and d['old_calls']>0,'both routes seen')
    write(save/'total.json',d)
    if keep:write(save/'timing.json',dict(start=begin,stop=now(),workers=workers))
    elif not first:write(save/'timing.json',load(DEST/'timing.json'))
    if not first:release(save,DEST,keep)
    print('CHECKED REUSE',d,'live' if live else 'offline',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--first',action='store_true')
    p.add_argument('--live',action='store_true');p.add_argument('--workers',type=int,default=2)
    p.add_argument('--keep',action='store_true')
    a=p.parse_args();run(fresh(a.out),a.workers,a.first,a.live,a.keep)
