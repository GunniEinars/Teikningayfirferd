<#
.SYNOPSIS
    Preview or remove regenerable Teikningayfirferd development artifacts.

.DESCRIPTION
    Non-destructive by default: prints the exact paths and sizes it would remove.
    Nothing is deleted until -Execute is supplied.

    The script is intentionally narrow. It only removes build/test products that
    the repository already treats as disposable:

      PythonCaches   .pytest_cache and __pycache__ inside the source tree
      RustTarget     the configured Cargo target directory and any stale
                     repository-local target directory
      FrontendBundle desktop/dist (Vite output; rebuilt by npm run build)
      BuildStaging   the ASCII staging workspace used by build_release.ps1
      StagedEngine   desktop/src-tauri/engine (opt-in; rebuilt by a freeze/build)
      NodeModules    desktop/node_modules (opt-in; restored by npm ci/install)

    It NEVER touches:
      - the installed application or %LOCALAPPDATA%\Teikningayfirferd;
      - bim_review_engine/data (local development databases/test projects);
      - snapshots (accepted evidence);
      - bim_review_engine/bim_engine/ocr_models (pinned models);
      - dist/phase6c/release (release installers and build manifests);
      - .venv-ocr (the local OCR qualification environment);
      - Git history, branches, worktrees or untracked source.

    Requires no administrator rights.

.PARAMETER RepoRoot
    The canonical repository root. Defaults to the directory containing this
    script. The canonical source-root guard still runs and refuses a stale
    accented sibling, a clone or a relocated tree unless the repository policy
    explicitly authorizes an alternate root.

.PARAMETER Categories
    One or more categories to inspect. Default:
    PythonCaches, RustTarget, FrontendBundle, BuildStaging.

.PARAMETER Execute
    Actually remove the previewed paths. Without this switch the script only
    reports.

.EXAMPLE
    .\clean_dev_workspace.ps1

.EXAMPLE
    .\clean_dev_workspace.ps1 -Execute -Categories PythonCaches,FrontendBundle

.EXAMPLE
    .\clean_dev_workspace.ps1 -Execute -Categories RustTarget,BuildStaging
#>
[CmdletBinding()]
param(
    [string]$RepoRoot,
    [ValidateSet('PythonCaches', 'RustTarget', 'FrontendBundle', 'BuildStaging', 'StagedEngine', 'NodeModules')]
    [string[]]$Categories = @('PythonCaches', 'RustTarget', 'FrontendBundle', 'BuildStaging'),
    [switch]$Execute
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) {
    $PSScriptRoot
}
else {
    Split-Path -Parent $MyInvocation.MyCommand.Path
}
if ([string]::IsNullOrWhiteSpace($RepoRoot)) { $RepoRoot = $scriptDir }

. (Join-Path $scriptDir 'desktop\packaging\workspace_paths.ps1')

function Get-PathSize([string]$Path) {
    $files = @(Get-ChildItem -LiteralPath $Path -Recurse -Force -File -ErrorAction SilentlyContinue)
    $bytes = [long]0
    if ($files.Count -gt 0) { $bytes = [long](($files | Measure-Object -Property Length -Sum).Sum) }
    return [pscustomobject]@{ Bytes = $bytes; Files = [int]$files.Count }
}

function Add-Candidate {
    param(
        [System.Collections.ArrayList]$List,
        [string]$Path,
        [string]$Category
    )
    if (-not (Test-Path -LiteralPath $Path)) { return }
    $size = Get-PathSize $Path
    [void]$List.Add([pscustomobject]@{
        Category = $Category
        Path = $Path
        Bytes = $size.Bytes
        Files = $size.Files
    })
}

# --- Explicit root and source identity --------------------------------------
$root = Get-NormalizedFullPath $RepoRoot
$info = Assert-AuthoritativeRepoRoot -RepoRoot $root
Write-Host "Repository: $($info.RealRoot)"
Write-Host "Commit:     $($info.Commit)"
Write-Host "Dirty:      $($info.Dirty)"

$protectedRoots = @(
    (Join-Path $env:LOCALAPPDATA 'Teikningayfirferd'),
    (Join-Path $root 'bim_review_engine\data'),
    (Join-Path $root 'snapshots'),
    (Join-Path $root 'bim_review_engine\bim_engine\ocr_models'),
    (Join-Path $root 'dist\phase6c\release'),
    (Join-Path $root '.venv-ocr'),
    (Join-Path $root '.git')
)

function Assert-NotProtected([string]$Path) {
    $p = Get-NormalizedFullPath $Path
    foreach ($prot in $protectedRoots) {
        $r = Get-NormalizedFullPath $prot
        if ($p -eq $r -or $p.StartsWith($r + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw "REFUSED: '$p' is inside a protected path '$r'."
        }
    }
}

$ws = Resolve-BuildWorkspace -UserProfile $env:USERPROFILE
$candidates = New-Object System.Collections.ArrayList

foreach ($category in $Categories) {
    switch ($category) {
        'PythonCaches' {
            $cacheDirs = @(Get-ChildItem -LiteralPath $root -Recurse -Force -Directory -ErrorAction SilentlyContinue |
                Where-Object {
                    ($_.Name -eq '.pytest_cache' -or $_.Name -eq '__pycache__') -and
                    $_.FullName -notmatch '\\\.git\\|\\\.venv-ocr\\|\\node_modules\\|\\bim_review_engine\\data\\|\\snapshots\\|\\dist\\'
                })
            foreach ($c in $cacheDirs) {
                Assert-NotProtected $c.FullName
                Assert-PathUnderRoot $c.FullName $root | Out-Null
                Add-Candidate -List $candidates -Path $c.FullName -Category $category
            }
        }
        'RustTarget' {
            $targets = @(
                $ws.TargetDir,
                (Join-Path $root 'desktop\src-tauri\target')
            ) | Select-Object -Unique
            foreach ($t in $targets) {
                if (Test-Path -LiteralPath $t) {
                    Assert-NotProtected $t
                    if ((Get-NormalizedFullPath $t).StartsWith((Get-NormalizedFullPath $ws.BuildRoot), [StringComparison]::OrdinalIgnoreCase)) {
                        Assert-PathUnderRoot $t $ws.BuildRoot | Out-Null
                    }
                    else {
                        Assert-PathUnderRoot $t $root | Out-Null
                    }
                    Add-Candidate -List $candidates -Path $t -Category $category
                }
            }
        }
        'FrontendBundle' {
            $bundle = Join-Path $root 'desktop\dist'
            if (Test-Path -LiteralPath $bundle) {
                Assert-NotProtected $bundle
                Assert-PathUnderRoot $bundle $root | Out-Null
                Add-Candidate -List $candidates -Path $bundle -Category $category
            }
        }
        'BuildStaging' {
            foreach ($p in @($ws.AsciiRoot, $ws.EngineDist, $ws.EngineWork, $ws.Staging)) {
                if (Test-Path -LiteralPath $p) {
                    Assert-NotProtected $p
                    Assert-PathUnderRoot $p $ws.BuildRoot | Out-Null
                    Add-Candidate -List $candidates -Path $p -Category $category
                }
            }
        }
        'StagedEngine' {
            $engine = Join-Path $root 'desktop\src-tauri\engine'
            if (Test-Path -LiteralPath $engine) {
                Assert-NotProtected $engine
                Assert-PathUnderRoot $engine $root | Out-Null
                Add-Candidate -List $candidates -Path $engine -Category $category
            }
        }
        'NodeModules' {
            $modules = Join-Path $root 'desktop\node_modules'
            if (Test-Path -LiteralPath $modules) {
                Assert-NotProtected $modules
                Assert-PathUnderRoot $modules $root | Out-Null
                Add-Candidate -List $candidates -Path $modules -Category $category
            }
        }
    }
}

# De-duplicate nested staging paths (AsciiRoot contains EngineDist/EngineWork).
$seen = @{}
$unique = New-Object System.Collections.ArrayList
foreach ($c in $candidates) {
    $key = (Get-NormalizedFullPath $c.Path)
    if ($seen.ContainsKey($key)) { continue }
    $parentAlreadySelected = $false
    foreach ($k in $seen.Keys) {
        if ($key.StartsWith($k + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            $parentAlreadySelected = $true
            break
        }
    }
    if ($parentAlreadySelected) { continue }
    $seen[$key] = $true
    [void]$unique.Add($c)
}

$totalBytes = [long]0
if ($unique.Count -gt 0) { $totalBytes = [long](($unique | Measure-Object -Property Bytes -Sum).Sum) }

Write-Host ''
Write-Host 'Candidate cleanup paths:'
if ($unique.Count -eq 0) {
    Write-Host '  (none)'
}
else {
    foreach ($c in $unique | Sort-Object Category, Path) {
        Write-Host ("  [{0}] {1,10:N1} MiB  {2}" -f $c.Category, ($c.Bytes / 1MB), $c.Path)
    }
}
Write-Host ''
Write-Host ("Total: {0:N1} MiB ({1:N2} GiB) across {2} path(s)." -f ($totalBytes / 1MB), ($totalBytes / 1GB), $unique.Count)

if (-not $Execute) {
    Write-Host 'DRY RUN: no files were changed. Re-run with -Execute to remove these paths.'
    exit 0
}

$markers = @(
    $root,
    $ws.TargetDir,
    $ws.AsciiRoot,
    'bim_bridge.py',
    'bim_bridge',
    'Teikningayfirferd'
)
$busy = @()
$processCandidates = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '^(cargo|rustc|msbuild|makensis|bim_bridge|Teikningayfirferd|python|pythonw|node)(\.exe)?$' })
foreach ($p in $processCandidates) {
    $name = [string]$p.Name
    $cmd = [string]$p.CommandLine
    $isOurs = ($name -match '^(bim_bridge|Teikningayfirferd)') -or
              ($cmd.Length -gt 0 -and @($markers | Where-Object {
                  $cmd.IndexOf($_, [StringComparison]::OrdinalIgnoreCase) -ge 0
              }).Count -gt 0)
    if ($isOurs) { $busy += $p }
}
if ($busy.Count -gt 0) {
    $ids = @($busy | ForEach-Object { "$($_.Name)#$($_.ProcessId)" }) -join ', '
    throw "REFUSED: a build/application process from this workspace is active: $ids."
}

foreach ($c in $unique | Sort-Object { $_.Path.Length } -Descending) {
    Assert-NotProtected $c.Path
    if (-not (Test-Path -LiteralPath $c.Path)) { continue }
    if ($c.Category -eq 'RustTarget' -and
        (Get-NormalizedFullPath $c.Path) -eq (Get-NormalizedFullPath $ws.TargetDir)) {
        Push-Location (Join-Path $root 'desktop\src-tauri')
        try {
            & cargo clean
            if ($LASTEXITCODE -ne 0) { throw 'cargo clean failed.' }
        }
        finally { Pop-Location }
        if (Test-Path -LiteralPath $c.Path) {
            throw "REFUSED: cargo clean did not remove '$($c.Path)'."
        }
        Write-Host "cleaned via cargo clean: $($c.Path)"
        continue
    }
    Remove-Item -LiteralPath $c.Path -Recurse -Force
    Write-Host "removed: $($c.Path)"
}

Write-Host ("Removed {0:N1} MiB." -f ($totalBytes / 1MB))
exit 0
