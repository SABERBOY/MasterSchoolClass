"""A fully crossed development replication. New processes for model, scripts, and recorded replay."""
from online import *
from c_collect import harvest
START=1008000
N=32
MAPS=["base","p16d90"]
CONTROLS=["Rule","Push","Flank","Hold"]
# Each seed sees each of the four map/order combinations twice.
SEED_ORDER=((17,43,97),(43,17,97),(17,97,43),(43,97,17),
            (97,17,43),(43,97,17),(17,97,43),(97,43,17))

def crossed_schedule():
    blocks=[]
    for group in range(N//4):
        for s in SEED_ORDER[group]:
            idx=len(blocks);start=START+group*4;offset=idx%4
            blocks.append(dict(name=f"block{idx+1:02d}-s{s}-{start}",seed=s,start=start,n=4,
             profiles=MAPS if idx%4 in (0,3) else MAPS[::-1],controls=CONTROLS[offset:]+CONTROLS[:offset],
             order=(["v3","v9e"] if idx%2==0 else ["v9e","v3"])+["script"]))
    for s in SEEDS:
        subset=[b for b in blocks if b["seed"]==s]
        require_equal(Counter((b["profiles"][0],b["order"][0]) for b in subset),
                      Counter({k:2 for k in itertools.product(MAPS,("v3","v9e"))}),"order balance")
        need({b["start"] for b in subset}==set(range(START,START+N,4)),"all scenario runs")
    return blocks

def collect_cross(out):
    need(load(E/"C/confirmation/derived/selection.json")["selected"]==MAPS[1],"locked profile")
    need(load(E/"D/derived/summary.json")["all_games"]==3360,"D incomplete")
    require_equal(sha(BRIDGE),load(E/"B9/val/plan.json")["bridge"],"model bridge changed")
    blocks=crossed_schedule()
    if not out.exists():
        out.mkdir(parents=True)
        write(out/"schedule.json",blocks)
    require_equal(load(out/"schedule.json"),blocks,"schedule")
    controls=out/"native"
    if not all((controls/f"repeat/seed{s}/runtime.json").is_file() for s in SEEDS):
        harvest(controls,START,N,MAPS,True,False)
    for block in blocks:
        for kind in block["order"]:
            path=out/block["name"]/kind
            if (path/"done.json").exists():
                need((path/"replay/identical.json").is_file(),"unverified completion")
                continue
            print(datetime.now().isoformat(timespec="seconds"),"BEGIN",block["name"],kind,flush=True)
            collect_batch(path,kind,block["start"],block["n"],block["seed"],block["profiles"],controls=block["controls"])
            print(datetime.now().isoformat(timespec="seconds"),"REPLAY OK",block["name"],kind,flush=True)

if __name__=="__main__":collect_cross(Path(sys.argv[1]))
