# WP7-R R4: static, offline, non-destructive gate for the installer engine
# upgrade hook. This does not build or install. It proves that both installed
# channel configurations apply a hook that removes the application-owned engine
# directory, and that the hook cannot remove a directory outside the install
# root or user data.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File installer_hooks.tests.ps1
# Exit code 0 = all checks pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$script:RepoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).Path
$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}

$hookRel = 'desktop\src-tauri\nsis\engine_upgrade_hooks.nsh'
$hookPath = Join-Path $script:RepoRoot $hookRel
Assert-True (Test-Path -LiteralPath $hookPath) 'engine upgrade hook file exists'

$hook = if (Test-Path -LiteralPath $hookPath) { Get-Content -LiteralPath $hookPath -Raw -Encoding UTF8 } else { '' }
Assert-True ($hook -match '!macro\s+NSIS_HOOK_PREINSTALL') 'hook defines NSIS_HOOK_PREINSTALL'
Assert-True ($hook -match [regex]::Escape('RMDir /r "$INSTDIR\engine"')) 'hook removes exactly the application-owned engine directory'
Assert-True ($hook -notmatch [regex]::Escape('RMDir /r "$INSTDIR"')) 'hook never removes the whole install directory'
# Inspect executable NSIS lines only: comments may explain where user data lives.
$hookCode = (($hook -split "`r?`n") | Where-Object { $_.Trim() -and -not $_.Trim().StartsWith(';') }) -join "`n"
Assert-True ($hookCode -notmatch '(?i)LOCALAPPDATA|APPDATA|Teikningayfirferd-DEV|\.sqlite') 'hook executes no operation on user data locations'
$deleteCommands = ([regex]::Matches($hookCode, '(?im)^\s*(RMDir|Delete|RmDir)\b[^\r\n]*')).Count
Assert-True ($deleteCommands -eq 1) 'hook performs exactly one scoped delete operation'

$configs = @(
    @{ Name = 'release'; Path = 'desktop\src-tauri\tauri.installer.conf.json' },
    @{ Name = 'qualification'; Path = 'desktop\src-tauri\tauri.qualification.conf.json' }
)
foreach ($config in $configs) {
    $path = Join-Path $script:RepoRoot $config.Path
    Assert-True (Test-Path -LiteralPath $path) "$($config.Name) config exists"
    $json = Get-Content -Raw -Encoding UTF8 -LiteralPath $path | ConvertFrom-Json
    $windows = $json.bundle.windows
    Assert-True ($windows.nsis.installerHooks -eq 'nsis/engine_upgrade_hooks.nsh') "$($config.Name) config references the engine upgrade hook"
    Assert-True ($windows.allowDowngrades -eq $false) "$($config.Name) config refuses a version downgrade"
    Assert-True ($windows.'webviewInstallMode'.type -eq 'skip') "$($config.Name) keeps the offline WebView2 policy"
    Assert-True ($json.bundle.resources.PSObject.Properties.Name -contains 'engine/') "$($config.Name) still packages the engine resource tree"
    Assert-True ($json.bundle.resources.'engine/' -eq 'engine/') "$($config.Name) engine resource maps onto an application-owned directory"
}

# The portable/dev config must stay hook-free and non-bundling.
$baseConfig = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $script:RepoRoot 'desktop\src-tauri\tauri.conf.json') | ConvertFrom-Json
Assert-True ($baseConfig.bundle.active -eq $false) 'base config remains non-bundling (portable development build)'

if ($script:failures -gt 0) {
    Write-Host "installer hook gate FAILED ($script:failures)" -ForegroundColor Red
    exit 1
}
Write-Host 'Installer hook gate OK: both installed channels remove the app-owned engine before upgrade, preserve user data and refuse downgrades.'
exit 0
