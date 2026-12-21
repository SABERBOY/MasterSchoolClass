"""Read every hit in the independent Meter player and reconcile with original game physics."""
from meter_build import METER,METER_DOC,HEAD
from c_run import *
from relay import replay
from deposit import small
from local_history import plan as old_runs,Local

COUNT='blue_hits red_hits blue_covered red_covered raw_blue raw_red spent excess left_charge empty_tick checked_hits ticks outcome'.split()

def reconcile(path,batch,t):
    m=player_meta(batch,'run',t['seed'],t['start'],t['n'])
    require_equal(m['assembly'],load(METER_DOC/'build.json')['assembly'],'diagnostic assembly')
    proof=load(batch/'identical.json')
    require_equal(proof,load(path/'replay/identical.json'),'same history')
    require_equal(proof,{k:normhash(path/'original'/(k+'.csv')) for k in ['games','steps','calls','states']},'source trace')
    unit=path/'original'
    ep_end={ep:ss[-1]['post'] for ep,ss in seq(unit,'steps')}
    last=set(ep_end.values())
    ends={s['sid']:s for s in records(unit,'states') if s['sid'] in last}
    obs=records(batch,'meter')
    n=0
    for x in records(unit,'games'):
        r=next(obs);require_equal(','.join(r),HEAD,'counter schema')
        rowint(r,' '.join(COUNT))
        ep=x['episode'];s=ends[ep_end.pop(ep)];n+=1
        need(ep==r['episode'] and x['digest']==r['digest']==s['trace'] and
             r['outcome']==int(x['result']) and r['ticks']==int(x['ticks']),'exact terminal game')
        a,b,c,score,finish,result=terminal(s)
        for field,v in (('blue',a),('red',b),('control',c)):
            require_equal(np.float32(r[field]),np.float32(v),'raw '+field)
            r[field]=float(v)
        q,d=resources(x['profile'])
        require_equal(np.float32(r['damage']),np.float32(d/100),'protection parameter')
        require_equal(sum(map(int,s['pads'].split())),r['left_charge'],'pads remaining')
        need(r['left_charge']+r['spent']==sum(q) and r['spent']+r['excess']==r['blue_covered']+r['red_covered'],'simultaneous drain')
        need((r['left_charge']==0)==(0<r['empty_tick']<=r['ticks']) and r['excess']>=0 and
             r['checked_hits']==r['blue_hits']+r['red_hits'],'meter')
        for team in ('blue','red'):
            v=r[team+'_covered'];raw=r['raw_'+team]
            need(0<=v<=r[team+'_hits'] and 5*v<=raw<=8*v,'protected hits')
            r['prevented_'+team]=raw*(100-d)/100
        yield dict(label=t['kind'],profile=x['profile'],seed=t['seed'],opponent=x['opponent'],scene=int(x['scene']),
                 lag=int(x['lag']),win=int(r['outcome']==1),hp=a-b,advantage=score,**r)
    need(not ep_end and next(obs,None) is None and n==size_k(t),'meter coverage')

def counters(rows):
    v={f:sum(r[f] for r in rows) for f in [*COUNT[:9],'checked_hits','win','prevented_blue','prevented_red']}
    v.update(n=len(rows),empty=sum(not r['left_charge'] for r in rows),
          simultaneous=sum(r['excess']>0 for r in rows),covered=sum(r['red_covered']+r['blue_covered']>0 for r in rows))
    for a in ('blue','red'):
        v['fraction_'+a]=proportion(v[a+'_covered'],v[a+'_hits'])
        v['protection_'+a]=v['prevented_'+a]/len(rows)
    for c in ('control','advantage','hp','ticks'):v['mean_'+c]=mean(r[c] for r in rows)
    return v

def audit(stage,out,source=None,keep=False):
    live=source is not None
    policy=Disclosure() if stage=='C7' else Geo(stage) if stage!='A3a' else Local()
    design=tasks(stage) if stage!='A3a' else old_runs()
    origin=source or P/stage
    ref=P/(stage+'_meter');dest=out/'derived'
    require_equal(load(origin/'schedule.json'),design,'scheduled jobs')
    if live:
        require_equal(sha(METER.parent/'Meter_Data/Managed/Assembly-CSharp.dll'),load(METER_DOC/'build.json')['assembly'],'compiled player')
        need(not keep or not ref.exists(),'new counter archive')
    def verify(t):
        path=origin/location(t);batch=(out if live else ref)/'records'/location(t)
        require_equal(load(path/'done.json')['n'],size_k(t),'completed collection')
        if live:
            batch.parent.mkdir(parents=True,exist_ok=True)
            replay(path,batch,policy,METER)
        v=list(reconcile(path,batch,t))
        return v,dict(block=t['block'],label=t['kind'],games=len(v),
            hits=sum(x['checked_hits'] for x in v),meter=normhash(batch/'meter.csv'),
            replay=normhash(batch/'identical.json'),runtime=normhash(batch/'runtime.json'))
    rows=[];proof=[]
    for i in range(0,len(design),6):
        for vals,z in threads(verify,design[i:i+6],3):
            rows+=vals;proof.append(z)
        print('VERIFIED',len(proof),len(design),len(rows),now(),flush=True)
    require_equal(len(rows),TOTALS.get(stage,2880),'all scheduled games')
    require_equal(len(set((x['episode'],x['label']) for x in rows)),len(rows),'no repeats')
    table(dest/'audit.csv',proof);table(dest/'matter.csv',rows)
    aggregate(dest,'counters',rows,counters,{'':'profile label','_lag':'profile label lag','_opponent':'profile label opponent'})
    builds={load(origin/location(t)/'plan.json')['assembly'] for t in design}
    require_equal(len(builds),1,'same original player throughout')
    if stage!='A3a':require_equal(builds,{assembly4()},'all Atlas')
    info=dict(stage=stage,primary=next(iter(builds)),validation=load(METER_DOC/'build.json')['assembly'],
        games=len(rows),replay_tables=4*len(proof),hits=sum(v['hits'] for v in proof),
        excess=sum(r['excess'] for r in rows),spent=sum(r['spent'] for r in rows))
    write(dest/'checks.json',info)
    if keep:
        need(live,'fresh diagnostic replay')
        for t in design:
            name=Path('records')/location(t)
            small(out/name,ref/name,True)
            (ref/name/'meter.csv').write_text((out/name/'meter.csv').read_text(encoding='utf-8-sig'),encoding='utf8',newline='\n')
        archive(dest,ref/'derived')
    else:need(not live,'offline verification')
    equivalent(dest,ref/'derived')
    print('COMPLETE',info,now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['A3a',*DESIGN]);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();audit(a.stage,fresh(a.out),a.source,a.keep)
