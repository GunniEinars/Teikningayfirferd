# EV-9C-H — sealed promotion test of the guard reader: protocol

**Registered 2026-11-14, before any sealed page was rendered, labelled or scored.**
This file is committed before the first render. Any later change is an amendment and
must be added under "Amendments" with its reason; nothing above that heading is edited.

## What is tested

The narrowed guard reader: `bim_engine/titleblock_shadow.py`, `read_document(..., mode="guard")`
with the default `GuardOptions()`, `TITLEBLOCK_SHADOW_VERSION` **1.2.2**, whole-file context
(DEV tool `tools/titleblock_shadow.py --mode guard`, default variant `engine_constants_only`).

* Frozen reader commit: `d8e15490ff68b128c9212bf669789a54218fe9fe` (the parent of the commit that
  adds this file). The run is made from a clean tree whose reader module, tool and tests are
  byte-identical to that commit. The change was independently reviewed before the freeze.
* Dev guard output on the 101 dev pages must still hash to
  `9f9748acd196c9f1695cbfd8d6e6d40c0a04dfd8b50f7e2c9eb4717ccca370ad` immediately before the run.

The guard emits the engine's own sheet number or nothing; the engine's title and revision
verbatim; the engine's project when project-shaped, else the shadow-read project, else nothing.

## Data

* Sample: the 66 drawn sealed pages, private map `truth\sealed\sealed_pages.tsv`, sha256
  `2a4195fb29aa09fdd45949f7533839237c2ce76ed32a595ac41c4e8f72d6a0e5`
  (families i1-f02 8, i1-f04 2, i1-f05 6, i1-f06 3, i2-f01 8, i2-f02 8, i2-f03 8, i2-f08 6,
  i2-f09 1, i2-f11 8, i2-f14 8).
* Private tools, written before any page was opened (sha256):
  `render_sealed.py` `5d341c2e4199fe67b5feb6c22ca3056208f371ded8155bb9c7a2b492fd410fd6`,
  `gonogo_sealed.py` `5197f1af51bba899a482246dc544159a52ee2e4a126e36abf6d249ef93181d59`,
  `score_sealed.py` `f544e6cc364785fb78a9a893d1828c5469e42fbd3c64db658cbc873444f6499f`.
* A *file* is one source PDF (`data_dir`, `file_index` of the map). Scoring is per file because
  the constant rule is all-or-nothing per file. Counts only leave the private directory.

## Order (fixed)

1. **Go/no-go** (`gonogo_sealed.py`): pooled integers only, whole-file context, no label or
   baseline file read. It prints how many sampled files have any engine number rejected and on
   how many sampled pages the guard's number or project differs from the engine's.
   * If the guard differs from the engine on **zero** sampled pages (number and project), the
     guard is a no-op on the sample: no harm is possible, no page is rendered, the seal is
     **not** spent, and the result is recorded as "no-op on sealed sample". Wiring (EV-9F) is
     then authorised on the dev and holdout evidence alone, and the documentation must say that
     no benefit was shown on unseen data beyond the spent holdout.
   * Otherwise continue. The seal is spent from step 2 onwards.
2. **Render** all 66 pages (`render_sealed.py`: full page and four corner crops).
3. **Label**, blind: two independent labellers who see only the renders (no engine value, no
   baseline, no reader output, no page text dump) each record `truth_number`,
   `truth_project`, `truth_is_drawing` per page, as value / `ABSENT` / `UNREADABLE`, using the
   EV-9B conventions (number = the sheet's own drawing number as printed in the title block;
   project = job / verknúmer, the tender number only when no job number is printed).
   Disagreements are resolved by the reviewer from the renders only, before any tool output is
   opened; an unresolved field is `UNREADABLE` (unscored). Label presence may be checked
   against persisted `text_spans` (never against rendered-page text).
4. The final label file is hashed and the hash committed **before** `baseline_sealed.tsv` is
   opened or the reader is run on the sample.
5. **Run once** from a clean tree at the frozen commit; confirm the engine values the tool reads
   equal `baseline_sealed.tsv` on all 66 pages.
6. **Score once** with `score_sealed.py` (field states from the frozen EV-9B scorer, imported
   unchanged). The sealed families are then spent for title-block work.

## Conditions (formulas of baseline counts; no free thresholds)

Scored on pages labelled as drawings, per field, as conversions baseline -> guard.

**NUMBER component — PASS needs all of:**

* **N1** in every file, guard `correct` = baseline `correct`
  (`correct->silent` = 0 and `correct->wrong` = 0);
* **N2** `silent->wrong` = 0;
* **T** title and revision byte-identical to the engine on all 66 pages;
* **ND** no number on a non-drawing page where the engine emitted none.

**PROJECT component — PASS needs all of:**

* **P1** `correct->silent` = 0 and `correct->wrong` = 0;
* **P2** `silent->wrong` = 0 and `ok_absent->false_positive` = 0;
* **ND** no project on a non-drawing page where the engine emitted none.

Feasibility (from the reader's construction, no sealed data): N2, T and ND-number cannot fail
unless the implementation is broken (the guard emits the engine number or nothing and copies
title/revision); N1, P1 and P2 can genuinely fail. A baseline-wrong value that stays wrong does
not count against the guard.

Reported, not a pass condition (benefit): number `wrong->silent`, project `silent->correct`,
project `wrong->silent` + `false_positive->ok_absent`; and the unchanged engine's own
correct / wrong / silent counts on this unseen sample.

## What each outcome authorises (decided now)

| Outcome | Consequence |
|---|---|
| NUMBER PASS | The number guard may be wired into production (EV-9F). Its value is then judged by the findings census (false duplicate-sheet / convention findings removed, true ones kept) and honest `identity_low` coverage, not by field counts. |
| NUMBER PASS with `wrong->silent` = 0 | Same authorisation (the test is a no-harm test); the documentation must state that the sealed sample showed no benefit and that benefit rests on dev (17) and the spent holdout (3 of 4). |
| NUMBER FAIL | The number guard is not wired in this form. No rule is tuned on the sealed pages; a revised rule needs new unseen data (owner-supplied sets or a new authorised intake). |
| PROJECT PASS | Project recovery may be wired with the number guard or alone. |
| PROJECT FAIL | Project recovery is not wired. |

The two components are judged independently. A PASS is never described as validation of
sheet-number *recall*: the guard cannot add a number.

## Disputes

After scoring, a page that produces a failing conversion may be re-read once by a fresh blind
labeller who sees only that page's renders. If that reading disagrees with the recorded label,
the reviewer adjudicates from the renders, logs the page ordinal, the reason and the effect on
the verdict under "Amendments", and reports both the original and the amended verdict. No
other relabelling is allowed after the reader output is opened.

## Roles and honesty

The author of the 1.2.2 change is also the reviewer who runs this test; the labels are therefore
made by two independent blind labellers, not by the author. The sample was drawn before the
1.2.2 change; quotas were chosen from per-family page counts only. Dev is regression data; the
46 holdout pages are spent and are not used here.

## Run record

* Frozen reader commit `d8e15490ff68b128c9212bf669789a54218fe9fe`; protocol commit `50a88fb`.
* Go/no-go (pooled, whole-file, version 1.2.2): 66 sampled pages in 12 files read; the guard rejects an engine number in 1 sampled file (48 engine numbers over all its pages); number differs from the engine on 8 sampled pages and project on 19. Decision: continue; the seal is spent.
* Rendered 66 of 66 pages. Two independent blind passes (four labeller sessions, renders only) labelled all 66 pages; the passes agree on every field of every page under the frozen EV-9B normalisation (0 disagreements, 0 adjudications).
* Final label file sha256 `a76b41f5229aee302e00d84e815ad82af9c4a882c6946f8e39c487cee657c993` (66 rows), committed here before `baseline_sealed.tsv` was opened and before the reader was run on the sample.


## Amendments

(none)
## Result (2026-11-14, scored once)

Sealed sample, 66 pages / 12 files / 60 drawing pages, scored once at frozen commit d8e1549 (dev hash 9f9748ac... re-checked; the tool's engine values equal `baseline_sealed.tsv`; title and revision identical on 66 of 66). **NUMBER: PASS** - unchanged engine 23 correct / 10 wrong / 25 silent / 2 unscored; guard 23 correct / 2 wrong / 33 silent (8 wrong->silent, all in one file; 0 correct lost in any file; 0 new wrong). **PROJECT: FAIL** - engine 9 correct / 11 wrong / 29 silent; guard 16 correct / 1 wrong / 32 silent (6 silent->correct, 2 wrong->correct, 9 wrong->silent, but 1 correct->silent (P1) and 1 silent->wrong (P2)). Counts: `snapshots/ev11/results_9ch_sealed.json`.

Consequences, exactly as registered: the **number guard may be wired** into production (EV-9F) and is then judged by the findings census; **project recovery is not wired** (it removed 9 wrong projects and added 8 correct ones on this sample, but it lost one correct project and produced one new wrong one, and the bar was zero of each). The dispute re-read was not invoked: both blind passes already agreed on the two failing pages. The sealed families are spent for title-block work; no rule may be tuned on these pages. Honest reading of the engine itself on unseen offices: the sheet number is right on 23 of 58 scored drawing pages (40 %), wrong on 10 and silent on 25, so sheet-number recall, not only the constant defect, limits the cross-sheet rules on unfamiliar title blocks.
