"""Network pilot, no synthetic data in model runs. Rolling file flush per match."""
from pathlib import Path
import json,sys,argparse,hashlib
from evaluate import launch,ROOT,need,write,read,sha,OPP
from hardware import bridge

def run(folder,seeds,wall=False,arms=None,opponents=None,fixture=False):
    checked=ROOT/"results/checked"
    admit=json.loads((checked/"admission.json").read_text())
    need(admit["passed"],"actor not aligned")
    theta=json.loads((checked/"calibration/threshold.json").read_text())["theta"]
    cfg=json.loads((ROOT/"results/prompts/fewshot/summary.json").read_text())
    need(cfg["dominant"]<1 and not cfg["no_pad_hold"],"v3 validation failed")
    mode="wall" if wall else "controlled"
    groups=arms or ("Full" if wall else "Full,B4,A1,A2,A3")
    styles=opponents or ("Balanced,Counter" if wall else ",".join(OPP))
    backend="fixture" if fixture else "vllm"
    for s in seeds:
        path=folder/f"seed{s}"
        path.mkdir(parents=True,exist_ok=False)
        plan=dict(seed=s,scenario=1000000,backend=backend,clock=mode,arms=groups.split(","),styles=styles.split(","),
                  theta=theta,prompt="v3",bridge_sha256=sha(ROOT/".tools/bridge.exe"),lags=[-1] if wall else [5,15,30])
        write(path/"plan.json",plan)
        args=["--backend",backend,"--clock",mode,"--arms",groups,"--opponents",styles,"--theta",str(theta)]
        with bridge(path,fixture=fixture,prompt="v3"):
            launch(path/"unit","online",1000000,1,ROOT/f"results/ppo{s}/policy.bin",args)
        rows=read(path/"unit","online")
        need(len(rows)==len(plan["arms"])*len(plan["styles"])*len(plan["lags"]),"incomplete matrix")
        print(s,len(rows),"matches",sum(int(r["issued"]) for r in rows),"requests",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--seeds",type=int,nargs="+",choices=[17,43,97],default=[17,43,97])
    p.add_argument("--wall",action="store_true")
    p.add_argument("--fixture",action="store_true")
    p.add_argument("--opponents")
    p.add_argument("--arms")
    a=p.parse_args()
    run(a.path,a.seeds,a.wall,a.arms,a.opponents,a.fixture)
