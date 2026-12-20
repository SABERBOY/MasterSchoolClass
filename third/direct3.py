"""Independent numerical cross-check. Read raw trajectories and raw RPCs, use the published summaries only as targets."""
from lab3 import D,Path,ArgumentParser,fresh,records,load,lines,table,need,require_equal,savearchive,equivalent
from collections import Counter,defaultdict
from itertools import groupby
from math import fsum,comb,isclose
import numpy as np

TARGET=D/'direct'
COMP={
  'M2':[('Shield','Watch')],
  'N2':[('Fusion','v9e'),('Fusion','StateLikeFusion')],
  'P2':[('Route65','Fusion')],
  'Q':[('Shield-Route65','Watch-v9e')],
  'Z':[('Fusion','StateLikeFusion'),('Route65','State'),('State','StateLikeFusion'),('Route65','Fusion')]}
def exact(p,q,reason):
    need(isclose(float(p),float(q),rel_tol=1e-10,abs_tol=1e-10),f'{reason} {p} != {q}')
def terminal(s):
    h=[np.float32(x) for x in s['pawns'].split()[2::3]]
    need(len(h)==10 and all(0<=v<=100 for v in h),'terminal participants')
    a=sum(h[:5],np.float32(0));b=sum(h[5:],np.float32(0));c=np.float32(s['control'])
    lead=float(a-b+c)
    if a*b==0:
        finish='mutual' if a==b else 'elimination'
        result=int(np.sign(a-b))
    else:
        need(int(s['tick'])==450,'unfinished at terminal state')
        finish='clock';result=int(np.sign(lead))
    return (float(a),float(b),float(c),lead,finish,result)
def restore(stage):
    relevant=set(x for pair in COMP[stage] for x in pair)
    out=defaultdict(dict)
    for t in load(D/stage/'schedule.json'):
        label=t['job'] if stage=='Q' else t['kind']
        if stage!='M2' and label not in relevant:continue
        d=D/stage/t['block']/t['job'];u=d/'original'
        all_games={g['episode']:g for g in records(u,'games')}
        calls=defaultdict(dict);step=defaultdict(Counter);last={}
        for r in records(u,'calls'):
            ep=r['episode'];j=int(r['id']);need(j not in calls[ep],'duplicate')
            calls[ep][j]=r
        for s in records(u,'steps'):
            ep=s['episode']
            if int(s['micro'])>0:
                step[ep]['eligible']+=1;step[ep]['used']+=int(int(s['owner'])>0)
            last[ep]=s['post']
        required=set(last.values())
        states={s['sid']:s for s in records(u,'states') if s['sid'] in required}
        need(states.keys()==required and all_games.keys()==calls.keys()==last.keys(),'games fully represented')
        costs=defaultdict(Counter)
        warm=0
        for r in lines(d/'rpc.jsonl'):
            q,a=r['query'],r['reply'];ep=q['episode']
            if ep not in all_games:
                warm+=1;continue
            c=calls[ep][q['request_id']]
            require_equal((int(c['snap']),c['tag']),(q['snapshot_tick'],a['tag']),'request match')
            cost=a['prompt_tokens']+a['completion_tokens']
            require_equal(cost,sum(p['prompt_tokens']+p['completion_tokens'] for p in a.get('probes',[])),'usage')
            costs[ep].update(tokens=cost,issued=1,rpc_ms=a['inference_ms'],invocations=len(a.get('probes',[])))
        need(warm==2,'exclude primes')
        for ep,g in all_games.items():
            method=g['arm'] if stage=='M2' else label
            if method not in relevant:continue
            key=(int(g['scene']),int(g['seed']),g['opponent'],int(g['lag']))
            cell=out[g['profile'],method];need(key not in cell,'duplicate pairing key')
            v=costs[ep];responses=list(calls[ep].values())
            require_equal((len(responses),v['issued']),(int(g['issued']),)*2,'same usage count')
            end=states[last[ep]];require_equal(end['tick'],g['ticks'],'last tick')
            blue,red,ctrl,lead,finish,result=terminal(end)
            require_equal((finish,result),(g['finish'],int(g['result'])),'end state independently implies outcome')
            delivered=sum(int(r['receive'])>=0 for r in responses)
            cell[key]=dict(result=result,win=int(result==1),finish=finish,ticks=int(g['ticks']),digest=g['digest'],
                    advantage=lead,blue=blue,red=red,control=ctrl,delivered=delivered,
                    soft=sum(r['admission'] in ('drift','cooldown') for r in responses),
                    eligible=step[ep]['eligible'],proposal_steps=step[ep]['used'],**v)
    for (profile,name),group in out.items():
        actual=next(r for r in records(D/stage/'derived','groups') if r['label']==name and r['profile']==profile)
        for k in ('tokens','issued','invocations','eligible','proposal_steps','delivered'):
            exact(sum(i[k] for i in group.values()),actual[k],stage+' '+name+' '+k)
        exact(sum(i['win'] for i in group.values()),actual['wins'],'wins')
    return out

RULES=dict(win=('win',None,1),coverage=('proposal_steps','eligible',1),soft=('soft','delivered',1),
           advantage=('advantage',None,1),tokens_min=('tokens','ticks',600),rpc_min=('rpc_ms','ticks',600))
def signed(v):
    vals=[round(float(x),8) for x in v if round(float(x),8)!=0]
    index=sorted(map(abs,vals));n=len(index)
    ranks=[2+index.index(abs(x))+n-1-index[::-1].index(abs(x)) for x in vals]
    observed=sum(r for r,x in zip(ranks,vals) if x>0)
    lo=min(observed,sum(ranks)-observed)
    # Truncated product over tie groups. Retain only terms needed for the smaller tail.
    counts={0:1}
    for rank,m in Counter(ranks).items():
        expand=defaultdict(int)
        for i in range(m+1):
            weight=comb(m,i)
            for value,mass in counts.items():
                if value+rank*i<=lo:expand[value+rank*i]+=mass*weight
        counts=expand
    return n,min(1.,sum(counts.values())*2/(1<<n))
def probabilities(p,q):
    # Binomial CDF in the small discordant tail via successive ratios.
    count=p+q;term=total=1
    for t in range(1,min(p,q)+1):
        term=term*(count-t+1)//t;total+=term
    return count,min(1.,2*total/(1<<count))

def matrix(rows,metric):
    num,den,k=RULES[metric]
    result=[]
    for scene,keys in groupby(sorted(rows),key=lambda z:z[0]):
        block=[rows[z] for z in keys]
        need(len(block)==36,'36 observations in each scene')
        result.append((k*fsum(g[num] for g in block),len(block) if den is None else sum(g[den] for g in block)))
    return np.array(result,dtype=np.float64)
def rate(v):
    need(np.all(v[...,1]>0),'positive group denominator')
    return v[...,0]/v[...,1]
def compare_all(stage,raw):
    summary=D/stage/'derived'
    published=list(records(summary,'pairs'));tests=[] if stage=='Q' else list(records(summary,'tests'))
    results=[];computed=[]
    for profile in sorted({p for p,_ in raw}):
        for a,b in COMP[stage]:
            x=raw[profile,a];y=raw[profile,b]
            require_equal(x.keys(),y.keys(),'identical paired keys')
            target,=[r for r in published if (r['profile'],r['label'],r['ref'])==(profile,a,b)]
            pos=sum(x[k]['win']>y[k]['win'] for k in x)
            neg=sum(x[k]['win']<y[k]['win'] for k in x)
            same=sum(x[k]['digest']==y[k]['digest'] for k in x)
            n=len(x)//36;require_equal((pos,neg,same,n),tuple(int(target[k]) for k in ('gain','loss','identical','scenes')),'pair totals')
            idx=np.random.default_rng(93757).integers(0,n,size=(10000,n))
            identity=dict(stage=stage,profile=profile,label=a,ref=b)
            for metric in RULES:
                u,v=matrix(x,metric),matrix(y,metric)
                first,last=rate(u.sum(0)),rate(v.sum(0))
                # Redraw actual rows, not the weighted aggregate implementation used for the report.
                new=rate(u[idx].sum(axis=1));ref=rate(v[idx].sum(axis=1))
                low,high=np.percentile(new-ref,[2.5,97.5])
                for name,observed in [('delta',first-last),('lo',low),('hi',high)]:
                    key=metric+'_'+name
                    if key in target:exact(observed,target[key],stage+' '+key)
                results.append(dict(**identity,metric=metric,scenes=n,pairs=len(x),estimate=first,baseline=last,
                            delta=first-last,lo=low,hi=high,checked_against_table=int(metric+'_delta' in target)))
                if metric=='tokens_min' and stage in ('P2','Q','Z') and last>0:
                    share=1-new/ref
                    s,=[r for r in records(summary,'savings') if r['label']==a and r['ref']==b and r.get('profile',profile)==profile]
                    for name,estimate in zip(['saving','lo','hi'],[1-first/last,*np.percentile(share,[2.5,97.5])]):
                        exact(estimate,s['tokens_min_'+name],'cost savings')
                for t in tests:
                    if (t['profile'],t['label'],t['ref'],t['metric'])!=(profile,a,b,metric):continue
                    if t['units']=='game':
                        need(metric=='win','binary comparison')
                        nz,p=probabilities(pos,neg)
                    else:nz,p=signed(rate(u)-rate(v))
                    exact(nz,t['nonzero'],'test support');exact(p,t['p'],'raw p')
                    computed.append(dict(**identity,metric=metric,units=t['units'],nonzero=nz,p=p,target=float(t['holm'])))
    require_equal(len(computed),len(tests),'all Holm tests')
    ordered=sorted(computed,key=lambda r:r['p'])
    for i,r in enumerate(ordered):
        adjusted=min(1.,max((len(ordered)-j)*v['p'] for j,v in enumerate(ordered[:i+1])))
        exact(adjusted,r.pop('target'),'adjusted p')
        r['adjusted']=adjusted
    return results,computed

def decompose(stage,raw):
    out=[]
    for profile in sorted({p for p,_ in raw}):
        for a,b in COMP[stage]:
            x,y=raw[profile,a],raw[profile,b];all_rows=[]
            by=defaultdict(list)
            for key,r in x.items():by[r['result'],y[key]['result']].append(key)
            for (ra,rb),keys in sorted(by.items()):
                row=dict(stage=stage,profile=profile,label=a,ref=b,result=ra,base_result=rb,n=len(keys),
                         win_points=100*(int(ra==1)-int(rb==1))*len(keys)/len(x))
                for field,sign in [('blue',1),('red',-1),('control',1),('advantage',1)]:
                    total=sign*fsum(x[k][field]-y[k][field] for k in keys)
                    row[field+'_within']=total/len(keys);row[field+'_share']=total/len(x)
                exact_sum=sum(row[k+'_share'] for k in ('blue','red','control'))
                need(abs(exact_sum-row['advantage_share'])<1e-4,'float32 rounding')
                all_rows.append(row)
            table0,=[r for r in records(D/stage/'derived','pairs') if (r['profile'],r['label'],r['ref'])==(profile,a,b)]
            exact(sum(r['win_points'] for r in all_rows)/100,table0['win_delta'],'win split')
            exact(sum(r['advantage_share'] for r in all_rows),table0['advantage_delta'],'score split')
            out.extend(all_rows)
    return out
def audit(out,only=None):
    results=[];tests=[];decomp=[];endings=[]
    for stage in ([only] if only else COMP):
        raw=restore(stage)
        for (profile,label),games in sorted(raw.items()):
            c=Counter((g['finish'],g['result']) for g in games.values())
            endings.append(dict(stage=stage,profile=profile,label=label,games=len(games),
                elimination_win=c['elimination',1],elimination_loss=c['elimination',-1],
                mutual=c['mutual',0],clock_win=c['clock',1],clock_draw=c['clock',0],clock_loss=c['clock',-1]))
            need(sum(list(endings[-1].values())[4:])==len(games),'terminal categories')
        r,h=compare_all(stage,raw);results.extend(r);tests.extend(h)
        decomp+=decompose(stage,raw)
        print('checked',stage,sum(map(len,raw.values())),'games',len(r),'endpoints',len(h),'tests',flush=True)
    table(out/'effects.csv',results)
    if tests:table(out/'tests.csv',tests)
    table(out/'outcomes.csv',decomp)
    table(out/'finishes.csv',endings)
    print('COMPLETE raw check',len(results),sum(r['checked_against_table'] for r in results),len(tests))
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out');p.add_argument('--only',choices=list(COMP));p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    need(not (a.keep and a.only),'full audit for publication')
    audit(out,a.only)
    if a.keep:savearchive(out,TARGET)
    if not a.only:equivalent(out,TARGET)
