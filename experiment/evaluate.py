"""Run isolated Windows players, audit raw paired rows, keep raw and derived data separate."""
import csv, sys, subprocess, argparse, hashlib, json, math, time, gzip, shutil
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OPP=["Aggressive","Evasive","Balanced","Counter"]
POSTURES=["Surround","Push","Flank","Hold","Retreat"]
TESTS=[
    ("Surround","Push","spread",0.04),
    ("Push","Hold","progress",1.0),
    ("Flank","Push","lateral",1.0),
    ("Hold","Push","cover",0.20),
    ("Retreat","Hold","disengage",1.0)
]

def need(cond,msg):
    if not cond: raise ValueError(msg)

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def read(folder,file):
    p=folder/(file+".csv")
    if p.is_file(): f=p.open(encoding="utf-8-sig",newline="")
    else: f=gzip.open(str(p)+".gz","rt",encoding="utf-8-sig",newline="")
    with f:return list(csv.DictReader(f))

def write(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")

def launch(path,job,start,count,actor=None,extra=(),binary=None):
    path=path.resolve()
    need(not path.exists(),f"Refuse to overwrite {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    log=ROOT/"logs"/("-".join(path.parts[-4:])+".log")
    log.parent.mkdir(exist_ok=True)
    binary=binary or ROOT/("build/diagnostic/Probe.exe" if job in ["middle","capacity","replay","timing-controls","consequences"] else "build/Arena.exe")
    cmd=[str(binary),"-batchmode","-nographics","-logFile",str(log),"--out",str(path),
         "--job",job,"--start",str(start),"--count",str(count)]
    if actor:cmd+=["--actor",str(actor.resolve())]
    t=time.perf_counter()
    res=subprocess.run(cmd+list(extra),timeout=1800)
    elapsed=time.perf_counter()-t
    text=log.read_text(encoding="utf-8",errors="replace")
    need(res.returncode==0 and (path/"complete.txt").exists() and "Exception:" not in text,
         f"Player error {res.returncode} see {log}\n{text[-1400:]}")
    info=(path/"complete.txt").read_text(encoding="utf-8-sig").strip().split(",")
    need(info[:3]==[job,str(start),str(count)],"mismatched player completion record")
    parity=[l for l in text.splitlines() if l.startswith("ACTOR_PARITY ")]
    if actor:need(len(parity)==1,"missing parity check")
    meta=dict(job=job,start=start,n=count,seed=int(info[3]),player_seconds=float(info[4]),unity=info[5],
              wall_seconds=elapsed, parity=parity,assembly=sha(binary.parent/(binary.stem+"_Data")/"Managed/Assembly-CSharp.dll"),
              actor=sha(actor) if actor else None)
    write(path/"runtime.json",meta)
    print(path.name,round(elapsed,3),"s",parity,flush=True)
    return meta

def interval(d):
    # Resample scenarios, preserving the four paired opponent rows in each.
    x=np.array(d,dtype=float)
    rng=np.random.default_rng(81321)
    means=rng.choice(x,(4000,len(x)),replace=True).mean(axis=1)
    return list(np.quantile(means,[.025,.975]))

def assess_alignment(path,start=2000000,n=32,save=True):
    data=read(path,"alignment")
    need(len(data)==n*4*5,"incomplete probes")
    need(len(set(x["train_seed"] for x in data))==1,"mixed policies")
    pairs={(int(x["scenario"]),x["opponent"],x["z"]):x for x in data}
    need(len(pairs)==len(data),"duplicate observations")
    ids=[(s,o) for s in range(start,start+n) for o in OPP]
    for s,o in ids:
        need(len({pairs[s,o,z]["first_state"] for z in POSTURES})==1,"state mismatch")
    no_loss=np.array([all(int(pairs[s,o,z].get(k,5))==5 for k in ("blue_live","red_live") for z in POSTURES) for s,o in ids])
    table={}
    for z,ref,metric,cut in TESTS:
        vals=lambda tag:np.array([float(pairs[s,o,tag][metric]) for s,o in ids])
        d=vals(z)-vals(ref)
        need(np.isfinite(d).all(),"invalid metric")
        table[z]=dict(metric=metric,reference=ref,threshold=cut,mean=float(vals(z).mean()),
                      reference_mean=float(vals(ref).mean()),difference=float(d.mean()),
                      positive=float((d>0).mean()),complete_team_difference=float(d[no_loss].mean()),ci95=interval(d.reshape(n,4).mean(axis=1)),
                      by_opponent=dict(zip(OPP,d.reshape(n,4).mean(axis=0))),passed=bool(d.mean()>=cut))
    table["passed"]=all(v["passed"] for v in table.values())
    table["any_casualty_states"]=int((~no_loss).sum())
    table["distinct_first_actions"]=float(np.mean([len({pairs[s,o,z]["first_actions"] for z in POSTURES}) for s,o in ids]))
    if save:write(path/"readout.json",table)
    print("alignment",table["passed"],{k:round(table[k]["difference"],4) for k in POSTURES})
    return table

def audit_base(path,groups,start=1000000,n=32,save=True):
    data=read(path,"matches")
    key=lambda x:(x["group"],int(x["scenario"]),x["opponent"])
    matches={key(x):x for x in data}
    expected={(g,s,o) for g in groups for s in range(start,start+n) for o in OPP}
    need(len(data)==len(expected) and matches.keys()==expected,"missing/duplicate match keys")
    events=defaultdict(list); ticks=defaultdict(list)
    for x in read(path,"switches"):
        need(key(x) in matches,"orphan switch")
        events[key(x)].append(x)
    for x in read(path,"timing"):
        need(key(x) in matches and 0<=float(x["ai_ms"])<1e5,"timing data")
        ticks[key(x)].append(x)
    for (g,s,o),x in matches.items():
        k=key(x)
        t=int(x["ticks"]); steps=t//5
        need(t<=450 and t>0 and t%5==0,"invalid duration")
        need([int(v["tick"]) for v in ticks[k]]==list(range(0,t,5)),"missing ticks")
        b,r=float(x["blue_hp"]),float(x["red_hp"])
        bl,rl=int(x["blue_live"]),int(x["red_live"])
        need(0<=b<=100*bl<=500 and 0<=r<=100*rl<=500 and (bl>0)==(b>0) and (rl>0)==(r>0),"invalid hp")
        v=bl-rl if bl*rl==0 else np.float32(np.float32(b)-np.float32(r))+np.float32(x["control"])
        need(int(np.sign(v))==int(x["result"]),"score mismatch")
        need(t==450 or bl*rl==0,"early stop")
        ev=events[k]
        need(len(ev)==int(x["switches"]) and int(x["first_switch"])==(int(ev[0]["tick"]) if ev else -1),"event count")
        if o in OPP[:2]: need(not ev,"fixed switched")
        if o=="Balanced":
            need(len(ev)<=1 and (t<=100 or ev),"Balanced switch missing")
            for e in ev:
                need(int(e["tick"])<=100 and (e["reason"]=="time" and int(e["tick"])==100 or e["reason"]=="hp" and float(e["red_hp"])<=350),"bad Balanced trigger")
        if o=="Counter":
            last=-40
            for e in ev:
                need(e["reason"]=="two_losses" and int(e["tick"])>=last+40 and int(e["tick"])>=20,"bad Counter trigger")
                last=int(e["tick"])
        need(int(x["releases"])<=int(x["preemptions"])<=int(x["preempt_steps"])<=5*steps,"preemption accounting")
    tab={}
    for g in groups:
        table={}
        for o in OPP+["All"]:
            rows=[x for x in data if x["group"]==g and (x["opponent"]==o or o=="All")]
            times=[float(t["ai_ms"]) for x in rows for t in ticks[key(x)]]
            w=np.array([int(x["result"]) for x in rows])
            ws=sorted(rows,key=lambda x:int(x["scenario"]))
            wins=np.array([int(x["result"])==1 for x in ws]).reshape(n,-1).mean(axis=1)
            table[o]=dict(n=len(rows),win=int(sum(w==1)),draw=int(sum(w==0)),loss=int(sum(w==-1)),
                          win_fraction=float(wins.mean()),ci95=interval(wins),mean_seconds=np.mean([int(x["ticks"])/10 for x in rows]),
                          clock=sum(x["end"]=="clock" for x in rows),changed=sum(int(x["switches"])>0 for x in rows),
                          changes=sum(int(x["switches"]) for x in rows),preemptions=sum(int(x["preemptions"]) for x in rows),
                          releases=sum(int(x["releases"]) for x in rows),ticks=len(times),
                          p50=float(np.quantile(times,.5,method="inverted_cdf")),p99=float(np.quantile(times,.99,method="inverted_cdf")),
                          maximum=max(times))
        tab[g]=table
        print(g,table["All"])
    if save:write(path/"readout.json",tab)
    return tab

def compare(p,q):
    def rows(path):
        return [{k:v for k,v in x.items() if not k.startswith("ai_")} for x in read(path,"matches")]
    need(rows(p)==rows(q) and read(p,"trace")==read(q,"trace") and read(p,"switches")==read(q,"switches"),"different outcomes")
    print("exact same non-timing records",len(rows(p)))
    return len(rows(p))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("path",type=Path)
    p.add_argument("--actor",type=Path)
    p.add_argument("--n",type=int,default=32)
    p.add_argument("--align-only",action="store_true")
    p.add_argument("--repeat",action="store_true")
    p.add_argument("--dev-align",action="store_true")
    a=p.parse_args()
    if a.actor:
        start=1001000 if a.dev_align else 2000000
        launch(a.path/"probe","align",start,a.n,a.actor)
        assess_alignment(a.path/"probe",start,a.n)
    if not a.align_only:
        groups=["B2","B3"] if a.actor else ["B1"]
        for sub in (["base","repeat"] if a.repeat else ["base"]):
            launch(a.path/sub,"base",1000000,a.n,a.actor)
            audit_base(a.path/sub,groups,n=a.n)
        if a.repeat: compare(a.path/"base",a.path/"repeat")

if __name__=="__main__":main()

