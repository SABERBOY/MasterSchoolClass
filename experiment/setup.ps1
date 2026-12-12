param([switch]$CheckOnly,[switch]$SkipPython)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot)
$root=$PWD.Path
$env:UV_PYTHON_INSTALL_DIR="$root\.tools\python"
$env:UV_SYSTEM_CERTS="1"
$env:UV_HTTP_TIMEOUT="300"
$env:UV_CONCURRENT_DOWNLOADS="3"
New-Item -ItemType Directory -Path '.tools','logs' -Force | Out-Null
function Confirm-ExitCode([string]$Operation) {
    if ($LASTEXITCODE -ne 0) { throw "$Operation failed ($LASTEXITCODE)" }
}
function Get-ToolArchive([string]$Uri,[string]$File,[string]$Hash,[string]$Binary){
    $target=Join-Path "$root\.tools" $File
    if(!(Test-Path -LiteralPath $target)) {
        if($CheckOnly){throw "Missing $target"}
        curl.exe --connect-timeout 25 --retry 3 --retry-delay 3 -fsSL -C - -o "$target.part" $Uri
        Confirm-ExitCode $File
        if((Get-FileHash -LiteralPath "$target.part").Hash -ne $Hash) {throw "Wrong SHA256 $File"}
        Move-Item -LiteralPath "$target.part" -Destination $target
    }
    if((Get-FileHash -LiteralPath $target).Hash -ne $Hash){throw "Wrong SHA256 $File"}
    if(!(Test-Path -LiteralPath "$root\.tools\$Binary")) {
        if($CheckOnly){throw "Missing $Binary"}
        Expand-Archive -LiteralPath $target -DestinationPath "$root\.tools"
    }
    if(!(Test-Path -LiteralPath "$root\.tools\$Binary")){throw "Missing $Binary"}
    Write-Host "$File verified"
}
if(!$SkipPython) {
    $py="$root\.venv\Scripts\python.exe"
    if(!$CheckOnly) {
        if(!(Test-Path $py)){uv venv .venv --python 3.10.12; Confirm-ExitCode 'Python'}
        uv pip install --python $py -r requirements-win.lock
        Confirm-ExitCode 'Training environment'
    }
    & $py -c "import sys; assert sys.version_info[:3]==(3,10,12); print(sys.version)"
    Confirm-ExitCode 'Python version'
    uv pip check --python $py
    Confirm-ExitCode 'Python packages'
}
Get-ToolArchive "https://go.dev/dl/go1.27.5.windows-amd64.zip" "go1.27.5.windows-amd64.zip" "D32FAC0B088B92C35DF5C230FD5E8A71F3B68C5196C5C53DD349CBCB989E1847" "go\bin\go.exe"
Get-ToolArchive "https://nusmv.fbk.eu/distrib/2.7.1/NuSMV-2.7.1-win64.zip" "NuSMV-2.7.1-win64.zip" "9F191FE0B2C24CA5ED2C111895A4E6C0D91DCE951A1A72F538EBE4171E6F1461" "NuSMV-2.7.1-win64\bin\NuSMV.exe"
$env:Path="$root\.tools\go\bin;$env:Path"
$env:GOPATH="$root\.tools\gopath"
$env:GOCACHE="$root\.tools\gocache"
$env:GOTELEMETRY='off'
$env:GOFLAGS='-p=4'
Push-Location sidecar
try {
    go version
    Confirm-ExitCode 'Go'
    go mod verify
    Confirm-ExitCode 'Go dependencies'
    go test -count=1 ./...
    Confirm-ExitCode 'Go tests'
    if(!$CheckOnly) {
        go build -trimpath -o ../.tools/bridge-v4.exe .
        Confirm-ExitCode 'Sidecar'
        Copy-Item -LiteralPath "../.tools/bridge-v4.exe" -Destination "../.tools/bridge.exe"
        Copy-Item -LiteralPath "../.tools/bridge-v4.exe" -Destination "../.tools/bridge-v5.exe"
        foreach ($v in 'v6c','v6d','v6e') {
            Copy-Item -LiteralPath "../.tools/bridge-v4.exe" -Destination "../.tools/bridge-$v.exe"
        }
    }
    foreach ($file in 'bridge.exe','bridge-v4.exe') {
        if(!(Test-Path "$root\.tools\$file")) { throw "Missing $file" }
    }
} finally {Pop-Location}
Write-Host "Local tools ready. Build the two Unity players separately."
