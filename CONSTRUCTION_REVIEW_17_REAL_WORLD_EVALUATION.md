# CONSTRUCTION REVIEW-17 — REAL-WORLD EVALUATION

Date: 2026-11-09
Evaluation is **non-blind**: the WCU and Icelandic sets are known development
data; no untouched professional holdout was available. No IFC-generated drawing
was used as professional evidence.

## 1. Imperial professional set — WCU Upper Campus Event Center (49 pages)

Fresh disposable re-index and detection of the preserved CR16 database with the
CR17 code (`--native-dimension-comparison` equivalent, `native_dimension_comparison_enabled = True`).

| Metric | CR16 | CR17 |
|---|---:|---:|
| Annotation rows | 1,073 | 1,073 |
| Supported | 244 | 244 |
| Closed-footprint associations | 39 | 39 |
| Feature-span candidates | 0 | **204** |
| Feature-span admitted | 0 | **132** |
| Feature-span withheld | 0 | 72 |
| Distinct admitted feature identities | 0 | **132** |
| Stage E subjects | 1 | **133** (132 feature + 1 printed mark) |
| Completed comparisons | 0 | **0** |
| Findings | 3 (R-D1, R-E1, R-E2) | **3 (unchanged)** |
| R-J1 completed chains | 0 (imperial rejected) | **8, all consistent exact** |
| R-J1 arithmetic disagreements | 0 | 0 |

Supported-row composition after CR17: 39 keep a closed-footprint subject, 132 gain
a feature-span subject, and 73 remain without a subject (72 withheld + 1 no
candidate). So **171 of 244 supported rows now carry a value-independent subject
(70.1 %)**, up from 39 (16.0 %). The gain is a subject gain, not a comparison gain.

R-J1 completed 8 real imperial chains on 4 applicable pages (19 segment readings),
all exact, e.g. `6' + 6' = 12'`, `6' + 6' + 6' = 18'`, `6' + 6' + 6' + 6' = 24'`,
`1' + 1' = 2'`, `6" + 3' = 3'-6"`, `3'-6" + 1' = 4'-6"`. These are real completed
engineering checks; they are equal, not discrepancies.

## 2. Metric regression set — `case-USK24030047`

Re-index with CR17 (2.41 s) and detection (0.13 s):

| Metric | CR16 | CR17 |
|---|---:|---:|
| Annotation rows | 252 | 252 |
| Supported | 43 | 43 |
| Ambiguous | 186 | 186 |
| Observed | 21 | 21 |
| Refused | 2 | 2 |
| Closed-footprint associations | 6 | 6 |
| Feature-span admitted | 0 | **11** |
| Feature-span withheld | 0 | 26 |
| Completed comparisons | 0 | 0 |
| Findings | 1 (R-D1) | 1 (R-D1) |
| R-J1 completed chains | 0 | **2, both consistent exact** |

The annotation status/association counts are **row-identical** to CR16: the
feature subject is additive only and did not change extraction, scale agreement or
footprint association.

## 3. False-positive / false-negative measures

- **False positives (wrong feature admitted):** 0 observed in the 12-crop visual
  audit and 0 detected by the programmatic audit of all 132 admitted rows
  (boundary offset ≤ 0.00017 pt, run length ≥ 20 pt, scale-consistent). This is
  not a proof of zero population-wide false positives; it is the measured result
  on the audited evidence.
- **False negatives (eligible measurement refused):** 72 feature candidates were
  withheld. 25 because both boundaries lacked a unique line, 22 because one
  boundary had no line, 20 because one boundary had competing lines, and 5 because
  stage D was not qualified. 17 of these are stage-C rows (span not established)
  and could not have been admitted by design.

## 4. Performance

- WCU full re-index (49 pages, forced re-extraction by the index-rule bump):
  **55.14 s**; detection **0.66 s**. Building the spatial index once per page
  instead of twice reduced the re-index from 62.47 s.
- The feature-subject reconstruction itself is O(primitives per page) with no
  all-pairs comparison. An isolated measurement that included DB reads and JSON
  decoding measured ~8.4 s over 48 pages; in the production path the geometry is
  already decoded and the index is shared.
- No unbounded page-wide pair comparison was added.

## 5. Synthetic sensitivity

`tests/test_construction_review_17_feature_span.py` proves, through the real
production path:

- a genuine feature span is admitted (`5'-5"`-style synthetic H and V cases);
- a competing collinear feature is refused, not resolved by proximity;
- a missing feature is withheld;
- a third distractor line does not move a binding (value never selects the
  feature);
- two scale-agreeing values on the same feature pair keep one identity;
- a closed footprint keeps its footprint subject;
- an imperial feature span is admitted with a normalised quantity;
- an imperial `1'-0" + 2'-0" = 3'-0"` chain completes consistently, and a
  `3'-0 1/2"` overall with the same drawn span produces exactly one advisory
  `dimension_chain_integrity` inquiry with `printed_value_used_for_chain_identity
  = false` and `geometry_established_independently_of_values = true`.

## 6. Real-versus-synthetic distinction

The synthetic discrepancy (12.7 mm imperial chain) proves sensitivity only. No
real arithmetic disagreement was found on WCU or the metric set; no real
construction defect was manufactured. The 132 feature subjects are geometric
evidence, not defects.
