# EV-15B-8J — Every identity reader goes through the guard's effective view (second EV-9F finish pass; engine Python only)

**Why (reviewer + advisor, 2026-11-17).** EV-15B-8E finding F3: a sheet number that the identity guard rejects (native file-constant /
project-role rules since EV-9F, and the OCR project-field and OCR block-gate rules since 0.10.1) is blank in the effective view but still reaches
user-visible output through readers that select `drawing_identities.full_identifier` (or `normalized_identifier`, `titleblock_identifier`) directly.
The same readers leak the native rejections in the installed 0.10.0. The owner prefers silence to a wrong number.

Read first: `docs/deepseek/reports/EV-15B-8E.md` section 9 (F3 table and the list of safe readers), `bim_engine/identity_guard.py`
(`effective_identity`, `guard_reason`), `IndexStore.iter_effective_identities`, and the EV-9F paragraph of `AGENTS.md`.
The six readers are already pinned as strict xfails in `tests/test_ev15b8e_review_probes.py::test_a_gated_number_does_not_reach_a_raw_identity_reader`.

## Decisions already taken (do not re-litigate)

* **One shared helper.** Add to `identity_guard.py` a function `effective_identity_rows(conn, run_id)` that runs
  `SELECT * FROM drawing_identities WHERE run_id = ? ORDER BY identity_id` and returns `effective_identities(rows)`; and a convenience
  `effective_identifier_by_page(conn, run_id) -> dict[page_uid, str | None]` built on it. Readers that select a few columns (and therefore
  cannot see `evidence_json`) switch to these; do not hand-roll thirteen SQL variants.
* **Claims and labels both use the effective view.** Claims: `opening_schedule`, `opening_property_consistency`,
  `ocr_documentary_evidence`, `grid_subject_comparison`, `visual_controller._known_identifiers`, `drawing_model` / `native_evidence`,
  `cross_drawing`. Labels: `drawing_evidence`, `report_pdf._drawing_set`, `review_contract` (comparison sides and input accountability),
  `reporting._identity_rows`, `analysis_coverage` provenance counts. This REVERSES the EV-9F documented limit "report and contract labels
  keep the printed value": record it as a successor note (AGENTS.md, ARCHITECTURE.md 2a-7k, CHANGELOG). A page whose number is rejected is shown
  exactly like a page the extractor found no number for (use the existing no-number wording of each reader).
* **Explicit allowlist (stay raw, with a comment naming why):** `project_property_consistency._identity_rows` (project/series grouping key),
  `adaptive_analysis` (plan profile only), `benchmark_fixtures`, `phase5j1_evaluation`, `drafter_pilot`, `qualification`, `v2_*`, `vision_qualification_holdout`
  (dev/evaluation tools), `identity_guard` / `indexing` / `index_store` / `drawing_identity` (producers), `storage`. Verify each by reading it; if one turns out to
  make a user-visible sheet-number claim, convert it and say so.
* **No schema change, `INDEX_RULE_VERSION` unchanged (the stored rows are untouched).**

## Tripwire test (required)

`tests/test_ev15b8j_identity_readers.py`: scan `bim_engine/*.py` for every module that reads `full_identifier`, `normalized_identifier` or
`titleblock_identifier` from `drawing_identities` (regex on the SQL and on `row["..."]` access after a `SELECT * FROM drawing_identities`),
and assert each is either routed through the effective helpers or is in an explicit `RAW_READER_ALLOWLIST` with a reason string. A new raw reader
must fail this test. Also flip the six strict xfails of the 8E probe into plain passing tests (edit only the `xfail` marker and, if needed, the
parametrisation of that one test; a note in the report names this as the one allowed edit of the 8E file).

## Findings and versions

Converting `opening_schedule` and `opening_property_consistency` can change findings. Bump each changed rule/module version by one minor,
`RULE_SET_VERSION` (in `constants.py`: this file is hash-pinned by the phase-5H/5I frozen-artifact test; update the pinned hash in the same change and
say so), `CONTRACT_VERSION` and `REPORT_VERSION` if their output changed. Do not touch `INDEX_RULE_VERSION`.

## Census (required, on disposable copies only)

Reuse `tools/identity_guard_census.py` as the EV-9F finish pass did: copy the 30+ available roots under `%TEMP%\kilo\EV-15B-8J\`, repointing each copy's
registry; run before/after on the pinned base and the new tree. Pass criteria: roots where the guard is silent produce identical findings, comparisons
and report text; firing roots only lose findings (never gain); every changed finding is listed by rule id and class only (no identifiers). If a
root gains a finding, stop and report it as a defect.

## Not allowed

No change to the guard rules themselves, the OCR gate, any rule other than the reader conversions, `desktop`, Rust, schema, or the installed data.
No sealed/holdout family, no `%LOCALAPPDATA%\Teikningayfirferd`, no network. Do not stage `bim_engine/constants.py` except for the version and hash updates above.

## Report

`docs/deepseek/reports/EV-15B-8J.md` in the manual's format: reader table (module, function, before, after, effective helper), census counts,
tests, versions bumped, documentation updated, declared gaps. Stop after the report.
