"""Unmodified model decisions, including the no-cover negative controls."""
from common import *
from hardware import bridge,query
from selector import states as pilot_states, q1
import time,urllib.request
BRIDGE=ROOT/".tools/bridge-study.exe"
if not BRIDGE.is_file() and (ROOT/"build/bridge/bridge-study.exe").is_file():
    BRIDGE=ROOT/"build/bridge/bridge-study.exe"
REBUILT="1186d3c65101ae54b63d091c78567c40381a7b71ccac3badc4cc8c1b5263b4d1"
if os.environ.get("LAB_REBUILT_BRIDGE"):
    BRIDGE=Path(os.environ["LAB_REBUILT_BRIDGE"]).resolve()
    require_equal(sha(BRIDGE),REBUILT,"reproducible bridge")
def check_bridge(digest):
    locked=load(E/"B9/val/plan.json")["bridge"]
    need(digest==locked or (os.environ.get("LAB_REBUILT_BRIDGE") and digest==REBUILT),"unknown model bridge")
CODES={"v7h":list("围进侧守退"),"v7a":list("ABCDE"),"v7n":list("12345"),"v7e":POSTURES}
SCREEN=("v3","v6d","v7h","v7a","v7n","v7e")
CODES.update(v8c=CODES["v7h"],v8a=CODES["v7a"],v8d=CODES["v7h"])
def synthetic():
    return [dict(episode="calibration",request_id=i+1,snapshot_tick=20,blue_hp=a,red_hp=b,blue_alive=c,red_alive=d,
        distance=e,pad_distance=f,hp_swing=g,closing=h,history=True,active="Push") for i,(a,b,c,d,e,f,g,h,_) in enumerate(load(ROOT/"results/screen/cases.json"))]

def inputs(data,mode="pairs"):
    out=[]
    order=sorted(range(len(data)),key=lambda i:(data[i]["pad_distance"] if data[i]["pad_distance"]>=0 else 1000,i))[:16]
    def add(q,h,pad):
        out.append(dict(q,episode="validation",request_id=len(out)+1,history=h,distance=q1(q["distance"]),
                    pad_distance=q1(pad),closing=q1(q["closing"]) if h else 0,hp_swing=q["hp_swing"] if h else 0))
    for i,q in enumerate(data):
        for h in ([i%2==0,i%2!=0] if mode=="pairs" else [True]):add(q,h,q["pad_distance"])
    if mode=="pairs":
        for k in order:add(data[k],True,-1)
    return out,order

def gpu():
    return subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version,memory.total,memory.free,utilization.gpu","--format=csv"]).decode().strip()

def issue(out,v,qs):
    out.mkdir(exist_ok=False,parents=True)
    t=time.perf_counter()
    write(out/"protocol.json",dict(version=v,n=len(qs),bridge=sha(BRIDGE),gpu=gpu()))
    wall=[]
    with bridge(out,prompt=v,binary=BRIDGE,port=18473) as call:
        for j,q in enumerate(qs):
            t0=time.perf_counter()
            r=call(q,timeout=65)
            wall.append((time.perf_counter()-t0)*1000)
            need(r["backend"]=="vllm" and r["tag"] in POSTURES and all(q[k]==r[k] for k in ("episode","request_id","snapshot_tick")),"routing")
            if j%48==47:print(out.name,j+1,round(time.perf_counter()-t,2),flush=True)
    write(out/"clock.json",dict(elapsed=time.perf_counter()-t,roundtrip_ms=wall,gpu=gpu()))
    print(out,round(time.perf_counter()-t,2),flush=True)

def config(folder,begin):
    folder.mkdir(parents=True,exist_ok=False)
    if not (ROOT/"build/Arena.exe").is_file():
        launch(folder/"states","calibrate",begin,16,ROOT/"results/ppo17/policy.bin",binary=BIN)
    ids,data=pilot_states(folder/"states",begin)
    info=dict(first=begin,indices=ids,no_cover=inputs(data)[1],
         weights="Qwen/Qwen2.5-7B-Instruct-AWQ",revision="b25037543e9394b818fdfca67ab2a00ecc7dd641",
         served="lab-qwen",version=json.load(urllib.request.urlopen("http://127.0.0.1:18471/version",timeout=4)),
         server=sha(ROOT/"experiment/vllm.ps1"),offload=0,gpu=gpu(),bridge=sha(BRIDGE))
    write(folder/"plan.json",info)
    return data

def screening(folder,variants=SCREEN,begin=2004000):
    data=config(folder,begin)
    issue(folder/"warm","v3",[query(0),query(1)])
    for v in variants:issue(folder/"synth"/v,v,synthetic())
    for v in variants:issue(folder/"pairs"/v,v,inputs(data)[0])

def validation(folder,selected,begin=2004100):
    data=config(folder,begin)
    issue(folder/"warm","v3",[query(0),query(1)])
    for v in ["v3",selected]:issue(folder/"pairs"/v,v,inputs(data)[0])
    issue(folder/"reverse",selected+"-reverse",inputs(data,"history")[0])
    issue(folder/"repeat",selected,inputs(data,"history")[0])

if __name__=="__main__":
    folder=Path(sys.argv[1])
    if len(sys.argv)==2:screening(folder)
    else:
        selected=load(Path(sys.argv[2]))["selected"]
        need(selected,"no passed candidate")
        validation(folder,selected)
