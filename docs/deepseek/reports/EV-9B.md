# EV-9B — Title-block truth sheet (read-only preparation)

## 1. Phase and goal

Prepare a deterministic, stratified 120-page title-block truth sheet from the 10 known native families and the 8 open blind families, with native words in the engine's stored frame and empty truth columns, so the reviewer can label what is actually printed; this phase does not label, judge or propose a reader.

## 2. Files changed, and files deliberately left untouched

New files:

| Path | Reason |
|---|---|
| `snapshots/ev9/tools/ev9b_truth_sheet.py` | Read-only sampler and private-sheet writer; imports only the production label lexicon (`bim_engine.profiles`). |
| `snapshots/ev9/tools/test_ev9b_truth_sheet.py` | 19 synthetic tests (PDFs and a synthetic SQLite database in `tmp_path`). |
| `snapshots/ev9/results_9b.json` | Published counts and class names only. |
| `docs/deepseek/reports/EV-9B.md` | This report. |

Edited: one status cell in `docs/deepseek/QUEUE.md` (`IN_PROGRESS` → `AWAITING_REVIEW`).

Private, outside the repository: `%TEMP%\kilo\ev9b\truth_sheet.tsv` (the 120-row private sheet), `selection.json` (private sample id → family/stratum), and the probe/validation scripts.

Deliberately untouched: all production files (`bim_engine/**`, desktop UI, bridge, Rust), schema, rules, thresholds and versions; every existing test; `dist/`, existing `snapshots/` evidence; the installed app and `%LOCALAPPDATA%\Teikningayfirferd`; the held-out family; the sealed blind families `i1-f02`, `i1-f04`, `i1-f05`, `i1-f06` (not opened, sampled, printed or counted beyond EV-8A's published aggregates).

## 3. Behaviour

None: measurement only. The application is unchanged; no user sees anything new. The deliverable is the private sheet for the reviewer and the public counts.

The sheet columns are `sample_id, family, cohort, file_index, page_index, page_w_pt, page_h_pt, rotation, words_lower_right, words_right_strip, labels_lower_right, labels_right_strip, current_number, current_titleblock_number, current_title, current_revision, current_project_number, identifier_source, truth_number, truth_title, truth_revision, truth_project, truth_is_drawing`. The five truth columns are empty.

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Unit tests | `python -m pytest snapshots\ev9\tools\test_ev9b_truth_sheet.py -q` | **19 passed** (synthetic PDFs and a synthetic SQLite database only) |
| Build | `python snapshots\ev9\tools\ev9b_truth_sheet.py` | 18 families, **120 pages**, 52 files; strata 40/694, 40/385, 20/32, 20/230; no shortfalls; privacy scan `{}` |
| Layout coverage | same build | **39 of 39** distinguishable label-word-set layouts covered; 0 uncovered |
| Determinism | second build to a separate output path | `results_9b.json` SHA-256 identical (`1E57279A…`); private sheet SHA-256 identical (`BE274552…`) |
| Frame/native parity | private check over all 120 sampled pages: re-extract each page from its source PDF and compare with the persisted spans | 120/120 stored-frame match, 120/120 span-text multiset match, 120/120 exact span bbox/order match; 0 missing files, 0 extraction errors |
| Sheet structure | private validation | 120 data rows, unique sample ids, all five truth columns empty, positive page sizes, rotations in {0,90,180,270}, no tabs/newlines in fields, 18 families, maximum 12 pages in any family, 14 pages from the text-document families, 110 rows with region words, 93 rows with label words |
| Current fields populated | private validation | 78 rows with a title-block number, 30 with a title, 47 with a revision, 37 with a project number, 120 with an identifier source |
| Identity code current | `git log --since=2026-11-11` and `git diff` over `drawing_identity.py`, `titleblock.py`, `profiles.py`, `textgroups.py` | no commits and no working-tree changes; the persisted identity values are the current extractor's values |
| Privacy of published artefacts | tool `privacy_scan` over `results_9b.json` | `{}` (no URL, path, `.pdf`, long number or other identifier-like string outside the published family codes) |

Stratum definitions (selected pages are disjoint; the eligible populations overlap):

* `no_titleblock_number`: the persisted title-block identifier is empty (694 eligible).
* `has_titleblock_number`: the persisted title-block identifier is non-empty (385 eligible).
* `shared_identifier`: a non-empty normalized title-block identifier occurs on two or more pages of the same source file in the same run (32 eligible; R-E1-shaped candidates).
* `revision_nonempty`: the persisted revision field is non-empty (230 eligible).

Per-family selected counts: bench-wcu 12, case-USK23020107 9, case-USK23050295 2, case-USK23070155 11, case-USK23100364 2, case-USK24020089 12, case-USK24030047 9, case-USK24100226 2, i1-f01 8, i1-f03 1, i1-f07 12, i1-f08 11, i1-f10 5, i1-f12 3, i1-f13 2, i1-f16 5, set-a 7, set-b 7.

## 5. Not verified / limitations / assumptions

* The truth columns are empty; no page was labelled or adjudicated, and no reader is proposed. This phase cannot say whether any current extraction is right or wrong.
* "Layout" is a heuristic class: the sorted set of production-vocabulary label keys found by persisted spans in the lower-right 35 % × 35 % region or the full-height right-hand 25 % strip. Body text that happens to contain a label word can create a class, so 39 classes is a label-word-set count, not a verified producer taxonomy. One page per class is included; 14 classes occur on a single page in the corpus.
* Text-document allocation: 14 pages come from `i1-f01`, `i1-f16` and `i1-f03`, the families EV-8A observed to be specification/permit/tender text. This is an allocation class, not a verdict; the reviewer decides `truth_is_drawing`.
* The sample is deterministic and stratified but not a probability sample. The 12-page family cap and family/file spreading are deliberate; they are not proportional to family size, so per-family truth rates rest on 1–12 pages and set-a (116 pages) contributes only 7.
* Words come from persisted `text_spans` of the latest completed run, i.e. the stored CropBox-unrotated frame. Word-level x positions inside a multi-word span are interpolated from character offsets before being reduced to 0–9 buckets; the sheet promises bucket resolution, not exact word boxes. Span text and boxes match current extraction exactly on all 120 sampled pages.
* Persisted identity fields are used as the "current" fields. The identity extraction modules have no commits or working-tree changes since the roots were indexed, so they equal current code output; they were not recomputed through `build_identity` in this phase.
* A page with no persisted spans is classified as "no native text in the region" by construction. In the sample, 15 pages have no native words in the lower-right region and 10 in the right strip; in the universe, 223 and 193 respectively. Whether such a page is raster, outlined text, or text placed only elsewhere is not distinguished here.
* Only the 10 native and 8 open blind families are touched. The sealed blind families and the held-out family are excluded; no new counts about them are produced.
* No OCR, network, provider, installer, GUI, PDF report or assistant run; the phase does not ask for them.
* The private sheet contains drawing text (label words and current field values). It remains under `%TEMP%\kilo\ev9b\` and is not committed.

## 6. Engineering-claim audit

This phase adds no user-visible or product-report statement. The measurement claims and their stored evidence:

| Claim | Stored evidence |
|---|---|
| "120 pages sampled 40/40/20/20, disjoint, 18 families, 52 files" | `results_9b.json` → `strata`, `families`, `totals`; private `selection.json`; private sheet has 120 unique rows |
| "39 distinguishable label-word-set layouts, all covered" | `results_9b.json` → `layout_coverage` and `layout_signatures_sample` (canonical label keys only) |
| "15 sample pages have no native text in the lower-right region, 10 in the right strip" | persisted `text_spans` per sampled page; `results_9b.json` → `totals` |
| "The sheet's words are in the engine's stored frame and match current extraction" | private parity check: 120/120 frame, text and exact bbox matches against re-extraction of the same PDF pages |
| "No identifiers leak into the published result" | `results_9b.json` → `privacy_scan = {}`; unit test scans the published file |
| "Current fields are current" | persisted `drawing_identities` / `titleblock_fields` plus the no-change history of the identity modules |

No finding, rule, comparison, review status, contract or report row is created or changed.

## 7. Documentation updated

* `docs/deepseek/reports/EV-9B.md` (this report).
* `docs/deepseek/QUEUE.md` — EV-9B status cell only.
* No `CHANGELOG.md`, `TESTING.md` or `AGENTS.md` line: no production behaviour changed (same convention as EV-8A). The private tool is DEV-only and is imported by no production code.

## 8. Version/schema changes and pinned tests updated

None. No `CONTRACT_VERSION`, `RULE_SET_VERSION`, `INDEX_RULE_VERSION`, `REPORT_VERSION`, `ASSISTANT_VERSION` or schema version changed; no test that pins a version string was edited. All databases were opened read-only; the disposable roots are unchanged.

## 9. Observations and risks

1. **Most of the corpus has no label words in the requested regions.** 673 of 1,079 pages produce an empty layout signature; the 407-page specification book and the native raster pages dominate this. Those pages are still sampled (as the no-number stratum), but a label-set layout cannot describe them.
2. **The right-strip region includes body text.** Any body label-like word in the right 25 % strip enters the signature. This is why 14 layouts occur once; EV-9C scoring should not treat layout class as producer identity.
3. **Empty regions are common, not exceptional.** 223 universe pages have no native words in the lower-right region and 193 in the right strip; the sheet marks this as a class, as required, not as an error.
4. **Per-family truth yield will be uneven.** The spread/cap policy gives set-a 7 pages and bench-wcu 12 even though set-a has 116 pages; if the reviewer wants a per-family rate for a large set, a follow-up sheet (not this phase) would need a different allocation.
5. **The text-document minimum is an allocation, not proof.** The 14 pages from the text families are expected to support "not a drawing" labels, but a specification book can contain drawing-like pages; only the reviewer can decide.
6. **Sampling is not blind to the current result on the sheet.** The sheet shows the current fields by design, and row order is shuffled, but the reviewer can see which pages currently have a number. The reviewer should fill truth from the words, not from the current columns.
7. The parity check reads the source PDFs but prints only counts; the private sheet is the only place where text is written. The session received only counts, family/class codes and canonical label keys — no drawing text, drawing number, title, project name or file name.

## 10. Confirmation

No production data was opened or modified; `%LOCALAPPDATA%\Teikningayfirferd`, the installed 0.9.7 app, MAIN/PILOT data and the USB installer were not touched. The held-out family was not indexed, opened or counted. The sealed blind families were not sampled, printed or counted beyond EV-8A's published aggregates. No network, provider, OCR, installer, `build_release.ps1`, install, commit, push, tag or stage occurred. Nothing was started beyond EV-9B.

VERDICT: PASS (self-acceptance only, not independent review).
