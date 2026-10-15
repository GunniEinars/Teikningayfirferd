<#
.SYNOPSIS
    Reproducible one-command release build for Teikningayfirferð.

.DESCRIPTION
    Produces either the *installed* Windows application (a Tauri 2 NSIS setup
    executable) or the *portable* ZIP distribution. The two modes use the same
    freshly frozen Python engine but keep completely separate per-user data roots,
    so an installed build can never overwrite portable data and vice-versa.

    Steps:
      1. Validate the toolchain (Python 3.12 + PyMuPDF, Node/npm, Rust GNU
         toolchain, MinGW, the Tauri CLI and the NSIS tools).
      2. Refuse to republish an already-published version BEFORE touching any file.
      3. Optionally set the release version; the original files are ALWAYS
         restored afterwards (finally), including after build failures.
      4. Freeze the analysis engine with PyInstaller (onedir), stage it into
         src-tauri/engine, and assert the staged tree matches the fresh freeze.
      5. Build the frontend and the Tauri application for x86_64-pc-windows-gnu.
      6. installed: build the NSIS .exe (currentUser) in a cleaned bundle dir and
         assert the exact expected product/version/arch artifact name.
         portable:  produce the portable ZIP.
      7. Publish atomically: build/verify in a staging dir, then promote the
         installer + manifest only if the version is not already published.

    The GNU toolchain is used exclusively. MSVC is never selected. An existing
    release artifact is never overwritten; require a new version instead.

.PARAMETER Mode
    installed (default) or portable.

.PARAMETER Version
    Optional semantic version (e.g. 0.5.5). When supplied, tauri.conf.json,
    Cargo.toml and package.json are updated before building and restored after.
    When omitted, the version currently recorded in tauri.conf.json is used.

.PARAMETER AllowNonCanonicalSource
    Deliberate override for an explicitly authorized alternate build (CI, a
    relocated checkout, or another developer). By default the script refuses to
    run unless the source root resolves to the authoritative root (see BUILD.md
    "Canonical workspace layout"). With this switch the build proceeds from the
    current tree, prints a warning, and records source_override=true in the
    manifest. To make a relocated/CI tree the authoritative root instead, set the
    machine-local $env:BIM_AUTHORITATIVE_SOURCE to that path; a declared root is
    likewise reported and recorded as source_override=true.

.EXAMPLE
    ./build_release.ps1 -Mode installed
    ./build_release.ps1 -Mode installed -Version 0.5.5
    ./build_release.ps1 -Mode portable
    ./build_release.ps1 -Mode installed -AllowNonCanonicalSource   # authorized alternate tree
#>
[CmdletBinding()]
param(
    [ValidateSet("installed", "portable")]
    [string]$Mode = "installed",
    [string]$Version,
    [switch]$AllowNonCanonicalSource
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# --- Locations -----------------------------------------------------------------
$RepoRoot   = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDir = Join-Path $RepoRoot "desktop"
$SrcTauri   = Join-Path $DesktopDir "src-tauri"
$SpecPath   = Join-Path $DesktopDir "packaging\bim_bridge.spec"
$StageDir   = Join-Path $SrcTauri "engine"

# Canonical workspace guards + crash-recoverable publication helpers.
. (Join-Path $DesktopDir "packaging\workspace_paths.ps1")
. (Join-Path $DesktopDir "packaging\release_publish.ps1")

# --- Authoritative-source guard (runs BEFORE any file operation) --------------
# Refuses a stale, similarly named sibling; a directory that is not a git
# repository; a tree whose git toplevel is not this build root; and - by real,
# on-disk path - any source tree that is not the authoritative root (including a
# legitimate but unintended clone). A normal build therefore runs only from the
# authoritative repository. An explicitly authorized alternate build (CI,
# relocation, another developer) must pass -AllowNonCanonicalSource, or declare
# its root with $env:BIM_AUTHORITATIVE_SOURCE; the guard then reports it
# (warning) and the manifest records source_override=true. This is the only place
# the source root is decided; never retype the Icelandic path by hand.
$RepoInfo = Assert-AuthoritativeRepoRoot -RepoRoot $RepoRoot -AllowNonCanonical:$AllowNonCanonicalSource

# ASCII-only working locations (the GNU linker/windres cannot read non-ASCII
# paths, and this repository folder name contains Icelandic characters). Every
# path is derived from a validated USERPROFILE and asserted to be ASCII, so a
# malformed environment cannot steer a build or a recursive delete.
$ws = Resolve-BuildWorkspace -UserProfile $env:USERPROFILE
$AsciiRoot  = $ws.AsciiRoot
$EngineDist = $ws.EngineDist
$EngineWork = $ws.EngineWork
$TargetDir  = $ws.TargetDir
$Staging    = $ws.Staging
$Triple     = "x86_64-pc-windows-gnu"
$Utf8NoBom  = New-Object System.Text.UTF8Encoding($false)

$ReleaseRoot = Join-Path $RepoRoot "dist\phase6c"
$ReleaseDir  = Join-Path $ReleaseRoot "release"
$PortableDir = Join-Path $ReleaseRoot "portable"

$ConfPath  = Join-Path $SrcTauri "tauri.conf.json"
$CargoPath = Join-Path $SrcTauri "Cargo.toml"
$PkgPath   = Join-Path $DesktopDir "package.json"

function Step($msg) { Write-Host "`n=== $msg ===" -ForegroundColor Cyan }
function Fail($msg) { throw "BUILD FAILED: $msg" }
function Read-Utf8([string]$p) { [IO.File]::ReadAllText($p, [Text.Encoding]::UTF8) }
function Write-Utf8([string]$p, [string]$t) { [IO.File]::WriteAllText($p, $t, $Utf8NoBom) }
function Norm([string]$s) { return $s.Normalize([Text.NormalizationForm]::FormC) }

# Replace only the FIRST occurrence, case-sensitively. A 4-argument static
# [regex]::Replace(text, pattern, replacement, 1) would bind `1` to
# RegexOptions.IgnoreCase (not a count), so use the instance overload.
function Replace-First([string]$text, [string]$pattern, [string]$replacement) {
    $re = [regex]::new($pattern, [Text.RegularExpressions.RegexOptions]::Multiline)
    return $re.Replace($text, $replacement, 1)
}

# Deterministic SHA-256 over a directory tree (relative path + size + file hash).
function Get-TreeHash([string]$dir) {
    $full = (Resolve-Path -LiteralPath $dir).Path
    $sb = New-Object System.Text.StringBuilder
    foreach ($f in (Get-ChildItem -Recurse -File -LiteralPath $full | Sort-Object FullName)) {
        $rel = $f.FullName.Substring($full.Length).TrimStart('\')
        $h = (Get-FileHash -Algorithm SHA256 -LiteralPath $f.FullName).Hash
        [void]$sb.Append($rel).Append('|').Append($f.Length).Append('|').Append($h).Append("`n")
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    $digest = $sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($sb.ToString()))
    return (($digest | ForEach-Object { $_.ToString('x2') }) -join '')
}

# Write a file, retrying briefly to survive transient locks (e.g. an IDE or
# rust-analyzer holding a memory-mapped Cargo.toml). Returns $true on success.
function Write-Utf8-Retry([string]$p, [string]$t) {
    for ($i = 0; $i -lt 12; $i++) {
        try { [IO.File]::WriteAllText($p, $t, $Utf8NoBom); return $true }
        catch { Start-Sleep -Milliseconds 300 }
    }
    return $false
}

# --- 1. Toolchain validation ---------------------------------------------------
Step "Validating toolchain"

foreach ($tool in @("python", "node", "npm", "cargo")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        Fail "required tool '$tool' was not found on PATH"
    }
}
# Locate the MinGW-w64 GCC (Windows GNU toolchain). Never MSVC.
$mingwCandidates = @("C:\msys64\mingw64\bin")
if ($env:MSYS2_ROOT) { $mingwCandidates += (Join-Path $env:MSYS2_ROOT "mingw64\bin") }
$MingwBin = $mingwCandidates |
    Where-Object { Test-Path (Join-Path $_ "x86_64-w64-mingw32-gcc.exe") } |
    Select-Object -First 1
if (-not $MingwBin) {
    $g = Get-Command x86_64-w64-mingw32-gcc -ErrorAction SilentlyContinue
    if ($g) { $MingwBin = Split-Path -Parent $g.Source }
}
if (-not $MingwBin) {
    Fail "MinGW-w64 GCC (x86_64-w64-mingw32-gcc) not found; install MSYS2 mingw-w64 or add it to PATH"
}
$engineCheck = & python -c "import fitz; print(fitz.__doc__.split(':')[0])" 2>&1
if ($LASTEXITCODE -ne 0) { Fail "PyMuPDF (fitz) is not importable in the build Python" }
Write-Host "Python engine: $engineCheck"

$tauriCmd = $null
& cargo tauri --version *> $null
if ($LASTEXITCODE -eq 0) {
    $tauriCmd = @("cargo", "tauri")
} elseif (Test-Path (Join-Path $DesktopDir "node_modules\.bin\tauri.cmd")) {
    $tauriCmd = @("npx", "tauri")
} else {
    Fail "Tauri CLI not found (need 'cargo tauri' or the @tauri-apps/cli dev dependency)"
}
Write-Host "Tauri CLI: $((& $tauriCmd[0] $tauriCmd[1] --version) 2>&1)"

if (-not (Test-Path $SpecPath)) { Fail "engine spec not found: $SpecPath" }

# --- 2. Decide the release version and refuse duplicate publication FIRST ------
if ($Version -and ($Version -notmatch '^\d+\.\d+\.\d+$')) {
    Fail "Version must be MAJOR.MINOR.PATCH"
}
$targetVersion = if ($Version) { $Version } else { ((Read-Utf8 $ConfPath) | ConvertFrom-Json).version }

# Resolve any interrupted publication for this version BEFORE the duplicate
# pre-checks, so a half-published release is repaired or cleaned instead of
# permanently blocking the version. A completed pair is left immutable.
if (Test-Path $ReleaseDir) {
    $recovery = Recover-PendingPublication -ReleaseDir $ReleaseDir -Version $targetVersion
    if ($recovery -ne 'none') {
        Write-Host "Recovered interrupted publication for $targetVersion ($recovery)"
    }
}

if ($Mode -eq "installed") {
    $FinalName = "Teikningayfirferd-Setup-$targetVersion-x64.exe"
    if (Test-Path (Join-Path $ReleaseDir $FinalName)) {
        Fail "release $FinalName already exists; use a new -Version (no silent re-release)"
    }
    if (Test-Path (Join-Path $ReleaseDir "build-manifest-$targetVersion.json")) {
        Fail "manifest for $targetVersion already exists; use a new -Version"
    }
} else {
    $zipName = "Teikningayfirferd-portable-$targetVersion.zip"
    if (Test-Path (Join-Path $PortableDir $zipName)) {
        Fail "portable release $zipName already exists; use a new -Version"
    }
    if (Test-Path (Join-Path $ReleaseDir "build-manifest-$targetVersion.json")) {
        Fail "manifest for $targetVersion already exists; use a new -Version"
    }
}
$originalContents = $null

try {
    # --- 3. Apply the version (restored in finally) ---------------------------
    if ($Version) {
        Step "Setting release version to $Version"
        # Capture every tracked file a version bump can touch, including Cargo.lock
        # (cargo rewrites the bumped crate version there during the build).
        $versionFiles = @($ConfPath, $CargoPath, $PkgPath)
        $cargoLock = Join-Path $SrcTauri "Cargo.lock"
        if (Test-Path $cargoLock) { $versionFiles += $cargoLock }
        $pkgLock = Join-Path $DesktopDir "package-lock.json"
        if (Test-Path $pkgLock) { $versionFiles += $pkgLock }
        $originalContents = [ordered]@{}
        foreach ($p in $versionFiles) { $originalContents[$p] = Read-Utf8 $p }

        if (-not (Write-Utf8-Retry $ConfPath (Replace-First (Read-Utf8 $ConfPath) '"version"\s*:\s*"[^"]+"' "`"version`": `"$Version`""))) { Fail "could not write tauri.conf.json" }
        if (-not (Write-Utf8-Retry $CargoPath (Replace-First (Read-Utf8 $CargoPath) '^(version\s*=\s*)"[^"]+"' "`$1`"$Version`""))) { Fail "could not write Cargo.toml" }
        if (-not (Write-Utf8-Retry $PkgPath (Replace-First (Read-Utf8 $PkgPath) '"version"\s*:\s*"[^"]+"' "`"version`": `"$Version`""))) { Fail "could not write package.json" }

        if (-not ((Read-Utf8 $ConfPath) -match [regex]::Escape("`"version`": `"$Version`""))) { Fail "version was not applied to tauri.conf.json" }
        if (-not ((Read-Utf8 $CargoPath) -match [regex]::Escape("version = `"$Version`""))) { Fail "version was not applied to Cargo.toml" }
        Write-Host "Updated tauri.conf.json, Cargo.toml and package.json"
    }

    $ConfJson = (Read-Utf8 $ConfPath) | ConvertFrom-Json
    $AppVersion = $ConfJson.version
    $ProductName = $ConfJson.productName
    Write-Host "Building Teikningayfirferd version $AppVersion (mode: $Mode)"
    Write-Host "Source: $($RepoInfo.Root) @ $($RepoInfo.Commit)"

    # --- 4. Freeze the engine (always) ----------------------------------------
    Step "Freezing the Python analysis engine (PyInstaller onedir)"
    [void](Assert-PathUnderRoot -Path $EngineDist -Root $AsciiRoot)
    [void](Assert-PathUnderRoot -Path $EngineWork -Root $AsciiRoot)
    New-Item -ItemType Directory -Force -Path $AsciiRoot | Out-Null
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $EngineDist, $EngineWork
    New-Item -ItemType Directory -Force -Path $EngineDist, $EngineWork | Out-Null
    Push-Location $RepoRoot
    try {
        & python -m PyInstaller --noconfirm --clean `
            --distpath $EngineDist --workpath $EngineWork --log-level WARN $SpecPath
        if ($LASTEXITCODE -ne 0) { Fail "PyInstaller engine freeze failed" }
    } finally { Pop-Location }

    $frozen = Join-Path $EngineDist "bim_bridge"
    if (-not (Test-Path (Join-Path $frozen "bim_bridge.exe"))) {
        Fail "frozen engine executable not produced at $frozen\bim_bridge.exe"
    }

    Step "Staging the frozen engine into src-tauri/engine"
    [void](Assert-PathUnderRoot -Path $StageDir -Root $SrcTauri)
    if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
    New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
    Copy-Item -Recurse -Force (Join-Path $frozen "*") $StageDir

    # Freshness: the staged tree must be byte-identical to the fresh freeze.
    $freshTree = Get-TreeHash $frozen
    $stageTree = Get-TreeHash $StageDir
    if ($freshTree -ne $stageTree) {
        Fail "staged engine tree != freshly frozen tree (stale sidecar?)"
    }
    $EngineSha = (Get-FileHash -Algorithm SHA256 (Join-Path $StageDir "bim_bridge.exe")).Hash
    $engineFiles = (Get-ChildItem -Recurse -File $StageDir).Count
    Write-Host "Engine: $engineFiles files, tree SHA-256 $stageTree"
    Write-Host "  bim_bridge.exe SHA-256 $EngineSha"

    # --- 5. Build the Tauri application ---------------------------------------
    Step "Building the Tauri application ($Triple)"
    $env:PATH = "$MingwBin;$env:PATH"
    $env:CARGO_TARGET_DIR = $TargetDir
    $env:CARGO_BUILD_TARGET = $Triple
    $env:CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER = "x86_64-w64-mingw32-gcc"
    $env:BIM_DISTRIBUTION = $Mode

    if ($Mode -eq "installed") {
        # Isolate the NSIS output so no stale/foreign setup can be selected.
        $bundleDir = Join-Path $TargetDir "$Triple\release\bundle\nsis"
        [void](Assert-PathUnderRoot -Path $bundleDir -Root $TargetDir)
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $bundleDir
        Push-Location $DesktopDir
        try {
            & $tauriCmd[0] $tauriCmd[1] build --target $Triple --config "src-tauri/tauri.installer.conf.json"
            if ($LASTEXITCODE -ne 0) { Fail "Tauri build failed" }
        } finally { Pop-Location }
    } else {
        Push-Location $DesktopDir
        try {
            & $tauriCmd[0] $tauriCmd[1] build --target $Triple
            if ($LASTEXITCODE -ne 0) { Fail "Tauri build failed" }
        } finally { Pop-Location }
    }

    $ReleaseBin = Join-Path $TargetDir "$Triple\release"
    $MainExe = Join-Path $ReleaseBin "Teikningayfirferd.exe"
    if (-not (Test-Path $MainExe)) { Fail "main executable not produced: $MainExe" }
    $MainSha = (Get-FileHash -Algorithm SHA256 $MainExe).Hash

    # --- 6. Collect + verify the artifact -------------------------------------
    New-Item -ItemType Directory -Force -Path $ReleaseDir | Out-Null

    if ($Mode -eq "installed") {
        $setups = @(Get-ChildItem -Path $bundleDir -Filter "*-setup.exe" -File -ErrorAction SilentlyContinue)
        if ($setups.Count -ne 1) {
            Fail "expected exactly one NSIS setup in $bundleDir, found $($setups.Count)"
        }
        $setup = $setups[0]
        $expectedName = "$ProductName`_$AppVersion`_x64-setup.exe"
        if ((Norm $setup.Name) -ne (Norm $expectedName)) {
            Fail "unexpected NSIS artifact '$($setup.Name)' (expected '$expectedName')"
        }

        # Atomic publication: stage, verify, then promote.
        [void](Assert-PathUnderRoot -Path $Staging -Root $AsciiRoot)
        if (Test-Path $Staging) { Remove-Item -Recurse -Force $Staging }
        New-Item -ItemType Directory -Force -Path $Staging | Out-Null
        $stagedExe = Join-Path $Staging $FinalName
        Copy-Item -Force $setup.FullName $stagedExe
        if (-not (Test-Path $stagedExe)) { Fail "staging copy failed" }
        $SetupSha = (Get-FileHash -Algorithm SHA256 $stagedExe).Hash
        $SetupSize = (Get-Item $stagedExe).Length

        $manifest = [ordered]@{
            product            = $ProductName
            mode               = "installed"
            version            = $AppVersion
            target             = $Triple
            source_root        = $RepoInfo.Root
            source_commit      = $RepoInfo.Commit
            source_dirty       = $RepoInfo.Dirty
            source_override    = $RepoInfo.Overridden
            built_at_utc       = (Get-Date).ToUniversalTime().ToString("o")
            installer          = $FinalName
            installer_bytes    = $SetupSize
            installer_sha256   = $SetupSha
            main_exe_sha256    = $MainSha
            engine_exe         = "engine/bim_bridge.exe"
            engine_sha256      = $EngineSha
            engine_tree_sha256 = $stageTree
            engine_files       = $engineFiles
        }
        $stagedManifest = Join-Path $Staging "build-manifest-$AppVersion.json"
        Write-Utf8 $stagedManifest ($manifest | ConvertTo-Json -Depth 5)

        # Crash-recoverable promotion. A journal is written BEFORE the first move;
        # the release is complete only once both the artifact and its manifest are
        # present. An interruption is repaired or cleaned on the next run (see
        # Recover-PendingPublication); a completed release is never overwritten.
        $finalPath = Join-Path $ReleaseDir $FinalName
        $finalManifest = Join-Path $ReleaseDir "build-manifest-$AppVersion.json"
        if (Test-Path $finalPath) { Fail "release $FinalName already exists; use a new -Version" }
        if (Test-Path $finalManifest) { Fail "manifest for $AppVersion already exists; use a new -Version" }
        Write-PublishJournal -ReleaseDir $ReleaseDir -Version $AppVersion `
            -Artifact $finalPath -Manifest $finalManifest -StagedManifest $stagedManifest `
            -ArtifactSha256 $SetupSha -ManifestSha256 (Get-FileSha256 -Path $stagedManifest) | Out-Null
        try {
            Move-Item $stagedExe $finalPath
            Move-Item $stagedManifest $finalManifest
        } catch {
            Remove-Item -Force -ErrorAction SilentlyContinue $finalPath, $finalManifest, (Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $AppVersion)
            throw
        }
        Remove-Item -Force -ErrorAction SilentlyContinue (Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $AppVersion)

        Write-Host "`nInstaller: $finalPath" -ForegroundColor Green
        Write-Host "  size    : $SetupSize bytes"
        Write-Host "  SHA-256 : $SetupSha"
        Write-Host "  engine  : $EngineSha"
        Write-Host "  exe     : $MainSha"
    }
    else {
        New-Item -ItemType Directory -Force -Path $PortableDir | Out-Null
        $pkgName = "Teikningayfirferd-portable-$AppVersion"
        $zipPath = Join-Path $PortableDir "$pkgName.zip"
        if (Test-Path $zipPath) { Fail "portable release $pkgName.zip already exists; use a new -Version" }

        [void](Assert-PathUnderRoot -Path $Staging -Root $AsciiRoot)
        if (Test-Path $Staging) { Remove-Item -Recurse -Force $Staging }
        New-Item -ItemType Directory -Force -Path $Staging | Out-Null
        $pkgRoot = Join-Path $Staging $pkgName
        New-Item -ItemType Directory -Force -Path $pkgRoot | Out-Null
        Copy-Item $MainExe $pkgRoot
        $wv = Join-Path $ReleaseBin "WebView2Loader.dll"
        if (Test-Path $wv) { Copy-Item $wv $pkgRoot }
        Copy-Item -Recurse $StageDir (Join-Path $pkgRoot "engine")

        $stagedZip = Join-Path $Staging "$pkgName.zip"
        Compress-Archive -Path (Join-Path $pkgRoot "*") -DestinationPath $stagedZip -CompressionLevel Optimal
        $ZipSha = (Get-FileHash -Algorithm SHA256 $stagedZip).Hash
        $ZipSize = (Get-Item $stagedZip).Length

        $manifest = [ordered]@{
            product            = $ProductName
            mode               = "portable"
            version            = $AppVersion
            target             = $Triple
            source_root        = $RepoInfo.Root
            source_commit      = $RepoInfo.Commit
            source_dirty       = $RepoInfo.Dirty
            source_override    = $RepoInfo.Overridden
            built_at_utc       = (Get-Date).ToUniversalTime().ToString("o")
            archive            = "$pkgName.zip"
            archive_bytes      = $ZipSize
            archive_sha256     = $ZipSha
            main_exe_sha256    = $MainSha
            engine_sha256      = $EngineSha
            engine_tree_sha256 = $stageTree
            engine_files       = $engineFiles
        }
        $stagedManifest = Join-Path $Staging "build-manifest-$AppVersion.json"
        Write-Utf8 $stagedManifest ($manifest | ConvertTo-Json -Depth 5)

        # Crash-recoverable promotion (see the installed-mode comment above).
        $finalManifest = Join-Path $ReleaseDir "build-manifest-$AppVersion.json"
        if (Test-Path $zipPath) { Fail "portable release already exists; use a new -Version" }
        if (Test-Path $finalManifest) { Fail "manifest for $AppVersion already exists; use a new -Version" }
        Write-PublishJournal -ReleaseDir $ReleaseDir -Version $AppVersion `
            -Artifact $zipPath -Manifest $finalManifest -StagedManifest $stagedManifest `
            -ArtifactSha256 $ZipSha -ManifestSha256 (Get-FileSha256 -Path $stagedManifest) | Out-Null
        try {
            Move-Item $stagedZip $zipPath
            Move-Item $stagedManifest $finalManifest
        } catch {
            Remove-Item -Force -ErrorAction SilentlyContinue $zipPath, $finalManifest, (Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $AppVersion)
            throw
        }
        Remove-Item -Force -ErrorAction SilentlyContinue (Get-PublishJournalPath -ReleaseDir $ReleaseDir -Version $AppVersion)

        Write-Host "`nPortable ZIP: $zipPath" -ForegroundColor Green
        Write-Host "  SHA-256 : $ZipSha"
    }

    Write-Host "`nBuild complete." -ForegroundColor Green
}
finally {
    if ($originalContents) {
        $failed = @()
        foreach ($p in $originalContents.Keys) {
            if (-not (Write-Utf8-Retry $p ($originalContents[$p]))) { $failed += $p }
        }
        if ($failed.Count -gt 0) {
            Write-Warning "Could not restore: $($failed -join ', '). Reset with 'git checkout -- <file>'."
        } else {
            Write-Host "Restored original version files."
        }
    }
    if (Test-Path $Staging) { [void](Assert-PathUnderRoot -Path $Staging -Root $AsciiRoot); Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $Staging }
}
