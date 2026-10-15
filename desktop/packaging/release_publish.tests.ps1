# Offline tests for crash-recoverable release publication.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File release_publish.tests.ps1
# Exit code 0 = all scenarios pass.
#
# Everything is confined to a throwaway directory under the system temp dir and
# removed in `finally`. No build and no install are performed.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'release_publish.ps1')

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}
function Assert-Throws([scriptblock]$Body, [string]$Msg) {
    $threw = $false
    try { & $Body | Out-Null } catch { $threw = $true }
    Assert-True $threw $Msg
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
    $stagingB = Join-Path $b 'staging'
    $stagedB = Join-Path $stagingB 'build-manifest-1.0.1.json'
    Write-Bytes $artB 'installer-bytes'
    Write-Bytes $stagedB '{"version":"1.0.1"}'
    Write-PublishJournal -ReleaseDir $b -Version '1.0.1' -Artifact $artB -Manifest $manB `
        -StagedManifest $stagedB -ArtifactSha256 (Get-FileSha256 -Path $artB) -ManifestSha256 (Get-FileSha256 -Path $stagedB) | Out-Null
    $r = Recover-PendingPublication -ReleaseDir $b -Version '1.0.1' -AllowedStagingRoots @($stagingB)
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
        -ArtifactSha256 (Get-FileSha256 -Path $artD) -ManifestSha256 'NO-MANIFEST-WAS-STAGED' | Out-Null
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
        -ArtifactSha256 'DEADBEEF' -ManifestSha256 (Get-FileSha256 -Path $manE) | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $e -Version '1.0.4' } "throws rather than overwriting a mismatching pair"
    Assert-True ((Test-Path -LiteralPath $artE) -and (Test-Path -LiteralPath $manE)) "files left in place for manual resolution"

    # -- Scenario F: a corrupt artifact must not be blessed by a restored manifest
    Write-Host "Scenario F: artifact present but corrupt, staged manifest available"
    $f = New-Scenario (Join-Path $base 'f')
    $artF = Join-Path $f 'Setup-1.0.5.exe'
    $manF = Join-Path $f 'build-manifest-1.0.5.json'
    $stagingF = Join-Path $f 'staging'
    $stagedF = Join-Path $stagingF 'build-manifest-1.0.5.json'
    Write-Bytes $artF 'CORRUPT-artifact'
    Write-Bytes $stagedF '{"version":"1.0.5"}'
    Write-PublishJournal -ReleaseDir $f -Version '1.0.5' -Artifact $artF -Manifest $manF `
        -StagedManifest $stagedF -ArtifactSha256 'DEADBEEF' -ManifestSha256 (Get-FileSha256 -Path $stagedF) | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $f -Version '1.0.5' -AllowedStagingRoots @($stagingF) } "throws instead of pairing a corrupt artifact with a manifest"
    Assert-True (-not (Test-Path -LiteralPath $manF)) "no manifest promoted for a corrupt artifact"

    # -- Scenario G: artifact path escapes the release root (traversal) --------
    Write-Host "Scenario G: journal artifact traverses outside the release root"
    $g = New-Scenario (Join-Path $base 'g\release')
    $outsideG = Join-Path $base 'g\outside\evil.exe'
    Write-Bytes $outsideG 'DO-NOT-DELETE'
    $manG = Join-Path $g 'build-manifest-1.0.6.json'
    $traversalG = Join-Path $g '..\outside\evil.exe'
    Write-PublishJournal -ReleaseDir $g -Version '1.0.6' -Artifact $traversalG -Manifest $manG `
        -ArtifactSha256 (Get-FileSha256 -Path $outsideG) -ManifestSha256 'X' | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $g -Version '1.0.6' } "throws when the artifact escapes the permitted root"
    Assert-True (Test-Path -LiteralPath $outsideG) "a file outside the root was not deleted"
    Assert-True (Test-Path -LiteralPath (Get-PublishJournalPath -ReleaseDir $g -Version '1.0.6')) "journal left in place"

    # -- Scenario H: absolute artifact path outside the root ------------------
    Write-Host "Scenario H: journal artifact is an absolute path outside the root"
    $h = New-Scenario (Join-Path $base 'h')
    $outsideH = Join-Path $base 'h-outside.exe'
    Write-Bytes $outsideH 'DO-NOT-DELETE'
    Write-PublishJournal -ReleaseDir $h -Version '1.0.7' -Artifact $outsideH -Manifest (Join-Path $h 'build-manifest-1.0.7.json') `
        -ArtifactSha256 (Get-FileSha256 -Path $outsideH) -ManifestSha256 'X' | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $h -Version '1.0.7' } "throws for an absolute artifact outside the root"
    Assert-True (Test-Path -LiteralPath $outsideH) "the outside file is untouched"

    # -- Scenario I: manifest path outside the root ---------------------------
    Write-Host "Scenario I: journal manifest is outside the root"
    $i = New-Scenario (Join-Path $base 'i')
    $artI = Join-Path $i 'Setup-1.0.8.exe'
    Write-Bytes $artI 'installer'
    $outsideI = Join-Path $base 'i-outside-manifest.json'
    Write-Bytes $outsideI '{}'
    Write-PublishJournal -ReleaseDir $i -Version '1.0.8' -Artifact $artI -Manifest $outsideI `
        -ArtifactSha256 (Get-FileSha256 -Path $artI) -ManifestSha256 (Get-FileSha256 -Path $outsideI) | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $i -Version '1.0.8' } "throws when the manifest escapes the permitted root"
    Assert-True (Test-Path -LiteralPath $outsideI) "the outside manifest is untouched"
    Assert-True (Test-Path -LiteralPath $artI) "the artifact is untouched"

    # -- Scenario J: staged manifest outside the permitted staging roots ------
    Write-Host "Scenario J: staged manifest outside the permitted staging root"
    $j = New-Scenario (Join-Path $base 'j')
    $artJ = Join-Path $j 'Setup-1.0.9.exe'
    $manJ = Join-Path $j 'build-manifest-1.0.9.json'
    $stagedJ = Join-Path $base 'j-elsewhere\build-manifest-1.0.9.json'
    Write-Bytes $artJ 'installer'
    Write-Bytes $stagedJ '{"version":"1.0.9"}'
    Write-PublishJournal -ReleaseDir $j -Version '1.0.9' -Artifact $artJ -Manifest $manJ `
        -StagedManifest $stagedJ -ArtifactSha256 (Get-FileSha256 -Path $artJ) -ManifestSha256 (Get-FileSha256 -Path $stagedJ) | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $j -Version '1.0.9' -AllowedStagingRoots @((Join-Path $j 'staging')) } "throws when the staged manifest is outside the permitted staging roots"
    Assert-True (-not (Test-Path -LiteralPath $manJ)) "no manifest promoted from an unpermitted staging path"
    Assert-True (Test-Path -LiteralPath $stagedJ) "the staged file is untouched"

    # With no permitted staging roots at all, a staged manifest is refused.
    Write-Host "Scenario J2: staged manifest with no permitted staging root"
    $j2 = New-Scenario (Join-Path $base 'j2')
    $artJ2 = Join-Path $j2 'Setup-1.0.10.exe'
    $manJ2 = Join-Path $j2 'build-manifest-1.0.10.json'
    $stagedJ2 = Join-Path $j2 'staging\build-manifest-1.0.10.json'
    Write-Bytes $artJ2 'installer'
    Write-Bytes $stagedJ2 '{"version":"1.0.10"}'
    Write-PublishJournal -ReleaseDir $j2 -Version '1.0.10' -Artifact $artJ2 -Manifest $manJ2 `
        -StagedManifest $stagedJ2 -ArtifactSha256 (Get-FileSha256 -Path $artJ2) -ManifestSha256 (Get-FileSha256 -Path $stagedJ2) | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $j2 -Version '1.0.10' } "refuses a staged manifest when no staging root is permitted"
    Assert-True (-not (Test-Path -LiteralPath $manJ2)) "no manifest promoted without a permitted staging root"

    # -- Scenario K: malformed / inconsistent journal records ----------------
    Write-Host "Scenario K: malformed and inconsistent journals fail closed"
    $k = New-Scenario (Join-Path $base 'k')
    Write-Bytes (Get-PublishJournalPath -ReleaseDir $k -Version '1.0.11') 'not json'
    Assert-Throws { Recover-PendingPublication -ReleaseDir $k -Version '1.0.11' } "refuses a non-JSON journal"

    $k2 = New-Scenario (Join-Path $base 'k2')
    Write-Bytes (Get-PublishJournalPath -ReleaseDir $k2 -Version '1.0.12') '{"version":"1.0.12","manifest":"build-manifest-1.0.12.json","artifact_sha256":"A","manifest_sha256":"B"}'
    Assert-Throws { Recover-PendingPublication -ReleaseDir $k2 -Version '1.0.12' } "refuses a journal missing 'artifact'"

    $k3 = New-Scenario (Join-Path $base 'k3')
    Write-Bytes (Get-PublishJournalPath -ReleaseDir $k3 -Version '1.0.13') '{"version":"9.9.9","artifact":"a.exe","manifest":"b.json","artifact_sha256":"A","manifest_sha256":"B"}'
    Assert-Throws { Recover-PendingPublication -ReleaseDir $k3 -Version '1.0.13' } "refuses a journal whose recorded version disagrees with its name"

    # A missing hash field must never silently disable verification.
    $k4 = New-Scenario (Join-Path $base 'k4')
    Write-Bytes (Get-PublishJournalPath -ReleaseDir $k4 -Version '1.0.14') '{"version":"1.0.14","artifact":"a.exe","manifest":"b.json","artifact_sha256":"A"}'
    Assert-Throws { Recover-PendingPublication -ReleaseDir $k4 -Version '1.0.14' } "refuses a journal missing a content hash"

    $k5 = New-Scenario (Join-Path $base 'k5')
    $same = Join-Path $k5 'same.exe'
    Write-Bytes $same 'x'
    Write-PublishJournal -ReleaseDir $k5 -Version '1.0.15' -Artifact $same -Manifest $same -ArtifactSha256 'A' -ManifestSha256 'B' | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $k5 -Version '1.0.15' } "refuses a journal naming the same path for artifact and manifest"

    # -- Scenario L: an unverifiable/mismatching orphan is never deleted ------
    Write-Host "Scenario L: orphan artifact that does not match the journal is not deleted"
    $l = New-Scenario (Join-Path $base 'l')
    $artL = Join-Path $l 'Setup-1.0.16.exe'
    $manL = Join-Path $l 'build-manifest-1.0.16.json'
    Write-Bytes $artL 'a-real-looking-installer'
    Write-PublishJournal -ReleaseDir $l -Version '1.0.16' -Artifact $artL -Manifest $manL `
        -ArtifactSha256 'DEADBEEF' -ManifestSha256 'X' | Out-Null
    Assert-Throws { Recover-PendingPublication -ReleaseDir $l -Version '1.0.16' } "refuses to delete an orphan artifact that does not match the journal hash"
    Assert-True (Test-Path -LiteralPath $artL) "the mismatching orphan is left in place"

    # -- Scenario M: identity binding (cross-release deletion prevention) -----
    Write-Host "Scenario M: a journal naming a different real release is refused"
    $m = New-Scenario (Join-Path $base 'm')
    $realArt = Join-Path $m 'Teikningayfirferd-Setup-1.2.3-x64.exe'
    $realMan = Join-Path $m 'build-manifest-1.2.3.json'
    Write-Bytes $realArt 'real-release-artifact'
    Write-Bytes $realMan '{}'
    # A journal filed under 9.9.9 that names the REAL 1.2.3 artifact, with its
    # correct hash (so the hash check alone would not stop it).
    Write-PublishJournal -ReleaseDir $m -Version '9.9.9' -Artifact $realArt `
        -Manifest (Join-Path $m 'build-manifest-9.9.9.json') `
        -ArtifactSha256 (Get-FileSha256 -Path $realArt) -ManifestSha256 'X' | Out-Null
    Assert-Throws {
        Recover-PendingPublication -ReleaseDir $m -Version '9.9.9' `
            -ExpectedArtifact (Join-Path $m 'Teikningayfirferd-Setup-9.9.9-x64.exe') `
            -ExpectedManifest (Join-Path $m 'build-manifest-9.9.9.json')
    } "refuses a journal naming a different real release artifact"
    Assert-True (Test-Path -LiteralPath $realArt) "the real release artifact was not deleted"
    Assert-True (Test-Path -LiteralPath $realMan) "the real release manifest was not deleted"

    # -- Scenario N: a reparse point inside the root cannot redirect deletion -
    Write-Host "Scenario N: a junction inside the root cannot redirect recovery"
    $n = New-Scenario (Join-Path $base 'n\release')
    $nOutside = Join-Path $base 'n-outside'
    New-Item -ItemType Directory -Force -Path $nOutside | Out-Null
    $victim = Join-Path $nOutside 'victim.exe'
    Write-Bytes $victim 'DO-NOT-DELETE'
    $link = Join-Path $n 'link'
    $junctionOk = $false
    try { New-Item -ItemType Junction -Path $link -Target $nOutside | Out-Null; $junctionOk = $true } catch { $junctionOk = $false }
    if ($junctionOk) {
        try {
            $linkedVictim = Join-Path $link 'victim.exe'
            Write-PublishJournal -ReleaseDir $n -Version '1.0.20' -Artifact $linkedVictim `
                -Manifest (Join-Path $n 'build-manifest-1.0.20.json') `
                -ArtifactSha256 (Get-FileSha256 -Path $victim) -ManifestSha256 'X' | Out-Null
            Assert-Throws { Recover-PendingPublication -ReleaseDir $n -Version '1.0.20' } "refuses an artifact reached through a junction outside the root"
            Assert-True (Test-Path -LiteralPath $victim) "the file outside the root (via the junction) is untouched"
        } finally {
            [IO.Directory]::Delete($link, $false)
        }
        Assert-True (Test-Path -LiteralPath $victim) "the junction target is left intact"
    } else {
        Write-Host '  skip: junction creation not permitted here'
    }

    # -- Scenario P: a symbolic link at the identity's own path is refused -----
    Write-Host "Scenario P: a symlink at the target is refused"
    $p = New-Scenario (Join-Path $base 'p')
    $realTarget = Join-Path $p 'elsewhere-in-root.bin'
    Write-Bytes $realTarget 'real-content'
    $linkTarget = Join-Path $p 'Setup-1.0.30.exe'
    $symlinkOk = $false
    try { New-Item -ItemType SymbolicLink -Path $linkTarget -Target $realTarget -ErrorAction Stop | Out-Null; $symlinkOk = $true } catch { $symlinkOk = $false }
    if ($symlinkOk) {
        Write-PublishJournal -ReleaseDir $p -Version '1.0.30' -Artifact $linkTarget `
            -Manifest (Join-Path $p 'build-manifest-1.0.30.json') `
            -ArtifactSha256 (Get-FileSha256 -Path $linkTarget) -ManifestSha256 'X' | Out-Null
        Assert-Throws { Recover-PendingPublication -ReleaseDir $p -Version '1.0.30' } "refuses a symlinked target inside the root"
        Assert-True (Test-Path -LiteralPath $realTarget) "the symlink target inside the root is untouched"
    } else {
        Write-Host '  skip: symbolic-link creation not permitted here'
    }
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
