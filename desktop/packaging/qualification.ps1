# Development qualification build channel.
#
# The production release channel publishes an artifact and its manifest into the
# immutable release namespace (dist\phase6c\release) and is keyed by the
# application's semantic version. A *development qualification* build must not:
#   - consume a production release number or advance the product version;
#   - write anything into the release namespace;
#   - overwrite an earlier qualification with the same identifier.
# Its identity is a validated build identifier that is independent of the
# product's semantic version. This module computes and validates that identity
# and the qualification output layout, and builds the (shared) build manifest
# for both channels.
#
# Development qualification is not production release publication.
#
# Dot-sourced by build_release.ps1 and exercised by qualification.tests.ps1.
#
# NOTE: this file deliberately contains NO non-ASCII literals other than the
# product name it does not hard-code; all paths are ASCII.

Set-StrictMode -Version Latest

# The workspace_paths guards (Assert-PathUnderRoot, Get-NormalizedFullPath) are
# the containment primitives used here; load them if the caller has not.
if (-not (Get-Command Assert-PathUnderRoot -ErrorAction SilentlyContinue)) {
    . (Join-Path $PSScriptRoot 'workspace_paths.ps1')
}

# Bumped whenever the packaging workflow's outputs/fields change, so a manifest
# can be tied to the workflow version that produced it.
$script:PackagingWorkflowVersion = '1.5.0'
$script:Channels = @('release', 'qualification', 'pilot')
$script:QualificationRootRelative = 'dist\qualification'
$script:PilotRootRelative = 'dist\pilot'

# Catalogue configuration files (relative to the repository root) that define
# the installation identities. The release identity is the base Tauri config;
# the install *bundle* configuration lives in the installer config. The isolated
# DEV identity is the qualification installer config; the isolated PILOT
# technical-drafter identity is the pilot installer config.
$script:BaseConfRelative = 'desktop\src-tauri\tauri.conf.json'
$script:ReleaseInstallerConfRelative = 'desktop\src-tauri\tauri.installer.conf.json'
$script:QualificationInstallerConfRelative = 'desktop\src-tauri\tauri.qualification.conf.json'
$script:PilotInstallerConfRelative = 'desktop\src-tauri\tauri.pilot.conf.json'
# A narrow merge overlay, applied *after* the channel installer config. It may
# only change the WebView2 install mode; Assert-OfflineWebView2Config fails
# closed if it carries any identity, bundle or application setting.
$script:OfflineWebView2ConfRelative = 'desktop\src-tauri\tauri.webview2-offline.conf.json'
# The path passed to `tauri build --config` (the CLI runs from desktop/).
$script:OfflineWebView2CliRelative = 'src-tauri/tauri.webview2-offline.conf.json'

# Windows reserved device names: a directory/file whose stem is one of these
# names a device, not a file, even with an extension. Never allow one as a
# qualification id (it would be used as a directory name).
$script:ReservedDeviceNames = @(
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
)

# Validate a qualification build identifier and return it unchanged. A
# qualification id is used as a single directory-name component beneath
# dist\qualification and in artifact/manifest filenames, so it must be a safe,
# self-contained token:
#   - 1..64 ASCII characters: letters, digits, '.', '-', '_' only;
#   - must begin and end with a letter or digit (so '', '.', '..', a leading
#     dot and a trailing dot/space can never be produced);
#   - no '..' sequence;
#   - never a Windows reserved device name.
# Throws a clear refusal otherwise (fail closed).
function Assert-QualificationId {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Id)
    if ([string]::IsNullOrWhiteSpace($Id)) {
        throw 'REFUSED: qualification id is empty.'
    }
    # Deliberately NOT trimmed: surrounding whitespace is a typo, not an
    # identity. Refuse it rather than silently normalizing to a different id.
    $id = $Id
    if ($id.Length -gt 64) {
        throw "REFUSED: qualification id '$id' is longer than 64 characters."
    }
    if ($id -notmatch '^[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?$') {
        throw ("REFUSED: qualification id '$id' contains unsafe characters. Use only letters, digits, '.', '-' and '_', " +
               'beginning and ending with a letter or digit: no path separators, no traversal, no spaces or other symbols.')
    }
    if ($id -match '\.\.') {
        throw "REFUSED: qualification id '$id' contains a '..' traversal sequence."
    }
    $stem = ($id -split '\.')[0]
    if ($script:ReservedDeviceNames -contains $stem.ToUpperInvariant()) {
        throw "REFUSED: qualification id '$id' uses a reserved Windows device name."
    }
    return $id
}

# Deterministic default qualification id: a UTC timestamp plus the short source
# commit. Two builds from the same commit within the same second collide and are
# refused (fail closed); pass -QualificationId for an explicit identity.
function New-QualificationId {
    param(
        [AllowEmptyString()][string]$Commit,
        [datetime]$UtcNow = [datetime]::UtcNow
    )
    $short = if ($Commit -match '^[0-9a-fA-F]{7,40}') { $Commit.Substring(0, 7).ToLowerInvariant() } else { 'unknown' }
    return ('qual-' + $UtcNow.ToUniversalTime().ToString('yyyyMMddTHHmmssZ') + '-' + $short)
}

# A version token is interpolated into artifact/manifest filenames, so it must
# contain no path separators or whitespace. This does not replace the release
# script's MAJOR.MINOR.PATCH check on an explicit -Version; it is a defensive
# guard on the value read from tauri.conf.json.
function Assert-SafeVersionToken {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Version)
    if ([string]::IsNullOrWhiteSpace($Version)) { throw 'REFUSED: application version is empty.' }
    if ($Version.Length -gt 64) {
        throw "REFUSED: application version '$Version' is longer than 64 characters."
    }
    if ($Version -notmatch '^[0-9A-Za-z][0-9A-Za-z.+-]*$') {
        throw "REFUSED: application version '$Version' is not a safe filename token."
    }
    return $Version
}

# Validate a Tauri `mainBinaryName` token. The value is interpolated by the
# NSIS bundler into file paths, shortcut targets and — critically — the
# running-process check (`CheckIfAppIsRunning "${MAINBINARYNAME}.exe"`), so it
# must be a safe single file-name component: no path separators, no quotes, no
# whitespace and no trailing dot/space. It is never a path and never carries the
# `.exe` extension (the bundler appends that). Fails closed otherwise.
function Assert-MainBinaryNameToken {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Name)
    if ([string]::IsNullOrWhiteSpace($Name)) {
        throw 'REFUSED: main binary name (mainBinaryName) is empty.'
    }
    if ($Name.Length -gt 100) {
        throw "REFUSED: main binary name '$Name' is longer than 100 characters."
    }
    if ($Name -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' -or $Name.EndsWith('.') -or
        $Name.EndsWith('.exe', [StringComparison]::OrdinalIgnoreCase)) {
        throw ("REFUSED: main binary name '$Name' is not a safe file-name token. Use only letters, digits, " +
               "'.', '-' and '_', beginning with a letter or digit and without the '.exe' extension (the " +
               'bundler appends it): no path separators, quotes, whitespace or trailing dot.')
    }
    # A reserved Windows device name (CON, NUL, COM1, ...) names a device, not a
    # file, even with an extension, so `<name>.exe` would not be an ordinary
    # executable. Refuse it, mirroring the qualification-id guard.
    $stem = ($Name -split '\.')[0]
    if ($script:ReservedDeviceNames -contains $stem.ToUpperInvariant()) {
        throw "REFUSED: main binary name '$Name' uses a reserved Windows device name."
    }
    return $Name
}

# Read and parse a UTF-8 JSON configuration file, failing closed when absent.
function Read-JsonFile {
    param([Parameter(Mandatory)][string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        throw "REFUSED: expected configuration file not found: $Path"
    }
    return ([IO.File]::ReadAllText($Path, [Text.Encoding]::UTF8) | ConvertFrom-Json)
}

# Read a property that may be absent without triggering a strict-mode
# PropertyNotFoundException. Returns $null when the object or property is absent.
# Uses `.Properties.Match(...)` rather than `-contains` over `.Properties.Name`,
# because member enumeration of `.Name` over a *zero-property* object is itself a
# strict-mode error.
function Get-JsonProperty {
    param([AllowNull()]$Object, [Parameter(Mandatory)][string]$Name)
    if ($null -eq $Object) { return $null }
    if (@($Object.PSObject.Properties.Match($Name)).Count -gt 0) { return $Object.$Name }
    return $null
}

# Resolve the *effective* `mainBinaryName` for a build, i.e. the value the Tauri
# merge actually produces: the base config value, overridden by the installer
# config that the channel selects via `tauri build --config` (installed mode
# only). This is the name of the produced `<name>.exe`, the NSIS
# `MAINBINARYNAME`, and therefore the executable the installer/uninstaller
# matches a running process against. Reads only the configuration the build
# actually uses; asserts the token is safe. No filesystem mutation.
function Get-EffectiveMainBinaryName {
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][ValidateSet('release', 'qualification', 'pilot')][string]$Channel,
        [Parameter(Mandatory)][ValidateSet('installed', 'portable')][string]$Mode
    )
    $base = Read-JsonFile (Join-Path $RepoRoot $script:BaseConfRelative)
    $name = Get-JsonProperty $base 'mainBinaryName'
    # A portable build passes no `--config`, so only the base config applies; an
    # installed build merges the channel's installer config over the base.
    $overrideRel = $null
    if ($Mode -eq 'installed') {
        $overrideRel = if ($Channel -eq 'qualification') {
            $script:QualificationInstallerConfRelative
        } elseif ($Channel -eq 'pilot') {
            $script:PilotInstallerConfRelative
        } else {
            $script:ReleaseInstallerConfRelative
        }
    }
    if ($overrideRel) {
        $cfg = Read-JsonFile (Join-Path $RepoRoot $overrideRel)
        $override = Get-JsonProperty $cfg 'mainBinaryName'
        if (-not [string]::IsNullOrWhiteSpace([string]$override)) { $name = $override }
    }
    return (Assert-MainBinaryNameToken ([string]$name))
}

# Validate the narrow WebView2 offline-installer overlay. The overlay is merged
# over the channel's installer config by `tauri build --config`, in order, so it
# must not be able to alter the product name, identifier, executable name,
# install mode, language files or any other setting. It may set exactly one
# thing: a bundled (offline) WebView2 installer.
#
# Refuses downloadBootstrapper, embedBootstrapper and skip: none of those
# guarantees that a machine with no WebView2 runtime and no network can install.
function Assert-OfflineWebView2Config {
    param([Parameter(Mandatory)][string]$RepoRoot)
    $rel = $script:OfflineWebView2ConfRelative
    $path = Join-Path $RepoRoot $rel
    $cfg = Read-JsonFile $path

    $allowedTop = @('$schema', 'bundle')
    foreach ($p in @($cfg.PSObject.Properties)) {
        if ($allowedTop -notcontains $p.Name) {
            throw "REFUSED: offline WebView2 overlay '$rel' may not set top-level property '$($p.Name)'."
        }
    }
    $bundle = Get-JsonProperty $cfg 'bundle'
    if ($null -eq $bundle) {
        throw "REFUSED: offline WebView2 overlay '$rel' must define bundle.windows.webviewInstallMode."
    }
    foreach ($p in @($bundle.PSObject.Properties)) {
        if ($p.Name -ne 'windows') {
            throw "REFUSED: offline WebView2 overlay '$rel' may not set bundle property '$($p.Name)'."
        }
    }
    $windows = Get-JsonProperty $bundle 'windows'
    if ($null -eq $windows) {
        throw "REFUSED: offline WebView2 overlay '$rel' must define bundle.windows.webviewInstallMode."
    }
    foreach ($p in @($windows.PSObject.Properties)) {
        if ($p.Name -ne 'webviewInstallMode') {
            throw "REFUSED: offline WebView2 overlay '$rel' may not set bundle.windows property '$($p.Name)'."
        }
    }
    $mode = Get-JsonProperty $windows 'webviewInstallMode'
    if ($null -eq $mode) {
        throw "REFUSED: offline WebView2 overlay '$rel' must define webviewInstallMode."
    }
    foreach ($p in @($mode.PSObject.Properties)) {
        if (@('type', 'silent') -notcontains $p.Name) {
            throw "REFUSED: offline WebView2 overlay '$rel' may not set webviewInstallMode property '$($p.Name)'."
        }
    }
    $type = [string](Get-JsonProperty $mode 'type')
    if ($type -ne 'offlineInstaller') {
        throw ("REFUSED: offline WebView2 overlay '$rel' must use type 'offlineInstaller'; " +
               "found '$type'. downloadBootstrapper, embedBootstrapper and skip are not " +
               'acceptable substitutes for a self-contained offline installation.')
    }
    $silent = Get-JsonProperty $mode 'silent'
    if ($null -ne $silent -and -not ($silent -is [bool])) {
        throw "REFUSED: offline WebView2 overlay '$rel' must set a boolean silent value."
    }
    if ($silent -eq $false) {
        throw "REFUSED: offline WebView2 overlay '$rel' must set silent=true (unattended runtime installation)."
    }
    return [pscustomobject]@{
        mode        = 'offlineInstaller'
        silent      = $true
        config      = $script:OfflineWebView2CliRelative
        repo_config = $script:OfflineWebView2ConfRelative
    }
}

# Parse and validate the NSIS script that makensis actually consumed. A setup
# must not merely declare offline support: the active offline branch must embed
# the runtime with the expected oname and execute it silently. This helper is
# deliberately pure (file + text) so packaging tests can exercise every failure
# with fixtures instead of building an installer.
function Get-WebView2NsisEvidence {
    param([Parameter(Mandatory)][string]$NsiPath)
    if (-not (Test-Path -LiteralPath $NsiPath -PathType Leaf)) {
        throw "REFUSED: generated NSIS script not found: $NsiPath"
    }
    $text = [IO.File]::ReadAllText($NsiPath, [Text.Encoding]::UTF8)
    $modeDef = [regex]::Match($text, '(?m)^\s*!define\s+INSTALLWEBVIEW2MODE\s+"([^"]*)"')
    if (-not $modeDef.Success -or $modeDef.Groups[1].Value -ne 'offlineInstaller') {
        $found = if ($modeDef.Success) { $modeDef.Groups[1].Value } else { '(missing)' }
        throw "REFUSED: generated NSIS does not use INSTALLWEBVIEW2MODE=offlineInstaller (found '$found')."
    }
    $pathDef = [regex]::Match($text, '(?m)^\s*!define\s+WEBVIEW2INSTALLERPATH\s+"([^"]*)"')
    if (-not $pathDef.Success -or [string]::IsNullOrWhiteSpace($pathDef.Groups[1].Value)) {
        throw 'REFUSED: generated NSIS has no WEBVIEW2INSTALLERPATH; the offline runtime is not embedded.'
    }
    $installerPath = $pathDef.Groups[1].Value
    $fileDef = [regex]::Match($text, '(?m)^\s*File\s+"/oname=([^"]+)"\s+"\$\{WEBVIEW2INSTALLERPATH\}"')
    if (-not $fileDef.Success) {
        throw 'REFUSED: generated NSIS never embeds WEBVIEW2INSTALLERPATH (no File "/oname=..." directive).'
    }
    $embeddedPath = $fileDef.Groups[1].Value
    $embeddedName = [IO.Path]::GetFileName($embeddedPath.Replace('$TEMP\', '').Replace('$TEMP/', ''))
    if ($embeddedName -notmatch '^MicrosoftEdgeWebView2RuntimeInstaller.*\.exe$') {
        throw "REFUSED: unexpected embedded WebView2 filename '$embeddedName'."
    }
    # The offline branch must run the bundled installer silently. The Tauri
    # template passes ${WEBVIEW2INSTALLERARGS} (defined from the `silent` flag)
    # to ExecWait; require both the silent argument definition and the actual
    # ExecWait of the embedded payload. A branch that prompts, or that reaches a
    # downloader, is not acceptable for the target machine's unattended setup.
    $argsDef = [regex]::Match($text, '(?m)^\s*!define\s+WEBVIEW2INSTALLERARGS\s+"([^"]*)"')
    if (-not $argsDef.Success -or $argsDef.Groups[1].Value -notmatch '(^|\s)/silent(\s|$)') {
        throw 'REFUSED: generated NSIS does not install the bundled WebView2 runtime silently (/silent).'
    }
    $execDef = [regex]::Match($text, '(?m)^\s*ExecWait\s+"\$6\s+\$\{WEBVIEW2INSTALLERARGS\}\s+/install"')
    if (-not $execDef.Success) {
        throw 'REFUSED: generated NSIS does not ExecWait the bundled WebView2 runtime with the defined arguments.'
    }
    return [pscustomobject]@{
        mode           = 'offlineInstaller'
        installer_path = $installerPath
        embedded_path  = $embeddedPath
        embedded_name  = $embeddedName
    }
}

# Resolve the raw installation identities from the configuration files: the
# release identity (base Tauri config + installer bundle config) and the
# isolated DEV qualification identity (qualification installer config). No
# filesystem mutation. Strict-mode-safe: every property is read defensively.
function Get-InstallationIsolation {
    param([Parameter(Mandatory)][string]$RepoRoot)
    $base = Read-JsonFile (Join-Path $RepoRoot $script:BaseConfRelative)
    $installer = Read-JsonFile (Join-Path $RepoRoot $script:ReleaseInstallerConfRelative)
    $qual = Read-JsonFile (Join-Path $RepoRoot $script:QualificationInstallerConfRelative)
    # The pilot identity is only required when a pilot build is actually being
    # resolved; the DEV isolation assertion must keep working on synthetic
    # fixtures that predate it. A missing pilot config therefore yields $null
    # here and `Assert-PilotInstallationIsolation` fails closed on its own.
    $pilotPath = Join-Path $RepoRoot $script:PilotInstallerConfRelative
    $pilot = if (Test-Path -LiteralPath $pilotPath) { Read-JsonFile $pilotPath } else { $null }

    $releaseWindows = Get-JsonProperty (Get-JsonProperty $installer 'bundle') 'windows'
    $releaseNsis = Get-JsonProperty $releaseWindows 'nsis'
    $releaseStartMenu = Get-JsonProperty $releaseNsis 'startMenuFolder'

    $qualBuild = Get-JsonProperty $qual 'build'
    $qualFeatures = @()
    $features = Get-JsonProperty $qualBuild 'features'
    if ($features) { $qualFeatures = @($features) }

    $qualBundle = Get-JsonProperty $qual 'bundle'
    $qualWindows = Get-JsonProperty $qualBundle 'windows'
    $qualNsis = Get-JsonProperty $qualWindows 'nsis'
    $qualTargets = @()
    $targets = Get-JsonProperty $qualBundle 'targets'
    if ($targets) { $qualTargets = @($targets) }

    $pilotBuild = Get-JsonProperty $pilot 'build'
    $pilotFeatures = @()
    $pilotFeatureValues = Get-JsonProperty $pilotBuild 'features'
    if ($pilotFeatureValues) { $pilotFeatures = @($pilotFeatureValues) }

    $pilotBundle = Get-JsonProperty $pilot 'bundle'
    $pilotWindows = Get-JsonProperty $pilotBundle 'windows'
    $pilotNsis = Get-JsonProperty $pilotWindows 'nsis'
    $pilotTargets = @()
    $pilotTargetValues = Get-JsonProperty $pilotBundle 'targets'
    if ($pilotTargetValues) { $pilotTargets = @($pilotTargetValues) }

    return [pscustomobject]@{
        ReleaseProductName      = Get-JsonProperty $base 'productName'
        ReleaseIdentifier       = Get-JsonProperty $base 'identifier'
        ReleaseMainBinaryName   = Get-JsonProperty $base 'mainBinaryName'
        ReleaseStartMenu        = $releaseStartMenu
        DevProductName          = Get-JsonProperty $qual 'productName'
        DevIdentifier           = Get-JsonProperty $qual 'identifier'
        DevMainBinaryName       = Get-JsonProperty $qual 'mainBinaryName'
        DevStartMenu            = Get-JsonProperty $qualNsis 'startMenuFolder'
        DevFeatures             = $qualFeatures
        DevAllowDowngrades      = Get-JsonProperty $qualWindows 'allowDowngrades'
        DevBundleTargets        = $qualTargets
        DevNsisInstallMode      = Get-JsonProperty $qualNsis 'installMode'
        PilotProductName        = Get-JsonProperty $pilot 'productName'
        PilotIdentifier         = Get-JsonProperty $pilot 'identifier'
        PilotMainBinaryName     = Get-JsonProperty $pilot 'mainBinaryName'
        PilotStartMenu          = Get-JsonProperty $pilotNsis 'startMenuFolder'
        PilotFeatures           = $pilotFeatures
        PilotAllowDowngrades    = Get-JsonProperty $pilotWindows 'allowDowngrades'
        PilotBundleTargets      = $pilotTargets
        PilotNsisInstallMode    = Get-JsonProperty $pilotNsis 'installMode'
    }
}

# Prove, offline, that the DEV qualification identity is genuinely separate from
# the release identity. Fails closed (throws) on any collision or missing
# isolation property. Reads the actual packaging configuration files (base,
# release installer and qualification installer); it does not restate them.
function Assert-InstallationIsolation {
    param([Parameter(Mandatory)][string]$RepoRoot)
    $i = Get-InstallationIsolation -RepoRoot $RepoRoot
    if ([string]::IsNullOrWhiteSpace([string]$i.DevProductName)) {
        throw 'REFUSED: qualification product name is empty.'
    }
    if ($i.DevProductName -eq $i.ReleaseProductName) {
        throw ("REFUSED: qualification product name equals the release product name " +
               "('$($i.ReleaseProductName)'); the installer would collide with or upgrade the release application.")
    }
    if ([string]::IsNullOrWhiteSpace([string]$i.DevIdentifier)) {
        throw 'REFUSED: qualification application identifier is empty.'
    }
    if ($i.DevIdentifier -eq $i.ReleaseIdentifier) {
        throw ("REFUSED: qualification identifier equals the release identifier " +
               "('$($i.ReleaseIdentifier)'); the WebView2 profile and Tauri data directory would be shared.")
    }
    if ($i.DevFeatures -notcontains 'dev-qualification') {
        throw 'REFUSED: qualification config does not enable the dev-qualification feature (wrong runtime data root).'
    }
    if ($i.DevFeatures -notcontains 'installed') {
        throw 'REFUSED: qualification config does not enable the installed feature.'
    }
    if ($i.DevAllowDowngrades -ne $false) {
        throw 'REFUSED: qualification config must set bundle.windows.allowDowngrades=false.'
    }
    if ($i.DevBundleTargets -notcontains 'nsis') {
        throw 'REFUSED: qualification config must target the nsis bundler.'
    }
    if ($i.DevNsisInstallMode -ne 'currentUser') {
        throw "REFUSED: qualification config must install per-user (currentUser), found '$($i.DevNsisInstallMode)'."
    }
    if ([string]::IsNullOrWhiteSpace([string]$i.DevStartMenu)) {
        throw ('REFUSED: qualification config must set an explicit, non-empty ' +
               'start menu folder (bundle.windows.nsis.startMenuFolder); a default ' +
               'would be derived from the product name.')
    }
    if (-not [string]::IsNullOrWhiteSpace([string]$i.ReleaseStartMenu) -and
        $i.DevStartMenu -eq $i.ReleaseStartMenu) {
        throw ("REFUSED: qualification start menu folder equals the release start menu folder " +
               "('$($i.ReleaseStartMenu)'); shortcuts would collide.")
    }
    # Executable / running-process identity. The NSIS template matches a running
    # application by executable name only (`FindProcessCurrentUser` /
    # `KillProcessCurrentUser "${MAINBINARYNAME}.exe"`), independently of the
    # uninstall registry key. If the DEV installer reused the release
    # executable name it would detect — and, in silent/passive mode, forcibly
    # terminate — the unrelated release application. The DEV build must therefore
    # have its own executable/process identity, distinct from the release one
    # (case-insensitively, because Windows process names are case-insensitive).
    if ([string]::IsNullOrWhiteSpace([string]$i.DevMainBinaryName)) {
        throw ('REFUSED: qualification config must set its own mainBinaryName ' +
               '(the DEV executable/process identity); without it the DEV installer would match the release ' +
               'executable and could terminate the running release application.')
    }
    $devBinary = Assert-MainBinaryNameToken ([string]$i.DevMainBinaryName)
    $releaseBinary = Get-EffectiveMainBinaryName -RepoRoot $RepoRoot -Channel release -Mode installed
    if ([string]::Equals($devBinary, $releaseBinary, [StringComparison]::OrdinalIgnoreCase)) {
        throw ("REFUSED: qualification mainBinaryName equals the release executable name " +
               "('$releaseBinary'); the DEV installer's running-process check would match (and could " +
               'terminate) the release application.')
    }
    $devProcess = "$devBinary.exe"
    $releaseProcess = "$releaseBinary.exe"
    if ([string]::Equals($devProcess, $releaseProcess, [StringComparison]::OrdinalIgnoreCase)) {
        throw ("REFUSED: qualification process identity '$devProcess' equals the release process identity " +
               "'$releaseProcess'.")
    }
    return $i
}

# Prove, offline, that the PILOT identity is genuinely separate from BOTH the
# release and the DEV identity. The pilot installer must never collide with,
# upgrade, downgrade or share a WebView2 profile/data root with either of them.
function Assert-PilotInstallationIsolation {
    param([Parameter(Mandatory)][string]$RepoRoot)
    $i = Get-InstallationIsolation -RepoRoot $RepoRoot
    if ([string]::IsNullOrWhiteSpace([string]$i.PilotProductName)) {
        throw 'REFUSED: pilot product name is empty.'
    }
    if ($i.PilotProductName -eq $i.ReleaseProductName) {
        throw ("REFUSED: pilot product name equals the release product name " +
               "('$($i.ReleaseProductName)'); the installer would collide with the release application.")
    }
    if ($i.PilotProductName -eq $i.DevProductName) {
        throw ("REFUSED: pilot product name equals the DEV product name " +
               "('$($i.DevProductName)'); the installer would collide with the DEV application.")
    }
    if ([string]::IsNullOrWhiteSpace([string]$i.PilotIdentifier)) {
        throw 'REFUSED: pilot application identifier is empty.'
    }
    if ($i.PilotIdentifier -eq $i.ReleaseIdentifier) {
        throw ("REFUSED: pilot identifier equals the release identifier " +
               "('$($i.ReleaseIdentifier)'); the WebView2 profile and Tauri data directory would be shared.")
    }
    if ($i.PilotIdentifier -eq $i.DevIdentifier) {
        throw ("REFUSED: pilot identifier equals the DEV identifier " +
               "('$($i.DevIdentifier)'); the WebView2 profile and Tauri data directory would be shared.")
    }
    if ($i.PilotFeatures -notcontains 'pilot-qualification') {
        throw 'REFUSED: pilot config does not enable the pilot-qualification feature (wrong runtime data root).'
    }
    if ($i.PilotFeatures -notcontains 'installed') {
        throw 'REFUSED: pilot config does not enable the installed feature.'
    }
    if ($i.PilotFeatures -contains 'dev-qualification') {
        throw 'REFUSED: pilot config must not also enable the DEV qualification feature.'
    }
    if ($i.PilotAllowDowngrades -ne $false) {
        throw 'REFUSED: pilot config must set bundle.windows.allowDowngrades=false.'
    }
    if ($i.PilotBundleTargets -notcontains 'nsis') {
        throw 'REFUSED: pilot config must target the nsis bundler.'
    }
    if ($i.PilotNsisInstallMode -ne 'currentUser') {
        throw "REFUSED: pilot config must install per-user (currentUser), found '$($i.PilotNsisInstallMode)'."
    }
    if ([string]::IsNullOrWhiteSpace([string]$i.PilotStartMenu)) {
        throw ('REFUSED: pilot config must set an explicit, non-empty ' +
               'start menu folder (bundle.windows.nsis.startMenuFolder).')
    }
    if ($i.PilotStartMenu -eq $i.ReleaseStartMenu) {
        throw ("REFUSED: pilot start menu folder equals the release start menu folder " +
               "('$($i.ReleaseStartMenu)'); shortcuts would collide.")
    }
    if ($i.PilotStartMenu -eq $i.DevStartMenu) {
        throw ("REFUSED: pilot start menu folder equals the DEV start menu folder " +
               "('$($i.DevStartMenu)'); shortcuts would collide.")
    }
    if ([string]::IsNullOrWhiteSpace([string]$i.PilotMainBinaryName)) {
        throw ('REFUSED: pilot config must set its own mainBinaryName ' +
               '(the PILOT executable/process identity).')
    }
    $pilotBinary = Assert-MainBinaryNameToken ([string]$i.PilotMainBinaryName)
    $releaseBinary = Get-EffectiveMainBinaryName -RepoRoot $RepoRoot -Channel release -Mode installed
    $devBinary = Get-EffectiveMainBinaryName -RepoRoot $RepoRoot -Channel qualification -Mode installed
    if ([string]::Equals($pilotBinary, $releaseBinary, [StringComparison]::OrdinalIgnoreCase)) {
        throw ("REFUSED: pilot mainBinaryName equals the release executable name " +
               "('$releaseBinary'); the pilot installer's running-process check would match the release application.")
    }
    if ([string]::Equals($pilotBinary, $devBinary, [StringComparison]::OrdinalIgnoreCase)) {
        throw ("REFUSED: pilot mainBinaryName equals the DEV executable name " +
               "('$devBinary'); the pilot installer's running-process check would match the DEV application.")
    }
    return $i
}

# Compute the output layout for a build and return a plan object. Performs no
# filesystem mutation; every derived qualification/pilot path is
# containment-checked against the repository and its own root before use.
function Resolve-BuildChannel {
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [Parameter(Mandatory)][ValidateSet('release', 'qualification', 'pilot')][string]$Channel,
        [AllowEmptyString()][string]$QualificationId,
        [Parameter(Mandatory)][AllowEmptyString()][string]$AppVersion,
        [Parameter(Mandatory)][ValidateSet('installed', 'portable')][string]$Mode,
        [string]$Triple = 'x86_64-pc-windows-gnu'
    )
    $version = Assert-SafeVersionToken $AppVersion
    $root = Get-NormalizedFullPath $RepoRoot
    $releaseRoot = Get-NormalizedFullPath (Join-Path $root 'dist\phase6c')
    $releaseDir = Join-Path $releaseRoot 'release'
    $portableDir = Join-Path $releaseRoot 'portable'

    $isQualification = ($Channel -eq 'qualification')
    $isPilot = ($Channel -eq 'pilot')
    $isNonRelease = $isQualification -or $isPilot
    $id = ''
    # Derive the architecture from the target triple actually used, so the
    # manifest cannot silently misreport it if the triple ever changes.
    $targetArch = if ($Triple -match '^(x86_64|amd64)') { 'x64' }
                  elseif ($Triple -match '^(i[3-6]86|x86)') { 'x86' }
                  elseif ($Triple -match '^aarch64') { 'arm64' }
                  else { ($Triple -split '-')[0] }
    $tauriConfig = if ($Mode -eq 'installed') {
        if ($isQualification) { 'src-tauri/tauri.qualification.conf.json' }
        elseif ($isPilot) { 'src-tauri/tauri.pilot.conf.json' }
        else { 'src-tauri/tauri.installer.conf.json' }
    } else { $null }

    if ($isNonRelease) {
        $id = Assert-QualificationId $QualificationId
        $label = if ($isPilot) { 'pilot' } else { 'qualification' }
        $rootRelative = if ($isPilot) { $script:PilotRootRelative } else { $script:QualificationRootRelative }
        $channelRoot = Get-NormalizedFullPath (Join-Path $root $rootRelative)
        # The channel root must itself be beneath the repository ...
        [void](Assert-PathUnderRoot -Path $channelRoot -Root $root)
        $channelDir = Get-NormalizedFullPath (Join-Path $channelRoot $id)
        # ... and each build writes to a strict child of it (never the root).
        [void](Assert-PathUnderRoot -Path $channelDir -Root $channelRoot)
        # Defence in depth: a non-release build must never name anything inside
        # the immutable production release namespace. The lexical check catches a
        # malicious id; the real-path check catches a reparse point placed at the
        # channel root (which the lexical check cannot see).
        $releaseRootPrefix = $releaseRoot + [IO.Path]::DirectorySeparatorChar
        if ($channelDir.StartsWith($releaseRootPrefix, [StringComparison]::OrdinalIgnoreCase)) {
            throw "REFUSED: $label output '$channelDir' resolves inside the production release namespace '$releaseRoot'."
        }
        $realRepoRoot = Get-RealPath $root
        $realRepoPrefix = $realRepoRoot + [IO.Path]::DirectorySeparatorChar
        $realReleaseRoot = if (Test-Path -LiteralPath $releaseRoot) { Get-RealPath $releaseRoot } else { '' }
        # Check both the channel root AND the per-id directory: a junction could
        # be planted at either level.
        foreach ($candidate in @($channelRoot, $channelDir)) {
            if (-not (Test-Path -LiteralPath $candidate)) { continue }
            $realCandidate = Get-RealPath $candidate
            if (-not $realCandidate.StartsWith($realRepoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
                throw "REFUSED: $label path '$candidate' resolves (through a reparse point) outside the repository '$realRepoRoot'."
            }
            if ($realReleaseRoot -ne '' -and
                ([string]::Equals($realCandidate, $realReleaseRoot, [StringComparison]::OrdinalIgnoreCase) -or
                 $realCandidate.StartsWith($realReleaseRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase))) {
                throw "REFUSED: $label path '$candidate' resolves (through a reparse point) into the production release namespace '$realReleaseRoot'."
            }
        }
        $artifactDir = $channelDir
        $manifestDir = $channelDir
        if ($isPilot) {
            $artifactName = if ($Mode -eq 'installed') {
                "Teikningayfirferd-Pilot-Setup-$version-pilot-$id-x64.exe"
            } else {
                "Teikningayfirferd-portable-$version-pilot-$id.zip"
            }
            $manifestName = "build-manifest-pilot-$id.json"
            $buildId = "pilot-$id"
        } else {
            $artifactName = if ($Mode -eq 'installed') {
                "Teikningayfirferd-Setup-$version-qual-$id-x64.exe"
            } else {
                "Teikningayfirferd-portable-$version-qual-$id.zip"
            }
            $manifestName = "build-manifest-qual-$id.json"
            $buildId = "qual-$id"
        }
        $checksumName = 'SHA256SUMS.txt'
        $manifestKey = $id
    } else {
        $artifactDir = if ($Mode -eq 'installed') { $releaseDir } else { $portableDir }
        $artifactName = if ($Mode -eq 'installed') {
            "Teikningayfirferd-Setup-$version-x64.exe"
        } else {
            "Teikningayfirferd-portable-$version.zip"
        }
        $manifestDir = $releaseDir
        $manifestName = "build-manifest-$version.json"
        $checksumName = ''
        $manifestKey = $version
        $buildId = $version
    }

    # Roots the publication journal may name. The (untrusted) journal is only
    # ever acted on inside these: for the release channel the artifact may live in
    # portable/ while the manifest lives in release/; for qualification/pilot both
    # live in the per-identifier directory.
    # Force an array even when dedup collapses to one root (a scalar would
    # serialize differently in the plan JSON).
    $allowedRoots = @(@($manifestDir, $artifactDir) | Select-Object -Unique)

    return [pscustomobject]@{
        Channel                  = $Channel
        IsQualification          = $isQualification
        IsPilot                  = $isPilot
        QualificationId          = if ($isQualification) { $id } else { $null }
        PilotId                  = if ($isPilot) { $id } else { $null }
        BuildId                  = $buildId
        Mode                     = $Mode
        AppVersion               = $version
        TargetTriple             = $Triple
        TargetArch               = $targetArch
        ArtifactDir              = $artifactDir
        ArtifactName             = $artifactName
        ManifestDir              = $manifestDir
        ManifestName             = $manifestName
        ManifestKey              = $manifestKey
        ChecksumName             = $checksumName
        AllowedRoots             = $allowedRoots
        TauriConfig              = $tauriConfig
        PackagingWorkflowVersion = $script:PackagingWorkflowVersion
    }
}

# A qualification build identity is unique. Refuse to reuse one rather than
# overwrite an existing qualification artifact. Callers run this AFTER resolving
# any interrupted publication, so only a genuinely-used identity remains.
function Assert-QualificationDirAvailable {
    param(
        [Parameter(Mandatory)][string]$Dir,
        [ValidateSet('qualification', 'pilot')][string]$Label = 'qualification'
    )
    if (Test-Path -LiteralPath $Dir) {
        $entries = @(Get-ChildItem -LiteralPath $Dir -Force -ErrorAction SilentlyContinue)
        if ($entries.Count -gt 0) {
            throw ("REFUSED: $Label output '$Dir' already exists and is in use; the build id was " +
                   "already used. Choose a new -QualificationId ($Label artifacts are never overwritten).")
        }
    }
    return $Dir
}

# Build the build/qualification manifest. Shared by both channels so the
# validate-only plan and a real build can never diverge. Field order preserves
# the previous release manifest prefix; channel/identity/provenance fields are
# appended, so older readers that ignore unknown keys keep working.
function New-BuildManifest {
    param(
        [Parameter(Mandatory)] $Plan,
        [Parameter(Mandatory)][string]$ProductName,
        [Parameter(Mandatory)][string]$AppVersion,
        [Parameter(Mandatory)][string]$Triple,
        [Parameter(Mandatory)][string]$SourceRoot,
        [Parameter(Mandatory)][string]$SourceCommit,
        [Parameter(Mandatory)][bool]$SourceDirty,
        [Parameter(Mandatory)][bool]$SourceOverride,
        [bool]$SourceCanonical = $false,
        [AllowEmptyString()][string]$SourceRealRoot = '',
        [Parameter(Mandatory)] $Toolchain,
        [Parameter(Mandatory)][string]$BuiltAtUtc,
        [string]$EngineExe = 'engine/bim_bridge.exe',
        [AllowNull()]$EngineSha256 = $null,
        [AllowNull()]$EngineTreeSha256 = $null,
        [AllowNull()]$EngineFiles = $null,
        [AllowNull()]$MainExeSha256 = $null,
        [AllowNull()]$InstallerBytes = $null,
        [AllowNull()]$InstallerSha256 = $null,
        [AllowNull()]$ArchiveBytes = $null,
        [AllowNull()]$ArchiveSha256 = $null,
        [AllowEmptyString()][string]$InstallationIdentifier = '',
        [AllowEmptyString()][string]$MainBinaryName = '',
        [AllowNull()]$WebView2 = $null,
        [AllowNull()]$OcrQualification = $null,
        [AllowNull()]$NativeIsolation = $null
    )
    if ($Triple -ne $Plan.TargetTriple) {
        throw "REFUSED: target triple '$Triple' does not match the resolved plan's '$($Plan.TargetTriple)'."
    }
    $m = [ordered]@{
        product         = $ProductName
        mode            = $Plan.Mode
        version         = $AppVersion
        target          = $Plan.TargetTriple
        source_root     = $SourceRoot
        source_commit   = $SourceCommit
        source_dirty    = $SourceDirty
        source_override = $SourceOverride
        built_at_utc    = $BuiltAtUtc
    }
    if ($Plan.Mode -eq 'installed') {
        $m.installer = $Plan.ArtifactName
        $m.installer_bytes = $InstallerBytes
        $m.installer_sha256 = $InstallerSha256
    } else {
        $m.archive = $Plan.ArtifactName
        $m.archive_bytes = $ArchiveBytes
        $m.archive_sha256 = $ArchiveSha256
    }
    $m.main_exe_sha256 = $MainExeSha256
    if ($Plan.Mode -eq 'installed') { $m.engine_exe = $EngineExe }
    $m.engine_sha256 = $EngineSha256
    $m.engine_tree_sha256 = $EngineTreeSha256
    $m.engine_files = $EngineFiles

    # --- channel / build-identity / provenance extension ---
    $m.channel = $Plan.Channel
    $m.application_version = $AppVersion
    $m.build_id = $Plan.BuildId
    $m.qualification_id = if ($Plan.IsQualification) { $Plan.QualificationId } else { $null }
    $m.pilot_id = if ($Plan.IsPilot) { $Plan.PilotId } else { $null }
    $m.target_arch = $Plan.TargetArch
    $m.source_canonical = $SourceCanonical
    $m.source_real_root = $SourceRealRoot
    $m.packaging_workflow_version = $Plan.PackagingWorkflowVersion
    $m.build_configuration = [ordered]@{
        mode         = $Plan.Mode
        channel      = $Plan.Channel
        target       = $Plan.TargetTriple
        target_arch  = $Plan.TargetArch
        bundler      = if ($Plan.Mode -eq 'installed') { 'nsis' } else { 'zip' }
        tauri_config = $Plan.TauriConfig
    }
    # Offline packaging provenance: recorded only for an explicit offline build,
    # so historical manifests keep their previous shape. The evidence is read
    # from the NSIS script and the actual embedded runtime payload after build.
    if ($null -ne $WebView2) {
        $m.webview2 = $WebView2
        if ($Plan.Mode -eq 'installed') {
            $m.build_configuration.tauri_config_overlays = @([string](Get-JsonProperty $WebView2 'config'))
            $m.build_configuration.webview2_mode = [string](Get-JsonProperty $WebView2 'mode')
        }
    }
    # Offline OCR packaging provenance: recorded only for an explicit OCR
    # qualification build, so native-only manifests keep their previous shape.
    if ($null -ne $OcrQualification) {
        $m.ocr_qualification = $OcrQualification
        $m.build_configuration.qualification_ocr = $true
    }
    # Native-only package-boundary evidence: recorded only for a normal build so
    # a release manifest proves the frozen engine did not inherit OCR packages
    # from the freeze interpreter.
    if ($null -ne $NativeIsolation) {
        $m.native_isolation = $NativeIsolation
        $m.build_configuration.qualification_ocr = $false
    }
    # Installation identity: which product/identifier this artifact installs as.
    # For a qualification build this is the isolated DEV identity, which must
    # differ from the release identity (Assert-InstallationIsolation).
    $m.installation = [ordered]@{
        product_name           = $ProductName
        application_identifier = $InstallationIdentifier
        main_binary_name       = $MainBinaryName
        tauri_config           = $Plan.TauriConfig
    }
    $m.toolchain = $Toolchain
    return $m
}

# Write the qualification checksum sidecar (SHA-256 of the artifact and the
# manifest) beside them. Release builds have no ChecksumName and are unchanged.
function Write-QualificationChecksums {
    param(
        [Parameter(Mandatory)] $Plan,
        [Parameter(Mandatory)][string]$ArtifactPath,
        [Parameter(Mandatory)][string]$ManifestPath
    )
    if (-not $Plan.ChecksumName) { return '' }
    $artifactHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $ArtifactPath).Hash
    $manifestHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $ManifestPath).Hash
    $lines = @(
        "$artifactHash  $($Plan.ArtifactName)",
        "$manifestHash  $($Plan.ManifestName)"
    )
    $out = Join-Path $Plan.ArtifactDir $Plan.ChecksumName
    [IO.File]::WriteAllText($out, (($lines -join "`n") + "`n"), (New-Object Text.UTF8Encoding($false)))
    return $out
}
