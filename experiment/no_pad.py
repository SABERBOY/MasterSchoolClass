"""Counterfactual checks for a protection condition absent in sampled snapshots. Report separately."""
import json,sys
from pathlib import Path
from selector import ROOT, bridge, states, need, write, q1, collections
def run(path):
    plan=json.loads((path/"decisions/plan.json").read_text())
    version=plan["prompt"]
    ids,qs=states(path/"states",plan["start"])
    eligible=sorted(range(64),key=lambda i:qs[i]["pad_distance"])[:16]
    out=path/"no_pad";out.mkdir(exist_ok=False)
    ref=[json.loads(r) for r in (path/"decisions/rpc.jsonl").read_text().splitlines()]
    paired=[]
    with bridge(out,prompt=version,port=18473,binary=ROOT/f".tools/bridge-{version}.exe") as call:
        for j,i in enumerate(eligible):
            prev=ref[2*i+i%2]
            need(prev["query"]["history"],"missing history")
            x=dict(prev["query"],episode="no_pad",request_id=j+1,pad_distance=-1)
            r=call(x,timeout=65)
            paired.append(dict(index=ids[i],distance=qs[i]["pad_distance"],before=prev["reply"]["tag"],after=r["tag"]))
    report=dict(n=len(paired),before=collections.Counter(r["before"] for r in paired),
              after=collections.Counter(r["after"] for r in paired),changed=sum(r["before"]!=r["after"] for r in paired),pairs=paired)
    print(report["before"],report["after"],report["changed"])
    write(out/"summary.json",report)
if __name__=="__main__":run(Path(sys.argv[1]))
