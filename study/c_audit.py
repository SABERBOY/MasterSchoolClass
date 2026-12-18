"""Retain every configuration. Select by blinded, deterministic mechanics criteria only."""
from c_collect import *
from evaluate import TESTS
from analyze_online import response
from audit import seq
from paired import contrast,bootstrap
from concurrent.futures import ProcessPoolExecutor

def bench_batch(folder,seed,cfg):
    start=cfg["start"];n=cfg["n"];profiles=cfg["profiles"]
    methods=(["B1"] if seed==17 else []) + (list(STYLES) if cfg["fixed"] else ["B2","B3"])
    player_meta(folder,"bench",seed,start,n)
    expected=set(itertools.product(profiles,methods,range(start,start+n),OPP))
    times=seq(folder,"timing");steps=seq(folder,"timeline")
    units=[];clocks={};b1={}
    for r in records(folder,"cells"):
        rowint(r,"capacity seed scene result ticks bl rl switches first_switch protected_blue protected_red raw_blue raw_red remaining sheltered live_steps")
        for k in ["damage","blue","red","control"]:r[k]=float(r[k])
        m=r["method"];p=r["profile"];o=r["opponent"];s=r["scene"];id=r["episode"];t=r["ticks"]
        expected.remove((p,m,s,o))
        need(r["seed"]==(0 if m=="B1" else seed) and id==f'b{r["seed"]}_{s}_{OPP.index(o)}_{p}_{m}',"alias")
        require_equal((r["capacity"],round(r["damage"]*100)),LEVELS[p],"two-sided settings")
        it,ts=next(times);ii,ss=next(steps)
        need(it==ii==id and len(ss)==len(ts)==t//5 and 0<t<=450 and t%5==0,"length")
        cpu=[];lastB=lastR=500;pb=pr=0;bl=rl=5;left=6*r["capacity"];switch=[];shown=[];control=0
        for j,(a,b) in enumerate(zip(ss,ts)):
            k=5*j;need(int(a["tick"])==int(b["tick"])==k and bl>0 and rl>0,"time")
            v=float(b["ai_ms"]);need(0<=v<1e4,"CPU time");cpu.append(v)
            z=a["active"];micro=int(a["micro"])
            need(0<=micro<=bl and z in (["BT"] if m=="B1" else POSTURES if m=="B3" else ["Push" if m=="B2" else m]),"posture")
            if micro:shown.append(z)
            if a["switched"]=="1":switch.append(k)
            if o in ("Aggressive","Evasive"):need(a["mode"]==("Chase" if o=="Aggressive" else "Kite"),"fixed style")
            elif o=="Balanced":need(a["mode"]==("Kite" if switch else "Pressure"),"single switch")
            if m=="B1" and k+5 in (40,80):b1[p,s,o,k+5]=a["hash"]
            curB,curR,gb,gr,q,nb,nr,bar=float(a["blue_hp"]),float(a["red_hp"]),int(a["protected_blue"]),int(a["protected_red"]),int(a["remaining"]),int(a["bl"]),int(a["rl"]),float(a["control"])
            need(0<=curB<=lastB and 0<=curR<=lastR and nb<=bl and nr<=rl and 0<=q<=left and abs(bar-control)<=1.251,"monotone resources")
            need(0<=gb-pb<=rl and 0<=gr-pr<=bl and left-q<=gb-pb+gr-pr and ((gb-pb+gr-pr==0)==(left-q==0)),"charge accounting")
            lastB,lastR,pb,pr,left,bl,rl,control=curB,curR,gb,gr,q,nb,nr,bar
        require_equal([lastB,lastR,pb,pr,left,bl,rl,control,ss[-1]["hash"]],[r[k] for k in "blue red protected_blue protected_red remaining bl rl control digest".split()],id)
        need((0<=r["sheltered"]<=r["live_steps"]) and all(5*r["protected_"+c]<=r["raw_"+c]<=8*r["protected_"+c] for c in ("blue","red")),"amount bounds")
        if o=="Balanced":need(len(switch)<=1 and (bool(switch) or t<=100),"missed switch")
        if o in ("Aggressive","Evasive"):need(not switch,"fixed style switched")
        need(len(switch)==r["switches"] and (switch[0] if switch else -1)==r["first_switch"],"switch")
        need(t==450 or not bl*rl,"end time")
        result=np.sign(bl-rl) if bl*rl==0 else np.sign(np.float32(np.float32(lastB)-np.float32(lastR))+np.float32(control))
        need(int(result)==r["result"] and r["finish"]==("clock" if bl*rl else ("elimination" if bl+rl else "mutual")),"outcome")
        r["advantage"]=lastB-lastR+control
        r["saved_blue"]=r["raw_blue"]*(1-r["damage"]);r["saved_red"]=r["raw_red"]*(1-r["damage"])
        r["protected_fraction"]=proportion(r["sheltered"],r["live_steps"])
        r.update({"used_"+z:shown.count(z) for z in POSTURES})
        r["shifts"]=sum(x!=y for x,y in zip(shown,shown[1:]))
        r.update(response([dict(x,micro_count=x["micro"]) for x in ss],t))
        if m=="B1":
            # No posture changes are defined for an unconditioned hand tree.
            r["response_time_s"]=r["response_event"]=None
        units.append(r);clocks.setdefault((p,m),[]).extend(cpu)
    need(not expected and next(steps,None) is None and next(times,None) is None,"incomplete ledger")
    print("verified",folder,len(units),flush=True)
    return units,clocks,b1

def inspect_mid(folder,p,seed,start,n):
    rows=read(folder,"middle-"+p)
    need(len(rows)==n*4*5*2,"middle coverage")
    point={(int(r["scenario"]),r["opponent"],int(r["origin"]),r["z"]):r for r in rows}
    need(len(point)==len(rows) and all(r["train_seed"]==str(seed) for r in rows),"state ids")
    records_out=[];prefix={}
    for t in (40,80):
        states=[(s,o,t) for s in range(start,start+n) for o in OPP]
        for k in states:
            block=[point[k+(z,)] for z in POSTURES]
            need(len({(r["prefix"],r["eligible"]) for r in block})==1,"branch root mismatch")
            if block[0]["eligible"]=="1":prefix[(p,)+k]=block[0]["prefix"]
        ok=[k for k in states if point[k+("Push",)]["eligible"]=="1"]
        complete=[k for k in ok if all(point[k+(z,)]["ended"]=="0" for z in POSTURES)]
        for z,ref,metric,cut in TESTS:
            def mean(keys):
                return float(np.mean([float(point[k+(z,)][metric])-float(point[k+(ref,)][metric]) for k in keys])) if keys else None
            diff=mean(ok)
            records_out.append(dict(profile=p,seed=seed,origin=t,z=z,metric=metric,reference=ref,states=len(states),eligible=len(ok),
                censored=len(states)-len(ok),all_complete=len(complete),effect=diff,complete_effect=mean(complete),threshold=cut,
                passed=len(ok)>=.8*len(states) and diff is not None and diff>=cut))
    return records_out,prefix

def resource_stats(units):
    def avg(k,arr):return float(np.mean([r[k] for r in arr])) if arr else None
    by_scene=grouped(units,["scene"])
    mean,lo,hi=bootstrap([np.mean([r["result"]==1 for r in v]) for v in by_scene.values()])
    sw=[r for r in units if r["switches"]]
    return dict(n=len(units),scenes=len(by_scene),wins=sum(r["result"]==1 for r in units),draws=sum(r["result"]==0 for r in units),rate=mean,lo=lo,hi=hi,
        advantage=avg("advantage",units),ticks=avg("ticks",units),sheltered=avg("protected_fraction",units),
        blue_hits=avg("protected_blue",units),red_hits=avg("protected_red",units),blue_saved=avg("saved_blue",units),
        red_saved=avg("saved_red",units),switched=len(sw),recovered=sum(r["recovery_event"] for r in sw),
        changed=sum(r["response_event"] or 0 for r in sw) if units[0]["method"]!="B1" else None,
        shifts=avg("shifts",units),**{z:sum(r["used_"+z] for r in units) for z in POSTURES})

def criteria(group,mid):
    def rate(rs):return sum(r["result"]==1 for r in rs)/len(rs)
    overall=rate(group); by_opp=grouped(group,["opponent"]);by_seed=grouped(group,["seed"])
    p=group[0]["profile"]
    opponents={k:rate(by_opp[k,]) for k in OPP};seeds={f"seed{s}":rate(by_seed[s,]) for s in SEEDS}
    trials=[r for r in mid if r["profile"]==p]
    need(len(trials)==30,"middle grid")
    switches=lambda opp:float(np.mean([r["switches"]>0 for r in by_opp[opp,]]))
    checks=dict(overall=.55<=overall<=.85,styles=all(.35<=x<=.95 for x in opponents.values()),
                actors=all(.40<=x<=.92 for x in seeds.values()),exposure=sum(r["protected_blue"] for r in group)>0,
                switch=switches("Balanced")>=.80 and switches("Counter")>=.25,alignment=all(x["passed"] for x in trials))
    cap,damage=LEVELS[p]
    return dict(profile=p,capacity=cap,damage_pct=damage,changed_factors=int(cap!=16)+int(damage!=55),
        rate=overall,**opponents,**seeds,balanced_switch=switches("Balanced"),counter_switch=switches("Counter"),
        passes=sum(x["passed"] for x in trials),min_cover=min(x["effect"] for x in trials if x["z"]=="Hold"),
        eligible=all(checks.values()),failures="|".join(k for k,x in checks.items() if not x))

def verify_batch(args):
    base,dst,seed,argspec,save=args
    run=base/"run"/f"seed{seed}"
    rep=base/"repeat"/f"seed{seed}"
    paths=["cells","timeline"]+["middle-"+p for p in argspec["profiles"] if argspec["middle"]]
    target=dst/f"seed{seed}";target.mkdir(parents=True)
    if save:checks=compare(run,rep,paths)
    else:
        checks=load(rep/"identical.json")
        require_equal(checks,{p:normhash(run/(p+".csv")) for p in paths},"replay evidence")
    player_meta(rep,"bench",seed,argspec["start"],argspec["n"])
    require_equal(load(rep/"runtime.json")["assembly"],load(run/"runtime.json")["assembly"],"assembly")
    units,clocks,b1=bench_batch(run,seed,argspec)
    mid=[];heads={}
    for p in argspec["profiles"]:
        if argspec["middle"]:
            probes,prefix=inspect_mid(run,p,seed,argspec["start"],argspec["n"])
            heads.update(prefix);mid.extend(probes)
    timing=[dict(profile=p,method=m,seed=0 if m=="B1" else seed,n=len(v),
                 p50=float(np.median(v)),p99=float(np.quantile(v,.99)),max_ms=max(v),at_least_half=sum(x>=.5 for x in v))
                 for (p,m),v in clocks.items()]
    table(target/"units.csv",units);write(target/"identical.json",checks)
    return units,timing,b1,mid,heads

def archive_bench(src,out,derived):
    archive(src,out)
    archive(derived,out/"derived")
    for s in SEEDS:
        archive(src/"run"/f"seed{s}",out/"run"/f"seed{s}")
        rpt=out/"repeat"/f"seed{s}";rpt.mkdir(parents=True)
        for f in ["runtime.json","complete.txt"]:shutil.copyfile(src/"repeat"/rpt.name/f,rpt/f)
        shutil.copyfile(derived/rpt.name/"identical.json",rpt/"identical.json")
        archive(derived/rpt.name,out/"derived"/rpt.name)

def matched_maps(units):
    rows=[]
    for m in ["B1","B2","B3"]:
        lookup={(u["profile"],u["scene"],u["opponent"],u["seed"]):u for u in units if u["method"]==m}
        for p in sorted({k[0] for k in lookup}):
            matched=[(x,lookup[("base",)+k[1:]]) for k,x in lookup.items() if k[0]==p]
            r=contrast(matched,dict(advantage=lambda u:u["advantage"],blue_hits=lambda u:u["protected_blue"],
                                   red_hits=lambda u:u["protected_red"],net_saved=lambda u:u["saved_blue"]-u["saved_red"]))
            rows.append(dict(profile=p,method=m,**r))
    return rows

def evaluate_cohort(root,dest,name,save,selected=None,fresh=False):
    src=root/name;cfg=load(src/"cohort.json")
    screen=name=="screen"
    profiles=list(LEVELS) if screen else ["base",selected]
    require_equal(cfg,dict(start=1006000 if screen else 2006000,n=64,profiles=profiles,fixed=True,middle=True),"locked grid")
    dest.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(max_workers=3) as pool:
        runs=list(pool.map(verify_batch,[(src,dest,s,cfg,save or fresh) for s in SEEDS]))
    units=[r for a in runs for r in a[0]];mid=[r for a in runs for r in a[3]];timing=[r for a in runs for r in a[1]]
    need(len(units)==len(profiles)*64*4*19 and len(mid)==len(profiles)*30,"study sizes")
    for a in runs:
        for k,h in a[4].items():require_equal(runs[0][2][k],h,"branch vs actual B1 prefix")
    table(dest/"cpu.csv",timing);table(dest/"middle.csv",mid)
    main=bins(units,["profile","method"],resource_stats)
    table(dest/"methods.csv",main)
    for fields in (["profile","method","opponent"],["profile","method","seed"]):
        table(dest/("_".join(fields)+".csv"),bins(units,fields,resource_stats))
    table(dest/"versus_original.csv",matched_maps(units))
    b3=[x for x in units if x["method"]=="B3"]
    choices=[criteria(block,mid) for key,block in grouped(b3,["profile"]).items()]
    candidates=sorted([r for r in choices if r["eligible"] and r["profile"]!="base"],key=lambda c:(c["changed_factors"],-c["capacity"],c["damage_pct"],c["profile"]))
    winner=candidates[0]["profile"] if candidates else None
    table(dest/"eligibility.csv",choices)
    write(dest/"selection.json",dict(stage=name,selected=winner,eligible_order=[c["profile"] for c in candidates],
         grid=choices,n=len(units),possible_branches=len(profiles)*7680))
    for r in choices:print(*(r[k] for k in ("profile","rate","min_cover","passes","eligible","failures")))
    print("locked selection",winner)
    if save:archive_bench(src,E/"C"/name,dest)
    elif not fresh:
        for f in dest.rglob("*"):
            if f.is_file():require_equal(normhash(f),normhash(src/"derived"/f.relative_to(dest)),f.name)
    return winner

def reconstruct(dst):
    verify_compatibility(E/"C/compat")
    sel=evaluate_cohort(E/"C",dst/"screen","screen",False)
    if sel:
        confirm=evaluate_cohort(E/"C",dst/"confirmation","confirmation",False,sel)
        require_equal(sel,confirm,"confirmation")

if __name__=="__main__":
    src=Path(sys.argv[1])
    if len(sys.argv)==2:reconstruct(src)
    elif sys.argv[2]=="--fresh":
        name=sys.argv[3]
        need(name in ("screen","confirmation"),"cohort name")
        if name=="screen":
            verify_compatibility(src/"compat")
            sel=None
        else:sel=load(src/"screen/derived/selection.json")["selected"]
        evaluate_cohort(src,src/name/"derived",name,False,sel,True)
    else:
        name=sys.argv[2]
        if name=="screen":
            verify_compatibility(src/"compat")
            for s in SEEDS:archive(src/"compat"/f"seed{s}",E/f"C/compat/seed{s}")
            sel=None
        else:sel=load(E/"C/screen/derived/selection.json")["selected"]
        evaluate_cohort(src,src/name/"derived",name,True,sel)
