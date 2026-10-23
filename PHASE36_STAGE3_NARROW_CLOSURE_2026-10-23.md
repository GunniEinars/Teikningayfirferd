# Phase 36 — Stage 3 Narrow Closure (2026-10-23)

**Status: SELF-REVIEW. Not independently accepted.** This report closes only the
two residual findings from the Stage 3 technical review plus the requested
verified-snapshot lifecycle hardening. It does not start Stage 4, does not change
the installed applications/databases, does not enable OCR in normal analysis and
does not package OCR.

## 1. Pre-edit checkpoint

A complete pre-edit recovery checkpoint was created **outside** the repository at:

`C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage3-narrow-closure-2026-10-23T181455Z`

Verified contents (`CHECKPOINT.txt`):

- 994 staged source/documentation files (tracked + untracked), vendored OCR models
  and manifests included; build outputs, virtual environments, `node_modules`,
  `dist` and production data excluded.
- `working-tree-source.zip` SHA-256:
  `CE9641D9CEF4B93B7FBFA8BA996C44643F08881D5A53C3805A8E6D52DB11FB2A`
- `repo-head.bundle` SHA-256:
  `8614D827588DA8808722B3BA227137B8F0B56859A5FDDCBED2FFE7915E100BD5`
- Pre-edit HEAD: `000e95fad5bc1289e51670997dc23e2d4931547e`
- Full `git status --porcelain` saved as `status-porcelain.txt`.

The earlier pre-Stage-3-final-remediation checkpoint was also verified at its
actual external location
`C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage3-final-remediation-2026-10-23T104933Z`
(HEAD, status and source archive present). Its absence from the repository is not
a missing backup.

## 2. Changed files

Production / tests / documentation changed in this narrow closure:

- `bim_review_engine/bim_engine/constants.py` — schema v17.
- `bim_review_engine/bim_engine/storage.py` — additive v17 migration.
- `bim_review_engine/bim_engine/analysis_coverage.py` — current-pass identity
  snapshot projection, conflict/ambiguity counters, selected vs resolved,
  stale-identity handling.
- `bim_review_engine/bim_engine/indexing.py` — identity snapshot creation, pass id
  in evidence, deterministic runtime close through `index_run` `finally`.
- `bim_review_engine/bim_engine/index_store.py` — pass snapshot columns.
- `bim_review_engine/bim_engine/ocr_store.py` — pass/run snapshot persistence.
- `bim_review_engine/bim_engine/ocr_integration.py` — snapshot ownership root,
  marker, startup sweep, budgets, context-manager close, source integrity.
- `bim_review_engine/bim_engine/config.py` — snapshot budgets/staleness fields.
- `bim_review_engine/tests/test_stage3_narrow_closure_2026_10_23.py` — new.
- `bim_review_engine/tests/test_stage3_snapshot_lifecycle_2026_10_23.py` — new.
- `bim_review_engine/tests/test_ocr_stage3_real.py` — real OCR competing-value
  and success→failed-current-pass checks.
- `bim_review_engine/tests/_stage3_real_fixtures.py` — conflict fixture.
- `bim_review_engine/tests/test_migration.py`, `tests/test_ocr_storage.py` —
  schema-version assertions.
- `bim_review_engine/requirements-ocr.txt` — ASCII comment (dependency contract
  unchanged).
- `AGENTS.md`, `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `OPERATIONS.md`,
  `SECURITY.md`, `CHANGELOG.md` — factual updates.
- `snapshots/phase5h/phase5h-baseline-manifest.json`,
  `snapshots/phase5i/phase5i-integrity.json`,
  `snapshots/phase6d/code-registry-history.json` — additive registry
  transitions only.
- This report.

No new runtime dependency was added.

## 3. F1 — current-pass identity coverage

**Before (reproduced):** pass A resolved A-101; the same run re-indexed with a
failing page reported `unread`/`not_analyzed` but `analysis_coverage` still
counted pass A's live identity as pass B's resolved identity, including
OCR-supported provenance.

**Root cause:** `build_coverage_summary` read the single live
`drawing_identities` row for the run; the pass row only bounded read coverage.
When a pass succeeded, its write replaced the live identity, so an earlier pass's
identity/provenance was also erased from historical reporting.

A v16 pass row recorded only `identity_status`; it had no field that could retain
the selected identifier and its provenance after the live identity row was
replaced. Schema v17 is an additive snapshot column on the existing coverage
rows, not a redesign of the pass model.

**Fix:** schema v17 adds a compact `identity_snapshot_json` to the run-scoped and
pass-scoped coverage rows. The pass that interprets a page writes its own
snapshot (`coverage_pass_id`, selected identifier, agreement, admitted
title-block hypotheses, source SHA-256, provenance). Coverage reads the selected
pass's snapshot:
- a failed current pass has no current selection and reports zero
  `selected_pages`, `resolved_pages`, `title_block_confirmed_pages` and
  `ocr_supported_pages`, with the historical live identity counted only as
  `stale_identity_pages`;
- a successful pass (including a warm-cache revalidation) writes a new snapshot
  and is counted for that pass;
- pass A keeps its own snapshot and still reports its original resolution;
- no historical identity row is deleted.

**After:** focused regressions prove enabled→failed, enabled→disabled, cache
reuse, same-run retry and interruption isolation
(`tests/test_stage3_narrow_closure_2026_10_23.py`).

## 4. Conflicting title-block evidence

**Before (reproduced):** native title block A-101 and OCR title block A-201 kept
native A-101 as the selected identity, with both observations and the ambiguity
stored, but `identity_coverage` reported zero `conflicting_pages` and zero
`ambiguous_pages`. The projection only compared filename vs selected title block;
it never inspected admitted title-block candidates.

**Fix:** the coverage projection reads the pass snapshot's admitted
`identifier_hypotheses` (existing evidence model):
- two or more distinct admitted title-block identifiers →
  `competing_titleblock_pages`;
- distinct evidence origins (native vs OCR) → `conflicting_pages`;
- any admitted competition or explicit persisted ambiguity → `ambiguous_pages`,
  and the page is not `fully_analyzed`;
- `selected_pages` is reported separately from `resolved_pages` (clean,
  confirmed);
- native selection is preserved; the competing candidate is not promoted to the
  live identity, graph keys, references or findings;
- filename-only, native/OCR agreement, same-source ambiguity and genuine
  no-conflict cases remain distinct.

**After:** focused tests cover native/OCR conflict, native/OCR agreement,
same-source ambiguity, filename-only identity, genuine no-conflict and a body
reference outside the title block.

## 5. Verified source snapshot lifecycle

The immutable, hash-verified source-snapshot design is unchanged. The lifecycle
now has:

- an app-owned root: `<data_dir>/ocr_source_snapshots/run-<random>/`;
- an ownership marker (kind, layout version, random root id, pid, host, run id);
- deterministic removal on `OcrRuntime.close()`, called through `index_run`'s
  `finally` and supported by `with OcrRuntime(...)`;
- a bounded startup sweep (`cleanup_stale_snapshot_roots`) limited to 64 entries
  and 8 GiB scanned per pass; only marker-matching roots directly under the
  app-owned base are candidates;
- conservative liveness: a live same-host PID is never deleted; a dead same-host
  owner is reclaimed; a different/uncheckable host waits for the configured
  staleness window; unowned, malformed, linked, junction/reparse or unexpected
  paths are preserved;
- per-runtime byte budget (2 GiB default) and minimum free space (256 MiB
  default); exhaustion raises before any unverified read;
- source SHA-256 re-verification after copy; a source changed during copy is
  rejected and the partial snapshot removed;
- no `atexit` reliance and no production/user file deletion.

Retention is therefore: **for the life of the runtime, plus safe reclamation of
crash leftovers at a later OCR runtime start**. Immediate cleanup after an
abnormal process exit is not guaranteed.

Tests cover normal completion, exceptions/context exit, cancellation,
crash-orphan detection, active-run preservation, byte/free-space exhaustion,
cleanup idempotency, unowned/unexpected/linked paths and tamper rejection.

## 6. Run/pass historical isolation

- Pass rows and their identity snapshots are append-only history.
- A selected pass is identified by `pass_id`; a run-scoped latest-row pointer is
  retained for current reporting.
- A failed/disabled/interrupted pass cannot inherit an earlier pass's identity,
  resolved count or OCR-supported provenance.
- A later successful pass cannot erase the earlier pass's snapshot.
- Source-hash agreement is checked between the pass row and the snapshot.

## 7. Existing engine regression results

Final standard Python suite: **2,049 passed, 12 skipped** in 949.51 s.

Focused Stage 3 suite (closure, remediation, narrow closure, snapshots,
migration, OCR storage): **90 passed**.

The existing PyMuPDF extraction, Shapely/GEOS geometry, rule, reference, graph,
evidence, provider/consent mock, migration and coverage tests are included in the
full Python suite above; no skipped test is reported as passed.

## 8. OCR and qualification results

Focused real OCR checks:

- real local OCR competing-title-block value retained while native A-101 authority
  remained selected;
- real success→failed current-pass identity isolation.

Full real local OCR suite (network blocked, RapidOCR/ONNX, isolated venv):
**23 passed** in 802.38 s. OCR-enabled qualification suite: **5 passed** in
15.14 s.

Existing Stage 1/2/3 qualification and closure tests are included in the full
suite or run separately with the OCR venv. No A0 benchmark was rerun because this
change does not modify recognition/performance behavior.

## 9. Desktop / Rust / provider safety

Desktop typecheck passed; layout **99/99**, analysis status and analysis-copy
contracts passed. Rust/Tauri: **157 passed, 1 ignored**. Packaging safety
contracts passed (workspace paths, release publication, qualification, toolchain;
one pre-existing symlink scenario skipped on this host). No desktop, Rust/Tauri,
bridge, provider, consent, packaging or installer behavior was intentionally
changed. The deterministic network-import
guard passes (`socket` is not imported by `ocr_integration.py`; host identity uses
environment/`os.uname`).

## 10. Documentation and registry

- README: Stage 3 row and status section updated (v17, identity snapshots,
  conflict coverage, snapshot retention).
- ARCHITECTURE: invariants, schema v17, Stage 3 narrow-closure section.
- TESTING: migration v17, narrow-closure tests, real OCR additions.
- OPERATIONS: pass snapshots, conflict diagnostics, snapshot retention/budgets.
- SECURITY: snapshot ownership, permissions, non-following cleanup, source hash.
- CHANGELOG: narrow-closure entry.
- AGENTS: staged-work summary and Phase 36 pointer.
- Phase 5H/5I/6D registries: `constants.py` hash transition and Phase 5H manifest
  manifest-hash transition appended; historical entries and frozen artifacts are
  unchanged.
- `requirements-ocr.txt` comment changed to ASCII; dependency contract unchanged.

## 11. Remaining technical limitations

- The real 44-drawing corpus is **not verified**.
- Dense A0 recognition/performance is not universally solved and no new A0
  benchmark was run.
- Real deskew necessity is not universally established; the measured limitation
  remains.
- The real OCR mixed fixture's competing value was not admitted as a scored
  title-block candidate in that specific geometry; the admitted conflict
  projection is proven with the deterministic fused fixture. This is recorded as
  a fixture limitation, not a claimed real-corpus result.
- Snapshot cleanup after a hard crash is deferred to the next OCR runtime start.
- v16 pass rows written before this change have no identity snapshot and use the
  compatibility fallback; they cannot be retroactively given provenance.
- V2 job-layer OCR pause/resume, Stage 4–7 and installer packaging remain future
  work and were not started.
- Status remains **SELF-REVIEW**; no independent adversarial approval is claimed.

## 12. Production safety

Installed MAIN 0.7.8, accepted installer 0.7.9, `%LOCALAPPDATA%\Teikningayfirferd`,
production databases, DEMO21 projects and existing backups were not modified,
migrated, reindexed, resumed or deleted. No cloud/provider call was made. No
installer was built, published or installed. No commit or push was performed.

## 13. Readiness

The remaining decision is for an independent adversarial reviewer. This report
does not certify its own work.

**STAGE 3 NARROW CLOSURE PASSED — READY FOR FINAL ACCEPTANCE**

This is the implementer's self-assessment. It is not independent approval and
does not start Stage 4.

## Addendum — additive corrections (2026-10-23, Phase 37)

This report is preserved as historical evidence. Four statements above were
incomplete or wrong; they are corrected here rather than rewritten in place:

1. **Persisted ambiguity (B1).** §4 said an admitted competing title-block
   identifier made the page ambiguous and not `fully_analyzed`. That was true of
   the aggregate `analysis_coverage` projection, but the persisted
   `analysis_run_pass_completeness` row still recorded `identity_status=resolved`
   and `page_status=fully_analyzed`. `PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`
   records the defect and the fix that makes persisted and aggregate state agree.
2. **Historical v16 attribution (A1).** §6 and §11 described the v16
   compatibility fallback as requiring a current-pass interpretation status. In
   fact the fallback accepted any live identity created after the pass started,
   so a later pass's identity could be credited to an older pass. Phase 37
   replaces that with a completed, non-overlapping pass-window rule and reports
   unproven attribution as stale/unresolved.
3. **Packaging skips.** §7/§9 reported one skipped packaging scenario. The
   accurate count is **two**: `release_publish.tests.ps1` Scenario P (symlink
   creation not permitted) and `qualification.tests.ps1` (no historical release
   artifact present to test duplicate refusal).
4. **Checkpoint count.** §1 records `entries=994`. The archive has **995 ZIP
   entries = 994 files + one directory entry** (`.kilo\worktrees\antique-morocco\`).
   All 994 file hashes match the staging tree; the ZIP SHA-256 matches
   `CHECKPOINT.txt`; no file is missing or extra. The recorded count was a
   file-only count, not a ZIP-entry count. The immutable checkpoint was not
   modified. New checkpoints record both file and directory entry counts
   explicitly.

