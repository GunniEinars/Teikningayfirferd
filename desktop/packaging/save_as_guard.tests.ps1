# WP8-R R5: offline, non-destructive gate for the isolated Save As guard.
#
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File save_as_guard.tests.ps1
# Exit code 0 = all checks pass. The test writes only inside a disposable
# %TEMP% root and removes it at the end.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'save_as_guard.ps1')

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}
function Assert-Throws([scriptblock]$Action, [string]$Msg) {
    $threw = $false
    try { & $Action | Out-Null } catch { $threw = $true }
    Assert-True $threw $Msg
}

$root = Join-Path $env:TEMP ("wp8r-save-as-guard-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root -Force | Out-Null
$outside = Join-Path $env:TEMP ("wp8r-save-as-outside-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $outside -Force | Out-Null

try {
    $insideTarget = Join-Path $root 'report.pdf'
    $resolved = Resolve-SaveAsTarget -TargetPath $insideTarget -AllowedRoot $root
    Assert-True ($resolved -eq [System.IO.Path]::GetFullPath($insideTarget)) 'inside target is accepted and normalised'

    Assert-Throws { Resolve-SaveAsTarget -TargetPath (Join-Path $outside 'report.pdf') -AllowedRoot $root } 'outside target is refused'

    $traversal = Join-Path $root '..\escape.pdf'
    Assert-Throws { Resolve-SaveAsTarget -TargetPath $traversal -AllowedRoot $root } 'parent traversal is refused'

    $rootItself = $root.TrimEnd('\')
    Assert-Throws { Resolve-SaveAsTarget -TargetPath $rootItself -AllowedRoot $root } 'the root itself is refused as a file target'

    Set-Content -LiteralPath $insideTarget -Value 'existing' -Encoding UTF8
    Assert-Throws { Resolve-SaveAsTarget -TargetPath $insideTarget -AllowedRoot $root } 'an existing file is never overwritten'

    # Simulate a successful dialog save to a fresh name and verify the bytes.
    $saved = Join-Path $root 'report-final.pdf'
    Set-Content -LiteralPath $saved -Value 'generated test report' -Encoding UTF8
    $record = Complete-SaveAsVerification -TargetPath $saved -AllowedRoot $root
    Assert-True ($record.path -eq [System.IO.Path]::GetFullPath($saved)) 'verification records the actual saved path'
    Assert-True ($record.length -gt 0) 'verification records a non-empty file'
    Assert-True ($record.sha256 -match '^[0-9A-F]{64}$') 'verification records a SHA-256'
    Assert-Throws {
        Complete-SaveAsVerification -TargetPath $saved -AllowedRoot $root -ExpectedSha256 ('0' * 64)
    } 'a mismatched expected hash fails closed'
    Assert-Throws {
        Complete-SaveAsVerification -TargetPath (Join-Path $outside 'missing.pdf') -AllowedRoot $root
    } 'verification of an outside/missing file fails closed'

    Remove-TestSaveAsOutput -TargetPath $saved -AllowedRoot $root
    Assert-True (-not (Test-Path -LiteralPath $saved)) 'generated test output is removed'
    Assert-Throws { Remove-TestSaveAsOutput -TargetPath (Join-Path $outside 'x.pdf') -AllowedRoot $root } 'cleanup refuses a path outside the root'
}
finally {
    Remove-Item -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $outside -Recurse -Force -ErrorAction SilentlyContinue
}

if ($script:failures -gt 0) {
    Write-Host "Save As isolation gate FAILED ($script:failures)" -ForegroundColor Red
    exit 1
}
Write-Host 'Save As isolation gate OK: the harness accepts only fresh files inside the disposable root, verifies the actual result and cleans up.'
exit 0
