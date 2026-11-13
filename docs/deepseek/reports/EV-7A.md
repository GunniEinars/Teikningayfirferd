# EV-7A — Do the app's real findings on untouched drawings read as right?

## 1. Phase and goal

Produce, read-only and without judging, a census of the findings the application already
persists on the 10 native, untouched families plus a deterministic private sample of 28 of
them as 45 annotated PNGs, so the reviewer can decide by eye whether the real findings read
as right to a drafter.

## 2. Files changed and files deliberately left untouched

Changed (all new except the queue cell):

| Path | Reason |
|---|---|
| `snapshots/ev1/tools/ev7a_findings_samples.py` | New evidence tool. Reads the EV-0A disposable roots with `mode=ro`, takes the latest completed run of each native family, reads the current findings (latest detection) and the visual findings of that run, builds the census, selects the phase's stratified sample deterministically, runs a non-empty-native-text frame guard, renders annotated PNGs with the imported EV-6B renderer, and writes counts and class names only to the published file. One subcommand, `samples`. |
| `snapshots/ev1/tools/test_ev7a_findings_samples.py` | New unit tests (6) on a synthetic SQLite database and synthetic PDFs: census reconciliation with/without a box, source page locator for a box-less finding, deterministic sampling with the small-signal and page-distinct rules, frame-guard pass + shifted/rotated classes, a two-page finding producing two images, far-apart box clustering and the 700 pt cap, published-file privacy/reconciliation. |
| `snapshots/ev1/results_7a.json` | Published result: the per-signal and per-family census, stratum sizes, sampled counts, `frame_ok`/`frame_failed`/`page_overview`/`not_renderable` per rule and image counts. Privacy scan: 14 string values, 0 suspicious, 0 percent figures, 0 file-like, 0 numeric-only, 0 dimension-like, 0 too-long; 0 float values. |
| `docs/deepseek/QUEUE.md` | EV-7A `Status` cell only (`READY` → `IN_PROGRESS` → `AWAITING_REVIEW`). |

Private artefacts: `%TEMP%\kilo\ev7a\index.json` (28 sample records: sample id, signal,
family, severity, review status, frame status/class, image names, page locators, evidence-box
count, finding fingerprint) and `%TEMP%\kilo\ev7a\images\*.png` (45 images). The index was
read back only to count records and reconcile image references; each image was opened only by
PyMuPDF to measure a pixel-ink non-blank fraction. No image content was viewed, printed or
described. A second run into a separate temporary root produced an identical public file and
index (ignoring the timestamp).

Deliberately untouched: every production Python/Rust/TypeScript source and test; schema v18;
rule, chain, duplicate, contract, coverage, report and assistant versions; provider, OCR and
VLM paths; `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md` and every
other document; existing EV evidence and tools (imported read-only); `dist/`; the installed
0.9.7 application; `%LOCALAPPDATA%\Teikningayfirferd`; MAIN/PILOT/USB; the held-out family
(not copied, indexed, opened, counted or named).

## 3. Behaviour

None: evidence production only. No user sees anything new and no product judgement is made.

**Census by signal** (latest completed run of each native family; review status of every row
is `unreviewed`).

| Signal | Total | Severity | With source evidence box | Without box |
|---|---:|---|---:|---:|
| R-D1 `missing_or_unresolved_target` | 25 | inquiry 25 | 25 | 0 |
| R-E1 `unexpected_duplicate_identifier` | 9 | inquiry 8, warning 1 | 0 | 9 |
| R-E2 | 1 | warning 1 | 1 | 0 |
| R-H1 | 1 | inquiry 1 | 0 | 1 |
| R-I1 `conflicting_duplicate_dimension` | 1 | inquiry 1 | 1 | 0 |
| R-J6 | 1 | inquiry 1 | 1 | 0 |
| visual `conflicting_project_identity` | 4 | inquiry 4 | 0 | 4 |
| **Total** | **42** | inquiry 40, warning 2 | **28** | **14** |

38 of the 42 are `findings` rows (35 documentary: R-D1 25, R-E1 9, R-H1 1; the other 3 are
R-E2, R-I1 and R-J6) and 4 are `visual_findings` rows; the 38 figure agrees with the existing
"38 current findings, 35 documentary" statement. There are **0 R-J7 findings** on the
untouched sets, so none could be sampled. "With source evidence box" means at least one
`finding_evidence` row whose page uid resolves through `run_pages`/`run_files` to an existing
source PDF.

**Census by family**

| Family | Pages | Findings | Visual findings | With box | Without box |
|---|---:|---:|---:|---:|---:|
| bench-wcu | 49 | 3 | 0 | 2 | 1 |
| case-USK23020107 | 39 | 4 | 0 | 4 | 0 |
| case-USK23050295 | 2 | 0 | 0 | 0 | 0 |
| case-USK23070155 | 75 | 9 | 0 | 1 | 8 |
| case-USK23100364 | 45 | 0 | 0 | 0 | 0 |
| case-USK24020089 | 31 | 0 | 0 | 0 | 0 |
| case-USK24030047 | 20 | 1 | 0 | 1 | 0 |
| case-USK24100226 | 76 | 0 | 0 | 0 | 0 |
| set-a | 116 | 18 | 0 | 18 | 0 |
| set-b | 44 | 3 | 4 | 2 | 5 |
| **Total** | **497** | **38** | **4** | **28** | **14** |

**Strata and sample** (a signal with 10 or fewer findings is taken whole; a larger signal is
capped at 6 per family and 12 in total, round-robin over families, never two from one page;
fixed seed `ev7a-2026-11-13`).

| Signal | Population | Rule | Sampled |
|---|---:|---|---:|
| R-D1 | 25 | capped | 11 |
| R-E1 | 9 | whole | 9 |
| R-E2 | 1 | whole | 1 |
| R-H1 | 1 | whole | 1 |
| R-I1 | 1 | whole | 1 |
| R-J6 | 1 | whole | 1 |
| visual `conflicting_project_identity` | 4 | whole | 4 |
| **Total** | **42** | | **28** |

Sampled by family: bench-wcu 3, case-USK23020107 2, case-USK23070155 9, case-USK24030047 1,
set-a 6, set-b 7. R-D1 reached 11 of the 12 cap because the page-distinct rule blocked the
remaining R-D1 candidate (case-USK23020107's four R-D1 findings occupy three page sets and one
of them shares a page with an already sampled finding).

**Frame table**

| Signal | Sampled | `frame_ok` | `frame_failed` | `page_overview` | `not_renderable` | Images |
|---|---:|---:|---:|---:|---:|---:|
| R-D1 | 11 | 11 | 0 | 0 | 0 | 26 |
| R-E1 | 9 | 0 | 0 | 9 | 0 | 9 |
| R-E2 | 1 | 1 | 0 | 0 | 0 | 1 |
| R-H1 | 1 | 0 | 0 | 1 | 0 | 1 |
| R-I1 | 1 | 1 | 0 | 0 | 0 | 1 |
| R-J6 | 1 | 1 | 0 | 0 | 0 | 3 |
| visual `conflicting_project_identity` | 4 | 0 | 0 | 4 | 0 | 4 |
| **Total** | **28** | **14** | **0** | **14** | **0** | **45** |

No signal needed the 5 % stop; there are no frame-failure classes to report. 14 images are
box-verified crops (some findings needed up to 3 crops for evidence on more than one page or
in far-apart clusters); 14 findings carry no persisted evidence box and are rendered as
whole-page locators (see heading 5).

## 4. Verified

| Check | Command | Result |
|---|---|---|
| Sample production | `python snapshots\ev1\tools\ev7a_findings_samples.py samples --inventory snapshots\ev0\inventory.json --temp-root %TEMP%\kilo\ev7a --out snapshots\ev1\results_7a.json` | 42 signals counted (38 findings + 4 visual), 28 with a box / 14 without; 28 sampled; frame 14 ok / 0 failed / 14 page overviews; 45 images; privacy 0 suspicious |
| Unit tests | `python -m pytest snapshots\ev1\tools\test_ev7a_findings_samples.py -q` | 6 passed |
| Determinism | second run into a separate temporary root, public payload and private index compared ignoring `generated_at` | public identical: true; index identical: true |
| Images | PyMuPDF reopened all 45 PNGs | 45 files; 0 below 0.5 % ink; 13.4 KB – 3,085.6 KB; 45 index image references = 45 files on disk |
| Private index | `%TEMP%\kilo\ev7a\index.json` | 28 records, all with a status; 28 samples reconcile against the public `sampled.total` |
| Census reconciliation | published file | sum of per-signal totals 42 = 38 findings + 4 visual = `signals_counted`; per signal severity and family sums equal their totals; with box + without box = 42; family sums = 42 |
| Known-finding cross-check | published census vs `AGENTS.md` current-state note | 38 current findings, 35 documentary: identical |
| Scope | `git status --short` | only `docs/deepseek/QUEUE.md` modified; the tool, its test and `results_7a.json` are the only new files |

## 5. Not verified / limitations / assumptions

- No human opened, viewed or adjudicated any image in this session. The images are the
  evidence for the reviewer; this phase deliberately draws no conclusion from them. The only
  programmatic image read was a pixel-ink non-blank check.
- **Box-less findings.** 14 of 42 signals persist no evidence box at all (all 9 R-E1, the one
  R-H1, and the 4 visual project-identity findings). The phase's crop rule cannot be applied
  to them, so the tool renders one whole-page locator per finding from the persisted page
  locator (`finding_drawings.page_uid` for findings, `source_page_uid` for visual findings).
  These images are **not box-verified evidence** and the 700 pt cap is not applied. This is a
  disclosed extension of step 3, not a judgement about those findings.
- The frame guard proves only that non-empty native text exists under the first evidence box
  in the persisted unrotated CropBox frame. It does not prove the box is the right evidence
  or that the finding is correct. The two known frame mistakes (display-frame box on a
  rotated page, CropBox-origin offset) are classified instead of guessed; none occurred.
- Crops are clustered: boxes farther apart than 200 pt on one page are split into separate
  images (largest clusters first, at most 3 per finding) so a far-apart evidence pair is not
  clipped by the 700 pt cap. A finding with more than 3 clusters has its smaller clusters
  outside the images; the private index records every evidence box count.
- 26 images cover 11 R-D1 findings and 3 images cover the single R-J6 finding; the reviewer
  should expect several images per sample where the evidence spans pages.
- The sample is deterministic, stratified and non-blind (the populations were already
  characterised in earlier EV phases). It is not a statistical sample of the families, and it
  cannot estimate a precision rate.
- `visual_comparisons` rows (18 in set-b) exist behind the 4 visual findings but carry no
  finding record and no box; they are not counted as a separate signal.
- The images and index are private under `%TEMP%\kilo\ev7a\` and are not in the repository.
  They contain drawing content; none of it was printed or described in this report.
- `runs.source_root` was used for every family (the EV-0A inventory copy is stale for three
  families, as EV-6B recorded); all 10 families resolved their pages and source files.

## 6. Engineering-claim audit

None: this phase makes no user-visible or report statement inside the product. Every
published number rests on stored evidence:

| Claim | Stored evidence |
|---|---|
| 38 current findings + 4 visual findings | `findings` rows of the latest completed run whose `last_seen_detection_id` is the latest detection row, and `visual_findings` joined to the visual runs of that run |
| 28 with / 14 without a source box | `finding_evidence` rows with non-null coordinates whose `page_uid` resolves through `run_pages`/`run_files` to an existing PDF under `runs.source_root` |
| All 42 `unreviewed` | `findings.review_status` / `visual_findings.review_status` |
| R-D1 25, R-E1 9, R-E2 1, R-H1 1, R-I1 1, R-J6 1 | `findings.rule_id`; severities from `findings.severity` |
| 0 R-J7 | no `findings` row with `rule_id = 'R-J7'` in any of the 10 latest runs |
| Stratum sizes and sampled counts | the deterministic selection over those persisted rows and their persisted page sets |
| `frame_ok` 14, page overviews 14, failures 0 | native words from the source PDF under the first persisted evidence box in the persisted CropBox frame |
| 45 images | one written PNG per planned crop or page locator; each above the non-blank floor |
| No "what the image shows" statement exists | by design; heading 3 has tables only |

## 7. Documentation updated

None. This is a measurement/evidence phase: no behaviour, command, architecture, version or
requirement changed, so no line is added to `CHANGELOG.md`, `TESTING.md`, `AGENTS.md`,
`README.md` or `ARCHITECTURE.md` (the same convention as EV-6A/EV-6B). Queue anchor:
`docs/deepseek/QUEUE.md` → the `EV-7A` `Status` cell.

## 8. Version/schema changes and pinned tests updated

None. No version string (`CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `ASSISTANT_VERSION`,
`DIMENSION_CHAIN_MEMBER_VERSION`, …) changed, no schema change, no production code changed,
and no pinned test assertion needed updating.

## 9. Observations and risks

- The two largest signals (R-D1 25, R-E1 9) are documentary; they are the findings a reviewer
  can judge most cheaply because their evidence is a drawing identifier, not dimension
  geometry. This phase does not judge them.
- Every R-E1 and the one R-H1 finding has no evidence box, so the application's own evidence
  trail for those findings is page-level only (`finding_drawings`). A reviewer cannot zoom to
  the claimed identifier from persisted boxes; that is a product observation, not changed here.
- The 4 visual project-identity findings also have no observation, render or anchor rows;
  their pages resolve, but the visual layer persisted no crop for them.
- The R-D1 page-distinct sampling rule binds before the numeric cap on one family
  (case-USK23020107), because several of its findings share a page. Any future sample of that
  rule should expect fewer than 12 per family even when 6 per family is allowed.
- No build or engineering recommendation is made; the images exist so the reviewer can
  adjudicate the real findings, including the OWNER-2 items (R-J6, R-I1 and the
  project-number inquiries).
- An untracked `docs/deepseek/corpus/INTAKE_SOURCES.md` appeared in the working tree during
  this session. This phase did not create, read or modify it; it is outside the allowed-file
  list and is left untouched. It was absent from `git status` when the session started.

## 10. Confirmation

No production data, installed application or installed database was opened, modified,
migrated, backed up or reindexed. The held-out family was excluded entirely: not copied,
indexed, opened, counted or named. No network call, provider request, OCR inference or
model ran. No installer was built, installed or validated; no `build_release.ps1` ran.
Nothing was committed, staged, pushed or tagged. This phase added only the four intended
paths; the unrelated untracked `docs/deepseek/corpus/` entry (heading 9) was left untouched.
No other queue entry was started, and no queue status other than EV-7A's was edited.

VERDICT: PASS — self-acceptance only, not independent review.
