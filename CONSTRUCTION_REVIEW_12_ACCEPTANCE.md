# CONSTRUCTION REVIEW-12 — ACCEPTANCE

**Date:** 2026-11-09  
**Verdict:** **ACCEPTABLE for the source-integration scope** — all critical
recoverability, correctness, regression, native-application and
source-authority gates pass; the remaining limitations are disclosed. This is
**not** installed-release certification and not independent review.  
**Scope:** integrated source acceptance of the accumulated AE-2A and CR1–CR12
working tree. This is a self-assessment, not independent review and not a
release or installed-application certification.

---

## Gate results

| Gate | Verdict | Evidence |
|---|---|---|
| **A — Source recoverability** | **PASS** | Durable external pre-change checkpoint at `C:\Users\goe\Build\_archive\teikningayfirferd\cr12-source-checkpoint-20261109T1450Z` (2 306 files, 0 mismatches) and post-change checkpoint at `...\cr12-source-final-20261109T1659Z` (2 319 files, 0 mismatches); patches, full-ref bundle incl. dangling stash refs, metadata. |
| **B — Engineering correctness** | **PASS** | R-J3 real run 1 schedule / 11 types / 128 occurrences / 128 defined. R-J4 corrected to 2 completed checks / 2 distinct claims (2 consistent, 0 different), 12 collapsed duplicates, 8 raw basis pairs / 4 distinct claims; no +20 mm transformation. Native project origin required; missing source hash fails closed. |
| **C — Integrated regression** | **PASS (bounded)** | Final isolated per-file suite: **272 files, 3 200 passed, 13 skipped, 4 failed, 0 errors, 0 crashes, 0 timeouts**. All 4 failures are the known historical baselines (socket audit, two OCR title-block identities, Stage 4B2R coverage expectation); no previously unseen failure. Six OCR/installer files collected no tests in the non-OCR environment and are not counted as passes. The historical single-process access violation is not fixed. |
| **D — Native application** | **PASS** | Actual Tauri/WebView2 source app on isolated roots: four projects, Results coverage, R-J3/R-J4 review accept/save, restart persistence, offline assistant, management 5-page and detailed 9-page Save As, cancel, 0 console/page/request errors. |
| **E — Bulk multi-collection** | **PASS (bounded)** | 75-page architectural, 116-sheet structural, 39-page plumbing/electrical, 20-page mixed, 91-page/45-file archive. Engineering checks selected only where evidence exists; no discipline cross-contamination; grouped issues preserved. Evaluation is non-blind. |
| **F — Evidence preservation** | **PASS (bounded)** | No finding/comparison/review deleted; re-detection appends and marks stale. Accepted R-J3/R-J4 reviews survive restart. The archive's 1 034 occurrences remain complete while projecting 25 issues. The preserved 13 historical V1 comparison rows are not re-verified as current. |
| **G — Source-PDF fallback authority** | **PASS (bounded)** | Registered SHA-256 before `fitz.open`; missing hash now refuses; page index, rotation, declared scale and bounded schedule/`GATMÁL` pages verified; read-only; no second comparator/evidence store; no A–G bypass. |
| **H — Reviewer usability** | **PASS** | Grouped issues vs raw occurrences, two-sided finding evidence, review decisions and history, deterministic assistant, both report kinds, native Save As and cancel are navigable in the actual app. |
| **I — Performance** | **PASS (bounded)** | R-J4 source reread 1.36 s (≈1.07 s over R-J3) on 75 pages; full detection 1.23 s; contract/grouping 0.31 s; architectural detailed report 1.38 s; 116-sheet detailed report 32.96 s/167 pages. Native Results 3.69 s (75 pages) and 5.30 s (116 pages); assistant 2.97 s; finding detail 81 ms. No unbounded all-pairs regression; 200-sheet and cold-OCR costs are not extrapolated. |
| **J — Documentation synchronization** | **PASS** | CR12 records created; AGENTS/ARCHITECTURE/README/TESTING/CHANGELOG updated; CR11's historical 10/16 raw-pair claim is preserved and explicitly superseded by the 2/2 distinct-claim result. UTF-8/BOM scan of changed lines clean (pre-existing historical mojibake untouched). |
| **K — Release protection** | **PASS** | MAIN 0.9.5 and PILOT 0.5.3 were not installed over, modified or uninstalled; USB, installed user data and client drawings untouched; no commit, push, tag, installer or release. |

---

## What CR12 changed

Production changes are limited to demonstrated correctness/authority defects:

1. `opening_property_consistency.py` — R-J4 same-page independence, distinct
   claim accounting, native project origin, missing-hash fail-closed
   (`OPENING_PROPERTY_VERSION` 1.0.1).
2. `opening_schedule.py` — native project origin for R-J3 scope.
3. `analysis_coverage.py`, `report_pdf.py`, `review_assistant.py`,
   `review_contract.py`, `constants.py` — truthful distinct-claim projection and
   current versions.
4. Regression tests `tests/test_construction_review_12_opening_independence.py`
   (4) and fixture; pinned version expectations updated.
5. Phase 5H/5I artifacts re-baselined through the logged generators.

No new engineering rule, comparator, evidence store, scheduler, provider, OCR
model, schema or installer policy was added.

---

## Remaining limitations

- CR12 is not an independent adversarial review or a human/organizational
  certification.
- The historical long-lived single-process access violation is not fixed; the
  final suite uses the isolated per-file runner.
- Cold local-OCR performance remains the known CR6 limitation.
- The multi-collection evaluation is non-blind and reuses existing indexes for
  the 116-sheet and archive collections; it is not a fresh extract/index of every
  corpus.
- Persisted V1 grid/project-property comparisons were not re-run in CR12; the 13
  historical comparison rows in the G4G reference DB are preserved history, not
  current evidence.
- Installed/frozen 0.9.5, a packaged installer, a 200-sheet workload and native
  Save As from an installed build were not exercised.
- The native Save As harness is sensitive to an existing target file/overwrite
  prompt; the authoritative run used fresh disposable names and a clean app.

---

## Release position

**Not release certified.** CR12 establishes a trustworthy source baseline for
continued development. Installed-app qualification, signing, distribution and
any release remain separate approval decisions. Do not install over MAIN, push,
tag, distribute or begin a later CORE/CR slice automatically.
