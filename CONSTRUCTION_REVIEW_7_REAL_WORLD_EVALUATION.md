# CONSTRUCTION REVIEW-7 — REAL-WORLD EVALUATION

**Date:** 2026-11-09
**Status:** Source implementation evaluated on authorized real drawings; unreleased; not independently reviewed.
**Evaluation type:** Non-blind. Both collections were already known to the project.

## 1. Collections

| Collection | Nature | Pages in this run | Identity | Notes |
|---|---|---|---|---|
| 116-sheet structural collection (`SLN21-Full-116`) | Known development data, native structural drawings | 116 | 116 `filename+titleblock` | One project/producer; structural sheets |
| 17184 steel/concrete archive folder | Known development data; 45 PDFs | 91 | 57 with a printed identifier | Different project; four scales; includes archive duplicates |

The 17184 folder is the full archive folder, not the curated 44-page run used by
earlier records. It contains 91 pages and many duplicate submissions; its
pre-existing R-H1 duplicate-identifier findings are not a CR7 result.

Both runs used a fresh isolated `%TEMP%` data root. No installed database,
MAIN/PILOT data, USB artifact or production review state was read for writing.

## 2. Fresh production-path results

### 2.1 116-sheet collection

| Metric | Result |
|---|---|
| Extraction | completed, 116 pages |
| Index | completed, 116 pages |
| Annotation rows | 3,279 |
| Supported / ambiguous / observed / refused / partial | 2,561 / 255 / 279 / 181 / 3 |
| Linear dimensions | 3,000 |
| Eligible native millimetre readings | 2,561 |
| Candidate chains examined | 185 |
| **Qualified chains** | **114** |
| **Distinct sheets** | **25** |
| **Distinct views** | **85** |
| **Segment counts** | **2, 3, 4, 5, 6** |
| **Scales** | **1:10, 1:20, 1:50** |
| Consistent exact | 113 |
| Consistent within rounding | 1 |
| Arithmetic disagreements | **0** |
| R-J1 findings | **0** |
| Refused: no parallel overall | 389 |
| Refused: competing chain partition | 31 |
| R-J1 direct evaluation time | 0.250 s |
| Full detection without R-J1 | 0.861 s |
| Full detection with all rules (incl. R-J1) | 1.307 s |
| Incremental full-detection overhead | **≈ 0.446 s** on 116 pages |
| Coverage projection | `completed`, 25 applicable pages |
| Contract | 1.45.0 with `dimension_chain_coverage` |
| Assistant overview | answered; named the chain check and counts |
| Management report | 5 pages, 131,434 bytes, 4.15 s |
| Detailed report | 97 pages, 2,506,839 bytes, 34.4 s |

All 114 chains were genuine same-page, same-view, same-orientation,
same-explicit-scale strings with a parallel overall dimension. No comparison
was created and no existing finding was altered by R-J1.

### 2.2 17184 archive folder

| Metric | Result |
|---|---|
| Extraction | 6.74 s, 91 pages |
| Index | 26.11 s, 91 pages |
| Annotation rows | 3,463 |
| Supported | 1,485 |
| **Qualified chains** | **20** |
| **Distinct sheets** | **6** |
| **Segment counts** | **2, 3, 5** |
| **Scales** | **1:5, 1:10, 1:20, 1:50** |
| Consistent exact | 20 |
| Arithmetic disagreements | **0** |
| R-J1 findings | **0** |
| Refused: no parallel overall | 196 |
| Refused: competing chain partition | 2 |
| R-J1 direct evaluation time | 0.127 s |
| Full detection | 1.33 s |
| Total stored findings | 1,034 (1,032 pre-existing duplicate-identifier, 1 drawing-set, 1 missing target) |

The 20 checks are independent of the 116-sheet project and cover an additional
scale (1:5). This is the cross-project breadth evidence for Gate F. It is still
two projects, not a cross-office or cross-discipline qualification.

## 3. Visual inspection of real chains

Five representative real chains were rendered with red boxes on the segment
texts and a blue box on the overall text, then visually inspected. The crops are
**not committed** (they contain client drawing content); the source PDFs were
read only.

Confirmed examples:

- a five-segment horizontal string summing exactly to its printed overall;
- a three-segment string `300 + 200 + 300 = 800` with a parallel printed `800`
  overall;
- two `1000` segments summing to a printed `2000` overall;
- two `1500` segments summing to a printed `3000` overall;
- a second five-segment string whose printed segments sum exactly to a separate
  overall dimension on a parallel line, while a nearby five-`1100` string was
  **not** selected because it had no matching overall (a correct refusal).

In every inspected positive case the chain was a real drafting dimension string
and the printed segment sum equaled the printed overall. No false positive was
observed. One crop was blank because the inspected chain sat over an unrelated
keyplan area; it is not counted as evidence.

## 4. Equal / different / refused behaviour

### Equal

- 113 exact equalities on the 116 collection.
- 20 exact equalities on the 17184 collection.
- One within-rounding difference on the 116 collection, correctly treated as a
  completed check and not a finding.

### Different

No real arithmetic disagreement was found in either collection. This is an
honest real-data result, not a claim that all real chains are correct.

Discrepancy sensitivity was proven at the production boundary with a real
synthetic PDF:

- three consecutive segments `300 + 200 + 300 = 800`;
- the overall dimension is drawn over exactly the same 800 mm union but printed
  `810` (a 1.25 % scale error, inside the engine's 2 % dimension admission);
- the chain is qualified from geometry first; the different value is **not**
  discarded;
- R-J1 produces one advisory inquiry with four evidence anchors (three segments
  + overall), sum 800, overall 810, difference −10 mm and a 2 mm allowance;
- the detailed report contains the full finding summary and title;
- the management report contains the chain coverage and the finding title
  (rendered across a line break);
- both reports state that the difference is not a confirmed defect;
- the assistant overview says one chain was checked, one carries an arithmetic
  difference, and it is an investigation item, not a confirmed defect.

Finding-level assistant context was not resolved in the synthetic fixture
because that fixture has no project identity; the project overview answer was
verified instead. This is a fixture limitation, not a production finding.

### Refused

- 31 competing-chain partitions and 389 no-overall candidates on the 116
  collection.
- 2 competing-chain partitions and 196 no-overall candidates on 17184.
- 0 same-extent conflicting-value refusals and 0 ambiguous-overall refusals in
  these runs; those gates are covered by synthetic negative controls.

The refusal rate is deliberate. A candidate without a single parallel overall,
or with a competing partition, is not qualified even if it looks plausible.

## 5. False-positive controls

The following were reproduced or tested:

1. **3 mm geometric gap.** An overall dimension extending 0.85 pt beyond the
   chain end at 1:10 was refused (`no_parallel_overall_dimension`), not reported
   as a 3 mm arithmetic difference.
2. **Competing partitions.** Two different subdivisions of the same 800 mm
   extent were refused (`competing_chain_candidates`).
3. **Same-extent conflicting values.** A duplicate printed value over one extent
   was refused.
4. **Equal values on unrelated extents.** Two identical 800 mm dimensions in
   different places produced no chain and no finding.
5. **Wrong view.** Moving the overall to another view removed the relationship.
6. **Non-mm unit.** A non-millimetre unit made the readings ineligible.
7. **Rotation.** A rotated page preserved a qualified chain using stored-frame
   boundaries.
8. **Repeat analysis.** A second detection refreshed the same finding and did
   not duplicate it.
9. **Rounding.** A 1 mm difference inside the integer-mm allowance produced no
   finding.
10. **No overall.** A contiguous run without a parallel overall produced no
    relationship.

## 6. Performance

R-J1 is a read-only pass over persisted annotations; it performs no PDF read,
no model call and no index write.

- 116 pages: 0.250 s direct; full detection 0.861 s without R-J1 and 1.307 s with
  all rules (≈ 0.446 s incremental for the complete detection pass).
- 91 pages: 0.127 s direct; full detection 1.33 s after extraction (6.74 s) and
  index (26.11 s).

The 116 extraction/index timings were not captured because the first summary
query failed after the run on a schema column name; the run itself completed and
the persisted evidence was used. No 200-sheet benchmark was attempted.

## 7. Results, PDFs and assistant

- `analysis_coverage.dimension_chain_coverage` is present in the contract at
  1.45.0 and reports 114 chains / 25 applicable pages on the 116 run.
- The management and detailed PDFs were built from the real 116 run and from the
  synthetic disagreement run.
- The deterministic Icelandic assistant answered from the contract and named the
  chain check, exact/rounding counts and the advisory authority.
- The native Tauri/WebView2 Results screen was **not** exercised in this slice;
  the desktop typecheck and layout contracts pass, but visual rendering of the
  new rows is NOT VERIFIED.

## 8. Limitations

- Non-blind evaluation on two known projects; no truly held-out family.
- No real arithmetic disagreement; the different-value path is synthetic.
- No cross-drawing, cross-view subject identity or physical-instance claim.
- OCR-origin dimensions are excluded; raster dimension-line geometry is not
  detected.
- The 116 collection is one producer/project. The 17184 folder is a second
  project but is an archive with duplicate submissions.
- 0.25 pt endpoint matching is conservative; some valid chain/overall pairs may
  be refused when a producer draws a genuinely different overall extent.
- A difference inside the rounding allowance is intentionally not reported.
- The native Results GUI, installed/frozen application, installer and release
  were not exercised.
