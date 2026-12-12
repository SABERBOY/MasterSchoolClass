"""25 bounded tactical specifications, sent in alternating order to the same local model."""
from pathlib import Path
import argparse, hashlib, itertools, json, sys, time, urllib.request, urllib.error
import jsonschema
G=["absent","urgent","policy","covered","near","far","weak","always"]
A=["Idle","Escape","Micro","Guard","Seek","Advance","Back","Wait"]
DESC=["inactive or missing opponent","low HP emergency","learned movement available",
      "protected within range","usable nearby pad","opponent outside preferred distance","weak with close rival","otherwise"]
VOCAB=[g+":"+a for g in G for a in A]
SCHEMA={"type":"object","properties":{"bt":{"type":"array","minItems":1,"maxItems":12,"items":{"type":"string","enum":VOCAB}}},
        "required":["bt"],"additionalProperties":False}

def tasks():
    # Four context rules. Never use both far and weak as the only two priorities.
    orders=[(3,4,5,6)]
    for size in (1,2,3,4):
        for subset in itertools.permutations(range(3,7),size):
            if subset not in orders and not (5 in subset and 6 in subset and subset.index(5)>subset.index(6)):
                orders.append(subset)
    assert len(orders)>=25
    return [{"id":k,"order":[0,1,2,*order,7],"scope":"reactive_priority"} for k,order in enumerate(orders[:25],1)]

def messages(task):
    system=("Compile a game NPC behavior tree. Return only a JSON object with sole field bt. "
            "bt is an ordered array of strings, each string formatted guard:Action. "
            "Each is one reactive Sequence(condition, action) under a first-success Selector. No cursor memory. "
            "Example format only: {\"bt\":[\"always:Wait\"]}. Vocabulary: "+
            "; ".join(f"{g} ({d}) pairs with {a}" for g,d,a in zip(G,DESC,A))+
            ". Use only specified checks, once each, in the exact requested priority order. No markdown.")
    user="Game behavior, highest priority first: "+" then ".join(DESC[i] for i in task["order"])+"."
    return [{"role":"system","content":system},{"role":"user","content":user}]

def request(task,mode):
    return dict(model="lab-qwen",messages=messages(task),seed=17,temperature=0,max_tokens=140,
                **({"structured_outputs":{"json":SCHEMA}} if mode=="schema" else {}))

def dump(p,obj):
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def generate(out,limit=25):
    out.mkdir(parents=True,exist_ok=True)
    plan=tasks()
    for name,obj in [("tasks",plan),("schema",SCHEMA)]:
        p=out/(name+".json")
        if p.exists():assert json.loads(p.read_text())==obj
        else: dump(p,obj)
    for t in plan[:limit]:
        for mode in (("schema","free") if t["id"]%2 else ("free","schema")):
            name=f"{t['id']:02d}-{mode}"
            file=out/(name+".json")
            body=request(t,mode)
            if file.exists():
                if json.loads(file.read_text(encoding="utf-8"))["request"]!=body:raise RuntimeError("prompt changed: use a new directory")
                continue
            req=urllib.request.Request("http://127.0.0.1:18471/v1/chat/completions",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            start=time.perf_counter()
            try:
                reply=json.load(urllib.request.urlopen(req,timeout=150))
            except urllib.error.HTTPError as e:
                print(e.read().decode()[:1000],flush=True);raise
            record=dict(task=t["id"],mode=mode,request=body,response=reply,wall_s=time.perf_counter()-start)
            temp=file.with_suffix(".tmp")
            dump(temp,record);temp.rename(file)
            text=reply["choices"][0]["message"]["content"]
            print(name,round(record["wall_s"],1),repr(text[:200]),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path);p.add_argument("--limit",type=int,default=25)
    a=p.parse_args();generate(a.out,a.limit)
