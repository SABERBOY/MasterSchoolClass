"""M1a Unity guard fixtures, old-response parity, and independent crossed script checks."""
from lab3 import *
from ledger import verify,totals,EXPERIMENT
from online import replay_batch,FILES,settings
from deposit import small
M1A_GATES=[*EXPERIMENT,"NoDrift","NoCooldown","A3"]
M1A_SCRIPTS=["Push","Hold","Cycle","Rule"]
S=1010000
def run(src,s):
    p=src/f's{s}'
    plan=dict(arms=M1A_GATES,selectors=M1A_SCRIPTS,profiles=MAPS,lags=list(LAGS))
    b=sorted((E/'K').glob(f'set*-s{s}-2070000'))[0]/'thin'
    play(p/'unit','guard',S,1,s,binary=NEW)
    replay_batch(b,p/'legacy',binary=NEW)
    require_equal(load(p/'legacy/identical.json'),load(b/'replay/identical.json'),'K stability')
    for repeat in ('original','replay'):
        play(p/repeat,'run',S,4,s,binary=NEW,**settings(plan),wire='shared')
    write(p/'replay/identical.json',compare(p/'original',p/'replay',FILES))
    write(p/'plan.json',dict(**plan,ref=b.relative_to(E).as_posix(),seed=s,start=S,n=4,kind='script'))

def audit(src,out,deep):
    g=[];assemblies=set();cases=[]
    for s in SEEDS:
        p=src/f's{s}';z=load(p/'plan.json')
        for k,val in dict(arms=M1A_GATES,selectors=M1A_SCRIPTS,profiles=MAPS,lags=list(LAGS),seed=s,start=S,n=4,kind='script').items():
            require_equal(z[k],val,k)
        require_equal(load(p/'legacy/identical.json'),load(E/z['ref']/'replay/identical.json'),'old trajectory')
        for key,start,n,job in [('unit',S,1,'guard'),('legacy',2070000,4,'run'),('original',S,4,'run'),('replay',S,4,'run')]:
            assemblies.add(player_meta(p/key,job,s,start,n)['assembly'])
        tests=list(records(p/'unit','limits'))
        need(len(tests)==len(set(r['test'] for r in tests))==7*20 and all(r['observed']==r['expected'] for r in tests),'boundary fixture')
        cases.append(normhash(p/'unit/limits.csv'))
        require_equal(load(p/'replay/identical.json'),compare(p/'original',p/'replay',FILES) if deep else
            {k:normhash(p/'original'/(k+'.csv')) for k in FILES},'repeat')
        gg,*_=verify(p/'original',s,S,4,profiles=MAPS,selectors=M1A_SCRIPTS,arms=M1A_GATES,shared=True)
        g+=gg
    need(len(g)==11520 and len(assemblies)==1 and len(set(cases))==1,'cross')
    aggregate(out,'groups',g,totals,{'':'arm','_lag':'profile arm lag','_selector':'profile selector arm'})
    table(out/'games.csv',g)
    for (arm,),group in grouped(g,['arm']).items():
        r=totals(group)
        print(arm,r['drift'],r['cooldown'],r['E2'],r['continued_bad'],r['guard_withdraw'],flush=True)
        if arm=='A3':need(r['E2']+r['continued_bad']>0,'negative control')
        else:
            need(r['E2']==r['continued_bad']==0,'safety')
            need(bool(r['drift'])==(arm not in ('Core','NoDrift')),'drift enabled')
            if arm in ('Watch','Dispatch','Context','NoDrift'):need(r['cooldown']>0,'old clock')
            if arm in ('NoCooldown','Core'):need(r['cooldown']==0,'off')
            need(bool(r['guard_withdraw'])==(arm=='Pulse'),'priority release')
    summary=dict(games=len(g),replicated=len(g),fixtures=len(tests),weights=list(SEEDS),legacy=720,assembly=assemblies.pop())
    write(out/'summary.json',summary);print('M1a OK',summary,flush=True)

def publish(src):
    dst=D/'M1a';need(not dst.exists(),'existing')
    for s in SEEDS:
        p=src/f's{s}';q=dst/p.name
        archive(p,q)
        for z in ('unit','original'):archive(p/z,q/z)
        for z in ('legacy','replay'):small(p/z,q/z,True)
    archive(src/'derived',dst/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path)
    p.add_argument('--audit-only',action='store_true');p.add_argument('--keep',action='store_true')
    a=p.parse_args()
    dest=a.out.resolve() if a.audit_only else fresh(a.out)
    if not a.source and not a.audit_only:threads(lambda s:run(dest,s))
    audit(a.source or dest,dest/'derived',not a.source)
    if a.source:equivalent(dest/'derived',a.source/'derived')
    elif a.keep:publish(dest)
