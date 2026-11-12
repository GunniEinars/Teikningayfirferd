# CONSTRUCTION REVIEW-16 — Acceptance

Date: 2026-11-09.
Slice state: implemented in source, uncommitted, unreleased, not pushed, not
independently reviewed.

## 1. Acceptance gates

| gate | verdict | evidence |
|------|---------|----------|
| A — source integrity | PASS | canonical root/branch/HEAD confirmed; no reset/stash/discard/stage/commit/push/tag; installed MAIN/PILOT/USB/databases untouched; disposable temp data dirs only |
| B — metric-first support | PASS | bare mm byte-identical; `2400 mm`/`240 cm`/`2,40 m`/space-grouped mm parsed exactly; 37 parser tests; real `case-USK24030047` metric result preserved with only 4 new `observed` explicit-unit notes |
| C — imperial support | PASS | feet-and-inches incl. fractions and prime variants parsed exactly; 244 real WCU dimensions scale-corroborated; non-length forms refused |
| D — admission-funnel visibility | PASS | before/after WCU funnel and per-stage counts recorded; exact root cause proven from persisted data |
| E — scale/view authority | PASS | WCU views 138 (124 explicit) unchanged; the 244 supported values agree with their declared local/global scale; non-agreeing spans stay ambiguous/refused |
| F — engineering geometry | PASS | 244 scale-corroborated dimensions; 39 geometric associations; many exact scale errors |
| G — engineering subject understanding | PARTIAL | 39 geometric associations, but no shared value-independent subject across views/drawings |
| H — real engineering usefulness | **BLOCKED BY ENGINEERING EVIDENCE** | 0 comparisons / 0 engineering findings; WCU has no value-independent shared subject; no comparison was manufactured |
| I — generalization | PARTIAL | one real professional set (WCU); no untouched professional holdout (public sources 404/403); Icelandic corpus is development/tuned, not blind |
| J — performance | PASS | WCU index 48.12 s vs CR15 53.89 s; extract 33.21 s; detect 1.96 s; no regression |
| K — professional integration | PARTIAL | source-level preserved and the new rows use existing fields/contract; native Tauri/WebView2, Results, PDF native Save As and assistant were **not** exercised this slice |
| L — regression | PASS | focused batches 78 / 256(+1 documented pre-existing Stage 4B2R baseline) / 212(+5 skipped) / 105(+1 skipped) / 21 passed; full single-process suite not run |
| M — documentation | PASS | CR16 records created; AGENTS/ARCHITECTURE/README/CHANGELOG/TESTING updated; obsolete "imperial units never implemented" statement corrected |
| N — release protection | PASS | no commit, push, tag, installer, installed-data mutation or release |

## 2. Required verdicts

1. **Metric measurement intelligence — ACCEPTABLE (prerequisite).**
   Metric lengths are parsed and normalised exactly, including the Icelandic
   decimal comma, and existing metric behaviour is preserved. This is measurement
   authority; it is not a new metric comparison.
2. **Imperial measurement intelligence — ACCEPTABLE (prerequisite).**
   Imperial feet-and-inches are parsed exactly and validated against real
   declared architectural scales. 244 real dimensions moved from invisible to
   scale-corroborated.
3. **Real engineering analysis advancement — BLOCKED BY ENGINEERING EVIDENCE.**
   No new completed engineering comparison or finding. The prerequisite is
   implemented; the missing stage is a value-independent shared engineering
   subject, which WCU does not provide in the engine's admissible shape.
4. **Generalization and holdout validation — PARTIAL.**
   Evaluated on one real professional set and one real metric case; no untouched
   professional holdout exists this session.
5. **Product integration and preservation — PARTIAL.**
   Source contracts and statistics are preserved; the native reviewer path was
   not re-exercised.

## 3. What is PROVEN / IMPLEMENTED / VERIFIED / NOT VERIFIED

**PROVEN FROM SOURCE**
- The candidate gate `^\d{2,5}$` + `float(text)` and the mm-only unit model were
  the earliest incorrect assumptions for imperial input.
- The persisted WCU run had 288 bare-integer rows and 0 imperial rows despite
  2,074 imperial text spans.

**IMPLEMENTED**
- `engineering_quantity.py`; candidate-gate and `_candidate_lines` integration;
  `DIMENSION_ANNOTATION_VERSION` 2.17.0; `INDEX_RULE_VERSION` 2.9.14;
  Phase 5H/5I re-baseline.

**VERIFIED AT RUNTIME**
- 49/49 WCU pages; 1,073 annotations / 244 supported / 39 associations;
  metric case preserved; focused and regression test batches.

**NOT VERIFIED**
- Native Tauri/WebView2 Results, PDF native Save As, deterministic assistant on
  the new evidence;
- full isolated Python suite;
- Rust/desktop suites (no code change);
- a second real professional holdout / new Icelandic municipal source.

**UNSUPPORTED (by design)**
- metric values whose unit is only a page-level metre note (explicit value units
  only; bare decimals refused);
- imperial OCR-origin numeric admission;
- any comparison derived from equal values or shared labels.

## 4. Remaining engineering bottlenecks

1. **Value-independent subject binding on imperial US sheets** — the next real
   blocker for a comparison; no S-mark tagged chains or closed-footprint printed
   marks are admitted on WCU.
2. **Schedule/detail cross-view subject identity** — needed to turn measured
   dimensions into comparisons on architectural sets.
3. **Raster/scanned imperial support** — out of scope here.
4. **Untouched professional holdout** — blocked by source availability.

## 5. Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW**

This verdict covers the bounded CR16 implementation (unified metric-first
measurement parser + candidate-gate integration). It does **not** claim real
engineering comparison success: that gate is explicitly **BLOCKED BY ENGINEERING
EVIDENCE**, as reported above.
