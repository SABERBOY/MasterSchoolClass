"""Keep or release a refused proposal for 1 or 5 decisions, then follow a common rule."""
from lab3 import *
from stress_build import SIDE
from deposit import small
from fork3 import archive_runs
LEASES=(5,25)
M2_FIRST=2080000
RAW=['branches','endings']

def replay_four(path,src,seed,start):
    folder=path/f's{seed}'
    table(folder/'specs.csv',records(src/f's{seed}','specs'))
    require_equal(normhash(folder/'specs.csv'),normhash(src/f's{seed}/specs.csv'),'prefixes')
    for lease in LEASES:
        sub=folder/f'l{lease}'
        for name in ('first','repeat'):
            play(sub/name,'forks',start,32,seed,binary=SIDE,wire='shared',branches=(folder/'specs.csv').resolve(),lease=lease)
        write(sub/'verified.json',compare(sub/'first',sub/'repeat',RAW))
        if lease==25:require_equal(normhash(sub/'first/branches.csv'),normhash(src/f's{seed}/first/branches.csv'),'exact base')

def terminal(path,src,seed,start,deep,lookup,candidate):
    folder=path/f's{seed}'
    require_equal(normhash(folder/'specs.csv'),normhash(src/f's{seed}/specs.csv'),'prefixes')
    anchors={}
    for lease in LEASES:
        sub=folder/f'l{lease}';a=sub/'first';rep=sub/'repeat'
        if lease==25:require_equal(normhash(a/'branches.csv'),normhash(src/f's{seed}/first/branches.csv'),'equivalent')
        for z in (a,rep):
            require_equal(player_meta(z,'forks',seed,start,32)['assembly'],load(D/'M1c/derived/summary.json')['assembly'],'supplement binary')
        require_equal(load(sub/'verified.json'),compare(a,rep,RAW) if deep else
            {k:normhash(a/(k+'.csv')) for k in RAW},'rerun')
        endings=grouped(records(a,'endings'),['case_id'])
        for (k,),pair in grouped(records(a,'branches'),['case_id']).items():
            m,n=pair
            u,v=endings.pop((k,))
            r=lookup[k];need(int(r['seed'])==seed,'policy')
            need(all(s['case_id']==k for s in (m,n,u,v)) and
                  n['tag']==v['tag']=='Rule' and m['tag']==u['tag']==r['tag'] and n['actions']==r['actions'],'match')
            for s,t in zip(pair,(u,v)):
                need(s['hash']==r['hash'] and s['tick']==str(r['tick']) and s['micro']==str(r['micro']),'prefix')
                rowint(t,'ticks own_alive enemy_alive result lease invalid_steps')
                h,b=t['own_alive'],t['enemy_alive'];a0=float(t['final_score'])
                need(t['lease']==lease and 0<=t['invalid_steps']<=lease//5 and int(s['tick'])+int(s['elapsed'])<=t['ticks']<=450,'horizon')
                require_equal(t['result'],int(np.sign(h-b if not h*b else a0)),'winner')
                require_equal(t['finish'],'clock' if h*b else 'elimination' if h+b else 'mutual','finish')
                if h*b:require_equal(t['ticks'],450,'timeout')
                if int(s['elapsed'])<25:
                    require_equal((a0,t['hash']),(float(s['score']),s['digest']),'early end')
            need(v['invalid_steps']==0,'rule safety')
            if lease==5:
                need(u['invalid_steps']==0,'first eligible')
                anchors[k]=(n,v)
                if m['actions']==n['actions']:
                    require_equal(m['digest'],n['digest'],'same first step')
                    require_equal(u['hash'],v['hash'],'same terminal after same first action')
            else:
                old,ref=anchors.pop(k)
                require_equal(n,old,'same rule branch')
                require_equal({x:y for x,y in v.items() if x!='lease'},{x:y for x,y in ref.items() if x!='lease'},'same rule terminal')
            delta=float(m['score'])-float(n['score'])
            win=int(u['result']==1)-int(v['result']==1)
            yield dict(case_id=k,episode=r['episode'],scene=int(r['scene']),seed=seed,profile=r['profile'],opponent=r['opponent'],
              lag=int(r['lag']),tag=r['tag'],why=r['why'],request=int(r['id']),lease=lease,tick=int(r['tick']),hash=r['hash'],
              release=int(r[candidate]) if candidate else -1,short_delta=delta,short_sign=classify(delta),changed=int(m['actions']!=n['actions']),
              invalid_steps=u['invalid_steps'],valid=int(not u['invalid_steps']),fixed=u['result'],rule=v['result'],win_delta=win,
              score_delta=float(u['final_score'])-float(v['final_score']),same_end=int(u['hash']==v['hash']))
        need(not endings,'unpaired endings')
    need(not anchors,'coverage')

def outcomes(rows):
    by_game=grouped(rows,['episode'])
    return dict(n=len(rows),episodes=len(by_game),changed=sum(x['changed'] for x in rows),equal=sum(x['same_end'] for x in rows),
       invalid=sum(1-x['valid'] for x in rows),invalid_steps=sum(x['invalid_steps'] for x in rows),
       short_better=sum(x['short_sign']>0 for x in rows),short_worse=sum(x['short_sign']<0 for x in rows),
       fixed_wins=sum(x['fixed']==1 for x in rows),rule_wins=sum(x['rule']==1 for x in rows),
       gain=sum(x['win_delta']>0 for x in rows),loss=sum(x['win_delta']<0 for x in rows),
       win_change=mean(x['win_delta'] for x in rows),final_score_change=mean(x['score_delta'] for x in rows),
       win_change_per_game=mean(mean(x['win_delta'] for x in group) for group in by_game.values()))

def finish(path,stage,src,out,deep):
    source=D/'M0/derived' if stage=='M0' else D/'M2/derived'
    data=list(records(source,'counterfactual' if stage=='M0' else 'paired_forks'))
    idx={x['case_id']:x for x in data}
    candidate=load(source/'decision.json')['trial'] if stage=='M2' else None
    rr=[]
    for s in SEEDS:rr.extend(terminal(path,src,s,2070000 if stage=='M0' else M2_FIRST,deep,idx,candidate))
    need(len(rr)==len(set((x['case_id'],x['lease']) for x in rr))==2*len(data),'missing')
    table(out/'events.csv',rr)
    aggregate(out,'end',rr,outcomes,{'':'profile lease','_release':'profile release lease','_lag':'profile lag release lease',
         '_valid':'profile valid release lease','_action':'profile changed release lease','_sign':'profile release lease short_sign'})
    z=dict(anchor=stage,candidate=candidate,cases=len(data),forks=2*len(rr),repeat_forks=2*len(rr))
    write(out/'summary.json',z);print('TERMINAL PASS',z,flush=True)

def keep_horizon(src,dest):
    need(not dest.exists(),'new archive')
    for s in SEEDS:
        p=src/f's{s}';q=dest/p.name;archive(p,q)
        for lease in LEASES:archive_runs(p/f'l{lease}',q/f'l{lease}')
    archive(src/'derived',dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=['M0','M2']);p.add_argument('out',type=Path)
    p.add_argument('--archive',action='store_true');p.add_argument('--keep',action='store_true');p.add_argument('--audit-only',action='store_true')
    a=p.parse_args();out=a.out.resolve() if a.audit_only else fresh(a.out)
    source=D/'M0' if a.stage=='M0' else D/'M2/forks';dest=D/(a.stage+'b')
    if not a.archive and not a.audit_only:threads(lambda s:replay_four(out,source,s,2070000 if a.stage=='M0' else M2_FIRST))
    finish(dest if a.archive else out,a.stage,source,out/'derived',not a.archive)
    if a.archive:equivalent(out/'derived',dest/'derived')
    elif a.keep:keep_horizon(out,dest)
