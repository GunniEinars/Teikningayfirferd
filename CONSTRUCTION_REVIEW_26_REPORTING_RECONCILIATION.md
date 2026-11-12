# CONSTRUCTION REVIEW-26 — Comparison and Finding Count Reconciliation

Status: read-only database/contract evidence. No historical row was rewritten.

## Why the numbers differ

The reported counts come from different **stores, scopes and projections**:

| Store / projection | What it means |
|---|---|
| `visual_comparisons` | every durable comparison row ever inserted for the run (the ledger), including superseded passes |
| `comparisons.current_count` | rows not marked machine-stale under the current evidence generation |
| `comparisons.distinct_current_claims` | distinct value-specific engineering claims among current rows |
| `visual_findings` | visual/deterministic finding occurrences from the visual layer |
| `findings` | rule findings (R-D1…R-J4) |
| `counts.total` | `findings` + `visual_findings` occurrences |
| `counts.distinct_issue_groups` | deterministic issue groups over all current/historical findings |
| `counts.current` / `stale` | machine-current vs preserved historical findings |
| `review_status` | human review state, independent of machine currentness |

A difference between these projections is not evidence that a finding was lost.

## 44-sheet structural reference

### CR25 fresh measurement (authoritative for CR26)

From `snapshots/construction_review_25/real-regression.json`:

- current pass rows: **18** (13 type-level + 5 grid-system);
- equal 18, different 0, refused 0;
- distinct current claims: **10**;
- visual findings before/after: **4 / 4**, new findings **0**;
- no cross-drawing rows.

### Preserved CR23 database copy (older snapshot)

Queried read-only from `C:\Users\goe\AppData\Local\Temp\kilo\cr23_44copy\bim_review.sqlite3`:

- `visual_comparisons`: **31** ledger rows;
- `current_count`: **13**, `stale_count`: **18**;
- `distinct_current_claims`: **5**;
- `counts.total`: **7** (3 rule + 4 visual);
- `distinct_issue_groups`: **7**, occurrences **7**;
- `by_review_status`: accepted 2, unreviewed 5;
- `counts.current`: 3, `counts.stale`: 4;
- `current_by_review_status`: accepted 2, unreviewed 1.

The older copy predates the CR25 current pass and does not include the 5
first-pass grid rows, so it cannot be compared row-for-row with the CR25 fresh
measurement. The 7 issue groups and the 4 visual findings explain the historical
“seven findings” and “four findings” statements: they are different scopes over
the same run history.

### Conclusion

- **No lost finding is demonstrated.**
- The 44-sheet “seven current issue groups” = 7 distinct issue groups (3 rule +
  4 visual) in that historical snapshot.
- The CR25 “four findings” = the visual-finding slice of its limited regression
  context, not the whole rule set.
- The 18/10 current comparison figures come from the CR25 fresh pass; the
  31/13/5 ledger/current/claim figures come from the older CR23 copy.

## WCU 49-page imperial set

Preserved native run (`corpus/analysis/native`):

- `visual_findings`: **0**;
- rule `findings`: **3** (R-D1 `missing_or_unresolved_target`, R-E1 and R-E2
  `unexpected_duplicate_identifier`);
- `visual_comparisons`: **0**;
- dimension annotations: 288 in the older index (CR15/CR16 later measured 1,073
  annotations / 244 supported after the unified quantity model; the preserved
  run above predates that);
- coverage: engineering rules ran; the set has no value-independent shared
  subject.

CR25’s “0 findings” is the visual-finding projection. The earlier “3 documentary
inquiries” is the rule-finding projection. **No finding was lost.**

## Terminology

Results already uses `currentItems.length` for the comparison total and shows the
distinct-claim line when current items exist. The assistant receives current
comparisons and the stale count. The contract already exposes `count`,
`current_count`, `stale_count`, `distinct_current_claims` and
`distinct_issue_groups`. No terminology change was required for CR26 beyond the
new raster/OCR engineering limitation.

## No rewrite

No comparison, finding, review event or historical row was changed by this
reconciliation. The only production change in CR26 is the coverage-truth guard
described in `CONSTRUCTION_REVIEW_26_IMPLEMENTATION_AND_TESTING.md`.
