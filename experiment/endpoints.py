"""Reconstruct native control endpoints from the exact original paired trajectories."""
import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean
from diagnostics import SEEDS,model
from evaluate import ROOT, OPP, launch, compare, read, need, interval
from analyze_online import response,save_table
from inference import survival

R=ROOT/"results"
def capture(folder):
    folder.mkdir(parents=True,exist_ok=False)
    for s in [0,*SEEDS]:
        target=folder/f"seed{s}"
        launch(target,"base",1000000,32,model(s),["--details","1"],ROOT/"build/diagnostic/Probe.exe")
        compare(R/"checked"/(f"ppo{s}" if s else "B1")/"base",target)

def records(folder):
    rows=[]
    for s in [0,*SEEDS]:
        p=folder/f"seed{s}"
        ref=R/"checked"/(f"ppo{s}" if s else "B1")/"base"
        compare(ref,p)
        def key(x):return (x["group"],int(x["scenario"]),x["opponent"])
        by=defaultdict(list)
        for x in read(p,"decisions"):
            need(int(x["train_seed"])==s,"seed drift")
            by[key(x)].append(x)
        raw=read(ref,"matches")
        need(set(by)==set(map(key,raw)) and len(raw)==len(by),"orphan decisions")
        for m in raw:
            g,sc,o=key(m)
            end=int(m["ticks"]);ts=by[key(m)]
            need([int(x["tick"]) for x in ts]==list(range(0,end,5)),"timeline")
            need(all(m[k]==ts[-1][k] for k in ("blue_live","red_live","blue_hp","red_hp","control")) and
                 ts[-1]["trace"]==m["digest"],"terminal state mismatch")
            need(int(m["switches"])==sum(int(x["switched"]) for x in ts) and
                 int(m["first_switch"])==next((int(x["tick"]) for x in ts if x["switched"]=="1"),-1),"switch mismatch")
            prior=[5]+[int(t["blue_live"]) for t in ts[:-1]]
            need(all(0<=int(t["micro_count"])<=k and int(t["blue_live"])<=k for t,k in zip(ts,prior)),"unexplained activation")
            need(g!="B2" or all(t["active"]=="Push" for t in ts),"B2 changed")
            need(g!="B1" or all(t["micro_count"]=="0" and t["active"]=="BT" for t in ts),"B1 used PPO")
            x=response(ts,end)
            if g=="B1":x.update(response_time_s=None,response_event=None)
            if x["switched"] and s:
                need(any(int(t["micro_count"]) and int(t["tick"])<=int(m["first_switch"]) for t in ts),"undefined prior")
            rows.append(dict(episode=f"e{s}_{sc}_{OPP.index(o)}_0_{g}",group=g,train_seed=s,scenario=sc,opponent=o,
              result=int(m["result"]),end=m["end"],digest=m["digest"],duration=end/10,blue_zero=int(m["blue_live"]=="0"),
              member_seconds=sum(prior)*.5/5,**x))
    need(len(rows)==896 and len({x["episode"] for x in rows})==896,"control batch")
    return rows

def summarize(rows):
    out=[]
    for g in ["B1","B2","B3"]:
        for s in (["All"] if g=="B1" else ["All",*SEEDS]):
            for o in ["All",*OPP]:
                part=[x for x in rows if x["group"]==g and s in ("All",x["train_seed"]) and o in ("All",x["opponent"])]
                switched=[x for x in part if x["switched"]]
                rates=[mean(int(x["result"]==1) for x in part if x["scenario"]==j) for j in range(1000000,1000032)]
                lo,hi=interval(rates)
                row=dict(group=g,seed=s,opponent=o,n=len(part),win=sum(x["result"]==1 for x in part),
                  draw=sum(x["result"]==0 for x in part),loss=sum(x["result"]==-1 for x in part),win_rate=mean(rates),lo=lo,hi=hi,
                  blue_zero=sum(x["blue_zero"] for x in part),blue_alive=sum(1-x["blue_zero"] for x in part),
                  clock=sum(x["end"]=="clock" for x in part),mean_duration=mean(x["duration"] for x in part),
                  member_seconds=mean(x["member_seconds"] for x in part),switched=len(switched))
                for metric in ("response","recovery"):
                    sub=[x for x in switched if x[metric+"_event"] is not None]
                    fit=survival([x[metric+"_time_s"] for x in sub],[x[metric+"_event"] for x in sub],5) if sub else {}
                    for k in ("events","median","rmst"):
                        row[metric+"_"+k]=fit.get(k)
                    row[metric+"_censored"]=len(sub)-fit["events"] if sub else None
                out.append(row)
    return out

def paired(rows):
    controls=[x for x in rows if x["scenario"]==1000000 and x["group"]!="B1"]
    observed=read(R/"network/verified","games")
    def k(x):return int(x["train_seed"]),int(x["scenario"]),x["opponent"]
    want={(s,1000000,o) for s in SEEDS for o in OPP}
    out=[];examples=[]
    for lag in (5,15,30):
        def lookup(g):
            pool=controls if g in ("B2","B3") else [x for x in observed if int(x["lag"])==lag]
            items=[x for x in pool if x["group"]==g]
            need({k(x) for x in items}==want and len(items)==len(want),"paired keys")
            return {k(x):x for x in items}
        left=lookup("Full")
        for other in ("B2","B3","B4","A1","A2","A3"):
            right=lookup(other)
            matches=[]
            for key in sorted(want):
                a=left[key];b=right[key]
                row=dict(lag=lag,reference=other,train_seed=key[0],scenario=key[1],opponent=key[2],
                    full=a["episode"],control=b["episode"],full_win=int(int(a["result"])==1),control_win=int(int(b["result"])==1),
                    same_path=int(a["digest"]==b["digest"]))
                for name,x in [("full",a),("control",b)]:
                    for col in ("switch_s","recovery_event","recovery_time_s","response_event","response_time_s"):
                        row[name+"_"+col]=x[col]
                matches.append(row)
            examples+=matches
            for seed in ["All",*SEEDS]:
                group=[x for x in matches if seed in ("All",x["train_seed"])]
                diff=[x["full_win"]-x["control_win"] for x in group]
                out.append(dict(lag=lag,reference=other,seed=seed,n=len(group),full=sum(x["full_win"] for x in group),
                    control=sum(x["control_win"] for x in group),gain=diff.count(1),loss=diff.count(-1),same_win=diff.count(0),
                    same_path=sum(x["same_path"] for x in group)))
    return out,examples

def cost():
    arms=read(R/"network/verified","by_arm");out=[]
    for a in arms:
        rivals=[b for b in arms if b["lag"]==a["lag"] and b["group"]!=a["group"]]
        def dominates(b):
            bw,aw=int(b["wins"]),int(a["wins"])
            bt,at=float(b["tokens_per_match"]),float(a["tokens_per_match"])
            return bw>=aw and bt<=at and (bw>aw or bt<at)
        need(all(b["games"]==a["games"]=="12" for b in rivals),"different denominators")
        out.append({**{k:a[k] for k in ("group","lag","games","wins","issued","activated","tokens_per_match","tokens_per_sim_min",
                                             "fallback_fraction","invalid","zero_activation","ai_p99")},
                    "dominated_by":" ".join(b["group"] for b in rivals if dominates(b))})
    return out

def analyze(out):
    rows=records(out)
    pairs,details=paired(rows)
    return dict(baselines=rows,summary=summarize(rows),pairs=pairs,paired_games=details,cost=cost())

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--audit-only",action="store_true")
    a=p.parse_args()
    if not a.audit_only:capture(a.path)
    output=analyze(a.path)
    if not a.audit_only:
        for key,table in output.items():save_table(a.path/f"{key}.csv",table)
    for row in output["summary"]:
        if row["seed"]==row["opponent"]=="All":print(row)
    for row in output["pairs"]:
        if row["seed"]=="All" and row["reference"]=="B3":print(row)
