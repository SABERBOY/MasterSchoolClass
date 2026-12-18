"""Preserve the stopped K launch and prove the corrected build matches earlier trajectories."""
from k_collect import *
from online_audit import check_one

DEV=E/"Kdev"
def compare_start(original,updated,preflight,log):
    before,after=load(original/"preflight.json"),load(updated/"preflight.json")
    require_equal(before,load(DEV/"preflight.json"),"first K build")
    require_equal(after,load(preflight/"preflight.json"),"second K build")
    require_equal({**before,"assembly":after["assembly"]},after,"dev checks preserved across revision")
    need(before["assembly"]!=after["assembly"],"K replacement binary")
    require_equal(load(original/"schedule.json"),load(updated/"schedule.json"),"unchanged schedule")
    rolls={}
    for seed in SEEDS:
        path=f"native/run/seed{seed}"
        initial=player_meta(original/path,"bench",seed,K_START,K_N)
        revised=player_meta(updated/path,"bench",seed,K_START,K_N)
        require_equal([initial["assembly"],revised["assembly"]],[before["assembly"],after["assembly"]],"native versions")
        rolls[str(seed)]=compare(original/path,updated/path,CHECK_COLS)
    first=original/location(jobs_k()[0])
    fail="ArgumentException: closed loop: development only"
    need(fail in log.read_text(encoding="utf8",errors="replace"),"cause")
    need(not (first/"done.json").exists(),"batch should not be complete")
    for f in [*FILES,"cpu"]:need(not list(records(first/"original",f)),"unexpected game rows")
    x=lines(first/"rpc.jsonl")
    need(len(x)==2,"warm-ups only")
    for i,r in enumerate(x):require_equal(check_one(r,"v3")[0],query(i),"warm-up observation")
    path=DEV/"failed"
    archive(first,path);archive(first/"original",path/"original")
    write(path/"reason.json",dict(reason=fail,job=jobs_k()[0],recorded_games=0,warm_requests=2,warm_inferences=2,
          warm_tokens=sum(r["reply"]["prompt_tokens"]+r["reply"]["completion_tokens"] for r in x),
          launch_log_sha256=sha(log),initial=before["assembly"],revised=after["assembly"],native_identical=rolls))
    keep_checks(preflight,DEV/"revised")
    print("K revision parity: 216+720 development games, 4864 native games, 7680 middle rows; failed job: 2 warm-ups, 0 games.")

def check_revision(src):
    fail=DEV/"failed"
    info=load(fail/"reason.json")
    a,b=[load(t/"preflight.json") for t in (DEV,DEV/"revised")]
    require_equal(info["job"],jobs_k()[0],"first batch")
    require_equal((info["initial"],info["revised"]),(a["assembly"],b["assembly"]),"changed binary")
    require_equal({**a,"assembly":b["assembly"]},b,"K preflight parity")
    require_equal(b,load(src/"preflight.json"),"published K version")
    for seed in SEEDS:
        original=info["native_identical"][str(seed)]
        for k in CHECK_COLS:require_equal(normhash(src/f"native/run/seed{seed}"/(k+".csv")),original[k],"K original vs revised")
    warm=lines(fail/"rpc.jsonl")
    require_equal([check_one(r,"v3")[0] for r in warm],[query(0),query(1)],"stopped before original game")
    for f in [*FILES,"cpu"]:need(not list(records(fail/"original",f)),"stopped validation trial")
    require_equal(info["warm_tokens"],sum(r["reply"]["prompt_tokens"]+r["reply"]["completion_tokens"] for r in warm),"unused warm cost")
    print("K aborted launch verified: warm-up only",info["warm_tokens"],"tokens")

if __name__=="__main__":
    if len(sys.argv)==5:compare_start(*map(Path,sys.argv[1:]))
    else:check_revision(E/"K")
