# CONSTRUCTION REVIEW-13 — ACCEPTANCE

**Date:** 2026-11-09
**Status:** implementer's self-assessment. It is **not** independent adversarial
review, human certification, release acceptance or authorization to distribute,
install, push, tag or alter MAIN/PILOT/USB.

---

## 1. Gate results

| Gate | Verdict | Basis |
|---|---|---|
| **A — Source integrity** | **PASS** | CR12 final checkpoint present (2,319 manifest entries); final tree has 2,312 files byte-identical, 0 missing, 0 mismatched and 7 intentionally changed (3 code/test + 4 canonical docs); no reset/stash/commit/push |
| **B — Full execution truth** | **PASS** | Source trace from frontend/Rust/bridge/config/detection through the comparison and rule passes; per-capability plan selection vs actual outcome table |
| **C — Comparison-path correctness** | **PASS** | Zero-current result explained as a detect-only/flag-off workflow artifact; a real first-pass grid under-count was reproduced, root-caused and corrected; first pass now 18 comparisons / 10 claims |
| **D — Historical/current separation** | **PASS** | Checks, comparison rows, distinct claims, equality/difference, raw findings and issue groups are reported separately; historical 9-row and 330-row databases are not presented as current CR13 results |
| **E — Multi-discipline readiness** | **PASS** | Real collections inspected; disciplines, representation and relationship limits recorded honestly |
| **F — Cross-discipline engineering** | **BLOCKED BY SOURCE EVIDENCE** | No coherent native architectural + structural (+ MEP) project with a value-independent shared subject/property and independent correspondence; no rule invented |
| **G — Correctness** | **PASS (bounded)** | Value-independent subject/relationship; no all-pairs scan; refusal classes preserved; no false physical-instance claim; no manufactured finding |
| **H — Bulk reliability** | **PARTIAL** | Normal folder workflow is deterministic and isolated; 44-page comparison 4.45 s; no 200-sheet benchmark; native GUI not re-run |
| **I — Professional integration** | **PARTIAL** | Review contract, coverage, finding grouping and comparison counts verified at the production boundary; actual Tauri/WebView2 Results/PDF/assistant interactions were not re-exercised for CR13 |
| **J — Regression preservation** | **PASS (bounded)** | Focused comparison/grid/full-review/CORE 3A/3B/contract/report/CR4–CR12 suites pass; two documented historical baselines remain; no new failure |
| **K — Test verification** | **PASS (complete isolated suite)** | Focused runs all passed (counts per run, not summed); full isolated suite **272 files / 3,201 passed / 14 skipped / 4 failed / 0 errors / 0 crashes / 0 timeouts**, with all four failures the documented historical baselines and no new failure; Rust 177+3, typecheck and packaging contracts pass |
| **L — Documentation synchronization** | **PASS** | Five CR13 records added; `AGENTS.md`, `CHANGELOG.md`, `ARCHITECTURE.md` and `TESTING.md` updated for the execution-order correction and the evidence blocker; stale 18/10 counts were already correct |
| **M — Release protection** | **PASS** | No installer, installation, release, push, tag, MAIN/PILOT database, USB artifact or source-drawing change |

## 2. Separate acceptance verdicts

### 1. Execution-integrity acceptance

**ACCEPTABLE.**

- The normal full review enables and executes the native comparison pass.
- The CR12 zero-current-`visual_comparisons` result is explained by the
  analysis mode/flags used for re-detection, not by a product regression.
- A genuine first-pass execution-order defect was reproduced (0 grid instead of
  2 systems / 5 comparisons), root-caused and corrected.
- The first pass now produces 18 current comparisons / 10 distinct claims on the
  real 44-sheet reference; a repeat is idempotent and a pre-fix database is not
  duplicated.

### 2. Cross-discipline engineering acceptance

**BLOCKED BY SOURCE EVIDENCE.**

- The available real projects do not contain a coherent native
  architectural + structural (+ MEP) set with an explicit value-independent
  shared subject and compatible property.
- The only all-discipline historical set (`case-0-51`) is raster-only and has no
  native geometry/scale; raster line/termination authority is not established.
- No cross-discipline rule, correspondence or finding was invented.
- The exact next source package is stated in
  `CONSTRUCTION_REVIEW_13_CROSS_DISCIPLINE_READINESS.md` §4.

## 3. What is proven, implemented, verified and not verified

**PROVEN FROM SOURCE**

- Full-review flag propagation and the comparison executor gate.
- The pre-fix grid pass read only persisted comparison relationships.
- The post-fix first pass derives the same relationship from admitted annotation
  subjects and the reconciled graph.

**IMPLEMENTED**

- The bounded execution-order correction in `native_dimension_comparison.py` and
  `grid_subject_comparison.py`.
- Two regression tests (merge helper + real-DB first-pass case).

**VERIFIED AT RUNTIME**

- Fresh 44-sheet production-boundary run: 18 inserted (13 + 5), 2 systems,
  5 grid comparisons, contract 18 current / 10 claims / 0 stale.
- Repeat: 0 inserted, 18 deduplicated.
- Pre-fix counterfactual: 13 inserted, 0 grid, `not_applicable`.

**PARTIAL**

- Bulk performance and professional integration: contract-level verified;
  200-sheet and native GUI not re-run.

**NOT VERIFIED**

- Actual Tauri/WebView2 Results/PDF/assistant interaction for this exact slice.
- Installed/frozen GUI, native Save As, MAIN/PILOT, USB, release.
- The single-process full Python suite was not run (the known long-lived
  CPython access-violation risk is unchanged); the isolated per-file suite did
  complete.
- Independent adversarial review.

## 4. Documentation synchronization

### Inspected

`AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md`,
`BUILD.md`, `DEVELOPMENT.md`, `RELEASING.md`, `OPERATIONS.md`,
`FULL_INTEGRATION_RELEASE_ACCEPTANCE.md`, the CR1–CR12 acceptance/evaluation
records, and the CR13 evidence listed above.

### Updated

| File | Why |
|---|---|
| `AGENTS.md` | Adds the CR13 execution-integrity/order finding, the 18/10 result, the cross-discipline blocker and the "do not begin later slice" boundary for future agents |
| `CHANGELOG.md` | Records the correction, the zero-comparison explanation, the evidence blocker, the unchanged versions and the focused verification |
| `ARCHITECTURE.md` | Documents that the grid pass now receives the current invocation's bounded shared-section relationship instead of depending on persisted rows |
| `TESTING.md` | Adds the CR13 first-pass regression command and its expected pre-fix failure |
| Five `CONSTRUCTION_REVIEW_13_*.md` records | Establish the scope, execution trace, comparison-path evaluation, cross-discipline readiness, implementation/testing and acceptance |

`README.md` already stated the accepted 18 current comparisons / 10 claims; the
correction makes that true on the first pass, so its counts were not changed.

### Obsolete claims corrected

- The CR12 statement that the integrated runs had zero current comparisons is
  now explicitly explained as a detect-only/flag-off workflow result, not a
  regression.
- The implicit assumption that a first pass and a repeated comparison pass
  produce the same grid result is removed.

### Remaining documentation/test conflicts

1. The optional `BIM_CR2_REAL_DB` regression still asserts the pre-CR3
   `engineering_complete is True` and `findings count == 1` for a current
   44-sheet database. Its grid assertions pass; the two stale expectations are
   superseded by CR3/CR4 and are reported, not rewritten, in CR13.
2. The adaptive plan does not enumerate the grid capability as a `v1_*` check;
   the native comparison report is the authoritative execution record. This is
   a known observability limitation, not an execution failure.
3. Historical counts (9-row 0.8.3 database, 330-row 116-sheet V2 database,
   CR12 zero-count integrated runs) must not be read as current CR13 results.

### UTF-8 verification

All five CR13 records and the four edited canonical Markdown files decode as
UTF-8 without a BOM; the two edited engine modules and the edited test also
decode as UTF-8 without a BOM.

## 5. Preserved state

- MAIN 0.9.5, PILOT 0.5.3, the USB artifact, installed databases and source
  drawings were not modified.
- No commit, push, tag, release, install or package was produced.
- Historical comparison rows, findings and accepted human reviews were not
  rewritten.
