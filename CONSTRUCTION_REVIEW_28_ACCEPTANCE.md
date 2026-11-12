# CONSTRUCTION REVIEW-28 — Acceptance and Engineering BETA readiness

Date: 2026-11-10
Status: source implementation; uncommitted, unreleased, not independently reviewed.

## Decision

**Outcome A for the controlled image-only derivative.** One raster-only R-J1
chain completes through the existing production architecture with positive and
negative controls, correct provenance and no false subject association.

**Outcome B for genuine archival scans.** A genuine scanned chain (segments +
parallel overall) with qualified scale/unit has not yet been demonstrated; the
CR27 HABS sheet supplies apparatus only. The controlled derivative is a
rasterised professional-shaped sheet, not an independently authored scan.

The two statements are deliberately separate. The raster vertical slice is real
on the controlled evidence; broad archival scanned generalization is not claimed.

## Readiness matrix

| Gate | Status | Evidence |
|---|---|---|
| A. Source and recovery integrity | **ACCEPTABLE** | Canonical root; dirty CR1–CR27 tree preserved; no reset/stash/commit/push/tag; no installed data touched; accidental sibling directory removed; CR27 checkpoints untouched |
| B. Independently adjudicated raster benchmark | **PARTIAL** | Verified image-only derivatives with independent native truth and eight positive/negative controls; genuine archival chain absent |
| C. Correct apparatus and subject qualification | **ACCEPTABLE** for chain identity | R-J1 chain is the grounded identity; the CR27 apparatus is re-qualified; no semantic element subject is invented |
| D. Independent scale and value-blind geometry | **ACCEPTABLE** | One declared scale must agree; line/segment selected by text projection; the printed value never selects geometry; upstream scale corroboration remains value-validated by design |
| E. Real changed-pixel discrepancy sensitivity | **ACCEPTABLE** | Genuine 800 → 810 glyph change produces one advisory inquiry, same geometry/identity |
| F. Completed raster-origin engineering check | **ACCEPTABLE (controlled); genuine archival NOT VERIFIED** | 1 exact raster chain through real OCR + production R-J1; native counterpart same 800 |
| G. False-admission / false-refusal performance | **ACCEPTABLE in benchmark** | 0 false admissions; 0 false subject associations; ambiguous scale, missing tick, interrupted line and OCR glyph error refused |
| H. OCR crash/hang containment | **PARTIAL** | Near-zero budget interrupted with 6 pending regions and no crash; fresh process resumed attempts 2/1; no hard per-region ONNX timeout |
| I. Bulk runtime and memory | **PARTIAL** | 12–25 s/page OCR, ~0.45–0.85 s non-OCR, 844 MiB peak; large archival folders can take hours |
| J. Results/evidence/report/assistant integration | **ACCEPTABLE (source app)** | Coverage row, advisory evidence, assistant 2/1/2, both PDFs, cancel, accepted review persisted; installed NOT VERIFIED |
| K. Native Windows source-app acceptance | **ACCEPTABLE** | Actual isolated Tauri/WebView2 debug app; 0 console/page/request errors |
| L. Existing vector and cross-drawing regression | **ACCEPTABLE** | WCU 49-page native re-index: 49/49 pages, 244 supported (unchanged), **8/8 R-J1 imperial chains exact, 0 disagreements, 0 raster chains**; R-J2/R-J3/R-J4/CR25/CORE 3A/3B focused suites pass; the native comparison/grid code is unchanged. The preserved 44-sheet DB was not part of the CR28 fixture; that specific 18/10 run was not re-executed |
| M. Frozen installer readiness | **NOT VERIFIED** | No installer built, installed or distributed; CR23 preflight remains the authority |
| N. Honest Engineering BETA progress | **PARTIAL** | Raster-origin R-J1 is now a real controlled capability; OCR hard timeout, genuine archival chains and cross-discipline source evidence remain |

## Counts

- Completed raster-origin engineering checks: **1** (controlled clean derivative).
- Advisory-only raster candidates: **1** (the 800-vs-810 inquiry).
- Negative/refused controls: **6** (ambiguous scale, missing tick, interrupted
  line, decoy, changed-value decoy, OCR glyph error).
- Native R-J1 result: **1 exact** on the native counterpart; unchanged.

Do not combine the completed-check count with the advisory-candidate count.

## Tests and verification

- CR28 deterministic: **24 passed**.
- CR28 real local OCR: **2 passed** (28–47 s).
- WCU 49-page native re-index: **244 supported / 8 exact R-J1 chains / 0
  disagreements / 0 raster chains**; 49/49 pages, 151.3 s, no OCR or provider.
  See `snapshots/construction_review_28/wcu-native-regression.json`.
- Focused regression with CR7/CR27/reports/CR8/WP6/offline/Phase 5H/5I:
  **161 passed** after the version assertion update; WP6 **53 passed**.
- Frontend typecheck, analysis, analysis-copy, assistant-context and layout:
  **typecheck pass, 146/146 layout checks, contracts pass**.
- Native Tauri/WebView2: Results PASS, review PASS, assistant PASS; both PDFs
  PASS; cancel PASS; review event persisted; 0 provider responses.
- Full isolated Python suite: **287 files / 3,407 passed / 10 skipped /
  16 failed / 0 errors / 0 crashed / 0 timed out** (2,637.2 s). All 16 failures
  are the four documented historical baselines: `run_liveness.py: socket`
  (1), real OCR stage3 identity (12), Verkís OCR identity (2) and Stage 4B2R
  coverage expectation (1). No CR28 failure was found. `test_construction_review_28_raster_chain.py`
  and `_real.py` both pass inside the suite.
- Rust: **179 unit + 3 integration passed (1 ignored)**.
- Frontend: typecheck, analysis, analysis-copy, assistant-context and
  **146/146 layout** checks.
- Packaging: `release_publish`, `qualification` and `toolchain` pass; the
  `workspace_paths` guard retains its one documented environment-only
  mojibake-third-sibling assertion. The sibling was not deleted or allowlisted.

## Known limitations

1. **No hard per-region ONNX wall-clock timeout.** Page budget/cancel and durable
   resume contain the risk; a pathological region can still delay.
2. **Genuine archival chain unproven.** The controlled derivative is not an
   independent scan.
3. **Large scanned folders are OCR-bound** and can take hours.
4. **Installed/frozen GUI and native Save As** on an installed release remain
   unverified.
5. **The native 44-sheet 18/10 baseline** was not re-executed in CR28; the native
   comparison code path is unchanged, but this is not the same as a fresh run.
6. **Finding-level history pane** displayed the empty-history text while the
   durable accepted event existed; that is a pre-existing UI presentation gap.

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
CR28 raster R-J1 integration and OCR operational evidence.

**Engineering BETA: PARTIAL** — scanned drawings can now participate in one
deterministic engineering check when the narrow raster evidence is fully
qualified, but genuine archival scanned-chain generalization, a hard OCR region
timeout and installed acceptance are still missing. This is not a general
scanned-engineering claim and not a release.
