# BUILD

Reproducible instructions for building Teikningayfirferð from source and for
producing a versioned **Installed DEV** release. Commands are the actual
repository scripts; do not invent alternates.

> **Permanent product/channel policy.** The production application is
> **Teikningayfirferð**, normally versioned and professionally packaged. `BETA`,
> `PILOT`, `RC` and `Qualification` are internal testing channels only. An
> internal qualification candidate (for example the CR34 `Teikningayfirferð DEV`
> installer) must never be relabelled, renamed, installed over production or
> published as a release. A production release requires a clean release-channel
> build with a new immutable version and separate owner approval. See
> `RELEASING.md` and `CONSTRUCTION_REVIEW_34_ACCEPTANCE.md`.

### CR34-R1 packaging determinism closeout (2026-11-11)

The authoritative CR34 build failed twice in the Tauri/NSIS bundling step after a
successful Rust release compile and succeeded on the third attempt; the failed
attempts' diagnostics were not retained. No crash event, partial final artifact,
publish journal or stale setup remains, and the final bundle directory contains
exactly one setup. Packaging repeatability is **NOT PROVEN**. Do not claim
determinism from the single successful build. Any additional build requires
explicit owner authorization and a new qualification id; two clean same-source
builds must be compared by engine, main-executable and installer SHA-256 before a
determinism claim. Do not disable a guard or use `-ValidateOnly` as a build. See
`CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`.

## Distribution modes (read this first)

The project has three buildable channels (`release`, `qualification`, `pilot`)
and four runtime *distributions* (`portable`, `installed`, `installed-dev`,
`installed-pilot`). They use the **same freshly frozen Python engine** but keep
**separate per-user data roots**, so one can never overwrite the other's data.

| Mode | Produced by | Artifact | Data root |
|---|---|---|---|
| **SOURCE DEV** | `npm run dev` / `cargo tauri dev` in `desktop/` | none (runs from source) | source tree |
| **INSTALLED DEV** | `./build_release.ps1 -Mode installed` | `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe` | `%LOCALAPPDATA%\Teikningayfirferd` |
| **DEV QUALIFICATION INSTALLED** | `./build_release.ps1 -Mode installed -Channel qualification -QualificationId <id>` | `dist/qualification/<id>/Teikningayfirferd-Setup-<ver>-qual-<id>-x64.exe` | `%LOCALAPPDATA%\Teikningayfirferd-DEV` |
| **PILOT INSTALLED** | `./build_release.ps1 -Mode installed -Channel pilot -QualificationId <id>` | `dist/pilot/<id>/Teikningayfirferd-Pilot-Setup-<ver>-pilot-<id>-x64.exe` | `%LOCALAPPDATA%\Teikningayfirferd-PILOT` |
| **SELF-CONTAINED OFFLINE TEST** | `./build_release.ps1 -Mode installed -Version <ver> -OfflineWebView2` | `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe` (bundled WebView2) | `%LOCALAPPDATA%\Teikningayfirferd` |
| **FUTURE USER DISTRIBUTION** | **not built / not available** | — | — |

> The **DEV QUALIFICATION INSTALLED** build installs side-by-side with the
> release application under its own identity (product `Teikningayfirferð DEV`,
> identifier `is.bimreview.teikningar.dev`, install dir
> `%LOCALAPPDATA%\Teikningayfirferð DEV`, WebView2 profile
> `%LOCALAPPDATA%\is.bimreview.teikningar.dev`) and its own data root. It never
> overwrites, upgrades, uninstalls, registers in place or otherwise modifies the
> release application or its data. See "Side-by-side DEV qualification
> installation" below.

> The **PILOT INSTALLED** build is the separately identified technical-drafter
> application (product `Teikningayfirferð PILOT`, identifier
> `is.bimreview.teikningar.pilot`, install dir
> `%LOCALAPPDATA%\Teikningayfirferð PILOT`, WebView2 profile
> `%LOCALAPPDATA%\is.bimreview.teikningar.pilot`, data root
> `%LOCALAPPDATA%\Teikningayfirferd-PILOT`, executable
> `TeikningayfirferdPILOT.exe`). It installs and uninstalls side-by-side without
> touching the release or DEV identity, and its packaging gate refuses any
> product-name, identifier, executable-name, start-menu or install-mode
> collision. See `PILOT_6_ISOLATION_VERIFICATION.md`.

> A production installer **does exist** and is the normal release-channel
> artifact: **0.10.1 is installed** (2026-11-17, over 0.10.0; see "Verified production build
> 0.10.1" below), and 0.10.0, 0.9.7 and earlier were also built from clean source (see
> "Verified production build 0.9.7" below for the procedure). The portable
> ZIP mode (`-Mode portable`) is not a user release.
>
> The **SELF-CONTAINED OFFLINE TEST** build is a private packaging variant, not a
> commercial distribution. It uses the normal release identity and therefore
> **must not be installed on the development computer while MAIN is installed**;
> qualify it only in a clean Windows VM or on the intended second computer. It is
> the only mode that bundles WebView2 and is suitable for a machine with no
> WebView2 runtime and no network.

## Windows developer setup

Required tools:

- **Python 3.12** with the engine requirements
  (`pip install -r bim_review_engine/requirements.txt`: PyMuPDF, NumPy,
  Shapely 2.2/GEOS) and `PyInstaller` (for freezing).
- **Node.js** (v20+) and **npm**.
- **Rust** with the **GNU** target `x86_64-pc-windows-gnu` (MSVC is never used).
- **MinGW-w64 GCC** (`x86_64-w64-mingw32-gcc`, `dlltool.exe`). Install MSYS2 and
  use `C:\msys64\mingw64\bin`.
- **Tauri CLI** (`cargo tauri` or the `@tauri-apps/cli` dev dependency).
- **NSIS** (bundled by the Tauri CLI) — only needed for the installer.

The frozen engine now also bundles NumPy and Shapely 2.2/GEOS 3.14. The
PyInstaller spec collects the Shapely extension and GEOS DLLs and no longer
excludes NumPy. Redistribution obligations are recorded in
`THIRD_PARTY_NOTICES.md`; a release must include the applicable licence texts.

### Grounded review assistant packaging gate

A freeze includes `bim_engine/review_assistant.py` and the bridge
`review-assistant`/`review-assistant-info` commands. After staging,
`build_release.ps1` runs `bim_bridge.exe review-assistant-info` against the
staged engine and refuses the build unless it reports
`capabilities.review_assistant=true`, `capabilities.selected_record_context=true`
and 17 published question intents. This prevents a stale engine from being
packaged with a UI that advertises **Spyrja um yfirferðina** or the optional
selected-record context. The desktop probe is cached; at runtime an unsupported
engine disables the assistant form and shows an explicit unavailable message
instead of falling back to a provider. See
`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md` and
`CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`.

### Offline OCR packaging (qualification only; not a release)

The offline OCR foundation and the native/OCR fusion path are experimental. They
are **not** installed by `requirements.txt`, are not imported by the normal
native pipeline, and are **not** part of a normal frozen engine. Isolated
OCR/fusion tests use `.venv-ocr`:

```powershell
cd bim_review_engine
python -m venv .venv-ocr
.venv-ocr\Scripts\python -m pip install -r requirements-ocr.txt pytest pyinstaller==6.22.3
.venv-ocr\Scripts\python -m pytest tests\test_ocr_policy.py tests\test_ocr_engine.py tests\test_ocr_storage.py tests\test_ocr_qualification.py tests\test_ocr_fusion.py tests\test_ocr_integration.py tests\test_ocr_remediation.py tests\test_stage3_remediation_2026_10_23.py tests\test_stage3_closure_2026_10_23.py -q
# Real local OCR acceptance (real RapidOCR/ONNX models, network blocked):
.venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -q
.venv-ocr\Scripts\python -m bim_engine.ocr_qualification --workdir $env:TEMP\ocr-stage1 --json
# Synthetic cold/warm, rotation/skew and fusion measurements:
.venv-ocr\Scripts\python tools\benchmark_stage3_remediation.py
```

`pyproject.toml`'s `[project.optional-dependencies].ocr` mirrors
`requirements-ocr.txt` (the qualification lock). Installing the extra or the
lock file into an isolated environment is equivalent; neither is part of the
default build.

#### Explicit frozen OCR qualification build

`build_release.ps1` has three explicit, bounded switches:

- **`-QualificationOcr`** sets `BIM_OCR_PACKAGING=1` for the PyInstaller spec,
  refuses dependency drift from `requirements-ocr.txt`, collects the RapidOCR
  runtime, ONNX Runtime CPU binaries, OpenCV, Pillow and the three verified
  ONNX models, and writes the OCR qualification marker **only into the staged
  engine**. It is never implied by a normal build and is refused outside
  `-Channel qualification` or `-Channel pilot`.
- **`-ReleaseOcr`** is the distinct release-channel authority for the same
  approved payload. It is valid only with `-Channel release` and `-Mode
  installed`; it writes the marker with the `-ReleaseOcr` build switch. A
  release OCR build is still subject to the clean-source gate, the compiled
  model-approval record, the staged-executable binding and the staged tree hash.
  It cannot be combined with `-QualificationOcr`, and a release without this
  switch remains native-only.
- **`-FreezeOnly`** stops after the fresh freeze, staging, integrity checks and
  optional marker write. It builds no desktop application and no installer.
  This is the isolated engine-packaging/qualification path.

```powershell
# Isolated frozen offline-OCR engine (no application, no installer):
$env:PATH = "<repo>\.venv-ocr\Scripts;$env:PATH"
.\build_release.ps1 -Mode portable -Channel qualification `
    -QualificationId <fresh-id> -QualificationOcr -FreezeOnly

# Release-channel qualified installer:
.\build_release.ps1 -Mode installed -Channel release -Version 0.8.0 `
    -OfflineWebView2 -ReleaseOcr
```

The OCR build must use a freeze environment that exactly matches
`requirements-ocr.txt`; the spec fails closed for a missing package, version
drift, a missing or hash-mismatched model, a missing model licence/notice, or a
`QUALIFICATION_AUTHORIZED` marker accidentally present in the source tree.
`PIL` is required and is not excluded in the OCR branch; `pytesseract` remains
excluded. Only the ONNX Runtime CPU backend is collected; no GPU, Paddle,
OpenVINO, TensorRT or Tesseract dependency is added.

A qualified frozen engine may load only the bundled approved `ocr_models`
directory. `--ocr-model-dir` is a source-development feature; in a frozen build
an override is accepted only when it is an absolute canonical path resolving to
the bundled directory (no `..`, symlink, junction or alias) and is otherwise
refused before OCR construction (`ocr_qualification_model_dir_unapproved` or
`ocr_qualification_path_escape`). See
`INSTALLER_PHASE1S_MODEL_DIRECTORY_CORRECTION.md`.

Every freeze asserts **Python 3.12.10** and **PyInstaller 6.22.3** before
building; an OCR freeze additionally requires **pyinstaller-hooks-contrib
2026.9**. The spec asserts every package pin in `requirements-ocr.txt`. The
same-toolchain freeze remains reproducible under `SOURCE_DATE_EPOCH` and
`PYTHONHASHSEED=0`.

The marker is written after staging, so the fresh freeze tree and the staged
tree are hashed separately and the frozen payload is verified again before the
marker is written. The marker schema is **1.1.0** and the runtime does **not**
trust it by filename. `bim_engine/ocr_trust.py` validates:

1. the marker is a non-empty JSON object with the expected kind, version and
   one of the two explicit build switches (`-QualificationOcr` or
   `-ReleaseOcr`);
2. its manifest id, composite model SHA-256, engine/runtime versions, CPU
   execution provider, per-model identities/digests/sizes and
   `engine_executable_sha256` match the **source-controlled compiled approval
   record** in `bim_engine/ocr_model_approval.py`;
3. the bundled `manifest.json`, actual model bytes and sizes, licence/notice
   contents and the exact model-directory allowlist match that approval record;
4. the marker belongs to the actual `bim_bridge.exe` and no model path is
   absolute, traversing, a symbolic link or a junction.

An empty, truncated, malformed, forged, substituted, extra-resource or
link-escaped payload is refused. OCR remains unavailable, native analysis
remains valid, coverage records the explicit qualification limitation, and no
provider fallback occurs. The marker's digest is an integrity/accidental-
substitution guard, not a cryptographic signature; the compiled approval record
is the in-application trust anchor, and an attacker who can replace the engine
code is outside this threat model (see
`INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md`).

A normal build explicitly excludes `rapidocr`, `onnxruntime`, `cv2`, `PIL`,
`pyclipper`, `omegaconf`, YAML and the other OCR-only packages in the spec's
`excludes`, and the spec asserts the collected TOC contains no OCR runtime,
model or configuration resource. After staging, `Assert-NativeOnlyFrozenEngine`
scans the actual frozen tree for the marker, `ocr_models`, ONNX files, OCR
runtime packages/binaries and OCR configuration; any hit fails the build. The
native-only property therefore does not depend on the freeze interpreter's
installed packages. The native engine keeps NumPy, PyMuPDF, Shapely/GEOS and all
other legitimate non-OCR dependencies.

The desktop bridge strips both OCR variables from a frozen process, and the Rust
sidecar launcher removes them for installed distributions. Ambient environment
variables alone cannot authorize frozen OCR.

`requirements-ocr.txt` pins RapidOCR 3.10.0, ONNX Runtime 1.31.0, OpenCV,
Pillow, NumPy and the supporting Python packages. The three ONNX models are
vendored in `bim_review_engine/bim_engine/ocr_models/models/` with a versioned
manifest and SHA-256 verification. Do not add PaddleOCR or Tesseract.

The Phase 1 frozen packaging/inference evidence is in
`INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md`; the Phase 1-R authorization and
native-isolation correction is in
`INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md` with
`snapshots/installer_phase1r/`. Packaging success is not a release: independent
adversarial review, a clean-machine offline first run and installed-GUI
acceptance remain required, and this slice builds no installer.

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
| **Release artifacts** | `<repo>\dist\phase6c\release\` | installed 0.10.1 installer, rollback installers 0.10.0 and 0.9.7 (a project migrated by 0.10.1 cannot be opened by 0.10.0), retained older rollback artifacts + all `build-manifest-<ver>.json` records |
| **Qualification artifacts** | `<repo>\dist\qualification\<qualification-id>\` | development-channel installer + `build-manifest-qual-<id>.json` + `SHA256SUMS.txt`; historical records are archived, not kept as active output |
| **Pilot artifacts** | `<repo>\dist\pilot\<pilot-id>\` | isolated technical-drafter installer + `build-manifest-pilot-<id>.json` + `SHA256SUMS.txt`; never a release asset |
| **Qualification / pilot evidence** | `<repo>\snapshots\` | immutable, versioned |
| **Historical archive** | `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06` | local-only; **never** publish |

The stale, similarly named sibling folders that used to exist beside the
repository were removed or archived on 2026-11-06 (see
`PROJECT_WORKSPACE_CLEANUP_REPORT.md`). The guard still refuses the historical
stale leaf names, any directory that is not a git repository, and a tree whose
git toplevel differs from the build root. Do not recreate sibling project
copies; use `clean_dev_workspace.ps1` for regenerable outputs.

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
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\offline_installer.tests.ps1
```

## Build channels: release, qualification and pilot

A build belongs to exactly one **channel** (`-Channel`). The three channels are
isolated by output namespace and by identity.

| | release (default) | qualification | pilot |
|---|---|---|---|
| Purpose | immutable production release | development qualification | isolated technical-drafter pilot |
| Identity | the semantic version | a validated qualification id | a validated pilot id |
| Output | `<repo>\dist\phase6c\release\` (+ `portable\`) | `<repo>\dist\qualification\<id>\` | `<repo>\dist\pilot\<id>\` |
| Installer name | `Teikningayfirferd-Setup-<ver>-x64.exe` | `Teikningayfirferd-Setup-<ver>-qual-<id>-x64.exe` | `Teikningayfirferd-Pilot-Setup-<ver>-pilot-<id>-x64.exe` |
| Manifest | `build-manifest-<ver>.json` | `build-manifest-qual-<id>.json` | `build-manifest-pilot-<id>.json` |
| Checksums | — | `SHA256SUMS.txt` | `SHA256SUMS.txt` |
| Duplicate identity | refuse a published version | refuse a used qualification id | refuse a used pilot id |
| Version stamp | optional (`-Version`) | never (committed version used unchanged) | never (committed version used unchanged) |
| Tag / publication | by the release procedure | **never** | **never** |

The pilot channel is installed mode only. It validates a distinct product,
identifier, executable, start-menu folder, per-user install directory, data root
and WebView2 profile before building, and refuses collisions with the release or
DEV identity. Its source tree must be clean, like a release.

**Development qualification is not production release publication.** A
qualification build must have a traceable build identity without forcing an
artificial application-version change or consuming an immutable release number.

### Release source cleanliness (fail-closed)

A `-Channel release` build refuses to start when the working tree contains any
modified, staged or untracked file. The manifest's `source_commit` would
otherwise describe bytes the installer does not contain. This gate is not
bypassable from the command line; use `-Channel qualification` for an explicitly
designated development build from a dirty tree.

After the build, the script restores the deliberately version-stamped files
(`tauri.conf.json`, `Cargo.toml`, `package.json`), re-reads the repository, and
refuses to publish if `HEAD` moved or if the release tree is dirty again. This
closes the window in which a source edit could land after the manifest was
generated. `-ValidateOnly` constructs and publishes nothing, so it may inspect a
dirty tree; it never produces a release artifact.

A qualification build is produced with:

```powershell
./build_release.ps1 -Mode installed -Channel qualification -QualificationId <id>
# Isolated technical-drafter pilot (clean tree; per-user NSIS):
./build_release.ps1 -Mode installed -Channel pilot -QualificationId <id>
```

- If `-QualificationId` is omitted, an id is derived from the UTC time and the
  source commit (`qual-<timestamp>-<shortsha>`).
- A qualification id must be a safe single path component: 1–64 characters of
  letters, digits, `.`, `-` and `_`, beginning and ending with a letter or digit.
  Path separators, traversal (`..`), surrounding whitespace, non-ASCII and
  reserved Windows device names are refused before anything is written.
- A **duplicate** qualification id fails closed: the existing qualification is
  never overwritten.
- `-Version` is refused with the qualification channel. The committed
  application version (`tauri.conf.json`) is used unchanged; the internal package
  version (NSIS metadata, install identity) and the qualification identity are
  **separate**. The artifact filename and the manifest make the qualification
  visible; the qualification identity is never disguised as a fabricated release
  version.
- Qualification artifacts are never written to `dist\phase6c\release\`, never
  tagged, and never published as a release.

Every qualification build writes `<repo>\dist\qualification\<id>\` containing
the installer, the manifest, `SHA256SUMS.txt`, and — inside the manifest — the
toolchain provenance. `dist/` is git-ignored: qualification artifacts are local
development output, not source.

### Pre-flight: `-ValidateOnly`

`-ValidateOnly` runs the source-root guard, toolchain validation and the
identity/duplicate checks, then writes the resolved plan (the would-be manifest
with `null` build-time hashes) to `-PlanPath` (or the output stream) and exits
**without** stamping a version or building anything. Use it to confirm a
qualification id is fresh and the output namespace is correct before a long
build; it is also the non-destructive interface the packaging tests exercise. An
already-used identity fails closed exactly as a real build would.

## Self-contained offline installer (`-OfflineWebView2`)

The ordinary installer configurations use `webviewInstallMode = "skip"` and
assume WebView2 is already present (the development and qualification model).
That is **not** sufficient for a second computer with no runtime and no network.

`-OfflineWebView2` merges
`desktop/src-tauri/tauri.webview2-offline.conf.json` over the channel installer
config with a second `tauri build --config` argument (Tauri applies repeated
configs in order). The overlay is deliberately narrow: it may set only
`bundle.windows.webviewInstallMode = { type: "offlineInstaller", silent: true }`.
`Assert-OfflineWebView2Config` fails closed if the overlay is missing, selects
`downloadBootstrapper`, `embedBootstrapper` or `skip`, is not silent, or tries to
set any identity, executable or other bundle setting.

```powershell
# Private test build for a second computer (new immutable version).
./build_release.ps1 -Mode installed -Version 0.7.7 -OfflineWebView2

# Optional side-by-side local test build (DEV identity, disposable data root).
./build_release.ps1 -Mode installed -Channel qualification -QualificationId <fresh-id> -OfflineWebView2
```

Tauri downloads Microsoft's complete WebView2 Evergreen **Standalone Installer**
at build time and embeds it in the NSIS setup; the target machine does not
download it. The build then reads the generated `installer.nsi` and requires:

- `INSTALLWEBVIEW2MODE "offlineInstaller"`;
- a non-empty `WEBVIEW2INSTALLERPATH` that exists and has a product version;
- a final setup larger than 100 MB (the embedded runtime is about 214 MB).

The manifest gains a `webview2` object with the mode, overlay, the **source
installer** name/version/bytes/SHA-256, its Authenticode status and signer, and
the **embedded** oname/path. The source installer's `1.3.x` version is Microsoft's
Edge Update wrapper, **not** the WebView2 runtime version; the contained runtime
version must be established by extraction or post-install inspection and is
recorded as Phase evidence, not inferred from the wrapper. This is build
evidence, not a substitute for a clean-machine install test. No installer is
built or installed by `-ValidateOnly` or by the offline packaging tests.

## Frozen offline OCR packaging (Phase 1-R implemented; qualification only)

The earlier "NOT BUILT" checklist is superseded by the explicit
`-QualificationOcr` / `-FreezeOnly` path described above. Current facts:

1. **Dependencies.** The OCR freeze environment must match
   `requirements-ocr.txt` exactly. The spec refuses drift and still excludes
   PaddleOCR and Tesseract. Python 3.12.10 and PyInstaller 6.22.3 are asserted
   for every freeze; an OCR freeze also requires hooks-contrib 2026.9.
2. **Native-only spec boundary.** When `BIM_OCR_PACKAGING` is off, the spec
   explicitly excludes RapidOCR, ONNX Runtime, OpenCV (`cv2`), Pillow (`PIL`),
   pyclipper, omegaconf, YAML and the other OCR-only packages, and it asserts the
   collected TOC contains no OCR runtime/model/configuration resource. After
   staging, `Assert-NativeOnlyFrozenEngine` re-checks the actual frozen tree.
   A build from an OCR-enabled interpreter is therefore still native-only.
3. **OCR spec.** The OCR branch keeps `pytesseract` excluded, collects the
   RapidOCR runtime, ONNX Runtime CPU binaries, OpenCV, Pillow and YAML
   configuration, and bundles `bim_engine/ocr_models/` (three ONNX files,
   `manifest.json`, licence and notice) under the frozen package path.
   `upx=False` is unchanged.
4. **Strict qualification.** The runtime consumes marker schema **1.1.0** only
   through `bim_engine/ocr_trust.py`, which binds the marker, bundled manifest,
   actual model bytes/sizes, licence/notice, allowlist, CPU engine/runtime
   identity and the staged `bim_bridge.exe` to the compiled approval record in
   `bim_engine/ocr_model_approval.py`. Empty/forged/substituted/extra-resource/
   link-escaped payloads are refused. See "Explicit frozen OCR qualification
   build" above.
5. **Offline first-run.** Real frozen inference was exercised with the network
   canary and fake ambient provider credentials; the model files are local and
   the engine never downloads. A missing or hash-mismatched model produces an
   explicit qualification limitation, leaves native analysis valid, and never
   falls back to a provider.
6. **Size.** The measured frozen OCR engine is **128 files / 303,490,556 bytes
   uncompressed** for the Phase 1-R tree (about 289 MB). Native-only trees are
   **78 files / 97,469,968 bytes** (default interpreter) and **79 files /
   97,601,306 bytes** (OCR interpreter; the difference is the installed NumPy
   patch openblas payload). No installer was built, so compressed installer
   growth and clean-machine timings are **not measured** in this slice.
7. **Schema.** Schema **v18** is unchanged; this packaging slice adds no
   migration and does not modify installed data.
8. **Acceptance.** Independent adversarial review, a new version, annotated tag,
   installer SHA-256 traceability, Defender scan, clean-machine offline first-run
   and installed-GUI acceptance remain required. The accepted 0.7.9 installer
   must not be rebuilt or replaced. Phase 1-R is an implementer acceptance
   candidate, not a release.

## Side-by-side DEV qualification installation

A `-Channel qualification -Mode installed` build produces an **installation
isolation** variant: the same application, built with a distinct **installation
identity** and a distinct **runtime data root**, so it can be installed and
tested beside the release application on the same Windows workstation without
overwriting, uninstalling, upgrading, reading, importing or modifying the
release application's files and data.

Installation identity, application data and build identity are three distinct
concerns and are protected independently:

| Concern | release | DEV qualification |
|---|---|---|
| Tauri `productName` / display name | `Teikningayfirferð` | `Teikningayfirferð DEV` |
| Tauri `identifier` | `is.bimreview.teikningar` | `is.bimreview.teikningar.dev` |
| Executable / process identity (`mainBinaryName`) | `Teikningayfirferd` | `TeikningayfirferdDEV` |
| NSIS install directory (currentUser) | `%LOCALAPPDATA%\Teikningayfirferð` | `%LOCALAPPDATA%\Teikningayfirferð DEV` |
| Uninstall entry | `HKCU\…\Uninstall\Teikningayfirferð` | `HKCU\…\Uninstall\Teikningayfirferð DEV` |
| Manufacturer product key | `HKCU\Software\BIM Drawing Analysis\Teikningayfirferð` | `…\Teikningayfirferð DEV` |
| Start-menu folder | `Teikningayfirferð` | `Teikningayfirferð DEV` |
| WebView2 profile | `%LOCALAPPDATA%\is.bimreview.teikningar` | `%LOCALAPPDATA%\is.bimreview.teikningar.dev` |
| Tauri app-data directory | `%APPDATA%\is.bimreview.teikningar` | `%APPDATA%\is.bimreview.teikningar.dev` |
| **Mutable data root** | `%LOCALAPPDATA%\Teikningayfirferd` | `%LOCALAPPDATA%\Teikningayfirferd-DEV` |
| Downgrade policy | (Tauri default) | `bundle.windows.allowDowngrades = false` |

Why the executable/process identity is part of the isolation: the Tauri NSIS
template's running-application check matches a process by **executable name
only** (`nsis_tauri_utils::FindProcessCurrentUser` / `KillProcessCurrentUser
"${MAINBINARYNAME}.exe"`), *independently* of the uninstall registry key. If the
DEV installer reused the release executable name it would detect the running
release application and, in silent/passive mode, **force-terminate** it (in
interactive mode it would prompt to close it). The DEV build therefore has its
own `mainBinaryName` (`TeikningayfirferdDEV`), so `CheckIfAppIsRunning` targets
only the DEV process; the release installer still targets `Teikningayfirferd.exe`.
`Assert-InstallationIsolation` fails closed unless the DEV executable name is
present, a safe file-name token and distinct (case-insensitively) from the
release executable name. This separation is verified offline - from the
configuration, the packaging assertions and the generated-NSIS template
contract; installing or uninstalling an actual DEV variant (on disposable data
only) is a separate, explicitly authorized step.

The identity is **stable between qualification builds**: the qualification id
identifies the individual artifact, not a new application family, so successive
DEV builds upgrade *each other* (and refuse a downgrade) rather than creating
duplicate installations.

The mutable data root is chosen at **build time** by the `dev-qualification`
Cargo feature (selected by `desktop/src-tauri/tauri.qualification.conf.json`), so
it is a compile-time constant that a runtime environment variable cannot change
(`desktop/src-tauri/src/paths.rs`). The DEV build:

- resolves its app root to `%LOCALAPPDATA%\Teikningayfirferd-DEV`;
- never falls back to the release root when its root is missing or empty;
- never imports or copies production projects, settings or credentials (its
  legacy-import namespace is its own identifier, and a legacy directory that
  resolves into another distribution's root is refused);
- refuses to start unless its compiled-in distribution matches the application
  identifier it was packaged with (a mis-packaged build fails closed); this
  check runs at the very start of the application's `run()`, before the Tauri builder — before any
  WebView2/WebView runtime or filesystem initialization — because
  `tauri::Builder::build`/`run` creates the webview runtime and builds the
  configured windows/webviews (which create the WebView2 environment) before it
  invokes the Tauri `setup` hook;
- refuses a `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` override that resolves into
  another distribution's root (including through a junction/symlink alias, a
  case difference or a trailing-dot spelling).

The only cross-distribution access is the user-selected, copies-only migration
(`migrate_project`): it reads a source engine data directory and writes a new
copy into this distribution's root, and never modifies the source.

The release identity and the ordinary release build are **unchanged**. The
identity separation is asserted offline, before anything is built, by
`Assert-InstallationIsolation` (`desktop/packaging/qualification.ps1`): a
qualification installer that reuses the release product name, identifier or
start-menu folder, that omits the `dev-qualification` feature, or that has
`allowDowngrades = true` is refused.

> **No installer is built or installed by the offline verification described
> here.** The qualification channel writes only under
> `dist/qualification/<id>/` (git-ignored).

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
   `desktop/src-tauri/engine/`. The freeze sets `SOURCE_DATE_EPOCH` to the source
   commit time and `PYTHONHASHSEED=0`, so the same source and dependency set
   produce the same freeze tree and `bim_bridge.exe` SHA-256. The staged tree is
   verified **byte-identical** to the fresh freeze (tree SHA-256), and the engine
   `bim_bridge.exe` SHA-256 is captured. With `-QualificationOcr`, the spec
   collects the pinned OCR runtime/models, the staged payload is verified again,
   and the qualification marker is written **after** the fresh-freeze comparison;
   the staged tree is then re-hashed. With `-FreezeOnly`, the script stops here
   and builds no desktop application or installer.
5. **Tauri build** — for `x86_64-pc-windows-gnu` with
   `CARGO_TARGET_X86_64_PC_WINDOWS_GNU_LINKER=x86_64-w64-mingw32-gcc`; for the
   installed mode it adds `--config src-tauri/tauri.installer.conf.json`. With
   `-OfflineWebView2`, a second `--config
   src-tauri/tauri.webview2-offline.conf.json` is applied last; after the Tauri
   build the generated NSIS mode and embedded runtime path are verified before
   publication.
6. **Artifact verification** — exactly one NSIS setup must be produced and its
   name must equal `<ProductName>_<version>_x64-setup.exe`.
7. **Atomic publication** — build/verify in a staging directory, write a publish
   journal, then promote the installer **and** its `build-manifest-<ver>.json`.
   An interrupted publication is recovered or cleaned on the next run; a
   completed release is never overwritten.

Outputs:

- `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe`
- `dist/phase6c/release/build-manifest-<ver>.json`

A `-Channel qualification` build produces the same kind of installer but writes
it (with its manifest and `SHA256SUMS.txt`) under
`dist/qualification/<qualification-id>/` and never advances the version; see
"Build channels" above.

### Verified production build 0.10.1 (2026-11-17; the current installed release)

Same procedure as 0.9.7 below, run from clean commit `cf350ae03e94ade83cca18d2ce42264e660de8f8`
(tag `v0.10.1`, created after the build with the installer hash in its message). Before the build:
`-ValidateOnly` passed, Rust `cargo test` (193 + 3) and the four packaging guards passed, and the
isolated engine suite was 338 files / 5,564 passed / 0 failed. Run it with
`PATH = C:\msys64\mingw64\bin;<repo>\.venv-ocr\Scripts`, log to a file, one bundling process at a
time (freeze to installer took roughly 11 minutes by the manifest timestamps):

```powershell
.\build_release.ps1 -Mode installed -Channel release -Version 0.10.1 `
    -OfflineWebView2 -ReleaseOcr
```

| Artifact | Value |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.10.1-x64.exe` |
| Bytes | 348,548,850 |
| Installer SHA-256 | `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044` |
| Manifest SHA-256 | `457D633E9153000B43FFCE4E3E1E517B55B4B9983CF820237B46D5C8BF437543` |
| Main executable SHA-256 | `70EA11FD54D78AD4E44F1D6CBBEB0561C90F16153D1819C2805A55CC04F12672` |
| Frozen engine | 129 files, `bim_bridge.exe` `ABC55350…35BF1`, tree `f0954f1e…137f61` |
| Source commit | `cf350ae`, `source_dirty=false`, `source_override=false` |
| OCR / WebView2 | `-ReleaseOcr` approved payload (`ppocrv6-small-onnx-rapidocr-3.10.0`); offline WebView2 `1.3.315.17` |

The build restored the stamped version files (the tree stayed clean). The installer was installed over
0.10.0 on 2026-11-17 and copied to the drafter's USB drive; see `OWNER_INSTALL_0101_ACCEPTANCE.md`.
The release exe refuses a fresh analysis outside the production data root, so a full-journey test of a
release build needs a qualification (DEV-identity) build or the source app.

### Verified production build 0.9.7 (2026-11-12)

This is the working, non-administrator release procedure actually used for
0.9.7, recorded so it can be repeated without the earlier CR34 investigation.
It requires no Hyper-V, VM, IT authorization or elevation.

Prerequisites (all already present on this workstation):

- `.venv-ocr` at the repository root (Python 3.12.10, PyInstaller 6.22.3,
  pyinstaller-hooks-contrib 2026.9, PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS
  3.14.1, NumPy 2.5.4 and the exact `requirements-ocr.txt` OCR pins). This is
  the freeze interpreter; the OCR packages are required for `-ReleaseOcr`.
- MinGW `C:\msys64\mingw64\bin` on `PATH` (provides `windres.exe`, `gcc` and
  `dlltool.exe` for the `x86_64-pc-windows-gnu` target).
- Node/npm, Cargo, the Tauri CLI and NSIS as listed under developer setup.

```powershell
# From the authoritative repository root, clean tree.
$env:PATH = "C:\msys64\mingw64\bin;$PWD\.venv-ocr\Scripts;" + $env:PATH
.\build_release.ps1 -Mode installed -Channel release -Version 0.9.7 `
    -OfflineWebView2 -ReleaseOcr
```

Notes proven by this build:

- `-OfflineWebView2` embeds Microsoft's signed Evergreen Standalone Installer;
  `-ReleaseOcr` bundles the approved three-model OCR payload and writes the
  release qualification marker. Both are bound into the manifest.
- The release-channel clean-tree gate requires every source change to be
  committed first. Build in the ASCII workspace (`%USERPROFILE%\Build\bim-pkg`,
  `%USERPROFILE%\Build\bim-target`); do not attempt to run GNU tools on the
  Icelandic repository path.
- Run **one** Tauri/NSIS bundling process at a time. Concurrent bundling can
  collide in the shared target/NSIS directories; do not start a second build
  while the first is freezing or bundling.
- Release and DEV identities come from the checked-in configuration and the
  channel overlays; do not hand-edit `tauri.conf.json` for a production build.
  The script stamps and restores the version itself.
- The installer is per-user NSIS (`currentUser`) and does not require
  administrator rights. It installs under the user profile and never writes the
  engine data root.
- Build/verify/atomically publish the installer and its manifest; the then-installed
  0.9.6 application and `%LOCALAPPDATA%\Teikningayfirferd` were not touched by the
  build. The owner subsequently installed this artifact over 0.9.6 on 2026-11-12
  (non-elevated per-user); see `OWNER_INSTALL_097_ACCEPTANCE.md`. See
  `RELEASING.md` for the 0.9.7 artifact hashes and delivery record.

Verified 0.9.7 result (the build this section documents):

| Artifact | Value |
|---|---|
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.7-x64.exe` |
| Bytes | 345,599,526 |
| Installer SHA-256 | `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527` |
| Manifest SHA-256 | `4B2531E7F21C3336C271A7E1C336147FBC8CF0B0982DD6AE734A9135B1078BA9` |
| Main executable SHA-256 | `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531` |
| Frozen engine | 129 files, `bim_bridge.exe` `3FB89CDD…`, tree `c827177e…` |
| Source commit | `943586d`, `source_dirty=false`, `source_override=false` |
| OCR / WebView2 | `-ReleaseOcr` approved payload; offline WebView2 `1.3.315.17` |

**Installed 2026-11-12.** The owner separately authorized the controlled
non-elevated per-user installation of this exact artifact over 0.9.6. The
installed application and engine match the hashes above; all 18 databases and
the full data root remained integrity-clean and byte-identical. Installation and
runtime verification are recorded in `OWNER_INSTALL_097_ACCEPTANCE.md` and
`snapshots/owner_install_097/`.

**Observed bundling failure and its resolution (recorded so it is not
re-investigated).** Two runs failed in the Tauri step after a successful release
compile with the generic message `failed to build app: failed to build app`, and
no installer was published. Running the same Tauri command directly showed the
real cause: the local Tauri NSIS directory contained mis-hashed files; the
bundler re-downloaded and hash-validated `nsis_tauri_utils-0.5.2.dll`, after
which the installer built successfully and the subsequent script run also
succeeded (same source, same engine hash). If this recurs, let the Tauri
bundler repair its NSIS cache once (network required for that repair), then
rerun; do not disable a guard or bypass the hash check. The warning
`Failed to add bundler type to the binary: __TAURI_BUNDLE_TYPE variable not found`
is a tauri-crate/CLI version warning and was present in the successful build; it
did not block the installer, and no updater plugin is used.

### Build manifest and integrity

The manifest records: product, mode, version, target triple, source root, source
commit and dirty flag (`source_root`/`source_commit`/`source_dirty`), build time,
installer bytes + SHA-256, main executable SHA-256 (the channel's binary —
`Teikningayfirferd.exe` for release, `TeikningayfirferdDEV.exe` for DEV
qualification), engine `bim_bridge.exe` SHA-256, engine tree SHA-256, and engine
file count. Verify any release by recomputing the hashes and comparing.

Both channels additionally record: `channel` (`release`/`qualification`),
`application_version`, `build_id`, `qualification_id` (`null` for release),
`target_arch`, `source_canonical`, `source_real_root`,
`packaging_workflow_version`, `build_configuration` (mode, channel, target,
target arch, bundler, Tauri config), `installation` (product name, application
identifier and executable name — `main_binary_name` — the artifact installs as),
an optional `webview2` object for `-OfflineWebView2` builds (mode, overlay,
source installer name/version/bytes/SHA-256/signature, embedded oname), an
optional `ocr_qualification` object for `-QualificationOcr` or `-ReleaseOcr`
builds (marker version/path/SHA-256, build switch, channel, manifest id/version,
composite model SHA-256, engine/
runtime versions, execution provider, engine executable SHA-256, model files and
runtime binaries), an optional `native_isolation` object for a normal build
(files, bytes, checked package names, no marker/model payload), and `toolchain` —
the *actual* versions of the tools used (Python, PyInstaller, hooks-contrib,
PyMuPDF, Shapely/GEOS, Rust, Cargo, Rust target, Node, npm, Tauri CLI, NSIS,
MinGW/GNU). These appended keys are ignored by older readers.

The Python **engine freeze** is reproducible when the recorded
`SOURCE_DATE_EPOCH` (source commit time) and `PYTHONHASHSEED=0` are used: the
freeze tree and `bim_bridge.exe` SHA-256 are identical across repeated builds of
the same source and dependency set. The full installer remains **not**
byte-identical across machines because Tauri/NSIS metadata and timestamps
differ; no installer reproducibility is claimed.

```powershell
Get-FileHash -Algorithm SHA256 dist\phase6c\release\Teikningayfirferd-Setup-0.6.12-x64.exe
Get-Content dist\phase6c\release\build-manifest-0.6.12.json
```

### Installer properties (Installed DEV)

- NSIS `installMode = "currentUser"` → **no administrator rights required**.
- Start-menu folder `Teikningayfirferð`; installer language Icelandic.
- The Python engine is bundled under `engine/` inside the app.
- WebView2 auto-install is skipped in the ordinary installer configurations
  (`webviewInstallMode = "skip"`); those builds assume the runtime is present.
- `-OfflineWebView2` instead uses `offlineInstaller` with the bundled Microsoft
  Evergreen Standalone Installer (silent). The setup grows by roughly 214 MB and
  is designed to install with no WebView2 runtime and no network. The build
  records the source installer's name/version/bytes/SHA-256, Authenticode status
  and signer, and the embedded oname in the manifest. Whether the absent-runtime,
  no-network branch actually succeeds remains a clean-machine acceptance step.
- The private setup is **unsigned** unless the operator signs it. Windows
  SmartScreen may show a warning or require an explicit "Run anyway"; do not
  suppress or bypass it. The embedded Microsoft runtime is Authenticode-signed
  and the build refuses a non-valid signature on that payload.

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

## Retained non-release artifact: 0.6.13

`dist\phase6c\release\Teikningayfirferd-Setup-0.6.13-x64.exe` (28,538,992 bytes,
SHA-256 `03A11E85DE8FBDD04B5A45FD1B1559C1A6C62807A4B4BF68A09039C46AD8AF5B`) and
its `build-manifest-0.6.13.json` (SHA-256
`BB8B35AAF2AC7C7E72883CE06BFB0ADDEAAA5E5754683CF06D1806CA75952644`) were produced
during a **build qualification** on 2026-10-15 (source commit
`1c932f860e4f48c63f420d211fe8f07de3b9f786`).

- The installer binary passed the reported source, build, hashing and sidecar
  smoke checks.
- Its qualification was formally marked **FAILED** because the pre-correction
  workflow could only produce a unique installer by consuming a new
  production-style semantic version and writing into the immutable release
  namespace — the conflict the qualification channel above removes.
- It was **not installed**, it was **not approved** as a production release, and
  its NSIS payload was **not** independently extracted and verified.
- No annotated production release tag exists for `0.6.13`; none is created
  merely to make a release-documentation gate appear satisfied.

The files and their recorded SHA-256 hashes are preserved unchanged. A retention
or release-status decision for `0.6.13` is **pending operator approval**; nothing
here deletes, overwrites, renames or silently reclassifies it.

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