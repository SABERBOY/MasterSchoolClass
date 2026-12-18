"""Locked integration blocks. Rerunning a completed block is never automatic."""
from online import *
from c_collect import harvest

ARM_ORDER=("Watch","B4","A1","A2","A3")
COHORTS={"base":(1003000,2),"p4":(1003000,2),"p16d90":(1007000,8)}
def schedule():
    blocks=[]
    def add(profile,seed,scene):
        index=len(blocks);k=index%5
        blocks.append(dict(name=f"{index+1:02d}-{profile}-{seed}-{scene}",seed=seed,profile=profile,start=scene,n=2,arms=list(ARM_ORDER[k:]+ARM_ORDER[:k])))
    for j,s in enumerate(SEEDS):
        for p in (["base","p4"] if j%2==0 else ["p4","base"]):add(p,s,1003000)
    for j in range(4):
        k=(j+1)%3
        for s in SEEDS[k:]+SEEDS[:k]:add("p16d90",s,1007000+2*j)
    return blocks

def run(root):
    need(load(E/"C/confirmation/derived/selection.json")["selected"]=="p16d90","locked profile")
    need(load(E/"Loop/derived/summary.json")["passed"],"closed-loop qualification")
    require_equal(sha(BRIDGE),load(E/"B9/val/plan.json")["bridge"],"locked bridge")
    batches=schedule()
    if not root.exists():
        root.mkdir(parents=True)
        write(root/"schedule.json",batches)
    require_equal(load(root/"schedule.json"),batches,"schedule mismatch")
    for profile,(start,n) in COHORTS.items():
        p=root/"native"/profile
        if all((p/"repeat"/f"seed{s}/runtime.json").is_file() for s in SEEDS):continue
        harvest(p,start,n,[profile],False,False)
    for spec in batches:
        block=root/spec["name"]
        for kind in ("v9e","script"):
            out=block/kind
            if (out/"done.json").exists():
                need((out/"replay/identical.json").is_file(),"incomplete batch receipt")
                continue
            print(datetime.now().isoformat(timespec="seconds"),"BEGIN",spec["name"],kind,flush=True)
            collect_batch(out,kind,spec["start"],spec["n"],spec["seed"],[spec["profile"]],
                 spec["arms"] if kind=="v9e" else ["Watch"])
            print(datetime.now().isoformat(timespec="seconds"),"REPLAY OK",spec["name"],kind,flush=True)

if __name__=="__main__":run(Path(sys.argv[1]))
