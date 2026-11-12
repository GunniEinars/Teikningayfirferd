# POST-INSTALL PRODUCT FINISHING (2026-11-12)

Source-level corrections for two issues observed in the installed
Teikningayfirferð 0.9.6 production application. The installed application, its
16 registered projects, 18 databases and production data were not modified.
All investigation used copies under `%TEMP%`.

## 1. Legacy 116-sheet comparison freshness

### Proven cause

The production project `prj-d69dfa2c00464a72` contains the historical run
`run-20261019-095222-4aa71031` (116 pages, schema 13, engine 0.4.0, index rule
2.5.0). It has 330 persisted `v2_dimension_consistency` records, 38 findings and
23 human review events. It has **no** `analysis_run_pass_completeness` rows, no
`evidence_dependencies` snapshot in any comparison payload, and its eight
dimension chains were produced by extractor 2.0.0.

The current review contract therefore classifies all 330 records as historical:

- 324 records: `source_dependency_page_missing:<page>` — the pages have no row
  in the current derived-evidence projection (chains / OCR annotations / pass
  coverage), so the legacy text-note comparison cannot prove a current
  dependency.
- 6 records: `source_evidence_incompatible:<page>` — the consumed pages carry
  chains from the old extractor 2.0.0, which is not the current extractor.

Result: `current_count=0`, `stale_count=330`, `distinct_current_claims=0`.
The historical rows are preserved and are **not** reclassified as current.

### Fresh review evidence

A disposable copy of the database was placed in an isolated data root and the
same 116 PDFs were registered as a new run. Normal extract → index → detect
(with the shipped native comparison pass) produced:

- 116/116 indexed pages, 3,279 native annotations;
- **24 current comparison records** across **22 distinct value claims**;
- 0 stale comparison records;
- 18 fresh findings (unreviewed);
- coverage `116 / 116`, `analyzed_with_findings`.

The old run remained in the same database: 38 findings, the same 23 review
events and the same review-status distribution (12 rejected, 4 accepted,
15 unreviewed, 3 deferred, 4 resolved). `review-history` for accepted finding
10 still returns its human event (`STOFA\goe`, 2026-11-06T08:59:43Z).

Conclusion: ordinary fresh analysis re-establishes current qualified
comparisons and keeps prior findings, decisions and history. No migration
engine is needed and none was built.

### Presentation correction

Results previously showed `0 af 116 síðum metnar` because `pages_evaluated` is 0
for a legacy run whose pass-scoped coverage rows never existed. That wording
wrongly suggested the drawings were never read. It now says that coverage is
not evaluated and reports the registered page count instead. The comparison
card now labels its total as **Núverandi samanburðir**, shows **Saga (úrelt)**
separately, and, when no current comparison exists but history does, states that
a fresh review can re-establish valid comparisons. The assistant and both PDF
report kinds use the same truthful page-coverage phrase.

## 2. Icelandic character defect

The Review history arrow was a double-decoded UTF-8 literal in
`desktop/src/views/teikningayfirferd.ts`: the codepoints were U+00E2 U+2020
U+2019 instead of `→` (U+2192). Three en-dash fallbacks in the same file
contained U+00E2 U+20AC U+201C instead of `–` (U+2013). A production check title
in `bim_engine/adaptive_analysis.py` contained a double-decoded Icelandic string
(`Hurða- eða … í tveimur sýnum`). All four literals were corrected in source.
No historical reviewer event, database row or installed file was changed.

## Versions and safeguards

No schema, comparator, evidence-admission rule, provider, OCR/VLM model,
scheduler, bridge/installer or installed-data change was made. The corrections
are presentation-only plus the localized check title.

## Verification

- Python focused: 84 + 71 = 155 tests passed (including the new
  `test_post_install_presentation_truth.py`).
- Frontend: typecheck, 146/146 layout checks, localization, analysis and
  review-status contracts passed.
- Real legacy detailed PDF rebuilt from the isolated copy: page-coverage text is
  now `116 blaðsíður skráðar; lestrarþekja þessarar keyrslu er ekki metin`.
- Deterministic assistant on the legacy run returns the same truthful phrase.
- Installed 0.9.6 application and production databases were not opened for
  write, migrated, reinstalled or reset.

## Release decision

A single normal follow-up release (e.g. 0.9.7) is justified to deliver the
Icelandic display fix and the truthful legacy-state wording. It does not need a
migration or a comparison reclassification. The installed 0.9.6 application
remains the owner's production application until an explicitly authorized
professional Teikningayfirferð 0.9.7 build is accepted.
