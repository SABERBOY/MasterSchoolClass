"""Measure a local selector on fixed test queries. No match outcomes are inferred here."""
import grpc, json, subprocess, time, sys, os
from collections import Counter
from pathlib import Path
from contextlib import contextmanager
import urllib.request
from evaluate import ROOT, write, need, np, sha

@contextmanager
def bridge(out,fixture=False,port=18472,prompt='v1',binary=None):
    cmd=[str(binary or ROOT/".tools/bridge.exe"),"-port",str(port),"-prompt",prompt,"-audit",str(out/"rpc.jsonl")]
    if fixture:cmd.append("-fixture")
    with (out/"bridge.txt").open("w") as log:
        p=subprocess.Popen(cmd,stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            with grpc.insecure_channel(f"127.0.0.1:{port}") as ch:
                grpc.channel_ready_future(ch).result(timeout=10)
                need(p.poll() is None,"gRPC port in use")
                yield ch.unary_unary("/lab.Selector/Select",request_serializer=lambda x:json.dumps(x).encode(),response_deserializer=json.loads)
        finally:
            if p.poll() is None:p.terminate()
            p.wait(10)

def query(i):
    # Synthetic diagnostic states, deliberately not true match results.
    a,b,d,p,s,c=[(500,500,19,4,0,3),(320,360,6,1,-25,2),(143,380,3,4,-50,1),
                 (420,248,8,4,30,-1),(240,238,10,2,5,-2),(300,390,6,-1,-12,-1)][i%6]
    return dict(episode="hardware",request_id=i+1,snapshot_tick=(i%40)*5,blue_hp=a,red_hp=b,
                blue_alive=(a+99)//100,red_alive=(b+99)//100,distance=d,pad_distance=p,
                history=True,hp_swing=s,closing=c,active="Push")

def run(out,n=24):
    out.mkdir(exist_ok=False,parents=True)
    def gpu():
        return subprocess.check_output(["nvidia-smi","--query-gpu=name,driver_version,memory.total,memory.free,utilization.gpu","--format=csv"]).decode().strip()
    version=json.load(urllib.request.urlopen("http://127.0.0.1:18471/version",timeout=5))
    info=dict(vllm_version=version,host="Windows community build",before=gpu(),warmup=2,
              model="Qwen/Qwen2.5-7B-Instruct-AWQ",revision="b25037543e9394b818fdfca67ab2a00ecc7dd641",
              config_sha256=sha(ROOT/"experiment/vllm.ps1"),bridge_sha256=sha(ROOT/".tools/bridge.exe"),
              server=dict(cpu_offload_gb=4,dtype="float16",attention="TRITON_ATTN",kv_bytes=134217728,max_len=1024,seed=17),
              note="Synthetic observations. Single outstanding request, no prompt caching. Includes local RPC. Not win-rate observations.")
    rows=[]
    with bridge(out) as call, (out/"calls.jsonl").open("x") as raw:
        for i in range(2+n):
            q=query(i)
            t=time.perf_counter_ns()
            try:
                reply=call(q,timeout=65)
            except grpc.RpcError as e:
                print("failed",e)
                raw.write(json.dumps({"q":q,"error":str(e)})+"\n")
                raise
            ms=(time.perf_counter_ns()-t)/1e6
            need(reply["backend"]=="vllm" and reply["request_id"]==q["request_id"] and reply["snapshot_tick"]==q["snapshot_tick"],"bad reply")
            row=dict(reply,wall_ms=ms,warmup=i<2)
            raw.write(json.dumps(row)+"\n");raw.flush()
            if i>=2:rows.append(row)
            print(i,reply["tag"],round(ms,2),reply["prompt_tokens"],reply["completion_tokens"],flush=True)
    info.update(after=gpu(),n=n,counts=Counter(x["tag"] for x in rows),
                prompt_tokens=sum(x["prompt_tokens"] for x in rows),
                completion_tokens=sum(x["completion_tokens"] for x in rows))
    for key in ["wall_ms","inference_ms"]:
        values=[x[key] for x in rows]
        info[key]=dict(zip(["min","p50","p95","max"],np.quantile(values,[0,.5,.95,1],method="inverted_cdf")))
    info["within_ms"]={str(k):sum(x["wall_ms"]<=k for x in rows) for k in (500,1500,3000)}
    write(out/"summary.json",info)
    print(info)

if __name__=="__main__":run(Path(sys.argv[1]))
