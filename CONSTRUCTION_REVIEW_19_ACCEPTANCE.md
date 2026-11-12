# CONSTRUCTION REVIEW-19 — Acceptance

**Status:** source implementation, **uncommitted and unreleased**, **not
independently reviewed**. This is a self-assessment, not a certification.

---

## 1. Gate verdicts

| Gate | Verdict | Evidence |
|---|---|---|
| **A — Existing system integration** | **ACCEPTABLE** | The change is inside the existing `dimension_annotations` → A–G subject → coverage/report/assistant path. No second parser, comparator, evidence store, schema, provider, OCR/VLM, scheduler or pipeline. |
| **B — Geometry-first integrity** | **ACCEPTABLE** | Production-path tests keep the same line, boundaries and subject for 1000 / 1010 / 700 / 1300 on one geometry; the cue has `value_used=false`; a `/Rotate 90` page is invariant. Real WCU: 0 of 111 subjects lost. |
| **C — Recoverable review coverage** | **PARTIAL** | 111 → 129 admitted subjects, 0 lost, 18 recovered. 8 value-dependent candidates remain withheld because the cue is not decisive; 84 candidates remain withheld overall. No incorrect association was created. |
| **D — Disagreement sensitivity** | **PARTIAL / ACCEPTABLE at evidence level** | A controlled contradictory value keeps the subject and produces `contradicted` with both values; 9 applied real cases are recorded. No user-facing finding is created; the report says this explicitly. |
| **E — Engineering authority** | **ACCEPTABLE** | The recovered subjects remain `page_feature_pair` geometric spacings; no wall/beam/column/opening/pipe/duct or physical-instance identity is claimed. No comparison or finding is fabricated. |
| **F — Open metric benchmark** | **PARTIAL** | CC BY-SA 4.0 BIM4LCA Office Timber BuildingPermit ARCH/STRUCTURAL/HVAC/ELE models acquired and hash-verified; a model-derived 1:150 ARCH plan PDF was processed by the production engine (2 supported dimensions, separate oracle). Full ARCH/HVAC ZIPs were not downloaded; no structural/MEP PDF; cross-model alignment not established. |
| **G — Independent evaluation** | **PARTIAL** | Real WCU and model-derived benchmark PDFs are kept distinct. No untouched real-professional holdout exists; the WCU set is known/development data. |
| **H — Real engineering usefulness** | **PARTIAL** | Real WCU: 8 R-J1 exact chains and 3 documentary inquiries completed; 129 geometric subjects; **0 comparisons**. No new real engineering comparison was produced because no admitted comparison partner exists. |
| **I — Full product coverage truth** | **ACCEPTABLE** | `CONSTRUCTION_REVIEW_19_ENGINEERING_COVERAGE.md` records what executes, what qualifies, what is documentary, what is not applicable and what is unsupported. |
| **J — Native Windows acceptance** | **PARTIAL** | Actual source Tauri/WebView2 app: Results, coverage, finding accept/persist across restart, assistant, management 5-page and detailed 15-page PDFs through native Save As. Fresh folder intake/full review, stop/resume and installed/frozen shell NOT VERIFIED. |
| **K — Performance** | **ACCEPTABLE** | The cue is local/bounded; WCU total 124.2 s (earlier CR19 run 115.9 s) under concurrent host load. No all-pairs or external work added. |
| **L — Regression and preservation** | **ACCEPTABLE** | WCU annotation status counts unchanged, 1,073 common identities, 0 subjects lost, 3 findings and R-J1 8/8 preserved. Isolated per-file suite **277 files / 3,284 passed / 14 skipped / 5 failed**: four documented historical baselines and one stale Phase 5I hash that passed **21/21** after the logged 5H/5I re-baseline. Focused Python 134 passed/1 skipped; Rust 177+3 (1 ignored); frontend 146/146 + contracts; packaging guards pass. |
| **M — Canonical documentation** | **ACCEPTABLE** | Seven CR19 records, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md` and a sanitized snapshot updated. |
| **N — Source/release protection** | **ACCEPTABLE** | New source checkpoint verified 1,871/1,871 entries/0 mismatch. No commit, push, tag, package, installer, MAIN/PILOT/USB or client data change. |

---

## 2. Required overall verdicts

| Area | Verdict |
|---|---|
| 1. Geometry-first correspondence integrity | **ACCEPTABLE** |
| 2. Correctly recovered engineering-subject coverage | **PARTIAL** |
| 3. Discrepancy detection sensitivity | **PARTIAL** (evidence-level; no confirmed finding) |
| 4. Metric multi-discipline benchmark readiness | **PARTIAL** |
| 5. Engineering analysis capability across disciplines | **PARTIAL** |
| 6. Native Windows integration | **PARTIAL** |
| 7. Regression/source/documentation integrity | **ACCEPTABLE** |

---

## 3. What CR19 proves

**PROVEN FROM SOURCE**

* the candidate score contains a value term and CR18 withheld the derived
  subject rather than fixing the selection;
* the new cue uses only text/vector geometry and has no value input;
* stage D previously required value agreement and now accepts a qualified
  geometry-first correspondence;
* a contradiction is recorded as evidence, not converted to a finding.

**IMPLEMENTED**

* `_geometry_first_correspondence`, reading-side/alignment helpers,
  termination-anchored independent boundaries, corroboration evidence and the
  stage-D/feature-subject admission change;
* additive coverage/report/contract fields and version bumps.

**VERIFIED AT RUNTIME**

* 7 new adversarial production-path tests and the updated CR18 regression;
* isolated per-file suite: 277 files / 3,284 passed / 14 skipped / 5 failed (4 known baselines + the Phase 5I hash, which passed 21/21 after the logged re-baseline);
* WCU 49-page A/B with the measured preservation/recovery figures;
* model-derived IFC → 1:150 PDF → production engine (2 supported dimensions);
* actual native app Results/review/restart/assistant/PDF Save As;
* Rust, frontend and packaging checks.

**PARTIAL**

* coverage recovery (18 new, 8 value-dependent still withheld);
* discrepancy detection (evidence-level, not a user-facing inquiry);
* open metric benchmark (one ARCH sheet; no structural/MEP sheet; no alignment);
* real engineering usefulness (no real comparison);
* native workflow (imported run, not fresh folder-to-full-review);

**NOT VERIFIED**

* fresh native folder intake and full review;
* mid-run UI stop/resume on a fresh V2 run;
* installed/frozen 0.9.x shell;
* installed native Save As;
* cross-project assistant isolation on this candidate;
* professional-drawing generalization of the model-derived benchmark.

**UNSUPPORTED**

* building-element or physical-instance identity from a generic feature span;
* cross-discipline coordination from the current evidence;
* fire/civil/electrical/HVAC semantic checks;
* a confirmed construction defect from a paper-scale disagreement.

---

## 4. Remaining limitations and next opportunity

1. **8 value-dependent candidates remain withheld.** They are not a coverage
   success; they are the exact cases where the cue is not decisive (small
   alignment margin, unstable reconstruction, competing scale-consistent spans
   or missing feature lines).
2. **No real comparison was created.** WCU has no admitted value-independent
   comparison partner. The 13 navigation links are not correspondences.
3. **The model-derived sheet is not a professional drawing.** It proves the
   IFC → PDF → engine path, not office-drawing generalization.
4. **Cross-discipline alignment is not established.** The four BIM4LCA
   BuildingPermit models are acquired and validated individually, not linked.
5. **The full suite result is pending** at the time this record was written; the
   final JSON is preserved in `snapshots/construction_review_19/` when complete.

**Single most valuable next opportunity:** a value-independent
subject-correspondence layer that turns an admitted feature span into a
comparison only when a validated printed callout/view reference localizes the
target subject in a related view or drawing. This reuses the existing
`view_references`, `printed_callouts`, `source_pointer`, A–G subject evidence and
`compare_dimension_pairs` owners, and can be developed on the BIM4LCA
model-derived benchmark. It is not authorized or started by CR19.

---

## 5. Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

Subject to the explicit PARTIAL/NOT VERIFIED items above. This is not an
independent review and not a release certification.
