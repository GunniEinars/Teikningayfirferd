# Crash-recoverable release publication helpers.
#
# The flat release layout publishes an artifact and its manifest as two separate
# files. Two independent moves can be interrupted between them, leaving a
# half-published release. To make publication recoverable we record a *pending
# journal* before the first move and only clear it after the second: a completed
# release is always the pair (artifact + manifest), and an interrupted one is
# detected and repaired or cleaned on the next run.
#
# Dot-sourced by build_release.ps1 and exercised by release_publish.tests.ps1.

Set-StrictMode -Version Latest

function Get-PublishJournalPath {
    param([Parameter(Mandatory)][string]$ReleaseDir, [Parameter(Mandatory)][string]$Version)
    return (Join-Path $ReleaseDir ".publish-$Version.json")
}

function Get-FileSha256 {
    param([Parameter(Mandatory)][string]$Path)
    return (Get-FileHash -Algorithm SHA256 -LiteralPath $Path).Hash
}

function Write-PublishJournal {
    param(
        [Parameter(Mandatory)][string]$ReleaseDir,
        [Parameter(Mandatory)][string]$Version,
        [Parameter(Mandatory)][string]$Artifact,
        [Parameter(Mandatory)][string]$Manifest,
        [string]$StagedManifest,
        [string]$ArtifactSha256,
        [string]$ManifestSha256
    )
    New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null
    $journal = Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $Version
    $payload = [ordered]@{
        version         = $Version
        artifact        = $Artifact
        manifest        = $Manifest
        staged_manifest = $StagedManifest
        artifact_sha256 = $ArtifactSha256
        manifest_sha256 = $ManifestSha256
    }
    [IO.File]::WriteAllText($journal, ($payload | ConvertTo-Json -Depth 4), (New-Object Text.UTF8Encoding($false)))
    return $journal
}

# Resolve an interrupted publication for $Version. Returns one of:
#   none      - no pending journal (nothing to recover)
#   completed - both files are present and verified (journal cleared)
#   repaired  - the staged manifest was promoted; the pair is now complete
#   cleaned   - incomplete and unrepairable; the orphan artifact was removed so
#               the version is not permanently blocked
# Throws when a journal exists but the present files do not match the recorded
# hashes (a corrupt/foreign pair must not be silently deleted or overwritten).
function Recover-PendingPublication {
    param([Parameter(Mandatory)][string]$ReleaseDir, [Parameter(Mandatory)][string]$Version)
    $journal = Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $Version
    if (-not (Test-Path -LiteralPath $journal)) { return 'none' }

    $j = Get-Content -Raw -LiteralPath $journal | ConvertFrom-Json
    $artifact = [string]$j.artifact
    $manifest = [string]$j.manifest
    $stagedManifest = if ($j.PSObject.Properties.Name -contains 'staged_manifest') { [string]$j.staged_manifest } else { '' }
    $artifactPresent = ($artifact -ne '' -and (Test-Path -LiteralPath $artifact))
    $manifestPresent = ($manifest -ne '' -and (Test-Path -LiteralPath $manifest))

    if ($artifactPresent -and $manifestPresent) {
        $matchesJournal = $true
        if ($j.artifact_sha256 -and (Get-FileSha256 -Path $artifact) -ne [string]$j.artifact_sha256) {
            $matchesJournal = $false
        }
        if ($j.manifest_sha256 -and (Get-FileSha256 -Path $manifest) -ne [string]$j.manifest_sha256) {
            $matchesJournal = $false
        }
        if ($matchesJournal) {
            Remove-Item -Force -LiteralPath $journal
            return 'completed'
        }
        throw "pending publication for $Version exists but its files do not match the journal; refusing to overwrite - resolve manually"
    }

    if ($artifactPresent -and -not $manifestPresent -and $stagedManifest -ne '' -and (Test-Path -LiteralPath $stagedManifest)) {
        # Verify the present artifact against the journal before pairing it with a
        # manifest: a corrupt/partial/foreign artifact must never be blessed as a
        # complete publication just because its manifest could be restored.
        if ($j.artifact_sha256 -and (Get-FileSha256 -Path $artifact) -ne [string]$j.artifact_sha256) {
            throw "pending publication for $Version has an artifact that does not match the journal; refusing to pair it with a manifest - resolve manually"
        }
        if ($j.manifest_sha256 -and (Get-FileSha256 -Path $stagedManifest) -ne [string]$j.manifest_sha256) {
            throw "pending publication for $Version has a staged manifest that does not match the journal; resolve manually"
        }
        Move-Item -LiteralPath $stagedManifest -Destination $manifest
        Remove-Item -Force -LiteralPath $journal
        return 'repaired'
    }

    # Incomplete and unrepairable: remove whatever half exists so the version can
    # be rebuilt, then clear the journal.
    if ($artifactPresent) { Remove-Item -Force -LiteralPath $artifact }
    if ($manifestPresent) { Remove-Item -Force -LiteralPath $manifest }
    Remove-Item -Force -LiteralPath $journal
    return 'cleaned'
}
