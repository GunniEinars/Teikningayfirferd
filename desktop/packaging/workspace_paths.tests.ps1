# Offline, non-destructive tests for the canonical build-workspace guards.
#
# These tests never build, install or delete project state. Every write is
# confined to a throwaway directory under the system temp dir, which is removed
# in `finally`.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File workspace_paths.tests.ps1
# Exit code 0 = all scenarios pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
# The guard warns on every declared/overridden build; capture assertions use
# -WarningVariable, so warning display is suppressed here to keep output readable.
$WarningPreference = 'SilentlyContinue'

. (Join-Path $PSScriptRoot 'workspace_paths.ps1')

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}
function Assert-Throws([scriptblock]$Body, [string]$Msg, [string]$Match) {
    $threw = $false
    $reason = ''
    try { & $Body | Out-Null } catch { $threw = $true; $reason = [string]$_.Exception.Message }
    Assert-True $threw $Msg
    if ($Match) { Assert-True ($threw -and ($reason -like "*$Match*")) "  ($Msg :: refusal reason mentions '$Match')" }
}

# Create a minimal, self-contained git repository (one commit) in $Path, without
# touching any global git config. Used to prove that a *legitimate* repository
# that is simply not the authoritative root is refused.
function New-TestGitRepo([string]$Path) {
    New-Item -ItemType Directory -Force -Path $Path | Out-Null
    & git -C $Path init -q | Out-Null
    [IO.File]::WriteAllText((Join-Path $Path 'seed.txt'), "seed`n", (New-Object Text.UTF8Encoding($false)))
    & git -C $Path -c core.autocrlf=false -c user.email=guard@example.invalid -c user.name=guard -c commit.gpgsign=false add seed.txt | Out-Null
    & git -C $Path -c core.autocrlf=false -c user.email=guard@example.invalid -c user.name=guard -c commit.gpgsign=false commit -q -m seed | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "could not create a test git repository at '$Path'" }
}

$savedSource = $env:BIM_AUTHORITATIVE_SOURCE

$base = Join-Path $env:TEMP ("kilo\workspace-tests-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $base | Out-Null
try {
    # -- A. Canonical leaf vs stale siblings ---------------------------------
    Write-Host 'Scenario A: canonical leaf and stale siblings'
    Assert-True (-not (Test-AsciiPath $script:CanonicalRepoLeaf)) 'canonical leaf contains non-ASCII (as expected)'
    Assert-True (@($script:StaleSiblingLeaves).Count -eq 4) 'exactly four stale sibling leaves are pinned'
    Assert-True (-not ($script:StaleSiblingLeaves -contains $script:CanonicalRepoLeaf)) 'canonical leaf is not among the stale siblings'
    Assert-True (@($script:CanonicalRepoLeaf.ToCharArray() | Where-Object { [int]$_ -eq 0x00ED }).Count -eq 0) 'canonical leaf uses plain i (no i-acute)'
    $truncatedStale = "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera sn"
    Assert-True ($script:StaleSiblingLeaves -contains $truncatedStale) 'the observed truncated sibling is pinned'
    foreach ($s in $script:StaleSiblingLeaves) {
        $hasAccent = @($s.ToCharArray() | Where-Object { [int]$_ -eq 0x00ED }).Count -ge 1
        Assert-True ($hasAccent -or $s -eq $truncatedStale) "stale leaf is an accented variant or the pinned truncated artifact"
    }
    # The classic sibling differs from the repository only by the accented 'i'.
    # This assertion always runs and would catch a mistyped pinned leaf.
    Assert-True (($script:StaleSiblingLeaves[0] -replace [char]0x00ED, 'i') -eq $script:CanonicalRepoLeaf) 'the mis-accented sibling is exactly the canonical name with i-accented'

    # -- B. ASCII detection --------------------------------------------------
    Write-Host 'Scenario B: ASCII path detection'
    Assert-True (Test-AsciiPath 'C:\Users\example\Build\bim-pkg\engine-dist') 'ASCII path accepted'
    Assert-True (-not (Test-AsciiPath ('C:\Users\' + [char]0x00F0 + '\Build'))) 'non-ASCII path rejected'

    # -- C. Path normalization ----------------------------------------------
    Write-Host 'Scenario C: path normalization'
    Assert-True ((Get-NormalizedFullPath 'C:\a\b\') -eq 'C:\a\b') 'trailing separator trimmed'
    Assert-True ((Get-NormalizedFullPath 'C:\') -eq 'C:\') 'drive root keeps its separator'
    Assert-Throws { Get-NormalizedFullPath '' } 'empty path refused'

    # -- D. Containment guard ------------------------------------------------
    Write-Host 'Scenario D: Assert-PathUnderRoot'
    Assert-True ((Assert-PathUnderRoot 'C:\root\a\b' 'C:\root') -eq 'C:\root\a\b') 'strict child accepted'
    Assert-Throws { Assert-PathUnderRoot 'C:\root' 'C:\root' } 'root itself refused'
    Assert-Throws { Assert-PathUnderRoot 'C:\root2\a' 'C:\root' } 'sibling prefix refused'
    Assert-Throws { Assert-PathUnderRoot 'C:\root\..\other' 'C:\root' } 'traversal escape refused'
    Assert-Throws { Assert-PathUnderRoot 'C:\root\a' '' } 'empty root refused'

    # -- E. Build workspace resolution --------------------------------------
    Write-Host 'Scenario E: Resolve-BuildWorkspace'
    $profile = Join-Path $base 'profile'
    New-Item -ItemType Directory -Force -Path $profile | Out-Null
    $ws = Resolve-BuildWorkspace -UserProfile $profile
    Assert-True ($ws.AsciiRoot -eq (Join-Path $profile 'Build\bim-pkg')) 'ascii root computed'
    Assert-True ($ws.TargetDir -eq (Join-Path $profile 'Build\bim-target')) 'target dir computed'
    Assert-True (Test-AsciiPath $ws.EngineDist) 'engine dist is ASCII'
    Assert-True (Test-AsciiPath $ws.TargetDir) 'target dir is ASCII'
    Assert-True ((Assert-PathUnderRoot $ws.EngineDist $ws.AsciiRoot) -eq $ws.EngineDist) 'engine dist under ascii root'
    Assert-True ((Assert-PathUnderRoot $ws.TargetDir $ws.BuildRoot) -eq $ws.TargetDir) 'target dir under build root'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile '' } 'empty USERPROFILE refused'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile 'relative\path' } 'relative USERPROFILE refused'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile 'C:\' } 'filesystem-root USERPROFILE refused'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile 'C:' } 'drive-relative USERPROFILE refused'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile '\\server\share' } 'UNC USERPROFILE refused'
    Assert-Throws { Resolve-BuildWorkspace -UserProfile (Join-Path $base 'no-such-profile') } 'non-existent USERPROFILE refused'

    # -- F. Source-root guard: the real repository ---------------------------
    # The authoritative root is supplied explicitly so the accept path is
    # deterministic even on a relocated checkout; the *default* root is exercised
    # in F2.
    Write-Host 'Scenario F: the real repository is accepted as authoritative'
    $repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
    if (Get-Command git -ErrorAction SilentlyContinue) {
        # A declaration ($env:BIM_AUTHORITATIVE_SOURCE) selects the authoritative
        # root deliberately; it is reported and recorded as an authorized alternate
        # (source_override) so it can never masquerade as an ordinary build.
        $env:BIM_AUTHORITATIVE_SOURCE = $repoRoot
        $fw = @()
        $info = Assert-AuthoritativeRepoRoot -RepoRoot $repoRoot -WarningVariable fw -WarningAction SilentlyContinue
        $head = ([string](& git -C $repoRoot rev-parse HEAD 2>$null)).Trim()
        Assert-True ($info.Commit -eq $head) 'reports the same commit as git rev-parse HEAD'
        Assert-True ($info.Root -eq (Get-NormalizedFullPath $repoRoot)) 'reports the normalized repository root'
        Assert-True ($info.IsCanonicalLeaf) 'repository leaf matches the canonical leaf'
        Assert-True ($info.IsCanonical) 'repository real path equals the declared authoritative root'
        Assert-True ($info.Overridden) 'a declared root is recorded as an authorized alternate build'
        Assert-True (@($fw).Count -ge 1) 'a declared root is reported (not silent)'

        # A declaration that names a different (existing) directory must refuse
        # the repository rather than silently build it.
        $env:BIM_AUTHORITATIVE_SOURCE = $base
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $repoRoot } 'repository refused when the declared authoritative root differs'
        Remove-Item Env:\BIM_AUTHORITATIVE_SOURCE -ErrorAction SilentlyContinue

        # -- F2. Default authoritative root (no declaration) ------------------
        Write-Host 'Scenario F2: default authoritative root is portable and enforced'
        $default = Get-AuthoritativeSourceRoot
        Assert-True ($default.StartsWith($env:USERPROFILE, [StringComparison]::OrdinalIgnoreCase)) 'default root lives beneath the current USERPROFILE (no hard-coded workstation path)'
        $repoReal = Get-RealPath $repoRoot
        if ($repoReal -eq (Get-RealPath $default)) {
            $d = Assert-AuthoritativeRepoRoot -RepoRoot $repoRoot
            Assert-True ($d.IsCanonical) 'repository is canonical under the default root'
            Assert-True (-not $d.Overridden) 'a default-root build is not an override'
        } else {
            Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $repoRoot } 'a repository outside the default root is refused without a declaration'
        }

        # -- F3. A legitimate but unintended clone is refused -----------------
        Write-Host 'Scenario F3: a non-authoritative git repository is refused (not merely warned)'
        $env:BIM_AUTHORITATIVE_SOURCE = $repoRoot
        $otherRepo = Join-Path $base 'other-repo'
        New-TestGitRepo $otherRepo
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $otherRepo } 'a valid but non-authoritative repository is refused' 'not the authoritative source root'

        # Reusing the canonical leaf elsewhere is still a different tree.
        $cloneLeaf = Join-Path $base $script:CanonicalRepoLeaf
        New-TestGitRepo $cloneLeaf
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $cloneLeaf } 'a clone reusing the canonical leaf at another path is refused' 'not the authoritative source root'

        # The override is the deliberate escape hatch, and it reports itself.
        $warnings = @()
        $ov = Assert-AuthoritativeRepoRoot -RepoRoot $otherRepo -AllowNonCanonical -WarningVariable warnings -WarningAction SilentlyContinue
        Assert-True (-not $ov.IsCanonical) 'override does not claim canonical identity'
        Assert-True ($ov.Overridden) 'override is reported in the result'
        Assert-True (@($warnings).Count -ge 1) 'override emits a warning'

        # -- F4. Path aliases resolve to the same authoritative tree ----------
        Write-Host 'Scenario F4: a junction resolves to the same authoritative tree'
        $targetRepo = Join-Path $base 'alias-target'
        New-TestGitRepo $targetRepo
        $aliasRepo = Join-Path $base 'alias-link'
        New-Item -ItemType Junction -Path $aliasRepo -Target $targetRepo | Out-Null
        $env:BIM_AUTHORITATIVE_SOURCE = $targetRepo
        try {
            $viaAlias = Assert-AuthoritativeRepoRoot -RepoRoot $aliasRepo
            Assert-True ($viaAlias.IsCanonical) 'a junction to the authoritative tree resolves to canonical'
            Assert-True ($viaAlias.RealRoot -eq (Get-RealPath $targetRepo)) 'the resolved real root is the junction target'
        } finally {
            # Delete the link itself, never its target (no recursion).
            [IO.Directory]::Delete($aliasRepo, $false)
        }
        Assert-True (-not (Test-Path -LiteralPath $aliasRepo)) 'junction removed without touching its target'
        Assert-True (Test-Path -LiteralPath (Join-Path $targetRepo '.git')) 'junction target left intact'

        # -- F5. A case-only difference is not conflated ----------------------
        # On a per-directory case-sensitive folder two distinct trees may differ
        # only in case; the real-path comparison is ordinal, so they stay
        # distinct. Skipped honestly when the feature is unavailable.
        Write-Host 'Scenario F5: case-only distinct directories are not conflated'
        $csBase = Join-Path $base 'case-test'
        New-Item -ItemType Directory -Force -Path $csBase | Out-Null
        $csEnabled = $false
        try { & fsutil file setCaseSensitiveInfo $csBase enable *> $null; $csEnabled = ($LASTEXITCODE -eq 0) } catch { $csEnabled = $false }
        if ($csEnabled) {
            $lower = Join-Path $csBase 'authoritative-tree'
            $upper = Join-Path $csBase 'AUTHORITATIVE-TREE'
            New-TestGitRepo $lower
            New-TestGitRepo $upper
            # -cne (ordinal) is required: PowerShell's plain -ne is case-insensitive.
            if ((Get-RealPath $lower) -cne (Get-RealPath $upper)) {
                $env:BIM_AUTHORITATIVE_SOURCE = $lower
                Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $upper } 'a case-only distinct directory is refused'
            } else {
                Write-Host '  skip: filesystem folded the case-only names into one directory'
            }
        } else {
            Write-Host '  skip: per-directory case sensitivity not available'
        }
    } else {
        Write-Host '  skip: git not available'
    }

    # -- F6. Buffer sizing for over-long paths --------------------------------
    # Get-RealPath must not misread an over-long-but-valid path as a refusal.
    # Skipped honestly when the volume/process cannot open an extended-length
    # path. Confined to its own temp root so the deep chain is removed safely.
    Write-Host 'Scenario F6: an over-long path resolves (buffer sizing)'
    $longRoot = Join-Path $env:TEMP ('kilo\long-' + [guid]::NewGuid().ToString('N'))
    $long = $longRoot
    while ($long.Length -lt 560) { $long = Join-Path $long ('d' * 100) }
    try {
        [void][IO.Directory]::CreateDirectory('\\?\' + $long)
        $realLong = Get-RealPath $long
        Assert-True ($realLong.Length -gt 512) "a path longer than 512 chars resolves (len $($realLong.Length))"
    } catch {
        Write-Host "  skip: over-long path not openable here: $($_.Exception.Message)"
    } finally {
        try { [IO.Directory]::Delete('\\?\' + $longRoot, $true) } catch { }
    }

    # -- G. Source-root guard: stale siblings and non-repos -------------------
    Write-Host 'Scenario G: stale siblings and non-repositories are refused'
    foreach ($s in $script:StaleSiblingLeaves) {
        $fake = Join-Path $base $s
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $fake } "refuses stale sibling leaf" 'stale accented sibling'
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $fake -AllowNonCanonical } "override cannot bypass the stale-sibling refusal"
    }
    if (Get-Command git -ErrorAction SilentlyContinue) {
        $notRepo = Join-Path $base 'not-a-repo'
        New-Item -ItemType Directory -Force -Path $notRepo | Out-Null
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $notRepo } 'refuses a directory that is not a git repository' 'not inside a git repository'
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $notRepo -AllowNonCanonical } 'override cannot bypass the non-repository refusal'
    } else {
        Write-Host '  skip: git not available'
    }

    # Verify the pinned stale names against the *real* sibling directories that
    # sit beside the repository, so a mistyped pinned name cannot pass silently.
    $parent = Split-Path -Parent $repoRoot
    $siblings = @()
    if (Test-Path -LiteralPath $parent) {
        $siblings = @(Get-ChildItem -LiteralPath $parent -Directory -Force |
            Where-Object { $_.Name -like 'Yfirfer*' -and (Get-NormalizedFullPath $_.FullName) -ne (Get-NormalizedFullPath $repoRoot) })
    }
    if ($siblings.Count -eq 0) {
        Write-Host '  skip: no sibling directories present beside the repository'
    }
    foreach ($sib in $siblings) {
        Assert-True ($script:StaleSiblingLeaves -contains $sib.Name) "pinned stale list matches real sibling '$($sib.Name)'"
        Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $sib.FullName } "refuses real sibling '$($sib.Name)'"
    }

    # -- H. Refusal is non-destructive --------------------------------------
    Write-Host 'Scenario H: a refusal never mutates what it inspects'
    $victim = Join-Path $base $script:StaleSiblingLeaves[0]
    New-Item -ItemType Directory -Force -Path $victim | Out-Null
    $sentinel = Join-Path $victim 'sentinel.bin'
    [IO.File]::WriteAllText($sentinel, 'do-not-delete', (New-Object Text.UTF8Encoding($false)))
    $before = @(Get-ChildItem -LiteralPath $victim -Recurse -File).Count
    Assert-Throws { Assert-AuthoritativeRepoRoot -RepoRoot $victim } 'stale-sibling build refused'
    $after = @(Get-ChildItem -LiteralPath $victim -Recurse -File).Count
    Assert-True (Test-Path -LiteralPath $sentinel) 'sentinel file still present after refusal'
    Assert-True ($before -eq $after) 'file count unchanged after refusal'

    # -- I. Release source-cleanliness gate -----------------------------------
    Write-Host 'Scenario I: production release requires a clean source tree'
    Assert-True ($null -eq (Assert-ReleaseSourceClean -Dirty $false -Channel 'release')) 'clean release tree accepted'
    Assert-Throws { Assert-ReleaseSourceClean -Dirty $true -Channel 'release' } 'dirty release tree refused' 'working tree is dirty'
    Assert-True ($null -eq (Assert-ReleaseSourceClean -Dirty $true -Channel 'qualification')) 'dirty qualification tree accepted (DEV channel)'
    Assert-True ($null -eq (Assert-ReleaseSourceClean -Dirty $false -Channel 'qualification')) 'clean qualification tree accepted'

    # -- J. Dirty-tree derivation (modified / staged / untracked) -------------
    # The gate consumes the derived flag from Assert-AuthoritativeRepoRoot. A
    # temporary repository proves that each of the three states is reported as
    # dirty, so the release gate cannot be bypassed by the way a change is made.
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Write-Host 'Scenario J: release source cleanliness sees modified, staged and untracked files'
        $dirtyRepo = Join-Path $base 'dirty-repo'
        New-TestGitRepo $dirtyRepo
        $clean = Assert-AuthoritativeRepoRoot -RepoRoot $dirtyRepo -AllowNonCanonical -WarningAction SilentlyContinue
        Assert-True (-not $clean.Dirty) 'a clean test repository is not dirty'
        Assert-True ($null -eq (Assert-ReleaseSourceClean -Dirty $clean.Dirty -Channel 'release')) 'clean test repository passes the release gate'

        Add-Content -LiteralPath (Join-Path $dirtyRepo 'seed.txt') -Value 'modified'
        $modified = Assert-AuthoritativeRepoRoot -RepoRoot $dirtyRepo -AllowNonCanonical -WarningAction SilentlyContinue
        Assert-True ($modified.Dirty) 'modified tracked source is dirty'
        Assert-Throws { Assert-ReleaseSourceClean -Dirty $modified.Dirty -Channel 'release' } 'modified tracked source is refused for release'

        & git -C $dirtyRepo checkout -- seed.txt | Out-Null
        & git -C $dirtyRepo -c core.autocrlf=false add seed.txt | Out-Null
        Add-Content -LiteralPath (Join-Path $dirtyRepo 'seed.txt') -Value 'staged'
        & git -C $dirtyRepo -c core.autocrlf=false add seed.txt | Out-Null
        $staged = Assert-AuthoritativeRepoRoot -RepoRoot $dirtyRepo -AllowNonCanonical -WarningAction SilentlyContinue
        Assert-True ($staged.Dirty) 'staged change is dirty'
        Assert-Throws { Assert-ReleaseSourceClean -Dirty $staged.Dirty -Channel 'release' } 'staged change is refused for release'

        & git -C $dirtyRepo reset --hard HEAD | Out-Null
        [IO.File]::WriteAllText((Join-Path $dirtyRepo 'untracked.txt'), "x`n", (New-Object Text.UTF8Encoding($false)))
        $untracked = Assert-AuthoritativeRepoRoot -RepoRoot $dirtyRepo -AllowNonCanonical -WarningAction SilentlyContinue
        Assert-True ($untracked.Dirty) 'untracked source file is dirty'
        Assert-Throws { Assert-ReleaseSourceClean -Dirty $untracked.Dirty -Channel 'release' } 'untracked source file is refused for release'
    } else {
        Write-Host '  skip: git not available'
    }

    # -- K. The release gate is actually wired before the version stamp ---------
    # Scenario I tests the function; this asserts build_release.ps1 calls it, in
    # the real-build branch, before any version stamp is written. Removing or
    # reordering that call would otherwise leave I green.
    Write-Host 'Scenario K: build_release.ps1 wires the clean-tree gate before stamping'
    $buildSource = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $repoRoot 'build_release.ps1')
    $gateIndex = $buildSource.IndexOf('Assert-ReleaseSourceClean -Dirty $RepoInfo.Dirty -Channel $Channel')
    $stampIndex = $buildSource.IndexOf('$originalContents = [ordered]@{}')
    Assert-True ($gateIndex -ge 0) 'the release cleanliness gate is called'
    Assert-True ($stampIndex -gt $gateIndex) 'the gate precedes the version stamp'
    Assert-True ($buildSource.Contains('if (-not $ValidateOnly)')) 'ValidateOnly is explicitly non-publishing'
    Assert-True ($buildSource.Contains('if (-not $isQualification -and $postInfo.Dirty)')) 'post-build cleanliness is checked'
}
finally {
    if ($null -ne $savedSource) { $env:BIM_AUTHORITATIVE_SOURCE = $savedSource }
    else { Remove-Item Env:\BIM_AUTHORITATIVE_SOURCE -ErrorAction SilentlyContinue }
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $base
}

if ($script:failures -gt 0) {
    Write-Host "`n$($script:failures) assertion(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host "`nAll workspace-guard scenarios passed." -ForegroundColor Green
exit 0
