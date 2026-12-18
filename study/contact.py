"""Measure actual shelter contact while a specific Hold ticket controls a live PPO member."""
from audit import *
from d_collect import schedule
from f_collect import crossed_schedule
from concurrent.futures import ProcessPoolExecutor
import argparse
from functools import lru_cache

def sources(stage):
    if stage=="AX":
        for s in SEEDS:yield E/f"AX/available/run/seed{s}","script"
    if stage=="Loop":
        for s in SEEDS:
            for v in ("v3","v9e","script"):yield E/f"Loop/{v}/seed{s}/original",v
    if stage=="D":
        for b in schedule():
            for v in ("v9e","script"):yield E/"D"/b["name"]/v/"original",v
    if stage=="F":
        for b in crossed_schedule():
            for v in b["order"]:yield E/"F"/b["name"]/v/"original",v
    if stage=="H":
        from h_stress import sparse_schedule
        for b in sparse_schedule():yield E/"H"/b["name"]/"original","v9e"

def inspect_source(job):
    stage,path,method=job
    state=Trace(path);steps=seq(path,"steps");calls=seq(path,"calls")
    rows=[]
    @lru_cache(maxsize=None)
    def active(i,location,em):
        ids=np.nonzero(((state.eligible[i]&~em)>>state.powers)&1)[0]
        if not len(ids) or state.pad[i]<0:return False
        rel=state.xy[location,ids,None,:]-PADS[None,state.pads[i]>0,:]
        radius=np.float32(1.85)
        return bool(((rel*rel).sum(-1)<=radius*radius).any())
    for g in records(path,"games"):
        ep=g["episode"];a,ss=next(steps);b,cc=next(calls)
        need(ep==a==b,"contact joins")
        for c in cc:
            if c["tag"]!="Hold" or int(c["activation"])<0:continue
            step=int(c["activation"])//5;ticket=c["id"];s=ss[step]
            need(s["owner"]==ticket and int(s["micro"])>0 and s["tag"]=="Hold" and s["source"]=="proposal","dispatch")
            i=int(s["pre"]);origin=int(ss[int(c["snap"])//5]["pre"])
            emerg=EMASK[s["emergency"]];original=state.pad[origin]
            valid=state.pad[i]>=0
            at_start=active(i,i,emerg)
            route=state.touch(i,emerg)
            need(not at_start or route,"occupant with no path")
            old_lost=original>=0 and state.pads[i,original]==0
            moments=[];microsteps=0;k=0
            for r in ss[step:step+5]:
                if r["owner"]!=ticket:break
                need(r["tag"]=="Hold","control changed")
                k+=1
                if not int(r["micro"]):continue
                microsteps+=1
                if active(int(r["pre"]),int(r["post"]),EMASK[r["emergency"]]):moments.append(k)
            need(1<=microsteps<=k<=5,"observation")
            stop="window" if k==5 else "terminal" if step+k==len(ss) else "withdrawn" if int(c["withdrawn"])==int(ss[step+k]["tick"]) else "reassigned"
            if moments:need(valid,"revived zone")
            rows.append(dict(stage=stage,profile=g["profile"],method=(g["selector"] if method=="script" else method),
                       arm=g["arm"],lag=int(g["lag"]),scene=int(g["scene"]),opponent=g["opponent"],seed=int(g["seed"]),
                       episode=ep,ticket=int(ticket),tick=step*5,valid=int(valid),at_issue=int(original>=0),original_lost=int(old_lost),
                       can_retarget=int(old_lost and valid),eligible_members=int(s["micro"]),at_start=int(at_start),
                       route=int(route),observed_steps=k,eligible_steps=microsteps,stop=stop,first_step=int(1 in moments),
                       first_contact_s=moments[0]*.5 if moments else None,hit=int(bool(moments)),hits=len(moments),
                       truncated_no_hit=int(not moments and k<5),full_no_hit=int(not moments and k==5)))
    active.cache_clear()
    return rows

def summary(items):
    n=len(items);s=lambda key:sum(r[key] for r in items)
    valid=[r for r in items if r["valid"]]
    outside=[r for r in valid if not r["at_start"]]
    inside=[r for r in valid if r["at_start"]]
    retarget=[r for r in items if r["can_retarget"]]
    short=[r for r in valid if r["route"]]
    need(n==s("hit")+s("truncated_no_hit")+s("full_no_hit"),"missing contact outcome")
    return dict(n=n,valid_n=len(valid),already=s("at_start"),first_step=s("first_step"),short_routes=len(short),
       hit=s("hit"),hit_valid=proportion(s("hit"),len(valid)),truncated_no_hit=s("truncated_no_hit"),full_no_hit=s("full_no_hit"),
       cut_terminal=sum(r["stop"]=="terminal" and not r["hit"] for r in items),
       cut_withdrawn=sum(r["stop"]=="withdrawn" and not r["hit"] for r in items),
       cut_reassigned=sum(r["stop"]=="reassigned" and not r["hit"] for r in items),
       outside=len(outside),hit_outside=sum(r["hit"] for r in outside),hit_inside=sum(r["hit"] for r in inside),
       full_no_hit_valid=sum(r["full_no_hit"] for r in valid),truncated_no_hit_valid=sum(r["truncated_no_hit"] for r in valid),
       hit_with_route=sum(r["hit"] for r in short),hit_without_route=s("hit")-sum(r["hit"] for r in short),
       old_lost=s("original_lost"),retarget=len(retarget),hit_retarget=sum(r["hit"] for r in retarget))

def inspect(stage):
    jobs=[(stage,f,m) for f,m in sources(stage)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=[r for chunk in pool.map(inspect_source,jobs) for r in chunk]
    expected={}
    if stage=="AX":
        for r in records(E/"AX/derived/available","profile_arm"):expected[r["profile"],"Available",r["arm"]]=r
    else:
        for r in records(E/stage/"derived","profile_method_arm"):expected[r["profile"],r["method"],r["arm"]]=r
    groups=grouped(rows,["profile","method","arm"])
    for k,r in expected.items():
        cells=groups[k]
        require_equal(len(cells),int(r["hold"]),"first activations")
        require_equal(sum(s["valid"] and not s["route"] for s in cells),int(r["near_absent"]),"independent static coverage")
        require_equal(sum(1-s["valid"] for s in cells),int(r["E2"]),"minimal preconditions")
    need(set(groups)==set(expected),"unknown hold")
    return rows

def run(root,names,save=False,test=False):
    root.mkdir(parents=True,exist_ok=False)
    for name in names:
        data=inspect(name)
        print("contact",name,len(data),"tickets",flush=True)
        folder=root/name
        table(folder/"tickets.csv",data)
        by=["stage","profile","method","arm"]
        for f,fields in [("main",by),("lag",by+["lag"]),("start",by+["at_start","valid","route"])]:
            table(folder/(f+".csv"),bins(data,fields,summary))
        if save:archive(folder,E/"Contact"/name)
        elif not test:
            for f in folder.iterdir():require_equal(normhash(f),normhash(E/"Contact"/name/f.name),f.name)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    p.add_argument("--stage",nargs="+",choices=("AX","Loop","D","F","H"),default=["AX","Loop","D","F","H"])
    p.add_argument("--archive",action="store_true")
    p.add_argument("--test",action="store_true")
    a=p.parse_args();run(a.out,a.stage,a.archive,a.test)
