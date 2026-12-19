"""R2. Send actual, independent five-way questions to a fresh local server in an ABBA schedule."""
import concurrent.futures as futures
from contextlib import contextmanager
import hashlib,http.client,json,os,socket,subprocess,threading,time
from time import perf_counter_ns as ns
from last_member import reference
from lab3 import ROOT,D,ArgumentParser,need,load,write,now,require_equal,Path,sys,fresh,lines,grouped
from serve import healthy
from batch3 import signature
from collections import Counter
from datetime import datetime

ORDER="ABBA"
SENDS=('serial','concurrent')
DEST=D/'R2'
PORT=18471
def spec(letter):
    cmd=list(load(D/'apparatus.json')['sessions'][-1]['cmd'])
    require_equal(cmd[:5],['.venv-llm/Scripts/python.exe','-m','vllm.entrypoints.openai.api_server','--model','weights/qwen-awq'],'fixed binary')
    require_equal([cmd[cmd.index(f)+1] for f in ['--host','--port','--max-num-seqs','--max-num-batched-tokens']],
            ['127.0.0.1','18471','1','512'],'original capacity')
    need(letter in ('A','B') and '--no-enable-prefix-caching' in cmd,'service')
    if letter=='B':
        cmd[cmd.index('--max-num-seqs')+1]='5'
        cmd[cmd.index('--max-num-batched-tokens')+1]='1024'
    return cmd

def env_local():
    env=dict(os.environ)
    for k in 'VLLM_NO_USAGE_STATS DO_NOT_TRACK HF_HUB_OFFLINE TRANSFORMERS_OFFLINE HF_HUB_DISABLE_TELEMETRY PYTHONUTF8 PYTHONUNBUFFERED'.split():env[k]='1'
    for k,v in dict(HF_HOME='hf',VLLM_CACHE_ROOT='vllm',VLLM_CONFIG_ROOT='vllm',TRITON_CACHE_DIR='triton',CUDA_CACHE_PATH='cuda').items():
        env[k]=str(ROOT/'.cache'/v)
    venv=ROOT/'.venv-llm'
    env.update(PATH=os.pathsep.join([str(venv/'Scripts'),str(venv/'Lib/site-packages/torch/lib'),env['PATH']]),
        OMP_NUM_THREADS='2',VLLM_WORKER_MULTIPROC_METHOD='spawn',VLLM_ENABLE_V1_MULTIPROCESSING='0',
        VLLM_USE_FLASHINFER_SAMPLER='0',VLLM_USE_FLASHINFER_MOE_FP16='0',VLLM_ALLOW_LONG_MAX_MODEL_LEN='0',
        VLLM_LOGGING_LEVEL='INFO',PYTORCH_CUDA_ALLOC_CONF='expandable_segments:False')
    return env

def free():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',PORT))

@contextmanager
def exclusive(path,letter,*,low_memory_probe=False):
    free()
    original=spec(letter)
    if low_memory_probe:
        need(letter=='A','separate FGL session')
        original[original.index('--cpu-offload-gb')+1]='4'
    cmd=list(original)
    for k in (0,4):cmd[k]=str(ROOT/cmd[k])
    with (path/'server.log').open('xb') as f:
        proc=subprocess.Popen(cmd,cwd=ROOT,env=env_local(),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            write(path/'server.json',dict(cmd=original,pid=proc.pid,utc=now()))
            tick=time.monotonic()
            while True:
                need(proc.poll() is None and time.monotonic()-tick<360,'inspect the local server log')
                try:model=healthy()
                except (TimeoutError,OSError):time.sleep(.25)
                else:
                    write(path/'ready.json',dict(name=model['data'][0]['id'],utc=now()));break
            yield
            need(proc.poll() is None,'server closed unexpectedly')
        finally:
            # Stop only the live process tree launched by the Popen immediately above, including the venv shim.
            if proc.poll() is None:
                subprocess.run([str(Path(os.environ['SystemRoot'])/'System32/taskkill.exe'),'/PID',str(proc.pid),'/T','/F'],
                      capture_output=True,check=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
            proc.wait(timeout=30)
            for i in range(60):
                try:free()
                except OSError:time.sleep(.25)
                else:break
            free()
            write(path/'stopped.json',dict(exit=proc.returncode,utc=now()))

def source():
    groups={}
    for e,q,r,w in reference():
        sig=hashlib.sha256(('R2|'+q['episode']+'|'+str(q['request_id'])).encode()).hexdigest()
        groups.setdefault(q['episode'],[]).append((sig,e,q,r,w))
    series=sorted(min(g) for g in groups.values())
    rest=sorted(x for g in groups.values() for x in sorted(g)[1:])[:12]
    need(len(set(x[0] for x in series+rest))==876,'unique queries')
    counts=Counter(x[1]['scene'] for x in series)
    need(len(counts)==24 and set(counts.values())=={36},'complete episodes')
    return series,rest

def schedule(series,warm,leg):
    ordered=series if leg<2 else series[::-1]
    for prime,group in [(1,warm),(0,ordered)]:
        for j,x in enumerate(group):
            for way in SENDS[::(-1 if (j+leg)%2 else 1)]:
                yield dict(prime=prime,position=j,case=x[0],mode=way,body=signature(x[4]))

def prompt(c,body,barrier):
    if barrier:barrier.wait(timeout=5)
    start=ns()
    c.request('POST','/v1/chat/completions',body,{'Content-Type':'application/json','Connection':'keep-alive'})
    response=c.getresponse();content=response.read()
    end=ns()
    if response.status!=200:raise ValueError((response.status,content[:500]))
    decoded=json.loads(content)
    return dict(start=start,received=end,decoded=ns(),data=decoded)

def observe(path,queries,ordered):
    connections=[http.client.HTTPConnection('127.0.0.1',PORT,timeout=60) for _ in range(5)]
    try:
        with futures.ThreadPoolExecutor(max_workers=5,thread_name_prefix='local') as pool,(path/'raw.jsonl').open('x',encoding='utf8',newline='\n') as raw:
            for i,s in enumerate(ordered):
                wires=queries[s['case']]
                require_equal(signature(wires),s['body'],'request')
                bodies=[json.dumps(w,ensure_ascii=False,separators=(',',':')).encode() for w in wires]
                need(len(bodies)==5,'five questions')
                mark=now();start=ns()
                if s['mode']=='serial':
                    results=[prompt(c,b,None) for c,b in zip(connections,bodies)]
                else:
                    sync=threading.Barrier(5)
                    pending=[pool.submit(prompt,c,b,sync) for c,b in zip(connections,bodies)]
                    results=[x.result() for x in pending]
                end=ns()
                rec=dict(**s,utc=mark,start=start,end=end,responses=results)
                raw.write(json.dumps(rec,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n')
                raw.flush()
                for item in results:
                    v=item['data']
                    need(len(v['choices'])==1 and v['choices'][0]['message']['content'] in ('Y','N'),'answer')
                    need(v['usage']['total_tokens']>0 and v['choices'][0]['logprobs']['content'],'charge')
                if (i+1)%288==24:print('PANEL',i+1,len(ordered),now(),flush=True)
    finally:
        for c in connections:c.close()

def collect(out):
    if not out.exists():fresh(out)
    need(out.resolve().is_relative_to(ROOT/'runs'),'work under runs')
    series,warm=source()
    wires={x[0]:x[4] for x in series+warm}
    for i,kind in enumerate(ORDER):
        path=out/f'{i+1}{kind}'
        ordered=list(schedule(series,warm,i))
        if (path/'done.json').is_file():
            require_equal(load(path/'schedule.json'),ordered,'resume locked order')
            require_equal(len(lines(path/'raw.jsonl')),len(ordered),'resume count')
            print('PRESERVED',i+1,now(),flush=True);continue
        free();path.mkdir(exist_ok=False)
        write(path/'schedule.json',ordered)
        print('START',i+1,kind,now(),flush=True)
        with exclusive(path,kind):observe(path,wires,ordered)
        require_equal(len(lines(path/'raw.jsonl')),len(ordered),'complete leg')
        write(path/'done.json',dict(n=len(ordered),utc=now()))
        print('CLOSED',i+1,kind,now(),flush=True)
    print('COMPLETE R2',now(),flush=True)

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('out',type=Path);a=p.parse_args()
    collect(a.out.resolve())
