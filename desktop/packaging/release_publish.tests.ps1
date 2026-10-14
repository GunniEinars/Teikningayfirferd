# Offline tests for crash-recoverable release publication.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File release_publish.tests.ps1
# Exit code 0 = all scenarios pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'release_publish.ps1')

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}

function New-Scenario([string]$root) {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $root
    New-Item -ItemType Directory -Force -Path $root | Out-Null
    return $root
}

function Write-Bytes([string]$path, [string]$text) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $path) | Out-Null
    [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($false)))
}

$base = Join-Path $env:TEMP ("kilo\publish-tests-" + [guid]::NewGuid().ToString('N'))
try {
    # -- Scenario A: nothing pending -----------------------------------------
    Write-Host "Scenario A: no journal"
    $a = New-Scenario (Join-Path $base 'a')
    Assert-True ((Recover-PendingPublication -ReleaseDir $a -Version '1.0.0') -eq 'none') "returns 'none' when no journal exists"

    # -- Scenario B: interrupted between artifact and manifest, staged remains -
    Write-Host "Scenario B: interrupted after artifact move, manifest still staged"
    $b = New-Scenario (Join-Path $base 'b')
    $artB = Join-Path $b 'Setup-1.0.1.exe'
    $manB = Join-Path $b 'build-manifest-1.0.1.json'
    $stagedB = Join-Path $b 'staging\build-manifest-1.0.1.json'
    Write-Bytes $artB 'installer-bytes'
    Write-Bytes $stagedB '{"version":"1.0.1"}'
    Write-PublishJournal -ReleaseDir $b -Version '1.0.1' -Artifact $artB -Manifest $manB `
        -StagedManifest $stagedB -ArtifactSha256 (Get-FileSha256 -Path $artB) | Out-Null
    $r = Recover-PendingPublication -ReleaseDir $b -Version '1.0.1'
    Assert-True ($r -eq 'repaired') "reports 'repaired'"
    Assert-True (Test-Path -LiteralPath $manB) "manifest promoted into the release dir"
    Assert-True ((Test-Path -LiteralPath $artB)) "artifact kept"
    Assert-True (-not (Test-Path -LiteralPath (Get-PublishJournalPath -ReleaseDir $b -Version '1.0.1'))) "journal cleared"

    # -- Scenario C: both moved, journal not cleared (crash after commit) -----
    Write-Host "Scenario C: complete pair with a stale journal"
    $c = New-Scenario (Join-Path $base 'c')
    $artC = Join-Path $c 'Setup-1.0.2.exe'
    $manC = Join-Path $c 'build-manifest-1.0.2.json'
    Write-Bytes $artC 'installer-bytes-c'
    Write-Bytes $manC '{"version":"1.0.2"}'
    Write-PublishJournal -ReleaseDir $c -Version '1.0.2' -Artifact $artC -Manifest $manC `
        -ArtifactSha256 (Get-FileSha256 -Path $artC) -ManifestSha256 (Get-FileSha256 -Path $manC) | Out-Null
    $r = Recover-PendingPublication -ReleaseDir $c -Version '1.0.2'
    Assert-True ($r -eq 'completed') "reports 'completed'"
    Assert-True ((Test-Path -LiteralPath $artC) -and (Test-Path -LiteralPath $manC)) "completed release files are left untouched"

    # -- Scenario D: interrupted, no manifest anywhere -> version unblocked ---
    Write-Host "Scenario D: interrupted with no manifest available"
    $d = New-Scenario (Join-Path $base 'd')
    $artD = Join-Path $d 'Setup-1.0.3.exe'
    $manD = Join-Path $d 'build-manifest-1.0.3.json'
    Write-Bytes $artD 'orphan-installer'
    Write-PublishJournal -ReleaseDir $d -Version '1.0.3' -Artifact $artD -Manifest $manD `
        -ArtifactSha256 (Get-FileSha256 -Path $artD) | Out-Null
    $r = Recover-PendingPublication -ReleaseDir $d -Version '1.0.3'
    Assert-True ($r -eq 'cleaned') "reports 'cleaned'"
    Assert-True (-not (Test-Path -LiteralPath $artD)) "orphan artifact removed so the version is not permanently blocked"
    Assert-True (-not (Test-Path -LiteralPath (Get-PublishJournalPath -ReleaseDir $d -Version '1.0.3'))) "journal cleared"

    # -- Scenario E: present files do not match the journal -> refuse ---------
    Write-Host "Scenario E: present files mismatch the journal"
    $e = New-Scenario (Join-Path $base 'e')
    $artE = Join-Path $e 'Setup-1.0.4.exe'
    $manE = Join-Path $e 'build-manifest-1.0.4.json'
    Write-Bytes $artE 'installer-bytes-e'
    Write-Bytes $manE '{"version":"1.0.4"}'
    Write-PublishJournal -ReleaseDir $e -Version '1.0.4' -Artifact $artE -Manifest $manE `
        -ArtifactSha256 'DEADBEEF' | Out-Null
    $threw = $false
    try { Recover-PendingPublication -ReleaseDir $e -Version '1.0.4' | Out-Null } catch { $threw = $true }
    Assert-True $threw "throws rather than overwriting a mismatching pair"
    Assert-True ((Test-Path -LiteralPath $artE) -and (Test-Path -LiteralPath $manE)) "files left in place for manual resolution"

    # -- Scenario F: a corrupt artifact must not be blessed by a restored manifest
    Write-Host "Scenario F: artifact present but corrupt, staged manifest available"
    $f = New-Scenario (Join-Path $base 'f')
    $artF = Join-Path $f 'Setup-1.0.5.exe'
    $manF = Join-Path $f 'build-manifest-1.0.5.json'
    $stagedF = Join-Path $f 'staging\build-manifest-1.0.5.json'
    Write-Bytes $artF 'CORRUPT-artifact'
    Write-Bytes $stagedF '{"version":"1.0.5"}'
    Write-PublishJournal -ReleaseDir $f -Version '1.0.5' -Artifact $artF -Manifest $manF `
        -StagedManifest $stagedF -ArtifactSha256 'DEADBEEF' | Out-Null
    $threwF = $false
    try { Recover-PendingPublication -ReleaseDir $f -Version '1.0.5' | Out-Null } catch { $threwF = $true }
    Assert-True $threwF "throws instead of pairing a corrupt artifact with a manifest"
    Assert-True (-not (Test-Path -LiteralPath $manF)) "no manifest promoted for a corrupt artifact"
}
finally {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $base
}

if ($script:failures -gt 0) {
    Write-Host "`n$($script:failures) assertion(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host "`nAll release-publication recovery scenarios passed." -ForegroundColor Green
exit 0
