"""Extra checks on fresh seeds. Preserve paired trajectories and explicitly account for exclusions."""
from evaluate import ROOT,OPP,POSTURES,TESTS,need,launch,read,write,np,interval
from analyze_online import save_table
from collections import defaultdict
from pathlib import Path
import argparse,json,csv
SEEDS=[17,43,97]
def model(s):return ROOT/f"results/ppo{s}/policy.bin" if s else None

def capacity(folder,execute=True):
    data=[]
    for seed in [0,*SEEDS]:
        p=folder/f"s{seed}"
        if execute:launch(p,"capacity",1002000,32,model(seed))
        data+=read(p,"capacity")
    get=lambda x:(int(x["train_seed"]),int(x["scenario"]),x["opponent"],x["group"],int(x["capacity"]))
    by={get(x):x for x in data}
    need(len(data)==len(by)==3584,"capacity matrix")
    rows=[]
    for g in ["B1","B2","B3"]:
        for s in ([0] if g=="B1" else SEEDS):
            for o in OPP+["All"]:
                for cap in [0,4,16,32]:
                    keys=[(s,sc,op,g) for sc in range(1002000,1002032) for op in OPP if o in (op,"All")]
                    take=[by[(*k,cap)] for k in keys]
                    need(all(0<=float(x["protected_fraction"])<=1 for x in take),"bad cover fraction")
                    if cap==0:need(all(float(x["protected_fraction"])==0 for x in take),"empty pads used")
                    wins=np.array([int(x["result"])==1 for x in take],int)
                    baseline=np.array([int(by[(*k,16)]["result"])==1 for k in keys],int)
                    d=(wins-baseline).reshape(32,-1).mean(axis=1)
                    low,high=interval(d)
                    rows.append(dict(group=g,seed=s,opponent=o,capacity=cap,n=len(keys),won=int(wins.sum()),
                                     draws=sum(x["result"]=="0" for x in take),win_rate=float(wins.mean()),delta=float(d.mean()),
                                     lower=low,upper=high,protected=np.mean([float(x["protected_fraction"]) for x in take])))
    if execute:save_table(folder/"comparison.csv",rows)
    report={}
    for g in ["B1","B2","B3"]:
        report[g]={}
        for cap in [0,4,16,32]:
            r=[x for x in rows if x["opponent"]=="All" and x["capacity"]==cap and x["group"]==g]
            report[g][cap]=dict(n=sum(x["n"] for x in r),wins=sum(x["won"] for x in r),draws=sum(x["draws"] for x in r),
                                rate=np.mean([x["win_rate"] for x in r]),protected=np.mean([x["protected"] for x in r]))
    if execute:write(folder/"summary.json",report)
    if __name__=="__main__":print(report,flush=True)
    return rows,report

def mid(folder,execute=True):
    result=[]
    for seed in SEEDS:
        p=folder/f"s{seed}"
        if execute:launch(p,"middle",2002000,32,model(seed))
        data=read(p,"middle")
        need(len(data)==1280,"middle matrix")
        by={(int(x["origin"]),int(x["scenario"]),x["opponent"],x["z"]):x for x in data}
        need(len(by)==len(data),"duplicate middle states")
        for t in [40,80]:
            keys=[(t,sc,op) for sc in range(2002000,2002032) for op in OPP]
            for k in keys:
                need(len({(by[(*k,z)]["prefix"],by[(*k,z)]["eligible"]) for z in POSTURES})==1,"pre-state differs")
            valid=[k for k in keys if by[(*k,"Push")]["eligible"]=="1"]
            full=[k for k in valid if all(by[(*k,z)]["ended"]=="0" for z in POSTURES)]
            for z,ref,metric,cut in TESTS:
                def avg(pairs):
                    if not pairs:return None
                    return float(np.mean([float(by[(*k,z)][metric])-float(by[(*k,ref)][metric]) for k in pairs]))
                result.append(dict(train_seed=seed,origin_s=t/10,z=z,metric=metric,reference=ref,eligible=len(valid),
                                   excluded=len(keys)-len(valid),no_early_end=len(full),diff=avg(valid),sensitivity=avg(full),probe_threshold=cut))
    if execute:save_table(folder/"comparison.csv",result)
    if __name__=="__main__":print("middle contrasts",len(result),flush=True)
    return result

def replay(folder,kind,seed,execute=True):
    target=folder/f"{kind}-{seed}"
    extra=[]
    expected={}
    if kind=="base":
        source=ROOT/"results/checked"/(f"ppo{seed}" if seed else "B1")/"base"
        for r in read(source,"matches"):
            if r["scenario"]=="1000000":
                k=f'e{seed}_1000000_{OPP.index(r["opponent"])}_0_{r["group"]}'
                expected[k]=r["digest"]
    else:
        source=ROOT/f"results/{kind}/seed{seed}/unit"
        need((source/"complete.txt").exists(),"not complete")
        extra=["--trace",str(source/"steps.csv")]
        expected={x["episode"]:x["digest"] for x in read(source,"online")}
    if execute:launch(target,"replay",1000000,1,model(seed),extra)
    rows=read(target,"replay")
    observed={x["episode"]:x["trace"] for x in rows}
    need(observed==expected,"replayed trajectories diverged")
    for row in rows:
        vals=row["pawns"].split()
        need(len(vals)==30 and len(row["pads"].split())==6 and all(0<=float(v)<=100 for v in vals[2::3]),"invalid replay shape")
    print("matched",len(observed),"replay hashes")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job",choices=["capacity","middle","base","network","wall","warm"])
    p.add_argument("--seed",nargs="+",type=int)
    p.add_argument("--audit-only",action="store_true")
    p.add_argument("--folder",type=Path,default=ROOT/"results/replay")
    a=p.parse_args();go=not a.audit_only
    if a.job=="capacity":capacity(a.folder if a.folder!=ROOT/"results/replay" else ROOT/"results/capacity",go)
    elif a.job=="middle":mid(a.folder if a.folder!=ROOT/"results/replay" else ROOT/"results/midgame",go)
    else:
        for seed in (a.seed or ([0]+SEEDS if a.job=="base" else SEEDS)):
            replay(a.folder,a.job,seed,go)
