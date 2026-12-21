"""A0. A local change of ranking, the first shared divergence, and six real continuations."""
from base4 import *
from potential import make_specs,launch_value,value_data,archive_runs
from stress_build import SIDE
from relay import no_generation,rank_check
from functools import partial

START=1023000
TARGET=P/'A0'
OLD=D/'Z'
def historic(out):
    totals=[];allrows=[];dupes=set()
    for stage in ['N2','Z']:
        src=D/stage
        data=[r for t in load(src/'schedule.json') if t['kind'] in [S1,S0,F0] for r in endrows(src,t)]
        need(len(data)==6912 and check_layout(data)==64,'panel count')
        layouts={x['layout'] for x in data}
        need(not dupes.intersection(layouts),'distinct actual layouts')
        dupes.update(layouts)
        allrows.extend(dict(stage=stage,**r) for r in data)
        require_equal(set(x['profile'] for x in data),{MAIN},'primary')
        for fields in ([],['seed'],['lag'],['opponent']):
            for key,v in sorted(grouped(data,fields).items()):
                a,b,h=contrasts(v,[(S1,S0),(F0,S0),(S1,F0)])
                for f in ['win','hp','control','advantage','ticks']:
                    k=f+'_delta'
                    need(abs(a[k]-b[k]-h[k])<1e-9,'additivity')
                totals.extend(dict(stage=stage,by=''.join(fields) or 'all',level=key[0] if key else 'all',
                              before_clock=sum(r['finish']!='clock' for r in v),**t) for t in (a,b,h))
    table(out/'terminals.csv',allrows)
    table(out/'historical.csv',totals)
    print('independent old endpoints',len(allrows),len(dupes),flush=True)

def firsts(out):
    a=locked()
    idx={x['episode']:x for x in records(OLD/'derived','paths') if (x['label'],x['ref'])==(S1,S0)}
    need(len(idx)==2304,'Z comparisons')
    events=[];cases=[];layout=load(OLD/'schedule.json')
    for t in layout:
        if t['kind']!=S1:continue
        paths=[OLD/t['block']/k for k in (S1,S0)]
        t1,t0=[Trace(p/'original') for p in paths]
        st,st0=[dict(seq(p/'original','steps')) for p in paths]
        r1,r0=[{(v['query']['episode'],v['query']['snapshot_tick']):v for v in lines(p/'rpc.jsonl')[2:]} for p in paths]
        cc,cc0=[{(r['episode'],int(r['snap'])):r for r in records(p/'original','calls')} for p in paths]
        for ep,ss in st.items():
            rec=idx.pop(ep);snap=int(rec['first_tag'])
            meta={k:rec[k] for k in ['episode','seed','scene','opponent','lag','first_tag','first_action','gain','loss']}
            if snap<0:
                need(rec['identical']=='1','no divergence')
                continue
            x,y=(d[ep,snap] for d in [r1,r0])
            q=x['query'];require_equal(q,y['query'],'same public input')
            require_equal(q['history'],True,'history supplied')
            for k,z in [(S1,x),(S0,y)]:
                no_generation(z);rank_check(a[k],q,None,z['reply'])
            u,v=x['reply'],y['reply'];p0,p1=v['tag'],u['tag']
            require_equal((p1,p0),(rec['proposal'],rec['ref_proposal']),'first difference')
            need(p0!=p1==u['original']==v['original'],'prior must flip to rule')
            p=TAGS.index(p1)
            gap=max(v['ranks'])-v['ranks'][p]
            need(0<=gap<=.0200000001 and np.allclose(np.subtract(u['ranks'],v['ranks']),np.eye(5)[p]*.02,
                atol=1e-12,rtol=0),'fixed score change')
            cr,ref=cc[ep,snap],cc0[ep,snap];tick=int(cr['receive'])
            require_equal(ref['receive'],cr['receive'],'same receipt')
            j=tick//5 if tick>=0 else len(ss)
            other=st0[ep]
            need(all((s['actions'],s['tag'],t1.trace[int(s['post'])])==(w['actions'],w['tag'],t0.trace[int(w['post'])])
                     for s,w in zip(ss[:j],other[:j])),'same actual prefix')
            eligible='matched';rule='';uid=''
            if tick<0:eligible='ended'
            else:
                s=ss[j];i=int(s['pre'])
                require_equal(t1.trace[i],t0.trace[int(other[j]['pre'])],'start digest')
                rule=t1.rule(i,True)
                if not int(s['micro']):eligible='preemption'
                elif any(semantic(t1,i,k) for k in TAGS):eligible='precondition'
                else:
                    uid=keyhash('A0',ep,cr['id'])
                    need(tick==snap+int(rec['lag']) and s['tag']==(p1 if cr['admission']=='accepted' else rule),'first action')
                    cases.append(dict(case_id=uid,episode=ep,seed=t['seed'],scene=int(rec['scene']),opponent=rec['opponent'],
                         profile=MAIN,lag=int(rec['lag']),snap=snap,id=cr['id'],tick=tick,micro=int(s['micro']),
                         hash=t1.trace[i],prefix=''.join(str(TAGS.index(w['tag'])) for w in ss[:j]),
                         actions=s['actions'],tag=p1,base=p0,delivery_rule=rule,admission=cr['admission'],
                         ref_admission=ref['admission'],common=rule==p1,gap=gap,**qfields(q)))
            events.append(dict(**meta,case_id=uid,eligibility=eligible,id=cr['id'],tick=tick,rule=p1,base=p0,gap=gap,
                 admission=cr['admission'],ref_admission=ref['admission'],receipt_rule=rule,
                 activated=cr['activation'],ref_activated=ref['activation'],**qfields(q)))
    need(not idx and len(events)==2285,'joined divergences')
    table(out/'firsts.csv',events)
    summary=dict(games=2304,differences=len(events),eligibility=dict(Counter(x['eligibility'] for x in events)),
          actual_action_differences=sum(int(x['first_action'])>=0 for x in events),
          initial=2304-len(events),max_margin=max(x['gap'] for x in events),median_margin=float(np.median([x['gap'] for x in events])))
    write(out/'support.json',summary);print('paired first differences',summary,flush=True)
    def first_stats(v):
        return dict(n=len(v),action=sum(int(x['first_action'])>=0 for x in v),gain=sum(int(x['gain']) for x in v),
           loss=sum(int(x['loss']) for x in v),reached=sum(x['tick']>=0 for x in v),
           rule_still_same=sum(x['receipt_rule']==x['rule'] for x in v),
           accepted=sum(x['admission']=='accepted' for x in v),alternative_accepted=sum(x['ref_admission']=='accepted' for x in v))
    aggregate(out,'flips',events,first_stats,{'':'rule','_lag':'lag','_base':'rule base'})
    return cases

def forks(out,points,run):
    if run:
        require_equal(sha(SIDE.parent/'Horizon_Data/Managed/Assembly-CSharp.dll'),load(D/'M1c/derived/summary.json')['assembly'],'fork player')
    folder=out if run else TARGET
    for s in SEEDS:
        path=Path('forks')/f's{s}'
        make_specs(out/path,points,s)
        if not run:require_equal(normhash(out/path/'specs.csv'),normhash(folder/path/'specs.csv'),'same stimuli')
    if run:threads(lambda s:launch_value(out/f'forks/s{s}',s,START,64))
    ids={x['case_id']:x for x in points}
    data=[x for s in SEEDS for x in value_data(folder/f'forks/s{s}',s,START,64,ids,not run)]
    need(not ids and len(data)==len(points),'complete interventions')
    for r in data:
        z,b=r['tag'],r['base'];a=z if r['admission']=='accepted' else 'Rule'
        c=b if r['ref_admission']=='accepted' else 'Rule'
        for m in ('win','u','short','final'):
            r['forced_'+m]=r[m+'_'+z]-r[m+'_'+b]
            r['at_receipt_'+m]=r[m+'_'+a]-r[m+'_'+c]
    table(out/'derived/potential.csv',data)
    def stats(v):
        r=[x for x in v if x['usable']]
        f=[k+'_'+m for k in ['forced','at_receipt'] for m in ['win','u','short','final']]
        return dict(total=len(v),used=len(r),invalid=len(v)-len(r),gain=sum(x['forced_win']>0 for x in r),
               loss=sum(x['forced_win']<0 for x in r),**{k:mean(x[k] for x in r) if r else None for k in f})
    g=[dict(scope='all',key='all',**stats(data))]
    for by in ('tag','lag','common','base','opponent'):
        g+=[dict(scope=by,key=k,**stats(v)) for (k,),v in sorted(grouped(data,[by]).items())]
    table(out/'derived/lease.csv',g)
    print('equal initial states, branches twice',6*len(data),g[0],flush=True)

def fixed(out):
    raw=list(records(D/'N2h/derived','potential'))
    result=[]
    for (host,),v in sorted(grouped(raw,['split']).items()):
        r=[x for x in v if int(x['usable'])]
        obs=matrices(r,OBS);s=matrices(r,SCORES)
        y=matrices(r,['u_'+z for z in TAGS]);wins=matrices(r,['win_'+z for z in TAGS])
        e=matrices(r,['final_'+z for z in TAGS])
        model=factorial(obs,s)
        preds={k:pick(f) for k,f in model.items()}
        preds['v9e']=s.argmax(axis=1)
        preds['Rule']=prior(obs,None,'State').argmax(axis=1)
        n=np.arange(len(r))
        require_equal([TAGS[i] for i in preds[host]],[x['tag'] for x in r],'observed choice')
        require_equal([TAGS[i] for i in preds['Rule']],[x['snap_rule'] for x in r],'observation rule')
        for label,indices in preds.items():
            score=y[n,indices];loss=y.max(axis=1)-score
            z=[dict(episode=x['episode'],regret=float(loss[i]),win=int(wins[i,indices[i]]),
                    final=float(e[i,indices[i]]),best=int(loss[i]<=1e-10)) for i,x in enumerate(r)]
            result.append(dict(host=host,label=label,cases=len(r),games=len({x['episode'] for x in r}),
                  changed_vs_S0=int((indices!=preds[S0]).sum()),changed_vs_F0=int((indices!=preds[F0]).sum()),
                  **byepisode(z,['regret','win','final','best'])))
    table(out/'history.csv',result)

def run(out,live,keep):
    dest=out/'derived';dest.mkdir()
    print('begin',now(),flush=True)
    points=firsts(dest);forks(out,points,live)
    historic(dest);fixed(dest)
    if keep:
        need(live,'new outcomes')
        archive(dest,TARGET/'derived')
        for s in SEEDS:archive_runs(out/f'forks/s{s}',TARGET/f'forks/s{s}')
    elif (TARGET/'derived').is_dir():equivalent(dest,TARGET/'derived')
    print('COMPLETE',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('out',type=Path);p.add_argument('--live',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    run(fresh(a.out),a.live,a.keep)
