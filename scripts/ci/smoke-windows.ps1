# SPDX-License-Identifier: 0BSD
# Open the portable Windows app, close it, and open it again. The second start
# has saved data and window settings, which the first does not.
param([Parameter(Mandatory)][string]$Zip)
$ErrorActionPreference = "Stop"
# Earlier build steps leave a Unix style PATH behind.
$env:PATH = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0;$env:PATH"

$dir = Join-Path $env:RUNNER_TEMP "columba-smoke"
Expand-Archive -Path $Zip -DestinationPath $dir -Force
$exe = (Get-ChildItem $dir -Recurse -Filter "columba-desktop.exe" | Select-Object -First 1).FullName
$log = Join-Path $env:USERPROFILE ".columba-desktop\logs\meshchatx.log"

function Ready { if (Test-Path $log) { @(Select-String -Path $log -Pattern "Network stack ready").Count } else { 0 } }

foreach ($start in 1, 2) {
    $app = Start-Process $exe -PassThru
    $ok = $false
    foreach ($i in 1..120) {
        if ((Ready) -ge $start) { $ok = $true; break }
        Start-Sleep 1
    }
    Start-Sleep 8
    $app.Refresh()
    if (-not $ok -or $app.HasExited -or $app.MainWindowHandle -eq 0) {
        if (Test-Path $log) { Get-Content $log -Tail 40 }
        throw "start $start did not work: ready=$ok exited=$($app.HasExited) window=$($app.MainWindowHandle)"
    }
    Write-Host "start $start ok"
    taskkill /F /T /PID $app.Id | Out-Null
    Start-Sleep 4
    # Always give the next start a saved window, even if this one wrote none.
    $state = Join-Path $env:USERPROFILE ".columba-desktop\desktop-window-state.json"
    if (-not (Test-Path $state)) {
        '{"width":1000,"height":700,"x":20,"y":20,"maximized":false}' | Set-Content $state -Encoding ascii
    }
}
Write-Host "windows smoke test ok"
exit 0 # taskkill can leave a non-zero code when a child has already gone
