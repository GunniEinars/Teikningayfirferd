# CONSTRUCTION REVIEW-9 — Scope decision

**Date:** 2026-11-09
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `review/stage3-source-freeze-2026-10-23`
**HEAD:** `dab60c9b1ebc567211cd8ab9ce9a6f1ded16fc4b`
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No reset, stash, discard, commit, push, tag, installer or release was
made.

## 1. Pre-flight and CR8 closure

The canonical repository and full working tree were inspected. The accumulated
AE-2A and CR1–CR8 work remains present.

**Checkpoint integrity.** The CR7 and CR8 checkpoints were re-verified with a
BOM-aware manifest reader. The apparent CR7 mismatch was a **manifest-encoding
artifact**: PowerShell `Set-Content -Encoding UTF8` wrote a UTF-8 BOM into the
first hash line, so a naive comparison read the BOM as part of the hash. The file
`ADAPTIVE_ENGINE_2A_ACCEPTANCE.md` itself matches its recorded hash exactly. Both
manifests verify completely when the BOM is stripped:

- CR7: 44 file hashes, 0 missing, 0 mismatched, 5 directory entries.
- CR8: all file hashes verified, 0 mismatched.

Neither manifest was rewritten merely to make a check pass. The observation is
recorded as an encoding defect in the checkpoint tooling, not source corruption.

**CR8 full-suite closure.** The CR8 report was written while the isolated full
suite was still running. It was not complete at that time, so it was not claimed
as a pass. In CR9 a fresh isolated suite was started on the current final source
and its per-file result is authoritative in
`snapshots/construction_review_9/suite-isolated.json`. It completed **268
files: 3,136 passed, 11 skipped and 6 failed before rerun**. Rerunning the two
version-stale files on the final tree gives 73 passed; the remaining four
classified failures are the known `test_detection.py`
`run_liveness.py: socket` baseline, two known OCR title-block identity
baselines, and one pre-existing Stage 4B2R coverage expectation that CR9 does
not touch. Six OCR/installer files collect no tests in this non-OCR environment.
The focused CR8 suite re-ran at **19/19 passed** on the final tree. No
unexecuted file is counted as passing.

Versions at the CR9 baseline:

| Version | Value |
|---|---|
| `SCHEMA_VERSION` | 18 |
| `INDEX_RULE_VERSION` | 2.9.12 |
| `RULE_SET_VERSION` | 3.7.0 |
| `CONTRACT_VERSION` | 1.46.0 → **1.47.0** |
| `COVERAGE_VERSION` | 1.15.0 (unchanged) |
| `REPORT_VERSION` | 1.5.20 → **1.5.21** |
| `ASSISTANT_VERSION` | 1.3.8 → **1.3.9** |
| `FINDING_ISSUE_GROUPING_VERSION` | — → **1.0.0** |
| `SOURCE_DOCUMENT_ROLE_VERSION` | — → **1.0.0** |

## 2. Phase A — existing finding identity and grouping

The engine already persists:

- `findings` (one row per deterministic or visual finding);
- `finding_groups` (`group_key`, member count) written by the findings store;
- `finding_drawings` (source/target drawing identity per finding);
- `finding_evidence` (source-coordinate evidence anchors);
- `review_events` (append-only human decisions).

The `findings_store.list_groups()` API exists but was **not consumed** by the
review contract, Results, PDFs or assistant. The existing `group_key` is the
rule's coarse grouping key. For R-E2 it is
`stable_hash("group", rule_id, normalized_identifier)` — it does not include the
exact target set or project scope, so it is too coarse to be the presentation
identity by itself.

### The reproduced archive case

The preserved 17184 archive run (`run-20261109-082214-e624dc32`) contains:

- 12 R-E1 findings (duplicate printed identifier) across 12 identifiers;
- **1,020 R-E2 findings** (one reference resolves to several exact target pages);
- 1 R-D1 inquiry and 1 R-H1 drawing-set inquiry;
- 45 source files: 44 individual drawing PDFs and one 47-page compiled report.

The 1,020 R-E2 rows collapse to **11 distinct `(identifier, exact target set)`
groups**. The largest group is C50.341 with 291 occurrences because the identifier
appears in the 47-page report twice plus its individual sheet, and references to
it occur in many source pages.

The 12 R-E1 rows remain 12 distinct issues. R-E1 and R-E2 are related by
identifier but are **different rule families and issue types**; they are linked
informationally, never merged.

## 3. Definition of a distinct issue and an occurrence

**Distinct issue.** A deterministic key over:

1. the rule id;
2. the finding category;
3. the project or source scope (native printed project number where available);
4. the rule's **structured subject**:
   - R-E2: identifier + sorted exact target page set;
   - R-E1: identifier + sorted page set;
   - R-J2: project number + foundation type mark;
   - other rules: the stored deterministic `group_key` + source/target
     identifiers, or a singleton when no structured subject exists.

Message text is **never** an identity. The schema version is part of the key.

**Evidence occurrence.** One finding row with its own finding id, source/target
drawings, evidence anchors, review state and staleness. Occurrences are never
deleted, merged into or rewritten by the grouping projection.

**Mixed-project finding.** A single finding whose own linked pages carry more
than one native project number is a genuine cross-project observation. It is
presented as its own mixed-scope issue and is never merged with a pure-project
group or another finding.

## 4. Phase C — source document role

The role is inferred from persisted page and identity evidence, never from a
filename:

- `individual_drawing`: one page, one printed drawing identity;
- `compiled_or_repeated_candidate`: more than one page, at least two distinct
  printed drawing identities, and at least one identity also present in another
  source file;
- `multi_page_document`: more than one page, at most one identity;
- `unidentified_document`: no admitted identity;
- `uncertain`: insufficient evidence.

For the 17184 archive: the 47-page report has 12 distinct identities and **all 12
also occur in individual PDFs**, so it is a strong
`compiled_or_repeated_candidate`. The 44 individual PDFs are
`individual_drawing`. **No file is excluded**: the role is presentation context
and a limitation, not an automatic filter. `excluded_files = 0`.

## 5. Phase D–E — reviewer experience and reporting

Results, management PDF, detailed PDF and the assistant now expose both:

- **distinct issue groups** (25 in the archive case);
- **finding occurrences** (1,034) and affected drawings/documents.

The detailed report shows the full narrative once per distinct issue and a
compact, complete occurrence index (finding id, source, target, review state,
staleness). It no longer renders 1,020 near-identical full blocks. Every
occurrence remains in the index and the review workspace retains all evidence.

## 6. Rejection boundaries

The projection refuses to merge:

- different rules or categories;
- different project scopes (and isolates mixed-scope findings);
- different exact target sets or page sets;
- different revisions when they change the structured subject;
- findings with no structured subject (they remain singletons);
- findings whose only similarity is message text, severity or title.

It never changes a finding's review state, never closes a finding, and never
creates a group-level review action. Opening a group or a member does not mark
any other member reviewed.

## 7. Product boundary

This is a **product-integrity and usability slice**. It adds no architectural,
plumbing, electrical, fire, grid, OCR-reference or dimension rule. Cleaner
Results do not mean broader engineering analysis. The next engineering feature
must be driven by real architectural/MEP plans, sections and details from a
coherent project; see `CONSTRUCTION_REVIEW_9_REAL_WORLD_EVALUATION.md` §9.
