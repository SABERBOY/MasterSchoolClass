"""Validation-only comparison, locked before online play."""
import sys,json,time,collections,hashlib
from pathlib import Path
from hardware import bridge
from evaluate import ROOT,write,np,need
def compare_prompts(folder,out):
    need((folder/"threshold.json").exists() and (folder/"runtime.json").exists(),"calibration has not finished")
    info=json.loads((folder/"runtime.json").read_text())
    need(info["start"]==2001000 and info["n"]==16,"wrong validation split")
    allq=[json.loads(l) for l in (folder/"queries.jsonl").read_text(encoding="utf-8-sig").splitlines()]
    ix=np.linspace(0,len(allq)-1,num=24,dtype=int).tolist()
    out.mkdir(exist_ok=False,parents=True)
    write(out/"indices.json",ix)
    results={}
    for name in ["v1","v2","v3"]:
        dest=out/("fewshot" if name=="v3" else name);dest.mkdir()
        rows=[]
        with bridge(dest,prompt=name) as call:
            for j,i in enumerate(ix):
                q=allq[i].copy()
                q.update(request_id=j+1,episode="validation")
                reply=call(q,timeout=65)
                need(reply["backend"]=="vllm" and reply["request_id"]==j+1,"bridge mismatch")
                rows.append(reply)
        counts=collections.Counter(x["tag"] for x in rows)
        info=dict(n=len(rows),tags=counts,dominant=max(counts.values())/len(rows),
                  no_pad_hold=sum(allq[i]["pad_distance"]<0 and x["tag"]=="Hold" for i,x in zip(ix,rows)),
                  tokens=sum(x["prompt_tokens"]+x["completion_tokens"] for x in rows))
        print(name,info,flush=True)
        if name=="v3":write(dest/"summary.json",info)
        else:results[name]=info
    winner=min(results,key=lambda name:(results[name]["no_pad_hold"],results[name]["dominant"],results[name]["tokens"]))
    results["choice"]=winner
    write(out/"summary.json",results)
if __name__=="__main__":compare_prompts(Path(sys.argv[1]),Path(sys.argv[2]))
