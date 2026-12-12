"""Re-run the Unity simulation from measured decisions; no network, no model calls."""
import argparse, datetime, json, shutil
from pathlib import Path
from evaluate import ROOT, write, need, read, sha, launch
from diagnostics import SEEDS, model
from analyze_online import save_table, audit
from activation import export_tables
from consequences import run as fork, table as branch_table
from recovery import outcomes
from cohort import wire, BIN

def reconstruct(origin,destination,kind):
    origin=origin.resolve();destination=destination.resolve()
    need(origin.is_dir() and not destination.exists(),"source missing or destination already exists")
    need(origin!=destination and not destination.is_relative_to(ROOT/"results") and
         not destination.is_relative_to(origin),"keep source and archive read-only")
    rep=destination/"replay"
    records=destination/"observed"
    destination.mkdir(parents=True,exist_ok=False)
    stats=dict(kind=kind,episodes=0,frames=0,matched_archive=None,includes_new_inference=False)
    for s in SEEDS:
        p=origin/f"seed{s}"
        t=records/p.name
        plan=json.loads((p/"plan.json").read_text(encoding="utf-8-sig"))
        need(plan["backend"]=="vllm" and plan["seed"]==s,"not a measured run")
        need((plan["clock"]=="controlled")==(kind=="network"),"wrong clock")
        need(("Aggressive" in plan["styles"])==(kind=="warm") or kind=="network","wrong warmup")
        need(json.loads((p/"unit/runtime.json").read_text())["actor"]==sha(model(s)),"wrong actor")
        (t/"unit").mkdir(parents=True)
        for f in ("plan.json","rpc.jsonl","unit/complete.txt","unit/runtime.json","unit/calls.csv",
                  "unit/steps.csv","unit/online.csv","unit/frames.csv"):
            shutil.copyfile(p/f,t/f)
        matrix,*_=audit(t)
        args=["--trace",str(t/"unit/steps.csv")]
        if plan.get("wire")=="shared":args+=wire(plan["capacity"])
        out=rep/f"{kind}-{s}"
        launch(out,"replay",plan["scenario"],plan.get("count",1),model(s),args,BIN)
        frames=read(out,"replay")
        need({r["episode"]:r["trace"] for r in frames}=={x["episode"]:x["digest"] for x in matrix},"trajectory changed")
        stats["frames"]+=len(frames);stats["episodes"]+=len(matrix)
    export_tables(records,rep,kind)
    if kind=="network":
        branches=fork(records,rep)
        save_table(records/"branches/contrasts.csv",branches)
        save_table(records/"branches/summary.csv",branch_table(branches))
        rows,summary=outcomes(records)
        save_table(records/"verified/recovery.csv",rows)
        save_table(records/"verified/recovery_summary.csv",summary)
        stats["counterfactual_pairs"]=len(branches)
    if (origin/"verified").is_dir():
        paths=sorted((origin/"verified").glob("*.csv"))
        if (origin/"branches").is_dir(): paths+=sorted((origin/"branches").glob("*.csv"))
        for f in paths:need(read(f.parent,f.stem)==read(records/f.parent.name,f.stem),f"different table: {f}")
        need(json.loads((origin/"verified/summary.json").read_text())==json.loads((records/"verified/summary.json").read_text()),"summary mismatch")
        stats["matched_archive"]=True;stats["tables_matched"]=len(paths)
    write(destination/"verification.json",stats)
    print(stats,flush=True)
    return stats
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=("network","wall","warm"))
    p.add_argument("--source",type=Path,help="a measured directory containing seed17, seed43 and seed97")
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    reconstruct(args.source or ROOT/"results"/args.kind,args.out or ROOT/"runs"/
                ("reconstruct-"+args.kind+"-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S")),args.kind)
