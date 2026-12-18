"""Genuine v9e on the already defined sparse map. Never pool these outcomes into the primary estimates."""
from online_audit import *
from d_audit import check_events,incidence
from states import semantic
import argparse

STRESS_START=1009100
GATES=["Watch","Full","Receipt","A1","A3"]
COMPARISONS=[("Watch",g) for g in GATES[1:]]+[("Full","Receipt")]
def sparse_schedule():
    result=[]
    for i in range(8):
        for s in SEEDS[i%3:]+SEEDS[:i%3]:
            j=len(result);r=j%5;start=STRESS_START+i*2
            result.append(dict(name=f"{j+1:02d}-s{s}-{start}",seed=s,start=start,n=2,profiles=["thin"],arms=GATES[r:]+GATES[:r]))
    need(len({(row["seed"],row["start"]) for row in result})==24,"sparse design")
    return result

def collect(path):
    need(len(load(E/"G/derived/summary.json")["groups"])>0,"G must be complete")
    check_bridge(sha(BRIDGE))
    design=sparse_schedule()
    if not path.exists():
        path.mkdir(parents=True)
        write(path/"schedule.json",design)
    require_equal(load(path/"schedule.json"),design,"schedule")
    for b in design:
        folder=path/b["name"]
        if (folder/"done.json").is_file():
            need((folder/"replay/identical.json").exists(),"incomplete block")
            continue
        print(datetime.now().isoformat(timespec="seconds"),"BEGIN",b["name"],flush=True)
        collect_batch(folder,"v9e",b["start"],b["n"],b["seed"],b["profiles"],b["arms"])
        print(datetime.now().isoformat(timespec="seconds"),"REPLAY OK",b["name"],flush=True)

def footprint(f,part):
    """One condition per ticket alongside the denominator of affected decisions."""
    games,events,_,_=part
    state=Trace(f);calls=grouped(events,["episode"]);rows=seq(f,"steps");shadow=[]
    for g in games:
        ep=g["episode"];key,ss=next(rows)
        need(key==ep,"ticket source")
        table={int(x["tick"]):int(x["pre"]) for x in ss}
        prior={};active="Push";last=-100
        continued=Counter();bad=Counter()
        index={r["id"]:r for r in calls[ep,]}
        for step in ss:
            t=int(step["tick"]);owner=int(step["owner"])
            prior[t]=(active,last)
            if step["tag"]!=active:
                active=step["tag"];last=t
            if not owner or not int(step["micro"]):continue
            req=index[owner]
            need(req["activate"]>=0 and t>=req["activate"] and active==req["tag"],"first use")
            if t>req["activate"]:
                continued[owner]+=1
                if semantic(state,table[t],active):bad[owner]+=1
        require_equal((sum(bad.values()),sum(continued.values())),(g["continued_bad"],g["continued_total"]),"continuations")
        g.update(tickets_continued=len(continued),tickets_invalid=len(bad),has_continued_bad=int(bool(bad)),
                 has_bad_first=int(g["E2"]>0),has_stale=int(g["stale"]>0))
        for r in calls[ep,]:
            j=r["id"];a=r["snap"];b=r["receive"];t=r["activate"]
            r.update(follow=continued[j],bad_follow=bad[j],has_bad_follow=int(bool(bad[j])))
            if g["arm"]!="A3" or t<0:continue
            z=r["tag"];at_issue,at_receipt,first=[table[k] for k in (a,b,t)]
            old,last=prior[b]
            ttl=int(b-a>15);timeout=int(t-a>35)
            conditional=int(bool(semantic(state,at_receipt,z)));failed=int(bool(semantic(state,first,z)))
            d1=state.drift(at_issue,at_receipt);d2=state.drift(at_issue,first)
            drift=int(d1>=.266);drift_use=int(d2>=.266);cooldown=int(z!=old and b-last<15)
            require_equal((failed,conditional),(int(bool(r["E2"])),int(bool(r["at_receipt"]))),"shadow independent")
            need(0<b-a<=35 and b<=t and (not conditional or failed),"ordering or cover regeneration")
            reason=next((k for k,v in [("cover",conditional),("drift",drift),("cooldown",cooldown),
                       ("blocked_timeout",timeout),("blocked_cover",failed),("blocked_drift",drift_use)] if v),"pass")
            shadow.append(dict(episode=ep,scene=g["scene"],seed=g["seed"],opponent=g["opponent"],lag=g["lag"],id=j,
                 snap=a,receive=b,tick=t,tag=z,origin=int(bool(r["at_issue"])),E2=failed,stale=int(failed and not r["at_issue"]),
                 ttl=ttl,receipt=conditional,drift_at_receipt=d1,drift_at_use=d2,drift=drift,drift_use=drift_use,cooldown=cooldown,
                 use_timeout=timeout,reason=reason,blocked=int(reason!="pass"),continued=continued[j],bad_follow=bad[j]))
    need(next(rows,None) is None,"step ledger")
    return shadow

def sparse_block(path,b,deep):
    f=path/b["name"];p=load(f/"plan.json");done=load(f/"done.json")
    expected=dict(seed=b["seed"],start=b["start"],n=2,profiles=["thin"],kind="v9e",arms=b["arms"],
              lags=list(LAGS),selectors=["Model"],offload=0,actor=sha(ROOT/f'results/ppo{b["seed"]}/policy.bin'))
    require_equal({k:p[k] for k in expected},expected,"H plan")
    need(p["utc_start"]<done["utc_end"],"time")
    assembly=load(f/"original/runtime.json")["assembly"]
    require_equal(assembly,load(f/"replay/runtime.json")["assembly"],"unchanged")
    d=game_read(f,deep)
    check_events(f/"original",d)
    shadow=footprint(f/"original",d)
    need(len(d[0])==120 and sum(x["invocations"] for x in d[0])==len(d[1])*5,"H totals")
    require_equal([(e["episode"],e["id"],e["snap"],e["tag"]) for e in d[1]],
                  [(r["episode"],int(r["id"]),int(r["tick"]),r["tag"]) for r in records(f,"replay-responses")],"replies")
    meta=dict(name=b["name"],seed=b["seed"],assembly=assembly,start=p["utc_start"],end=done["utc_end"],
        games=len(d[0]),requests=len(d[1]),tokens=sum(g["tokens"] for g in d[0]),warm_requests=2)
    return d,shadow,meta


def exposure(games,events,fields):
    calls=grouped(events,["episode"])
    def stats(rs):
        allcalls=[r for g in rs for r in calls[g["episode"],]]
        no=[r for r in allcalls if r["no_pad"]]
        hold=[r for r in allcalls if r["tag"]=="Hold"]
        good=[r for r in hold if not r["at_issue"]]
        delivered=[r for r in good if r["receive"]>=0]
        executed=[r for r in good if r["activate"]>=0]
        lost=sum(bool(r["at_receipt"]) for r in delivered)
        failed=sum(bool(r["E2"]) for r in executed)
        S=lambda k:sum(g[k] for g in rs)
        need(S("stale")==failed and S("receipt_loss")==lost and S("issue_bad")==len(hold)-len(good),"other cause")
        return dict(matches=len(rs),issued=len(allcalls),no_pad=len(no),no_pad_Hold=len(hold)-len(good),
          no_pad_Hold_rate=proportion(len(hold)-len(good),len(no)),hold=len(hold),good_hold=len(good),
          delivered_good_hold=len(delivered),lost_arrival=lost,rate_arrival=proportion(lost,len(delivered)),
          executed_good_hold=len(executed),lost_use=failed,rate_use=proportion(failed,len(executed)),
          activated_bad_when_issued=S("issued_bad"),tickets_continued=S("tickets_continued"),tickets_invalid=S("tickets_invalid"),
          bad_after_good_first=sum(int(r["has_bad_follow"] and not r["E2"]) for r in allcalls),
          bad_both=sum(int(r["has_bad_follow"] and bool(r["E2"])) for r in allcalls),
          bad_first_games=S("has_bad_first"),stale_games=S("has_stale"),bad_cont_games=S("has_continued_bad"),
          bad_cont_decisions=S("continued_bad"),all_cont_decisions=S("continued_total"),withdrawn=S("withdrawn"))
    return bins(games,fields,stats)

def diagnostic(shadow):
    rows=[]
    for (lag,),group in grouped(shadow,["lag"]).items():
        for k in ["ttl","receipt","drift","cooldown","use_timeout","drift_use","blocked"]+[
                    "first_"+v for v in ["cover","drift","cooldown","blocked_timeout","blocked_cover","blocked_drift","pass"]]:
            sel=[r for r in group if (r["reason"]==k[6:] if k.startswith("first_") else r[k])]
            valid=len(sel)-sum(r["E2"] for r in sel)
            rows.append(dict(lag=lag,check=k,total=len(group),E2=sum(r["E2"] for r in group),positive=len(sel),invalid=len(sel)-valid,
             still_valid=valid,stale=sum(r["stale"] for r in sel),bad_when_issued=sum(r["origin"] for r in sel),
             invalid_share=proportion(len(sel)-valid,len(sel))))
    return rows

def pairs(data):
    games,events,_,paths=data;out=[];first=[]
    items=grouped(events,["episode"])
    for (lag,),subset in grouped(games,["lag"]).items():
        cells=grouped(subset,["scene","opponent","seed"])
        keyed=[{g["arm"]:g for g in v} for v in cells.values()]
        need(all(set(g)==set(GATES) for g in keyed),"arm balance")
        for x,y in COMPARISONS:
            rows=[(m[x],m[y]) for m in keyed]
            metrics=contrast(rows,dict(bad_cont_steps=lambda r:r["continued_bad"],bad_cont_tickets=lambda r:r["tickets_invalid"],
                bad_cont_match=lambda r:r["has_continued_bad"],bad_first_match=lambda r:r["has_bad_first"],stale=lambda r:r["stale"],
                bad_first=lambda r:r["E2"],fallback=lambda r:r["fallback"]/r["decisions"],coverage=lambda r:r["proposal_steps"]/r["eligible"]))
            dif=0
            for u,v in rows:
                def state(r):return paths["v9e",r["episode"]]
                a,b=state(u),state(v)
                idx=next((j for j,(p,q) in enumerate(zip(a,b)) if p[1]!=q[1]),None)
                if idx is None:
                    need(len(a)==len(b) and [p[2] for p in a]==[q[2] for q in b],"actions equal but diverged")
                    continue
                dif+=1
                need(all(p[2]==q[2] for p,q in zip(a[:idx],b[:idx])),"divergent prefix")
                def reasons(r):
                    return "|".join(("withdraw" if c["withdrawn"]==idx*5 else c["admission"] if c["admission"]!="accepted" else c["resolution"])
                        for c in items[r["episode"],] if idx*5 in (c["withdrawn"],c["opportunity"],c["receive"]))
                first.append(dict(x=x,y=y,lag=lag,scene=u["scene"],seed=u["seed"],opponent=u["opponent"],tick=idx*5,
                        prefix=a[idx-1][2] if idx else "cbf29ce484222325",x_tag=a[idx][0],y_tag=b[idx][0],
                        x_actions=a[idx][1],y_actions=b[idx][1],x_event=reasons(u),y_event=reasons(v)))
            out.append(dict(lag=lag,x=x,y=y,different=dif,**metrics))
    return out,first

def reconstruct(path,out,deep=False,save=False):
    spec=sparse_schedule()
    require_equal(load(path/"schedule.json"),spec,"H schedule")
    parts=[];shadow=[];logs=[]
    for b in spec:
        d,c,m=sparse_block(path,b,deep)
        parts.append(d);shadow.extend(c);logs.append(m)
    need(all(a["end"]<=b["start"] for a,b in zip(logs,logs[1:])),"overlap")
    need(len({m["assembly"] for m in logs})==1,"build")
    if save or not deep:require_equal(logs[0]["assembly"],load(E/"D/derived/summary.json")["assembly"],"build")
    data=combine(parts)
    games,events,_,_=data
    need(Counter(g["arm"] for g in games)==Counter({k:576 for k in GATES}),"group size")
    need(sum(g["executed"] for g in games if g["arm"]=="A3")==len(shadow),"A3 shadow checks")
    export(data,out)
    stats,first=pairs(data)
    table(out/"blocks.csv",logs);table(out/"paired.csv",stats)
    if first:table(out/"first_action_differences.csv",first)
    table(out/"shadow.csv",shadow);table(out/"checks.csv",diagnostic(shadow))
    for suffix,keys in [("total",["arm"]),("lag",["arm","lag"]),("seed",["arm","seed"]),("opponent",["arm","opponent"])]:
        table(out/f"exposure_{suffix}.csv",exposure(games,events,keys))
        table(out/f"incidence_{suffix}.csv",incidence(data,keys))
    counts=dict(assembly=logs[0]["assembly"],all_games=len(games),actual_requests=len(events),scored_items=5*len(events),
              tokens=sum(g["tokens"] for g in games),separate_warmup_items=10*len(logs),reviewed_A3=len(shadow))
    write(out/"summary.json",counts)
    if save:
        need(deep and not (E/"H").exists(),"fresh destination")
        archive(path,E/"H")
        for b in spec:keep_batch(path/b["name"],E/"H"/b["name"])
        archive(out,E/"H/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(path/"derived"/f.name),f.name)
    print("H PASS",counts)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--collect",action="store_true")
    p.add_argument("--block",type=int)
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect(a.destination)
    elif a.block:
        need(a.source is not None and not a.archive and 1<=a.block<=24,"usage")
        d,shadow,m=sparse_block(a.source,sparse_schedule()[a.block-1],True)
        pairs(d);diagnostic(shadow);exposure(d[0],d[1],["arm","lag"]);incidence(d,["arm","lag"])
        print("H integrity only",m["name"],m["games"],m["requests"])
    else:reconstruct(a.source or E/"H",a.destination,a.source is not None,a.archive)
