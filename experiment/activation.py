"""Audit actual first dispatch from deterministic replays, independent of Gate.Judge.
Keep original same-tick records intact. Supports both first and second development cohorts.
"""
from __future__ import annotations
from collections import Counter,defaultdict
from pathlib import Path
import json, argparse, math
import numpy as np
from evaluate import ROOT, OPP, need, read, write
from analyze_online import by_id,audit,save_table,frac,percentile,total
from diagnostics import SEEDS

PADS=np.asarray([(x,y) for x in (-6,6) for y in (-6,0,6)],np.float32)
def center(team):
    live=team[team[:,2]>0]
    if not len(live):return np.zeros(2,np.float32)
    return np.add.accumulate(live[:,:2],axis=0)[-1]/np.float32(len(live))
def closest(points,p,mask):
    ids=np.flatnonzero(mask)
    if not len(ids):return -1
    d=points[ids,:2]-p
    return int(ids[np.argmin((d*d).sum(axis=1))])

class Scene:
    def __init__(self,row):
        self.tick=int(row["tick"])
        self.p=np.array(row["pawns"].split(),np.float32).reshape(10,3)
        self.pads=np.array(row["pads"].split(),np.int32)
        need(len(self.pads)==6 and np.all((0<=self.pads)&(self.pads<=16)),"invalid pad status")
        need(np.all(np.abs(self.p[:,:2])<=[15,12]) and np.all((self.p[:,2]>=0)&(self.p[:,2]<=100)),"invalid replay positions")
        self.alive=self.p[:,2]>0
        self.b,self.r=center(self.p[:5]),center(self.p[5:])
        self.n=(int(self.alive[:5].sum()),int(self.alive[5:].sum()))
        self.hp=(np.add.accumulate(self.p[:5,2])[-1],np.add.accumulate(self.p[5:,2])[-1])
        self.gap=float(np.linalg.norm(self.b-self.r))
        self.pad=closest(PADS,self.b,self.pads>0)
        self.pad_distance=float(np.linalg.norm(PADS[self.pad]-self.b)) if self.pad>=0 else -1.
        f=closest(self.p[5:],self.b,self.alive[5:])
        self.focus=f+5 if f>=0 else -1
    def drift(self,now):
        hp=sum(abs(float(a)-float(b)) for a,b in zip(self.hp,now.hp))/1000
        count=sum(abs(a-b) for a,b in zip(self.n,now.n))/10
        movement=min(1,(np.linalg.norm(now.b-self.b)+np.linalg.norm(now.r-self.r))/20)
        spacing=min(1,abs(self.gap-now.gap)/10)
        return .3*hp+.25*count+.25*movement+.2*spacing

def invalid(orig,now,z,allow_retarget=False):
    if z=="Retreat":return ""
    if z=="Hold":
        safe=(now.pads>0).any() if allow_retarget else orig.pad>=0 and now.pads[orig.pad]>0
        return "" if safe else "cover"
    ok=now.n[1]>0 if allow_retarget else orig.focus>=5 and now.alive[orig.focus]
    if not ok:return "target"
    if z=="Flank" and np.float32(now.r[1]+np.float32(8))>12:return "path"
    return ""

def dispatch(calls,steps,end):
    # Do not attribute a later command to a displaced or rejected request.
    for j,c in enumerate(calls):
        when=int(c["apply_tick"])
        first=None
        if c["verdict"]=="accepted":
            stop=end
            if j+1<len(calls) and int(calls[j+1]["apply_tick"])>=0:stop=int(calls[j+1]["apply_tick"])
            for t in range(when,stop,5):
                s=steps[t//5]
                need(s["active"]==c["proposed"] and s["source"]=="llm","posture superseded before next response")
                if int(s["micro_count"])>0:first=t;break
        yield first

def independent(ep,rows,cs,ts,records,shared=False,capacity=16):
    end=int(ep["ticks"])
    need([int(r["tick"]) for r in rows]==list(range(0,end+1,5)) and rows[-1]["trace"]==ep["digest"],"incomplete trace")
    states=[Scene(r) for r in rows]
    need(all(states[0].pads==capacity),"initial charge")
    last=states[-1];bl,rl=last.n
    value=bl-rl if bl*rl==0 else np.float32(last.hp[0]-last.hp[1]+np.float32(rows[-1]["control"]))
    need(int(np.sign(value))==int(ep["result"]),"wrong outcome")
    for j,t in enumerate(ts):
        x=states[j];nxt=states[j+1];f=rows[j+1]
        need(int(t["micro_count"])==int(f["eligible"])==x.n[0]-f["emergency"].count("1"),"preemption")
        need(f["mode"]==t["red_mode"] and f["active"]==t["active"],"action mismatch")
        need(all(abs(nxt.hp[k]-float(t[v]))<.0001 for k,v in enumerate(["blue_hp","red_hp"])),"HP mismatch")
        need(np.all(nxt.pads<=x.pads) and np.all(nxt.p[:,2]<=x.p[:,2]),"increasing charge or hp")
    issued=[]
    for c,executed in zip(cs,dispatch(cs,ts,end)):
        s=int(c["snapshot_tick"]);receive=int(c["apply_tick"]);z=c["proposed"]
        a=states[s//5];prior=states[max(0,s//5-4)]
        q=records[int(c["request_id"])]["query"]
        need([math.ceil(float(v)) for v in a.hp]==[q["blue_hp"],q["red_hp"]] and a.n==(q["blue_alive"],q["red_alive"]),"query HP or count")
        tolerance=.05002 if shared else .00002
        need(abs(a.gap-q["distance"])<=tolerance and abs(a.pad_distance-q["pad_distance"])<=tolerance,"query geometry")
        if q["history"]:
            # The Mono player keeps intermediate precision in this expression, then passes
            # one float to RoundToInt. Rounding after each subtraction changes a half tie.
            swing=np.float32(float(a.hp[0])-float(a.hp[1])-float(prior.hp[0])+float(prior.hp[1]))
            need(round(float(swing))==q["hp_swing"] and abs(prior.gap-a.gap-q["closing"])<=tolerance,"wrong history")
        need((a.focus,a.pad)==(int(c["focus"]),int(c["pad"])),"bound wrong subject")
        b=states[receive//5 if receive>=0 else -1]
        need(abs(a.drift(b)-float(c["drift"]))<.00001,"drift mismatch")
        if receive>=0:
            need(invalid(a,b,z)==c["objective_invalid"],"delivery state disagrees")
            need(int(b.alive[a.focus])==int(c["focus_live"]) and int(a.pad>=0 and b.pads[a.pad]>0)==int(c["pad_live"]),"object liveness")
        # Blank means 'no activation', 0 is an observed valid activation.
        why=loose=None
        if executed is not None:
            at=states[executed//5]
            why=invalid(a,at,z);loose=invalid(a,at,z,True)
            need(not loose or why,"relaxed failed when bound passed")
        need(bool(c["executed"])==(executed is not None and executed==receive),"immediate dispatch differs")
        issued.append(dict(episode=c["episode"],request_id=int(c["request_id"]),arm=c["group"],opponent=c["opponent"],
           scenario=int(c["scenario"]),train_seed=int(c["train_seed"]),lag=int(c["lag"]),snapshot_tick=s,
           receive_tick=receive if receive>=0 else None,verdict=c["verdict"],proposal=z,first_execution=executed,
           wait_after_accept=None if executed is None else executed-receive,
           actual=z if executed is not None else None,invalid=None if why is None else int(bool(why)),
           cause=why or None,relaxed_invalid=None if loose is None else int(bool(loose)),
           tokens=total(c),inference_ms=float(c["inference_ms"])))
    return issued

def totals(rows,calls):
    requests=[x for r in rows for x in calls[r["episode"]]]
    active=[r for r in requests if r["actual"]]
    n=len(active);bad=sum(a["invalid"] for a in active);relaxed=sum(a["relaxed_invalid"] for a in active)
    refused=[a for a in requests if a["verdict"] not in ("accepted","ended")]
    expired=[a for a in requests if a["verdict"]=="ended"]
    accepted=len(requests)-len(refused)-len(expired)
    S=lambda k:sum(int(r[k]) for r in rows)
    changed=[r for r in rows if r["switched"]]
    return dict(games=len(rows),wins=sum(int(r["result"])==1 for r in rows),draws=sum(int(r["result"])==0 for r in rows),
       issued=len(requests),accepted=accepted,rejected=len(refused),ended=len(expired),delivered=accepted+len(refused),
       accept_fraction=frac(accepted,accepted+len(refused)),activated=n,accepted_never_active=accepted-n,
       deferred=sum(a["wait_after_accept"]>0 for a in active),invalid=bad,invalid_fraction=frac(bad,n),
       relaxed_invalid=relaxed,relaxed_fraction=frac(relaxed,n),zero_activation=sum(r["actual_count"]==0 for r in rows),
       invalid_per_match=bad/len(rows),fallback_fraction=S("fallback_ticks")/S("ticks"),startup_fraction=S("startup_ticks")/S("ticks"),
       tokens=S("tokens"),tokens_per_match=S("tokens")/len(rows),tokens_per_sim_min=S("tokens")*600/S("ticks"),
       tokens_rejected=sum(a["tokens"] for a in refused),rejected_ms=sum(a["inference_ms"] for a in refused),
       tokens_ended=sum(a["tokens"] for a in expired),switched=len(changed),responded=sum(r["response_event"] for r in changed),
       recovered=sum(r["recovery_event"] for r in changed),posture_changes=S("changes"))

def process(folder,replay,kind):
    allgames=[];calls={};ai={};frames={};data={}
    for s in SEEDS:
        p=folder/f"seed{s}"
        plan=json.loads((p/"plan.json").read_text())
        need(plan["backend"]=="vllm","fixtures do not belong here")
        matrix,cs,ts,fs=audit(p)
        by_episode=by_id(read(replay/f"{kind}-{s}","replay"))
        records=defaultdict(dict)
        for l in (p/"rpc.jsonl").read_text(encoding="utf-8-sig").splitlines():
            row=json.loads(l);q=row["query"];records[q["episode"]][q["request_id"]]=row
        need(set(by_episode)==set(cs)==set(records),"missing replay")
        for raw in matrix:
            e=raw["episode"]
            need(e not in calls,"duplicate episode")
            items=independent(raw,by_episode[e],cs[e],ts[e],records[e],plan.get("wire")=="shared",plan.get("capacity",16))
            calls[e]=items
            ai[e]=[float(t["ai_ms"]) for t in ts[e]]
            frames[e]=[float(t["delta_ms"]) for t in fs[e]]
            active=[r for r in items if r["actual"]]
            n=len(active);bad=sum(r["invalid"] for r in active)
            raw.update(actual_count=n,actual_invalid=bad,actual_invalid_rate=frac(bad,n),actual_relaxed=sum(r["relaxed_invalid"] for r in active),
                deferred=sum(r["wait_after_accept"]>0 for r in active),fallback_fraction=int(raw["fallback_ticks"])/int(raw["ticks"]),
                startup_fraction=int(raw["startup_ticks"])/int(raw["ticks"]))
            allgames.append(raw)
    def summarize(rows):
        a=[v for r in rows for v in ai[r["episode"]]]
        f=[v for r in rows for v in frames[r["episode"]]]
        c=[t for r in rows for t in calls[r["episode"]]]
        i=[t["inference_ms"] for t in c]
        return dict(**totals(rows,calls),decisions=len(a),over_budget=sum(v>=.5 for v in a),ai_p50=percentile(a,.5),ai_p95=percentile(a,.95),
                    ai_p99=percentile(a,.99),ai_max=max(a),frame_p99=percentile(f,.99),frame_max=max(f),inference_p50=percentile(i,.5),
                    inference_p95=percentile(i,.95),inference_p99=percentile(i,.99))
    def tab(by):
        sets=defaultdict(list)
        for r in allgames:sets[tuple(r[k] for k in by)].append(r)
        return [dict(zip(by,k),**summarize(rows)) for k,rows in sets.items()]
    events=[r for items in calls.values() for r in items]
    summary=dict(**summarize(allgames),proposals=Counter(x["proposal"] for x in events),verdicts=Counter(x["verdict"] for x in events),
          executed=Counter(x["actual"] for x in events if x["actual"]),causes=Counter(x["cause"] for x in events if x["cause"]))
    if kind=="warm":
        summary["warmup"]=summarize([r for r in allgames if r["opponent"]=="Aggressive"])
        summary["measured"]=summarize([r for r in allgames if r["opponent"]!="Aggressive"])
    return {"calls":events,"games":allgames,"by_arm":tab(["group","lag"]),"by_seed":tab(["group","lag","train_seed"]),
            "by_opponent":tab(["group","lag","opponent"]),"by_policy":tab(["group"]),"summary":summary}

def export_tables(folder,replay,kind):
    result=process(folder,replay,kind)
    out=folder/"verified";out.mkdir(exist_ok=True)
    for k,v in result.items():
        if k=="summary":write(out/"summary.json",v)
        else:save_table(out/f"{k}.csv",v)
    print(out,result["summary"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("replay",type=Path)
    p.add_argument("--kind",choices=["wall","network","warm"],default="network")
    a=p.parse_args()
    export_tables(a.path,a.replay,a.kind)
