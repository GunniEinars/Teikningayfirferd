# CORE 3B-P — FINAL FOCUSED INDEPENDENT ACCEPTANCE

**Assignment:** Independent verification of the Core 3B-P reporting correction
(`CORE3BP_PDF_TRUTH_CORRECTION.md`), closure decision for Core 3B, and a
release-readiness handoff for the next internal offline Windows installer.

**Reviewer role:** Independent engineering software acceptance / Python–Tauri
contract review / offline release-readiness engineering.

**Date:** 2026-10-27
**Scope:** Bounded acceptance only. No implementation, refactor, installer
build, installation, release, commit, push or merge was performed. The
repository was not modified except for this acceptance record. No provider
request was made.

---

## 1. Baseline and source/patch integrity

| Item | Expected | Observed | Verdict |
|---|---|---|---|
| Committed HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` | `5a38828aea94c63271c8798a240475a480f9c58d` | PASS |
| HEAD tree | `1cb22145a87732e93533eb29441ca91b6809893c` | `1cb22145a87732e93533eb29441ca91b6809893c` | PASS |
| Working tree | Core 3B / 3B-R / 3B-F / 3B-P uncommitted | 42 entries: the expected modified sources/docs/registry files and the expected untracked Core 3B-family documents, tests and snapshots | PASS |
| Implementation present in source | new V1 projection + PDF truth functions | `CONTRACT_VERSION = "1.24.0"`, `REPORT_VERSION = "1.5.5"`, `_v1_visual_projection`, `_v1_visual_coverage_limitations`, `_execution_status_projection`, `_v1_visual_callout`, `_provider_mode_label`, `_provider_limitation_lines`, `_v1_visual_limitation_lines` present | PASS |
| Implementation scope | no comparator/identity/scheduler/schema/OCR/provider-path change | git diff limited to the documented Core 3B-family files; no new schema/migration/provider call introduced by 3B-P | PASS |

No `git add`, `commit`, `reset`, `checkout`, `stash`, `push`, `merge`, installer
build or installation was run. This acceptance record is the only file added by
this review.

### 1.1 Evidence integrity

The implementer's isolated evidence databases under
`%TEMP%\kilo\core3bp\repro-db\` were compared, table by table and row by row,
against the original Core 3B-F GUI evidence databases under
`%TEMP%\kilo\core3bf\gui\engine\`:

| Repro copy | Original GUI database | Result |
|---|---|---|
| `repro-db\changed-v1\bim_review.sqlite3` | `prj-3bf1000000000002\bim_review.sqlite3` | **all tables / all rows logically identical** |
| `repro-db\changed-v1-null\bim_review.sqlite3` | `prj-3bf1000000000005\bim_review.sqlite3` | **all tables / all rows logically identical** |

The source PDFs for those runs still exist and re-hash to the persisted
`run_files.sha256`; `source_freshness.current = true` for both. The evidence
copies are therefore faithful, current, synthetic data — not rewritten history.

Every report in this review was built from a **fresh copy** opened through
`Database.open_readonly()`. The database SHA-256 was unchanged after contract
building and both PDF renders in every case (`db_unchanged_by_readonly_report =
true`). Nothing was written to the evidence databases or to the repository.

---

## 2. Reproduction of the two original defects and corrected outcomes

The two defects are reproduced below at the **authoritative persisted-row and
pre-fix-predicate level**. The old build was not re-executed: reverting the
uncommitted fix is outside this assignment. Instead the pre-fix decision inputs
were evaluated against the persisted rows, which is exactly what the old code
read.

### 2.1 Case A — confirmed external provider activity incorrectly denied

**Persisted authority** (`changed-v1`, run `run-20261027-113934-a387a42e`):

| Fact | Persisted value |
|---|---|
| latest `phase=full` visual run | `vis-20261027-114644-9604edb0` |
| visual-run status / provider / live flag | `completed` / `deepseek` / `is_live=1` |
| tasks | 8 / 8 `completed` |
| page coverage | 2 / 2 `full` |
| `visual_model_responses` | 8 rows, provider `deepseek`, `transport_status=ok`, `http_status=200`, `ok=1`, `parsed_ok=1` |
| local refusals / scripted responses | 0 / 0 |
| finding rows | 2 `revision_dimension_change` (inquiry) + 1 Phase 3 warning = 3; `current=3`, `stale=0` |

**Pre-fix predicate reproduction.** The old projection used only
`analysis_mode.v2.provider_live`. A V1 run has `analysis_mode.v2 = None` (the
database contains 0 `v2_engineering` mode events for this run), so the old
predicate evaluated to `False` even though 8 successful HTTP 200 responses are
persisted. The old detailed PDF therefore printed
`DeepSeekþjónusta: Uppsett en ekki notuð í þessari lotu` and
`Öll greining í skýrslunni er staðbundin …`. **Defect reproduced at the
decision-input level.**

**Corrected outcome (independently rendered):**

| Surface | Observed statement | Verdict |
|---|---|---|
| Contract `analysis_mode.v1.execution_status` | `completed` | PASS |
| Contract `analysis_mode.v1.provider_state` | `external_confirmed` | PASS |
| Contract `analysis_mode.v1.full_visual` | `vis-20261027-114644-9604edb0`, `phase=full`, `completed`, `deepseek`, `deepseek-flash`, `is_live=true`, 8 tasks, 2/2 pages full | PASS |
| Contract `provider_accounting` | `scope="v1_visual_runs"`, `external_provider_responses=8`, `external_ok_responses=8`, `external_parsed_ok_responses=8`, `http_status_counts={"200":8}`, `local_refused=0`, `scripted=0` | PASS |
| Management PDF | `Greiningarhamur = Staðbundin greining + staðfest utanaðkomandi AI (8)`; `Framkvæmdarstaða = Lokið`; `Full verkfræðileg þekja; niðurstöður til yfirferðar` | PASS |
| Detailed PDF | `Staðfest utanaðkomandi svör 8`, `HTTP-staða 200: 8`, `Þar af tæknilega lesin (parse) 8`, `Staðbundin höfnun 0`, `Prófunarsvör 0` | PASS |
| Detailed conclusion | `Staðfest samskipti við utanaðkomandi þjónustu. Það staðfestir ekki að hvert svar hafi skilað nothæfri verkfræðiniðurstöðu og segir ekki eitt um hvaða efni var sent.` | PASS |
| Limitations | `Staðfest utanaðkomandi gervigreindarnotkun: 8 svar/svör bárust frá deepseek…`; `Líkan: deepseek-flash (utanaðkomandi sjónræn greining)` | PASS |
| Forbidden wording absent | `Uppsett en ekki notuð í þessari lotu` and `Öll greining í skýrslunni er staðbundin` absent from Case A PDFs | PASS |
| Findings preserved | 2 revision-change inquiries + 1 Phase 3 warning; no duplication | PASS |

The report does **not** infer useful model conclusions or transmitted content
from HTTP status; it explicitly limits the claim to confirmed communication.
The accounting identifies the correct full visual run and phase (`full`,
`vis-20261027-114644-9604edb0`).

### 2.2 Case B — failed V1 visual execution incorrectly reported as complete

**Persisted authority** (`changed-v1-null`, run `run-20261027-115409-964dab9f`):

| Fact | Persisted value |
|---|---|
| latest `phase=full` visual run | `vis-20261027-115701-5a5cc4d0` |
| visual-run status / provider / live flag | `completed_with_failures` / `deepseek` / `is_live=1` |
| tasks | 3 / 3 `failed` (0 completed) |
| page coverage | 2 / 2 page rows `failed` |
| `visual_model_responses` | 3 rows, provider `deepseek`, `transport_status=refused`, `http_status=NULL`, `ok=0`, `parsed_ok=0` |
| local refusals / external responses | 3 / 0 |
| persisted failure reason | `NotVisualizableError: provider did not return a usable response: refused: No API key available for the configured provider.` |
| raw review run status | `completed` (extraction/detection completed) |
| finding rows | 2 `revision_dimension_change` (inquiry) + 1 Phase 3 warning = 3; `current=3`, `stale=0` |

**Pre-fix predicate reproduction.** The old `_execution_status_projection`
consulted the V2 ledger (absent), the raw run status (`completed`) and detection
coverage (complete). It never consulted the V1 full visual pass. The old PDF
therefore printed `Framkvæmdarstaða: Lokið` and `Full verkfræðileg þekja` even
though 3/3 visual tasks and 2/2 page-coverage rows had failed. **Defect
reproduced at the decision-input level.**

**Corrected outcome (independently rendered):**

| Surface | Observed statement | Verdict |
|---|---|---|
| Contract `analysis_mode.v1.execution_status` | `completed_with_failures` | PASS |
| Contract `analysis_mode.v1.provider_state` | `attempted_refused_locally` | PASS |
| Contract `analysis_mode.v1.full_visual` | `vis-20261027-115701-5a5cc4d0`, `completed_with_failures`, `tasks_failed=3`, `pages_failed=2`, `pages_full=0` | PASS |
| Contract `analysis_coverage` | `overall_status=partially_analyzed`, `engineering_rules=partial`, `visual_pass_complete=false`, visual-pass limitation text present | PASS |
| Provider accounting | `external_provider_responses=0`, `local_refused_provider_responses=3`, `used_external=false` | PASS |
| Management PDF | `Framkvæmdarstaða = Lokið með villum - 3 af 3 sjónrænum verkum mistókust; 2 blaðsíður mistókust`; `Verkfræðileg þekja = Hlutaþekja - 3 af 3 …; 2 blaðsíður mistókust` | PASS |
| Management V1 callout | `V1 SJÓNRÆN GREINING: Lokið með villum - 3 af 3 sjónrænum verkum mistókust og 2 af 2 blaðsíðum mistókust. Fyrirliggjandi V1 samanburðarniðurstöður haldast sýnilegar en krefjast mannlegrar yfirferðar.` | PASS |
| Detailed PDF | `Greiningarstaða = Lokið með villum - 3 af 3 …`; `Líkan í beinni notkun = nei (tilraun hafnað staðbundið)`; `V1 sjónræn greining = Lokið með villum`; `Sjónræn verk = 0 lokið · 3 mistókust · 3 samtals`; `Verkfræðileg þekja = Hlutaþekja` | PASS |
| Detailed AI table | `DeepSeekþjónusta = Uppsett; 3 tilraun(ir) hafnað staðbundið`; `Staðfest utanaðkomandi svör 0`; conclusion `Ekkert utanaðkomandi svar barst; tilraunin var hafnað áður en sending átti sér stað.` | PASS |
| Limitations | `VIÐVÖRUN: Sjónræn greining lauk með villum …`; `Tilraun var gerð að utanaðkomandi gervigreind en henni var hafnað staðbundið (3 tilraun(ir)); ekkert utanaðkomandi svar barst.`; `Uppsett líkan: deepseek-flash (notkun ekki staðfest).` | PASS |
| Findings preserved | 2 revision-change inquiries + 1 Phase 3 warning; no duplicated or invented execution finding | PASS |
| Forbidden wording absent | no `Full verkfræðileg þekja`; no `Líkan í beinni notkun = já`; no false local-refusal denial | PASS |

The report does **not** claim live-model success. It distinguishes attempted,
configured and confirmed usage, and the execution failure is visible in the
header, the coverage card and both PDFs.

---

## 3. Provider and execution truth matrix

| Run | Persisted execution authority | Contract execution | Contract provider state | Confirmed external | Local refusal | Scripted | Engineering coverage | Findings preserved |
|---|---|---|---|---|---|---|---|---|
| `changed-v1` (`run-20261027-113934-a387a42e`) | full pass `completed`, 8/8 tasks, 2/2 pages full | `completed` | `external_confirmed` | **8** (HTTP 200, ok, parsed) | 0 | 0 | complete / `analyzed_with_findings` | 3 (2 revision change + 1 Phase 3) |
| `changed-v1-null` (`run-20261027-115409-964dab9f`) | full pass `completed_with_failures`, 3/3 tasks failed, 2/2 pages failed | `completed_with_failures` | `attempted_refused_locally` | **0** | **3** | 0 | partial / `partially_analyzed` | 3 (2 revision change + 1 Phase 3) |
| `changed-v1-fixture` (`run-20261027-115820-6d7cf629`) | full pass `completed`, scripted provider | `completed` | `scripted_local` | 0 | 0 | **3** | complete | 3 |
| `changed-v2` (`run-20261027-113934-cf9804de`) | V2 ledger `completed` / `insufficient`, 0 live requests, 4 unresolved mandatory | V2 `completed`, `engineering_complete=false` | V2 offline (`provider_live=false`, `live_requests=0`) | 0 | 0 | 0 | V2 partial (`Hlutaþekja - 4 óleyst atriði`) | 3 |

The contract never equates a configured provider with use, and never equates
HTTP 200 with useful engineering output.

---

## 4. Contract / Results / PDF reconciliation

The review contract (`CONTRACT_VERSION 1.24.0`), the Results status projection
(`desktop/src/review_status.ts` via `contractExecutionStatus`), and both
production PDFs (`REPORT_VERSION 1.5.5`) were exercised against the persisted
evidence runs and controlled synthetic copies. The synthetic copies are
disposable probes, not claims about production data.

| # | Scenario | Persisted / probe authority | Contract result | Results status | Both PDFs | Verdict |
|---|---|---|---|---|---|---|
| 1 | Confirmed V1 external activity | Case A: 8 HTTP 200, ok/parsed | `external_confirmed`, `analysis_mode.v1`, `full_visual` = DeepSeek full pass | `completed` | external AI (8); 8 confirmed; no false-local claim | PASS |
| 2 | Configured provider, no observed usage | Case A copy with response rows removed | `configured_not_invoked`; `external=0` | `completed` | `AI uppsett en engin köllun skráð`; `Uppsett en engin köllun eða svar skráð`; no "all local" | PASS |
| 3 | Failed provider attempt | Case B: 3 `refused`, no HTTP | `attempted_refused_locally`; `external=0`, `refused=3` | `completed_with_failures` | refusal disclosed in summary, AI table and limitations | PASS |
| 4 | Null provider | Case A copy with provider `null`, no responses | `offline_local`; `used_external=false` | `completed` | `Staðbundin greining (engin AI-sending)` / `(engin utanaðkomandi sending)` | PASS |
| 5 | Scripted fixture | `changed-v1-fixture` | `scripted_local`; `scripted=3`, `external=0` | `completed` | `Prófunarsvör 3`; no external claim | PASS |
| 6 | Fully successful V1 visual run | Case A | `completed`; 8/8 tasks, 2/2 pages | `completed` | `Lokið`; full coverage; external counts | PASS |
| 7 | Completed-with-failures V1 run | Case B | `completed_with_failures`; 3 failed tasks, 2 failed pages | `completed_with_failures` → `Lokið með annmörkum` | `Lokið með villum`; `Hlutaþekja`; V1 callout | PASS |
| 8 | Failed V1 run with earlier valid findings | Case B copy with full status `failed` | `failed`; coverage partial | `failed` → `Mistókst` | `Mistókst - sjónræn greining tókst ekki`; findings preserved | PASS |
| 9 | Explicit offline V2, zero requests | `changed-v2` | V2 `completed`, `engineering_complete=false`, 4 unresolved; `provider_live=false`, `live_requests=0` | `completed_with_failures` (partial) | `Hlutaþekja - 4 óleyst atriði`; local claim is true; 0 external | PASS |
| 10 | Explicit offline V2, unavailable local OCR | `changed-v2` copy with OCR-unavailable questions / focused test | V2 partial, 4 unresolved; no provider | `completed_with_failures` (partial) | `Hlutaþekja`; generic "required evidence/comparisons unavailable"; local claim true | PASS |
| 11 | Missing provider-accounting records | Case A copy with `visual_model_responses` absent | `unknown`; `accounting.available=false` | `completed` (execution remains truthfully completed) | `Óvíst hvort utanaðkomandi AI var notuð`; `Ekki er hægt að staðfesta hvort …`; **not zero** | PASS |
| 12 | Historical run with incomplete/no visual metadata | Case A copy with visual rows removed | `no_visual_pass`; `full_visual.available=false` | `completed` (detection-only) | `engin sjónræn AI-keyrsla skráð` / `Engin sjónræn greining skráð`; no overclaim | PASS |
| 13 | Stale versus current execution | Case B + copied source with changed byte | `source_freshness.stale=true`; execution remains `completed_with_failures` | stale banner; failure retained | stale warning + `Lokið með villum`; findings re-bucketed as stale, not current | PASS |
| 14 | Repeated PDF generation | Case B rendered twice | identical counts/accounting | n/a | byte-equivalent extracted text and identical counts | PASS |
| 15 | Unknown numerical counts as unknown | V2 copy with `provider_live=true`, `live_requests=0` | `configured_not_invoked`; response count unknown | partial/configured | `Staðfest utanaðkomandi svör —` (not `0`) | PASS |

Cross-run isolation was separately proved: adding a second review run with 5
`deepseek` responses to a Case A copy left the accounting at **8**, did not
change the selected `full_visual` run, and did not leak the other run's data.
The accounting query is scoped by `v1.run_id = ?`.

The Results status mapper was executed against the **real** contract JSON of all
four evidence runs: `changed-v1 → completed`, `changed-v1-null →
completed_with_failures`, `changed-v1-fixture → completed`, `changed-v2 →
completed_with_failures` (V2 partial). This matches the PDF execution labels.

---

## 5. Focused regression evidence (Core 3B-F behaviour preserved)

| Previously accepted behaviour | Evidence | Verdict |
|---|---|---|
| OCR-only drawing identity refused for cross-revision comparison | `test_core3b_cross_revision.py::test_ocr_only_printed_identity_cannot_authorize_a_revision_pair`, `test_wrong_ocr_reading_cannot_pair_two_different_source_drawings`, `test_one_native_and_one_ocr_only_identity_is_refused` | PASS |
| Native and sufficiently corroborated fused identities admitted | `test_matching_printed_identity_with_different_filenames_is_admitted`, `test_fused_native_field_identity_remains_admitted` | PASS |
| Mixed / unknown field authority fails closed | `test_ocr_revision_field_cannot_borrow_native_base_authority`, `test_unverified_or_legacy_identity_origin_fails_closed` | PASS |
| Phase-scoped visual resume | `test_core3bf_resume_phase.py::test_phase_scoped_status_does_not_treat_a_comparison_run_as_full`, `test_resume_without_a_full_visual_run_still_fails_closed` | PASS |
| V1/V2 finding preservation | `test_accepted_human_review_is_preserved_by_repeat_detection`, `test_source_mutation_withholds_current_confirmation_and_preserves_review`, `test_v2_duplicate_projection_does_not_inflate_revision_counts` | PASS |
| Revision changes are inquiries, not design errors | `test_changed_cross_revision_values_are_revision_changes_not_defects`; PDF shows `Fyrirspurn` / `Breyting milli útgáfa — ekki hönnunarvilla` | PASS |
| Explicit offline V2 cannot invoke a remote provider | `changed-v2` persisted `provider_live=false`, `live_requests=0`, 0 external; `test_v2_offline_fixture.py` (16 passed); `test_offline_core2_accountability.py` (6 passed) | PASS |
| Source freshness and historical review remain correct | evidence runs `current=true`, `stale=false`; stale probe retains failure and re-buckets findings; `test_source_mutation_withholds_current_confirmation_and_preserves_review` | PASS |

Executed focused suites (independent run in this review):

- `tests/test_core3bp_pdf_truth.py` — **17 passed**.
- `tests/test_core3b_cross_revision.py` + `tests/test_core3bf_resume_phase.py` — **41 passed** (39 + 2).
- `tests/test_v2_offline_fixture.py` — **16 passed**.
- `tests/test_offline_core2_accountability.py` — **6 passed**.
- Desktop `npm run test:review-status` — **13 scenarios OK**.
- Desktop `npm run test:analysis` — **5 states OK**.
- Desktop `npm run typecheck` — **clean**.

The complete Python suite was **not** rerun in this focused acceptance; the
implementer's claim of 2406 passed / 14 skipped is therefore not independently
re-verified here.

---

## 6. Actual PDF-render verification

Both report kinds were generated by the **production** `build_review_report_pdf`
from read-only copies of the persisted runs, with a fixed `generated_at`. No
report text was hand-edited.

| Evidence run | Management PDF | Detailed PDF |
|---|---|---|
| `changed-v1` | 5 pages, page 2 summary and page 5 limitations inspected | 9 pages, pages 3/6/9 inspected |
| `changed-v1-null` | 5 pages, page 2 summary/callout and page 5 limitations inspected | 9 pages, pages 3/6/9 inspected |
| `changed-v1-fixture` | 5 pages | 9 pages |
| `changed-v2` | 5 pages | 9 pages |

Structural check: every text span in all 8 rendered evidence PDFs lies inside
the page rectangle; **0 out-of-bounds spans**. No clipped or overlapping text
was observed on the inspected pages, including the long V1 warning, the AI
accounting table and the limitation lists.

Confirmed on the rendered pages:

- Case A: `Staðbundin greining + staðfest utanaðkomandi AI (8)`, `Lokið`,
  full coverage, 8 confirmed responses, `HTTP-staða 200: 8`, parse 8,
  local refusal 0, scripted 0; communication-only conclusion.
- Case B: `Lokið með villum - 3 af 3 …; 2 blaðsíður mistókust`,
  `Hlutaþekja`, V1 callout, `0 lokið · 3 mistókust · 3 samtals`,
  `DeepSeekþjónusta = Uppsett; 3 tilraun(ir) hafnað staðbundið`,
  0 external responses, warning and local-refusal limitation.
- Revision findings remain visible and are labelled `Fyrirspurn` /
  `Breyting milli útgáfa — ekki hönnunarvilla`; revision order is not invented.

The **native Save As** interaction was not exercised by invoking the report
builder; it remains **NOT VERIFIED**.

---

## 7. PASS / FAIL / NOT VERIFIED matrix

| Area | Verdict | Basis |
|---|---|---|
| HEAD / tree / patch integrity | **PASS** | exact hashes; expected working tree; implementation present |
| Evidence-copy integrity | **PASS** | logical equality to original GUI databases |
| Case A original defect reproduction | **PASS** | pre-fix predicate reproduced from persisted rows |
| Case A corrected reporting | **PASS** | contract + Results + both PDFs |
| Case B original defect reproduction | **PASS** | pre-fix predicate reproduced from persisted rows |
| Case B corrected reporting | **PASS** | contract + Results + both PDFs |
| `analysis_mode.v1` / `analysis_coverage` / `provider_accounting` | **PASS** | persisted evidence + 15-scenario probes |
| Latest `phase=full` selection | **PASS** | selected full run matches persisted authority in both cases |
| Cross-run data isolation | **PASS** | second-run probe did not change the 8-response accounting |
| Results status projection (mapper) | **PASS** | real contracts mapped correctly; 13 desktop scenarios |
| Results end-to-end GUI rendering | **NOT VERIFIED** | Tauri/WebView2 not exercised in this focused acceptance |
| Management PDF | **PASS** | rendered and inspected |
| Detailed PDF | **PASS** | rendered and inspected |
| Findings preserved / not duplicated | **PASS** | counts `total=3, current=3, stale=0`; no duplicate rows |
| Core 3B-F regression protection | **PASS** | 41 + 16 + 6 focused tests |
| Full Python suite | **NOT VERIFIED** | focused suites only |
| Installed / frozen build | **NOT VERIFIED** | not built or installed |
| Installer / clean-profile / uninstall | **NOT VERIFIED** | out of scope |
| Native Save As | **NOT VERIFIED** | not exercised |

---

## 8. Confirmed blockers

**None.**

No case was found in which:

- confirmed provider communication was denied;
- external usage was claimed without persisted responses;
- a failed V1 visual execution was reported as fully successful;
- a failed required visual scope was reported as complete engineering coverage;
- current findings were suppressed or duplicated by the report change;
- the authoritative contract and the PDFs materially contradicted each other;
- a previously accepted Core 3B identity or resume behaviour regressed.

---

## 9. Non-blocking limitations

1. **Results end-to-end GUI not exercised.** The Results header/summary read
   the corrected contract (`nidurstodur.ts` → `contractExecutionStatus`), and
   the mapper was executed against the real contracts, but no isolated
   Tauri/WebView2 session was launched. Marked NOT VERIFIED, not PASS.
2. **Native Save As not automated.** The production report builder was invoked
   directly; the Windows Save As dialog was not.
3. **Installed/frozen build not tested.** Offline enforcement, OCR packaging,
   Python sidecar loading, upgrade/uninstall and clean-profile behaviour remain
   installer-qualification work.
4. **V1 provider accounting is run-scoped, not pass-scoped.** The contract
   declares `scope="v1_visual_runs"` and aggregates `visual_model_responses`
   across all visual runs of the selected review run. A synthetic same-run
   two-full-pass probe (earlier online pass, latest null-provider pass) showed
   `full_visual` correctly selecting the latest null pass while the run-level
   accounting still reported the earlier 8 external responses and the report
   read `Líkan í beinni notkun = já`. This state is not produced by the normal
   desktop resume path (a provider mismatch fails closed rather than creating a
   second full pass), and it does not deny confirmed communication, but a future
   multi-pass live-provider workflow should scope accounting to the selected
   full pass. Evidence: `%TEMP%\kilo\core3bp-accept\synth\two_full_passes\`.
5. **Legacy latest-full ordering.** `_v1_visual_projection` orders full runs by
   `COALESCE(started_at,'')` then `visual_run_id`. For a legacy run with
   multiple full rows and `NULL started_at`, selection falls back to id order.
   Not observed in the accepted evidence; a `rowid`/`created_at` tie-break would
   be more robust.
6. **Results limitation localization.** The Results coverage card renders
   `analysis_coverage.limitations` raw; the V1 visual-gap sentence is English
   (`Visual analysis pass completed with failures: …`) in an otherwise Icelandic
   UI. The PDFs use the Icelandic `_v1_visual_limitation_lines`. Truth is
   present; wording is not uniformly localized.
7. **V2 coverage field semantics.** `analysis_coverage.visual_pass_complete`
   is V1-scoped; for a V2 run it can be `true` while V2 partialness lives in
   `analysis_mode.v2.engineering_complete` and the PDF V2 note. Consumers must
   read the V2 field; the evidence PDFs do so correctly.
8. **Full suite and frozen UI not re-run.** Focused acceptance only.

---

## 10. Installer-readiness handoff (no implementation performed)

The following are prerequisites for the **next internal offline Windows
installer**; none were performed here.

1. **Local Git checkpoint.**
   - Commit the combined Core 3B / 3B-R / 3B-F / 3B-P working tree in one
     qualified checkpoint (implementation + tests + docs + this record).
   - Record the exact commit SHA and tree before building; tag only after the
     build passes. Do not build an installer from an uncommitted tree.
   - Confirm no confidential/client material or production database is staged.
2. **Offline enforcement in packaged/frozen builds.**
   - The frozen build must fail closed unless the explicit OCR qualification
     marker is present; a normal release must not add that marker.
   - Confirm the packaged runtime cannot reach a live provider in the normal
     offline profile, and that any live path still requires content-bound
     consent. `BIM_V2_DEV` and `BIM_TEST_VISUAL_FIXTURE` must not be active in
     the installed product.
3. **Local OCR runtime and model bundling.**
   - Bundle the pinned local OCR engine/model used by the accepted offline path;
     no network fetch at runtime.
   - Prove the frozen build can run OCR-only and OCR-assisted paths from the
     bundled model, and fails truthfully when the model is unavailable.
4. **Python/Rust/Tauri bridge after installation.**
   - The installed Tauri shell must invoke the frozen Python sidecar with the
     correct isolated data/report directories.
   - Verify the `heild` (offline full review) action carries the explicit
     `offline_full_review` / OCR profile through Rust to the bridge, and that
     the bridge does not silently downgrade the profile.
5. **Frozen Full Review and Resume.**
   - Verify a normal installed full review completes with the accepted
     `extract → index → detect → visual` sequence.
   - Verify Pause/Stop/Resume semantics, genuine resume compatibility, and the
     fail-closed behaviour on a changed source manifest.
   - Verify a deliberate new run on a verified content change preserves the old
     run/findings/reviews as history.
6. **Persistence, currentness and human review.**
   - Additive schema v18 only; no production-data migration from an unverified
     build.
   - Verify source-freshness reconciliation, stale marking, current counts and
     preservation of accepted human reviews after re-index/re-render.
7. **Results and both PDF exports.**
   - Confirm the installed Results screen shows the same execution/provider/
     coverage truth as the contract and PDFs (including the V1 failure badge and
     partial coverage).
   - Confirm management and detailed PDFs render in the installed runtime, with
     correct Icelandic text, no clipping, and the confirmed external-provider
     counts (not "configured but unused").
8. **Windows installation / uninstallation / clean profile.**
   - Install into a disposable Windows profile; verify per-user data location,
     no writes to `%LOCALAPPDATA%\Teikningayfirferd` production state, upgrade
     over a prior build, uninstall leaving user data intact per policy, and a
     second clean install.
9. **Native Save As.**
   - Exercise the actual Save As dialog for both report kinds in the installed
     app; confirm the chosen path, overwrite confirmation and non-ASCII paths.
10. **Remaining verification before handoff to another engineer.**
    - Independent installer qualification (not the implementer), installed-GUI
      end-to-end Results proof, frozen offline enforcement, local OCR bundling,
      Save As, clean-profile install/uninstall, and a documented commit →
      tag → installer SHA-256 trace.
    - Resolve or explicitly accept limitation 4 (pass-scoped provider
      accounting) before any multi-pass live-provider workflow is exposed.

---

## 11. Final recommendation

Core 3B-P corrects both original reporting defects at the authoritative layer.
The persisted evidence, the production contract (`1.24.0`), the Results status
mapper, and both production PDFs (`1.5.5`) agree for the two accepted failure
cases and for fifteen independently exercised scenarios. No confirmed blocker
was found. The remaining gaps are the explicitly out-of-scope installed-GUI,
installer and Save As qualifications, plus the non-blocking scoping and
localization limitations recorded above.

Core 3B is accepted for the bounded source scope. It is ready for a local Git
checkpoint and for the next installer-qualification phase; it is **not** an
installed release and is not independently qualified as an installer.

**A — CORE 3B ACCEPTED — READY FOR LOCAL CHECKPOINT AND INSTALLER QUALIFICATION**
