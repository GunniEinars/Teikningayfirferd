# RELEASING

Versioning and the release procedure for Teikningayfirferð. Build mechanics are in
`BUILD.md`; this document covers policy, integrity and acceptance evidence.
Source control, branching and installer-to-commit traceability are in
`GIT_WORKFLOW.md`.

## Product identity and channel policy (permanent)

Teikningayfirferð is the **professional production application**. `BETA`,
`PILOT`, `RC` and `Qualification` are internal development/testing designations
only and must never appear in a production release identity, installer metadata,
shortcut, window title, About text or user-facing version.

- The production installer uses the product name **Teikningayfirferð**, normal
  semantic versioning, professional metadata and the production application
  identifier. It is built on the release channel from clean source.
- Internal qualification/pilot candidates carry an explicit isolated identity
  and separate data root. They are never installed over the production
  application or its data.
- A successful internal qualification is not release authorization. The owner
  must separately approve the production release and installation.
- Never promote an internal candidate by renaming it or editing only its version
  string. Rebuild from clean source on the release channel with a new immutable
  version and repeat full acceptance.
- Preserve the installed production application and its data until that explicit
  approval.

The CR34 `Teikningayfirferð DEV` candidate is an internal qualification artifact,
not a production release. See `CONSTRUCTION_REVIEW_34_ACCEPTANCE.md`.

**CR34-R1 (2026-11-11).** The CR34 DEV candidate remains an internal
qualification artifact and is not installed. The production name is the correct
`Teikningayfirferð`; the only `Teikningayfirð` occurrence is a historical typo
warning. The candidate is intact and frozen OCR Job containment is verified, but
installed acceptance is blocked by the absence of an isolated disposable Windows
environment. A production release remains **NO-GO** until a clean release-channel
build with a new immutable version greater than 0.9.5, signing/vendor
determination and the isolated installed acceptance. See
`CONSTRUCTION_REVIEW_34_R1_FROZEN_CANDIDATE_CLOSEOUT.md`.

**Successor (2026-11-17): release record 0.10.1.** Built on the release channel from clean source
`cf350ae03e94ade83cca18d2ce42264e660de8f8` (tag `v0.10.1`, unsigned, `-OfflineWebView2 -ReleaseOcr`),
installer `Teikningayfirferd-Setup-0.10.1-x64.exe`, 348,548,850 bytes, SHA-256
`A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044`; installed by the owner's
authorisation on 2026-11-17 over 0.10.0 (verified pre-install backup, hashes equal to the manifest, live
data byte-identical after the install); USB copy to the drafter's drive `D:\Teikningayfirferð-0.10.1\`
SHA-256 verified, Defender custom scan clean. Installed acceptance on a disposable data copy passed
(16/16 projects, 18/18 databases upgraded to v19, English toggle). **Open before a general
distribution:** code signing/vendor determination, an isolated Windows acceptance environment, a fresh
analysis in the installed build (the release exe refuses analyses outside the production root; use a
qualification build), English/management PDF and Basic-fallback checks in the installed build. Evidence:
`OWNER_INSTALL_0101_ACCEPTANCE.md`, `docs/RELEASE_0.10.1_READINESS.md`, `CHANGELOG.md`.

**Successor (2026-11-12).** The release-channel 0.9.6 build was produced from
clean source and installed. The follow-up 0.9.7 build was produced from clean
source, verified, USB-delivered, and then **installed by the owner on
2026-11-12** over 0.9.6 with ordinary non-elevated per-user permissions. The
CR34-R1 signing/vendor determination remains outstanding for general signed
distribution; 0.9.7 remains an unsigned production build. Installation evidence:
`OWNER_INSTALL_097_ACCEPTANCE.md` and `snapshots/owner_install_097/`.

## Release record: 0.9.6 and 0.9.7 (2026-11-12)

| Field | 0.9.6 (previous installed) | 0.9.7 (installed 2026-11-12) |
|---|---|---|
| Application version | 0.9.6 | 0.9.7 |
| Source commit | `95f96a2` | `943586d` (build input; later docs commit is the release record) |
| Installer | `Teikningayfirferd-Setup-0.9.6-x64.exe` | `Teikningayfirferd-Setup-0.9.7-x64.exe` |
| Installer SHA-256 | `1BB21CF136C2C3B05916E4AB93E9015D34F7EA5FE5D31026EE8047A63F56C9DA` | `0BC6314CB92617AE757F38C5DD39AF1DB7833B884EFF9B36CA0CD5ACCC351527` |
| Bytes | 344,960,848 | 345,599,526 |
| Manifest SHA-256 | — | `4B2531E7F21C3336C271A7E1C336147FBC8CF0B0982DD6AE734A9135B1078BA9` |
| Main executable `Teikningayfirferd.exe` | `3E460A2420B14636903C915927807984B36EBE3F55346788F21FC10BA39C067B` | `3B6487BF6F404F0675B6FB5CE801D72634AC93DA52E643B12202ABE07BF29531` |
| Engine `bim_bridge.exe` | `E23959A0FC206AE9F6EC412C78176149222D2E7F9955F196B7AA58F0ABBB2963` | `3FB89CDDFC2AF1030776F346B118414024D6117316C09271724E5D43AF4E2C73` |
| Engine tree / files | `12fa7c45…` / 129 | `c827177e9525a91bec25f200dca7c228743a7f5b0e16d4f9752944f52b51bc74` / 129 |
| Channel / mode | release / installed, `-ReleaseOcr -OfflineWebView2` | release / installed, `-ReleaseOcr -OfflineWebView2` |
| Installed on the owner's computer | previous release; retained for rollback | **yes** (installed 2026-11-12; 16 projects / 18 databases preserved and byte-identical) |
| USB delivery | historical | **COMPLETE** — `D:\Teikningayfirferð\Teikningayfirferd-Setup-0.9.7-x64.exe`, copy SHA-256 and size verified; `LESTU_MIG.txt` SHA-256 `545F99C9115684C9CB8BA00EF2B97BB91E6E590209F575F5F65A81AC14AB719D`; 194 pre-existing USB files unchanged |
| Verification | previous installed 0.9.6 | installed 0.9.7 acceptance: 18/18 databases integrity-clean and hash-identical; full data root 2,855/2,855 and both drawing folders unchanged; installed-app Results/Review/assistant, `Saga (úrelt)` 0 current / 9 history, `→` review history, both PDF kinds (management 4 / detailed 12 pages), clean close/restart and 0 orphan processes. See `OWNER_INSTALL_097_ACCEPTANCE.md` |

0.9.7 contains no engineering-rule, schema, comparator, provider, OCR-model or
data change. It delivers the post-install presentation corrections only: truthful
legacy coverage wording, current-vs-history comparison presentation, the
Icelandic arrow/en-dash/opening-property title fix, and the honest assistant
coverage-details row. It is **unsigned** and was **installed by the owner on
2026-11-12** without administrator privileges. The exact artifact facts are in
`dist/phase6c/release/build-manifest-0.9.7.json`; installation and verification
are in `OWNER_INSTALL_097_ACCEPTANCE.md`, `snapshots/owner_install_097/`,
`CHANGELOG.md` and `POST_INSTALL_PRODUCT_FINISHING_2026-11-12.md`.

## Versioning

- Semantic versioning `MAJOR.MINOR.PATCH`.
- The source-of-truth version lives in `desktop/src-tauri/tauri.conf.json` (and
  is mirrored in `Cargo.toml` / `package.json`). The release script sets it for
  the build and **restores the originals afterwards**.
- **Releases are immutable.** The build refuses to publish a version whose
  artifact or `build-manifest-<ver>.json` already exists. To ship a change, use a
  new version.
- Accepted Installed DEV releases (see `CHANGELOG.md`): 0.6.3 → 0.6.4 → 0.6.5
  → 0.6.6 (built, hash-verified, **not** installed) → 0.6.7 (Phase 9 acceptance)
  → 0.6.12 (Phase 10) → 0.6.16 (MAIN baseline, Phase 22) → **0.7.2** (Phase 23
  MAIN integration; local analysis and both PDF reports verified on the installed
  release; live DeepSeek **not** authorized in this milestone). Later controlled
  pilot releases 0.8.x–0.9.x are recorded in `CHANGELOG.md`; 0.9.3 was the
  accepted bulk-review pilot and **0.9.4** (2026-11-05) is the report-performance
  release delivered to USB `D:\Teikningayferd-0.9.4`. **0.10.1** (built and installed 2026-11-17, USB `D:\Teikningayfirferð-0.10.1`) is the current installed production build (see `OWNER_INSTALL_0101_ACCEPTANCE.md`); **0.10.0** (2026-11-15, `OWNER_INSTALL_0100_ACCEPTANCE.md`) and **0.9.7** (2026-11-12) are the previous installed releases retained for rollback; **0.9.6** is older still. 0.9.5 (2026-11-06) is the
  retained review-visibility production release.
  `0.6.13` is **not** in this list: it is a retained, unapproved development
  qualification artifact, not an accepted release (see `BUILD.md` → "Retained
  non-release artifact: 0.6.13").

## Qualification builds are not releases

`build_release.ps1 -Channel qualification` produces a **development
qualification** installer under `dist/qualification/<qualification-id>/`. A
qualification build:

- never consumes a production release number and never advances the committed
  application version (`-Version` is refused; the committed version is used
  unchanged);
- has a build identity independent of the version, recorded in its manifest
  (`channel`, `build_id`, `qualification_id`);
- is never written into `dist/phase6c/release/`, never tagged and never
  published as a release asset;
- is never listed as an accepted release.

Only `-Channel release` (the default) is a production release and follows the
procedure in this document. A qualification installer may be evaluated
internally, but promoting it to a release requires building it again on the
release channel with a new immutable version (never re-using the qualification
artifact or tag).

## Pilot builds are not releases

`build_release.ps1 -Channel pilot` produces an **isolated technical-drafter
pilot** installer under `dist/pilot/<pilot-id>/`. A pilot build:

- has its own product name, application identifier, executable name, per-user
  install directory, data root, WebView2 profile, start-menu folder and
  uninstall registration;
- never consumes a production release number (`-Version` is refused) and never
  writes into `dist/phase6c/release/`;
- is never signed, tagged or published unless a separate release decision and a
  real signing/acceptance process authorize it;
- does not validate the MAIN release and must never be installed over MAIN.

The 2026-11-08 pilot artifact is recorded in `PILOT_6_BUILD_ACCEPTANCE.md`,
`PILOT_6_ISOLATION_VERIFICATION.md`, `PILOT_6_FROZEN_APP_ACCEPTANCE.md` and
`PILOT_6_RELEASE_DECISION.md`. It is an unsigned controlled pilot, not a general
signed distribution release.

## Pre-release gates

Run and record:

```powershell
cd bim_review_engine;  python -m pytest tests -q
cd ..\desktop;         npm run typecheck; npm run test:layout
cd src-tauri;          $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
```

Also required:

- Frozen-artifact guard green (`tests/test_phase5i_frozen_artifacts.py`).
- An **independent adversarial review** of the change; confirmed correctness and
  security defects corrected before release.
- The **actual installed Windows GUI** validated (not just the source build).

## Build and release procedure

```powershell
# 1. Confirm clean intent and version
git status
Get-Content desktop\src-tauri\tauri.conf.json | Select-String version

# 2. Build a new versioned Installed DEV release
./build_release.ps1 -Mode installed -Version 0.6.12
```

This freezes the engine, verifies the staged tree equals the fresh freeze,
builds for `x86_64-pc-windows-gnu`, asserts the expected NSIS artifact name, and
publishes atomically (installer + manifest).

For a private **self-contained offline test** setup, add `-OfflineWebView2`. The
build embeds Microsoft's WebView2 Evergreen Standalone Installer and records the
source installer's version/bytes/SHA-256/signature and embedded oname in the
manifest. The `1.3.x` source version is the Edge Update wrapper; the contained
runtime version requires extraction or post-install inspection. A setup that uses WebView2 `skip`,
`downloadBootstrapper` or `embedBootstrapper` must not be described as
self-contained or offline. Building the setup is **not** clean-machine
qualification: installing and running it on a machine with no WebView2 runtime
and no network is a separate required acceptance step (see `TESTING.md` §1.4).

## Source-to-installer traceability

Every qualified installer must map to one exact Git commit (see
`GIT_WORKFLOW.md` §9). The release record must capture:

| Field | Source |
|---|---|
| Source commit SHA | `git rev-parse HEAD` on the clean, pushed tree |
| Application version | `desktop/src-tauri/tauri.conf.json` |
| Installer filename | `dist/phase6c/release/Teikningayfirferd-Setup-<ver>-x64.exe` |
| Installer SHA-256 | `Get-FileHash -Algorithm SHA256 <installer>` |
| Engine SHA-256 / tree SHA-256 | `build-manifest-<ver>.json` |
| Test totals | pre-release gates above |
| Annotated tag | `git tag -a v<ver> -m "…"` on the same commit |

The tag must resolve to the commit that was actually built
(`git rev-list -n1 v<ver>` equals the recorded SHA). Never tag a different
revision than the one used for the installer, and never rebuild an immutable
version. Installers are stored as **GitHub Release** assets for the tag, not in
source history; publication is manual and requires explicit authorization while
the repository remains private.

## Release manifests and hashes

Each release writes `dist/phase6c/release/build-manifest-<ver>.json`:

```json
{
  "product": "Teikningayfirferð",
  "mode": "installed",
  "version": "0.6.12",
  "target": "x86_64-pc-windows-gnu",
  "source_root": "C:\\Users\\<user>\\Build\\Formatting\\Yfirferð teikninga númera sniða",
  "source_commit": "<git rev-parse HEAD>",
  "source_dirty": false,
  "source_override": false,
  "installer": "Teikningayfirferd-Setup-0.6.12-x64.exe",
  "installer_bytes": 0,
  "installer_sha256": "…",
  "main_exe_sha256": "…",
  "engine_exe": "engine/bim_bridge.exe",
  "engine_sha256": "…",
  "engine_tree_sha256": "…",
  "engine_files": 0
}
```

Both channels also append the provenance keys documented in `BUILD.md` →
"Build manifest and integrity": `channel`, `application_version`, `build_id`,
`qualification_id` (`null` for a release or pilot), `pilot_id` (`null` for a
release or qualification), `target_arch`, `source_canonical`,
`source_real_root`, `packaging_workflow_version`, `build_configuration` and
`toolchain`. Older readers that ignore unknown keys continue to work.

Verification:

```powershell
Get-FileHash -Algorithm SHA256 dist\phase6c\release\Teikningayfirferd-Setup-0.6.12-x64.exe
Get-FileHash -Algorithm SHA256 "$env:LOCALAPPDATA\Teikningayfirferd\engine\bim_bridge.exe"
```

The installed `bim_bridge.exe` must match the manifest's `engine_sha256`.

## Non-admin upgrades

The NSIS installer uses `installMode = "currentUser"`: **no administrator
rights**. Installing over an existing version upgrades the app in place.

## Rollback precautions

- Keep the previous installer so a rollback is possible. The 0.10.1 (installed),
  0.10.0 and 0.9.7 (previous installed, rollback) and retained older installers are in
  `dist\phase6c\release\`. The verified pre-install backups are at
  `C:\Users\goe\Build\_teikningayfirferd_backups\pre-0.10.1\` (0.10.0 application and data
  root), `pre-0.10.0\` and `pre-0.9.7\`. **Rollback limit:** a project that 0.10.1 has migrated to
  schema v19 (on its first write) can no longer be opened by 0.10.0; rolling back therefore means
  restoring the data root from the pre-install backup, which discards work done in 0.10.1.
- Older installers (0.7.6–0.9.3) were removed in PROJECT-HYGIENE-1 after their
  SHA-256 hashes and build manifests were preserved in the deletion manifest
  and the per-version manifests. Do not treat a missing historical installer as
  a missing release record.
- Because the schema migrates **forward only and additively**, a rollback across
  a schema change should be done against a database copy if the older engine
  cannot read the newer schema. Validate on a disposable copy first.
- Before any existing file database is migrated, the engine writes and verifies
  a `<dbfilename>.pre-v<from>-<UTC yyyymmddThhmmssZ>.bak` copy beside it (see
  `ARCHITECTURE.md` §3). To undo an unwanted forward migration, stop the
  application and copy that verified backup back over the database file; do not
  hand-edit schema tables. At most three backups per database are retained.

## Data and credential preservation

- An install/upgrade must not touch `%LOCALAPPDATA%\Teikningayfirferd`
  (projects, SQLite databases, `projects.json`).
- Credentials live in the Windows credential store and are preserved.
- Content-bound authorization is preserved; a new version does not inherit
  consent for changed content.

## Installed engine verification

- Confirm the install registered the expected version and the engine reports
  healthy (`doctor`).
- Confirm the engine hash and file count.

## Release acceptance evidence

Record for every release: test totals, the adversarial-review outcome, installer
size + SHA-256, engine SHA-256, version registry value, the data-root
file-count/`projects.json` comparison, and confirmation that `DEMO21` was not
opened or reprocessed.

## Explicit boundary: historical runs

A run created before Phase 9 (for example, the stopped `DEMO21`) is kept on its
**original recorded plan and skill versions**. New routing rules are not applied
retroactively, even if the run is resumed. This boundary is intentional and must
be preserved across releases.

## Unreleased correction: adaptive follow-up policy v2

The DEMO21 follow-up amplification remediation
(`REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`) is **source-only** until
an independent adversarial review is recorded and a new immutable version is
built. Because it changes follow-up *planning* behaviour, it must ship as a new
version (never a rebuild of 0.6.12). Historical runs keep their recorded plan:
resuming a run planned under policy v1 requires the versioned
`visual-reconcile-followups` reconciliation first; the new policy is never applied
retroactively without that explicit step.