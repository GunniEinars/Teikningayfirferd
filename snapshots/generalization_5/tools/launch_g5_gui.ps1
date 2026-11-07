$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP 'kilo\generalization_5\gui'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = '--remote-debugging-port=9338 -force-renderer-accessibility'
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
$env:BIM_BRIDGE_SCRIPT = Join-Path (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))) 'desktop\bridge\bim_bridge.py'
$env:BIM_PYTHON = (Get-Command python).Source
Set-Location (Join-Path (Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))) 'desktop')
npm run tauri dev
