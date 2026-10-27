# CORE 3B-F reproducible Tauri source-app launcher (isolated synthetic roots).
# No installed state, production DB, DEMO21/SLN21 or client content is used.
# Provider keys are removed and the DEV-only offline scripted visual fixture is
# enabled, so a V1 full-review resume cannot perform external transmission.
$ErrorActionPreference = "Stop"
Remove-Item Env:DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
Remove-Item Env:BIM_DEEPSEEK_API_KEY -ErrorAction SilentlyContinue
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
$gui = "C:\Users\goe\AppData\Local\Temp\kilo\core3bf\gui"
$env:BIM_APP_ROOT = Join-Path $gui "app"
$env:BIM_ENGINE_DATA_ROOT = Join-Path $gui "engine"
$env:WEBVIEW2_USER_DATA_FOLDER = Join-Path $gui "webview"
$env:BIM_V2_DEV = "1"
$env:BIM_V2_SYNTHETIC_ROOTS = (Join-Path $gui "projects") + ";" + (Join-Path $gui "engine")
$env:BIM_TEST_VISUAL_FIXTURE = "1"
$env:BIM_TEST_VISUAL_RESPONSES = Join-Path $gui "visual-fixture.json"
$env:BIM_TEST_VISUAL_ROOT = $gui
$env:BIM_DEBUG_WS_PORT = "9222"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location -LiteralPath (Join-Path $repo "desktop")
npm run tauri dev
