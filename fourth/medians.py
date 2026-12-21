"""Exact product-limit median by rational comparison. Keep the old floating results as diagnostics."""
from fractions import Fraction
from itertools import product
from timepoints import STAGES,MET,P,ROOT,Counter,defaultdict,check,same,close,norm,table,readcsv,clock,Path,shutil,ArgumentParser

def curve(frequency):
    n=sum(frequency.values());risk=n
    exact=Fraction(1);censored=hits=0
    by3=exact
    legacy=alternate=1.;time=old=alt=None;boundary=None;old_boundary=alt_boundary=None
    for t in sorted({x for x,y in frequency}):
        h=frequency[t,1];d=frequency[t,0]
        check(0<h+d<=risk,'risk set')
        exact*=Fraction(risk-h,risk)
        legacy*=1.-h/risk
        alternate*=(risk-h)/risk
        if exact*2==1 and boundary is None:
            boundary=t/2;old_boundary=legacy;alt_boundary=alternate
        if time is None and exact*2<=1:time=t/2
        if old is None and legacy<=.5:old=t/2
        if alt is None and alternate<=.5:alt=t/2
        if t<=6:by3=exact
        close(legacy,float(exact),'published KM probability')
        close(alternate,float(exact),'alternate KM probability')
        risk-=h+d;censored+=d;hits+=h
    same(risk,0,'risk remains')
    support=n>0 and (max(frequency)[0]>=6 or by3==0)
    if old!=time or alt!=time:check(boundary is not None,'difference away from exact half')
    return dict(switched=n,censored=censored,events=hits,median=time,legacy=old,alternate=alt,
       equality=boundary,original_at_half=old_boundary,alternative_at_half=alt_boundary,
       legacy_changed=int(old!=time),alternate_changed=int(alt!=time),
       exact_by3=float(1-by3) if support else None,by3_numerator=(1-by3).numerator if support else None,
       by3_denominator=(1-by3).denominator if support else None)

def measure(stage):
    base=P/stage/'derived'
    aux=base if stage!='A3a' else P/'A3a_timing'
    dist=defaultdict(Counter)
    groups=set()
    for r in readcsv(base,'games'):
        for lag,opp in product(('all',r['lag']),('all',r['opponent'])):
            for metric in MET:
                k=(r['profile'],r['label'],lag,opp,metric)
                groups.add(k)
                if r[metric+'_event']!='':
                    ms=float(r[metric+'_time_s'])*2;check(ms==int(ms),'half second')
                    dist[k][int(ms),int(r[metric+'_event'])]+=1
    checks=[]
    for z in readcsv(aux,'adaptation'):
        key=tuple(z[k] for k in ('profile','label','lag','opponent','metric'))
        groups.remove(key);u=curve(dist[key])
        same((u['events'],u['censored'],u['switched']),(int(z['events']),int(z['censored']),int(z['switches'])),'denominator')
        same(u['legacy'],float(z['km_median_s']) if z['km_median_s'] else None,'source ordering')
        if u['exact_by3'] is None:same(z['km_by_tau'],'','missing')
        else:close(u['exact_by3'],z['km_by_tau'],'3 second estimate')
        checks.append(dict(stage=stage,profile=key[0],label=key[1],lag=key[2],opponent=key[3],metric=key[4],**u))
    check(not groups,'no omissions')
    return checks

def run(stage,out,keep):
    path=out.resolve();check(path.is_relative_to(ROOT/'runs') or path.is_relative_to(ROOT/'tmp'),'out')
    path.mkdir(parents=True);dest=P/'precision'/stage
    data=measure(stage)
    s=dict(stage=stage,groups=len(data),equality=sum(x['equality'] is not None for x in data),
      legacy_differences=sum(x['legacy_changed'] for x in data),alt_differences=sum(x['alternate_changed'] for x in data))
    table(path/'sizes.csv',[s]);table(path/'medians.csv',data)
    if keep:shutil.copytree(path,dest)
    for k in ['sizes.csv','medians.csv']:same(norm(path/k),norm(dest/k),'precision '+k)
    print('COMPLETE',s,clock(),flush=True)

if __name__=='__main__':
    p=ArgumentParser();p.add_argument('stage',choices=STAGES);p.add_argument('out',type=Path)
    p.add_argument('--keep',action='store_true');v=p.parse_args();run(v.stage,v.out,v.keep)
