# CONSTRUCTION REVIEW-23 — real drawing regression

Date: 2026-11-10.
Method: production bridge pipeline `scan → extract → index → reconcile →
detect --native-dimension-comparison` against disposable data roots. No
provider, no cloud, no modification of the source folder or installed data.

## Summary

| Source | Grounding | Pages | Views | Annotations | Supported | Comparisons | Findings | Result |
|---|---|---:|---:|---:|---:|---:|---:|---|
| WCU Upper Campus (imperial, real professional bid set) | real, externally acquired, non-blind | 49 | 138 | 1,073 | 244 | 0 | 3 | matches the preserved CR16/CR17/CR19 baseline |
| `case-USK24030047` (Icelandic structural/plumbing, mixed native/raster) | real authorized corpus | 20 | 36 | 252 | 43 | 0 | 1 | matches the preserved CR18/CR19 native-only baseline |
| 44-sheet structural reference | preserved run, source PDFs no longer present | 44 | — | 3,040 (preserved) | 1,602 (preserved) | **18 current / 10 distinct claims** | 1 stored R-H1 + 4 project-identity inquiries | preserved claim set unchanged; V2 re-run inserts 0, deduplicates 13 |

The source PDFs are **not** committed. Only aggregate, sanitized results are
recorded under `snapshots/construction_review_23/`.

## WCU imperial architectural/engineering set

- 49 pages, all 49 extracted.
- 138 views; 1,073 dimension annotations: 244 supported, 331 ambiguous,
  346 observed, 151 refused.
- 140 references, 1 marker.
- 3 documentary findings (R-D1 inquiry, R-E1/R-E2 identifier warnings); 0 visual comparisons;
  0 provider responses.
- Runtime: extract 62.6 s, index 110.1 s, reconcile 2.2 s, detect 2.5 s
  (181.7 s total).
- This reproduces the established imperial funnel (CR16/17/19) exactly. The
  imperial scale/quantity parser does not turn a value into a comparison without
  a value-independent shared subject, so 0 comparisons is the expected truthful
  result, not a regression.

## Icelandic metric set (`case-USK24030047`)

- 20 pages, 10 native-extracted and 10 alternative-required.
- 36 views; 252 annotations: 43 supported, 186 ambiguous, 21 observed,
  2 refused.
- 15 references, 5 markers.
- 1 advisory R-D1 finding; 0 comparisons; 0 provider responses.
- Runtime: extract 21.6 s, index 5.9 s, reconcile 1.5 s, detect 1.9 s
  (34.5 s total).
- This reproduces the preserved native-only baseline. It confirms that the
  missing engineering value on this mixed set is subject/correspondence
  evidence, not a parser or identity regression.

## 44-sheet structural reference

The preserved database was copied to a disposable directory (the original was
not touched). The source PDFs are no longer available at the historical temp
path, so this is a read-only contract/V2 regression, not a fresh extraction.

- Review contract: `CONTRACT_VERSION 1.54.1`; 18 current comparisons,
  10 distinct current claims, 0 stale.
- V2 local re-run: execution `completed`, 4 relationship pairs, 13 records,
  all `equal_comparable`; **inserted 0, deduplicated 13**, 92 durable results
  reused; 89 mandatory questions remain open; provider requests 0.
- External-uncertain accounting is 0 (the CR23 correction also holds for this
  run).
- The 13 V2 records remain duplicate provenance for the 13 V1 type-level
  claims; they are **not** 13 independent discoveries.

## Synthetic and model-derived controls

- The full isolated Python suite (final state) includes production-path synthetic
  controls for changed values, different marks, equal-but-unrelated values,
  ambiguous/refused pairs, OCR/fusion, revision identity, openings, foundation
  pads, dimension chains, grid correspondence, view references and PDF truth.
- The CR20 model-derived BIM4LCA ARCH/STRUCT pair remains preserved evidence
  (verified 48/48 column centres; one equal `TYPELEVEL:K1` comparison at 495 =
  495; controlled mutations produce the expected inquiry/no-comparison
  behaviour). It was **not re-executed in CR23** and is not presented as a new
  CR23 result.
- Synthetic equality/discrepancy controls prove the comparator can detect a
  controlled difference; they are not evidence of real-project defect detection.

## What did not regress

- Metric and imperial parsing: WCU and Icelandic counts unchanged.
- Drawing identity: fresh run resolves 15/16 required pages (8 native,
  7 OCR-supported, 1 unresolved); Icelandic baseline unchanged.
- View/scale interpretation: WCU 138 views; Icelandic 36 views.
- Dimension geometry and subject authority: WCU 244 supported; Icelandic
  43 supported; preserved 44-sheet subject counts unchanged.
- R-J1–R-J4: suite passes; WCU/Icelandic applicable checks produce no fabricated
  findings.
- V1/V2 comparisons: preserved 44-sheet claim set unchanged; fresh run truthfully
  0.
- CR9 issue grouping: suite passes; fresh run reports 6 findings / 6 groups.
- Current/stale freshness: 44-sheet contract 18 current / 0 stale.
- Review history: fresh run accepted decision persisted across restart.
- Report/assistant accuracy: both reports built; assistant answered 0
  comparisons with the zero-not-clean statement.

## Release meaning

The regression evidence supports **no parsing, identity, comparison-freshness,
review-history or report regression** in the tested sources. It does **not**
demonstrate substantive real-project engineering value: the real sets still
produce primarily documentary inquiries and equal/type-level claims, with zero
different-value comparisons. That is an Engineering BETA gap, not a CR23
technical regression.

