"""Build the local evidence reader. All charts and trajectories are derived from the archive."""
from common import *
from d_collect import schedule
from b_rank_audit import score_set,observations
import argparse, base64

def parse(v):
    if v=="":return None
    if v in ("True","False"):return v=="True"
    try:return int(v)
    except ValueError:
        try:return float(v)
        except ValueError:return v

TEXT_FIELDS={"action","case_id","emergency","digest","hash","prefix","rule_action",
             "old_actions","selected_actions","no_history_actions","reversed_actions","Rule_actions","cold","prepared","unique_states",
             "previous_emergency","first_members","inside_before","inside_after","pre_digest","visible_id"}
def unpack(r):
    # Preserve leading zeros in pawn strings. Aggregate action counts and flags are numbers.
    return {k:v if k in TEXT_FIELDS or (k=="actions" and ("case_id" in r or "first_outcome" in r)) else parse(v) for k,v in r.items()}
def rows(path):return [unpack(r) for r in records(E,path)]
def js(obj):return json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def trace_file(out,idx,traces):
    # A separate script per batch keeps file:// pages usable offline without an HTTP server.
    raw=js(traces).encode()
    packed=base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode()
    (out/f"traces/block{idx}.js").write_text(f'window.LAB_TRACE[{idx}]="{packed}";\n',encoding="ascii",newline="\n")

def compact(folder):
    states=[None]
    for row in records(folder,"states"):
        need(int(row["sid"])==len(states),"frame")
        states.append([int(row["tick"]),[round(float(v),2) for v in row["pawns"].split()],
                       list(map(int,row["pads"].split())),round(float(row["control"]),3),row["trace"]])
    frames={}
    for (ep,),steps in grouped(records(folder,"steps"),["episode"]).items():
        key=lambda step:states[int(step["pre"])]
        frames[ep]=[key(s)+[s["tag"],s["source"],int(s["owner"]),int(s["micro"]),s["emergency"],s["actions"],s["condition"],s["legacy"],int(s["switched"])] for s in steps]
        frames[ep].append(states[int(steps[-1]["post"])])
    calls=grouped([unpack(r) for r in records(folder,"calls")],["episode"])
    return {r["episode"]:dict(meta=unpack(r),frames=frames[r["episode"]],calls=calls[r["episode"],]) for r in records(folder,"games")}

def example_a():
    base=compact(E/"A/checks/repro")
    alt=compact(E/"AX/same/run/seed17")
    cases=[x for x in rows("AX/derived/same/seed17/first") if x["profile"]=="sameLast" and x["arm"]=="Receipt"]
    options=[dict(scene=c["scene"],loss=c["loss"]) for c in cases]
    need(len(cases)==64 and Counter(x["loss"] for x in cases)==Counter(early=46,during=9,intact=9),"handoffs")
    return dict(prior=load(E/"A/checks/prior.json"),batches=rows("AX/derived/available/profile_arm"),
                causal=rows("A/derived/by_cause"),base=base,alt=alt,options=options)

def example_b():
    path=E/"B9/val"
    _,present,absent,_,_=score_set(path,"v9e",observations(path))
    details=rows("B9/forks/details")
    branches=grouped(rows("B9/forks/first/branches"),["case_id"])
    labels=rows("B9/val-results/cases")
    for i,d in enumerate(details):
        arms=branches[str(i),]
        need(i==d["index"]==labels[i]["index"] and len(arms)==6,"case IDs")
        d["answers"]=[]
        for k,x in enumerate((present[i],absent[i])):
            q=x["query"];r=x["reply"];w=x["wire"]
            require_equal(d[("selected_tag","no_history_tag")[k]],r["tag"],"branch")
            d["answers"].append(dict(observation=w[0]["messages"][1]["content"],query=q,ms=r["inference_ms"],
                tokens=r["prompt_tokens"]+r["completion_tokens"],tag=r["tag"],
                scores=[[p["tag"],p["raw"],p["value"]] for p in r["probes"]]))
        d["wording"]=labels[i]["wording"];d["repeat"]=labels[i]["repeat"]
        d["branches"]=[{k:r[k] for k in ["tag","score","first","actions","elapsed","micro"]} for r in arms]
    return dict(questions=[w["messages"][0]["content"] for w in present[0]["wire"]],validation=load(E/"B9/val-results/decision.json"),
                details=details,loop=rows("Loop/derived/profile_method_arm"),pairs=rows("Loop/derived/paired"))

def example_c():
    return {k:{m:rows(f"C/{k}/derived/{m}") for m in ("eligibility","methods","middle","versus_original","profile_method_opponent")}
            for k in ("screen","confirmation")}

def integration(out,stage="D"):
    from h_stress import sparse_schedule
    derived=E/stage/"derived"
    tables=["profile_method_arm","profile_method_arm_lag","profile_method_arm_opponent_lag","paired","incidence_lag","incidence_total"]
    tables+=["native_rates","paired_native","incidence_lag_opponent","by_scene"] if stage=="D" else ["exposure_total","exposure_lag","checks"]
    payload={m:rows(f"{stage}/derived/"+m) for m in tables}
    payload["totals"]=load(derived/"summary.json")
    if (E/"Entry"/stage).is_dir():
        def index(r):return tuple(r[k] for k in ("stage","profile","method","arm","lag"))
        extra={index(r):r for r in rows("Entry/"+stage+"/lag")}
        joined=[]
        for r in rows("Contact/"+stage+"/lag"):
            piece=extra.pop(index(r))
            require_equal((piece["outside"],piece["hit_outside"]),(r["outside"],r["hit_outside"]),"contact join")
            joined.append({**r,**piece})
        need(not extra,"unmapped contacts")
        payload["contact"]=joined
    (out/"traces").mkdir(exist_ok=True)
    catalog=[];seen=set()
    for idx,spec in enumerate(schedule() if stage=="D" else sparse_schedule(),1 if stage=="D" else 19):
        traces={}
        for kind in (("v9e","script") if stage=="D" else ("v9e",)):
            folder=E/stage/spec["name"]
            if stage=="D":folder=folder/kind
            games=compact(folder/"original")
            replies={} if kind=="script" else {(x["query"]["episode"],x["query"]["request_id"]):x for x in lines(folder/"rpc.jsonl")[2:]}
            for ep,item in games.items():
                need(ep not in seen,"ambiguous id")
                seen.add(ep)
                g=item["meta"]
                if kind!="script":
                    for c in item["calls"]:
                        msg=replies.pop((ep,c["id"]));r=msg["reply"]
                        need(r["tag"]==c["tag"],"tag")
                        c["ratings"]=[[p["tag"],p["raw"],round(p["value"],5)] for p in r["probes"]]
                        c["tokens"]=r["prompt_tokens"]+r["completion_tokens"];c["ms"]=r["inference_ms"]
                traces[ep]=item
                if stage=="H":
                    for c in item["calls"]:
                        use=c["activation"]
                        first=use>=0 and bool(item["frames"][use//5][11])
                        follow=next((f[0] for f in item["frames"][:-1] if f[0]>use>=0 and f[7]==c["id"] and f[8]>0 and f[11]),-1)
                        for key,tick in [("origin",c["snap"] if c["at_issue"] else -1),
                            ("stale",use if first and not c["at_issue"] else -1),("withdraw",c["withdrawn"]),
                            ("follow",follow),("blocked",c["receive"] if c["admission"]=="cover" else -1)]:
                            if tick>=0:payload.setdefault("examples",[]).append([ep,idx,g["lag"],g["arm"],key,tick,c["id"]])
                catalog.append([ep,idx,g["profile"],g["lag"],g["opponent"],g["seed"],g["scene"],
                                g["arm"] if kind!="script" else g["selector"],g["result"],g["ticks"]])
            need(not replies,"unknown ticket")
        need(len(traces)==(168 if stage=="D" else 120),"block")
        trace_file(out,idx,traces)
    need(len(catalog)==(3024 if stage=="D" else 2880),"catalog")
    if stage=="H":
        hist=Counter(r[4] for r in payload.setdefault("examples",[]))
        for k,c in [("origin","issue_bad"),("stale","stale"),("withdraw","withdrawn"),("blocked","admit_cover")]:
            require_equal(hist[k],sum(r[c] for r in payload["incidence_total"]),"example "+k)
        require_equal(hist["follow"],sum(r["tickets_invalid"] for r in payload["exposure_total"]),"follow-up")
    payload["catalog"]=catalog
    return payload

def reask():
    data=rows("E/derived/decisions")
    by={}
    for seed in SEEDS:
        folder=E/f"E/seed{seed}"
        forks=grouped((unpack(r) for r in records(folder/"original","branches")),["case_id"])
        for t in lines(folder/"reask/rpc.jsonl"):
            q=t["query"];r=t["reply"];key=(q["episode"].removeprefix("e_"),q["request_id"])
            need(key not in by,"reask routing")
            by[key]=(r,forks)
    compacted=[]
    for d in data:
        r,f=by.pop((d["episode"],d["id"]))
        require_equal(d["fresh"],r["tag"],"reask tag")
        branches=[[a["tag"],a["score"],a["actions"],a["elapsed"]] for a in f[d["case_id"],]]
        need(len(branches)==6,"reask fork")
        entry={k:d[k] for k in ["episode","id","profile","lag","tick","fresh","tag","E1","E2","changed","different_actions","immediate","old_minus_new","old_minus_rule","drift","ms","tokens"]}
        entry["hash"]=d["hash"]
        entry["branches"]=branches
        entry["ratings"]=[[p["tag"],p["raw"],round(p["value"],5)] for p in r["probes"]]
        compacted.append(entry)
    need(not by,"unresolved reask")
    stats=load(E/"E/derived/summary.json")["stats"]
    require_equal(sum(int(bool(x["different_actions"])) for x in compacted),stats["action_changed"],"reask flag type")
    return dict(items=compacted,summary=load(E/"E/derived/summary.json"),bylag=rows("E/derived/profile_lag"))

def divergence(a,b):
    # Same metrics as F/paired_*. At the first different action both worlds still share the preceding state.
    s,t=a["frames"],b["frames"]
    def first(fn):
        return next((j*5 for j,(u,v) in enumerate(itertools.zip_longest(s[:-1],t[:-1]))
                     if u is None or v is None or fn(u)!=fn(v)),-1)
    tag=first(lambda r:r[5] if r[8] else None)
    action=first(lambda r:r[10])
    state=next((j*5 for j,(u,v) in enumerate(itertools.zip_longest(s[1:],t[1:]),1)
                if u is None or v is None or u[4]!=v[4]),-1)
    if action!=-1:
        j=action//5
        need(j<min(len(s),len(t))-1 and s[j][:5]==t[j][:5],"unmatched history before first action change")
    return [tag,action,state]

def cross_replays(out,payload):
    from f_collect import crossed_schedule,CONTROLS
    order=["v9e","v3",*CONTROLS]
    catalog=[];counter=Counter()
    for idx,spec in enumerate(crossed_schedule(),43):
        cohort=defaultdict(dict)
        for kind in spec["order"]:
            folder=E/"F"/spec["name"]/kind
            rpc={} if kind=="script" else {(x["query"]["episode"],x["query"]["request_id"]):x for x in lines(folder/"rpc.jsonl")[2:]}
            for ep,item in compact(folder/"original").items():
                g=item["meta"]
                key=tuple(g[k] for k in ["profile","lag","opponent","seed","scene"])
                method=kind if kind!="script" else g["selector"]
                need(method not in cohort[key] and g["arm"]=="Watch","method routing")
                for c in item["calls"]:
                    if kind=="script":continue
                    r=rpc.pop((ep,c["id"]))["reply"]
                    require_equal(c["tag"],r["tag"],"crossed tag")
                    c["tokens"]=r["prompt_tokens"]+r["completion_tokens"]
                    c["ms"]=r["inference_ms"]
                    if kind=="v9e":c["ratings"]=[[p["tag"],p["raw"],round(p["value"],5)] for p in r["probes"]]
                cohort[key][method]=item
            need(not rpc,"unmatched crossed RPC")
        payload_block=[]
        for key,method in sorted(cohort.items()):
            require_equal(set(method),set(order),"all model and script paths")
            paths=[method[m] for m in order]
            wins=[t["meta"]["result"] for t in paths]
            diff=[]
            for j,m in enumerate(order[1:],1):
                t=divergence(paths[0],paths[j]);diff.append(t)
                for label,v in zip(["x_only","y_only","tag_different","action_different","state_different","same_digest"],
                   [wins[0]==1>wins[j],wins[j]==1>wins[0],*(tick>=0 for tick in t),
                    paths[0]["meta"]["digest"]==paths[j]["meta"]["digest"]]):
                    counter[key[0],key[1],key[2],m,label]+=int(v)
            catalog.append([idx,len(payload_block),*key,wins,diff])
            payload_block.append(paths)
        need(len(payload_block)==96,"pairs per file")
        trace_file(out,idx,payload_block)
    need(len(set(tuple(r[2:7]) for r in catalog))==len(catalog)==2304,"complete crossed reader")
    for r in payload["paired_opponent"]:
        for k in ("x_only","y_only","tag_different","action_different","state_different","same_digest"):
            require_equal(counter[r["profile"],r["lag"],r["opponent"],r["y"],k],r[k],"crossed reader "+k)
    payload.update(catalog=catalog,order=order)

def text_controls():
    source=E/"I"
    summary={key:rows("I/derived/"+key) for key in ("total","total_pairs","by_map","by_map_pairs","dedup","dedup_pairs","visible","visible_pairs","repeated")}
    panels=grouped(rows("I/derived/scores"),["case_id"])
    obs={};actual={}
    for file in sorted(source.glob("block*/items.jsonl*")):
        for x in lines(file.parent/"items.jsonl"):
            if x["warm"]:continue
            actual[x["case_id"],x["mode"],x["tag"]]=x["response"]["choices"][0]["message"]["content"]
            if x["tag"]!=POSTURES[0]:continue
            msgs=x["wire"]["messages"]
            obs[x["case_id"],x["mode"]]=[msgs[1]["content"],msgs[0]["content"].splitlines()[-1]]
    items=[]
    for (cid,),arms in panels.items():
        r=arms[0]
        fields={k:r[k] for k in ["profile","episode","lag","seed","opponent","scene","id","tick","immediate"]}
        fields["representative"]=cid==r["visible_id"]
        fields["values"]={v["mode"]:[v["tag"],v["action"],v["score"],v["tokens"],*[v["value_"+k] for k in POSTURES],
                        *obs.pop((cid,v["mode"])),[actual.pop((cid,v["mode"],k)) for k in POSTURES]] for v in arms}
        need(len(fields["values"])==5,"five different texts")
        items.append(fields)
    need(not obs and not actual and len(items)==len(load(source/"plan.json")["ids"]),"I viewer")
    return dict(items=items,**summary)

INCIDENT_FIELDS=("stale","issued_bad","continued_bad","withdrawn","zero")
def incidents(item):
    """Tags for filtering a replay. Each point comes from a ticket or an actual PPO step."""
    active={c["id"]:c for c in item["calls"] if c["activation"]>=0}
    if not active:
        return [[4,0,0]]
    points=[]
    for tick,_,_,_,_,tag,_,key,micro,_,_,problem,*_ in item["frames"][:-1]:
        if not key or not micro or not problem:continue
        c=active[key]
        need(tag==c["tag"] and tick>=c["activation"],"incident owner")
        code=2 if tick>c["activation"] else int(bool(c["at_issue"]))
        points.append([code,tick,key])
    for key,c in active.items():
        if c["withdrawn"]>=0:points.append([3,c["withdrawn"],key])
    return sorted(points,key=lambda r:r[1])

def validation(out):
    from k_collect import jobs_k,location,NEW,MAIN,STRESS,FACTORS,CONTROLS
    from k_audit import COMPARE
    primary=["Watch","v3",*CONTROLS]
    ordinary=[["Watch",m] for m in primary[1:]]
    gates=[list(t) for t in COMPARE]
    orders={MAIN:primary,NEW:primary+FACTORS[1:],STRESS:FACTORS}
    contrasts={MAIN:ordinary,NEW:gates+ordinary,STRESS:gates}
    value={k:rows("K/derived/"+k) for k in ("profile_method_arm_lag","profile_method_arm","gate_pairs","gate_interaction",
             "opening","cost","exposure","incidence","paired_lag","paired_total","rates","budget")}
    value["native"]={k:rows("K/native/derived/"+k) for k in ("methods","eligibility","versus_original","middle")}
    value.update(orders=orders,contrasts=contrasts)
    index=[];counts=Counter()
    jobs=jobs_k()
    for offset in range(0,len(jobs),5):
        pack=defaultdict(dict)
        for t in jobs[offset:offset+5]:
            folder=E/"K"/location(t)
            rpc={} if t["kind"]=="script" else {(x["query"]["episode"],x["query"]["request_id"]):x["reply"]
                  for x in lines(folder/"rpc.jsonl")[2:]}
            for ep,row in compact(folder/"original").items():
                g=row["meta"]
                key=tuple(g[k] for k in ["profile","lag","opponent","seed","scene"])
                name=g["arm"] if t["kind"]=="v9e" else g["selector"] if t["kind"]=="script" else "v3"
                need(name not in pack[key] and name in orders[g["profile"]],"validation trace routing")
                for c in row["calls"]:
                    if t["kind"]=="script":continue
                    reply=rpc.pop((ep,c["id"]))
                    require_equal(reply["tag"],c["tag"],"K trace label")
                    c["tokens"]=reply["prompt_tokens"]+reply["completion_tokens"]
                    c["ms"]=reply["inference_ms"]
                    if t["kind"]=="v9e":
                        c["ratings"]=[[p["tag"],p["raw"],round(p["value"],5)] for p in reply["probes"]]
                pack[key][name]=row
            need(not rpc,"unlinked K messages")
        block=67+offset//5;cases=[]
        need(len(pack)==144,"K profile cells")
        for key,g in sorted(pack.items()):
            p,lag=key[:2]
            require_equal(set(orders[p]),set(g),"complete validation cell")
            items=[g[k] for k in orders[p]]
            result=[item["meta"]["result"] for item in items]
            diff=[]
            for x,y in contrasts[p]:
                d=divergence(g[x],g[y]);diff.append(d)
                a,b=g[x]["meta"],g[y]["meta"]
                for field,flag in [("n",True),("x_only",a["result"]==1>b["result"]),("y_only",b["result"]==1>a["result"]),
                                   ("diff",d[1]>=0),("same_digest",a["digest"]==b["digest"])]:
                    counts[p,lag,x,y,field]+=int(flag)
            marks=[incidents(u) for u in items]
            for k,events in zip(orders[p],marks):
                for code,_,_ in events:counts[p,lag,k,INCIDENT_FIELDS[code]]+=1
            index.append([block,len(cases),*key,result,diff,marks])
            cases.append(items)
        trace_file(out,block,cases)
    need(len(index)==3456 and sum(len(r[7]) for r in index)==24192,"K traces")
    for r in value["profile_method_arm_lag"]:
        k=r["arm"] if r["method"]=="v9e" else r["method"]
        for f in INCIDENT_FIELDS:
            require_equal(counts[r["profile"],r["lag"],k,f],r[f],"verified replay event index "+f)
    for field in ["gate_pairs","paired_lag"]:
        for r in value[field]:
            p,l=r["profile"],r["lag"]
            x="Watch" if r["x"]=="v9e" else r["x"]
            for k in ("n","x_only","y_only","same_digest","diff"):
                actual=counts[p,l,x,r["y"],k]
                require_equal(actual,r[("different" if field=="gate_pairs" else "action_different") if k=="diff" else k],"K chart and replay")
    value["catalog"]=index
    return value

def precision_panel():
    from l_precision import LEVELS
    base="L/derived/"
    panel={k:rows(base+k) for k in ("total","visible","total_pairs","visible_pairs","prefixes/total","prefixes/total_unique")}
    text={}
    for j in range(1,13):
        for rec in lines(E/"L"/f"block{j:02d}/items.jsonl"):
            if rec["warm"]:continue
            key=(rec["case_id"],rec["mode"])
            obs=rec["wire"]["messages"][-1]["content"]
            require_equal(text.setdefault(key,obs),obs,"L displayed observation")
    cases=[]
    for (cid,),group in grouped(rows(base+"states"),["case_id"]).items():
        r=group[0]
        data={d["mode"]:[d["tag"],d["action"],d["score"],d["tokens"],text.pop((cid,d["mode"]))] for d in group}
        require_equal(set(data),set(LEVELS),"L display coverage")
        cases.append(dict(scene=r["scene"],seed=r["seed"],lag=r["lag"],opponent=r["opponent"],tick=r["tick"],episode=r["episode"],
                       request=r["id"],common=(r["visible_id"]==cid),values=data))
    need(len(cases)==432 and sum(int(r["common"]) for r in cases)==412 and not text,"L display cases")
    return dict(states=cases,**panel)

def boundary_example():
    late,=[q for q in rows("J/derived/events") if q["mode"]=="original" and q["receive"]>=0 and q["elapsed_sim_s"]>.5]
    example=[]
    for setup in ("cold","prepared"):
        root=E/f"J/seed{late['seed']}/{late['kind']}/{setup}/original"
        def pick(source,col,value):
            a,=[r for r in records(root,source) if r["episode"]==late["episode"] and int(r[col])==value]
            return a
        t=unpack(pick("delivery","id",late["id"]))
        first=late["snap"]+5
        d=unpack(pick("decision","tick",first))
        s=pick("steps","tick",first)
        u=pick("steps","tick",first+5)
        example.append(dict(**t,setup=setup,seed=late["seed"],kind=late["kind"],opponent=late["opponent"],
                    poll_end=d["after_poll_ms"],owner=s["owner"],tag=s["tag"],actions=s["actions"],next=u["owner"]))
    return example

def build(out,pre=False):
    out.mkdir(parents=True,exist_ok=True)
    if pre:need(out.resolve()!=(ROOT/"phase2").resolve(),"partial staging only")
    data=dict(labels=POSTURES,pads=PADS.tolist(),A=example_a(),B=example_b(),C=example_c(),D=None if pre else integration(out))
    if not pre:
        if (E/"E/derived").is_dir():data["E"]=reask()
        if (E/"F/derived").is_dir():
            data["F"]={m:rows("F/derived/"+m) for m in ["profile_method_arm","profile_method_arm_lag","profile_method_arm_opponent_lag",
                     "paired_opponent","paired_total","paired_lag","paired_native","map_effects","interaction","native_rates","rates"]}
            cross_replays(out,data["F"])
        if (E/"G/derived").is_dir():
            data["G"]={m:rows("G/derived/"+m) for m in ["groups","versions_by_seed","events","cpu","units"]}
        if (E/"H/derived").is_dir():data["H"]=integration(out,"H")
        if (E/"I/derived").is_dir():data["I"]=text_controls()
        if (E/"J/derived").is_dir():
            data["J"]={m:rows("J/derived/"+m) for m in ["groups","versions_by_seed","pairs"]}
            data["J"]["slip"]=boundary_example()
        if (E/"K/derived/summary.json").exists():data["K"]=validation(out)
        if (E/"L/derived/summary.json").exists():data["L"]=precision_panel()
        if (E/"Synthesis").is_dir():
            data["followup"]=rows("Synthesis/followup")
            data["expenses"]=rows("Synthesis/cost")
            data["openings"]=rows("Synthesis/opening")
    (out/"data.js").write_text("window.LAB="+js(data)+";\n",encoding="utf8",newline="\n")
    if (out.resolve()!=(ROOT/"phase2").resolve()):
        for f in (ROOT/"phase2").iterdir():
            if f.suffix in [".html",".js",".css"] and f.name!="data.js":shutil.copyfile(f,out/f.name)
    print("reader",out,"A",len(data["A"]["alt"]),"B",len(data["B"]["details"]),"C",len(data["C"]["screen"]["eligibility"]),
        "D",len(data["D"]["catalog"]) if data["D"] else "not included")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",nargs="?",type=Path,default=ROOT/"phase2")
    p.add_argument("--pre",action="store_true")
    a=p.parse_args();build(a.out,a.pre)
