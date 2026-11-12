# CONSTRUCTION REVIEW-34 — Source and build provenance

Date: 2026-11-11

> **CR34-R1 successor (2026-11-11).** The CR33/CR34 checkpoint figures are
> reconciled in `CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`: CR33
> payload 3,239/461,127,866; directory now 3,242/462,961,411; CR34 payload
> 3,120/156,913,552; directory 3,122/157,500,471. The statement below that
> "Nothing was written into the checkpoint" is corrected: CR34 wrote its additive
> `manifest-recheck-cr34.json` into the CR33 checkpoint; no CR33 payload file was
> modified. The 134 CR33-only files are the staged engine (129) and pytest cache
> (5), not source.

## Repository state

- Root: `C:/Users/goe/Build/Formatting/Yfirferð teikninga númera sniða`
- HEAD: `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
- Branch: `review/stage3-source-freeze-2026-10-23`
- The working tree is intentionally dirty: the accumulated CR1–CR33 work plus
  the CR34 source and documentation changes. HEAD alone does not represent the
  candidate.
- No commit, tag, push, reset, stash, discard or stage was performed.

## Immutable source snapshots

### Pre-change snapshot

`C:/Users/goe/Build/_archive/teikningayfirferd/cr34-source-preflight-20261111T195123Z`

- 3,106 files / 156,778,420 bytes
- Every copied file re-read and hashed: **0 missing, 0 SHA-256 mismatches**
- Generator: `snapshots/construction_review_34/tools/create_source_checkpoint.py`
- Excluded: `.git`, `.venv-ocr`, `desktop/node_modules`, `desktop/dist`,
  `desktop/src-tauri/target`, `desktop/src-tauri/engine` (staged), `dist`,
  `bim_review_engine/data`, cache directories and Python bytecode. Snapshot
  evidence `data/` directories are preserved.

### CR33 checkpoint re-verification

`C:/Users/goe/Build/_archive/teikningayfirferd/cr33-source-final-20261111T1915Z`

- Re-read read-only with the CR30 manifest tool: 3,241 files / 462,350,043
  bytes, **0 mismatches**; the two entries added relative to the original
  manifest are its own `manifest.json` and `manifest-verify.json`.
- Nothing was written into the checkpoint.

### Final post-change snapshot

Created after the CR34 source and documentation changes. The immutable copy path,
file count, byte count and verification result are recorded in
`snapshots/construction_review_34/final-checkpoint.json`. That evidence file is
created after the immutable copy and is therefore not itself inside it; every
production-relevant file is inside the copy.

## Runtime and dependency versions

| Component | Version |
|---|---|
| Windows | Windows 11, build 26200 |
| Python | 3.12.10 (`.venv-ocr` and system) |
| PyInstaller | 6.22.3 |
| pyinstaller-hooks-contrib | 2026.9 |
| PyMuPDF | 1.27.2.3 |
| Shapely / GEOS | 2.2.0 / 3.14.1 |
| NumPy | 2.5.4 |
| ONNX Runtime | 1.31.0 (`CPUExecutionProvider`) |
| RapidOCR | 3.10.0 |
| Rust / Cargo | 1.97.1 |
| MinGW-w64 GCC | 16.1.0 |
| Node / npm | 24.12.0 / 11.6.2 |
| Tauri CLI | 2.9.6 |
| NSIS | 3.11 |

## Application and schema identity

- Application version: `0.5.3` (committed version; a qualification build never
  consumes a release version).
- Engine version constant: `0.4.0`.
- Schema: v18.
- `INDEX_RULE_VERSION`: 2.9.19; `RULE_SET_VERSION`: 3.14.0;
  `CONTRACT_VERSION`: 1.60.0.
- OCR marker: `bim-ocr-qualification-authorization` 1.1.0.
- OCR manifest: `ppocrv6-small-onnx-rapidocr-3.10.0`.

## Frozen OCR model resources

| Key | File | Bytes | SHA-256 |
|---|---|---|---|
| cls | `models/ch_ppocr_mobile_v2.0_cls_mobile.onnx` | 585,532 | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` |
| det | `models/PP-OCRv6_det_small.onnx` | 9,929,594 | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` |
| rec | `models/PP-OCRv6_rec_small.onnx` | 21,234,383 | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` |

Composite model SHA-256:
`8300A3F662747D2DCE100146D5400AF50BC40FDB610B4499AF36758413F3D179`.

## Packaging configuration and expected identity

`build_release.ps1 -ValidateOnly` resolved:

- Channel: `qualification`; build id `qual-cr34-qual-01`
- Artifact dir: `dist/qualification/cr34-qual-01`
- Artifact: `Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe`
- Installer config: `src-tauri/tauri.qualification.conf.json`
- Product: `Teikningayfirferð DEV`
- Identifier: `is.bimreview.teikningar.dev`
- Executable/process identity: `TeikningayfirferdDEV.exe`
- Data root: `%LOCALAPPDATA%\Teikningayfirferd-DEV` (isolated)
- Start menu, WebView2 profile, install directory and uninstall registration:
  isolated from the release identity.
- `allowDowngrades=false`; per-user install mode.
- Offline WebView2 overlay: bundled runtime; silent.

The installation-identity guards refuse a product-name, identifier, executable,
start-menu, install-mode or downgrade collision with the release or pilot
identity. The guard suites pass.

## Frozen engine

- Engine files: 129
- `bim_bridge.exe` SHA-256:
  `FDCC3E8CC3DCA0C20A5F9F1780876B584C0410384C1CBBF65048CC16381BA270`
- Freeze-only staged tree SHA-256:
  `37aee6d39c698fbf854b5f4abb1bebd34549121a469f46a7c0b6918cb3b7f14e`
- Published-manifest engine tree SHA-256:
  `df92060c9128e628d07ce883ec7b63b85d4afbf557213ee14d806794a314210b`
  (the marker `created_at` timestamp differs between builds, so the tree hash
  changes while the engine executable and model payload do not).
- `doctor`: frozen=true, engine importable, PyMuPDF 1.27.2.3, Shapely
  2.2.0/GEOS 3.14.1.
- `ocr-status`: marker authorized, all three models verified, runtime
  `CPUExecutionProvider`, `manifest_loaded=true`, `models_verified=true`.
- Grounded assistant capability probe: 17 intents, version 1.3.18, context
  1.0.0.

## Published qualification artifact

- Path:
  `dist/qualification/cr34-qual-01/Teikningayfirferd-Setup-0.5.3-qual-cr34-qual-01-x64.exe`
- Bytes: **344,967,239**
- SHA-256: **`925DE29B931566466E3B388CC31675D7B04BADE55333059F72547884B06C6E6C`**
- Manifest SHA-256:
  `FCE606C8027E9335B4BE9B8B60E9D50846FEC3027D8E34BF2F018FE9E73CDF34`
- `SHA256SUMS.txt` SHA-256:
  `634A53EE6C3451E485DD638ED536C1140A9A72CAA6B031C868FA375D71358547`
- Authenticode: **NotSigned**; product/file version `Teikningayfirferð DEV`,
  `0.5.3`.
- Built at `2026-11-11T21:05:32Z` from source `dab60c9` with
  `source_dirty=true`, `source_canonical=true`.

### Build-attempt integrity

The authoritative packaging pipeline failed twice at the Tauri/NSIS bundling
stage without a diagnostic (the Rust release compile itself succeeded), then
succeeded on the third run. A separate verbose Tauri invocation also produced a
valid raw NSIS bundle. This is a **packaging-determinism risk**, not a
source-failure claim. The published artifact is the third, successful
authoritative output; its manifest and checksums are internally consistent with
the artifact hash.

## Known test failures and release limitations

- Two Verkís OCR identity tests fail deterministically under the current OCR
  identity-authority policy (`labelled_field`, `single_admitted_candidate`,
  `field_context`). They fail closed; they are not CR34 regressions.
- The Stage 3 real-OCR file exceeds the 600 s per-file test cap on large raster
  pages; a 150 s faulthandler capture shows the parent waiting in the bounded
  worker `read_response`, i.e. real bounded inference attempts, not an unbounded
  hang. A natural ONNX stall was not reproduced.
- The full isolated Python suite was not re-run; focused Rust, packaging, frozen
  OCR, CR29 and identity suites were.
- The installation gates in `CONSTRUCTION_REVIEW_34_ACCEPTANCE.md` are blocked
  by the absence of an isolated Windows environment.

## Source protection

- No reset, stash, discard, stage, commit, push, tag, package publication or
  installation.
- MAIN data root last modified 2026-11-03; PILOT data root 2026-11-08; both
  before this session. No MAIN/PILOT database was opened for mutation.
- All CR34 engine runs used disposable `%TEMP%\kilo\cr34` data directories.
- No authorized original drawing folder was copied into a new environment or
  modified.
