"""Replay all AST and repair checks without inference. Optionally invoke NuSMV afresh."""
from collections import Counter
from pathlib import Path
import sys, json, tempfile
from evaluate import ROOT, need, read
sys.path.insert(0,str(ROOT/"offline"))
import verify as v
from synthesis import request, tasks, SCHEMA
from order import prompt
from stress import faults

R=ROOT/"results"
def obj(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def case(task,tree,d,recheck):
    full=d.is_dir()
    r=obj(d/"verification.json" if full else d.with_suffix(".json"))
    pruned=v.prune(tree)
    need(v.labels(tree)==r["raw"] and v.labels(pruned)==r["pruned"],f"bad initial program {d}")
    need(r["n_before"]==v.count(tree) and r["n_after"]==v.count(pruned) and r["valuations"]==128,"node count")
    pairs=[[int(b) for b in x[:7]]+[v.run(tree,x),v.run(pruned,x),v.expected(task,x)] for x in v.VALS]
    need(all(x[-3]==x[-2] for x in pairs),"unfaithful pruning")
    if full:need(pairs==obj(d/"paired.json"),"saved trace")
    def verdict(seq,field,stem):
        checks=r[field]
        need(set(checks)==set(v.PROPS),"missing property")
        need(checks["task"]==all(v.run(seq,x)==v.expected(task,x) for x in v.VALS),f"bad task verdict {d}")
        if full:
            src=(d/(stem+".smv")).read_text(encoding="ascii")
            raw=(d/(stem+".txt")).read_text(encoding="utf-8")
            need(src==v.compile_smv(task,seq),"different finite model")
            need(checks==v.parse_output(task,seq,raw),"NuSMV result changed")
    verdict(tree,"raw_checks","raw")
    verdict(pruned,"pruned_checks","pass0")
    cur=pruned
    need(len(r["repairs"])<=2,"repair budget")
    for step,edit in enumerate(r["repairs"]):
        x=tuple(edit["witness"])
        need(x in v.VALS and edit["actual"]!=edit["expected"] and v.run(cur,x)==edit["actual"] and
             v.expected(task,x)==edit["expected"],"spurious witness")
        if full:
            output=(d/f"pass{step}.txt").read_text(encoding="utf-8")
            need(v.counterexample(task,cur,output)==x,"different witness")
            need((d/f"pass{step}.smv").read_text()==v.compile_smv(task,cur),"repair input")
        cur=v.repair(task,cur,x)
        need(v.labels(cur)==edit["edited"],"different AST edit")
    need(r["final"]==v.labels(cur) and r["n_final"]==v.count(cur),"final mismatch")
    verdict(cur,"final_checks",f"pass{len(r['repairs'])}")
    if recheck:
        with tempfile.TemporaryDirectory(prefix="msc-bt-") as tmp:
            rerun=v.check_one(task,tree,Path(tmp))
            need(rerun==r,f"fresh NuSMV differs {d}")
    return r

def verify_all(recheck=False):
    plan=tasks()
    need(len(plan)==25 and len({tuple(t["order"]) for t in plan})==25,"repeated task")
    results={}
    for mode in ["v1","shuffled","order"]:
        dest=R/f"smv-{mode}"
        source=dest if mode=="order" else R/f"trees-{mode}"
        if mode!="order":
            need(obj(source/"tasks.json")==plan and obj(source/"schema.json")==SCHEMA,"plan divergence")
        arms=["ordered","shuffled"] if mode=="order" else ["free","schema"]
        rows=read(dest,"summary")
        idx={(int(r["task"]),r["arm"]):r for r in rows}
        need(len(idx)==len(rows)==50,"pair shape")
        fields=["syntax","raw_pass","pruned_pass","final_pass","before","after","final_nodes","edits","tokens"] if mode=="order" else [
            "syntax","raw_pass","pruned_pass","repaired_pass","tokens","seconds","edits","trace_n","nodes_before","nodes_pruned","nodes_final"]
        summary={};n=0
        for arm in arms:
            for t in plan:
                key=f"{t['id']:02d}-{arm}"
                doc=obj(source/(key+".json"))
                req=prompt(t,arm=="ordered") if mode=="order" else request(t,arm,mode=="shuffled")
                need(doc["request"]==req,f"wrong model input {key}")
                answer=doc["response"]["choices"][0]
                row=idx[t["id"],arm]
                need(int(row["tokens"])==doc["response"]["usage"]["total_tokens"] and
                    float(row["seconds"])==doc["wall_s"] and row["finish"]==answer["finish_reason"],"inference log")
                try:tree=v.parse(answer["message"]["content"])
                except (ValueError,v.jsonschema.ValidationError):
                    need(all(row[x]=="0" for x in fields[:4]) and not (dest/key).exists(),"mistaken success")
                    continue
                n+=1
                rec=case(t,tree,dest/key,recheck)
                actual=[1]+[int(all(rec[x].values())) for x in ["raw_checks","pruned_checks","final_checks"]]
                need(actual==[int(row[x]) for x in fields[:4]],"bad pass count")
                labels=["before","after","final_nodes"] if mode=="order" else ["nodes_before","nodes_pruned","nodes_final"]
                need([int(row[k]) for k in labels]==[rec["n_before"],rec["n_after"],rec["n_final"]],"wrong node count")
                need(int(row["edits"])==len(rec["repairs"]),"edit count")
            selected=[x for x in rows if x["arm"]==arm]
            summary[arm]={k:sum((float if k=="seconds" else int)(x[k] or 0) for x in selected) for k in fields}
            if mode!="order":summary[arm]["n"]=len(selected)
        if mode=="order":
            for field in ["raw_pass","final_pass"]:
                summary[field]=Counter(idx[i,"ordered"][field]+idx[i,"shuffled"][field] for i in range(1,26))
        need(summary==obj(dest/"totals.json"),"wrong totals")
        results[mode]=dict(responses=50,trees=n,pruning_pairs=n*128)
        print(mode,results[mode],flush=True)
    stress=R/"smv-stress"
    records=read(stress,"summary")
    need(len(records)==125,"stress count")
    idx={(int(x["task"]),x["mutation"]):x for x in records}
    for task in plan:
        gold=[(i,i) for i in task["order"]]
        for mutation,tree in faults(gold):
            label=f"{task['id']:02d}-{mutation}"
            rec=case(task,tree,stress/label,recheck)
            row=idx[task["id"],mutation]
            need(all(rec["raw_checks"].values())==(row["initial"]=="True")==(mutation=="redundant"),"wrong raw stress")
            need(all(rec["final_checks"].values())==(row["final"]=="True")==(mutation!="three_faults"),"wrong final stress")
            need([int(row[k]) for k in ("before","after","edits","trace")]==
                 [rec["n_before"],rec["n_after"],len(rec["repairs"]),128],"mutation record")
    results["stress"]=dict(trees=125,pruning_pairs=16000,negative_detected=100,negative_repaired=75)
    base=R/"smv-controls"
    tree=v.parse(obj(R/"trees-v1/01-schema.json")["response"]["choices"][0]["message"]["content"])
    for name,x in (("canonical",tree),("mutant",[(0,0),(2,2),(2,6),(1,1),*tree[3:],(3,3)])):
        rec=case(plan[0],x,base/name,recheck)
        need(all(rec["final_checks"].values()),name)
    return results

if __name__=="__main__":
    import argparse
    q=argparse.ArgumentParser()
    q.add_argument("--nusmv",action="store_true",help="also rerun the model checker in temporary directories")
    print(verify_all(q.parse_args().nusmv))
