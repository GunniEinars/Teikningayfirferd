# Build-toolchain provenance capture.
#
# Records the *actual* versions of the tools a build used, so a later build can
# be compared against one that already ran (build-drift investigation). Every
# probe is read-only and best-effort: a missing or unresponsive tool yields
# $null rather than failing the build, except where build_release.ps1 already
# requires the tool to be present.
#
# This records the environment, not a reproducibility guarantee: timestamps and
# packaging metadata differ across machines, so byte-identical output is never
# claimed (see BUILD.md).
#
# Dot-sourced by build_release.ps1 and exercised by toolchain.tests.ps1.

Set-StrictMode -Version Latest

# Run an external command and capture its combined stdout/stderr and exit code
# WITHOUT ever throwing. build_release.ps1 sets $ErrorActionPreference='Stop',
# under which a native command's redirected stderr is otherwise promoted to a
# terminating error; neutralize that locally so a best-effort probe can never
# fail the build. Returns an object with Text (trimmed) and ExitCode.
function Invoke-ToolCapture {
    param(
        [Parameter(Mandatory)][string]$FilePath,
        [Parameter(Mandatory)][AllowEmptyCollection()][string[]]$Arguments
    )
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $FilePath @Arguments 2>&1 | ForEach-Object { [string]$_ })
        $code = $LASTEXITCODE
        return [pscustomobject]@{ Text = (($lines -join "`n")).Trim(); ExitCode = $code }
    } catch {
        return [pscustomobject]@{ Text = ''; ExitCode = -1 }
    } finally { $ErrorActionPreference = $previous }
}

# First non-empty line of a captured text block, or $null.
function Get-FirstLine {
    param([AllowEmptyString()][string]$Text)
    if ([string]::IsNullOrWhiteSpace($Text)) { return $null }
    foreach ($line in ($Text -split "`r?`n")) {
        if (-not [string]::IsNullOrWhiteSpace($line)) { return $line.Trim() }
    }
    return $null
}

# Locate the NSIS compiler Tauri bundles (or one on PATH) and report its
# version. Returns { Version; Path } or $null. Read-only.
function Resolve-NsisTool {
    $candidates = @()
    $onPath = Get-Command makensis -ErrorAction SilentlyContinue
    if ($onPath) { $candidates += $onPath.Source }
    if (-not [string]::IsNullOrWhiteSpace($env:LOCALAPPDATA)) {
        $candidates += (Join-Path $env:LOCALAPPDATA 'tauri\NSIS\makensis.exe')
        $candidates += (Join-Path $env:LOCALAPPDATA 'tauri\NSIS\Bin\makensis.exe')
    }
    foreach ($candidate in $candidates) {
        if ($candidate -and (Test-Path -LiteralPath $candidate -PathType Leaf)) {
            $r = Invoke-ToolCapture -FilePath $candidate -Arguments @('/VERSION')
            if ($r.ExitCode -eq 0 -and -not [string]::IsNullOrWhiteSpace($r.Text)) {
                return [pscustomobject]@{ Version = (Get-FirstLine $r.Text); Path = $candidate }
            }
        }
    }
    return $null
}

# Capture the toolchain actually present in the current environment. Never
# throws: an unavailable tool is recorded as $null.
function Get-BuildToolchain {
    param(
        [AllowEmptyString()][string]$MingwBin,
        [AllowEmptyCollection()][string[]]$TauriCmd,
        [string]$PythonExe = 'python',
        [string]$Triple = 'x86_64-pc-windows-gnu'
    )
    $tc = [ordered]@{}

    # NOTE: the python snippets deliberately use single quotes and no embedded
    # double quotes. Windows PowerShell 5.1 strips/unescapes embedded double
    # quotes when passing arguments to a native executable, which would corrupt
    # the -c source; single quotes are passed through verbatim.
    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @('-c', "import sys;print('.'.join(map(str,sys.version_info[:3])))")
    $tc.python = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @('-c', 'import sys;print(sys.executable)')
    $tc.python_executable = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @('-m', 'PyInstaller', '--version')
    $tc.pyinstaller = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @(
        '-c', "import importlib.metadata as m;print(m.version('pyinstaller-hooks-contrib'))")
    $tc.pyinstaller_hooks_contrib = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @(
        '-c', "import fitz; v=getattr(fitz,'version',None); print(v[0] if isinstance(v,tuple) and v else (v or ''))")
    $tc.pymupdf = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @(
        '-c', "import shapely;print(shapely.__version__+'/GEOS-'+shapely.geos_version_string)")
    $tc.shapely = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath $PythonExe -Arguments @(
        '-c', "import numpy;print(numpy.__version__)")
    $tc.numpy = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath 'rustc' -Arguments @('--version')
    $tc.rustc = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath 'rustc' -Arguments @('-vV')
    $rustHost = $null
    if ($r.ExitCode -eq 0) {
        foreach ($line in ($r.Text -split "`r?`n")) {
            if ($line -match '^\s*host:\s*(\S+)') { $rustHost = $Matches[1]; break }
        }
    }
    $tc.rust_host = $rustHost

    $r = Invoke-ToolCapture -FilePath 'cargo' -Arguments @('--version')
    $tc.cargo = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath 'node' -Arguments @('--version')
    $tc.node = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $r = Invoke-ToolCapture -FilePath 'npm' -Arguments @('--version')
    $tc.npm = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }

    $tauriVersion = $null
    if ($TauriCmd -and @($TauriCmd).Count -ge 2) {
        $r = Invoke-ToolCapture -FilePath $TauriCmd[0] -Arguments @($TauriCmd[1], '--version')
        if ($r.ExitCode -eq 0) { $tauriVersion = Get-FirstLine $r.Text }
    }
    $tc.tauri_cli = $tauriVersion

    $nsis = Resolve-NsisTool
    $tc.nsis = if ($nsis) { $nsis.Version } else { $null }
    $tc.nsis_path = if ($nsis) { $nsis.Path } else { $null }

    $gcc = if (-not [string]::IsNullOrWhiteSpace($MingwBin)) {
        Join-Path $MingwBin 'x86_64-w64-mingw32-gcc.exe'
    } else { 'x86_64-w64-mingw32-gcc' }
    $r = Invoke-ToolCapture -FilePath $gcc -Arguments @('--version')
    $tc.mingw_gcc = if ($r.ExitCode -eq 0) { Get-FirstLine $r.Text } else { $null }
    $tc.mingw_bin = if (-not [string]::IsNullOrWhiteSpace($MingwBin)) { $MingwBin } else { $null }

    # The target the build is actually invoked with (not a hard-coded copy).
    $tc.rust_target = $Triple

    return [pscustomobject]$tc
}

# Assert the exact freeze toolchain before a build. Recording the toolchain is
# not enough: a drifted PyInstaller/Python can silently change the frozen tree.
# The OCR qualification path additionally requires the hooks-contrib version
# used by the accepted Phase 1 freeze. OCR package versions are asserted by the
# spec against requirements-ocr.txt.
function Assert-FreezeToolchain {
    param(
        [Parameter(Mandatory)] $Toolchain,
        [switch]$RequireOcr
    )
    $problems = @()
    if ([string]$Toolchain.python -ne '3.12.10') {
        $problems += "Python 3.12.10 is required; found '$([string]$Toolchain.python)'"
    }
    if ([string]$Toolchain.pyinstaller -ne '6.22.3') {
        $problems += "PyInstaller 6.22.3 is required; found '$([string]$Toolchain.pyinstaller)'"
    }
    if ($RequireOcr -and [string]$Toolchain.pyinstaller_hooks_contrib -ne '2026.9') {
        $problems += ("pyinstaller-hooks-contrib 2026.9 is required for an OCR qualification " +
                      "freeze; found '$([string]$Toolchain.pyinstaller_hooks_contrib)'")
    }
    if ($problems.Count -gt 0) {
        throw ("REFUSED: unsupported freeze toolchain: " + ($problems -join '; ') +
               ". Use the exact accepted toolchain; do not rely on whatever happens to be installed.")
    }
    return [pscustomobject]@{
        required_python                       = '3.12.10'
        required_pyinstaller                  = '6.22.3'
        required_pyinstaller_hooks_contrib    = if ($RequireOcr) { '2026.9' } else { $null }
        actual_python                         = [string]$Toolchain.python
        actual_pyinstaller                    = [string]$Toolchain.pyinstaller
        actual_pyinstaller_hooks_contrib      = [string]$Toolchain.pyinstaller_hooks_contrib
        ocr_qualification                     = [bool]$RequireOcr
    }
}
