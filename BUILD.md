# BUILD

Reproducible instructions for building Teikningayfirferð from source and for
producing a versioned **Installed DEV** release. Commands are the actual
repository scripts; do not invent alternates.

## Distribution modes (read this first)

The project has exactly two buildable modes today. They use the **same freshly
frozen Python engine** but keep **separate per-user data roots**, so one can
never overwrite the other's data.

| Mode | Produced by | Artifact | Data root |
|---|---|---|---|
| **SOURCE DEV** | `npm run dev` / `cargo tauri dev` in `desktop/` | none (runs from source) | source tree |
| **INSTALLED DEV** | `./build_release.ps1 -Mode installed` | `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe` | `%LOCALAPPDATA%\Teikningayfirferd` |
| **FUTURE USER DISTRIBUTION** | **not built / not available** | — | — |

> A **USER** installer does **not** exist and must not be claimed as ready. Only
> the Installed DEV NSIS setup is produced. A portable ZIP mode exists in the
> script (`-Mode portable`) but is not the Installed DEV distribution and must
> not be presented as a user release.

## Windows developer setup

Required tools:

- **Python 3.12** with `PyMuPDF` (`pip install -r bim_review_engine/requirements.txt`)
  and `PyInstaller` (for freezing).
- **Node.js** (v20+) and **npm**.
- **Rust** with the **GNU** target `x86_64-pc-windows-gnu` (MSVC is never used).
- **MinGW-w64 GCC** (`x86_64-w64-mingw32-gcc`, `dlltool.exe`). Install MSYS2 and
  use `C:\msys64\mingw64\bin`.
- **Tauri CLI** (`cargo tauri` or the `@tauri-apps/cli` dev dependency).
- **NSIS** (bundled by the Tauri CLI) — only needed for the installer.

The GNU linker and `windres` cannot read non-ASCII paths, and this repository's
folder name contains Icelandic characters. The release script therefore builds
in **ASCII-only** working directories:

```
%USERPROFILE%\Build\bim-pkg        (engine dist/work, staging)
%USERPROFILE%\Build\bim-target     (Cargo target dir)
```

## Canonical workspace layout (one source tree, one artifact root)

Build from exactly one source tree and write all intermediate output to one
ASCII-only workspace. The release script **enforces** the source half of this:
before it touches any file it calls `Assert-AuthoritativeRepoRoot`
(`desktop/packaging/workspace_paths.ps1`), which refuses to run unless the build
root *is* the git repository itself.

| Role | Path | Notes |
|---|---|---|
| **Authoritative source** | `%USERPROFILE%\Build\Formatting\Yfirferð teikninga númera sniða` | the only repository; contains `.git` |
| **Build workspace (ASCII)** | `%USERPROFILE%\Build\bim-pkg\` (`engine-dist`, `engine-work`, `release-staging`) | PyInstaller freeze + staging |
| **Cargo target (ASCII)** | `%USERPROFILE%\Build\bim-target` | pinned by `desktop/src-tauri/.cargo/config.toml` |
| **Release artifacts** | `<repo>\dist\phase6c\release\` | NSIS installers + `build-manifest-<ver>.json` |
| **Qualification evidence** | `<repo>\snapshots\` | immutable, versioned |
| **Historical history backup** | `%USERPROFILE%\Build\Formatting\ORIGINAL_TEIKNINGAYFIRFERD_backup_2026-10-14` | local-only; **never** publish |

Stale, similarly named sibling folders exist beside the repository and must
never be built from: `Yfirferð teikninga númera sníða` (`í`, U+00ED),
`Yfirferð teikninga númera sína`, and `Yfirferð teikninga númera síða`. The guard
also refuses a directory that is not a git repository and a tree whose git
toplevel differs from the build root.

**A normal build runs only from the authoritative root.** The guard resolves the
build root to its *real, on-disk* location (following junctions, 8.3 short names
and other aliases; preserving stored Unicode so a look-alike character is not
folded away) and requires it to equal the authoritative root exactly. A full
clone is a *legitimate* repository but is **not** the authoritative path, so it
is **refused**, not warned about - a normal build can never silently run from an
unintended tree. The authoritative root is resolved without hard-coding any
workstation path:

1. `$env:BIM_AUTHORITATIVE_SOURCE`, when set, declares a different authoritative
   root. This is the documented way to make CI or a relocated checkout the
   authoritative tree. Because it is a machine-local declaration (it can be
   inherited or stale), it is treated as an **authorized alternate selection**:
   the guard reports it with a warning and the manifest records
   `source_override=true`, so it can never masquerade as an ordinary build.
2. Otherwise it defaults to the canonical leaf beneath the current user's own
   `%USERPROFILE%\Build\Formatting`, so each developer's canonical root is their
   own and no private path is baked into the repository.

An explicitly **authorized alternate build** (CI, relocation, another developer)
is also possible with the deliberate switch `-AllowNonCanonicalSource`: the
build proceeds from the current tree, prints a warning, and records
`source_override=true` in the manifest. In both alternate cases the tree is still
required to be a real git repository whose toplevel *is* this root; the override
can **not** bypass the stale-sibling or non-repository refusals. The manifest
always records the tree a release was built from (`source_root`, `source_commit`,
`source_dirty`, `source_override`), so it is always identifiable.

Every recursive cleanup in the release script is preceded by
`Assert-PathUnderRoot`, which fails closed unless the target is strictly beneath
an approved artifact root (a lexical check that does not resolve reparse points;
do not place junctions inside the approved roots). `Resolve-BuildWorkspace`
refuses an empty, drive-relative, relative, UNC/device, filesystem-root or
non-existent `USERPROFILE` and asserts every derived path is ASCII-only, so a
malformed environment variable cannot steer a recursive delete outside the
approved build root. The root itself is derived from `USERPROFILE`; a caller who
can set that variable chooses the root, which is why the root is validated and
every delete is containment-checked against it.

The manifest records the build provenance (`source_root`, `source_commit`,
`source_dirty`, `source_override`). Test the guards offline (no build, no
install):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1
```

## Developer (SOURCE DEV) build

```powershell
# Frontend
cd desktop
npm install
npm run typecheck        # tsc --noEmit
npm run test:layout      # layout contract (must be all PASS)
npm run dev              # Vite dev server + Tauri shell

# Engine
cd ..\bim_review_engine
python -m pytest tests -q
```

For the Rust shell directly (note MinGW on `PATH`):

```powershell
cd desktop\src-tauri
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cargo test
```

## Installed DEV release build

Build from a **clean, committed, pushed** revision and record the source commit
before building (see `GIT_WORKFLOW.md` §8–§9):

```powershell
git status --porcelain                 # must be empty
git rev-parse HEAD                      # record this SHA in the release record
```

```powershell
# From the repository root. Omit -Version to use tauri.conf.json's version.
./build_release.ps1 -Mode installed -Version 0.6.12
```

The script performs, in order:

0. **Source-root guard** — before any file operation it refuses to run unless the
   build root is the authoritative source tree (`-AllowNonCanonicalSource` is the
   deliberate override; see "Canonical workspace layout" above).
1. **Toolchain validation** — Python + PyMuPDF, Node/npm, Cargo, MinGW, Tauri
   CLI, NSIS.
2. **Duplicate-publication refusal** — refuses before touching files if the
   version's artifact or manifest already exists.
3. **Version stamp** — optionally writes the version into `tauri.conf.json`,
   `Cargo.toml`, `package.json` (and `Cargo.lock`/`package-lock.json` handling),
   and **restores the originals in `finally`**, including on failure.
4. **Engine freeze** — `python -m PyInstaller --noconfirm --clean` using
   `desktop/packaging/bim_bridge.spec` (onedir), staged into
   `desktop/src-tauri/engine/`. The staged tree is verified **byte-identical**
   to the fresh freeze (tree SHA-256), and the engine `bim_bridge.exe` SHA-256
   is captured.
5. **Tauri build** — for `x86_64-pc-windows-gnu` with
   `CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc`; for the
   installed mode it adds `--config src-tauri/tauri.installer.conf.json`.
6. **Artifact verification** — exactly one NSIS setup must be produced and its
   name must equal `<ProductName>_<version>_x64-setup.exe`.
7. **Atomic publication** — build/verify in a staging directory, write a publish
   journal, then promote the installer **and** its `build-manifest-<ver>.json`.
   An interrupted publication is recovered or cleaned on the next run; a
   completed release is never overwritten.

Outputs:

- `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe`
- `dist/phase6c/release/build-manifest-<ver>.json`

### Build manifest and integrity

The manifest records: product, mode, version, target triple, source root, source
commit and dirty flag (`source_root`/`source_commit`/`source_dirty`), build time,
installer bytes + SHA-256, main `Teikningayfirferd.exe` SHA-256, engine
`bim_bridge.exe` SHA-256, engine tree SHA-256, and engine file count. Verify any
release by recomputing the hashes and comparing.

```powershell
Get-FileHash -Algorithm SHA256 dist\phase6c\release\Teikningayfirferd-Setup-0.6.12-x64.exe
Get-Content dist\phase6c\release\build-manifest-0.6.12.json
```

### Installer properties (Installed DEV)

- NSIS `installMode = "currentUser"` → **no administrator rights required**.
- Start-menu folder `Teikningayfirferð`; installer language Icelandic.
- The Python engine is bundled under `engine/` inside the app.
- WebView2 auto-install is skipped (`webviewInstallMode = "skip"`).

## Preserving existing installed data

The installer writes the application under the user profile and the engine
writes its own data under `%LOCALAPPDATA%\Teikningayfirferd`. Installing a new
version must **not** touch that data root. Before/after an upgrade, compare the
file count and `projects.json` hash:

```powershell
(Get-ChildItem -Recurse -File "$env:LOCALAPPDATA\Teikningayfirferd").Count
Get-FileHash "$env:LOCALAPPDATA\Teikningayfirferd\projects.json"
```

## Handling Windows path-length constraints

The release script keeps artifacts in ASCII, short directories
(`%USERPROFILE%\Build\...`) precisely to stay well below `MAX_PATH` and to avoid
the GNU tools' non-ASCII path bug. If you build elsewhere, keep the paths ASCII
and short.

## Troubleshooting

- `error calling dlltool: program not found` → MinGW `bin` is not on `PATH`
  (`$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"`).
- GNU tools fail on the Icelandic path → build under `%USERPROFILE%\Build`.
- "release already exists" → use a new `-Version`; releases are immutable.

## Pending: DEMO21 follow-up amplification remediation

A source-only follow-up eligibility correction is present but **has not been
released**: no Installed DEV NSIS build has been produced for it, and the
installed 0.6.12 binary is unchanged. Building it requires an independent
adversarial review first (`AGENTS.md`); then follow the immutable-release
procedure above with a **new** version and verify the installed Windows GUI. This
section must be replaced by the concrete release entry when that build is made.