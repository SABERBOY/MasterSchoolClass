"""Build the local evidence reader. All charts and trajectories are derived from the archive."""
from common import *
from d_collect import schedule
from b_rank_audit import score_set,observations
import argparse, base64

def parse(v):
    if v=="":return None
    if v in ("True","False"):return v=="True"
    try:return int(v)
    except ValueError:
        try:return float(v)
        except ValueError:return v

def unpack(r):
    return {k:v if k in ("actions","emergency","digest","hash","prefix") or k.endswith("_actions") else parse(v) for k,v in r.items()}
def rows(path):return [unpack(r) for r in records(E,path)]
def js(obj):return json.dumps(obj,separators=(",",":"),ensure_ascii=False,allow_nan=False)
def compact(folder):
    states=[None]
    for row in records(folder,"states"):
        need(int(row["sid"])==len(states),"frame")
        states.append([int(row["tick"]),[round(float(v),2) for v in row["pawns"].split()],
                       list(map(int,row["pads"].split())),round(float(row["control"]),3),row["trace"]])
    frames={}
    for (ep,),steps in grouped(records(folder,"steps"),["episode"]).items():
        key=lambda step:states[int(step["pre"])]
        frames[ep]=[key(s)+[s["tag"],s["source"],int(s["owner"]),int(s["micro"]),s["emergency"],s["actions"],s["condition"],s["legacy"],int(s["switched"])] for s in steps]
        frames[ep].append(states[int(steps[-1]["post"])])
    calls=grouped([unpack(r) for r in records(folder,"calls")],["episode"])
    return {r["episode"]:dict(meta=unpack(r),frames=frames[r["episode"]],calls=calls[r["episode"],]) for r in records(folder,"games")}

def example_a():
    base=compact(E/"A/checks/repro")
    alt=compact(E/"AX/same/run/seed17")
    cases=[x for x in rows("AX/derived/same/seed17/first") if x["profile"]=="sameLast" and x["arm"]=="Receipt"]
    options=[dict(scene=c["scene"],loss=c["loss"]) for c in cases]
    need(len(cases)==64 and Counter(x["loss"] for x in cases)==Counter(early=46,during=9,intact=9),"handoffs")
    return dict(prior=load(E/"A/checks/prior.json"),batches=rows("AX/derived/available/profile_arm"),
                causal=rows("A/derived/by_cause"),base=base,alt=alt,options=options)

def example_b():
    path=E/"B9/val"
    _,present,absent,_,_=score_set(path,"v9e",observations(path))
    details=rows("B9/forks/details")
    branches=grouped(rows("B9/forks/first/branches"),["case_id"])
    labels=rows("B9/val-results/cases")
    for i,d in enumerate(details):
        need(i==d["index"]==labels[i]["index"] and len(branches[i,])==6,"case IDs")
        d["answers"]=[]
        for k,x in enumerate((present[i],absent[i])):
            q=x["query"];r=x["reply"];w=x["wire"]
            require_equal(d[("selected_tag","no_history_tag")[k]],r["tag"],"branch")
            d["answers"].append(dict(observation=w[0]["messages"][1]["content"],query=q,ms=r["inference_ms"],
                tokens=r["prompt_tokens"]+r["completion_tokens"],tag=r["tag"],
                scores=[[p["tag"],p["raw"],p["value"]] for p in r["probes"]]))
        d["wording"]=labels[i]["wording"];d["repeat"]=labels[i]["repeat"]
        d["branches"]=[{k:r[k] for k in ["tag","score","first","actions","elapsed","micro"]} for r in branches[i,]]
    return dict(questions=[w["messages"][0]["content"] for w in present[0]["wire"]],validation=load(E/"B9/val-results/decision.json"),
                details=details,loop=rows("Loop/derived/profile_method_arm"),pairs=rows("Loop/derived/paired"))

def example_c():
    return {k:{m:rows(f"C/{k}/derived/{m}") for m in ("eligibility","methods","middle","versus_original","profile_method_opponent")}
            for k in ("screen","confirmation")}

def integration(out):
    derived=E/"D/derived"
    payload={m:rows("D/derived/"+m) for m in ("profile_method_arm","profile_method_arm_lag","profile_method_arm_opponent_lag",
        "native_rates","paired","paired_native","incidence_lag","incidence_lag_opponent","incidence_total","by_scene")}
    payload["totals"]=load(derived/"summary.json")
    (out/"traces").mkdir(exist_ok=True)
    catalog=[];seen=set()
    for idx,spec in enumerate(schedule(),1):
        traces={}
        for kind in ("v9e","script"):
            folder=E/"D"/spec["name"]/kind
            games=compact(folder/"original")
            replies={} if kind=="script" else {(x["query"]["episode"],x["query"]["request_id"]):x for x in lines(folder/"rpc.jsonl")[2:]}
            for ep,item in games.items():
                need(ep not in seen,"ambiguous id")
                seen.add(ep)
                g=item["meta"]
                if kind!="script":
                    for c in item["calls"]:
                        msg=replies.pop((ep,c["id"]));r=msg["reply"]
                        need(r["tag"]==c["tag"],"tag")
                        c["ratings"]=[[p["tag"],p["raw"],round(p["value"],5)] for p in r["probes"]]
                        c["tokens"]=r["prompt_tokens"]+r["completion_tokens"];c["ms"]=r["inference_ms"]
                traces[ep]=item
                catalog.append([ep,idx,g["profile"],g["lag"],g["opponent"],g["seed"],g["scene"],
                                g["arm"] if kind!="script" else g["selector"],g["result"],g["ticks"]])
            need(not replies,"unknown ticket")
        need(len(traces)==168,"block")
        # Each script can be read over file://. Decompression is local in Chrome/Edge.
        raw=js(traces).encode()
        packed=base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode()
        (out/f"traces/block{idx}.js").write_text(f'window.LAB_TRACE[{idx}]="{packed}";\n',encoding="ascii",newline="\n")
    need(len(catalog)==3024,"catalog")
    payload["catalog"]=catalog
    return payload

def build(out,pre=False):
    out.mkdir(parents=True,exist_ok=True)
    if pre:need(out.resolve()!=(ROOT/"phase2").resolve(),"partial staging only")
    data=dict(labels=POSTURES,pads=PADS.tolist(),A=example_a(),B=example_b(),C=example_c(),D=None if pre else integration(out))
    (out/"data.js").write_text("window.LAB="+js(data)+";\n",encoding="utf8",newline="\n")
    if (out.resolve()!=(ROOT/"phase2").resolve()):
        for f in (ROOT/"phase2").iterdir():
            if f.suffix in [".html",".js",".css"] and f.name!="data.js":shutil.copyfile(f,out/f.name)
    print("reader",out,"A",len(data["A"]["alt"]),"B",len(data["B"]["details"]),"C",len(data["C"]["screen"]["eligibility"]),
        "D",len(data["D"]["catalog"]) if data["D"] else "not included")

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",nargs="?",type=Path,default=ROOT/"phase2")
    p.add_argument("--pre",action="store_true")
    a=p.parse_args();build(a.out,a.pre)
