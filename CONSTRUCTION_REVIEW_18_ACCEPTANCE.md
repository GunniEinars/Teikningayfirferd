# CONSTRUCTION REVIEW-18 — Acceptance

**Date:** 2026-11-09
**Slice:** value-independent feature-span subject qualification; metric
multi-discipline source research.
**Status:** bounded correction implemented and verified; new metric
multi-discipline acquisition **BLOCKED**.

---

## 1. Independent review sample (Phase C)

43 stratified crops were rendered from the real WCU and metric PDFs. **42 were
independently inspected** (all except ID 36). Labels were not copied from engine
predictions; each was judged against the visible dimension apparatus,
terminations, boundaries, feature lines, view/scale and text meaning.

| Stratum | Inspected | Result |
|---|---|---|
| Admitted feature subjects (WCU 8, metric 8) | 16 | 16/16 had a real dimension line, terminations and feature lines at the recorded boundaries; no wrong class was claimed |
| Value-dependent withheld | 7 | 7/7 showed plausible competing parallel lines with different extents; withholding is justified |
| Other withheld (missing/competing feature line) | 7 | 7/7 showed a genuinely missing or competing boundary feature |
| Ambiguous observations | 12 | 6 clearly justified; 6 unresolved (the crop does not establish the scale/termination evidence the engine requires, or the label is not a dimension line) |

- **False association observed:** 0
- **Confirmed false refusal:** 0
- **Unresolved reference:** 6
- **Admitted-sample precision:** 16/16 (small, non-random sample; **not** a
  population precision estimate)
- **Recall / coverage:** not measured; no complete ground-truth denominator is
  available and none is invented.

The 21 subjects removed by the real WCU A/B were not counted as false refusals;
their annotation geometry is unchanged and their competing extents are real.

---

## 2. Gate verdicts

| Gate | Verdict | Evidence |
|---|---|---|
| **A — Source integrity** | **ACCEPTABLE** | CR17 checkpoint verified 5,074 entries / 0 missing / 0 SHA-256 mismatch; read-only. No reset/stash/discard/stage/commit/push/tag/install. |
| **B — Existing-capability understanding** | **ACCEPTABLE** | 17-area capability map and element-intelligence map in the scope record; source and tests inspected. |
| **C — Value-independent evidence** | **ACCEPTABLE for the subject claim; PARTIAL end-to-end** | Counterfactual fixtures and WCU A/B; no value-selected extent is admitted as a value-independent subject. Annotation association can still be value-validated; this is disclosed. |
| **D — Geometry correctness** | **ACCEPTABLE / PARTIAL** | 42-region inspection: 0 false associations, 0 confirmed false refusals, 6 unresolved. |
| **E — Existing capability reuse** | **ACCEPTABLE** | Qualification/evidence layer only; no new parser, subject store, comparator, planner or pipeline. |
| **F — Metric real-world readiness** | **PARTIAL** | `case-USK24030047` re-extracted/indexed (20 pages, 43 supported, 10 feature subjects); no new Icelandic project acquired. |
| **G — Multidiscipline authority** | **BLOCKED** | No new real common project/revision/subject/property pair; no cross-discipline claim or comparison created. |
| **H — Engineering usefulness** | **ACCEPTABLE** | A genuine integrity defect is corrected; 21 overclaimed subjects removed; no new rule invented to raise counts. |
| **I — Generalization** | **PARTIAL** | Imperial WCU + metric structural/plumbing; known development data, no untouched holdout. |
| **J — Coverage honesty** | **ACCEPTABLE** | 111 admitted / 94 withheld / 26 value-dependent; coverage, Results, both PDFs and the assistant separate subjects from comparisons and refuse a clean-drawing claim. |
| **K — Native product integration** | **ACCEPTABLE / PARTIAL** | Actual debug app: import, contract, Results rows, limitations, assistant, both PDFs via native Save As. Fresh full review, finding review and stop/resume not exercised. |
| **L — Performance** | **ACCEPTABLE** | WCU extract+cold index 51.6 s for 49 pages; no new I/O or external work; index cost is bounded by candidates per annotation. |
| **M — Regression** | **ACCEPTABLE** | Focused suites, real A/B with zero annotation geometry changes, 3 preserved documentary findings, isolated Python suite and Rust/frontend checks (see below). |
| **N — Documentation** | **ACCEPTABLE** | Six CR18 records plus canonical updates; versions and provenance recorded. |
| **O — Release protection** | **ACCEPTABLE** | No installer, release, commit, push, tag, MAIN/PILOT/USB or installed-data mutation. |

---

## 3. Required verdicts

1. **End-to-end engineering evidence integrity — PARTIAL.** The feature-span
   subject claim is now value-independent or explicitly withheld. The
   annotation-to-line association remains value-validated; this is the
   disclosed boundary.
2. **Geometry and existing subject intelligence — ACCEPTABLE / PARTIAL.**
   Existing element intelligence (R-J1–R-J4, R-I1, grid, project, references)
   is preserved. 42 real regions inspected, 0 false associations, 0 confirmed
   false refusals, 6 unresolved. Sample size is small.
3. **Real metric multidiscipline readiness — BLOCKED.** No new Icelandic
   project acquired; public access verified but development permission not
   established; buildingSMART drawing links are dead. The existing metric
   structural+plumbing case is evaluated.
4. **New engineering capability — NOT IMPLEMENTED.** CR18 is an integrity
   correction, not a new rule, element class or cross-discipline comparison.
5. **Complete Windows product integration — PARTIAL.** Results, both PDFs,
   native Save As and the assistant were exercised in the actual source app.
   A fresh full-review run, finding review persistence and stop/resume were not.
6. **Overall regression and source preservation — ACCEPTABLE.** The CR17
   checkpoint is intact; no client/installed data was touched; the removed
   subjects are a documented correctness reduction, not a hidden benchmark
   regression.

---

## 4. Final regression record

- Isolated per-file Python suite: **276 files / 3,281 passed / 14 skipped /
  4 failed / 0 errors / 0 crashes / 0 timeouts** (1,709.6 s, final-tree run). The
  four failures are the documented historical baselines: the
  `run_liveness.py: socket` audit, the two OCR title-block identity cases and the
  Stage 4B2R coverage expectation. Opt-in files requiring an absent OCR
  venv/environment report no collected tests and are not counted as passes. The
  single-process suite was not run.
- Rust: **177 unit passed + 1 ignored; 3 integration passed**.
- Frontend: `npm run typecheck` and the analysis/analysis-copy/assistant-context/
  review-status/state contract scripts passed.
- Packaging/source guards: workspace paths, release publication, qualification
  and toolchain scenarios passed (one symlink scenario and one historical
  artifact scenario skipped for environment reasons).
- Native app diagnostics: 0 console errors, 0 page errors, 0 request failures.

---

## 5. Exact remaining blockers and unsupported capabilities

- **Metric multi-discipline acquisition:** blocked by permission/unavailable
  files; no new real cross-discipline correspondence exists.
- **Annotation association:** the value can still choose the annotation line
  among plausible lines; CR18 does not claim otherwise.
- **Feature-span semantics:** generic geometric spacing only; no wall, opening,
  column, beam, pipe, duct or physical-instance identity.
- **Cross-page/cross-view feature correspondence:** withheld; no new
  correspondence or comparison.
- **Committed PDF text extraction:** some Icelandic glyphs lack a reliable
  `ToUnicode` mapping in PyMuPDF extraction; rendered PDFs were inspected and
  are visually correct. This is a known presentation/extraction limitation.
- **Native full-review path:** a fresh UI full review, finding review,
  stop/resume, source freshness and installed/frozen GUI are **NOT VERIFIED**.
- **Pre-existing documentation mojibake:** `ARCHITECTURE.md` (11 occurrences)
  and `TESTING.md` (165 occurrences) already contained mojibake sequences in the
  verified CR17 checkpoint. CR18 verified its own additions are UTF-8 without BOM
  or introduced mojibake; it did not rewrite the historical lines.

---

## 6. Decision

The bounded value-independence correction is implemented, regression-safe on the
known data and ready for adversarial review. The requested new Icelandic metric
multi-discipline evaluation and any cross-discipline claim remain **BLOCKED BY
SOURCE EVIDENCE**. No new engineering capability is reported.
