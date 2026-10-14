# PHASE 6D — REVIEW-FIX COMPLETION REPORT (release 0.5.14)

Follow-up to the Phase 6D UI stabilization. Fixes the eight findings from the
uncommitted-changes review, under the owner's constraints (preserve content-bound
cloud consent, no enforcement weakening, copy-only legacy import, no scope creep).
Classes: **CODE CHANGE**, **TEST**, **INSTALLED VERIFY**, **GUI VERIFY**,
**UNVERIFIED**.

---

## 1. Code changes (CODE CHANGE)

| # | Finding | File(s) | Change |
|---|---|---|---|
| F1 | GUI consent fails open | `desktop/src/views/verkefni.ts` | `const consent = project.cloud_consent ?? "required";` — a legacy/demo payload with no `cloud_consent` now resolves to `required` (fail closed) instead of `authorized`. |
| F1b | Demo reverted to `required` after authorize | `desktop/src/demo.ts` | Demo keeps a mutable `cloudAuthorized` flag; `listProjects`/`setCloudAuthorization` stamp `cloud_authorized` + `cloud_consent` so the authorized state persists in the harness (mirrors the backend). |
| F2 | `list_projects` re-hashed folders | `desktop/src-tauri/src/commands.rs` | `list_projects` now maps `with_recorded_consent` (new, filesystem-free `recorded_consent_state`) instead of the live `with_consent`. Registered projects still detect fingerprint drift; imported/migrated projects are trusted on the list path only. **Enforcement unchanged**: `start_analysis` still calls the authoritative `consent_state`, and the engine re-hashes each source file before rendering (`visual_controller._verify_source_unchanged`). |
| F3 | Whole-file hash allocation | `desktop/src-tauri/src/commands.rs` | `sha256_file` streams in 1 MiB chunks (was `std::fs::read`); `verify_copy` semantics (tamper/missing/extra detection) unchanged. |
| F4 | Installed build skipped legacy import | `desktop/src-tauri/src/paths.rs` | The `is_installed()` branch of `app_root` now calls `import_legacy_if_absent(&root, legacy_app_data_dir)` before returning. Copy-only, `!dst.exists()` guarded, idempotent; never moves or overwrites. |
| F5 | Visual completeness classified twice | `desktop/src/views/verkefni.ts` | `computeStages()` ORs the backend verdict `job?.visual_incomplete` into `visualIncomplete`/`doneStage`, so the "done" stage can never show clean while the backend reports incomplete. |
| F6 | Unused imports | `bim_engine/vision_qualification_holdout.py`, `tests/test_phase6d_comparison_acceptance.py`, `tests/test_phase6d_followups.py` | Removed `import json` / two `import pytest`. |

## 2. Automated tests (TEST)

| Suite | Result |
|---|---|
| `tsc --noEmit` | exit 0 |
| `test:layout` (contract, incl. new consent/completeness guards) | **27/27 passed** |
| `test:layout:browser` (rendered geometry) | **PASSED** at 1920×1080 / 1600×900 / 1366×768 / 1180×720 |
| Python `python -m pytest -q` | **751 passed, 6 skipped** |
| Rust `cargo test --features custom-protocol,installed` | **59 lib + 3 integration = 62 passed, 0 failed** (exit 0) |

New targeted regression coverage added:
- `commands::cloud_authorization_tests::recorded_state_matches_authoritative_for_registered_projects`
- `commands::cloud_authorization_tests::recorded_state_does_not_hash_imported_project_folders`
  (proves the list path returns `Authorized` without filesystem access while the
  authoritative path fails closed to `Stale`)
- `paths::tests::import_legacy_copies_only_absent_and_never_overwrites`
  (copy-only, existing files preserved, legacy files not moved, idempotent)
- `layout_contract_test.mjs`: frontend consent fails closed; no "upgrade missing
  consent to authorized"; done stage defers to `job.visual_incomplete`.

## 3. Independent review of the fixes (TEST)

A separate adversarial reviewer re-ran the suites and traced each fix. Verdict:
**ALL FIXES SOUND**. It confirmed: streaming digest identity incl. empty/partial
files; `verify_copy` still detects tamper/missing/extra; `recorded_consent_state`
can never report `Authorized` for revoked/legacy projects; `start_analysis`
authority unchanged; engine re-hash before transmission at
`visual_controller.py:382-403` via `_open_source`; `import_legacy_if_absent`
copy-only and safe in the installed branch; removing the `pytest` imports breaks
no fixture/marker (`pytest --collect-only` OK). Its one non-blocking finding — the
demo read path reverting to `required` — was then fixed (F1b).

## 4. Installed application verification (INSTALLED VERIFY)

Built with the existing GNU-only Tauri 2 toolchain and the accepted Phase 6C
release process; engine re-frozen (SHA changed vs 0.5.13, confirming rebuild).

```
Installer : dist\phase6c\release\Teikningayfirferd-Setup-0.5.14-x64.exe
Size      : 27,210,745 bytes
SHA-256   : 74E22271AD718E88EDAB3B291DDD88E20973633DA1D8150AF9410566ED1DC795
exe       : 941AA6E0454E7102686B3513B51433872C4AB1A778CCE12538477F73AB7112C6
engine exe: B2A421F324D272E5765DA6E353EBFE3E15C574D22F6663A867D46A56036CE2B9
engine tree: 89e12668cea5be05608e1445cf3c19d49cc77bc0b4598bbaa2270975aa7ef320 (29 files)
Manifest  : dist\phase6c\release\build-manifest-0.5.14.json
```

- Installed silently (`/S`), normal user, no admin. ARP "Teikningayfirferð"
  version = **0.5.14**; installed exe/engine-exe/engine-tree SHAs == manifest.
- Start-menu shortcut targets the installed exe.
- **Data preserved, byte-identical** vs the pre-install baseline:
  - installed data root `projects.json` `00000000…0000` and data tree `00000000…0000`
  - portable `projects.json` `00000000…0000`
  - DPAPI blob `00000000…0000` (unchanged → existing DeepSeek key still resolves
    with no re-entry; precedence stored > environment > none)
  - DEMO21 real folder: **116 PDFs**, unchanged.

## 5. Actual GUI interaction tests (GUI VERIFY)

Native (non-admin) drive of the **installed 0.5.14**: launch via Start-menu
shortcut, `MoveWindow`, `SetWindowPos(TOPMOST)`, real `mouse_event` wheel input,
real screen capture (`.kilo/evidence/native_gui_capture.ps1`).
`native-verkefni-wheel-scroll.png` shows the previously-clipped Greining section
and the `Hefja greiningu` / `Halda greiningu áfram` buttons reached by a real
mouse wheel — confirming the original defect remains fixed in 0.5.14. Dev-harness
rendered geometry was re-run and passed at four window sizes.

## 6. Unverified (UNVERIFIED)

- The installed branch's call to `import_legacy_if_absent` cannot be unit-tested
  end-to-end because `is_installed()` is a compile-time constant; the helper's
  copy-only contract is unit-tested, and the installed branch was code-reviewed.
- The F2 list-path change has not been exercised against a real imported +
  cloud-authorized project on disk (no such project exists in the current data);
  its behavior is covered by unit tests and code review.
- Exhaustive native clicking of every dialog remains a short owner spot-check
  (unchanged from the prior report).
- The installer remains unsigned (verify by SHA-256).

## 7. Constraints honored

Content-bound consent and pre-transmission enforcement preserved (F2 relies on
the engine's per-file re-hash); no consent weakening; legacy import is copy-only
and non-destructive; no change to the DeepSeek analysis strategy; no USER
installer; no DEMO21 analysis run.

## Final classification

```
ACCEPTED — UI STABILIZED, REVIEW FINDINGS RESOLVED, NEW INSTALLED DEV RELEASE (0.5.14) VERIFIED
```
