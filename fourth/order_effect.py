"""A4x, exploratory. Split fixed-history utility into the action mix and alignment to time.
The hypothetical swap uses the exact expectation over all permutations within each episode.
This expectation neither simulates closed loops nor gives counterfactual intervened histories.
"""
from score_report import *
import itertools
TARGET=P/'A4order'
CONSTANTS=TAGS+('Dynamic',)
PAIRS=[(a,'v9e') for a in (PAIR,S0,S1,F0,F1,'Rule')]+[(S0,PAIR),(S1,S0),(F0,S0),(F1,S1)]
FIELDS=['mix','timing','value','mix_win','timing_win','win']

def permuted(rows,truth):
    z=matrices(truth,['u_'+k for k in TAGS+('Rule',)])
    w=matrices(truth,['win_'+k for k in TAGS+('Rule',)])
    best=z[:,:5].max(axis=1)
    need(np.isfinite(z).all() and np.isfinite(w).all(),'finite utilities')
    n=len(rows)
    for label in METHODS+CONSTANTS:
        if label in CONSTANTS:
            act=[CONSTANTS.index(label)]*n
        else:
            act=[TAGS.index(r[label]) for r in rows]
            for i,a in enumerate(act):
                need(abs(best[i]-z[i,a]-float(rows[i][label+'_loss']))<1e-9,'utility recovery')
                need(w[i,a]==float(rows[i][label+'_win']),'win recovery')
        val,win=(float(u[range(n),act].mean()) for u in (z,w))
        mix,mwin=(float(u[:,act].mean()) for u in (z,w))
        a=rows[0]
        yield dict(scene=int(a['scene']),episode=a['episode'],label=label,n=n,
          push=act.count(1),hold=act.count(3),varied=int(len(set(act))>1),value=val,win=win,
          mix=mix,mix_win=mwin,timing=val-mix,timing_win=win-mwin,regret=float(best.mean())-val)

def run(out):
    m=[];pairs=[]
    old=list(records(D/'N2h/derived','potential'))
    for stage,host,src in [('Z',F0,records(DEST/'derived','potential')),('N2','v9e',old),('N2',F0,old)]:
        key=stage+'-'+host
        cases=list(records(BASE,key))
        observed=[x for x in src if int(x['usable']) and (stage=='Z' or x['split']==host)]
        truth={x['case_id']:x for x in observed}
        need(len(cases)==len(truth)==len(observed) and set(truth)=={x['case_id'] for x in cases},'unique')
        games=grouped(cases,['episode'])
        need(len(games)==2304,'episode coverage')
        data=[]
        checks=0
        for (ep,),rows in games.items():
            ref=[truth[r['case_id']] for r in rows]
            need(all(a['episode']==ep and a['id']==r['id'] for a,r in zip(ref,rows)),'id matching')
            stats=list(permuted(rows,ref))
            if checks<5 and 2<=len(rows)<=6:
                for s in stats[:len(METHODS)]:
                    for field,k in [('mix','u_'),('mix_win','win_')]:
                        values=[sum(float(q[k+tag]) for q,tag in zip(ref,v))/len(rows)
                                for v in itertools.permutations([r[s['label']] for r in rows])]
                        need(abs(mean(values)-s[field])<1e-10,'exact enumeration')
                checks+=1
            data.extend(stats)
        need(checks==5,'enumeration tests')
        table(out/(key+'-episodes.csv'),data)
        ctx=dict(stage=stage,host=host)
        by=grouped(data,['label'])
        for (name,),v in by.items():
            a=dict(**ctx,label=name,games=len(v),events=len(cases),varied=sum(x['varied'] for x in v))
            for k in ['push','hold']:a[k]=sum(x[k] for x in v)
            for k in FIELDS+['regret']:a[k]=mean(x[k] for x in v)
            if name in CONSTANTS:
                need(abs(a['timing'])<1e-10 and abs(a['timing_win'])<1e-10,'constant never times')
            m.append(a)
        for x,y in PAIRS+[(k,'Push') for k in METHODS]:
            a=dict(**ctx,label=x,ref=y)
            u,v=by[x,],by[y,]
            need([i['episode'] for i in u]==[i['episode'] for i in v],'episode pairs')
            for k in FIELDS:
                d=defaultdict(list)
                for i,j in zip(u,v):d[i['scene']].append(i[k]-j[k])
                need(len(d)==64 and set(map(len,d.values()))=={36},'clusters')
                est=estimate([mean(e) for _,e in sorted(d.items())])
                for f in ('delta','lo','hi'):a[k+'_'+f]=est[f]
            for suffix,f in [('', 'value'),('_win','win')]:
                need(abs(a['mix'+suffix+'_delta']+a['timing'+suffix+'_delta']-a[f+'_delta'])<1e-10,'sum')
            pairs.append(a)
    table(out/'means.csv',m)
    table(out/'contrasts.csv',pairs)
    print('tables',len(m),len(pairs),'verified against enumeration',flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    run(out);release(out,TARGET,a.keep)
    print('COMPLETE',now(),flush=True)
