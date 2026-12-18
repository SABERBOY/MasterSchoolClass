# Windows amd64 pinned reproduction. The measurement binary is never overwritten.
param([string]$Destination="build\recreated\bridge-study.exe")
$ErrorActionPreference="Stop"
$root=Split-Path $PSScriptRoot
Set-Location $root
if(Test-Path .tools\go\bin\go.exe){$env:Path="$root\.tools\go\bin;$env:Path"}
$env:GOFLAGS="-p=4"
$env:CGO_ENABLED="0"
$env:GOTELEMETRY="off"
$env:GOPATH="$root\.tools\gopath"
$env:GOCACHE="$root\.tools\gocache"
$env:LAB_EVIDENCE="$root\evidence"
$result=[IO.Path]::GetFullPath($Destination,$root)
if(Test-Path -LiteralPath $result){throw "Use a new destination. Existing measurements are preserved."}
if((go version) -notmatch 'go1\.27\.5 windows/amd64'){throw "Expected Go 1.27.5 Windows x64"}
New-Item -ItemType Directory -Force -Path (Split-Path $result) | Out-Null
Push-Location sidecar
try{
    go mod verify
    if($LASTEXITCODE){throw "Go dependency mismatch"}
    go test -v -count=1 ./...
    if($LASTEXITCODE){throw "Prompt verification failed"}
    go build -trimpath -buildvcs=false -o $result .
    if($LASTEXITCODE){throw "Go compilation failed"}
    $actual=(Get-FileHash -LiteralPath $result).Hash
    if($actual -ne "1186D3C65101AE54B63D091C78567C40381A7B71CCAC3BADC4CC8C1B5263B4D1"){
        throw "Unexpected compiler output $actual"
    }
    Write-Output "Verified $result"
} finally {Pop-Location}
