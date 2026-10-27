# CORE 3B-P — Truthful PDF execution, coverage and provider-usage reporting

**Status:** implemented in source; uncommitted; unreleased; not independently
reviewed. This record is the implementer's evidence, not an acceptance result.

## 1. Verified starting Git state

- Repository: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
- Baseline HEAD: `5a38828aea94c63271c8798a240475a480f9c58d`
- Baseline tree: `1cb22145a87732e93533eb29441ca91b6809893c`
- Core 3B, Core 3B-R and Core 3B-F were already present as uncommitted work.
- No commit, reset, push, merge, installer, release or production-state change was
  made by this slice.

## 2. Root cause of each false PDF statement

### F1 — False "DeepSeek configured but unused / all analysis local"

The report projection asked only `analysis_mode.v2.provider_live`:

```python
"provider_live": bool(v2.get("provider_live"))
```

A V1 run has `analysis_mode.v2 = None`, so `ai.provider_live` was always
`False` for V1, regardless of the persisted `visual_model_responses` rows. The
detailed PDF therefore took the "not live" branch and printed:

- `DeepSeekþjónusta: Uppsett en ekki notuð í þessari lotu`
- `Öll greining í skýrslunni er staðbundin ...`

The authoritative evidence for the accepted legacy V1 run was:

| Field | Value |
|---|---|
| `visual_runs.phase` | `full` |
| `visual_runs.status` | `completed` |
| `visual_runs.provider` | `deepseek` |
| `visual_model_responses` | 8 rows, provider `deepseek`, `transport_status=ok`, `http_status=200`, `ok=1`, `parsed_ok=1` |
| local refusals | 0 |
| scripted responses | 0 |

The configured provider name was treated as the only provider fact. No V1
response accounting was projected into the report contract.

### F2 — Failed visual execution presented as complete

`_execution_status_projection` consulted only:

1. the V2 ledger/record status;
2. the raw run status (`completed`);
3. detection `engineering_complete` / `analysis_coverage`.

It never consulted the authoritative V1 full visual pass. For the accepted null-
provider run, the persisted evidence was:

| Field | Value |
|---|---|
| `visual_runs.phase` | `full` |
| `visual_runs.status` | `completed_with_failures` |
| `visual_tasks` | 3 rows, all `failed` |
| `visual_coverage` (page) | 2 rows, both `failed` |
| `visual_model_responses` | 3 rows, provider `deepseek`, `transport_status=refused`, no HTTP status |
| `analysis_mode` | V1 (no V2 record) |

Because the detection stage had completed and had findings, the PDF printed
`Framkvæmdarstaða: Lokið` and `Full verkfræðileg þekja`. Separately, the detailed
`Líkan í beinni notkun` line read `analysis.is_live`, which is the **configured**
visual-run flag (`is_live=1` for the configured DeepSeek provider), not evidence
of a provider response. The same run had zero external responses and three local
refusals, so `já` was false.

## 3. Exact modified functions and source files

| File | Functions / areas |
|---|---|
| `bim_review_engine/bim_engine/review_contract.py` | New `_v1_visual_projection`, `_v1_visual_coverage_limitations`; `_analysis_mode_projection` now returns `analysis_mode.v1` for V1 and `None` for V2; `_detection_coverage_projection` accepts `visual_gap_limitations`, forces `engineering_rules=partial`, emits `visual_pass_complete`/`visual_pass_limitations`; `build_review_contract` adds top-level `v1_visual` and `provider_accounting`; `CONTRACT_VERSION` 1.23.0 → **1.24.0**. |
| `bim_review_engine/bim_engine/report_pdf.py` | `collect_report_data` builds `ai.provider_state`/`provider_accounting` and confirmed-usage fields; `_execution_status_projection` adds V1 full-visual precedence and partial-coverage labels; `_limitations` adds `_v1_visual_limitation_lines` and `_provider_limitation_lines`; new `_v1_visual_callout`, `_provider_mode_label`; `_ai_section` branches on configured/attempted/used/scripted/offline/no-pass/unknown; management/detailed summaries and callouts use the shared projection; `REPORT_VERSION` 1.5.4 → **1.5.5**. |
| `desktop/src/types.ts` | Additive `V1VisualProjection` and `analysis_mode.v1` contract type. |
| `desktop/src/review_status.ts` | `contractExecutionStatus` consumes `analysis_mode.v1` after raw abnormal statuses, mirroring the PDF precedence. |
| `desktop/scripts/review_status_test.mjs` | Five V1 status scenarios. |
| `bim_review_engine/tests/test_core3bp_pdf_truth.py` | New 17-test regression matrix. |
| `bim_review_engine/tests/test_stage4b_p1_provenance.py` | Contract-version assertion advanced to 1.24.0. |

No change to the dimension comparator, revision identity admission, OCR identity
authority, V1/V2 scheduling, visual resume, provider routing, network
authorization, SQLite schema, finding materialization or review persistence.

## 4. Authoritative persisted inputs

The projection reads, for the exact `run_id`:

1. **Analysis mode** — `run_events.kind='analysis_mode_selected'`; a missing record
   is V1.
2. **Latest full visual pass** — `visual_runs WHERE run_id=? AND phase='full'`
   ordered by `started_at`, `visual_run_id`.
3. **Visual task terminal counts** — `visual_tasks.status` for that `visual_run_id`.
4. **Page coverage** — `visual_coverage.scope_kind='page'` status counts for that
   `visual_run_id`.
5. **Task failure reasons** — `visual_task_errors` for that `visual_run_id`.
6. **Provider accounting** — `visual_model_responses` joined to `visual_runs` for
   the same `run_id`; grouped by provider/transport/HTTP/ok/parsed_ok. A response
   is external only when it is not a local/null/deterministic/scripted provider
   and is not a local refusal. The reporting scope never crosses runs.
7. **Detection coverage** — the existing `analysis_coverage` projection, reused;
   a recorded failed/incomplete full visual pass adds explicit partial-coverage
   limitations and `engineering_rules=partial`.
8. **Findings/reviews** — the existing finding store; the execution fix does not
   create, delete or rewrite findings.
9. **Source freshness** — the existing `source_freshness` projection; a stale run
   remains historical and its execution limitation remains visible.
10. **V2 authority** — `analysis_mode.v2` remains the durable V2 ledger/record
    projection; V1 visual accounting is never mixed into it.

## 5. Before / after report-contract mapping

| PDF statement | Before | After |
|---|---|---|
| `Framkvæmdarstaða` | V2 status → raw run status → detection completeness | V2 first; raw failed/stopped/interrupted/paused/running next; then `analysis_mode.v1.execution_status`; `completed` only when the latest full visual pass is complete (or no full pass exists) |
| `Verkfræðileg þekja` | `analysis_coverage.overall_status` only | Explicit visual-gap labels (`Hlutaþekja - N af M sjónrænum verkum mistókust`, `... mistókst`, `... stöðvaðist`, `... óþekkt`) plus the existing detection coverage; cross-view gap and visual gap are both named |
| `Greiningarhamur` (management) | `Staðbundin` + `lifandi AI` only if V2 provider_live | `_provider_mode_label`: external / attempted-refused / scripted / offline / configured-not-invoked / no visual pass / unknown |
| Detailed AI table | `provider_live` branch | `provider_state` branch with configured/attempted/used/unknown counts |
| `Líkan í beinni notkun` | `analysis.is_live` (configured flag) | `ai.provider_used` (confirmed external responses) with state-specific wording |
| Limitations | `analysis.is_live` → "all local" or "external model" | `_provider_limitation_lines` + `_v1_visual_limitation_lines`; no "all local" claim for external/unknown/configured-only states |
| Results header | raw run status / V2 only | `contractExecutionStatus` consumes `analysis_mode.v1` with the same precedence as the PDF |

## 6. Execution / coverage / provider truth matrix

| # | Scenario | Persisted authority | Contract result | PDF result |
|---|---|---|---|---|
| 1 | V1 legacy online, 8 DeepSeek HTTP 200 | full/completed, 8 external responses | `execution=completed`, `provider=external_confirmed`, external=8 | "staðfest utanaðkomandi AI (8)", 8 responses, HTTP 200: 8; no "configured but unused"/"all local" |
| 2 | V1 configured provider, 0 requests | full/completed, no response rows | `provider=configured_not_invoked` | "Uppsett en engin köllun"; no external claim |
| 3 | V1 live attempt, local refusal | full/completed_with_failures, 3 refused rows | `provider=attempted_refused_locally`, external=0 | "3 tilraun(ir) hafnað staðbundið"; no external claim |
| 4 | V1 null provider | full/completed, provider `null` | `provider=offline_local` | local/offline; no live claim |
| 5 | V1 scripted fixture | full/completed, 3 scripted rows | `provider=scripted_local` | "prófunarsvör"; no live/external claim |
| 6 | V1 visual completed | full/completed, 3/3 tasks, 2/2 pages | `execution=completed`, coverage complete | `Lokið`, `Full verkfræðileg þekja` |
| 7 | V1 visual completed_with_failures, 3 failed | full/completed_with_failures, 3 failed tasks, 2 failed pages | `execution=completed_with_failures`, coverage partial | `Lokið með villum - 3 af 3 ...`, `Hlutaþekja`, findings preserved |
| 8 | V1 visual failed before success | full/failed, 3 failed tasks | `execution=failed` | `Mistókst - sjónræn greining tókst ekki`, partial |
| 9 | Detection succeeded, later visual failed | detection complete + full/failed | execution failed; finding ids unchanged | same findings remain visible; no fabricated execution finding |
| 10 | V2 explicitly offline, 0 requests | v2 record, provider_live false, live_requests 0 | `provider_state=offline_local` | local/offline; no external claim |
| 11 | V2 partial (local OCR unavailable) | v2 engineering_complete false, 4 unresolved | `completed_with_limits` | `Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta`, `Hlutaþekja - 4 óleyst atriði` |
| 12 | V2 failed with earlier findings | v2 execution failed | `failed` | `Mistókst`, V2 failure callout, findings preserved |
| 13 | Provider accounting absent | no `visual_model_responses` table | `provider_state=unknown`, accounting unavailable | "Óvíst"/"Ekki staðfest"; no local claim |
| 14 | Historical run, limited metadata | no visual rows | `provider_state=no_visual_pass` | "engin sjónræn AI-keyrsla skráð"; no local/external overclaim |
| 15 | Current vs stale historical | source hash changed after detection | stale counts, execution limitation retained | stale warning + `Lokið með villum` + counts |
| 16 | Repeated report generation | unchanged records, fixed generated_at | identical contract | byte-for-byte identical extracted text |

## 7. Focused regression results

New suite: `bim_review_engine/tests/test_core3bp_pdf_truth.py` — **17 passed**.

Also run:

- `tests/test_core3af_failure_propagation.py`
- `tests/test_core3b_cross_revision.py`
- `tests/test_report_export_honesty.py`
- `tests/test_phase5d_report.py`
- `tests/test_offline_core2rf.py`
- `tests/test_pdf_template.py`
- `tests/test_phase27_pdf_localization.py`
- `tests/test_offline_core1r.py::test_ocr_assisted_finding_producer_review_and_pdf_label`
- `desktop/scripts/review_status_test.mjs` — 13 scenarios
- `desktop` `npm run typecheck`

The full Python suite passed: **2406 passed, 14 skipped** (22:21).

## 8. Rendered PDF verification

Both production PDF kinds were generated by `build_review_report_pdf` from
**copied** versions of the accepted Core 3BF isolated evidence databases. No
provider activity was regenerated and no production data was opened for writing.

| Evidence run | Management PDF | Detailed PDF | Rendered inspection |
|---|---|---|---|
| `changed-v1` (8 DeepSeek HTTP 200) | `Staðbundin greining + staðfest utanaðkomandi AI (8)`, `Lokið`, `Full ...; niðurstöður til yfirferðar`; limitation "8 svar/svör bárust frá deepseek" | AI table: 8 confirmed responses, HTTP 200: 8, 8 parsed, 0 local refusals, 0 scripted; no "Uppsett en ekki notuð" | pages 2/5 (management) and 6/9 (detailed) rendered and inspected; no clipping/overflow |
| `changed-v1-null` (3 failed visual tasks) | `Lokið með villum - 3 af 3 ...; 2 blaðsíður mistókust`, `Hlutaþekja ...`, explicit `V1 SJÓNRÆN GREINING` callout; both findings visible | AI table: "Uppsett; 3 tilraun(ir) hafnað staðbundið", 0 confirmed external responses; no "Líkan í beinni notkun já" | pages 2-3/5 and 3-9/9 rendered; no clipping/overflow |
| `changed-v1-fixture` | local scripted label | "Staðbundin prófun (scripted fixture)", 3 scripted responses, no external claim | pages inspected |
| `changed-v2` | "Staðbundin greining (engin AI-sending)" | "Staðbundin greining (engin utanaðkomandi sending)", "Öll greining ... staðbundin" | pages inspected |

Structural check: every text span in every inspected page was inside the page
bounds; no text overflow was detected. The null-run callout and long limitation
paragraphs wrapped onto the following lines without clipping.

## 9. Preserved findings and limitations

- The two V1 `revision_dimension_change` findings remain present with the same
  finding ids before and after a later visual failure. The PDFs still contain
  `Breyting á málsetningu milli teikningaútgáfa` and `COLUMN TYPE S2`.
- The phase-3 duplicate-identifier finding remains present.
- No finding is created for a failed visual task. The execution failure is
  reported as execution/coverage, not as an engineering finding.
- Existing V2 offline, partial and failed behavior is unchanged and remains
  visible.
- Existing limitations (OCR fusion disabled, native evidence complete, unresolved
  references, drawing-set scope, review disclaimer) are retained; the new visual
  gap and provider-truth lines are additive.

## 10. Remaining unknown or unverified behavior

- **Independent acceptance is not performed here.** This record is the
  implementer's evidence only.
- **Installed/frozen shell not exercised.** The PDFs were produced by the
  production Python report builder against copied isolated evidence databases.
  The Tauri/WebView2 UI was not re-run for this slice; the Results status helper
  and TS contract were typechecked and unit-tested against the same contract.
- **Legacy accounting.** A database without `visual_model_responses` is reported
  as `unknown`, not as zero. This is intentional fail-closed behavior.
- **HTTP 200 is not inference quality.** The report states that confirmed
  responses prove communication, not that every response produced useful
  engineering output, and it makes no claim about what content was sent.
- **V1 provider accounting scope.** It is scoped to the selected run's
  `visual_runs`/`visual_model_responses`; it does not attempt to reconstruct
  provider activity from ambient credentials or configuration.
- **No live provider request** was made by this slice.

## 11. Final Git and working-tree state

- HEAD/tree unchanged from the verified baseline.
- No commit, reset, push, merge, installer or release.
- This slice's files:
  - `CORE3BP_PDF_TRUTH_CORRECTION.md` (new)
  - `bim_review_engine/bim_engine/review_contract.py`
  - `bim_review_engine/bim_engine/report_pdf.py`
  - `bim_review_engine/tests/test_core3bp_pdf_truth.py` (new)
  - `bim_review_engine/tests/test_stage4b_p1_provenance.py`
  - `desktop/src/types.ts`
  - `desktop/src/review_status.ts`
  - `desktop/scripts/review_status_test.mjs`
  - `CHANGELOG.md`, `AGENTS.md`, `ARCHITECTURE.md`, `TESTING.md`
- Pre-existing uncommitted Core 3B / 3B-R / 3B-F source and evidence remain in
  the working tree and were not reverted or rewritten.
- Full Python suite: **2406 passed, 14 skipped** (22:21). The 17-test focused
  suite and the 21-test V2/OCR focused set were re-run on the final code after two
  conservative V2 unknown-count display fallbacks; the full-suite run predates
  those two string-only fallbacks.

**CORE 3B-P IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**
