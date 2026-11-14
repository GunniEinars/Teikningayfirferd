# EV-10B — Second intake, stage 2: acquisition and blind run

## 1. Phase and goal

Acquire the owner-approved fifteen-family intake-2 list within the authorised limits, characterise it from public counts only, run the unchanged production pipeline blind on every family, and report the counts for the OPEN families and the pooled sealed group.

## 2. Files changed

New:

- `snapshots/ev10/tools/ev10b_intake2.py` — acquisition, characterisation, pipeline, census, floor rule, overlap, quota, baseline and private-overlay tool. Reuses `snapshots/ev8/tools/ev8a_intake.py` by import; that file was not edited.
- `snapshots/ev10/tools/test_ev10b_intake2.py` — 21 synthetic/loopback tests: host allow-list, streamed cap, declared-oversize, off-site and same-site redirects, non-PDF signature, replacement order, count-only content rule, sealed floor, sealed output guard, privacy scan, and the produced artefacts.
- `snapshots/ev10/results_10b.json` — public counts, family codes, rule ids and class names only.
- `docs/deepseek/corpus/INTAKE2_MANIFEST.md` — counts-only per-family manifest.
- `docs/deepseek/reports/EV-10B.md` — this report.

Edited:

- `docs/deepseek/corpus/INTAKE2_SOURCES.md` — status note appended after the owner answer (counts only; no URLs).
- `docs/deepseek/QUEUE.md` — one status cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`).

Deliberately untouched: all production engine, bridge, desktop, Rust and packaging code; the schema; every rule, threshold and version string; the existing tests; `snapshots/ev8/tools/ev8a_intake.py`; the installed application and `%LOCALAPPDATA%\Teikningayfirferd`; the held-out family; `dist/`; existing `snapshots/` evidence. Raw PDFs live only under `C:\Users\goe\Build\drawing-corpus\intake-2\` and are not in the repository. Private data roots, overlays and the private manifest are under `%TEMP%\kilo\ev10b\`.

## 3. Behaviour

No product behaviour change. The unchanged application was run on new material; nothing in the UI, a rule, a threshold, a schema or a version changed.

### Acquisition

15/15 family codes obtained: **16 files, 177,922,439 bytes, 468 pages**. Limits: 15 families, 100 files, 2.5 GB total, 150 MB per file. Largest file 29,949,536 bytes. No replacement was used; every listed URL passed the count-only content rule. No unauthorised host was contacted; an off-host redirect would have been refused (unit-tested), and robots.txt was honoured.

One approved source path contains a literal space; the first transport attempt raised `InvalidURL`. The tool now percent-encodes the path for transport only, keeps the exact approved URL in the private manifest, and the final corpus was re-acquired from scratch after the fix (the discarded roots and manifest were deleted first). A second cleanup mistake briefly left a discarded file inside one family directory; the final corpus was re-acquired again after a proper directory wipe, and the family file counts below are the verified final state (one file per family, two for `i2-f10`).

### OPEN families (per family)

`draw` = drawing pages by the EV-8A title-label class; `text` = pages labelled `not_a_drawing`; `id` = pages with an extracted drawing number over drawing pages; `find` = current findings, rule id and count; `cov` = rule-evaluation pairs / clean-but-examined-zero / could-not-check; `fun` = EV-6A annotations / qualified chains; `s`/`MB` = the four pipeline stages' total seconds and maximum peak working set.

| Family | Hint (unverified) | Files | Pages (draw/text/large) | Bytes | id | find | cov | fun | s / MB |
|---|---|---|---|---|---|---|---|---|---|
| i2-f04 | gotur_veitur, götulýsing | 1 | 26 (26/0/26) | 6,313,299 | 1/26 | R-D1 1 | 234/0/3 | 11/0 | 13.4 / 203 |
| i2-f05 | arkitekt, lod | 1 | 18 (17/1/17) | 9,490,972 | 1/17 | R-D1 2 | 157/0/4 | 272/0 | 15.3 / 624 |
| i2-f06 | lod, gotur_veitur | 1 | 17 (17/0/17) | 3,511,227 | 0/17 | none | 147/0/3 | 55/0 | 4.8 / 124 |
| i2-f07 | lagnir | 1 | 1 (1/0/1) | 631,635 | 0/1 | none | 19/0/3 | 0/0 | 3.3 / 138 |
| i2-f10 | lagnir, loftraesting, rafmagn | 2 | 171 (164/7/165) | 35,761,111 | 0/164 | none | 1,383/0/3 | 776/0 | 67.9 / 480 |
| i2-f12 | burdarthol | 1 | 9 (9/0/9) | 2,382,051 | 9/9 | R-H1 2 | 91/0/3 | 65/0 | 3.8 / 193 |
| i2-f13 | us_mep, rafmagn, loftraesting, lagnir | 1 | 35 (31/4/35) | 8,543,602 | 31/31 | R-D1 5 | 395/0/3 | 747/0 | 21.6 / 349 |
| i2-f15 | us_mep, rafmagn, lagnir | 1 | 28 (28/0/28) | 16,773,455 | 27/28 | R-D1 5, R-I1 1 | 273/0/3 | 355/0 | 13.4 / 478 |
| **OPEN total** | 8 families, 9 files | | **305 (293/12/298)** | **83,407,352** | 69/293 | 16 (R-D1 13, R-H1 2, R-I1 1) | 2,699/0/25 | 2,281/0 | 143.5 |

All 16 OPEN findings are `inquiry` and `unreviewed`. Text-only-page findings: **5** (`R-D1` on `i2-f13`), contrary to step 4d's expected 0; the other OPEN families have 0. Five `R-D1` findings have at least one evidence page on a text-only page; the rule id is listed because it occurred.

### SEALED group (pooled only)

The pre-registered seal was `i2-f02`, `i2-f03`, `i2-f08`, `i2-f09`, `i2-f11`. The floor rule was then applied: the initial sealed set had 108 large pages, so `i2-f14` was added (120) and `i2-f01` was added (153). Final sealed set: **7 families, 7 files, 94,515,087 bytes, 163 pages (162 drawing / 1 text-only / 153 larger than A4), all native, 0 raster**. Page-size class counts (EV-8A labels, whose `A3` class is the 842×595 pt A4 size and whose series is offset by one from the ISO names): A0 49, A0+ 12, A1 81, A2 11, A3 10.

- Identity over drawing pages: **86/162** drawing numbers, 55 project numbers, 88 revisions, 4 titles, 86 title-block numbers.
- Findings: **3** (`R-D1` 1 inquiry, `R-E1` 1 warning, `R-H1` 1 inquiry), all `unreviewed`.
- Coverage: 1,435 pairs, 0 clean-but-examined-zero, 21 could-not-check.
- EV-6A funnel: 1,240 annotations, **0 qualified chains**; stages: not-a-linear-dimension 736, unit not-mm/unresolved 277, not corroborated 175, no usable extension-line pair 26, no resolved view 8, not in a qualified chain 18.
- Pipeline: 7/7 completed, 102.6 s total stage time, maximum peak working set 859 MB.
- Text-only-page findings: 0.

No per-family page, text, identifier, file name or finding of a sealed family is published beyond the allowed pages/files/bytes/text-raster/page-size-class/outcome counts; the guard test passes and `sealed_guard.clean` is true.

### Quota outcome (nominal, by the family's declared hint)

| Discipline hint | Target | Obtained | Satisfied |
|---|---|---|---|
| rafmagn | 3 | 5 (f08, f09, f10, f13, f15) | yes |
| lagnir / loftræsting | 3 | 6 (f07, f10, f11, f13, f14, f15) | yes |
| burðarþol | 2 | 1 (f12) | **no** |
| civil / landscape | 2 | 3 (f01, f05, f06) | yes |
| US imperial MEP | 2 | 3 (f13, f14, f15) | yes |

The counts are by the hint attached to the family code. Two of the five rafmagn-hint families (`i2-f08` 10 pages, `i2-f09` 1 page) and the lagnir-hint `i2-f07` (1 page) are very small; the substantively measurable open electrical/plumbing family is `i2-f10` (171 pages), which extracted no drawing number. Structural is short by one family.

### Largest defensible claim per hint

- **Rafmagn / lagnir / loftræsting:** the open Icelandic school set (`i2-f10`, 164 drawing pages) yielded **0** extracted drawing numbers and **0** findings; the two sealed Icelandic rafmagn sets are 11 pages pooled. The US MEP sets are identity-readable (58/59 drawing pages across f13/f15) and produced 11 inquiries. Defensible claim: identity extraction, not rule precision, is the binding constraint on the Icelandic service sets; no generalisation beyond these counts.
- **Burðarþol:** one family (9/9 identities, 2 `R-H1` inquiries); n=1, no generalisation.
- **Civil / landscape:** the three open A-series sets yielded 2/60 extracted drawing numbers and 3 `R-D1` inquiries; identity-based checks cannot be evaluated on them from these counts.
- **US imperial MEP:** 3 families (one sealed), 58/59 identities on the two open sets, 11 inquiries plus 1 `R-I1`; 5 of the `R-D1` findings sit on text-only pages of one set. No precision claim: no human adjudication was performed.
- **Overall:** 468 pages, 3,521 dimension annotations, **0 qualified chains**, 19 findings (16 open + 3 sealed), all unreviewed. The funnel is dominated by non-linear/unclassified numeric annotations and unit problems; this is consistent with EV-6A and EV-8A and is not new detector evidence.

## 4. Verified

- `python snapshots/ev10/tools/ev10b_intake2.py acquire` → `{"bytes": 177922439, "downloaded": 16, "errors": 0, "families": 15, "files": 16, "refused_or_gated": 0, "replacements_used": [], "skipped_existing": 0}`.
- `characterise` → 15 families, 468 pages, `privacy: {}`.
- `run` → `{"completed": 15, "failed": 0, "families": 15}`. All 16 files scanned, extracted, indexed and detected with `--native-dimension-comparison` (the ordinary full native rule pass; the optional visual/OCR step was not run). No OCR, no provider.
- `census` → sealed 7 / open 8; floor 153/150 large pages and 5/4 distinct projects, `met: true`; `sealed_guard: {"clean": true, "violations": []}`; `privacy: {}`.
- `manifest` → `INTAKE2_MANIFEST.md` written; counts only, no URLs/paths/file names (test-enforced).
- `overlays` → 8 OPEN families, 16 sampled findings, 78 private images under `%TEMP%\kilo\ev10b\`; index keys are OPEN only.
- `python -m pytest snapshots/ev10/tools/test_ev10b_intake2.py -q` → **21 passed**.
- Census determinism: two consecutive `census` runs produce byte-identical JSON after removing `generated_at`.
- Family-directory check: 15 family directories, one file each except `i2-f10` (2 files); no residue from discarded runs.
- Git scope: only the files listed in §2 (one modified status cell, one appended status note, five new files).

## 5. Not verified / limitations / assumptions

- **No human adjudication.** Neither the 19 findings nor the 3,521 dimension annotations were judged by a person. The private overlays are generated but not described or adjudicated here. This is not a precision or recall measurement of the real drawings.
- **Count-only content gate read literally as a conjunction.** The phase says "fewer than 50 % of its pages larger than A4 **and** fewer than 3 pages in total"; the tool refuses only when both hold (plus unreadable). Under this reading no listed file is refused and no replacement is used. A disjunctive reading would have refused the 1-page `i2-f07`/`i2-f09` files and the 10-page all-A4 `i2-f08` file and consumed A2/A9/A7. The ambiguity is material and should be settled by the reviewer before the next intake. The gate was not widened beyond the written wording.
- **Drawing page / text-only page** is the EV-8A fixed keyword label on the first 120 native characters (`not_a_drawing` = text-only), not a human page-role judgement. Pages with little text or rotated title blocks can be mislabelled; the label is explicitly unverified.
- **Identity rates** use `drawing_identities` and `titleblock_fields` over the drawing-page set. `identity_all_pages` is also published for the EV-8A all-page definition. The intake-1 and known-family baselines from `results_8a.json` are all-page pools, so they are not directly comparable to the drawing-page rates.
- **Baseline premise mismatch.** The phase says "the 10 known families"; the stored `results_8a.json` `baseline_known_families` block contains **21** families (643 pages). The report uses the stored 21-family pool and, separately, the 8 open intake-1 families. No baseline was recomputed from the underlying roots.
- **One project per family is not fully satisfied by extracted identifiers.** Three pairs share extracted sheet numbers (`i2-f01`/`i2-f02`, `i2-f01`/`i2-f03`, `i2-f13`/`i2-f14`); no pair shares an extracted project number. The phase's own rule therefore reduces the sealed set to 5 distinct projects among 7 families and makes the 15 families fewer than 15 independent projects. The "probable same-project" pairs are disclosed as counts only; no values were printed.
- **Sealed floor is post-hoc.** The pre-registered rule fired and added `i2-f14` and `i2-f01`; both are now pooled. Per-family metrics for them are not published beyond the allowed counts. The floor's distinct-project count trusts extracted identifiers and counts a family with no extracted identifiers as its own project.
- **Small families.** `i2-f07` (1 page), `i2-f09` (1 page) and `i2-f08` (10 pages, 0 larger than A4) are accepted under the literal count rule but contribute little or nothing to the sealed floor; `i2-f08` contributes 0 large pages.
- **No OCR inference, no provider, no native GUI.** The pipeline is the ordinary native path. Raster-only pages are counted, not read. No installer was built or run.
- **Private overlays** are under `%TEMP%\kilo\ev10b\` and are not evidence of correctness; they are for the reviewer's eye.

## 6. Engineering-claim audit

| Statement in this report | Stored evidence |
|---|---|
| 15 families / 16 files / 177,922,439 bytes / 468 pages | private manifest (URLs, sizes, SHA-256) + EV-8A characterisation counts; public totals in `results_10b.json` |
| Identity 69/293 open, 86/162 sealed | `drawing_identities` (`normalized_identifier`, `titleblock_identifier`, `drawing_title`, `revision_issue`) and `titleblock_fields` (`project_number`/`project_no`) over the EV-8A drawing-page set |
| 16 open + 3 sealed findings | `findings` of the current detection (`last_seen_detection_id`), `by_rule` / `by_severity` / `by_review_status` |
| 0 clean-but-examined-zero; 25 + 21 could-not-check | `rule_evaluations` of the current detection (`outcome`, `records_examined`) |
| 2,281 open + 1,240 sealed annotations; 0 chains | `dimension_annotations` through the EV-6A helpers |
| 5 text-only-page findings (`R-D1`, `i2-f13`) | `finding_evidence.page_uid` intersected with pages whose EV-8A label is `not_a_drawing` |
| 3 non-zero overlap pairs; 5 distinct sealed projects | extracted `drawing_identities.normalized_identifier` and `titleblock_fields` project values, compared as counts only |
| 153 sealed large pages; floor met | page rectangles of the acquired sealed PDFs (counts only) |
| Pipeline 15/15 completed, times and peak memory | bridge exit codes and Windows peak-working-set sampling in the private run state |
| No per-family sealed leak | `sealed_public_violations` guard and `sealed_guard.clean` in `results_10b.json` |

No user-visible claim, defect claim, correspondence claim, level claim or dimension claim is made. These are corpus and pipeline counts only.

## 7. Documentation updated

- `docs/deepseek/corpus/INTAKE2_MANIFEST.md` (new; counts-only manifest).
- `docs/deepseek/corpus/INTAKE2_SOURCES.md` (appended "Status after EV-10B acquisition and blind run").
- `docs/deepseek/reports/EV-10B.md` (this report).
- `docs/deepseek/QUEUE.md` (one status cell).
- `AGENTS.md`, `CHANGELOG.md` and `TESTING.md` were not changed: the phase changes no production behaviour, rule, threshold, schema or version, and its allowed-file list does not include them.

## 8. Version/schema changes and pinned tests updated

None. Schema v18, `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, `COVERAGE_VERSION`, `CONTRACT_VERSION`, `REPORT_VERSION` and `ASSISTANT_VERSION` are unchanged. No pinned version assertion was touched. The only test change is the new EV-10B test file.

## 9. Observations and risks

- **Identity extraction is the dominant gap on the open Icelandic sets.** `i2-f10` (171 pages, 164 drawing pages, the largest open family) yielded 0 drawing numbers, 0 titles and 0 project numbers; `i2-f06` 0/17, `i2-f07` 0/1, `i2-f04` 1/26, `i2-f05` 1/17. This is consistent with the title-block baseline in EV-9B; the largest recoverable gap here is identity extraction, not rule precision. No reader was built or tuned in this phase.
- **The US MEP sets behave differently:** `i2-f13` 31/31 and `i2-f15` 27/28 drawing numbers, 30 and 12 revisions. Their 11 `R-D1` inquiries include 5 on text-only pages of `i2-f13`; step 4d expected 0. This may be a reference/index page inside the plan set; it is not adjudicated. It is a concrete measurement for the reviewer.
- **0 qualified chains in 468 pages, 3,521 annotations.** The funnel is dominated by `not_a_linear_dimension` (869 open + 736 sealed), `not_corroborated` (491 + 175) and unit issues (412 + 277). This reproduces the EV-6A/EV-8A picture on a new corpus; it is not evidence for or against a detector.
- **The corpus is not fully independent.** The three non-zero overlap pairs mean `i2-f01`/`i2-f02`/`i2-f03` look like the same project family and `i2-f13`/`i2-f14` share common sheet numbers. The sealed set is 7 families but 5 distinct projects. The blind promotion test (EV-9C) must use the distinct-project count, not the family count.
- **The floor rule consumed two open codes.** The reviewer may want to pre-draw the floor on a larger pool next time; sealing after the run is what the phase ordered and was applied, but it reduced the open set from 10 to 8.
- **Transport defect found and fixed.** An approved URL contains a literal space; `urllib` raised `InvalidURL` until the tool encoded the path at transport time. The first corpus was discarded and re-acquired after the fix, then discarded again after a cleanup mistake left a stale file; the final corpus was verified file-by-file. This is a tool defect, not a source failure.
- **`i2-f08` is 10 pages and none larger than A4.** Under the literal conjunction it is accepted; under a disjunctive reading it would have been refused. It contributes 0 large pages to the sealed floor. If the reviewer intended "reject any mostly-A4 file", the wording should say "or".
- **No commit/push/tag.** The working tree changes are the files in §2; the raw corpus is outside the repository.

## 10. Confirmation

No production data was opened, modified or migrated. The held-out family `case-USK23080234` was not indexed, opened or counted. The only network traffic was the authorised HEAD/GET/robots requests to the allowed hosts; no provider, cloud inference, OCR inference, login, registration or directory crawling occurred. No installer was built, run or installed. Nothing was committed, pushed or tagged. No other queue entry was started. Raw PDFs remain outside the repository; private manifests and overlays remain under `%TEMP%\kilo\ev10b\`.

VERDICT: PASS WITH DEFECTS (the phase's "10 known families" premise is 21 in the stored baseline; the literal count-only content gate admits a 10-page all-A4 family and two 1-page families, so the sealed floor and quota are small-family-sensitive; three families share extracted sheet numbers, so the corpus has fewer than 15 distinct projects; five R-D1 findings sit on text-only pages of one open family, contrary to step 4d's expected 0). self-acceptance only, not independent review.
