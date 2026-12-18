"""Post-read member-level reclassification of Contact. No new games, outcomes or additional queries."""
from common import *
from contact import sources,seq
from functools import lru_cache
import argparse

STAGES=("AX","Loop","D","F","H")
MASKS=np.array([1,2,4,8,16],dtype=int)
def bits(s):return sum((1<<i) for i,v in enumerate(s) if v=="1")
def names(value):return "".join("1" if value&(1<<j) else "0" for j in range(5))

def classify(before,after,previous_emergency,initial_step):
    if not after:return "absent"
    if after&~before:return "entry"
    # If nobody with control was in cover at activation, a pawn staying
    # inside at the first contact can only have changed controller.
    need(not initial_step and not after&~previous_emergency,"unexpected transfer into cover")
    return "handoff"

def measurements(path,method,contact):
    # Independent copy of the position check: no proximity flags or view of the model.
    # Only the charge at the start of the step and the pre-step roster are relevant.
    coords=[];charges=[];traces=[]
    for r in records(path,"states"):
        need(int(r["sid"])==len(coords)+1,"state numbering")
        coords.append(r["pawns"]);charges.append(r["pads"]);traces.append(r["trace"])
    xyhp=np.fromstring(" ".join(coords),sep=" ",dtype=np.float32).reshape(-1,10,3)[:,:5,:].copy()
    pads=np.fromstring(" ".join(charges),sep=" ",dtype=np.int16).reshape(-1,6)
    del coords,charges
    radius=np.float32(1.85)
    @lru_cache(maxsize=65536)
    def inside(i,j):
        masks=[]
        points=PADS[pads[i]>0]
        for loc in (i,j):
            offset=xyhp[loc,:,:2,None]-points.T[None,:,:]
            squared=offset[:,0]**2+offset[:,1]**2
            masks.append(int(MASKS[np.any(squared<=radius*radius,axis=1)].sum()))
        return int(MASKS[xyhp[i,:,2]>0].sum()),*masks
    out=[]
    for ep,steps in seq(path,"steps"):
        label=ep.split("_")[4] if method=="script" else method
        for r in contact.pop((label,ep),[]):
            first=int(r["tick"])//5;ticket=r["ticket"]
            selected=steps[first:first+int(r["observed_steps"])]
            touched=0;ever=0
            detail=dict(first_outcome="absent",first_tick=None,delay_s=None,pre_digest=None,previous_emergency=None,
                  emergency=None,first_members=None,inside_before=None,inside_after=None,actions=None)
            for t,step in enumerate(selected,first):
                i=int(step["pre"])-1;j=int(step["post"])-1
                need(int(step["tick"])==t*5 and step["owner"]==ticket and step["tag"]=="Hold","controller window")
                em=bits(step["emergency"])
                live,pre,post=inside(i,j)
                roster=live&~em
                need(roster.bit_count()==int(step["micro"]),"roster")
                before=pre&roster;after=post&roster
                if t==first:need(not before and pads[i].max()>0,"initially outside")
                if not after:continue
                ever|=int(bool(after&~before))
                if not touched:
                    prev=steps[t-1]["emergency"] if t else "00000"
                    code=classify(before,after,bits(prev),t==first)
                    detail=dict(first_outcome=code,first_tick=t*5,delay_s=(t+1-first)/2,pre_digest=traces[i],
                          previous_emergency=prev,emergency=step["emergency"],first_members=names(roster),
                          inside_before=names(before),inside_after=names(after),actions=step["actions"])
                touched+=1
            need(touched==int(r["hits"]) and bool(touched)==bool(int(r["hit"])),"contact time count")
            if touched:need(detail["delay_s"]==float(r["first_contact_s"]),"first time")
            keep="stage profile method arm lag scene opponent seed episode ticket tick stop route can_retarget".split()
            out.append(dict(**{k:r[k] for k in keep},**detail,entry_any=ever))
    inside.cache_clear()
    return out

def summarize(rows):
    n=len(rows)
    c=Counter(r["first_outcome"] for r in rows)
    miss=[r for r in rows if r["first_outcome"]=="absent"]
    full=sum(r["stop"]=="window" for r in miss)
    return dict(outside=n,hit_outside=n-len(miss),entry=c["entry"],handoff=c["handoff"],
        truncated=len(miss)-full,full_no_hit=full,entry_any=sum(r["entry_any"] for r in rows),
        handoff_without_move=sum(all(a=="0" or b!="1" for a,b in zip(r["actions"],r["inside_after"]))
                for r in rows if r["first_outcome"]=="handoff"))

def run(root,stages,save=False):
    root.mkdir(parents=True,exist_ok=False)
    for stage in stages:
        src=E/"Contact"/stage
        source=grouped([x for x in records(src,"tickets") if x["valid"]=="1" and x["at_start"]=="0"],["method","episode"])
        entries=[r for path,method in sources(stage) for r in measurements(path,method,source)]
        need(not source,"missed source")
        out=root/stage
        table(out/"cases.csv",entries)
        for name,extra in [("main",[]),("lag",["lag"])]:
            keys=["stage","profile","method","arm"]+extra
            lookup=grouped(entries,keys)
            tables=[]
            for ref in records(src,name):
                key=tuple(ref[k] for k in keys)
                sig=summarize(lookup.pop(key,[]))
                for k in ("outside","hit_outside"):require_equal(sig[k],int(ref[k]),"entry denominator")
                need(sig["outside"]==sum(sig[k] for k in ("entry","handoff","truncated","full_no_hit")),"partition")
                tables.append(dict(zip(keys,key),**sig))
            need(not lookup,"unknown reference")
            table(out/(name+".csv"),tables)
        if save:archive(out,E/"Entry"/stage)
        else:
            for f in out.iterdir():require_equal(normhash(f),normhash(E/"Entry"/stage/f.name),f.name)
        print("Entry",stage,"outside",len(entries),"verified",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--stage",nargs="+",choices=STAGES,default=STAGES)
    p.add_argument("--archive",action="store_true")
    a=p.parse_args()
    run(a.out,a.stage,a.archive)
