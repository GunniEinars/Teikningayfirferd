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

The manifest records: product, mode, version, target triple, build time,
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