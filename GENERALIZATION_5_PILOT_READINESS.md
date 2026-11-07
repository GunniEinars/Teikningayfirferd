# GENERALIZATION-5 — Drafter Pilot Readiness

Date: 2026-11-07
Status: **readiness package complete; human pilot PENDING**
Human reviewer decisions recorded: **0**
Manual-vs-assisted measurements recorded: **0**

This record prepares a bounded technical-drafter evaluation of the current
unreleased source application. It does **not** claim that a pilot has run. No
human decision, timing, correctness result or time saving is invented here.

## 1. What is actually established

### 1.1 Installed 0.9.5 pilot baseline

The installed 0.9.5 pilot was built from source commit
`541caf19c51a4af4652970ae2cd275fbfbfd57fb` (build manifest
`dist/phase6c/release/build-manifest-0.9.5.json`). It predates the
GENERALIZATION-4A–4H source work by 46 commits.

| Capability | Installed 0.9.5 pilot | Current source HEAD | Evidence |
|---|---|---|---|
| PDF import, native extraction, printed identity | Yes | Yes | 0.9.5 release records; current run 44/44 pages |
| V1/V2 analysis and dimension annotations | Yes (annotation 2.10.0, index 2.7.4) | Yes (annotation 2.14.0, index 2.9.10) | source constants at both commits |
| Type-level native comparison | Yes (comparison 1.14.0) | Yes (comparison 1.14.0; 13 records / 5 claims) | current contract |
| Human review of findings | Yes | Yes | existing Phase 5C review path |
| Management and detailed PDF reports | Yes (report 1.5.9) | Yes (report 1.5.11) | current report builder |
| Deterministic Results assistant | Yes (assistant 1.3.0) | Yes (assistant 1.3.0) | current UI and engine |
| View-reference inspector | Yes (view-reference 1.1.0, drawing-set-review 1.0.0) | Yes (1.5.0 / 1.1.0) | source constants |
| Cross-drawing revision-difference navigation | **No** | Yes (289 admitted occurrences) | G4G/G4H; current UI |
| Stage-D/E geometric and semantic subject binding | **No** | Yes (886 D/E spans, 2 E subjects) | G4C–G4F; current contract |
| Source-pointer localization | **No** | Yes | G4F; current contract |
| G4H review-coverage presentation | **No** (coverage 1.6.0, contract 1.32.1) | Yes (coverage 1.8.0, contract 1.37.0) | current UI and PDFs |
| Durable qualification sidecar | **No** | Yes (new G5 tool) | `reviewer_workflow.py` |
| Installed G5 build | **No** | **No** | no installer built |

**Do not attribute the current-source 44-sheet figures to 0.9.5.** The 289
admitted view links, 244 distinct view pairs, 191 review items, 886 stage-D/E
spans and the G4H coverage wording are current-source results. The 0.9.5 pilot
was not re-measured on the 44-sheet collection in this session.

### 1.2 Current source baseline

- Source digest of the 44-sheet reference set:
  `6e553d311163cfb1edb41211289fe543bd05a4794e400a4fb3c8aca65c248a45`.
- G4H qualification package digest:
  `f19d72639658e179525c46db1b73a4362416e457349c198126b4e929d02cfade`.
- Engine facts: 13 current comparisons / 5 distinct value claims / all
  `scope=type_level` / `deterministic_native_advisory`; 2,983 annotations
  (1,485 supported, 1,113 ambiguous, 217 observed, 163 refused, 5 partial);
  886 stage-D-or-higher spans on 39 pages (884 D + 2 E); 0 stage-F/G;
  744 reference records; 289 admitted view links; 244 distinct view pairs;
  10 target drawings; 104 target views; 0 target engineering subjects;
  0 comparison-ready property relationships; 191 review occurrences in 26
  groups; 1 stored finding.

### 1.3 Verified in the actual native source application

The current source Tauri/WebView2 development application was run through
`npm run tauri dev` with isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and
`WEBVIEW2_USER_DATA_FOLDER` under `%TEMP%\kilo\generalization_5\gui`. The
application-only CDP target was `http://127.0.0.1:1420/` on port 9338.

Verified through the application:

- 44/44 pages and 1 stored finding on the Results overview;
- the zero-not-clean coverage note and coverage breakdown;
- 13 comparison records and 5 distinct claims, all type-level;
- comparison detail with both PDF panes, values, units, coordinates and the
  explicit type-level identity scope;
- 289 admitted navigation occurrences / 244 view pairs / 10 target drawings /
  104 target views, with the navigation-only note;
- view-reference detail with both PDF panes, the revision difference `G → C`,
  “comparison: not attempted” and no same-entity claim;
- 191 reference-review items in 26 groups (158 target-view-not-located and 33
  source-view-unresolved);
- the deterministic assistant answered “13 comparisons, 5 distinct value
  claims, all type_level, not the same physical unit”;
- restart persistence of the same project, run and counts;
- project isolation: the empty control project showed no primary run,
  comparison or finding data.

Not verified in the native application:

- the native Save As dialog (outside the CDP page target);
- installed/frozen 0.9.5 or a G5 installer;
- dedicated console/exception capture.

The management and detailed report builders were exercised directly through
the same engine builder on the isolated run (5 and 27 pages, text-checked).
The native Save As dialog is not claimed.

## 2. Review package audit

The six GENERALIZATION-4H cases were verified read-only against the persisted
44-sheet run and the authorized source PDFs.

| Case | Source → target | Engine conclusion | Authority | Review intent | Verified |
|---|---|---|---|---|---|
| G4H-Q1 | SHEET-010 → SHEET-018 | Printed callout `1` → unique `1 SNIÐ`; cross-drawing revision difference `G → C`; navigation only | Navigation; no subject; no comparison | positive navigation | **yes** |
| G4H-Q2 | SHEET-010 → SHEET-013 | `TYPELEVEL:U1`, 2000 = 2000 mm, 1:50 | Type-level deterministic native advisory | positive type-level | **yes** |
| G4H-Q3 | SHEET-016 → SHEET-017 | `TYPELEVEL:HEB160`, 190 = 190 mm, 1:50 | Type-level deterministic native advisory | positive type-level | **yes** |
| G4H-Q4 | SHEET-014 → SHEET-020 | Stage-E UPN180 local component; cross-view correspondence withheld; `4 SNIÐ` navigation admitted | Stage-E local subject; navigation only; no comparison | uncertain / withheld | **yes** |
| G4H-Q5 | SHEET-010 → SHEET-013 | `TYPELEVEL:U2`, 1500 = 1500 mm, 1:50 | Type-level deterministic native advisory | caution: type level only | **yes** |
| G4H-Q6 | SHEET-015 → SHEET-023 | Callout `5`; target drawing present; no unique printed target view heading; unresolved | Navigation refusal; no subject; no comparison | negative / refusal | **yes** |

For every case the audit confirmed:

- the source and target PDFs exist and the source sheet/page is registered;
- the source evidence bbox and marker/mark bbox lie inside the page;
- the source view resolves on the source page;
- the target page is registered; the target view resolves for admitted cases
  and is unresolved as expected for Q6;
- the comparison record, annotation keys, text bboxes, mark bboxes, scales and
  authority match the persisted evidence;
- the reference record, target page, marker and bbox match for navigation
  cases;
- the stage-E annotation and withheld cross-view state match for Q4;
- every human decision field is `null`;
- the missing-evidence list is present.

### 2.1 Question neutrality finding

The original G4H questions presuppose the intended verdict in Q1, Q3, Q4, Q5
and Q6 (for example “ekki sem staðfest einingatengsl”, “aðeins
gerðarstigsjafnað en ekki fullyrðing”, “eða á að halda … óstaðfestri”, “má ekki
túlka”). Q2 is neutral.

The G4H package is preserved unchanged as provenance. The G5 reviewer tasks
use neutral rewrites that ask what the evidence supports; all six pass the
conservative leading-wording audit. See
`GENERALIZATION_5_REVIEWER_TASKS.json` → `question_neutrality`.

### 2.2 Case mix

The six tasks are not all engine successes:

- **positive:** Q1 (admitted navigation), Q2 (U1 type-level equality), Q3
  (HEB160 type-level equality);
- **caution:** Q5 (type-level equality must not be read as physical-instance
  identity);
- **uncertain:** Q4 (stage-E local subject with cross-view correspondence
  withheld);
- **negative:** Q6 (unresolved callout).

### 2.3 Source-document handling

Committed evidence uses `SHEET-NNN` labels, view headings, printed marks,
values, units, scales, bounding boxes, counts and short hashes only. It contains
no client drawing number, project identifier, file name, path, drawing image or
drawing content. The source PDFs are read only from the authorized local
corpus. Reviewer-only crops are written under `%TEMP%` and are not committed.

## 3. Executable reviewer workflow

The workflow is
`snapshots/generalization_5/tools/reviewer_workflow.py`. It is separate from
the engine and never writes the review database, comparison, finding or
annotation tables.

Commands:

```powershell
# 1. Verify the six cases against persisted evidence (read-only).
python snapshots\generalization_5\tools\reviewer_workflow.py verify `
  --db <isolated bim_review.sqlite3> --source-root <authorized src> `
  --out snapshots\generalization_5\data\case-audit.json

# 2. Build the neutral reviewer tasks.
python snapshots\generalization_5\tools\reviewer_workflow.py build-tasks `
  --engine-facts snapshots\generalization_5\data\engine-facts.json `
  --out GENERALIZATION_5_REVIEWER_TASKS.json

# 3. Optional reviewer-only evidence crops (red bbox; %TEMP% only).
python snapshots\generalization_5\tools\reviewer_workflow.py render-cases `
  --db <isolated bim_review.sqlite3> --source-root <authorized src> `
  --out-dir <temp>\crops

# 4. Record a human decision (append-only JSONL).
python snapshots\generalization_5\tools\reviewer_workflow.py record `
  --task G5-Q1 --input <reviewer-decision.json>

# 5. Record a manual/assisted trial measurement.
python snapshots\generalization_5\tools\reviewer_workflow.py record-trial `
  --task G5-T1 --input <trial-record.json>

# 6. Rebuild the results from observed records only.
python snapshots\generalization_5\tools\reviewer_workflow.py aggregate `
  --out GENERALIZATION_5_PILOT_RESULTS.json
```

### 3.1 Reviewer steps

1. Open the isolated source application (or the authorized local PDFs).
2. Select the `G4H Authority Audit` project.
3. Use `Niðurstöður → Samanburðir` for Q2, Q3 and Q5; the comparison detail
   shows both PDF panes and the type-level scope.
4. Use `Niðurstöður → Teikningatengsl` for Q1, Q4 and Q6; the reference detail
   shows the printed callout, both views, the revision difference and
   “comparison: not attempted”.
5. For Q4, the DEV dimension inspector shows the stage-E annotation evidence;
   the reviewer-only crop also marks the source bbox.
6. Read the neutral question, answer it independently, then inspect the engine
   conclusion and authority.
7. Record `valid`, `invalid`, `ambiguous` or `cannot_determine`, the
   relationship/subject/property judgments, the reviewer's own rationale and
   the observed timings.
8. Record the engineering interpretation, the missing evidence and any useful
   feature request in their dedicated fields; record the application-quality
   judgments separately from the engineering decision.
9. Save through the append-only workflow; keep a correction as a new record
   with `supersedes`, never by rewriting the original.

### 3.2 Durable provenance and separation

Each decision record carries:

- `human_qualification: true`, `human_judgement: true`,
  `engine_evidence_modified: false`;
- `engine_provenance_sha256` for the exact case engine status;
- `package_sha256` and `source_set_sha256`;
- the reviewer role/label, observed seconds, confidence and rationale;
- the reviewer's engineering interpretation, observed missing evidence and
  feature requests.

`_validate_decision` refuses a missing decision, a non-boolean judgment, a
confidence outside 1–5, a negative observed time, a provenance mismatch and
confidential drawing/file content. The decisions file is JSONL; an existing
decision must be superseded with a reason rather than silently replaced.
Aggregation reads only active human records and leaves every unobserved value
`null`.

### 3.3 What is not built

No in-app qualification panel and no second review database were added. That
would duplicate the existing review platform and risk mixing human and engine
state. The application remains the evidence viewer; the sidecar is the durable
human record. The limitation is that the reviewer must run one command to
record a decision.

## 4. Manual-vs-assisted test design

`GENERALIZATION_5_REVIEWER_TASKS.json` → `manual_vs_assisted` defines six
trials in three pairs:

| Pair | Manual task | Assisted task | Order |
|---|---|---|---|
| navigation | G5-T1 / G4H-Q6 (manual first) | G5-T2 / G4H-Q1 | 1, 2 |
| type-level mark | G5-T4 / G4H-Q5 | G5-T3 / G4H-Q2 (assisted first) | 4, 3 |
| component semantics | G5-T5 / G4H-Q3 (manual first) | G5-T6 / G4H-Q4 | 5, 6 |

- Manual: ordinary PDF reader, authorized source files only.
- Assisted: the isolated source application with the same files.
- Each pair uses different cases, so the reviewer cannot reuse the first answer.
- The plan is 2 manual-first / 1 assisted-first. That is a disclosed
  limitation; a second session or reviewer should reverse the order.
- Metrics: task seconds, source-lookup seconds, navigation steps, decision,
  correctness judgment, engine assertions seen, incorrect/misleading
  assertions, useful evidence highlighted, manual corrections, task supported.
- Correctness is a human judgment. `independent_ground_truth` remains `false`
  unless a second qualified person supplies it.
- Aggregation reports paired observed values only. It never estimates a time
  saving. A difference is labelled as an observed sample, not a general claim.

No values are filled. `GENERALIZATION_5_PILOT_RESULTS.json` records all
measured fields as `null` and lists them under `unmeasured`.

## 5. The remaining 191 navigation questions

Read-only analysis: `snapshots/generalization_5/data/navigation-review-groups.json`.

| Reason family | Groups | Occurrences | Target availability |
|---|---:|---:|---|
| `no_printed_view_label_match` (target drawing present, no unique printed target view heading equals the callout label) | 20 | 158 | `supplied_exact` |
| `source_view_unresolved` (callout cannot be assigned to a grounded source view without guessing) | 6 | 33 | `supplied_exact` |
| **Total** | **26** | **191** | |

The 191 items are **not 191 independent questions**. They are 26 groups in two
persisted reason families. Missing target drawings, ambiguous targets,
ambiguous views and revision-authority conflicts are all zero in this run. The
45 projection-level refusals are a different population: they are all
`source_view_unresolved`, while the drawing-set review classifies printed
callouts only.

Highest-value manual review opportunities, ranked only by persisted occurrence
count and source-drawing breadth (not a new severity score):

| Rank | Occurrences | Source drawings | Reason | Distinct callout labels |
|---:|---:|---:|---|---|
| 1 | 24 | 3 | target view not located | 18 labels |
| 2 | 20 | 7 | target view not located | 5 labels |
| 3 | 19 | 4 | target view not located | 8 labels |
| 4 | 16 | 3 | target view not located | 7 labels |
| 5 | 16 | 1 | source view unresolved | 14 labels |
| 6 | 12 | 4 | target view not located | 6 labels |
| 7 | 9 | 4 | target view not located | 8 labels |
| 8 | 9 | 3 | target view not located | 7 labels |

The two smallest groups are still preserved; no question was suppressed to
reduce the count.

## 6. System usefulness and coverage

Verified through the contract, both PDF builders and the assistant:

- **Extracted information:** 44/44 pages, 2,983 annotations with status
  breakdown.
- **Qualified geometric evidence:** 886 stage-D-or-higher spans on 39 pages.
- **Qualified semantic evidence:** 2 stage-E subjects; 0 stage-F/G.
- **Documentary navigation:** 289 admitted occurrences, 244 distinct view
  pairs, 10 target drawings, 104 target views; navigation-only wording.
- **Type-level comparisons:** 13 records, 5 distinct claims, all
  `type_level`, `deterministic_native_advisory`.
- **Same-instance comparisons:** 0; no claim is made.
- **Advisory review questions:** 191 occurrences in 26 groups.
- **Confirmed findings:** 1 stored finding.
- **Unanalyzed/partial material:** none on this run at the page level; OCR was
  not required (0 pages). The coverage note still says zero proposals do not
  mean a clean engineering review.

Both report kinds contain “Núll tillögur er ekki hrein verkfræðileg yfirferð.”
and the type-level scope note. The detailed report also contains the 289/244
navigation counts. The management report contains the 191/26 and 158/33
reference-review counts and the same zero-not-clean and type-level notes; it
does not print the 289/244 admitted-link counts.

The assistant answered the comparison question with exactly the contract
facts: 13 comparisons, 5 distinct value claims, all type-level, not the same
physical unit. It did not turn navigation into engineering correspondence.

## 7. Native source acceptance and limits

Verified: source/target evidence navigation, revision-difference display,
type-level comparison scope, review coverage summaries, both report builders,
assistant factual accuracy, restart persistence and project/run isolation.

Not verified: reviewer decision recording **inside the app** (the durable record
is the CLI sidecar), native Save As, installed/frozen 0.9.5, a G5 installer,
dedicated console capture and any human decision.

The development parent logged “could not assign bridge child … to the
crash-cleanup job object: Access is denied (os error 5)” on bridge spawn. This
matches the G4H runtime observation; all UI journeys completed and it was not
investigated in G5.

## 8. Verification run

- Focused Python regression: **494 passed** across G4A–G4H, G5 workflow,
  CORE 3A/3B, CORE-Q1–Q12, view references, drawing-set review, reporting and
  the review assistant.
- G5 reviewer workflow tests: **8 passed**.
- Rust: **173 unit + 3 integration passed, 1 ignored, 0 failed**.
- Desktop: typecheck passed; layout contract **146/146**.
- Both production report kinds rendered from the same engine builder and were
  text-checked (management 5 pages, detailed 27 pages).
- Native source app: the journeys listed in §1.3.
- No external provider, cloud call, OCR inference, VLM inference, schema
  migration, installer, release, push, tag or MAIN/USB modification.

The single-process full Python suite and the isolated per-file full suite were
not run. The known baseline failures were not re-run. The focused suite and the
native journeys are the G5 evidence.

## 9. Completion gate

The application is ready for a bounded, meaningful technical-drafter
evaluation:

- the six cases are verified against persisted evidence;
- the reviewer questions are neutral;
- the evidence can be opened in the application and in reviewer-only crops;
- a durable, append-only, provenance-bound human record can be written;
- the engine facts, human judgments, measured values and unmeasured values are
  kept distinct;
- no engineered relationship or benchmark result is manufactured.

The pilot itself is **PENDING**. It is complete only when a qualified reviewer
supplies the six decisions and the manual/assisted observations.

## 10. Non-claims

- No human qualification has been performed.
- No time saving has been measured or claimed.
- No new engineering comparison, subject identity, finding, schema, provider,
  OCR, VLM or installed release is part of G5.
- The current-source figures are not 0.9.5 figures.
- The 44-sheet reference collection is one authorized native set; the counts
  are not a general statement about all drawing packages.

## 11. Exact change evidence

No application/engine production behaviour changed. There is no change to
`bim_review_engine/bim_engine/*`, the comparator, evidence store, schema,
provider path, OCR/VLM models, scheduler, Rust shell, desktop frontend,
installer or installed data. The version constants are unchanged:
`CONTRACT_VERSION 1.37.0`, `COVERAGE_VERSION 1.8.0`,
`VIEW_REFERENCE_VERSION view-reference/1.5.0`,
`DRAWING_SET_REVIEW_VERSION drawing-set-review/1.1.0`,
`REPORT_VERSION 1.5.11`, `ASSISTANT_VERSION 1.3.0`,
`INDEX_RULE_VERSION 2.9.10`, schema v18.

Added/changed files:

| File | Functions / content |
|---|---|
| `snapshots/generalization_5/tools/reviewer_workflow.py` | `verify_cases` (read-only six-case evidence audit), `build_tasks` (neutral G5 tasks), `_question_neutrality_audit`, `render_case_crops` (reviewer-only `%TEMP%` crops), `_validate_decision` (provenance/confidentiality/field validation), `_validate_trial`, `append_record`, `_active_records`, `_record_is_superseded`, `aggregate`, `_decision_aggregate`, `_trial_aggregate` |
| `snapshots/generalization_5/tools/analyze_navigation.py` | `analyze` (read-only 191-question grouping), `_reason_code` (stable reason-family normalization) |
| `snapshots/generalization_5/tools/prove_usefulness.py` | `prove` (contract, both report builders, assistant checks) |
| `snapshots/generalization_5/tools/launch_g5_gui.ps1` | Isolated source Tauri/WebView2 launch helper (CDP 9338) |
| `bim_review_engine/tests/test_generalization_5_reviewer_workflow.py` | 8 tests for task neutrality, provenance binding, incomplete/confidential refusal, append-only supersession, trial validation, pending and observed-only aggregation, stable reason codes |
| `snapshots/generalization_5/data/*.json` | Sanitized case audit, engine facts, navigation grouping, usefulness proof and regression/native acceptance record |
| `GENERALIZATION_5_PILOT_READINESS.md`, `GENERALIZATION_5_DEVELOPMENT_PRIORITIES.md`, `GENERALIZATION_5_REVIEWER_TASKS.json`, `GENERALIZATION_5_PILOT_RESULTS.json` | Readiness, provisional priorities, neutral tasks and pending results |

The durable human record is a new sidecar
(`snapshots/generalization_5/data/reviewer-decisions.jsonl`), not a database
table. It is intentionally absent until a qualified reviewer records a
decision.
