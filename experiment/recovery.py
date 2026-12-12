"""Descriptive sensitivity analysis. Keep censored cases and mark outcomes measured before any change."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import argparse
from evaluate import ROOT, read, need
from analyze_online import by_id,response,save_table
from diagnostics import SEEDS
from inference import survival

def outcomes(folder):
    games=read(folder/"verified","games")
    calls=by_id(read(folder/"verified","calls"))
    steps=by_id([r for s in SEEDS for r in read(folder/f"seed{s}/unit","steps")])
    rows=[]
    for g in games:
        e=g["episode"];end=int(g["ticks"]);switch=int(g["first_switch"])
        if switch<0:continue
        data=steps[e]
        hp={0:0.}
        old=None;changed=None
        for r in data:
            t=int(r["tick"])
            hp[t+5]=float(r["blue_hp"])-float(r["red_hp"])
            if int(r["micro_count"])==0:continue
            if t<=switch:old=r["active"]
            elif changed is None and old is not None and r["active"]!=old:changed=t
        need(old is not None,"undefined prior posture")
        resp=(changed if changed is not None else end)-switch
        need(resp/10==float(g["response_time_s"]) and int(changed is not None)==int(g["response_event"]),"response different")
        source=data[changed//5]["source"] if changed is not None else None
        actual=[r for r in calls[e] if r["first_execution"] and int(r["first_execution"])>switch and r["actual"]!=old]
        fresh=next((int(r["first_execution"]) for r in actual if int(r["snapshot_tick"])>switch),None)
        def recovery(min_change,strict):
            good=lambda delta:delta>min_change+.00001 if strict else delta+.00001>=min_change
            return next((t for t in range(switch+20,end+1,5) if good(hp[t]-hp[t-10]) and good(hp[t-10]-hp[t-20])),None)
        row=dict(episode=e,group=g["group"],train_seed=g["train_seed"],scenario=g["scenario"],lag=g["lag"],opponent=g["opponent"],
             switch_s=switch/10,exposure=(end-switch)/10,prior=old,first_source=source,
             response_time=resp/10,response_event=int(changed is not None),fresh_time=((fresh or end)-switch)/10,
             fresh_event=int(fresh is not None))
        for k,cut,positive in [("recover",0,False),("positive",0,True),("gain6",6,False)]:
            hit=recovery(cut,positive)
            row[k+"_time"]=((hit or end)-switch)/10
            row[k+"_event"]=int(hit is not None)
            if k=="recover":
                need(row["recover_time"]==float(g["recovery_time_s"]) and row["recover_event"]==int(g["recovery_event"]),"recovery different")
                row["recovered_before_change"]=int(hit is not None and (changed is None or hit<changed))
                row["no_change_but_recovered"]=int(hit is not None and changed is None)
        rows.append(row)
    summary=[]
    for group in ["Full","A1","A2","A3","B4"]:
        grp=[r for r in games if r["group"]==group]
        if not grp:continue
        for op in ["All","Balanced","Counter"]:
            base=[r for r in grp if op=="All" or op==r["opponent"]]
            items=[r for r in rows if r["group"]==group and (op=="All" or op==r["opponent"])]
            if not items:continue
            ev=dict(group=group,opponent=op,games=len(base),switched=len(items),no_switch=len(base)-len(items),
                    first_llm=sum(x["first_source"]=="llm" for x in items),
                    first_fallback=sum(x["first_source"]=="fallback" for x in items),
                    before_change=sum(x["recovered_before_change"] for x in items),
                    without_change=sum(x["no_change_but_recovered"] for x in items))
            for typ in ["response","fresh","recover","positive","gain6"]:
                fit=survival([x[typ+"_time"] for x in items],[x[typ+"_event"] for x in items],tau=5)
                ev.update({typ+"_"+k:fit[k] for k in ("events","median","rmst")})
            summary.append(ev)
    return rows,summary

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    rows,summary=outcomes(a.folder)
    save_table(a.folder/"verified/recovery.csv",rows)
    save_table(a.folder/"verified/recovery_summary.csv",summary)
    for row in summary:
        if row["opponent"]=="All":print(row)
