$ErrorActionPreference = 'Stop'
$root = Join-Path $env:TEMP 'kilo\generalization_4b\gui'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = '--remote-debugging-port=9334 -force-renderer-accessibility'
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) '..\..\desktop')
npm run tauri dev
