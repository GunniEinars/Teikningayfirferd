# Offline tests for build-toolchain provenance capture.
#
# Read-only: these probes run version commands and nothing else. No build and no
# install are performed.
#
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File toolchain.tests.ps1
# Exit code 0 = all scenarios pass.

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'toolchain.ps1')

$script:failures = 0
function Assert-True([bool]$Cond, [string]$Msg) {
    if ($Cond) { Write-Host "  ok: $Msg" }
    else { Write-Host "  FAIL: $Msg" -ForegroundColor Red; $script:failures++ }
}

Write-Host 'Scenario A: capture primitives never throw'
$missing = Invoke-ToolCapture -FilePath 'definitely-not-a-real-tool-xyz' -Arguments @('--version')
Assert-True ($missing.ExitCode -eq -1) 'a missing command yields exit -1 rather than throwing'
Assert-True ($missing.Text -eq '') 'a missing command yields empty text'
Assert-True ((Get-FirstLine "`n`n  hi  `nbye") -eq 'hi') 'Get-FirstLine returns the first non-empty trimmed line'
Assert-True ($null -eq (Get-FirstLine '')) 'Get-FirstLine returns null for empty input'

Write-Host 'Scenario B: NSIS resolution is read-only and may be absent'
$nsis = Resolve-NsisTool
if ($nsis) {
    Assert-True (-not [string]::IsNullOrWhiteSpace($nsis.Version)) 'a located NSIS reports a version'
    Assert-True (Test-Path -LiteralPath $nsis.Path -PathType Leaf) 'the located NSIS path exists'
} else {
    Write-Host '  skip: makensis not present on this machine (recorded as null)'
}

Write-Host 'Scenario C: full toolchain capture shape'
$tc = Get-BuildToolchain -MingwBin 'C:\msys64\mingw64\bin' -TauriCmd @('cargo', 'tauri') -Triple 'x86_64-pc-windows-gnu'
$expectedKeys = @(
    'python', 'python_executable', 'pyinstaller', 'pymupdf', 'shapely', 'numpy',
    'rustc', 'rust_host', 'cargo', 'node', 'npm',
    'tauri_cli', 'nsis', 'nsis_path', 'mingw_gcc', 'mingw_bin', 'rust_target'
)
$actualKeys = @($tc.PSObject.Properties.Name)
foreach ($key in $expectedKeys) {
    Assert-True ($actualKeys -contains $key) "toolchain records '$key'"
}
Assert-True ($tc.rust_target -eq 'x86_64-pc-windows-gnu') 'the Rust target is recorded'
Assert-True ($tc.mingw_bin -eq 'C:\msys64\mingw64\bin') 'the MinGW bin directory is recorded'
# The build requires python/node/npm/cargo; on the test machine they are present.
# A generous format check keeps this honest without hard-coding a version.
Assert-True ($tc.python -match '^\d+\.\d+') "python version captured ('$($tc.python)')"
Assert-True ($tc.node -match '^v?\d+\.') "node version captured ('$($tc.node)')"
Assert-True ($tc.cargo -match '^cargo\s') "cargo version captured ('$($tc.cargo)')"

Write-Host 'Scenario D: a broken tool path is recorded, not fatal'
$tc2 = Get-BuildToolchain -MingwBin 'C:\no\such\mingw\bin' -TauriCmd @()
Assert-True ($null -eq $tc2.mingw_gcc) 'an unresolvable MinGW compiler yields null'
Assert-True ($tc2.mingw_bin -eq 'C:\no\such\mingw\bin') 'the requested MinGW bin is still recorded'
Assert-True ($null -eq $tc2.tauri_cli) 'an absent Tauri CLI yields null'
Assert-True ($null -ne $tc2.python) 'other probes still succeed'

if ($script:failures -gt 0) {
    Write-Host "`n$($script:failures) assertion(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host "`nAll toolchain-provenance scenarios passed." -ForegroundColor Green
exit 0
