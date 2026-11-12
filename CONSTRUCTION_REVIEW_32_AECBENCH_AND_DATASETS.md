# CONSTRUCTION REVIEW-32 — AEC-Bench validation and dataset provenance

**State:** read-only investigation; no production parser change.

## Asset and legal boundary

- Public AEC-Bench Lear Theater bid set, 27 pages, SHA-256
  `9DB33614DF50290208C2E7E29EB5FCBB5166CB69CB65E834200DBCD201CB0600`.
- Kept in a disposable non-Git temporary directory; not committed, not
  redistributed, not used as commercial benchmark data.
- Repository code is Apache-2.0; the README does not state per-document reuse
  rights. The asset is treated as public evaluation material only.

## Engine baseline

27/27 identities, 11 note references, 3 external `target_absent` references
correctly classified, no false R-D1 finding. The run extracted **0**
`callout_target` references and 0 markers.

## The `3 / L7-05` claim — correction

The extractable native text contains `L7-05` only in:

- the drawing index on page 1;
- the detail-schedule rows `1/L7-05` and `2/L7-05` on pages 2–12;
- the title block of page 13 (the sheet that *is* L7-05).

There is no printed `3 / L7-05` group anywhere in the extractable text. The
drawn US-style callouts that do exist are on page 5 (`3/L7-01`, `2/L7-03`,
`3/L7-03`), page 7 (`3/L7-03`, `2/L7-03`) and page 10 (`1/L7-02`, `2/L7-02`).

**CR31's statement that the native parser missed the planted `3 / L7-05` callout
is therefore not reproducible as a text callout in this asset.** This record
preserves the correction rather than repeating the earlier claim.

## The real format gap

The US convention is a bare detail number plus a sheet code, on one line or
stacked, with the target detail on another sheet. The current printed-callout
detector accepts only a dotted/hyphenated label such as `F.3` and requires a
same-page target view heading. Supporting the US convention would need:

- a native balloon/leader, not just a table row;
- a unique detail number;
- a target sheet resolvable to a supplied drawing identity;
- a target detail heading on that sheet;
- explicit refusal when any of these is ambiguous.

No speculative parser was shipped. The available asset does not contain the
claimed callout, and no independent second US-format set with genuinely drawn
balloons is available; overfitting the planted benchmark is prohibited.

## Recommended next evidence

Obtain at least two independent US-format drawing sets with genuinely drawn
detail balloons (not only a schedule) and a legal local-evaluation basis, then
implement and regression-test the detector against independent positives and
adversarial negatives. Do not report a planted discrepancy as an original
professional design defect.

Evidence: `snapshots/construction_review_32/aecbench-diagnosis.json`.
