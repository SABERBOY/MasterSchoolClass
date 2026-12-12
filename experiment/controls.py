"""Rule-only precision and event schedule controls. Same actors, separate from all LLM runs."""
from pathlib import Path
import sys,json,collections,argparse,statistics
from evaluate import ROOT,read,launch,write,OPP,interval,np,need
from diagnostics import SEEDS,model
from analyze_online import save_table

VARIANTS=dict(native="native",rounded="native",shared="native",event="shared",delay5="event",delay15="event",delay30="event")
def rounded_rule(q,decimals):
    blue,red=q["blue_hp"],q["red_hp"]
    d=round(q["distance"],decimals);p=round(q["pad_distance"],decimals)
    if blue*100<red*65 and d<5:return "Retreat"
    if d>10 or blue>red+70:return "Push"
    if 0<=p<3.6:return "Hold"
    if d<5:return "Surround"
    return "Flank"

def observed(folder,precision):
    samples=[]
    for f in sorted(folder.glob("seed*/rpc.jsonl")):
        for line in f.read_text(encoding="utf-8-sig").splitlines():
            r=json.loads(line);q=r["query"];answer=r["reply"]["tag"]
            rule=rounded_rule(q,precision)
            samples.append([rule,answer])
    return dict(n=len(samples),agree=sum(a==b for a,b in samples),
        rule=collections.Counter(x[0] for x in samples),model=collections.Counter(x[1] for x in samples),
        pairs=collections.Counter(a+"-"+b for a,b in samples))

def analyze(path):
    R=ROOT/"results";lookup={}
    def index(r):return int(r["capacity"]),int(r["train_seed"]),int(r["scenario"]),r["opponent"]
    for s in SEEDS:
        for x in read(R/f"capacity/s{s}","capacity"):
            if x["group"]=="B3":lookup[index(x)]=x
    data=[r for s in SEEDS for r in read(path/f"seed{s}","controls")]
    rows={(index(r),r["variant"]):r for r in data}
    need(len(rows)==len(data)==5376,"incomplete rule matrix")
    result=[]
    for cap in [4,16]:
        keys=[(cap,s,sc,o) for sc in range(1002000,1002032) for s in SEEDS for o in OPP]
        for k in keys:
            for name in ["digest","result","ticks","blue_hp","red_hp","control"]:
                need(rows[k,"native"][name]==lookup[k][name],"B3 repeat mismatch")
        for var,ref in VARIANTS.items():
            vals=[rows[k,var] for k in keys];base=[rows[k,ref] for k in keys]
            for r in vals:
                need(int(r["issued"])==int(r["accepted"])+int(r["rejected"])+int(r["ended"]),"request ledger")
                need(int(r["startup"])+int(r["fallback"])<=int(r["ticks"]),"fallback clock")
                if not var.startswith("delay"):need(r["rejected"]==r["startup"]==r["fallback"]=="0","native gate")
                if var in ["native","rounded","shared"]:need(int(r["issued"])*5==int(r["ticks"]),"native rate")
            X=np.array([int(r["result"]) for r in vals]);Y=np.array([int(r["result"]) for r in base])
            d=(X==1).astype(int)-(Y==1).astype(int)
            lo,hi=interval(d.reshape(32,-1).mean(axis=1))
            t=lambda k:sum(int(x[k]) for x in vals)
            result.append(dict(capacity=cap,condition=var,reference=ref,n=len(keys),wins=int((X==1).sum()),draws=int((X==0).sum()),
              rate=float((X==1).mean()),delta=float(d.mean()),lower=lo,upper=hi,
              gained=int((d>0).sum()),lost=int((d<0).sum()),changed=sum(x["digest"]!=y["digest"] for x,y in zip(vals,base)),
              issued_per_match=t("issued")/len(keys),rejected=t("rejected"),start_fraction=t("startup")/t("ticks"),fallback_fraction=t("fallback")/t("ticks")))
    return result,observed(R/"network",0)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--audit-only",action="store_true")
    a=p.parse_args()
    theta=json.loads((ROOT/"results/checked/calibration/threshold.json").read_text())["theta"]
    if not a.audit_only:
        for s in SEEDS:
            launch(a.path/f"seed{s}","timing-controls",1002000,32,model(s),["--theta",str(theta)])
    tab,agreement=analyze(a.path)
    if not a.audit_only:
        save_table(a.path/"summary.csv",tab)
        write(a.path/"agreement.json",agreement)
    print(agreement)
    for x in tab:print(x["capacity"],x["condition"],x["wins"],x["draws"],x["gained"],x["lost"],x["changed"])
