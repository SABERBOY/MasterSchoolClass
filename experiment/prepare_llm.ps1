param([ValidateSet("model","engine")] [string]$Part="model")
$ErrorActionPreference="Stop"
Set-Location (Split-Path $PSScriptRoot)
New-Item -ItemType Directory -Path ".tools","weights","logs" -Force | Out-Null
function Get-CheckedFile([string]$Uri, [string]$FilePath, [string]$Expected) {
    if (!(Test-Path $FilePath)) {
        $complete=$Expected -and (Test-Path -LiteralPath "$FilePath.part") -and (Get-FileHash -LiteralPath "$FilePath.part").Hash -eq $Expected
        if(!$complete) {
            curl.exe --connect-timeout 25 --retry 3 --retry-delay 3 -fsSL -C - -o "$FilePath.part" $Uri
            if($LASTEXITCODE -ne 0){ throw "Download failed for $FilePath" }
        }
        if($Expected -and (Get-FileHash "$FilePath.part").Hash -ne $Expected){ throw "Bad hash $FilePath" }
        Move-Item -LiteralPath "$FilePath.part" -Destination $FilePath
    }
    if($Expected -and (Get-FileHash $FilePath).Hash -ne $Expected){ throw "Bad hash $FilePath" }
    Write-Output (Get-Item $FilePath | Select-Object Name,Length)
}
if($Part -eq "model"){
    $repo="Qwen/Qwen2.5-7B-Instruct-AWQ"
    $rev="b25037543e9394b818fdfca67ab2a00ecc7dd641"
    $dest="weights/qwen-awq"
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
    $meta=Invoke-RestMethod "https://huggingface.co/api/models/$repo/revision/${rev}?blobs=true"
    foreach($entry in ($meta.siblings | Sort-Object size)){
        $name=$entry.rfilename
        if($name -notmatch '^(LICENSE|README.md|[\w.-]+\.(json|txt|safetensors))$') {continue}
        Get-CheckedFile "https://huggingface.co/$repo/resolve/$rev/${name}?download=true" "$dest/$name" $entry.lfs.sha256
        if((Get-Item "$dest/$name").Length -ne $entry.size){throw "Bad length $name"}
    }
} else {
    $asset=(Invoke-RestMethod 'https://api.github.com/repos/SystemPanic/vllm-windows/releases/tags/v0.32.0').assets | Where-Object {$_.name -eq "vllm-0.32.0+cu132-cp312-cp312-win_amd64.whl"}
    if ($asset.digest -ne 'sha256:a5b91bcbce16ab4b0fa8c84852fc76c921d641b2e11091a8f7be269ef983cf38') {throw "Unexpected Windows wheel digest"}
    $whl=".tools/"+$asset.name
    Get-CheckedFile $asset.browser_download_url $whl $asset.digest.Substring(7)
    $env:UV_PYTHON_INSTALL_DIR="$PWD\.tools\python"
    $env:UV_SYSTEM_CERTS="1"
    $env:UV_HTTP_TIMEOUT="600"
    $env:UV_CONCURRENT_DOWNLOADS="3"
    if(!(Test-Path ".venv-llm/Scripts/python.exe")){uv venv .venv-llm --python 3.12.14}
    if($LASTEXITCODE){throw "python"}
    uv pip install --python .venv-llm/Scripts/python.exe -r requirements-vllm-win.lock --extra-index-url https://download.pytorch.org/whl/cu130 --index-strategy unsafe-best-match
    if($LASTEXITCODE){throw "Failed to provision Windows port"}
}
