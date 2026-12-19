"""Check mixed-factor path attribution on previously verified M and P data before Q."""
from joint import *
def probe(out):
    checks=[]
    for stage,pairs in [('M2',[('Shield','Watch'),('Core','Watch')]),('P2',[('Route65','Fusion')])]:
        src=D/stage
        truth={(r['label'],r['episode'],r['reference']):r for r in records(src/'derived','paths')
             if (r['label'],r.get('ref','Watch')) in pairs}
        tasks=load(src/'schedule.json');last=None;policy=Budget() if stage=='P2' else None
        needed=set(itertools.chain.from_iterable(pairs))
        for t in tasks:
            if stage=='P2' and t['kind'] not in needed:continue
            tr=view(src/location(t)/'original')
            if t['block']!=last or stage=='M2':
                last=t['block'];g=[];tickets=defaultdict(list);steps={}
            batch,ev,*_=read_batch(src/location(t),t,False,policy)
            g+=batch
            for e in ev:tickets[e['label'],e['episode']].append(e)
            for a in batch:steps[a['label'],a['episode']]=tr[a['episode']]
            if stage=='P2' and len(g)<2*size_k(t):continue
            for k,ref in pairs:
                for a,b in matched(g,k,ref):
                    x=first_change(a,b,steps,tickets)
                    old=truth.pop((k,x['episode'],x['reference']))
                    for field in ('common','first_admission','first_posture','first_action','first_split','gain','loss','tag','ref_tag','actions','ref_actions'):
                        require_equal(str(x[field]),old[field],field)
                    checks.append(dict(stage=stage,method=k,ref=ref,action=int(x['first_action']>=0),
                         equal_tag=int(x['first_tag']<0),shared=x['shared_requests']))
        need(not truth,'missing common paths')
    def report(rs):
        return dict(pairs=len(rs),actions=sum(r['action'] for r in rs),same_tags=sum(r['equal_tag'] for r in rs),
             same_tags_new_action=sum(r['action'] and r['equal_tag'] for r in rs),shared=sum(x['shared'] for x in rs))
    data=summarize(checks,['stage','method','ref'],report)
    table(out/'tests.csv',data);print('path checks',data,flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args();out=fresh(a.out)
    probe(out)
    if a.keep:archive(out,D/'joint_check')
    equivalent(out,D/'joint_check')
