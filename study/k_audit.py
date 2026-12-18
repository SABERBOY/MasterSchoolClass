"""K offline reconstruction. The factorial and crossed panels share the same Watch observations."""
from k_collect import *
from online_audit import game_read,combine,export,keep_batch,pct
from d_audit import check_events,incidence
from h_stress import footprint,exposure
from c_audit import criteria,resource_stats,verify_batch,archive_bench,matched_maps
from paired import bootstrap
from supplement import opening,cost
import f_audit as crossed

GROUPS=["profile","method","arm"]
PANEL=GROUPS+["lag"]
COMPARE=[("Watch","NoDrift"),("Watch","NoCooldown"),("NoCooldown","Core"),("NoDrift","Core"),
         ("Watch","A3"),("Core","A3")]

def native_k(src,dest,deep,assembly):
    spec=load(src/"native/cohort.json")
    require_equal(spec,dict(start=K_START,n=K_N,profiles=NATIVE_MAPS,fixed=True,middle=True),"locked native cohort")
    units=[];timing=[];middle=[]
    for s in SEEDS:
        a,c,b1,m,h=verify_batch((src/"native",dest,s,spec,deep))
        require_equal(assembly,load(src/f"native/run/seed{s}/runtime.json")["assembly"],"K native build")
        if s==17:prefix=b1
        for k,v in h.items():require_equal(prefix[k],v,"B1 history")
        units+=a;timing+=c;middle+=m
        if not deep:
            for f in (dest/f"seed{s}").iterdir():require_equal(normhash(f),normhash(src/f"native/derived/seed{s}"/f.name),f.name)
    need(len(units)==4864 and len(middle)==60,"K native matrix")
    table(dest/"units.csv",units);table(dest/"middle.csv",middle);table(dest/"cpu.csv",timing)
    table(dest/"methods.csv",bins(units,["profile","method"],resource_stats))
    for k in ("opponent","seed"):
        table(dest/f"by_{k}.csv",bins(units,["profile","method",k],resource_stats))
    table(dest/"versus_original.csv",matched_maps(units))
    choices=[criteria(gs,middle) for gs in grouped([u for u in units if u["method"]=="B3"],["profile"]).values()]
    table(dest/"eligibility.csv",choices)
    # Older C studies used nominally identical criteria. Never reselect a map here.
    if not deep:
        for f in dest.iterdir():
            if f.is_file():require_equal(normhash(f),normhash(src/"native/derived"/f.name),f.name)
    return units

def endpoint_device(raw):
    """nvidia-smi sampled at batch boundaries, never an in-game peak."""
    first=next(csv.reader(raw.splitlines()[1:],skipinitialspace=True))
    name,driver,total,free,busy=first
    values=(int(total.split()[0]),int(free.split()[0]),int(busy.split()[0]))
    need(0<=values[1]<=values[0] and 0<=values[2]<=100,"GPU summary")
    return name,driver,*values

def check_cell(src,t,deep,assembly):
    path=src/location(t);p=load(path/"plan.json");end=load(path/"done.json")
    require_equal({k:p[k] for k in t},t,"K plan")
    live=t["kind"]!="script"
    expected=dict(stage="K",offload=0,actor=sha(ROOT/f'results/ppo{t["seed"]}/policy.bin'),backend="vllm" if live else "script")
    require_equal({k:p[k] for k in expected},expected,"K conditions")
    meta=load(path/"original/runtime.json")
    require_equal(meta["assembly"],assembly,"K assembly")
    require_equal(load(path/"replay/runtime.json")["assembly"],assembly,"K replay")
    need(p["utc_start"]<end["utc_end"],"time")
    d=game_read(path,deep)
    check_events(path/"original",d)
    shadow=footprint(path/"original",d)
    for r in shadow:r["profile"]=t["profiles"][0]
    gg,ee=d[:2]
    need(len(gg)==size_k(t) and len(ee)==sum(g["issued"] for g in gg),"K total")
    warm=0;extra=0;prep=0
    if live:
        require_equal([(e["episode"],e["id"],e["snap"],e["tag"]) for e in ee],
            [(r["episode"],int(r["id"]),int(r["tick"]),r["tag"]) for r in records(path,"replay-responses")],"replay labels")
        packets=lines(path/"rpc.jsonl");need(len(packets)==len(ee)+2,"K warmup count")
        warm=2
        extra=sum(len(r["reply"].get("probes",[])) or 1 for r in packets[:2])
        prep=sum(r["reply"]["prompt_tokens"]+r["reply"]["completion_tokens"] for r in packets[:2])
        need(extra==warm*(1 if t["kind"]=="v3" else 5),"warmup protocol")
    calls=sum(g["invocations"] for g in gg)
    need(calls==len(ee)*{"v3":1,"v9e":5,"script":0}[t["kind"]],"calls")
    for g in gg:
        if g["arm"]!="A3":need(g["E2"]==g["continued_bad"]==0,"current or continuing guard violated")
    info=dict(block=t["block"],job=t["job"],kind=t["kind"],seed=t["seed"],start=p["utc_start"],end=end["utc_end"],
        assembly=assembly,wall_seconds=meta["wall_seconds"],games=len(gg),issued=len(ee),requests=len(ee)*int(live),inferences=calls,
        tokens=sum(g["tokens"] for g in gg),warm_requests=warm,warm_inferences=extra,warm_tokens=prep)
    enter=endpoint_device(p["gpu"]);exit_device=endpoint_device(end["gpu"])
    require_equal(enter[:3],exit_device[:3],"device at sample boundaries")
    service=[r["ms"] for r in ee if r["ms"] is not None]
    require_equal(len(service),info["requests"],"service time per team request")
    info.update(device=enter[0],driver=enter[1],capacity_mib=enter[2],
        start_free_mib=enter[3],finish_free_mib=exit_device[3],start_busy_pct=enter[4],finish_busy_pct=exit_device[4],
        p50_ms=pct(service,.5),p95_ms=pct(service,.95),p99_ms=pct(service,.99),max_ms=max(service,default=None),
        over_500_ms=sum(ms>500 for ms in service) if live else None,controlled_wait_ms=sum(g["wall_wait_ms"] for g in gg))
    return d,shadow,info

def check_preflight(src):
    pf=load(src/"preflight.json")
    require_equal([r["reference"] for r in pf["references"]],list(PREFLIGHT.values()),"dev references")
    for row in pf["references"]:
        folder=E/row["reference"]
        require_equal(row["games"],sum(1 for _ in records(folder/"original","games")),"dev size")
        require_equal(row["verified"],load(folder/"replay/identical.json"),"frozen dev hashes")
    need(sum(r["games"] for r in pf["checks"])==720,"development checks")
    if src==E/"K":
        from k_revision import check_revision
        check_revision(src)
        dev=E/"Kdev/revised"
        require_equal(load(dev/"preflight.json"),pf,"development receipt")
        require_equal(script_stats(dev/"switches/first"),pf["checks"],"K dev switches")
        require_equal({n:normhash(dev/"switches/first"/(n+".csv")) for n in FILES},pf["script_receipt"],"K dev receipts")
        for label,r in zip(PREFLIGHT,pf["references"]):
            rep=dev/label/"replay"
            require_equal(load(rep/"identical.json"),r["verified"],"K dev prior hashes")
            require_equal(load(rep/"runtime.json")["assembly"],pf["assembly"],"K dev prior assembly")
        for mode in ("first","second"):
            require_equal(player_meta(dev/"switches"/mode,"run",17,1009100,2)["assembly"],pf["assembly"],"K dev player")
    return pf["assembly"]

def controls_k(d):
    q=[g for g in d[0] if g["arm"]=="Watch" and g["profile"] in NATIVE_MAPS]
    keys={(g["method"],g["episode"]) for g in q}
    need(len(keys)==len(q)==13824,"K settings and methods")
    return q,[e for e in d[1] if (e["method"],e["episode"]) in keys],d[2],d[3]

def validate_start(games,paths,scale=K_N):
    cohorts=grouped(games,["seed","profile","scene","opponent"])
    need(len(cohorts)==scale*3*3*4,"all scenes")
    for (_,profile,_,_),grp in cohorts.items():
        cells=[paths[g["method"],g["episode"]][0] for g in grp]
        need(len(cells)==3*{MAIN:6,NEW:10,STRESS:5}[profile] and len(set(cells))==1,"opening differs")
    # Zero exposure is handled in the summary, never inserted as a zero failure rate.
    need(all((r["executed"]==0)==(r["e2_rate"] is None) for r in games),"denominator")

# The Watch-minus-lighter comparisons are paired on the same full starting cell.
METRICS=dict(
    fallback=lambda r:r["fallback"]/r["decisions"],zero=lambda r:int(r["executed"]==0),
    active=lambda r:r["executed"],shifts=lambda r:r["policy_shifts"],bad_first=lambda r:r["E2"],
    stale=lambda r:r["stale"],bad_follow=lambda r:r["continued_bad"],withdraw=lambda r:r["withdrawn"],
    tokens=lambda r:r["tokens"],advantage=lambda r:r["advantage"])
ALL_METRICS={"win":lambda g:int(g["result"]==1),**METRICS}
def factor_rows(d):
    games,events,_,paths=d
    gates=[g for g in games if g["method"]=="v9e" and g["profile"] in FACTOR_MAPS]
    ee=grouped([e for e in events if e["method"]=="v9e" and e["profile"] in FACTOR_MAPS],["episode"])
    out=[];effects=[];first=[];clusters=[]
    for (p,lag),subset in grouped(gates,["profile","lag"]).items():
        groups=grouped(subset,["scene","seed","opponent"])
        grid=[{g["arm"]:g for g in gs} for gs in groups.values()]
        need(all(set(a)==set(FACTORS) for a in grid) and len(grid)*5==len(subset),"arm balance")
        row=dict(profile=p,lag=lag,n=len(grid))
        scenes=defaultdict(list)
        for a in grid:scenes[a["Watch"]["scene"]].append(a)
        row["scenes"]=len(scenes)
        byscene={}
        for scene,units in sorted(scenes.items()):
            t=dict(profile=p,lag=lag,scene=scene,n=len(units))
            for metric,func in ALL_METRICS.items():
                t[metric]=float(np.mean([func(a["Watch"])-func(a["NoDrift"])-func(a["NoCooldown"])+func(a["Core"]) for a in units]))
            clusters.append(t);byscene[scene]=t
        for metric in ALL_METRICS:
            delta,lo,hi=bootstrap([r[metric] for r in byscene.values()])
            row[metric+"_delta"]=delta;row[metric+"_lo"]=lo;row[metric+"_hi"]=hi
        effects.append(row)
        head=len(out)
        for x,y in COMPARE:
            pairs=[(a[x],a[y]) for a in grid]
            compare=contrast(pairs,METRICS)
            dif=0;with_initial=0;decision_diff=0;proposal_diff=0
            for u,v in pairs:
                a,b=[paths["v9e",r["episode"]] for r in (u,v)]
                cs,ds=[ee[r["episode"],] for r in (u,v)]
                need(a[0]==b[0],"first state")
                firsttag=next((j for j,(s,t) in enumerate(zip(a,b)) if s[0]!=t[0]),None)
                decision_diff+=int(firsttag is not None or len(a)!=len(b))
                proposal_diff+=int(cs[0]["tag"]!=ds[0]["tag"])
                i=next((j for j,(s,t) in enumerate(zip(a,b)) if s[1]!=t[1]),None)
                if i is None:
                    need(len(a)==len(b) and [w[2] for w in a]==[w[2] for w in b],"identical actions, different states")
                    continue
                dif+=1;tick=i*5;with_initial+=int(tick==lag)
                need(tick>=lag and all(s[2]==t[2] for s,t in zip(a[:i],b[:i])),"not same prefix")
                def reasons(z):
                    return "|".join(("withdraw" if c["withdrawn"]==tick else c["admission"] if c["admission"]!="accepted" else c["resolution"])
                        for c in z if tick in (c["withdrawn"],c["opportunity"],c["receive"]))
                def proposals(z):
                    return [(c["id"],c["snap"],c["tag"]) for c in z if c["snap"]<tick]
                first.append(dict(profile=p,lag=lag,x=x,y=y,scene=u["scene"],seed=u["seed"],opponent=u["opponent"],tick=tick,
                    prefix=a[i-1][2],x_tag=a[i][0],y_tag=b[i][0],x_actions=a[i][1],y_actions=b[i][1],
                    x_event=reasons(cs),y_event=reasons(ds),same_earlier_proposals=int(proposals(cs)==proposals(ds)),
                    x_won=int(u["result"]==1),y_won=int(v["result"]==1)))
            out.append(dict(profile=p,lag=lag,x=x,y=y,**compare,different=dif,first_delivery=with_initial,
                    different_active=decision_diff,different_first_proposal=proposal_diff))
        for metric in ALL_METRICS:
            key=metric+"_delta"
            for i,j in [(0,2),(1,3)]:
                need(abs(out[head+i][key]-out[head+j][key]-row[key])<1e-8,"interaction arithmetic")
    return out,effects,first,clusters

def ledgers(d):
    index=grouped(d[1],["method","episode"])
    rows=[]
    for g in d[0]:
        seqs=index.pop((g["method"],g["episode"]))
        tags=[e["tag"] for e in seqs if e["activate"]>=0]
        rows.append(dict(**g,events=[dict(r,id=str(r["id"]),snap=str(r["snap"])) for r in seqs],repeat=sum(a==b for a,b in zip(tags,tags[1:]))))
    need(not index,"unclaimed charges")
    return bins(rows,PANEL,cost),bins(rows,PANEL,opening),bins(rows,GROUPS,cost)

def budget(rows):
    fields="games issued requests inferences tokens warm_requests warm_inferences warm_tokens".split()
    stats=lambda a:{k:sum(r[k] for r in a) for k in fields}
    return [*bins(rows,["kind"],stats),{"kind":"total",**stats(rows)}]

def matrix(d,out,native=None,partial=False):
    gs,events,_,_=d
    summary=export(d,out)
    table(out/"incidence.csv",incidence(d,PANEL))
    exp=[g for g in gs if g["method"]=="v9e"]
    ecalls=[r for r in events if r["method"]=="v9e"]
    table(out/"exposure.csv",exposure(exp,ecalls,PANEL))
    table(out/"exposure_total.csv",exposure(exp,ecalls,GROUPS))
    costs,opens,costs_total=ledgers(d)
    table(out/"cost.csv",costs);table(out/"opening.csv",opens);table(out/"cost_total.csv",costs_total)
    pr,it,first,sc=factor_rows(d)
    need(len(pr)==36 and len(it)==6 and all(r["n"]==(16 if partial else 384) for r in pr),"K matched panel")
    table(out/"gate_pairs.csv",pr);table(out/"gate_interaction.csv",it)
    table(out/"interaction_by_scene.csv",sc)
    if first:table(out/"first_actions.csv",first)
    if partial:return
    validate_start(gs,d[3])
    # F comparison uses Watch only on the original and modified maps.
    watch=controls_k(d)
    table(out/"rates.csv",crossed.profile_sensitivity(watch[0]))
    table(out/"paired_native.csv",crossed.baseline(watch,native))
    for suffix,keys in [("total",[]),("lag",["lag"]),("seed",["lag","seed"]),("opponent",["lag","opponent"])]:
        table(out/f"paired_{suffix}.csv",crossed.paired(watch,["profile"]+keys))
    effects,interactions,scenes=crossed.maps_and_interaction(watch)
    table(out/"map_effects.csv",effects);table(out/"interaction.csv",interactions);table(out/"scene_interaction.csv",scenes)
    for r in summary:
        need(r["games"]==1152,"each method equally represented")
    need(len(summary)==21,"K 6+10+5")

def full_check(src,destination,deep,save,block):
    schedule=jobs_k()
    require_equal(load(src/"schedule.json"),schedule,"K frozen order")
    assembly=check_preflight(src)
    destination.mkdir(parents=True,exist_ok=False)
    batches=[];shadow=[];meta=[]
    if block:
        need(1<=block<=24 and deep and not save,"only check a collected block")
        schedule=schedule[(block-1)*5:block*5]
    controls=native_k(src,destination/"native",deep,assembly) if not block else None
    for t in schedule:
        data,s,i=check_cell(src,t,deep,assembly)
        batches.append(data);shadow+=s;meta.append(i)
    need(all(u["end"]<=v["start"] for u,v in zip(meta,meta[1:])),"concurrent clocks")
    merged=combine(batches)
    out=destination/"derived"
    matrix(merged,out,controls,bool(block))
    table(out/"blocks.csv",meta)
    table(out/"shadow.csv",shadow)
    invoice=budget(meta);table(out/"budget.csv",invoice)
    require_equal(len(shadow),sum(r["executed"] for r in merged[0] if r["arm"]=="A3"),"A3 denominator")
    if block:
        print("K checked block",block,"games",len(merged[0]));return
    a=invoice[-1]
    verify_sizes={"v3":2304,"v9e":12672,"script":9216,"total":24192}
    require_equal({r["kind"]:r["games"] for r in invoice},verify_sizes,"sample accounting")
    require_equal([a[k] for k in ("warm_requests","warm_inferences")],[192,768],"separate warm-ups")
    need(a["tokens"]==sum(r["tokens"] for r in merged[1]),"K token balance")
    counts=dict(assembly=assembly,first=meta[0]["start"],last=meta[-1]["end"],native=len(controls),
             batches=len(meta),live=14976,scripts=9216,all_games=len(controls)+a["games"],
             episode_replays=len(controls)+a["games"],middle_candidates=7680,**{k:v for k,v in a.items() if k!="kind"})
    write(out/"summary.json",counts)
    if save:
        need(deep and not (E/"K").exists(),"K archive already exists")
        archive(src,E/"K")
        archive_bench(src/"native",E/"K/native",destination/"native")
        for t in schedule:keep_batch(src/location(t),E/"K"/location(t))
        archive(out,E/"K/derived")
    elif not deep:
        for f in out.iterdir():require_equal(normhash(f),normhash(src/"derived"/f.name),f.name)
    print("K PASS",counts,flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--source",type=Path)
    parser.add_argument("--archive",action="store_true")
    parser.add_argument("--block",type=int)
    a=parser.parse_args()
    full_check(a.source or E/"K",a.out,a.source is not None,a.archive,a.block)
