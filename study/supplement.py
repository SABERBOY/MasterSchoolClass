"""Secondary descriptive tables. Keep censoring, switch eligibility, proposals and real costs separate."""
from common import *
import argparse

def parse(row,ints=(),floats=()):
    for k in ints:row[k]=int(row[k]) if row[k] else None
    for k in floats:row[k]=float(row[k]) if row[k] else None
    return row

def endpoint(rows,k,tau=3):
    observations=[]
    for r in rows:
        if not r["switches"]:
            need(r[k+"_event"] is None and r[k+"_time_s"] is None,"false zero event")
            continue
        time=r[k+"_time_s"];status=r[k+"_event"]
        need(status in (0,1) and .5<=time<=45 and time*2==int(time*2),"time scale")
        limit=(r["ticks"]-r["first_switch"])/10
        need(time<=limit and (status or time==limit),"censoring")
        need(not status or (time>=2 if k=="recovery" else time<limit),"impossible event")
        observations.append((time,status))
    n=len(observations)
    curves=[];risk=n;km=1.;terminal=0.;incidence=0.;median=None
    for t,group in itertools.groupby(sorted(observations),key=lambda x:x[0]):
        g=list(group);d=sum(status for time,status in g);c=len(g)-d
        # Events leave the risk set before censors at a tied measurement time.
        km*=1-d/risk
        incidence+=d/n;terminal+=c/n
        if median is None and km<=.5:median=t
        curves.append(dict(time_s=t,at_risk=risk,events=d,censored=c,km_event=1-km,
                           event_before_terminal=incidence,terminal_without_event=terminal))
        risk-=len(g)
    need(risk==0 and (not n or abs(incidence+terminal-1)<1e-10),"risk set")
    ended=sum(t<tau and not e for t,e in observations)
    seen=sum(t<=tau and e for t,e in observations)
    before=[u["km_event"] for u in curves if u["time_s"]<=tau]
    observed=before[-1] if before else 0.
    # No extension of a positive survival tail beyond all follow-up.
    supported=bool(n) and (max(t for t,e in observations)>=tau or observed==1)
    all_events=sum(e for t,e in observations)
    summary=dict(metric=k,matches=len(rows),switches=n,unswitched=len(rows)-n,switch_rate=proportion(n,len(rows)),
        events=all_events,censored=n-all_events,km_median_s=median,tau_s=tau,observed_by_tau=seen,
        terminal_before_tau=ended,km_by_tau=observed if supported else None,observed_fraction=proportion(seen,n),
        upper_if_unknown=proportion(seen+ended,n))
    return summary,curves

def cost(group):
    n=sum(x["tokens"] for x in group);steps=sum(x["decisions"] for x in group)
    events=[c for x in group for c in x["events"]]
    K=("executed","rejected","ended","replaced","no_member","blocked")
    out=Counter();tokens=Counter()
    for e in events:
        code="blocked" if e["resolution"].startswith("blocked_") else e["resolution"]
        need(code in K,"missing cost category")
        out[code]+=1;tokens[code]+=e["tokens"]
    need(sum(tokens.values())==n,"missing tokens")
    s=lambda k:sum(x[k] for x in group)
    response=[x["ms"] for x in events if x["ms"] is not None]
    need(s("issued")==len(events) and out["executed"]==s("executed"),"cost denominator")
    return dict(matches=len(group),requests=len(events),inferences=s("invocations"),tokens=n,
          tokens_per_game=n/len(group),tokens_per_sim_min=n*120/steps,tokens_per_execution=proportion(n,s("executed")),
          unused_fraction=proportion(n-tokens["executed"],n),unused_tokens=n-tokens["executed"],
          zero_activation=sum(x["executed"]==0 for x in group),same_label=sum(x["repeat"] for x in group),
          consecutive_comparisons=sum(max(0,x["executed"]-1) for x in group),changes=s("policy_shifts"),
          service_ms=sum(response) if response else None,
          **{k+"_count":out[k] for k in K},**{k+"_tokens":tokens[k] for k in K})

def opening(group):
    """Post-H diagnostic. Each game supplies exactly one opening proposal."""
    fields=Counter()
    later=Counter();applied=Counter()
    for g in group:
        events=g["events"]
        need(len(events)==g["issued"] and events[0]["id"]=="1" and events[0]["snap"]=="0","opening")
        a=events[0]
        for title,subset in (("first",events[:1]),("later",events[1:])):
            for c in subset:
                fields[title+"_requests"]+=1
                fields[title+"_tokens"]+=c["tokens"]
                fields[title+"_push"]+=int(c["tag"]=="Push")
                fields[title+"_executed"]+=int(c["activate"]>=0)
                fields[title+"_applied_tokens"]+=c["tokens"]*int(c["activate"]>=0)
                fields[title+"_"+c["admission"]]+=1
        if a["admission"]=="drift":fields["first_drift_tokens"]+=a["tokens"]
        later.update(v["tag"] for v in events[1:])
        applied.update(v["tag"] for v in events[1:] if v["activate"]>=0)
    keys=["requests","tokens","push","executed","applied_tokens","accepted","drift","cooldown","cover","ended","ttl","timeout"]
    need(set(later).issubset(POSTURES) and sum(later.values())==fields["later_requests"] and sum(applied.values())==fields["later_executed"],"label census")
    distribution={}
    for label,counts in (("proposed",later),("executed",applied)):
        n=sum(counts.values())
        distribution.update({"later_"+label+"_"+z:counts[z] for z in POSTURES})
        distribution["later_"+label+"_dominant"]=max(counts.values())/n if n else None
        distribution["later_"+label+"_main"]=max(POSTURES,key=lambda z:counts[z]) if n else None
    return dict(games=len(group),first_drift_tokens=fields["first_drift_tokens"],
        **{s+"_"+k:fields[s+"_"+k] for s in ("first","later") for k in keys},**distribution)

def analyses(stages):
    costs=[];times=[];curves=[];costs_total=[];begins=[]
    for stage in stages:
        folder=E/stage/"derived"
        events=grouped([parse(e,("tokens","activate"),("ms",)) for e in records(folder,"events")],["method","episode"])
        units=[]
        for g in records(folder,"units"):
            parse(g,"ticks decisions first_switch switches response_event recovery_event tokens invocations lag executed issued policy_shifts".split(),
                  ["switch_s","response_time_s","recovery_time_s"])
            c=events.pop((g["method"],g["episode"]));tags=[x["tag"] for x in c if x["activate"]>=0]
            g.update(stage=stage,events=c,repeat=sum(a==b for a,b in zip(tags,tags[1:])))
            units.append(g)
        need(not events,"unpaired tickets")
        fields=["stage","profile","method","arm"]
        costs_total.extend(bins(units,fields,cost))
        costs.extend(bins(units,fields+["lag"],cost))
        begins.extend(bins(units,fields+["lag"],opening))
        for extra in (["lag","opponent"],["opponent"]):
            group_fields=fields+extra
            for key,group in grouped(units,group_fields).items():
                info=dict(zip(group_fields,key))
                info.setdefault("lag","all")
                for measure in ["response","recovery"]:
                    item,graph=endpoint(group,measure)
                    row={k:info[k] for k in fields+["lag","opponent"]}
                    times.append(dict(**row,**item))
                    for pt in graph:curves.append(dict(**row,metric=measure,**pt))
    for a,b in zip(costs,begins):
        need(all(a[k]==b[k] for k in fields+["lag"]),"opening cells")
        for k,u in [("tokens","tokens"),("requests","requests"),("executed","executed_count"),("applied_tokens","executed_tokens")]:
            require_equal(b["first_"+k]+b["later_"+k],a[u],"cost partition")
    return dict(cost=costs,cost_total=costs_total,followup=times,curves=curves,opening=begins)

def census():
    records_out=[]
    for stage in ("B","B8","B9","Loop","D","E","F","G","H","J"):
        for f in sorted((E/stage).rglob("rpc.jsonl*"),key=lambda f:f.as_posix()):
            folder=f.parent
            if (folder/"plan.json").exists():
                kind=load(folder/"plan.json")["kind"]
            else:kind=load(folder/"protocol.json")["version"]
            requests=lines(folder/"rpc.jsonl")
            first=len(requests) if f.parent.name=="warm" else 3 if stage=="J" else 2 if stage in ("Loop","D","F","G","H") else 0
            def stats(cases):
                tokens=sum(t["reply"]["prompt_tokens"]+t["reply"]["completion_tokens"] for t in cases)
                inv=sum(len(t["reply"].get("probes",[])) or 1 for t in cases)
                return len(cases),inv,tokens
            need(not any(t["error"] or t["reply"]["backend"]!="vllm" for t in requests),"RPC failure")
            n,a,t=stats(requests[first:]);nw,aw,tw=stats(requests[:first])
            records_out.append(dict(stage=stage,source=folder.relative_to(E).as_posix(),version=kind,requests=n,inferences=a,tokens=t,
                                warm_requests=nw,warm_inferences=aw,warm_tokens=tw))
    keys=("requests","inferences","tokens","warm_requests","warm_inferences","warm_tokens")
    # The Python-only ablation saves complete HTTP responses in groups of five, not Go RPC envelopes.
    for rec in records(E/"I/derived","cost"):
        item=rowint(rec," ".join(keys))
        calls=lines(E/item["source"]/"items.jsonl")
        need(len(calls)==item["warm_inferences"]+item["inferences"],"I model calls")
        for warm in (False,True):
            kind="warm_" if warm else ""
            packets=[c for c in calls if c["warm"]==warm]
            require_equal(len(packets),item[kind+"requests"]*5,"I request count")
            require_equal(sum(r["response"]["usage"]["total_tokens"] for r in packets),item[kind+"tokens"],"I totals")
        records_out.append(item)
    def summary(rs):return dict(files=len(rs),**{k:sum(r[k] for r in rs) for k in keys})
    records_out.sort(key=lambda x:("B B8 B9 Loop D E F G H I J".split().index(x["stage"]),x["source"]))
    totals=bins(records_out,["stage"],summary)
    need(len(totals)==11,"incomplete accounting")
    for r in totals:
        if r["stage"] in ("D","F","H","I","J"):
            s=load(E/r["stage"]/"derived/summary.json")
            require_equal((r["requests"],r["inferences"],r["tokens"]),(s["actual_requests"],s["scored_items"],s["tokens"]),"bill")
            if r["stage"]=="J":
                require_equal((r["warm_requests"],r["warm_inferences"],r["warm_tokens"]),(36,108,s["extra_tokens"]+s["common_tokens"]),"J preparations")
        if r["stage"]=="E":
            s=load(E/"E/derived/summary.json")
            require_equal((r["requests"],r["tokens"]),(s["stats"]["calls"],s["stats"]["tokens"]),"E bill")
        if r["stage"]=="G":
            units=[u for u in load(E/"G/derived/summary.json")["groups"] if u["mode"]=="original"]
            require_equal((r["requests"],r["tokens"]),(sum(u["issued"] for u in units),sum(u["tokens"] for u in units)),"G bill")
    return dict(rpc_files=records_out,rpc_stages=totals,rpc_total=[summary(records_out)])

def paired_maps():
    """Post-read presentation of F's fixed map contrast, including baselines without scheduled delay."""
    from paired import contrast
    rows=[]
    for name,k in [("native","native"),("scheduled","units")]:
        keys=["scene","seed","opponent"]+([] if name=="native" else ["lag"])
        data=list(records(E/"F/derived",k))
        expected_count=4864 if name=="native" else 13824
        need(len(data)==expected_count,"crossed data count")
        for (method,),g in sorted(grouped(data,["method"]).items()):
            pairs=[]
            for sub in grouped(g,keys).values():
                pair={r["profile"]:r for r in sub}
                need(len(sub)==2 and set(pair)=={"base","p16d90"},"map pair")
                pairs.append((pair["p16d90"],pair["base"]))
            r=contrast(pairs,dict(advantage=lambda t:float(t["advantage"])))
            n=1152 if name=="scheduled" else 128 if method=="B1" else 384
            require_equal((r["n"],r["scenes"]),(n,32),"map denominator")
            if name=="scheduled":
                split=[v for v in records(E/"F/derived","map_effects") if v["method"]==method]
                for metric in ("x_wins","y_wins","x_only","y_only","same_digest"):
                    require_equal(sum(int(v[metric]) for v in split),r[metric],"per-lag map measure")
            rows.append(dict(clock=name,method=method,x="p16d90",y="base",**r))
    need(len(rows)==13,"map coverage")
    return rows

def run(out,save=False):
    out.mkdir(parents=True,exist_ok=False)
    tables={**analyses(["Loop","D","F","H"]),**census(),"paired_maps":paired_maps()}
    for name,rows in tables.items():table(out/(name+".csv"),rows)
    for name in ("D","F","Loop","H"):
        actual=sum(v["tokens"] for v in tables["cost"] if v["stage"]==name)
        expected=next(s["tokens"] for s in tables["rpc_stages"] if s["stage"]==name)
        require_equal(actual,expected,"token total")
    if save:archive(out,E/"Synthesis")
    else:
        for f in out.iterdir():require_equal(normhash(f),normhash(E/"Synthesis"/f.name),f.name)
    print("cost and follow-up PASS",tables["rpc_total"])

if __name__=="__main__":run(Path(sys.argv[1]),"--archive" in sys.argv)
