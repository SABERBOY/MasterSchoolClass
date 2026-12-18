"""Blindly reconstruct both factors, then estimate contrasts using intact scenario blocks."""
from f_collect import *
from d_audit import game_read,check_events,combine,export,incidence,keep_batch
from c_audit import resource_stats,verify_batch,archive_bench
from paired import bootstrap
import argparse
LIVE=["v3","v9e"]
ALL=LIVE+CONTROLS
NATIVE=["B2","B3","Flank","Hold"]
FACTORS=["scene","seed","opponent","lag"]

def check_group(src,block,deep):
    batches=[];receipts=[]
    for kind in block["order"]:
        folder=src/block["name"]/kind
        p=load(folder/"plan.json");end=load(folder/"done.json")
        fields=dict(seed=block["seed"],n=4,start=block["start"],profiles=block["profiles"],kind=kind,
                    selectors=["Model"] if kind!="script" else block["controls"],arms=["Watch"],lags=list(LAGS),
                    actor=sha(ROOT/f'results/ppo{block["seed"]}/policy.bin'),offload=0)
        require_equal({k:p[k] for k in fields},fields,"assignment")
        data=game_read(folder,deep)
        check_events(folder/"original",data)
        games,calls=data[:2]
        need(len(games)==(96 if kind!="script" else 384),"block size")
        if kind!="script":
            observed=[(e["episode"],e["id"],e["snap"],e["tag"]) for e in calls]
            stored=[(r["episode"],int(r["id"]),int(r["tick"]),r["tag"]) for r in records(folder,"replay-responses")]
            need(observed==stored,"recorded labels")
        m=load(folder/"original/runtime.json")
        require_equal(m["assembly"],load(folder/"replay/runtime.json")["assembly"],"build")
        need(p["utc_start"]<end["utc_end"],"time")
        receipts.append(dict(block=block["name"],kind=kind,assembly=m["assembly"],start=p["utc_start"],end=end["utc_end"],
               seconds=m["wall_seconds"],games=len(games),requests=len(calls),tokens=sum(g["tokens"] for g in games),
               warmup_invocations={"v3":2,"v9e":10,"script":0}[kind]))
        batches.append(data)
    data=combine(batches)
    # Startup is common to all methods. First HP, motion and random outcomes agree within map.
    for key,group in grouped(data[0],["profile","scene","opponent"]).items():
        paths=[data[3][g["method"],g["episode"]] for g in group]
        need(len(paths)==len(ALL)*len(LAGS) and len({p[0] for p in paths})==1,"divergent pre-request histories")
    return data,receipts

def compare_xy(grid,paths,x,y):
    pairs=[(d[x],d[y]) for d in grid]
    r=contrast(pairs,dict(advantage=lambda g:g["advantage"],shifts=lambda g:g["policy_shifts"],
               fallback=lambda g:g["fallback"]/g["decisions"],tokens=lambda g:g["tokens"],invalid=lambda g:g["E2"]))
    for j,label in enumerate(("tag","action","state")):
        differed=0
        for a,b in pairs:
            p=paths[x,a["episode"]];q=paths[y,b["episode"]]
            differed+=len(p)!=len(q) or any(u[j]!=v[j] for u,v in zip(p,q))
        r[label+"_different"]=differed
    return dict(x=x,y=y,**r)

def grids(games,by):
    for group,rows in grouped(games,by).items():
        boxes=[]
        for k,rs in grouped(rows,FACTORS).items():
            methods={g["method"]:g for g in rs}
            need(set(methods)==set(ALL) and len(rs)==len(ALL),"missing paired methods")
            boxes.append(methods)
        yield dict(zip(by,group)),boxes

def paired(data,by):
    for sub,boxes in grids(data[0],by):
        for other in ["v3"]+CONTROLS:
            yield {**sub,**compare_xy(boxes,data[3],"v9e",other)}

def baseline(data,controls):
    idx={(r["profile"],r["scene"],r["opponent"],r["seed"],r["method"]):r for r in controls}
    need(len(idx)==len(controls),"repeated baseline")
    for sub,boxes in grids(data[0],["profile","lag"]):
        for key in NATIVE:
            pairs=[]
            for d in boxes:
                u=d["v9e"];v=idx[u["profile"],u["scene"],u["opponent"],u["seed"],key]
                pairs.append((u,v))
            need(len(set(b["episode"] for a,b in pairs))==N*12,"reference used within a lag")
            diff=contrast(pairs,dict(advantage=lambda s:s["advantage"]))
            yield dict(**sub,x="v9e",y="native_"+key,**diff)

def maps_and_interaction(data):
    by_map=grouped(data[0],["profile"]+FACTORS+["method"])
    def key(u):return tuple(u[field] for field in FACTORS)
    need(len(by_map)==len(data[0]),"duplicate crossed cells")
    def win(u):return int(u["result"]==1)
    effects=[];interactions=[];samples=[]
    for lag in LAGS:
        first=[u for u in data[0] if u["lag"]==lag and u["method"]=="v9e" and u["profile"]=="base"]
        need(len(first)==N*12,"exposure cells")
        cube=[{(m,p):by_map[(p,)+key(g)+(m,)][0] for m in ALL for p in MAPS} for g in first]
        for m in ALL:
            linked=[(row[m,MAPS[1]],row[m,MAPS[0]]) for row in cube]
            effects.append(dict(method=m,lag=lag,**contrast(linked,dict(advantage=lambda u:u["advantage"],tokens=lambda u:u["tokens"],
               E2=lambda u:u["E2"],fallback=lambda u:u["fallback"]/u["decisions"]))))
        byscene=grouped([dict(scene=row["v9e","base"]["scene"],units=row) for row in cube],["scene"])
        for other in ["v3"]+CONTROLS:
            per_scene=[]
            for (scene,),group in sorted(byscene.items()):
                def mean_gap(p):
                    a=[s["units"] for s in group]
                    need(len(a)==12,"scene size")
                    return float(np.mean([win(r["v9e",p])-win(r[other,p]) for r in a]))
                gap0=mean_gap("base");gap1=mean_gap("p16d90");dif=gap1-gap0
                samples.append(dict(lag=lag,scene=scene,x="v9e",y=other,base=gap0,selected=gap1,interaction=dif))
                per_scene.append((gap0,gap1,dif))
            mean,lo,hi=bootstrap([v[2] for v in per_scene])
            interactions.append(dict(lag=lag,x="v9e",y=other,scenes=len(byscene),base=float(np.mean([v[0] for v in per_scene])),
                selected=float(np.mean([v[1] for v in per_scene])),difference=mean,lo=lo,hi=hi))
    return effects,interactions,samples

def profile_sensitivity(rows):
    for k,g in grouped(rows,["profile","method"]).items():
        wins=[u["result"]==1 for u in g]
        scene=grouped(g,["scene"])
        need(len(scene)==N and {len(x) for x in scene.values()}=={36},"unbalanced")
        mean,lo,hi=bootstrap([np.mean([u["result"]==1 for u in s]) for s in scene.values()])
        yield dict(profile=k[0],method=k[1],n=len(wins),wins=sum(wins),rate=mean,lo=lo,hi=hi,
                    games_per_scene=36,scenes=N,min_seed=min(np.mean([u["result"]==1 for u in g if u["seed"]==s]) for s in SEEDS),
                    max_seed=max(np.mean([u["result"]==1 for u in g if u["seed"]==s]) for s in SEEDS))

def audit_cross(src,dest,deep=False,save=False):
    plan=crossed_schedule();require_equal(load(src/"schedule.json"),plan,"F schedule")
    cfg=load(src/"native/cohort.json")
    require_equal(cfg,dict(start=START,n=N,profiles=MAPS,fixed=True,middle=False),"F native")
    dest.mkdir(parents=True,exist_ok=False)
    native=[];timers=[];assembly=load(E/"D/derived/summary.json")["assembly"]
    if deep and not save:assembly=load(src/"native/run/seed17/runtime.json")["assembly"]
    for s in SEEDS:
        rows,clock,_,_,_=verify_batch((src/"native",dest/"native",s,cfg,deep))
        require_equal(assembly,load(src/f"native/run/seed{s}/runtime.json")["assembly"],"native")
        native+=rows;timers+=clock
        if not deep:
            for f in (dest/f"native/seed{s}").iterdir():
                require_equal(normhash(f),normhash(src/f"native/derived/seed{s}"/f.name),f.name)
    need(len(native)==4864,"native coverage")
    records_out=[];batches=[]
    for block in plan:
        d,receipts=check_group(src,block,deep)
        records_out+=receipts;batches.append(d)
    need(len(records_out)==72 and all(r["assembly"]==assembly for r in records_out),"player match")
    need(all(a["end"]<=b["start"] for a,b in zip(records_out,records_out[1:])),"concurrent clocks")
    data=combine(batches);games=data[0]
    need(Counter(u["method"] for u in games)==Counter({v:2304 for v in ALL}),"F denominators")
    out=dest/"derived"
    summary=export(data,out)
    table(out/"native.csv",native);table(out/"native_cpu.csv",timers)
    table(out/"native_rates.csv",bins(native,["profile","method"],resource_stats))
    table(out/"blocks.csv",records_out)
    table(out/"incidence.csv",incidence(data,["profile","method","lag"]))
    table(out/"rates.csv",profile_sensitivity(games))
    table(out/"paired_native.csv",baseline(data,native))
    for suffix,k in [("total",[]),("lag",["lag"]),("seed",["lag","seed"]),("opponent",["lag","opponent"])]:
        print("pairing",suffix,flush=True)
        table(out/f"paired_{suffix}.csv",paired(data,["profile"]+k))
    effects,interactions,scenes=maps_and_interaction(data)
    table(out/"map_effects.csv",effects);table(out/"interaction.csv",interactions);table(out/"scene_interaction.csv",scenes)
    model=[u for u in games if u["method"] in LIVE]
    counts=dict(all_games=len(games)+len(native),live=len(model),scripts=len(games)-len(model),native=len(native),actor_assembly=assembly,
        actual_requests=sum(r["issued"] for r in model),scored_items=sum(r["invocations"] for r in model),
        separate_warmup_items=sum(r["warmup_invocations"] for r in records_out),tokens=sum(g["tokens"] for g in model),
        episode_replays=len(games)+len(native))
    write(out/"summary.json",counts)
    if save:
        need(deep and not (E/"F").exists(),"archive")
        archive(src,E/"F");archive_bench(src/"native",E/"F/native",dest/"native")
        for block in plan:
            for kind in block["order"]:
                keep_batch(src/block["name"]/kind,E/"F"/block["name"]/kind)
        archive(out,E/"F/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("F PASS",counts)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("destination",type=Path)
    p.add_argument("--source",type=Path)
    p.add_argument("--archive",action="store_true")
    p.add_argument("--block",type=int)
    a=p.parse_args()
    if a.block:
        need(a.source is not None and not a.archive and 1<=a.block<=24,"usage")
        d,r=check_group(a.source,crossed_schedule()[a.block-1],True)
        incidence(d,["profile","method","lag"])
        list(paired(d,["profile","lag"]))
        print("F integrity only",r)
    else:audit_cross(a.source or E/"F",a.destination,a.source is not None,a.archive)
