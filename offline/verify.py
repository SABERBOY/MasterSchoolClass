"""Compile reactive BT fragments to NuSMV. Check every finite valuation and actual model claims.
Only a failing counterexample permits a local edit. No rewriting the candidate from a reference.
"""
from pathlib import Path
from itertools import product
import argparse, json, csv, hashlib, subprocess, re, shutil
from synthesis import tasks, A, G, SCHEMA, dump
import jsonschema
ROOT=Path(__file__).resolve().parents[1]
EXE=ROOT/".tools/NuSMV-2.7.1-win64/bin/NuSMV.exe"
VALS=[(*v,True) for v in product((False,True),repeat=7)]
PROPS=["total","deadlock_free","safety","retreat_reachable","retreat_required","resume","bounded_progress","task"]
def parse(raw):
    def unique(pairs):
        v=dict(pairs)
        if len(v)!=len(pairs):raise ValueError("duplicate property")
        return v
    obj=json.loads(raw,object_pairs_hook=unique)
    jsonschema.validate(obj,SCHEMA)
    return [(G.index(s.split(":")[0]),A.index(s.split(":")[1])) for s in obj["bt"]]

def labels(tree):return [G[g]+":"+A[a] for g,a in tree]
def count(tree):return 1+3*len(tree)
def run(tree,v):return next((a for g,a in tree if v[g]),8)
def expected(t,v):return next(i for i in t["order"] if v[i])
def prune(tree):
    # An earlier occurrence of the same Boolean guard always succeeds first.
    seen=set();out=[]
    for g,a in tree:
        if g not in seen:out.append((g,a));seen.add(g)
        if g==7:break
    return out

def compile_smv(t,tree):
    # Inputs are nondeterministic at every step, even mutually infeasible combinations.
    # act is the first matching action; selected controls an explicit next-step receipt.
    name=lambda i:"a"+str(i)
    guard=lambda i:"g"+str(i) if i!=7 else "TRUE"
    def selector(rs):
        lines=[]
        for g,a in rs:
            lines.append(f"    {guard(g)} : {name(a)};")
            if g==7:break
        else:lines.append("    TRUE : a8;")
        return "case\n"+"\n".join(lines)+"\n  esac"
    return ("MODULE main\nVAR\n"+"".join(f"  g{i} : boolean;\n" for i in range(7))+
        "  receipt : boolean;\n  previous : {"+", ".join(name(i) for i in range(9))+"};\n"+
        "DEFINE\n  act := "+selector(tree)+";\n  want := "+selector([(i,i) for i in t["order"]])+";\n"+
        "ASSIGN\n  init(receipt) := FALSE;\n  next(receipt) := act != a8;\n"+
        "  init(previous) := a8;\n  next(previous) := act;\n"+
        "CTLSPEC AG (act != a8)\n"+
        "CTLSPEC AG EX TRUE\n"+
        "CTLSPEC AG ((g0 -> act = a0) & (act = a1 -> (!g0 & g1)) & (act = a2 -> (!g0 & !g1 & g2)))\n"+
        "CTLSPEC EF (!g0 & g1 & act = a1)\n"+
        "CTLSPEC AG ((!g0 & g1) -> (act = a1 & AX previous = a1))\n"+
        "CTLSPEC AG ((!g0 & !g1 & g2) -> act = a2)\n"+
        "CTLSPEC AG (!g0 -> AX receipt)\n"+
        "CTLSPEC AG (act = want)\n")
def verify(t,tree,base):
    src=compile_smv(t,tree)
    p=base.with_suffix(".smv")
    p.write_text(src,encoding="ascii")
    res=subprocess.run([str(EXE),"-ctt",p.name],cwd=p.parent,capture_output=True,text=True,timeout=25)
    raw=res.stdout+"\n"+res.stderr
    base.with_suffix(".txt").write_text(raw,encoding="utf-8")
    return parse_output(t,tree,raw,res.returncode),raw

def parse_output(t,tree,raw,returncode=0):
    # NuSMV reorders CTL properties. Identify the normalized formula, never the output position.
    keys=["AGact!=a8","AGEXTRUE","AGg0->act=a0&act=a1->!g0&g1&act=a2->!g0&!g1&g2",
          "EF!g0&g1&act=a1","AG!g0&g1->act=a1&AXprevious=a1","AG!g0&!g1&g2->act=a2",
          "AG!g0->AXreceipt","AGact=want"]
    verdicts=re.findall(r"^-- specification (.*?) is (true|false)\s*$",raw,re.M)
    by_formula={re.sub(r"[\s()]","",k):v=="true" for k,v in verdicts}
    if returncode or len(verdicts)!=len(PROPS) or set(by_formula)!=set(keys) or "transition relation is total" not in raw.lower():
        raise RuntimeError(str(by_formula)+"\n"+raw[-800:])
    checks={k:by_formula[f] for k,f in zip(PROPS,keys)}
    if checks["task"]!=all(run(tree,v)==expected(t,v) for v in VALS):
        raise ValueError("NuSMV and Python differ")
    return checks

def counterexample(t,tree,raw):
    # Read only real state assignments emitted by NuSMV. Fill omitted don't-care bits
    # only if a concrete valuation is a mismatch in the independent evaluator.
    for trace in raw.split("Trace Type: Counterexample")[1:]:
        variables={}
        for block in re.split(r"-> State: [\d.]+ <-",trace)[1:]:
            variables.update({int(k):a=="TRUE" for k,a in re.findall(r"\bg(\d) = (TRUE|FALSE)",block)})
            if len(variables)==7:
                v=tuple(variables[j] for j in range(7))+(True,)
                if run(tree,v)!=expected(t,v):return v
    return None

def repair(t,tree,v):
    # One intervention per failing trace: move, correct or insert its winning guard.
    want=expected(t,v)
    pos=next((j for j,(g,a) in enumerate(tree) if v[g]),len(tree))
    new=[r for r in tree if r[0]!=want]
    new.insert(pos,(want,want))
    return prune(new)

def check_one(t,tree,root):
    root.mkdir(parents=True,exist_ok=True)
    pruned=prune(tree)
    trace=[[int(x) for x in v[:7]]+[run(tree,v),run(pruned,v),expected(t,v)] for v in VALS]
    if not all(r[-3]==r[-2] for r in trace):raise AssertionError("pruning changed behavior")
    dump(root/"paired.json",trace)
    rec=dict(raw=labels(tree),pruned=labels(pruned),n_before=count(tree),n_after=count(pruned),valuations=len(trace),repairs=[])
    rawchecks,_=verify(t,tree,root/"raw")
    rec["raw_checks"]=rawchecks
    curr=pruned
    for step in range(3):
        checks,report=verify(t,curr,root/f"pass{step}")
        if step==0:rec["pruned_checks"]=checks
        if all(checks.values()) or step==2:break
        v=counterexample(t,curr,report)
        if v is None:break
        edited=repair(t,curr,v)
        rec["repairs"].append(dict(witness=list(v),actual=run(curr,v),expected=expected(t,v),edited=labels(edited)))
        if curr==edited:break
        curr=edited
    rec.update(final=labels(curr),final_checks=checks,n_final=count(curr))
    dump(root/"verification.json",rec)
    return rec

def benchmark(folder,output):
    output.mkdir(parents=True,exist_ok=False)
    records=[]
    for t in tasks():
        for arm in ("free","schema"):
            name=f"{t['id']:02d}-{arm}"
            doc=json.loads((folder/(name+".json")).read_text(encoding="utf-8"))
            x=doc["response"]
            row=dict(task=t["id"],arm=arm,syntax=0,raw_pass=0,pruned_pass=0,repaired_pass=0,
                     nodes_before=None,nodes_pruned=None,nodes_final=None,edits=0,trace_n=0,
                     finish=x["choices"][0]["finish_reason"],tokens=x["usage"]["total_tokens"],seconds=doc["wall_s"])
            records.append(row)
            try:tree=parse(x["choices"][0]["message"]["content"])
            except (ValueError,jsonschema.ValidationError):continue
            rec=check_one(t,tree,output/name)
            row.update(syntax=1,raw_pass=int(all(rec["raw_checks"].values())),pruned_pass=int(all(rec["pruned_checks"].values())),
                       repaired_pass=int(all(rec["final_checks"].values())),nodes_before=rec["n_before"],
                       nodes_pruned=rec["n_after"],nodes_final=rec["n_final"],edits=len(rec["repairs"]),trace_n=rec["valuations"])
    with (output/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    totals={}
    for arm in ("free","schema"):
        part=[r for r in records if r["arm"]==arm]
        totals[arm]={k:sum((r[k] or 0) for r in part) for k in ("syntax","raw_pass","pruned_pass","repaired_pass","tokens","seconds","edits","trace_n","nodes_before","nodes_pruned","nodes_final")}
        totals[arm]["n"]=len(part)
    dump(output/"totals.json",totals)
    print(totals)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--one",action="store_true")
    a=p.parse_args()
    if a.one:
        obj=json.loads((a.folder/"01-schema.json").read_text(encoding="utf-8"))
        tree=parse(obj["response"]["choices"][0]["message"]["content"])
        print(check_one(tasks()[0],tree,a.out/"canonical"))
        print(check_one(tasks()[0],[(0,0),(2,2),(2,6),(1,1),*tree[3:],(3,3)],a.out/"mutant"))
    else:benchmark(a.folder,a.out)
