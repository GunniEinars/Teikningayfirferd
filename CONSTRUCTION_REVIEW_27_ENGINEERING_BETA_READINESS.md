# CONSTRUCTION REVIEW-27 — Engineering BETA readiness

Date: 2026-11-10
Status: honest readiness assessment; no release, installer or installed-data change.

> **Current-state note (CR29-R3, 2026-11-11).** The CR29-R3 OCR containment
> correction changes execution safety, not engineering capability. The
> Engineering BETA verdict remains **NO-GO/PARTIAL**; the 14 real OCR
> identity/reference failures are still a separate work item. Frozen execution
> and a naturally occurring ONNX hang remain unverified. See
> `CONSTRUCTION_REVIEW_29_R3_CONTAINMENT_CORRECTION.md`.

## What CR27 changes for Engineering BETA

It establishes an independent raster apparatus benchmark, explains the OCR
reliability baseline, evaluates the existing-first methods, and adds one bounded
**advisory** raster dimension-apparatus evidence class to the normal OCR review.
It does not make raster drawings engineering-comparable.

## Multidiscipline capability matrix (unchanged by CR27 unless noted)

| Capability | State | Evidence |
|---|---|---|
| Architecture — plans, openings, schedules | PARTIAL | R-J3 (opening schedule), R-J4 (opening property), CR10–CR12 real 75-page set |
| Structures — dimensions, chains, foundations | ACCEPTABLE for native type-level checks | R-J1, R-J2, V1, CORE 3A/3B, 116-sheet real run |
| Foundations | PARTIAL | R-J2 type/occurrence consistency on 116 sheets |
| Civil/site | NOT IMPLEMENTED | no production rule |
| Plumbing / heating | DOCUMENTARY ONLY | CR4/CR5/CR6 references, R-D1/R-D2; no dimension check |
| HVAC | DOCUMENTARY ONLY | same |
| Electrical | DOCUMENTARY ONLY | same |
| Fire protection | NOT IMPLEMENTED | no production rule |
| Schedules/details | PARTIAL | R-J3/R-J4, G4E printed callouts, G4F source pointer |
| Cross-view / cross-drawing | PARTIAL, native-only | CORE 3A/3B, CORE-Q5, G4A/G4F; real 44-sheet 18 current comparisons |
| Cross-discipline coordination | BLOCKED BY SOURCE EVIDENCE | no coherent real native ARCH+STRUCT+MEP set |
| Raster-only drawings | **ADVISORY APPARATUS ONLY (CR27)** | 12/12 HABS apparatus spans; 0 subjects, 0 comparisons |
| OCR runtime | PARTIAL | baseline identity failures reproduced; native crash/timeout not root-caused |

## Raster milestone status

- **Raster apparatus geometry:** ACCEPTABLE for clean, tick-terminated native
  scan dimension strings; PARTIAL overall (text-on-line and dense-plan styles
  still refuse).
- **Raster engineering subject:** BLOCKED. The genuine HABS plan carries no
  value-independent element subject; its dimension strings measure overall
  building dimensions.
- **Raster comparison:** NOT ESTABLISHED. No raster comparison or finding was
  created.
- **Scanned generalization:** PARTIAL. The positives are genuine archival scans
  (HABS), but the controlled cases are rasterized native PDFs.
- **Bulk performance:** PARTIAL. The pass is bounded and cheap relative to OCR,
  but a 200-sheet scanned project remains OCR-bound (minutes per page).

## Release and packaging

- CR23's packaging preflight remains the authority; CR27 adds no dependency to
  the frozen bridge beyond the OCR stack already bundled for OCR builds.
  `requirements-ocr.txt` already pins `opencv-python-headless==5.0.0.93` and
  `numpy==2.5.4`; `desktop/packaging/bim_bridge.spec` already collects
  `bim_engine` submodules and the OCR stack, so the new module is included.
- A native-only build never runs the pass (OCR is disabled) and the lazy import
  returns `raster_stack_unavailable`.
- The known `workspace_paths` third-sibling assertion is environment-only; the
  guard still refuses the sibling. No directory was deleted or allowlisted.
- No installer was built, installed or distributed.

## Verdict

**Engineering BETA: NO-GO for a general engineering claim.** The product remains
a deterministic, evidence-first reviewer that is useful on native drawings and
can now *truthfully describe* some scanned dimension apparatus. It cannot yet
perform a scanned engineering check, and the multivariate discipline coverage
still depends on source evidence and later authorized slices.

The single highest-value next step is **scanned dimension apparatus + subject
integration with a validated real scan that carries a value-independent element
subject** — not a broader detector and not a new comparison rule. The concrete
prerequisite is a genuine scanned drawing family where an element mark/footprint
and a dimension apparatus coexist, so one existing deterministic check (R-J1 or
R-I1) can complete on raster evidence without weakening the native policy.
