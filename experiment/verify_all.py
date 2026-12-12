"""Read-only integrity and computation audit of the published pilot. Does not query a model."""
import argparse, collections, contextlib, hashlib, io, json, math, re, sys
from pathlib import Path
from evaluate import ROOT,sha,read,write,need,compare,assess_alignment,audit_base,np
import activation,controls,diagnostics,analyze_online,check,consequences,endpoints,report,selector,recovery
import matched,dispatch_probe
from diagnostics import SEEDS
from audit_trees import verify_all as trees
from inference import planning
from fingerprints import LEDGER,clean,ledger

R=ROOT/"results"
AUDIT=R/"verification.json"
def load(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def lines(p):return [json.loads(x) for x in p.read_text(encoding="utf-8-sig").splitlines() if x]
def exact(p,got):
    data=load(p)
    need(data==json.loads(json.dumps(got,allow_nan=False)),f"summary differs from recomputation {p}")
def table(p,key,rows):
    expected=read(p,key)
    need(len(expected)==len(rows),f"row count: {p}/{key}")
    for i,(a,b) in enumerate(zip(expected,rows),2):
        norm={k:("" if v is None else str(v)) for k,v in b.items()}
        need(a==norm,f"{p}/{key} line {i} differs: "+str({k:(a.get(k),norm.get(k)) for k in set(a)|set(norm) if a.get(k)!=norm.get(k)}))
def models():
    import onnx,torch
    import struct
    steps=[];hashes={};errors=[]
    for key in ["smoke17",*(f"ppo{s}" for s in SEEDS)]:
        d=R/key;t=load(d/"metadata.json")
        for file,label in [(f"Posture-{t['steps']}.pt","checkpoint"),("Posture.onnx","onnx"),("policy.bin","actor")]:
            need(sha(d/file)==t[label+"_sha256"],f"model bytes mismatch {key}/{file}")
        onnx.checker.check_model(onnx.load(str(d/"Posture.onnx")))
        state=torch.load(d/f"Posture-{t['steps']}.pt",map_location="cpu",weights_only=True)["Policy"]
        layers=["network_body._body_endoder.seq_layers.0","network_body._body_endoder.seq_layers.2",
                "action_model._discrete_distribution.branches.0"]
        serial=struct.pack("<ii",0x50504f31,t["seed"])
        xyz=np.fromfile(d/"policy.bin.check",dtype="<f4").reshape(256,32)
        x=xyz[:,:23]
        for i,layer in enumerate(layers):
            w=state[layer+".weight"].contiguous().float().numpy()
            b=state[layer+".bias"].contiguous().float().numpy()
            serial+=w.astype("<f4").tobytes()+b.astype("<f4").tobytes()
            x=x@w.T+b
            if i<2:x=x/(1+np.exp(-x))
        need(serial==(d/"policy.bin").read_bytes(),"exported weights differ from checkpoint")
        need(np.max(np.abs(x-xyz[:,23:]))<.0002,"reference logits mismatch")
        if key.startswith("ppo"):
            cfg=ROOT/"experiment/ppo.yaml"
            need(hashlib.sha256(clean(cfg.read_bytes(),cfg)).hexdigest()==t["trainer_hash"].lower(),"trainer changed")
            steps.append(t["steps"])
        hashes[t["actor_sha256"]]=t["seed"]
    runs=list(R.rglob("runtime.json"))
    for p in runs:
        t=load(p)
        lo=t["start"];hi=lo+t["n"]
        need(t["n"]>0 and (1000000<=lo<hi<=1100000 or 2000000<=lo<hi<=2100000),f"unrecognized split {p}")
        need((p.parent/"complete.txt").read_text(encoding="utf-8-sig").split(",")[:4]==[str(t[x]) for x in ("job","start","n","seed")],"player completion")
        if t["actor"] is None:continue
        need(hashes.get(t["actor"])==t["seed"] and len(t["parity"])==1 and f"seed={t['seed']} n=256" in t["parity"][0],"actor link")
        errors.append(float(t["parity"][0].split("=")[-1]))
    need(all(0<=e<=.0001 for e in errors),"actor precision")
    acceptance=load(R/"current-player/acceptance.json")
    env=load(R/"current-player/environment.json")
    need(acceptance["assembly"]==env["player"]["main"]["sha256"]==env["player"]["diagnostic"]["sha256"],"final binary")
    need(acceptance["assembly"]==load(R/"endpoints/seed17/runtime.json")["assembly"],"wrong replay player")
    need([acceptance[k] for k in ("assertions","guard_cases","matches","probes","fixture_matches","fixture_requests")]==[25,128,896,1920,15,89],"acceptance")
    return dict(runtimes=len(runs),development_and_validation_only=True,steps=steps,all_steps=sum(steps),max_logit_error=max(errors))
def policies():
    b=R/"checked"
    check.audit_tree(b/"audit")
    assertions=(b/"audit/assertions.txt").read_text(encoding="utf-8-sig").splitlines()
    need(len(assertions)==25 and all(x.startswith("PASS") for x in assertions),"failed assertion")
    align={};n=0
    for s in [0,*SEEDS]:
        d=b/(f"ppo{s}" if s else "B1")
        for trial in ("base","repeat"):
            x=audit_base(d/trial,["B2","B3"] if s else ["B1"],save=False)
            exact(d/trial/"readout.json",x)
        n+=compare(d/"base",d/"repeat")
        if s:
            g=assess_alignment(d/"probe",save=False)
            exact(d/"probe/readout.json",g)
            align[s]=g
    need(n==896 and all(x["passed"] for x in align.values()),"admission")
    exact(b/"admission.json",dict(passed=True,seeds=align))
    compare(b/"B1/base",R/"b1-v1/base")
    cal={}
    for stage in ["calibration","transfer"]:
        rows=read(b/stage,"pairs")
        if stage=="calibration":
            cutoff=(math.floor(check.reduce_cal(rows,1)["all"]["q90"]*1000)+1)/1000
        info=check.reduce_cal(rows,cutoff)
        exact(b/stage/"threshold.json",dict(theta=cutoff,results=info))
        cal[stage]=len(rows)
    mid=diagnostics.mid(R/"midgame",False)
    table(R/"midgame","comparison",mid)
    cap,summ=diagnostics.capacity(R/"capacity",False)
    table(R/"capacity","comparison",cap);exact(R/"capacity/summary.json",summ)
    precision,agree=controls.analyze(R/"precision")
    table(R/"precision","summary",precision);exact(R/"precision/agreement.json",agree)
    for key,rows in endpoints.analyze(R/"endpoints").items():table(R/"endpoints",key,rows)
    return dict(assertions=len(assertions),guard_cases=128,baseline_repeated=n,alignment=1920,
        midgame_branches=3840,comparisons=len(mid),pass_descriptive=sum(x["diff"]>=x["probe_threshold"] for x in mid),
        capacity=3584,rule_controls=5376,threshold=cutoff,**cal)
def clocks():
    h=R/"hardware-v1"
    info=load(h/"summary.json");rpc=lines(h/"rpc.jsonl");calls=lines(h/"calls.jsonl")
    need(len(calls)==len(rpc)==26,"hardware test")
    for i,(r,c) in enumerate(zip(rpc,calls)):
        need(not r["error"] and c["warmup"]==(i<2) and all(c[k]==v for k,v in r["reply"].items()),"hardware call")
    for field in ["wall_ms","inference_ms"]:
        d=[r[field] for r in calls[2:]]
        need(info[field]==dict(zip(["min","p50","p95","max"],np.quantile(d,[0,.5,.95,1],method="inverted_cdf"))),"hardware percentiles")
    out={};rep=R/"verified-replay"
    for s in [0,*SEEDS]:diagnostics.replay(rep,"base",s,False)
    for key in ("network","wall","warm"):
        path=R/key
        for s in SEEDS:diagnostics.replay(rep,key,s,False)
        result=activation.process(path,rep,key)
        redo=load(R/f"current-player/redo-{key}.json")
        need(redo["matched_archive"] and not redo["includes_new_inference"] and redo["episodes"]==result["summary"]["games"]
             and redo["frames"]==result["summary"]["games"]+result["summary"]["decisions"],"reconstruction count")
        for k,v in result.items():
            if k=="summary":exact(path/"verified/summary.json",v)
            else:table(path/"verified",k,v)
        if key=="wall":wall={x["episode"]:x["digest"] for x in result["games"]}
        if key=="warm":
            need(wall=={x["episode"]:x["digest"] for x in result["games"] if x["opponent"]!="Aggressive"},"wall clock behavior")
        out[key]={k:result["summary"][k] for k in ("games","issued","ended","rejected","activated","deferred","invalid","zero_activation","tokens")}
    contrasts=consequences.run(R/"network",rep,False)
    table(R/"network/branches","contrasts",contrasts)
    table(R/"network/branches","summary",consequences.table(contrasts))
    timing,summary=recovery.outcomes(R/"network")
    table(R/"network/verified","recovery",timing)
    table(R/"network/verified","recovery_summary",summary)
    for d,n,expected in [(R/"transport/fixture",15,89),(R/"transport-v4/cap4/network/seed17",30,182)]:
        m,calls,*_=analyze_online.audit(d)
        need(len(m)==n and sum(map(len,calls.values()))==expected and all(a["backend"]=="fixture" for a in m),"fixture shape")
    return dict(**out,fixtures=45,branches=len(contrasts),first_switches=len(timing),wall_digest_pairs=len(wall))
def choices():
    versions={}
    for name in ("v1","v2","fewshot"):
        p=R/"prompts"/name
        log=lines(p/"rpc.jsonl")
        t=load(p/"summary.json") if name=="fewshot" else load(p.parent/"summary.json")[name]
        need(len(log)==t["n"]==24 and t["tags"]==collections.Counter(x["reply"]["tag"] for x in log),"early prompts")
        need(t["tokens"]==sum(x["reply"]["prompt_tokens"]+x["reply"]["completion_tokens"] for x in log),"early tokens")
    for name in ["v4","v5","v6d"]:
        d=R/("selector-"+name)
        res=selector.analyze(d);exact(d/"summary.json",res)
        plan=load(d/"decisions/plan.json")
        need((d/"states/runtime.json").is_file(),"missing source states")
        idx,qs=selector.states(d/"states",plan["start"])
        need(idx==plan["indices"] and name==plan["prompt"],"incorrect validation subset")
        refs=lines(d/"decisions/rpc.jsonl");examples=lines(d/"no_pad/rpc.jsonl")
        pairs=[]
        need(len(examples)==16,"missing counterfactual")
        for j,i in enumerate(sorted(range(64),key=lambda i:qs[i]["pad_distance"])[:16]):
            expected=refs[2*i+i%2];actual=examples[j]
            need(not actual["error"] and actual["reply"]["backend"]=="vllm" and
                 actual["query"]==dict(expected["query"],episode="no_pad",request_id=j+1,pad_distance=-1),"changed more than pad")
            pairs.append(dict(index=idx[i],distance=qs[i]["pad_distance"],before=expected["reply"]["tag"],after=actual["reply"]["tag"]))
        totals=dict(n=len(pairs),before=collections.Counter(x["before"] for x in pairs),after=collections.Counter(x["after"] for x in pairs),
                    pairs=pairs,changed=sum(x["before"]!=x["after"] for x in pairs))
        exact(d/"no_pad/summary.json",totals)
        versions[name]=dict(passed=res["passed"],history_changes=res["changed"],constructed_no_pad_hold=totals["after"]["Hold"])
    return versions
def supplement():
    for mod,sub in [(matched,"matched"),(dispatch_probe,"dispatch")]:
        tables=mod.analyze(R/sub)
        for label,rows in tables.items():table(R/sub,label,rows)
    pairs=read(R/"matched","pairs")
    need(len(pairs)==72 and len({(p["episode"],p["control"]) for p in pairs})==72,"same-timing controls")
    grid=read(R/"dispatch","transitions")
    result={r["source"]:int(r["valid_invalid"]) for r in grid if r["criterion"]=="strict"}
    need(result=={"vllm":0,"push":1,"rule":0},"delayed execution case")
    return dict(reproduced=36,scripted=len(pairs),v3_texts=957,
        dispatch_postures=len(tables["branches"]),delayed_bound_failure=result)
def dashboard():
    expected=report.build()
    text=(ROOT/"report/data.js").read_text(encoding="utf-8")
    need(text=="window.ARENA = "+json.dumps(expected,separators=(",",":"),ensure_ascii=False,allow_nan=False)+";\n","rebuild report/data.js")
    need(len(expected["cases"])==292 and sum(x["dataset"]=="matched" for x in expected["cases"])==72,"replay count")
    need(len(expected["duels"])==288 and sum("detail" in x for x in expected["duels"])==72,"paired references")
    qa=load(R/"current-player/browser.json")
    need(qa["recordings"]==292 and qa["pairs"]==288 and len(qa["layouts"])==qa["verified_pages"]==48
        and not qa["errors"] and not any(x["error"] or x["overflow"]>1 or x["empty"] for x in qa["layouts"]),"recorded browser regression")
    return len(expected["cases"])
def verify_all(nusmv=False,record=False,verbose=False):
    if not record:need(LEDGER.read_text(encoding="utf-8")==ledger(),"manifest mismatch, review changes before updating the archive")
    stats={}
    for k,f in [("models",models),("policies",policies),("clocks",clocks),("prompts",choices),("trees",lambda:trees(nusmv)),("supplement",supplement),("dashboard",dashboard)]:
        with (contextlib.nullcontext() if verbose else contextlib.redirect_stdout(io.StringIO())):
            stats[k]=f()
        print("OK",k,stats[k],flush=True)
    table(R,"planning",planning())
    if record:
        write(AUDIT,stats)
        LEDGER.write_text(ledger(),encoding="utf-8",newline="\n")
    else:exact(AUDIT,stats)
    print("PASS",len(ledger().splitlines()),"archived files; text normalized to LF. Fresh NuSMV:",nusmv)
    return stats
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--nusmv",action="store_true",help="also execute NuSMV on all parseable trees and artificial controls")
    parser.add_argument("--verbose",action="store_true")
    parser.add_argument("--record",action="store_true",help="maintainers only, refresh the audit and ledger after inspecting intentional changes")
    args=parser.parse_args()
    verify_all(**vars(args))
