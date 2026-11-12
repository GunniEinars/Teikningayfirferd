# CONSTRUCTION REVIEW-7 — IMPLEMENTATION

**Date:** 2026-11-09
**Status:** Implemented in source; unreleased; not independently reviewed.
**Capability:** R-J1 consecutive dimension-chain arithmetic integrity.

## 1. Summary

R-J1 reads the dimension evidence the engine already persists and checks one
narrow engineering statement:

> A run of consecutive termination-bounded printed dimensions covers exactly the
> same extent as a parallel overall dimension; the sum of the segment values
> should equal the overall value within the printed-value rounding allowance.

The chain structure is established from native geometry, view membership and
scale, never from the printed values. Only after qualification are the values
summed and compared. A different overall value therefore reaches the check and
becomes a persisted advisory inquiry instead of being discarded by an equality
admission rule.

## 2. New module

`bim_review_engine/bim_engine/dimension_chain.py` —
`DIMENSION_CHAIN_VERSION = "1.0.0"`, `DIMENSION_CHAIN_RULE_ID = "R-J1"`.

### Public surface

- `ChainReading` — one printed dimension with its annotation key, printed text
  and value, boundaries, dimension line, span, scale, bbox and scale agreement.
- `DimensionChain` — one qualified chain, its overall reading, sum, difference,
  rounding allowance and outcome.
- `DimensionChainResult` — all chains plus candidate, refusal and exclusion
  counts; JSON-serialisable.
- `candidate_pages(db, run_id)` — cheap adaptive-plan selection: a page with at
  least two supported linear dimensions on one line. It does **not** require the
  values to agree.
- `detect_dimension_chains(db, run_id, page_uids=None)` — read-only detection.
- `summarise_for_coverage(db, run_id)` — projects the latest persisted R-J1 rule
  evaluations into `analysis_coverage` without re-running the check.
- `DimensionChainClosure` — the deterministic rule.

### Thresholds

| Threshold | Value | Reason |
|---|---|---|
| same dimension line | 0.5 pt | absorb line-width/storage rounding |
| shared termination | 0.15 pt | recorded native boundaries are normally exact |
| overall endpoint match | 0.25 pt | 0.85 pt at 1:10 is a real 3 mm gap, not rounding |
| minimum chain length | 2 segments | a single dimension is not a chain |
| rounding allowance | `max(p, 0.5·(n+1)·p)` | integer-mm printed-value rounding; `p` = 1 mm, or 0.1 mm with one decimal |

### Refusal and exclusion behaviour

The check refuses, and records the reason, when:

- a line carries two different printed values over the same extent;
- segments overlap or have zero length;
- no parallel overall covers the chain exactly;
- more than one distinct overall value covers the extent;
- more than one distinct chain partition covers the extent;
- an annotation is not native, not millimetre, not an explicit view scale, or
  has unresolved view membership.

It excludes (counts as not eligible) OCR-origin, non-mm, unresolved-view,
scale-disagreement and zero/invalid geometry readings. Nothing is guessed and no
finding is generated from a refusal.

## 3. Rule registration

- `bim_engine/constants.py` adds
  `CAT_DIMENSION_CHAIN = "dimension_chain_integrity"` and the category to
  `CATEGORIES`. `RULE_SET_VERSION` is **3.6.0**.
- `bim_engine/rules.py` imports and registers `DimensionChainClosure()` in
  `ALL_RULES`; the module docstring now lists R-I1, R-D2 and R-J1.
- The finding severity is `inquiry`, confidence `strong`; the finding is
  explicitly advisory and never asserts which printed value is correct.

## 4. Adaptive plan

- `adaptive_analysis.py` imports `DIMENSION_CHAIN_RULE_ID` and
  `dimension_chain_candidate_pages`.
- `CHECK_REGISTRY` gains an R-J1 entry with required evidence and alternate
  routes.
- `_page_checks` gains `is_chain_page`; `checks["R-J1"]` is `selected` only for
  pages with at least two supported dimensions on one line.
- The selection summary adds
  `pages_selected_for_dimension_chain_check`.
- The plan remains advisory; the rule re-qualifies every chain.
- R-J1 re-adds any qualifying page the plan under-selected, mirroring R-I1.

## 5. Coverage, contract, reports and assistant

### Coverage (`analysis_coverage.py`)

- `CoverageSummary.dimension_chain_coverage` is additive.
- `summarise_for_coverage` reads the latest detection's R-J1
  `rule_evaluations`; it never re-runs the check.
- The projection reports `status` (`completed` / `not_applicable`), pages,
  qualified chains, exact/rounding/disagreement counts, checked segment
  readings, refused candidates and excluded readings.
- The authority is
  `advisory_arithmetic_consistency_not_engineering_signoff`.
- Limitation text states the scope boundary and repeats that a disagreement is
  an advisory inquiry, not a confirmed design defect.
- `COVERAGE_VERSION` is **1.14.0**.

### Contract (`review_contract.py`)

- The existing `analysis_coverage` projection carries the additive nested
  `dimension_chain_coverage`; no new comparison row, evidence store or finding
  route is added.
- `CONTRACT_VERSION` is **1.45.0**.

### Reports (`report_pdf.py`)

- Both management and detailed reports render a bounded
  `Samfelld víddarkeðja: …` summary when chains were checked, and a truthful
  "no qualified chain" note when the check was not applicable.
- The detailed report also carries the findings lifecycle and the detailed
  coverage rows; an R-J1 disagreement appears as an inquiry with its evidence.
- `REPORT_VERSION` is **1.5.19**.

### Assistant (`review_assistant.py`)

- `_coverage_facts` exposes a `dimension_chain` fact block.
- The overview answer reports checked chains, exact/rounding/disagreement counts
  and the advisory authority.
- `ASSISTANT_VERSION` is **1.3.7**.

### Results (`desktop`)

- `types.ts` adds `DimensionChainCoverage` and
  `AnalysisCoverage.dimension_chain_coverage`.
- `nidurstodur.ts` adds bounded coverage rows for checked chains, exact matches,
  within-rounding matches, disagreements and refused candidates.
- `i18n.ts` adds the Icelandic labels and the category label
  `category.dimension_chain_integrity`.
- No new dashboard, route or viewer is created.

## 6. Finding evidence

Each `arithmetic_disagreement` finding carries:

- one evidence anchor per printed segment (`role=chain_segment`) and one for the
  overall dimension (`role=chain_overall`), with text bbox and boundary/line
  notes;
- the source drawing identifier and rel path;
- a `comparison_json` payload with page, view, orientation, scale, chain line
  and boundaries, overall line and boundaries, segment readings, sum, overall,
  difference, rounding allowance and outcome;
- explicit flags `printed_value_used_for_chain_identity=false` and
  `geometry_established_independently_of_values=true`.

The fingerprint includes the page, view, orientation, scale, chain extents,
segment values and overall value. Repeat analysis refreshes the same row and
preserves human review state; it does not duplicate the finding.

## 7. Fail-closed behaviour

- A missing `dimension_annotations` table returns an empty result, not a clean
  claim.
- A read exception produces an R-J1 `not_applicable` run evaluation with the
  exception type; no finding is fabricated.
- Ambiguous, competing or incomplete evidence produces a refusal with a reason.
- A difference inside the rounding allowance produces a completed check, not a
  finding.
- A geometric endpoint mismatch is refused, not converted into a false
  arithmetic disagreement.

## 8. Versions and unchanged boundaries

| Version | Before | After |
|---|---|---|
| `RULE_SET_VERSION` | 3.5.0 | **3.6.0** |
| `CONTRACT_VERSION` | 1.44.0 | **1.45.0** |
| `COVERAGE_VERSION` | 1.13.0 | **1.14.0** |
| `REPORT_VERSION` | 1.5.18 | **1.5.19** |
| `ASSISTANT_VERSION` | 1.3.6 | **1.3.7** |
| `DIMENSION_CHAIN_VERSION` | — | **1.0.0** |
| `INDEX_RULE_VERSION` | 2.9.12 | 2.9.12 (unchanged) |
| schema | v18 | v18 (unchanged) |

The mutable Phase 5H/5I registry was re-baselined through the logged
`generate_phase5h_artifacts.py` / `generate_phase5i_artifacts.py` mechanism.
No schema migration, comparator change, provider call, OCR/VLM change,
scheduler change, installer change or installed-data change was made.

## 9. Files changed

New production module:

- `bim_review_engine/bim_engine/dimension_chain.py`

Existing production files:

- `bim_review_engine/bim_engine/constants.py`
- `bim_review_engine/bim_engine/rules.py`
- `bim_review_engine/bim_engine/adaptive_analysis.py`
- `bim_review_engine/bim_engine/analysis_coverage.py`
- `bim_review_engine/bim_engine/review_contract.py`
- `bim_review_engine/bim_engine/report_pdf.py`
- `bim_review_engine/bim_engine/review_assistant.py`
- `desktop/src/types.ts`
- `desktop/src/views/nidurstodur.ts`
- `desktop/src/i18n.ts`

Tests and evidence:

- `bim_review_engine/tests/test_construction_review_7_dimension_chain.py` (17 tests)
- version assertions updated in four existing tests
- `snapshots/construction_review_7/` (aggregate evaluation JSON and reproducibility tools)

Documentation:

- this file and the other three CR7 records
- `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md`

## 10. Verification performed for this implementation

- 17/17 CR7 production-path tests.
- 121/121 neighbouring rule/adaptive/contract/assistant tests.
- 59/59 Phase 5H/5I integrity tests.
- Desktop typecheck, 146/146 layout checks, analysis/analysis-copy/assistant
  contracts.
- Isolated full Python suite (267 files): 3,141 passed, 11 skipped, 4 failed;
  all four failures are classified known/pre-existing (see acceptance record).
- Fresh real 116-sheet and 44-sheet production runs (isolated data roots).
- Both PDF report kinds built from the real 116-sheet run and from a synthetic
  disagreement run; the assistant answered from the authoritative contract.
- Packaging/workspace, release-publication, qualification and toolchain gates
  passed.

## 11. Not implemented

- Native Tauri/WebView2 Results visual journey for the new rows: **NOT VERIFIED**.
- Installed/frozen GUI, installer, release, push, tag, MAIN/USB changes: none.
- Cross-drawing subject identity, physical-instance correspondence, opening
  schedules, member sizing and raster dimension-line geometry: unchanged.
