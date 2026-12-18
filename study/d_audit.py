"""Independent checks for D. Only completed cells can be inspected. No early outcome selection."""
from online_audit import *
from d_collect import schedule, COHORTS, ARM_ORDER
from c_audit import verify_batch, resource_stats, archive_bench
from states import semantic, binding
from paired import bootstrap
import argparse

KEY=["profile","method","arm"]
BY=KEY+["lag"]
PRIMARY=("v9e","Watch")
AGAINST=[("v9e",arm) for arm in ARM_ORDER if arm!="Watch"]+[("Rule","Watch"),("Push","Watch")]

def check_events(src,data):
    """Reconstruct states at issue, receipt, eligibility and activation. Keep censored values blank."""
    games,events,perf,paths=data
    roll=grouped(events,["episode"])
    state=Trace(src)
    steps=seq(src,"steps");calls=seq(src,"calls")
    for g in games:
        ep=g["episode"]
        a,ss=next(steps);b,cc=next(calls)
        need(a==b==ep and len(cc)==len(roll[ep,]),"linkage")
        observed={int(s["tick"]):int(s["pre"]) for s in ss}
        last=None
        for c,r in zip(cc,roll[ep,]):
            i=int(c["snap"]);z=c["tag"]
            need(int(c["id"])==r["id"] and r["snap"]==i and z==r["tag"],"ticket")
            receipt,opportunity,activation,release=[int(c[k]) for k in ("receive","opportunity","activation","withdrawn")]
            def reason(t):
                return semantic(state,observed[t],z) if t>=0 else None
            first=reason(activation)
            old=binding(state,observed[i],observed[activation],z) if activation>=0 else None
            need(reason(i)==r["at_issue"],"issue")
            if release>=0:need(activation>=0 and release>activation and reason(release),"revoked")
            r.update(receive=receipt,opportunity=opportunity,withdrawn=release,at_receipt=reason(receipt),
                     at_opportunity=reason(opportunity),E2=first,E1=old,
                     changed_previous=None if last is None or activation<0 else int(z!=last))
            if activation>=0:last=z
        uu=roll[ep,]
        for k,expected in [("executed",sum(r["activate"]>=0 for r in uu)),
            ("E1",sum(bool(r["E1"]) for r in uu)),("E2",sum(bool(r["E2"]) for r in uu)),
            ("prior_loss",sum(bool(r["E2"]) and not r["at_issue"] and bool(r["at_receipt"]) for r in uu)),
            ("wait_loss",sum(bool(r["E2"]) and not r["at_issue"] and not r["at_receipt"] for r in uu)),
            ("withdrawn",sum(r["withdrawn"]>=0 for r in uu))]:
            require_equal(g[k],expected,k+" "+ep)
        g.update(issue_bad=sum(bool(r["at_issue"]) for r in uu),
                 receipt_bad=sum(bool(r["at_receipt"]) for r in uu),
                 available_delivered=sum(r["receive"]>=0 and not r["at_issue"] for r in uu),
                 receipt_loss=sum(bool(r["at_receipt"]) and not r["at_issue"] for r in uu),
                 effective_changes=sum(r["changed_previous"] or 0 for r in uu),
                 repeats=sum(r["changed_previous"]==0 for r in uu))
        need(g["effective_changes"]+g["repeats"]==max(g["executed"]-1,0),"repeat")
        if g["arm"]=="A1" and g["lag"]==30:
            need(g["accepted"]==g["executed"]==g["proposal_steps"]==0 and g["e2_rate"] is None,"TTL exposure")
        if g["arm"]=="A3":need(g["rejected"]==0,"no gate")

def section(src,spec,deep):
    parts=[];receipts=[]
    for kind in ("v9e","script"):
        f=src/spec["name"]/kind
        p=load(f/"plan.json");done=load(f/"done.json")
        expected=dict(seed=spec["seed"],start=spec["start"],n=2,profiles=[spec["profile"]],kind=kind,
                      arms=spec["arms"] if kind=="v9e" else ["Watch"],lags=list(LAGS),
                      selectors=["Model"] if kind=="v9e" else ["Rule","Push"],offload=0,
                      actor=sha(ROOT/f'results/ppo{spec["seed"]}/policy.bin'))
        require_equal({k:p[k] for k in expected},expected,"D plan")
        need(p["utc_start"]<done["utc_end"],"UTC order")
        meta=load(f/"original/runtime.json")
        require_equal(meta["assembly"],load(f/"replay/runtime.json")["assembly"],"frozen build")
        d=game_read(f,deep)
        check_events(f/"original",d)
        need(len(d[0])==(120 if kind=="v9e" else 48),"D block")
        need(len(d[1])*(5 if kind=="v9e" else 0)==sum(g["invocations"] for g in d[0]),"inference counts")
        if kind=="v9e":
            observed=[(e["episode"],e["id"],e["snap"],e["tag"]) for e in d[1]]
            stored=[(r["episode"],int(r["id"]),int(r["tick"]),r["tag"]) for r in records(f,"replay-responses")]
            require_equal(len(stored),len(observed),"responses")
            need(observed==stored,"replay sequence")
        parts.append(d)
        receipts.append(dict(block=spec["name"],kind=kind,assembly=meta["assembly"],start=p["utc_start"],end=done["utc_end"],
            elapsed=meta["wall_seconds"],units=len(d[0]),requests=len(d[1]),tokens=sum(g["tokens"] for g in d[0]),
            warmup_inferences=10 if kind=="v9e" else 0))
    return combine(parts),receipts

def native(src,dst,deep):
    rows=[];times=[];assemblies=set()
    for name,(start,n) in COHORTS.items():
        path=src/"native"/name;target=dst/name
        cfg=load(path/"cohort.json")
        require_equal(cfg,dict(start=start,n=n,profiles=[name],fixed=False,middle=False),"native cohort")
        for s in SEEDS:
            units,timing,_,_,_=verify_batch((path,target,s,cfg,deep))
            assemblies.add(load(path/f"run/seed{s}/runtime.json")["assembly"])
            rows.extend(units);times.extend(timing)
        if not deep:
            for f in target.rglob("*"):
                if f.is_file():require_equal(normhash(f),normhash(path/"derived"/f.relative_to(target)),f.name)
    need(len(assemblies)==1 and len(rows)==336,"native coverage")
    return rows,times,assemblies.pop()

def compare_baselines(games,controls):
    index={(b["profile"],b["method"],b["scene"],b["opponent"],b["seed"]):b for b in controls}
    need(len(index)==len(controls),"duplicate native")
    output=[]
    for (p,lag),units in grouped([g for g in games if (g["method"],g["arm"])==PRIMARY],["profile","lag"]).items():
        for m in ("B1","B2","B3"):
            pairs=[(x,index[p,m,x["scene"],x["opponent"],0 if m=="B1" else x["seed"]]) for x in units]
            used={b["episode"]:b for a,b in pairs}
            need(len(used)==COHORTS[p][1]*4*(1 if m=="B1" else 3),"baseline identity")
            output.append(dict(profile=p,lag=lag,x="v9e_Watch",y=m,y_distinct=len(used),y_distinct_wins=sum(u["result"]==1 for u in used.values()),
                    **contrast(pairs,dict(advantage=lambda r:r["advantage"]))))
    return output

def incidence(data,fields):
    games,events,_,_=data;index=grouped(events,["method","episode"])
    def summary(rows):
        allrows=[c for g in rows for c in index[g["method"],g["episode"]]]
        admitted=Counter(c["admission"] for c in allrows)
        resolved=Counter(c["resolution"] for c in allrows)
        shifted=[r for r in rows if r["switched"]]
        T=lambda key:sum(g[key] for g in rows)
        result={s:T(s) for s in ("issued","issue_bad","delivered","available_delivered","receipt_bad","receipt_loss","accepted",
            "activation_possible","executed","E1","E2","stale","prior_loss","wait_loss","withdrawn","continued_bad","continued_total","effective_changes","repeats")}
        result.update(activation_eligible=T("executed")-T("issued_bad"),unusable_at_issue_executed=T("issued_bad"),
                      bad_when_issued_and_executed=sum(int(bool(c["E2"]) and bool(c["at_issue"])) for c in allrows),
                      invalid_given_activation=proportion(T("E2"),T("executed")),
                      stale_given_eligible=proportion(T("stale"),T("executed")-T("issued_bad")),
                      stale_given_delivery=proportion(T("receipt_loss"),T("available_delivered")),
                      unusable_given_issue=proportion(T("issue_bad"),T("issued")),
                      invalid_continuations=proportion(T("continued_bad"),T("continued_total")),
                      avg_fallback_s=.5*T("fallback")/len(rows),avg_start_s=.5*T("startup")/len(rows),
                      zero=sum(r["executed"]==0 for r in rows),matches=len(rows),switches=T("switches"),switch_matches=len(shifted))
        require_equal(result["E2"],result["stale"]+result["bad_when_issued_and_executed"],"denominators")
        for k in ["ended","ttl","drift","cooldown","target","cover"]:result["admit_"+k]=admitted[k]
        for k in ["replaced","no_member","blocked_timeout","blocked_drift","blocked_cover","blocked_target"]:result["resolve_"+k]=resolved[k]
        need(sum(result["admit_"+k] for k in ["ended","ttl","drift","cooldown","target","cover"])+T("accepted")==T("issued"),"reasons")
        need(sum(v for k,v in result.items() if k.startswith("resolve_"))+T("executed")==T("accepted"),"non-execution")
        for metric in ["response","recovery"]:
            times=[r[metric+"_time_s"] for r in shifted if r[metric+"_event"]]
            result[metric+"_events"]=len(times)
            result[metric+"_censored"]=len(shifted)-len(times)
            result[metric+"_observed_median_s"]=pct(times,.5)
            result[metric+"_within_3s"]=sum(t<=3 for t in times)
            result[metric+"_censored_before_3s"]=sum(r[metric+"_time_s"]<3 and not r[metric+"_event"] for r in shifted)
        return result
    return bins(games,fields,summary)

def by_scene(data):
    def detail(rows):
        t=totals(rows)
        return dict(games=t["games"],wins=t["wins"],draws=t["draws"],activated=t["executed"],invalid=t["E2"],
                    coverage=t["step_coverage"],fallback=t["fallback_fraction"],switch_games=sum(r["switched"] for r in rows))
    return bins(data[0],BY+["scene"],detail)

def reconstruct(src,dest,deep=False,save=False):
    expected=schedule()
    require_equal(load(src/"schedule.json"),expected,"block order")
    need(len(expected)==18,"design")
    dest.mkdir(parents=True,exist_ok=False)
    controls,clocks,assembly=native(src,dest/"native",deep)
    batches=[];timers=[]
    for spec in expected:
        batch,info=section(src,spec,deep)
        batches.append(batch);timers.extend(info)
    need(all(r["assembly"]==assembly for r in timers),"assembly changes")
    need(all(a["end"]<=b["start"] for a,b in zip(timers,timers[1:])),"overlap")
    data=combine(batches);games,events,perf,paths=data
    need(Counter(g["method"] for g in games)==Counter(v9e=2160,Rule=432,Push=432),"cohort sizes")
    out=dest/"derived"
    summary=export(data,out)
    table(out/"blocks.csv",timers)
    table(out/"native.csv",controls);table(out/"native_cpu.csv",clocks)
    native_rows=bins(controls,["profile","method"],resource_stats)
    table(out/"native_rates.csv",native_rows)
    table(out/"paired_native.csv",compare_baselines(games,controls))
    for suffix,extra in [("",[]),("_seed",["seed"]),("_opponent",["opponent"])]:
        table(out/("paired"+suffix+".csv"),[row for other in AGAINST for row in matching(data,PRIMARY,other,["profile","lag"]+extra)])
    table(out/"by_scene.csv",by_scene(data))
    for suffix,fields in [("total",KEY),("lag",BY),("lag_opponent",BY+["opponent"])]:
        table(out/("incidence_"+suffix+".csv"),incidence(data,fields))
    live=[r for r in games if r["method"]=="v9e"]
    counts=dict(assembly=assembly,all_games=len(games)+len(controls),live=len(live),scripts=len(games)-len(live),native=len(controls),
                actual_requests=sum(g["issued"] for g in live),scored_items=sum(g["invocations"] for g in live),
                separate_warmup_items=sum(x["warmup_inferences"] for x in timers),tokens=sum(g["tokens"] for g in live),
                episode_replays=len(games)+len(controls),switch_matches=sum(g["switched"] for g in live))
    write(out/"summary.json",counts)
    if save:
        need(deep and not (E/"D").exists(),"destination already active")
        archive(src,E/"D")
        for profile in COHORTS:archive_bench(src/"native"/profile,E/"D/native"/profile,dest/"native"/profile)
        for spec in expected:
            for kind in ("v9e","script"):keep_batch(src/spec["name"]/kind,E/"D"/spec["name"]/kind)
        archive(out,E/"D/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("D PASS",counts)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    p.add_argument("--block",type=int)
    a=p.parse_args()
    if a.block:
        need(a.source is not None and not a.archive and 1<=a.block<=18,"usage")
        batch,info=section(a.source,schedule()[a.block-1],True)
        for f in (KEY,BY,BY+["opponent"]):incidence(batch,f)
        for other in AGAINST:matching(batch,PRIMARY,other,["profile","lag"])
        print("D integrity only",info)
    else:
        reconstruct(a.source or E/"D",a.destination,a.source is not None,a.archive)
