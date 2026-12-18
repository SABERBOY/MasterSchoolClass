"""Audit every phase-two archived inference envelope, counting the request payloads themselves."""
from common import *
import argparse

FIELDS="requests inferences tokens warm_requests warm_inferences warm_tokens".split()
def bill(path):
    stage=path.relative_to(E).parts[0]
    offline=path.name.startswith("items")
    need(offline==(stage in ("I","L")),"unknown inference record")
    batch=path.parent
    totals=Counter()
    if not offline:
        warm=3 if stage=="J" else 2 if stage in ("Loop","D","F","G","H","K","Kdev") else 0
    with raw(batch/("items.jsonl" if offline else "rpc.jsonl")) as f:
        for j,line in enumerate(f):
            r=json.loads(line)
            if offline:
                mark=r["warm"]
                charges=int(r["tag"] in (POSTURES[0],"choose"))
                calls=1
                usage=r["response"]["usage"]
                tokens=usage["total_tokens"]
                require_equal(tokens,usage["prompt_tokens"]+usage["completion_tokens"],"usage")
            else:
                mark=batch.name=="warm" or j<warm
                need(not r["error"] and r["reply"]["backend"]=="vllm","request error")
                charges=1;calls=len(r["wire"]) if isinstance(r["wire"],list) else 1
                require_equal(calls,len(r["reply"].get("probes",[])) or 1,"prompt census")
                tokens=r["reply"]["prompt_tokens"]+r["reply"]["completion_tokens"]
            prefix="warm_" if mark else ""
            totals[prefix+"requests"]+=charges
            totals[prefix+"inferences"]+=calls
            totals[prefix+"tokens"]+=tokens
    return dict(stage=stage,path=path.relative_to(E).as_posix(),interface="Python" if offline else "Go",
                **{k:totals[k] for k in FIELDS})

def sum_cost(group):
    return dict(files=len(group),**{k:sum(r[k] for r in group) for k in FIELDS})

def aggregate(dest):
    files=sorted([f for part in ("items","rpc") for f in E.rglob(part+".jsonl*")
                  if f.name in (part+".jsonl",part+".jsonl.gz")],key=lambda f:f.as_posix())
    receipts=[bill(f) for f in files]
    sequence=["B","B8","B9","Loop","D","E","F","G","H","I","J","Kdev","K","L"]
    receipts.sort(key=lambda r:(sequence.index(r["stage"]),r["path"]))
    groups=bins(receipts,["stage"],sum_cost)
    require_equal([g["stage"] for g in groups],sequence,"stage coverage")
    reports={t["stage"]:rowint(t,"files "+" ".join(FIELDS)) for t in records(E/"Synthesis","rpc_stages")}
    for r in groups[:11]:require_equal(r,reports[r["stage"]],"A–J crosscheck")
    for r in groups[-2:]:
        actual=load(E/r["stage"]/"derived/summary.json")
        require_equal([r[k] for k in FIELDS],[actual[k] for k in FIELDS],r["stage"]+" acquisition")
    require_equal([groups[-3][k] for k in FIELDS],[0,0,0,2,2,546],"stopped startup")
    lines0=[dict(group="A-J",**sum_cost(receipts[:177]))]+[
      dict(group=r["stage"],**{k:r[k] for k in ["files",*FIELDS]}) for r in groups[-3:]]
    total=sum_cost(receipts)
    lines0.append(dict(group="all",**total))
    need(len(files)==286 and sum(x["files"] for x in lines0[:-1])==286,"all inference files")
    need(all(total[k]==sum(x[k] for x in lines0[:-1]) for k in FIELDS),"adding groups")
    dest.mkdir(parents=True,exist_ok=False)
    table(dest/"files.csv",receipts);table(dest/"stages.csv",groups)
    table(dest/"cost.csv",lines0);table(dest/"interface.csv",bins(receipts,["interface"],sum_cost))
    if dest.resolve()!=(E/"Accounting").resolve():
        for file in dest.iterdir():require_equal(normhash(file),normhash(E/"Accounting"/file.name),"cost ledger")
    print("Phase 2 request census PASS",total)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    a=p.parse_args()
    aggregate(a.out)
