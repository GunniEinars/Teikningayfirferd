# EV-13A — Why does the OCR identity authority policy refuse labelled title blocks?

## 1. Phase and goal

Read-only diagnosis of the 12 failing real-OCR Stage 3 cases and the strict-xfail Verkís
merged-label fixture: whether the refusal is correct, a binding/evidence defect, or undecidable,
with the per-check reason, the population limit and a recommendation — no policy, test or
production change.

## 2. Files changed

- `bim_review_engine/tools/ocr_identity_probe.py` — new DEV probe. It rebuilds each named
  synthetic fixture, runs the ordinary indexing pipeline on disposable `%TEMP%` data and
  writes counts, booleans, closed-list reason classes and label/value geometry only (an
  allowlist drops every other field). It imports `bim_engine` read-only, monkeypatches
  nothing, and is imported by no engine module.
- `bim_review_engine/tests/test_ocr_identity_probe.py` — new; 10 synthetic tests: the case
  list, the label/value facts, closed-list classification, the privacy allowlist, two-run
  serialisation determinism, and an import-isolation scan of `bim_engine/*.py`.
- `snapshots/ev11/results_13a.json` — new; aggregate counts and per-case classes only.
- `docs/deepseek/reports/EV-13A.md` — this report.
- `docs/deepseek/QUEUE.md` — EV-13A status cell only (`READY` -> `IN_PROGRESS` ->
  `AWAITING_REVIEW`).
- `CHANGELOG.md` — one EV-13A entry.
- `TESTING.md` — one line under `## 1. Test layers`.

Deliberately untouched: `bim_engine/drawing_identity.py`, `bim_engine/ocr_integration.py`,
`bim_engine/textgroups.py`, `bim_engine/ocr_policy.py`, `bim_engine/ocr_qualification.py`,
every test (including `tests/test_ocr_stage3_real.py` and
`tests/test_real_drawing_verkis_regression.py`), every version constant, every schema,
`docs/BASELINE_TEST_FAILURES.md`, `AGENTS.md`, `ARCHITECTURE.md`, all snapshots that already
existed, and all installed data.

## 3. Behaviour

None: measurement and diagnosis only. No policy, rule, index, contract, schema, UI, report,
assistant, test outcome or installed application changed.

## 4. Verified

All commands from the authoritative root (`bim_review_engine` where stated), 2026-11-15,
dirty tree (the owner's work plus this phase's new files only).

### 4.1 The failing cases

- `cd bim_review_engine; ..\.venv-ocr\Scripts\python.exe -m pytest tests/test_ocr_stage3_real.py -q -rf`
  -> **12 failed, 11 passed in 699.88 s**. The 12:
  `test_real_raster_a3_titleblock_is_read`;
  `test_real_large_raster_page_is_read[2384.0-1684.0-150-A1]`;
  `test_real_large_raster_page_is_read[3370.0-2384.0-120-A0]`;
  `test_real_long_identifier_is_read`;
  `test_real_icelandic_titleblock_label_is_read`;
  `test_real_rotated_raster_titleblock_recovers_identity[90]`;
  `test_real_rotated_raster_titleblock_recovers_identity[270]`;
  `test_real_skewed_raster_titleblock_recovers_identity`;
  `test_real_mixed_native_and_rotated_scanned_titleblock`;
  `test_real_rotated_region_and_line_provenance`;
  `test_real_degraded_fixture_records_deskew_provenance_or_the_limitation`;
  `test_real_deskew_disabled_still_reads_the_degraded_fixture`.
  The Verkís fixture is the single strict expected failure in
  `tests/test_real_drawing_verkis_regression.py`.
- `.venv-ocr\Scripts\python.exe tools\ocr_identity_probe.py --output-dir "%TEMP%\kilo\EV-13A\finalA"`
  and the same into `finalB` -> **11 case records for 13 test ids, 11 refused**. The two
  `results_13a.json` files are **byte-identical**, SHA-256
  `82AD19E5023E9CAA959028A7A7C2CD205B27CA858486DFB02C4D98D86C09D36E`.
- `python -m pytest tests/test_ocr_identity_probe.py -q` -> **10 passed**; under
  `.venv-ocr` -> **10 passed**.
- `python -m pytest tests/test_generalization_3_identity.py tests/test_real_drawing_verkis_regression.py tests/test_ev9f_identity_guard.py tests/test_ocr_identity_probe.py -q`
  -> **56 passed, 1 xfailed** (the Verkís strict xfail; no test was weakened, skipped or
  re-marked).
- `python -m py_compile bim_review_engine/tools/ocr_identity_probe.py` -> no error.
- `git status --short` -> only the seven intended paths; `git diff` reviewed.

### 4.2 What the probe measured (counts only)

Eleven case records cover the 13 cases (the rotated-provenance test shares the rotated-90
fixture and the deskew-disabled test shares the deskew fixture; both share the one pipeline
observation, recorded in the probe).

| Case | Authority | Qualification | Reason class | Class |
|---|---|---|---|---|
| A3 raster | unresolved | not_applicable | other | B |
| A1 raster | unresolved | not_applicable | other | B |
| A0 raster | unresolved | not_applicable | other | B |
| long identifier | ambiguous | ambiguous | value_split_across_observations | C |
| Icelandic label | unresolved | not_applicable | other | B |
| rotated 90 (and provenance) | unresolved | not_applicable | other | B |
| rotated 270 | unresolved | not_applicable | other | B |
| skewed | unresolved | not_applicable | other | B |
| mixed native + rotated scan | ambiguous | ambiguous | label_detected_not_adjacent | B |
| deskew (and deskew-off) | unresolved | not_applicable | other | B |
| Verkís merged label | ambiguous | ambiguous | label_not_detected | B |

Aggregates: authority unresolved 8 / ambiguous 3; qualification not_applicable 8 /
ambiguous 3; cases with failed `labelled_field, single_admitted_candidate, field_context`
3; identity runs zero 5; title-block prior at x = 0.65 of page width 9; complete printed
value present in some observation 9; page label/value pair present in observations 10;
merged label run 2; classification B 10 / C 1.

### 4.3 Per case (structural classes and measured relations, no text)

- **A3, Icelandic**: the fixed title-block prior starts at `x0 + width*0.65`; the fixture
  prints the block at `0.62*width`. The title-block-role reading is a **left-clipped fragment**
  of the same rows: 5 identity runs are strict suffixes of the body-role readings (x-offset
  about 28 pt, 5 fragment rows); the body tile read 6 rows and contains the complete value.
  Identity uses only `role == title_block`, so it sees no label and no value
  (`unresolved`, `not_applicable`); the authority policy never runs.
- **A1, A0, rotated 270, skewed, deskew**: the title-block prior regions exist (2 each) but
  return **0 observations**; the body tiles read the block (7, 6, 6, 7 and 4 observations)
  and contain the complete value. Identity evidence is empty; `unresolved`.
- **Rotated 90**: one title-block-role run at orientation 90; 6 body observations contain the
  complete value; no label run in identity evidence; `unresolved`.
- **Long identifier**: 5 title-block-role runs read at **180°**, 7 body observations; the
  full value is in no observation; it appears as 3 fragments (7/12/16 normalised characters)
  and no two fragments reconstruct it exactly. One spatial candidate is admitted, the
  authority refuses with the three checks. The loss is partly OCR recognition/assembly and
  partly the role/clip path, so it is **C**, not a clean binding defect.
- **Mixed native + rotated scan**: the scanned image region is a title-block region and all
  6 observations are title-block role; 10 identity runs; **one standalone drawing label** and
  the value are on the same row, reading gap 7.0 pt, row delta 0.18 label heights, 0 labels
  between them; `extract_titleblock` produces **no drawing-number label-slot observation**;
  a spatial candidate wins and the authority refuses with the three checks. This is a field-
  association defect, not a role/prior loss.
- **Verkís merged label**: 7 runs; the `VERKFANG 17184` and `TEIKNING` spans (boxes overlap
  by about 8 pt) are merged into one run whose text is not a label; there is no standalone
  drawing-number label run; the value is present; a spatial candidate wins and the authority
  refuses with the three checks. This is a run-grouping/label-binding defect.

### 4.4 Per failed check, why it is false

- **8 unresolved cases**: no checks are evaluated. The qualification record is
  `status: not_applicable`, `reason: identity is not OCR-only`, checks empty; no OCR-only
  title-block candidate reached `_qualify_ocr_identity`. The answer to "why is the check
  false" is that the policy was never reached.
- **The 3 ambiguous cases**: `labelled_field` is false because the winning hypothesis source
  is `titleblock_spatial` (Verkís and mixed) or a spatial candidate from a rotated,
  fragmented title-block reading (long); `single_admitted_candidate` is false because the
  admitted labelled-candidate set is empty (0); `field_context` is false because a spatial
  candidate carries no field context. `ocr_confidence_ok`, `standalone_value` and
  `label_text_reliable` are true in all three.
- **Phase premise correction**: the phase states that in every case the authority is
  `ambiguous` with exactly those three failed checks. Measured, that is true for **3 of 13**
  cases; **8** are `unresolved`/`not_applicable` and **1** is the long case (ambiguous, but
  its value is split). The refusal mechanism differs by case.

## 5. Not verified / limitations / assumptions

- Synthetic fixtures only. No real drawing, installed project, held-out or sealed family was
  opened. Nothing here is extrapolated to real sheets; a real-drawing measurement would need
  a labelled truth sample of scanned title blocks (label and value boxes, OCR observations,
  role/tile provenance) on a disposable indexed run.
- The probe replays the public `extract_titleblock` on the persisted identity runs to count
  label-slot observations; the pipeline does not persist the `TitleBlock` object itself. The
  replay uses the same runs, profile and page frame; it does not change behaviour.
- The deskew-disabled test id shares the deskew-enabled run. The enabled run recorded 0
  deskew attempts, so the test-local disable is identical for identity; the test's
  monkeypatch was **not** applied (the phase forbids changing behaviour). The rotated-
  provenance test id shares the rotated-90 fixture and parameters.
- A/B/C is a structural classification from measured facts, not human adjudication. The
  long case is C because the probe cannot tell whether OCR recognition, value assembly or the
  title-block role path is decisive.
- OCR determinism was observed on two identical runs for this fixture set, including the
  recorded deskew-attempt counts; no variance occurred. The phase's own deskew fixture
  documents that RapidOCR occasionally reads upright, so a future run may vary.
- The A1/A0 cases dominate the 700 s file time; the phase's "about 35 s each" holds for most
  cases, not for those two.
- Not independently reviewed; self-acceptance only.

## 6. Engineering-claim audit

- Authority, qualification status, checks and hypotheses: read from the persisted
  `drawing_identities.evidence_json` (`ocr_identity_qualification`,
  `identifier_hypotheses`); identity runs and observations from the run's
  `PageOcrOutcome`; no new user-visible statement was created.
- Title-block prior fraction: `ocr_regions.region_key LIKE 'titleblock-prior%'` and its
  `bbox_json` x0 divided by the page width (0.65 in 9 cases).
- Fragment/complete-reading claims: comparison of each identity run's compacted text with
  same-band observations in another role; counts only.
- Inline-pair claims (mixed): same reading orientation, row delta in label heights, reading
  gap in pt, labels between, from `oriented_bounds` on the runs.
- Merged-label claim (Verkís): `label_key` on the grouped runs plus the run member boxes; the
  probe records the merge boolean, not the text.
- Version claims: `identifier_authority_contract_version` read as `1.0.0` in every record.

## 7. Documentation updated

- `CHANGELOG.md`, anchor `## EV-13A - OCR IDENTITY AUTHORITY DIAGNOSIS`.
- `TESTING.md`, anchor `## 1. Test layers` (one line after the baseline-failure paragraph).
- `docs/deepseek/QUEUE.md`, EV-13A status cell.
- `docs/deepseek/reports/EV-13A.md`, this report. `snapshots/ev11/results_13a.json` holds the
  aggregate counts.
- `AGENTS.md`/`ARCHITECTURE.md` were not edited: the phase permits only the queue cell, one
  CHANGELOG entry and one TESTING line, and this phase changes no behaviour.

## 8. Version/schema changes and pinned tests updated

None. `IDENTITY_AUTHORITY_CONTRACT_VERSION` stays `1.0.0`; no `INDEX_RULE_VERSION`,
`RULE_SET_VERSION`, `CONTRACT_VERSION`, report, assistant or schema version changed; no
pinned test assertion was touched.

## 9. Observations and risks

- **Recommendation (iii) mixed; no policy defect.** The authority policy is correct on the
  evidence it receives. Three distinct upstream defects produce the refusals:
  1. **Identity-evidence role/prior loss (10 of 13 test ids, 8 case records; the long
     identifier is partly affected).** The fixed title-block priors
     in `bim_engine/ocr_integration.py` (`x0 + width*0.65`, `y0 + height*0.48` and the top
     mirror) can clip or miss the printed block, and identity keeps only
     `role == RegionRole.TITLE_BLOCK` observations, discarding the complete body-tile
     reading of the same rows. A fix would extend/correct the prior or add a bounded
     body-role fallback inside the selected title-block area; it must not admit arbitrary
     body labels. `INDEX_RULE_VERSION` bump and re-queue; the authority contract need not
     change.
  2. **Run grouping swallows a label (1 test id, Verkís).** `group_text_runs`/`_compatible`
     in `bim_engine/textgroups.py` merges `TEIKNING` into the preceding `VERKFANG 17184` run
     because the OCR boxes overlap by about 8 pt, so `label_key` sees no label. A bounded
     split at a known label boundary, or label-at-run-boundary recognition, would fix it;
     `INDEX_RULE_VERSION` bump and re-queue.
  3. **Inline field association (1 test id, mixed rotated).** The label and value are on the
     same row (gap 7.0 pt, 0 labels between) yet `extract_titleblock` produces no
     drawing-number label-slot observation; a fix phase must instrument
     `_label_field_adaptive`/`_label_field_profiled` in
     `bim_engine/drawing_identity.py`; `INDEX_RULE_VERSION` bump and re-queue.
  The 12 Stage 3 tests should **not** be changed to assert refusal; their recovery
  expectation is the right target. The Verkís strict xfail stays until the grouping fix.
- The three-check refusal triple is **not a unique signature**: it also appears when the
  value is split (long), so the qualification record alone cannot distinguish evidence loss
  from value assembly.
- `docs/BASELINE_TEST_FAILURES.md`'s successor note describes all 12 as "real OCR identity
  refused by the authority policy"; measured, 8 never reach the policy. The note is not
  edited (out of scope), but its wording is imprecise.
- Widening the title-block prior or admitting body-role rows increases the identity surface
  and OCR cost; a fix must stay scoped to the selected title-block area and keep the
  fail-closed policy. No fix is implemented here.
- The long-identifier fixture's OCR does not produce the complete printed value (3 fragments,
  no exact reconstruction), so that test's expectation may also reflect OCR recognition, not
  only identity binding.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%` state, held-out family, sealed
family, network or provider call, real drawing, OCR model run on real drawings, installer,
build, commit, push or tag was used. No test was changed, skipped or weakened. No policy,
production file, version or schema was changed. No other queue entry was started.

VERDICT: PASS (read-only diagnosis; 3 of 13 refusals are policy-shaped and 8 are pre-policy
evidence loss; B 10 / C 1; no production change) — self-acceptance only, not independent
review.
