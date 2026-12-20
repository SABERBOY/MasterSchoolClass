"""Post-hoc raw R3 checks. Keep individual changed actions and all late and terminal observations."""
from fan3 import *
from fan_report import COMPARISONS
from hashlib import sha256

def wirekey(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def cases(out):
    d=WALL/'derived'
    games={(x['kind'],x['episode']):x for x in records(d,'games') if x['mode']=='original'}
    tickets={(x['kind'],x['episode'],int(x['id'])):x for x in records(d,'events') if x['mode']=='original'}
    data={};steps={};used=set();frames=[];charges=[];examples=[]
    for t in sequence():
        p=WALL/location(t);k=t['kind']
        for r in records(p/'original','frames'):
            if float(r['delta_ms'])>33:
                frames.append(dict(kind=k,batch=t['order'],scene=t['start'],seed=t['seed'],**r))
        for r in records(p/'original','steps'):
            key=k,r['episode'],int(r['tick'])
            need(key not in steps,'unique step')
            steps[key]=r
        for x,c in zip(lines(p/'rpc.jsonl')[3:],records(p/'original','calls'),strict=True):
            q=x['query'];r=x['reply'];ep=c['episode'];key=k,ep,int(c['id'])
            require_equal((ep,int(c['id']),int(c['snap']),c['tag']),
                          (q['episode'],q['request_id'],q['snapshot_tick'],r['tag']),'ticket')
            need(key not in data,'unique reply')
            data[key]=x
            e=tickets[key];g=games[k,ep]
            require_equal((c['receive'],c['resolution'],c['admission']),(e['receive'],e['resolution'],e['admission']),'call log')
            require_equal(int(e['tokens']),r['prompt_tokens']+r['completion_tokens'],'cost')
            step_count=int(g['ticks'])-int(c['snap'])
            if int(c['receive'])<0:
                need(c['resolution']=='ended' and int(c['activation'])==-1,'terminal marker')
                need((k,ep,int(g['ticks'])) not in steps,'no decision at terminal tick')
            charges.append(dict(kind=k,batch=t['order'],episode=ep,scene=g['scene'],opponent=g['opponent'],seed=g['seed'],
                request=int(c['id']),snap=int(c['snap']),end=int(g['ticks']),remaining=step_count,receive=int(c['receive']),
                source=r['source'],tag=c['tag'],resolution=c['resolution'],executed=int(c['activation'])>=0,
                tokens=int(e['tokens']),elapsed_ms=float(e['elapsed_rpc_ms'])))
    require_equal(set(data),set(tickets),'one receipt per request')
    require_equal(len(steps),load(d/'summary.json')['decisions'],'decisions')
    # Do not infer feasibility of a skip from knowledge of the future terminal tick.
    def costrows(rows):
        return dict(n=len(rows),tokens=sum(q['tokens'] for q in rows),final_step=sum(q['remaining']==5 for q in rows),
                    delivered=sum(q['receive']>=0 for q in rows),executed=sum(q['executed'] for q in rows),
                    slow=sum(q['elapsed_ms']>500 for q in rows))
    table(out/'resolution.csv',summarize(charges,['kind','source','resolution'],costrows))
    table(out/'unused.csv',[x for x in charges if not x['executed']])
    table(out/'long_frames.csv',frames)
    paths={(r['kind'],r['episode']):r for r in records(d,'paths')}
    changes=[];probes=[]
    for r in records(d,'common'):
        pair=r['kind'];ep=r['episode'];new,base=pair.split('-')
        ident=int(r['id']);v=paths[pair,ep];index=(pair,ep,ident)
        need(index not in used,'common prefix');used.add(index)
        oldkey=(base,ep,ident);newkey=(new,ep,ident)
        a,b=[data[key] for key in (oldkey,newkey)]
        require_equal(a['query'],b['query'],'same state')
        require_equal(a['wire'],b['wire'],'same wire content')
        t,u=a['reply'],b['reply']
        pay=t['source']=='Full'
        ab=list(zip(t.get('probes',[]),u.get('probes',[]),strict=True))
        require_equal(len(ab),5 if pay else 0,'five or none')
        delta=[abs(x['value']-y['value']) for x,y in ab]
        row=dict(contrast=pair,episode=ep,id=ident,paid=int(pay),wire=wirekey(a['wire']) if pay else '',
            changed_values=sum(z!=0 for z in delta),max_delta=max(delta,default=0),
            changed_votes=sum(x['raw']!=y['raw'] for x,y in ab),
            original=int(pay and t['original']!=u['original']),choice=int(t['tag']!=u['tag']),
            arrival=int(tickets[oldkey]['receive']!=tickets[newkey]['receive']))
        require_equal((row['arrival'],row['choice']),(int(r['delivery_changed']),int(r['selection_changed'])),'change flags')
        if pay:
            probes.append(row)
        if row['arrival'] or row['choice']:
            require_equal(int(v['common']),ident,'stop rule')
            action=int(v['action'])
            detail=dict(**row,scene=r['scene'],seed=r['seed'],opponent=r['opponent'],snap=int(r['snap']),action=action,
                        split=int(v['split']),same=int(v['same']))
            for h,key in [('old',oldkey),('new',newkey)]:
                x=data[key]['reply'];ev=tickets[key];g=games[key[:2]];s=steps.get((*key[:2],action))
                ranks=x.get('ranks',[])
                top=sorted(ranks,reverse=True)
                if ranks:require_equal(POSTURES[ranks.index(top[0])],x['tag'],'selection')
                numbers=dict(original=x.get('original',''),choice=x['tag'],elapsed_ms=float(ev['elapsed_rpc_ms']),
                    receive=int(ev['receive']),resolution=ev['resolution'],actions=s['actions'] if s else '',
                    origin=s['source'] if s else '',posture=s['tag'] if s else '',win=int(g['win']),
                    ticks=int(g['ticks']),tokens=int(g['tokens']),gap=top[0]-top[1] if ranks else None)
                detail.update({h+'_'+name:value for name,value in numbers.items()})
                for i,y in enumerate(x.get('probes',[])):
                    changes.append(dict(contrast=pair,episode=ep,id=ident,method=key[0],candidate=y['tag'],
                        answer=y['raw'],value=y['value'],rank=ranks[i],chosen=y['tag']==x['tag']))
            examples.append(detail)
    table(out/'differences.csv',examples)
    table(out/'values.csv',changes)
    def calc(rows):
        return dict(paid=len(rows),unique_questions=len({r['wire'] for r in rows}),probes=5*len(rows),
                 changed_values=sum(r['changed_values'] for r in rows),max_delta=max(r['max_delta'] for r in rows),
                 any_changed=sum(r['changed_values']>0 for r in rows),changed_votes=sum(r['changed_votes'] for r in rows),
                 original=sum(r['original'] for r in rows),choice=sum(r['choice'] for r in rows),
                 distinct_choice_inputs=len({r['wire'] for r in rows if r['choice']}),arrival=sum(r['arrival'] for r in rows))
    table(out/'pair_values.csv',summarize(probes,['contrast'],calc))
    for k in NAMES:
        settled=[x for x in charges if x['kind']==k]
        timing,=[r for r in records(d,'timing') if r['mode']=='original' and r['kind']==k]
        require_equal(sum(r['kind']==k for r in frames),int(timing['frame_over_33']),'frame tail')
        require_equal((len(settled),sum(x['tokens'] for x in settled)),(int(timing['issued']),int(timing['tokens'])),'charges')
    require_equal(len(used),sum(int(g['common']) for g in paths.values()),'all paired records')
    print('cases',len(examples),'joint receipts',len(used),'long frames',len(frames),'requests',len(charges))

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out);dest=D/'fan_cases'
    cases(out)
    if a.keep:
        need(not dest.exists(),'publish once')
        savearchive(out,dest)
    equivalent(out,dest)
