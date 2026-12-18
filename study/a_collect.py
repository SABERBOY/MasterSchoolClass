"""Phase A collection, repeat, branch choice and independent verification.
Use the same executable for both runs. No model service needed.
"""
from audit import *
from a_check import preflight, original
from concurrent.futures import ProcessPoolExecutor
import argparse

FILES=["games","calls","steps","states"]

def sample_branches(forks):
    # Fixed hash order avoids truncating the last scenes. Outcomes are excluded.
    candidates=defaultdict(list)
    for k,v in forks.items():
        code=hashlib.sha256(("A1|"+argform(k)).encode()).hexdigest()
        candidates[k[0]].append((code,v))
    picks=[]
    for k in sorted(candidates):
        for key,r in sorted(candidates[k])[:128]:
            picks.append(dict(case_id=key[:16],**r))
    return picks,{k:len(v) for k,v in candidates.items()}

def verify_seed(args):
    source,dest,seed,live,save=args
    d=dest/f"seed{seed}"
    d.mkdir(parents=True,exist_ok=False)
    run=source/"run"/f"seed{seed}"
    games,forks,samples,counts=verify(run,seed,1004000,32,branch=True)
    if live:
        rep=source/"repeat"/f"seed{seed}"
        need(player_meta(run,"run",seed,1004000,32)["assembly"]==player_meta(rep,"run",seed,1004000,32)["assembly"],"different builds")
        check=compare(run,rep,FILES)
    else:
        rep=source/"repeat"/f"seed{seed}"
        check={k:normhash(run/(k+".csv")) for k in FILES}
        require_equal(check,load(rep/"identical.json"),"repeat receipt")
    table(d/"units.csv",games);table(d/"exceptions.csv",samples)
    picks,eligible=sample_branches(forks)
    table(d/"choices.csv",picks)
    write(d/"reason_counts.json",counts)
    if live:
        for batch in ("first","redo"):
            play(source/f"forks/seed{seed}/{batch}","forks",1004000,32,seed,branches=(d/"choices.csv").resolve())
    first=source/f"forks/seed{seed}/first"
    repeat=first.parent/"redo"
    for fold in (first,repeat):player_meta(fold,"forks",seed,1004000,32)
    compare(first,repeat,["branches"])
    allbranches=read(first,"branches");pairs=grouped(allbranches,["case_id"])
    need(len(pairs)==len(picks) and len(allbranches)==2*len(pairs),"branch count")
    effects=[]
    for r in picks:
        a,b=pairs[r["case_id"],]
        require_equal([a["tag"],b["tag"]],r["tags"].split("|"),"branch label")
        for field in ["case_id","kind","scene","opponent","profile","tick","hash"]:
            require_equal(a[field],str(r[field]),field)
            require_equal(b[field],a[field],field)
        need(a["baseline"]==b["baseline"] and a["micro"]==b["micro"] and int(a["micro"])>0,"branch start")
        need(all(0<int(x["elapsed"])<=25 and int(x["elapsed"])%5==0 for x in [a,b]),"horizon")
        delta=float(a["score"])-float(b["score"])
        effects.append(dict(case_id=r["case_id"],kind=r["kind"],cause=r["cause"],seed=seed,scene=r["scene"],opponent=r["opponent"],
            profile=r["profile"],tick=r["tick"],tag=a["tag"],fallback=b["first"],proposal=float(a["score"]),rule=float(b["score"]),delta=delta,
            same_action=int(a["actions"]==b["actions"]),same_end=int(a["digest"]==b["digest"])))
    table(d/"effects.csv",effects);write(d/"candidates.json",eligible)
    if save:
        archive(run,E/"A/run"/f"seed{seed}")
        rpt=E/"A/repeat"/f"seed{seed}";rpt.mkdir(parents=True)
        for k in ["runtime.json","complete.txt"]:shutil.copyfile(rep/k,rpt/k)
        write(rpt/"identical.json",check)
        for src in (first,repeat):archive(src,E/f"A/forks/seed{seed}"/src.name)
    return games,effects,eligible

def grouped_effects(rs):
    v=[r["delta"] for r in rs]
    return dict(n=len(v),scenes=len(set(r["scene"] for r in rs)),mean=float(np.mean(v)),median=float(np.median(v)),
        positive=sum(x>0 for x in v),zero=sum(x==0 for x in v),negative=sum(x<0 for x in v),
        same_action=sum(x["same_action"] for x in rs),same_end=sum(x["same_end"] for x in rs),
        min=min(v),max=max(v))

def run_a(source,dest,live=False,save=False):
    dest.mkdir(parents=True,exist_ok=False)
    with ProcessPoolExecutor(max_workers=3) as pool:
        chunks=list(pool.map(verify_seed,[(source,dest,s,live,save) for s in SEEDS]))
    games=[r for gs,_,_ in chunks for r in gs]
    effects=[r for _,es,_ in chunks for r in es]
    for keys in [["profile","arm"],["profile","arm","selector","lag"],["profile","arm","seed"],["profile","arm","opponent"]]:
        table(dest/("_".join(keys)+".csv"),bins(games,keys,totals))
    top=bins(games,["profile","arm"],totals)
    for r in top:
        if r["arm"] in ("Full","Watch"):need(r["E2"]==0 and r["executed"]>0,"E2 leak")
        if r["arm"]=="Watch":need(r["continued_bad"]==0,"continued leak")
        if r["arm"]=="Bound":need(r["E1"]==0,"bound leak")
        if r["arm"]=="A3" and r["profile"]=="thin":need(r["stale"]>0,"vacuity")
        print(*(r[k] for k in ["profile","arm","wins","games","executed","E1","E2","stale","wait_loss","continued_bad","withdrawn","blocked","zero"]))
    summary=bins(effects,["kind"],grouped_effects)
    table(dest/"fork_summary.csv",summary);table(dest/"by_cause.csv",bins(effects,["kind","cause"],grouped_effects))
    write(dest/"summary.json",dict(all=totals(games),comparison=top,forks=summary,candidates=[c for _,_,c in chunks]))
    print("effects",summary)
    if save:
        archive(dest,E/"A/derived")
        for s in SEEDS:archive(dest/f"seed{s}",E/f"A/derived/seed{s}")

def check_archive(src,out):
    preflight(src/"checks")
    out.mkdir(exist_ok=False,parents=True)
    original(out)
    compare(out,src/"checks",["prior"])
    run_a(src,out/"derived")
    for f in (out/"derived").rglob("*"):
        if f.is_file():
            ref=src/f.relative_to(out)
            require_equal(normhash(f),normhash(ref),ref.name)

if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("path",type=Path)
    a.add_argument("--task",choices=["run","analyze","archive","audit"],default="audit")
    p=a.parse_args()
    if p.task=="audit":check_archive(E/"A",p.path)
    else:
        if p.task=="run":
            preflight(p.path/"checks",True)
            for batch in ("run","repeat"):
                threads(lambda s:play(p.path/batch/f"seed{s}","run",1004000,32,s))
        saving=p.task=="archive"
        preflight(p.path/"checks")
        if saving:
            for sub in ("","cases","repro"):archive(p.path/"checks"/sub,E/"A/checks"/sub)
        run_a(p.path,p.path/"derived",True,saving)
