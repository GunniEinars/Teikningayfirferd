<#
.SYNOPSIS
    Reproducible one-command build for Teikningayfirferð.

.DESCRIPTION
    Produces either the *installed* Windows application (a Tauri 2 NSIS setup
    executable) or the *portable* ZIP distribution, for one of two channels:

      release       (default) the immutable production release channel. Publishes
                    the artifact + manifest into dist\phase6c\release (the
                    portable ZIP goes to dist\phase6c\portable) and refuses to
                    republish a version whose files already exist.
      qualification           the development qualification channel. Produces a
                    separately identified development installer under
                    dist\qualification\<qualification-id>\ that never consumes a
                    production release number and never writes to the release
                    namespace. The committed application version is used
                    unchanged; a duplicate qualification id fails closed.
      pilot           the isolated technical-drafter PILOT channel. Produces a
                    separately identified per-user installer under
                    dist\pilot\<pilot-id>\ with its own product name, application
                    identifier, data root, WebView2 profile, executable name and
                    uninstall registration. It never consumes a release version
                    and never writes to the release namespace.

    Both channels use the same freshly frozen Python engine and the same ASCII
    build workspaces (so no Cargo cache is invalidated). They keep the separate
    per-user data roots of the two modes, so an installed build can never
    overwrite portable data and vice-versa.

    Steps:
      1. Validate the toolchain (Python 3.12 + PyMuPDF, Node/npm, Rust GNU
         toolchain, MinGW, the Tauri CLI and the NSIS tools) and record the
         versions actually used.
      2. Refuse a duplicate identity BEFORE touching any file (a release version
         already published, or a qualification id already used).
      3. Optionally set the release version; the original files are ALWAYS
         restored afterwards (finally), including after build failures.
         (Qualification builds never set a version.)
      4. Freeze the analysis engine with PyInstaller (onedir), stage it into
         src-tauri/engine, and assert the staged tree matches the fresh freeze.
         With -QualificationOcr (development) or -ReleaseOcr (release installer),
         collect the pinned local OCR runtime/models and write the explicit
         qualification marker into the staged engine only.
      5. Build the frontend and the Tauri application for x86_64-pc-windows-gnu.
      6. installed: build the NSIS .exe (currentUser) in a cleaned bundle dir and
         assert the exact expected product/version/arch artifact name.
         portable:  produce the portable ZIP.
      7. Publish atomically: build/verify in a staging dir, then promote the
         artifact + manifest only if the identity is not already published. A
         qualification build also writes SHA256SUMS.txt into its directory.

    The GNU toolchain is used exclusively. MSVC is never selected. An existing
    release artifact or qualification artifact is never overwritten.

.PARAMETER Mode
    installed (default) or portable.

.PARAMETER Channel
    release (default), qualification or pilot. See .DESCRIPTION. A pilot build is
    a separately identified technical-drafter installer under dist\pilot\<id>\;
    it never consumes a release version and never shares installation identity,
    data root, WebView2 profile or uninstall registration with MAIN or the DEV
    qualification build.

.PARAMETER Version
    Optional semantic version (e.g. 0.5.5). When supplied, tauri.conf.json,
    Cargo.toml and package.json are updated before building and restored after.
    When omitted, the version currently recorded in tauri.conf.json is used.
    Refused with -Channel qualification: a qualification build never advances the
    product version merely to obtain a unique filename.

.PARAMETER QualificationId
    Optional, explicit build identifier for -Channel qualification or
    -Channel pilot. When omitted, a default is derived from the UTC time and the
    source commit. Must be a safe single path component: 1..64 characters of
    letters, digits, '.', '-' and '_', beginning and ending with a letter or
    digit. Refused in release mode.

.PARAMETER AllowNonCanonicalSource
    Deliberate override for an explicitly authorized alternate build (CI, a
    relocated checkout, or another developer). By default the script refuses to
    run unless the source root resolves to the authoritative root (see BUILD.md
    "Canonical workspace layout"). With this switch the build proceeds from the
    current tree, prints a warning, and records source_override=true in the
    manifest. To make a relocated/CI tree the authoritative root instead, set the
    machine-local $env:BIM_AUTHORITATIVE_SOURCE to that path; a declared root is
    likewise reported and recorded as source_override=true.

.PARAMETER ValidateOnly
    Do not build. Run the source-root guard, toolchain validation and the
    duplicate/identity checks, then write the resolved build plan (the would-be
    manifest, with null build-time hashes) and exit 0. An already-used identity
    fails closed exactly as a real build would. No artifact is produced and no
    version is stamped. An interrupted publication is still recovered/cleaned.

.PARAMETER OfflineWebView2
    Installed builds only. Merge src-tauri/tauri.webview2-offline.conf.json over
    the channel installer config so the NSIS setup embeds Microsoft's complete
    WebView2 Evergreen Standalone Installer and installs it silently when the
    target machine has no runtime. This is the self-contained offline packaging
    route; the ordinary (non-offline) installer configuration is unchanged. The
    build verifies the generated NSIS mode/File/ExecWait branch and records the
    source installer version/bytes/SHA-256/signature and embedded oname in the
    manifest. The contained WebView2 runtime version is established by extraction
    evidence, not inferred from the Edge Update wrapper version.

.PARAMETER PlanPath
    With -ValidateOnly, write the plan JSON to this path. Without it the plan is
    written to the output stream.

.PARAMETER QualificationOcr
    Development qualification channel only. Explicitly package the pinned local
    RapidOCR/ONNX Runtime CPU stack and the verified ONNX model bundle, and write
    the OCR qualification marker into the staged engine. The freeze environment
    must match requirements-ocr.txt exactly. This switch is never implied: a
    normal build has no OCR runtime, no OCR model bundle and no marker. The
    marker authorizes OCR only in the staged engine; it is never written to the
    source tree. It is refused with -Channel release.

.PARAMETER ReleaseOcr
    Release channel only, installed mode only. The explicit release-channel
    authority that packages the same pinned, approved OCR runtime/model payload
    and writes the qualification marker with the distinct ``-ReleaseOcr`` build
    switch. It is refused with -Channel qualification and with portable mode. A
    release OCR build is still subject to the clean-source gate, compiled model
    approval record, executable binding and staged tree verification; it never
    accepts an unapproved payload and it does not weaken native-only isolation
    for a build without this switch.

.PARAMETER FreezeOnly
    Freeze and stage the Python engine only, then stop before the Tauri desktop
    build. This is the isolated engine-packaging/qualification path; it builds no
    application and no installer. Use with -QualificationOcr (development) or
    -ReleaseOcr (release installed) to qualify the staged offline OCR bundle.

.EXAMPLE
    ./build_release.ps1 -Mode installed
    ./build_release.ps1 -Mode installed -Version 0.5.5
    ./build_release.ps1 -Mode portable
    ./build_release.ps1 -Mode installed -AllowNonCanonicalSource   # authorized alternate tree
    ./build_release.ps1 -Mode installed -Channel qualification -QualificationId qual-2026-10-15-1c932f8
    ./build_release.ps1 -Mode installed -Version 0.7.7 -OfflineWebView2   # self-contained offline setup
    ./build_release.ps1 -Mode portable -Channel qualification -QualificationId ocr-qual -QualificationOcr -FreezeOnly
    ./build_release.ps1 -Mode installed -Channel release -Version 0.8.0 -OfflineWebView2 -ReleaseOcr
    ./build_release.ps1 -Mode installed -Channel qualification -ValidateOnly -PlanPath .\plan.json
#>
[CmdletBinding()]
param(
    [ValidateSet("installed", "portable")]
    [string]$Mode = "installed",
    [ValidateSet("release", "qualification", "pilot")]
    [string]$Channel = "release",
    [string]$Version,
    [string]$QualificationId,
    [switch]$AllowNonCanonicalSource,
    [switch]$ValidateOnly,
    [switch]$OfflineWebView2,
    [switch]$QualificationOcr,
    [switch]$ReleaseOcr,
    [switch]$FreezeOnly,
    [string]$PlanPath
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# --- Locations -----------------------------------------------------------------
$RepoRoot   = Split-Path -Parent $MyInvocation.MyCommand.Path
$DesktopDir = Join-Path $RepoRoot "desktop"
$SrcTauri   = Join-Path $DesktopDir "src-tauri"
$SpecPath   = Join-Path $DesktopDir "packaging\bim_bridge.spec"
$StageDir   = Join-Path $SrcTauri "engine"

# Canonical workspace guards, crash-recoverable publication helpers, the
# qualification channel layout and the toolchain-provenance capture.
. (Join-Path $DesktopDir "packaging\workspace_paths.ps1")
. (Join-Path $DesktopDir "packaging\release_publish.ps1")
. (Join-Path $DesktopDir "packaging\qualification.ps1")
. (Join-Path $DesktopDir "packaging\toolchain.ps1")
. (Join-Path $DesktopDir "packaging\ocr_packaging.ps1")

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

# Fail-closed provenance: a production release is only publishable from the
# exact, clean commit it records. Qualification builds remain the explicit
# development channel for a dirty tree. A -ValidateOnly plan constructs and
# publishes nothing, so it may inspect a dirty tree; the real build below still
# refuses one and the post-build check re-verifies HEAD/cleanliness.
if (-not $ValidateOnly) {
    Assert-ReleaseSourceClean -Dirty $RepoInfo.Dirty -Channel $Channel
}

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

# Output layout (release vs qualification) is resolved by Resolve-BuildChannel
# after the channel and identity are validated; there is deliberately no
# hard-coded release directory here.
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

# Restore the deliberately version-stamped files captured before the build.
# Used both before the post-build provenance check and in `finally`, so a
# failure can never leave a release version stamped into the working tree.
function Restore-CapturedFiles([System.Collections.IDictionary]$contents) {
    if (-not $contents) { return }
    $failed = @()
    foreach ($p in $contents.Keys) {
        if (-not (Write-Utf8-Retry $p $contents[$p])) { $failed += $p }
    }
    if ($failed.Count -gt 0) {
        Fail "could not restore source file(s): $($failed -join ', '). Reset with 'git checkout -- <file>'."
    }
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
    Where-Object { Test-Path -LiteralPath (Join-Path $_ "x86_64-w64-mingw32-gcc.exe") } |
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
} elseif (Test-Path -LiteralPath (Join-Path $DesktopDir "node_modules\.bin\tauri.cmd")) {
    $tauriCmd = @("npx", "tauri")
} else {
    Fail "Tauri CLI not found (need 'cargo tauri' or the @tauri-apps/cli dev dependency)"
}
Write-Host "Tauri CLI: $((& $tauriCmd[0] $tauriCmd[1] --version) 2>&1)"

if (-not (Test-Path $SpecPath)) { Fail "engine spec not found: $SpecPath" }
if ($QualificationOcr -and $ReleaseOcr) {
    Fail "-QualificationOcr and -ReleaseOcr are mutually exclusive; each names one explicit packaging authority."
}
if ($QualificationOcr -and $Channel -eq "release") {
    Fail ("-QualificationOcr is only valid with -Channel qualification or -Channel pilot. A production " +
          "release must never carry the OCR qualification marker or an unqualified OCR bundle.")
}
if ($ReleaseOcr -and $Channel -ne "release") {
    Fail ("-ReleaseOcr is only valid with -Channel release. It is the explicit release-channel " +
          "OCR authority; the development qualification channel uses -QualificationOcr.")
}
if ($ReleaseOcr -and $Mode -ne "installed") {
    Fail "-ReleaseOcr is only valid with -Mode installed (the qualified Windows installer)."
}
$PackOcr = [bool]($QualificationOcr -or $ReleaseOcr)
$OcrBuildSwitch = if ($ReleaseOcr) { '-ReleaseOcr' } else { '-QualificationOcr' }

# Record the toolchain actually present (read-only, best-effort). Captured for
# both channels and written into the manifest so a future build can be compared
# against this one (build drift). Missing tools are recorded as $null.
$toolchain = Get-BuildToolchain -MingwBin $MingwBin -TauriCmd $tauriCmd -Triple $Triple
$freezeToolchain = Assert-FreezeToolchain -Toolchain $toolchain -RequireOcr:$PackOcr
Write-Host "Freeze toolchain: Python $($freezeToolchain.actual_python), PyInstaller $($freezeToolchain.actual_pyinstaller), hooks $($freezeToolchain.actual_pyinstaller_hooks_contrib)"

# --- 2. Decide the identity and refuse a duplicate publication FIRST -----------
if ($Version -and ($Version -notmatch '^\d+\.\d+\.\d+$')) {
    Fail "Version must be MAJOR.MINOR.PATCH"
}
$isQualification = ($Channel -eq "qualification")
$isPilot = ($Channel -eq "pilot")
$isNonRelease = $isQualification -or $isPilot
if ($isPilot -and $Mode -ne 'installed') {
    Fail ("-Channel pilot is only valid with -Mode installed. The pilot is a separate per-user " +
          "NSIS application identity; a portable ZIP cannot carry its isolated install/data identity.")
}
if ($isNonRelease -and $Version) {
    Fail ("-Version is not allowed with -Channel $Channel. A $Channel build uses the committed " +
          "application version unchanged; its identity is the build id, not a consumed release version.")
}
if ((-not $isNonRelease) -and $QualificationId) {
    Fail "-QualificationId is only valid with -Channel qualification or -Channel pilot."
}
if ($OfflineWebView2 -and $Mode -ne 'installed') {
    Fail "-OfflineWebView2 is only valid with -Mode installed (an NSIS setup); the portable ZIP installs no runtime."
}

if ($FreezeOnly -and $ValidateOnly) {
    Fail "-FreezeOnly and -ValidateOnly are mutually exclusive."
}

$ConfJson0 = (Read-Utf8 $ConfPath) | ConvertFrom-Json
$targetVersion = if ($Version) { $Version } else { $ConfJson0.version }

# Installation identity. The ordinary release identity is unchanged (base Tauri
# config). An isolated DEV qualification *installer* must use its own product
# name, application identifier, start-menu identity and downgrade policy; this
# is asserted from the real packaging configuration BEFORE anything is built, so
# a qualification installer can never silently collide with, upgrade or
# downgrade the release application. (Portable builds install nothing, so only
# the installed qualification channel carries the DEV install identity.)
$IdentityIsolation = $null
if ($isQualification -and $Mode -eq 'installed') {
    $IdentityIsolation = Assert-InstallationIsolation -RepoRoot $RepoRoot
    $ProductName = $IdentityIsolation.DevProductName
    $InstallationIdentifier = $IdentityIsolation.DevIdentifier
} elseif ($isPilot -and $Mode -eq 'installed') {
    $IdentityIsolation = Assert-PilotInstallationIsolation -RepoRoot $RepoRoot
    $ProductName = $IdentityIsolation.PilotProductName
    $InstallationIdentifier = $IdentityIsolation.PilotIdentifier
} else {
    $ProductName = $ConfJson0.productName
    $InstallationIdentifier = $ConfJson0.identifier
}
Write-Host "Installation identity: $ProductName ($InstallationIdentifier)"

# A non-release build id is explicit or derived from the UTC time + source commit.
$qualId = ""
if ($isNonRelease) {
    $qualId = if ($QualificationId) { Assert-QualificationId $QualificationId } else { New-QualificationId -Commit $RepoInfo.Commit }
}

# Resolve the channel output layout. This validates the qualification id, checks
# containment and performs no filesystem mutation.
$plan = Resolve-BuildChannel -RepoRoot $RepoRoot -Channel $Channel -QualificationId $qualId `
    -AppVersion $targetVersion -Mode $Mode -Triple $Triple
Write-Host "Channel : $($plan.Channel) (identity: $($plan.BuildId))"
Write-Host "Output  : $($plan.ArtifactDir)"

# The offline route is an explicit, narrow merge overlay. Validate it before the
# duplicate pre-checks and before any version stamp, so a misconfigured offline
# request can never build a setup that silently omits the WebView2 runtime.
$webView2 = $null
if ($OfflineWebView2) {
    $webView2 = Assert-OfflineWebView2Config -RepoRoot $RepoRoot
    Write-Host "WebView2: $($webView2.mode) (bundled offline runtime; silent=$($webView2.silent))"
    if ($Channel -eq 'release') {
        Write-Warning ("This self-contained setup uses the release identity. Do not install it on " +
                       "this development computer while MAIN is installed: it would upgrade MAIN. " +
                       'Use a clean Windows VM or the intended second computer.')
    }
}

# The produced executable / NSIS process identity for this build. For an
# installed qualification build this is the isolated DEV name (asserted distinct
# from the release executable name by Assert-InstallationIsolation); for every
# other build it is the unchanged release name, so the release installer's
# running-process check stays exactly as before.
$MainBinaryName = Get-EffectiveMainBinaryName -RepoRoot $RepoRoot -Channel $plan.Channel -Mode $Mode
Write-Host "Executable identity: $MainBinaryName.exe"

# Resolve any interrupted publication for this identity BEFORE the duplicate
# pre-checks, so a half-published artifact is repaired or cleaned instead of
# permanently blocking the identity. A completed pair is left immutable. The
# (untrusted) journal is containment-checked inside the helper.
$recovery = Recover-PendingPublication -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey `
    -AllowedRoots $plan.AllowedRoots -AllowedStagingRoots @($Staging) `
    -ExpectedArtifact (Join-Path $plan.ArtifactDir $plan.ArtifactName) `
    -ExpectedManifest (Join-Path $plan.ManifestDir $plan.ManifestName)
if ($recovery -ne 'none') {
    Write-Host "Recovered interrupted publication for $($plan.ManifestKey) ($recovery)"
}

if ($plan.IsQualification -or $plan.IsPilot) {
    # A non-release build identity is unique: any existing content fails closed.
    [void](Assert-QualificationDirAvailable -Dir $plan.ArtifactDir -Label $plan.Channel)
} else {
    if (Test-Path -LiteralPath (Join-Path $plan.ArtifactDir $plan.ArtifactName)) {
        Fail "release $($plan.ArtifactName) already exists; use a new -Version (no silent re-release)"
    }
    if (Test-Path -LiteralPath (Join-Path $plan.ManifestDir $plan.ManifestName)) {
        Fail "manifest for $targetVersion already exists; use a new -Version"
    }
}

if ($ValidateOnly) {
    # Pre-flight only: emit the resolved plan and the would-be manifest (with
    # null build-time hashes), then stop before any version stamp or build. An
    # already-used identity has already failed closed above.
    $planManifest = New-BuildManifest -Plan $plan -ProductName $ProductName -AppVersion $targetVersion `
        -Triple $Triple -SourceRoot $RepoInfo.Root -SourceCommit $RepoInfo.Commit `
        -SourceDirty $RepoInfo.Dirty -SourceOverride $RepoInfo.Overridden `
        -SourceCanonical $RepoInfo.IsCanonical -SourceRealRoot $RepoInfo.RealRoot `
        -Toolchain $toolchain -BuiltAtUtc ((Get-Date).ToUniversalTime().ToString("o")) `
        -InstallationIdentifier $InstallationIdentifier -MainBinaryName "$MainBinaryName.exe" `
        -WebView2 $webView2
    $planOverlays = @()
    if ($null -ne $webView2) { $planOverlays = @($webView2.config) }
    $planOutput = [ordered]@{
        plan = [ordered]@{
            channel             = $plan.Channel
            is_qualification    = $plan.IsQualification
            is_pilot            = $plan.IsPilot
            qualification_id    = if ($plan.IsQualification) { $plan.QualificationId } else { $null }
            pilot_id            = if ($plan.IsPilot) { $plan.PilotId } else { $null }
            build_id            = $plan.BuildId
            application_version = $targetVersion
            mode                = $Mode
            artifact_dir        = $plan.ArtifactDir
            artifact_name       = $plan.ArtifactName
            manifest_dir        = $plan.ManifestDir
            manifest_name       = $plan.ManifestName
            checksum_name       = $plan.ChecksumName
            tauri_config        = $plan.TauriConfig
            tauri_config_overlays = $planOverlays
            webview2            = $webView2
            qualification_ocr   = [bool]$QualificationOcr
            release_ocr         = [bool]$ReleaseOcr
            ocr_packaging       = [bool]$PackOcr
            freeze_only         = [bool]$FreezeOnly
            installation        = [ordered]@{
                product_name           = $ProductName
                application_identifier = $InstallationIdentifier
                main_binary_name       = "$MainBinaryName.exe"
                tauri_config           = $plan.TauriConfig
                isolated               = [bool]($null -ne $IdentityIsolation)
            }
            allowed_roots       = $plan.AllowedRoots
        }
        manifest = $planManifest
    }
    $planJson = $planOutput | ConvertTo-Json -Depth 8
    if ($PlanPath) {
        Write-Utf8 $PlanPath $planJson
        Write-Host "`nPlan written to $PlanPath" -ForegroundColor Green
    } else {
        Write-Output $planJson
    }
    Write-Host "Validation only: no build performed." -ForegroundColor Green
    return
}

$originalContents = $null

try {
    # --- 3. Apply the version (restored in finally) ---------------------------
    # The channel refusal above already prevents -Version with qualification; the
    # channel term here is defence in depth so the stamp can never run in
    # qualification mode even if that guard is reordered.
    if ($Version -and -not $isNonRelease) {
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

    # Re-read the version: it may have been stamped above. $ProductName does not
    # change and is already set.
    $AppVersion = ((Read-Utf8 $ConfPath) | ConvertFrom-Json).version
    Write-Host "Building Teikningayfirferd version $AppVersion (mode: $Mode, channel: $($plan.Channel))"
    Write-Host "Source: $($RepoInfo.Root) @ $($RepoInfo.Commit)"

    # --- 4. Freeze the engine (always) ----------------------------------------
    Step "Freezing the Python analysis engine (PyInstaller onedir)"
    [void](Assert-PathUnderRoot -Path $EngineDist -Root $AsciiRoot)
    [void](Assert-PathUnderRoot -Path $EngineWork -Root $AsciiRoot)
    New-Item -ItemType Directory -Force -Path $AsciiRoot | Out-Null
    # -LiteralPath everywhere: these paths are guarded by content, not by
    # wildcard expansion. A profile-derived path containing '[' or '*' must not
    # let Remove-Item/Test-Path act on a different tree than the guard validated.
    Remove-Item -LiteralPath $EngineDist, $EngineWork -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $EngineDist, $EngineWork | Out-Null
    Push-Location $RepoRoot
    $previousOcrPackaging = $env:BIM_OCR_PACKAGING
    $previousSourceDateEpoch = $env:SOURCE_DATE_EPOCH
    $previousPythonHashSeed = $env:PYTHONHASHSEED
    $sourceDateEpoch = $null
    try {
        # Reproducible freeze: pin the archive timestamps to the source commit
        # time and remove PyInstaller's hash-randomised module ordering.
        $sourceDateEpoch = (& git show -s --format=%ct $RepoInfo.Commit 2>$null | Select-Object -First 1)
        if (-not $sourceDateEpoch) { $sourceDateEpoch = '1700000000' }
        $env:SOURCE_DATE_EPOCH = [string]$sourceDateEpoch
        $env:PYTHONHASHSEED = '0'
        if ($PackOcr) {
            $env:BIM_OCR_PACKAGING = '1'
            Write-Host "OCR packaging: enabled ($OcrBuildSwitch; staged marker only)"
        } else {
            Remove-Item Env:BIM_OCR_PACKAGING -ErrorAction SilentlyContinue
        }
        # PyInstaller writes its version banner to stderr even at WARN level.
        # Windows PowerShell 5 treats native stderr as a terminating error when
        # ErrorActionPreference is Stop, so scope the preference to this call and
        # still fail closed on the real exit code below.
        $savedErrorActionPreference = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & python -m PyInstaller --noconfirm --clean `
                --distpath $EngineDist --workpath $EngineWork --log-level WARN $SpecPath
        } finally {
            $ErrorActionPreference = $savedErrorActionPreference
        }
        if ($LASTEXITCODE -ne 0) { Fail "PyInstaller engine freeze failed" }
    } finally {
        if ($null -eq $previousOcrPackaging) {
            Remove-Item Env:BIM_OCR_PACKAGING -ErrorAction SilentlyContinue
        } else {
            $env:BIM_OCR_PACKAGING = $previousOcrPackaging
        }
        if ($null -eq $previousSourceDateEpoch) {
            Remove-Item Env:SOURCE_DATE_EPOCH -ErrorAction SilentlyContinue
        } else {
            $env:SOURCE_DATE_EPOCH = $previousSourceDateEpoch
        }
        if ($null -eq $previousPythonHashSeed) {
            Remove-Item Env:PYTHONHASHSEED -ErrorAction SilentlyContinue
        } else {
            $env:PYTHONHASHSEED = $previousPythonHashSeed
        }
        Pop-Location
    }

    $frozen = Join-Path $EngineDist "bim_bridge"
    if (-not (Test-Path -LiteralPath (Join-Path $frozen "bim_bridge.exe"))) {
        Fail "frozen engine executable not produced at $frozen\bim_bridge.exe"
    }

    Step "Staging the frozen engine into src-tauri/engine"
    [void](Assert-PathUnderRoot -Path $StageDir -Root $SrcTauri)
    if (Test-Path -LiteralPath $StageDir) { Remove-Item -LiteralPath $StageDir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
    Copy-Item -Recurse -Force (Join-Path $frozen "*") $StageDir

    # Freshness: the staged tree must be byte-identical to the fresh freeze.
    $freshTree = Get-TreeHash $frozen
    $stageTree = Get-TreeHash $StageDir
    if ($freshTree -ne $stageTree) {
        Fail "staged engine tree != freshly frozen tree (stale sidecar?)"
    }

    # OCR qualification is a deliberate, explicit post-staging authorization.
    # The marker is never part of the source tree or a normal release, and the
    # staged tree hash is recomputed after it is written so the manifest
    # describes exactly what will be installed.
    $ocrEvidence = $null
    $nativeIsolation = $null
    if ($PackOcr) {
        Step "Authorizing the staged offline OCR bundle"
        try {
            $ocrPayload = Assert-OcrFrozenPayload -EngineDir $StageDir
            $ocrMarker = Write-OcrQualificationMarker -EngineDir $StageDir `
                -QualificationId $(if ($plan.IsQualification) { $plan.QualificationId } elseif ($plan.IsPilot) { $plan.PilotId } else { $plan.BuildId }) `
                -SourceCommit $RepoInfo.Commit -BuildId $plan.BuildId -Channel $plan.Channel
            # Validate the marker that was just written against the staged
            # payload and the requested channel before any evidence is accepted.
            [void](Assert-OcrQualificationMarker -EngineDir $StageDir -Channel $plan.Channel)
        } catch {
            Fail $_.Exception.Message
        }
        $stageTree = Get-TreeHash $StageDir
        $ocrEvidence = [ordered]@{
            enabled                  = $true
            channel                  = $plan.Channel
            build_switch             = $OcrBuildSwitch
            marker_path              = '_internal/bim_engine/ocr_models/QUALIFICATION_AUTHORIZED'
            marker_version           = '1.1.0'
            marker_sha256            = $ocrMarker.sha256
            marker                   = $ocrMarker.data
            manifest_version         = $ocrPayload.manifest_version
            manifest_id              = $ocrPayload.manifest_id
            composite_model_sha256   = $ocrPayload.composite_model_sha256
            engine_executable_sha256 = $ocrPayload.engine_executable_sha256
            engine                   = 'rapidocr'
            engine_version           = $ocrPayload.engine_version
            runtime                  = 'onnxruntime'
            runtime_version          = $ocrPayload.runtime_version
            execution_provider       = $ocrPayload.execution_provider
            model_dir                = '_internal/bim_engine/ocr_models'
            models                   = @($ocrPayload.models | ForEach-Object {
                [ordered]@{
                    key        = $_.key
                    model_id   = $_.model_id
                    file       = $_.file
                    bytes      = $_.bytes
                    sha256     = $_.sha256
                }
            })
            runtime_binaries         = @($ocrPayload.runtime_binaries | ForEach-Object {
                [ordered]@{ name = $_.name; bytes = $_.bytes; sha256 = $_.sha256 }
            })
            pillow_extension_present = $true
            opencv_ffmpeg_present    = [bool]$ocrPayload.opencv_ffmpeg_present
        }
        Write-Host "OCR marker: $($ocrMarker.path)"
        Write-Host "  manifest: $($ocrPayload.manifest_id)"
        Write-Host "  models  : $($ocrPayload.models.Count) verified"
        Write-Host "  runtime : $($ocrPayload.runtime_version) / $($ocrPayload.execution_provider)"
    } else {
        Assert-NoOcrQualificationMarker -EngineDir $StageDir
        $nativeIsolation = Assert-NativeOnlyFrozenEngine -EngineDir $StageDir
        Write-Host ("Native-only package boundary: {0} files, no OCR runtime/model payload" -f $nativeIsolation.files)
    }

    $EngineSha = (Get-FileHash -Algorithm SHA256 (Join-Path $StageDir "bim_bridge.exe")).Hash
    $engineFiles = (Get-ChildItem -Recurse -File $StageDir).Count
    Write-Host "Engine: $engineFiles files, tree SHA-256 $stageTree"
    Write-Host "  bim_bridge.exe SHA-256 $EngineSha"

    # The desktop shell exposes the grounded review assistant only when the
    # paired engine contains the new bridge command. Probe the staged binary so a
    # stale engine cannot be packaged with a UI that advertises the assistant.
    Step "Checking the staged engine's grounded review assistant capability"
    $assistantProbe = $null
    try {
        $assistantProbe = ((& (Join-Path $StageDir "bim_bridge.exe") review-assistant-info 2>$null) | Out-String) | ConvertFrom-Json
    } catch {
        Fail "staged engine did not answer review-assistant-info: $($_.Exception.Message)"
    }
    if (-not $assistantProbe.ok -or -not $assistantProbe.data.capabilities.review_assistant) {
        Fail "staged engine does not expose the grounded review assistant capability"
    }
    if (-not $assistantProbe.data.capabilities.selected_record_context) {
        Fail "staged engine does not expose the selected-record assistant context capability"
    }
    if ($assistantProbe.data.context.version -ne "1.0.0") {
        Fail "staged engine assistant context version '$($assistantProbe.data.context.version)' != 1.0.0"
    }
    $assistantIntents = @($assistantProbe.data.intents).Count
    if ($assistantIntents -ne 18) {
        Fail "staged engine assistant intent count $assistantIntents != 18"
    }
    Write-Host ("Grounded review assistant capability: {0} intents, version {1}, context {2}" -f $assistantIntents, $assistantProbe.data.version, $assistantProbe.data.context.version)

    if ($FreezeOnly) {
        $requirementsNative = Join-Path $RepoRoot "bim_review_engine\requirements.txt"
        $requirementsOcr = Join-Path $RepoRoot "bim_review_engine\requirements-ocr.txt"
        $freezeSummary = [ordered]@{
            mode               = 'freeze-only'
            channel            = $plan.Channel
            build_id           = $plan.BuildId
            source_commit      = $RepoInfo.Commit
            source_dirty       = $RepoInfo.Dirty
            freeze_tree_sha256 = $freshTree
            staged_tree_sha256 = $stageTree
            engine_sha256      = $EngineSha
            engine_files       = $engineFiles
            engine_dir         = $StageDir
            source_date_epoch  = [string]$sourceDateEpoch
            python_hash_seed   = '0'
            toolchain          = $toolchain
            freeze_toolchain   = $freezeToolchain
            requirements_locks = [ordered]@{
                native = [ordered]@{
                    path   = 'bim_review_engine/requirements.txt'
                    sha256 = if (Test-Path -LiteralPath $requirementsNative) {
                        (Get-FileHash -LiteralPath $requirementsNative -Algorithm SHA256).Hash
                    } else { $null }
                }
                ocr    = [ordered]@{
                    path   = 'bim_review_engine/requirements-ocr.txt'
                    sha256 = if (Test-Path -LiteralPath $requirementsOcr) {
                        (Get-FileHash -LiteralPath $requirementsOcr -Algorithm SHA256).Hash
                    } else { $null }
                }
            }
            native_isolation   = $nativeIsolation
            qualification_ocr  = $ocrEvidence
        }
        $freezeJson = $freezeSummary | ConvertTo-Json -Depth 10
        Write-Output $freezeJson
        Write-Host "`nFreeze only: no desktop application or installer was built." -ForegroundColor Green
        return
    }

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
        Remove-Item -LiteralPath $bundleDir -Recurse -Force -ErrorAction SilentlyContinue
        # The channel decides the merged configuration: the release channel uses
        # the release installer config (unchanged identity); the qualification
        # channel uses the isolated DEV installer config (distinct product
        # name, identifier and start-menu identity, allowDowngrades=false).
        if (-not $plan.TauriConfig) { Fail "no installer configuration resolved for the installed build" }
        # Tauri merges repeated --config arguments in order. The offline overlay
        # is applied last so it can only strengthen the channel's WebView2 mode.
        $tauriConfigArgs = @('--config', $plan.TauriConfig)
        if ($null -ne $webView2) { $tauriConfigArgs += @('--config', $webView2.config) }
        # Remove the previous generated NSIS directory so the post-build payload
        # check can never read a stale installer.nsi from an earlier build.
        $nsisOutput = Join-Path $TargetDir "$Triple\release\nsis"
        if (Test-Path -LiteralPath $nsisOutput) { Remove-Item -LiteralPath $nsisOutput -Recurse -Force }
        Push-Location $DesktopDir
        try {
            $savedTauriErrorActionPreference = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                & $tauriCmd[0] $tauriCmd[1] build --target $Triple @tauriConfigArgs
            } finally {
                $ErrorActionPreference = $savedTauriErrorActionPreference
            }
            if ($LASTEXITCODE -ne 0) { Fail "Tauri build failed" }
        } finally { Pop-Location }
    } else {
        Push-Location $DesktopDir
        try {
            $savedTauriErrorActionPreference = $ErrorActionPreference
            $ErrorActionPreference = "Continue"
            try {
                & $tauriCmd[0] $tauriCmd[1] build --target $Triple
            } finally {
                $ErrorActionPreference = $savedTauriErrorActionPreference
            }
            if ($LASTEXITCODE -ne 0) { Fail "Tauri build failed" }
        } finally { Pop-Location }
    }

    # --- 4d. Verify the generated installer cleans a previous engine ----------
    # Both installed channel configs set `bundle.windows.nsis.installerHooks`.
    # The installed engine directory is application-owned, so the hook removes it
    # before the new payload is copied. Without that, an in-place upgrade can
    # leave files from an older engine as executable parts of the new one.
    # Refuse to publish an installer whose generated script lost the hook.
    if ($plan.TauriConfig) {
        Step "Verifying the installer engine-upgrade cleanup hook"
        $nsiPath = Join-Path $TargetDir "$Triple\release\nsis\x64\installer.nsi"
        if (-not (Test-Path -LiteralPath $nsiPath)) {
            Fail "generated NSIS script not found: $nsiPath"
        }
        $nsiText = Get-Content -LiteralPath $nsiPath -Raw
        $hasHookFile = $nsiText -match [regex]::Escape('engine_upgrade_hooks.nsh')
        $hasHookBody = $nsiText -match [regex]::Escape('RMDir /r "$INSTDIR\engine"')
        if (-not ($hasHookFile -or $hasHookBody)) {
            Fail "generated NSIS does not apply the engine upgrade cleanup hook"
        }
    }

    $ReleaseBin = Join-Path $TargetDir "$Triple\release"
    # The produced binary name is the channel's effective `mainBinaryName` (the
    # release name, or the isolated DEV name for an installed qualification
    # build), so a renamed DEV executable is still verified here.
    $MainExe = Join-Path $ReleaseBin "$MainBinaryName.exe"
    if (-not (Test-Path -LiteralPath $MainExe)) { Fail "main executable not produced: $MainExe" }
    $MainSha = (Get-FileHash -Algorithm SHA256 $MainExe).Hash

    # --- 5a. Re-verify the source did not move while building ------------------
    # The version stamp is a deliberate, temporary edit. Restore it first, then
    # prove the manifest still describes the bytes that were built: the recorded
    # commit is unchanged, and (for release) the tree is clean again. A release
    # must never be published from a source tree that changed after the build
    # started, even if the manifest was generated from the earlier state.
    Step "Verifying source provenance after the build"
    if ($originalContents) {
        Restore-CapturedFiles $originalContents
        $originalContents = $null
    }
    $postInfo = Assert-AuthoritativeRepoRoot -RepoRoot $RepoRoot -AllowNonCanonical:$AllowNonCanonicalSource
    if ($postInfo.Commit -ne $RepoInfo.Commit) {
        Fail "HEAD moved during the build ($($RepoInfo.Commit) -> $($postInfo.Commit)); refusing to publish an untraceable artifact"
    }
    if (-not $isQualification -and $postInfo.Dirty) {
        Fail "the working tree changed during the release build; refusing to publish source_dirty=true"
    }

    # --- 5b. Verify the generated NSIS actually embeds WebView2 ----------------
    # The Tauri template supports several modes; the installer must not merely
    # *declare* offline support. Read the generated NSIS script that makensis
    # consumed, require offlineInstaller, and hash the exact runtime installer
    # Tauri embedded. This evidence goes into the build manifest.
    $webView2Evidence = $null
    if ($null -ne $webView2) {
        Step "Verifying bundled WebView2 offline runtime"
        $nsiPath = Join-Path $TargetDir "$Triple\release\nsis\x64\installer.nsi"
        try {
            $nsiEvidence = Get-WebView2NsisEvidence -NsiPath $nsiPath
        } catch {
            Fail $_.Exception.Message
        }
        $wvPath = $nsiEvidence.installer_path
        if (-not (Test-Path -LiteralPath $wvPath)) { Fail "embedded WebView2 runtime source is missing: $wvPath" }
        $wvItem = Get-Item -LiteralPath $wvPath
        # This version identifies Microsoft's Edge Update wrapper, not the
        # WebView2 runtime version contained inside its payload. Name it
        # truthfully; the contained runtime version is verified by extraction
        # evidence in the Phase 29 report.
        $wvVersion = $wvItem.VersionInfo.ProductVersion
        if ([string]::IsNullOrWhiteSpace($wvVersion)) { $wvVersion = $wvItem.VersionInfo.FileVersion }
        if ([string]::IsNullOrWhiteSpace($wvVersion)) { Fail "embedded WebView2 source installer has no file/product version" }
        $wvSig = Get-AuthenticodeSignature -LiteralPath $wvPath
        $wvSigner = if ($null -ne $wvSig.SignerCertificate) { [string]$wvSig.SignerCertificate.Subject } else { $null }
        $webView2Evidence = [pscustomobject]@{
            mode                              = 'offlineInstaller'
            config                            = $webView2.config
            silent                            = $true
            source_installer_name             = [string]$wvItem.Name
            source_installer_version          = [string]$wvVersion
            source_installer_bytes            = [long]$wvItem.Length
            source_installer_sha256           = (Get-FileHash -Algorithm SHA256 -LiteralPath $wvPath).Hash
            source_installer_signature_status = [string]$wvSig.Status
            source_installer_signer           = $wvSigner
            embedded_name                     = [string]$nsiEvidence.embedded_name
            embedded_path                     = [string]$nsiEvidence.embedded_path
        }
        Write-Host "WebView2 offline source: $($webView2Evidence.source_installer_name) $($webView2Evidence.source_installer_version)"
        Write-Host "  embedded as : $($webView2Evidence.embedded_path)"
        Write-Host "  bytes       : $($webView2Evidence.source_installer_bytes)"
        Write-Host "  SHA-256     : $($webView2Evidence.source_installer_sha256)"
        Write-Host "  signature   : $($webView2Evidence.source_installer_signature_status)"
        if ($webView2Evidence.source_installer_signature_status -ne 'Valid') {
            Fail "bundled WebView2 source installer signature is not valid ($($webView2Evidence.source_installer_signature_status))"
        }
    }

    # --- 6. Collect + verify the artifact -------------------------------------
    # The channel plan decides the output directories: release/portable for the
    # release channel, the per-identifier directory for qualification.
    New-Item -ItemType Directory -Force -Path $plan.ManifestDir | Out-Null
    if ($plan.ArtifactDir -ne $plan.ManifestDir) {
        New-Item -ItemType Directory -Force -Path $plan.ArtifactDir | Out-Null
    }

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
        if (Test-Path -LiteralPath $Staging) { Remove-Item -LiteralPath $Staging -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $Staging | Out-Null
        $stagedExe = Join-Path $Staging $plan.ArtifactName
        Copy-Item -LiteralPath $setup.FullName -Destination $stagedExe -Force
        if (-not (Test-Path -LiteralPath $stagedExe)) { Fail "staging copy failed" }
        $SetupSha = (Get-FileHash -Algorithm SHA256 $stagedExe).Hash
        $SetupSize = (Get-Item $stagedExe).Length
        if ($null -ne $webView2Evidence -and $SetupSize -lt 100MB) {
            Fail "offline setup is only $SetupSize bytes; the bundled WebView2 runtime appears to be absent"
        }

        $manifest = New-BuildManifest -Plan $plan -ProductName $ProductName -AppVersion $AppVersion `
            -Triple $Triple -SourceRoot $RepoInfo.Root -SourceCommit $RepoInfo.Commit `
            -SourceDirty $RepoInfo.Dirty -SourceOverride $RepoInfo.Overridden `
            -SourceCanonical $RepoInfo.IsCanonical -SourceRealRoot $RepoInfo.RealRoot `
            -Toolchain $toolchain -BuiltAtUtc ((Get-Date).ToUniversalTime().ToString("o")) `
            -EngineSha256 $EngineSha -EngineTreeSha256 $stageTree -EngineFiles $engineFiles `
            -MainExeSha256 $MainSha -InstallerBytes $SetupSize -InstallerSha256 $SetupSha `
            -InstallationIdentifier $InstallationIdentifier -MainBinaryName "$MainBinaryName.exe" `
            -WebView2 $webView2Evidence -OcrQualification $ocrEvidence `
            -NativeIsolation $nativeIsolation
        $stagedManifest = Join-Path $Staging $plan.ManifestName
        Write-Utf8 $stagedManifest ($manifest | ConvertTo-Json -Depth 6)

        # Crash-recoverable promotion. A journal is written BEFORE the first move;
        # the release is complete only once both the artifact and its manifest are
        # present. An interruption is repaired or cleaned on the next run (see
        # Recover-PendingPublication); a completed release is never overwritten.
        $finalPath = Join-Path $plan.ArtifactDir $plan.ArtifactName
        $finalManifest = Join-Path $plan.ManifestDir $plan.ManifestName
        if (Test-Path -LiteralPath $finalPath) { Fail "$($plan.ArtifactName) already exists; use a new identity" }
        if (Test-Path -LiteralPath $finalManifest) { Fail "manifest $($plan.ManifestName) already exists; use a new identity" }
        Write-PublishJournal -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey `
            -Artifact $finalPath -Manifest $finalManifest -StagedManifest $stagedManifest `
            -ArtifactSha256 $SetupSha -ManifestSha256 (Get-FileSha256 -Path $stagedManifest) | Out-Null
        try {
            Move-Item -LiteralPath $stagedExe -Destination $finalPath
            Move-Item -LiteralPath $stagedManifest -Destination $finalManifest
        } catch {
            Remove-Item -LiteralPath $finalPath, $finalManifest, (Get-PublishJournalPath -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey) -Force -ErrorAction SilentlyContinue
            throw
        }
        Remove-Item -LiteralPath (Get-PublishJournalPath -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey) -Force -ErrorAction SilentlyContinue

        if ($plan.ChecksumName) {
            [void](Write-QualificationChecksums -Plan $plan -ArtifactPath $finalPath -ManifestPath $finalManifest)
        }

        Write-Host "`nInstaller: $finalPath" -ForegroundColor Green
        Write-Host "  size    : $SetupSize bytes"
        Write-Host "  SHA-256 : $SetupSha"
        Write-Host "  engine  : $EngineSha"
        Write-Host "  exe     : $MainSha"
    }
    else {
        [void](Assert-PathUnderRoot -Path $Staging -Root $AsciiRoot)
        if (Test-Path -LiteralPath $Staging) { Remove-Item -LiteralPath $Staging -Recurse -Force }
        New-Item -ItemType Directory -Force -Path $Staging | Out-Null
        $pkgName = [IO.Path]::GetFileNameWithoutExtension($plan.ArtifactName)
        $stagedZip = Join-Path $Staging $plan.ArtifactName
        $pkgRoot = Join-Path $Staging $pkgName
        New-Item -ItemType Directory -Force -Path $pkgRoot | Out-Null
        Copy-Item -LiteralPath $MainExe -Destination $pkgRoot
        $wv = Join-Path $ReleaseBin "WebView2Loader.dll"
        if (Test-Path -LiteralPath $wv) { Copy-Item -LiteralPath $wv -Destination $pkgRoot }
        Copy-Item -Recurse $StageDir (Join-Path $pkgRoot "engine")

        Compress-Archive -Path (Join-Path $pkgRoot "*") -DestinationPath $stagedZip -CompressionLevel Optimal
        $ZipSha = (Get-FileHash -Algorithm SHA256 $stagedZip).Hash
        $ZipSize = (Get-Item $stagedZip).Length

        $manifest = New-BuildManifest -Plan $plan -ProductName $ProductName -AppVersion $AppVersion `
            -Triple $Triple -SourceRoot $RepoInfo.Root -SourceCommit $RepoInfo.Commit `
            -SourceDirty $RepoInfo.Dirty -SourceOverride $RepoInfo.Overridden `
            -SourceCanonical $RepoInfo.IsCanonical -SourceRealRoot $RepoInfo.RealRoot `
            -Toolchain $toolchain -BuiltAtUtc ((Get-Date).ToUniversalTime().ToString("o")) `
            -EngineSha256 $EngineSha -EngineTreeSha256 $stageTree -EngineFiles $engineFiles `
            -MainExeSha256 $MainSha -ArchiveBytes $ZipSize -ArchiveSha256 $ZipSha `
            -InstallationIdentifier $InstallationIdentifier -MainBinaryName "$MainBinaryName.exe" `
            -OcrQualification $ocrEvidence `
            -NativeIsolation $nativeIsolation
        $stagedManifest = Join-Path $Staging $plan.ManifestName
        Write-Utf8 $stagedManifest ($manifest | ConvertTo-Json -Depth 6)

        # Crash-recoverable promotion (see the installed-mode comment above).
        $finalZip = Join-Path $plan.ArtifactDir $plan.ArtifactName
        $finalManifest = Join-Path $plan.ManifestDir $plan.ManifestName
        if (Test-Path -LiteralPath $finalZip) { Fail "$($plan.ArtifactName) already exists; use a new identity" }
        if (Test-Path -LiteralPath $finalManifest) { Fail "manifest $($plan.ManifestName) already exists; use a new identity" }
        Write-PublishJournal -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey `
            -Artifact $finalZip -Manifest $finalManifest -StagedManifest $stagedManifest `
            -ArtifactSha256 $ZipSha -ManifestSha256 (Get-FileSha256 -Path $stagedManifest) | Out-Null
        try {
            Move-Item -LiteralPath $stagedZip -Destination $finalZip
            Move-Item -LiteralPath $stagedManifest -Destination $finalManifest
        } catch {
            Remove-Item -LiteralPath $finalZip, $finalManifest, (Get-PublishJournalPath -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey) -Force -ErrorAction SilentlyContinue
            throw
        }
        Remove-Item -LiteralPath (Get-PublishJournalPath -ReleaseDir $plan.ManifestDir -Version $plan.ManifestKey) -Force -ErrorAction SilentlyContinue

        if ($plan.ChecksumName) {
            [void](Write-QualificationChecksums -Plan $plan -ArtifactPath $finalZip -ManifestPath $finalManifest)
        }

        Write-Host "`nPortable ZIP: $finalZip" -ForegroundColor Green
        Write-Host "  SHA-256 : $ZipSha"
    }

    Write-Host "`nBuild complete." -ForegroundColor Green
}
finally {
    if ($originalContents) {
        try { Restore-CapturedFiles $originalContents }
        catch { Write-Warning $_.Exception.Message }
    }
    if (Test-Path -LiteralPath $Staging) { [void](Assert-PathUnderRoot -Path $Staging -Root $AsciiRoot); Remove-Item -LiteralPath $Staging -Recurse -Force -ErrorAction SilentlyContinue }
}
