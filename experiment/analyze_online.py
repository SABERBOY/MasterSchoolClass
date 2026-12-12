"""Integrity checks, costs, and censored response endpoints. Exploratory only."""
from pathlib import Path
import argparse, collections, csv, json, statistics
from evaluate import ROOT, read, write, need, np, POSTURES

def by_id(items):
    d=collections.defaultdict(list)
    for r in items:d[r["episode"]].append(r)
    return d
def frac(a,b):return a/b if b else None
def percentile(x,p):
    return float(np.quantile(x,p,method="inverted_cdf")) if len(x) else None
def mean(x):return statistics.mean(x) if x else None
def total(r):return int(r["prompt_tokens"])+int(r["completion_tokens"])
def objective(c):
    if c["proposed"]=="Hold":return "" if int(c["pad_live"]) else "cover"
    if c["proposed"]=="Retreat":return ""
    if not int(c["focus_live"]):return "target"
    if c["proposed"]=="Flank" and float(c["red_center_y"])>4:return "path"
    return ""

def response(steps,end):
    # A step records the selected action at t and HP after the interval [t,t+5).
    switch=next((int(r["tick"]) for r in steps if int(r["switched"])),None)
    result={"switched":switch is not None,"switch_s":None,"response_time_s":None,"response_event":None,
            "recovery_time_s":None,"recovery_event":None}
    if switch is None:return result
    hp={0:0.}
    executed=[]
    for x in steps:
        tick=int(x["tick"])
        hp[tick+5]=float(x["blue_hp"])-float(x["red_hp"])
        if int(x["micro_count"])>0:executed.append((tick,x["active"]))
    known=[z for t,z in executed if t<=switch]
    observed=next((t for t,z in executed if t>switch and known and z!=known[-1]),None)
    rec=next((t for t in range(switch+20,end+1,5) if hp[t]+1.e-5>=hp[t-10] and hp[t-10]+1.e-5>=hp[t-20]),None)
    result.update(switch_s=switch/10,response_time_s=((observed or end)-switch)/10,response_event=int(observed is not None),
                  recovery_time_s=((rec or end)-switch)/10,recovery_event=int(rec is not None))
    return result

def audit(path,partial=False):
    unit=path/"unit"
    plan=json.loads((path/"plan.json").read_text()) if (path/"plan.json").exists() else None
    if not partial:need((unit/"complete.txt").exists(),"incomplete Unity run")
    matches=read(unit,"online");calls=by_id(read(unit,"calls"));steps=by_id(read(unit,"steps"));frames=by_id(read(unit,"frames"))
    records=[json.loads(l) for l in (path/"rpc.jsonl").read_text(encoding="utf-8-sig").splitlines() if l]
    logs={(x["query"]["episode"],x["query"]["request_id"]):x for x in records}
    need(len(logs)==len(records),"repeated RPC id")
    ids={r["episode"] for r in matches}
    need(len(ids)==len(matches) and ids,"bad episode set")
    if not partial:
        need(set(calls)==set(steps)==set(frames)==ids,"unmatched logs")
        need(sum(len(rows) for rows in calls.values())==len(logs),"RPC count")
    if plan and not partial:
        scenarios=range(plan["scenario"],plan["scenario"]+plan.get("count",1))
        want={(s,g,o,l) for s in scenarios for g in plan["arms"] for o in plan["styles"] for l in plan["lags"]}
        need(want=={(int(r["scenario"]),r["group"],r["opponent"],int(r["lag"])) for r in matches} and len(want)==len(matches),"unpaired conditions")
    for m in matches:
        k=m["episode"];group=m["group"];lag=int(m["lag"]);end=int(m["ticks"])
        cs=calls[k];ts=steps[k]
        need(int(m["issued"])==len(cs) and int(m["accepted"])+int(m["rejected"])+int(m["unapplied"])==len(cs),"accounting")
        need(sum(total(c) for c in cs)==total(m),"token accounting")
        need([int(t["tick"]) for t in ts]==list(range(0,end,5)),"tick gaps")
        need(sum(int(t["switched"]) for t in ts)==int(m["switches"]),"switch mismatch")
        need(int(m["first_switch"])==next((int(t["tick"]) for t in ts if int(t["switched"])), -1),"switch time mismatch")
        need(int(m["startup_ticks"])==5*sum(t["source"]=="startup" for t in ts),"startup mismatch")
        need(int(m["fallback_ticks"])==5*sum(t["source"]=="fallback" for t in ts),"fallback mismatch")
        need(sum(c["verdict"]=="ended" for c in cs)==int(m["unapplied"]),"unapplied")
        need(sum(c["verdict"]=="accepted" for c in cs)==int(m["accepted"]),"accepted")
        prev=-1
        for j,c in enumerate(cs,1):
            snap=int(c["snapshot_tick"]);act=int(c["apply_tick"]);v=c["verdict"]
            need(int(c["request_id"])==j and snap>=prev and snap%5==0,"more than one in flight")
            need(snap<end and (j!=1 or snap==0),"request time")
            if group=="B4":need(snap%50==0,"periodic trigger")
            if group!="B4" and j>1:need(snap-int(cs[j-2]["snapshot_tick"])>=20,"event spacing")
            record=logs[(k,j)];q=record["query"];r=record["reply"]
            need(not record["error"] and c["proposed"] in POSTURES and c["proposed"]==r["tag"],"model reply")
            need(r["backend"]==c["backend"]==m["backend"],"backend")
            if plan:need(m["backend"]==plan["backend"] and int(m["train_seed"])==plan["seed"] and plan["scenario"]<=int(m["scenario"])<plan["scenario"]+plan.get("count",1),"plan mismatch")
            need(q["snapshot_tick"]==snap==r["snapshot_tick"] and r["request_id"]==j and r["episode"]==k,"routing")
            need(q["history"]==(group!="A2"),"history flag")
            if group=="A2":need(q["closing"]==0 and q["hp_swing"]==0 and "trend" not in record["wire"]["messages"][-1]["content"],"A2 leakage")
            if plan and plan["prompt"] in ("v3","v4","v5") and group!="A2":need("trend" in record["wire"]["messages"][-1]["content"],"missing history")
            if plan and plan.get("wire")=="shared":
                for key in ["closing","distance","pad_distance"]:
                    need(abs(q[key]-round(q[key],1))<0.0001,"inconsistent precision")
                prompt=record["wire"]["messages"][-1]["content"]
                need(not any(secret in prompt for secret in [q["episode"],m["opponent"],m["scenario"],"snapshot_tick"]),"private state leak")
            need(total(r)==total(c) and (total(c)>0)==(m["backend"]=="vllm"),"unmeasured tokens")
            if act==-1:
                need(v=="ended" and j==len(cs) and not c["executed"],"ended flag")
                if lag>0:need(snap+lag>=end,"undelivered in time")
                continue
            need(snap<act<end and act%5==0 and (lag<0 or act-snap==lag),"wrong delivery")
            prev=act
            now=ts[act//5]
            need(objective(c)==c["objective_invalid"],"execution precondition mismatch")
            if group=="A3":need(v=="accepted","no gate rejected")
            elif group=="A1":need(v==("ttl" if act-snap>15 else "accepted"),"TTL rule")
            elif plan:
                if act-snap>35:need(v=="timeout","timeout")
                elif objective(c):need(v==objective(c),"ordered guard checks")
                elif float(c["drift"])>=plan["theta"]:need(v=="drift","drift")
                else:need(v in ("accepted","cooldown"),"unexplained rejection")
            if v=="accepted":
                need(now["active"]==c["proposed"] and now["source"]=="llm","accepted posture not forwarded")
                need(c["executed"]==(c["proposed"] if int(now["micro_count"]) else ""),"execution")
            else:need(not c["executed"] and now["source"]=="fallback","rejection path")
        activated=[c for c in cs if c["executed"]]
        need(int(m["activations"])==len(activated),"activation count")
        need(int(m["invalid"])==sum(bool(objective(c)) for c in activated),"invalid count")
        m.update(response(ts,end))
        m["tokens"]=total(m)
        m["invalid_rate"]=frac(int(m["invalid"]),int(m["activations"]))
        m["tokens_per_sim_min"]=total(m)*600/end
        m["ai_p99_ms"]=percentile([float(t["ai_ms"]) for t in ts],.99)
    return matches,calls,steps,frames

def save_table(target,rows):
    with target.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def aggregate(folder,paths):
    episodes=[]; calls={}; steps={}; frames={}
    for p in paths:
        m,c,s,f=audit(p)
        need(not(c.keys()&calls.keys()),"duplicate episode")
        episodes.extend(m);calls.update(c);steps.update(s);frames.update(f)
    save_table(folder/"episodes.csv",episodes)
    def reduce(rows):
        ev=[c for m in rows for c in calls[m["episode"]]]
        times=[float(t["ai_ms"]) for m in rows for t in steps[m["episode"]]]
        periods=[float(t["delta_ms"]) for m in rows for t in frames[m["episode"]]]
        def S(k):return sum(int(x[k]) for x in rows)
        changed=[m for m in rows if m["switched"]]
        refused=[c for c in ev if c["verdict"] not in ("accepted","ended")]
        return dict(n=len(rows),wins=sum(int(x["result"])>0 for x in rows),draws=sum(int(x["result"])==0 for x in rows),
                    issued=len(ev),accepted=S("accepted"),rejected=S("rejected"),ended=S("unapplied"),activated=S("activations"),
                    invalid=S("invalid"),invalid_fraction=frac(S("invalid"),S("activations")),
                    zero_activation=sum(int(r["activations"])==0 for r in rows),fallback=S("fallback_ticks")/S("ticks"),
                    startup=S("startup_ticks")/S("ticks"),tokens=S("tokens"),tokens_per_match=S("tokens")/len(rows),
                    tokens_per_sim_min=S("tokens")*600/S("ticks"),tokens_rejected=sum(total(c) for c in refused),
                    tokens_ended=sum(total(c) for c in ev if c["verdict"]=="ended"),
                    rejection_inference_ms=sum(float(c["inference_ms"]) for c in refused),
                    p50_ai_ms=percentile(times,.5),p99_ai_ms=percentile(times,.99),max_ai_ms=max(times),
                    p99_frame_period_ms=percentile(periods,.99),p99_inference_ms=percentile([float(c["inference_ms"]) for c in ev],.99),
                    switched=len(changed),response_observed=sum(m["response_event"] for m in changed),
                    recovery_observed=sum(m["recovery_event"] for m in changed))
    tab=[]
    for lag in sorted({m["lag"] for m in episodes},key=int):
        for arm in ["Full","A1","A3","B4","A2"]:
            sub=[m for m in episodes if m["lag"]==lag and m["group"]==arm]
            if sub:tab.append(dict(lag=int(lag),arm=arm,**reduce(sub)))
    save_table(folder/"by_arm.csv",tab)
    allcalls=sum((v for v in calls.values()),[])
    allstats=dict(**reduce(episodes),tags=collections.Counter(c["proposed"] for c in allcalls),
                  reasons=collections.Counter(c["verdict"] for c in allcalls),delays=collections.Counter(int(c["apply_tick"])-int(c["snapshot_tick"]) for c in allcalls if c["apply_tick"]!="-1"))
    write(folder/"summary.json",allstats)
    print(folder,allstats)
    return tab

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("path",type=Path);p.add_argument("--partial",action="store_true")
    args=p.parse_args()
    if args.partial:
        m,*_=audit(args.path,True)
        print(len(m),"complete episodes passed",sum(int(x["issued"]) for x in m),"requests")
    else:
        paths=sorted(args.path.glob("seed*"))
        aggregate(args.path,paths if paths else [args.path])
