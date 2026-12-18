"""Loopback only, matching the experiment/vllm.ps1 -Offload 0 arguments.
End by placing a STOP file in the new session directory. No external traffic."""
from lab3 import *
import socket, time, urllib.request
def healthy(port=18471):
    direct=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with direct.open('http://127.0.0.1:'+str(port)+'/v1/models',timeout=6) as resp:
        models=json.load(resp)
    need(len(models['data'])==1 and models['data'][0]['id']=='lab-qwen','wrong server')
    return models
def start(path):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',18471))
    env=dict(os.environ)
    for k in 'VLLM_NO_USAGE_STATS DO_NOT_TRACK HF_HUB_OFFLINE TRANSFORMERS_OFFLINE HF_HUB_DISABLE_TELEMETRY PYTHONUTF8 PYTHONUNBUFFERED'.split():env[k]='1'
    for k,v in dict(HF_HOME='hf',VLLM_CACHE_ROOT='vllm',VLLM_CONFIG_ROOT='vllm',TRITON_CACHE_DIR='triton',CUDA_CACHE_PATH='cuda').items():
        env[k]=str(ROOT/'.cache'/v)
    venv=ROOT/'.venv-llm'
    env.update(PATH=os.pathsep.join([str(venv/'Scripts'),str(venv/'Lib/site-packages/torch/lib'),env['PATH']]),
        OMP_NUM_THREADS='2',VLLM_WORKER_MULTIPROC_METHOD='spawn',VLLM_ENABLE_V1_MULTIPROCESSING='0',
        VLLM_USE_FLASHINFER_SAMPLER='0',VLLM_USE_FLASHINFER_MOE_FP16='0',VLLM_ALLOW_LONG_MAX_MODEL_LEN='0',
        VLLM_LOGGING_LEVEL='INFO',PYTORCH_CUDA_ALLOC_CONF='expandable_segments:False')
    cmd=[str(venv/'Scripts/python.exe'),'-m','vllm.entrypoints.openai.api_server','--model',str(ROOT/'weights/qwen-awq')]
    cmd+='--served-model-name lab-qwen --host 127.0.0.1 --port 18471 --max-model-len 1024 --max-num-seqs 1 --max-num-batched-tokens 512 --enforce-eager --dtype half --cpu-offload-gb 0 --gpu-memory-utilization 0.18 --kv-cache-memory-bytes 134217728 --no-enable-prefix-caching --seed 17 --generation-config vllm --attention-backend TRITON_ATTN --no-enable-log-requests'.split()
    with (path/'vllm.log').open('xb') as log:
        process=subprocess.Popen(cmd,cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            write(path/'command.json',dict(cmd=cmd,pid=process.pid,start=now(),launcher=sha(Path(__file__)),baseline=sha(ROOT/'experiment/vllm.ps1')))
            print(process.pid,'loading',flush=True)
            ready=False
            while process.poll() is None:
                if (path/'STOP').exists():
                    print('shutdown',now(),flush=True);return
                if not ready:
                    try:m=healthy()
                    except (OSError,TimeoutError):pass
                    else:
                        write(path/'ready.json',dict(models=m,utc=now()))
                        print('READY',now(),flush=True);ready=True
                try:process.wait(timeout=2)
                except subprocess.TimeoutExpired:pass
            raise RuntimeError('vllm status '+str(process.returncode))
        finally:
            if process.poll() is None:process.terminate()
            process.wait(timeout=30)
            write(path/'stopped.json',dict(exit=process.returncode,end=now()))
if __name__=='__main__':start(fresh(sys.argv[1]))
