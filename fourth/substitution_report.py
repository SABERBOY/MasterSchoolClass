"""B3. Compare the same fitted fusion conditional with direct substitutions, at matching inputs."""
from substitution import *
from b_report import TARGET as B1,decision_table
from b_branches import DEST as B2,compared
from choice import view,first_change,paths_info
from effects import clusters,diff
from teacher_audit import joined
from itertools import groupby

JOIN=P/'B3joint'
PAIRS=[(actual(k),k) for k in cells()]

def partial(root,labels):
    pairs=defaultdict(list)
    for r in records(root/'derived','events'):
        if r['label'] not in labels:continue
        q={k:r[k] for k in ('hash','admission','snap_rule','tag','source','prompt_key','score_key')}
        q.update({k:int(r[k]) for k in ('snap','receive','invocations','id')})
        pairs[r['label'],r['episode']].append(q)
    return pairs

def path_table(out,rows):
    tickets=partial(B1,{x for x,y in PAIRS});tickets.update(partial(PANEL,set(cells())))
    idx={(r['label'],r['episode']):r for r in rows}
    need(len(tickets)==len(idx)==len(rows),'game alignment')
    for (name,ep),r in idx.items():
        r.update(arm='Shield',block=ep.split('_')[1])
    source=plan()
    for t in tasks():
        k=t['kind'];a=actual(k);control=cells()[k]['choice']
        paths={};rpc={}
        refs=[z for z in source if z['kind']==a and z['seed']==t['seed'] and t['start']<=z['start']<t['start']+t['n']]
        require_equal(len(refs),4,'equivalent smaller blocks')
        for root,v in [(PANEL,t)]+[(B1,z) for z in refs]:
            u=root/location(v);name=v['kind']
            for ep,w in view(u/'original').items():paths[name,ep]=w
            for z in lines(u/'rpc.jsonl')[2:]:
                q=z['query'];key=(name,q['episode'],q['request_id'])
                need(key not in rpc,'no duplicate')
                rpc[key]=q
        require_equal(len(paths),384,'two complete conditions')
        for name,ep in paths:
            if name!=k:continue
            x,y=idx[a,ep],idx[k,ep]
            require_equal(x['layout'],y['layout'],'initial positions')
            left=tickets[a,ep];right=tickets[k,ep]
            threshold=next((u['id'] for u in left if u['invocations']),0)
            use=next((u['id'] for u in right if u['source']==control),0)
            require_equal(threshold,use,'first eligibility')
            limit=threshold or len(left)
            if not threshold:require_equal(len(right),len(left),'unexposed')
            for i in range(1,limit+1):
                require_equal(rpc[a,ep,i],rpc[k,ep,i],'same initial public observation')
                if i!=threshold:require_equal(left[i-1]['tag'],right[i-1]['tag'],'not yet treated')
            e=first_change(x,y,paths,tickets)
            need(threshold or e['identical']==1,'unchanged without exposure')
            changed=int(bool(threshold) and left[threshold-1]['tag']!=right[threshold-1]['tag'])
            if changed:require_equal(e['first_tag'],left[threshold-1]['snap'],'first change')
            yield dict(**e,entered=int(bool(threshold)),first_different=changed,first_request=threshold,
                       paid=sum(u['invocations']==5 for u in left))

def closed(out):
    rows=[z for z in joined(B1) if z['label'] in {k for k,b in PAIRS}]+list(joined(PANEL))
    require_equal(len(rows),N_SCENES*36*42,'14 real and 28 replacements')
    check_layout(rows,N_SCENES)
    paths=list(path_table(out,rows))
    require_equal(len(paths),28*3456,'alignment')
    table(out/'paths.csv',paths)
    def summary(v):
        return dict(**paths_info(v),entered=sum(x['entered'] for x in v),
             first_different=sum(x['first_different'] for x in v),queries=sum(x['paid'] for x in v))
    aggregate(out,'divergence',paths,summary,{'':'label ref','_lag':'label ref lag'})
    table(out/'outcomes.csv',contrasts(rows,PAIRS))
    tests=[]
    for k,b in PAIRS:
        v=diff(clusters(matched(rows,k,b),'win'))
        tests.append(dict(label=k,ref=b,metric='win',unit='scene',test='Wilcoxon',**estimate(v)))
    decision_table(out,'tests',tests)
    print('checked 28 tests, paired',len(paths),now(),flush=True)

def probes(out):
    m=load(HERE/'heads.json');limits=load(HERE/'limits.json')
    lo=np.array(limits['lower']);hi=np.array(limits['upper'])
    score_rows=[];pairs=[]
    # All real paid requests from the target groups, not just decisions that were accepted.
    for t in plan():
        k=t['kind'];arm=arms()[k]
        if arm['choice'] not in ('Select','Fusion'):continue
        events=[x for x in lines(B1/location(t)/'rpc.jsonl')[2:] if x['reply'].get('probes')]
        if not events:continue
        x=matrices([qfields(e['query']) for e in events],OBS)
        z=np.array([[q['value'] for q in e['reply']['probes']] for e in events])
        bonus=arm['bonus']*prior(x,None,'State')
        truth=pick(predict(m['Fusion'],x,z)+bonus)
        require_equal([TAGS[i] for i in truth],[e['reply']['tag'] for e in events],'factual readout')
        for how in WHICH:
            approx=replace(how,x,m);y=pick(predict(m['Fusion'],x,approx)+bonus)
            for i,e in enumerate(events):
                q=e['query']
                score_rows.append(dict(method=how,label=k,context=context(x[i]),bonus=int(bool(arm['bonus'])),
                  episode=q['episode'],id=q['request_id'],changed=int(truth[i]!=y[i]),ape=float(np.mean(abs(approx[i]-z[i]))),
                  mse=float(np.mean((approx[i]-z[i])**2)),real_oob=int(np.sum((z[i]<lo)|(z[i]>hi))),
                  proxy_oob=int(np.sum((approx[i]<lo)|(approx[i]>hi))),
                  **{'outside_'+tag:int(not lo[j]<=approx[i,j]<=hi[j]) for j,tag in enumerate(TAGS)}))
    def diag(v):
        return dict(queries=len(v),changes=sum(x['changed'] for x in v),mae=mean(x['ape'] for x in v),
                    rmse=math.sqrt(mean(x['mse'] for x in v)),real_outside=sum(x['real_oob'] for x in v),
                    replacement_outside=sum(x['proxy_oob'] for x in v),
                    **{tag:sum(x['outside_'+tag] for x in v) for tag in TAGS})
    table(out/'errors.csv',score_rows)
    aggregate(out,'diagnostic',score_rows,diag,{'':'label context method','_overall':'method','_by_arm':'label method'})
    for (bonus,ctx),items in sorted(grouped(list(records(B2/'derived','potential')),['bonus','context']).items()):
        for q in items:
            for a in ['win','u','short','final']:
                for tag in TAGS:q[a+'_'+tag]=float(q[a+'_'+tag])
            q['usable']=int(q['usable']);q['scene']=int(q['scene'])
        x=matrices(items,OBS)
        for how in WHICH:
            v=pick(scoring(how,x,m)+.02*int(bonus)*prior(x,None,'State'))
            for r,a in zip(items,v):r[how+'_choice']=TAGS[a]
            pairs.append(dict(method=how,context=ctx,bonus=bonus,**compared(items,how)))
    require_equal(len(pairs),24,'B2 reuse')
    table(out/'first.csv',pairs)
    write(out/'info.json',dict(b1=normhash(B1/'derived/events.csv'),b2=normhash(B2/'derived/potential.csv'),
                 b3=normhash(PANEL/'derived/events.csv'),coefficients=normhash(HERE/'heads.json'),additional_branches=0))
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    closed(out);probes(out)
    release(out,JOIN,a.keep)
    print('COMPLETE B3 cross',now(),flush=True)
