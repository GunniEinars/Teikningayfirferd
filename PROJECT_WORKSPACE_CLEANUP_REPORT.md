# PROJECT WORKSPACE CLEANUP REPORT

**Project:** Teikningayfirferð  
**Task:** PROJECT-HYGIENE-1  
**Date:** 2026-11-06  
**Status:** Complete; self-verified; not independently reviewed  
**Release baseline:** 0.9.5 (installed on MAIN; 0.9.4 retained as rollback)

---

## 1. Canonical project root

The single active Teikningayfirferð development repository is:

```text
C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða
```

Evidence for this identification:

- It is a live Git repository (`git rev-parse --show-toplevel` returns this path).
- It contains the complete source tree, `build_release.ps1`, the desktop shell,
  the Python engine, tests, snapshots, OCR models and release manifests.
- It is the tree recorded by the accepted 0.9.5 build manifest
  (`source_commit` `541caf1`, final evidence/docs commit `1f04229`).
- It is the tree the build guard accepts as the authoritative source root.
- It is the current IDE workspace root.

No folder was designated canonical merely because its name or timestamp looked
newest.

---

## 2. Inventory of similarly named directories (before cleanup)

Names were treated as exact filesystem identities. The mis-encoded
(`YfirferÃ° ...`) directory is a literal different name, not a display form of
the canonical folder.

| Exact directory | Size before | Files | Git | Classification | Action |
|---|---:|---:|---|---|---|
| `Yfirferð teikninga númera sniða` | 11,111.1 MiB | 20,502 | Yes | Canonical repository | Retained |
| `ORIGINAL_TEIKNINGAYFIRFERD_backup_2026-10-14` | 6.3 MiB | 538 | Bare backup | Historical bare repository + bundle | Moved to archive |
| `YfirferÃ° teikninga nÃºmera sniÃ°a` | 0.3 MiB | 2 | No | Older WP3 evidence under a mis-encoded name | Moved to archive |
| `Yfirferð teikninga númera snída` | 0.0 MiB | 0 | No | Empty stale sibling | Removed |
| `Yfirferð teikninga númera sníða ` (trailing space) | 0.1 MiB | 11 | No | Only `.pytest_cache`/`__pycache__` | Removed |
| `Yfirferð teikninga númera snýða` | 0.0 MiB | 0 | No | Empty stale sibling | Removed |
| `Yfirferð teikninga númera síða` | 0.0 MiB | 1 | No | Byte-identical duplicate of `snapshots/core_q7/consumer-verification.json` | Removed |

Unrelated directories were not touched:

| Directory | Size before | Last write before | Action |
|---|---:|---|---|
| `Ölgerðin` | 110.0 MiB | 2026-09-30 12:06 | Untouched |
| `Format M-Hús` | 7.3 MiB | 2026-09-04 14:23 | Untouched |
| `Finance` | 1.4 MiB | 2026-09-22 20:36 | Untouched |
| `Format fyrir Björn` | 0.4 MiB | 2026-06-29 07:39 | Untouched |

After cleanup, `C:\Users\goe\Build\Formatting` contains only the canonical
repository and those four unrelated folders.

---

## 3. Git and worktree classification

### Canonical repository

- Git common directory: `<repo>\.git`
- Branch: `review/stage3-source-freeze-2026-10-23`
- HEAD before cleanup: `1f04229` (`Record installed engine OCR, assistant and report diagnostics`)
- Working tree before cleanup: clean
- Remote: `origin` → `https://github.com/GunniEinars/Teikningayfirfer-.git`
- The branch is 195 commits ahead of local `master`; no stash entries.
- Historical local branches present: `feat/element-bound-column-dimensions`,
  `fix/main-navigation-restore`, `fix/pdf-localization`, `master`.
- Tags include `v0.7.2`, `v0.7.6`, `v0.7.7`, `v0.7.8`, `v0.7.9`,
  `offline-core2-baseline-2026-10-26`, `stage3-review-candidate-2026-10-23`.

### Linked worktree

- Registered linked worktree:
  `C:\Users\goe\.local\share\kilo\worktree-pool\yfirfer-teikninga-n-mera-sni-a-ac3cf25310d6\alluring-feather`
- State: detached at `7b78f38`, clean, 521 files / 9.6 MiB.
- Classification: legitimate Kilo-managed worktree.
- Action: **preserved**; it was not manually removed, because it is a registered
  worktree and removing it requires an explicit `git worktree remove` decision.

### Historical backup

- `ORIGINAL_TEIKNINGAYFIRFERD_backup_2026-10-14` contained a bare repository
  (`teikningayfirferd-original.git`) and `teikningayfirferd-original-ALL.bundle`.
- It was local-only history, not the active repository.
- Action: moved intact to the archive, not deleted.

No Git history was rewritten, reset, force-cleaned or pushed.

---

## 4. Disk usage before cleanup

### Canonical repository (11,111.1 MiB)

| Area | Size before | Class | Notes |
|---|---:|---|---|
| `dist/` | 9,239.8 MiB | A/B | historical installers, handoff packages, qualification candidates, recovery bundles |
| `desktop/` | 942.2 MiB | A/C | Rust `target` 426.4, staged engine 289.7, `node_modules` 145.0, Vite `dist` 73.6 |
| `.venv-ocr/` | 375.6 MiB | C | local OCR qualification environment |
| `bim_review_engine/` | 373.7 MiB | C/D | `data` 314.3 (real 116-sheet development database), source/tests 59.3 |
| `.git/` | 101.0 MiB | C | history |
| `snapshots/` | 52.6 MiB | C | accepted engineering/qualification evidence |
| `.kilo/` | 20.3 MiB | B/D | ignored local session evidence |
| source, docs, config | < 1 MiB | C | tracked source and documentation |

`dist/` breakdown before cleanup:

| Subdirectory | Size | Class | Contents |
|---|---:|---|---|
| `phase6c/release` | 3,832.8 MiB | A/B | installers 0.7.6–0.9.5 + manifests |
| `handoff` | 3,805.1 MiB | A/B | 0.8.x handoff packages with duplicate installers |
| `qualification` | 1,211.1 MiB | A/B | historical qualification candidates |
| `recovery` | 356.0 MiB | B | pre-edit Git bundles and source ZIPs |
| `phase6a` | 32.6 MiB | B | old portable build |
| `review` | 2.2 MiB | B | 0.9.0 independent-review package |
| `plan-0.9.3.json` | < 0.1 MiB | B | historical plan |

### Related external development areas

| Area | Size before | Class | Notes |
|---|---:|---|---|
| `%USERPROFILE%\Build\bim-target` | 30,305.5 MiB | A | Cargo target pinned by `desktop/src-tauri/.cargo/config.toml` |
| `%USERPROFILE%\Build\bim-pkg` | 325.5 MiB | A | frozen-engine staging (`engine-dist`, `engine-work`) |
| `%USERPROFILE%\Build\recovery` | 1,047.6 MiB | B | pre-edit source snapshots from 2026-10-22–24 |
| `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-10-15` | 497.8 MiB | B | previous cleanup archive |

Classification: **A** disposable/regenerable, **B** valuable but cold, **C**
required, **D** uncertain/preserved.

---

## 5. Deleted regenerable and duplicate paths

The executed deletion record is:

```text
snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json
```

It contains 64 entries with exact paths, sizes, SHA-256 hashes for deleted
files, classification and reason. All destructive paths were checked against
protected roots before execution.

| Group | Entries | Size deleted | Reason |
|---|---:|---:|---|
| Old release installers 0.7.6–0.9.3 | 12 files | 3,178.9 MiB | superseded by 0.9.5; 0.9.4 retained for rollback; hashes and per-version manifests retained |
| Duplicate 0.7.9/0.8.x handoff installers | 12 files | 3,795.4 MiB | byte-identical to release copies; handoff documentation/checksums archived |
| Superseded qualification installers | 11 files | 1,211.0 MiB | development candidates only; manifests/checksums archived |
| Recovery Git bundles and source ZIPs | 12 files | 355.8 MiB | every bundle head and source ZIP commit verified present in canonical history |
| Repository-local Rust `target` | 1 dir | 426.4 MiB | stale Cargo build output; configured target is external |
| `%USERPROFILE%\Build\bim-pkg` | 1 dir | 325.5 MiB | frozen-engine staging; regenerated by `build_release.ps1` |
| `%USERPROFILE%\Build\bim-target` | 1 dir | 30,305.5 MiB | configured Cargo target; rebuilt and tested, then cleaned again |
| Stale/mis-encoded sibling directories | 4 dirs | ~0.1 MiB | empty, cache-only or byte-identical duplicate |
| Python caches (`__pycache__`, `.pytest_cache`) | 9 dirs | 20.4 MiB | regenerable |
| **Total** | **64 entries** | **39,619.1 MiB (38.69 GiB)** | permanently removed |

The installer hashes for every deleted release version remain in the retained
`build-manifest-<version>.json` records. The deletion manifest also records the
SHA-256 of each deleted installer.

---

## 6. Archived or consolidated material

New archive root:

```text
%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06
```

| Archived item | Size | Files | Origin | Reason |
|---|---:|---:|---|---|
| `ORIGINAL_TEIKNINGAYFIRFERD_backup_2026-10-14` | 6.3 MiB | 538 | parent directory | historical bare repository + bundle; preserved outside the active tree |
| `sibling-mojibake-wp3-evidence` | 0.3 MiB | 2 | mis-encoded sibling | older WP3 performance/results evidence; not byte-identical to canonical `snapshots/wp3` |
| `dist-handoff-0.8.x-docs-fixtures` | 9.7 MiB | 91 | `dist/handoff` | handoff documentation, fixtures and checksums after removing duplicate installer payloads |
| `dist-qualification-records` | 0.1 MiB | 22 | `dist/qualification` | historical qualification manifests and checksums |
| `dist-recovery-text-records` | 0.2 MiB | 15 | `dist/recovery` | baseline/checksum text records after removing redundant bundles/ZIPs |
| `dist-phase6a` | 32.6 MiB | 6 | `dist/phase6a` | old portable build and evidence |
| `dist-review` | 2.2 MiB | 81 | `dist/review` | 0.9.0 independent-review package |
| `dist-plans/plan-0.9.3.json` | < 0.1 MiB | 1 | `dist/plan-0.9.3.json` | historical build plan |
| **Total new archive** | **51.5 MiB** | **756** | | still on disk; **not** counted as reclaimed |

The pre-existing archive
`%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-10-15`
(497.8 MiB) and `%USERPROFILE%\Build\recovery` (1,047.6 MiB) were preserved as
cold historical material.

---

## 7. Preserved unique material

The following were deliberately preserved:

1. The full canonical Git repository and history at
   `review/stage3-source-freeze-2026-10-23`, including all local branches and
   tags.
2. The 0.9.5 production installer
   (`51E62304815F3512B51C1EE30DC2BAC8A5945AA05ECCDDC47CCF522891B6F90F`) and the
   0.9.4 rollback installer
   (`CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`).
3. All `build-manifest-*.json` release records, including versions whose
   installer binaries were removed.
4. `snapshots/` — accepted engineering/qualification evidence (52.6 MiB).
5. `bim_review_engine/data` (314.3 MiB) — local development database. It contains
   a real 116-sheet project run from 2026-10-08; it was not deleted because it
   may be needed to reproduce that work and is real project data.
6. `bim_review_engine/bim_engine/ocr_models` — pinned OCR models; all three
   SHA-256 values match the manifest.
7. `desktop/src-tauri/engine` (289.7 MiB) — current staged frozen engine used by
   the source application.
8. `.venv-ocr` (375.6 MiB) — local OCR qualification environment.
9. `desktop/node_modules` (145.0 MiB) and the rebuilt `desktop/dist` (Vite
   output) for active development.
10. `.kilo/` (21.3 MiB) — local session evidence; ignored by Git.
11. The installed application data root
    `%LOCALAPPDATA%\Teikningayfirferd` — **untouched**. Top-level timestamps
    remain 2026-10-10 to 2026-11-03, before this cleanup.
12. The registered external Kilo worktree at `alluring-feather` (clean,
    detached `7b78f38`).
13. `%USERPROFILE%\Build\recovery` and the older `_archive` cleanup record.
14. No USB media was attached or modified.
15. No unrelated folder (`Ölgerðin`, `Format M-Hús`, `Finance`,
    `Format fyrir Björn`) was modified; their timestamps are unchanged.

---

## 8. Build and output path conventions

No source-module layout was changed. The only structural changes are lifecycle
boundaries for generated material:

| Kind | Location |
|---|---|
| Current production installer + previous rollback installer | `dist/phase6c/release/` |
| All release manifests (including historical versions) | `dist/phase6c/release/build-manifest-<ver>.json` |
| Future qualification builds | `dist/qualification/<qualification-id>/` |
| Accepted evidence | `snapshots/` |
| Historical archive / recovery | `%USERPROFILE%\Build\_archive\teikningayfirferd\` |
| Frozen-engine staging | `%USERPROFILE%\Build\bim-pkg\` (regenerable) |
| Cargo target | `%USERPROFILE%\Build\bim-target` (regenerable) |
| Local OCR environment | `.venv-ocr/` |

`dist/` now contains only `phase6c/release`. The obsolete `handoff`,
`qualification`, `recovery`, `phase6a` and `review` subdirectories were archived
or removed.

The `.gitignore` already excludes `dist/`, `desktop/dist`,
`desktop/src-tauri/target`, `desktop/src-tauri/engine`, `node_modules`,
`.venv-ocr`, `bim_review_engine/data`, Python caches and local `.kilo` state.
No `.gitignore` change was required.

---

## 9. Before / after storage measurements

All values are measured, not inferred from folder names.

| Area | Before | After | Change |
|---|---:|---:|---:|
| Canonical repository | 10.85 GiB | 2.03 GiB | −8.82 GiB |
| Sibling project/backup directories | 6.7 MiB | 0 | −6.7 MiB (6.6 MiB archived) |
| External Cargo target + build staging | 29.91 GiB | 0 | −29.91 GiB |
| **Active related footprint** | **40.77 GiB** | **2.03 GiB** | **−38.74 GiB** |
| New archive retained | — | 51.5 MiB (756 files) | on disk, not reclaimed |
| Preserved cold recovery (`Build\recovery`) | 1.02 GiB | 1.02 GiB | unchanged |
| Preserved older archive (`workspace-cleanup-2026-10-15`) | 497.8 MiB | 497.8 MiB | unchanged |

Permanent deletion, verified by the manifest: **39,619.1 MiB = 38.69 GiB**.
The remaining 0.05 GiB of the active-footprint reduction was moved into the
archive and is still on disk, so it is **not** counted as reclaimed.

Largest remaining items inside the canonical repository:

| Item | Size after | Classification |
|---|---:|---|
| `dist/phase6c/release` (0.9.5 + 0.9.4 + manifests) | 653.9 MiB | C (current release + rollback) |
| `desktop/` | 515.7 MiB | C (staged engine, `node_modules`, Vite output) |
| `.venv-ocr/` | 375.6 MiB | C (OCR environment) |
| `bim_review_engine/data` | 314.3 MiB | C/D (real local development database) |
| `.git/` | 101.0 MiB | C (history) |
| `snapshots/` | 52.6 MiB | C (evidence) |
| `.kilo/` | 20.3 MiB | B/D (local session evidence) |

---

## 10. Verification results

### Before cleanup (baseline)

- Focused Python regression: **160 passed**.
- Rust: **173 passed, 1 ignored**, plus **3 integration tests passed**.
- Desktop: typecheck passed; layout **146/146**; analysis, analysis-copy and
  assistant-context contracts passed.
- Packaging: `release_publish`, `qualification`, `toolchain` and
  `installer_hooks` passed. `workspace_paths.tests.ps1` had **3 known failures**
  because the real stale sibling names were not all in the pinned list.

### After cleanup

- Focused Python regression: **160 passed**.
- Desktop: typecheck passed; layout **146/146**; analysis, analysis-copy,
  assistant-context passed; `npm run build` completed successfully.
- Rust: rebuilt from an empty target; **173 passed, 1 ignored**, plus
  **3 integration tests passed**. The rebuilt target was then cleaned again.
- Packaging: `workspace_paths`, `release_publish`, `qualification`,
  `toolchain` and `installer_hooks` — **all exit code 0**. The previous
  `workspace_paths` sibling failures are resolved because no stale siblings
  remain; the sibling-matching block now correctly skips.
- `build_release.ps1 -Mode installed -Channel qualification -ValidateOnly`
  exited 0 and resolved the output to
  `dist\qualification\hygiene-validate-20261106`. No build was performed.
- OCR models: all three SHA-256 hashes match `manifest.json` in both the source
  model directory and the staged engine.
- `bim_engine` import succeeds.
- 0.9.5 and 0.9.4 installer hashes match their build manifests exactly.
- Installed data root and unrelated folders are untouched (timestamps verified).

### Not verified / not claimed

- The full single-process Python suite was not run. The known long-lived CPython
  access violation remains a documented limitation; the focused suite was used.
- No new production installer was built, no MAIN installation was performed,
  no release was published, and nothing was pushed.
- No provider/cloud request or live model call was made during verification.
- The USB was not attached and was not modified.
- This cleanup was **self-verified**; it has not been independently reviewed or
  certified.

---

## 11. Remaining risks and unresolved directories

1. `%USERPROFILE%\Build\recovery` (1.02 GiB) — ten pre-edit source snapshots
   from 2026-10-22–24. Preserved as cold rollback material. They are outside the
   active tree and are not required for normal development.
2. `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-10-15`
   (497.8 MiB) — previous archive. Preserved; not re-examined in this task.
3. `bim_review_engine/data` (314.3 MiB) — contains a real 116-sheet project run.
   The owner should decide separately whether that local database is still
   needed; it was not safe to delete without that decision.
4. `desktop/src-tauri/engine` (289.7 MiB) — current staged engine. It is
   regenerable, but retained so the source application can run without a new
   freeze.
5. `.venv-ocr` (375.6 MiB), `desktop/node_modules` (145.0 MiB) and
   `desktop/dist` — retained for active development. `clean_dev_workspace.ps1`
   can rebuild/remove selected items with `-Categories`.
6. The external Kilo worktree `alluring-feather` remains registered. If it is no
   longer needed, remove it deliberately with `git worktree remove`; do not
   delete its directory manually.
7. Historical installer binaries 0.7.6–0.9.3 are no longer present. Their
   SHA-256 values and build manifests are preserved, but a specific old binary
   cannot be recovered from this workspace alone.
8. `build_release.ps1 -ValidateOnly` reported an ambient freeze toolchain of
   PyInstaller hooks-contrib 2026.8, while the released 0.9.5 manifest records
   2026.9. No build was performed and this cleanup did not alter the
   environment; treat this as a pre-existing toolchain-provenance observation
   before the next release build.
9. The cleanup did not touch the accepted 0.9.5 installation or its data. No
   installed-GUI journey was re-run in this task; the source-level suites and
   package guards were.

---

## 12. Final workspace status

- `C:\Users\goe\Build\Formatting` now shows one `Yfirferð teikninga númera
  sniða` project and four unrelated non-project folders.
- The canonical Git repository is intact on `review/stage3-source-freeze-2026-10-23`;
  no history was rewritten or pushed.
- `dist/phase6c/release` retains the current 0.9.5 installer, the previous 0.9.4
  rollback installer and all version manifests.
- `dist/` contains no obsolete handoff, qualification, recovery, phase6a or
  review subdirectories.
- `C:\Users\goe\Build\bim-target` and `C:\Users\goe\Build\bim-pkg` are absent;
  both are regenerable and were rebuilt/tested before final removal.
- `clean_dev_workspace.ps1` is present at the repository root, defaults to a
  dry run, and requires `-Execute` plus explicit categories for removal.
- The one-time deletion manifest is committed as evidence under
  `snapshots/workspace_cleanup_2026-11-06/`.
- Documentation is updated in `README.md`, `AGENTS.md`, `BUILD.md`,
  `DEVELOPMENT.md`, `TESTING.md`, `RELEASING.md` and `CHANGELOG.md`.
- The workspace is ready for adversarial review of this cleanup; it is not
  independently certified by this report.
