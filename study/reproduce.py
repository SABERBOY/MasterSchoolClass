"""Additional independent Windows replays: scripted runs, paired forks, native controls, real-time trajectory.
The model-reply batches are covered separately by verify.py --full. No inference server is used here.
"""
from common import *
from online import FILES
from a_extra import CONFIG
from g_wall import response_file,clock_player,timetable
from j_prime import schedule_j,relpath,prime_responses,prime_player,compare_loading
from k_collect import FACTOR_BIN
from datetime import datetime
import argparse

def jobs(stages):
    if "A" in stages:
        for s in SEEDS:
            yield (f"A/run/seed{s}","run",1004000,32,s,{},FILES)
            yield (f"A/forks/seed{s}/first","forks",1004000,32,s,dict(branches=E/f"A/derived/seed{s}/choices.csv"),["branches"])
            for name,cfg in CONFIG.items():
                query={k:argform(v) for k,v in cfg.items() if k!="start"}
                yield (f"AX/{name}/run/seed{s}","run",cfg["start"],64,s,query,FILES)
    if "B" in stages:
        for label,start in (("B",2004100),("B9",2004200)):
            yield (f"{label}/forks/first","forks",start,16,17,dict(wire="shared",branches=E/label/"forks/specs.csv"),["branches"])
    if "C" in stages:
        for s in SEEDS:
            yield (f"C/compat/seed{s}","bench",1002000,32,s,dict(profiles="base,p4",fixed="no",middle="no"),["cells","timeline"])
    for stage in "CDFK":
        if stage not in stages:continue
        for plan in sorted((E/stage).rglob("cohort.json")):
            c=load(plan);folder=plan.parent.relative_to(E).as_posix()
            opts=dict(profiles=argform(c["profiles"]),fixed="yes" if c["fixed"] else "no",middle="yes" if c["middle"] else "no")
            if stage=="K":opts["binary"]=FACTOR_BIN
            cols=["cells","timeline"]+(["middle-"+p for p in c["profiles"]] if c["middle"] else [])
            for s in SEEDS:yield (f"{folder}/run/seed{s}","bench",c["start"],c["n"],s,opts,cols)
    if "E" in stages:
        for s in SEEDS:
            yield (f"E/seed{s}/original","forks",1003000,4008,s,dict(wire="shared",branches=E/f"E/seed{s}/specs.csv"),["branches"])
    if "G" in stages:
        for spec in timetable():
            s=spec["seed"]
            yield (f'G/seed{s}/{spec["kind"]}/original',"wall",1009000,1,s,{},FILES)
    if "J" in stages:
        for spec in schedule_j():
            yield (f'J/{relpath(spec).as_posix()}/original',"wall",spec["start"],1,spec["seed"],{"setup":spec["setup"]},FILES)

def run(out,stages,plan=False):
    runs=list(jobs(stages));names=set()
    expected={"A":15,"B":2,"C":9,"D":9,"E":3,"F":3,"G":6,"J":12,"K":3}
    for rel,job,start,n,s,params,cols in runs:
        need(rel not in names,"duplicate job")
        names.add(rel);src=E/rel
        player_meta(src,job,s,start,n)
        for col in cols:
            need(any((src/(col+ext)).is_file() for ext in (".csv",".csv.gz")),rel+" "+col)
        if "branches" in params:need(params["branches"].is_file(),"branch file "+rel)
    require_equal(len(runs),sum(expected[k] for k in stages),"job count")
    if plan:
        print("PASS plan",stages,len(runs),"batches")
        return
    need(not out.exists() and not any(out.is_relative_to(ROOT/n) for n in ("evidence","results","docs","phase2","study")),"new destination")
    out.mkdir(parents=True)
    log=[]
    for j,(rel,job,start,n,s,params,cols) in enumerate(runs,1):
        src=E/rel;dst=out/rel
        print("START",j,len(runs),rel,flush=True)
        if job=="wall":
            replies=dst.parent/"replies.csv"
            create=prime_responses if rel.startswith("J/") else response_file
            create(src.parent,replies)
            compare(src.parent,dst.parent,["replies"])
            if rel.startswith("J/"):
                prime_player(dst,s,params["setup"],replies)
                if params["setup"]=="prepared":compare_loading(src,dst)
            else:clock_player(dst,s,replies)
        else:
            opts=params.copy()
            if "branches" in opts:
                # Only the branch specification is supplied, never the recorded results.
                dest=dst.parent/(dst.name+"-branches.csv")
                dest.parent.mkdir(parents=True,exist_ok=True)
                with raw(opts["branches"]) as f:dest.write_text(f.read(),encoding="utf8",newline="\n")
                opts["branches"]=dest.resolve()
            play(dst,job,start,n,s,**opts)
        m=player_meta(dst,job,s,start,n)
        checks=compare(src,dst,cols)
        log.append(dict(name=rel,assembly=m["assembly"],same_binary=m["assembly"]==load(src/"runtime.json")["assembly"],
                 digests=checks,rows={k:sum(1 for _ in records(dst,k)) for k in cols if k in ("games","cells","branches") or k.startswith("middle-")}))
        write(dst/"confirmed.json",log[-1])
    write(out/"receipts.json",log)
    counts=Counter()
    for row in log:
        for k,v in row["rows"].items():counts["branches" if k.startswith("middle-") else k]+=v
    print("PASS deterministic rows",len(log),"batches",dict(counts),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--stages",default="ABCDEFGJK")
    p.add_argument("--plan",action="store_true")
    p.add_argument("--out",type=Path,default=ROOT/"runs"/("independent-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
    args=p.parse_args()
    if not args.stages or any(v not in "ABCDEFGJK" for v in args.stages) or len(set(args.stages))!=len(args.stages):p.error("expected a subset of ABCDEFGJK")
    run(args.out.resolve(),args.stages,args.plan)
