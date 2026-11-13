$ErrorActionPreference = 'Stop'
# PHASE 3C-2 isolated native acceptance launcher for the already-built debug
# shell. Vite serves the current TypeScript source; no Rust source changed in
# this UI-only slice, so the existing debug executable is the actual app shell.
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
$root = Join-Path $env:TEMP 'kilo\phase3c2\gui'
$env:BIM_APP_ROOT = Join-Path $root 'app'
$env:BIM_ENGINE_DATA_ROOT = Join-Path $root 'engine'
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $root 'webview2'
$env:BIM_DEBUG_WS_PORT = '9352'
$env:BIM_BRIDGE_SCRIPT = Join-Path $repo 'desktop\bridge\bim_bridge.py'
$env:BIM_PYTHON = Join-Path $repo '.venv-ocr\Scripts\python.exe'
$env:BIM_OCR_MODEL_DIR = Join-Path $repo 'bim_review_engine\bim_engine\ocr_models'
$env:PATH = 'C:\msys64\mingw64\bin;' + $env:PATH
& 'C:\Users\goe\Build\bim-target\x86_64-pc-windows-gnu\debug\bim-teikningar.exe'
