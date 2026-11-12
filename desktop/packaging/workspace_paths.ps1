# Canonical build-workspace path resolution and safety guards.
#
# The repository folder name contains Icelandic characters and its parent
# directory holds stale sibling folders whose names differ by a single accented
# letter. The Windows GNU linker and `windres` cannot read non-ASCII paths, so
# every build output lives in an ASCII-only directory derived from
# $env:USERPROFILE. Because those same directories are recursively cleaned
# between builds, a malformed environment or a wrong working directory must
# never be able to steer a build or a delete at the wrong tree.
#
# Dot-sourced by build_release.ps1 and exercised by workspace_paths.tests.ps1.
#
# NOTE: this file deliberately contains NO non-ASCII literals. Icelandic names
# are assembled from [char] code points so the file is encoding-independent:
# Windows PowerShell 5.1 reads a BOM-less .ps1 as the system ANSI code page,
# which would corrupt a literal 'i' vs 'i-acute' and defeat the exact
# distinction this module exists to enforce.

Set-StrictMode -Version Latest

# Code points assembled at runtime so the file stays pure ASCII (see the header
# note): eth (U+00F0), u-acute (U+00FA), i-acute (U+00ED). Only the accented
# 'i-acute' distinguishes a stale sibling from the repository.
$script:EthChar    = [char]0x00F0
$script:UAcuteChar = [char]0x00FA
$script:IAccentChar = [char]0x00ED

# "Yfirfer<eth> teikninga n<u-acute>mera sni<eth>a"  (leaf 'sni<eth>a': plain
# 'i', U+0069) - the one authoritative repository leaf name, in Unicode NFC.
$script:CanonicalRepoLeaf =
    "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera sni$($script:EthChar)a"

# Stale siblings that differ from the repository by a single accented letter
# ('i', U+00ED), plus one observed truncated artifact that lost the final
# "i<eth>a" entirely. None of these is the repository; each must be refused with
# a clear, distinct message rather than silently built from. This is a deny list:
# adding a stale name never accepts anything, so it cannot weaken the guard.
$script:StaleSiblingLeaves = @(
    "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera sn$($script:IAccentChar)$($script:EthChar)a",
    "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera s$($script:IAccentChar)na",
    "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera s$($script:IAccentChar)$($script:EthChar)a",
    "Yfirfer$($script:EthChar) teikninga n$($script:UAcuteChar)mera sn"
)

# Absolute, separator-trimmed, NFC-normalized full path. A bare drive root keeps
# its trailing separator so a containment test cannot treat a whole drive as
# "beneath" it.
function Get-NormalizedFullPath {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { throw 'path is empty' }
    $full = [IO.Path]::GetFullPath($Path)
    $full = $full.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if ($full -match '^[A-Za-z]:$') { $full += [IO.Path]::DirectorySeparatorChar }
    return $full.Normalize([Text.NormalizationForm]::FormC)
}

# $true when every character of the path is 7-bit ASCII.
function Test-AsciiPath {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Path)
    foreach ($ch in $Path.ToCharArray()) { if ([int][char]$ch -gt 127) { return $false } }
    return $true
}

# Real (on-disk) path resolution. Windows reaches one directory by many spellings:
# an 8.3 short name, a subst/mapped drive, a trailing dot or space, a junction or
# a symlink. GetFinalPathNameByHandle resolves all of them to the single final
# path the filesystem itself reports, which is how two spellings of the *same*
# directory compare equal while two *different* directories do not. The resolved
# string keeps the stored Unicode exactly, so a look-alike code point (a different
# normalization, a confusable character) does not compare equal. Read-only: it
# opens a handle and closes it without touching the target. Compiled once.
if (-not ('BimWorkspace.NativePath' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

namespace BimWorkspace {
    public static class NativePath {
        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        private static extern IntPtr CreateFileW(string lpFileName, uint dwDesiredAccess,
            uint dwShareMode, IntPtr lpSecurityAttributes, uint dwCreationDisposition,
            uint dwFlagsAndAttributes, IntPtr hTemplateFile);

        [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
        private static extern uint GetFinalPathNameByHandleW(IntPtr hFile, StringBuilder lpszFilePath,
            uint cchFilePath, uint dwFlags);

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool CloseHandle(IntPtr hObject);

        // Returns the final, normalized path (drive-letter form) or null if the
        // path cannot be opened read-only.
        public static string RealPath(string path) {
            const uint FILE_SHARE_ALL = 0x00000007;
            const uint OPEN_EXISTING = 3;
            const uint FILE_FLAG_BACKUP_SEMANTICS = 0x02000000; // required to open a directory
            IntPtr h = CreateFileW(path, 0, FILE_SHARE_ALL, IntPtr.Zero, OPEN_EXISTING,
                FILE_FLAG_BACKUP_SEMANTICS, IntPtr.Zero);
            if (h == new IntPtr(-1)) { return null; }
            try {
                // Size the buffer from the API instead of a fixed cap: an
                // over-long (but valid) path makes the API return the required
                // length with an unwritten buffer, which a fixed buffer would
                // misread as a refusal.
                var sb = new StringBuilder(512);
                uint r = GetFinalPathNameByHandleW(h, sb, (uint)sb.Capacity, 0);
                if (r == 0) { return null; }
                if (r >= (uint)sb.Capacity) {
                    sb = new StringBuilder((int)r + 1);
                    r = GetFinalPathNameByHandleW(h, sb, (uint)sb.Capacity, 0);
                    if (r == 0 || r >= (uint)sb.Capacity) { return null; }
                }
                string s = sb.ToString();
                if (s.StartsWith(@"\\?\UNC\")) { s = @"\\" + s.Substring(8); }
                else if (s.StartsWith(@"\\?\")) { s = s.Substring(4); }
                return s;
            } finally { CloseHandle(h); }
        }
    }
}
'@
}

# Resolve a path to its real, on-disk location (see NativePath). Deliberately does
# NOT Unicode-normalize the result or the input: canonical equality must be the
# filesystem's own identity, not a lossy string fold. Throws when the path is
# empty or cannot be resolved, so a caller fails closed rather than comparing an
# unresolved path.
function Get-RealPath {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { throw 'path is empty' }
    $full = [IO.Path]::GetFullPath($Path)
    $full = $full.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if ($full -match '^[A-Za-z]:$') { $full += [IO.Path]::DirectorySeparatorChar }
    $real = [BimWorkspace.NativePath]::RealPath($full)
    if ([string]::IsNullOrWhiteSpace($real)) {
        throw "REFUSED: could not resolve the real path of '$full' (missing, unreadable, or an unsupported path)."
    }
    $real = $real.TrimEnd([IO.Path]::DirectorySeparatorChar, [IO.Path]::AltDirectorySeparatorChar)
    if ($real -match '^[A-Za-z]:$') { $real += [IO.Path]::DirectorySeparatorChar }
    return $real
}

# The authoritative source root for a normal build.
#   1. An explicit, machine-local declaration ($env:BIM_AUTHORITATIVE_SOURCE) wins:
#      the documented way to point CI, a relocated checkout or another developer
#      at their authoritative tree. Because such a declaration can be inherited or
#      stale, Assert-AuthoritativeRepoRoot treats it as an *authorized alternate*
#      (reported with a warning, recorded as source_override).
#   2. Otherwise the portable default: the canonical repository leaf beneath the
#      user's own Build\Formatting. No private workstation path is ever hard-coded
#      here; the profile is resolved at run time, so each developer's canonical
#      root is their own, and any other location requires the deliberate switch.
function Get-AuthoritativeSourceRoot {
    $declared = $env:BIM_AUTHORITATIVE_SOURCE
    if (-not [string]::IsNullOrWhiteSpace($declared)) { return $declared }
    if ([string]::IsNullOrWhiteSpace($env:USERPROFILE)) {
        throw ('REFUSED: USERPROFILE is empty and BIM_AUTHORITATIVE_SOURCE is not set; ' +
               'cannot determine the authoritative source root. Set ' +
               '$env:BIM_AUTHORITATIVE_SOURCE to the repository path.')
    }
    return (Join-Path $env:USERPROFILE ('Build\Formatting\' + $script:CanonicalRepoLeaf))
}

# Run git and capture its output and exit code. Deliberately neutralizes the
# caller's $ErrorActionPreference (build_release.ps1 sets 'Stop'): under 'Stop',
# a native command's stderr - even redirected with 2>$null - is promoted to a
# terminating error, which would replace the guard's own clear refusal with raw
# git text (and skip the exit-code handling). Read-only: no git subcommand here
# mutates anything.
function Invoke-GitCapture {
    param([Parameter(Mandatory)][string[]]$GitArgs)
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = @(& git @GitArgs 2>$null)
        return [pscustomobject]@{ Output = $output; ExitCode = $LASTEXITCODE }
    } finally { $ErrorActionPreference = $previous }
}

# Fail-closed provenance gate for the production release channel.
#
# A release installer is immutable and its manifest names the source commit.
# If the working tree contains modified, staged or untracked files, the built
# bytes are not described by that commit, so publishing would break the
# installer-to-commit traceability the release policy requires.
#
# Qualification builds are explicitly a development channel and may be built
# from a dirty tree; they never write into the release namespace and never
# consume a production version.
function Assert-ReleaseSourceClean {
    param(
        [Parameter(Mandatory)][bool]$Dirty,
        [Parameter(Mandatory)][string]$Channel
    )

    # The DEV qualification channel is explicitly allowed to build from a dirty
    # tree; every other channel (release and the PILOT technical-drafter build)
    # must be traceable to one exact clean commit.
    if ($Channel -eq 'qualification') { return }
    if (-not $Dirty) { return }
    throw ("REFUSED: the working tree is dirty. A production release must be built from an " +
           "exactly recorded, clean source commit. Commit or discard the changes, or use " +
           "-Channel qualification for an explicitly designated development build. " +
           "No files were published.")
}

# Confirm that $RepoRoot is the one authoritative git repository - not a
# similarly named stale sibling, not a copied/relocated tree, not a legitimate
# but unintended clone. Every check runs BEFORE any file operation and performs
# no filesystem mutation, so a refusal leaves everything untouched.
#
# A normal build proceeds only when $RepoRoot resolves (by real, on-disk path) to
# exactly the authoritative source root (see Get-AuthoritativeSourceRoot). Two
# deliberate, documented paths permit an explicitly authorized alternate build for
# CI, relocation or another developer: declaring the root with
# $env:BIM_AUTHORITATIVE_SOURCE, or passing -AllowNonCanonical. Both are reported
# and recorded (Overridden / source_override); neither ever yields the ordinary
# non-overridden result the authoritative default does. The stale-sibling and
# non-repository refusals can NOT be bypassed by either.
function Assert-AuthoritativeRepoRoot {
    param(
        [Parameter(Mandatory)][string]$RepoRoot,
        [string]$AuthoritativeSource,
        [switch]$AllowNonCanonical
    )

    $expected = Get-NormalizedFullPath $RepoRoot
    $leaf = Split-Path -Leaf $expected

    if ($script:StaleSiblingLeaves -contains $leaf) {
        throw ("REFUSED: '$expected' is the stale accented sibling '$leaf', not the repository. " +
               "The authoritative repository leaf is '$($script:CanonicalRepoLeaf)'. " +
               "No files were touched.")
    }

    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw 'REFUSED: git was not found on PATH; the source root cannot be verified.'
    }

    $topR = Invoke-GitCapture @('-C', $expected, 'rev-parse', '--show-toplevel')
    $top = ($topR.Output -join "`n").Trim()
    if ($topR.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($top)) {
        throw "REFUSED: '$expected' is not inside a git repository. Build from the authoritative repository only."
    }
    # Compare the REAL locations: git reports the resolved path when this root is
    # reached through a junction or an alias, which is still the same tree. The
    # comparison is ORDINAL: real paths are already case-canonicalized by the
    # filesystem, so two spellings of one directory are byte-identical, while two
    # genuinely distinct directories that differ only in case (a per-directory
    # case-sensitive folder) stay distinct and are not conflated.
    $expectedReal = Get-RealPath $expected
    $topReal = Get-RealPath $top
    if (-not [string]::Equals($topReal, $expectedReal, [StringComparison]::Ordinal)) {
        throw ("REFUSED: the git toplevel '$topReal' does not equal the build root '$expectedReal'. " +
               "Do not build from a copied or relocated tree.")
    }

    if (-not (Test-Path -LiteralPath (Join-Path $expected '.git'))) {
        throw "REFUSED: no .git entry in '$expected'."
    }

    $headR = Invoke-GitCapture @('-C', $expected, 'rev-parse', 'HEAD')
    $commit = ($headR.Output -join "`n").Trim()
    if ($headR.ExitCode -ne 0 -or [string]::IsNullOrWhiteSpace($commit)) {
        throw "REFUSED: could not resolve HEAD in '$expected'."
    }
    $statusR = Invoke-GitCapture @('-C', $expected, 'status', '--porcelain')
    $statusOut = @($statusR.Output)
    # Fail safe: if the status probe failed, report the tree as dirty rather than
    # as clean.
    $dirty = ($statusR.ExitCode -ne 0) -or ($statusOut.Count -gt 0)

    # --- Canonical source identity -------------------------------------------
    # A declared root ($env:BIM_AUTHORITATIVE_SOURCE or -AuthoritativeSource) is a
    # deliberate, machine-local choice, never a default: it is reported and
    # recorded as an authorized alternate (source_override=true), so an inherited
    # or stale declaration can never masquerade as an ordinary build. The default
    # root (no declaration) is the only ordinary, non-overridden build.
    $declared = (-not [string]::IsNullOrWhiteSpace($AuthoritativeSource)) -or
                (-not [string]::IsNullOrWhiteSpace($env:BIM_AUTHORITATIVE_SOURCE))
    $canonicalRaw = if (-not [string]::IsNullOrWhiteSpace($AuthoritativeSource)) {
        $AuthoritativeSource
    } else {
        Get-AuthoritativeSourceRoot
    }
    $isCanonical = $false
    $overridden = ([bool]$AllowNonCanonical) -or $declared
    if ($AllowNonCanonical) {
        Write-Warning ("Authorized alternate build: '$expectedReal' is not verified against the authoritative " +
                       "source root ('$canonicalRaw'); proceeding only because -AllowNonCanonicalSource was given.")
    } else {
        try { $canonicalReal = Get-RealPath $canonicalRaw }
        catch {
            throw ("REFUSED: the authoritative source root '$canonicalRaw' could not be resolved. Set " +
                   "`$env:BIM_AUTHORITATIVE_SOURCE to the correct repository, or pass -AllowNonCanonicalSource " +
                   "for an explicitly authorized alternate build. $_")
        }
        $isCanonical = [string]::Equals($canonicalReal, $expectedReal, [StringComparison]::Ordinal)
        if (-not $isCanonical) {
            throw ("REFUSED: '$expectedReal' is not the authoritative source root '$canonicalReal'. A normal " +
                   "build runs only from the authoritative repository. For a deliberate, authorized alternate " +
                   "build (CI, relocation, another developer) pass -AllowNonCanonicalSource; to relocate the " +
                   "authoritative tree, set `$env:BIM_AUTHORITATIVE_SOURCE.")
        }
        if ($declared) {
            Write-Warning ("Authoritative root declared via BIM_AUTHORITATIVE_SOURCE: '$canonicalReal'. " +
                           "Proceeding as an authorized alternate build (source_override=true).")
        }
    }

    return [pscustomobject]@{
        Root            = $expected
        RealRoot        = $expectedReal
        Leaf            = $leaf
        Commit          = $commit
        Dirty           = $dirty
        IsCanonicalLeaf = ($leaf -eq $script:CanonicalRepoLeaf)
        IsCanonical     = $isCanonical
        Overridden      = $overridden
    }
}

# Resolve the ASCII-only build workspace derived from a user profile. Refuses an
# empty, relative or filesystem-root profile, and asserts every computed path is
# ASCII. Performs no filesystem mutation.
function Resolve-BuildWorkspace {
    param([Parameter(Mandatory)][AllowEmptyString()][string]$UserProfile)

    if ([string]::IsNullOrWhiteSpace($UserProfile)) {
        throw 'REFUSED: USERPROFILE is empty; refusing to derive build or cleanup paths.'
    }
    if ($UserProfile -match '^[A-Za-z]:$') {
        throw "REFUSED: USERPROFILE '$UserProfile' is drive-relative (it would resolve against the current directory)."
    }
    if (-not [IO.Path]::IsPathRooted($UserProfile)) {
        throw "REFUSED: USERPROFILE '$UserProfile' is not an absolute path."
    }
    $profileFull = Get-NormalizedFullPath $UserProfile
    if ($profileFull -match '^\\\\') {
        throw "REFUSED: USERPROFILE '$profileFull' is a UNC or device path."
    }
    if ($profileFull -match '^[A-Za-z]:[\\/]$') {
        throw "REFUSED: USERPROFILE '$profileFull' is a filesystem root."
    }
    if (-not (Test-Path -LiteralPath $profileFull -PathType Container)) {
        throw "REFUSED: USERPROFILE '$profileFull' is not an existing directory."
    }

    $buildRoot = Get-NormalizedFullPath (Join-Path $profileFull 'Build')
    $asciiRoot = Join-Path $buildRoot 'bim-pkg'
    $targetDir = Join-Path $buildRoot 'bim-target'

    $ws = [pscustomobject]@{
        UserProfile = $profileFull
        BuildRoot   = $buildRoot
        AsciiRoot   = $asciiRoot
        EngineDist  = Join-Path $asciiRoot 'engine-dist'
        EngineWork  = Join-Path $asciiRoot 'engine-work'
        Staging     = Join-Path $asciiRoot 'release-staging'
        TargetDir   = $targetDir
    }

    $paths = @($ws.BuildRoot, $ws.AsciiRoot, $ws.EngineDist, $ws.EngineWork, $ws.Staging, $ws.TargetDir)
    foreach ($p in $paths) {
        if (-not (Test-AsciiPath $p)) {
            throw "REFUSED: build path '$p' contains non-ASCII characters; the GNU toolchain cannot read it."
        }
    }
    return $ws
}

# Fail closed BEFORE any recursive delete: the target must be strictly beneath
# the approved root (and never the root itself). Returns the resolved path so a
# caller can use the guarded value directly.
#
# This is a LEXICAL containment check: it does not resolve reparse points, so a
# junction placed *inside* an approved root could still redirect a delete. The
# approved roots are fixed, single-purpose artifact directories that are not
# expected to contain reparse points; do not create junctions there.
function Assert-PathUnderRoot {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string]$Root
    )
    $p = Get-NormalizedFullPath $Path
    $r = Get-NormalizedFullPath $Root
    $prefix = $r + [IO.Path]::DirectorySeparatorChar
    if (-not $p.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "REFUSED: '$p' is not strictly beneath the approved root '$r'; aborting before any deletion."
    }
    return $p
}
