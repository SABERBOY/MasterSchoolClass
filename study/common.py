"""Local reproducible simulations. Paths always resolve relative to this project."""
from __future__ import annotations
from collections import Counter,defaultdict
import csv, hashlib, itertools, gzip, json, math, os, shutil, subprocess, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"experiment"))
# The historical pilot has a module called online.py as well. Prefer this study
# even when a test harness imports common before the other experiment modules.
sys.path.insert(0,str(ROOT/"study"))
from evaluate import OPP, POSTURES, launch, need, np, read, sha, write
from activation import Scene, invalid, PADS
SEEDS=(17,43,97)
LAGS=(5,15,30)
ARMS=("Legacy","Bound","Receipt","Full","Watch","A1","A3")
PROFILES=("base","thin")
SCRIPTS=("Push","Hold","Cycle")
BIN=ROOT/"build/study/Study.exe"
E=ROOT/"evidence"

def play(out,job,start,n,seed,*,binary=BIN,**kw):
    args=[str(x) for k,v in kw.items() for x in ("--"+k,v)]
    return launch(out,"study-"+job,start,n,ROOT/f"results/ppo{seed}/policy.bin",args,binary)

def threads(fun,jobs=SEEDS,n=3):
    with ThreadPoolExecutor(max_workers=n) as pool:return list(pool.map(fun,jobs))

def table(file,rows):
    rows=list(rows)
    need(len(rows)>0,"empty output "+str(file))
    file.parent.mkdir(parents=True,exist_ok=True)
    with file.open("w",encoding="utf8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)

def raw(file):
    if file.is_file():return file.open("rt",encoding="utf-8-sig",newline="")
    return gzip.open(str(file)+".gz","rt",encoding="utf-8-sig",newline="")

def records(folder,name):
    with raw(folder/(name+".csv")) as f:yield from csv.DictReader(f)

def lines(file):
    with raw(file) as f:return [json.loads(l) for l in f if l.strip()]

def load(file):
    with raw(file) as f:return json.load(f)

def normhash(file):
    h=hashlib.sha256()
    with raw(file) as f:
        for line in f:h.update(line.replace("\r\n","\n").encode())
    return h.hexdigest()

def compress(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    with raw(src) as f, dst.open("xb") as out,gzip.GzipFile(filename="",fileobj=out,mode="wb",compresslevel=6,mtime=0) as z:
        for line in f:z.write(line.replace("\r\n","\n").encode())

def archive(src,dst,extras=()):
    dst.mkdir(parents=True,exist_ok=False)
    for f in sorted(src.iterdir()):
        if not f.is_file():continue
        if f.suffix in (".csv",".jsonl") and f.stat().st_size>400000:
            compress(f,dst/(f.name+".gz"))
        elif f.suffix in (".json",".csv",".jsonl",".txt") or f.name in extras:
            (dst/f.name).write_text(f.read_text(encoding="utf-8-sig"),encoding="utf8",newline="\n")

def compare(a,b,names):
    out={}
    for k in names:
        f=k+".csv"
        x=normhash(a/f)
        need(x==normhash(b/f),f"replay mismatch: {b}/{f}")
        out[k]=x
    return out

def current(s,z):
    if z=="Hold":return "" if s.pad!=-1 else "cover"
    if z in ("Push","Surround","Flank") and s.n[1]==0:return "target"
    need(z in POSTURES,"unknown posture")
    return ""

def proportion(n,d):return n/d if d else None
def grouped(rows,cols):
    out=defaultdict(list)
    for r in rows:out[tuple(r[k] for k in cols)].append(r)
    return out
def argform(tags):return ",".join(map(str,tags))
def bins(rows,keys,fn):
    return [dict(**dict(zip(keys,k)),**fn(rs)) for k,rs in grouped(rows,keys).items()]

def rowint(r,keys):
    for k in keys.split():r[k]=int(r[k])
    return r
def require_equal(a,b,who):
    need(a==b,f"{who}: {a!r} != {b!r}")

def player_meta(folder,job,seed,start,n):
    m=load(folder/"runtime.json")
    require_equal((m["job"],m["seed"],m["start"],m["n"],m["actor"]),
        ("study-"+job,seed,start,n,sha(ROOT/f"results/ppo{seed}/policy.bin")),folder)
    need(len(m["parity"])==1 and m["unity"]=="6000.6.4f1","version/actor fidelity")
    fields=(folder/"complete.txt").read_text(encoding="utf-8-sig").strip().split(",")
    require_equal(fields[:4],[m["job"],str(start),str(n),str(seed)],"Unity completion")
    need(len(fields)==6 and fields[-1]==m["unity"] and 0<=float(fields[4])==m["player_seconds"]<=m["wall_seconds"]+.001,"player timing")
    need(1000000<=start<start+n<=1100000 or 2000000<=start<start+n<=2100000,"outside pilot splits")
    line=m["parity"][0]
    need(line.startswith(f"ACTOR_PARITY seed={seed} n=256 max_logit_delta=") and 0<=float(line.split("=")[-1])<.0001,"policy check")
    return m
