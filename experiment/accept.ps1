param([switch]$Player,[switch]$NuSMV,[switch]$Browser,[switch]$DataOnly)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
Push-Location $root
try {
    $env:PYTHONUTF8='1'
    $py="$root\.venv\Scripts\python.exe"
    if(!(Test-Path -LiteralPath $py)){throw 'Prepare .venv using experiment/setup.ps1 or requirements-win.lock first.'}
    & $py experiment/fingerprints.py
    if($LASTEXITCODE){throw 'Archive fingerprints failed'}
    if(!$DataOnly) { & "$PSScriptRoot\setup.ps1" -CheckOnly }
    & $py -m unittest discover -s tests -v
    if($LASTEXITCODE){throw 'Python tests failed'}
    $flags=@()
    if($NuSMV){$flags+='--nusmv'}
    & $py experiment/verify_all.py @flags
    if($LASTEXITCODE){throw 'Archived data verification failed'}
    if($Player){
        & $py experiment/confirm_player.py
        if($LASTEXITCODE){throw 'Player verification failed'}
    }
    if($Browser){
        $node=if($env:LAB_NODE){$env:LAB_NODE}else{'node'}
        & $node tests/report.cjs
        if($LASTEXITCODE){throw 'Browser tests failed. Check Playwright, Chrome and LAB_BROWSER.'}
    }
    Write-Output "PASS. Tested archived data. Player=$Player, fresh NuSMV=$NuSMV, browser=$Browser."
} finally {Pop-Location}
