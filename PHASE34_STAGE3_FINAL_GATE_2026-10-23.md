# Phase 34 - Stage 3 Final Acceptance Gate (2026-10-23)

**Status: STAGE 3 FINAL GATE FAILED - CORRECTNESS OR SAFETY BLOCKER FOUND**

> This failed-gate record is preserved as history. The targeted F1–F10
> remediation and its evidence are in
> [`PHASE35_STAGE3_CLOSURE_2026-10-23.md`](PHASE35_STAGE3_CLOSURE_2026-10-23.md).
> The closure remains a **SELF-REVIEW**; this document's failed status is not
> rewritten.

This is the final adversarial gate for the uncommitted Stage 3 native/OCR
fusion work. It is a **SELF-REVIEW**: a separate review session using the same
toolchain, not an organizationally independent reviewer and not an independent
human. The real OCR suite was independently re-executed; the implementation
handover was not accepted as evidence.

## 1. Starting state

- Repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
- `HEAD`: `000e95fad5bc1289e51670997dc23e2d4931547e` (2026-10-20,
  `docs(phase30): record real dirty-release refusal proof`)
- Stage 3 is uncommitted: **35 tracked files modified, 31 untracked files**,
  `35 files changed, 3652 insertions(+), 260 deletions(-)` plus the new OCR
  engine/model/tests/reports.
- Installed data was not touched. `%LOCALAPPDATA%\Teikningayfirferd` last
  write remained 2026-10-20 10:07:14 during this review.
- Installed MAIN 0.7.8, accepted offline 0.7.9, consent records and backups were
  not rebuilt, migrated or modified.
- `INDEX_RULE_VERSION` remains 2.6.0; schema remains v14.

## 2. Independence classification

**SELF-REVIEW.** No separate reviewer identity or human attestation exists. The
review did, however, independently rebuild an isolated OCR venv from
`requirements-ocr.txt`, re-run the real OCR suite with Python network access
blocked, run the full Python/desktop/Rust/packaging suites, and construct new
synthetic rotated/skewed PDFs. Those runtime results are evidence; they do not
convert this into an independent review.

## 3. The 19 remediation findings

| # | Finding | Gate status | Evidence / residual gap |
|---:|---|---|---|
| 1 | Frozen production OCR activation via spoofed environment | **VERIFIED CLOSED** | `ocr_feature.py` requires the frozen qualification marker; `bridge.rs` removes `BIM_OCR_*` for installed builds; bridge also strips them when `sys.frozen`. |
| 2 | Qualification path validation before filesystem mutation | **VERIFIED CLOSED** | Guard runs before `mkdir`; forbidden roots (`LOCALAPPDATA\Teikningayfirferd`, engine root, engine `data`) are refused; junction test passes; symlink scenario skipped because this host cannot create symlinks. |
| 3 | OCR reads correspond to stored source and verified hash | **PARTIALLY CLOSED** | Rendering/inference is blocked before reading a changed/missing source and no `ocr_lines` are written. But `store.start_run()` and `_register_planned_regions()` already create `ocr_runs`/`ocr_regions` attributed to the **original stored hash** before verification. Repro: changed source leaves an `interrupted` run and pending regions attributed to `6ac9d5f8...`. `PHASE33` section 8's "never attributed to the original hash" is false. |
| 4 | Truncated tile fragment replaced by complete line | **VERIFIED CLOSED** | `test_truncated_pair_is_replaced_by_complete_line`; prefix/suffix scope. |
| 5 | Distinct references suppressed during dedupe | **VERIFIED CLOSED** | `test_distinct_identifiers_are_not_suppressed`; type/location/text all considered. |
| 6 | OCR/native conflict preserves native evidence | **VERIFIED CLOSED** | `test_conflict_keeps_native_identity`; native remains `A-101`, OCR `A-1O1` is conflict evidence. OCR-only identity confidence capped at 0.65. |
| 7 | Tile limits could produce false full coverage | **VERIFIED CLOSED** | Truncated/budget-limited plans force `partially_analyzed`; test passes. |
| 8 | Interrupted OCR marked indexed/completed | **PARTIALLY CLOSED** | Direct cancellation leaves the page pending and regions pending; test passes. A **pending region from an earlier plan** is not scoped to the current run and can set `run_status=interrupted` while the page is indexed because `cancelled` is false (see N3). |
| 9 | Partial rule execution reported as full engineering evaluation | **PARTIALLY CLOSED** | `DetectionController.detect()` reports the single-rule outcome as partial. `DetectionController.status()` recomputes "complete" when all *stored* rules are complete, even if only a subset was selected. Passing the same rule ID `len(ALL_RULES)` times also reports `engineering_rules: complete`. |
| 10 | Malformed page dimensions could exhaust tile planning | **VERIFIED CLOSED (exhaustion)** | Huge finite dimensions are capped arithmetically without materialising tiles. `inf` raises `OverflowError` (caught by `index_page` and recorded as a page limitation); `NaN` yields a full-page plan with a `NaN` bbox, not exhaustion. |
| 11 | Warm cache still rendered every region | **VERIFIED CLOSED** | Warm-cache test proves zero region renders; cache lookup precedes render. Residual risk: key omits the PyMuPDF/ONNX library versions. |
| 12 | Memory/CPU limits not enforced | **VERIFIED CLOSED at code level** | 16 Mpx per image, 128 Mpx aggregate page budget, 64 tiles, 32 regions, grayscale adaptive contrast, 4 intra-op / 1 inter-op thread, serialized engine. Real A0 peak remains ~1.19 GB; production qualification is Stage 6. |
| 13 | Title-block field and identity select different winners | **VERIFIED CLOSED (spatial)** | `TitleBlock.selected_spatial` is reused by identity. With competing labelled fields, `fields["drawing_number"]` can differ, but `identity.ambiguity` records the competition; it is not silent. |
| 14 | Coverage fields not propagated to bridge | **VERIFIED CLOSED** | `_run_index`/`_run_detect` return `analysis_coverage` and `coverage_status`; bridge test passes. Historical run-level truthfulness is still affected by N2. |
| 15 | Quadratic OCR-to-native matching | **PARTIALLY CLOSED** | Spatial/orientation bucket (5x5 cells) exists, but an empty bucket falls back to the entire same-orientation native list, restoring O(n*m) worst case. No dense-page measurement. |
| 16 | Geometry decoded more than once per page | **VERIFIED CLOSED** | One decode per page; test asserts a single `get_page_geometry` call. |
| 17 | Evidence serialization failed / duplicated arrays | **VERIFIED CLOSED** | Canonical `identifier_hypotheses`; removed duplicate `spatial_candidates`/`rejected_candidates` keys; persistence test passes. Docs still describe the removed keys. |
| 18 | Identity/profile normalization drift | **VERIFIED CLOSED** | Shared normalization; `test_profiles_and_identity_share_normalization`. |
| 19 | Real-fixture ground truth unused | **VERIFIED CLOSED** | Real OCR tests assert fixture `truth`; independently re-run. |

**Summary: 15 verified closed; 4 partially closed (3, 8, 9, 15); 11 is closed
but retains a library-version cache caveat; 0 silently accepted.**

*Post-gate remediation (2026-10-23) closes 3, 8, 9, 15 and N1–N5; see §17.
This table and its summary are preserved as the original gate evidence.*

## 4. Newly discovered critical/correctness issues

### N1 - `fully_analyzed` with no drawing identity on a mixed rotated sheet (HIGH)

Synthetic mixed page: native body text + a scanned title block rotated 90
degrees. Real RapidOCR read 5 lines (`DRAWING NO.`, `A-101`, `REVISION`,
`1:50`, `SCALE`), but the title-block parser produced `full_identifier = NULL`
and `titleblock_identifier = NULL`. The persisted completeness row was
nevertheless:

```text
page_status = fully_analyzed
reasons_json = ["all required OCR regions were read"]
ocr_required = true
regions_total = 1, regions_completed = 1, regions_unread = 0
```

This is false full coverage for the drawing-identification contract. The OCR
region completed, but the title-block evidence was unusable. Coverage asks
"were regions read", not "was the drawing identity resolved or explicitly
unresolved". A mixed sheet can therefore be advertised as fully analyzed with
no identity.

Root causes visible in the plan/observations:

- `_planned_regions()` hard-codes `rotation_candidates=(0,)` for raster-only
  tiles and full-page regions; the raster path never asks for 90/180/270.
- Real 90-degree OCR lines are persisted with `orientation = 0` even though
  their bboxes are tall/narrow. Label/value association fails for the rotated
  layout, so no `drawing_number` field is formed.
- `compute_completeness()` does not require a resolved identity (or an explicit
  ambiguity/unresolved reason) before returning `fully_analyzed`.

### N2 - run-level coverage is page-scoped and mutates historical runs (HIGH)

`analysis_completeness` is keyed by `page_uid`, not by analysis run. A later run
over the same source overwrites the row. Reproduction:

1. Run A on a raster A3: `fully_analyzed`.
2. Run B on the same PDF with a cache-miss config and a failing OCR engine:
   `not_analyzed`.
3. `build_coverage_summary(db, run_A)` now returns `not_analyzed`.

The historical run's reported coverage changed from full to not analyzed. This
violates "do not reinterpret historical rows" and the run-level coverage
contract. The same defect allows a disabled-feature run to inherit a previous
OCR run's `fully_analyzed` row.

### N3 - stale OCR regions from an earlier plan pollute completeness (MEDIUM/HIGH)

`recompute_completeness()` and `region_status_counts()` select **all** regions
for a `page_uid`, including region keys from an earlier run/policy that are not
in the current plan. Repro with two required image regions:

- Run A processes both and both fail: `partially_analyzed`, 2 failed regions.
- Run B uses `ocr_max_regions=1` and succeeds on its one planned region, but the
  old failed `region-image-3-1` remains. Run B is still
  `partially_analyzed` (2 total, 1 completed, 1 unread) even though its plan
  required one region and that region completed.
- If the old region is `pending`, the new OCR run is marked `interrupted` while
  the page is still indexed (`cancelled` is false), because only `cancelled`
  makes `index_run` leave the page pending.

A page can therefore stay permanently partial without any current-plan failure,
and an interrupted OCR run can coexist with an indexed page.

### N4 - changed-source provenance rows (MEDIUM)

Verification happens after `start_run`/region registration. A changed source
leaves an OCR run and pending regions attributed to the original stored hash,
although no read occurred. The safe order is: resolve + hash-verify the source,
then create the durable OCR run/regions. This is a narrow provenance fix, not a
schema change.

### N5 - detection status and duplicate rule IDs (MEDIUM)

- `DetectionController.status()` uses only the stored rule states. A single-rule
  detection with that rule completed reports
  `analysis_coverage.engineering_rules = "complete"` even though 8 rules never
  ran.
- `detect(run_id, rule_ids=[ALL_RULES[0].rule_id] * len(ALL_RULES))` reports
  `engineering_rules: complete` because `len(selected) == len(ALL_RULES)` is used
  rather than distinct rule-ID sets.

### N6 - rotated/skewed raster acceptance is not merely unverified; it fails for 90 and skew

See section 6. The report's own limitation says rotated/skewed raster-only is
unproven; the gate additionally shows 90-degree identity failure and a false
full coverage claim for mixed 90 degrees.

### N7 - smaller documented risks

- `ocr_cache` key omits the PyMuPDF/ONNX Runtime library versions.
- `recover_interrupted()` is not scoped to the current analysis run; concurrent
  indexing processes over one database could reset each other's running regions.
- `ocr_lines` keeps prior-generation rows when the model/render changes;
  `get_observations()` can return mixed generations, while fusion correctly uses
  only the current `OcrResult`.
- The same-orientation fallback in fusion matching can be quadratic on dense
  pages; no dense-page measurement exists.

## 5. End-to-end engineering evidence

### Unrotated mixed page (real OCR)

- Source PDF identity re-hashed and matched.
- Native body text extracted; image-dominant title block selected for OCR.
- OCR region clip `[471.5824, 666.9565, 841.9401, 1191.0]`; plan region
  `image-2-0`, 300 DPI, adaptive contrast.
- OCR line `A-101` bbox `[496.8642, 736.4712, 560.0688, 758.6736]`, inside the
  inserted image rect `[471.52, 666.96, 842.0, 1191.0]`.
- Re-rendering the stored clip produced the **same SHA-256** as
  `ocr_regions.render_id`; actual DPI 300; image 1545x2185.
- Evidence crop around the OCR anchor `[408.4665, 627.5724, 648.4665, 867.5724]`
  contains the line bbox; crop 501x501.
- Identity `A-101`; title-block evidence and fused text persisted; references
  and rules then run through the existing path.

### Native-only page

Real native-dense fixture: no OCR required, zero OCR observations, identity
`A-101`, coverage `fully_analyzed`. Native-only regression suite passes
(52 focused tests; full suite 1,992).

### Raster-only page

A3 image-only: OCR lines read, identity `A-101`, coverage
`partially_analyzed` (blank body tiles conservatively unread). This is truthful.

### Scanned reference

Real mixed scanned reference enters `references`; in-collection resolution
`resolved_unique` when the target drawing is present. Scanned reference is not
treated as verified engineering truth.

### Mixed rotated page

Identity `NULL`, coverage `fully_analyzed` - **see N1**. Coordinates themselves
remain in PDF points and inside the image rect; the failure is identity/
orientation/coverage semantics, not a coordinate transform error.

## 6. Rotated and skewed raster results (new synthetic acceptance)

Built with the same real fixtures, only the raster content rotated; real
RapidOCR/ONNX; network blocked by the test guard.

| Case | Identity | Lines/observations | Coverage | Elapsed |
|---|---|---|---:|---:|
| Raster 90 degrees | **NULL** | 5 | partially_analyzed | 20.7 s |
| Raster 180 degrees | `A-101` (0.65) | 6 | partially_analyzed | 20.4 s |
| Raster 270 degrees | `A-101` (0.65) | 6 | partially_analyzed | 24.2 s |
| Raster skew 5 degrees | **NULL** | 12 observations; 6 duplicates suppressed in fusion | partially_analyzed | 20.3 s |
| Mixed 90 degrees | **NULL** | 5 | **fully_analyzed (false)** | 5.7 s |

Observed 90-degree OCR bboxes are tall/narrow (e.g. `A-101` at
`[517.7, 976.7, 539.3, 1048.6]`) but persisted `orientation = 0`. The title-block
hypothesis contains `identifier_candidates: ["A-101"]` but
`titleblock_identifier: null` and `identifier_hypotheses: []`.

Skew 5 degrees: fusion correctly dropped 6 duplicate OCR observations
(`duplicate_ocr_observations: 6`) and retained 6 runs; the DB retains the
per-region evidence (12 rows) by design. Identity remains `NULL`; coverage is
truthfully partial. This is a defensible refusal, but not an acceptance pass for
skewed title blocks.

Low-confidence/ambiguous identifiers: the real ambiguous `0/O` test passes and
does not invent a target; the gate did not find confidence being treated as
engineering truth. Missing/unreadable regions are `unread` or partial, except
for the N1 full-coverage case.

## 7. Native-only regression

- Full Python suite: **1,992 passed, 12 skipped, 0 failed** (909.40 s).
- Focused Stage 2/Stage 3/remediation suites: **52 passed, 1 skipped**.
- Real native-dense OCR test: no OCR, identity `A-101`, fully analyzed.
- No existing PyMuPDF extraction, Shapely/GEOS geometry, rules, identity,
  reference, relationship, rendering, snapshot or deterministic-evidence test
  regressed.
- No new geometry library or parallel pipeline was introduced.

## 8. OCR fusion results

- Real local OCR: **11 passed** in 312.15 s (independently reproduced; the
  handover reported 222.20 s, so timing is not directly comparable).
- Deterministic fusion/integration/remediation tests pass.
- Conflict/agreement/OCR-only evidence, truncated-fragment replacement,
  duplicate suppression, ambiguous-variant retention and reference dedupe pass.
- 90-degree mixed identity/coverage defect (N1) and stale-region coverage defect
  (N3) are not covered by these tests.

## 9. Existing geometry/relationship/visual capability preservation

- PyMuPDF extraction and page-geometry decode are unchanged and reused.
- Shapely/GEOS geometry, dimensional rules, existing relationship graph,
  rendering/crops/snapshots and deterministic evidence verification all pass
  their existing suites (full Python 1,992; desktop 99/99 layout and contracts;
  Rust 157 passed/1 ignored).
- Stage 3 does not create a drawing identity, reference, graph edge, finding or
  verified fact directly from OCR; fused text enters the existing parsers.
- The optional visual/AI pipeline was not exercised by the OCR tests and remains
  a separate capability.

## 10. Cache, resume and resource-budget evidence

- Warm-cache test: second pass performs zero new inferences and **zero region
  renders**; cache lookup precedes rendering. Report measurement: A3 warm
  0.08 s with 5 cache hits.
- `recover_interrupted()` reverts `running` rows to `pending`; the run is
  `interrupted`, never completed.
- Direct page-boundary cancellation leaves the page pending; partial evidence is
  preserved.
- Bounds: 64 tiles, 32 regions, 16 Mpx per image, 128 Mpx per page, 4/1 thread,
  serialized engine, grayscale adaptive contrast.
- Residual: stale regions from an older plan (N3); page-scoped completeness
  (N2); global interruption recovery (N7); A0 peak ~1.19 GB.
- Measured real OCR test total 312 s; per-case A3 ~20 s (this review), mixed
  ~5 s; A1/A0 timings are the handover's measured values (41.62 s/79.47 s) and
  were not separately re-measured here.
- **44 / 116 / several hundred mixed PDFs:** not measured. Arithmetic
  extrapolation only, serial one-worker: 44 A1-like ~30 min; 44 A0-like ~58
  min; 116 A1-like ~80 min; 116 A0-like ~2.6 h; 500 A1-like ~5.8 h; 500
  A0-like ~11 h. Native-dense pages can skip OCR. At ~1.2 GB/worker, do not run
  several OCR workers on an 8 GB machine. These are performance risks, not
  throughput claims.

## 11. V1/V2 behavior and limitations

- V1: `IndexingController.index_run`/`index_page` is the integration point; both
  experimental flags default OFF. No OCR in a normal V1 run.
- V2: uses the same index stage; there is no V2-specific OCR flag and no
  V2 job-layer pause/resume wiring for OCR. V2 visual pause/coverage is a
  different subsystem and is not evidence for OCR pause/resume.
- Bridge: `_run_index`/`_run_detect` return coverage fields; the desktop UI does
  not consume `analysis_coverage`/`coverage_status` yet.
- Installed app: no OCR dependencies, models or activation path are packaged.
  0.7.8/0.7.9 are unchanged. The frozen gate/marker is not sufficient for
  packaging; Stage 6 remains.

## 12. Optional provider and consent preservation

- No `requests`, `urllib`, HTTP, socket, provider or API-key import exists in
  the OCR modules.
- Real OCR tests block Python sockets/DNS and pass; no model download or cloud
  call.
- No API key is required for offline operation; OCR does not trigger the
  DeepSeek path.
- Existing image-content support, content-bound consent, V2 live consent and
  deterministic evidence verification are untouched (full Rust/provider tests
  pass).
- OCR observations are represented as text runs/identity/reference evidence and
  are structurally compatible with a later Stage 5 provider pass, but no Stage 5
  behavior was implemented or claimed.

## 13. Test commands and measured results

```powershell
cd bim_review_engine
python -m pytest tests -q
# 1992 passed, 12 skipped in 909.40s

# isolated venv from requirements-ocr.txt + pytest + PyMuPDF
& $ocrVenv\python -m pytest tests\test_ocr_stage3_real.py -q
# 11 passed, 1 warning in 312.15s (network blocked)

python -m pytest tests/test_native_generalization.py tests/test_ocr_remediation.py tests/test_ocr_fusion.py tests/test_ocr_integration.py -q
# 52 passed, 1 skipped

cd ..\desktop
npm run typecheck
npm run test:layout          # 99/99 checks; LAYOUT CONTRACT PASSED
npm run test:localization    # 9 states, 36 reasons, 10 dimension clauses
npm run test:analysis        # 5 states
npm run test:analysis-copy   # 11 exact strings, 20 neutral labels, consent preserved
npm run test:state           # all cross-project generation checks passed

cd ..\desktop\src-tauri
$env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
# 154 library tests passed, 1 ignored; 3 integration tests passed

powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1
# all scenarios passed (one symlink scenario skipped on this host)
```

No live provider call was made. No production database or installed app was
used. All synthetic fixtures were temporary; the isolated OCR venv and probes
live under `%TEMP%\kilo`.

## 14. Remaining blockers for packaging and release

1. **Coverage truthfulness (blocker):** N1 (mixed rotated full coverage with no
   identity), N2 (page-scoped coverage mutates historical runs), N3 (stale
   regions). Fix with run-scoped completeness/coverage (additive table or
   `analysis_run_id` scoping), current-run region counts, and an explicit
   identity-unresolved reason. Do not return `fully_analyzed` when the title
   block was OCRed but no identity/ambiguity was established.
2. **Rotated/skewed raster (blocker for Stage 3 acceptance):** 90-degree identity
   failure and orientation metadata; 5-degree skewed title block identity
   failure. Add bounded rotation/deskew candidates and real tests; do not
   silently claim full coverage.
3. **Changed-source provenance (medium):** verify source path/hash before
   creating `ocr_runs`/`ocr_regions`.
4. **Rule coverage (medium):** fix `DetectionController.status()` and duplicate
   rule-ID comparison; add regression tests.
5. **Partial remediations (3, 8, 9, 15):** close before re-running the 19-item
   matrix.
6. **V2 job-layer pause/resume (release blocker):** not wired for OCR.
7. **Real corpus/performance (release blocker):** 44/116/several hundred mixed
   drawings not measured; A0 ~1.19 GB/worker and ~79 s serial. Validate clean
   machine, concurrency cap and memory.
8. **Packaging (Stage 6):** OCR is not in the frozen sidecar/installer; do not
   add the qualification marker to a normal release.
9. **Docs:** correct the overclaims listed in section 15.

## 15. Documentation consistency review

Inaccuracies found:

- `PHASE33` section 16 says all 19 issues are addressed. Issues 3, 8 and 9 are
  only partially closed (and 15 has a residual worst case).
- `PHASE33` section 8 says a changed/missing source "is never attributed to the
  original hash". It is: durable run/region rows are created before
  verification (N4).
- `TESTING.md` section 23.5 says a single-rule detection run is reported
  partial. True for `detect()`, false for `status()` and duplicate rule IDs.
- `ARCHITECTURE.md` section 22.8 says tile planning is capped at "512 default";
  the actual `Config.ocr_max_tiles` default is **64**.
- `ARCHITECTURE.md` section 21.2 names
  `spatial_candidates`/`rejected_candidates` as evidence keys; the remediation
  consolidated them into `identifier_hypotheses`. The data is still available
  there, but the wording is stale.
- `ARCHITECTURE.md` has a dangling duplicate line after section 22.8
  ("as not been performed; see ...").
- `TESTING.md` section 23.4 "feature flag OFF leaves `not_evaluated` coverage
  unchanged" is only true on a database with no prior OCR completeness row for
  that page; N2 can make it full.

These are corrected in this change's documentation update.

## 16. Recommendation for beginning Stage 4

**Do not begin Stage 4.** Re-open Stage 3 for a narrow remediation of N1-N5 and
the partial remediations (3, 8, 9, 15), then re-run this final gate, including
the 19-item matrix and the rotated/skewed acceptance set. Stage 4 engineering
coverage/materialisation would otherwise build on a coverage contract that can
claim full analysis without a resolved drawing identity.

## Final verdict

**STAGE 3 FINAL GATE FAILED - CORRECTNESS OR SAFETY BLOCKER FOUND**

The unrotated native/OCR pipeline, the real OCR engine path, the existing
native/geometry/relationship capabilities and the 15 fully closed remediations
are substantial and were independently exercised. The gate fails on truthful
coverage: a mixed rotated sheet is `fully_analyzed` with no drawing identity,
historical run coverage can be rewritten by a later run, and stale plan regions
can permanently pollute completeness. No installed production application or
database was modified.


---

## 17. Remediation outcome (appended 2026-10-23; original gate preserved)

This section records the narrow correction requested by the failed gate. The
original findings, reproductions and **FAILED** verdict above are preserved
verbatim as historical evidence; they are not rewritten.

### 17.1 Closure matrix for the 19 original findings

| # | Finding | Remediation status | Evidence |
|---:|---|---|---|
| 1 | Frozen production OCR activation | **VERIFIED CLOSED** | Existing frozen-marker and ambient-variable stripping retained; no change. |
| 2 | Qualification path validation before mutation | **VERIFIED CLOSED** | Existing guard retained; no change. |
| 3 | OCR reads correspond to stored source/hash | **VERIFIED CLOSED** | Source resolve+hash now occurs before `start_run`/region registration; stat rechecked around render; changed/missing source creates **no** `ocr_runs`/`ocr_regions` and no inference (`test_changed_source_creates_no_durable_ocr_run_or_regions`, `test_missing_source_creates_no_durable_ocr_evidence`). |
| 4 | Truncated fragment replaced by complete line | **VERIFIED CLOSED** | Existing regression retained. |
| 5 | Distinct references suppressed | **VERIFIED CLOSED** | Existing regression retained. |
| 6 | OCR/native conflict preserves native | **VERIFIED CLOSED** | Existing regression retained. |
| 7 | Tile limits false full coverage | **VERIFIED CLOSED** | Existing truncation regression retained. |
| 8 | Interrupted OCR marked indexed/completed | **VERIFIED CLOSED** | Region generations: historical pending regions are excluded; current-generation pending regions set `interrupted` and leave the page pending (`test_old_pending_generation_does_not_pollute_current_run`). Direct cancellation unchanged. |
| 9 | Partial rule execution as full engineering | **VERIFIED CLOSED** | Selected IDs are deduplicated; status/outcome/report compare against the full applicable rule set and expose completed/failed/incomplete/skipped/not-applicable (`test_single_selected_rule_is_partial_in_outcome_and_status`, `test_repeated_rule_ids_are_deduplicated_and_not_complete`, interrupted/failed/missing/full-set tests). |
| 10 | Malformed page dimensions | **VERIFIED CLOSED (exhaustion)** | Existing cap retained. |
| 11 | Warm cache rendered every region | **VERIFIED CLOSED; version caveat closed** | Zero-render warm cache retained; cache identity now includes the PyMuPDF renderer version, and the model manifest already binds ONNX Runtime/model generation (`test_renderer_version_is_part_of_the_render_cache_identity`, `test_cache_key_changes_with_model_and_engine_generation`). |
| 12 | Memory/CPU limits | **VERIFIED CLOSED at code level** | Existing caps retained; measured peak RSS 633 MB on the remediation benchmark. |
| 13 | Title-block/identity winner drift | **VERIFIED CLOSED (spatial)** | Existing behaviour retained. |
| 14 | Coverage fields not propagated | **VERIFIED CLOSED; run truthfulness closed** | Bridge fields retained; coverage is now run-scoped and includes identity/overall dimensions. |
| 15 | Quadratic OCR-to-native matching | **VERIFIED CLOSED** | Global same-orientation fallback removed; bbox-cell index with bounded margin; dedupe and cross-block grouping use spatial indexes. Candidate enumeration 5,000 × 5,000 zero-overlap: 45.96 s → 0.048 s (968×). Boundary/rotated links retained. |
| 16 | Geometry decoded more than once | **VERIFIED CLOSED** | Existing regression retained. |
| 17 | Evidence serialization/duplication | **VERIFIED CLOSED** | Existing canonical hypothesis contract retained. |
| 18 | Normalization drift | **VERIFIED CLOSED** | Existing shared normalization retained. |
| 19 | Real-fixture ground truth unused | **VERIFIED CLOSED** | Expanded real OCR suite now asserts independent identity, reference, bbox and crop ground truth. |

### 17.2 New findings N1–N5

| # | Gate finding | Remediation | Evidence |
|---|---|---|---|
| N1 | 90° mixed sheet read but no identity while `fully_analyzed` | Bounded 0/90/180/270 raster candidates; label-order uprightness; bounded ±5° deskew fallback; correct inverse polygon transform; read-but-unresolved identity downgrades to `partially_analyzed` | Real OCR 90/180/270 + 5° skew recovered `A-101`; mixed native/rotated title block recovered `A-101`; bbox matched independent transform; `test_read_but_unresolved_identity_is_not_fully_analyzed` |
| N2 | Page-scoped coverage rewrote historical run coverage | Additive schema v15 `analysis_run_completeness` keyed `(analysis_run_id, page_uid)`; legacy table preserved but not used for reporting | Later failing run cannot alter earlier run; feature-disabled run is `not_evaluated`; cache reuse isolated |
| N3 | Stale plan regions polluted current completeness | Stable `generation_id`; generation-scoped region keys and counts; scoped recovery; page pending while current generation has pending work | Old pending generation preserved but excluded; current plan completes and indexes; current pending count zero |
| N4 | OCR run/region attributed before source verification | Resolve+hash before durable records; stat recheck around render; reject new evidence on change | Changed/missing source: zero OCR runs/regions, zero inference |
| N5 | Detection status/duplicate rules reported complete | Deduplicated selected IDs; full applicable-set comparison; executed/failed/incomplete/skipped/not-applicable; status/outcome/report agreement | One rule, repeated ID, interrupted, failed, skipped, full set, no-reportable-findings tests |

### 17.3 Verification evidence

- Python: **2,014 passed, 12 skipped** (839.16 s).
- Real local OCR: **18 passed** (1,548.38 s, network blocked), including raster
  90/180/270, 5° skew, mixed native/rotated title block, rotated reference and
  bbox/evidence crop.
- Rust/Tauri: **157 passed, 1 ignored**.
- Desktop: typecheck passed; layout **99/99**, localization/analysis/copy/state
  contracts passed.
- Packaging/workspace contracts passed (one symlink scenario skipped on this
  host; the Windows junction variant passes).
- Run isolation: later failing run cannot rewrite Run A; feature-disabled run is
  `not_evaluated`; cache reuse keeps runs isolated.
- Generation isolation: historical pending regions remain auditable and do not
  interrupt or partially analyze the current plan.
- Source integrity: changed/missing source creates no OCR run/region/inference.
- Rule completeness: subset, repeated IDs and interrupted/failed/missing rules
  are partial; full set is complete; run/status/report agree.
- Rotated/skewed ground truth: five title-block fixtures recovered `A-101`; the
  reference-only fixture recovered `S-202` and produced no false identity.
- Fusion performance: 968× candidate-enumeration improvement; full fusion
  (3,000 × 3,000) 2.2–4.0 s including grouping/dedupe.
- Cache: cold 10.7–57.3 s per raster page; warm 0.04–0.07 s with zero
  inferences; process peak RSS 633 MB.
- Geometry/relationship/snapshot/provider behaviour: the full existing Python,
  Rust and desktop suites passed; no new provider call was made.

### 17.4 Remaining limitations

- **No independent adversarial review was performed.** This remediation is a
  **SELF-REVIEW**. AGENTS.md requires an independent adversarial review for a
  substantial change before release.
- V2 job-layer pause/resume is still **not wired** for OCR. Direct Python
  cancellation/resume is verified; the job-layer claim is not made.
- The real 44-drawing corpus, real customer scans and a packaged/frozen
  clean-machine OCR build are **not verified**. Stage 6 (packaging) and Stage 7
  (real-corpus acceptance) remain downstream.
- Blank raster tiles remain conservatively `unread`; raster-only read coverage
  can be `partially_analyzed` even when the title block was read.
- The `git` working tree still contains the large uncommitted Stage 1–3 change
  set; no source push, release build or installed-data change was performed.

### 17.5 Final classification

**STAGE 3 FINAL GATE PARTIAL — SPECIFIC ACCEPTANCE GAPS REMAIN**

All known Stage 3 correctness blockers from this gate are closed and re-verified
on the working tree. The remaining gaps are acceptance-process gaps (independent
adversarial review) and explicitly out-of-scope downstream stages (V2 job-layer
pause/resume, Stage 6 packaging, Stage 7 real-corpus acceptance), not known
unresolved correctness defects. Stage 4 is **not** started automatically.

