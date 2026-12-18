"""Resource factorial. Only the protection data generating process varies."""
from common import *
import argparse
LEVELS={"base":(16,55),"p8":(8,55),"p4":(4,55),"p16d75":(16,75),"p8d75":(8,75),"p4d75":(4,75),
     "p16d90":(16,90),"p8d90":(8,90),"p4d90":(4,90)}
STYLES=("B2","B3","Surround","Flank","Hold","Retreat")
def verify_compatibility(root):
    key=lambda v:(int(v["capacity"]),v.get("scenario",v.get("scene")),v["opponent"])
    n=0
    for s in SEEDS:
        prev={key(x):x["digest"] for x in records(ROOT/f"results/precision/seed{s}","controls") if x["variant"]=="shared"}
        caps={(x["group"],*key(x)):x["digest"] for seed in (0,s) for x in records(ROOT/f"results/capacity/s{seed}","capacity") if x["group"]!="B3"}
        player_meta(root/f"seed{s}","bench",s,1002000,32)
        for x in records(root/f"seed{s}","cells"):
            ref=prev[key(x)] if x["method"]=="B3" else caps[(x["method"],*key(x))]
            require_equal(x["digest"],ref,x["episode"])
            n+=1
    need(n==32*4*2*7,"compatibility matrix")
    print("Original trajectories matched:",n,flush=True)

def compatibility(root):
    threads(lambda s:play(root/f"seed{s}","bench",1002000,32,s,profiles="base,p4",fixed="no",middle="no"))
    verify_compatibility(root)
def harvest(root,start,n,profiles,fixed=True,middle=True,*,binary=BIN):
    root.mkdir(parents=True,exist_ok=False)
    write(root/"cohort.json",dict(start=start,n=n,profiles=list(profiles),fixed=fixed,middle=middle))
    for batch in ["run","repeat"]:
        threads(lambda s:play(root/batch/f"seed{s}","bench",start,n,s,binary=binary,profiles=argform(profiles),
                              fixed="yes" if fixed else "no",middle="yes" if middle else "no"))

if __name__=="__main__":
    path=Path(sys.argv[1])
    need(load(E/"Loop/derived/summary.json")["passed"],"B4 check")
    if len(sys.argv)==2:
        compatibility(path/"compat")
        harvest(path/"screen",1006000,64,LEVELS)
    else:
        selected=load(Path(sys.argv[2]))["selected"]
        need(selected and selected!="base","empty candidate")
        harvest(path/"confirmation",2006000,64,["base",selected])
