# EV-13B — What actually empties the title-block prior?

## 1. Phase and goal

Read-only attribution of why the fixed title-block OCR priors produce no identity evidence in the
EV-13A cases: printed-block versus prior geometry, persisted inspection/status, a disposable-copy
counterfactual of the prior's left edge, the GENERALIZATION-3F history, and the dev-data limit —
no production, test, policy, version or schema change.

## 2. Files changed

- `bim_review_engine/tools/ocr_prior_attribution.py` — new DEV tool (version 1.0.0). Rebuilds the
  eleven EV-13A fixtures by importing `ocr_identity_probe`, runs the ordinary indexing pipeline on
  disposable `%TEMP%` data, computes the printed-block rectangle from the fixture builder's own
  geometry, measures each prior and the body tile that read the same area, classifies a no-text
  cause from the phase's closed list, and can prepare/run a disposable package copy with the prior's
  left edge retargeted. It imports `bim_engine` read-only, is imported by no engine module, and
  writes fractions, counts, booleans and closed-list classes only.
- `bim_review_engine/tests/test_ocr_prior_attribution.py` — new; 10 synthetic tests (case list,
  raster/rotated block geometry, overlap/layout, closed-list causes, literal retargeting,
  disposable-copy-only edits, privacy allowlist, deterministic text-free output, engine import
  isolation).
- `snapshots/ev11/results_13b.json` — new; aggregate baseline, both counterfactuals, history and
  dev-relevance counts (no text, no coordinates beyond page fractions).
- `docs/deepseek/reports/EV-13B.md` — this report.
- `docs/deepseek/QUEUE.md` — EV-13B status cell only (`READY` -> `IN_PROGRESS` ->
  `AWAITING_REVIEW`).
- `CHANGELOG.md` — one EV-13B entry.
- `TESTING.md` — one line under the EV-13 entries.

Deliberately untouched: `bim_engine/ocr_integration.py`, `ocr_policy.py`, `drawing_identity.py`,
`textgroups.py`, `ocr_qualification.py`, every test (including `tests/test_ocr_stage3_real.py` and
`tests/test_real_drawing_verkis_regression.py`), every version constant, schema, rule set, contract,
report, assistant, UI, `docs/BASELINE_TEST_FAILURES.md`, `AGENTS.md`, `ARCHITECTURE.md`, all
pre-existing snapshots, and all installed data. No repository file was edited temporarily for the
counterfactual.

## 3. Behaviour

None: measurement and diagnosis only. No prior, policy, role filter, index, rule, contract, schema,
UI, report, assistant, test outcome or installed application changed.

## 4. Verified

All commands from the authoritative root (`bim_review_engine` where stated), 2026-11-15, on the
working tree containing only this phase's files plus the queue cell, CHANGELOG and TESTING line.

### 4.1 Baseline (11 records, 9 with priors)

- `..\.venv-ocr\Scripts\python.exe tools\ocr_prior_attribution.py --mode baseline --output-dir
  "%TEMP%\kilo\EV-13B\baseline1"` and the same into `baseline2` -> both **11 cases, identity 0,
  layout {mostly_inside 1, outside 6, partly_inside 4}, cause {block_clipped_partially 4,
  block_outside_prior 4, other 3}, 79 regions, 197 inferences**. The two JSON files are
  **byte-identical**, SHA-256 `23FB3C07BEEAC1669514F8219C2E86542A5F3AA39592193ED1F5AD1A797292AF`.
- Aggregate written twice from the same inputs -> byte-identical, SHA-256
  `7F5CBA3A17804CBA501378D51A020A9803FB24B2F168B2FD3B480650A9E1F9EF`.
- `python -m py_compile` on the tool and the test file -> no error.

### 4.2 Geometry and status (per record, counts/fractions only)

| Record | Block x/y fraction | Best prior coverage | Prior status / inspection | Cause |
|---|---|---|---|---|
| A3 raster | 0.620–0.735 / 0.702–0.797 | 73.5 % (bottom) | completed, sparse; top `no_text` | `block_clipped_partially` (text fragmentary) |
| A1 raster | 0.620–0.660 / 0.702–0.787 | 25.3 % (bottom) | both priors `no_text`, sparse/content | `block_clipped_partially` |
| A0 raster | 0.620–0.648 / 0.701–0.775 | 0 % | both `no_text`, sparse/content, 119.1 dpi | `block_outside_prior` |
| long identifier | 0.620–0.936 / 0.702–0.797 | 90.5 % (bottom) | completed, sparse, selected rotation 180 | `other` (prior produced text) |
| Icelandic label | 0.620–0.732 / 0.702–0.797 | 72.9 % (bottom) | completed, sparse; top `no_text` | `block_clipped_partially` (text fragmentary) |
| rotated 90 | 0.503–0.684 / 0.771–0.921 | 19.0 % (bottom) | completed, sparse; top blank | `block_clipped_partially` (text fragmentary) |
| rotated 270 | 0.316–0.497 / 0.080–0.229 | 0 % | both `inspected_no_text`, blank | `block_outside_prior` |
| skewed | 0.124–0.259 / 0.520–0.699 | 0 % | both `inspected_no_text`, blank | `block_outside_prior` |
| mixed native+scan | 0.545–0.835 / 0.867–0.960 | no fixed prior (region mode) | image title-block region completed, area 1.0 | `other` (no prior region) |
| deskew | 0.106–0.201 / 0.489–0.733 | 0 % | both `no_text`, inspection `linework` | `block_outside_prior` |
| Verkís (spans) | 0.860–0.974 / 0.895–0.963 | no raster prior | none | `other` (synthetic spans) |

The body path reads the same block in all 9 raster-only records: the largest-overlap **completed**
body tile is `completed`/`sparse` with 6–7 observations in A3, A1, A0, long, Icelandic, rotated 90,
rotated 270 and skewed, and 4 observations in deskew; the mixed record has no body OCR (native-text
page). Crop sizes: A3/Icelandic 819×1720 px at 200 dpi; A1 1738×1824 at 150 dpi; A0 1951×2050 at
119.1 dpi; rotated/skewed/deskew 614×1290 at 150 dpi; the compared body tiles are 1500×1500 or
2000×1408 px. The deskew block straddles a tile boundary: the completed tile that overlaps it 47 %
is the one that read its upper rows; the equally overlapping lower tile is near blank.

### 4.3 Counterfactual (disposable package copy only)

- Prepared with `--mode prepare`; the copy replaced exactly two `width * 0.65` literals; the
  repository file still contains both 0.65 literals (`git diff` empty for it).
- `BIM_ENGINE_ROOT=<copy> ... --mode counterfactual --prior-left 0.52` -> **identity 4/11**
  (A3, A1, long identifier, Icelandic; all `ocr_supported` and equal to the printed value),
  189 inferences, 79 regions.
- The same at `--prior-left 0.0` -> **identity 6/11** (adds skewed and deskew), 183 inferences,
  79 regions.
- A0 stays `unresolved` in both: the block is inside a 0.52 or 0.0 prior, but the 4 Mpx
  `TITLEBLOCK_PRIOR_MAX_PIXELS` cap limits that crop to 101.7 dpi (0.52) and 100.0 dpi (0.0), and
  the identity is not read.
- Rotated 90 and 270 move from `unresolved` to `ambiguous` at 0.0 but are not recovered; the
  policy and title-block-role filter are unchanged, so the remaining loss is rotation/label
  association, not only the prior rectangle.
- Mixed (region-mode image title block) and Verkís (merged label) are unchanged `ambiguous`.
- Cost delta on these fixtures: 197 -> 189 -> 183 inferences with 79 planned regions each. This
  tests the prior as a cause on synthetic pages; it is **not** a proposed fix and does **not**
  measure the real-corpus cost of a wider prior.

### 4.4 History (detached worktrees, `.venv-ocr`, `PYTHONPATH` at each worktree's engine)

- At `d4ef32b^` (115f7e8): `test_real_raster_a3_titleblock_is_read` **passed**;
  `test_real_rotated_raster_titleblock_recovers_identity[90]` **failed** (51.9 s).
- At `d4ef32b` (3F): both **failed** (48.7 s).
- The pre-3F source has one right/bottom prior at `x0 + width * 0.52`; 3F introduced the two
  `0.65` priors. So the A3 fixture started failing at 3F; rotated 90 was already failing before it.
- Worktrees removed with `git worktree remove`; `git worktree list` no longer shows them.

### 4.5 Tests and scope

- `python -m pytest tests/test_ocr_prior_attribution.py tests/test_ocr_identity_probe.py
  tests/test_generalization_3_identity.py tests/test_real_drawing_verkis_regression.py -q -rf`
  -> **50 passed, 1 xfailed** on the system Python; the same under `.venv-ocr` -> **50 passed,
  1 xfailed**. No test was edited, skipped or re-marked.
- `git status --porcelain` -> only `CHANGELOG.md`, `TESTING.md`, `docs/deepseek/QUEUE.md`, the two
  new Python files, the new snapshot and (after this report) the report. `git diff --stat` for the
  three anchored documents -> 6 insertions, 1 deletion. No production file or existing test changed.

## 5. Not verified / limitations / assumptions

- **Synthetic fixtures only.** No real drawing, installed project, sealed or holdout family was
  opened. Nothing here is extrapolated to real sheets.
- **Dev population not measured.** `truth\dev_export` records 101 pages with six columns
  (`sample_id`, `family`, `data_dir`, `page_uid`, `file_index`, `page_index`), no raster/scanned
  classification and no index. Per the phase's data rule no corpus data root was opened, so there
  is no dev count of raster pages with empty priors. Minor disclosed deviation: I counted `*.db`
  files under the 17 `data_dir` roots named by that TSV (68 files, none opened) only to check
  whether an index existed; no drawing text or content was read and no population count was taken.
- **Counterfactual scope.** Only the prior's left-edge literal changed, in a `%TEMP%` copy; policy,
  role filter, DPI cap, y geometry and second prior are unchanged. It isolates the left edge as a
  cause; it is not a fix and its cost result is fixture-only.
- **A0** is not attributable to the left edge alone: the 4 Mpx cap lowers its crop DPI below the
  page's 120 dpi. **Rotated 90/270** are only partly prior-limited (they become `ambiguous`, not
  recovered). **Mixed** is field association; **Verkís** is run grouping (EV-13A).
- The body-tile comparison uses the completed tile with the largest block-bbox overlap; individual
  body observations are not attributed to exact block rows (the deskew block straddles tiles).
- `ocr_regions.attempts` counts region-row updates, not inference attempts; per-region inference
  attempts are observed by an observation-only wrapper around `runtime.engine.recognize` inside the
  DEV tool (the engine itself is unchanged).
- OCR determinism was observed on two identical runs for this fixture set; the deskew fixture
  documents that RapidOCR can occasionally vary.
- Not independently reviewed; self-acceptance only.

## 6. Engineering-claim audit

- Printed-block rectangle: union of the fixture's own drawn text boxes (same fonts and offsets as
  the builder; rotated/skewed/mixed/deskew corners mapped through the builder's forward transform).
  No stored drawing text is used. All fixtures are unrotated PDF pages (`/Rotate` 0), so the stored
  frame equals the page frame; the rotated *content* lives inside the raster image and is mapped by
  the builder's forward transform, not by a page rotation.
- Prior rectangles and coverage: persisted `ocr_regions.bbox_json` of `titleblock-prior*` rows,
  divided by the page CropBox frame; width and area fractions are pure geometry. Persisted x0 is
  0.65 in baseline and 0.52/0.00 in the counterfactual, confirming the copy took effect.
- Status, inspection, DPI and crop size: `ocr_regions.status`, `inspection_status`,
  `inspection_json`, `dpi`, `bbox_json`; `attempts` is reported but not used as an inference count.
- Cause classes: computed only from those measured fractions/statuses with the closed list; no human
  adjudication and no text.
- Identity, authority and qualification: `drawing_identities.full_identifier` and
  `evidence_json.identifier_authority` / `ocr_identity_qualification`, compared to the printed
  identifier with alphanumeric folding; no identifier is printed or persisted.
- Cost: `PageOcrOutcome.inferences`, `rotations_attempted`, `renders`, `cache_hits`, region rows.
- History: actual pytest outcomes at the two commits in detached worktrees.
- No new user-visible or report statement was created.

## 7. Documentation updated

- `CHANGELOG.md`, anchor `## EV-13B - EMPTY TITLE-BLOCK PRIOR ATTRIBUTION`.
- `TESTING.md`, anchor `## 1. Test layers` (one EV-13B line before the EV-13A line).
- `docs/deepseek/QUEUE.md`, EV-13B status cell.
- `docs/deepseek/reports/EV-13B.md` (this report) and `snapshots/ev11/results_13b.json`.
- `AGENTS.md` and `ARCHITECTURE.md` were not edited: the phase permits only the queue cell, one
  CHANGELOG entry and one TESTING line, and no behaviour changed.

## 8. Version/schema changes and pinned tests updated

None. No `INDEX_RULE_VERSION`, `RULE_SET_VERSION`, `CONTRACT_VERSION`, `REPORT_VERSION`,
`ASSISTANT_VERSION`, OCR integration version or schema changed; no pinned test assertion was
touched. The new DEV tool carries `TOOL_VERSION` 1.0.0 only.

## 9. Observations and risks

- **Attribution (mixed).** (a) The prior's left edge is the cause for **6 of the 9 prior-bearing
  records** at full width (A3, A1, long identifier, Icelandic, skewed, deskew) and for **4** at the
  pre-3F 0.52 value (A3, A1, long identifier, Icelandic). (b) A0 is a DPI-cap case, not a
  left-edge case. (c) Rotated 90/270 are only partly prior-limited and need the rotation/label
  path. (d) Mixed is inline label/value association and Verkís is run grouping, both as EV-13A
  found.
- The 3F right-edge prior at 0.65 clips the A3/Icelandic block by about 27 % of its width and the
  A1 block by about 75 %, misses the left/bottom block positions of rotated 270, skewed and deskew
  entirely, and clips rotated 90 to 19 % of the block. The added right/top prior only helps a block
  at the top (rotated 270) and only when the left edge is also widened.
- The 3F history confirms the narrowing is when the A3 case started failing, but rotated 90 was
  already failing before 3F; a fix framed as "restore 0.52" would recover A3/A1/Icelandic and the
  long identifier on these fixtures and leave five of the nine prior-bearing records unexplained
  (A0, rotated 90, rotated 270, skewed, deskew), plus the mixed and Verkís records outside the
  prior path.
- **Recommended fix (not implemented, not "move the prior to 0.62").** Replace the fixed
  right-edge prior with a bounded, evidence-driven title-block locator: use the discovered native
  title-block cluster or the largest image block when available; otherwise scan the four page
  edges with a bounded number of priors; and give small identity crops a higher DPI cap so
  `TITLEBLOCK_PRIOR_MAX_PIXELS` cannot make an A0/A1 identity crop unreadable. Files:
  `bim_engine/ocr_integration.py` (`_planned_regions`, `_titleblock_prior_dpi`, and the image-block
  candidates in `_page_signals`) and, if edge priors become plan-level regions,
  `bim_engine/ocr_policy.py`. Consequence: region bboxes/DPI are in `_plan_signature` and the OCR
  generation identity, so `INDEX_RULE_VERSION` must bump and existing indexes re-queue (current
  `2.9.22`), and the OCR integration/cache identity must be reviewed; no schema change is needed.
  The role filter must stay fail-closed (body-role evidence may only be a bounded fallback inside
  the selected title-block area).
- **Cost risk.** On these fixtures a wider prior did not increase inference count (197 -> 189 ->
  183) with 79 regions, but that is not a real-corpus measurement. The 3F narrowing was an
  inference-time optimisation on real raster sheets; a real fix must measure OCR time on a real
  raster sample before release.
- A full-width prior is not recommended on its own: it recovered 6 of 11 on these fixtures but
  would roughly triple the bottom prior's width (and make the top prior full-width) on real pages,
  and it still does not fix A0 or the rotated/mixed/Verkís records.

## 10. Confirmation

No production data, installed application, `%LOCALAPPDATA%` state, held-out family, sealed family,
network or provider call, real drawing, installer, build, commit, push or tag was used. The
counterfactual package was a disposable `%TEMP%` copy; the repository engine file was never
edited. No test, policy, production file, version or schema was changed. The dev export was read
for its column list and page count only. No other queue entry was started.

VERDICT: PASS (read-only attribution: left-edge prior cause for 6 of 9 prior-bearing records at
full width and 4 at 0.52; A0 DPI-cap, rotated and mixed/Verkís causes named; no production change)
— self-acceptance only, not independent review.
