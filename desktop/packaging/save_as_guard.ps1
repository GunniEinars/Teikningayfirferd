# WP8-R R5: isolated native Save As guard for optional UI automation.
#
# The native Windows Save As dialog is an operating-system component. The guard
# below does not change normal user Save As behaviour. It is used only by the
# qualification harness: before the harness confirms the dialog it proves the
# chosen destination is inside the disposable test root and does not already
# exist, and after the save it records the actual path and verifies the bytes.
#
# Dot-source this file and call:
#   $target = Resolve-SaveAsTarget -TargetPath $p -AllowedRoot $root
#   Complete-SaveAsVerification -TargetPath $target -AllowedRoot $root

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-NormalizedRoot {
    param([Parameter(Mandatory = $true)][string]$AllowedRoot)
    $full = [System.IO.Path]::GetFullPath($AllowedRoot)
    if (-not $full.EndsWith([System.IO.Path]::DirectorySeparatorChar)) {
        $full += [System.IO.Path]::DirectorySeparatorChar
    }
    return $full
}

function Resolve-SaveAsTarget {
    <#
    Normalize and validate a planned Save As destination.
    Fails closed when the target leaves the allowed root or already exists.
    Returns the canonical absolute path (not a relative path).
    #>
    param(
        [Parameter(Mandatory = $true)][string]$TargetPath,
        [Parameter(Mandatory = $true)][string]$AllowedRoot
    )
    if ([string]::IsNullOrWhiteSpace($TargetPath)) {
        throw 'Save As target is empty.'
    }
    $root = Get-NormalizedRoot -AllowedRoot $AllowedRoot
    if (-not (Test-Path -LiteralPath $root -PathType Container)) {
        throw "Allowed Save As root does not exist: $root"
    }
    $target = [System.IO.Path]::GetFullPath($TargetPath)
    $comparison = if ($env:OS -eq 'Windows_NT') {
        [System.StringComparison]::OrdinalIgnoreCase
    } else {
        [System.StringComparison]::Ordinal
    }
    if (-not $target.StartsWith($root, $comparison)) {
        throw "Save As target is outside the isolated root: $target"
    }
    if ($target.Equals($root.TrimEnd([System.IO.Path]::DirectorySeparatorChar), $comparison)) {
        throw 'Save As target must be a file inside the isolated root, not the root itself.'
    }
    if (Test-Path -LiteralPath $target) {
        throw "Save As target already exists; refusing to overwrite: $target"
    }
    $parent = [System.IO.Path]::GetDirectoryName($target)
    if (-not (Test-Path -LiteralPath $parent -PathType Container)) {
        throw "Save As parent directory does not exist: $parent"
    }
    # Reject a reparse-point component between the root and the target. A
    # junction/symlink inside the disposable root could otherwise redirect the
    # write outside it.
    $cursor = $parent
    $rootPath = $root.TrimEnd([System.IO.Path]::DirectorySeparatorChar)
    while ($cursor -and $cursor.Length -ge $rootPath.Length) {
        $item = Get-Item -LiteralPath $cursor -Force -ErrorAction SilentlyContinue
        if ($null -ne $item -and (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0)) {
            throw "Save As path contains a reparse point: $cursor"
        }
        if ($cursor -eq $rootPath) { break }
        $cursor = [System.IO.Path]::GetDirectoryName($cursor)
    }
    return $target
}

function Complete-SaveAsVerification {
    <#
    Verify that the dialog produced exactly one file inside the root.
    Returns a record with the actual path, length and SHA-256.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$TargetPath,
        [Parameter(Mandatory = $true)][string]$AllowedRoot,
        [string]$ExpectedSha256 = ''
    )
    $root = Get-NormalizedRoot -AllowedRoot $AllowedRoot
    $target = [System.IO.Path]::GetFullPath($TargetPath)
    $comparison = if ($env:OS -eq 'Windows_NT') {
        [System.StringComparison]::OrdinalIgnoreCase
    } else {
        [System.StringComparison]::Ordinal
    }
    if (-not $target.StartsWith($root, $comparison)) {
        throw "Saved file is outside the isolated root: $target"
    }
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        throw "Saved file does not exist: $target"
    }
    $item = Get-Item -LiteralPath $target -Force
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw "Saved file is a reparse point: $target"
    }
    $hash = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
    if ($ExpectedSha256 -and $hash -ne $ExpectedSha256.ToUpperInvariant()) {
        throw "Saved file SHA-256 does not match the expected value: $hash"
    }
    return [pscustomobject]@{
        path = $target
        length = $item.Length
        sha256 = $hash
        root = $root
    }
}

function Remove-TestSaveAsOutput {
    <#
    Remove only a file that the guard itself proved is inside the root.
    Never removes a directory or a path outside the root.
    #>
    param(
        [Parameter(Mandatory = $true)][string]$TargetPath,
        [Parameter(Mandatory = $true)][string]$AllowedRoot
    )
    $root = Get-NormalizedRoot -AllowedRoot $AllowedRoot
    $target = [System.IO.Path]::GetFullPath($TargetPath)
    $comparison = if ($env:OS -eq 'Windows_NT') {
        [System.StringComparison]::OrdinalIgnoreCase
    } else {
        [System.StringComparison]::Ordinal
    }
    if (-not $target.StartsWith($root, $comparison)) {
        throw "Refusing to remove a path outside the isolated root: $target"
    }
    if (Test-Path -LiteralPath $target -PathType Leaf) {
        Remove-Item -LiteralPath $target -Force
    }
}

