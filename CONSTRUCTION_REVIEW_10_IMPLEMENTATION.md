# CONSTRUCTION REVIEW-10 — Implementation

**Date:** 2026-11-09
**Status:** Implemented in source, uncommitted, unreleased, not independently
reviewed. This is the implementer's record, not certification.

## 1. What was added

One bounded production capability:

**R-J3 — a printed door/window type referenced on an architectural plan/elevation
must be defined by the project's door/window schedule.**

It is a **type-level, value-independent documentary coordination** check. It
creates no comparison of measured values, no physical-instance identity and no
confirmed defect.

### New module

`bim_review_engine/bim_engine/opening_schedule.py`
(`OPENING_SCHEDULE_VERSION = "1.0.0"`, `OPENING_SCHEDULE_RULE_ID = "R-J3"`).

It contains:

- `detect_opening_schedule(db, run_id)` — reads the already-persisted native
  `text_spans` and `drawing_identities` rows and returns an
  `OpeningScheduleResult`;
- `candidate_pages(db, run_id)` — the adaptive planner's advisory candidate set;
- `summarise_for_coverage(db, run_id)` — projects the latest persisted R-J3
  evaluation into the review contract;
- `OpeningScheduleCoverage(Rule)` — the deterministic rule.

### Admission gates

**Schedule page**

- the folded printed title names a door/window schedule
  (`HURÐA OG GLUGGATEIKNING`, `GLUGGATEIKNING`, `DYRASKÝRSLA`, `DOOR/WINDOW
  SCHEDULE`, …); the cue may come from `drawing_title` or `drawing_type`;
- it prints at least **two distinct** `H`/`G` type marks;
- it has a printed drawing number (`full_identifier`) and the identity is not
  filename-only.

**Occurrence page**

- it is not itself a schedule page;
- it prints at least one `H`/`G` type mark;
- its printed title is an architectural view (`GRUNNMYND`, `ÚTLIT`, `GATMÁL`,
  `SNEIÐING`, `DEILI`, plan/elevation/section/detail/floor);
- it is not a plumbing/electrical/ventilation/heating sheet (title or
  discipline);
- it has a printed drawing number that is not filename-only;
- it shares the schedule's drawing-number series (`13-16` → `13`).

**Correspondence**

- a referenced mark is looked up in the union of definitions for its series;
- a mark whose family (door `H` or window `G`) has no schedule in the series is
  excluded as `opening_type_family_not_scheduled` (a limitation, not a finding);
- when a printed title-block project number exists on both the schedule and the
  occurrence, they must match. A folder that mixes two projects sharing one
  drawing-number series therefore cannot cross-associate
  (`different_printed_project`). When neither side prints a project number, the
  drawing series is the only scope (the real architectural set does not print a
  mapped project-number field).

### Determinism and safety

- The printed value is **never** used to select, pair or define a subject.
- No OCR path: only native `text_spans`.
- No provider, VLM, network or scheduler.
- A repeated mark is a repeated type use; it is never presented as a unique
  physical door/window.
- `physical_instance_identity=false` and
  `printed_value_used_for_identity=false` are recorded on every finding.
- Findings are advisory `inquiry` severity with `strong_candidate` confidence
  (the printed mark and schedule are native facts; the convention is recorded as
  uncertainty).
- Stable identity: fingerprint = series + mark + occurrence page + mark bbox;
  group key = rule + series + mark. Repeated detection upserts, never duplicates.

## 2. Integration points

| File | Change |
|---|---|
| `constants.py` | `CAT_OPENING_SCHEDULE="opening_schedule_consistency"`; added to `CATEGORIES`; `RULE_SET_VERSION` 3.8.0 |
| `opening_schedule.py` | new module and rule |
| `rules.py` | imports and registers `OpeningScheduleCoverage` in `ALL_RULES` |
| `adaptive_analysis.py` | `CHECK_REGISTRY` entry; `candidate_pages` selection; `pages_selected_for_opening_schedule_check`; the plan is advisory only |
| `analysis_coverage.py` | additive `opening_schedule_coverage` block, defaults, `to_dict`, limitations, `COVERAGE_VERSION` 1.16.0 |
| `review_contract.py` | the new block is exposed through `analysis_coverage`; `CONTRACT_VERSION` 1.48.0 |
| `report_pdf.py` | an opening-schedule coverage sentence in both management and detailed reports; `REPORT_VERSION` 1.5.22 |
| `review_assistant.py` | `opening_schedule` facts and narration; `ASSISTANT_VERSION` 1.3.10 |
| `bulk_review.py` | the category is classified as documentary; the stored `group_key` already groups occurrences |
| `desktop/src/types.ts` | `OpeningScheduleCoverage` type and `opening_schedule_coverage` field |
| `desktop/src/views/nidurstodur.ts` | coverage detail rows (schedules, types, checks, consistent, missing, excluded) |
| `desktop/src/i18n.ts` | Icelandic labels for the new rows |

No schema migration. `INDEX_RULE_VERSION` is unchanged because the rule consumes
already-persisted native spans and identities; a re-index is not required for a
run that is already indexed under 2.9.12.

## 3. Behaviour

### Correct correspondence, defined mark

The schedule defines the mark; each occurrence is counted as a completed,
consistent check. No finding. Coverage status `completed`.

### Correct correspondence, undefined mark

One advisory inquiry per occurrence, grouped by `(series, mark)` in the CR9
distinct-issue projection. The comparison payload records the schedule drawing,
the occurrence drawing, the defined mark set and the authority. It explicitly
records that no physical instance and no printed value identity is claimed.

### Incorrect correspondence

- a plumbing legend `G1..G8` is excluded by the view/discipline/series gates;
- a different drawing series cannot borrow the schedule;
- a page without a printed drawing number or with a filename-only identity is
  refused;
- a single-mark "schedule" detail is not a schedule;
- a door mark in a project whose schedule defines only windows is not flagged.

### Missing evidence

No schedule, no architectural-use marks, or no printed identity → the check is
not applicable or partial, never a clean pass and never a fabricated finding.

## 4. Reviewer evidence

Every finding stores:

- the occurrence drawing identity and the exact printed mark bbox;
- the schedule drawing identity and the defined type list;
- the drawing series and family;
- explicit `physical_instance_identity=false` and
  `printed_value_used_for_identity=false`;
- the method version.

The occurrence is linked as `target` and the schedule as `source`, so the
existing Review evidence panes and PDF markers work unchanged.

## 5. Tests

`bim_review_engine/tests/_construction_review_10_fixture.py` writes real
PyMuPDF drawings (schedule, plan, elevation-style view, plumbing legend) and
drives them through `extract -> index -> detect`.

`bim_review_engine/tests/test_construction_review_10_opening_schedule.py`
covers 14 production-path tests plus an opt-in real-corpus test
(`BIM_REAL_CR10_ROOT`). See `CONSTRUCTION_REVIEW_10_REAL_WORLD_EVALUATION.md`
and `CONSTRUCTION_REVIEW_10_ACCEPTANCE.md`.

## 6. Deliberate limitations

1. Only the Icelandic `H` (door) / `G` (window) type convention is admitted.
   `D`/`V`/`W` are refused until independently qualified (CR8 found `D`/`V` to be
   detail/view identifiers in the available material).
2. Schedule dimensions are recorded as reviewer evidence only and **not**
   compared, because the schedule states clear/fabricated sizes while
   plans/elevations may state rough/structural openings.
3. The check requires a printed drawing number and a matching drawing series; a
   producer that omits either yields a truthful refusal, not a guess.
4. The check is a **type-designation coverage** check. It cannot prove a design
   defect and cannot prove a missing physical opening.
5. Cross-schedule conflict (the same type defined twice with different stated
   sizes) is not implemented in this slice because the only real schedule is a
   single sheet and reliable multi-sheet table parsing is not yet established.
6. A raster-only architectural set with OCR type marks is not covered (OCR text
   is deliberately not admitted to this check).
7. When neither the schedule nor a page prints a project number, the drawing
   series is the only scope. A structural plan in the same series and titled
   `GRUNNMYND` that coincidentally uses an `H`/`G` token (for example a grid
   reference) could inflate the occurrence counts, and an undefined token could
   be raised as an advisory. This remains an advisory inquiry, never a confirmed
   defect.
