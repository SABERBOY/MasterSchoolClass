"""Paired presentation-order stress. Same priority labels, vocabulary, schema and token budget."""
from pathlib import Path
import json,re,time,sys,random,urllib.request,collections,csv
from synthesis import tasks, DESC, dump, request
from verify import parse, check_one, jsonschema, run, expected, VALS

def prompt(t,ordered):
    body=request(t,"schema")
    user=body["messages"][1]
    rng=random.Random(60613+t["id"])
    numbers=sorted(rng.sample(range(10,100),len(t["order"])))
    items=[(n,DESC[i]) for n,i in zip(numbers,t["order"])]
    if not ordered:
        rng.shuffle(items)
        if items==sorted(items):items.reverse()
    user["content"]="Game behavior. Use ascending priority numbers. The smallest number wins first.\n"+"\n".join(f"Priority {n}. {rule}." for n,rule in items)
    return body

def compare(out):
    out.mkdir(exist_ok=True,parents=True)
    rows=[]
    for t in tasks():
        for arm in (["ordered","shuffled"] if t["id"]%2 else ["shuffled","ordered"]):
            body=prompt(t,arm=="ordered")
            key=f"{t['id']:02d}-{arm}"
            raw=out/(key+".json")
            if not raw.exists():
                req=urllib.request.Request("http://127.0.0.1:18471/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
                start=time.perf_counter()
                response=json.load(urllib.request.urlopen(req,timeout=120))
                dump(raw,dict(request=body,response=response,wall_s=time.perf_counter()-start))
            doc=json.loads(raw.read_text(encoding="utf-8"))
            if doc["request"]!=body:raise ValueError("changed prompt")
            r=doc["response"];msg=r["choices"][0]
            x=dict(task=t["id"],arm=arm,finish=msg["finish_reason"],tokens=r["usage"]["total_tokens"],seconds=doc["wall_s"],
                   syntax=0,raw_pass=0,pruned_pass=0,final_pass=0,before=None,after=None,final_nodes=None,edits=0)
            try:tree=parse(msg["message"]["content"])
            except (ValueError,jsonschema.ValidationError):pass
            else:
                rec=check_one(t,tree,out/key)
                x.update(syntax=1,raw_pass=int(all(rec["raw_checks"].values())),pruned_pass=int(all(rec["pruned_checks"].values())),
                         final_pass=int(all(rec["final_checks"].values())),before=rec["n_before"],after=rec["n_after"],final_nodes=rec["n_final"],edits=len(rec["repairs"]))
            rows.append(x)
            print(key,x["syntax"],x["raw_pass"],x["final_pass"],flush=True)
    with (out/"summary.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader();w.writerows(rows)
    report={}
    for arm in ["ordered","shuffled"]:
        report[arm]={k:sum((t[k] or 0) for t in rows if t["arm"]==arm) for k in ["syntax","raw_pass","pruned_pass","final_pass","before","after","final_nodes","edits","tokens"]}
    for field in ["raw_pass","final_pass"]:
        pairs={(r["task"],r["arm"]):r[field] for r in rows}
        report[field]=collections.Counter(f"{pairs[i,'ordered']}{pairs[i,'shuffled']}" for i in range(1,26))
    dump(out/"totals.json",report)
    print(report)
def fencing(source,output):
    rows=[]
    for task in tasks():
        obj=json.loads((source/f"{task['id']:02d}-free.json").read_text(encoding="utf-8"))["response"]["choices"][0]
        s=obj["message"]["content"].strip()
        match=re.fullmatch(r'[\x60]{3}(?:json)?\s*([\s\S]*?)\s*[\x60]{3}',s)
        x=dict(task=task["id"],finish=obj["finish_reason"],fenced=int(bool(match)),json=0,schema=0,correct=0)
        if match:s=match.group(1)
        try:
            json.loads(s);x["json"]=1
            parsed=parse(s);x["schema"]=1
            x["correct"]=int(all(run(parsed,v)==expected(task,v) for v in VALS))
        except (ValueError,jsonschema.ValidationError):pass
        rows.append(x)
    dump(output,dict(rows=rows,totals={k:sum(t[k] for t in rows) for k in ["fenced","json","schema","correct"]}))

if __name__=="__main__":
    if sys.argv[1]=="fences":fencing(Path(sys.argv[2]),Path(sys.argv[3]))
    else:compare(Path(sys.argv[1]))
