"""Acceptance on a fresh local player. No GPU model, no output overwrite."""
import argparse,datetime,json,sys
from pathlib import Path
from evaluate import ROOT, read,write,launch,compare,need,sha
from check import audit_tree
from diagnostics import model,SEEDS
from online import run
from analyze_online import audit

def check(out):
    out=out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    base=ROOT/"results/checked"
    tests=out/"audit"
    info=launch(tests,"audit",1000000,1)
    audit_tree(tests)
    assertions=(tests/"assertions.txt").read_text().splitlines()
    need(len(assertions)>=25 and all(s.startswith("PASS") for s in assertions),"runtime assertions")
    matches=0;probes=0
    parity={}
    for seed in [0,*SEEDS]:
        root=(f"ppo{seed}" if seed else "B1")
        output=out/root
        m=launch(output/"base","base",1000000,32,model(seed))
        need(m["assembly"]==info["assembly"],"binary was rebuilt during checks")
        matches+=compare(base/root/"base",output/"base")
        if not seed:continue
        parity[seed]=m["parity"]
        launch(output/"probe","align",2000000,32,model(seed))
        first=read(base/root/"probe","alignment");second=read(output/"probe","alignment")
        need(first==second and len(first)==640,"initial posture probe changed")
        probes+=len(first)
    run(out/"transport",[17],opponents="Balanced",fixture=True)
    fixture=out/"transport/seed17"
    observed=audit(fixture)[0]
    prev=audit(ROOT/"results/transport/fixture")[0]
    def drop_time(m):return {k:v for k,v in m.items() if k not in ("wall_ms","ai_p99_ms")}
    need([drop_time(m) for m in observed]==[drop_time(m) for m in prev],"fixture episodes differ")
    def calls(p):return [{k:v for k,v in r.items() if k!="inference_ms"} for r in read(p/"unit","calls")]
    need(calls(fixture)==calls(ROOT/"results/transport/fixture"),"gRPC routing changed")
    facts=dict(unity=info["unity"],assembly=info["assembly"],assertions=len(assertions),
        guard_cases=len(read(tests,"cases")),matches=matches,probes=probes,parity=parity,
        fixture_matches=len(observed),fixture_requests=len(calls(fixture)))
    write(out/"acceptance.json",facts)
    print(facts)
    return facts

if __name__=="__main__":
    opt=argparse.ArgumentParser()
    opt.add_argument("--out",type=Path,default=ROOT/"runs"/("confirm-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
    check(opt.parse_args().out)
