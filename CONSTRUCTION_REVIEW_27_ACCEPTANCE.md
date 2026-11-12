# CONSTRUCTION REVIEW-27 — Acceptance

Date: 2026-11-10
Status: implemented in source; uncommitted, unreleased, not independently reviewed.
Final verdict: **IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**
for the bounded advisory slice; **Engineering BETA is NO-GO** for a general
engineering claim (Gate H).

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| A. Source and recovery preservation | **ACCEPTABLE** | Canonical root/branch/HEAD recorded; CR25 checkpoint 2,494/2,494 entries, 0 missing, 0 mismatch; no reset/stash/commit/push/package/install/release; no MAIN/PILOT/USB change |
| B. Independent raster benchmark | **PARTIAL** | 26 cases across 3 source classes (18 genuine archival, 6 controlled professional, 2 controlled educational); 12 HABS positives with independent tick/scale labels + 6 genuine negatives + controlled positives. Controlled native-truth extraction was unreliable for some cases and is marked uncertain; no untouched real-professional holdout |
| C. Raster geometry correctness | **PARTIAL** | 12/12 HABS apparatus spans within 0.44%; CR26 baseline 0/12; HoughLinesP 0/12 and 293.66 s; text-on-line/dense-plan styles refuse rather than create a wrong admission |
| D. Value independence | **ACCEPTABLE** | Same pixels/bbox, 22'-0" → 25'-0": identical line/span; admission flipped to withheld (`value_independence_probe.json`) |
| E. OCR/runtime reliability | **PARTIAL** | Representative identity failure reproduced on CR25; `test_ocr_engine` 24/24 isolated; single-region native stall and historical 0xc0000005 remain contained, not fixed |
| F. Correct unit and scale authority | **ACCEPTABLE** | Image DPI is not engineering scale; declared scale + existing 2% mm check; ambiguous scale withheld; rotated pages refused |
| G. Engineering subject progression | **PARTIAL / BLOCKED** | Advisory apparatus evidence only; no stage-E/F/G subject, no comparison, no finding |
| H. Actual engineering usefulness | **BLOCKED** | No completed raster engineering check; the genuine HABS plan carries no value-independent element subject |
| I. Genuine scan generalization | **PARTIAL** | Genuine HABS positives and negatives; controlled cases are rasterized native PDFs, not scans; no second untouched real family |
| J. Bulk performance | **PARTIAL** | 12 seeds / 2.09–3.13 s per HABS page; bounded 6 M px and ≤12 seeds; OCR remains 113–173 s/page; 200-sheet project not measured |
| K. Product integration | **PARTIAL** | Evidence flows through `dimension_annotations` → coverage/contract; 0 comparisons/findings; native Tauri/WebView2 GUI, native Save As and installed shell **NOT VERIFIED** |
| L. Prior engineering regression | **ACCEPTABLE** | Focused 129, offline core 51, OCR units 40/1 skip, OCR engine 24, Rust 179+3, frontend 146/146; complete isolated Python suite result in the section below |
| M. Multidiscipline BETA roadmap | **PARTIAL** | Matrix recorded; cross-discipline remains BLOCKED BY SOURCE EVIDENCE; no new multidisciplinary real set acquired |
| N. Documentation and release safety | **ACCEPTABLE** | CR27 docs, AGENTS, CHANGELOG, TESTING, ARCHITECTURE and README updated; no installer/release/push/installed-data change |

## Real completed engineering checks

**0.** No raster comparison or finding was created. The advisory apparatus
evidence is not a completed check and is never counted as one.

## False admissions / false refusals observed

- False admissions: **0** in the adjudicated set. The strict declared-scale gate
  withheld every mismatching span.
- False refusals (safe): WCU `10'-6"` text-on-line cases and several dense-plan
  strings; farmhouse p10 text-on-line cases. These are recorded as limitations,
  not successes.
- Ambiguity: case A on HABS had near-tied page-border lines; the nearest-gap
  rule selected the true dimension line (2.88 pt) over the border (27–33 pt).

## Complete isolated Python suite (final frozen tree)

`snapshots/construction_review_27/suite/suite-isolated-final.json` and
`suite-isolated-final.log`:

**285 files / 3,381 passed / 10 skipped / 16 failed / 0 errors / 0 crashed /
0 timed out** (2,229.1 s, fresh process per file).

Every failure is the documented historical baseline:

| File | Failed | Baseline |
|---|---:|---|
| `tests/test_detection.py` | 1 | `run_liveness.py: socket` audit |
| `tests/test_ocr_stage3_real.py` | 12 | real-OCR title-block/deskew identity (reproduced on the CR25 checkpoint) |
| `tests/test_real_drawing_verkis_regression.py` | 2 | real-OCR title-block identity |
| `tests/test_stage4b2r_remediation.py` | 1 | Stage 4B2R coverage expectation |

No new failure was introduced by CR27; `test_core_reports_1_consistency.py`,
which failed only in an earlier run while the tree was being edited, passes
7/7 on the frozen tree. That earlier run is preserved as
`suite-isolated-run1-during-edits.json`; it is not used as the acceptance result.

The `test_ocr_stage3_real.py` file completed in 771.4 s in this run (the earlier
editing-run hit the 900 s per-file cap). The timeout is load/state dependent and
is recorded, not treated as a pass.

## What is proven vs not

- PROVEN FROM SOURCE: the tick segmentation, value-blind association, advisory
  attachment and coverage counters exist and are wired through the OCR full
  review; native geometry/comparison/finding paths are untouched.
- IMPLEMENTED: the new module, OCR/indexing/coverage integration, config and CLI
  activation, tests and documentation.
- VERIFIED AT RUNTIME: HABS 12/12 apparatus spans; 6 corroborated + 6 withheld in
  the genuine annotation-state probe; changed-value non-redirection; focused
  Python/Rust/frontend suites.
- PARTIAL: the independent benchmark (controlled-case truth), OCR reliability,
  bulk performance, product/native integration.
- NOT VERIFIED: installed/frozen GUI, native Save As, native Tauri/WebView2
  journey for the new evidence, 200-sheet scanned project, untouched real
  professional raster family.
- UNSUPPORTED: any claim of a completed raster engineering check, raster
  subject identity, scanned cross-discipline coordination, or a release.

## Single highest-value next step

Acquire or construct a **genuine scanned drawing family that carries both a
value-independent element subject (mark/footprint) and a dimension apparatus**,
then let the existing R-J1 or R-I1 check complete on that evidence without
weakening the native admission policy. A broader detector, a new comparison rule
or a raster-only parallel pipeline is explicitly not the next step.
