# CONSTRUCTION REVIEW-9 — Acceptance

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. This is the implementer's self-assessment, not independent
certification.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| **A — Correct grouping** | **PASS** | The real archive's 1,020 R-E2 rows are **11** verified `(identifier, exact target set)` groups; R-E1 is 12 groups/12 rows; total **25 distinct issues / 1,034 occurrences**. All 1,034 finding rows remain in the contract. |
| **B — No incorrect merging** | **PASS** | Different target sets, projects, revisions, categories and rules stay separate; mixed-project findings are singleton mixed-scope issues; message text is never an identity; the unrelated 116-sheet run is 30 groups/38 occurrences with no R-E2/R-E1. |
| **C — Source integrity** | **PASS** | 45 files accounted: 44 individual drawings, 1 compiled/repeated candidate, **0 excluded**. Role is inferred from page/identity overlap, never filename; the compiled file and all occurrences remain reviewable. |
| **D — Reviewer usability** | **PASS** | Native Results defaults to 25 issue cards, 0 eager member rows; opening a card renders 25 rows plus bounded “Sýna fleiri”; a member opens the existing Review detail; the flat 1,034-row list remains behind an explicit toggle. |
| **E — Professional consistency** | **PASS** | Results, management PDF, detailed PDF and assistant all state 25 issues / 1,034 occurrences; both PDFs contain the two-level count; the assistant answers 25/1.034. |
| **F — Review lifecycle preservation** | **PASS** | Accepting member #16 persisted `accepted`, revision 1, one review event; the group changed to `Blandað`; no group-level review action and no member rewrite. Existing review/evidence rows are untouched. |
| **G — Bulk performance** | **PASS (bounded)** | Grouping 0.085 s on 1,034 findings; contract 6.8 s; flat table 112 ms; management PDF 8.7 s/5 pages; detailed PDF 124 s/97 pages (down from 471 pages/286 s by keeping one narrative per issue plus a complete occurrence index). No 200/1,000-sheet benchmark beyond this archive is claimed. |
| **H — Engineering preservation** | **PASS** | No rule, comparator, OCR, grid, R-J1 or R-J2 algorithm changed; the 116-sheet run preserved 38 findings and its comparisons; CR1–CR8 focused regressions pass. |
| **I — Verification integrity** | **PASS (focused); full suite complete with classified failures** | CR9 11/11, CR8 19/19, focused 162/162 after the last edit; the known `run_liveness.py: socket` baseline is separately classified. The isolated full suite completed 268 files: 3,136 passed, 11 skipped and 6 failed before rerun. After rerunning the two version-stale files (73 passed), four classified failures remain: the known `run_liveness.py: socket` baseline, two known OCR title-block identity baselines, and one pre-existing Stage 4B2R coverage expectation. No unexecuted file is counted as passing. |
| **J — Native UI** | **PASS** | Actual source Tauri/WebView2 app on an isolated archive copy: grouped view, lazy expansion, member navigation, review persistence, mixed group state, flat toggle, assistant 25/1.034, no error overlay. |

**Overall engineering outcome: ACCEPTABLE for the bounded product-integrity and
presentation slice.** The full suite is complete with classified failures; one
pre-existing Stage 4B2R coverage expectation remains open outside the CR9
scope, and independent adversarial review is still required.

## Tests run

### CR9 production tests

`cd bim_review_engine; python -m pytest tests/test_construction_review_9_issue_grouping.py -q`

**11 passed** (40 s): real-archive counts (25/1,034; R-E2 11/1,020; R-E1
12/12); 291-occurrence C50.341 group with one subject drawing and compiled
context; source roles (44 individual + 1 compiled, 0 excluded); different target
set not merged; different project/scope not merged and mixed-scope singleton;
review/stale aggregation without rewriting; idempotent projection; 116-sheet
negative control; management PDF two-level counts; assistant 25/1.034; detailed
PDF retains the issue section and the occurrence.

### Focused regression

`python -m pytest tests/test_construction_review_9_issue_grouping.py tests/test_construction_review_8_foundation.py tests/test_construction_review_7_dimension_chain.py tests/test_phase5d_report.py tests/test_core_reports_1_consistency.py tests/test_wp6_review_assistant.py tests/test_core_ai_6_context_assistant.py tests/test_stage4b_p1_provenance.py tests/test_core_q7_comparison_relationship_truth.py -q`

**162 passed** after the last edit.

An earlier broader run (detection/rules/adaptive/phase5) passed **182** with only
the pre-existing `test_detection.py` `run_liveness.py: socket` audit baseline.
Phase 5H/5I integrity remains 4/4 after the recorded re-baseline.

### Desktop

- `npm run typecheck` — passed.
- `npm run test:layout` — **146/146**.
- `npm run test:analysis`, `test:analysis-copy`, `test:assistant-context` —
  passed.

### Isolated full suite

Started with
`python tools/run_suite_isolated.py --json ..\snapshots\construction_review_9\suite-isolated.json`.
The isolated suite completed 268 files with 3,136 passed, 11 skipped and 6 failed. Rerunning the two version-stale files on the final tree gives 73 passed; the remaining four failures are classified: one known `run_liveness.py: socket` baseline, two known OCR title-block identity baselines, and one pre-existing Stage 4B2R coverage expectation that CR9 does not touch. Six OCR/installer files collect no tests in this non-OCR environment. The CR8 full-suite gap is therefore resolved as a completed suite with classified failures, not inferred from its first files.

## Source checkpoint

A BOM-free CR9 checkpoint was created at
`C:\Users\goe\Build\_checkpoints\cr9-source-20261109` (`HEAD.txt`,
`status.txt`, `tracked.diff`, `untracked-sha256.txt`) and verified: **105
file hashes checked, 0 missing, 0 mismatched**, and no UTF-8 BOM in the manifest.

## Native GUI evidence

`snapshots/construction_review_9/native_results.json` records the observed
values. Key facts:

- grouped default: 25 cards, header `25 mál · 1.034 tilvik`;
- first R-E2 card: C50.341, 291 occurrences, 1 affected drawing, compiled-source
  note; 25 member rows on expansion and “Sýna fleiri (266)”;
- member #16 opened the existing Review detail with source/target and review
  controls;
- accepted save persisted in the isolated DB with one review event; group state
  became `Blandað`, header pending 1,033;
- flat toggle rendered 1,034 rows in 112 ms; no error overlay;
- assistant answered 25 distinct / 1,034 occurrences, local and offline.

No drawing content or screenshot was committed. No installed data was touched.

## Remaining limitations

1. The full suite completed with four classified failures; the pre-existing
   Stage 4B2R coverage expectation is not a CR9 regression but remains open and
   requires separate review.
2. The detailed PDF is still a long report (97 pages) because it retains every
   occurrence; it is not the primary interactive workflow.
3. The compiled-report role is a **candidate** based on page/identity overlap,
   not a proof that the file is a generated report.
4. No second real project with the same compiled+individual package structure
   was available; the 45-file archive is the real bulk case.
5. No new engineering discipline capability was added; architectural, MEP, fire
   and cross-discipline coverage remain unsupported as documented in the
   real-world evaluation.
6. The 116-sheet run is the negative control; it is not a full-suite substitute.

## Verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
distinct-issue and package-integrity slice, with the full-suite completion and
report-length limitations explicitly disclosed. This is not independent review,
not a release, and not evidence of broader engineering analysis.
