"""Audit observed refusals, then fork only from eligible histories (no online inference)."""
from lab3 import *
from online import replay_batch
from k_collect import K_START,K_N
ASSEMBLY=load(E/'K/derived/summary.json')['assembly']

def history(out):
    rows=[];spec=[];seen=set()
    for batch in sorted((E/'K').glob('set*')):
        for profile in MAPS:
            source=batch/profile/'original'
            st=Trace(source);allcalls=seq(source,'calls');allsteps=seq(source,'steps')
            for g in records(source,'games'):
                ep=g['episode'];a,cc=next(allcalls);b,ss=next(allsteps)
                need(ep==a==b,'episode joins')
                if g['arm']!='Watch':continue
                need(ep not in seen and int(g['seed']) in SEEDS and int(g['scene']) in range(K_START,K_START+K_N),'K sample')
                seen.add(ep)
                tag='Push';actual=own=None;changed=dispatch=byproposal=-100
                arrived={int(c['receive']):c for c in cc if int(c['receive'])>=0}
                for it,s in enumerate(ss):
                    t=int(s['tick']);i=int(s['pre']);micro=int(s['micro'])
                    need(t==it*5,'clock')
                    if t in arrived:
                        c=arrived[t];z=c['tag'];id=int(c['id']);j=int(c['snap'])//5
                        o=int(ss[j]['pre'])
                        hard=semantic(st,i,z)
                        drift=float(st.drift(o,i));high=drift>=THRESH
                        cool=z!=tag and t-changed<15
                        used=z!=actual and t-dispatch<15
                        selected=z!=own and t-byproposal<15
                        why=hard or ('drift' if high else 'cooldown' if cool else 'accepted')
                        require_equal(why,c['admission'],ep)
                        ref=why in ('drift','cooldown')
                        uid=keyhash('M0',ep,id)
                        h=st.trace[i]
                        rule=st.rule(i,True)
                        first=int(id==1)
                        r=dict(case_id=uid,batch=batch.name,episode=ep,seed=int(g['seed']),scene=int(g['scene']),
                          opponent=g['opponent'],profile=profile,lag=int(g['lag']),id=id,first=first,tag=z,
                          snap=j*5,tick=t,hash=h,previous=tag,immediate=rule,actions=s['actions'],micro=micro,
                          why=why,hard=hard,drift=drift,high=int(high),cool=int(cool),dispatch=int(used),owned=int(selected),
                          own_lost=int(st.nb[i]<st.nb[o]),enemy_lost=int(st.nr[i]<st.nr[o]),
                          swing=float(st.hpnet[i]-st.hpnet[o]),open_count=int((st.pads[i]>0).sum()),
                          resource_lost=int(st.pad[o]!=-1 and st.pad[i]==-1),
                          soft=int(ref),eligible=int(ref and micro>0))
                        rows.append(r)
                        if ref and micro>0:
                            need(s['source']=='fallback' and s['tag']==rule and not hard,'fallback')
                            spec.append(dict(case_id=uid,kind='soft',scene=g['scene'],opponent=g['opponent'],profile=profile,
                                tick=t,hash=h,tags=z+'|Rule',prefix=''.join(str(POSTURES.index(x['tag'])) for x in ss[:it]),seed=g['seed']))
                    if tag!=s['tag']:changed=t;tag=s['tag']
                    if micro>0:
                        if actual!=tag:dispatch=t;actual=tag
                        if s['source']=='proposal' and own!=tag:byproposal=t;own=tag
                need(len(arrived)==sum(int(x['receive'])>=0 for x in cc),'unique receipts')
    need(len(seen)==2304 and len(set(x['case_id'] for x in rows))==len(rows),'sample')
    for seed in SEEDS:table(out/f's{seed}/specs.csv',(r for r in spec if int(r['seed'])==seed))
    return rows

def fork(out,seed):
    p=out/f's{seed}'
    b=sorted((E/'K').glob(f'set*-s{seed}-2070000'))[0]/'thin'
    replay_batch(b,p/'baseline',binary=OLD)
    require_equal(load(p/'baseline/identical.json'),load(b/'replay/identical.json'),'old trajectory')
    require_equal(load(p/'baseline/runtime.json')['assembly'],ASSEMBLY,'Factors binary')
    for dest in ('first','repeat'):
        play(p/dest,'forks',K_START,K_N,seed,binary=OLD,branches=p/'specs.csv',wire='shared')
    write(p/'verified.json',dict(seed=seed,reference=b.relative_to(E).as_posix(),games=240,proof=compare(p/'first',p/'repeat',['branches'])))

def stats(rs):
    soft=[x for x in rs if not x['hard']]
    return dict(delivered=len(rs),hard=len(rs)-len(soft),old=sum(r['soft'] for r in rs),
      drift_only=sum(x['high'] and not x['cool'] for x in soft),cool_only=sum(x['cool'] and not x['high'] for x in soft),
      both=sum(x['high']*x['cool'] for x in soft),cool=sum(x['cool'] for x in soft),
      dispatch=sum(x['dispatch'] for x in soft),owned=sum(x['owned'] for x in soft),
      keep_drift_dispatch=sum(bool(x['high'] or x['dispatch']) for x in soft),
      keep_drift_owned=sum(bool(x['high'] or x['owned']) for x in soft),
      tested=sum(x['eligible'] for x in rs))

def analyze(out,src,rows):
    hits={r['case_id']:r for r in rows if r['eligible']}
    pairs=[]
    for seed in SEEDS:
        p=src/f's{seed}';proof=load(p/'verified.json')
        require_equal(proof['proof']['branches'],normhash(p/'first/branches.csv'),'branch digest')
        require_equal(load(p/'baseline/identical.json'),load(E/proof['reference']/'replay/identical.json'),'baseline')
        for z in ('first','repeat'):
            require_equal(player_meta(p/z,'forks',seed,K_START,K_N)['assembly'],ASSEMBLY,z)
        for (uid,),arms in grouped(records(p/'first','branches'),['case_id']).items():
            r=hits.pop(uid);a,b=arms
            need(a['tag']==r['tag'] and b['tag']=='Rule' and b['first']==r['immediate'] and b['actions']==r['actions'],'rule factual')
            for x in arms:
                need(all(x[k]==str(r[k]) for k in ('hash','scene','opponent','profile','micro','tick')),'start')
                need(0<int(x['elapsed'])<=25 and x['baseline']==a['baseline'] and r['seed']==seed,'window')
            delta=float(a['score'])-float(b['score'])
            pairs.append(dict(**r,alternative=a['actions'],different=int(a['actions']!=b['actions']),proposal_score=float(a['score']),
                   rule_score=float(b['score']),delta=delta,match=int(r['tag']==r['immediate'])))
    need(not hits,'every eligible rejection')
    table(out/'receipts.csv',rows);table(out/'counterfactual.csv',pairs)
    aggregate(out,'counts',rows,stats,{'':'profile lag','_opening':'profile lag first','_total':'profile'})
    aggregate(out,'scores',pairs,endpoint,{'':'profile lag','_opening':'profile lag first','_tag':'profile tag',
        '_why':'profile lag why','_agreement':'profile lag match','_total':'profile'})
    write(out/'summary.json',dict(games=2304,baseline=720,receipts=len(rows),soft=sum(x['soft'] for x in rows),cases=len(pairs),branches=len(pairs)*2))
    print(load(out/'summary.json'),flush=True)

def run(out,source=None):
    rows=history(out)
    print('Eligible',len(rows),sum(x['eligible'] for x in rows),flush=True)
    if source:
        for seed in SEEDS:
            key=f's{seed}/specs.csv';require_equal(normhash(out/key),normhash(source/key),key)
    else:threads(lambda s:fork(out,s))
    analyze(out/'derived',source or out,rows)
    if source:equivalent(out/'derived',source/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    a=p.parse_args();run(fresh(a.out),a.source)
