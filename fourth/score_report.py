"""A4. Decompose observed decision quality on three hosts, then read old closed loops separately."""
from a_score import *
from effects import paired_block
from batch3 import signature
BASE=P/'A4measures'
METRICS='loss best win short final'.split()

def history(rows,model,cuts,host):
    rs=[x for x in rows if int(x['usable'])]
    x=matrices(rs,OBS);z=matrices(rs,SCORES)
    m=factorial(x,z)
    u=matrices(rs,['u_'+t for t in TAGS]);win=matrices(rs,['win_'+t for t in TAGS])
    short=matrices(rs,['short_'+t for t in TAGS]);final=matrices(rs,['final_'+t for t in TAGS])
    pred={k:pick(v) for k,v in m.items()}
    pred.update(v9e=z.argmax(axis=1),ScorePair=pick(predict(model,None,z)),Rule=prior(x,None,'State').argmax(axis=1))
    top=np.sort(z,axis=1);gap=top[:,-1]-top[:,-2]
    best=u.max(axis=1)
    for i,r in enumerate(rs):
        need(TAGS[pred[host][i]]==r['tag'] and TAGS[pred['Rule'][i]]==r['snap_rule'],'factual policy')
        meta={k:r[k] for k in ['case_id','episode','id','seed','scene','opponent','lag','snap','tick','admission','snap_rule']}
        meta.update(gap=float(gap[i]),quartile=int(np.searchsorted(cuts,gap[i],side='right'))+1,
                    raw=TAGS[pred['v9e'][i]],best_u=float(best[i]),available_wins=int(win[i].sum()))
        for k in METHODS:
            q=pred[k][i];loss=float(best[i]-u[i,q])
            meta[k]=TAGS[q]
            for f,v in zip(METRICS,[loss,int(loss<=1e-10),int(win[i,q]),float(short[i,q]),float(final[i,q])]):
                meta[k+'_'+f]=v
        yield meta

def summary(v):
    games=grouped(v,['episode'])
    for name in METHODS:
        t=dict(label=name,events=len(v),games=len(games),scenes=len({x['scene'] for x in v}),
               different=sum(x[name]!=x['raw'] for x in v),feasible_gain=sum(x['available_wins'] not in (0,5) for x in v))
        for z in TAGS:t[z]=sum(r[name]==z for r in v)
        for f in METRICS:t[f]=mean(mean(x[name+'_'+f] for x in rows) for rows in games.values())
        yield t

def probed(v):
    ep=grouped(v,['episode'])
    need(len(ep)==2304,'all matched games represented')
    for a,b in PATH:
        z=dict(label=a,ref=b,events=len(v),games=len(ep),changed=sum(x[a]!=x[b] for x in v),
             gain=sum(r[a+'_win']>r[b+'_win'] for r in v),losses=sum(r[a+'_win']<r[b+'_win'] for r in v),
             loss_improved=sum(r[a+'_loss']<r[b+'_loss']-1e-10 for r in v),
             loss_worse=sum(r[a+'_loss']>r[b+'_loss']+1e-10 for r in v))
        for f in METRICS:
            d=defaultdict(list)
            for r in ep.values():
                d[r[0]['scene']].append(mean(x[a+'_'+f]-x[b+'_'+f] for x in r))
            need(len(d)==64 and all(len(m)==36 for m in d.values()),'clusters')
            t=estimate([mean(values) for _,values in sorted(d.items())])
            for k in ('delta','lo','hi'):z[f+'_'+k]=t[k]
        yield z

def measure(out):
    m=load(DEST/'derived/pair.json')
    meta=load(DEST/'derived/settings.json')
    require_equal(normhash(DEST/'derived/pair.json'),meta['estimator'],'score-only')
    rows=list(records(D/'N2h/derived','potential'))
    summary_rows=[];evidence=[];examples=[];strata=[]
    for stage,k,input_rows in [('Z',F0,records(DEST/'derived','potential')),('N2','v9e',[x for x in rows if x['split']=='v9e']),
                 ('N2',F0,[x for x in rows if x['split']==F0])]:
        actual=list(history(input_rows,m,meta['cuts'],k))
        table(out/(stage+'-'+k+'.csv'),actual)
        a=list(summary(actual));t=list(probed(actual))
        for f in METRICS:
            need(abs(sum(r[f+'_delta'] for r in t[:3])-t[3][f+'_delta'])<1e-9,'decomposition')
        summary_rows.extend(dict(stage=stage,host=k,**r) for r in a)
        evidence.extend(dict(stage=stage,host=k,**r) for r in t)
        for dim in ('raw','quartile','lag','seed','opponent'):
            for (value,),v in sorted(grouped(actual,[dim]).items()):
                strata.extend(dict(stage=stage,host=k,by=dim,level=value,**r) for r in summary(v))
        for x,y in PATH:
            for diff in (-1,1):
                case=next((r for r in actual if r[x+'_win']-r[y+'_win']==diff),None)
                if case:examples.append(dict(stage=stage,host=k,label=x,ref=y,diff=diff,episode=case['episode'],
                 request=case['id'],case_id=case['case_id'],lag=case['lag'],chosen=case[x],reference=case[y],
                 short_change=case[x+'_short']-case[y+'_short'],gap=case['gap']))
    table(out/'comparison.csv',summary_rows)
    table(out/'effects.csv',evidence)
    table(out/'subgroups.csv',strata)
    table(out/'examples.csv',examples)

def closed(out):
    table_rows=[]
    for stage in ('N2','P2','Q'):
        src=D/stage
        data=[r for t in load(src/'schedule.json') if t['kind'] in (S1,F0,'v9e') and t['arms']==['Shield']
                    for r in endrows(src,t) if r['profile']==MAIN]
        require_equal(len(data),3456 if stage=='Q' else 6912,'stage count')
        for x,y in [(S1,'v9e'),(F0,'v9e'),(S1,F0)]:
            values=paired_block(matched(data,x,y),fields=['win','advantage','hp','control'])
            table_rows.append(dict(stage=stage,label=x,ref=y,**values))
    table(out/'actual.csv',table_rows)
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    measure(out);closed(out)
    release(out,BASE,a.keep)
    print('COMPLETE',now(),flush=True)
