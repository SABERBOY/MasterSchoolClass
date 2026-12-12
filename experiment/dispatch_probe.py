"""Mechanical falsification case. This never replaces the recorded receiver's verdict."""
import argparse
from pathlib import Path
from collections import Counter
from activation import Scene, invalid
from analyze_online import by_id, save_table
from diagnostics import SEEDS, model
from evaluate import ROOT, POSTURES, read, launch, need

R=ROOT/"results"
E="e97_1000000_3_5_Full"
NETWORK=R/"network/seed97/unit"


def cases_with_dispatch():
    actual=read(R/"network/verified","calls")
    scripts=read(R/"matched","calls")
    rows=[]
    for kind in ["vllm","rule","push"]:
        all_cases=actual if kind=="vllm" else [x for x in scripts if x["selector"]==kind]
        tab={"strict":Counter(),"retarget":Counter()}
        for s in SEEDS:
            path=R/f"verified-replay/network-{s}" if kind=="vllm" else R/f"matched/{kind}/seed{s}/replay"
            games=by_id(read(path,"replay"))
            frames={e:[Scene(r) for r in snapshots] for e,snapshots in games.items()}
            for c in all_cases:
                if not c["first_execution"] or int(c["train_seed"])!=s:
                    continue
                grid=frames[c["episode"]]
                start,receipt,execute=[grid[int(c[k])//5] for k in ("snapshot_tick","receive_tick","first_execution")]
                for label,loose in (("strict",False),("retarget",True)):
                    v=[int(bool(invalid(start,f,c["proposal"],loose))) for f in (receipt,execute)]
                    need(v[1]==int(c["relaxed_invalid" if loose else "invalid"]),"activation disagreement")
                    tab[label][tuple(v)]+=1
                    tab[label]["delayed"]+=int(receipt.tick!=execute.tick)
                    if v[0]!=v[1]:
                        need(receipt.tick<execute.tick,"state changed at same tick")
        for label,d in tab.items():
            rows.append(dict(source=kind,criterion=label,activated=sum(bool(r["first_execution"]) for r in all_cases),
                             deferred=d["delayed"],valid_valid=d[0,0],valid_invalid=d[0,1],
                             invalid_valid=d[1,0],invalid_invalid=d[1,1]))
    return rows


def trace():
    full=by_id(read(R/"verified-replay/network-97","replay"))[E]
    scripted=by_id(read(R/"matched/push/seed97/replay","replay"))[E]
    need(len(full)>27 and len(scripted)>27, "missing dispatch")
    for i in range(27):
        for f in full[i]:
            if f!="active" or i<26:
                need(full[i][f]==scripted[i][f],f"prefix mismatch {f}/{i}")
    need(full[27]["trace"]!=scripted[27]["trace"],"no initial movement difference")
    original=by_id(read(NETWORK,"calls"))[E][4]
    other=by_id(read(R/"matched/push/seed97/unit","calls"))[E][4]
    for k,v in (("request_id","5"),("snapshot_tick","120"),("apply_tick","125"),("focus","8"),
                ("focus_live","1"),("verdict","accepted"),("micro_count","0"),("executed","")):
        need(original[k]==other[k]==v,"unexpected event")
    need(original["proposed"]=="Retreat" and other["proposed"]=="Push","wrong proposal")
    origin=Scene(full[24])
    probes=[]; times=[]
    for i in [24,25,26]:
        now=Scene(full[i])
        times.append(dict(tick=now.tick,focus_index=origin.focus,focus_hp=float(now.p[origin.focus,2]),
                          blue_alive=now.n[0],red_alive=now.n[1],eligible=int(full[i+1]["eligible"]),
                          age=now.tick-origin.tick,drift=float(origin.drift(now)),prefix=full[i]["trace"]))
    need([v["eligible"] for v in times]==[1,0,2] and [v["focus_hp"] for v in times]==[28,13,0],"trajectory mismatch")
    for z in POSTURES:
        # These are derived fork inputs for the existing C# reader. apply_tick is the
        # fork anchor here, never a claim that another message was received at t=130.
        probes.append(dict(original,backend="fixture",apply_tick="130",proposed=z,verdict="forced_fork",
                           executed="",objective_invalid=invalid(origin,Scene(full[26]),z),
                           drift="",prompt_tokens="0",completion_tokens="0",inference_ms="",
                           focus_live="0",pad_live=str(int(Scene(full[26]).pads[origin.pad]>0)),
                           red_center_y=str(Scene(full[26]).r[1]),micro_count="2"))
    return full,scripted,times,probes


def analyze(dest,run=False):
    full,scripted,times,probes=trace()
    origin,at_receipt,at_dispatch=[Scene(full[k]) for k in (24,25,26)]
    if run:
        dest.mkdir(parents=True,exist_ok=False)
        save_table(dest/"fork_inputs.csv",probes)
        for name in ("first","repeat"):
            args=["--calls",str((dest/"fork_inputs.csv").resolve()),"--trace",str((NETWORK/"steps.csv").resolve())]
            launch(dest/name,"consequences",1000000,1,model(97),args)
    need(read(dest,"fork_inputs")==probes,"wrong fork input")
    data=read(dest/"first","forks")
    need(data==read(dest/"repeat","forks"),"fork not reproducible")
    need([r["proposal"] for r in data]==POSTURES,"missing postures")
    need(len({(r["r_hash"],r["fallback"],r["fallback_actions"],r["r_score"],r["r_ticks"]) for r in data})==1,
         "inconsistent fallback")
    rows=[]
    for r in data:
        z=r["proposal"]
        assert_prefix=(r["episode"]==E and r["tick"]=="130" and r["prefix"]==full[26]["trace"])
        need(assert_prefix and r["precondition"]==invalid(origin,at_dispatch,z),"fork state")
        for k in ("p","r"):
            t=int(r[k+"_ticks"])
            need(0<t<=25 and t%5==0 and (t==25 or r[k+"_end"]=="1"),"wrong horizon")
        if z=="Push":
            need(r["p_hash"]==scripted[-1]["trace"] and r["p_end"]=="1","not the same Push ending")
        if z in ("Push","Retreat"):
            need(r["proposal_actions"]==(scripted if z=="Push" else full)[27]["policy_actions"],"incorrect first action")
        rows.append(dict(proposal=z,bound_125=invalid(origin,at_receipt,z),bound_130=r["precondition"],
                         retarget_125=invalid(origin,at_receipt,z,True),retarget_130=invalid(origin,at_dispatch,z,True),
                         actions=r["proposal_actions"],fallback=r["fallback"],fallback_actions=r["fallback_actions"],
                         end_tick=130+int(r["p_ticks"]),ended=int(r["p_end"]),score=float(r["p_score"]),
                         rule_end_tick=130+int(r["r_ticks"]),rule_ended=int(r["r_end"]),rule_score=float(r["r_score"]),
                         difference=float(r["p_score"])-float(r["r_score"])))
    return {"times":times,"branches":rows,"transitions":cases_with_dispatch()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    p.add_argument("--audit",action="store_true")
    a=p.parse_args()
    need(a.audit or not a.path.resolve().is_relative_to(R),"write probes outside results")
    for key,items in analyze(a.path,not a.audit).items():
        if not a.audit:
            save_table(a.path/(key+".csv"),items)
        need(read(a.path,key)==[{k:str(v) for k,v in row.items()} for row in items],f"summary mismatch {key}")
        print(key)
        for r in items:print(r)
