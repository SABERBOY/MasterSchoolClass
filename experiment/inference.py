"""Paired estimands, closed-family adjustment and prospective power.

Intervals in a stratum resample scenario IDs. For a marginal effect collapse all
pre-specified strata inside each scenario first. Never stack shared controls
across lag tiers or treat training seeds as independent observations.
"""
from __future__ import annotations
import argparse, csv, math, json
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from scipy.stats import binom,binomtest,wilcoxon
from evaluate import need,ROOT
from analyze_online import save_table

def exact_win(a,b):
    x=np.asarray(a);y=np.asarray(b)
    need(x.ndim==1 and y.shape==x.shape and len(x)>0,"unpaired wins")
    need(np.isin(x,[0,1]).all() and np.isin(y,[0,1]).all(),"signed game results must be converted to binary wins")
    gain=int(((x==1)&(y==0)).sum());loss=int(((x==0)&(y==1)).sum())
    p=binomtest(gain,gain+loss,.5,alternative="two-sided").pvalue if gain+loss else 1.
    return dict(n=len(x),gain=gain,loss=loss,delta=float(np.mean(x.astype(float)-y)),p=float(p))

def signed_rank(a,b,precision=8):
    a=np.asarray(a,float);b=np.asarray(b,float)
    need(a.ndim==1 and a.shape==b.shape and len(a)>0 and np.isfinite(a).all() and np.isfinite(b).all(),"missing pairs")
    d=np.round(a-b,precision)
    nz=d[d!=0]
    # Exact random sign distribution with tied average ranks for modest sample sizes.
    if len(nz)>200:
        test=wilcoxon(d,zero_method="wilcox",alternative="two-sided",method="approx",correction=True)
        method="normal_cc";p=float(test.pvalue)
    elif len(nz):
        from scipy.stats import rankdata
        ranks=np.rint(rankdata(np.abs(nz))*2).astype(int)
        observed=int(ranks[nz>0].sum())
        ways=[1]
        for r in ranks:
            old=ways
            ways=old+[0]*r
            for i,v in enumerate(old):ways[i+r]+=v
        tail=min(observed,len(ways)-1-observed)
        p=min(1.,2*sum(ways[:tail+1])/(1<<len(nz)))
        method="exact_signs"
    else:p=1.;method="all_zero"
    return dict(n=len(d),nonzero=len(nz),delta=float(np.mean(d)),median=float(np.median(d)),method=method,p=p)

def holm(pvalues):
    p=np.array(pvalues,float)
    need(p.ndim==1 and len(p)>0 and np.isfinite(p).all() and ((p>=0)&(p<=1)).all(),"invalid family")
    order=np.argsort(p,kind="stable")
    result=np.empty(len(p))
    result[order]=np.minimum(1,np.maximum.accumulate(p[order]*np.arange(len(p),0,-1)))
    return result.tolist()

def interval_by_scenario(ids,delta,reps=10000,seed=81321):
    by=defaultdict(list)
    need(len(ids)==len(delta),"missing cluster id")
    for k,d in zip(ids,delta):by[k].append(float(d))
    need(len(by)>=2 and len({len(v) for v in by.values()})==1,"unbalanced or single cluster")
    v=np.array([np.mean(by[k]) for k in sorted(by)])
    need(np.isfinite(v).all(),"missing value")
    rng=np.random.default_rng(seed)
    estimates=[]
    for start in range(0,reps,128):
        estimates.extend(rng.choice(v,(min(128,reps-start),len(v)),replace=True).mean(axis=1))
    return dict(scenarios=len(v),mean=float(v.mean()),lo=float(np.quantile(estimates,.025)),hi=float(np.quantile(estimates,.975)))

def survival(times,observed,tau):
    # Descriptive Kaplan-Meier and restricted mean. Right censoring is explicit.
    need(tau>0 and len(times)==len(observed)>0,"invalid time sample")
    records=defaultdict(lambda:[0,0])
    for t,event in zip(times,observed):
        need(event in (0,1) and np.isfinite(t) and t>=0,"invalid event")
        records[float(t)][1-int(event)]+=1
    remaining=len(times);S=1.;prev=0.;area=0.;median=None;curve=[]
    for t,(d,c) in sorted(records.items()):
        area+=max(0.,min(t,tau)-prev)*S
        S*=1-d/remaining
        curve.append(dict(t=t,risk=remaining,events=d,censored=c,survival=S))
        if S<=.5 and median is None:median=t
        remaining-=d+c;prev=t
    # Positive tail without any at-risk observation cannot be extrapolated.
    if prev<tau and S>0:area=None
    return dict(n=len(times),events=sum(observed),median=median,rmst=area,tau=tau,curve=curve)

def prospective_power(n,discordance,delta,alpha=.05):
    # K is the random number of discordant pairs. Conditional on K use the
    # two-sided exact McNemar rejection region, without data from any matches.
    need(n>0 and 0<discordance<=1 and 0<=delta<=discordance and 0<alpha<1,"power inputs")
    k=np.arange(n+1)
    cutoff=binom.ppf(alpha/2,k,.5).astype(int)
    cutoff-=np.array(binom.cdf(cutoff,k,.5)>alpha/2,int)
    success=.5+.5*delta/discordance
    reject=binom.cdf(cutoff,k,success)+binom.sf(k-cutoff-1,k,success)
    return float(np.dot(binom.pmf(k,n,discordance),reject))

def planning():
    rows=[]
    for family in [1,15]:
        for q in [.10,.20,.40]:
            for d in [.05,.10]:
                threshold=.05/family
                # Grid, not a claim of the exact minimum sample size.
                n=next((n for n in range(25,5001,25) if prospective_power(n,q,d,threshold)>=.8),None)
                need(n is not None,"power grid exhausted")
                rows.append(dict(family=family,alpha=threshold,discordance=q,win_gain=d,scenarios_grid=n,
                            power=prospective_power(n,q,d,threshold),llm_matches_if_all_cells=180*n))
    return rows

def paired_cell(left,right,metric,kind):
    def normalized(rows):
        cells={}
        strata=set()
        for r in rows:
            strata.add((int(r["train_seed"]),r["opponent"]))
            key=int(r["scenario"])
            need(key not in cells,"repeated scenario within stratum")
            v=r.get(metric)
            need(v not in (None,""),"missing outcome, specify its treatment in advance")
            cells[key]=float(v)
        need(len(strata)==1,"one seed and opponent per comparison")
        return cells,strata
    x,a=normalized(left);y,b=normalized(right)
    need(x.keys()==y.keys() and a==b and len(x)>=2,"unmatched strata")
    ids=sorted(x)
    xx=np.array([x[i] for i in ids]);yy=np.array([y[i] for i in ids])
    need(np.isfinite(xx).all() and np.isfinite(yy).all(),"missing metric")
    if kind=="win":
        need(metric=="result" and np.isin(xx,[-1,0,1]).all() and np.isin(yy,[-1,0,1]).all(),"unknown coding")
        xx=(xx==1).astype(int);yy=(yy==1).astype(int)
        stat=exact_win(xx,yy)
    else:
        need(kind=="continuous" and metric not in ("response_time_s","recovery_time_s","invalid_rate","actual_invalid_rate"),"censored or conditional outcome")
        stat=signed_rank(xx,yy)
    ci=interval_by_scenario(ids,xx-yy)
    return dict(**stat,ci_low=ci["lo"],ci_high=ci["hi"])

def planned_tests(table,plan):
    # Explicit plan, never infer a multiple-comparisons family from available rows.
    spec=json.loads(plan.read_text(encoding="utf-8"))
    with table.open(encoding="utf-8-sig",newline="") as f:rows=list(csv.DictReader(f))
    need(spec["scenarios"]==sorted(set(spec["scenarios"])) and len(spec["scenarios"])>=2,"scenario plan")
    target=set(spec["scenarios"])
    need(all(3000000<=s<3100000 for s in target),"use this CLI only for the reserved comparison set")
    need({int(r["scenario"]) for r in rows}==target,"scenario set")
    tests=[];keys=set()
    for c in spec["comparisons"]:
        need(c["id"] not in keys,"duplicated comparison")
        keys.add(c["id"])
        def take(arm,lag):
            result=[r for r in rows if r["group"]==arm and int(r["lag"])==lag and int(r["train_seed"])==c["seed"] and r["opponent"]==c["opponent"]]
            need({int(r["scenario"]) for r in result}==target,"not all pairs are present")
            return result
        left=take(c["left"],c["lag"])
        right=take(c["right"],0 if c["right"] in ["B2","B3"] else c["lag"])
        tests.append(dict(**c,**paired_cell(left,right,c["metric"],c["kind"])))
    for t,corrected in zip(tests,holm([r["p"] for r in tests])):
        t.update(p_holm=corrected,reject=corrected<=.05)
    return tests

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--plan",type=Path);p.add_argument("--table",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    need(bool(a.plan)==bool(a.table),"need both plan and table")
    if a.plan:
        rows=planned_tests(a.table,a.plan)
        a.out.write_text(json.dumps(rows,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    else:save_table(a.out,planning())
