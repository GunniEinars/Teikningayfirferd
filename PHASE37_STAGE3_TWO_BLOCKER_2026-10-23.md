# Phase 37 — Stage 3 Final Two-Blocker Closure (2026-10-23)

**Status: SELF-REVIEW. Not independently accepted.** This report closes only the
two defects found by the latest separate-session adversarial review (A1 and B1)
and the associated documentation/evidence discrepancies. It does not start
Stage 4, does not change the installed applications/databases, does not enable
OCR in normal analysis and does not package OCR. Schema remains **v17**.

## 1. Pre-edit recovery checkpoint

A complete pre-edit checkpoint was created **outside** the repository at:

`C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage3-two-blocker-2026-10-23T211536Z`

Verified contents:

- 966 staged files (documents, source, tests, manifests, vendored OCR models,
  `.kilo` configuration/evidence and Git state); build outputs, virtual
  environments, `node_modules`, `target`, `dist`, `bim_review_engine/data` and
  production data excluded.
- ZIP entries: **984 = 966 files + 18 directory entries**.
- `working-tree-source.zip` SHA-256:
  `07E317240CCDE4A0BD2A17E216BFB809E7A0A1986D646593D8093598E0EA7403`
- `repo-head.bundle` SHA-256:
  `C8C220FD01649B50D6E26E4343CB249B1C7621F2C261FBFCE4457406546E80D2`
- Pre-edit HEAD: `000e95fad5bc1289e51670997dc23e2d4931547e`
- `MANIFEST.sha256` per-file hashes; all 966 files matched the live pre-edit
  tree and all 966 ZIP file entries.
- `git bundle verify` reports the bundle is okay.
- `git status --porcelain` saved as `status-porcelain.txt`.

The earlier checkpoints were verified at their external locations; none was
modified. The immediately preceding checkpoint
`teikningayfirferd-pre-stage3-narrow-closure-2026-10-23T181455Z` was re-verified:
ZIP SHA-256 matches `CHECKPOINT.txt`, all **994** file entries match the staging
tree, and the bundle is okay. Its ZIP has **995 entries = 994 files + 1 directory
entry** (`.kilo\worktrees\antique-morocco\`). The `entries=994` record was a
file-only count, not a missing or extra file. The immutable checkpoint was not
modified; the reconciliation is recorded additively in PHASE36 and here.

## 2. Changed files

Production:

- `bim_review_engine/bim_engine/analysis_coverage.py` — shared
  `identity_status_from_evidence`; timestamp-parsed, fail-closed v16
  pass-window attribution; `created_at` selected with the live identity row.
- `bim_review_engine/bim_engine/indexing.py` — native path uses the shared status
  decision and downgrades an unresolved/ambiguous/insufficient applicable
  identity from `fully_analyzed`; passes identity evidence to interpretation.
- `bim_review_engine/bim_engine/ocr_integration.py` — `identity_status_for`
  delegates to the shared decision and accepts identity evidence.
- `bim_review_engine/bim_engine/ocr_store.py` — an ambiguous interpretation
  downgrades a fully analyzed page to `partially_analyzed`.

Tests:

- `bim_review_engine/tests/test_stage3_two_blocker_2026_10_23.py` — new A1/B1
  regressions with genuine v16 databases, production migration, production
  indexing and persisted SQLite assertions.
- `bim_review_engine/tests/test_migration.py` — explicit v17
  `identity_snapshot_json` column assertions and NULL preservation.

Documentation / evidence:

- `README.md`, `ARCHITECTURE.md`, `OPERATIONS.md`, `TESTING.md`, `AGENTS.md`,
  `CHANGELOG.md`.
- `PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md` — additive correction only;
  historical claims preserved.
- This report.

No schema version, dependency, provider, packaging or installer change.

## 3. A1 — historical v16 pass attribution

**Before (reproduced against the pre-edit checkpoint):** a genuine v16 database
had Pass A (window 10:00–10:10) and Pass B (11:00–11:10), with the live
`drawing_identities` row written by Pass B at 11:05 (`B-202`). Querying Pass A
returned `selected_pages=1` and `resolved_pages=1`: the later live identity was
invented as Pass A's resolution.

**Root causes:**

1. The legacy fallback accepted `identity.created_at >= pass.started_at` with no
   upper bound and no check for another pass's window.
2. When a timestamp was missing, the fallback returned `True`.
3. The coverage query did not select `created_at` at all, so the fallback saw
   `None` for every live identity and failed open.

**Fix:** for a v16 row without a pass marker or snapshot, attribution now
requires all of:

- the selected pass is `completed` and has parseable `started_at`/`completed_at`;
- `started_at <= identity.created_at <= completed_at`;
- no other pass for the run has a window containing `created_at`; a missing or
  unparseable boundary is treated as possible overlap;
- the pass row is `resolved` and the source SHA-256 agrees when both sides carry
  one.

A v17 snapshot or explicit `coverage_pass_id` remains authoritative. Unproven
attribution is reported as `stale_identity_pages` plus `unresolved_pages`; no
historical row is deleted or rewritten.

**After (fixed tree):**

| Query | selected | resolved | unresolved | stale | status |
|---|---:|---:|---:|---:|---|
| Pass A (did not write live row) | 0 | 0 | 1 | 1 | partially_analyzed |
| Pass B (wrote live row at 11:05) | 1 | 1 | 0 | 0 | fully_analyzed |

Regressions cover two historical passes with different identities, a later live
identity that must not be assigned to an earlier pass, a demonstrably
attributable historical identity (Pass A identity created in its own window, with
a later failed pass), missing completion, missing identity timestamp, overlapping
windows, a new v17 snapshot pass, a failed same-run re-index, and the v16→v17
migration preserving every original row.

## 4. B1 — persisted ambiguity must override resolution

**Before (reproduced against the pre-edit checkpoint):** native `A-101` and
admitted OCR `A-201` were both retained as admitted title-block observations, and
aggregate coverage reported `ambiguous_pages=1` with
`coverage_status=partially_analyzed`, but the persisted pass row recorded:

```
analysis_run_pass_completeness: identity_status=resolved, page_status=fully_analyzed
analysis_run_completeness:      identity_status=resolved, page_status=fully_analyzed
```

**Root causes:**

1. `identity_status_for` returned `resolved` whenever `full_identifier` was
   present, before considering ambiguity.
2. `record_interpretation` did not downgrade `fully_analyzed` for an ambiguous
   interpretation.

**Fix:** `identity_status_from_evidence` is now the single decision used by the
native, fused and OCR paths. It evaluates explicit ambiguity and admitted
competing title-block hypotheses **before** `full_identifier`; only admitted
title-block hypotheses count, so unadmitted OCR noise cannot create a conflict.
`record_interpretation` (and the native path) downgrade `fully_analyzed` to
`partially_analyzed` for a materially ambiguous applicable identity. Native
selection remains in `drawing_identities`; both observations remain evidence;
the competing value is never promoted to a graph key, reference target or
finding.

**After (fixed tree, actual persisted rows):**

```
analysis_run_pass_completeness:
  identity_status=ambiguous
  page_status=partially_analyzed
  source_file_sha256=d9ee5f80ca6707675f009b803ba00d02cddde008534f2ee475170c87579322d0
analysis_run_completeness:
  identity_status=ambiguous
  page_status=partially_analyzed
drawing_identities:
  full_identifier=A-101
  titleblock_identifier=A-101
  normalized_identifier=A-101
identity_coverage:
  selected_pages=1, resolved_pages=0, ambiguous_pages=1,
  conflicting_pages=1, competing_titleblock_pages=1
coverage_status=partially_analyzed
```

Regressions cover the native/OCR conflict, two agreeing title-block
observations, native-only unambiguous identity, filename-only identity, OCR-only
identity with stated confidence, unadmitted OCR body noise, the exact persisted
`page_status`/`identity_status`/counter/evidence/source rows, and historical pass
integrity after a later competing-identity pass.

## 5. v16→v17 compatibility

The migration regressions build a real v16 schema (v1..v16), insert historical
run/page/pass/completeness/identity rows, then open the database through the
production `Database.init_schema()` path. Asserted:

- `identity_snapshot_json` exists on `analysis_run_completeness` and
  `analysis_run_pass_completeness`; it is not added to legacy
  `analysis_completeness`.
- Every historical pass, completeness and identity row is preserved verbatim;
  historical snapshots remain NULL.
- `PRAGMA foreign_key_check` is empty and `PRAGMA integrity_check` is `ok`.
- No snapshot is fabricated for a historical pass.

## 6. Test results

**Baseline reproduction (pre-edit checkpoint).** The two new focused tests were
run against the extracted pre-edit engine: both failed, proving the defects
existed before the change (`selected_pages: 1` for the older v16 pass; persisted
`identity_status=resolved`/`page_status=fully_analyzed` for the admitted
conflict).

**Fixed tree:**

| Suite | Result |
|---|---|
| New two-blocker regressions | **14 passed** |
| Focused Stage 3/migration/OCR group (includes the new file) | **124 passed, 1 skipped** |
| Related indexing/identity/reference/storage/native/OCR suites | **111 passed, 4 skipped** |
| Full Python engine suite | **2,063 passed, 12 skipped** in 829.60 s |
| OCR-enabled qualification | **5 passed** |
| Real local RapidOCR suite (network blocked, isolated venv) | **23 passed** in 998.28 s (0 skipped) |
| Desktop `npm run typecheck` | passed |
| Desktop layout contract | **99/99 passed** |
| Desktop analysis status / analysis copy contracts | **passed** (5 states; 11 exact strings + 20 labels) |
| Rust/Tauri `cargo test` | **157 passed, 1 ignored** |
| Packaging workspace/release/qualification/toolchain | all scenarios passed; **2 host-dependent skips** |

The 12 full-suite skips are the pre-existing real-model/qualification/module
skips; no skipped test is reported as passed. The 1 focused skip is
`test_ocr_remediation.py`'s symlink-creation scenario, which this host does not
permit. The 4 related skips are the real-RapidOCR-absent checks in the base
environment; they are exercised separately in the OCR venv (23 passed).

The packaging skips are:

1. `release_publish.tests.ps1` Scenario P — symbolic-link creation is not
   permitted on this host.
2. `qualification.tests.ps1` — no historical release artifact is present to test
   duplicate-refusal behaviour.

No A0/A1 OCR performance benchmark was rerun; this change does not modify
recognition, rendering or snapshot lifecycle behavior.

## 7. Documentation and checkpoint reconciliation

- `TESTING.md` now documents the v17 column assertion that actually exists, the
  two-blocker regressions, and the accurate packaging skip count.
- `ARCHITECTURE.md` records the persisted/aggregate status correction and the
  fail-closed legacy v16 attribution rule.
- `OPERATIONS.md` states that an admitted competing title-block observation
  persists as ambiguous/partial and how legacy v16 attribution is diagnosed.
- `README.md` and `AGENTS.md` point to PHASE37 and describe the corrected
  contract.
- `CHANGELOG.md` gains this section and an additive correction to the earlier
  packaging-skip count.
- `PHASE36` gains an additive correction section; its original claims and the
  failed PHASE34 gate remain preserved as historical evidence.
- The historical checkpoint count discrepancy is reconciled as a file-only
  count versus ZIP entries (994 files + 1 directory entry = 995 entries). No
  immutable checkpoint was modified.

## 8. Production safety

Installed MAIN 0.7.8, accepted installer 0.7.9,
`%LOCALAPPDATA%\Teikningayfirferd`, production databases, DEMO21 projects and
existing backups were not modified, migrated, reindexed, resumed or deleted. No
cloud/provider call was made. No installer was built, published or installed.
No commit or push was performed. All tests used disposable temp directories and
synthetic PDF fixtures.

## 9. Remaining limitations

- The real 44-drawing corpus remains **not verified**.
- The real OCR mixed fixture's competing value is still not admitted as a scored
  title-block candidate in that specific geometry; the admitted conflict is
  proven with the deterministic fused fixture. This is unchanged.
- Historical v16 passes with no marker and no snapshot can be reported only as
  stale/unresolved when their window/provenance cannot be proven; they cannot be
  retroactively given certainty.
- Dense A0 recognition/performance is not re-benchmarked because this change does
  not modify inference or rendering.
- Snapshot cleanup after a hard crash remains deferred to the next OCR runtime
  start.
- Status remains **SELF-REVIEW**; no independent adversarial approval is
  claimed.

## 10. Readiness

The two reported blockers are closed with narrow production changes and
persisted-row evidence. The remaining decision is for an independent adversarial
reviewer. This report does not certify its own work and does not start Stage 4.

**STAGE 3 FINAL TWO-BLOCKER REMEDIATION PASSED — READY FOR ACCEPTANCE**

This is the implementer's self-assessment. It is not independent approval.
