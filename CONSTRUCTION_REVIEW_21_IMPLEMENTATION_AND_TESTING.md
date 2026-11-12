# CONSTRUCTION REVIEW-21 — IMPLEMENTATION AND TESTING

Date: 2026-11-10

## 1. Production change

Only the shared scale parser and its version tags changed.

### `bim_review_engine/bim_engine/scale_convention.py`

- `SCALE_CONVENTION_VERSION` `1.0.0 → 1.1.0`.
- New bounded cue grammar:

  ```
  SCALE | SCALES | MÁLSTIKA | MALSTIKA | MAELSTIKA |
  MÆLIKVARÐI | MAELIKVARDI | KVARÐI | MÄLSTICKA
  (optional @A1) (optional : or =)
  ```

- `parse_scale_denominator` strips **one** leading cue and then requires the
  remainder to be a **complete** metric or imperial label. A cue-only string, a
  cue with extra words, or a ratio embedded in prose returns `None`.
- The imperial paper side accepts the hyphenated mixed inch `1-1/2"` as well as
  `1 1/2"`.
- `is_scale_notation` inherits the cue rule; `strip_scale_notation` removes a
  cue-prefixed complete label entirely.

### Version tags

| Constant | Old | New |
|---|---|---|
| `SCALE_CONVENTION_VERSION` | 1.0.0 | **1.1.0** |
| `VIEW_DETECTION_VERSION` (`drawing_views.py`) | 1.5.0 | **1.6.0** |
| `DIMENSION_ANNOTATION_VERSION` (`dimension_annotations.py`) | 2.20.0 | **2.21.0** |
| `INDEX_RULE_VERSION` (`constants.py`) | 2.9.17 | **2.9.18** |

`INDEX_RULE_VERSION` re-queues existing indexes, so a previously unresolved
page is re-evaluated. The Phase 5H baseline manifest and the Phase 5I integrity
artifact were regenerated with `tools/generate_phase5h_artifacts.py` and
`tools/generate_phase5i_artifacts.py` (the logged mechanism for a
`constants.py` change); the Phase 5H/5I tests pass 52/52.

### `bim_review_engine/bim_engine/visual_store.py`

A required generation-scoped currentness correction. `record_comparison_once`
now inserts a new row when a **V1 native comparison** claim is re-admitted under
a *different* comparison visual run (the normal consequence of the index-rule
bump); a replay inside the same run still deduplicates, and V2/provider
cross-run dedupe is unchanged. Historical rows are never rewritten. The dedupe
lookup now selects the **newest** matching row (`ORDER BY comparison_id DESC`);
selecting the oldest made an identical claim look like it belonged to a
superseded run and inserted a duplicate on every pass. This was exposed by the
44-sheet regression: after re-index + detect, the 5 grid comparisons
deduplicated into the superseded run and the contract reported 13 current / 5
stale; selecting the newest restores **18 current / 0 stale / 10 distinct
claims**.

Clean two-pass proof on a fresh copy of the preserved 44-sheet run:

| Pass | inserted | deduplicated | contract |
|---|---|---|---|
| first after re-index | 18 | 0 | 18 current / 0 stale / 10 claims |
| repeat, same run | 0 | 18 | 18 current / 0 stale / 10 claims |

No change to: `native_dimension_comparison.py`, `skill_dimension.py`,
`specialist_planning.py`, the subject/evidence stage builder, `review_contract`,
PDF report, assistant, database schema (v18), bridge, Rust or frontend.

## 2. Tests added

`bim_review_engine/tests/test_construction_review_21_scale_cue.py` (28 tests
including the opt-in real-source case):

1. cue-prefixed metric/imperial/Icelandic labels parse (`SCALE:`, `MÁLSTIKA:`,
   `MÆLIKVARÐI@A1:`, ASCII variants);
2. hyphenated mixed inch (`1-1/2"`) parses;
3. prose/incomplete/cue-only strings are refused;
4. heading cleanup removes a cue-prefixed label entirely;
5. a cue-prefixed label creates an **explicit** view with the right denominator;
6. a cue-prefixed scale governs a real 100 pt measurement (supported at 1:48);
7. a cue-prefixed **wrong** scale does not admit the same 1693 mm span (controlled
   contradiction; remains ambiguous/observed);
8. a token inside the title-block strip remains excluded as a view declaration;
9. opt-in real farmhouse PDF: explicit scales 48 and 8 are found across ≥20
   pages.

Version-pin tests updated only for the intentional version advance:
`test_core_q3_view_label_classification.py`, `test_core_q1_detection_quality.py`,
`test_core_q2_subject_identity.py`.

## 3. Real-source measurement

Farmhouse, existing full review unchanged except for the parser:

| Metric | Before | After |
|---|---|---|
| Pages/identities | 25/25 | 25/25 |
| Views | 25 | 50 |
| `explicit` views | 0 | 45 |
| `ambiguous` / `unresolved` views | 0 / 25 | 1 / 4 |
| Supported dimensions | 0 | 9 |
| Ambiguous / observed / refused | — | 23 / 396 / 4 |
| Comparisons | 0 | 0 |
| Findings | 0 | 0 |

Supported examples and scale error: `3'` @1:24 exact, `2'` @1:24 exact,
`4'` @1:48 0.17 %, `24"` @1:48 exact, `4'-6"` @1:48 exact, `20'` @1:192 exact.

The scale is never inferred from the printed value: the scale is a printed
declaration, and the drawn span must corroborate the printed value under the
unchanged 2 % tolerance.

## 4. Regression

44-sheet structural reference, re-indexed on a disposable copy:

| Metric | 2.9.17 | 2.9.18 |
|---|---|---|
| Annotations | 3 040 | 3 040 |
| Distribution | 1450/1153/274/159/4 | 1450/1153/274/159/4 |
| Views | 293 | 293 |
| Scale status | 291/1/1 | 291/1/1 |
| Comparisons | 18 equal | 18 equal |

The metric path is row-identical. Controlled contradiction and view-title-block
tests prove the new grammar does not weaken admission.

## 5. Test runs

| Gate | Result |
|---|---|
| CR21 + scale/view/annotation focused | **98 passed, 1 skipped** (CR21 alone 28 passed with the real-source env var; 27 + 1 skipped without) |
| CR1–CR20 focused | **138 passed, 5 skipped** |
| Comparison/V2 focused | **85 passed** after the version-pin update (the first run had the one Q3 version-pin failure) |
| Phase 5H/5I registry | **52 passed** |
| Rust | **179 passed + 3 integration, 1 ignored** |
| Frontend | typecheck, 146/146 layout, analysis, analysis-copy, assistant-context/state, state, review-status, evidence-context, localization, wizard — all pass |
| Packaging guards | workspace paths, release publish, qualification, toolchain — all pass |
| Isolated full Python suite | `snapshots/construction_review_21/suite-isolated.json` (final counts below) |

### Isolated suite result

`snapshots/construction_review_21/suite-isolated.json` (fresh process per file;
this is not a single-process full-suite claim):

```
279 files · 3 318 passed · 15 skipped · 4 failed · 0 errors · 0 crashes · 0 timeouts · 1 170 s
```

The 4 failures are exactly the documented historical baselines:

| File | Failure | Classification |
|---|---|---|
| `test_detection.py` | `test_package_has_no_network_or_ai_imports` (`run_liveness.py: socket`) | known package-audit baseline |
| `test_real_drawing_verkis_regression.py` | two OCR title-block identity cases | known OCR title-block identity baseline |
| `test_stage4b2r_remediation.py` | `test_inapplicable_pairs_do_not_downgrade_completed_coverage` | known Stage 4B2R coverage expectation |

The `exit_code=5` entries in the JSON are "no tests collected" files (skipped
OCR/installer/real-only suites), not failures. No new failure, error, crash or
timeout was found. The increase from CR20's 3 290 passed / 14 skipped is the new
CR21 test file (27 passed + 1 opt-in skip) and the new `test_visual_store` case.

## 6. Performance

- The farmhouse re-index is native-only: no OCR, no provider, no model. Measured
  re-index **3.98 s** for 25 pages; the parser adds one regex test per text span.
- The 44-sheet re-index measured **28.28 s** (a fresh re-index on a disposable
  copy; CR20's order of magnitude).
- No new repeated PDF extraction, unbounded matching or new I/O path was added.
  The `visual_store` lookup is still one indexed query per comparison record.

## 7. Files changed in this slice

Production:

```
bim_review_engine/bim_engine/scale_convention.py
bim_review_engine/bim_engine/drawing_views.py        (version comment + constant)
bim_review_engine/bim_engine/dimension_annotations.py(version comment + constant)
bim_review_engine/bim_engine/constants.py            (INDEX_RULE_VERSION)
bim_review_engine/bim_engine/visual_store.py          (generation-scoped V1 comparison currentness)
```

Tests:

```
bim_review_engine/tests/test_construction_review_21_scale_cue.py   (new)
bim_review_engine/tests/test_core_q3_view_label_classification.py (version pin)
bim_review_engine/tests/test_core_q1_detection_quality.py         (version pin)
bim_review_engine/tests/test_core_q2_subject_identity.py          (version pin)
bim_review_engine/tests/test_generalization_4c_subject_binding.py (version pin)
bim_review_engine/tests/test_generalization_4d_leader_component.py(version pin)
bim_review_engine/tests/test_visual_store.py                      (new currentness regression test)
```

Generated registry artifacts (logged Phase 5H/5I mechanism):

```
snapshots/phase5h/phase5h-baseline-manifest.json
snapshots/phase5h/phase5h-reconstructed-raw-outputs.json
snapshots/phase5h/phase5h-regression-results.json
snapshots/phase5i/*.json
```

Documentation and evidence: the CR21 records, `AGENTS.md`, `ARCHITECTURE.md`,
`README.md`, `TESTING.md`, `CHANGELOG.md` and
`snapshots/construction_review_21/`.
