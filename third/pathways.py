"""First divergence along a matched, still-shared world history."""
from lab3 import *
from effects import matched
from k_collect import location

def consistent(events):
    lookup={};counts=Counter();changed=[]
    for e in events:
        k=e['prompt_key']
        need(k and e['score_key'],'five probe comparison')
        val=e['tag'],e['score_key']
        if k not in lookup:
            lookup[k]=val,e;continue
        base,r=lookup[k]
        same=base==val;label=val[0]==base[0]
        counts['repeats']+=1;counts['label_change']+=int(not label);counts['score_change']+=int(not same)
        if not same and len(changed)<100:
            changed.append(dict(episode=e['episode'],id=e['id'],tag=e['tag'],first_episode=r['episode'],
                                first_id=r['id'],first_tag=r['tag'],prompt_key=k))
    return dict(total=len(events),unique=len(lookup),repeated=counts['repeats'],
            label_change=counts['label_change'],score_change=counts['score_change'],examples=changed)

def compare_pair(x,y,steps,calls,st):
    left=x['episode'];right=y['episode']
    a,b=steps[left],steps[right]
    lc,rc=calls[left],calls[right]
    get=lambda ee,f:{e[f]:e for e in ee if e[f]>=0}
    issue1,issue2=get(lc,'snap'),get(rc,'snap')
    arrival1,arrival2=get(lc,'receive'),get(rc,'receive')
    r=dict(episode=left,reference=right,profile=x['profile'],seed=x['seed'],opponent=x['opponent'],
           lag=x['lag'],scene=x['scene'],label=x['arm'],result=x['result'],ref_result=y['result'],
           gain=int(x['result']==1 and y['result']!=1),loss=int(x['result']!=1 and y['result']==1),
           diff=x['advantage']-y['advantage'],common=0,queries=0,same_input_different_tag=0,
           first_admission=-1,first_hold=-1,first_posture=-1,first_action=-1,first_split=-1,
           why='',reference_why='',request=-1,proposal='',reference_proposal='',at_action='',time_from_difference=-1,
           tag='',ref_tag='',source='',ref_source='',actions='',ref_actions='')
    for j,(l,h) in enumerate(zip(a,b)):
        t=j*5;r['common']+=1
        need(l['pre']==h['pre'] and l['micro']==h['micro'] and l['emergency']==h['emergency'],'divergence before split')
        need((t in arrival1)==(t in arrival2),'same receipt clock')
        if t in arrival1 and r['first_admission']<0:
            p,q=arrival1[t],arrival2[t]
            if p['admission']!=q['admission']:
                r.update(first_admission=t,why=p['admission'],reference_why=q['admission'],
                         request=p['id'],proposal=p['tag'],reference_proposal=q['tag'])
        if r['first_hold']<0 and l['owner']!=h['owner']:r['first_hold']=t
        if r['first_posture']<0 and int(l['micro']) and l['tag']!=h['tag']:r['first_posture']=t
        if r['first_action']<0 and l['actions']!=h['actions']:
            need(int(l['micro']) and l['tag']!=h['tag'],'deterministic actor')
            r.update(first_action=t,at_action='arrival' if t in arrival1 else 'later',tag=l['tag'],ref_tag=h['tag'],
                     source=l['source'],ref_source=h['source'],actions=l['actions'],ref_actions=h['actions'])
            if r['first_admission']>=0:r['time_from_difference']=t-r['first_admission']
        need((t in issue1)==(t in issue2),'same trigger clock')
        if t in issue1:
            p,q=issue1[t],issue2[t]
            require_equal(p['prompt_key'],q['prompt_key'],'same state v9e inputs')
            r['queries']+=1;r['same_input_different_tag']+=int(p['tag']!=q['tag'])
        if l['post']!=h['post']:
            need(st.trace[int(l['post'])]!=st.trace[int(h['post'])] and r['first_action']>=0,'state consequence')
            r['first_split']=t+5;break
    identical=x['digest']==y['digest']
    need(identical==(r['first_split']<0),'terminal relation')
    if identical:need(x['result']==y['result'] and len(a)==len(b),'terminal equality')
    r['changed_action']=int(r['first_action']>=0)
    r['changed_owner']=int(r['first_hold']>=0)
    r['trajectory_changed']=int(not identical)
    r['admission_changed']=int(r['first_admission']>=0)
    r['when']='unchanged' if not r['changed_action'] else 'opening' if r['first_action']==x['lag'] else 'later'
    return r

def pathsummary(rows):
    use=[x for x in rows if x['first_action']>=0]
    after=[x for x in use if x['time_from_difference']>=0]
    return dict(pairs=len(rows),**{k:sum(x[k] for x in rows) for k in
                ('queries','same_input_different_tag','admission_changed','changed_owner','changed_action','trajectory_changed','gain','loss')},
                only_owner=sum(x['changed_owner'] and not x['changed_action'] for x in rows),
                changed_posture=sum(r['first_posture']>=0 for r in rows),
                same_step=sum(x['time_from_difference']==0 for x in after),
                later=sum(x['time_from_difference']>0 for x in after),
                action_after_s=mean(x['time_from_difference']/10 for x in after) if after else None,
                advantage_delta=mean(x['diff'] for x in rows))

def pathways(out,src,design,games,events):
    out.mkdir(parents=True,exist_ok=True)
    write(out/'consistency.json',consistent(events))
    calls=defaultdict(list)
    for e in events:calls[e['episode']].append(e)
    blocks=grouped(games,['block','job'])
    rows=[]
    for t in design:
        path=src/location(t)/'original'
        st=Trace(path);steps=dict(seq(path,'steps'))
        grp=blocks[t['block'],t['job']]
        for a in sorted(set(t['arms'])-{'Watch'}):
            rows.extend(compare_pair(x,y,steps,calls,st) for x,y in matched(grp,a,'Watch'))
    table(out/'paths.csv',rows)
    aggregate(out,'divergence',rows,pathsummary,{'':'profile label','_lag':'profile label lag','_admission':'profile label reference_why why','_timing':'profile label when'})
    return rows
