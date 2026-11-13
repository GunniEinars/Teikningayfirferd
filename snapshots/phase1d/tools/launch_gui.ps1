$ErrorActionPreference = 'Stop'
# PHASE-1D isolated native acceptance launcher.
# Uses the app's own debug-build opt-in (BIM_DEBUG_WS_PORT). Do not set
# WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS: Tauri overrides it.
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$root = Join-Path $env:TEMP 'kilo\phase1d\gui'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
$env:BIM_DEBUG_WS_PORT = '9346'
$env:BIM_BRIDGE_SCRIPT = Join-Path $repo 'desktop\bridge\bim_bridge.py'
$env:BIM_PYTHON = Join-Path $repo '.venv-ocr\Scripts\python.exe'
$env:BIM_OCR_MODEL_DIR = Join-Path $repo 'bim_review_engine\bim_engine\ocr_models'
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
Set-Location (Join-Path $repo 'desktop')
npm run tauri dev

