"""Held geometry. Match the local and real-model schedules and weight the geometry, not the number of variants."""
from c_run import *
from choice import paths_info,first_change
from collections import OrderedDict
import math

STAGES=['C3local','C3real']
PRIMARY=[('GuardF',F0),('GuardS',S0),('GuardF','HardF'),('GuardS','HardS'),('GuardF','GuardS'),
    (F0,S0),('Spatial','Multi'),('Spatial','Resource'),('Spatial',S1),('GuardF',S1)]
EXTRA_PAIRS=[(S1,S0),('HardS',S0),('HardF',F0),('StrongS',S0),('Multi',S0),('Resource','Multi'),
             ('Spatial',S0),('GuardS',S1),('GuardS','StrongS'),('GuardS','Spatial'),
             ('GuardF','Spatial'),(S1,PUSH),(S1,RULE),(F0,S1)]
ALL_PAIRS=PRIMARY+EXTRA_PAIRS
COST=['issued','delivered','executed','E1','E2','continued_bad','soft','tokens','input_tokens','output_tokens',
      'invocations','not_used_tokens','rejected_tokens','ended_tokens']
FIELDS4=['win','hp','control','advantage','ticks','blue_covered','red_covered','prevented_blue','prevented_red',
         'excess','spent','tokens','invocations','not_used_tokens','E1','E2','continued_bad']
PLACED=HELD[0],HELD[2]
SUPPORTS={'macro':BLOCKS,'position':tuple((m,) for m in PLACED),'Delta':BLOCKS[:1],
          'Deep':BLOCKS[1:2],'Stagger':BLOCKS[2:]}

def ingest(stage):
    root=P/stage/'derived'
    aux=records(P/(stage+'_meter')/'derived','matter')
    games=records(root,'games')
    for x in records(root,'terminal'):
        g=next(games);count=next(aux)
        for k in ('label','episode','ticks','digest','profile','lag','seed','scene','opponent'):
            require_equal((x[k],g[k]),(count[k],count[k]),'joins '+k)
        rowint(x,'scene seed lag result ticks win')
        for k in ('hp','control','advantage','blue','red'):
            need(abs(float(x[k])-float(count[k]))<1e-5,'end quantity')
            x[k]=float(x[k])
        for k in ('blue_hits','red_hits','blue_covered','red_covered','spent','excess','left_charge'):x[k]=int(count[k])
        for k in ('prevented_blue','prevented_red'):x[k]=float(count[k])
        x.update({k:int(g[k]) for k in COST if k!='soft'})
        x.update(block=g['block'],arm=g['arm'],rpc_ms=float(g['rpc_ms']),soft=int(g['drift'])+int(g['cooldown']))
        yield x
    need(next(games,None) is None and next(aux,None) is None,'exhaustive')

def aligned(rows):
    require_equal(len(rows),TOTALS['C3local']+TOTALS['C3real'],'total')
    require_equal(check_layout(rows),32,'spawn layouts')
    for (ep,),v in grouped(rows,['episode']).items():
        expected=set(ZERO+ASK)
        if v[0]['profile'] in OLD:expected.remove('HardF')
        need({r['label'] for r in v}==expected and len(v)==len(expected) and len({(r['layout'],r['pads']) for r in v})==1,'arms at '+ep)

def lifted(x,y):
    return dict(**{f:x[f] for f in ('profile','scene','opponent','seed','lag','episode','label')},ref=y['label'],
        gain=int(x['win']>y['win']),loss=int(x['win']<y['win']),same=int(x['digest']==y['digest']),
        hits=x['win'],base=y['win'],**{f:x[f]-y[f] for f in FIELDS4})

def changes(rows,comparisons=ALL_PAIRS):
    by=grouped(rows,['profile'])
    for k,b in comparisons:
        maps=HELD if 'HardF' in (k,b) else EVAL_MAPS
        for m in maps:
            q=matched(by[m,],k,b)
            require_equal(len(q),1152,'full pairing')
            for x,y in q:yield lifted(x,y)

def comparison(rs):
    df={k:sum(d[k] for d in rs) for k in ('hits','base','gain','loss','same')}
    require_equal(df['hits']-df['base'],df['gain']-df['loss'],'net wins')
    return dict(n=len(rs),**df,McNemar=exact_binary(df['gain'],df['loss']),
                **{k:mean(d[k] for d in rs) for k in FIELDS4})

def balance(by,support):
    return mean(mean(by[m] for m in pair) for pair in support)

def vectors(rs,field='win'):
    by=grouped([r for r in rs if r['profile'] in HELD],['scene','profile'])
    expected=range(1043000,1043032)
    require_equal(set(by),set(itertools.product(expected,HELD)),'all held scenes')
    require_equal({len(a) for a in by.values()},{36},'complete crossing')
    return {i:{m:mean(d[field] for d in by[i,m]) for m in HELD} for i in expected}

def rollup(rows):
    primary=[];diagnostic=[];seqs=[]
    for (k,b),rs in grouped(rows,['label','ref']).items():
        v=vectors(rs);aux=vectors(rs,'advantage')
        for i,u in v.items():
            seqs.append(dict(label=k,ref=b,scene=i,**u,macro=balance(u,BLOCKS),position=balance(u,SUPPORTS['position']),
                damage_interaction=u[HELD[1]]-u[HELD[0]],advantage=balance(aux[i],BLOCKS)))
        estimates={s:estimate([balance(u,f) for u in v.values()]) for s,f in SUPPORTS.items()}
        estimates['strong_minus_weak']=estimate([u[HELD[1]]-u[HELD[0]] for u in v.values()])
        for s,r in estimates.items():diagnostic.append(dict(label=k,ref=b,scope=s,**r))
        if (k,b) in PRIMARY:
            primary.append(dict(label=k,ref=b,metric='win',test='rank',**estimates['macro']))
    primary.sort(key=lambda x:PRIMARY.index((x['label'],x['ref'])))
    require_equal(len(primary),10,'predeclared family')
    holm(primary)
    for x in primary:
        x['direction']=1 if x['holm']<.05 and x['lo']>0 and x['delta']>0 else -1 if x['holm']<.05 and x['hi']<0 and x['delta']<0 else 0
    return primary,diagnostic,seqs

def across(rows):
    panels=grouped(rows,['label','profile'])
    for label in (*ZERO,*ASK):
        maps=HELD if label=='HardF' else EVAL_MAPS
        f=['win','hp','control','advantage','ticks','blue_hits','red_hits','blue_covered','red_covered',
           'prevented_blue','prevented_red','spent','excess','excess_game','rpc_ms',*COST]
        values={m:{k:mean((int(d['excess']>0) if k=='excess_game' else d[k]) for d in panels[label,m]) for k in f} for m in maps}
        for m,data in values.items():yield dict(label=label,scope=m,**data)
        for s,v in SUPPORTS.items():yield dict(label=label,scope=s,**{k:balance({m:data[k] for m,data in values.items()},v) for k in f})

def shifts(rows):
    idx=grouped(rows,['label','scene','seed','opponent','lag'])
    transitions=[(m,MAIN) for m in HELD]+[(HELD[1],HELD[0])]
    for (k,i,s,o,l),values in idx.items():
        by={r['profile']:r for r in values}
        for m,n in transitions:
            if n not in by:continue
            require_equal(by[m]['layout'],by[n]['layout'],'same opening across layouts')
            x,y=by[m],by[n]
            yield dict(label=k,profile=m,ref_map=n,scene=i,seed=s,opponent=o,lag=l,
              **{f:x[f]-y[f] for f in FIELDS4})

def criteria(rows,tests,arm,base):
    primary=next(z for z in tests if z['label']==arm and z['ref']==base)
    values={m:mean(g['win'] for g in rows if g['label']==arm and g['profile']==m)-
            mean(g['win'] for g in rows if g['label']==base and g['profile']==m) for m in EVAL_MAPS}
    unsafe=sum(g['E2']+g['continued_bad'] for g in rows if g['label']==arm)
    chosen=load(SELECTION);worst=min(values.values());better=primary['direction']==1
    bar=worst>=-.02 and unsafe==0 and chosen['passed'] and better
    return dict(label=arm,ref=base,source_eligible=chosen['passed'],chosen=chosen['chosen'],invalid=unsafe,
                by_map=values,weakest=worst,positive=better,within_tolerance=worst>=-.02,passed=bar)


def unit(scene,seed):return (int(scene)-1043000)//8,int(seed)

def changed(out,rows,chosen):
    # Align by seed and physical scene. The two collection schedules use different batch sizes.
    lookup=defaultdict(list);results=[];interventions=[]
    for stage in STAGES:
        for t in tasks(stage):lookup[unit(t['start'],t['seed'])].append((stage,t))
    require_equal(len(lookup),12,'all blocks')
    tickets=defaultdict(list)
    for stage in STAGES:
        for r in records(P/stage/'derived','events'):
            v={k:r[k] for k in ['snap','receive','hash','snap_rule','invocations','prompt_key','score_key','tag',
                 'admission','source','tokens','executed']}
            rowint(v,'snap receive invocations tokens executed')
            tickets[r['label'],r['episode']].append(v)
    by=defaultdict(list)
    for r in rows:by[unit(r['scene'],r['seed'])].append(r)
    for u,group in sorted(by.items()):
        steps={}
        for stage,t in lookup[u]:
            root=P/stage/location(t)/'original'
            h={z['sid']:z['trace'] for z in records(root,'states')}
            for ep,ss in seq(root,'steps'):
                for r in ss:
                    for f in ('pre','post'):r[f]=h[r[f]]
                need((t['kind'],ep) not in steps,'one trajectory')
                steps[t['kind'],ep]=ss
        require_equal(len(steps),len(group),'matched raw traces')
        for k,b in PRIMARY+[('GuardS','StrongS'),('HardS',S0),('HardF',F0),('Multi',S0)]:
            for x,y in matched([r for r in group if 'HardF' not in (k,b) or r['profile'] in HELD],k,b):
                d=first_change(x,y,steps,tickets)
                results.append(d)
                if k=='GuardS' and b=='StrongS' and chosen=='Strong':
                    need(d['identical']==1 and d['first_tag']==-1,'repeated control')
                if (k,b) not in [('GuardF',F0),('GuardS',S0),('HardF',F0),('HardS',S0)]:continue
                events=tickets[k,x['episode']];controls=tickets[b,y['episode']]
                triggers=[e for e in events if e['source']=='Protect']
                if not triggers:
                    need(d['identical'] and d['first_tag']==-1 and events==controls,'no intervention')
                else:
                    j=events.index(triggers[0])
                    need(events[:j]==controls[:j] and events[j]['hash']==controls[j]['hash'],'common opening')
                    if d['first_tag']!=-1:need(d['first_tag']>=events[j]['snap'],'cause precedes effect')
                interventions.append(dict(profile=x['profile'],label=k,ref=b,episode=x['episode'],
                    triggers=len(triggers),executed=sum(e['executed'] for e in triggers),
                    first=triggers[0]['snap'] if triggers else -1,invocations=x['invocations'],base_invocations=y['invocations'],
                    tokens=x['tokens'],base_tokens=y['tokens'],gain=d['gain'],loss=d['loss'],exposed=int(bool(triggers)),
                    different_proposal=int(d['first_tag']>=0),different_action=int(d['first_action']>=0),same=d['identical']))
        print('PATHS',u,len(results),len(interventions),now(),flush=True)
    table(out/'paths.csv',results)
    aggregate(out,'divergence',results,paths_info,{'':'profile label ref','_lag':'profile label ref lag'})
    table(out/'retention.csv',interventions)
    def effects(sub):
        return dict(games=len(sub),**{k:sum(r[k] for r in sub) for k in ('triggers','executed','invocations','base_invocations',
             'tokens','base_tokens','gain','loss','exposed','different_proposal','different_action','same')})
    aggregate(out,'guard',interventions,effects,{'':'profile label ref','_use':'profile label ref exposed'})
    return len(results)

def joint(out,keep):
    rows=[g for name in STAGES for g in ingest(name)]
    aligned(rows)
    choice=load(SELECTION)
    table(out/'terminal.csv',rows)
    ss=list(changes(rows))
    aggregate(out,'pairs',ss,comparison,{'':'label ref profile','_lag':'label ref profile lag',
               '_opponent':'label ref profile opponent','_seed':'label ref profile seed','_scene':'label ref profile scene'})
    tests,details,v=rollup(ss)
    table(out/'tests.csv',tests);table(out/'layouts.csv',details);table(out/'clusters.csv',v)
    table(out/'levels.csv',across(rows))
    del ss
    diffs=list(shifts(rows))
    def shift_stat(z):
        by=grouped(z,['scene'])
        a=estimate([mean(d['win'] for d in v) for _,v in sorted(by.items())])
        return dict(n=len(z),**a,**{k:mean(d[k] for d in z) for k in FIELDS4[1:]})
    aggregate(out,'shifts',diffs,shift_stat,{'':'label profile ref_map','_lag':'label profile ref_map lag'})
    del diffs
    write(out/'decision.json',dict(model=criteria(rows,tests,'GuardF',F0),local=criteria(rows,tests,'GuardS',S0)))
    paths=changed(out,rows,choice['chosen'])
    data=dict(program=normhash(DEPLOY/'receipt.json'),selection=normhash(SELECTION),
          panels={name:normhash(P/name/'derived/summary.json') for name in STAGES},
          counters={name:normhash(P/(name+'_meter')/'derived/checks.json') for name in STAGES},
          games=len(rows),scenes=32,tests=len(tests),paths=paths)
    write(out/'checks.json',data)
    release(out,P/'C3',keep)
    print('COMPLETE',data,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();joint(fresh(a.out),a.keep)
