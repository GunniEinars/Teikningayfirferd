$ErrorActionPreference = 'Stop'
# PHASE 3C-1 isolated native acceptance launcher.
# Uses the app's own debug-build opt-in (BIM_DEBUG_WS_PORT). Never touches the
# installed application, its WebView2 profile or production data.
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$root = Join-Path $env:TEMP 'kilo\phase3c1\gui'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
$env:BIM_DEBUG_WS_PORT = '9351'
$env:BIM_BRIDGE_SCRIPT = Join-Path $repo 'desktop\bridge\bim_bridge.py'
$env:BIM_PYTHON = Join-Path $repo '.venv-ocr\Scripts\python.exe'
$env:BIM_OCR_MODEL_DIR = Join-Path $repo 'bim_review_engine\bim_engine\ocr_models'
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
Set-Location (Join-Path $repo 'desktop')
npm run tauri dev
