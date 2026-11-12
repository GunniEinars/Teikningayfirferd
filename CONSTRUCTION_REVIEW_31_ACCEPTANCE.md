# CONSTRUCTION REVIEW-31 — Finding precision, R-J6 identity authority and real-world acceptance

**Date:** 2026-11-11
**State:** implemented in source, uncommitted, unreleased, not pushed and not
independently reviewed. No installer, release, tag, MAIN/PILOT/USB data,
provider, OCR model, schema or `INDEX_RULE_VERSION` change.
**Evidence JSON:** `snapshots/construction_review_31/real-world-acceptance.json`.
**Focused records:** `CONSTRUCTION_REVIEW_31_RJ6_AUTHORITY.md`,
`CONSTRUCTION_REVIEW_31_FINDING_PRECISION.md`,
`CONSTRUCTION_REVIEW_31_CROSS_DRAWING_AND_DATASETS.md`.

CR31 is a production-precision slice, not a new engineering subsystem. It makes
R-J6 honest about project and storey identity, reclassifies three misleading
finding families, and measures the real cross-drawing gap on the authorized
Verkís structural collection instead of guessing subjects.

## 1. Verified source and working tree

- Repository root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
  (`git rev-parse --show-toplevel`).
- HEAD at inspection: `dab60c9`, branch
  `review/stage3-source-freeze-2026-10-23`; 333 dirty/untracked entries were
  present before CR31 and were preserved. No reset, stash, stage, commit, push,
  tag, build or install was performed.
- CR12/CR17/CR19/CR25/CR30 source checkpoints were not modified. The accumulated
  working tree is the implementation under review. The CR30 final checkpoint
  `cr30-source-final-20261111T1315Z` was verified read-only against its own
  manifest: **2,867 files, 0 missing, 0 SHA-256 mismatch**.
- Only the authorized Verkís `Greiningartest` (SET-A) was read locally. No
  drawing content was transmitted, committed or embedded in evidence.

## 2. Production changes and reused components

| Area | Change | Reused component |
|---|---|---|
| R-J6 | `level_consistency.py` 1.1.0: native/single-project authority, rank-correlation provenance, bounded compatible-subgroup recovery | existing `titleblock_fields`, `drawing_identities`, `norm_identifier` |
| R-B1 | unknown marker kind is `insufficient_evidence`, not a finding | existing marker/reference graph |
| R-D1 | `missing` target is `document_completeness`; malformed/foreign stay `reference_quality` | existing unresolved-reference model |
| R-E1 | overlapping compiled submission is one `duplicate_submission_context` | existing `build_document_roles` |
| Issue grouping | new `document_completeness` class; document-context/submission grouping | existing `bulk_review` grouping |
| Cross-drawing | read-only gap breakdown on the existing V1 report | existing `related_page_pairs`, subject pairs, graph |
| Coverage/HTML/PDF/assistant | truthful rank/target wording | existing projections |

No second comparator, issue engine, evidence store, scheduler or pipeline was
created. `INDEX_RULE_VERSION` remains 2.9.19 and schema remains v18.

## 3. R-J6 authority and identity correction

The CR30 rule used the ascending rank of distinct printed `GK` values as
correspondence and recorded `printed_value_used_for_identity=false`. That became
misleading and allowed two projects that share a series number to meet. CR31:

1. Requires a defensible project identity. A page must carry a native printed
   `project_number` (plausible identifier: at least three characters and a digit),
   or inherit the **single** native project number present in the whole run. A
   run with two plausible project numbers cannot merge them. A 1:1 or ambiguous
   page is refused (`project_identity_unresolved` / `project_identity_mismatch`).
2. Records identity honesty: `independent_storey_identity=false`,
   `geometrically_identified_level=false`, `rank_correlated=true`,
   `corroborated_correspondence=true`, `correspondence_proven=false`,
   `identity_tier=numerically_rank_correlated_level`,
   `printed_value_order_used_for_rank=true`.
3. Replaces “same storey” wording with a rank-based coordination description in
   the rule, coverage limitation, Results and assistant.
4. Adds bounded compatible-subgroup recovery: two pages with mutually compatible
   level sets that neither matches the modal reference can still be compared
   once (signature-level, capped), including the CR30-R1 `13-05`/`13-10` case.
5. Keeps every difference advisory (`inquiry`, `CONF_STRONG`) and never claims
   which elevation is correct, a revision order or a physical instance.

### SET-C R-J6 result (real 75-page set)

- 8 pages with level sets; 4 completed checks; 3 consistent, 1 different.
- Preserved 20 mm inquiry: `13-09 GK +40,27` (40.270 m) vs
  `13-07 GK +40,25` (40.250 m) at rank 3/4.
- Recovered compatible subgroup: `13-05` vs `13-10`, identical 3-level set,
  consistent — the CR30-R1 missed pair.
- Project authority: `single_native_project_in_run` (23022); the 13-series
  architectural sheets do not print a project number, and no second plausible
  project number exists in the run.
- Identity tier is rank correlation; no independent storey identity is claimed.

Adversarial tests cover two projects with the same series and identical levels,
changed level order, missing project authority, duplicate levels, changed datum,
competing contexts and the compatible subgroup. No cross-project finding is
possible.

## 4. Finding precision

### R-B1 — detail/marker reuse

A printed number may legitimately repeat on different sheets, and an
unidentified marker (for example a grid bubble or an unlabelled number) has no
established marker system. For `marker_kind=unknown`, the rule now records
`insufficient_evidence` and emits **no finding**. A known section/detail/elevation/
view marker with the same label on two target sheets still produces the existing
advisory warning.

### R-D1 — absent target vs malformed reference

The unresolved-reference rule already distinguished `missing`, `malformed` and
`foreign_typo`; CR31 adds an explicit disposition:

- `missing` → `document_completeness`; the summary states that the target is not
  in the supplied collection, that this is not an engineering defect and that the
  supplied package may be a subset. It is not suppressed.
- `malformed` / `foreign_typo` → `reference_quality`, still visible and
  reviewable.

Coverage now reports `document_completeness_references`,
`reference_quality_questions` and the per-disposition counts. The four malformed
identifiers and the `31031` foreign-project typo on SET-A are preserved.

### R-E1 — overlapping submissions

A repeated identifier is a document/issue context only when the pages come from
distinct source hashes, their printed title/scale/revision context agrees (at
least one field present), and a compiled/repeated source document is involved.
Two independent single-sheet documents with one printed number remain a genuine
`identifier_conflict` warning. Overlapping submission findings become inquiry
severity and are grouped by the source-document set, not one warning per
identifier.

### SET-A before/after (same immutable 116 PDFs, native profile)

| Metric | Before | After |
|---|---:|---:|
| Raw R-B1 findings | 20 | 20 retained as **stale history**; **0 current** |
| Raw R-D1 findings | 18 | 18 current |
| — document completeness | 0 classified | **13** (2 issue groups) |
| — reference quality | 18 implicit | **5** (4 malformed + 1 foreign typo) |
| Current actionable engineering groups | — | **0** |
| Current issue groups overall | ~38 raw/group candidates | **7** |

The 20 R-B1 rows are not deleted: `last_seen_detection_id` keeps them as stale
history while accepted human reviews are preserved. Current Results/report
counts exclude them.

## 5. Cross-drawing subjects and completed checks

### SET-A V1 native comparison (real run)

- 304 related page pairs in the existing graph; 208 admitted
  `view_references_view` navigation edges.
- 4 type-level equal comparisons and 20 project-property equal comparisons
  (24 completed checks on the first pass; 0 inserted on repeat, 24
  deduplicated). 0 different, 0 findings.
- 301 related pairs without a subject: **284** have no qualified subject on
  either page; **17** have one page without a qualified subject; **0** have
  subjects on both pages with no shared value-independent identity.
- Conclusion: no additional same-subject cross-drawing comparison is admissible
  on this set without inventing a subject. The engine reports qualified
  navigation relationships and refuses the rest, exactly as required.

This is a measured coverage result, not an engineering-clean claim: the
structural sheets mostly lack a value-independent subject binding, and no real
different-value cross-drawing pair exists in the supplied subset.

### SET-B

The 44-sheet source is not present in this workspace. CR31 did not fabricate a
re-run. The preserved CR30/CR22 baseline is retained: 18 current comparisons,
10 distinct claims, the 80/140 mm measured-extent advisory, four project identity
warnings and the 44/44 identity baseline. SET-B remains protected by the
untouched comparison path and focused regression.

## 6. AEC-Bench bounded investigation

- Repository: `nomic-ai/aec-bench`; repository code is Apache-2.0.
- The benchmark publishes real AEC documents through
  `environment/manifest.jsonl`; the README does **not** state per-document reuse
  rights, so the PDF was downloaded only to a disposable non-Git directory for a
  read-only run and was not added to the repository or the commercial benchmark.
- Asset: Lear Theater bid set, 27 pages, SHA-256
  `9DB33614DF50290208C2E7E29EB5FCBB5166CB69CB65E834200DBCD201CB0600`.
- Result: 27/27 identities, 11 note references, 3 external `target_absent`
  references correctly classified as external/clean, no R-D1 false finding.
- The task’s planted `3 / L7-05` callout was **not extracted** by the native
  callout parser in this landscape bid-set layout, so the planted defect was not
  evaluated. This is a recorded **missed eligible reference**, not a pass and not
  a false positive. A speculative parser for arbitrary compact codes was not
  added.
- The task `gt.json` oracle stays outside the runtime evaluation inputs; a
  future evaluation must classify any planted conflict as benchmark-derived
  evidence, not as an original design defect.

## 7. Windows application, reports and assistant

Production engine changes were exercised through the Python contract/report
paths. The actual Tauri/WebView2 source app, native Save As, installed/frozen GUI,
a fresh folder-to-review UI run and a genuine upgrade were **not** re-exercised
for CR31. They remain **NOT VERIFIED** for this slice. No provider, cloud, OCR or
network activity was used.

What is verified at the engine/contract level:

- `review-contract` builds for SET-A and SET-C; current issue groups exclude the
  20 stale R-B1 rows and show 2 document-completeness groups on SET-A and 4
  duplicate-submission contexts on SET-C.
- R-J6 finding text and coverage wording state rank correlation, not “same
  storey”; the 20 mm inquiry is present.
- Both report labels accept the new `document_completeness` class; the PDF
  report version is 1.5.35; the assistant version is 1.3.18 with rank-based
  wording.

## 8. Regression and OCR stability

Focused regression after the final edits: **418 passed, 3 skipped** across rules,
detection, bulk/issue grouping, drawing-set review, CR7–CR12, CR17–CR20,
CR22/CR24/CR25, CR30/CR31, contracts, reporting/terminology/export honesty,
CR Reports-1, WP6/CR-AI-6 assistant and Phase 5H/5I artifacts (the first run had
four version-expectation failures; they and four cross-CORE version-expectation
files were updated to the new versions and all pass).

The full isolated suite and the real-OCR Stage 3/Verkís identity baselines were
**not** re-run in this session. The CR29/CR30 OCR containment tests were not
modified. The known historical OCR identity failures are not claimed repaired.
A BOM introduced by a PowerShell edit was detected by the import audit and
removed from the six engine files; no production behaviour changed.

## 9. Documentation reconciliation

Updated: `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`,
`CHANGELOG.md` and the CR31 records. Earlier CR evidence is preserved. Icelandic
UTF-8 text is used in production and documentation; no mojibake was introduced.

## 10. Remaining Engineering BETA blockers

1. **Subject binding remains the dominant coverage limit.** 301 of 304 related
   SET-A page pairs lack a qualified subject on at least one side. A real
   value-independent cross-drawing subject family (for example a uniquely
   localized section-callout component with an independently measured property)
   is required before substantive cross-drawing comparisons can grow.
2. **R-J6 is rank-correlated, not storey-identified.** It is now honest; it is
   still advisory and requires engineer confirmation.
3. **AEC-Bench planted reference not evaluated.** The native callout parser does
   not extract the compact `3 / L7-05` callout in that layout.
4. **SET-B and installed acceptance not re-run.** The 44-sheet source is absent;
   the installed/frozen application, native Save As, stop/resume, restart and a
   genuine upgrade were not exercised in CR31.
5. **No independently confirmed construction-design defect** was produced by
   CR31. Finding counts remain coordination/documentary evidence, not defect
   counts.

## 11. Highest-value next milestone

A single bounded **value-independent cross-drawing subject family** that requires
no guess: a printed section/detail callout whose pointer localizes exactly one
closed component in the source view, with a unique target view and one
independently measured property on each side. Only then should a cross-drawing
comparison be admitted. If no real collection supplies that evidence, the next
delivery milestone is the installed BETA acceptance and professional reviewer
pilot, not another speculative heuristic.

## Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
CR31 scope (R-J6 authority, finding precision and measured cross-drawing gap).

Installed/frozen GUI, native Save As, a genuine upgrade, a full real-OCR suite
and independent professional validation remain outside this verdict.
