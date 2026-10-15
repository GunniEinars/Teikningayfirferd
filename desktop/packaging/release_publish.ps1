# Crash-recoverable release publication helpers.
#
# The flat release layout publishes an artifact and its manifest as two separate
# files. Two independent moves can be interrupted between them, leaving a
# half-published release. To make publication recoverable we record a *pending
# journal* before the first move and only clear it after the second: a completed
# release is always the pair (artifact + manifest), and an interrupted one is
# detected and repaired or cleaned on the next run.
#
# The journal is UNTRUSTED INPUT. It lives on disk and can be malformed or
# tampered with between runs, and it names absolute paths the recovery code would
# otherwise move, delete or write to. Recovery therefore treats every recorded
# path as hostile:
#   - it must be strictly beneath a caller-permitted root (lexically AND by the
#     real, on-disk location, so a reparse point cannot redirect the action);
#   - it must equal the identity's expected artifact/manifest path when the
#     caller supplies them, so a journal can never reach a *different* release;
#   - the record must be internally consistent (required fields, a matching
#     version, both content hashes present);
#   - the present files must match the recorded hashes, and an orphan is deleted
#     only when it matches; and anything ambiguous fails closed (throws).
# A tampered journal must never be able to overwrite, move or recursively remove
# data outside the permitted roots, nor delete or bless a real release it did
# not create.
#
# Dot-sourced by build_release.ps1 and exercised by release_publish.tests.ps1.

Set-StrictMode -Version Latest

# The containment primitives (Assert-PathUnderRoot, Get-NormalizedFullPath,
# Get-RealPath) live with the other path guards; load them if not already.
if (-not (Get-Command Assert-PathUnderRoot -ErrorAction SilentlyContinue)) {
    . (Join-Path $PSScriptRoot 'workspace_paths.ps1')
}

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
        [Parameter(Mandatory)][string]$ArtifactSha256,
        [Parameter(Mandatory)][string]$ManifestSha256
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

# Fail closed unless $Path is strictly beneath at least one permitted root
# (a LEXICAL check: separators, traversal and case-fold). Reads only.
function Assert-AnyPermittedRoot {
    param(
        [Parameter(Mandatory)][AllowEmptyString()][string]$Path,
        [Parameter(Mandatory)][AllowEmptyCollection()][string[]]$Roots,
        [Parameter(Mandatory)][string]$What
    )
    foreach ($root in @($Roots)) {
        if ([string]::IsNullOrWhiteSpace($root)) { continue }
        try {
            [void](Assert-PathUnderRoot -Path $Path -Root $root)
            return
        } catch { }
    }
    throw ("REFUSED: pending-publication journal entry ($What) '$Path' is not strictly beneath any permitted root " +
           "([$(@($Roots) -join ', ')]); refusing to recover. Resolve manually.")
}

# Fail closed unless $Path is beneath a permitted root by its REAL, on-disk
# location. The lexical check cannot see a junction/symlink placed inside an
# approved root; this resolves the deepest existing ancestor of the target and
# requires its real path to be under a permitted root's real path. Reads only.
function Assert-RealContainment {
    param(
        [Parameter(Mandatory)][AllowEmptyString()][string]$Path,
        [Parameter(Mandatory)][AllowEmptyCollection()][string[]]$Roots,
        [Parameter(Mandatory)][string]$What
    )
    [void](Assert-AnyPermittedRoot -Path $Path -Roots $Roots -What $What)

    $existing = $Path
    while ($existing -and -not (Test-Path -LiteralPath $existing)) {
        $parent = Split-Path -Parent $existing
        if ([string]::IsNullOrWhiteSpace($parent) -or $parent -eq $existing) { $existing = ''; break }
        $existing = $parent
    }
    if ([string]::IsNullOrWhiteSpace($existing)) {
        throw "REFUSED: cannot resolve any existing location for '$Path' ($What); resolve manually."
    }
    # If the target itself exists, it must be a real file/dir at its literal
    # location: a symlink at the identity's own path could otherwise redirect a
    # delete to a different file inside the same permitted root.
    if (Test-Path -LiteralPath $Path) {
        $parentReal = Get-RealPath (Split-Path -Parent $Path)
        $expectedReal = Join-Path $parentReal (Split-Path -Leaf $Path)
        if (-not [string]::Equals((Get-RealPath $Path), $expectedReal, [StringComparison]::OrdinalIgnoreCase)) {
            throw "REFUSED: pending-publication journal entry ($What) '$Path' is a reparse point; refusing to recover. Resolve manually."
        }
    }
    $realExisting = Get-RealPath $existing
    foreach ($root in @($Roots)) {
        if ([string]::IsNullOrWhiteSpace($root)) { continue }
        if (-not (Test-Path -LiteralPath $root)) { continue }
        $realRoot = Get-RealPath $root
        if ([string]::Equals($realExisting, $realRoot, [StringComparison]::OrdinalIgnoreCase)) { return }
        if ($realExisting.StartsWith($realRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) { return }
    }
    throw ("REFUSED: pending-publication journal entry ($What) '$Path' resolves (through a reparse point) to " +
           "'$realExisting', outside every permitted root; refusing to recover. Resolve manually.")
}

# Resolve an interrupted publication for $Version. Returns one of:
#   none      - no pending journal (nothing to recover)
#   completed - both files are present and verified (journal cleared)
#   repaired  - the staged manifest was promoted; the pair is now complete
#   cleaned   - incomplete and unrepairable; the orphan file(s) were removed so
#               the version is not permanently blocked
# Throws (fail closed) when the journal is malformed/inconsistent, when a
# recorded path escapes the permitted roots (lexically or through a reparse
# point), when it is not the caller's expected artifact/manifest for this
# identity, or when present files do not match the recorded hashes.
#
# -AllowedRoots         roots the artifact and manifest may live under. Defaults
#                       to just -ReleaseDir. The release channel passes both
#                       release/ and portable/; qualification passes its own dir.
# -AllowedStagingRoots  roots a staged manifest may live under.
# -ExpectedArtifact / -ExpectedManifest
#                       the exact paths this identity owns; when supplied, the
#                       journal must name exactly these (else a tampered journal
#                       could delete a different real release).
function Recover-PendingPublication {
    param(
        [Parameter(Mandatory)][string]$ReleaseDir,
        [Parameter(Mandatory)][string]$Version,
        [AllowEmptyCollection()][string[]]$AllowedRoots,
        [AllowEmptyCollection()][string[]]$AllowedStagingRoots,
        [AllowEmptyString()][string]$ExpectedArtifact = '',
        [AllowEmptyString()][string]$ExpectedManifest = ''
    )
    $journal = Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $Version
    if (-not (Test-Path -LiteralPath $journal)) { return 'none' }

    # Parse defensively: the journal is untrusted and may be malformed.
    $raw = Get-Content -Raw -LiteralPath $journal
    $j = $null
    try { $j = $raw | ConvertFrom-Json } catch {
        throw "REFUSED: pending-publication journal '$journal' is not valid JSON; resolve manually."
    }
    if ($null -eq $j) {
        throw "REFUSED: pending-publication journal '$journal' is empty; resolve manually."
    }
    $names = @($j.PSObject.Properties.Name)
    # Every field we depend on must be present: a missing hash must never
    # silently disable verification, and a missing version must never skip the
    # identity check.
    foreach ($required in @('version', 'artifact', 'manifest', 'artifact_sha256', 'manifest_sha256')) {
        if ($names -notcontains $required) {
            throw "REFUSED: pending-publication journal '$journal' is missing '$required'; resolve manually."
        }
    }
    $artifact = [string]$j.artifact
    $manifest = [string]$j.manifest
    $artifactSha = [string]$j.artifact_sha256
    $manifestSha = [string]$j.manifest_sha256
    if ([string]::IsNullOrWhiteSpace($artifact) -or [string]::IsNullOrWhiteSpace($manifest)) {
        throw "REFUSED: pending-publication journal '$journal' has an empty artifact or manifest path; resolve manually."
    }
    if ([string]::IsNullOrWhiteSpace($artifactSha) -or [string]::IsNullOrWhiteSpace($manifestSha)) {
        throw "REFUSED: pending-publication journal '$journal' records an empty content hash; resolve manually."
    }
    # Recovery-state check: the recorded version must match the journal's name.
    $recordedVersion = [string]$j.version
    if ($recordedVersion -ne $Version) {
        throw "REFUSED: pending-publication journal '$journal' records version '$recordedVersion' but is filed under '$Version'; resolve manually."
    }
    $stagedManifest = if ($names -contains 'staged_manifest') { [string]$j.staged_manifest } else { '' }

    # Containment: never move, pair or delete anything outside the permitted
    # publication roots (lexically AND by real, on-disk location).
    $roots = @()
    if ($null -ne $AllowedRoots) { $roots = @($AllowedRoots) }
    if ($roots.Length -eq 0) { $roots = @($ReleaseDir) }
    [void](Assert-RealContainment -Path $artifact -Roots $roots -What 'artifact')
    [void](Assert-RealContainment -Path $manifest -Roots $roots -What 'manifest')
    if ([string]::Equals((Get-NormalizedFullPath $artifact), (Get-NormalizedFullPath $manifest),
                         [StringComparison]::OrdinalIgnoreCase)) {
        throw "REFUSED: pending-publication journal '$journal' records the same path for artifact and manifest; resolve manually."
    }

    # Identity binding: the journal may only name the artifact/manifest this
    # build identity actually owns. Without this, a tampered journal inside a
    # permitted root could name (and delete) a *different* real release.
    if (-not [string]::IsNullOrWhiteSpace($ExpectedArtifact)) {
        if (-not [string]::Equals((Get-NormalizedFullPath $artifact), (Get-NormalizedFullPath $ExpectedArtifact),
                                  [StringComparison]::OrdinalIgnoreCase)) {
            throw ("REFUSED: pending-publication journal '$journal' names artifact '$artifact' but the expected " +
                   "artifact for this identity is '$ExpectedArtifact'; resolve manually.")
        }
    }
    if (-not [string]::IsNullOrWhiteSpace($ExpectedManifest)) {
        if (-not [string]::Equals((Get-NormalizedFullPath $manifest), (Get-NormalizedFullPath $ExpectedManifest),
                                  [StringComparison]::OrdinalIgnoreCase)) {
            throw ("REFUSED: pending-publication journal '$journal' names manifest '$manifest' but the expected " +
                   "manifest for this identity is '$ExpectedManifest'; resolve manually.")
        }
    }

    $artifactPresent = (Test-Path -LiteralPath $artifact)
    $manifestPresent = (Test-Path -LiteralPath $manifest)

    if ($artifactPresent -and $manifestPresent) {
        $matchesJournal = ((Get-FileSha256 -Path $artifact) -eq $artifactSha) -and
                          ((Get-FileSha256 -Path $manifest) -eq $manifestSha)
        if ($matchesJournal) {
            Remove-Item -Force -LiteralPath $journal
            return 'completed'
        }
        throw "pending publication for $Version exists but its files do not match the journal; refusing to overwrite - resolve manually"
    }

    if ($artifactPresent -and -not $manifestPresent -and $stagedManifest -ne '' -and (Test-Path -LiteralPath $stagedManifest)) {
        # The staged manifest is untrusted too: it must live beneath a permitted
        # staging root before it can be promoted.
        $stagingRoots = @()
        if ($null -ne $AllowedStagingRoots) { $stagingRoots = @($AllowedStagingRoots) }
        if ($stagingRoots.Length -eq 0) {
            throw "REFUSED: pending publication for $Version names a staged manifest but no permitted staging root was provided; resolve manually."
        }
        [void](Assert-RealContainment -Path $stagedManifest -Roots $stagingRoots -What 'staged manifest')
        # Verify the present artifact and the staged manifest against the journal
        # before pairing them: a corrupt/partial/foreign artifact must never be
        # blessed as a complete publication just because a manifest could be
        # restored.
        if ((Get-FileSha256 -Path $artifact) -ne $artifactSha) {
            throw "pending publication for $Version has an artifact that does not match the journal; refusing to pair it with a manifest - resolve manually"
        }
        if ((Get-FileSha256 -Path $stagedManifest) -ne $manifestSha) {
            throw "pending publication for $Version has a staged manifest that does not match the journal; resolve manually"
        }
        Move-Item -LiteralPath $stagedManifest -Destination $manifest
        Remove-Item -Force -LiteralPath $journal
        return 'repaired'
    }

    # Incomplete and unrepairable: remove only what is verifiably ours (a file
    # that matches the hash recorded before the move) so the version can be
    # rebuilt. An unverifiable or mismatching file is never deleted.
    if ($artifactPresent -and (Get-FileSha256 -Path $artifact) -ne $artifactSha) {
        throw "REFUSED: pending publication for $Version has an orphan artifact that does not match the journal; refusing to delete it - resolve manually."
    }
    if ($manifestPresent -and (Get-FileSha256 -Path $manifest) -ne $manifestSha) {
        throw "REFUSED: pending publication for $Version has an orphan manifest that does not match the journal; refusing to delete it - resolve manually."
    }
    if ($artifactPresent) { Remove-Item -Force -LiteralPath $artifact }
    if ($manifestPresent) { Remove-Item -Force -LiteralPath $manifest }
    Remove-Item -Force -LiteralPath $journal
    return 'cleaned'
}
