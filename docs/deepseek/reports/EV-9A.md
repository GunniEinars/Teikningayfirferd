# EV-9A — rule-layer precision fixes

**Status:** implemented in source, uncommitted, unreleased and **not independently
reviewed**. This report is the implementer's self-assessment only.

**Scope:** engine only. No schema or `INDEX_RULE_VERSION` change, no comparator,
provider, OCR/VLM, scheduler, Rust, installer, release or installed-data change.
No production database or the installed application was opened.

## 1. What was wrong and what changed

### 1.1 R-E2 — a non-drawing field label became a drawing reference

A token printed directly after an explicit non-drawing field label was admitted
as a body reference. The real case was a field label of the review-ID family
followed by a structured identifier on the same baseline (separate text run).
Diagnosis on the disposable root showed the reference was `note_reference`
(`run_regex`), the label was immediately left of the token (same vertical band,
horizontal gap under 24 pt) and no drawing cue preceded the token.

**Fix:** reference extraction rejects a candidate whose immediate printed left
context ends with a documented Icelandic or English non-drawing field label
(review ID, submittal, permit, contract, job, phone, fax, kt./kennitala,
VAT/VSK, address). The label may be the prefix of the token's own run or an
adjacent run on the same baseline; the match must end at the token, so a passing
mention of a field name elsewhere in the line cannot suppress a real reference.
`R-E2` is 3.1.0.

### 1.2 R-D1 — a blank target slot admitted the tag before the cue

A legend-style line printed a tag, then a drawing cue, then an explicit
placeholder target (`RISER E-1 ON DWG --`). The short-identifier gate searched
the whole run for a cue, so a cue printed **after** the tag admitted the tag as
a drawing reference. The persisted reference was `note_reference`
(`run_regex`); the first printed token after the cue was a dash placeholder.

**Fix:** reference extraction rejects a candidate when a drawing cue follows it
in the same sentence within 40 printed characters and the first token after that
cue is an explicit placeholder (`--`, `-`, `–`, `—`, `XX`, `X`, `TBD`, `N/A`,
`[]`, `__`) or the cue has no printed target. A real identifier after the cue is
unchanged. `R-D1` is 3.3.0.

This is deliberately narrower than changing the short-identifier cue gate
globally: it removes the blank-target admission without changing the established
reference population elsewhere.

### 1.3 R-I1 — a nested overall/member relation was a duplicate-extent conflict

The known false positive paired a supported reading with a scale-inconsistent
reading over an equal selected boundary pair. Diagnosis from the persisted rows:

* both readings had the same selected boundary pair, view, footprint and scale
  (so the boundary-equality test declared them "the same extent");
* the scale-inconsistent reading's selected extent had collapsed onto the
  overall extent (the extent selection is value-dependent), and its value was
  the smaller member value;
* the supported (overall) reading had a **persisted plausible alternative
  extent** that was a strict sub-interval of the group extent, and that
  sub-interval's drawn length at the declared 1:50 scale equalled the other
  reading's printed value.

The selected boundaries are therefore **not** literally nested; the phase's
"one extent contains the other" test on the selected boundaries would have been
inert on this case and would not have removed the false positive. The nested
relation is recovered from the persisted alternative geometry instead. This is a
narrower and evidence-based identity test, not a new chain reconstruction.

**Fix:** `R-I1` (`duplicate_dimension.py`, 1.1.0) adds the
`nested_extent_relation` outcome. When a group has more than one distinct value
and one reading's persisted alternative extent is a strict sub-interval of the
group extent and its drawn length at the declared scale equals the other
reading's value (existing value tolerance), the group is recorded as a nested
overall/member relation, counts as examined, and produces no finding. No value
is declared correct and no new identity claim is made. A collapsed member extent
with no matching persisted alternative remains indistinguishable from a changed
duplicate value and still produces the advisory inquiry.

### 1.4 R-D2 — a check that examined nothing was reported clean

On every disposable run with an evaluated OCR projection but zero documentary
candidates, `R-D2` persisted `evaluated_clean` with zero records examined. The
before census is 22 of 22 roots in that state.

**Fix:** `R-D2` (1.1.0) returns `insufficient_evidence` with an explicit
"could not check / not a clean result" reason when the projection is evaluated
but no candidate was examined. Examined evidence with no qualified candidate
still returns `evaluated_clean`. `ocr_documentary_qualification` (1.1.0)
exposes `state="could_not_check"` and `examined_nothing=true` in its coverage
summary; `analysis_coverage` (1.27.0) appends one explicit Icelandic coverage
limitation. Results renders coverage limitations, both PDF kinds now carry the
line in their final limitations section (the report builder originally truncated
the concise coverage section to its leading items, so the line is explicitly
carried through), and the contract carries the same state and limitation. No
finding, comparison, engineering-gap status or advisory candidate count changes.

### 1.5 R-J6 — investigated, no change

The one real `R-J6` finding (`case-USK23070155`) persists **four** evidence rows,
not three: the source and target claimed-rank markers, plus the source and
target corroborating-rank markers. The claimed pair is at rank 3 of 4 (0-based
rank 2); the same sheet pair agrees at ranks 1, 2 and 4 (0-based 0, 1, 3). The
box the reviewer read as an unrelated level value is the corroborating marker at
agreeing rank 1 (0-based 0); its value is in the persisted level set and the
finding's own detail text lists that agreeing rank. It is part of the
rank-correlation claim, not a stray box. No code change is warranted.

## 2. Version changes

| Constant | Before | After |
|---|---|---|
| `RULE_SET_VERSION` | 3.15.0 | **3.16.0** |
| `COVERAGE_VERSION` | 1.26.0 | **1.27.0** |
| `CONTRACT_VERSION` | 1.63.0 | **1.64.0** |
| PDF `REPORT_VERSION` | 1.5.36 | **1.5.37** |
| `OCR_DOCUMENTARY_QUALIFICATION_VERSION` | 1.0.0 | **1.1.0** |
| `DUPLICATE_DIMENSION_VERSION` | 1.0.0 | **1.1.0** |
| `R-D1` | 3.2.0 | **3.3.0** |
| `R-E2` | 3.0.0 | **3.1.0** |
| `R-D2` | 1.0.0 | **1.1.0** |

`schema v18` and `INDEX_RULE_VERSION` 2.9.19 are unchanged.

## 3. Regression tests added

* `tests/test_references.py` — four unit tests: a review-ID-labelled token is
  not a reference; a drawing-labelled number still is; a blank-target-slot line
  admits no tag; a real target after the cue is still a reference.
* `tests/test_construction_review_4_body_references.py` — three production
  pipeline tests over synthetic PDFs in `tmp_path` for the same three cases.
* `tests/test_duplicate_dimension.py` — a production-path test that first proves
  the conflict, then persists a plausible child extent on the overall reading
  and proves the group becomes `nested_extent_relation` with no conflict.
* `tests/test_construction_review_6_ocr_documentary.py` — an evaluated OCR run
  with no candidates yields `insufficient_evidence`, the coverage
  `could_not_check` state and the limitation; a report-data test proves the
  limitation reaches the report limitations.

## 4. Before/after census (aggregate only)

Each disposable root was copied and re-run through the normal production
pipeline (scan → extract → index → detect) with the EV-9A source. The installed
application and production data were not opened. Counts come from
`snapshots/ev9/results_9a.json`; no drawing text, values, coordinates,
filenames, project names or page content are included.

| Group | Families (completed) | Findings before | Findings after | Removed | Added |
|---|---|---|---|---|---|
| Native (EV-7A roots) | 10 (10) | 38 | 35 | 3 | 0 |
| Blind (EV-8A roots) | 12 (12) | 34 | 34 | 0 | 0 |
| All | 22 (22) | 72 | 69 | 3 | 0 |

Per rule (before → after; removed / added):

| Rule | Native | Blind | All | Removed | Added |
|---|---|---|---|---|---|
| R-D1 | 25 → 24 | 5 → 5 | 30 → 29 | **1** | 0 |
| R-E2 | 1 → 0 | 0 → 0 | 1 → 0 | **1** | 0 |
| R-I1 | 1 → 0 | 0 → 0 | 1 → 0 | **1** | 0 |
| R-E1 | 9 → 9 | 10 → 10 | 19 → 19 | 0 | 0 |
| R-H1 | 1 → 1 | 19 → 19 | 20 → 20 | 0 | 0 |
| R-J6 | 1 → 1 | 0 → 0 | 1 → 1 | 0 | 0 |
| R-D2 findings | 0 → 0 | 0 → 0 | 0 → 0 | 0 | 0 |

The EV-7A/EV-8A before numbers are reproduced exactly (native 38: R-D1 25,
R-E1 9, R-E2 1, R-H1 1, R-I1 1, R-J6 1; blind 34: R-D1 5, R-E1 10, R-H1 19).
Every untouched rule's finding fingerprints are identical before and after on
all 22 families; no finding was added anywhere. `R-D2` evaluations went from
22 × `evaluated_clean` (0 examined) to 22 × `insufficient_evidence` (0 examined).

Named checks (privacy-safe): `bench-wcu` 49 pages 3 → 1 (R-D1 and R-E2 removed;
one R-E1 remains); `set-b` 44 pages 3 → 2 (R-I1 removed; R-D1 and R-H1 remain);
`set-a` 116 pages 18 → 18; `case-USK23020107` 39 pages 4 → 4;
`case-USK23070155` 75 pages 9 → 9 (R-J6 unchanged); `blind i1-f01` 407 pages
0 → 0.

## 5. Planted recall re-run

The EV-5A recall harness was re-run for the two touched plant classes on the same
plants and identity controls:

* **C3 dead cross-reference** (R-D1): **12/12 caught by R-D1**, 0 missed,
  0 caught by another rule, 0 side-effect findings. The same 3 mutation sites
  were infeasible (`outside_region_diff`) as in EV-5A.
* **C5 duplicate extent with two values** (R-I1): **9/9 caught by R-I1**, 0
  missed, 0 caught by another rule, 0 side-effect findings.

No identity-control or side-effect finding was added by either change. The
R-D1 recall is preserved even though the placeholder admission was removed.

## 6. Gate suites

* Focused EV-9A suites: **54 passed** (references, synthetic-PDF body
  references, duplicate dimension, OCR documentary CR6 and CR5).
* Neighbour suites: **67 passed** (Phase 5H/5I guards, contract/report
  provenance, core Q7, adaptive analysis, dimension chain, review carry).
  Report suites: 30 passed. Phase 5H/5I registry guards: 49 passed.
* Python full gate `python -m pytest tests -q`: **3563 passed, 27 skipped,
  19 failed** (877 s). None of the 19 failures touches an EV-9A-changed module
  or test:
  * 16 are environment-only: the system interpreter spawns an isolated OCR
    worker without numpy, so 13 `test_construction_review_29_ocr_timeout.py`
    tests fail with `ModuleNotFoundError: numpy`, and 3
    `test_construction_review_27_raster_apparatus.py` tests fail on the
    unavailable raster stack. The same 43 tests pass under
    `.venv-ocr\Scripts\python.exe` (26.9 s), leaving only the two cases below.
  * 2 are the known historical Verkís fail-closed identity refusals
    (`test_real_drawing_verkis_regression.py`), unchanged by this slice.
  * 1 is a pre-existing stale assistant-intent count
    (`test_core_ai_6_context_assistant.py`, expects 17, committed source has 18
    after the EV-3D `findings.chain_member` intent); no EV-9A file is involved.
* Desktop: `npm run typecheck` passes; 147/147 layout contract checks, analysis,
  analysis-copy and assistant-context pass.
* Rust: 191 unit + 3 integration tests pass (1 ignored).
* Packaging: `workspace_paths`, `release_publish`, `qualification` and
  `toolchain` PowerShell guards pass.

No installed-application or native-GUI acceptance is claimed for this slice;
the UI/PDF wording was exercised read-only against a disposable after-run
database (both PDF kinds contain the R-D2 line; the contract carries the
coverage state and limitation).

## 7. Honest boundaries

* The R-I1 exclusion depends on a persisted plausible alternative extent that is
  a strict sub-interval and matches the other value at the declared scale. If
  the extractor did not persist that alternative, the member's collapsed extent
  is still indistinguishable from a changed duplicate value; the advisory
  inquiry remains. This is not a general chain-identity or physical-instance
  claim.
* The reference-label list is deliberately small and documented. An unknown or
  differently worded non-drawing label can still be misread as a reference; the
  fix is not a general semantic classifier.
* The R-D1 placeholder rule only applies to a cue after the token in the same
  sentence within 40 characters. Text split across distant runs or sentences is
  outside it.
* `R-D2` "could not check" is a coverage truthfulness statement, not a finding,
  not an engineering-gap claim and not evidence that OCR references are absent.
* The census is on disposable copies of the EV-7A/EV-8A roots; it is not an
  installed-application acceptance and not a new blind validation. The phase
  described 8 open + 4 sealed blind families, but the EV-8A intake log records
  the four empty slots (f09/f11/f14/f15) as unfilled and no sealed-family root
  or manifest exists; the census therefore covers the 12 available EV-8A roots
  and makes no sealed-set claim.

## 8. Verdict

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW
