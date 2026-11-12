# CONSTRUCTION REVIEW-9 — Implementation

**Date:** 2026-11-09
**Module:** `bim_review_engine/bim_engine/bulk_review.py`
**Versions:** `FINDING_ISSUE_GROUPING_VERSION` 1.0.0,
`SOURCE_DOCUMENT_ROLE_VERSION` 1.0.0, `CONTRACT_VERSION` 1.47.0,
`REPORT_VERSION` 1.5.21, `ASSISTANT_VERSION` 1.3.9.
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. No schema migration, rule change, provider, OCR/VLM, scheduler or
installer change.

## 1. Read-only finding-issue projection

`bulk_review.build_issue_groups(db, run_id, findings, document_roles)`:

- reads the persisted `findings` rows, `finding_drawings`, native
  `titleblock_fields` project numbers and the source-document roles;
- computes one deterministic `issue_key` per distinct issue;
- adds `issue_key`, `issue_class` and `issue_subject` to each finding dict in the
  contract (additive display fields only);
- returns groups with member finding ids/keys, occurrence counts, affected
  drawings/documents, review-state counts, current/stale counts, package context
  and grouping method/version.

It performs no database writes and cannot change a finding, review event,
evidence row, comparison or source file.

### Issue identity

```
issue_key = stable_hash(
    "issue",
    FINDING_ISSUE_GROUPING_VERSION,
    rule_id,
    category,
    scope_key,
    subject_key,
)
```

Structured subjects:

| Rule | Subject key |
|---|---|
| R-E2 | normalized identifier + sorted exact target page set |
| R-E1 | normalized identifier + sorted page set |
| R-J2 | project number + foundation type mark |
| other | stored deterministic `group_key` + source identifier + sorted target identifiers |
| no structured subject | singleton (`kind:finding_id`) |

`scope_key` is the native printed project number when exactly one is present on
the finding's linked pages. If none is present, a single source document is a
safe scope. If the linked pages carry more than one project number, the finding
is a **mixed-scope singleton** and receives its own key; it is never merged with
a pure-project group.

### Group fields

`issue_key`, `grouping_version`, `grouping_method`, `rule_id`, `category`,
`issue_class` (`engineering` / `documentary` / `model_observation`),
`title_is`, structured `subject` and Icelandic `subject_is`, `severity` and
counts, `occurrence_count`, `current_count`, `stale_count`,
`review_status_counts`, `review_state` (`mixed` when members differ),
`pending_count`, all `member_finding_ids`/`member_keys`, a bounded
`members_preview` (20), `affected_drawings` (subject drawings),
`all_drawing_identifiers`, `source_drawing_identifiers`,
`target_drawing_identifiers`, `affected_source_documents`, page counts,
`source_document_roles`, `package_context` and the related-issue links for
R-E1/R-E2 identifiers.

`authority = presentation_grouping_only_no_finding_mutation`;
`evidence_occurrences_preserved = true`.

## 2. Source-document roles

`bulk_review.build_document_roles(db, run_id)` reads `run_files`, `run_pages`,
`drawing_identities` and computes:

- page count and distinct printed identities per file;
- identities that also occur in another file;
- `role` and `role_confidence` from page/identity/overlap evidence;
- `role_basis`, `excluded: false` for every file;
- summary counts and an explicit limitation note.

No filename, extension heuristic or compiled-PDF exclusion is used. The
contract inventory gains `document_roles`, `document_role_summary`,
`document_role_limitations` and `document_role_version`; the existing inventory
remains the single source inventory.

## 3. Review contract

`build_review_contract` adds:

- `finding_issue_groups`: the 25 (archive) read-only groups;
- `issue_grouping`: version, method, distinct/occurrence counts, by-class and
  by-review-state counts, current/stale/pending occurrence counts, document-role
  summary;
- `counts.distinct_issue_groups`, `counts.finding_occurrences`,
  `counts.distinct_issue_groups_by_class` (additive; `counts.total` remains the
  raw occurrence count);
- `issue_key`/`issue_class`/`issue_subject` on each finding;
- `inventory.document_roles` and the role summary.

`CONTRACT_VERSION` **1.47.0**. No schema change.

## 4. Results UI

`desktop/src/views/nidurstodur.ts` now renders a **Mál** view above the existing
finding table when groups exist and the group count is smaller than the
occurrence count:

- header `X mál · Y tilvik · Z bíða yfirferðar`;
- toggle `Sýna öll tilvik (Y)` / `Sýna mál (X)`;
- one compact card per distinct issue with severity, subject, occurrence and
  affected-drawing counts, review state, stale badge, issue class, package
  context and related-issue count;
- lazy expansion: no member rows are rendered until a card is opened; the first
  expansion renders 25 member rows and a `Sýna fleiri` control; the remaining
  rows are appended in bounded batches;
- the inventory section shows `44 einstakar teikningar · 1 líklega samantekt/endurtekin framsetning` and a role badge for non-individual files; the file is never removed;
- member rows open the existing `openFindingInReview` review workspace;
- group review state is derived live from the current member findings, so a
  review save changes the group from `Óyfirfarið` to `Blandað` without a
  recomputation or a group-level write.

The flat occurrence table remains available through the toggle. No second
dashboard, review store or navigation mechanism was added.

## 5. Management and detailed PDFs

`report_pdf.py` adds `_issue_group_section` and
`_issue_occurrence_index_section`:

- **management**: “Mál og tilvik” summary and a table of up to 25 distinct
  issues with category, issue class, occurrences, affected drawings and review
  state; compiled-source limitation and stale-occurrence notes;
- **detailed**: the same group table (all groups) plus a compact, complete
  occurrence index for every repeated-group occurrence (finding id, source,
  target, review state, staleness). The full narrative is shown once per
  distinct issue; every occurrence remains in the index and in the app;
- counts are explicitly two-level: `25 aðgreind` / `1.034 tilvik`, never
  “11 findings” replacing the raw record count;
- `REPORT_VERSION` **1.5.21**.

## 6. Deterministic assistant

`review_assistant.py`:

- `_issue_groups_facts` projects the contract's groups into bounded facts,
  scoped to the findings in the current drawing/mark/selected-record scope;
- a count question answers “X aðgreind yfirferðarmál sem byggja á Y skráðum
  tilvikum” when the grouped count differs from the occurrence count, and adds
  the compiled-source caveat when applicable;
- the overview adds the same distinction and names the compiled-source
  limitation;
- no model, provider, network or new published intent was added
  (`ASSISTANT_VERSION` **1.3.9**; the published 17 intents are unchanged).

## 7. Versions and files

| Version | Change |
|---|---|
| `CONTRACT_VERSION` | 1.46.0 → **1.47.0** |
| `REPORT_VERSION` | 1.5.20 → **1.5.21** |
| `ASSISTANT_VERSION` | 1.3.8 → **1.3.9** |
| `FINDING_ISSUE_GROUPING_VERSION` | new **1.0.0** |
| `SOURCE_DOCUMENT_ROLE_VERSION` | new **1.0.0** |
| `COVERAGE_VERSION` | unchanged 1.15.0 |
| `RULE_SET_VERSION` | unchanged 3.7.0 |
| `INDEX_RULE_VERSION` / schema | unchanged 2.9.12 / 18 |

New files:

- `bim_review_engine/bim_engine/bulk_review.py`
- `bim_review_engine/tests/test_construction_review_9_issue_grouping.py`
- `snapshots/construction_review_9/` evidence and tools
- this record and the CR9 scope/evaluation/acceptance records

Modified: `review_contract.py`, `report_pdf.py`, `review_assistant.py`,
`desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`,
`desktop/src/i18n.ts`, `desktop/src/styles/components.css`, four version
expectation tests, and the CR9 documentation. No rule module, comparator,
schema, provider, OCR/VLM, scheduler or installer was changed.

## 8. Preservation

- The original findings, evidence rows, review events and historical rows are
  untouched.
- Grouping is a read-only contract projection; the database is never written by
  it.
- The flat `findings` list and `counts.total` remain complete.
- Existing comparison, engineering coverage and CR1–CR8 capabilities are
  unaffected; the full 116-sheet detection regression preserved its existing
  findings and comparisons.
