param([ValidateSet(17,43,97)] [int]$Seed=17, [switch]$Smoke, [string]$Label='pilot1')
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Path logs,runs -Force | Out-Null
if(!(Test-Path build/Arena.exe)){throw "Build first"}
$env:PYTHONUTF8='1'
$env:PYTHONUNBUFFERED='1'
$env:OMP_NUM_THREADS='2'
$env:MKL_NUM_THREADS='2'
$port=6520+$Seed
$cfg='experiment/ppo.yaml'
if($Smoke) {
  $Label='smoke-'+$Label
  $cfg='logs/smoke.yaml'
  (Get-Content -Raw experiment/ppo.yaml).Replace('1200000','17000').Replace('20000','4000').Replace('300000','8500') | Set-Content -Encoding utf8 $cfg
}
$id="$Label-$Seed"
if(Test-Path "runs/$id"){throw "Run ID exists, use a new label: $id"}
$start=Get-Date
& .venv/Scripts/mlagents-learn.exe $cfg --env build/Arena.exe --run-id $id --results-dir runs --seed $Seed --no-graphics --base-port $port --time-scale 1 --timeout-wait 180 --max-lifetime-restarts 0 --env-args --lab-seed $Seed --areas 24 *> "logs/$id.log"
$exit=$LASTEXITCODE
Get-Content "logs/$id.log" -Tail 12
if($exit -ne 0 -or !(Test-Path "runs/$id/Posture.onnx")){throw "Training failed $id"}
[ordered]@{id=$id;started=$start.ToString("o");seconds=((Get-Date)-$start).TotalSeconds;seed=$Seed;build_hash=(Get-FileHash build/Arena_Data/Managed/Assembly-CSharp.dll).Hash;trainer_hash=(Get-FileHash $cfg).Hash} | ConvertTo-Json | Set-Content "runs/$id/metadata.json"
