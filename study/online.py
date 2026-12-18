"""Local-only request collection. Each player writes to a new directory, then replays every reply."""
from b_rank_audit import *
from a_collect import FILES
from paired import contrast
from audit import verify,totals,seq
from states import one
from contextlib import nullcontext
from datetime import datetime

def stamps(out,kind,start,n,seed,profiles,arms,lags,selectors):
    return dict(kind=kind,start=start,n=n,seed=seed,profiles=profiles,arms=arms,lags=lags,selectors=selectors,
          clock="controlled",wire="shared",theta=.266,actor=sha(ROOT/f"results/ppo{seed}/policy.bin"),
          backend="vllm" if kind!="script" else "script",utc_start=datetime.utcnow().isoformat()+"Z",
          model_revision="b25037543e9394b818fdfca67ab2a00ecc7dd641" if kind!="script" else None,
          gpu=gpu(),offload=0,bridge=sha(BRIDGE) if kind!="script" else None,launcher=sha(ROOT/"experiment/vllm.ps1"))

def settings(plan):
    return {k:argform(plan[k]) for k in ("profiles","arms","lags","selectors")}

def collect_batch(out,kind,start,n,seed,profiles=("base",),arms=("Watch",),lags=LAGS,controls=("Rule","Push")):
    need(1000000<=start<1100000 and start+n<=1100000,"development only")
    out.mkdir(parents=True,exist_ok=False)
    live=kind!="script";selectors=["Model"] if live else list(controls)
    plan=stamps(out,kind,start,n,seed,list(profiles),list(arms),list(lags),selectors)
    cfg=settings(plan)
    write(out/"plan.json",plan)
    with (bridge(out,prompt=kind,binary=BRIDGE,port=18472) if live else nullcontext()) as call:
        if live:
            for i in range(2):
                r=call(query(i),timeout=65)
                need(r["backend"]=="vllm" and r["tag"] in POSTURES,"warm up")
        play(out/"original","run",start,n,seed,**cfg,wire="shared",timing="yes",**({"port":18472} if live else {}))
    replay_batch(out,out/"replay")
    write(out/"done.json",dict(utc_end=datetime.utcnow().isoformat()+"Z",gpu=gpu()))

def replay_batch(src,dest):
    plan=load(src/"plan.json");cfg=settings(plan);kw={}
    if plan["kind"]!="script":
        rr=lines(src/"rpc.jsonl")
        evidence=[]
        for x in rr[2:]:
            r=x["reply"];q=x["query"]
            need(r["backend"]=="vllm" and x["error"]=="" and all(r[k]==q[k] for k in ["episode","request_id","snapshot_tick"]),"reply")
            evidence.append(dict(episode=q["episode"],id=q["request_id"],tick=q["snapshot_tick"],tag=r["tag"]))
        f=dest.with_name(dest.name+"-responses.csv")
        table(f,evidence);kw["replies"]=f.resolve()
    play(dest,"run",plan["start"],plan["n"],plan["seed"],**cfg,wire="shared",**kw)
    write(dest/"identical.json",compare(src/"original",dest,FILES))

def batch_b(out):
    need(load(E/"B9/val-results/decision.json")["passed"],"v9e gate")
    locked=load(E/"B9/val/plan.json")["bridge"]
    require_equal(sha(BRIDGE),locked,"model bridge changed")
    for j,s in enumerate(SEEDS):
        for kind in (["v3","v9e"] if j%2==0 else ["v9e","v3"])+["script"]:
            print("begin",kind,s,flush=True)
            collect_batch(out/kind/f"seed{s}",kind,1005000,4,s)
            print("finished",kind,s,flush=True)

if __name__=="__main__":
    if len(sys.argv)==2:batch_b(Path(sys.argv[1]))
    else:replay_batch(Path(sys.argv[1]),Path(sys.argv[2]))
