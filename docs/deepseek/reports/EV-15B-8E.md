# EV-15B-8E — Independent adversarial review of the OCR identity gate, the rotation fix and the F2/F3 changes

Read-only review of the pinned target `ddc2139` (`git diff a62bce5..ddc2139 -- bim_review_engine`). No product code was changed, no fix was attempted and no later phase was started.

## 1. Phase and goal

Attack the EV-15B-8D/8F/8G/8H/8I OCR identity gate, left-edge priors, result-score order and EV-15B-8I F2/F3 changes; prove each confirmed defect on synthetic data and rank it.

## 2. Files changed

- `bim_review_engine/tests/test_ev15b8e_review_probes.py` — new review probe file (allowed path). 11 passing probes and 16 strict xfails pinning F1–F6.
- `docs/deepseek/reports/EV-15B-8E.md` — this report.
- `docs/deepseek/QUEUE.md` — only the EV-15B-8E status cell (IN_PROGRESS → AWAITING_REVIEW).

No source, engine, bridge, Rust, desktop, schema, version, existing test, `snapshots/` or historical acceptance file was edited. The pinned worktree under `%TEMP%\kilo\EV-15B-8E\src` was removed with `git worktree remove --force` after the runs.

## 3. Behaviour

None: measurement/review only. The only repository additions are the probe tests and this report; the queue cell records the review state. No user-visible product behaviour changes.

## 4. Verified

All runs on the pinned worktree (except the last deliberate re-run of the deliverable file in the main repository, whose engine is byte-identical to `ddc2139`: `git diff --stat ddc2139..HEAD -- bim_review_engine desktop` is empty).

| Check | Result |
|---|---|
| `python -m pytest tests/test_ev15b8e_review_probes.py -q` (pinned worktree) | **11 passed, 16 xfailed**, 1.86 s |
| same file in the main repository (deliverable copy) | **11 passed, 16 xfailed**, 1.81 s |
| `test_ev15b7_scan_identity.py` + `test_ev15b8d_ocr_identity_guard.py` | **15 passed**, 1.27 s |
| `test_ev15b8a_review_probes.py` + `test_ev15b8g_hygiene.py` | **29 passed**, 1.05 s |
| `test_ev9f_identity_guard.py` + `test_ev15b7_services_status.py` | **23 passed**, 3.10 s |
| `test_ev15b7_local_without_key.py` | **3 passed**, 4.86 s |
| `test_ev15b8d_ocr_project_cells.py` (real local OCR) | **25 passed, 2 xfailed**, 868.43 s |

Focused total: 106 passed, 2 pre-existing strict xfails and 16 new strict xfails. The two xfails in `test_ev15b8d_ocr_project_cells.py` are the already-pinned open EV-15B-8D-T defects, not new findings.

The 16 new xfails are exactly:

- F1, 3 cases: real minimal Icelandic/English title block is gated as if it were not a block.
- F2, 3 cases: revision table, legend and three-label approval stamp pass the gate as a sheet identity.
- F3, 6 readers: a guard-rejected OCR number still reaches `drawing_evidence`, `report_pdf`, `opening_schedule`, `opening_property_consistency`, `grid_subject_comparison` and `ocr_documentary_evidence`.
- F4, 2 cases: geometry-first order selects a garbled turn over a correct turn at 0/180 and 90/270.
- F5: a sideways short token loses its direction when a horizontal note is nearer.
- F6: removing the region majority lets two vertical dimension strings turn an upright short token sideways.

Passing probes document: the gate's effective-view-only behaviour, native immunity, digest/version recomputation, repeated annotation stability, left-prior threshold and planned-region count, the F3 separator plus normalisation, native-run byte identity, and the runtime environment allowlist.

## 5. Not verified / limitations / assumptions

- **Left-prior cost is planned-region cost, not executed model inferences.** The 10-page synthetic count is five normal blocks (0 extra) and five blockless pages (2 extra regions each): 10 extra planned regions, average +1.0 region/page, each with four rotations and no deskew. No OCR model was run on those ten pages, so the real inference count/time ratio was not measured. The 868 s real-OCR run exercised the current tree, not the left-prior cost delta.
- **The environment allowlist was not exercised against a real `llama-server`, GPU or CUDA build.** The probe proves the allowlist mechanics; it does not prove a GPU runtime starts. On Windows the selected allowlist is sufficient in principle (`SYSTEMROOT`, `SYSTEMDRIVE`, `WINDIR`, `PATH`, `PATHEXT`, `TEMP`/`TMP`, `COMSPEC`, processor variables); `CUDA_VISIBLE_DEVICES` can be supplied through `extra` and is passed.
- **F3 coverage is exhaustive by grep, but only six raw readers are test-pinned.** `review_contract._comparisons`/input accountability, `drawing_model`, `visual_controller`, `native_evidence`, `reporting` and `analysis_coverage` provenance were read and are listed below, not executed end to end.
- **F7/F8 are code-read findings, not xfail-pinned.** The page-budget message and the aggregate pixel-budget bypass need a full OCR integration harness to pin; the code paths are cited.
- No native GUI, no real client drawings, no full suite, no held-out family and no production database were used. No OCR model was run except in `test_ev15b8d_ocr_project_cells.py` on its own synthetic raster fixtures.
- The gate and score probes use synthetic observations/`OcrResult` objects; they prove the logic, not the frequency of the shapes in real drawing sets.

## 6. Engineering-claim audit

The review adds no user-visible or report statement to the product. Every probe is synthetic and every xfail asserts a corrected behaviour that the current tree does not provide. The statements in this report rest on:

- F1/F2: `fallback_block_is_title_block` (`indexing.py` 221–265 at the target), `FALLBACK_MIN_DISTINCT_LABELS=3`, `FALLBACK_NOT_COUNTED_LABELS={"issue"}`, `FALLBACK_LABEL_NEIGHBOURHOOD=0.20`, and the indexing gate block (`indexing.py` 452–464); reproduced with `bim_engine.drawing_identity.build_identity` and `fuse_native_and_ocr`.
- F3: the raw SQL/readers listed in section 9; the six test-pinned ones are executed against a temporary indexed run whose OCR identity carries `ocr_identity_gate.passed=false`.
- F4: `_result_score`, `_label_geometry_score`, `_label_order_score` in `ocr_integration.py`; the old tuple order and the new tuple order were evaluated on the same two `OcrResult` candidates.
- F5/F6: `_vertical_context_direction` in `ocr_fusion.py`; the old majority rule and the new nearest-line rule were evaluated on the same observations.
- F7/F8: `ocr_integration.py` lines around 2968–2980 and 2804–2814; no user claim rests on them beyond the coverage/cost statements above.

No new engineering finding, coverage sentence or report line is produced by the product from these probes.

## 7. Documentation updated

- `docs/deepseek/reports/EV-15B-8E.md` (this file).
- `docs/deepseek/QUEUE.md`: EV-15B-8E status cell only.

No `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `ARCHITECTURE.md` or other document was edited: this phase is read-only review, the phase file allows only the probe file and this report, and no product behaviour changed. The queue cell is the only state edit.

## 8. Version/schema changes and pinned tests updated

None. No version string, schema, rule, index, contract, report or assistant constant changed. No pinned test was updated deliberately; the new file adds strict xfails only.

## 9. Observations and risks

### Confirmed defects (test-pinned)

**F3 — a guard-rejected OCR number still reaches user-visible readers (highest; wrong result).** The gate is effective-view-only. These readers do not use `identity_guard.effective_identity`/`iter_effective_identities` and were executed against a rejected row:

| Reader | What it exposes | Assessment |
|---|---|---|
| `drawing_evidence._identity_map`, `build_finding_evidence`, `build_evidence_document` | evidence `drawing_identifier` (Review/PDF evidence) | pinned xfail |
| `report_pdf._drawing_set` | PDF drawing-set package identifiers | pinned xfail |
| `opening_schedule._page_rows` (`opening_schedule.py` 447–456, 568, 964) | schedule finding text and series | pinned xfail |
| `opening_property_consistency._identity_by_page` (494–500, 1006–1007, 1165) | opening-property grouping and finding text | pinned xfail |
| `grid_subject_comparison._source_identifier_for` (390–401, 757–774) | grid comparison source identifier/evidence | pinned xfail |
| `ocr_documentary_evidence._identity_index` (211–261, 392, 443) | OCR corroboration class for references | pinned xfail |

Same class, read but not test-pinned:

- `review_contract._comparisons` (`review_contract.py` 2554–2561) reads `full_identifier` for visual comparison sides; `input accountability` (3084–3090) reads the same column for the per-input projection. Both can display the gated number in Results and the PDF.
- `drawing_model._identity` (`drawing_model.py` 765–780) builds the page model from the raw row; `native_evidence.build_native_evidence` (521) uses that model, and `visual_controller._known_identifiers` (3208–3218) accepts raw identifiers as known. The page/assistant context and visual validation can therefore see the rejected number as an identity.
- `native_evidence.py` 402–403 uses the raw row as native-dimension `source_identifier`; `reporting._identity_rows` (186–197) uses it in the index-coverage report; `analysis_coverage.py` 720, 730, 863, 885, 937, 1027 reads it for provenance (the identity-coverage count at 1027 does check `guard_reason`, but the provenance counts at 961–979 do not).
- `cross_drawing.build_cross_drawing_graph` (374–376) and `drawing_model` graph nodes keep raw identifiers; the main grid/native comparison readers use the effective view, so this is a label/candidate risk rather than a duplicate-number claim.
- `project_property_consistency._identity_rows` (337–358) is deliberately raw: the identifier is the project/series grouping key, documented in EV-9F. This is a known design limit, not a new defect.
- `adaptive_analysis._page_rows` (750–779, 1296–1300) uses raw identity only for the plan profile; it is not a sheet-number claim. `benchmark_fixtures` and `phase5j1_evaluation` are dev/eval tools.

The safe paths confirmed in this review: `detection._build_context` → `iter_effective_identities`; `reconcile`, `view_references` and `drawing_set_review` → `iter_effective_identities`; `bulk_review`, `grid_correspondence` and `native_dimension_comparison` → explicit `effective_identity`; `duplicate_submission` → `guard_reason`; `rules.py`, `findings.py` and `level_consistency` → the rule context built from the effective view. `desktop/bridge/bim_bridge.py` and `desktop/src-tauri/src` contain no reader of `drawing_identities.full_identifier`/`normalized_identifier`/`titleblock_identifier`; they consume the contract.

**F2 — the gate accepts a non-title block as the sheet title block (wrong identity).** With three distinct non-revision field labels within 0.20 of the longer page side, all three synthetic shapes pass and yield an OCR identity:

- revision table columns `DATE`, `DRAWN BY`, `DRAWING NO.` → identity `A-101`;
- key-plan legend `SCALE`, `DATE`, `SHEET NO.` → identity `L-01`;
- approval stamp `DRAWING NO.`, `DATE`, `CHECKED BY` → identity `X-9001`.

The authority policy still requires labelled/unique/standalone/context, but the block gate is the only shape check and it admits these. A non-sheet number can then feed duplicate-number/convention/reference claims. This is the wrong-result counterpart to EV-15B-8A F1's two-label false blocks (which remain refused).

**F1 — a real minimal title block is rejected (missed identity).** `FALLBACK_NOT_COUNTED_LABELS` excludes only `issue` (Útgáfa/Revision/Rev). A real block with `drawing number + title + revision` or `drawing number + scale + revision` has only two counted distinct labels and fails the three-label gate. The effective view then reads no number even though the stored OCR identity is `A-101`. The same shape with labels farther apart than 238 pt on the A3 probe also fails; the gate is a local-neighbourhood test.

**F4 — geometry-first order can select a garbled turn over a correct one (wrong identity).** At both 0/180 and 90/270, a correct candidate with the value before the label in its reading frame has order 1.0 and geometry 0.0; a garbled candidate with the value after the label in the opposite frame has order 0.0 and geometry 1.0. The old order selected the correct candidate; the new order selects the garbled one. This is the exact trade-off the phase asks about, not a claim that geometry-first is always wrong.

**F6 — removing the region majority lets a minority of vertical lines turn an upright token sideways (wrong orientation).** Two contradicted vertical long lines plus ten upright long lines now qualify (the new test only requires two, not a majority). A short upright token nearest to a vertical line gets `(0.0, 1.0)`; the old majority rule left the region alone. This can misdirect a revision letter/scale in an upright title block that shares a crop with dimension strings.

**F5 — nearest-line rule loses a sideways short token (missed orientation).** A sideways block token whose nearest long line is an unrelated horizontal note (instead of one of the vertical block lines) no longer gets the sideways direction. The old region rule applied it. This is the exact layout named in the phase; no real-page frequency is established.

### Code-read findings (not test-pinned)

**F7 (coverage wording).** `ocr_integration.py` 2968–2980 computes `remaining = max(0, len(entries) - entry_index)` while iterating the stream that can also yield the two deferred left priors. If the page deadline expires during a deferred left prior, `entry_index` is larger than `len(entries)` so the message can say “0 planned region(s) were not inspected” while `timed_out` is true and coverage is partial. The outcome remains partial; the sentence is false. S3.

**F8 (cost bound).** `_apply_page_pixel_budget(entries, ...)` at 2804–2814 runs before `_deferred_left_priors`, and `_plan_signature`/`_register_planned_regions` see only the planned entries. The two deferred regions are individually capped near 4 Mpx by `_titleblock_prior_dpi`, so with the default 128 Mpx page budget they are normally harmless, but they are outside the aggregate budget and outside the plan signature. The region cache key does include `region_key` and `bbox`, so there is no cache collision. S3 cost.

**F9 (stale comment).** `_result_score` still says “Orientation consistency comes first” in its comment while the tuple now starts with has-text, geometry and order. S4 wording.

**F10 (F3 separator).** `_make_run` turns two abutting OCR boxes of one printed token (`"A-"` + `"101"`) into `"A- 101"`. `norm_identifier` folds the space, so matching and duplicate comparison are unchanged, and `build_identity` still accepts it; the visible text gains a space. This is the F3 trade-off the phase asked to report, not a matching defect. S4 wording/display.

### What held

- EV-15B-8A F1's five non-title shapes remain refused; `test_ev15b8a_review_probes.py` and the real-OCR `test_ev15b8d_ocr_project_cells.py` pass their current expectations (the latter with its two pinned existing xfails).
- The gate is applied to every OCR-sourced identity and blanks only the effective view; the stored identifier columns stay intact (`test_gate_false_is_the_effective_view`, `test_effective_view_and_raw_column_differ_in_the_expected_direction`).
- A native number is not rejected by the OCR gate/project rules even if a synthetic gate flag is attached (`test_a_native_number_is_never_rejected_by_an_ocr_rule`).
- `input_digest` changes when an identity column changes; an annotation written under a different guard version is recomputed; repeated annotation is stable (`test_guard_digest_changes_with_every_identity_input`, `test_a_stale_guard_version_recomputes_the_annotation`, `test_repeated_annotation_is_stable`).
- Left priors are skipped at three distinct labels and add exactly two planned regions below that threshold; the ten-page planned count is 0 extra on five normal pages and 10 extra on five blockless pages (`test_left_priors_run_only_below_three_distinct_labels`, `test_left_priors_add_two_planned_regions_only_on_blockless_pages`).
- Native span runs are byte-identical; no separator is inserted (`test_native_span_runs_are_byte_identical`).
- The runtime environment allowlist drops `OPENAI_API_KEY`, `MY_PROVIDER_AUTH`, `HF_TOKEN`, `USERPROFILE`, `APPDATA` and `HOME`, keeps `SYSTEMROOT`/`PATH`/`TEMP`, and passes an explicit `CUDA_VISIBLE_DEVICES`; no real GPU launch was performed (`test_runtime_environment_drops_secrets_and_keeps_the_os_allowlist`).
- The region cache key includes `region_key` and `bbox`, so the deferred left regions cannot reuse the right-prior cache entries.

### Queue metadata (outside the review scope)

The EV-15B-8E dependency cell names `EV-15B-8I`, which has no row in this `QUEUE.md` (the table has 8C/8D/8D-T/8G but no 8H/8I rows); AGENTS.md records 8H/8I as reviewer-coded and `ddc2139` carries the 8I changes. This did not block the review because the entry was READY and the target commit was available, but the dependency row should be reconciled when the queue is next edited. No code or status change was made for it here.

### Remaining risks

- F3 means the gate's stated purpose (a rejected OCR number is not a printed sheet identity) is only true for the rules and cross-sheet comparisons, not for the evidence, report, assistant/page model and two rule families (`opening_schedule`, `opening_property_consistency`). Until those readers use the effective view, F1/F2 can still surface as user-visible text even when the gate rejects the number.
- F2 means the gate's new three-label floor is not a title-block detector; the reviewer's fix should be judged against the EV-15B-8A F1 five-shape regression and these three new false accepts.
- F4/F5/F6 are score/direction trade-offs: each fixes a real case and creates a constructed counterexample. None is tuned on real scanned pages in this review.
- The gate's false-reject effect (F1) is a missed identity, which is quieter than a wrong one: the page becomes “no number” and can suppress a real duplicate-number finding rather than raise a false one.

## 10. Confirmation

No production data (`%LOCALAPPDATA%\Teikningayfirferd` or any installed project) was opened, modified, migrated, backed up or reindexed. No held-out/sealed family was opened. No network, provider, API key or OCR model was used except the local synthetic-raster OCR tests named above; no client drawing was read and no drawing identifier was printed. No installer, build, install, tag, push or commit was made. The pinned worktree was removed. No other queue entry was started; only EV-15B-8E was edited, and it is left AWAITING_REVIEW.

VERDICT: PASS WITH DEFECTS (F1 gate false-reject of a real minimal block; F2 gate false-accept of revision table/legend/stamp; F3 guard-rejected number reaches raw user-visible readers; F4 geometry-first score selects a garbled turn; F5 nearest-line rule loses a sideways token; F6 minority vertical lines turn an upright token sideways; F7 page-budget message undercount; F8 deferred priors outside the aggregate pixel budget; F9 stale score comment; F10 F3 separator display)
self-acceptance only, not independent review
