"""R1. Project one visible-state shortcut on fixed P1b histories. Does not call the server."""
from economy import *

def reference():
    d=D/'P1b'
    require_equal(load(d/'schedule.json'),design1(),'same development games')
    events={(r['episode'],int(r['id'])):r for r in records(d/'derived','events') if r['label']=='Fusion'}
    data=[]
    for task in design1():
        if task['kind']!='Fusion':continue
        for r in lines(d/location(task)/'rpc.jsonl')[2:]:
            q=r['query'];ans=r['reply'];k=q['episode'],q['request_id']
            e=events.pop(k)
            require_equal((ans['tag'],signature(r['wire']),q['snapshot_tick']),(e['tag'],e['prompt_key'],int(e['snap'])),'recorded questions')
            a,b,n,_=cost(r)
            require_equal((a+b,n),(int(e['tokens']),5),'cost')
            data.append((e,q,ans,r['wire']))
    need(not events and len(data)==5140 and len({q['episode'] for _,q,_,_ in data})==864,'scope')
    return data

def assess(out):
    m=Models();data=reference()
    obs=np.asarray([wireinput(q)[0] for _,q,_,_ in data])
    probe=np.asarray([[p['value'] for p in r['probes']] for _,_,r,_ in data])
    tab,delta=m.panel(obs,probe)
    prior={(e['episode'],e['id'],e['label']):e for e in records(D/'P1b/derived','projections') if e['label'] in ('Route65','Student')}
    rows=[]
    for i,(e,q,r,_) in enumerate(data):
        tag=POSTURES[tab['Fusion'][0][i]]
        require_equal(tag,e['tag'],'teacher')
        for k in ['Route65','Student']:
            z=prior.pop((e['episode'],e['id'],k))
            require_equal((POSTURES[tab[k][0][i]],int(tab[k][1][i])),(z['alternative'],int(z['projected_invocations'])),'matched replay')
        u,v=int(q['blue_alive']),int(q['red_alive'])
        student=POSTURES[tab['Student'][0][i]]
        baseline=POSTURES[tab['Route65'][0][i]]
        calls=int(tab['Route65'][1][i])
        skip=calls>0 and min(u,v)==1
        new=student if skip else baseline
        before=int(e['tokens']) if calls else 0
        rows.append(dict(**{f:e[f] for f in ('scene','seed','opponent','lag','episode','id','snap','tag','resolution')},
                     blue=u,red=v,route=baseline,student=student,selected=new,skipped=int(skip),used=int(e['executed']),
                     before=calls,after=0 if skip else calls,tokens_before=before,tokens_after=0 if skip else before,
                     matched=int(baseline==tag),same=int(new==tag),changed=int(new!=baseline)))
    need(not prior,'reference projections exhausted')
    def summarize_rows(z):
        def total(f):return sum(x[f] for x in z)
        t=total('tokens_before');paid=total('before')
        return dict(n=len(z),held=total('skipped'),held_used=sum(x['skipped']*x['used'] for x in z),
              changed=total('changed'),changed_used=sum(x['changed']*x['used'] for x in z),
              before=paid,after=total('after'),tokens_before=t,tokens_after=total('tokens_after'),
              saving=1-total('tokens_after')/t if t else None,before_correct=total('matched'),
              correct=total('same'),agreement=total('same')/len(z))
    table(out/'requests.csv',rows)
    aggregate(out,'scope',rows,summarize_rows,{'_lag':'lag','_status':'resolution','_lag_status':'lag resolution'})
    overall=summarize_rows(rows);low=min(x['agreement'] for x in summarize(rows,['lag'],summarize_rows))
    result=dict(overall=overall,min_lag=low,passed=bool(overall['agreement']>=.985 and low>=.97 and overall['saving']>=.05))
    print('R1 fixed-history screen',result)
    write(out/'decision.json',result)

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('out');parser.add_argument('--keep',action='store_true')
    args=parser.parse_args();folder=fresh(args.out);assess(folder)
    if args.keep:savearchive(folder,D/'R1/derived')
    equivalent(folder,D/'R1/derived')
