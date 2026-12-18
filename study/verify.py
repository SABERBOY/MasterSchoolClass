"""Phase 2 acceptance. Does not launch an inference server, send requests, or write into a published result."""
from pathlib import Path
from datetime import datetime
import sys,subprocess,os,argparse,time

ROOT=Path(__file__).resolve().parents[1]
STAGES={
 "A":[("a_collect","a"),("a_extra_audit","ax")],
 "B":[("b_files","b7"),("b8_files","b8"),("b9_files","b9"),("b_census",None),("online_audit","loop")],
 "C":[("c_audit","c")],
 "D":[("d_audit","d")],
 "E":[("e_reask","e")],
 "F":[("f_audit","f")],
 "G":[("g_wall","g")],
 "H":[("h_stress","h")],
 "I":[("i_ablate","i")],
 "J":[("j_prime","j")],
 "K":[("k_audit","k")],
 "L":[("l_precision","l")]}
def invoke(out,label,script,options=()):
    start=time.perf_counter();log=out/f"{label}.txt"
    print(f"BEGIN {label}",flush=True)
    with log.open("xb") as f:
        code=subprocess.run([sys.executable,str(ROOT/script),*map(str,options)],cwd=ROOT,
            env=dict(os.environ,PYTHONUTF8="1",PYTHONUNBUFFERED="1",OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1"),
            stdout=f,stderr=subprocess.STDOUT).returncode
    if code:
        print(log.read_text(encoding="utf8",errors="replace")[-3500:])
        raise RuntimeError(f"{label} failed; {log}")
    print("PASS",label,round(time.perf_counter()-start,1),"s",flush=True)
def replays(out,full=False,stages="ABCDEFGHIJKL"):
    from online import replay_batch,FILES
    from common import E,BIN,load,need,compare,sha,play,lines,require_equal
    from a_check import preflight
    from d_collect import schedule
    from f_collect import crossed_schedule
    from h_stress import sparse_schedule
    from k_collect import jobs_k,location,FACTOR_BIN
    if not BIN.is_file():raise FileNotFoundError(BIN)
    preflight(out/"player/checks",True)
    compare(E/"A/checks/cases",out/"player/checks/cases",["cases"])
    compare(E/"A/checks/repro",out/"player/checks/repro",FILES)
    for offset in [2004000,2004100,2004200]:
        directory=out/f"player/samples{offset}"
        play(directory,"samples",offset,16,17)
        source={2004000:"B/screen",2004100:"B/val",2004200:"B9/val"}[offset]
        need(lines(directory/"queries.jsonl")==lines(E/f"{source}/states/queries.jsonl"),"original observation cohort")
    batches=["Loop/v9e/seed17"]
    if full:
        batches=[f"Loop/{v}/seed{s}" for s in [17,43,97] for v in ("v3","v9e","script")]
        batches+=[f'D/{b["name"]}/{v}' for b in schedule() for v in ("v9e","script")]
        batches+=[f'F/{b["name"]}/{v}' for b in crossed_schedule() for v in b["order"]]
        batches+=[f'H/{b["name"]}' for b in sparse_schedule()]
    else:
        if (E/"D").exists():batches.append("D/"+schedule()[-1]["name"]+"/v9e")
        if (E/"F").exists():batches.append("F/"+crossed_schedule()[-1]["name"]+"/v3")
        if (E/"H").exists():batches.append("H/"+sparse_schedule()[-1]["name"])
    batches=[b for b in batches if ("B" if b.startswith("Loop/") else b.split("/")[0]) in stages]
    if "K" in stages and (E/"K").is_dir():
        tasks=jobs_k()
        if not full:tasks=[next(t for t in tasks if t["job"]=="thin")]
        batches.extend("K/"+location(t).as_posix() for t in tasks)
    count=0
    for j,name in enumerate(batches,1):
        src=E/name;dst=out/"player"/name
        replay_batch(src,dst,binary=FACTOR_BIN if name.startswith("K/") else BIN)
        require_equal(load(src/"replay/identical.json"),load(dst/"identical.json"),"independent timestamps excluded")
        p=load(src/"plan.json")
        count+=p["n"]*4*len(p["profiles"])*len(p["lags"])*len(p["selectors"])*len(p["arms"])
        print("Player replay",j,"/",len(batches),name,count,flush=True)
    print("PASS independent replays",count,"games",flush=True)

def accept(a):
    out=a.out.resolve()
    if out.exists() or any(out.is_relative_to(ROOT/n) for n in ("evidence","study","docs","phase2","results")):raise ValueError("Use a new run directory")
    out.mkdir(parents=True)
    if not a.in_progress:invoke(out,"integrity","study/integrity.py")
    if not a.only_replay:
        invoke(out,"pilot_hash","experiment/fingerprints.py",["--model"] if a.model else [])
        invoke(out,"negative_controls","study/test_evidence.py")
        if a.pilot:invoke(out,"pilot_computation","experiment/verify_all.py")
        for k in a.stages:
            for script,dest in STAGES[k]:
                invoke(out,script,"study/"+script+".py",[out/dest] if dest else [])
        if not a.in_progress and set(a.stages)==set(STAGES):
            invoke(out,"contact","study/contact.py",[out/"contact"])
            invoke(out,"entry","study/entry.py",[out/"entry"])
            invoke(out,"supplement","study/supplement.py",[out/"supplement"])
            invoke(out,"accounting","study/accounting.py",[out/"accounting"])
            invoke(out,"reproductions","study/replay_ledger.py",[out/"reproductions"])
            invoke(out,"tables","study/check_notes.py")
            invoke(out,"regenerate_viewer","study/display.py",[out/"reader"])
            invoke(out,"regenerate_handbook","study/book.py",[out/"reader/book.html"])
            from integrity import digest
            for f in (out/"reader").rglob("*"):
                if f.is_file() and digest(f)!=digest(ROOT/"phase2"/f.relative_to(out/"reader")):raise ValueError(f"reader mismatch {f}")
            if (ROOT/"output/NPC-Phase2.html").is_file():
                invoke(out,"standalone","study/standalone.py",[out/"NPC-Phase2.html","--compare"])
    if a.player or a.full or a.only_replay:replays(out,a.full,a.stages)
    if a.go:
        env=dict(os.environ,LAB_EVIDENCE=str(ROOT/"evidence"),GOTELEMETRY="off")
        subprocess.run(["go","test","-count=1","-v","./..."],cwd=ROOT/"sidecar",env=env,check=True)
    print("PASS checks",out,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,default=ROOT/"runs"/("verify-"+datetime.now().strftime("%Y%m%d-%H%M%S-%f")))
    p.add_argument("--pilot",action="store_true",help="also recompute the first pilot with PyTorch and ONNX")
    p.add_argument("--model",action="store_true",help="also verify the optional local 7B weight files")
    p.add_argument("--player",action="store_true",help="independent Windows replays on five representative batches")
    p.add_argument("--full",action="store_true",help="replay all B D F H K model/scheduled script batches with Study and Factors")
    p.add_argument("--only-replay",action="store_true",help="skip secondary calculations")
    p.add_argument("--stages",default="".join(STAGES),help="which stages to recompute, e.g. ABC")
    p.add_argument("--go",action="store_true",help="run optional exact prompt tests with Go and local dependencies")
    p.add_argument("--in-progress",action="store_true",help="development only: publication ledger not yet generated")
    a=p.parse_args()
    if not a.stages or len(set(a.stages))!=len(a.stages) or any(k not in STAGES for k in a.stages):p.error("expected a subset of ABCDEFGHIJKL")
    accept(a)
