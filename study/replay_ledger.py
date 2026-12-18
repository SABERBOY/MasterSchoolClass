"""Audit the second, from-archive Windows executions, separate from acquisition replays.
Only the optional --player-check and --other-check paths read new runs. No inference.
"""
from common import *
from online import FILES
from reproduce import jobs
from d_collect import schedule
from f_collect import crossed_schedule
from h_stress import sparse_schedule
from k_collect import jobs_k,location
import argparse,re,math

def scheduled(k=True):
    for s in SEEDS:
        for method in ("script","v3","v9e"):yield f"Loop/{method}/seed{s}"
    for row in schedule():
        for kind in ("v9e","script"):yield "D/"+row["name"]+"/"+kind
    for row in crossed_schedule():
        for method in row["order"]:yield "F/"+row["name"]+"/"+method
    for row in sparse_schedule():yield "H/"+row["name"]
    if k:
        for t in jobs_k():yield "K/"+location(t).as_posix()

def layout(k=True):
    plan={}
    for rel in scheduled(k):
        p=load(E/rel/"plan.json")
        args=("run",p["seed"],p["start"],p["n"])
        plan["scheduled",rel]=(E/rel/"original",FILES,args)
    for rel,job,start,n,s,opts,files in jobs("ABCDEFGJK" if k else "ABCDEFGJ"):
        plan["other",rel]=(E/rel,files,(job,s,start,n))
    require_equal(len(plan),323 if k else 200,"number of replay batches")
    return plan

def review(plan,records_in):
    require_equal(len(records_in),len(plan),"independent run coverage")
    left=dict(plan);summary=[]
    for item in records_in:
        channel=item["channel"];name=item["name"];src,files,args=left.pop((channel,name))
        src_runtime=player_meta(src,*args);meta=item["player"]
        for key in ("seed","job","n","start","actor","unity","parity"):
            require_equal(meta[key],src_runtime[key],name+" "+key)
        need(math.isfinite(meta["wall_seconds"]) and 0<=meta["player_seconds"]<=meta["wall_seconds"]+.001,"new runtime metadata")
        need(re.fullmatch(r"[a-f0-9]{64}",meta["assembly"]) is not None,"assembly hash")
        require_equal(item["same_assembly"],meta["assembly"]==src_runtime["assembly"],"assembly relation")
        require_equal(set(files),set(item["digests"]),"checked table set")
        for f in files:
            require_equal(normhash(src/(f+".csv")),item["digests"][f],name+" "+f)
        rows={f:sum(1 for _ in records(src,f)) for f in files if f in ("games","cells","branches") or f.startswith("middle-")}
        require_equal(rows,item["rows"],name+" row counts")
        summary.append(dict(channel=channel,stage=name.split("/")[0],tables=len(files),same=int(item["same_assembly"]),
                            games=rows.get("games",0),cells=rows.get("cells",0),branches=rows.get("branches",0),
                            middle=sum(n for f,n in rows.items() if f.startswith("middle-"))))
    need(not left,"missing rerun")
    def summary_values(a):
        return dict(batches=len(a),**{k:sum(r[k] for r in a) for k in ("tables","same","games","cells","branches","middle")})
    return bins(summary,["channel","stage"],summary_values)+[dict(channel="all",stage="all",**summary_values(summary))]

def assemble(plan,player_dirs,other_dirs):
    stores={}
    for channel,folders in [("scheduled",player_dirs),("other",other_dirs)]:
        for root in folders:
            if channel=="scheduled":
                for path in sorted((root/"player").rglob("identical.json")):
                    rel=path.parent.relative_to(root/"player").as_posix()
                    need((channel,rel) in plan,"unplanned verification "+rel)
                    need((channel,rel) not in stores,"repeated verification")
                    stores[channel,rel]=path.parent
            else:
                for rec in load(root/"receipts.json"):
                    rel=rec["name"]
                    need((channel,rel) not in stores,"repeated verification")
                    check=load(root/rel/"confirmed.json")
                    require_equal(check,rec,"receipt integrity")
                    stores[channel,rel]=root/rel
    result=[]
    for k,(src,cols,args) in plan.items():
        channel,name=k;path=stores.pop(k)
        reported=load(path/"identical.json") if channel=="scheduled" else load(path/"confirmed.json")["digests"]
        require_equal(compare(src,path,cols),reported,name)
        meta=player_meta(path,*args)
        sizes={f:sum(1 for _ in records(path,f)) for f in cols if f in ("games","cells","branches") or f.startswith("middle-")}
        if channel=="other":
            receipt=load(path/"confirmed.json")
            require_equal(receipt["rows"],sizes,name+" secondary rows")
            require_equal(receipt["assembly"],meta["assembly"],name+" secondary program")
            require_equal(receipt["same_binary"],meta["assembly"]==load(src/"runtime.json")["assembly"],name+" secondary assembly relation")
        result.append(dict(channel=channel,name=name,same_assembly=meta["assembly"]==load(src/"runtime.json")["assembly"],
                           player=meta,rows=sizes,digests=reported))
    need(not stores,"unplanned rows")
    return result

def ledger(output,players,others,exclude_k=False):
    need(bool(players)==bool(others),"recorded archive or both sources of independent replay")
    need(not exclude_k or players,"partial ledger requires fresh runs")
    if not output.resolve()==(E/"Reproduction").resolve() or not players:
        need(not any(output.resolve().is_relative_to(ROOT/k) for k in ("evidence","results","docs","study","phase2")),"choose a new run directory")
    plan=layout(not exclude_k)
    if players or others:
        content=assemble(plan,players,others)
    else:
        content=load(E/"Reproduction/receipts.json")
    values=review(plan,content)
    if not (players or others):
        expected_programs={stage:load(E/stage/"derived/summary.json")["assembly"] for stage in ("D","K","G","J")}
        for r in content:
            k=r["name"].split("/")[0]
            require_equal(r["player"]["assembly"],expected_programs.get(k,expected_programs["D"]),r["name"]+" published replay program")
    output.mkdir(parents=True,exist_ok=False)
    write(output/"receipts.json",content)
    table(output/"audit.csv",values)
    if not (players or others):
        for f in output.iterdir():require_equal(normhash(f),normhash(E/"Reproduction"/f.name),f.name)
    print("Reproduction PASS",values[-1])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--player-check",action="append",type=Path,default=[])
    p.add_argument("--other-check",action="append",type=Path,default=[])
    p.add_argument("--exclude-k",action="store_true")
    a=p.parse_args()
    ledger(a.out,a.player_check,a.other_check,a.exclude_k)
