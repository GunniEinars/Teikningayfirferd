# EV-14C — Release review 3/3: independent adversarial review of the desktop surfaces

## 1. Phase and goal

This is the third and last release-review entry for 0.10.0 (after EV-14A engine and
EV-14B surfaces/contract/reports). It is a **read-only adversarial review** of the
desktop TypeScript surfaces changed since the 0.9.7 build input `943586d`: no
production code, rule, contract, report, schema or UI behaviour is changed. The
goal is to find and prove desktop defects with concrete reproductions, rank them,
and say what could not be broken.

Reviewed tree: `cf29c79` (2026-11-15). The installed 0.9.7 application,
`%LOCALAPPDATA%\Teikningayfirferd`, the sealed and held-out families and the
network/provider were not opened or used. Plainly: this is a **non-author** review,
it is **read-only**, it contains **no fix**, it was **not run as a native GUI**, and
it is **not itself independently reviewed** (self-acceptance only).

## 2. Files changed and files deliberately left untouched

* `desktop/scripts/ev14c_review_probes.mjs` — new (the only source-tree file). 30
  probes: 25 pass, 5 are declared expected defects (4 findings; F1 has two probes).
  Each expected-defect probe asserts the **correct** behaviour, so it turns into a
  normal pass (and must be removed from `EXPECTED_DEFECTS`) when the defect is fixed;
  an unexpected pass is itself a script failure.
* `docs/deepseek/reports/EV-14C.md` — this report.
* `docs/deepseek/QUEUE.md` — this entry's status cell only.
* `CHANGELOG.md` — one line immediately before `## EV-14A-R - ` (there is no
  `## EV-14B - ` heading; the nearest existing one is `## EV-14B-R - `).
* Deliberately untouched: every file under `desktop/src`, `desktop/src-tauri/src`,
  `desktop/bridge`, `bim_review_engine/`, `desktop/package.json` (no npm script was
  added), `dist/`, `snapshots/`, historical acceptance files and all installed data.

## 3. Behaviour

None: measurement only. No user-visible behaviour, contract field, version, schema,
rule, report or test assertion was changed. The probe file is a review artefact and
is not imported by the application.

**What was attacked.** `previous_decision.ts` and its Review-pane use; the whole-set
confirmation path; `review_draft_store.ts`; `state.ts` project open/refresh/poll and
the project-switch race; `findings.ts`/`types.ts` field parity against
`review_contract.py`; the new Icelandic text; `settings.ts`/`settings_remove.ts`
credential removal; `pdf/viewer.ts` focus geometry and the appended R-J7 extent
boxes; the start/resume/cloud path; and the Results error/empty states.

**Automatic on-open actions (state.ts `selectProject`, item 3).** Opening a project
runs exactly these:

| # | Action | Bridge/Rust | Write? | Condition |
|---|---|---|---|---|
| 1 | `loadContract` (`:1119`) | `review-contract` | read | always |
| 2 | `refreshRunStatus` (`:1213`) | `run-status` | read | always |
| 3 | `refreshVisualStatus` (`:1229`) | visual status | read | always |
| 4 | `refreshOcrStatus` (`:1245`) | OCR readiness | read | always |
| 5 | `refreshJob` (`:1270`) | analysis job | read | always |
| 6 | `sweepExpired` (`:932-938`) | none (WebView2 `localStorage`) | removes expired/invalid prefixed drafts | first project selection in the process |
| 7 | `flushDraftSave` (`:941`) | none (`localStorage`) | writes a pending draft | a debounced draft write is pending for the project being left |
| 8 | default review view (`:1009-1020`) | none (state) | selects `unreviewed` or `active` | after the contract loads and only for the still-selected project |
| 9 | `reconcileAbandonedVisual` (`:1027`, `:1045`) | `visual-recover` | **write** | visual status `running`, at least one running task, durable `last_activity_at` older than 120 s, no active job |
| 10 | `reconcileAbandonedRun` (`:1028`, `:1081`) | `run-recover` | **write** | run status `running`, no active job |
| 11 | polling (`ensurePolling`, `:1024`, `:1374`) | job/run/visual status; on completion OCR, contract and project list | read | only when `state.job.active`; `stopPolling` otherwise |

Items 9 and 10 are the known recovery actions and are unchanged from 0.9.7; item 11
re-reads the contract only after a run finishes. No other bridge or Rust call happens
on open or on a timer.

**Invalid or reduced responses.** A `null` contract response (and, by the same first
access, an empty object) is caught and turns into `state.contractError` (the Results
pane shows
`Gat ekki hlaðið greiningargögnum: <message>`, `nidurstodur.ts:404-412`), not a blank
pane or an unhandled rejection. A contract whose findings lack `previous_decision` or
`chain_member`, or whose coverage lacks `identity_coverage`, is handled by null-safe
guards (`?? {}`, `?.`) and renders no banner/coverage rows. The caught error message
is the raw English JavaScript text (observation O3).

**Item 8 quotations (start / resume / cloud).**

(a) *Default start cannot transmit.* `startLocalProjectReview` (`verkefni.ts:55-64`)
passes no cloud option. `startFullReview` (`:747-778`) computes
`const live = v2LiveAuthorized && v2LiveMode;` (`:761`) and adds
`...(live ? { cloud: true, provider: "deepseek" } : {})` (`:766`); `v2LiveMode` starts
`false` (`:71`) and is reset to `false` whenever a project's live consent is loaded
(`:583`). The V1 branch (`:770-774`) is reachable only when `heildReady`
(`:730-734`) is true, which requires `cloudReady`. The Rust command independently
requires `req.cloud`: `let live_v2 = is_v2 && req.level == "heild" && req.cloud;`
(`commands.rs:2969`).

(b) *`cloud:true` needs an explicit content-bound consent for the exact fingerprint.*
`commands.rs:3041-3043` derives `current = cloud_content_fingerprint(&project)` and
matches `state.v2_consents.state(&project.id, &current)`; the V1 path does the same at
`:3118-3119` with `consent_state(&project)`, which compares the stored
`cloud_authorized_fingerprint` with the current content fingerprint and returns
`Stale`/`Required` otherwise (`:3212-3222`). Refusals happen before any run is
created (`:3163-3168`).

(c) *Paused resume is only an explicit click and re-runs `index`; the UI does not say
so.* The button is `resumeAnalysis` → `startFullReview(true)`
(`verkefni.ts:785`, button `:831-841`), disabled while a job is active (`:836`) and
labelled only `analysis.resume` = "Halda greiningu áfram" (`i18n.ts:266`); the
pre-resume notice is only `analysis.resumeAvailable` =
"Hægt er að halda greiningu áfram" (`i18n.ts:350`, `verkefni.ts:2175-2176`). The
level's steps are `["extract", "index", "detect", "visual"]` (`jobs.rs:189-207`) and
`pipeline_args` deliberately sends no `--resume` to `extract`/`index`
(`jobs.rs:1364-1381`), so both re-run. No sentence tells the reviewer that resuming
re-indexes (observation O4).

(d) *Bridge 4-line diff.* `cmd_upgrade_database` now reads
`migration_backup = getattr(db, "migration_backup_path", None)` and adds
`"migration_backup": Path(migration_backup).name if migration_backup else None`
(`bim_bridge.py:375`, `:384-386`): the **basename only** of the backup created by an
additive migration, no path and no credential. Nothing else in the response changes.

**Item 9 (Results error/empty states, static reading).** No run: title
"Engin greining er tengd þessu verkefni." (`results.noRun`, no next action; the
project page holds the start button). Zero findings: "Engar athugasemdir" /
"Þessi greining skilaði engum athugasemdum." plus the coverage card's
"Núll tillögur þýðir ekki hreina verkfræðilega yfirferð. Þekjan hér sýnir hvað var
raunverulega skoðað og hvar gögn vantar." Failed run: the status badge reads
"Mistókst" and, while not active, the warning "Athugaðu: greiningunni er ekki lokið —
niðurstöður ná ekki til allra teikninga."; Results offers no retry (the project page
does). `identity_low`: the engine's Icelandic limitation ("Á N af M blöðum er ekkert
nothæft teikninganúmer …, því var ekki hægt að meta afrit, auðkennavenju og
tilvísanir milli blaða.", `analysis_coverage.py:1027-1047`) appears under
"Takmarkanir greiningar (n)" (the first 20 limitations, `nidurstodur.ts:891-898`),
not as a clean result. R-J7: category "Hlutmál í víddarkeðju stemmir ekki við
teiknaða lengd", a details block "Rúmfræðileg sönnun R-J7" with member/overall
numbers and the sentence "…Ábendingin segir ekki til um hvort hlutmálið eða teiknuð
lengd er rétt og er ekki staðfest hönnunarvilla." Each state is explicit; only the
zero-findings and no-run panes lack an in-pane next action.

## 4. Verified

All commands were run in `desktop/` unless noted. The 14 required checks were run
**before** adding the probe file and again after; both runs are identical: every
script exited 0.

```
before / after:
npm run typecheck            exit 0
npm run test:layout          exit 0, 147/147 checks passed
npm run test:analysis        exit 0 ("5 states")
npm run test:analysis-copy   exit 0 ("11 exact strings, 20 neutral labels")
npm run test:assistant-context exit 0
npm run test:previous-decision exit 0
npm run test:review-draft    exit 0
npm run test:settings-remove exit 0
npm run test:localization    exit 0 ("9 states, 46 reasons, 10 dimension clauses")
npm run test:review-status   exit 0 ("13 scenarios")
npm run test:review-list     exit 0
npm run test:viewer-focus    exit 0 ("8 groups passed")
npm run test:bulk-review     exit 0
npm run test:evidence-context exit 0
=> 14/14 scripts pass, 0 pre-existing failures
```

```
node --experimental-transform-types scripts/ev14c_review_probes.mjs
=> 25 passed, 5 expected defects confirmed, 0 failed, 0 unexpected passes
   (three consecutive runs identical)
```

The script uses `--experimental-transform-types`, not `--experimental-strip-types`,
because it imports the production `pdf/viewer.ts`, whose constructor parameter
property is rejected by strip-only mode; `npm run test:viewer-focus` uses the same
flag for the same reason. All other modules import under either flag.

**Findings table** (all reproduced on synthetic objects; no real drawing or database).

| id | severity | file:line | one-line summary | probe |
|---|---|---|---|---|
| F1 | S2 | `desktop/src/types.ts:1075-1076`; `desktop/src/previous_decision.ts:114-142`; `bim_review_engine/bim_engine/review_carry.py:1096-1115`; `desktop/src/views/teikningayfirferd.ts:1435-1446` | A `chain_gap` carry entry has `status: null` in the engine but is typed `string`; the banner still offers "Nota sem drög", which fills a status-less draft and, on Save, writes an `unreviewed` review event whose note says "Staðfest eftir endurgreiningu. Fyrri ákvörðun: Óþekkt – af – ." | `previous_decision_does_not_offer_prefill_without_a_status`; `previous_decision_status_type_accepts_the_engine_null` |
| F2 | S2 | `desktop/src/state.ts:360-368`, `:470-485`; `desktop/src/review_draft_store.ts:74-80` | "Henda breytingum" cannot discard a draft when `localStorage.removeItem` throws (denied/quota): the failed removal is swallowed, `resetReviewDraft` reloads the same entry, and the draft is restored as dirty again | `discard_draft_is_not_undone_by_a_failed_storage_remove` |
| F3 | S2 (pre-existing since 0.9.7) | `desktop/src/state.ts:1024-1029`, `:1045-1071`, `:1081-1104` | A rapid A→B project switch lets A's still-awaiting `selectProject` continuation evaluate B's loaded visual/run status and issue `visual-recover` and `run-recover` **for A**, then toasts a false recovery sentence while B is selected | `late_project_selection_does_not_recover_the_previous_project` |
| F4 | S2 | `desktop/src/components/settings.ts:357-390` | The AI-key removal confirmation reuses the arming button for the destructive step (`removeDecision(removeArmed, "click-confirm")` in the same element), so a double-click on "Fjarlægja lykil" deletes the stored key without a distinct confirmation gesture | `settings_confirmation_is_a_distinct_control` (static; DOM not run) |

**F1 evidence.** The engine's chain-gap payload is `"status": None`
(`review_carry.py:1102`), while `types.ts:1076` declares `status: string`.
`previousDecisionView` classifies it as `needs` with `canPrefill: true`
(`previous_decision.ts:114`, `:136-142`). The prefill handler calls
`chooseReviewStatus(pd.status)` (`teikningayfirferd.ts:1435-1446`), and `saveReview`
falls back to `draft.status || finding.review_status` (`state.ts:695`), so
`unreviewed` is written with the confirmation note. The probe observes
`canPrefill === true` where `false` is correct.

**F2 evidence.** `discardReviewDraft` clears the stored key and then calls
`resetReviewDraft`, which reloads it (`state.ts:470-485`). Removal failures are
swallowed by design (`review_draft_store.ts:74-80`), so the discarded draft is
restored. The probe drives the real `state.ts` with a storage whose `removeItem`
throws and observes `dirty === true` after discard.

**F3 evidence.** The probe drives the real `selectProject` with A's five reads
delayed 80 ms and B's resolved immediately; B's visual status is `running` with one
running task and a 10-minute-old `last_activity_at`, and B's run status is
`running`. The call log contains `recoverInterrupted("A", "v2_engineering",
"interrupted")` and `reconcileInterruptedRun("A")` (and the corresponding B calls,
so the assertion is non-vacuous). The recovery decision therefore rests on B's
status. The block is unchanged from 0.9.7, so this is a pre-existing release risk,
not a regression introduced by the reviewed diff.

**F4 evidence.** `settings.ts:363-383`: the first click arms and re-labels the same
`removeBtn`; the second click enters the `else` branch and calls
`removeDecision(removeArmed, "click-confirm")`, which returns `shouldDelete: true`
(`settings_remove.ts:35-39`); `api.deleteAiKey()` then removes
`<app_data_dir>/credentials/deepseek_api_key.dpapi` and resets only the non-secret
verification status (`commands.rs:402-410`, `credentials.rs:140-222`). Nothing else
on disk is touched. The DOM event sequence was not run (no GUI); the probe is a
static structural check.

## 5. Not verified / limitations / assumptions

1. **No native GUI.** No Tauri/WebView2 session, no installed 0.9.7, no production
   data. Layout, the actual DOM event order, focus/caret behaviour and the real
   WebView2 storage quota are source/test-level claims only. F4 is static.
2. **F2's failure mode is simulated.** `localStorage.removeItem` throwing was
   injected with a fake storage; the real WebView2 behaviour under denied storage or
   quota pressure was not exercised.
3. **The PDF.js viewport transform was not exercised on a real page.** Only the pure
   `expandFocusRect` was tested (point/zero boxes, reversed and negative extents,
   the 40 pt threshold, a custom minimum). Rotation 0/90/180/270, a cropped page and
   the scroll/offset arithmetic were reviewed by quotation (`viewer.ts:314-386`) but
   not run. `rectToUser`/`pointToUser` are unchanged since 0.9.7.
4. **Malformed JSON was not sent through the Rust command surface.** A `null`/empty
   contract response was simulated at the `api` boundary; the JS-side degradation was
   observed. The Rust `serde_json` parser and the Tauri IPC error path were not run.
5. **The provider/consent path was read, never executed.** No network, no provider,
   no credential was used or displayed.
6. **Contract parity is a static source comparison, not a live contract.** It counts
   keys in the projection source and the UI reads; it does not build a contract from a
   database. The counts are given below.
7. **R-J7 extent boxes are same-page by engine construction.** The UI attributes the
   persisted boxes to `sourceLocations[0]`; the R-J7 basis string
   `same_page_same_view_same_orientation_same_scale_*` and every source
   `EvidenceRef` using one `page_uid` (`dimension_chain_member.py:1201-1257`,
   `:1308-1313`) make that safe today, but the UI does not independently check
   `chain_member.page_uid` against the evidence page. A future rule change could
   break the assumption.
8. **No real candidate population** was adjudicated: the review used synthetic
   findings. EV-14A/B already reviewed the engine's real corpora.

**Field-parity counts (non-vacuity).** The UI reads 13 distinct `f.<field>` names
and 11 distinct `contract.<field>` names in `findings.ts`, `views/nidurstodur.ts`
and `views/teikningayfirferd.ts`; every one is emitted by
`review_contract.py` (0 missing). The projection source contains 30 distinct string
keys in the phase-3 block (21 finding fields, six nested evidence keys and three keys
attached after the projections) and 33 in the visual block; the top-level return dict
has 42 keys. All 16 required `Finding` interface fields are emitted for both finding
kinds (16/16 each). The only UI-read finding field absent from the visual projection
is the optional `rule_id`, and every UI use is guarded.

**Localization coverage.** `npm run test:localization` pins the exact wording of the
presentation contract (`presentation_is.json`), rejects the English word list in its
label sections, and checks that the previous-decision, list-filter and R-J7 i18n keys
exist. It does **not** scan every `i18n.ts` value for English. The probe therefore
checks 33 keys added by this work for English leakage (after removing parameter
placeholders) and checks the truth phrasing ("ekki staðfest hönnunarvilla", "ekki
verið yfirfærð sjálfkrafa"). No untranslated or overclaiming new string was found.

## 6. Engineering-claim audit

This entry adds no engineering claim to the product: it is a read-only review, and
the only new files are a probe harness and this report. The new user-visible strings
reviewed for overclaim are all truthful against the contract they rest on:

* "Fyrri ákvörðun úr eldri greiningu" / "…hefur ekki verið yfirfærð sjálfkrafa"
  rest on `previous_decision` (read-only carry projection, `review_carry.py`); no
  status is changed by rendering the banner.
* "Rúmfræðileg sönnun R-J7" and the four numbers rest on the persisted
  `chain_member` projection (`review_contract.py:313-399`), which copies
  `comparison_json` values without recomputation; the adjacent sentence says the
  indication is not a confirmed design error.
* "Víddarkeðjur skoðaðar fyrir einstakt hlutmál (R-J7)" and the scale-unverified
  sentence rest on `dimension_chain_member_coverage` counts; the coverage block is
  rendered only when the projection is applicable.
* "Fyrri ákvörðun" list badge/filter rest on the same `previousDecisionView`
  predicate as the banner (probe-verified equality).

No new statement implies a physical-instance identity, a defect confirmation, or that
zero findings mean a clean review.

## 7. Documentation updated

* `docs/deepseek/reports/EV-14C.md` (this file) — the review record.
* `CHANGELOG.md` — one line, immediately before `## EV-14A-R - `, recording the
  review, its four S2 findings and that no production change was made.
* `docs/deepseek/QUEUE.md` — the EV-14C status cell (`AWAITING_REVIEW`).
* No `AGENTS.md`, `ARCHITECTURE.md`, `TESTING.md` or `README.md` change: this is a
  read-only review with no behaviour, command, architecture or version change. The
  phase's allowed-edit list is the queue cell and one CHANGELOG line only.

## 8. Version/schema changes and pinned tests updated

None. No version string (`CONTRACT_VERSION`, `REPORT_VERSION`, `RULE_SET_VERSION`,
`INDEX_RULE_VERSION`, `COVERAGE_VERSION`, `ASSISTANT_VERSION`) or schema was
changed, and no pinned test assertion was touched. No npm script was added. The new
probe file is not part of any existing npm script.

## 9. Observations and risks

* **O1 — the project-switch race is older than 0.9.7 (F3).** It is reported because
  the phase explicitly attacks the project-switch race; the recovery block is
  unchanged context in the diff. The clean fix is to re-verify the project at the
  end of `selectProject` (or to move both recovery calls behind the selection
  ticket) rather than reading the shared `state.visualStatus`/`state.runStatus`.
* **O2 — draft storage is browser storage, not the project database.** The draft is
  in the WebView2 origin's `localStorage` under
  `bim.reviewDraft.v1:<projectId>:<runId>:<kind>:<findingId>`, containing
  `version, status, note, baseRevision, savedAt` (TTL 14 days, swept once per
  process at the first project selection). Cross-project/finding leakage is
  prevented by the key (probe-verified). A removed project's drafts are not deleted
  by project deletion; they become stale after 14 days and are removed at the next
  start-up sweep, so they can remain on disk longer if the application is not used.
  Notes are the reviewer's own text (the engine already stores the same note in the
  project DB), so this is not a new class of content, but it is a second local copy.
* **O3 — raw English error text on a null/empty contract response.** The caught
  `TypeError` message is shown verbatim after the Icelandic prefix
  `Gat ekki hlaðið greiningargögnum:`. It is explicit, not blank and not unhandled,
  but it is not localized. EV-14F could map it to a controlled sentence.
* **O4 — resume does not disclose that it re-runs `index`.** The UI says only
  "Halda greiningu áfram" / "Hægt er að halda greiningu áfram". Under the current
  `INDEX_RULE_VERSION` bump this matters for an upgrade: resuming (or starting) is
  what re-indexes an old project, and EV-14B's release decision is to document that
  in the release notes and `LESTU_MIG` rather than add code. This review confirms the
  code path; it does not add the disclosure.
* **O5 — repeated `click-remove` on an armed button** is modelled as "stay armed"
  by `settings_remove.ts`, but the component routes the second click to
  `click-confirm` (F4). The pure test does not model the component's mapping, which
  is why the defect survives the existing suite.
* **O6 — R-J7 printed text may already carry a unit.** `chainMemberDetailSection`
  appends " mm" to `member.printed_text`/`overall.printed_text`
  (`teikningayfirferd.ts:1290-1325`). The rule's own messages also append " mm" to
  the same token (`dimension_chain_member.py:1213-1217`), so the UI matches the
  engine's assumption; no real "`1300 mm mm`" case was produced. Cosmetic, not
  confirmed.
* **O7 — `formatMm`'s `toFixed(1)` branch is unreachable** because
  `Math.floor(value + 0.5)` makes `Math.abs(value - nearest) <= 0.5` always true;
  behaviour is a correct nearest-millimetre rounding, only the fallback is dead.
* **O8 — the localization test's English check is scoped to the presentation
  contract**, not to all of `i18n.ts`; a raw English string added outside those
  sections would pass. The probe covers this work's new keys only.

## 10. Confirmation

No production data was opened or modified: no `%LOCALAPPDATA%\Teikningayfirferd`,
no installed project, no `DEMO21`, no sealed or held-out family. No network or
provider call was made, no credential was read or displayed, no OCR was run, and no
installer, build, tag, commit or push was performed. Only synthetic objects and
source files were read; the probe script writes nothing but its own stdout.
`git status` shows only the two allowed new files, the queue status cell and one
CHANGELOG line. The queue entry is `AWAITING_REVIEW`; no other entry was started.

VERDICT: 4 defects (S1 0, S2 4, S3 0); 25 claims held on non-empty input; 5 not exercised — self-acceptance only, not independent review.
