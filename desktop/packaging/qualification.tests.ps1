# Offline, non-destructive tests for the development qualification build channel.
#
# These tests never build and never install. Most scenarios exercise the channel
# helpers directly; the end-to-end scenarios run the real build_release.ps1 with
# -ValidateOnly, which stops before any version stamp or build. The only write
# outside the system temp dir is a single throwaway directory created under the
# ignored <repo>\dist\qualification for the duplicate-identity scenario, removed
# in `finally`.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File qualification.tests.ps1
# Exit code 0 = all scenarios pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'qualification.ps1')

$script:RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$script:ScriptPath = Join-Path $script:RepoRoot 'build_release.ps1'
# Read the committed version from its source of truth so a legitimate version
# bump does not turn this gate red.
$script:CommittedVersion = (Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:RepoRoot 'desktop\src-tauri\tauri.conf.json') | ConvertFrom-Json).version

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

# Run the real build script in a child process, inheriting an optional
# environment overlay. Returns ExitCode + Output. Never lets a non-zero exit
# throw the test runner.
function Invoke-BuildScript {
    param([string[]]$ScriptArgs, [hashtable]$Env)
    $saved = @{}
    if ($Env) {
        foreach ($k in $Env.Keys) {
            $saved[$k] = [Environment]::GetEnvironmentVariable($k)
            [Environment]::SetEnvironmentVariable($k, $Env[$k])
        }
    }
    $previousEap = $ErrorActionPreference
    # Under 'Stop' a child's redirected stderr would be promoted to a terminating
    # error; neutralize it so a non-zero exit is observed as ExitCode, not a throw.
    $ErrorActionPreference = 'Continue'
    try {
        $output = & powershell -NoProfile -ExecutionPolicy Bypass -File $script:ScriptPath @ScriptArgs 2>&1
        return [pscustomobject]@{ ExitCode = $LASTEXITCODE; Output = ($output | Out-String) }
    } finally {
        $ErrorActionPreference = $previousEap
        if ($Env) {
            foreach ($k in $Env.Keys) { [Environment]::SetEnvironmentVariable($k, $saved[$k]) }
        }
    }
}

$base = Join-Path $env:TEMP ("kilo\qualification-tests-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $base | Out-Null
$duplicateDir = $null
$duplicatePilotDirForCleanup = $null
try {
    # -- A. Qualification id validation -------------------------------------
    Write-Host 'Scenario A: qualification id validation'
    Assert-Equal (Assert-QualificationId 'qual-2026-10-15-1c932f8') 'qual-2026-10-15-1c932f8' 'a valid id is returned unchanged'
    Assert-Equal (Assert-QualificationId 'a') 'a' 'a single alphanumeric id is valid'
    Assert-Equal (Assert-QualificationId 'Dev_1.2.3') 'Dev_1.2.3' 'dots and underscores are allowed inside'
    Assert-Throws { Assert-QualificationId '' } 'empty id refused'
    Assert-Throws { Assert-QualificationId '   ' } 'whitespace id refused'
    Assert-Throws { Assert-QualificationId '..' } "'..' refused"
    Assert-Throws { Assert-QualificationId '.' } "'.' refused"
    Assert-Throws { Assert-QualificationId 'a..b' } "embedded '..' refused" 'traversal'
    Assert-Throws { Assert-QualificationId 'a/b' } 'forward slash refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId 'a\b' } 'backslash refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId '..\evil' } 'traversal sequence refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId 'C:\evil' } 'absolute path refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId './evil' } 'leading-dot relative refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId 'evil ' } 'trailing space refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId '.hidden' } 'leading dot refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId 'a:b' } 'colon refused' 'unsafe characters'
    Assert-Throws { Assert-QualificationId 'CON' } 'reserved device name CON refused' 'reserved'
    Assert-Throws { Assert-QualificationId 'con.txt' } 'reserved device name with extension refused' 'reserved'
    Assert-Throws { Assert-QualificationId 'NUL' } 'reserved device name NUL refused' 'reserved'
    Assert-Throws { Assert-QualificationId ('a' * 65) } 'over-long id refused' 'longer than 64'
    Assert-Throws { Assert-QualificationId ('x' + [char]0x00E9) } 'non-ASCII id refused' 'unsafe characters'

    # -- B. Default qualification id ----------------------------------------
    Write-Host 'Scenario B: derived qualification id'
    $derived = New-QualificationId -Commit '1c932f860e4f48c63f420d211fe8f07de3b9f786'
    Assert-True ($derived -like 'qual-*-1c932f8') "derived id carries the short commit ('$derived')"
    Assert-Equal (Assert-QualificationId $derived) $derived 'the derived id is itself valid'
    $derived2 = New-QualificationId -Commit 'not-a-commit'
    Assert-True ($derived2 -like 'qual-*-unknown') 'a non-commit input yields the unknown marker'

    # -- C. Output layout ----------------------------------------------------
    Write-Host 'Scenario C: release vs qualification output layout'
    $relInstalled = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel release -AppVersion '0.9.99' -Mode installed
    Assert-Equal $relInstalled.IsQualification $false 'release is not a qualification'
    Assert-Equal $relInstalled.ArtifactDir (Join-Path $script:RepoRoot 'dist\phase6c\release') 'release installer dir is the release namespace'
    Assert-Equal $relInstalled.ArtifactName 'Teikningayfirferd-Setup-0.9.99-x64.exe' 'release installer name is unchanged'
    Assert-Equal $relInstalled.ManifestName 'build-manifest-0.9.99.json' 'release manifest name is unchanged'
    Assert-Equal $relInstalled.ChecksumName '' 'release has no checksum sidecar'

    $relPortable = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel release -AppVersion '0.9.99' -Mode portable
    Assert-Equal $relPortable.ArtifactDir (Join-Path $script:RepoRoot 'dist\phase6c\portable') 'release portable dir is the portable namespace'
    Assert-Equal $relPortable.ManifestDir (Join-Path $script:RepoRoot 'dist\phase6c\release') 'release portable manifest stays in the release namespace'

    $qid = 'qual-tests-layout'
    $qual = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel qualification -QualificationId $qid -AppVersion '0.5.3' -Mode installed
    $expectedQualDir = Join-Path $script:RepoRoot ("dist\qualification\" + $qid)
    Assert-True $qual.IsQualification 'qualification is flagged'
    Assert-Equal $qual.ArtifactDir $expectedQualDir 'qualification output is dist\qualification\<id>'
    Assert-Equal $qual.ManifestDir $expectedQualDir 'qualification manifest is in the same per-id dir'
    Assert-Equal $qual.ArtifactName "Teikningayfirferd-Setup-0.5.3-qual-$qid-x64.exe" 'qualification installer name is visibly qualified'
    Assert-Equal $qual.ManifestName "build-manifest-qual-$qid.json" 'qualification manifest name is qualified'
    Assert-Equal $qual.ChecksumName 'SHA256SUMS.txt' 'qualification has a checksum sidecar'
    Assert-Equal $qual.BuildId "qual-$qid" 'build identity is independent of the version'
    Assert-True (-not $qual.ArtifactDir.StartsWith((Join-Path $script:RepoRoot 'dist\phase6c'), [StringComparison]::OrdinalIgnoreCase)) 'qualification never resolves inside the release namespace'

    $qualPortable = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel qualification -QualificationId $qid -AppVersion '0.5.3' -Mode portable
    Assert-Equal $qualPortable.ArtifactName "Teikningayfirferd-portable-0.5.3-qual-$qid.zip" 'qualification portable name is qualified'

    Assert-Throws { Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel qualification -QualificationId 'a/b' -AppVersion '0.5.3' -Mode installed } 'a malformed id is refused by the layout resolver'
    Assert-Throws { Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel release -AppVersion 'a/b' -Mode installed } 'an unsafe version token is refused'
    Assert-Throws { Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel release -AppVersion '' -Mode installed } 'an empty version is refused'

    # -- D. Duplicate identity refusal --------------------------------------
    Write-Host 'Scenario D: duplicate qualification identity fails closed'
    $dupDir = Join-Path $base 'dup'
    New-Item -ItemType Directory -Force -Path $dupDir | Out-Null
    $sentinel = Join-Path $dupDir 'existing-artifact.exe'
    [IO.File]::WriteAllText($sentinel, 'do-not-overwrite', (New-Object Text.UTF8Encoding($false)))
    Assert-Throws { Assert-QualificationDirAvailable -Dir $dupDir } 'an in-use qualification dir is refused'
    Assert-True (Test-Path -LiteralPath $sentinel) 'the existing artifact is left untouched'
    $emptyDir = Join-Path $base 'empty'
    New-Item -ItemType Directory -Force -Path $emptyDir | Out-Null
    Assert-Equal (Assert-QualificationDirAvailable -Dir $emptyDir) $emptyDir 'an existing but empty dir is allowed'
    Assert-Equal (Assert-QualificationDirAvailable -Dir (Join-Path $base 'absent')) (Join-Path $base 'absent') 'a non-existent dir is allowed'

    # -- D2. A junction at the per-id directory cannot target the release ns ----
    Write-Host 'Scenario D2: a per-id junction cannot redirect qualification output'
    $fakeRepo = Join-Path $base 'repo'
    $fakeRelease = Join-Path $fakeRepo 'dist\phase6c\release'
    $fakeQual = Join-Path $fakeRepo 'dist\qualification'
    New-Item -ItemType Directory -Force -Path $fakeRelease, $fakeQual | Out-Null
    $evilLink = Join-Path $fakeQual 'evilid'
    $junctionOk = $false
    try { New-Item -ItemType Junction -Path $evilLink -Target $fakeRelease | Out-Null; $junctionOk = $true } catch { $junctionOk = $false }
    if ($junctionOk) {
        try {
            Assert-Throws {
                Resolve-BuildChannel -RepoRoot $fakeRepo -Channel qualification -QualificationId 'evilid' -AppVersion '0.5.3' -Mode installed
            } 'a per-id junction into the release namespace is refused' 'reparse point'
        } finally { [IO.Directory]::Delete($evilLink, $false) }
    } else {
        Write-Host '  skip: junction creation not permitted here'
    }

    # -- E. Manifest fields --------------------------------------------------
    Write-Host 'Scenario E: manifest distinguishes version from build identity'
    $toolchainStub = [pscustomobject]@{ python = '3.12.10'; rust_target = 'x86_64-pc-windows-gnu' }
    $mf = New-BuildManifest -Plan $qual -ProductName 'Teikningayfirferð' -AppVersion '0.5.3' `
        -Triple 'x86_64-pc-windows-gnu' -SourceRoot $script:RepoRoot -SourceCommit 'abc1234' `
        -SourceDirty $false -SourceOverride $false -SourceCanonical $true -SourceRealRoot $script:RepoRoot `
        -Toolchain $toolchainStub -BuiltAtUtc '2026-10-15T00:00:00Z'
    Assert-Equal $mf.channel 'qualification' 'manifest records the channel'
    Assert-Equal $mf.application_version '0.5.3' 'manifest records the application version'
    Assert-Equal $mf.version '0.5.3' 'the legacy version field is retained'
    Assert-Equal $mf.build_id "qual-$qid" 'manifest records the build identity'
    Assert-Equal $mf.qualification_id $qid 'manifest records the qualification id'
    Assert-Equal $mf.target_arch 'x64' 'manifest records the target architecture'
    Assert-Equal $mf.packaging_workflow_version $script:PackagingWorkflowVersion 'manifest records the workflow version'
    Assert-Equal $mf.source_commit 'abc1234' 'manifest records the source commit'
    Assert-Equal $mf.source_canonical $true 'manifest records the canonical-source state'
    Assert-Equal $mf.build_configuration.channel 'qualification' 'manifest records the build configuration'
    Assert-Equal $mf.build_configuration.bundler 'nsis' 'manifest records the bundler'
    Assert-Equal $mf.engine_exe 'engine/bim_bridge.exe' 'manifest keeps the installed engine path'
    Assert-True ($null -ne $mf.toolchain) 'manifest records the toolchain object'
    Assert-Equal $mf.installer "Teikningayfirferd-Setup-0.5.3-qual-$qid-x64.exe" 'manifest records the qualified installer name'

    $mfRelease = New-BuildManifest -Plan $relInstalled -ProductName 'Teikningayfirferð' -AppVersion '0.9.99' `
        -Triple 'x86_64-pc-windows-gnu' -SourceRoot $script:RepoRoot -SourceCommit 'abc1234' `
        -SourceDirty $false -SourceOverride $false -Toolchain $toolchainStub -BuiltAtUtc '2026-10-15T00:00:00Z'
    Assert-Equal $mfRelease.channel 'release' 'release manifest records the release channel'
    Assert-Equal $mfRelease.qualification_id $null 'release manifest has a null qualification id'
    Assert-Equal $mfRelease.build_id '0.9.99' 'release build identity is the version'

    # -- G. Installation identity isolation (real configuration) ------------
    Write-Host 'Scenario G: DEV qualification installation identity is isolated'
    $iso = Assert-InstallationIsolation -RepoRoot $script:RepoRoot
    Assert-True (-not [string]::IsNullOrWhiteSpace([string]$iso.DevProductName)) "DEV product name is present ('$($iso.DevProductName)')"
    Assert-True ($iso.DevProductName -ne $iso.ReleaseProductName) 'DEV product name differs from the release product name'
    Assert-True ($iso.DevIdentifier -ne $iso.ReleaseIdentifier) "DEV identifier differs from the release identifier ('$($iso.DevIdentifier)')"
    Assert-True ($iso.DevFeatures -contains 'dev-qualification') 'qualification enables the dev-qualification feature'
    Assert-True ($iso.DevFeatures -contains 'installed') 'qualification enables the installed feature'
    Assert-Equal $iso.DevAllowDowngrades $false 'qualification sets allowDowngrades=false'
    Assert-True ($iso.DevStartMenu -ne $iso.ReleaseStartMenu) 'DEV start menu folder differs from the release start menu folder'
    Assert-True (-not [string]::IsNullOrWhiteSpace([string]$iso.DevStartMenu)) 'DEV start menu folder is explicitly set'
    # The Rust-side identity constants must match the packaging configuration, so
    # the runtime fail-closed guard and the packaged identity cannot drift.
    $pathsRs = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:RepoRoot 'desktop\src-tauri\src\paths.rs')
    Assert-True ($pathsRs -match [regex]::Escape('pub const RELEASE_IDENTIFIER: &str = "' + $iso.ReleaseIdentifier + '";')) 'paths.rs release identifier matches the config'
    Assert-True ($pathsRs -match [regex]::Escape('pub const DEV_QUALIFICATION_IDENTIFIER: &str = "' + $iso.DevIdentifier + '";')) 'paths.rs DEV identifier matches the config'
    Assert-True ($pathsRs -match [regex]::Escape('const INSTALLED_DEV_FOLDER_NAME: &str = "Teikningayfirferd-DEV";')) 'paths.rs DEV data root is the isolated folder'
    Assert-True ($pathsRs -match [regex]::Escape('const INSTALLED_FOLDER_NAME: &str = "Teikningayfirferd";')) 'paths.rs release data root is unchanged'

    # The channel selects the merged config (release identity vs DEV identity).
    $relPlanG = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel release -AppVersion '0.9.99' -Mode installed
    Assert-Equal $relPlanG.TauriConfig 'src-tauri/tauri.installer.conf.json' 'release installed build uses the release installer config'
    $qualPlanG = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel qualification -QualificationId 'qual-tests-iso' -AppVersion '0.5.3' -Mode installed
    Assert-Equal $qualPlanG.TauriConfig 'src-tauri/tauri.qualification.conf.json' 'qualification installed build uses the DEV installer config'

    # -- P. PILOT technical-drafter installation identity -------------------
    Write-Host 'Scenario P: PILOT installation identity and output layout are isolated'
    $pilotIso = Assert-PilotInstallationIsolation -RepoRoot $script:RepoRoot
    Assert-True (-not [string]::IsNullOrWhiteSpace([string]$pilotIso.PilotProductName)) "PILOT product name is present ('$($pilotIso.PilotProductName)')"
    Assert-True ($pilotIso.PilotProductName -ne $pilotIso.ReleaseProductName) 'PILOT product name differs from the release product name'
    Assert-True ($pilotIso.PilotProductName -ne $pilotIso.DevProductName) 'PILOT product name differs from the DEV product name'
    Assert-True ($pilotIso.PilotIdentifier -ne $pilotIso.ReleaseIdentifier) "PILOT identifier differs from the release identifier ('$($pilotIso.PilotIdentifier)')"
    Assert-True ($pilotIso.PilotIdentifier -ne $pilotIso.DevIdentifier) 'PILOT identifier differs from the DEV identifier'
    Assert-True ($pilotIso.PilotFeatures -contains 'pilot-qualification') 'PILOT enables the pilot-qualification feature'
    Assert-True ($pilotIso.PilotFeatures -contains 'installed') 'PILOT enables the installed feature'
    Assert-True ($pilotIso.PilotFeatures -notcontains 'dev-qualification') 'PILOT does not enable the DEV feature'
    Assert-Equal $pilotIso.PilotAllowDowngrades $false 'PILOT sets allowDowngrades=false'
    Assert-Equal $pilotIso.PilotNsisInstallMode 'currentUser' 'PILOT installs per-user'
    Assert-True ($pilotIso.PilotStartMenu -ne $pilotIso.ReleaseStartMenu) 'PILOT start menu differs from the release start menu'
    Assert-True ($pilotIso.PilotStartMenu -ne $pilotIso.DevStartMenu) 'PILOT start menu differs from the DEV start menu'
    $pathsRsPilot = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:RepoRoot 'desktop\src-tauri\src\paths.rs')
    Assert-True ($pathsRsPilot -match [regex]::Escape('pub const PILOT_IDENTIFIER: &str = "' + $pilotIso.PilotIdentifier + '";')) 'paths.rs PILOT identifier matches the pilot config'
    Assert-True ($pathsRsPilot -match [regex]::Escape('const INSTALLED_PILOT_FOLDER_NAME: &str = "Teikningayfirferd-PILOT";')) 'paths.rs PILOT data root is the isolated folder'
    $pilotBinaryP = Get-EffectiveMainBinaryName -RepoRoot $script:RepoRoot -Channel pilot -Mode installed
    Assert-Equal $pilotBinaryP $pilotIso.PilotMainBinaryName 'the PILOT executable name resolves from the pilot installer config'
    Assert-True (-not [string]::Equals($pilotBinaryP, $iso.ReleaseMainBinaryName, [StringComparison]::OrdinalIgnoreCase)) 'the PILOT executable name differs from the release executable name'
    Assert-True (-not [string]::Equals($pilotBinaryP, $iso.DevMainBinaryName, [StringComparison]::OrdinalIgnoreCase)) 'the PILOT executable name differs from the DEV executable name'

    $pilotTestId = 'pilot-tests-layout'
    $pilotPlan = Resolve-BuildChannel -RepoRoot $script:RepoRoot -Channel pilot -QualificationId $pilotTestId -AppVersion '0.5.3' -Mode installed
    $expectedPilotDir = Join-Path $script:RepoRoot ("dist\pilot\" + $pilotTestId)
    Assert-True $pilotPlan.IsPilot 'pilot is flagged'
    Assert-Equal $pilotPlan.IsQualification $false 'pilot is not flagged as qualification'
    Assert-Equal $pilotPlan.ArtifactDir $expectedPilotDir 'pilot output is dist\pilot\<id>'
    Assert-Equal $pilotPlan.ManifestDir $expectedPilotDir 'pilot manifest is in the same per-id dir'
    Assert-Equal $pilotPlan.ArtifactName "Teikningayfirferd-Pilot-Setup-0.5.3-pilot-$pilotTestId-x64.exe" 'pilot installer name is visibly qualified'
    Assert-Equal $pilotPlan.ManifestName "build-manifest-pilot-$pilotTestId.json" 'pilot manifest name is qualified'
    Assert-Equal $pilotPlan.ChecksumName 'SHA256SUMS.txt' 'pilot has a checksum sidecar'
    Assert-Equal $pilotPlan.BuildId "pilot-$pilotTestId" 'pilot build identity is independent of the version'
    Assert-Equal $pilotPlan.QualificationId $null 'pilot has no qualification id'
    Assert-True (-not $pilotPlan.ArtifactDir.StartsWith((Join-Path $script:RepoRoot 'dist\phase6c'), [StringComparison]::OrdinalIgnoreCase)) 'pilot never resolves inside the release namespace'

    $pilotManifest = New-BuildManifest -Plan $pilotPlan -ProductName $pilotIso.PilotProductName -AppVersion '0.5.3' `
        -Triple 'x86_64-pc-windows-gnu' -SourceRoot $script:RepoRoot -SourceCommit 'abc1234' `
        -SourceDirty $false -SourceOverride $false -SourceCanonical $true -SourceRealRoot $script:RepoRoot `
        -Toolchain $toolchainStub -BuiltAtUtc '2026-11-08T00:00:00Z' `
        -InstallationIdentifier $pilotIso.PilotIdentifier -MainBinaryName ($pilotIso.PilotMainBinaryName + '.exe')
    Assert-Equal $pilotManifest.channel 'pilot' 'pilot manifest records the pilot channel'
    Assert-Equal $pilotManifest.pilot_id $pilotTestId 'pilot manifest records the pilot id'
    Assert-Equal $pilotManifest.qualification_id $null 'pilot manifest has no qualification id'
    Assert-Equal $pilotManifest.installation.application_identifier $pilotIso.PilotIdentifier 'pilot manifest records the PILOT identifier'

    # -- H. Installation-identity negative controls -------------------------
    Write-Host 'Scenario H: installation-identity negative controls fail closed'
    $fakeRepoRoot = Join-Path $base 'identity-repo'
    $fakeTauri = Join-Path $fakeRepoRoot 'desktop\src-tauri'
    New-Item -ItemType Directory -Force -Path $fakeTauri | Out-Null
    function Set-FakeConfig([string]$Name, [string]$Json) {
        [IO.File]::WriteAllText((Join-Path $fakeTauri $Name), $Json, (New-Object Text.UTF8Encoding($false)))
    }
    function Set-BaselineFakeConfigs {
        Set-FakeConfig 'tauri.conf.json' '{"productName":"P","mainBinaryName":"P","identifier":"id.release"}'
        Set-FakeConfig 'tauri.installer.conf.json' '{"bundle":{"windows":{"nsis":{"startMenuFolder":"P"}}}}'
        Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","mainBinaryName":"PDEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
        Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"PPILOT","identifier":"id.release.pilot","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    }
    Set-BaselineFakeConfigs
    Assert-True ($null -ne (Assert-InstallationIsolation -RepoRoot $fakeRepoRoot)) 'a well-isolated synthetic qualification config passes'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a qualification identifier equal to the release identifier is refused' 'identifier'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a qualification product name equal to the release product name is refused' 'product name'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing dev-qualification feature is refused' 'dev-qualification'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":true,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'allowDowngrades=true is refused' 'allowDowngrades'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a start menu folder equal to the release folder is refused' 'start menu'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing DEV start menu folder is refused' 'start menu'

    # Strict-mode safety: a qualification config with no `bundle` section must
    # fail with a clean refusal, not a raw property error.
    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a qualification config with no bundle section is refused cleanly' 'allowDowngrades'

    # Strict-mode safety: a present-but-empty `bundle` object (zero properties)
    # must also fail cleanly rather than with a PropertyNotFoundException.
    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a qualification config with an empty bundle object is refused cleanly' 'allowDowngrades'

    # PILOT negative controls: a collision with either existing identity fails
    # closed, and the pilot config must carry its own complete identity.
    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"PPILOT","identifier":"id.release","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a PILOT identifier equal to the release identifier is refused' 'identifier'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"PPILOT","identifier":"id.release.dev","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a PILOT identifier equal to the DEV identifier is refused' 'identifier'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P","mainBinaryName":"PPILOT","identifier":"id.release.pilot","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a PILOT product name equal to the release product name is refused' 'product name'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"PPILOT","identifier":"id.release.pilot","build":{"features":["installed"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing pilot-qualification feature is refused' 'pilot-qualification'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"PPILOT","identifier":"id.release.pilot","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","mainBinaryName":"PPILOT","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a PILOT executable name equal to the DEV executable name is refused' 'DEV executable'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","mainBinaryName":"P","identifier":"id.release.pilot","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a PILOT executable name equal to the release executable name is refused' 'release executable'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.pilot.conf.json' '{"productName":"P PILOT","identifier":"id.release.pilot","build":{"features":["installed","pilot-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P PILOT","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing PILOT mainBinaryName is refused' 'mainBinaryName'

    Set-BaselineFakeConfigs
    Remove-Item -LiteralPath (Join-Path $fakeTauri 'tauri.pilot.conf.json') -Force
    Assert-Throws { Assert-PilotInstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing PILOT config fails closed' 'product name'

    # -- I. Executable / running-process identity isolation -----------------
    Write-Host 'Scenario I: DEV executable/process identity is isolated (NSIS running-process check)'
    $relBinary = Get-EffectiveMainBinaryName -RepoRoot $script:RepoRoot -Channel release -Mode installed
    $devBinary = Get-EffectiveMainBinaryName -RepoRoot $script:RepoRoot -Channel qualification -Mode installed
    Assert-Equal $relBinary $iso.ReleaseMainBinaryName 'the release executable name resolves from the base config'
    Assert-Equal $relBinary 'Teikningayfirferd' 'the release executable identity is unchanged (Teikningayfirferd)'
    Assert-True (-not [string]::IsNullOrWhiteSpace([string]$iso.DevMainBinaryName)) "the DEV config sets its own mainBinaryName ('$($iso.DevMainBinaryName)')"
    Assert-Equal $devBinary $iso.DevMainBinaryName 'the DEV executable name resolves from the DEV installer config'
    Assert-True (-not [string]::Equals($relBinary, $devBinary, [StringComparison]::OrdinalIgnoreCase)) 'the DEV executable name differs from the release executable name (case-insensitively)'
    $relProcess = "$relBinary.exe"
    $devProcess = "$devBinary.exe"
    Assert-True (-not [string]::Equals($relProcess, $devProcess, [StringComparison]::OrdinalIgnoreCase)) 'the DEV process-match key differs from the release process-match key'
    function Test-NsisProcessMatch([string]$RunningExe, [string]$Key) {
        return [string]::Equals($RunningExe, $Key, [StringComparison]::OrdinalIgnoreCase)
    }
    Assert-True (-not (Test-NsisProcessMatch $relProcess $devProcess)) 'a running release process is not mistaken for the DEV process'
    Assert-True (-not (Test-NsisProcessMatch $devProcess $relProcess)) 'a running DEV process is not mistaken for the release process'
    Assert-True (Test-NsisProcessMatch $devProcess $devProcess) 'a running DEV process is still detectable by the DEV installer key'
    Assert-True (Test-NsisProcessMatch $relProcess $relProcess) 'a running release process is still detectable by the release installer key'
    Assert-Equal (Assert-MainBinaryNameToken $devBinary) $devBinary 'the DEV executable name is a safe file-name token'
    Assert-Throws { Assert-MainBinaryNameToken 'a/b' } 'a path separator in the executable name is refused' 'file-name'
    Assert-Throws { Assert-MainBinaryNameToken 'bad name' } 'whitespace in the executable name is refused' 'file-name'
    Assert-Throws { Assert-MainBinaryNameToken 'name.' } 'a trailing dot in the executable name is refused' 'file-name'
    Assert-Throws { Assert-MainBinaryNameToken 'name.exe' } 'an explicit .exe extension in the token is refused' 'file-name'
    Assert-Throws { Assert-MainBinaryNameToken 'CON' } 'a reserved Windows device name is refused' 'reserved'
    Assert-Throws { Assert-MainBinaryNameToken 'con.txt' } 'a reserved device name with an extension is refused' 'reserved'
    Assert-Throws { Assert-MainBinaryNameToken '' } 'an empty executable name is refused'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a missing DEV mainBinaryName is refused' 'mainBinaryName'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","mainBinaryName":"P","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a DEV mainBinaryName equal to the release executable name is refused' 'release executable'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","mainBinaryName":"p","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a case-insensitively colliding DEV mainBinaryName is refused' 'release executable'

    Set-BaselineFakeConfigs
    Set-FakeConfig 'tauri.qualification.conf.json' '{"productName":"P DEV","mainBinaryName":"p/dev","identifier":"id.release.dev","build":{"features":["installed","dev-qualification"]},"bundle":{"targets":["nsis"],"windows":{"allowDowngrades":false,"nsis":{"startMenuFolder":"P DEV","installMode":"currentUser"}}}}'
    Assert-Throws { Assert-InstallationIsolation -RepoRoot $fakeRepoRoot } 'a DEV mainBinaryName with a path separator is refused' 'file-name'

    # -- K. NSIS process-check contract (actual toolchain output, best effort) --
    Write-Host 'Scenario K: NSIS process check keys on MAINBINARYNAME.exe (toolchain output)'
    $nsisFixtureOk = $false
    try {
        $ws = Resolve-BuildWorkspace -UserProfile $env:USERPROFILE
        $nsisOut = Join-Path $ws.TargetDir 'x86_64-pc-windows-gnu\release\nsis\x64'
        $utilsNsh = Join-Path $nsisOut 'utils.nsh'
        $nsiPath = Join-Path $nsisOut 'installer.nsi'
        if ((Test-Path -LiteralPath $utilsNsh) -and (Test-Path -LiteralPath $nsiPath)) {
            $utils = Get-Content -Raw -Encoding UTF8 -LiteralPath $utilsNsh
            $nsiText = Get-Content -Raw -Encoding UTF8 -LiteralPath $nsiPath
            $nsisFixtureOk = $true
            Assert-True ($utils -match 'FindProcessCurrentUser\s+"\$\{executableName\}"') 'the toolchain detects a running app by executable name'
            Assert-True ($utils -match 'KillProcessCurrentUser\s+"\$\{executableName\}"') 'the toolchain can force-terminate by executable name'
            Assert-True ($nsiText -match 'CheckIfAppIsRunning\s+"\$\{MAINBINARYNAME\}\.exe"') 'the installer keys its running-process check on MAINBINARYNAME.exe'
        }
    } catch { $nsisFixtureOk = $false }
    if (-not $nsisFixtureOk) {
        Write-Host '  skip: no generated NSIS output present to confirm the toolchain contract'
    }

    # -- J. Runtime identity-guard order (static source check) --------------
    Write-Host 'Scenario J: the distribution/identifier guard runs before WebView/Builder init'
    $libRs = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:RepoRoot 'desktop\src-tauri\src\lib.rs')
    $runIdx = $libRs.IndexOf('pub fn run()')
    $guardIdx = if ($runIdx -ge 0) { $libRs.IndexOf('check_distribution_matches_identifier', $runIdx) } else { -1 }
    $builderIdx = if ($runIdx -ge 0) { $libRs.IndexOf('tauri::Builder::default()', $runIdx) } else { -1 }
    $webviewIdx = if ($runIdx -ge 0) { $libRs.IndexOf('ensure_webview2_or_exit', $runIdx) } else { -1 }
    $ctxIdx = if ($runIdx -ge 0) { $libRs.IndexOf('generate_context!()', $runIdx) } else { -1 }
    Assert-True ($runIdx -ge 0) 'lib.rs declares pub fn run()'
    Assert-True ($guardIdx -ge 0) 'run() invokes the distribution/identifier guard'
    Assert-True ($builderIdx -ge 0) 'run() creates the Tauri builder'
    Assert-True ($webviewIdx -ge 0) 'run() checks for the WebView2 runtime'
    Assert-True ($ctxIdx -ge 0 -and $ctxIdx -lt $guardIdx) 'the guard validates the generated compile-time context identifier'
    Assert-True ($guardIdx -lt $builderIdx) 'the guard runs before the Tauri builder (before WebView2/WebView init)'
    Assert-True ($guardIdx -lt $webviewIdx) 'the guard runs before the WebView2 presence check'

    # -- F. End-to-end validate-only runs (no build) -------------------------
    Write-Host 'Scenario F: build_release.ps1 -ValidateOnly (no build)'
    $planDir = Join-Path $base 'plans'
    New-Item -ItemType Directory -Force -Path $planDir | Out-Null

    # F1. Release channel is backward compatible.
    $planPath1 = Join-Path $planDir 'release.json'
    $r1 = Invoke-BuildScript @('-Mode', 'installed', '-Version', '0.9.99', '-ValidateOnly', '-PlanPath', $planPath1)
    Assert-Equal $r1.ExitCode 0 'release validate-only succeeds'
    $p1 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $planPath1 | ConvertFrom-Json)
    Assert-Equal $p1.plan.channel 'release' 'release plan channel is release'
    Assert-Equal $p1.plan.is_qualification $false 'release plan is not a qualification'
    Assert-Equal $p1.plan.artifact_dir (Join-Path $script:RepoRoot 'dist\phase6c\release') 'release plan writes to the release namespace'
    Assert-Equal $p1.plan.artifact_name 'Teikningayfirferd-Setup-0.9.99-x64.exe' 'release plan artifact name is unchanged'
    Assert-True (-not (Test-Path -LiteralPath (Join-Path $p1.plan.artifact_dir $p1.plan.artifact_name))) 'release validate-only created no artifact'
    Assert-Equal $p1.plan.tauri_config 'src-tauri/tauri.installer.conf.json' 'release plan uses the release installer config'
    Assert-Equal $p1.plan.installation.product_name $iso.ReleaseProductName 'release plan keeps the release product name'
    Assert-Equal $p1.plan.installation.application_identifier $iso.ReleaseIdentifier 'release plan keeps the release application identifier'
    Assert-Equal $p1.plan.installation.main_binary_name 'Teikningayfirferd.exe' 'release plan keeps the release executable identity'
    Assert-Equal $p1.plan.installation.isolated $false 'release plan is not flagged isolated'
    Assert-Equal $p1.manifest.installation.application_identifier $iso.ReleaseIdentifier 'release manifest records the release identifier'

    # F2. Qualification channel with a fresh id.
    $freshId = 'qual-tests-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $planPath2 = Join-Path $planDir 'qual.json'
    $r2 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', $freshId, '-ValidateOnly', '-PlanPath', $planPath2)
    Assert-Equal $r2.ExitCode 0 'qualification validate-only succeeds'
    $p2 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $planPath2 | ConvertFrom-Json)
    Assert-Equal $p2.plan.channel 'qualification' 'qualification plan channel is qualification'
    Assert-Equal $p2.plan.is_qualification $true 'qualification plan is flagged'
    Assert-Equal $p2.plan.qualification_id $freshId 'qualification plan records the id'
    Assert-Equal $p2.plan.artifact_dir (Join-Path $script:RepoRoot ("dist\qualification\" + $freshId)) 'qualification plan writes to dist\qualification\<id>'
    Assert-True (-not $p2.plan.artifact_dir.StartsWith((Join-Path $script:RepoRoot 'dist\phase6c'), [StringComparison]::OrdinalIgnoreCase)) 'qualification plan never targets the release namespace'
    Assert-Equal $p2.plan.tauri_config 'src-tauri/tauri.qualification.conf.json' 'qualification plan uses the DEV installer config'
    Assert-Equal $p2.plan.installation.isolated $true 'qualification plan records an isolated installation identity'
    Assert-Equal $p2.plan.installation.product_name $iso.DevProductName 'qualification plan records the DEV product name'
    Assert-Equal $p2.plan.installation.application_identifier $iso.DevIdentifier 'qualification plan records the DEV application identifier'
    Assert-Equal $p2.plan.installation.main_binary_name ($iso.DevMainBinaryName + '.exe') 'qualification plan records the DEV executable identity'
    Assert-True ($p2.plan.installation.product_name -ne $iso.ReleaseProductName) 'qualification plan product name differs from the release identity'
    Assert-True ($p2.plan.installation.application_identifier -ne $iso.ReleaseIdentifier) 'qualification plan identifier differs from the release identity'
    Assert-Equal $p2.manifest.installation.application_identifier $iso.DevIdentifier 'qualification manifest records the DEV identifier'
    Assert-Equal $p2.manifest.channel 'qualification' 'qualification plan manifest records the channel'
    Assert-Equal $p2.manifest.qualification_id $freshId 'qualification plan manifest records the id'
    Assert-Equal $p2.manifest.application_version $script:CommittedVersion 'qualification plan uses the committed version unchanged'
    Assert-True ($null -ne $p2.manifest.toolchain) 'qualification plan manifest records the toolchain'
    Assert-True (-not (Test-Path -LiteralPath $p2.plan.artifact_dir)) 'validate-only created no qualification output directory'

    # F2b. PILOT channel with a fresh id: isolated identity, layout and OCR
    # authority (validate-only never freezes or builds).
    $freshPilotId = 'pilot-tests-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $planPathP = Join-Path $planDir 'pilot.json'
    $rp = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'pilot', '-QualificationId', $freshPilotId, '-ValidateOnly', '-PlanPath', $planPathP)
    Assert-Equal $rp.ExitCode 0 'pilot validate-only succeeds'
    $pp = (Get-Content -Raw -Encoding UTF8 -LiteralPath $planPathP | ConvertFrom-Json)
    Assert-Equal $pp.plan.channel 'pilot' 'pilot plan channel is pilot'
    Assert-Equal $pp.plan.is_pilot $true 'pilot plan is flagged'
    Assert-Equal $pp.plan.is_qualification $false 'pilot plan is not a qualification'
    Assert-Equal $pp.plan.pilot_id $freshPilotId 'pilot plan records the id'
    Assert-Equal $pp.plan.qualification_id $null 'pilot plan has no qualification id'
    Assert-Equal $pp.plan.artifact_dir (Join-Path $script:RepoRoot ("dist\pilot\" + $freshPilotId)) 'pilot plan writes to dist\pilot\<id>'
    Assert-True (-not $pp.plan.artifact_dir.StartsWith((Join-Path $script:RepoRoot 'dist\phase6c'), [StringComparison]::OrdinalIgnoreCase)) 'pilot plan never targets the release namespace'
    Assert-Equal $pp.plan.tauri_config 'src-tauri/tauri.pilot.conf.json' 'pilot plan uses the pilot installer config'
    Assert-Equal $pp.plan.installation.isolated $true 'pilot plan records an isolated installation identity'
    Assert-Equal $pp.plan.installation.product_name $pilotIso.PilotProductName 'pilot plan records the PILOT product name'
    Assert-Equal $pp.plan.installation.application_identifier $pilotIso.PilotIdentifier 'pilot plan records the PILOT application identifier'
    Assert-Equal $pp.plan.installation.main_binary_name ($pilotIso.PilotMainBinaryName + '.exe') 'pilot plan records the PILOT executable identity'
    Assert-True ($pp.plan.installation.product_name -ne $iso.ReleaseProductName) 'pilot product name differs from the release identity'
    Assert-True ($pp.plan.installation.application_identifier -ne $iso.ReleaseIdentifier) 'pilot identifier differs from the release identity'
    Assert-True ($pp.plan.installation.application_identifier -ne $iso.DevIdentifier) 'pilot identifier differs from the DEV identity'
    Assert-Equal $pp.manifest.installation.application_identifier $pilotIso.PilotIdentifier 'pilot manifest records the PILOT identifier'
    Assert-Equal $pp.manifest.channel 'pilot' 'pilot plan manifest records the pilot channel'
    Assert-Equal $pp.manifest.pilot_id $freshPilotId 'pilot plan manifest records the id'
    Assert-Equal $pp.manifest.application_version $script:CommittedVersion 'pilot plan uses the committed version unchanged'
    Assert-True (-not (Test-Path -LiteralPath $pp.plan.artifact_dir)) 'validate-only created no pilot output directory'

    $freshPilotOcrId = 'pilot-tests-ocr-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $ocrVenv = Join-Path $script:RepoRoot '.venv-ocr\Scripts\python.exe'
    $ocrPlanPath = Join-Path $planDir 'pilot-ocr.json'
    if (Test-Path -LiteralPath $ocrVenv) {
        $rpOcr = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'pilot', '-QualificationId', $freshPilotOcrId, '-QualificationOcr', '-ValidateOnly', '-PlanPath', $ocrPlanPath) -Env @{ PATH = (Join-Path $script:RepoRoot '.venv-ocr\Scripts') + ';' + $env:PATH }
        Assert-Equal $rpOcr.ExitCode 0 'pilot validate-only accepts the qualification OCR authority'
    } else {
        Write-Host '  skip: no isolated OCR venv present to prove the pilot OCR authority'
    }
    $rpPortable = Invoke-BuildScript @('-Mode', 'portable', '-Channel', 'pilot', '-QualificationId', 'ok-id', '-ValidateOnly')
    Assert-True ($rpPortable.ExitCode -ne 0) 'pilot is refused in portable mode'
    Assert-True ($rpPortable.Output -match 'only valid with -Mode installed') 'the pilot portable refusal is explicit'
    $rpVersion = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'pilot', '-QualificationId', 'ok-id', '-Version', '0.9.99', '-ValidateOnly')
    Assert-True ($rpVersion.ExitCode -ne 0) 'Version is refused with the pilot channel'
    Assert-True ($rpVersion.Output -match 'not allowed with -Channel pilot') 'the pilot Version refusal is explicit'
    $rpReleaseOcr = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'pilot', '-QualificationId', 'ok-id', '-ReleaseOcr', '-ValidateOnly')
    Assert-True ($rpReleaseOcr.ExitCode -ne 0) 'release OCR authority is refused for pilot'
    Assert-True ($rpReleaseOcr.Output -match 'only valid with -Channel release') 'the pilot release OCR refusal is explicit'

    # F3. Duplicate qualification id fails closed and does not overwrite.
    $duplicateId = 'qual-tests-dup-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $duplicateDir = Join-Path $script:RepoRoot ("dist\qualification\" + $duplicateId)
    New-Item -ItemType Directory -Force -Path $duplicateDir | Out-Null
    $dupSentinel = Join-Path $duplicateDir 'existing.exe'
    [IO.File]::WriteAllText($dupSentinel, 'keep-me', (New-Object Text.UTF8Encoding($false)))
    $r3 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', $duplicateId, '-ValidateOnly', '-PlanPath', (Join-Path $planDir 'dup.json'))
    Assert-True ($r3.ExitCode -ne 0) 'a duplicate qualification id is refused'
    Assert-True ($r3.Output -match 'already exists') 'the refusal explains the duplicate identity'
    Assert-True (Test-Path -LiteralPath $dupSentinel) 'the existing qualification file is left untouched'

    # F3b. Duplicate pilot identity fails closed and does not overwrite.
    $duplicatePilotId = 'pilot-tests-dup-' + [guid]::NewGuid().ToString('N').Substring(0, 8)
    $duplicatePilotDir = Join-Path $script:RepoRoot ("dist\pilot\" + $duplicatePilotId)
    New-Item -ItemType Directory -Force -Path $duplicatePilotDir | Out-Null
    $dupPilotSentinel = Join-Path $duplicatePilotDir 'existing.exe'
    [IO.File]::WriteAllText($dupPilotSentinel, 'keep-me', (New-Object Text.UTF8Encoding($false)))
    $rpDup = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'pilot', '-QualificationId', $duplicatePilotId, '-ValidateOnly', '-PlanPath', (Join-Path $planDir 'pilot-dup.json'))
    Assert-True ($rpDup.ExitCode -ne 0) 'a duplicate pilot id is refused'
    Assert-True ($rpDup.Output -match 'already exists') 'the pilot duplicate refusal explains the identity'
    Assert-True (Test-Path -LiteralPath $dupPilotSentinel) 'the existing pilot file is left untouched'
    $duplicatePilotDirForCleanup = $duplicatePilotDir

    # F4. Malformed ids and forbidden combinations are refused before building.
    $r4 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', '..\evil', '-ValidateOnly')
    Assert-True ($r4.ExitCode -ne 0) 'a traversal qualification id is refused'
    Assert-True ($r4.Output -match 'unsafe characters') 'the traversal refusal is explicit'
    $r5 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', 'ok-id', '-Version', '0.9.99', '-ValidateOnly')
    Assert-True ($r5.ExitCode -ne 0) 'Version is refused with the qualification channel'
    Assert-True ($r5.Output -match 'not allowed with -Channel qualification') 'the Version refusal is explicit'
    $r6 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'release', '-QualificationId', 'ok-id', '-ValidateOnly')
    Assert-True ($r6.ExitCode -ne 0) 'QualificationId is refused with the release channel'
    Assert-True ($r6.Output -match 'only valid with -Channel qualification') 'the QualificationId refusal is explicit'

    # F4b. OCR packaging authorities are mutually exclusive and channel-bound.
    $r6b = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'release', '-Version', '0.9.99', '-QualificationOcr', '-ValidateOnly')
    Assert-True ($r6b.ExitCode -ne 0) 'qualification OCR authority is refused for release'
    Assert-True ($r6b.Output -match 'only valid with -Channel qualification') 'the qualification OCR release refusal is explicit'
    $r6c = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', 'ok-id', '-ReleaseOcr', '-ValidateOnly')
    Assert-True ($r6c.ExitCode -ne 0) 'release OCR authority is refused for qualification'
    Assert-True ($r6c.Output -match 'only valid with -Channel release') 'the release OCR qualification refusal is explicit'
    $r6d = Invoke-BuildScript @('-Mode', 'portable', '-Channel', 'release', '-Version', '0.9.99', '-ReleaseOcr', '-ValidateOnly')
    Assert-True ($r6d.ExitCode -ne 0) 'release OCR authority is refused for portable mode'
    Assert-True ($r6d.Output -match 'only valid with -Mode installed') 'the release OCR portable refusal is explicit'
    $r6e = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'release', '-Version', '0.9.99', '-QualificationOcr', '-ReleaseOcr', '-ValidateOnly')
    Assert-True ($r6e.ExitCode -ne 0) 'both OCR authorities are refused together'
    Assert-True ($r6e.Output -match 'mutually exclusive') 'the combined OCR authority refusal is explicit'

    # F5. Release duplicate refusal (no overwrite of a historical release).
    # Hermetic: only meaningful when a historical release artifact is present
    # (dist/ is git-ignored, so it may be absent on a clean checkout/CI).
    $releaseInstaller = Join-Path $script:RepoRoot 'dist\phase6c\release\Teikningayfirferd-Setup-0.6.12-x64.exe'
    if (Test-Path -LiteralPath $releaseInstaller) {
        $beforeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $releaseInstaller).Hash
        $r7 = Invoke-BuildScript @('-Mode', 'installed', '-Version', '0.6.12', '-ValidateOnly')
        Assert-True ($r7.ExitCode -ne 0) 'an already-published release version is refused'
        Assert-True ($r7.Output -match 'already exists') 'the duplicate release refusal is explicit'
        Assert-Equal (Get-FileHash -Algorithm SHA256 -LiteralPath $releaseInstaller).Hash $beforeHash 'the historical release artifact is unchanged'
    } else {
        Write-Host '  skip: no historical release artifact present to test duplicate refusal'
    }

    # F6. Canonical-source guard applies to both channels.
    $r8 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', 'guard-id', '-ValidateOnly') -Env @{ BIM_AUTHORITATIVE_SOURCE = $base }
    Assert-True ($r8.ExitCode -ne 0) 'a non-authoritative source root is refused for qualification'
    Assert-True ($r8.Output -match 'authoritative') 'the qualification source refusal is explicit'
    $r9 = Invoke-BuildScript @('-Mode', 'installed', '-Version', '0.9.99', '-ValidateOnly') -Env @{ BIM_AUTHORITATIVE_SOURCE = $base }
    Assert-True ($r9.ExitCode -ne 0) 'a non-authoritative source root is refused for release'
    Assert-True ($r9.Output -match 'authoritative') 'the release source refusal is explicit'
    # The deliberate override is accepted but recorded as an override.
    $planPathOver = Join-Path $planDir 'override.json'
    $r10 = Invoke-BuildScript @('-Mode', 'installed', '-Channel', 'qualification', '-QualificationId', 'override-id', '-ValidateOnly', '-PlanPath', $planPathOver, '-AllowNonCanonicalSource')
    Assert-Equal $r10.ExitCode 0 'the deliberate override is accepted'
    $p10 = (Get-Content -Raw -Encoding UTF8 -LiteralPath $planPathOver | ConvertFrom-Json)
    Assert-Equal $p10.manifest.source_override $true 'the override is recorded in the manifest'
}
finally {
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $base
    if ($duplicateDir -and (Test-Path -LiteralPath $duplicateDir)) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $duplicateDir
        $qualParent = Split-Path -Parent $duplicateDir
        if ((Test-Path -LiteralPath $qualParent) -and
            (@(Get-ChildItem -LiteralPath $qualParent -Force -ErrorAction SilentlyContinue).Count -eq 0)) {
            Remove-Item -Force -ErrorAction SilentlyContinue $qualParent
        }
    }
    if ($duplicatePilotDirForCleanup -and (Test-Path -LiteralPath $duplicatePilotDirForCleanup)) {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $duplicatePilotDirForCleanup
        $pilotParent = Split-Path -Parent $duplicatePilotDirForCleanup
        if ((Test-Path -LiteralPath $pilotParent) -and
            (@(Get-ChildItem -LiteralPath $pilotParent -Force -ErrorAction SilentlyContinue).Count -eq 0)) {
            Remove-Item -Force -ErrorAction SilentlyContinue $pilotParent
        }
    }
}

if ($script:failures -gt 0) {
    Write-Host "`n$($script:failures) assertion(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host "`nAll qualification-channel scenarios passed." -ForegroundColor Green
exit 0
