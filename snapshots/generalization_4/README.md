# GENERALIZATION-4 evidence index

Read-only evidence for `GENERALIZATION_4_ENGINEERING_ACCEPTANCE.md`. No
production source, database or installed data changed.

| File | Contents |
|---|---|
| `measurements.json` | Per-supported-annotation binding stage; 11 same-value cross-page candidate pairs |
| `candidate_refusals.json` | Reproduced refusal reasons: merged view, section-cluster Jaccard, opaque Identity-H labels |
| `duplicate_layout_proof.json` | The one real equality proven at the unchanged comparator level |
| `duplicate_layout_scan.json` | All-set duplicate-submission scan (1 equal, 0 different) |
| `tools/measure_subject_gap.py` | Builds `measurements.json` |
| `tools/verify_candidate_refusals.py` | Builds `candidate_refusals.json` |
| `tools/admit_duplicate_layout_comparison.py` | Calls the unchanged comparator for the proven pair |
| `tools/scan_duplicate_layouts.py` | Scans all sets for duplicate-submission layout identity |
| `tools/build_comparison_evidence.py` | Merges the audits into the root comparison evidence |
| `tools/build_ground_truth.py` | Assembles the bounded ground-truth sample |

## Boundaries

- Originals stay under
  `C:\Users\goe\Build\drawing-corpus\generalization-1\originals` and are not
  committed.
- Raw printed project metadata (project number, drawing title, address, dates) is
  withheld from the committed JSON and replaced by SHA-256 hashes/booleans. The
  source PDF SHA-256, page UID/index, annotation key, printed dimension value and
  stored-frame coordinates are retained for traceability.
- The proven comparison is an equality between duplicate archive submissions, not
  a defect finding. It is **not integrated into the running application**.
- No precision/recall is claimed; the sample is bounded and the negative labels
  are author judgements.
