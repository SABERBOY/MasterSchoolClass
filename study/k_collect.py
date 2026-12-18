"""K validation. Disjoint fixed schedule, separate player, no result-based resampling."""
from online import *
from f_collect import SEED_ORDER,CONTROLS
from c_collect import harvest
import argparse

FACTOR_BIN=ROOT/"build/factors/Factors.exe"
K_START,K_N=2070000,32
MAIN,NEW,STRESS="base","p16d90","thin"
NATIVE_MAPS=[MAIN,NEW]
FACTOR_MAPS=[NEW,STRESS]
FACTORS=["Watch","NoDrift","NoCooldown","Core","A3"]
PREFLIGHT={"F":"F/block01-s17-1008000/v9e","H":"H/01-s17-1009100"}
CHECK_COLS=["cells","timeline","middle-base","middle-p16d90"]
def circle(a,j):
    i=j%len(a)
    return a[i:]+a[:i]
def jobs_k():
    tasks=[]
    for group in range(K_N//4):
        for weight in SEED_ORDER[group]:
            j=len(tasks)//5
            scene=K_START+group*4
            two=NATIVE_MAPS if j%4 in (0,3) else NATIVE_MAPS[::-1]
            order=circle([MAIN,NEW,STRESS],j//3+j%3)
            queue=(["direct"]+order if j%2==0 else order+["direct"])+["script"]
            for k in queue:
                script=k=="script";both=script or k=="direct"
                tasks.append(dict(block=f"set{j+1:02d}-s{weight}-{scene}",job=k,start=scene,n=4,seed=weight,
                        kind="script" if script else "v3" if k=="direct" else "v9e",
                        profiles=two if both else [k],lags=list(LAGS),
                        arms=circle(FACTORS,j+int(k==STRESS)) if k in FACTOR_MAPS else ["Watch"],
                        selectors=circle(CONTROLS,j) if script else ["Model"]))
    need(len(tasks)==120 and len({(x["job"],x["seed"],x["start"]) for x in tasks})==120,"K blocks")
    for s in SEEDS:
        starts=[x for x in tasks[::5] if x["seed"]==s]
        require_equal(Counter((x["kind"]=="v3",group_id%4 in (0,3)) for group_id,x in enumerate(tasks[::5]) if x["seed"]==s),
                      Counter({k:2 for k in itertools.product((False,True),repeat=2)}),"K order")
        require_equal({b["start"] for b in starts},set(range(K_START,K_START+K_N,4)),"K cells")
    require_equal(dict(sum((Counter({t["kind"]:size_k(t)}) for t in tasks),Counter())),dict(v3=2304,v9e=12672,script=9216),"K allocation")
    return tasks

def location(t):return Path(t["block"])/t["job"]
def size_k(t):
    return 4*t["n"]*math.prod(len(t[c]) for c in ("profiles","lags","arms","selectors"))

def preflight(out):
    """Check the binary on dev only. Don't read any K results."""
    out.mkdir(parents=True,exist_ok=False)
    same=[];assemblies=set()
    for k,v in PREFLIGHT.items():
        prior=E/v
        dst=out/k/"replay"
        replay_batch(prior,dst,binary=FACTOR_BIN)
        eq=load(dst/"identical.json")
        require_equal(eq,load(prior/"replay/identical.json"),"dev compatibility")
        assemblies.add(load(dst/"runtime.json")["assembly"])
        same.append(dict(reference=v,games=sum(1 for _ in records(dst,"games")),verified=eq))
    labels=["Push","Hold","Cycle"]
    params=dict(profiles=FACTOR_MAPS,selectors=labels,arms=FACTORS,lags=list(LAGS))
    for name in ("first","second"):
        folder=out/"switches"/name
        m=play(folder,"run",1009100,2,17,**settings(params),wire="shared",binary=FACTOR_BIN)
        assemblies.add(m["assembly"])
    folder=out/"switches/first"
    eq=compare(folder,out/"switches/second",FILES)
    samples=script_stats(folder)
    need(len(assemblies)==1,"same player")
    result=dict(assembly=assemblies.pop(),references=same,checks=samples,script_receipt=eq)
    write(out/"preflight.json",result)
    print("K PREFLIGHT PASS",result["assembly"],samples,flush=True)

def script_stats(folder):
    g,*_=verify(folder,17,1009100,2,profiles=FACTOR_MAPS,selectors=["Push","Hold","Cycle"],arms=FACTORS,shared=True)
    calls=grouped(records(folder,"calls"),["episode"])
    samples=[]
    for label in FACTORS:
        games=[z for z in g if z["arm"]==label]
        counts=Counter(c["admission"] for a in games for c in calls[a["episode"],])
        rec=dict(arm=label,games=len(games),drift=counts["drift"],cooldown=counts["cooldown"],
                 bad_first=sum(a["E2"] for a in games),bad_follow=sum(a["continued_bad"] for a in games),
                 withdrawn=sum(a["withdrawn"] for a in games))
        need((rec["drift"]>0)==(label in ("Watch","NoCooldown")),"drift contrast")
        need((rec["cooldown"]>0)==(label in ("Watch","NoDrift")),"cooldown contrast")
        if label!="A3":need(not rec["bad_first"] and not rec["bad_follow"],"release check")
        samples.append(rec)
    return samples

def keep_checks(src,dst):
    receipt=load(src/"preflight.json")
    require_equal(script_stats(src/"switches/first"),receipt["checks"],"script counts")
    require_equal(compare(src/"switches/first",src/"switches/second",FILES),receipt["script_receipt"],"K switches")
    archive(src,dst)
    archive(src/"switches/first",dst/"switches/first")
    for name in ("F/replay","H/replay","switches/second"):
        (dst/name).mkdir(parents=True)
        for f in ("complete.txt","runtime.json"):shutil.copyfile(src/name/f,dst/name/f)
        if name.endswith("/replay"):shutil.copyfile(src/name/"identical.json",dst/name/"identical.json")

def run_cell(out,t):
    live=t["kind"]!="script"
    need(t in jobs_k(),"non-plan validation job")
    out.mkdir(parents=True,exist_ok=False)
    plan=stamps(out,t["kind"],t["start"],t["n"],t["seed"],t["profiles"],t["arms"],t["lags"],t["selectors"])
    plan.update(stage="K",job=t["job"],block=t["block"])
    write(out/"plan.json",plan)
    with (bridge(out,prompt=t["kind"],binary=BRIDGE,port=18472) if live else nullcontext()) as call:
        if live:
            for i in range(2):
                reply=call(query(i),timeout=65)
                need(reply["backend"]=="vllm" and reply["tag"] in POSTURES,"K prewarm")
        play(out/"original","run",t["start"],t["n"],t["seed"],binary=FACTOR_BIN,
             **settings(plan),wire="shared",timing="yes",**({"port":18472} if live else {}))
    replay_batch(out,out/"replay",binary=FACTOR_BIN)
    write(out/"done.json",dict(utc_end=datetime.utcnow().isoformat()+"Z",gpu=gpu()))

def collect_k(out,preflight_path,only_native):
    design=jobs_k()
    need(load(E/"J/derived/summary.json")["assembly"] and load(E/"C/confirmation/derived/selection.json")["selected"]==NEW,"prerequisites")
    receipt=load(preflight_path/"preflight.json")
    require_equal(receipt["assembly"],sha(FACTOR_BIN.parent/"Factors_Data/Managed/Assembly-CSharp.dll"),"player fingerprint")
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"schedule.json",design)
        write(out/"preflight.json",receipt)
    require_equal(load(out/"schedule.json"),design,"K schedule changed")
    require_equal(load(out/"preflight.json"),receipt,"K binary changed")
    native=out/"native"
    if not all((native/f"repeat/seed{s}/runtime.json").is_file() for s in SEEDS):
        harvest(native,K_START,K_N,NATIVE_MAPS,True,True,binary=FACTOR_BIN)
    for s in SEEDS:
        root=native/f"run/seed{s}"
        require_equal(player_meta(root,"bench",s,K_START,K_N)["assembly"],receipt["assembly"],"K native")
        compare(root,native/f"repeat/seed{s}",CHECK_COLS)
    print("K NATIVE PASS",len(NATIVE_MAPS)*K_N*4*19,flush=True)
    if only_native:return
    check_bridge(sha(BRIDGE))
    for index,t in enumerate(design,1):
        folder=out/location(t)
        if (folder/"done.json").is_file():
            need((folder/"replay/identical.json").is_file(),"missing receipt")
            continue
        print(datetime.now().isoformat(timespec="seconds"),"BEGIN",index,location(t),size_k(t),flush=True)
        run_cell(folder,t)
        print(datetime.now().isoformat(timespec="seconds"),"REPLAY OK",index,location(t),size_k(t),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--preflight",type=Path)
    p.add_argument("--archive-checks",action="store_true")
    p.add_argument("--native",action="store_true")
    p.add_argument("--plan",action="store_true")
    a=p.parse_args();dst=a.out.resolve()
    if a.plan:print("K",len(jobs_k()),"batches",sum(map(size_k,jobs_k())),"scheduled games plus",K_N*4*19*2,"native")
    elif a.archive_checks:keep_checks(dst,E/"Kdev")
    elif a.preflight:collect_k(dst,a.preflight,a.native)
    else:preflight(dst)
