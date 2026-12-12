"""Deliberate fault injection against every spec. Separate this from natural LLM output."""
from verify import *
import tempfile, sys

def faults(gold):
    # No changes to the original model outputs. One redundant case, four negative controls.
    yield "redundant",[gold[0],gold[0],*gold[1:],gold[1]]
    yield "swap",[gold[0],gold[2],gold[1],*gold[3:]]
    yield "omission",gold[:-1]
    yield "wrong_action", [*gold[:3],(gold[3][0],7),*gold[4:]]
    yield "three_faults",[(0,1),(1,2),(2,0),*gold[3:]]

def stress(output):
    output.mkdir(parents=True,exist_ok=False)
    rows=[]
    with tempfile.TemporaryDirectory(dir=output) as temp:
        for task in tasks():
            gold=[(i,i) for i in task["order"]]
            for kind,bad in faults(gold):
                keep=task["id"]==1
                path=(output if keep else Path(temp))/f"{task['id']:02d}-{kind}"
                r=check_one(task,bad,path)
                row=dict(task=task["id"],mutation=kind,initial=all(r["raw_checks"].values()),final=all(r["final_checks"].values()),
                         before=r["n_before"],after=r["n_after"],edits=len(r["repairs"]),trace=r["valuations"])
                if row["initial"]!=(kind=="redundant"):raise ValueError("negative control not detected")
                if row["final"]!=(kind!="three_faults"):raise ValueError("unexpected bounded repair")
                rows.append(row)
                if not keep:shutil.copy2(path/"verification.json",output/(path.name+".json"))
    with (output/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(len(rows),sum(r["initial"] for r in rows),sum(r["final"] for r in rows),sum(r["trace"] for r in rows))
if __name__=="__main__":stress(Path(sys.argv[1]))

