"""G follow-up: same binary, alternating order of cold and prepared paths.
Only --collect contacts local inference. All reports re-read the raw clocks and RPCs.
"""
from g_wall import *
import time
PRIME=ROOT/"build/prime/Prime.exe"
SCENE=1009001
PATHS=("cold","prepared")

def schedule_j():
    jobs=[]
    for j,spec in enumerate(timetable()):
        for setup in (PATHS[::-1] if j%2 else PATHS):
            jobs.append(dict(spec,start=SCENE,setup=setup,order=len(jobs)+1))
    return jobs

def relpath(spec):return Path(f'seed{spec["seed"]}')/spec["kind"]/spec["setup"]

def reference(seed,kind):
    packet=lines(E/f"G/seed{seed}"/kind/"rpc.jsonl")[2]
    q=packet["query"].copy()
    require_equal((q["episode"],q["snapshot_tick"],q["request_id"]),(f"s{seed}_1009000_0_p16d90_Model_Watch_-1",0,1),"G preflight")
    q["episode"]=f"boot_{seed}"
    return q,packet["wire"]

def prime_player(path,seed,setup,recording=None):
    need(setup in PATHS,"J path")
    args=["--wire","shared","--timing","yes","--prime",setup]
    args+=["--port",18472] if recording is None else ["--replies",recording.resolve()]
    launch(path,"study-wall",SCENE,1,ROOT/f"results/ppo{seed}/policy.bin",list(map(str,args)),PRIME)

def prime_responses(src,dest):
    plan=load(src/"plan.json")
    packets=lines(src/"rpc.jsonl")
    q,expected=reference(plan["seed"],plan["kind"])
    require_equal(packets[2]["query"],q,"preparation state")
    require_equal(packets[2]["wire"],expected,"same model-facing preparation")
    recorded=[]
    if plan["setup"]=="prepared":
        recorded.append(dict(episode=q["episode"],id=1,snap=0,tag=packets[2]["reply"]["tag"],receive=5))
    calls=list(records(src/"original","calls"))
    need(len(calls)==len(packets)-3,"J formal ledger")
    for c,x in zip(calls,packets[3:]):
        q=x["query"];r=x["reply"]
        require_equal((c["episode"],int(c["id"]),int(c["snap"]),c["tag"]),(q["episode"],q["request_id"],q["snapshot_tick"],r["tag"]),"formal routing")
        recorded.append({k:c[k] for k in ("episode","id","snap","tag","receive")})
    table(dest,recorded)

def collect_j(out):
    need(load(E/"I/derived/summary.json")["states"]==432 and load(E/"H/derived/summary.json")["all_games"]==2880,"H and I first")
    check_bridge(sha(BRIDGE))
    specs=schedule_j()
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"schedule.json",specs)
    require_equal(load(out/"schedule.json"),specs,"J plan")
    for spec in specs:
        seed,kind,setup=spec["seed"],spec["kind"],spec["setup"]
        folder=out/relpath(spec)
        if (folder/"done.json").exists():
            need((folder/"replay/identical.json").is_file(),"missing J replay")
            continue
        print(datetime.now().isoformat(timespec="seconds"),"START",spec["order"],folder,flush=True)
        folder.mkdir(parents=True,exist_ok=False)
        plan=stamps(folder,kind,SCENE,1,seed,["p16d90"],["Watch"],[-1],["Model"])
        plan.update(clock="wall",setup=setup,order=spec["order"],prep_scene=START,prep_count=1,common_warm=2)
        write(folder/"plan.json",plan)
        q,_=reference(seed,kind)
        with bridge(folder,prompt=kind,binary=BRIDGE,port=18472) as call:
            common_ms=[]
            for i in range(2):
                t=time.perf_counter()
                r=call(query(i),timeout=65)
                common_ms.append((time.perf_counter()-t)*1000)
                need(r["backend"]=="vllm" and r["tag"] in POSTURES,"common warm up")
            external_ms=0
            with graphics(folder/"original-gpu.csv"):
                if setup=="cold":
                    t=time.perf_counter()
                    r=call(q,timeout=65)
                    external_ms=(time.perf_counter()-t)*1000
                    need(r["backend"]=="vllm" and r["tag"] in POSTURES,"cold matched request")
                prime_player(folder/"original",seed,setup)
            write(folder/"warm.json",dict(common_ms=common_ms,external_ms=external_ms))
        prime_responses(folder,folder/"replies.csv")
        with graphics(folder/"replay-gpu.csv"):
            prime_player(folder/"replay",seed,setup,folder/"replies.csv")
        write(folder/"replay/identical.json",compare(folder/"original",folder/"replay",FILES))
        if setup=="prepared":compare_loading(folder/"original",folder/"replay")
        write(folder/"done.json",dict(utc_end=datetime.utcnow().isoformat()+"Z",gpu=gpu()))
        print(datetime.now().isoformat(timespec="seconds"),"REPLAY VERIFIED",spec["order"],folder,flush=True)

def load_row(folder):
    boot=list(records(folder,"startup"))
    need(len(boot)==1,"loading record")
    return boot[0]

def compare_loading(a,b):
    def discrete(folder):
        return {k:v for k,v in load_row(folder).items() if k!="polls" and not k.endswith("_ms")}
    require_equal(discrete(a),discrete(b),"preparation replay")

def tokens(r):return r["prompt_tokens"]+r["completion_tokens"]

def startup(folder,setup,seed,mode,packet,common):
    live=mode=="original"
    c=load(folder/"warm.json")
    need(len(c["common_ms"])==2 and min(c["common_ms"])>0 and ((c["external_ms"]>0) if setup=="cold" else c["external_ms"]==0),"common warm time")
    m=load(folder/mode/"runtime.json")
    p=packet["reply"]
    out=dict(common_ms=sum(c["common_ms"]) if live else 0,common_tokens=sum(tokens(q["reply"]) for q in common) if live else 0,
          extra_tokens=tokens(p) if live else 0,extra_tag=p["tag"] if live or setup=="prepared" else None,
          extra_model_ms=p["inference_ms"] if live else None,
          extra_client_ms=c["external_ms"] if live else 0,load_ms=0,load_issue_ms=None,load_receive_ms=None,load_polls=0,
          player_ms=m["wall_seconds"]*1000)
    # Player wall includes the Unity loading path. Only add costs external to it.
    out["total_ms"]=out["player_ms"]+out["extra_client_ms"]
    out["with_service_warm_ms"]=out["total_ms"]+out["common_ms"]
    if setup=="cold":
        need(not (folder/mode/"startup.csv").exists(),"unexpected preparation")
        return out
    r=load_row(folder/mode)
    require_equal([r[k] for k in "episode id snap receive tag".split()],[f"boot_{seed}","1","0","5",p["tag"]],"boot route")
    need(r["admission"]=="accepted" and r["activation"]=="5" and r["resolution"]=="executed","first loading dispatch")
    need(min(int(r[k]) for k in ("first_members","second_members","polls"))>0,"inactive preparation")
    a,b,d,e,f,g,h=[float(r[k+"_ms"]) for k in "first_start issued first_end ready second_start second_end elapsed".split()]
    need(0<=a<=b<=d<=f<=g<=h<m["player_seconds"]*1000 and (b<=e<=f if live else e==-1),"loading timing")
    out.update(extra_client_ms=e-b if live else 0,load_ms=h,load_issue_ms=d-a,load_receive_ms=g-f,load_polls=int(r["polls"]))
    return out

def decisions(parts):
    _,events,_,cpu,_=parts
    first=next(x for x in cpu if x["first"])
    ep=first["episode"]
    tick=next((v["receive"] for v in events if v["receive"]>=0 and v["episode"]==ep),None)
    second=next((x for x in cpu if x["episode"]==ep and x["tick"]==tick),None)
    return dict(first_submit=first["ms"],first_receive_tick=tick,first_receive=second["ms"] if second else None,
        other_slow=sum(x["ms"]>=.5 for x in cpu if x is not first and x is not second))

def behavior(folder,wire,gs):
    path=folder/"original"
    steps=grouped(records(path,"steps"),["episode"])
    calls=grouped(records(path,"calls"),["episode"])
    states={r["sid"]:r for r in records(path,"states")}
    def visible(row):return {k:v for k,v in row.items() if k!="sid"}
    def one(g):
        ep=g["episode"];step=steps[ep,][0]
        need(int(step["tick"])==0 and step["owner"]=="0" and step["source"]=="startup","unreset")
        return dict(first_state=visible(states[step["pre"]]),first_action=step["actions"],
            initial=wire.rows[ep,1]["query"],tags=[r["tag"] for r in calls[ep,]],
            times=[(r["snap"],r["receive"]) for r in calls[ep,]],actions=[r["actions"] for r in steps[ep,]],
            observed=[wire.rows[ep,int(r["id"])]["query"] for r in calls[ep,]],digest=g["digest"],result=g["result"])
    return {g["opponent"]:one(g) for g in gs}

def paired_behavior(pairs):
    rows=[]
    for (seed,kind),arms in pairs.items():
        a,b=(arms[x] for x in PATHS)
        require_equal(a[0]["wire"],b[0]["wire"],"same loading wire")
        require_equal(a[0]["query"],b[0]["query"],"same loading query")
        for o in OPP:
            x,y=a[1][o],b[1][o]
            same={"same_"+k:int(x[k]==y[k]) for k in x}
            rows.append(dict(seed=seed,kind=kind,opponent=o,same_loading_tag=int(a[0]["reply"]["tag"]==b[0]["reply"]["tag"]),
                   **same,cold=x["digest"],prepared=y["digest"],cold_n=len(x["tags"]),prepared_n=len(y["tags"])))
    need(len(rows)==24,"J pairs")
    return rows

def grouped_j(by,detail):
    rows=[]
    for (kind,setup,mode),v in by.items():
        cells=[row for row in detail if (row["kind"],row["setup"],row["mode"])==(kind,setup,mode)]
        need(len(cells)==3,"three policies")
        s=summary(v)
        add={k:sum(row[k] for row in cells) for k in ("common_ms","common_tokens","extra_tokens","extra_client_ms","load_ms",
                   "player_ms","total_ms","with_service_warm_ms","other_slow")}
        add.update(under=int(s["ai99"]<.5),seed_pass=sum(row["under"] for row in cells),
                 total_tokens=s["tokens"]+add["extra_tokens"]+add["common_tokens"])
        rows.append(dict(kind=kind,setup=setup,mode=mode,**s,**add))
    require_equal(len(rows),8,"J groups")
    return rows

def prime_audit(src,out,deep=False,save=False):
    out.mkdir(parents=True,exist_ok=False)
    require_equal(load(src/"schedule.json"),schedule_j(),"J schedule")
    detail=[];times=[];assemblies=set()
    by=defaultdict(lambda:[[] for _ in range(5)]);pairs=defaultdict(dict)
    for spec in schedule_j():
        folder=src/relpath(spec)
        seed,kind,setup=spec["seed"],spec["kind"],spec["setup"]
        p=load(folder/"plan.json")
        for k,value in dict(clock="wall",wire="shared",theta=.266,seed=seed,kind=kind,start=SCENE,n=1,arms=["Watch"],
                    profiles=["p16d90"],selectors=["Model"],lags=[-1],backend="vllm",offload=0,setup=setup,order=spec["order"],
                    model_revision=load(E/"B9/val/plan.json")["revision"],prep_scene=START,prep_count=1,common_warm=2).items():
            require_equal(p[k],value,"J config "+k)
        check_bridge(p["bridge"])
        times.extend([p["utc_start"],load(folder/"done.json")["utc_end"]])
        wire=Wire(folder,kind)
        extra=wire.rows.pop((f"boot_{seed}",1))
        packets=lines(folder/"rpc.jsonl")
        require_equal(extra,packets[2],"third preparation")
        gs=verify(folder/"original",seed,SCENE,1,profiles=p["profiles"],selectors=p["selectors"],arms=p["arms"],lags=[-1],
               shared=True,model=wire.check,wall=True)[0]
        need(len(gs)==4 and sum(g["issued"] for g in gs)==len(wire.rows),"formal calls")
        replay=folder/"replay"
        hashes=compare(folder/"original",replay,FILES) if deep else {k:normhash(folder/"original"/(k+".csv")) for k in FILES}
        require_equal(hashes,load(replay/"identical.json"),"formal replay")
        if setup=="prepared":compare_loading(folder/"original",replay)
        temp=out/f"replies-{seed}-{kind}-{setup}.csv"
        prime_responses(folder,temp);require_equal(normhash(temp),normhash(folder/"replies.csv"),"playback schedule")
        pairs[seed,kind][setup]=(extra,behavior(folder,wire,gs))
        for mode in ("original","replay"):
            assemblies.add(load(folder/mode/"runtime.json")["assembly"])
            info=startup(folder,setup,seed,mode,extra,packets[:2])
            parts=verify_timing(folder,mode,gs,wire,seed,kind,SCENE)
            counters=summary(parts)
            detail.append(dict(order=spec["order"],seed=seed,kind=kind,setup=setup,mode=mode,under=int(counters["ai99"]<.5),
                         **counters,**decisions(parts),**info))
            for i,rows in enumerate(parts):
                if i in (0,1,3):
                    for r in rows:r.update(setup=setup)
                by[kind,setup,mode][i].extend(rows)
    need(len(assemblies)==1 and times==sorted(times),"build or overlap")
    rows=grouped_j(by,detail);paired=paired_behavior(pairs)
    table(out/"pairs.csv",paired);table(out/"groups.csv",rows);table(out/"versions_by_seed.csv",detail)
    for i,k in [(0,"units"),(1,"events"),(3,"cpu")]:table(out/(k+".csv"),[r for v in by.values() for r in v[i]])
    live=[v for v in rows if v["mode"]=="original"]
    stats=dict(assembly=next(iter(assemblies)),groups=rows,
        all_games=sum(v["matches"] for v in live),actual_requests=sum(v["issued"] for v in live),
        scored_items=sum(v["issued"]*(1 if v["kind"]=="v3" else 5) for v in live),tokens=sum(v["tokens"] for v in live),
        extra_tokens=sum(v["extra_tokens"] for v in live),common_tokens=sum(v["common_tokens"] for v in live),
        matched={k:sum(v[k] for v in paired) for k in paired[0] if k.startswith("same_")})
    write(out/"summary.json",stats)
    if save:
        need(deep and not (E/"J").exists(),"new J archive")
        archive(src,E/"J")
        for spec in schedule_j():
            rel=relpath(spec)
            archive(src/rel,E/"J"/rel);archive(src/rel/"original",E/"J"/rel/"original")
            rpt=E/"J"/rel/"replay";rpt.mkdir(parents=True)
            for file in (src/rel/"replay").iterdir():
                if file.suffix in (".json",".csv",".txt") and file.stem not in FILES:shutil.copyfile(file,rpt/file.name)
        archive(out,E/"J/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("J PASS",len(detail),len(rows),stats["matched"])

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--collect",action="store_true")
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect_j(a.destination)
    else:prime_audit(a.source or E/"J",a.destination,a.source is not None,a.archive)
