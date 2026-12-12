"""Matched two-capacity development study. No sealed seeds and no simulated model replies."""
import sys, csv, json, collections, argparse, time, statistics
from pathlib import Path
from evaluate import ROOT, OPP, need, launch, read, write, sha, np
from analyze_online import audit, aggregate, response, save_table
from diagnostics import SEEDS, model
from hardware import bridge
START=1003000
N=2
CAPS=[16,4]
ARMS=["Full","B4","A1","A2","A3"]
BIN=ROOT/"build/diagnostic/Probe.exe"
def read_json(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def wire(cap):return ["--wire","shared","--capacity",str(cap)]
def block(root,cap):return root/f"cap{cap}"
def rotate(order,j):return order[j%len(order):]+order[:j%len(order)]

def collect(root,version,check_dir,stage):
    need(read_json(ROOT/"results/checked/admission.json")["passed"],"actor alignment")
    if stage!="fixture":
        approval=read_json(check_dir/"summary.json")
        need(approval["passed"],"candidate did not meet pilot criteria")
        plan=read_json(check_dir/"decisions/plan.json")
        need(plan["prompt"]==version,"different prompt")
    bridgefile=ROOT/f".tools/bridge-{version}.exe"
    if stage!="fixture":need(plan["bridge"]==sha(bridgefile),"different bridge")
    theta=read_json(ROOT/"results/checked/calibration/threshold.json")["theta"]
    if stage in ("fixture","collect"):
        root.mkdir(exist_ok=False,parents=True)
        write(root/"design.json",dict(backend="fixture" if stage=="fixture" else "vllm",version=version,
                     seed=START,n=N,capacities=CAPS,scenarios=list(range(START,START+N)),models=SEEDS,
                     bridge=sha(bridgefile),dll=sha(BIN.parent/"Probe_Data/Managed/Assembly-CSharp.dll"),theta=theta))
    else:
        spec=read_json(root/"design.json")
        need(spec["backend"]=="vllm" and spec["version"]==version and spec["bridge"]==sha(bridgefile) and
             spec["dll"]==sha(BIN.parent/"Probe_Data/Managed/Assembly-CSharp.dll") and spec["theta"]==theta,"cannot mix runs")
    fixture=stage=="fixture"
    for cap in (CAPS if not fixture else [4]):
        for seed in ([0]+SEEDS if not fixture else [17]):
            path=block(root,cap)/"controls"/f"seed{seed}"
            if path.exists():
                need((path/"runtime.json").exists(),"partial control output")
                continue
            launch(path,"base",START,N,model(seed),wire(cap),BIN)
    j=0
    for i,s in enumerate(SEEDS if not fixture else [17]):
        for cap in (rotate(CAPS,i) if not fixture else [4]):
            path=block(root,cap)/"network"/f"seed{s}"
            arms=rotate(ARMS,j); styles=rotate(OPP,j) if not fixture else ["Counter"]
            lags=rotate([5,15,30],j)
            j+=1
            if path.exists():
                need(stage=="resume" and (path/"unit/runtime.json").exists(),"partial batch, preserve before retry")
                audit(path)
                continue
            path.mkdir(parents=True,exist_ok=False)
            backend="fixture" if fixture else "vllm"
            plan=dict(seed=s,scenario=START,count=N,capacity=cap,backend=backend,clock="controlled",arms=arms,
                      styles=styles,theta=theta,prompt=version,wire="shared",bridge_sha256=sha(bridgefile),lags=lags)
            write(path/"plan.json",plan)
            args=wire(cap)+["--backend",backend,"--clock","controlled","--arms",",".join(arms),
                       "--opponents",",".join(styles),"--lags",",".join(map(str,lags)),"--theta",str(theta),
                       "--port","18474"]
            with bridge(path,prompt=version,binary=bridgefile,fixture=fixture,port=18474):
                launch(path/"unit","online",START,N,model(s),args,BIN)
            rows,*_=audit(path)
            print("audited",cap,s,len(rows),"games",sum(int(r["issued"]) for r in rows),"requests",flush=True)

def controls(folder,fixture=False):
    rows=[]
    for s in ([17] if fixture else [0]+SEEDS):
        p=folder/"controls"/f"seed{s}"
        def key(r):return (int(r["scenario"]),r["opponent"],r["group"])
        actions=collections.defaultdict(list);times=collections.defaultdict(list)
        for r in read(p,"decisions"):actions[key(r)].append(r)
        for r in read(p,"timing"):times[key(r)].append(float(r["ai_ms"]))
        games=read(p,"matches")
        expected={(sc,o,g) for sc in range(START,START+N) for o in OPP for g in (["B2","B3"] if s else ["B1"])}
        need(len(games)==len(expected) and set(map(key,games))==expected==set(actions)==set(times),"control keys")
        for m in games:
            k=key(m);steps=actions[k];end=int(m["ticks"])
            need(int(m["train_seed"])==s and steps[-1]["trace"]==m["digest"],"control digest")
            need([int(r["tick"]) for r in steps]==list(range(0,end,5)) and len(steps)==len(times[k]),"clock")
            need(all(m[t]==steps[-1][t] for t in ["blue_hp","red_hp","blue_live","red_live","control"]),"terminal fields")
            m.update(response(steps,end))
            m["ai_p99"]=np.quantile(times[k],.99,method="inverted_cdf")
            rows.append(m)
    return rows

def reconstruct(folder,fixture=False,execute=False):
    digest={}
    for s in ([17] if fixture else [0]+SEEDS):
        for kind in (["controls","network"] if s else ["controls"]):
            path=folder/kind/f"seed{s}"
            dest=folder/"replay"/f"{kind}-{s}"
            args=wire(int(folder.name[3:]))
            if kind=="network":
                args+=["--trace",str((path/"unit/steps.csv").resolve())]
                expect={x["episode"]:x["digest"] for x in read(path/"unit","online")}
            else:
                expect={f'e{s}_{r["scenario"]}_{OPP.index(r["opponent"])}_0_{r["group"]}':r["digest"] for r in read(path,"matches")}
            if execute and not dest.exists():launch(dest,"replay",START,N,model(s),args,BIN)
            data=read(dest,"replay")
            observed={x["episode"]:x["trace"] for x in data}
            need(observed==expect and not set(observed)&set(digest),"trajectory mismatch")
            digest.update(observed)
    print(folder,"replay matches",len(digest))
    return digest

def analyze(root):
    spec=read_json(root/"design.json")
    fixture=spec["backend"]=="fixture"
    for cap in ([4] if fixture else CAPS):
        folder=block(root,cap)
        baselines=controls(folder,fixture)
        save_table(folder/"baselines.csv",baselines)
        paths=[folder/"network"/f"seed{s}" for s in ([17] if fixture else SEEDS)]
        aggregate(folder/"network",paths)
        d=reconstruct(folder,fixture,execute=True)
        need(len(d)==(46 if fixture else 416),"incomplete reconstruction")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",choices=["fixture","collect","resume","analyze"])
    p.add_argument("root",type=Path)
    p.add_argument("--version",default="v4")
    p.add_argument("--checks",type=Path,default=ROOT/"results/selector-v4")
    a=p.parse_args()
    if a.stage!="analyze":collect(a.root,a.version,a.checks,a.stage)
    analyze(a.root)
