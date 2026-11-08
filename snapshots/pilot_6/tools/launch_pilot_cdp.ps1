param(
    [int]$Port = 9340,
    [string]$WebViewRoot,
    [string]$AppRoot,
    [string]$EngineRoot,
    [switch]$SyntheticTest
)
# Launch the *installed* PILOT application with an isolated automation WebView2
# profile and a CDP port. This never launches the source development app and
# never targets a normal browser. The caller must verify the reported target
# URL before sending any input.
$ErrorActionPreference = 'Stop'
# Discover the PILOT install directory without embedding non-ASCII literals in
# this ASCII-only helper (Windows PowerShell 5 reads a BOM-less script as ANSI).
$pilotDir = Get-ChildItem -LiteralPath $env:LOCALAPPDATA -Directory -ErrorAction SilentlyContinue |
    Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'TeikningayfirferdPILOT.exe') } |
    Select-Object -First 1
if (-not $pilotDir) { throw 'installed PILOT application directory not found' }
$exe = Join-Path $pilotDir.FullName 'TeikningayfirferdPILOT.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "installed PILOT executable not found: $exe" }
if (-not $WebViewRoot) {
    $WebViewRoot = Join-Path $env:TEMP 'kilo\pilot6\webview2-automation'
}
New-Item -ItemType Directory -Force -Path $WebViewRoot | Out-Null
$env:WEBVIEW2_USER_DATA_FOLDER = $WebViewRoot
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = "--remote-debugging-port=$Port -force-renderer-accessibility"
if ($AppRoot) { $env:BIM_APP_ROOT = $AppRoot }
if ($EngineRoot) { $env:BIM_ENGINE_DATA_ROOT = $EngineRoot }
# A real pilot launch must never inherit a development synthetic-mode variable.
# Only an explicit -SyntheticTest sets it, and that session must use isolated
# app/engine roots (the caller supplies them).
if ($SyntheticTest) {
    $env:BIM_QUALIFICATION_SYNTHETIC = "1"
} else {
    Remove-Item Env:BIM_QUALIFICATION_SYNTHETIC -ErrorAction SilentlyContinue
}
$p = Start-Process -FilePath $exe -PassThru
$deadline = (Get-Date).AddSeconds(60)
$target = $null
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Milliseconds 500
    try {
        $targets = Invoke-RestMethod "http://127.0.0.1:$Port/json"
        $pages = @($targets | Where-Object {
            $_.type -eq 'page' -and (
                $_.url -like 'http://tauri.localhost/*' -or
                $_.url -like 'https://tauri.localhost/*'
            )
        })
        if ($pages.Count -eq 1) { $target = $pages[0]; break }
        if ($pages.Count -gt 1) { throw "ambiguous Tauri targets: $($pages.Count)" }
    } catch {
        # The endpoint is not ready yet; keep waiting for the explicit app target.
    }
}
if (-not $target) {
    if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force }
    throw "installed PILOT WebView2 target did not appear on port $Port"
}
[pscustomobject]@{
    pid = $p.Id
    target_url = $target.url
    target_title = $target.title
    webview_user_data = $WebViewRoot
    port = $Port
} | ConvertTo-Json -Depth 4
