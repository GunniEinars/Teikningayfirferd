<#
.SYNOPSIS
    Isolated synthetic fixture: forced-termination orphan check.

.DESCRIPTION
    Proves that an unexpected termination of the Teikningayfirferd desktop shell
    does not leave an orphaned analysis ("bim_bridge") process running.

    The real application binary is launched with BIM_BRIDGE_EXE pointed at a
    synthetic sleeper executable. On startup the shell performs its engine
    "doctor" probe through Bridge::call, which spawns that sleeper and (with the
    fix) assigns it to a Windows job object configured with
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.

    The fixture then force-terminates the shell (TerminateProcess — exactly an
    unexpected crash / "End task") and asserts that the sleeper it spawned is
    gone within a bounded time. Without the job-object assignment the sleeper
    would survive as an orphan.

.PARAMETER AppExe
    The application executable to test. It must be a build with no bundled
    `engine/` directory beside it, so BIM_BRIDGE_EXE is honoured.

.PARAMETER WorkDir
    An ASCII scratch directory (created if absent).

.PARAMETER TimeoutSeconds
    How long to wait for the orphaned sleeper to die after the shell is killed.
#>
[CmdletBinding()]
param(
    [string]$AppExe = "",
    [string]$WorkDir = "$env:LOCALAPPDATA\Temp\kilo\orphan-fixture",
    [int]$TimeoutSeconds = 20
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($AppExe)) {
    $AppExe = Join-Path $env:USERPROFILE "Build\bim-target\x86_64-pc-windows-gnu\release\Teikningayfirferd.exe"
}
if (-not (Test-Path -LiteralPath $AppExe)) { throw "app executable not found: $AppExe" }

New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

# --- Synthetic sleeper "engine" ------------------------------------------------
$sleeperSrc = Join-Path $WorkDir "sleeper.c"
$sleeperExe = Join-Path $WorkDir "sleeper.exe"
@'
#include <windows.h>
int main(void) { Sleep(180000); return 0; }
'@ | Set-Content -LiteralPath $sleeperSrc -Encoding Ascii

$gcc = Join-Path "C:\msys64\mingw64\bin" "x86_64-w64-mingw32-gcc.exe"
if (-not (Test-Path -LiteralPath $gcc)) { $gcc = (Get-Command x86_64-w64-mingw32-gcc).Source }
$mingwBin = Split-Path -Parent $gcc
if ($mingwBin) { $env:PATH = "$mingwBin;$env:PATH" }
& $gcc -O2 -o $sleeperExe $sleeperSrc
if (-not (Test-Path -LiteralPath $sleeperExe)) { throw "could not build the synthetic sleeper" }

# Copy the app binary alone (no adjacent engine/) so BIM_BRIDGE_EXE is used.
$appCopy = Join-Path $WorkDir "Teikningayfirferd.exe"
Copy-Item -LiteralPath $AppExe -Destination $appCopy -Force
# The WebView2 loader is a sibling DLL and is required for the process to start.
$loader = Join-Path (Split-Path -Parent $AppExe) "WebView2Loader.dll"
if (Test-Path -LiteralPath $loader) { Copy-Item -LiteralPath $loader -Destination $WorkDir -Force }
if (Test-Path -LiteralPath (Join-Path $WorkDir "engine")) {
    Remove-Item -Recurse -Force -LiteralPath (Join-Path $WorkDir "engine")
}

function Get-SleeperForParent([int]$ParentPid) {
    Get-CimInstance Win32_Process -Filter "Name='sleeper.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.ParentProcessId -eq $ParentPid } |
        Select-Object -First 1
}

$result = [ordered]@{
    app_exe      = $AppExe
    app_copy     = $appCopy
    sleeper_exe  = $sleeperExe
    kill_on_job_close_verified = $false
}

$env:BIM_BRIDGE_EXE = $sleeperExe
$app = Start-Process -FilePath $appCopy -PassThru
$result.app_pid = $app.Id

try {
    # Wait until the shell has spawned the synthetic engine child.
    $child = $null
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline -and -not $child) {
        $child = Get-SleeperForParent $app.Id
        if (-not $child) { Start-Sleep -Milliseconds 250 }
    }
    if (-not $child) {
        throw "the shell never spawned the synthetic engine child (no orphan scenario to test)"
    }
    $result.sleeper_pid = [int]$child.ProcessId

    # Forced termination of the parent (owner of the job handle).
    Stop-Process -Id $app.Id -Force
    $app.WaitForExit()

    # The job handle closes with the process; KILL_ON_JOB_CLOSE must fire.
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    $orphan = $true
    while ((Get-Date) -lt $deadline) {
        $still = Get-Process -Id $result.sleeper_pid -ErrorAction SilentlyContinue
        if (-not $still) { $orphan = $false; break }
        Start-Sleep -Milliseconds 200
    }
    $result.orphan_survived = $orphan
    $result.kill_on_job_close_verified = (-not $orphan)
}
finally {
    Remove-Item Env:\BIM_BRIDGE_EXE -ErrorAction SilentlyContinue
    if (-not $app.HasExited) { try { Stop-Process -Id $app.Id -Force } catch { } }
    # Do not leave the sleeper behind if the fix failed.
    if ($result.sleeper_pid) { try { Stop-Process -Id $result.sleeper_pid -Force -ErrorAction SilentlyContinue } catch { } }
}

$result | ConvertTo-Json -Depth 4
if (-not $result.kill_on_job_close_verified) { exit 1 }
exit 0
