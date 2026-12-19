"""Q. Gate by selector experiment. Separate estimates, matched chain and gate interactions."""
from economy import *
from pv import entrant
from effects import diff

KIN=('v9e','Fusion','Route65','State')
GATES=('Watch','Shield')
CHAIN=('Watch-v9e','Shield-v9e','Shield-Fusion','Shield-Route65')
WHAT=('win','coverage','soft','advantage','tokens_min','rpc_min','rejected_tokens')
def joint_design():
    require_equal(entrant(),'Route65','fixed decision budget')
    need(load(D/'P2/derived/decision.json')['passed'],'requires screened policy')
    jobs=[];positions=Counter()
    for j,b in blocks(1021600,32):
        # Use a balanced Latin rotation. Reverse the middle round.
        cells=list(itertools.product(GATES,KIN))
        if j//8==1:cells.reverse()
        cells=circle(cells,j)
        for i,(gate,k) in enumerate(cells):
            job=gate+'-'+k;positions[job,i]+=1
            jobs.append(dict(**b,stage='Q',job=job,kind=k,profiles=[MAIN,THIN] if j%2==0 else [THIN,MAIN],
                selectors=['Model'],lags=circle(list(LAGS),j),arms=[gate]))
    need(len(jobs)==192 and sum(map(size_k,jobs))==18432 and len(positions)==64 and set(positions.values())=={3},'schedule')
    return jobs

def comparisons():
    pairs=[(CHAIN[-1],CHAIN[0])]
    pairs+= [('Shield-'+k,'Watch-'+k) for k in KIN]
    for a in GATES:
        pairs.extend((a+'-'+x,a+'-'+y) for x,y in
            [('Fusion','v9e'),('Route65','Fusion'),('Route65','State'),('Route65','v9e'),('State','v9e'),('Fusion','State')])
    return pairs

def interactions(g):
    """Same scene draw for all four ratios. Preserve different denominators."""
    ref=matched(g,'Shield-v9e','Watch-v9e')
    n=len(set(r['scene'] for r in g));need(n==32,'Q scenes')
    draw=np.random.default_rng(CLUSTER_SEED).integers(0,n,(10000,n))
    w=np.array([(draw==i).sum(axis=1) for i in range(n)],dtype=float).T
    for name in KIN[1:]:
        treatment=matched(g,'Shield-'+name,'Watch-'+name)
        for f in WHAT:
            x=clusters(treatment,f);y=clusters(ref,f)
            xx=diff(x.sum(axis=0));yy=diff(y.sum(axis=0))
            rr=diff(np.einsum('ij,jk->ik',w,x))-diff(np.einsum('ij,jk->ik',w,y))
            lo,hi=np.quantile(rr,[.025,.975])
            yield dict(method=name,ref='v9e',metric=f,change=xx,ref_change=yy,interaction=xx-yy,lo=lo,hi=hi)

def verify_chain(rows):
    xy=[matched(rows,b,a) for a,b in zip(CHAIN,CHAIN[1:])]
    joint=matched(rows,CHAIN[-1],CHAIN[0])
    for f in WHAT:
        total=diff(clusters(joint,f).sum(axis=0))
        effects=[diff(clusters(p,f).sum(axis=0)) for p in xy]
        need(abs(sum(effects)-total)<1e-8,'composition')
        yield dict(metric=f,gate=effects[0],selector=effects[1],routing=effects[2],total=total)

def qtables(g,ev,d):
    spent(d,ev)
    savings=[];changes=[];chain=[]
    for (profile,),rows in sorted(grouped(g,['profile']).items()):
        savings.extend(dict(profile=profile,**r) for r in relative(rows,CHAIN[0]))
        changes.extend(dict(profile=profile,**r) for r in interactions(rows))
        chain.extend(dict(profile=profile,**r) for r in verify_chain(rows))
    table(d/'savings.csv',savings);table(d/'interaction.csv',changes);table(d/'chain.csv',chain)
    require_equal({g0['label'] for g0 in g},{a+'-'+b for a,b in itertools.product(GATES,KIN)},'cells')
    need(all(len(v)==1152 for k,v in grouped(g,['profile','label']).items()),'Q sample')
    need(all(not r['E2'] and not r['continued_bad'] for r in g),'hard preconditions')
    # A gate cannot change the proposed choice on a shared observation for the same method.
    same=[r for r in records(d,'divergence') if r['label'].split('-')[1]==r['ref'].split('-')[1]]
    need(len(same)==8 and not any(int(r['different_tags']) for r in same),'gate changed a common-prefix choice')
    # But it can change post-admission behaviour even when no proposal differed.
    print('checked all cells',len(g),'shared comparisons',sum(int(x['shared_requests']) for x in same),flush=True)

def audit(out,src,keep):
    design=joint_design();dest=D/'Q';source=src or dest
    g,ev=report(source,out,design,comparisons(),Budget(),fields=ECON,deep=bool(src))
    qtables(g,ev,out/'derived')
    if keep:
        need(src is not None,'raw');publish(src,out,dest,design)
    if src is None:equivalent(out/'derived',dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('action',choices=['collect','report']);p.add_argument('out',type=Path)
    p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    if a.action=='collect':collect(a.out,joint_design(),Budget(),dispatch)
    else:audit(fresh(a.out),a.source,a.keep)
