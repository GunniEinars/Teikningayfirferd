# CONSTRUCTION REVIEW-26 — Independent Acceptance Gates

Status: source only, uncommitted, unreleased, not independently reviewed. This is
a self-acceptance by the implementation session, not external certification.

| Gate | Verdict | Evidence |
|---|---|---|
| A. Source/checkpoint preservation | **ACCEPTABLE** | CR25 checkpoint 2,494 entries / 0 missing / 0 mismatch; no historical row rewritten; uncommitted CR1–CR25 work preserved |
| B. Existing raster capability assessment | **ACCEPTABLE** | Production OCR + geometry map inspected; genuine HABS scans and a controlled derivative measured at five evidence levels |
| C. Valid independent benchmark provenance | **ACCEPTABLE** | Two HABS sheets are public-domain U.S. Government works; bytes/hashes and LOC/Commons rights recorded; derivatives proven image-only |
| D. Raster geometric subject correctness | **BLOCKED** | Raster lines/terminations recoverable, but no genuine scan produced a qualified subject; extra supported annotations on a controlled page |
| E. Value-independent selection | **PARTIAL** | Apparatus-first geometry is value-free, but the production detector still chooses among competing raster lines and the Level-3 OCR path produced 0 supported |
| F. Metric and imperial scale authority | **PARTIAL** | Imperial scale declarations read correctly on HABS and the derivative; metric raster measurement NOT VERIFIED (rotated source pages refused by the prototype) |
| G. Detection of changed-value contradictions | **UNSUPPORTED** | No raster comparison reached the comparator; no changed-value raster control was executed |
| H. False-association / false-refusal control | **PARTIAL** | Farmhouse p10: 2/3 matched, 3 extra supported, 1 ambiguity; p23: 1/2 matched, 1 false refusal; no manual oracle for every dimension |
| I. Completed engineering checks from qualified raster evidence | **BLOCKED** | 0 raster annotations reached R-J1/R-I1 or any engineering check; R-J1 excludes non-native and R-I1 needs a closed footprint |
| J. Real scanned drawing generalization | **PARTIAL** | Two genuine HABS sheets were read by OCR; neither produced a measurement. This is not professional multidisciplinary generalization |
| K. Professional multidisciplinary source progress | **BLOCKED** | No new coherent architectural + structural (+ MEP) licensed professional drawing package was acquired. The strongest lead (Rinker Hall, University of Florida) is a complete professional set but the site states all rights reserved with no reproduction without prior written permission; ASC67 rights are unproven; the CC BY-SA farmhouse is architectural only. See `snapshots/construction_review_26/source-search.json` |
| L. Full-review and reviewer integration | **PARTIAL** | The coverage-truth correction is in the existing review contract and both production report builders rendered the HABS run (management 4 pages with `Hlutaþekja`; detailed 5 pages; both with the raster/OCR limitation). Native Save As and the rendered Results screen were not automated. No raster admission, marked evidence or review workflow was added |
| M. Windows frozen-runtime readiness | **BLOCKED / NOT VERIFIED** | No installer was built or installed; no frozen-engine raster run; the `workspace_paths` sibling condition was not changed |
| N. Performance and regression | **PARTIAL** | OCR 53–173 s/page; raster geometry 16–22 s/page at 300 dpi; Rust 179 + 3 (1 ignored), frontend 146/146 and contracts pass, packaging guards pass except the known workspace sibling condition; isolated Python suite 284 files / 3,369 passed / 10 skipped / 16 failed / 0 errors / 1 crashed-timed-out; every failure is a documented baseline and none is attributed to the CR26 diff |
| O. Canonical documentation and release protection | **ACCEPTABLE** | CR26 records, README, AGENTS, ARCHITECTURE, TESTING, CHANGELOG updated; no release/installer/MAIN/PILOT/USB change |
| P. Measurable progress toward Powerful Engineering BETA | **PARTIAL** | A real raster benchmark, a factual coverage correction and a precise blocker were established; usable engineering coverage did not increase |

## Gate reasoning

### D/E/I — why raster admission is blocked

The benchmark recovered real dimension-line and termination geometry. It did not
establish a defensible engineering subject:

- competing raster lines produced ambiguous or refused candidates;
- extra supported annotations appeared on a controlled derivative;
- fractional-inch OCR values were not faithful at 200 dpi;
- no existing rule accepts non-native evidence, and changing that would be a
  safety-policy change, not a bounded slice.

A detector returning lines without defensible subject authority does not pass the
raster engineering gate. It was not forced.

### J/K — why generalization is not claimed

Two historical HABS measured drawings are genuine independent raster sources, but
they are not contemporary multidisciplinary construction documents. No new
professional architectural + structural + MEP package was acquired. The existing
BIM4LCA and Medical-Dental model-derived suites remain separate controlled
benchmarks, not unseen professional generalization.

### N — test scope

The focused CR26/OCR/contract tests and the native coverage-sensitive suite are
recorded in `CONSTRUCTION_REVIEW_26_IMPLEMENTATION_AND_TESTING.md`. The complete
isolated suite finished: **284 files / 3,369 passed / 10 skipped / 16 failed /
0 errors / 1 crashed-timed-out file**. The 16 failures are the documented
baselines: the `run_liveness.py: socket` audit, twelve real-OCR
title-block/deskew identity cases, two real-OCR Verkís title-block cases and one
Stage 4B2R coverage expectation. The `test_ocr_engine.py` timeout/crash at 1,515 s
is the known long-lived OCR native-process risk. The first OCR stage3 failure
(`test_real_raster_a3_titleblock_is_read`) was re-run against the immutable CR25
checkpoint and reproduced identically, proving it is not caused by CR26. No
failure is attributed to the CR26 diff. A partial or crashed suite is never
reported as a pass; the single-process suite was not run.

### M — workspace sibling and packaging readiness

`desktop\packaging\workspace_paths.tests.ps1` reports one environment-only
failure: the actual sibling `Yfirferð teikninga númera snúa` is not in the pinned
stale-sibling list. The guard still **refuses** that sibling (the refusal
assertion passes); the failing assertion is the test that every real sibling is
pinned. No file was moved or deleted and the guard was not weakened.

The safe owner decision is one of:

1. authorise adding the actual third sibling name to
   `$script:StaleSiblingLeaves` in `desktop/packaging/workspace_paths.ps1` and the
   matching test expectation (this makes the existing refusal explicit; it does
   not weaken it), or
2. authorise archiving/removing that sibling outside the workspace after
   reviewing its contents.

Until one is chosen, a release build from this host must not treat the packaging
suite as fully green. No installer was built or installed in CR26.

## Final verdict

**IMPLEMENTATION BLOCKED** on the raster engineering milestone.

The bounded coverage-truth correction is implemented and verified. Production
raster measurement, a qualified raster subject, a completed engineering check and
real professional raster generalization are **not** established. The next
decision requires a manual raster apparatus oracle benchmark and a separate,
explicitly authorized admission policy for non-native evidence.
