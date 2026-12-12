param([double]$Offload=4, [int]$Port=18471)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$env:VLLM_NO_USAGE_STATS="1"
$env:DO_NOT_TRACK="1"
$env:HF_HUB_OFFLINE="1"
$env:TRANSFORMERS_OFFLINE="1"
$env:HF_HOME="$PWD\.cache\hf"
$env:VLLM_CACHE_ROOT="$PWD\.cache\vllm"
$env:VLLM_CONFIG_ROOT="$PWD\.cache\vllm"
$env:TRITON_CACHE_DIR="$PWD\.cache\triton"
$env:CUDA_CACHE_PATH="$PWD\.cache\cuda"
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
$env:PATH="$PWD\.venv-llm\Scripts;$PWD\.venv-llm\Lib\site-packages\torch\lib;$env:PATH"

$env:OMP_NUM_THREADS="2"
$env:VLLM_WORKER_MULTIPROC_METHOD="spawn"
$env:VLLM_ENABLE_V1_MULTIPROCESSING="0"
$env:VLLM_USE_FLASHINFER_SAMPLER="0"
$env:VLLM_USE_FLASHINFER_MOE_FP16="0"
$env:VLLM_ALLOW_LONG_MAX_MODEL_LEN="0"
$env:VLLM_LOGGING_LEVEL="INFO"
$env:PYTORCH_CUDA_ALLOC_CONF="expandable_segments:False"
$env:HF_HUB_DISABLE_TELEMETRY="1"
& .venv-llm/Scripts/python.exe -m vllm.entrypoints.openai.api_server --model "$PWD\weights\qwen-awq" --served-model-name lab-qwen --host 127.0.0.1 --port $Port --max-model-len 1024 --max-num-seqs 1 --max-num-batched-tokens 512 --enforce-eager --dtype half --cpu-offload-gb $Offload --gpu-memory-utilization 0.18 --kv-cache-memory-bytes 134217728 --no-enable-prefix-caching --seed 17 --generation-config vllm --attention-backend TRITON_ATTN --no-enable-log-requests
exit $LASTEXITCODE

