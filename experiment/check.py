"""Consolidated admission checks for frozen checkpoints and common tree. No test-split argument."""
from pathlib import Path
import sys, csv, json, hashlib
import numpy as np
from evaluate import ROOT,launch,compare,read,assess_alignment,audit_base,need,write,POSTURES

def audit_tree(path):
    report=json.loads((ROOT/"results/smv-controls/canonical/verification.json").read_text())
    actual=[r["guard"]+":"+r["action"] for r in read(path,"registry")]
    need(actual==report["final"],"branch ordering differs")
    need((path/"tree.sha256").read_text().strip()==hashlib.sha256("|".join(actual).encode()).hexdigest(),"hash mismatch")
    cases=read(path,"cases")
    need(len(cases)==128,"missing branch cases")
    for i,row in enumerate(cases):
        from_act=next(j for j in range(8) if (i|128)&(1<<j))
        need(int(row["mask"])==i and actual[from_act].split(":")[1]==row["selected"],"leaf mismatch")
    print("C# selection table agrees with task 01 on all 128 guard valuations")

def reduce_cal(data,theta):
    vals={}
    for lag in ["5","15","30","all"]:
        rows=[r for r in data if r["lag"]==lag or lag=="all"]
        good=[float(r["drift"]) for r in rows if not r["invalid"]]
        vals[lag]=dict(n=len(rows),valid=len(good),drift_rejected=sum(v>=theta for v in good),
                       invalid=len(rows)-len(good),additional_rejection_fraction=sum(v>=theta for v in good)/len(good),
                       q90=float(np.quantile(good,.90,method="inverted_cdf")))
    return vals

def run(out):
    trained=ROOT/"results"
    launch(out/"audit","audit",1000000,1)
    audit_tree(out/"audit")
    for p in ["base","repeat"]:
        launch(out/"B1"/p,"base",1000000,32)
        audit_base(out/"B1"/p,["B1"])
    compare(out/"B1/base",out/"B1/repeat")
    compare(out/"B1/base",trained/"b1-v1/base")
    print("B1 matched previous version")
    alignment={}
    for seed in [17,43,97]:
        model=trained/f"ppo{seed}"/"policy.bin"
        path=out/f"ppo{seed}"
        launch(path/"probe","align",2000000,32,model)
        alignment[seed]=assess_alignment(path/"probe")
        for folder in ["base","repeat"]:
            launch(path/folder,"base",1000000,32,model)
            audit_base(path/folder,["B2","B3"])
        compare(path/"base",path/"repeat")
    write(out/"admission.json",dict(passed=all(v["passed"] for v in alignment.values()),seeds=alignment))
    if not all(v["passed"] for v in alignment.values()):return
    for i,key in enumerate(["calibration","transfer"]):
        target=out/key
        launch(target,"calibrate",2001000+i*100,16,trained/"ppo17/policy.bin")
        data=read(target,"pairs")
        if i==0:
            q90=reduce_cal(data,1)["all"]["q90"]
            theta=float((np.floor(q90*1000)+1)/1000)
        report=dict(theta=theta,results=reduce_cal(data,theta))
        write(target/"threshold.json",report)
        print(key,report)

if __name__=="__main__":run(Path(sys.argv[1]))
