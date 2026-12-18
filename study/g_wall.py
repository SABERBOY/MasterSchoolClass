"""Paired wall-clock headless runs. The service is never consulted when replaying recorded tickets."""
from online_audit import *
from d_audit import check_events
from contextlib import contextmanager
import argparse

WALL=ROOT/"build/wall/Wall.exe"
START=1009000
def timetable():
    return [dict(seed=s,kind=k,start=START,n=1,profile="p16d90",lag=-1,arm="Watch")
        for s in SEEDS for k in (["v9e","v3"] if s==43 else ["v3","v9e"])]

@contextmanager
def graphics(file):
    with file.open("xb") as out:
        reader=subprocess.Popen(["nvidia-smi","--query-gpu=timestamp,utilization.gpu,memory.used,temperature.gpu,power.draw",
             "--format=csv,nounits,noheader","--loop-ms=500"],stdout=out,creationflags=subprocess.CREATE_NO_WINDOW)
        try:yield
        finally:
            if reader.poll() is None:reader.terminate()
            reader.wait(10)

def clock_player(path,seed,recording=None):
    args=["--wire","shared","--timing","yes"]
    if recording is None:args+=["--port",18472]
    else:args+=["--replies",recording.resolve()]
    launch(path,"study-wall",START,1,ROOT/f"results/ppo{seed}/policy.bin",list(map(str,args)),WALL)

def response_file(src,dest):
    calls=list(records(src/"original","calls"))
    rows=lines(src/"rpc.jsonl")[2:]
    need(len(calls)==len(rows),"wall RPC count")
    out=[]
    for c,x in zip(calls,rows):
        q=x["query"];r=x["reply"]
        require_equal((c["episode"],int(c["id"]),int(c["snap"]),c["tag"]),(q["episode"],q["request_id"],q["snapshot_tick"],r["tag"]),"routing")
        out.append(dict(episode=c["episode"],id=c["id"],snap=c["snap"],tag=c["tag"],receive=c["receive"]))
    table(dest,out)

def collect(out):
    require_equal(load(E/"F/derived/summary.json")["all_games"],18688,"F not complete")
    require_equal(sha(BRIDGE),load(E/"B9/val/plan.json")["bridge"],"bridge")
    specs=timetable()
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"schedule.json",specs)
    require_equal(load(out/"schedule.json"),specs,"wall plan")
    for p in specs:
        folder=out/f'seed{p["seed"]}'/p["kind"]
        if (folder/"done.json").exists():
            need((folder/"replay/identical.json").is_file(),"missing wall receipt")
            continue
        print(datetime.now().isoformat(timespec="seconds"),"START",folder,flush=True)
        folder.mkdir(parents=True,exist_ok=False)
        plan=stamps(folder,p["kind"],START,1,p["seed"],["p16d90"],["Watch"],[-1],["Model"])
        plan["clock"]="wall"
        write(folder/"plan.json",plan)
        with bridge(folder,prompt=p["kind"],binary=BRIDGE,port=18472) as call:
            for i in range(2):
                r=call(query(i),timeout=65)
                need(r["backend"]=="vllm" and r["tag"] in POSTURES,"warm up")
            with graphics(folder/"original-gpu.csv"):clock_player(folder/"original",p["seed"])
        response_file(folder,folder/"replies.csv")
        with graphics(folder/"replay-gpu.csv"):clock_player(folder/"replay",p["seed"],folder/"replies.csv")
        write(folder/"replay/identical.json",compare(folder/"original",folder/"replay",FILES))
        write(folder/"done.json",dict(utc_end=datetime.utcnow().isoformat()+"Z",gpu=gpu()))
        print(datetime.now().isoformat(timespec="seconds"),"REPLAY VERIFIED",folder,flush=True)

def gpu_samples(folder,which):
    with raw(folder/(which+"-gpu.csv")) as f:
        rows=[r for r in csv.reader(f) if r]
    need(len(rows)>3,"monitoring")
    values=[]
    for r in rows:
        need(len(r)==5,"GPU log")
        t=datetime.strptime(r[0].strip(),"%Y/%m/%d %H:%M:%S.%f")
        u,m,c,w=map(float,r[1:])
        need(0<=u<=100 and m>0 and 0<c<130 and w>=0,"GPU sample bounds")
        values.append((u,m,c,w))
    return values

def verify_timing(folder,which,games,wire,seed,kind):
    live=which=="original"
    directory=folder/which
    player_meta(directory,"wall",seed,START,1)
    # Calls are one of the four exactly equal replay tables. Only clocks differ.
    inputs=[seq(folder/"original" if n=="calls" else directory,n) for n in ["calls","decision","cpu","frames","delivery"]]
    out=[];events=[];frames=[];ai=[];sensors=gpu_samples(folder,which);first=True
    for g in games:
        ep=g["episode"];t=g["ticks"];pack=[next(i) for i in inputs]
        need(all(k==ep for k,rows in pack),"wall joins")
        cs,ds,ts,fs,deliver=[rows for k,rows in pack]
        need(len(cs)==g["issued"]==len(deliver) and len(ds)==len(ts)==t//5,"wall ledger size")
        meta=dict(seed=seed,kind=kind,mode=which,opponent=g["opponent"],episode=ep)
        moments=[0.0];deltas=[]
        for j,f in enumerate(fs,1):
            value=float(f["delta_ms"]);now=float(f["start_ms"])
            need(j==int(f["frame"]) and value>0 and now>=moments[-1],"frame order")
            if j>1:need(abs(now-moments[-1]-value)<.0001,"frame delta")
            moments.append(now);deltas.append(value)
        need(moments[-1]>=100*t and moments[-2]<100*t,"end cadence")
        frames.extend(deltas);metrics=[];previous=-1
        for j,(d,r) in enumerate(zip(ds,ts)):
            k=j*5;ix=int(d["frame"])
            start,poll,after,end=map(float,[d["decision_ms"],d["poll_ms"],d["after_poll_ms"],d["end_ms"]])
            ms=float(r["ai_ms"])
            need(k==int(d["tick"])==int(r["tick"]) and ix>previous and float(r["controlled_wait_ms"])==0,"decision order")
            need(moments[ix]<=start<=poll<=after<=end and start>=k*100 and abs(end-start-ms)<.00001,"clock accounting")
            if ix>previous+1:need(moments[ix-1]<k*100,"skipped eligible frame")
            ai.append(dict(**meta,tick=k,ms=ms,lag_ms=start-k*100,first=int(first),frame=ix))
            metrics.append(ms);previous=ix;first=False
        need(sum(int(d["submitted"])>0 for d in ds)==len(cs) and sum(int(d["arrived"])>0 for d in ds)==g["delivered"],"clock events")
        for c,m in zip(cs,deliver):
            j=int(c["id"]);snap=int(c["snap"]);received=int(c["receive"]);end=received<0
            issue=ds[snap//5];begin=float(m["issued_ms"]);ready=float(m["ready_ms"]);done=float(m["handled_ms"])
            require_equal((j,snap,received),(int(m["id"]),int(m["snap"]),int(m["receive"])),"wall receipt")
            need(j==int(issue["submitted"]) and float(issue["decision_ms"])<=begin<=float(issue["end_ms"]) and done>=begin,"issuing")
            late_poll=0
            if end:need(done>=t*100 and c["admission"]=="ended","unapplied")
            else:
                d=ds[received//5]
                need(received>=snap+5 and int(d["arrived"])==j and float(d["poll_ms"])<=done<=float(d["end_ms"])+.00001,"delivery instant")
            if live:
                r=wire.rows[ep,j]["reply"]
                need(begin<=ready<=done and (end or ready<=float(d["after_poll_ms"])),"wall reply order")
                last=(t if end else received)//5
                # Completion is stamped inside the task just before IsCompleted becomes visible.
                late_poll=sum(ready<float(d0["poll_ms"]) for d0 in ds[snap//5+1:last])
                tokens=r["prompt_tokens"]+r["completion_tokens"]
                ms=float(r["inference_ms"])
            else:
                require_equal(ready,-1,"offline timing")
                tokens=0;ms=None
            events.append(dict(**meta,id=j,snap=snap,receive=received,admission=c["admission"],resolution=c["resolution"],
                       elapsed_sim_s=None if end else (received-snap)/10,model_ms=ms,tokens=tokens,
                       elapsed_rpc_ms=ready-begin if live else None,handled_ms=done-begin,
                       post_return_ms=done-ready if live and not end else None,possible_missed=late_poll))
        out.append(dict(**meta,ticks=t,result=g["result"],issued=g["issued"],accepted=g["accepted"],executed=g["executed"],
                E2=g["E2"],fallback=g["fallback"],decisions=g["decisions"],unique_states=g["digest"],
                frames=len(deltas),p99_frame=pct(deltas,.99),max_frame=max(deltas),p99_ai=pct(metrics,.99),max_ai=max(metrics),
                wall_end_ms=moments[-1],overrun_ms=moments[-1]-100*t))
    need(all(next(x,None) is None for x in inputs),"extra wall rows")
    return out,events,frames,ai,sensors

def summary(data):
    games,events,frames,ai,sensors=data
    measured=[r["ms"] for r in ai];warm=[r["ms"] for r in ai if not r["first"]]
    latencies=lambda k:[x[k] for x in events if x[k] is not None]
    count=lambda k:sum(g[k] for g in games)
    tokens=sum(e["tokens"] for e in events)
    gpu=[v[0] for v in sensors];watts=[v[3] for v in sensors]
    d=dict(matches=len(games),decisions=len(measured),frames=len(frames),issued=len(events),
        delivered=sum(r["receive"]>=0 for r in events),ended=sum(r["receive"]<0 for r in events),
        first_boundary=sum(r["elapsed_sim_s"]==.5 for r in events),accepted=count("accepted"),activated=count("executed"),
        E2=count("E2"),fallback=count("fallback")/count("decisions"),tokens=tokens,tokens_per_match=tokens/len(games),
        tokens_per_minute=600*tokens/count("ticks"),rejected_tokens=sum(e["tokens"] for e in events if e["resolution"]=="rejected"),
        unused_tokens=sum(e["tokens"] for e in events if e["resolution"]!="executed"),
        ai50=pct(measured,.5),ai99=pct(measured,.99),exceed=sum(v>=.5 for v in measured),max_ai=max(measured),
        ai99_without_first=pct(warm,.99),firsts=len(measured)-len(warm),frame50=pct(frames,.5),frame99=pct(frames,.99),
        frame_max=max(frames),frame_over_33=sum(v>100/3 for v in frames),scheduler99=pct([r["lag_ms"] for r in ai],.99),
        possible_missed=sum(r["possible_missed"] for r in events),gpu_samples=len(gpu),gpu50=pct(gpu,.5),gpu95=pct(gpu,.95),
        watts50=pct(watts,.5),temperature_max=max(v[2] for v in sensors))
    for k in ("model_ms","elapsed_rpc_ms","post_return_ms"):
        a=latencies(k);d.update({k+"_p50":pct(a,.5),k+"_p95":pct(a,.95),k+"_max":max(a) if a else None})
    return d

def wall_audit(src,out,deep=False,save=False):
    out.mkdir(parents=True,exist_ok=False)
    require_equal(load(src/"schedule.json"),timetable(),"G plan")
    assemblies=set();by=defaultdict(lambda:[[] for _ in range(5)])
    detail=[];ts=[];seq_times=[]
    for spec in timetable():
        seed=spec["seed"];kind=spec["kind"]
        folder=src/f"seed{seed}"/kind
        p=load(folder/"plan.json")
        require_equal((p["clock"],p["wire"],p["arms"],p["theta"],p["lags"],p["seed"],p["kind"],p["profiles"],p["selectors"],p["start"],p["n"]),
           ("wall","shared",["Watch"],.266,[-1],seed,kind,["p16d90"],["Model"],START,1),"wall config")
        require_equal((p["backend"],p["model_revision"],p["offload"],p["bridge"]),
            ("vllm",load(E/"B9/val/plan.json")["revision"],0,load(E/"B9/val/plan.json")["bridge"]),"engine")
        seq_times.extend([p["utc_start"],load(folder/"done.json")["utc_end"]])
        wire=Wire(folder,kind)
        gs=verify(folder/"original",seed,START,1,profiles=p["profiles"],selectors=p["selectors"],arms=p["arms"],lags=[-1],
            shared=True,model=wire.check,wall=True)[0]
        need(len(gs)==4 and len(wire.rows)==sum(g["issued"] for g in gs),"record count")
        replay=folder/"replay"
        hashes=compare(folder/"original",replay,FILES) if deep else {k:normhash(folder/"original"/(k+".csv")) for k in FILES}
        require_equal(hashes,load(replay/"identical.json"),"wall replay")
        temp=out/f"replies-{seed}-{kind}.csv"
        response_file(folder,temp);require_equal(normhash(temp),normhash(folder/"replies.csv"),"recorded delivery file")
        for mode in ("original","replay"):
            assemblies.add(load(folder/mode/"runtime.json")["assembly"])
            parts=verify_timing(folder,mode,gs,wire,seed,kind)
            detail.append(dict(seed=seed,kind=kind,mode=mode,**summary(parts)))
            for k,v in enumerate(parts):by[kind,mode][k].extend(v)
            ts.append(dict(seed=seed,kind=kind,mode=mode,elapsed=load(folder/mode/"runtime.json")["wall_seconds"]))
    need(len(assemblies)==1 and sorted(seq_times)==seq_times,"player or timing overlap")
    rows=[dict(kind=k,mode=m,**summary(v)) for (k,m),v in by.items()]
    table(out/"clocks.csv",ts);table(out/"groups.csv",rows);table(out/"versions_by_seed.csv",detail)
    for i,kind in [(0,"units"),(1,"events"),(3,"cpu")]:table(out/(kind+".csv"),[r for v in by.values() for r in v[i]])
    write(out/"summary.json",dict(assembly=next(iter(assemblies)),groups=rows))
    if save:
        need(deep and not (E/"G").exists(),"new G archive")
        archive(src,E/"G")
        for p in timetable():
            rel=Path(f'seed{p["seed"]}')/p["kind"]
            archive(src/rel,E/"G"/rel);archive(src/rel/"original",E/"G"/rel/"original")
            rpt=E/"G"/rel/"replay";rpt.mkdir(parents=True)
            for file in (src/rel/"replay").iterdir():
                if file.suffix in (".json",".csv",".txt") and file.stem not in FILES:shutil.copyfile(file,rpt/file.name)
        archive(out,E/"G/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("G PASS",len(detail),len(rows))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--collect",action="store_true")
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    if a.collect:collect(a.destination)
    else:wall_audit(a.source or E/"G",a.destination,a.source is not None,a.archive)
