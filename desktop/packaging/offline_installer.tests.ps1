# Offline, non-destructive tests for the self-contained WebView2 packaging route.
#
# These tests never build an installer, never download a runtime and never
# install anything. They validate the narrow merge overlay and the real
# build_release.ps1 planning path (-ValidateOnly), which stops before any
# version stamp, freeze, Tauri build or NSIS run.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File offline_installer.tests.ps1
# Exit code 0 = all scenarios pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'qualification.ps1')

$script:RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$script:ScriptPath = Join-Path $script:RepoRoot 'build_release.ps1'
$script:OverlayRelative = 'desktop\src-tauri\tauri.webview2-offline.conf.json'
$script:OverlayPath = Join-Path $script:RepoRoot $script:OverlayRelative
$script:ReleaseInstallerPath = Join-Path $script:RepoRoot 'desktop\src-tauri\tauri.installer.conf.json'

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}
function Assert-Throws([scriptblock]$Body, [string]$Msg, [string]$Match = '') {
    $threw = $false; $reason = ''
    try { & $Body | Out-Null } catch { $threw = $true; $reason = [string]$_.Exception.Message }
    Assert-True $threw $Msg
    if ($Match) { Assert-True ($reason -like "*$Match*") "$Msg :: refusal reason mentions '$Match'" }
}
function Assert-Equal($Actual, $Expected, [string]$Msg) {
    Assert-True ("$Actual" -eq "$Expected") ("$Msg (got '$Actual', expected '$Expected')")
}

function Invoke-BuildScript {
    param([string[]]$ScriptArgs)
    $previousEap = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & powershell -NoProfile -ExecutionPolicy Bypass -File $script:ScriptPath @ScriptArgs 2>&1
        return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($output | Out-String) }
    } finally {
        $ErrorActionPreference = $previousEap
    }
}

function Write-JsonFixture([string]$Path, [string]$Json) {
    $dir = Split-Path -Parent $Path
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    [IO.File]::WriteAllText($Path, $Json, (New-Object Text.UTF8Encoding($false)))
}

$base = Join-Path ([IO.Path]::GetTempPath()) ("bim-offline-tests-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $base | Out-Null
$releaseHashBefore = if (Test-Path -LiteralPath (Join-Path $script:RepoRoot 'dist\phase6c\release\Teikningayfirferd-Setup-0.7.6-x64.exe')) {
    (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $script:RepoRoot 'dist\phase6c\release\Teikningayfirferd-Setup-0.7.6-x64.exe')).Hash
} else { $null }

try {
    # -- A. The committed overlay is exactly a WebView2 mode override ----------
    Write-Host 'Scenario A: committed offline overlay is narrow and correct'
    Assert-True (Test-Path -LiteralPath $script:OverlayPath) 'offline overlay exists'
    $overlay = Read-JsonFile $script:OverlayPath
    $bundle = Get-JsonProperty $overlay 'bundle'
    $windows = Get-JsonProperty $bundle 'windows'
    $mode = Get-JsonProperty $windows 'webviewInstallMode'
    Assert-Equal (Get-JsonProperty $mode 'type') 'offlineInstaller' 'overlay selects offlineInstaller'
    Assert-Equal (Get-JsonProperty $mode 'silent') $true 'overlay installs the runtime silently'
    $raw = [IO.File]::ReadAllText($script:OverlayPath, [Text.Encoding]::UTF8)
    Assert-True ($raw -notmatch 'downloadBootstrapper') 'overlay never uses downloadBootstrapper'
    Assert-True ($raw -notmatch 'embedBootstrapper') 'overlay never uses embedBootstrapper'
    Assert-True ($raw -notmatch '"type"\s*:\s*"skip"') 'overlay never uses skip'
    Assert-True ($raw -notmatch 'productName|mainBinaryName|identifier|startMenuFolder') 'overlay contains no identity settings'

    $evidence = Assert-OfflineWebView2Config -RepoRoot $script:RepoRoot
    Assert-Equal $evidence.mode 'offlineInstaller' 'helper returns offlineInstaller'
    Assert-Equal $evidence.silent $true 'helper returns silent=true'
    Assert-Equal $evidence.config 'src-tauri/tauri.webview2-offline.conf.json' 'helper records the CLI-relative overlay path'

    # The ordinary release installer configuration is intentionally unchanged:
    # only an explicit -OfflineWebView2 build merges the overlay.
    $releaseCfg = Read-JsonFile $script:ReleaseInstallerPath
    $normalMode = Get-JsonProperty (Get-JsonProperty (Get-JsonProperty $releaseCfg 'bundle') 'windows') 'webviewInstallMode'
    Assert-Equal (Get-JsonProperty $normalMode 'type') 'skip' 'ordinary installer configuration is unchanged (skip)'

    # -- B. Negative controls fail closed -------------------------------------
    Write-Host 'Scenario B: unsafe or incomplete overlays are refused'
    $negRoot = Join-Path $base 'neg'
    $negPath = Join-Path $negRoot $script:OverlayRelative
    $cases = @(
        @{ Name = 'skip'; Json = '{"bundle":{"windows":{"webviewInstallMode":{"type":"skip"}}}}'; Match = 'offlineInstaller' },
        @{ Name = 'download'; Json = '{"bundle":{"windows":{"webviewInstallMode":{"type":"downloadBootstrapper"}}}}'; Match = 'offlineInstaller' },
        @{ Name = 'embed'; Json = '{"bundle":{"windows":{"webviewInstallMode":{"type":"embedBootstrapper"}}}}'; Match = 'offlineInstaller' },
        @{ Name = 'not-silent'; Json = '{"bundle":{"windows":{"webviewInstallMode":{"type":"offlineInstaller","silent":false}}}}'; Match = 'silent=true' },
        @{ Name = 'silent-string'; Json = '{"bundle":{"windows":{"webviewInstallMode":{"type":"offlineInstaller","silent":"false"}}}}'; Match = 'boolean' },
        @{ Name = 'no-bundle'; Json = '{}'; Match = 'must define' },
        @{ Name = 'no-mode'; Json = '{"bundle":{"windows":{}}}'; Match = 'must define' },
        @{ Name = 'identity'; Json = '{"productName":"Shadow","bundle":{"windows":{"webviewInstallMode":{"type":"offlineInstaller"}}}}'; Match = 'top-level property' },
        @{ Name = 'window-setting'; Json = '{"bundle":{"windows":{"mainBinaryName":"Other","webviewInstallMode":{"type":"offlineInstaller"}}}}'; Match = 'bundle.windows property' }
    )
    foreach ($case in $cases) {
        if (Test-Path -LiteralPath $negPath) { Remove-Item -LiteralPath $negPath -Force }
        Write-JsonFixture $negPath $case.Json
        Assert-Throws { Assert-OfflineWebView2Config -RepoRoot $negRoot } "overlay '$($case.Name)' is refused" $case.Match
    }
    if (Test-Path -LiteralPath $negRoot) { Remove-Item -LiteralPath $negRoot -Recurse -Force }
    Assert-Throws { Assert-OfflineWebView2Config -RepoRoot $negRoot } 'a missing overlay is refused' 'not found'

    # -- B2. Generated-NSIS payload contract (fixtures, no build) --------------
    Write-Host 'Scenario B2: NSIS payload checks reject incomplete offline branches'
    $nsiDir = Join-Path $base 'nsi'
    New-Item -ItemType Directory -Force -Path $nsiDir | Out-Null
    $validNsi = @'
!define INSTALLWEBVIEW2MODE "offlineInstaller"
!define WEBVIEW2INSTALLERARGS "/silent"
!define WEBVIEW2INSTALLERPATH "C:\cache\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
File "/oname=$TEMP\MicrosoftEdgeWebView2RuntimeInstaller.exe" "${WEBVIEW2INSTALLERPATH}"
ExecWait "$6 ${WEBVIEW2INSTALLERARGS} /install" $1
'@
    $nsiCases = @(
        @{ Name = 'valid'; Text = $validNsi; Throws = $false; Match = '' },
        @{ Name = 'skip'; Text = $validNsi.Replace('offlineInstaller', 'skip'); Throws = $true; Match = 'offlineInstaller' },
        @{ Name = 'no-path'; Text = $validNsi -replace '(?m)^!define WEBVIEW2INSTALLERPATH.*$', ''; Throws = $true; Match = 'WEBVIEW2INSTALLERPATH' },
        @{ Name = 'no-file'; Text = ($validNsi -split "`n" | Where-Object { $_ -notmatch '^File ' }) -join "`n"; Throws = $true; Match = 'never embeds' },
        @{ Name = 'wrong-name'; Text = $validNsi.Replace('MicrosoftEdgeWebView2RuntimeInstaller.exe', 'SomethingElse.exe'); Throws = $true; Match = 'unexpected embedded' },
        @{ Name = 'not-silent'; Text = $validNsi.Replace('/silent', ''); Throws = $true; Match = 'silently' },
        @{ Name = 'no-exec'; Text = ($validNsi -split "`n" | Where-Object { $_ -notmatch '^ExecWait ' }) -join "`n"; Throws = $true; Match = 'ExecWait' }
    )
    foreach ($case in $nsiCases) {
        $nsiPath = Join-Path $nsiDir ("$($case.Name).nsi")
        [IO.File]::WriteAllText($nsiPath, $case.Text, (New-Object Text.UTF8Encoding($false)))
        if ($case.Throws) {
            Assert-Throws { Get-WebView2NsisEvidence -NsiPath $nsiPath } "NSIS fixture '$($case.Name)' is refused" $case.Match
        } else {
            $nsiEvidence = Get-WebView2NsisEvidence -NsiPath $nsiPath
            Assert-Equal $nsiEvidence.mode 'offlineInstaller' 'valid NSIS fixture selects offlineInstaller'
            Assert-Equal $nsiEvidence.embedded_name 'MicrosoftEdgeWebView2RuntimeInstaller.exe' 'valid NSIS fixture records the embedded name'
            Assert-Equal $nsiEvidence.installer_path 'C:\cache\MicrosoftEdgeWebView2RuntimeInstallerX64.exe' 'valid NSIS fixture records the source path'
        }
    }
    Assert-Throws { Get-WebView2NsisEvidence -NsiPath (Join-Path $nsiDir 'missing.nsi') } 'a missing NSIS script is refused' 'not found'

    # -- C. Real planning path (no build) -------------------------------------
    Write-Host 'Scenario C: build_release.ps1 -ValidateOnly records the offline route'
    $planDir = Join-Path $base 'plans'
    New-Item -ItemType Directory -Force -Path $planDir | Out-Null

    $offlinePlanPath = Join-Path $planDir 'release-offline.json'
    $r1 = Invoke-BuildScript @('-Mode', 'installed', '-Version', '0.9.98', '-OfflineWebView2', '-ValidateOnly', '-PlanPath', $offlinePlanPath)
    Assert-Equal $r1.ExitCode 0 'offline release validate-only succeeds'
    $p1 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $offlinePlanPath | ConvertFrom-Json)
    Assert-Equal $p1.plan.tauri_config 'src-tauri/tauri.installer.conf.json' 'offline plan keeps the release installer config as primary'
    Assert-Equal @($p1.plan.tauri_config_overlays).Count 1 'offline plan records exactly one overlay'
    Assert-Equal @($p1.plan.tauri_config_overlays)[0] 'src-tauri/tauri.webview2-offline.conf.json' 'offline plan records the offline overlay'
    $baseCfg = Read-JsonFile (Join-Path $script:RepoRoot 'desktop\src-tauri\tauri.conf.json')
    Assert-Equal $p1.plan.webview2.mode 'offlineInstaller' 'offline plan records offlineInstaller'
    Assert-Equal $p1.manifest.webview2.mode 'offlineInstaller' 'manifest records offlineInstaller'
    Assert-Equal $p1.manifest.build_configuration.webview2_mode 'offlineInstaller' 'manifest build_configuration records the mode'
    Assert-Equal @($p1.manifest.build_configuration.tauri_config_overlays).Count 1 'manifest records the overlay'
    Assert-Equal $p1.manifest.packaging_workflow_version '1.3.0' 'offline manifest records the bumped packaging workflow version'
    Assert-Equal $p1.plan.installation.product_name $baseCfg.productName 'offline release keeps the release product identity'
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $p1.plan.artifact_dir $p1.plan.artifact_name))) 'offline validate-only created no artifact'

    # A normal release plan must remain free of offline fields.
    $normalPlanPath = Join-Path $planDir 'release-normal.json'
    $r2 = Invoke-BuildScript @('-Mode', 'installed', '-Version', '0.9.97', '-ValidateOnly', '-PlanPath', $normalPlanPath)
    Assert-Equal $r2.ExitCode 0 'normal release validate-only succeeds'
    $p2 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $normalPlanPath | ConvertFrom-Json)
    Assert-Equal @($p2.plan.tauri_config_overlays).Count 0 'normal plan has no overlay'
    Assert-True ($null -eq $p2.plan.webview2) 'normal plan records no offline WebView2 route'
    Assert-True ($null -eq (Get-JsonProperty $p2.manifest 'webview2')) 'normal manifest keeps its previous shape'

    # Qualification offline planning is possible for local install testing but
    # keeps the isolated DEV identity and the committed application version.
    $qid = 'offline-tests-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $qualPlanPath = Join-Path $planDir 'qual-offline.json'
    $r3 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', $qid, '-OfflineWebView2', '-ValidateOnly', '-PlanPath', $qualPlanPath)
    Assert-Equal $r3.ExitCode 0 'offline qualification validate-only succeeds'
    $p3 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $qualPlanPath | ConvertFrom-Json)
    Assert-Equal $p3.plan.installation.application_identifier 'is.bimreview.teikningar.dev' 'offline qualification keeps the DEV identifier'
    Assert-Equal $p3.plan.installation.main_binary_name 'TeikningayfirferdDEV.exe' 'offline qualification keeps the DEV executable identity'
    Assert-Equal $p3.manifest.webview2.mode 'offlineInstaller' 'offline qualification manifest records the mode'
    Assert-True (-not (Test-Path -LiteralPath $p3.plan.artifact_dir)) 'offline qualification validate-only created no output directory'

    # Offline WebView2 is meaningless for a ZIP that installs nothing.
    $r4 = Invoke-BuildScript @('-Mode', 'portable', '-OfflineWebView2', '-ValidateOnly')
    Assert-True ($r4.ExitCode -ne 0) 'portable + offline WebView2 is refused'
    Assert-True ($r4.Output -match 'only valid with -Mode installed') 'the refusal explains the installed-mode requirement'

    # -- D. The accepted 0.7.6 artifact is untouched --------------------------
    Write-Host 'Scenario D: accepted 0.7.6 artifact is unchanged'
    if ($null -ne $releaseHashBefore) {
        $releaseHashAfter = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $script:RepoRoot 'dist\phase6c\release\Teikningayfirferd-Setup-0.7.6-x64.exe')).Hash
        Assert-Equal $releaseHashAfter $releaseHashBefore '0.7.6 installer hash is unchanged'
        Assert-Equal $releaseHashAfter '8315C0653002CAB2AA6798DF91564B97EF36C44D418ECB10B043BC1B9AE04423' '0.7.6 installer matches the accepted SHA-256'
    } else {
        Write-Host '  skip: 0.7.6 artifact is not present locally'
    }
}
finally {
    if (Test-Path -LiteralPath $base) { Remove-Item -LiteralPath $base -Recurse -Force -ErrorAction SilentlyContinue }
}

if ($script:failures -gt 0) {
    Write-Host "`n$($script:failures) assertion(s) FAILED" -ForegroundColor Red
    exit 1
}
Write-Host "`nAll offline-installer packaging assertions passed." -ForegroundColor Green
exit 0

