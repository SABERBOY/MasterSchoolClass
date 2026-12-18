"""At first real A3 dispatch, freeze the observable state and ask the unaltered selector again."""
from online_audit import *
from states import binding,semantic
from d_collect import schedule
from b_collect import issue
from b_rank_audit import ranktrace
import argparse

def at(ep,id,steps,z,state,tick):
    i=int(steps[tick//5]["pre"])
    past=int(steps[max(0,tick//5-4)]["pre"])
    # View.CommonPrecision writes the tenths back to a System.Single before JSON serialization.
    # Unity's JsonUtility sends positive zero even when a small negative trend rounds to zero.
    def rounded(v):return float(np.float32(one(float(v)))) or 0.0
    return dict(episode=ep,request_id=id,snapshot_tick=tick,blue_hp=math.ceil(float(state.blue[i])),red_hp=math.ceil(float(state.red[i])),
        blue_alive=int(state.nb[i]),red_alive=int(state.nr[i]),distance=rounded(state.gap[i]),pad_distance=rounded(state.pad_d[i]),history=True,
        active=z,hp_swing=round(float(np.float32(state.hpnet[i]-state.hpnet[past]))),closing=rounded(state.gap[past]-state.gap[i]))

def extract(src,spec):
    live=src/spec["name"]/"v9e";real=live/"original"
    state=Trace(real)
    requests={(x["query"]["episode"],x["query"]["request_id"]):x for x in lines(live/"rpc.jsonl")[2:]}
    steps=seq(real,"steps");calls=seq(real,"calls");rows=[];frozen=[];choices=[];bodies=[]
    for g in records(real,"games"):
        ep=g["episode"];a,ss=next(steps);b,cc=next(calls)
        need(a==b==ep,"A3 join")
        if g["arm"]!="A3":continue
        episode=dict(episode=ep,seed=int(g["seed"]),scene=int(g["scene"]),opponent=g["opponent"],profile=g["profile"],lag=int(g["lag"]))
        kinds=Counter(c["resolution"] for c in cc)
        rows.append(dict(**episode,issued=len(cc),**{k:kinds[k] for k in ("ended","no_member","replaced","executed")}))
        need(kinds["ended"]+kinds["no_member"]+kinds["replaced"]+kinds["executed"]==len(cc),"unexpected gate")
        for c in cc:
            rowint(c,"id snap receive activation")
            j=c["id"];old=requests[ep,j];q=old["query"];tag=c["tag"];t0=c["snap"];t=c["activation"]
            require_equal(q,at(ep,j,ss,ss[t0//5]["tag"],state,t0),"source observation")
            require_equal(old["reply"]["tag"],tag,"old tag")
            if t<0:continue
            step=ss[t//5];start=int(ss[t0//5]["pre"]);i=int(step["pre"]);arrival=int(ss[c["receive"]//5]["pre"])
            need(int(step["owner"])==j and int(step["micro"])>0 and step["tag"]==tag,"not first owner")
            h=state.trace[i]
            uid=hashlib.sha256(f"E|{ep}|{j}".encode()).hexdigest()[:20]
            prefix="".join(str(POSTURES.index(r["tag"])) for r in ss[:t//5])
            choices.append(dict(case_id=uid,kind="reask",scene=episode["scene"],opponent=g["opponent"],profile=g["profile"],tick=t,
                 hash=h,tags="|".join(POSTURES+["Rule"]),prefix=prefix,seed=episode["seed"]))
            z=at("e_"+ep,j,ss,tag,state,t)
            bodies.append(z)
            e1=binding(state,start,i,tag);e2=semantic(state,i,tag)
            bad0=semantic(state,start,tag);bad1=semantic(state,arrival,tag)
            drift=float(state.drift(start,i))
            frozen.append(dict(case_id=uid,**episode,id=j,tag=tag,snap=t0,receive=c["receive"],tick=t,hash=h,
                E1=e1,E2=e2,issue=bad0,receipt=bad1,drift=drift,high=int(drift>=.266),deferred=int(t>c["receive"]),
                actions=step["actions"],micro=int(step["micro"]),immediate=state.rule(i,True),origin_bad=int(bool(bad0)),
                stale=int(bool(e2) and not bad0),after_receipt=int(bool(e2) and not bad0 and not bad1),
                evaluation_target=semantic(state,i,"Hold") or "present"))
    need(len(rows)==24 and sum(g["executed"] for g in rows)==len(frozen),"A3 coverage")
    return rows,frozen,choices,bodies

def design(base):
    parts=[extract(base,x) for x in schedule()]
    units,handoffs,specs,querylist=([r for data in parts for r in data[j]] for j in range(4))
    need(len(units)==432 and len(handoffs)==len(set(r["case_id"] for r in specs))==len(querylist),"E coverage")
    actual=[r for r in records(base/"derived","units") if r["method"]=="v9e" and r["arm"]=="A3"]
    index={r["episode"]:r for r in actual}
    need(len(index)==len(units),"D cohorts")
    for row in units:
        d=index[row["episode"]]
        for k in ("issued","executed","no_member","ended","replaced"):require_equal(int(d[k]),row[k],k)
    return units,handoffs,specs,querylist

def collect(out):
    require_equal(sha(BRIDGE),load(E/"B9/val/plan.json")["bridge"],"selector change")
    u,h,branches,qs=design(E/"D")
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"plan.json",dict(controller="v9e",records=len(qs),data=normhash(E/"D/derived/units.csv"),warm=2,
             begin_utc=datetime.utcnow().isoformat()+"Z",revision=load(E/"B9/val/plan.json")["revision"],actor_order=SEEDS))
    need(load(out/"plan.json")["data"]==normhash(E/"D/derived/units.csv"),"different D")
    for s in SEEDS:
        folder=out/f"seed{s}"
        subset=[v for v in branches if v["seed"]==s]
        tablefile=folder/"specs.csv"
        if not tablefile.exists():table(tablefile,subset)
        check_specs(folder,subset)
        for name in ("original","repeat"):
            if not (folder/name/"runtime.json").exists():
                play(folder/name,"forks",1003000,4008,s,branches=tablefile.resolve(),wire="shared")
        compare(folder/"original",folder/"repeat",["branches"])
    for name,args in [("warm",[query(0),query(1)])]+[(f"seed{s}/reask",[q for q,k in zip(qs,branches) if k["seed"]==s]) for s in SEEDS]:
        folder=out/name
        if not (folder/"clock.json").exists():issue(folder,"v9e",args)
        ranktrace(folder,"v9e",args)
    write(out/"finish.json",dict(end_utc=datetime.utcnow().isoformat()+"Z"))

def check_specs(folder,subset):
    disk=list(records(folder,"specs"))
    need(len(disk)==len(subset) and all(a=={k:str(v) for k,v in b.items()} for a,b in zip(disk,subset)),"spec mismatch")

def evaluate(frozen,obs,labels):
    out=[]
    for a,x in zip(frozen,obs):
        group=labels[a["case_id"],]
        branches={r["tag"]:r for r in group}
        need(len(branches)==len(group)==6 and set(branches)==set(POSTURES+["Rule"]),"six branches")
        for r in group:
            need(all(str(a[k])==r[k] for k in ("tick","scene","opponent","profile","hash","micro")) and r["kind"]=="reask","state apart")
            need(r["baseline"]==group[0]["baseline"] and 0<int(r["elapsed"])<=25 and int(r["elapsed"])%5==0,"endpoints")
            need(r["first"]==(a["immediate"] if r["tag"]=="Rule" else r["tag"]),"rule selection")
        old=a["tag"];new=x["reply"]["tag"]
        require_equal(branches[old]["actions"],a["actions"],"factual action")
        values={k:float(v["score"]) for k,v in branches.items()}
        high=max(values[k] for k in POSTURES)
        proposal=x["reply"]
        out.append(dict(**a,fresh=new,changed=int(old!=new),different_actions=int(branches[old]["actions"]!=branches[new]["actions"]),
           old_score=values[old],new_score=values[new],rule_score=values["Rule"],best=high,old_best=int(abs(high-values[old])<.0001),
           new_best=int(abs(high-values[new])<.0001),old_minus_new=values[old]-values[new],old_minus_rule=values[old]-values["Rule"],
           reached_end=int(any(int(y["elapsed"])<25 for y in group)),tokens=proposal["prompt_tokens"]+proposal["completion_tokens"],
           ms=proposal["inference_ms"],fresh_Hold_bad=int(new=="Hold" and a["evaluation_target"]=="cover"),
           fresh_all_no=int(all(c["raw"]=="N" for c in proposal["probes"]))))
    return out

def report(rs):
    n=len(rs);S=lambda key:sum(r[key] for r in rs)
    E2=sum(bool(r["E2"]) for r in rs)
    E1=sum(bool(r["E1"]) for r in rs)
    result=dict(calls=n,games=len(set(r["episode"] for r in rs)),E1=E1,E2=E2,both=sum(bool(r["E1"]) and bool(r["E2"]) for r in rs),
          invalid_at_issue=S("origin_bad"),stale=S("stale"),after_receipt=S("after_receipt"),deferred=S("deferred"),drift_high=S("high"),
          changed=S("changed"),changed_rate=S("changed")/n,action_changed=S("different_actions"),
          valid_changed=sum(not r["E2"] and r["changed"] for r in rs),invalid_unchanged=sum(bool(r["E2"]) and not r["changed"] for r in rs),
          old_best=S("old_best"),fresh_best=S("new_best"),early=S("reached_end"),all_no=S("fresh_all_no"),
          no_cover=sum(r["evaluation_target"]=="cover" for r in rs),new_bad=S("fresh_Hold_bad"),
          tokens=S("tokens"),ms50=pct([r["ms"] for r in rs],.5),ms95=pct([r["ms"] for r in rs],.95))
    for k in ("old_minus_new","old_minus_rule"):
        a=[r[k] for r in rs]
        def avg(values):return float(np.mean(values))
        bygame=grouped(rs,["episode"]);unique=grouped(rs,["profile","scene","opponent","seed","tick","hash"])
        result.update({k+"_avg":avg(a),k+"_median":float(np.median(a)),k+"_pos":sum(x>.0001 for x in a),
                       k+"_neg":sum(x<-.0001 for x in a),k+"_same":sum(abs(x)<=.0001 for x in a),
                       k+"_equal_game":avg([avg([t[k] for t in part]) for part in bygame.values()]),
                       k+"_equal_state":avg([avg([t[k] for t in part]) for part in unique.values()]),"states":len(unique)})
    return result

def reconstruct(src,out,save=False,deep=False):
    units,h,branches,qs=design(E/"D")
    meta=load(src/"plan.json")
    require_equal((meta["records"],meta["revision"],meta["data"],meta["actor_order"],meta["warm"],meta["controller"]),
       (len(h),load(E/"B9/val/plan.json")["revision"],normhash(E/"D/derived/units.csv"),list(SEEDS),2,"v9e"),"E plan")
    need(meta["begin_utc"]<load(src/"finish.json")["end_utc"],"E time")
    out.mkdir(parents=True,exist_ok=False)
    ranktrace(src/"warm","v9e",[query(0),query(1)])
    results=[];assembly=load(E/"D/derived/summary.json")["assembly"]
    for s in SEEDS:
        folder=src/f"seed{s}"
        check_specs(folder,[v for v in branches if v["seed"]==s])
        lookup=grouped(records(folder/"original","branches"),["case_id"])
        for p in ("original","repeat"):
            need(player_meta(folder/p,"forks",s,1003000,4008)["assembly"]==assembly,"fork player")
        if deep:checks=compare(folder/"original",folder/"repeat",["branches"])
        else:
            checks=load(folder/"repeat/identical.json")
            require_equal(checks,{"branches":normhash(folder/"original/branches.csv")},"E repeat")
        write(out/f"seed{s}.json",checks)
        ask=[q for q,x in zip(qs,h) if x["seed"]==s]
        need(load(folder/"reask/protocol.json")["bridge"]==load(E/"B9/val/plan.json")["bridge"],"model bridge")
        observations=ranktrace(folder/"reask","v9e",ask)
        need(len(lookup)==len(observations)==len(ask),"E labels")
        results+=evaluate([x for x in h if x["seed"]==s],observations,lookup)
    need(len(results)==len(h),"all tickets")
    def totals(rs):
        return dict(games=len(rs),no_executions=sum(x["executed"]==0 for x in rs),**{k:sum(r[k] for r in rs) for k in ["issued","executed","no_member","replaced","ended"]})
    table(out/"units.csv",units);table(out/"coverage.csv",bins(units,["profile","lag"],totals))
    table(out/"decisions.csv",results)
    for group in (["profile"],["profile","lag"],["profile","high"],["profile","lag","high"],["profile","seed"],["profile","opponent"]):
        table(out/("_".join(group)+".csv"),bins(results,group,report))
    write(out/"summary.json",dict(coverage=totals(units),branches=len(results)*6,stats=report(results)))
    if save:
        need(deep,"full verification required")
        archive(src,E/"E");archive(src/"warm",E/"E/warm")
        archive(out,E/"E/derived")
        for s in SEEDS:
            a=src/f"seed{s}";b=E/"E"/f"seed{s}"
            archive(a,b)
            for k in ("original","reask"):archive(a/k,b/k)
            target=b/"repeat";target.mkdir()
            for name in ("complete.txt","runtime.json"):shutil.copyfile(a/"repeat"/name,target/name)
            shutil.copyfile(out/f"seed{s}.json",target/"identical.json")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("E PASS",len(units),len(h),len(results)*6,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--collect",action="store_true")
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect(a.destination)
    else:reconstruct(a.source or E/"E",a.destination,a.archive,a.source is not None)
