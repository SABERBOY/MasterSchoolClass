"""Short counterfactual branches are interventions, not independent matches or online win-rate rows."""
import json,argparse
from pathlib import Path
from collections import defaultdict
from evaluate import ROOT, launch, read, write, need, np
from diagnostics import SEEDS,model
from analyze_online import save_table
from cohort import wire, BIN

def run(folder,replay,execute=True):
    result=[]
    for seed in SEEDS:
        job=folder/f"seed{seed}"
        plan=json.loads((job/"plan.json").read_text())
        unit=job/"unit"
        need(plan["clock"]=="controlled" and plan["backend"]=="vllm","requires real controlled data")
        calls={(r["episode"],r["request_id"]):r for r in read(unit,"calls") if int(r["apply_tick"])>=0}
        trace={(r["episode"],int(r["tick"])):r for r in read(replay/f"network-{seed}","replay")}
        dest=folder/"branches"/f"seed{seed}"
        if execute and not dest.exists():
            args=["--trace",str((unit/"steps.csv").resolve()),"--calls",str((unit/"calls.csv").resolve())]
            if plan.get("wire")=="shared":args+=wire(plan["capacity"])
            launch(dest,"consequences",plan["scenario"],plan.get("count",1),model(seed),args,BIN)
        forks=read(dest,"forks")
        need(len(forks)==len(calls)==len({(r["episode"],r["request_id"]) for r in forks}),"duplicated or missing fork")
        for row in forks:
            k=(row["episode"],row["request_id"]);c=calls[k]
            f=trace[row["episode"],int(row["tick"])]
            need(f["trace"]==row["prefix"] and row["tick"]==c["apply_tick"],"fork root")
            need(c["objective_invalid"]==row["precondition"] and c["proposed"]==row["proposal"],"mismatched fork conditions")
            need(row["proposal"]!=row["fallback"] or row["proposal_actions"]==row["fallback_actions"],"different actions for same z")
            score=float(row["p_score"])-float(row["r_score"])
            row.update(arm=c["group"],lag=c["lag"],seed=seed,opponent=c["opponent"],scenario=c["scenario"],verdict=c["verdict"],
                       delta=score,same_micro=int(row["proposal_actions"]==row["fallback_actions"]),
                       same_path=int(row["p_hash"]==row["r_hash"]),early=int(min(int(row["p_ticks"]),int(row["r_ticks"]))<25))
            need(not row["same_path"] or abs(score)<.0001,"identical trajectories yield different scores")
            result.append(row)
    return result

def summarize(rows):
    need(rows,"no branches")
    unique={}
    for r in rows:
        key=tuple(r[k] for k in ("seed","scenario","opponent","capacity","tick","prefix","proposal","precondition"))
        if key in unique:
            other=unique[key]
            need(all(other[k]==r[k] for k in ("p_hash","r_hash","p_score","r_score")),"different duplicate outcomes")
        unique[key]=r
    d=np.array([r["delta"] for r in rows])
    return dict(requests=len(rows),unique_roots=len(unique),same_micro=sum(r["same_micro"] for r in rows),same_trajectory=sum(r["same_path"] for r in rows),
                ended_early=sum(r["early"] for r in rows),better=int(np.sum(d>=.0001)),worse=int(np.sum(d<=-.0001)),tied=int(np.sum(abs(d)<.0001)),
                mean_delta=float(d.mean()),median=float(np.median(d)),minimum=float(d.min()),maximum=float(d.max())),list(unique.values())

def table(rows):
    results=[]
    for tag,pred in [("all",lambda r:True),("precondition",lambda r:bool(r["precondition"])),
                     ("drift",lambda r:r["verdict"]=="drift"),("others",lambda r:not r["precondition"] and r["verdict"]!="drift"),
                     ("invalid_executed_on_receipt",lambda r:r["precondition"] and r["verdict"]=="accepted"),
                     ("full_rejected",lambda r:r["arm"]=="Full" and r["verdict"]!="accepted")]:
        part=[r for r in rows if pred(r)]
        if not part:continue
        info,unique=summarize(part)
        results.append(dict(category=tag,weight="all",**info))
        results.append(dict(category=tag,weight="distinct",**summarize(unique)[0]))
    return results

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path);p.add_argument("replay",type=Path)
    p.add_argument("--audit-only",action="store_true")
    a=p.parse_args()
    data=run(a.folder,a.replay,not a.audit_only)
    tab=table(data)
    if not a.audit_only:
        save_table(a.folder/"branches/contrasts.csv",data)
        save_table(a.folder/"branches/summary.csv",tab)
    for x in tab:
        if x["weight"]=="distinct":print(x)
