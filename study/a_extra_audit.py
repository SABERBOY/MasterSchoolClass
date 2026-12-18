"""Additional tests separated from the original A sample."""
from a_extra import *
from collections import Counter

def verify_block(args):
    src,out,kind,seed,save,fresh=args
    run=src/kind/"run"/f"seed{seed}"
    rpt=src/kind/"repeat"/f"seed{seed}"
    d=out/kind/f"seed{seed}";d.mkdir(parents=True,exist_ok=False)
    cfg=CONFIG[kind]
    units,_,_,counts=verify(run,seed,n=64,**cfg)
    for sub in (run,rpt):player_meta(sub,"run",seed,cfg["start"],64)
    if save or fresh:
        hashes=compare(run,rpt,FILES)
    else:
        require_equal(load(rpt/"identical.json"),{f:normhash(run/(f+".csv")) for f in FILES},"replication")
    if save:
        archive(run,E/f"AX/{kind}/run/seed{seed}")
        dep=E/f"AX/{kind}/repeat/seed{seed}";dep.mkdir(parents=True,exist_ok=False)
        write(dep/"identical.json",hashes)
        for f in ["runtime.json","complete.txt"]:shutil.copyfile(rpt/f,dep/f)
    table(d/"units.csv",units);write(d/"reason_counts.json",counts)
    if kind=="available":return units,[]
    e=Trace(run)
    cs=seq(run,"calls");ss=seq(run,"steps")
    visits=[]
    for g in units:
        ep,calls=next(cs);e2,steps=next(ss)
        need(ep==e2==g["episode"],"first join")
        c=calls[0]
        d0,d1=steps[:2]
        d2=next(st for st in steps if int(st["micro"])>0)
        need(c["snap"]=="0" and c["receive"]=="5" and d0["micro"]==d1["micro"]=="0","expected waiting")
        pre,s,t=map(lambda row:int(row["pre"]),[d0,d1,d2])
        need(d0["tag"]==("Retreat" if kind=="handoff" else "Hold"),"startup")
        loss="early" if not e.pads[s,1] else "during" if not e.pads[t,1] else "intact"
        visits.append(dict(**{k:g[k] for k in GEOM},loss=loss,arrival=5,first=int(d2["tick"]),pad_t1=e.pads[s,1],pad_t2=e.pads[t,1],
            alternate_t2=e.pads[t,4],admission=c["admission"],resolution=c["resolution"],activation=int(c["activation"]),
            execution_failure=int(int(c["activation"])>=0 and not e.pads[t].any()),drift=e.drift(pre,t),prefix=e.trace[t]))
    table(d/"first.csv",visits)
    return units,visits

def summary_first(rows):
    return dict(n=len(rows),accepted=sum(r["admission"]=="accepted" for r in rows),cooldown=sum(r["admission"]=="cooldown" for r in rows),
           cover=sum(r["admission"]=="cover" for r in rows),exec=sum(r["activation"]>=0 for r in rows),
           stale=sum(r["execution_failure"] for r in rows),blocked=sum(r["resolution"]=="blocked_cover" for r in rows),
           drift=sum(r["resolution"]=="blocked_drift" for r in rows))

def all_tests(source,dest,save=False,fresh=False):
    dest.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(max_workers=3) as p:
        for kind,cfg in CONFIG.items():
            chunks=list(p.map(verify_block,[(source,dest,kind,s,save,fresh) for s in SEEDS]))
            games=[r for gs,_ in chunks for r in gs]
            first=[r for _,events in chunks for r in events]
            d=dest/kind
            main=bins(games,["profile","arm"],totals)
            table(d/"profile_arm.csv",main)
            table(d/"seed_profile_arm.csv",bins(games,["seed","profile","arm"],totals))
            if first:
                for k,group in grouped(first,["scene","profile"]).items():
                    need(len(group)==21 and all(len(set(x[f] for x in group))==1 for f in ["prefix","loss","first"]),"different histories")
                for k,group in grouped(first,["scene"]).items():
                    need(len(set(x["loss"] for x in group))==1,"backup interference")
                # The first dispatch opportunity precedes PPO divergence. One history per scene, not three.
                unique=[r for r in first if r["seed"]==17]
                result=bins(unique,["profile","arm","loss"],summary_first)
                table(d/"by_first.csv",result)
                if kind=="handoff":
                    need(all(x["admission"]=="cooldown" for x in unique if x["arm"] not in ("A1","A3")),"startup issue")
                else:
                    for arm in ("Full","Watch","Receipt"):
                        for profile in cfg["profiles"]:
                            rows=[x for x in unique if x["arm"]==arm and x["profile"]==profile and x["loss"]=="during"]
                            need(rows and all(x["admission"]=="accepted" for x in rows),"no handover")
                            for x in rows:
                                need(x["resolution"]==("blocked_cover" if profile=="sameLast" and arm!="Receipt" else "executed"),"wrong disposition")
                print(kind,Counter(r["loss"] for r in unique if r["arm"]=="Full" and r["profile"]==cfg["profiles"][0]))
                for r in result:
                    if r["arm"] in ("Full","Receipt") and r["loss"]=="during":print(r)
            else:
                need(all(x["issued_bad"]==0 for x in main),"issued invalid")
                diffs=[]
                for profile in cfg["profiles"]:
                    pairs=[]
                    for _,group in grouped([g for g in games if g["profile"]==profile],["seed","scene","opponent","lag"]).items():
                        cells={r["arm"]:r for r in group}
                        pairs.append((cells["Watch"],cells["Full"]))
                    diffs.append(dict(profile=profile,**contrast(pairs,dict(fallback=lambda r:r["fallback"]/r["decisions"],
                        coverage=lambda r:r["proposal_steps"]/r["eligible"],continued=lambda r:r["continued_bad"]))))
                table(d/"paired.csv",diffs)
                for r in main:
                    if r["arm"]=="Watch":need(r["E2"]==r["continued_bad"]==0 and r["executed"]>0,"watch safety")
                    print(*(r[k] for k in "profile arm games wins executed E2 stale continued_bad withdrawn".split()))
            if save:
                archive(d,E/f"AX/derived/{kind}")
                for s in SEEDS:archive(d/f"seed{s}",E/f"AX/derived/{kind}/seed{s}")
    if not save:
        if fresh:source=E/"AX"
        for f in dest.rglob("*"):
            if f.is_file():require_equal(normhash(f),normhash(source/"derived"/f.relative_to(dest)),f.name)

if __name__=="__main__":
    if len(sys.argv)>2 and sys.argv[2]=="--archive":all_tests(Path(sys.argv[1]),Path(sys.argv[1])/"derived",True)
    elif len(sys.argv)>2 and sys.argv[2]=="--fresh":all_tests(Path(sys.argv[1]),Path(sys.argv[1])/"derived",fresh=True)
    else:all_tests(E/"AX",Path(sys.argv[1]))
