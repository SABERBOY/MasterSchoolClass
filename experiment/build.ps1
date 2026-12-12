$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Force -Path logs | Out-Null
if(Test-Path Arena/Temp/UnityLockfile){throw "Arena is open. Use Lab/Build Windows Player in that editor."}
unity run "$PWD\Arena" --editor-version 6000.6.4f1 --log-file "$PWD\logs\build.log" --no-tail -- -nographics -executeMethod Lab.LabBuild.Windows
if($LASTEXITCODE -ne 0){Get-Content logs/build.log | Select-String 'error CS|Error building|Exception:|BuildFailed' | Select-Object -Last 16; throw 'Unity build failed'}
Select-String -Path logs/build.log -Pattern 'LAB_BUILD_OK|error CS'
$out=if($env:LAB_DIAGNOSTIC -eq '1'){'build/diagnostic/Probe.exe'}else{'build/Arena.exe'}
if(!(Test-Path $out)){throw "missing player $out"}
