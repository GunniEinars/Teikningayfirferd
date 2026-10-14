# PHASE 6C CLOSEOUT — INSTALLER SECURITY & RELEASE INTEGRITY CORRECTIONS

**Scope:** targeted closeout of Phase 6C (no new development phase). All six WARNING
review findings and the atomic-publication suggestion were fixed; the two remaining
suggestions were handled without inventing UI or a code-signing certificate.
**Live DeepSeek calls this phase:** 0 (offline synthetic only).
**Final classification:** see §M.

---

## A. Exact source changes

| File | Change |
|---|---|
| `desktop/src-tauri/src/paths.rs` | Added `foreign_root()` (symmetric other-distribution root), `resolves_within()` (canonical containment), `is_reparse_point()`, `tree_has_reparse_point()`. New tests: `resolves_within_uses_canonical_containment`, `foreign_root_is_the_other_distribution_root`. |
| `desktop/src-tauri/src/commands.rs` | `import_project` guard is now **symmetric** via `foreign_root()` + `resolves_within()`. `migrate_project` now **fails closed** if its own root cannot be canonicalized and validates the source with `classify_migration_source()` (rejects own-root, ancestor-of-own-root, dest/overlap) plus `looks_like_engine_project()` and `tree_has_reparse_point()` refusal. New helpers + tests (`migration_source_classification_rejects_unsafe_paths`, `migrate_request_accepts_documented_wire_shape`, `engine_project_detection_requires_database`). |
| `desktop/src-tauri/build.rs` | `BIM_DISTRIBUTION` is selected by the `installed` Cargo feature (authoritative) with `BIM_DISTRIBUTION` env as a documented override. |
| `desktop/src-tauri/Cargo.toml` | Added `installed = []` feature. |
| `desktop/src-tauri/tauri.installer.conf.json` | `build.features: ["installed"]` (installer config alone selects the installed variant). |
| `desktop/src/api.ts` | Removed the unreferenced `migrateProject` wrapper (no caller). |
| `build_release.ps1` | Rewritten: `Replace-First` uses the instance regex overload with a real count; version files (incl. `Cargo.lock`, `package-lock.json`) captured and restored in `finally` with retries; duplicate version refused **before** touching files; NSIS bundle dir cleared and the exact product/version/arch artifact asserted; engine always re-frozen with a full-tree hash and staged==fresh assertion; staging→promote with rollback. |
| `desktop/src-tauri/tauri.conf.json` | `mainBinaryName = "Teikningayfirferd"` (earlier); `productName` correctly `Teikningayfirferð`. |

(The frozen Phase 6A portable ZIP is untouched — verified byte-identical.)

---

## B. Review findings and dispositions (all nine)

| # | Finding | Disposition | Evidence |
|---|---|---|---|
| 1 | Import isolation guard one-directional | **FIXED** | `commands.rs:775-784` uses `paths::foreign_root()` + `paths::resolves_within`; `paths.rs` maps installed→portable / portable→installed. Live test on 0.5.6: in-place import from the portable root rejected for the installed build. |
| 2 | `migrate_project` allowed an ancestor source (recursive self-copy) | **FIXED** | `classify_migration_source` rejects own-root/inside/ancestor/dest-overlap; `our_root` canonicalized **fail-closed** (`map_err(AppError::Io)?`). Live tests: `%LOCALAPPDATA%`, own engine root rejected. |
| 3 | `[regex]::Replace(..., 1)` bound `1` to `RegexOptions.IgnoreCase` | **FIXED** | `build_release.ps1` `Replace-First` uses `[regex]::new($pat, Multiline).Replace($text, $repl, 1)`. Verified case-sensitive, first-only. |
| 4 | Version bump dirtied tracked files; could overwrite a published artifact | **FIXED** | Originals captured and restored in `finally` (now including `Cargo.lock`); duplicate version refused before any file is written. Verified: after the `-Version 0.5.6` build all four files returned to `0.5.3`. |
| 5 | NSIS setup selected by timestamp, no identity assertion | **FIXED** | Bundle dir cleared before build; exactly one `*-setup.exe` required and its name asserted == `Teikningayfirferð_<version>_x64-setup.exe` (Unicode-normalized compare). |
| 6 | `-SkipEngine` could ship a stale engine | **FIXED** | `-SkipEngine` removed; engine always re-frozen; full engine-tree SHA-256 recorded and staged==fresh asserted before bundling. |
| 7 | Non-atomic manifest/artifact publication | **FIXED** | Both modes build/verify in a staging dir, pre-check the manifest, then promote with try/catch rollback. |
| 8 | Unsigned installer | **DOCUMENTED (retained)** | No certificate exists; environment blocks bypassing security controls. SmartScreen "Unknown Publisher" expected. Users verify the published SHA-256 (§H). No bypass introduced. |
| 9 | Unused `migrateProject` TS wrapper | **REMOVED** | Wrapper deleted; a Rust wire-shape contract test (`migrate_request_accepts_documented_wire_shape`) guards the IPC shape. |

Plus a second focused re-review found four follow-up defects (F1–F4 below), all fixed and re-verified.

---

## C. Symmetric application-data isolation — PROVEN

* `paths::foreign_root()` returns the *other* distribution's root: installed build →
  `%USERPROFILE%\.teikningayfirferd`; portable build → `%LOCALAPPDATA%\Teikningayfirferd`.
* `import_project` refuses, **in both variants**, an in-place registration whose target
  resolves (canonically) inside the foreign root. Live on 0.5.6:
  `import_project(portable-root)` → *"Gagnamappan er í gagnarót hinnar útgáfunnar …"*.
* Containment uses canonicalized paths (resolves case, 8.3 short names, junctions,
  symlinks). Unit test `foreign_root_is_the_other_distribution_root` proves the two roots
  never coincide.
* The portable-direction symmetry is exercised by unit tests (`classify_migration_source`,
  `foreign_root_*`); the installed direction is additionally verified live.

---

## D. Migration safety — PROVEN

`migrate_project` (copy-only) verified on 0.5.6:

| Scenario | Result |
|---|---|
| Source inside the **other distribution's root** (portable root) | **Accepted** — copied 3 files; review history preserved (`accepted`); `source_preserved=true` |
| Source == own root / inside own root | Rejected (*"þegar inni í gagnarót þessa forrits"*) |
| Source is an **ancestor** of own root (`%LOCALAPPDATA%`) | Rejected (*"yfirmappa … endurkvæmri afritun"*) |
| Source is an arbitrary non-project directory | Rejected (*"virðist ekki vera greiningargagnmappa"*) |
| Source contains a junction/symlink | Rejected (reparse-point scan) |
| Source directory after migration | **byte-identical** (never modified/removed) |
| Own root not resolvable | **Fails closed** (no non-canonical containment decision) |

---

## E. Build reproducibility & version correctness

* `./build_release.ps1 -Mode installed -Version <X.Y.Z>` → freeze engine → stage → assert
  fresh → frontend + Tauri (GNU) → NSIS → assert exact name → stage → promote → hashes.
* `-Version` never dirties tracked files (restored in `finally`, including `Cargo.lock`).
* Duplicate version refused before any file is touched (installed and portable).
* Artifact naming is deterministic: `Teikningayfirferd-Setup-<version>-x64.exe`.
* Portable ZIP remains a separate command (`-Mode portable`) and does not touch `dist/phase6a`.

---

## F. Frozen Python-engine integrity — PROVEN

* Engine re-frozen with `PyInstaller --clean`; staged tree SHA-256
  `d75c0e420c48fe1876c967c70d1e391126f7c3fd960ab49e2b2b6d68d6327e38` equals the fresh freeze
  (assertion), recorded in the manifest with the file count.
* Installed `engine/bim_bridge.exe` SHA-256 =
  `61ED1B5D7CDD5FACB8A86A1C5140F53F32C0EF43FB51DCE4E0C3726F3392CD11` = manifest value.
* Installed `diagnostics`: `engine_importable=true`, PyMuPDF 1.27.2.3, engine path under the
  install directory. No `-SkipEngine` path remains.

---

## G. Atomic release publication

Verified mechanics: a cleaned NSIS dir; exactly-one-artifact assertion; staging build →
SHA-256 → complete manifest → **then** promote; pre-checks + try/catch rollback for both
modes. A duplicate-version build fails immediately (tested) and leaves the release dir and
all source files unchanged.

---

## H. Final NSIS setup executable

| Field | Value |
|---|---|
| Artifact | `dist/phase6c/release/Teikningayfirferd-Setup-0.5.6-x64.exe` |
| Size | 26,523,162 bytes |
| **SHA-256** | `2B204B55C5C4EC7E34584265214352C3E4BC809FC4480E9CC1EC021B6B3D2DF9` |
| Bundled engine | `engine/bim_bridge.exe` = `61ED1B5D…2CD11` |
| Engine tree | `d75c0e42…7e38` |
| Main exe | `6B998779…B358D` |
| Manifest | `build-manifest-0.5.6.json` |
| NSIS internal name | `Teikningayfirferð_0.5.6_x64-setup.exe` (asserted) |

Earlier Phase 6C installers (0.5.0–0.5.5) are preserved, unmodified.

---

## I. Upgrade test on the development PC — VERIFIED

Installed **0.5.3 → 0.5.5 → 0.5.6** by running each setup (currentUser, silent) over the
existing installation:

* ARP registration: a single entry at the new version each time (no duplicates).
* Installed `Teikningayfirferd.exe` and `engine/bim_bridge.exe` hashes changed to the new
  manifest values each upgrade.
* The archived project database (`bim_review.sqlite3`, SHA-256 `00000000…0000`) was
  unchanged; the portable application-data root was untouched.
* One Start-menu shortcut throughout.

---

## J. Preserved data — VERIFIED

| Item | Result |
|---|---|
| Original project database | unchanged (`00000000…0000`) |
| Review history | `accepted` events survived every upgrade and restart |
| DPAPI credential (`deepseek_api_key.dpapi`) | unchanged `00000000…0000` |
| Portable/development `projects.json` | unchanged to the exact pre-closeout hash `00000000…0000` |
| Portable projects | all present (5 project data dirs intact) |
| Source PDF integrity | synthetic drawing `90A272C8…EDB` unchanged after full workflow |

No real user project was migrated, modified or deleted during the closeout.

---

## K. Full regression results

| Suite | Result |
|---|---|
| Rust (`cargo test --features custom-protocol,installed`, GNU) | **46 passed, 0 failed** (43 lib incl. all new isolation/migration tests + 3 integration) |
| Python engine | **708 passed, 3 skipped** (205 s) — matches the Phase 6A baseline |
| TypeScript | `tsc --noEmit` exit 0 |
| Frontend build | Vite production build OK (run inside the Tauri build) |
| NSIS release build | Produced `Teikningayfirferd-Setup-0.5.6-x64.exe` |

Installed-app functional re-check on 0.5.6: create project → local analysis (`grunn`,
extract/index/detect) completed with 2 findings → PDF report via the **native save dialog**
(7 pages, 2 findings, 5 evidence images); source PDF hash unchanged.

---

## L. Final adversarial review

A focused, independent, read-only re-review of the corrected surfaces returned
**NO_FINDINGS**: all seven original defects FIXED, and its own four follow-up findings
(migration over-rejection of the foreign root, `Cargo.lock` not restored, portable publish
not pre-checked/rolled back, migration fail-open on a non-canonical own root) FIXED and
re-verified. No new defect, dead code or regression was found. TOCTOU windows (reparse scan
vs copy) and the unsigned-installer status remain documented limitations, not defects.

---

## M. Final installed-application readiness assessment

The corrected, uniquely-versioned installer is **delivered and tested on this workstation**.
The installed application starts, reports the correct version (0.5.6), runs the current
frozen PyMuPDF engine from the install location, and completes the full offline synthetic
review and PDF-report workflow. Installed and portable data are strictly separated in both
directions; upgrade and uninstall preserve projects, review history and DPAPI credentials; a
real in-place upgrade was exercised; the release workflow is reproducible, refuses duplicate
versions, restores tracked files, and does not silently ship a stale engine.

**Residual NOT VERIFIED (unchanged from the Phase 6C report):** the native "Nýtt verkefni"
folder-picker dialog itself is not automated (the project is created through the same backend
command the picker feeds); GUI-driven stop/resume is not exercised (the deterministic run
completes too fast); the report is inspected via PyMuPDF rather than an external viewer; the
WebView2-missing branch is implemented but not runtime-triggered. **Signing:** unavailable, so
the installer is unsigned (verify the SHA-256 in §H). The bundled engine is frozen from this
developer machine's Python/PyMuPDF.

```
PHASE 6C ACCEPTED — INSTALLED APPLICATION AND RELEASE WORKFLOW VERIFIED
```

All installation, upgrade, uninstall, data-integrity, engine-bundling, isolation, migration
safety and release-workflow items were executed and verified on the development PC, and the
closeout review findings are all resolved. The residual items above are acceptance-mechanics
limitations (interaction automation, signing), not installation, data-integrity, or release
failures.
