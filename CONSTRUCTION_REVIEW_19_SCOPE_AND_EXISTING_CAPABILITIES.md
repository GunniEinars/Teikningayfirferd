# CONSTRUCTION REVIEW-19 — Scope and existing-capability assessment

**Date:** 2026-11-09 (work continued into 2026-11-10 local time)
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**Status:** source implementation, **uncommitted and unreleased**, **not independently
reviewed**.

This record is the mandatory current-state assessment for CR19. It is based on the
actual source, the actual SQLite run produced for this slice, the CR17/CR18
records and runtime acceptance, not on filenames or documentation claims.

---

## 1. Source/checkpoint protection

| Item | Result |
|---|---|
| Canonical root | confirmed by `git rev-parse --show-toplevel` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Working tree | accumulated CR17/CR18/AE source and documentation changes; preserved |
| CR17 checkpoint | `cr17-source-checkpoint-20261109T2005Z` preserved |
| New CR19 pre-change checkpoint | `C:\Users\goe\Build\_archive\teikningayfirferd\cr19-source-prechange-20261109T2330Z` |
| Checkpoint entries / bytes | 1,871 files / 47,021,660 bytes |
| Checkpoint verification | 1,871/1,871 SHA-256 verified, 0 missing, 0 mismatch |
| Installed MAIN/PILOT/USB | not touched |
| Client drawings | not modified |

No commit, push, tag, package, installer or installed-data mutation was made
without owner authorization.

---

## 2. Verified starting versions

The source was inspected rather than assumed:

| Constant | CR18 stated | Actual at CR19 start |
|---|---|---|
| `DIMENSION_ANNOTATION_VERSION` | 2.19.0 | 2.19.0 |
| `FEATURE_SPAN_SUBJECT_VERSION` | 1.1.0 | 1.1.0 |
| `INDEX_RULE_VERSION` | 2.9.16 | 2.9.16 |
| `MEASUREMENT_SUBJECT_VERSION` | 1.2.0 | 1.2.0 |
| `REPORT_VERSION` | 1.5.26 | 1.5.26 |
| `CONTRACT_VERSION` | 1.51.0 | 1.51.0 |
| `COVERAGE_VERSION` | 1.19.0 | 1.19.0 |
| `RULE_SET_VERSION` | 3.11.0 | 3.11.0 |
| schema | v18 | v18 |

---

## 3. Reconciliation of the reported WCU numbers

CR17 and CR18 used different status words for the same real collection. The
current authoritative `analysis_coverage` for the CR19 run reports:

* 49 pages evaluated;
* 1,073 native dimension annotations;
* 244 supported, 331 ambiguous, 346 observed, 151 refused, 1 partial;
* 129 admitted measurement subjects (129 `feature_span`, 1 type-level marked-element
  subject is also counted in `annotations_with_subject_scope`);
* 84 withheld subject candidates;
* 3 documentary findings (R-D1 1, R-E1 1, R-E2 1);
* 0 current V1/V2 comparisons (WCU has no admitted comparison partner);
* R-J1 `dimension_chain_coverage`: 4 applicable pages, **8 qualified chains**,
  **8 consistent exact**, 0 arithmetic disagreements, 19 checked segment
  readings, 38 candidates refused as `no_parallel_overall_dimension`.

Therefore the CR17 statement “eight completed consistent WCU chains” is the
claim that matches the current coverage contract (8 qualified / 8 exact / 0
disagreements). The CR18 wording “8 applicable / 5 clean / 0 findings” is **not
reproduced by the current coverage contract**; no chain or finding was lost in
CR18, and the current run has 8 exact chains. The “5 clean” is treated as a
superseded status-count wording, not as a second set of five chains. CR19 does
not change R-J1.

The CR18 statement “111 admitted feature-span subjects” is reproduced exactly.
CR18’s 26 value-dependent withheld subjects and 94 total withheld candidates are
also reproduced on an unmodified CR18 run. CR19 changes those specific counts as
recorded in `CONSTRUCTION_REVIEW_19_GEOMETRY_INDEPENDENCE.md`.

---

## 4. Capability inventory

Classification meanings: **working** = implemented and exercised; **incorrectly
used** = an existing owner was reused for a purpose that loses authority;
**incompletely integrated** = implementation exists but the normal path does not
exercise it; **insufficient** = exists but cannot establish the required
evidence; **missing** = no owner exists.

| Area | Classification | Owner / evidence |
|---|---|---|
| Folder intake, registration, occurrence accountability | working | Rust registry, schema v18 `run_inputs`/`run_input_pages` |
| Native extraction (text, vector primitives, rotation frame) | working | `extraction.py`, `drawing_model.py`; WP2A |
| Raster/OCR title-block and body evidence | working but not active in this run | `ocr_integration.py`, `ocr_documentary_evidence.py`; OCR flags off |
| Metric/imperial quantity parsing | working | `engineering_quantity.py` (CR16) |
| View detection, headings, scale authority | working | `drawing_views.py`, `scale_convention.py`; 112 views on WCU |
| Dimension annotations, terminations, candidate selection | **incorrectly used for subject identity before CR19** | `dimension_annotations.py` |
| Closed-footprint subjects | working | `measurement_subject.py`; CORE-Q2/Q4 |
| Feature-span subjects | working; **insufficient when the value selected the extent** | `measurement_subject.py`; CR17/CR18 |
| Marked-element / profile subjects | working | CORE-Q2, WP2B, G4C–G4F |
| Grid-axis subjects and correspondence | working read-only | `grid_axes.py`, `grid_correspondence.py`, `grid_subject_comparison.py` |
| Stage A–G subject evidence | working; **stage D conflated measurement establishment with numeric corroboration** | `dimension_subject_binding.py` |
| Drawing references and view links | working | `references.py`, `reconcile.py`, `view_references.py` |
| Cross-view (CORE 3A) and cross-revision (CORE 3B) V1 comparisons | working when the relationship is admitted; not applicable on WCU | `cross_view_comparison.py`, `visual_comparison.py` |
| Duplicate-submission equality | working | `duplicate_submission.py` |
| R-A…R-H1 documentary rules | working | `rules.py`; 3 findings on WCU |
| R-I1 duplicate extent | working | `duplicate_dimension.py` |
| R-J1 dimension chain | working | `dimension_chain.py`; 8 exact on WCU |
| R-J2 foundation pads | working when foundation evidence exists; n/a on WCU | `foundation_pads.py` |
| R-J3 opening schedule | working when a schedule exists; n/a on WCU | `opening_schedule.py` |
| R-J4 opening property | working when same-basis evidence exists; n/a on WCU | `opening_property_consistency.py` |
| Project-property consistency | working | `project_property_consistency.py` |
| V1/V2 comparison execution | working | `visual_comparison.py`, V2 orchestrator |
| Results grouping, coverage, PDFs, assistant | working | `review_contract.py`, `analysis_coverage.py`, `report_pdf.py`, `review_assistant.py` |
| Native Windows review workflow | working for imported runs; **folder-to-full-review and stop/resume not re-exercised** | Tauri/WebView2 |

---

## 5. The actual upstream deficiency

CR18 established that the annotation candidate score contains a
**value-agreement term**:

```
score = 0 if the candidate span agrees with the printed value at a local scale
        (1000 otherwise)
      + alignment distance
      + line-coordinate distance
```

The value therefore participates in **candidate selection**, not only in later
corroboration. The final subject identifier is value-free, but the geometry it
describes was selected with the number. CR18 stopped promoting such subjects
(`geometry_stable = false`), which is safe but leaves a recoverable subject
unresolved.

CR19's correction is to identify a **separate value-independent correspondence**
inside the existing candidate set and to use it for subject admission, while the
original value-validated association remains recorded. The correction is
described in `CONSTRUCTION_REVIEW_19_GEOMETRY_INDEPENDENCE.md`.

---

## 6. What CR19 deliberately did not do

* no new parser, comparator, evidence store, schema migration, provider, OCR
  model, scheduler, bridge/installer or second pipeline;
* no change to R-J1–R-J4, R-I1, CORE 3A/3B or V2 materialisation;
* no conversion of a geometric span into a building-element or
  physical-instance identity;
* no comparison or finding was manufactured to show progress;
* no real client drawing or installed database was modified.

---

## 7. Records

* `CONSTRUCTION_REVIEW_19_GEOMETRY_INDEPENDENCE.md`
* `CONSTRUCTION_REVIEW_19_OPEN_METRIC_BENCHMARK.md`
* `CONSTRUCTION_REVIEW_19_ENGINEERING_COVERAGE.md`
* `CONSTRUCTION_REVIEW_19_IMPLEMENTATION_AND_TESTING.md`
* `CONSTRUCTION_REVIEW_19_NATIVE_ACCEPTANCE.md`
* `CONSTRUCTION_REVIEW_19_ACCEPTANCE.md`
