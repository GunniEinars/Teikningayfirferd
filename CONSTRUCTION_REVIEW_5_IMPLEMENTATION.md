# CONSTRUCTION REVIEW-5 — IMPLEMENTATION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed. No schema migration, provider, OCR model, VLM, scheduler, installer,
installed-data or release change.

---

## 1. Selected capability

**A read-only advisory projection of OCR drawing-body documentary candidates,
with strict provenance and no admission authority.**

It consumes OCR observations that the existing local pipeline already persists
and exposes cue-gated printed sheet-code candidates from body/tile regions. It
does not create or alter any reference, relationship, identity, finding,
comparison or missing-drawing claim.

The capability is intentionally smaller than a new OCR pass: the OCR text and
provenance already exist; CR5 supplies the missing **review consumption** of that
evidence for mixed/raster sheets.

## 2. Exact source changes

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/ocr_documentary_evidence.py` | **New.** `OCR_DOCUMENTARY_EVIDENCE_VERSION` 1.0.0. Scoped read of the current coverage pass generation; cue-gated candidate extraction using the CR4 conservative code-shape rules; OCR-tolerant cue recovery for one-character Icelandic misreads; candidate classification against independently persisted printed identities; bounded summary; explicit limitations. Every candidate is `authority=ocr_advisory_documentary_candidate`, `admission=not_admitted`, and `creates_reference/finding/relationship/comparison_admitted=false`. |
| `bim_review_engine/bim_engine/analysis_coverage.py` | Additive `CoverageSummary.ocr_documentary_coverage`; computed from the new module and included in `to_dict()`. Candidate counts and advisory limitations stay in this nested record and are **not** appended to the engineering-gap limitation list, because advisory evidence is not a coverage gap and must not downgrade the coverage status. `COVERAGE_VERSION` 1.11.0 → **1.12.0**. |
| `bim_review_engine/bim_engine/review_contract.py` | Additive top-level `ocr_documentary_evidence` (summary + bounded candidate list). `CONTRACT_VERSION` 1.42.0 → **1.43.0**. No existing key changes meaning. |
| `bim_review_engine/bim_engine/report_pdf.py` | Both the management and detailed coverage blocks state the OCR documentary candidate count, corroborated/not-present split and the advisory boundary. `REPORT_VERSION` 1.5.16 → **1.5.17**. |
| `bim_review_engine/bim_engine/review_assistant.py` | Coverage facts expose `documentary_candidates`, `documentary_pages`, `documentary_corroborated`, `documentary_not_present`, `documentary_authority`; the coverage answer states the advisory boundary. `ASSISTANT_VERSION` 1.3.4 → **1.3.5**. |
| `desktop/src/types.ts` | Additive `ocr_documentary_coverage` on `AnalysisCoverage`. |
| `desktop/src/views/nidurstodur.ts` | Results coverage card shows the OCR documentary candidate count and the corroborated count when non-zero. |
| `desktop/src/i18n.ts` | Two Icelandic labels for the new rows. |
| `bim_review_engine/tests/test_construction_review_5_ocr_documentary.py` | **New.** 9 tests covering: advisory authority, native corroboration, OCR-supported corroboration is not labelled native, not-present wording, OCR-tolerant cue, title-block exclusion, confidence floor, current-generation scope, no-current-pass and coverage projection. |
| `bim_review_engine/tests/test_construction_review_4_body_references.py` | Adds three Phase F guards: a foreign-series reference is external and creates no finding; `C50.003` never partially matches `C50.0031`; an ambiguous exact reference is not reported as missing. |
| `bim_review_engine/tests/test_core_q7…`, `test_stage4b_p1…`, `test_core_reports_1…`, `test_wp6_review_assistant.py` | Pinned version expectations updated to the additive CR5 versions. |
| `snapshots/construction_review_5/tools/raster_geometry_probe.py` | **New evaluation tool.** OpenCV synthetic + one real raster page; no production authority. |
| `snapshots/construction_review_5/tools/page_inventory.py` | **New evaluation tool.** Sanitized page-representation inventory from a persisted run. |
| `snapshots/construction_review_5/raster-feasibility.json` | Sanitized measured feasibility output. |
| `CONSTRUCTION_REVIEW_5_*.md`, `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md` | Required documentation. |

No change was made to the schema, `INDEX_RULE_VERSION` (2.9.12),
`RULE_SET_VERSION` (3.4.0), `NATIVE_DIMENSION_COMPARISON_VERSION` (1.18.0),
the comparator, `skill_dimension`, `references.py` admission, identity,
`view_references`, `printed_callouts`, the Rust shell commands, the installer or
any installed data.

## 3. Authority model

Every candidate is an observation, not an admitted fact:

```
OCR text on a page                 -> ocr_advisory_documentary_candidate (this module)
candidate documentary reference    -> NOT admitted (existing native pipeline owns it)
qualified reference                -> existing references/reconcile/R-D1
qualified view relationship        -> existing view_references
qualified engineering subject      -> existing dimension/subject pipeline
admissible comparison              -> existing comparator
```

A candidate is classified against the run's **independently persisted** printed
identities:

| Classification | Meaning |
|---|---|
| `self_reference` | The code is the page's own printed identity. |
| `corroborated_imported_identity_native` | It matches a native printed identity of another page. |
| `corroborated_imported_identity_ocr` | It matches an OCR-supported printed identity. |
| `corroborated_imported_identity_filename` | Only a filename identity exists (weakest tier). |
| `ambiguous_imported_identity` | It matches more than one page. |
| `not_present_in_imported_set` | No printed identity matches. |

Corroboration means the target exists in the imported set; it does not prove the
printed reference is correct or that its meaning is a drawing reference. A
`not_present` candidate is explicitly **not** a missing-drawing claim.

## 4. Admission rules

A candidate is produced only when all of the following hold:

1. The observation comes from the **current coverage pass generation** for the
   run. Superseded generations are never read; no current pass means the
   projection is explicitly `not_evaluated`.
2. The region role is a documentary body role (`body`, `notes`, `references`,
   `callouts`, `unknown`, `""`). Title-block and dimension roles are excluded.
3. The OCR line status/region status is a completed, current read (enforced by
   `OcrStore.get_observations`), and confidence is at least **0.80**.
4. A conservative sheet-code shape matches the CR4 patterns (`C50.003`,
   `P0 000`, `P1 -11`, `S-006`, `B201`, structured/numeric composites), and the
   token is not a grade, scale, date, standard, paper size or unit-suffixed
   value.
5. An explicit reference cue precedes the code in the same line, or a narrow
   OCR-tolerant cue (one edit from `teikn`/`telkn`, or a recognised stem) does so
   with no intervening sentence terminator. The tolerant path is marked
   `cue_kind="ocr_tolerant"`.
6. The same `(page, normalized code, classification)` is emitted once; the list
   is bounded per page and per run.

## 5. Normal full-analysis execution path

```
folder import
→ extraction
→ indexing / local OCR (only when OCR is explicitly enabled)
→ reconcile
→ detection / V1 comparison
→ review contract  →  ocr_documentary_evidence (read-only over ocr_lines)
→ coverage         →  ocr_documentary_coverage
→ Results card + limitations
→ management PDF + detailed PDF
→ deterministic assistant
```

The projection is not a test helper and needs no developer command. It runs when
the normal review contract/coverage is built. It does not require OCR to be
enabled: on a native-only run the projection is simply empty.

## 6. What this does and does not change

- It makes persisted OCR body text visible to the reviewer on mixed/raster
  sheets, which previously contributed no documentary evidence after indexing.
- It preserves the CR4 native-only admission for actual references and findings.
- It does not make OCR text an identity, a reference, a view label, an
  engineering subject or a comparison.
- It does not change any existing comparison, finding, relationship, coverage
  status or review history.
- It does not claim that the whole drawing set is engineering-complete.

## 7. Versions

| Version | Before | After |
|---|---|---|
| `OCR_DOCUMENTARY_EVIDENCE_VERSION` | — | **1.0.0** |
| `CONTRACT_VERSION` | 1.42.0 | **1.43.0** |
| `COVERAGE_VERSION` | 1.11.0 | **1.12.0** |
| `REPORT_VERSION` | 1.5.16 | **1.5.17** |
| `ASSISTANT_VERSION` | 1.3.4 | **1.3.5** |
| `INDEX_RULE_VERSION` | 2.9.12 | unchanged |
| `RULE_SET_VERSION` | 3.4.0 | unchanged |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.18.0 | unchanged |
| schema | v18 | unchanged |

No re-index is required for the advisory projection: it reads existing OCR
evidence. A run made before OCR was enabled simply has no candidates.

## 8. Deliberately not implemented

- No OCR-based reference, relationship, finding or missing-drawing claim.
- No OCR-based identity, engineering subject, dimension comparison or physical
  instance.
- No raster geometry activation (see
  `CONSTRUCTION_REVIEW_5_RASTER_FEASIBILITY.md`: **DEFER**).
- No discipline-specific plumbing/HVAC/electrical/fire check; the real evidence
  does not establish a value-independent subject identity for them.
- No schema, migration, provider, OCR model, VLM, scheduler, installer, release
  or installed-data change.
