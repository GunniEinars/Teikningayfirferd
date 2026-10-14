<#
.SYNOPSIS
    Negative control for the job-object orphan fixture.

.DESCRIPTION
    Demonstrates that the test environment *would* leak an orphaned child when a
    parent is force-terminated **without** a job object, so the positive result
    of `job_object_orphan_fixture.ps1` is a meaningful differential and not an
    artifact of the harness.

    A tiny synthetic parent (`nojob_parent.exe`) spawns the same synthetic engine
    (`sleeper.exe`) with no job object, is force-terminated, and the child must
    then survive as an orphan.
#>
[CmdletBinding()]
param(
    [string]$WorkDir = "$env:LOCALAPPDATA\Temp\kilo\orphan-fixture",
    [int]$SurvivalSeconds = 5
)

$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null

$gcc = "C:\msys64\mingw64\bin\x86_64-w64-mingw32-gcc.exe"
if (-not (Test-Path -LiteralPath $gcc)) { $gcc = (Get-Command x86_64-w64-mingw32-gcc).Source }
$mingwBin = Split-Path -Parent $gcc
if ($mingwBin) { $env:PATH = "$mingwBin;$env:PATH" }

$sleeperExe = Join-Path $WorkDir "sleeper.exe"
if (-not (Test-Path -LiteralPath $sleeperExe)) {
    $sleeperSrc = Join-Path $WorkDir "sleeper.c"
    @'
#include <windows.h>
int main(void) { Sleep(180000); return 0; }
'@ | Set-Content -LiteralPath $sleeperSrc -Encoding Ascii
    & $gcc -O2 -o $sleeperExe $sleeperSrc
}

$parentSrc = Join-Path $WorkDir "nojob_parent.c"
$parentExe = Join-Path $WorkDir "nojob_parent.exe"
@'
#include <windows.h>
#include <stdio.h>
int main(int argc, char *argv[]) {
    if (argc < 2) { return 2; }
    STARTUPINFOA si; ZeroMemory(&si, sizeof(si)); si.cb = sizeof(si);
    PROCESS_INFORMATION pi; ZeroMemory(&pi, sizeof(pi));
    if (!CreateProcessA(NULL, argv[1], NULL, NULL, FALSE, CREATE_NO_WINDOW,
                        NULL, NULL, &si, &pi)) {
        printf("ERR %lu\n", (unsigned long)GetLastError());
        return 3;
    }
    printf("%lu\n", (unsigned long)pi.dwProcessId);
    fflush(stdout);
    Sleep(180000);
    return 0;
}
'@ | Set-Content -LiteralPath $parentSrc -Encoding Ascii
& $gcc -O2 -o $parentExe $parentSrc

$outFile = Join-Path $WorkDir "nojob_child_pid.txt"
Remove-Item -Force -LiteralPath $outFile -ErrorAction SilentlyContinue

$parent = Start-Process -FilePath $parentExe -ArgumentList $sleeperExe -PassThru `
    -RedirectStandardOutput $outFile

$childPid = $null
$aliveAfter = $false
try {
    $deadline = (Get-Date).AddSeconds(10)
    while ((Get-Date) -lt $deadline -and -not $childPid) {
        $text = ""
        if (Test-Path -LiteralPath $outFile) {
            $raw = Get-Content -LiteralPath $outFile -Raw -ErrorAction SilentlyContinue
            if ($null -ne $raw) { $text = $raw.Trim() }
        }
        if ($text -match '^\d+$') { $childPid = [int]$text }
        if (-not $childPid) { Start-Sleep -Milliseconds 200 }
    }
    if (-not $childPid) { throw "control parent never reported a child pid" }

    $aliveBefore = [bool](Get-Process -Id $childPid -ErrorAction SilentlyContinue)

    Stop-Process -Id $parent.Id -Force
    $parent.WaitForExit()
    Start-Sleep -Seconds $SurvivalSeconds
    $aliveAfter = [bool](Get-Process -Id $childPid -ErrorAction SilentlyContinue)

    $result = [ordered]@{
        workdir                         = $WorkDir
        parent_pid                      = $parent.Id
        child_pid                       = $childPid
        child_alive_before              = $aliveBefore
        child_alive_after_parent_killed = $aliveAfter
        control_orphan_survived         = $aliveAfter
    }
    $result | ConvertTo-Json -Depth 4
}
finally {
    if ($childPid) { Stop-Process -Id $childPid -Force -ErrorAction SilentlyContinue }
    $stillParent = Get-Process -Id $parent.Id -ErrorAction SilentlyContinue
    if ($stillParent) { Stop-Process -Id $parent.Id -Force -ErrorAction SilentlyContinue }
}

if (-not $aliveAfter) { exit 1 }
exit 0
