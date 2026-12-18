"""M1c. Controlled script sweep and disjoint validation of late tickets."""
from lab3 import *
from preflight import M1A_GATES,M1A_SCRIPTS,S
from ledger import EXPERIMENT,totals,verify
from deposit import small
from online import FILES
from stress_build import SIDE
START=1010200
MORE=tuple(range(5,41,5))
def play_sweep(root,s):
    p=root/f's{s}';baseline=D/f'M1a/s{s}/original'
    def job(dest,first,lags,arms):
        play(p/dest,'run',first,4,s,binary=SIDE,profiles=argform(MAPS),lags=argform(lags),
             arms=argform(arms),selectors=argform(M1A_SCRIPTS),wire='shared')
    job('base',S,LAGS,M1A_GATES)
    write(p/'base/identical.json',compare(baseline,p/'base',FILES))
    for key in ('original','repeat'):job(key,START,MORE,EXPERIMENT)
    write(p/'repeat/identical.json',compare(p/'original',p/'repeat',FILES))

def tally(rows):
    out=totals(rows)
    for k in ('timeout','blocked_timeout','postponed'):out[k]=sum(g[k] for g in rows)
    out.update(soft=out['drift']+out['cooldown'],seconds=out['fallback']/2)
    return out

def read_sweep(src,out,deep):
    games=[];assembly=set();samples=[]
    for s in SEEDS:
        p=src/f's{s}'
        for name,t in [('base',S),('original',START),('repeat',START)]:
            assembly.add(player_meta(p/name,'run',s,t,4)['assembly'])
        for first,second in [(D/f'M1a/s{s}/original',p/'base'),(p/'original',p/'repeat')]:
            require_equal(load(second/'identical.json'),compare(first,second,FILES) if deep else
                       {k:normhash(first/(k+'.csv')) for k in FILES},'repeat')
        gg,*_=verify(p/'original',s,START,4,profiles=MAPS,selectors=M1A_SCRIPTS,arms=EXPERIMENT,lags=MORE,shared=True)
        cc=seq(p/'original','calls')
        for g in gg:
            ep,cs=next(cc)
            need(ep==g['episode'],'anchor')
            g.update(timeout=sum(c['admission']=='timeout' for c in cs),
                     blocked_timeout=sum(c['resolution']=='blocked_timeout' for c in cs),
                     postponed=sum(int(c['opportunity'])>int(c['receive'])>=0 for c in cs))
            need(g['E2']==g['continued_bad']==0,'protection')
            if g['lag']==40:need(g['timeout']==g['delivered'] and not g['accepted'] and not g['proposal_steps'],'timeout priority')
            else:need(not g['timeout'],'premature timeout')
            for c in cs:
                if c['resolution']=='blocked_timeout':
                    need(int(c['opportunity'])-int(c['snap'])>35,'premature activation timeout')
                    samples.append(c)
            if g['lag']==35:need(g['postponed']==g['blocked_timeout'],'first-use check')
        games+=gg
    need(len(assembly)==1 and len(games)==21504,'full sweep')
    counts=tally(games)
    table(out/'games.csv',games)
    if samples:table(out/'blocked.csv',samples)
    aggregate(out,'delay',games,tally,{'':'lag','_gate':'lag arm','_profile':'profile lag arm','_selector':'selector lag arm'})
    info=dict(assembly=assembly.pop(),legacy=11520,games=len(games),replicated=len(games),issued=counts['issued'],delivered=counts['delivered'],
        timeout=counts['timeout'],blocked_timeout=counts['blocked_timeout'],E2=counts['E2'],continued_bad=counts['continued_bad'])
    write(out/'summary.json',info);print('M1c PASS',info,flush=True)

def store_sweep(src):
    dest=D/'M1c';need(not dest.exists(),'new archive')
    for s in SEEDS:
        p=src/f's{s}';q=dest/p.name
        archive(p/'original',q/'original')
        for k in ('base','repeat'):small(p/k,q/k,True)
    archive(src/'derived',dest/'derived')

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('out',type=Path);p.add_argument('--source',type=Path);p.add_argument('--keep',action='store_true')
    p.add_argument('--audit-only',action='store_true');a=p.parse_args()
    out=a.out.resolve() if a.audit_only else fresh(a.out)
    if not a.source and not a.audit_only:threads(lambda s:play_sweep(out,s))
    read_sweep(a.source or out,out/'derived',not a.source)
    if a.source:equivalent(out/'derived',a.source/'derived')
    elif a.keep:store_sweep(out)
