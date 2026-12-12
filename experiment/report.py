"""Build a static browser replay from audited files only. No external assets or service."""
from __future__ import annotations
import json,argparse
from pathlib import Path
from evaluate import ROOT, OPP, read, need
from analyze_online import by_id
from diagnostics import SEEDS
R=ROOT/"results"
def js(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def num(x):
    if x=="":return None
    try:return int(x)
    except ValueError:pass
    try:return round(float(x),7)
    except ValueError:return x
def data(rows):return [{k:num(v) for k,v in r.items()} for r in rows]
def compress_frames(rows):
    frames=[]
    for r in rows:
        p=[round(float(v),2) for v in r["pawns"].split()]
        chips=[int(v) for v in r["pads"].split()]
        frames.append([int(r["tick"]),r["active"],r["mode"],float(r["control"]),chips,p,r["trace"],
                       r.get("emergency",""),r.get("policy_actions","")])
    return frames
def network(source,replay,label,kind,capacity=16,variant=None):
    case=[]
    if variant:
        results=source.parent
        games=[r for r in read(results,"episodes") if r["selector"]==variant]
        calls=by_id([r for r in read(results,"calls") if r["selector"]==variant])
    else:
        results=source/"verified"
        games=read(results,"games")
        calls=by_id(read(results,"calls"))
    forks=source/"branches/contrasts.csv"
    costs={(x["episode"],x["request_id"]):x for x in read(forks.parent,"contrasts")} if forks.exists() else {}
    for seed in SEEDS:
        loc=source/f"seed{seed}/unit"
        steps=by_id(read(loc,"steps"))
        raw={(c["episode"],c["request_id"]):c for c in read(loc,"calls")}
        allframes=by_id(read(loc.parent/"replay" if variant else replay/f"{kind}-{seed}","replay"))
        if variant:
            ends={r["episode"]:r["end"] for r in read(loc,"online")}
        for row in games:
            if int(row["train_seed"])!=seed:continue
            key=row["episode"]
            if kind=="warm" and row["opponent"]=="Aggressive":continue
            fs=compress_frames(allframes[key])
            need(fs[-1][6]==row["digest"],"replay mismatch")
            controls=[[s["active"],s["source"],s["red_mode"],int(s["micro_count"]),int(s["switched"]),float(s["ai_ms"])] for s in steps[key]]
            if variant:
                for x in controls:
                    if x[1]=="llm":x[1]=variant
                row.update(group=variant,end=ends[key],tokens=0,
                           switch_s=int(row["first_switch"])/10 if int(row["first_switch"])>=0 else "")
            need(len(controls)+1==len(fs),"incorrect number of steps")
            events=[]
            for c in calls[key]:
                k=key,c["request_id"];b=costs.get(k);orig=raw[k]
                events.append(dict(id=int(k[1]),snap=int(c["snapshot_tick"]),receipt=num(c["receive_tick"]),execute=num(c["first_execution"]),
                     proposal=c["proposal"],verdict=c["verdict"],cause=c["cause"],loose=num(c["relaxed_invalid"]),
                     tokens=int(c["tokens"]),ms=round(float(c["inference_ms"]),1),drift=round(float(orig["drift"]),4),
                     delta=round(float(b["delta"]),2) if b else None,rule=b["fallback"] if b else None,
                     focus=int(orig["focus"]),pad=int(orig["pad"]),condition=orig["objective_invalid"]))
            case.append(dict(dataset=label,seed=seed,scene=int(row["scenario"]),opp=row["opponent"],arm=row["group"],lag=int(row["lag"]),
                result=int(row["result"]),end=row["end"],id=variant+"/"+key if variant else key,capacity=capacity,frames=fs,decisions=controls,requests=events,
                source=loc.relative_to(ROOT).as_posix(),verified=results.relative_to(ROOT).as_posix(),tokens=int(row["tokens"]),
                response=num(row["response_time_s"]),recovery=num(row["recovery_time_s"]),responseEvent=num(row["response_event"]),
                recoveryEvent=num(row["recovery_event"]),switch=num(row["switch_s"])))
    return case

def add_controls(results):
    source=R/"matched"
    results["suites"]["matched"]=dict(title="补充 · 同条件脚本",scripted=True)
    for name in ("rule","push"):
        results["cases"]+=network(source/name,None,"matched",None,variant=name)
    games={x["id"]:x for x in results["cases"] if x["dataset"] in ("dev","matched")}
    for row in data(read(source,"pairs")):
        reference=row["control"]
        full=games[row["episode"]]
        control=games[reference+"/"+row["episode"]]
        need(all(full[k]==control[k] for k in ("scene","seed","opp","lag")) and
             full["result"]==row["full_result"] and control["result"]==row["control_result"],"wrong supplement")
        item=dict(lag=full["lag"],reference=reference,train_seed=full["seed"],scenario=full["scene"],
                  opponent=full["opp"],full=full["id"],control=control["id"],
                  same_path=int(row["first_state_difference"] is None),detail=row)
        for side,x in [("full",full),("control",control)]:
            item[side+"_switch_s"]=x["switch"]
            for label in ("response","recovery"):
                item[side+"_"+label+"_time_s"]=x[label]
                item[side+"_"+label+"_event"]=x[label+"Event"]
        results["duels"].append(item)
    results["matched"]=data(read(source,"differences"))
    results["dispatch"]={k:data(read(R/"dispatch",k)) for k in ("times","branches","transitions")}

def baselines(replay,label,cap=16,cohort=None):
    games=[]
    for seed in [0]+SEEDS:
        kind="controls" if cohort else "base"
        series=by_id(read(replay/f"{kind}-{seed}","replay"))
        src=cohort/f"controls/seed{seed}" if cohort else R/"checked"/(f"ppo{seed}" if seed else "B1")/"base"
        for r in read(src,"matches"):
            key=f'e{seed}_{r["scenario"]}_{OPP.index(r["opponent"])}_0_{r["group"]}'
            if key not in series:continue
            fs=compress_frames(series[key])
            need(fs[-1][6]==r["digest"],"baseline digest")
            controls=[]
            for i,s in enumerate(fs[1:]):
                f=fs[i]
                live=sum(h>0 for h in f[5][2:15:3])
                controls.append([s[1],r["group"],s[2],live-s[7].count("1") if seed else 0,int(f[2]!=s[2]),None])
            games.append(dict(dataset=label,seed=seed,scene=int(r["scenario"]),opp=r["opponent"],arm=r["group"],lag=0,result=int(r["result"]),
                end=r["end"],id=key,capacity=cap,frames=fs,decisions=controls,requests=[],source=src.relative_to(ROOT).as_posix(),tokens=0))
    return games

def build(cohort=None):
    base=R/"checked";replay=R/"verified-replay"
    results={}
    results["align"]=js(base/"admission.json")["seeds"]
    results["baseline"]={str(s):js(base/(f"ppo{s}" if s else "B1")/"base/readout.json") for s in [0]+SEEDS}
    results["middle"]=data(read(R/"midgame","comparison"))
    results["capacity"]=js(R/"capacity/summary.json")
    results["precision"]=data(read(R/"precision","summary"))
    results["agreement"]=js(R/"precision/agreement.json")
    results["endpoints"]=data(read(R/"endpoints","summary"))
    results["pairs"]=data(read(R/"endpoints","pairs"))
    results["duels"]=data(read(R/"endpoints","paired_games"))
    results["cost"]=data(read(R/"endpoints","cost"))
    results["recovery"]=data(read(R/"network/verified","recovery_summary"))
    results["order"]=js(R/"smv-order/totals.json")
    results["fences"]=js(R/"smv-shuffled/fences.json")["totals"]
    results["calibration"]=js(base/"calibration/threshold.json")
    results["transfer"]=js(base/"transfer/threshold.json")
    results["hardware"]=js(R/"hardware-v1/summary.json")
    results["validation"]={d.name:js(d/"summary.json") for d in sorted(R.glob("selector-v*")) if (d/"summary.json").exists()}
    results["noPad"]={d.name:js(d/"no_pad/summary.json") for d in sorted(R.glob("selector-v*")) if (d/"no_pad/summary.json").exists()}
    results["training"]={}
    for s in SEEDS:
        meta=js(R/f"ppo{s}/metadata.json")
        curve=js(R/f"ppo{s}/curves.json")
        results["training"][s]=dict(steps=meta["steps"],seconds=meta["seconds"],
                  reward=curve["Environment/Cumulative Reward"],entropy=curve["Policy/Entropy"])
    results["registry"]=read(base/"audit","registry")
    results["offline"]={k:js(R/f"smv-{k}/totals.json") for k in ["v1","shuffled"] if (R/f"smv-{k}/totals.json").exists()}
    results["stress"]=data(read(R/"smv-stress","summary"))
    results["cases"]=[]
    results["suites"]={}
    def add(name,title,src,trace,kind,cap,also=None):
        cases=network(src,trace,name,kind,cap)
        if also:cases+=baselines(trace,name,cap,also if isinstance(also,Path) else None)
        results["cases"].extend(cases)
        results["suites"][name]=dict(title=title,capacity=cap,source=src.relative_to(ROOT).as_posix(),
                 arms=data(read(src/"verified","by_arm")),summary=js(src/"verified/summary.json"),
                 branches=data(read(src/"branches","summary")) if (src/"branches/summary.csv").exists() else [])
    add("dev","第一轮 · 固定延迟",R/"network",replay,"network",16,True)
    add("wall","第一轮 · 冷启动墙钟",R/"wall",replay,"wall",16)
    if (R/"warm/verified/summary.json").exists():add("warm","第一轮 · 预热后墙钟",R/"warm",replay,"warm",16)
    add_controls(results)
    if cohort:
        for cap in [16,4]:
            path=cohort/f"cap{cap}"
            add(f"cap{cap}",f"第二轮 · 容量 {cap}",path/"network",path/"replay","network",cap,path)
    cases=results["cases"]
    need(len(cases)==len({(r["dataset"],r["id"]) for r in cases}),"duplicate replay")
    need(len([r for r in cases if r["dataset"]=="dev"])==208,"pilot incomplete")
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cohort",type=Path)
    p.add_argument("--output",type=Path,default=ROOT/"report/data.js")
    a=p.parse_args()
    report=build(a.cohort.resolve() if a.cohort else None)
    a.output.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(report,separators=(",",":"),ensure_ascii=False,allow_nan=False)
    a.output.write_text("window.ARENA = "+raw+";\n",encoding="utf-8")
    print(len(report["cases"]),"recordings",len(raw),"characters")
