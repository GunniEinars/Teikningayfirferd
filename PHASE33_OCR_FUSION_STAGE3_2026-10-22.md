# PHASE 33 — Stage 3: Offline OCR fusion into the existing analysis pipeline (2026-10-22)

**Classification: STAGE 3 PARTIAL — CORE FUSION WORKING — SPECIFIC LIMITATIONS REMAIN.**
A separate self-review was performed on 2026-10-23 and **FAILED** on coverage
correctness; an organizationally independent review has still not been
performed. This report does not claim `STAGE 3 PASSED` and does not authorize
Stage 4.

> **FINAL GATE 2026-10-23: FAILED - CORRECTNESS BLOCKER FOUND.**
> The Stage 3 final adversarial gate found that a mixed rotated sheet can be
> reported `fully_analyzed` with no drawing identity, that run-level coverage is
> page-scoped and can mutate historical runs, and that stale plan regions can
> pollute completeness. Issues 3, 8 and 9 remain partially closed. See
> `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`. The original 19-item matrix below
> is retained as evidence, not as a passing result.

## 1. Starting state and recovery checkpoint

- Authoritative repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
- HEAD at start: `000e95fad5bc1289e51670997dc23e2d4931547e`
  (branch `fix/pdf-localization`; working tree already contained the accepted
  Stage 1 + Stage 2 uncommitted work).
- Stage 2 baseline verified before editing: full Python suite **1,950 passed,
  10 skipped**, including the 16/16 synthetic native identity suite.
- The three pinned OCR model hashes were re-verified before editing:
  - det `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F`
  - rec `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884`
  - cls `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C`
- Pre-Stage-3 recovery checkpoint (**created before any Stage 3 edit**):
  - path: `C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage3-2026-10-22T192147Z`
  - `CHECKPOINT.txt` records the exact HEAD, file count and hashes
  - `working-tree-source.zip` SHA-256:
    `9E20599197E4742BC67A83E146DE45EBCB966BAE6B7E46A31343C590CA5E5B33`
  - `repo-head.bundle` SHA-256:
    `25C9121CD18575463BCEF1C8719043A9B3E15B245F82E2024CA90D8CCBB0CABC`
  - 568 tracked/untracked source entries were zipped; the three model hashes
    were verified **inside the zip**; `git bundle verify` passed.
  - The earlier Stage 1+2 checkpoint
    (`…\teikningayfirferd-stage1-stage2-2026-10-22-final`) was not modified.

## 2. What Stage 3 adds

Stage 3 integrates the already-qualified Stage 1 OCR engine/store and the Stage 2
native parsers. It does **not** create a separate OCR application, indexing
pipeline, relationship graph, findings store or task scheduler.

| Module | Stage 3 responsibility |
|---|---|
| `bim_engine/ocr_fusion.py` | Canonical native/OCR projection onto `SpanRef`/`TextRun`; agreement, OCR-only and conflict preservation; OCR tile-duplicate and truncated-fragment suppression; ambiguous-variant retention; reference duplicate suppression. |
| `bim_engine/ocr_integration.py` | Page inspection, policy planning, selective region/tile rendering, bounded local OCR execution, cache reuse, durable run/region recording, optional title-block region prior for tiled raster pages, and truth-bearing completeness results. |
| `bim_engine/analysis_coverage.py` | Read-coverage summary separate from task completion: extraction, OCR requirement/execution/coverage, indexing states, reference extraction, engineering-rule execution and limitations. |
| `bim_engine/ocr_feature.py` | Adds the independent Stage 3 fusion opt-in (`Config(ocr_fusion_enabled=True)` / `BIM_OCR_FUSION=1`), still requiring the Stage 1 master flag. |
| `bim_engine/indexing.py` | Feature-flagged integration point; fused runs go through the existing identity/reference/rule/report path; run-level coverage summary; page-boundary cancel hook. |
| `bim_engine/drawing_identity.py` | OCR provenance on hypotheses/fields; conservative OCR confidence; complete-line preference on a score tie; small OCR-only label/value box tolerance. |
| `bim_engine/references.py` | OCR provenance on references; duplicate suppression through `ocr_fusion.dedupe_references`. |
| `bim_engine/textgroups.py`, `index_store.py` | Additive provenance fields/methods (`native`/`fused`/`ocr`); existing persistence contract retained. |
| `bim_engine/detection.py` | Adds separate `analysis_coverage`/`coverage_status` to detection outcomes; the legacy `complete` meaning is unchanged. |

No schema table or column was added. Schema v14 remains current. No production
database was migrated or modified.

## 3. Activation policy

Both flags must be set for the Stage 3 path:

1. Stage 1 master: `Config(ocr_experimental_enabled=True)` or
   `BIM_OCR_EXPERIMENTAL=1`.
2. Stage 3 fusion: `Config(ocr_fusion_enabled=True)` or `BIM_OCR_FUSION=1`.

Default is **OFF**. The default `grunn`/`heild` and V2 paths, the installed
release, the accepted offline installer and the frozen sidecar are unchanged.
The Stage 3 path requires no API key, makes no provider call and downloads no
model at runtime. Enabling OCR cannot by itself trigger a provider request.

After review remediation, a **frozen production sidecar fails closed** unless it
carries an explicit `ocr_models/QUALIFICATION_AUTHORIZED` marker. The desktop
bridge removes `BIM_OCR_EXPERIMENTAL`/`BIM_OCR_FUSION` in a frozen process, and
the Rust sidecar launcher removes them for an installed distribution. An ambient
environment variable alone cannot enable OCR in an installed release.

## 4. Native-first region planning and resource use

Flow:

```text
stored native page signals
  -> assess page/regions
  -> policy decision: none | region | full page | bounded tiles
  -> render only planned crops (existing renderer, original PDF coordinates)
  -> local RapidOCR/ONNX inference (one engine instance per indexing run)
  -> persist raw observations in the isolated ocr_* tables
  -> native/OCR fusion
  -> existing Stage 2 title-block/identity/reference parsers
  -> existing graph/rules/reporting
```

- A well-read native page needs no OCR. This includes a native title block whose
  identifier contains `0/O` or `1/I`; ambiguity is preserved by the identity
  layer, not used as a reason to OCR a complete sheet.
- A raster-only page is automatically OCRed with bounded tiles plus one broad
  right/bottom title-block crop. The crop prevents a long title-block line from
  being split at a tile boundary. It is a bounded region prior, not a fixed
  template; the shared parsers still interpret the text.
- A mixed page OCRs only the image-dominant/missing-text regions. Native body
  text and a scanned title block (or native title block and scanned references)
  are both inspected.
- OCR observations retain page, source hash, bbox/polygon, orientation, raw and
  normalized text, confidence, engine/model versions, preprocessing, render and
  region identity.

Resources are bounded: one OCR engine per indexing run, configured ONNX threads
(default 4 intra-op / 1 inter-op), bounded rendered pixels, bounded tile region
count, deterministic ordering. CPU-only; no runtime model download.

## 5. Fusion and duplicate control

- **Agreement:** same text in the same location -> one canonical run using native
  coordinates, linked to both raw observations.
- **OCR-only region:** OCR text is exposed to the same Stage 2 parsers with
  `evidence_origin="ocr"` and confidence retained.
- **Disagreement:** both observations are retained; native text is never silently
  replaced. The conflict is recorded in the fusion evidence.
- **Duplicates:** duplicate OCR observations from overlapping tiles/crops are
  suppressed; a truncated tile fragment is replaced by the complete line from a
  larger crop; native/OCR duplicate references are suppressed with native
  priority. The same text at genuinely different positions is preserved.
- **Ambiguity:** `0/O`, `1/I`, `5/S`, etc. produce reviewable variants matched
  against collection hints only when evidence supports it; they are never
  promoted to a verified fact.
- **Confidence:** OCR-only label fields are capped below native confidence and
  spatial admission still requires the existing contextual evidence. OCR
  confidence alone cannot admit a short identifier.

## 6. Coordinate correctness

`OcrObservation.bbox`/`polygon` are already in stored PDF points because the
engine maps the rendered crop back through the exact render transform. Fusion
projects them without a second conversion and preserves orientation
(0/90/180/270) using the same `oriented_bounds`/`orientation_key` contract as
Stage 2. A quarter-turn test verifies that the projected span and grouped run
keep the 90-degree reading direction and the original PDF bbox.

## 7. Completeness and failure semantics

`analysis_completeness` is recorded independently of task execution. The
existing `complete` field keeps its legacy meaning (“task execution finished”).
`IndexOutcome.analysis_coverage`/`coverage_status` and
`DetectionOutcome.analysis_coverage` expose the truthful read status:

- `fully_analyzed`
- `partially_analyzed`
- `not_analyzed`
- `analyzed_with_findings`
- `analyzed_with_no_reportable_findings` (only after rules complete)

A raster-only page whose OCR produces no text is `unread`, not a successful
analysis. A mixed page with readable native evidence and failed required OCR is
`partially_analyzed`, not `unread` and not fully analyzed. OCR success never
means the engineering meaning was fully understood; `engineering_analysis_status`
stays `not_evaluated` until the deterministic rules run.

## 8. Durability, cache and pause/resume

- OCR work is identified by source/page/region/engine/model/render/preprocessing.
- Completed results are reused from `ocr_cache`; the integration test proves a
  second indexing pass performs **0** new inferences and, after remediation,
  **0 region renders** (cache lookup precedes rendering).
- The OCR source path is resolved through the registered project-file resolver
  and re-hashed before rendering. A changed/missing/unregistered source fails
  closed and records an explicit limitation. **Correction (2026-10-23):** the
  durable OCR run/region rows are currently created before this verification, so
  they are still attributed to the original hash although no read occurs; see
  `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` N4.
- `index_run` calls `recover_interrupted()` before work; in-flight OCR runs are
  reverted, not reported as complete.
- Cancellation is honored at safe page and region boundaries. Unprocessed regions
  remain `pending`; the OCR run is marked `interrupted`; the page is
  `partially_analyzed`. No synthetic scheduler was added.
- The V1/V2 caller does not currently pass a cancel callback from its own job
  layer; `index_run`/`index_page` expose the hook for that integration. This is a
  documented limitation, not a claim of completed V2 pause/resume wiring.

## 9. Synthetic acceptance evidence

### 9.1 Real local OCR (isolated OCR venv, network blocked)

Command:

```powershell
.venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -q
```

Result: **11 passed in 222.20 s** on the development machine after review
remediation and the title-block prior DPI cap.

| Fixture | Page/inputs | Ground truth | Observed |
|---|---|---|---|
| Raster A3 | image-only A3, title block | `A-101`, REV C, 1:50 | identity `A-101`, 12 OCR lines |
| Raster A1 | image-only A1 landscape | `S-201` | identity `S-201` |
| Raster A0 | image-only A0 landscape | `S-201` | identity `S-201` |
| Mixed scanned title block | native body + scanned block | `A-101` | identity `A-101`, fully analyzed |
| Mixed scanned reference | native title block + scanned `SJÁ S-202` | `A-101`, ref `S-202` | identity `A-101`, unresolved reference |
| In-collection reference | two pages `A-101` -> `S-202` | resolved unique | `resolved_unique` |
| Long identifier | raster A3 | `PRJ-2026-STR-DWG-1042` | full identifier preserved |
| Icelandic title block | `TEIKNING NR.` / `ÚTGÁFA` / `MÆLIKVARÐI` | `A-101` | identity `A-101` |
| Ambiguous `0/O` | raster A3 `A-1O1` | preserve ambiguity | observed variant preserved, no invented target |
| Blank raster | white image page | unread | `unread`, no identity |
| Native dense | no OCR needed | `A-101` | identity `A-101`, `plan.required=False` |

Measured single-process performance (clean synthetic fixtures, CPU-only, one
engine):

| Case | Elapsed | Peak RSS | Coverage |
|---|---:|---:|---|
| Raster A3 | 20.26 s | 803.9 MB | partially analyzed (title block read; blank tiles unread) |
| Raster A1 | 41.62 s | 1,135.6 MB | partially analyzed |
| Raster A0 | 79.47 s | 1,190.5 MB | partially analyzed |
| Mixed scanned title block | 3.65 s | 512.5 MB | fully analyzed |
| Blank raster | 15.56 s | 752.5 MB | not analyzed |
| Native dense (no OCR) | 0.06 s | 280.4 MB | fully analyzed |

Warm A3 re-index after remediation: **0.08 s with 0 region renders** (5 cache
hits), versus 0.61 s with 5 renders before remediation.

These are **synthetic measurements**, not production performance or accuracy
claims. The A0 peak is close to 1.2 GB for one worker; Stage 6 must validate
memory limits, DLL collection and frozen-sidecar behavior on a clean machine.

### 9.2 Deterministic orchestration tests (no OCR runtime)

- `tests/test_ocr_fusion.py` — agreement, OCR-only exposure, conflict retention,
  tile duplicates, truncated fragments, ambiguous variants, coordinate/direction,
  duplicate references, no duplicate identity.
- `tests/test_ocr_integration.py` — raster-only OCR, unread raster truthfulness,
  OCR-only reference, native/OCR duplicate identity, cache reuse, failure paths,
  cancellation, run-level cancel, feature flag OFF.
- `tests/test_ocr_policy.py` — native-first ambiguity behavior and sparse
  verification.
- Base suite after review remediation: **1,992 passed, 12 skipped** (630.39 s).
  One skip is a platform-specific symlink test; the Windows junction variant
  passes. See §10 and §16.

Ground-truth identity precision/recall on the 11 real fixtures: the 9 fixtures
with a single expected identity were all correct; the blank fixture correctly
produced none; the ambiguous fixture preserved both plausible variants without
inventing a target. Reference behavior: absent target stayed unresolved; a
second page in the same run resolved uniquely. These are small synthetic
fixtures, not the 44 real drawings.

## 10. Regression and safety gates

- Full Python suite on the Stage 3 tree after review remediation: **1,992
  passed, 12 skipped** (630.39 s). The Stage 2 baseline was 1,950 passed / 10
  skipped; the difference is the new Stage 3 tests, the remediation tests, and
  one platform-specific symlink skip plus the real-OCR module skip in the base
  environment.
- Stage 2 synthetic native suite remains 16/16.
- Stage 1 OCR engine/policy/storage/qualification tests pass; the real
  qualification test passes in the isolated environment.
- Existing provider/vision mock tests pass; no provider call was made.
- No production database, installed application, accepted installer 0.7.9 or
  USB backup was touched.
- `INDEX_RULE_VERSION` remains 2.6.0; schema remains v14.
- Feature flag OFF preserves the existing native path (`not_evaluated` coverage,
  no OCR call) when no prior `analysis_completeness` row exists for the page;
  page-scoped completeness can otherwise leak across runs (see PHASE34 N2).

## 11. Limitations (explicit)

- An organizationally independent adversarial review has not been performed.
  A separate self-review gate was performed on 2026-10-23 and **FAILED** on
  coverage correctness; see `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`.
- Rotated/skewed **raster-only** text is not yet proven with real OCR. Quarter-
  turn coordinate projection and policy rotation candidates are unit-tested;
  native rotated title blocks use the Stage 2 direction-aware path. Real rotated
  raster acceptance remains open.
- Real OCR coverage for A1/A0 is partial because blank body tiles are recorded
  `unread`. This is conservative and truthful; treating blank regions as “read
  blank” is a future policy decision.
- The broad right/bottom title-block crop is a prior for tiled raster pages. It
  is not a universal title-block detector; unusual placements still rely on
  native discovery or future Stage 4/7 work.
- V2 job-layer pause/resume is not wired to the new cancel hook; only the
  indexing/integration boundary is proven.
- OCR cost/memory on large sheets remains significant (A0 ~86 s / ~1.15 GB in
  the pre-remediation synthetic run; re-measured after remediation below).
  Concurrency was intentionally not increased. The aggregate page pixel budget
  is 128 Mpx, tiling is capped, and adaptive-contrast preprocessing now returns
  2-D grayscale instead of allocating an RGB round-trip.
- The real 44-drawing collection was not available. No claim is made that its
  failure is resolved.
- Packaging/installer/clean-machine OCR is Stage 6 work. This report does not
  claim installed OCR support.

## 12. Packaging work still required (Stage 6)

- Frozen PyInstaller inclusion of RapidOCR, ONNX Runtime, OpenCV, Pillow, NumPy
  and the pinned ONNX models.
- DLL collection and model integrity verification in the sidecar.
- Installer-size, clean-machine offline install, and runtime verification on a
  second Windows computer.
- Memory/thread defaults for production hardware.
- No rebuild of MAIN 0.7.8 or replacement of accepted 0.7.9 in Stage 3.

## 13. Exact next scope (Stage 4)

Stage 4 should consume the Stage 3 evidence contract without changing the
pipeline shape:

- broader cross-drawing reference resolution and relationship-graph evidence;
- engineering-rule coverage and finding materialization from fused evidence;
- real-corpus evaluation (after Stage 7 authorization) and tunable region
  priors based on measured misses;
- no provider-prompt or candidate-materialization changes (Stage 5);
- no new OCR parser, graph or scheduler.

## 14. Documentation updates

- `README.md` — capability status, flag policy, isolated test command, limitations.
- `ARCHITECTURE.md` — new §22 (flow, modules, evidence rules, coverage, durability,
  measured evidence, limits); Stage 1/2 status cross-references.
- `BUILD.md` — optional OCR/fusion environment, flags, no packaging change,
  Stage 6 responsibility.
- `TESTING.md` — new §23 (deterministic, real-OCR, performance, non-claims).
- `DEVELOPMENT.md` — Stage 3 ownership, flags, provenance, coverage, durability.
- `OPERATIONS.md` — experimental OCR/fusion diagnostics and recovery semantics.
- `SECURITY.md` — local-only OCR boundary and unchanged consent rules.
- `THIRD_PARTY_NOTICES.md` — same pinned stack; no new dependency.
- `AGENTS.md` — current unreleased-stage status and next-stage boundary.
- `CHANGELOG.md` — Stage 3 addendum with tests and limitations.
- This report; additive status notes in the Stage 1/2 reports (no historical
  acceptance record was rewritten).

## 15. Confirmation

- MAIN 0.7.8: unchanged.
- Accepted offline installer 0.7.9: unchanged and not rebuilt.
- USB backups: unchanged.
- Consent enforcement and provider protocol: unchanged; no live request made.
- Installed production data (`%LOCALAPPDATA%\Teikningayfirferd`): unchanged.
- Stage 1+2 recovery checkpoint and USB backup: unchanged.
- New pre-Stage-3 checkpoint: created and verified before editing (see §1).

## 16. Post-review remediation matrix

The local adversarial review identified 19 issues. The implementation claimed
all were addressed; the 2026-10-23 final gate found issues 3, 8 and 9 only
partially closed and issue 15 still has a quadratic worst case. The matrix below
is retained as the implementation's remediation evidence, not as a passing
result. See `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`.

| # | Finding | Remediation | Regression proof |
|---|---|---|---|
| 1 | Frozen build could be activated by `BIM_OCR_*` env | Frozen builds require `QUALIFICATION_AUTHORIZED`; bridge strips env vars; Rust launcher removes them for installed builds | `test_ocr_remediation.py::test_frozen_build_env_alone_cannot_enable_ocr`, `test_frozen_qualification_marker_allows_explicit_flags`, `test_bridge_strips_ocr_env_when_frozen` |
| 2 | Qualification created production dir before guard | `_assert_safe_workdir` runs before `mkdir`; resolves symlinks/junctions; rejects `..` | `test_qualification_refuses_production_workdir_before_creation`, `...traversal_path`, `...symlinked_workdir`, `...junction_workdir` |
| 3 | OCR path not revalidated against stored hash | Uses `project_files.resolve_source` + SHA verification before rendering | `test_changed_source_fails_ocr_closed_before_inference` |
| 4 | Truncated-fragment comparison always replaced existing | `_truncated_pair` returns observation objects; complete line always wins | `test_complete_line_is_kept_when_it_arrives_first` |
| 5 | Shared identifier suppressed distinct OCR identifiers | Redundancy requires OCR identifier set to be a subset of native | `test_ocr_line_with_additional_identifier_is_not_suppressed` |
| 6 | OCR misread could win a native conflict / native-equivalent confidence | Native-backed candidates rank first; OCR-only title-block identity capped at 0.65 and marked | `test_native_conflict_wins_over_ocr_and_ocr_only_confidence_is_capped` |
| 7 | Skipped tiles could still yield `fully_analyzed` | Truncated budgets/plans force partial coverage with explicit reasons | `test_truncated_tile_plan_cannot_report_fully_analyzed` |
| 8 | In-page cancellation still marked page indexed | Cancelled OCR returns a pending page; indexing stops before reconcile | `test_in_page_cancel_leaves_page_pending_for_resume` |
| 9 | Rule-subset run reported complete engineering evaluation | Coverage uses full-ruleset completion only | `test_detection.py::test_single_rule_run_reports_partial_engineering_coverage` |
| 10 | Unbounded tile allocation from page dimensions | Grid is computed arithmetically; `plan_tiles_with_status` caps materialised tiles | `test_huge_page_tile_plan_is_bounded` |
| 11 | Warm cache still rendered every region | Cache key no longer requires `render_id`; lookup precedes render; renderer version in params hash | `test_warm_cache_reuses_result_without_rendering` |
| 12 | Adaptive contrast allocated an RGB round-trip | Returns 2-D grayscale; image channel order `gray`; aggregate page pixel budget added | `test_adaptive_contrast_returns_grayscale_without_rgb_roundtrip` |
| 13 | Title-block field and identity could select different winners | `TitleBlock.selected_spatial` is reused for identity | `test_titleblock_field_and_identity_share_the_same_spatial_winner` |
| 14 | Coverage fields not propagated to the bridge | `_run_index`/`_run_detect` return `analysis_coverage`/`coverage_status` | `test_bridge_payload_includes_separate_coverage` |
| 15 | Native/OCR matching was quadratic | Orientation/spatial bucket index (5x5 neighbourhood) | Existing fusion suite; review fix |
| 16 | Geometry decoded only for a count | Geometry decoded once in `index_page` and passed to OCR + both dimension passes | `test_geometry_is_decoded_once_per_index_page` |
| 17 | Hypothesis evidence serialised multiple times | One canonical `identifier_hypotheses` array; subset keys removed from evidence | `test_identity_evidence_has_one_hypothesis_array` |
| 18 | OCR normalization duplicated | Engine uses `ocr_policy.normalize_observation_text` | `test_ocr_engine_and_policy_share_normalization` |
| 19 | Real-fixture ground truth unused | Real tests assert against fixture `truth` fields | Real OCR suite |

### 16.1 Remediation evidence

- Focused remediation suite: **20 passed, 1 skipped** (the skip is symlink
  creation on this Windows host; the Windows junction test passes).
- Full base suite after remediation: **1,992 passed, 12 skipped** (630.39 s).
- Real local OCR suite after remediation and the prior-DPI cap: **11 passed in
  222.20 s**. The A0 fixture initially exposed the aggregate-budget interaction;
  the budget was raised to 128 Mpx, all A0 tiles were processed, and the A0
  real-OCR test passed. The broad prior crop is capped at ~4 Mpx, which reduced
  A1 from 137.5 s to 41.6 s and A0 from 90.5 s to 79.5 s.
- Warm-cache measurement before remediation: 5 renders / 0.61 s for A3.
  After remediation: 0 renders / 0.08 s on the warm pass.
- No production data, installed application or provider was touched.

### 16.2 Post-gate remediation note (2026-10-23)

The 2026-10-23 final gate re-opened findings 3, 8, 9 and 15 and added N1–N5.
The subsequent narrow remediation is recorded in
`PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` §17, with schema v15 run-scoped
coverage, OCR plan generations, source verification before durable OCR
provenance, deduplicated rule completeness, rotated/skewed selection and a
non-quadratic fusion index. This note does not rewrite the earlier "all 19
addressed" statement; that statement was correct for the earlier code and is
preserved with its later correction.
