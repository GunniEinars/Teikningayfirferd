# CONSTRUCTION REVIEW-31 — Cross-drawing subjects and external datasets

**State:** implemented/verified read-only evidence; uncommitted, unreleased, not
independently reviewed.

## The measured gap (SET-A, real Verkís structural set)

The authorized `Greiningartest` collection (116 PDFs, project 21031) was indexed
and compared locally. No drawing content was transmitted or committed.

| Metric | Value |
|---|---:|
| Related page pairs in the existing graph | 304 |
| Admitted `view_references_view` navigation edges | 208 |
| Type-level equal comparisons | 4 |
| Project-property equal comparisons | 20 |
| Completed checks, first pass | 24 |
| Repeated pass inserted / deduplicated | 0 / 24 |
| Different comparisons / findings | 0 / 0 |
| Related pairs without a qualified subject | 301 |
| — both pages without a qualified subject | 284 |
| — one page without a qualified subject | 17 |
| — both pages have subjects but no shared identity | 0 |

The 4 type-level and 20 project-property checks are the existing V1 production
path (the same path CR2/CR3 built). They are equal, so no finding is created.
The 301-pair gap is a **source-evidence** limitation, not a passing engineering
result: the structural sheets mostly carry no value-independent subject binding.
No subject was invented from equal values or nearby geometry.

The engine now reports the gap by reason (`native_dimension_comparison` →
`related_page_pairs_without_subject_by_reason`) and keeps navigation evidence
separate from engineering correspondence.

## Why no new cross-drawing comparison was admitted

The bounded candidates were inspected and refused:

- The 14 `type_level_local_detail` subjects are all on one detail sheet
  (`d921…`), local to that sheet; no related page has a matching
  value-independent subject.
- The 4 leader-bound component designations are on three pages; their property is
  an extent along the annotation axis, which can legitimately differ per member.
  Comparing two instances would be a value-derived guess, not type identity.
- The 954 `feature_to_feature_spacing` subjects are generic geometric spacings;
  equal geometry is explicitly **not** sufficient for cross-drawing
  correspondence.
- The three callouts into `d921 S4` are correctly refused: the source view is a
  plan/region with no independently identified engineering subject at the
  pointer, so the target detail cannot be matched. The existing CORE-Q5/CR25
  subject-local gate was not weakened.

Therefore CR31 adds no same-subject cross-drawing comparison on SET-A and says so.
A qualified navigation/relationship result is reported instead.

## SET-C cross-drawing/level result

`case-USK23070155` (25 PDFs / 75 pages; 40 native, 35 alternative) was re-run:

- R-J3 opening schedule: 128/128 definitions preserved.
- R-J4 same-basis opening properties: 2/2 checks preserved.
- R-J6: 4 completed checks; 3 consistent; the real 20 mm difference
  (`13-09` vs `13-07`) is preserved as an advisory rank-correlated inquiry.
- The CR30-R1 missed subgroup `13-05` vs `13-10` is recovered (consistent).
- R-E1: 8 duplicate-identifier rows reclassified as 4 document-context groups.

## AEC-Bench bounded evaluation

- `nomic-ai/aec-bench` code is Apache-2.0. Documents are hosted at
  `nomic-public-data.com`; the README does not state per-document reuse rights.
- The Lear Theater bid set was downloaded to a disposable non-Git directory only
  (27 pages, 30,152,365 bytes, SHA-256
  `9DB33614DF50290208C2E7E29EB5FCBB5166CB69CB65E834200DBCD201CB0600`) and
  evaluated read-only.
- Result: 27/27 identities, 11 note references, 3 external `target_absent`
  references correctly classified external/clean, no R-D1 false finding.
- The task's planted `3 / L7-05` callout was not extracted by the native callout
  parser in this landscape layout. The planted defect was therefore **not
  evaluated**; this is a recorded missed eligible reference, not a pass.
- No Harbor, Docker, agent framework or third-party service was installed. The
  task oracle (`gt.json`) was not fed into the runtime.
- Any future AEC-Bench conflict must be classified as benchmark-derived
  discrepancy evidence, not an independently observed original design defect.

## Provenance and repository safety

- SET-A (`Greiningartest`) is authorized for local read-only analysis only.
- SET-B (44-sheet) is not present in this workspace; its preserved baseline is
  cited, not re-run.
- The AEC-Bench PDF is **not** committed, redistributed or used as commercial
  benchmark data. It remains under the disposable temp directory.
- No secrets, project metadata, review ledgers or installed databases were
  committed.
