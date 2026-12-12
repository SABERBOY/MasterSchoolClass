"""Paired selector diagnostics. Validation only, independent of match outcomes."""
import argparse, collections, json, math
from pathlib import Path
from evaluate import ROOT, need, write, sha, launch, np, POSTURES
from hardware import bridge

def states(folder, start):
    if not (folder/"runtime.json").exists():
        launch(folder,"calibrate",start,16,ROOT/"results/ppo17/policy.bin")
    meta=json.loads((folder/"runtime.json").read_text())
    need(meta["start"]==start and meta["n"]==16 and meta["seed"]==17 and meta["job"]=="calibrate","wrong cohort")
    data=[json.loads(l) for l in (folder/"queries.jsonl").read_text(encoding="utf-8-sig").splitlines()]
    ix=[i for i,r in enumerate(data) if r["snapshot_tick"]>=20]
    need(len(ix)>=64 and 2003000<=start<2099900,"invalid validation range")
    indices=[ix[i] for i in np.linspace(0,len(ix)-1,num=64,dtype=int)]
    return indices, [data[i] for i in indices]

def q1(x):
    # Half away from zero, identical to the bridge.
    return math.copysign(math.floor(abs(x)*10+.5)/10,x)

def issue(path,version,begin):
    ids,data=states(path/"states",begin)
    exe=ROOT/f".tools/bridge-{version}.exe"
    out=path/"decisions";out.mkdir(parents=True,exist_ok=False)
    write(out/"plan.json",dict(indices=ids,bridge=sha(exe),prompt=version,samples=64,start=begin))
    with bridge(out,prompt=version,binary=exe,port=18473) as call:
        for i,q in enumerate(data):
            for j,h in enumerate([i%2==0,i%2!=0]):
                x=dict(q,episode="validation",request_id=2*i+j+1,history=h,
                       distance=q1(q["distance"]),pad_distance=q1(q["pad_distance"]),
                       closing=q1(q["closing"]) if h else 0,hp_swing=q["hp_swing"] if h else 0)
                r=call(x,timeout=65)
                need(r["tag"] in POSTURES and r["backend"]=="vllm","invalid output")
            if i%8==7:print(i+1,"pairs collected",flush=True)

def analyze(path):
    out=path/"decisions"
    meta=json.loads((out/"plan.json").read_text())
    data=[json.loads(l) for l in (out/"rpc.jsonl").read_text().splitlines()]
    need(len(data)==meta["samples"]*2==128,"missing pairs")
    labels={}
    for i,r in enumerate(data):
        x=r["query"]; y=r["reply"]; key=(i//2,x["history"])
        need(y["request_id"]==x["request_id"]==i+1 and not r["error"] and y["backend"]=="vllm" and y["tag"] in POSTURES,"wrong selector")
        need(key not in labels and x["history"]==((i//2+i%2)%2==0),"pair order")
        labels[key]=y["tag"]
        if not x["history"]:need(x["hp_swing"]==x["closing"]==0,"history leakage")
        if i%2:
            other=data[i-1]
            ignore=("history","closing","hp_swing","request_id")
            need({k:v for k,v in x.items() if k not in ignore}=={k:v for k,v in other["query"].items() if k not in ignore},"observation differs")
            p1,p2=(item["wire"]["messages"] for item in (other,r))
            need(p1[:-1]==p2[:-1],"system prompt mismatch")
            short,long=sorted([p1[-1]["content"],p2[-1]["content"]],key=len)
            need(long.startswith(short) and len(long)>len(short),"history is not the only change")
    report={}
    for h,name in [(True,"history"),(False,"current")]:
        part=[r for r in data if r["query"]["history"]==h]
        counts=collections.Counter(x["reply"]["tag"] for x in part)
        report[name]=dict(n=len(part),tags=counts,dominant=max(counts.values())/len(part),
                          no_pad=sum(x["query"]["pad_distance"]<0 for x in part),
                          no_pad_hold=sum(x["query"]["pad_distance"]<0 and x["reply"]["tag"]=="Hold" for x in part),
                          tokens=sum(x["reply"]["prompt_tokens"]+x["reply"]["completion_tokens"] for x in part))
    report["changed"]=sum(labels[i,True]!=labels[i,False] for i in range(64))
    a=report["history"]
    report["passed"]=a["n"]==64 and len(a["tags"])>=4 and a["dominant"]<=.80 and a["no_pad_hold"]==0 and report["changed"]>0
    print(report)
    return report

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--version",default="v4")
    p.add_argument("--start",type=int,default=2003000)
    p.add_argument("--check-only",action="store_true")
    a=p.parse_args()
    if not a.check_only:issue(a.path,a.version,a.start)
    result=analyze(a.path)
    if a.check_only:need(result==json.loads((a.path/"summary.json").read_text()),"inconsistent summary")
    else:write(a.path/"summary.json",result)
