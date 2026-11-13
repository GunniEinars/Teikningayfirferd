# EV-6B — Private annotated crops for reviewer adjudication

## 1. Phase and goal

Produce, read-only and without judging, 84 private annotated PNG crops of three EV-6A
populations (24 tick/arrow-terminated readings, 40 contradicted readings, 20
`unclassified_numeric_annotation` rows) plus a private index, so the reviewer can decide by
eye whether persisted selected boundaries are the real extension lines, what a
`contradicted` reading is, and whether the unclassified numeric rows are dimensions at all.

## 2. Files changed and files deliberately left untouched

Changed (all new except the queue cell):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev6b_overlay_samples.py` | New evidence tool. Reads the EV-0A disposable roots with `mode=ro`, recomputes the EV-6A populations with the same helpers, selects the three stratified samples deterministically, runs the required frame guard, renders one annotated PNG per sample with PyMuPDF, and writes counts only to the published file. One subcommand, `samples`. |
| `snapshots/ev1/tools/test_ev6b_overlay_samples.py` | New unit tests (9) on synthetic PDFs: known-box guard pass, shifted-frame failure, rotated-frame class, render clip in the display frame, multi-digit-group annotations, deterministic one-per-view sampling, crop cap/containment, overlay produced and non-blank, group C without geometry, published-file privacy/reconciliation. |
| `snapshots/ev1/results_6b.json` | Published result: per group the stratum sizes, sampled counts, per-family counts, `frame_ok`/`frame_failed` and image count. Privacy scan: 21 strings, 0 suspicious, 0 percent figures, 0 file-like, 0 numeric-only, 0 dimension-like, 0 too-long. |
| `docs/deepseek/QUEUE.md` | EV-6B `Status` cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`). |

Private artefacts: `%TEMP%\kilo\ev6b\index.json` (84 sample records: group, family,
sub-bucket, image path, page location and view, text box, orientation, terminator class,
declared/implied denominator, ratio, corroboration status) and
`%TEMP%\kilo\ev6b\images\*.png` (84 images). The index was read back only to count records
and check frame status/uniqueness; the images were opened only by PyMuPDF to measure a
pixel-ink non-blank fraction. Native words were compared with the annotation's digits in
memory by the frame guard; no drawing content was printed or described in this report.

Deliberately untouched: every production Python/Rust/TypeScript source and test; schema
(v18); rule, chain, duplicate, contract, coverage, report and assistant versions; provider,
OCR and VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`
and every other document; existing EV evidence and tools (imported read-only); `dist/`; the
installed 0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB; the
held-out family (not copied, indexed, opened, counted or named).

## 3. Behaviour

None: evidence production only. No user sees anything new and no product judgement is made.

**Group A** — `no_usable_extension_line_pair.arrow_only_no_extension_line`, population 1,753.

| Stratum (family) | Population | Sampled |
|---|---:|---:|
| bench-wcu | 79 | 5 |
| case-USK23020107 | 5 | 4 |
| case-USK23050295 | 1 | 1 |
| case-USK23070155 | 212 | 5 |
| case-USK24030047 | 1 | 1 |
| set-a | 150 | 4 |
| set-b | 1,305 | 4 |
| **Total** | **1,753** | **24** |

**Group B** — `not_corroborated` with persisted status `contradicted`, population 310.

| Stratum (family \| sub-bucket) | Population | Sampled |
|---|---:|---:|
| bench-wcu \| agrees_at_declared_not_independently_established | 1 | 1 |
| bench-wcu \| agrees_at_none | 32 | 5 |
| bench-wcu \| view_mixed | 48 | 5 |
| case-USK23070155 \| agrees_at_none | 4 | 3 |
| case-USK23070155 \| view_mixed | 18 | 2 |
| case-USK24020089 \| agrees_at_another_declaration | 9 | 1 |
| case-USK24030047 \| agrees_at_none | 1 | 1 |
| set-a \| agrees_at_another_declaration | 31 | 5 |
| set-a \| agrees_at_none | 2 | 2 |
| set-a \| view_mixed | 70 | 4 |
| set-b \| agrees_at_another_declaration | 10 | 3 |
| set-b \| agrees_at_none | 19 | 4 |
| set-b \| view_mixed | 65 | 4 |
| **Total** | **310** | **40** |

**Group C** — `not_a_linear_dimension.unclassified_numeric_annotation`, population 2,166 in
views with a key; 127 rows with no view key are excluded (2,166 + 127 = 2,293, EV-6A S1).

| Stratum (family \| view size) | Population | Sampled |
|---|---:|---:|
| bench-wcu \| over_10 | 158 | 2 |
| bench-wcu \| ten_or_fewer | 22 | 2 |
| case-USK23020107 \| over_10 | 69 | 2 |
| case-USK23020107 \| ten_or_fewer | 10 | 2 |
| case-USK23050295 \| ten_or_fewer | 1 | 1 |
| case-USK23070155 \| over_10 | 1,438 | 2 |
| case-USK23070155 \| ten_or_fewer | 20 | 1 |
| case-USK23100364 \| ten_or_fewer | 14 | 1 |
| case-USK24020089 \| over_10 | 35 | 1 |
| case-USK24030047 \| over_10 | 7 | 1 |
| case-USK24030047 \| ten_or_fewer | 10 | 1 |
| set-a \| over_10 | 90 | 1 |
| set-a \| ten_or_fewer | 131 | 1 |
| set-b \| over_10 | 142 | 1 |
| set-b \| ten_or_fewer | 19 | 1 |
| **Total** | **2,166** | **20** |

Over_10 sampled 10, ten_or_fewer sampled 10.

**Frame table**

| Group | Requested | Sampled | `frame_ok` | `frame_failed` | Images |
|---|---:|---:|---:|---:|---:|
| A | 24 | 24 | 24 | 0 | 24 |
| B | 40 | 40 | 40 | 0 | 40 |
| C | 20 | 20 | 20 | 0 | 20 |
| **Total** | **84** | **84** | **84** | **0** | **84** |

No group needed the 5 % stop; there are no failure classes to report.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Sample production | `python snapshots\ev1\tools\ev6b_overlay_samples.py samples --inventory snapshots\ev0\inventory.json --temp-root %TEMP%\kilo\ev6b --out snapshots\ev1\results_6b.json` | A 1,753 / 24, B 310 / 40, C 2,166 / 20 (+127 no-view); 84 images; frame 84 ok / 0 failed; privacy 21 strings, 0 suspicious |
| Unit tests | `python -m pytest snapshots\ev1\tools\test_ev6b_overlay_samples.py -q` | 9 passed |
| Determinism | second identical run, payload compared ignoring `generated_at` | identical: true |
| Images | PyMuPDF reopened all 84 PNGs | 84 files; 0 below 0.2 % ink; minimum 2.86 % on the annotated image; every raw crop passed the tool's non-blank floor |
| Private index | `%TEMP%\kilo\ev6b\index.json` | 84 records, 84 `frame_ok`; unique views per group: A true, B true, C true; unique pages: A 24/24, B 37/40 (3 pages reused through a different view), C 20/20 |
| Population reconciliation | published file vs EV-6A report | A 1,753, B 310, C 2,166 + 127; stage/sub-reason names identical |
| EV-6A locator frame check | read-only sweep of the 20 private EV-6A locator boxes | 20/20 boxes contain native text in the persisted frame; rotations 90/270 present in 3 families; non-zero CropBox origin present in 2 families; 0 frame failures |
| Scope | `git status --short` | only `docs/deepseek/QUEUE.md` modified; `results_6b.json`, the tool and the test are the only new files |

## 5. Not verified / limitations / assumptions

- No human opened, viewed or adjudicated any image in this session. The images are the
  evidence for the reviewer; this phase deliberately draws no conclusion from them. The
  only programmatic image read was a pixel-ink non-blank check.
- **EV-6A blank crop.** The persisted boxes are not empty: all 20 EV-6A locator boxes
  resolve to native text at the stored box in the persisted unrotated CropBox frame. The
  cause class is therefore render-side frame handling, not a bad persisted box: a viewer
  that treats the stored box as display coordinates gets an empty region on a `/Rotate`
  90/270 page, and a viewer that ignores a non-zero CropBox origin gets an offset region.
  Both classes occur among the 20 locator records (rotation in 3 families, non-zero origin
  in 2 families); the exact record the reviewer saw cannot be identified without their
  viewer. This tool applies the stored→display transform and the CropBox origin and
  produced 84/84 non-blank crops. The stale EV-0A inventory `source_root` resolves none of
  the pages of three families, while the run's persisted `source_root` resolves all; a
  viewer using the inventory root would find no file rather than a blank crop.
- The frame guard proves that native text containing the annotation's digits exists at the
  persisted box. It does not prove the selected extent is correct; adjudicating that is
  the reviewer's task.
- Sampling is deterministic and stratified but small and non-blind (the populations were
  already characterised in EV-6A). It is not a statistical sample of the families.
- Group B cannot reach 10 samples for every family under "never two samples from one
  view": `case-USK23070155` has 22 contradicted readings in 5 views and
  `case-USK24020089` has 9 readings in 1 view, so 5 and 1 are their available maxima. The
  three large families received 11 each; the small ones received their available views.
- Within a group, a page may appear twice only through two different views (3 such pairs in
  group B). No view appears twice in any group.
- Crops are capped at 700 pt per side by the phase. A boundary farther than the cap from
  the text box is outside the image; the text box is always inside.
- Group C has no persisted geometry, so its images carry only the annotation text box; the
  overlay lines are present only where the row persisted them.
- The images and index are private under `%TEMP%\kilo\ev6b\` and are not in the repository.
  They contain drawing content; none of it was printed or described in this report.
- The frame guard's digit comparison is digits-only. An initial literal-substring version
  rejected 8 of 84 samples whose single annotation carries several digit groups with
  separators; the digits-only form still requires every digit of the annotation, and it
  brought all groups to 84/84. This was a guard implementation correction, not a relaxation
  of the frame requirement.

## 6. Engineering-claim audit

None: this phase makes no user-visible or report statement inside the product. Every
published number rests on stored evidence:

| Claim | Stored evidence |
|---|---|
| Population sizes 1,753 / 310 / 2,166 (+127) | the EV-6A stage/sub-reason assignment recomputed from `dimension_annotations` rows (the same `ev6a` helpers), `evidence_json.measurement_corroboration.status`, and the persisted view key |
| Stratum populations | family code, persisted sub-reason, persisted view key and per-view annotation count |
| Sampled counts | the deterministic selection over those persisted candidates |
| `frame_ok` 84 | native words from the source PDF at the persisted `text_bbox` in the persisted CropBox frame, containing the annotation's digits |
| Images 84 | one written PNG per framed sample; each raw crop above the non-blank floor |
| No "what the image shows" statement exists | by design; heading 3 has tables only |

## 7. Documentation updated

None. This is a measurement/evidence phase: no behaviour, command, architecture, version or
requirement changed, so no line is added to `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`,
`README.md` or `ARCHITECTURE.md`. Queue anchor: `docs/deepseek/QUEUE.md` → the `EV-6B`
`Status` cell.

## 8. Version/schema changes and pinned tests updated

None. No version string (`CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `ASSISTANT_VERSION`,
`DIMENSION_CHAIN_MEMBER_VERSION`, …) changed, no schema change, no production code changed,
and no pinned test assertion needed updating.

## 9. Observations and risks

- The EV-6A locator's `rel_path`/`page_index` are usable only with the run's persisted
  `source_root`; the EV-0A inventory copy is stale for bench-wcu, set-a and set-b. Any
  later tool that resolves pages should read `runs.source_root`, not the inventory.
- The group-A label `arrow_only_no_extension_line` is broader than its name: the private
  index shows terminator classes with a tick pair, one tick plus one extension line, one
  extension line only, and a pair with no recorded kind. The reviewer should read the label
  as "not two extension lines", not as "two arrowheads".
- A frame guard that compares a printed string literally is too strict for annotations
  carrying sums or repeated values; the digits-only comparison is the correct check and
  avoids silently dropping those samples.
- A page reused through a different view (3 cases in group B) means the reviewer will see
  one sheet twice with different annotations; the index distinguishes them by sample id.
- No build or engineering recommendation is made; the images exist so the reviewer can
  decide the three questions in the phase.

## 10. Confirmation

No production data, installed application or installed database was opened, modified,
migrated, backed up or reindexed. The held-out family was excluded entirely: not copied,
indexed, opened, counted or named. No network call, provider request, OCR inference or
model ran. No installer was built, installed or validated; no `build_release.ps1` ran.
Nothing was committed, staged, pushed or tagged. The working tree contains only the four
intended paths. No other queue entry was started, and no queue status other than EV-6B's
was edited.

VERDICT: PASS — self-acceptance only, not independent review.
