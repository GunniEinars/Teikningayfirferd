# CORE 3B-F — FINAL INDEPENDENT ACCEPTANCE
## OCR identity authority, phase-scoped visual resume, and offline provider isolation

**Date:** 2026-10-27  
**Role:** Independent acceptance reviewer (Python engineering analysis, Windows Tauri/Rust, offline security)  
**Scope:** Bounded acceptance of Core 3B-F (`F1` OCR identity authority, `F2` phase-scoped visual resume) plus the mandated offline-provider investigation. No source changes were made during this review.

---

## 1. Verified Git and source state

| Item | Observed | Expected | Result |
|---|---|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` | authoritative root | PASS |
| HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` | `5a38828aea94c63271c8798a240475a480f9c58d` | PASS |
| HEAD tree | `1cb22145a87732e93533eb29441ca91b6809893c` | `1cb22145a87732e93533eb29441ca91b6809893c` | PASS |
| Working tree | 37 entries: 25 modified tracked files + 12 untracked docs/fixtures/snapshots | Core 3B/3B-R/3B-F uncommitted | PASS |
| Source changes by reviewer | none | none | PASS |

The reviewed implementation is the uncommitted Core 3B/F working tree. The only file created by this review is this report. Temporary harnesses and copied databases were kept outside the repository under `%TEMP%\kilo\core3bf-accept\`. No evidence database, installer, production data, installed state, `DEMO21`, or `SLN21` was written.

**Changed source files inspected (Core 3B-F relevant):**
`native_dimension_comparison.py`, `drawing_identity.py`, `visual_controller.py`, `report_pdf.py`, `review_contract.py`, `detection.py`, `desktop/bridge/bim_bridge.py`, `desktop/src-tauri/src/jobs.rs`, `desktop/src/views/verkefni.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`, `desktop/scripts/layout_contract_test.mjs`.

**Reporting basis**

- **PROVEN:** observed from source, runtime, persisted SQLite rows, production bridge output, or production report builder output.
- **IMPLEMENTED:** the uncommitted Core 3B-F source changes.
- **VERIFIED:** independently exercised in this review.
- **NOT VERIFIED:** requires an environment, GUI action, installed build, or provider path not exercised here.

---

## 2. F1 — OCR identity authority

### 2.1 Implementation inspected

The authority gate is in `native_dimension_comparison._revision_pair_proof` and its helpers. The decisive order is:

1. explicit revision present, distinct, non-ambiguous, non-placeholder;
2. **printed title-block identity**: complete, unambiguous, not filename-only, origin `native` or `fused`, and `ocr_only_titleblock_identity` false;
3. **required field authority**: every persisted revision origin and every project origin must be exactly `native`; missing/unknown/`ocr`/`fused` fails closed;
4. identity proof, current source bytes, equal normalized printed identifier, same non-empty project;
5. positively agreeing drawing context (discipline/type/category), with no conflict.

`drawing_identity.py` additively persists `evidence_json.titleblock_field_origins` from the existing per-field evidence origin. A legacy identity with no origin map fails closed. The refusal categories are persisted and counted:

- `revision_pair_printed_identity_missing`
- `revision_pair_printed_identity_ambiguous`
- `revision_pair_printed_identity_ocr_supported`
- `revision_pair_printed_identity_authority_unproven`
- `revision_pair_evidence_authority_unproven`
- `revision_pair_base_unproven`
- `revision_pair_identity_unproven`
- `revision_pair_source_unproven`
- `revision_pair_project_unproven`
- `revision_pair_context_unproven`

### 2.2 Independent matrix

The matrix below was exercised against the production detection path. The independent harness (`f1_authority_matrix.py`) built a disposable changed pair, patched only the persisted identity evidence to the exact production shape, ran `DetectionController.detect`, and queried `visual_findings`, `visual_comparisons`, and `native_dimension_comparison` from SQLite.

| # | Case | Expected | Observed | Result |
|---|---|---|---|---|
| 1 | Native title-block identity both sides | admit | 2 admitted, 2 `revision_dimension_change` findings | PASS |
| 2 | Fused identity both sides, native fields | admit | 2 admitted, 2 findings; evidence origin `fused`, `ocr_only=false` | PASS |
| 3 | OCR-only identity both sides | refuse | 0 admitted, 2 refused `printed_identity_ocr_supported`, 0 findings | PASS |
| 4 | Native one side, OCR-only other | refuse | 0 admitted, 2 refused `printed_identity_ocr_supported`, origins `{native,ocr}` preserved | PASS |
| 5 | Matching OCR-only identifiers for different drawings | refuse | 0 admitted, 2 refused OCR authority, 0 findings | PASS |
| 6 | Native number, OCR-only revision field | refuse | 0 admitted, 2 refused `evidence_authority_unproven`, revision origin `ocr` preserved | PASS |
| 7a | Missing field-origin map (legacy identity) | fail closed | 0 admitted, 2 refused `evidence_authority_unproven` | PASS |
| 7b | Missing printed-identity origin | fail closed | 0 admitted, 2 refused `printed_identity_authority_unproven` | PASS |
| 7c | OCR-only project field under native number | refuse | 0 admitted, 2 refused `evidence_authority_unproven` | PASS |
| 8 | Filename-only identity | refuse | covered by persisted identity tests; refused as missing printed identity, never paired | PASS |
| 9 | Competing printed title-block identifiers | refuse | persisted ambiguity refusal; no finding | PASS |
| 10 | Valid equal pair | no revision finding | 2 admitted, 2 equal comparisons, 0 findings | PASS |
| 11 | Valid changed pair | advisory revision-change inquiry | 2 findings `revision_dimension_change` / `inquiry` / `revision_change`, explicit "not a defect", `revision_order_known=false` | PASS |
| 12 | Repeat detection | idempotent | second detect: 0 inserted, 2 refreshed, 2 findings, 2 comparisons | PASS |
| 12b | Source mutation | freshness withheld, review preserved | contract `stale=true`, `confirmed_current=0`, finding `machine_stale=true`, acceptance/review preserved | PASS |

**Independent harness result:** `F1_MATRIX_OK` (all assertions above). The focused repository suite also passed: `test_core3b_cross_revision.py` (39 cases) and `test_core3bf_resume_phase.py` (2 cases).

### 2.3 Persisted evidence

| Project | Mode | Admitted | Refused | Revision findings | Engineering | Result |
|---|---|---:|---:|---:|---|---|
| CORE3BF Changed V2 | v2_engineering | 2 | 0 | 2 | complete | PASS |
| CORE3BF Changed V1 (live) | v1 | 2 | 0 | 2 | complete | PASS |
| CORE3BF Ocr Only | v2_engineering | 0 | 2 (OCR) | 0 revision; 2 V2 possible-inconsistency findings | partial | PASS for revision authority |
| CORE3BF Mixed Origin | v2_engineering | 0 | 2 (evidence authority) | 0 | partial | PASS |
| CORE3BF Changed V1 Null | v1 | 2 | 0 | 2 | complete | PASS |
| CORE3BF Changed V1 Fixture | v1 | 2 | 0 | 2 | complete | PASS |

The OCR-only and mixed-origin persisted refusal records contain both page UIDs, both printed/normalized identifiers, filename context, ambiguity evaluation, native/OCR origin, field origins and the admission reason. Comparator reorientation swaps sides together; no source/target attribution defect was found. The PDF text for the OCR-only detailed report says explicitly that the printed identity is OCR-only; the management report carries the corresponding partial-coverage limitation. The Results screen shows the partial coverage and the expanded limitation. **Refusal reasons are surfaced accurately in Results and in both PDF formats.**

### 2.4 Boundary observed but not a Core 3B-F revision defect

The OCR-only project still contains two V2 `conflicting_dimension` **possible-inconsistency** findings. They are:

- not `revision_dimension_change` findings;
- `producer=v2_deterministic`, `origin=v2_deterministic_comparison`;
- backed by native tagged chains (`image_evidence=native_tagged_dimension_chain`, `ocr_assisted=false`, `provenance_class=deterministic_native`);
- advisory and explicitly asking whether the two pages are the same component.

The F1 refusal correctly suppresses the cross-revision claim while leaving the separate V2 same-drawing analysis intact. This does not violate the Core 3B-F criterion ("OCR-only identity producing a **revision** finding"). If policy requires OCR-only page linkage to suppress **all** V2 comparisons, that is a broader Core 3B policy change, not this slice.

---

## 3. F2 — Phase-scoped visual resume

### 3.1 Original failure reproduced

A disposable changed pair was extracted/indexed and the deterministic V1 comparison ran. The only visual run was `phase=v1_native_dimension_comparison`; no `phase=full` run existed.

```
VisualRunNotFoundError: no visual run to resume for run-20261027-133258-6e71a780
```

The bridge reproduced the exact pre-fix command `pipeline --step visual --phase full --resume` with `ok=false`. This is the original defect, reproduced independently.

### 3.2 Corrected decision and engine behavior

| Case | Expected | Observed | Result |
|---|---|---|---|
| Fresh full review, no full checkpoint | no `--resume`; new full pass | phase-scoped status `visual_run_id=null`, `status=not_started`; no resume | PASS |
| Comparison-only checkpoint | not a full checkpoint; original resume errors | status null; `--resume` reproduced `VisualRunNotFoundError`; corrected action starts a fresh full pass | PASS |
| Valid paused full checkpoint | resume same run | Rust classifier true; `--resume` passed | PASS |
| Valid stopped full checkpoint | resume same run | Rust classifier true; `--resume` passed | PASS |
| Valid interrupted full checkpoint | resume same run | Rust classifier true; `--resume` passed | PASS |
| Completed full pass | reuse, no re-run | Rust classifier true; same `visual_run_id`, `tasks.run=0`, 3 completed | PASS |
| Wrong phase (`v1_native_dimension_comparison`) | never a full checkpoint | classifier false; no resume | PASS |
| V2 run | keep V2 ledger semantics | V2 bypasses the V1 probe; `--resume` remains V2 | PASS |
| Incompatible/missing checkpoint | fail closed | probe error → resume path; engine refuses; no silent restart | PASS |
| Source modification | require a fresh run / fail closed | normal job: extract fails `ManifestChangedError: Source manifest ... changed ... Start a new run instead of resuming`; contract marks stale and withholds current confirmation | PASS for the product job |

**Independent bridge harness:** after the comparison-only checkpoint, a fresh full pass was created with `phase=full`, `provider=scripted_fixture`, `is_live=false`, `tasks 3/3`, `status=completed`; a second `--resume` reused the same `visual_run_id` with `tasks.run=0`; the two revision findings remained exactly two and were not duplicated.

### 3.3 Rust control path

`full_visual_resume_checkpoint` probes `visual-status --phase full` only when the step is a resume and not V2. The pure classifier requires a `visual_run_id`, rejects `available=false`, rejects an explicit non-`full` phase, and accepts paused/stopped/interrupted/completed full runs. A probe error returns `true` (fail closed to the engine's resume check). The engine still raises `VisualRunNotFoundError` if the checkpoint is absent; the job decision does not weaken the engine.

The UI failure path sets `st.failed_step` and `st.error` for the failed step; `verkefni.ts` renders the failing step and the Icelandic job error, and the layout contract asserts the presence of `job.failed_step`, `job.error`, and `analysis.failure.step`. The actual null-run failure screenshot is not present in the evidence set; the visible failure is therefore **code/test verified but not independently re-observed in the GUI** (see §8).

### 3.4 V2 result

The normal V2 offline full review persisted:

- `execution_status=completed`;
- `engineering_complete=false`;
- 5/5 durable tasks completed;
- 4 unresolved mandatory questions;
- `provider_requests=0`, `provider_live=false`;
- Results `Lokið með annmörkum` and the explicit V2 partial warning;
- PDF `Framkvæmdarstaða: Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta` and `Hlutaþekja - 4 óleyst atriði`.

This is truthful partial status, not false completion.

---

## 4. The disclosed DeepSeek incident

The implementer disclosed:

- synthetic project `CORE3BF Changed V1` was given `cloud_authorized=true` with a matching synthetic source fingerprint;
- the first visible-UI **V1** resume sent `cloud:true` and `provider=deepseek`;
- a developer credential was available;
- the run made **8 DeepSeek HTTP 200 responses** with synthetic PDF images;
- 61 observations, `is_live=1`, 8/8 visual tasks;
- only disposable synthetic data under `%TEMP%\kilo\core3bf\gui` was involved;
- the event is recorded in `snapshots/core3bf/gui-verification.json` and excluded from every no-network claim.

Independent reading confirms the provider accounting:

```
CORE3BF Changed V1:
  provider=deepseek, transport=ok, HTTP 200, count=8
  external_provider_responses=8
  local_refused_provider_responses=0
  scripted_provider_responses=0
```

**Interpretation.** This was the **legacy V1 online path**, not the explicit offline V2 path. The UI's V1 `heild` action is cloud-capable and the synthetic project carried a legacy cloud authorization. The eight calls are consistent with an intentionally selected legacy online mode. They do **not** prove that the explicit offline V2 profile is unsafe. They do prove that:

1. the legacy V1 path can transmit when consent, credential and the V1 request coincide;
2. the no-network claim must be scoped to the explicit offline V2 profile and to the scripted-fixture run;
3. the report must not label the legacy live run as "no external transmission" (see §9, blocker F-1).

The subsequent scripted-fixture V1 resume used `provider=scripted_fixture`, `is_live=false`, 3/3 tasks, and no external responses. It is a clean no-network proof of F2, not a live-provider run.

---

## 5. Actual provider-mode data flow

### 5.1 Normal offline V2 Full Review

Frontend (`desktop/src/views/verkefni.ts`):

```
offline_full_review: true
analysis_mode: "v2_engineering"
ocr: true
cloud: v2LiveAuthorized          // false when no current V2 live consent
provider: v2LiveAuthorized ? "deepseek" : undefined
```

Rust (`desktop/src-tauri/src/commands.rs`):

```
offline_full_review requires is_v2
live_v2 = is_v2 && level == "heild" && req.cloud
```

Only when `live_v2` is true does Rust attach the credential bridge, `BIM_V2_LIVE_CONSENT`, `--authorize`, `--authorize-collection` and `--provider`. When `live_v2` is false, the job uses the plain local bridge and `options.provider` is `None`.

`Bridge::base_command` also removes `DEEPSEEK_API_KEY`, `BIM_V2_LIVE_CONSENT`, V2 dev flags and OCR fusion flags from the child environment; `with_v2_live_consent(None)` performs `env_remove`.

Python bridge:

- `_run_v2_analysis` reads the live consent only from `BIM_V2_LIVE_CONSENT`;
- it builds a provider only when that consent is present;
- with `provider=None`, `run_v2_dev_analysis` performs no provider dispatch and reports deterministic/local results;
- a supplied live authorization without a provider is refused.

### 5.2 V1 visual path

- `_vision_config_from_args` uses `--provider` or defaults to `"null"`;
- `--authorize` / `--authorize-collection` are added only by the cloud branch;
- `_vision_config_from_args` does not read `BIM_PROVIDER` / `BIM_AUTHORIZED` / `DEEPSEEK_API_KEY` from the ambient environment;
- the null provider returns a local refusal; the DeepSeek provider refuses locally when authorization or key is absent.

### 5.3 Direct answers

| # | Question | Answer |
|---|---|---|
| 1 | Can the normal offline Full Review contact an external provider? | **No for the explicit offline V2 profile** (`cloud=false`, no V2 live consent). **Yes only if a current content-bound V2 live consent is recorded**, because the same UI action then sends `cloud=true`; that is an authorized live mode, not an offline-profile breach. The legacy V1 `heild` path is separately online. |
| 2 | Can a stored legacy cloud-consent value override the intended offline mode? | **No for V2.** Rust reads `project.cloud_authorized` only in the non-V2 `req.cloud` branch. V2 live consent is a separate content-bound store. The legacy V1 value can authorize the legacy V1 online request. |
| 3 | Can Resume unexpectedly select a different provider from the original run? | **V1 visual resume refuses a provider mismatch.** A comparison-only V1 checkpoint starts a new full pass with the current request's provider; if that request is the cloud-enabled V1 path, the new pass is online (the disclosed incident). V2 resume keeps its ledger and stays provider-less unless a live consent is presented. |
| 4 | Can an unavailable local OCR runtime trigger external inference? | **No.** `ocr-status` reports `provider_required=false`; the OCR engine is local; there is no provider fallback. |
| 5 | Can failed/incomplete V2 execution fall back to cloud? | **No.** With `provider=None`, V2 does not dispatch; live authorization requires a provider; no fallback path exists. |
| 6 | Are DEV/synthetic provider paths isolated from the offline product? | **V2 dev/synthetic paths:** gated by `BIM_V2_DEV=1` plus an authorized synthetic root; installed builds remove the V2 dev/offline-response variables. **V1 scripted visual fixture:** gated by `BIM_TEST_VISUAL_FIXTURE=1` and a contained `BIM_TEST_VISUAL_ROOT`; it is local and `is_live=false`. The installed `base_command` does not remove the test-fixture variables, so an ambient test hook is a local test-double exposure, not external inference (see L-2). |
| 7 | What enforcement prevents network inference in the offline profile? | **Architectural at the Rust job boundary** (no credential/consent injection; environment removal) plus **configuration** (provider `None`) plus the **engine dispatch condition** (`provider is not None`). |
| 8 | Is that enforcement architectural, configuration-based, or credential-dependent? | **Architectural/configuration for the explicit offline V2 profile; not dependent on missing credentials.** The legacy V1 online path is consent/key-dependent and fails closed without a key. |

**Smallest boundary statement:** the explicit offline V2 profile has an enforceable no-provider boundary. The product's same "Full Review" button can become an authorized live V2 run when a current V2 live consent exists, and the legacy V1 path can be online. Those are product boundaries, not offline-mode failures, but they must be labeled truthfully in the UI/report.

---

## 6. Offline isolation evidence

### 6.1 Blocked-socket harness

The production bridge was run in child processes with a `sitecustomize.py` that blocks every non-loopback `getaddrinfo`, `connect`, `connect_ex` and `create_connection`, logging each attempt to a file. Every child also received:

- `DEEPSEEK_API_KEY=sk-acceptance-offline-sentinel-not-a-real-key` (clearly fake);
- `BIM_PROVIDER=deepseek`, `BIM_AUTHORIZED=1`, `BIM_COLLECTION_AUTHORIZED=1` (ambient override attempt);
- a synthetic app registry with `cloud_authorized=true` and a matching fingerprint (legacy consent present);
- no `BIM_V2_LIVE_CONSENT`, no fixture variables.

**A. Explicit offline V2 full review** (extract/index/detect already persisted; production bridge `pipeline --offline-full-review --offline-ocr --analysis-mode v2_engineering`):

```
provider_requests = 0
provider_live     = false
execution_status  = completed
engineering_complete = false   (4 mandatory questions)
network attempts  = []
```

Persisted V2 provider result rows: `0`. The fake key, ambient provider variables and synthetic legacy `cloud_authorized=true` did not cause a provider request.

**B. Local OCR unavailable** (bogus `--ocr-model-dir`):

```
state=unavailable
available=false
provider_required=false
reason="pinned OCR model files are missing or do not match the manifest"
network attempts = []
```

**C. Default V1 visual step** (no `--provider`, no cloud flags):

```
provider=null
is_live=false
network attempts = []
```

**D. Intentionally selected legacy V1 online mode** (`--provider deepseek --authorize --authorize-collection`, fake key):

```
provider=deepseek
is_live=true
blocked network attempts = 3 × api.deepseek.com:443
HTTP requests that left the machine = 0
visual status = completed_with_failures (honest refusal)
```

This control proves the network blocker itself works: the legacy online mode attempts the external host, while the offline profiles make no attempt. It also proves the legacy V1 boundary is real and must be documented as online.

### 6.2 Persisted source freshness

All six synthetic projects report:

```
source_freshness.status = current
stale = false
source_root_available = true
expected_sha256 == actual_sha256 for both source PDFs
```

The source-mutation test (rewriting `b.pdf` with a changed value after detection) reports `stale=true`, `confirmed_current=0`, finding `machine_stale=true`, with the accepted review/note preserved. This is the correct failure behavior.

---

## 7. Network-blocked/mock transport results

| Scenario | Provider selected | External attempt | HTTP left machine | Result |
|---|---|---|---|---|
| Explicit offline V2 full review | none | none | 0 | PASS |
| Offline V2 with fake key / ambient provider env / legacy `cloud_authorized=true` | none | none | 0 | PASS |
| Local OCR unavailable | none | none | 0 | PASS |
| Default V1 visual step | null | none | 0 | PASS |
| V1 scripted fixture | `scripted_fixture` | none | 0 | PASS (local test double) |
| Intentionally selected legacy V1 online | `deepseek` | 3 blocked `api.deepseek.com:443` | 0 | Boundary documented |

No real cloud consent was enabled in this review. No real provider credential was used. The only credential value present was the fake sentinel above, and it was never sufficient to produce an external response in the offline profiles.

---

## 8. Real GUI observations

The implementer's evidence was produced by the actual current Tauri/WebView2 source app with isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT`, synthetic PDFs and a disposable WebView2 profile (`snapshots/core3bf/`). The screenshots and `gui-verification.json` show:

- V2 normal run: `Lokið með annmörkum`, 3 displayed findings, V2 partial warning, 4 unresolved mandatory questions, `external_requests=0`, `provider_live=false`;
- OCR-only project: partial coverage, 2 refused revision candidates, 0 revision changes, refusal limitation visible;
- mixed-origin project: partial coverage, 2 refused candidates, 0 revision changes;
- V1 fixture resume: successful full pass, 3/3 tasks, findings preserved;
- V1 source freshness: current, SHA-256 matches.

**Independent limitation:** this review did not re-drive the visible GUI click-through. The installed Playwright/WebDriver tooling was not available in this environment, and the implementer's `failure-callout.png` is from the V2 project and predates the null-provider failure run. The null-run failure callout is therefore **not independently visually verified**; the UI failure path is verified at code/layout-test level and the job error plumbing is verified from `jobs.rs` and the contract. The native Save As dialog was not automated. These are **NOT VERIFIED**, not claimed as proven.

---

## 9. Persisted results / PDF reconciliation

### 9.1 Normal V2 offline report — PASS

The V2 PDFs and Results agree with the persisted contract:

- `Framkvæmdarstaða: Tölvuvinnslu lokið; verkfræðileg yfirferð er hluta`;
- `Verkfræðileg þekja: Hlutaþekja - 4 óleyst atriði`;
- 2 cross-revision changes, correctly classified and not relabeled as dimension defects;
- external provider results 0, local/offline correctly reported.

### 9.2 OCR-only and mixed-origin F1 reports — PASS

Both PDF formats contain the explicit OCR/authority refusal text. The detailed report states that the printed identity was OCR-only; the management report carries the partial-coverage limitation. Results shows the same limitation. No revision finding is produced.

### 9.3 V1 failure/live reports — FAIL (blocker F-1)

The current production report builder, reproduced from a copy of the evidence database, still renders:

**`CORE3BF Changed V1 Null`** (full visual pass `completed_with_failures`, 3 failed tasks, 2 failed page-coverage entries; provider accounting 3 local refusals, 0 external responses):

```
Greiningarstaða: Lokið
Framkvæmdarstaða: Lokið
Verkfræðileg þekja: Full verkfræðileg þekja; niðurstöður til yfirferðar
Líkan í beinni notkun: já
Líkan: deepseek-flash (utanaðkomandi sjónræn greining)
```

**`CORE3BF Changed V1`** (8 confirmed DeepSeek HTTP 200 external responses, `provider_live` true in the evidence accounting):

```
Greiningarhamur: Staðbundin greining (engin utanaðkomandi sending)
DeepSeekþjónusta: Uppsett en ekki notuð í þessari lotu
Líkansniðurstöður (utanaðkomandi): 0
Ályktun: Öll greining í skýrslunni er staðbundin ...
```

The first set is a false failure/completion and provider-status statement: the full visual pass failed, the model was not live, yet the report says `Lokið`/`Full` and `Líkan í beinni notkun: já`. The second set is a false external-transmission statement: the run has 8 confirmed external HTTP 200 responses, yet the report says the service was not used and all analysis was local.

**Root cause (proved from source):**

- `collect_report_data` sets `ai.provider_live` only from `analysis_mode.v2.provider_live`; a V1 run has `v2=null`, so every V1 live run is rendered as local/not used;
- `analysis.is_live` is the configured visual-run flag, not proof of an external response; the null run has `is_live=1` but 0 external responses and 3 local refusals;
- `execution_label` uses `engineering_complete or not v2`, so a V1 run with a failed full visual pass is labeled `Lokið`;
- `coverage` uses the deterministic `analysis_coverage` and ignores `data.coverage.passes[].coverage.page_status.failed`;
- `report_pdf._ai_section` branches on `ai.provider_live`, so the V1 live run enters the "local/no external" table.

This is a **truthfulness and Results/PDF consistency defect**, and it is the specific reason this acceptance is not passed. The UI's job/stage status and the evidence JSON are correct; the PDF reporting projection is not.

### 9.4 Review preservation

The focused tests verify accepted human review is preserved by repeat detection and by source mutation (`review_status=accepted`, note preserved; `machine_stale=true`, `current_confirmation=false` after source change). No GUI human-review action was exercised in this review; the test-level behavior is verified.

---

## 10. PASS / FAIL / NOT VERIFIED matrix

| Area | Verdict | Evidence |
|---|---|---|
| F1 OCR-only / mixed / missing-origin authority | **PASS** | independent matrix; 41 focused tests; persisted evidence; Results/PDF refusal text |
| F1 fused identity | **PASS** | fused test + independent harness; field origins native |
| F1 filename-only / competing identifiers | **PASS** | Core 3B-R tests; no pair admitted |
| F1 equal/changed classification | **PASS** | 2 equal → 0 findings; 2 changed → advisory `revision_dimension_change` |
| F1 repeat / source freshness / review preservation | **PASS** | idempotency test; source-mutation contract test; review preserved |
| F2 original `VisualRunNotFoundError` | **PASS** | independently reproduced |
| F2 phase-scoped probe and fresh full pass | **PASS** | bridge status `not_started`; fresh full pass 3/3 |
| F2 paused/stopped/interrupted/completed reuse | **PASS** | Rust classifier tests; engine resume suite; same-ID reuse |
| F2 source modification | **PASS** (product job) | extract fails `ManifestChangedError`; contract stale; direct visual-only command limitation L-1 |
| V2 partial execution truthfulness | **PASS** | 5/5 tasks, 4 mandatory questions, partial coverage; UI/PDF agree |
| Explicit offline V2 provider isolation | **PASS** | blocked-socket harness: 0 provider requests, 0 network attempts |
| Legacy V1 online boundary | **PASS (documented)** | 8 external 200 in evidence; harness reproduced blocked attempts only in the intentional online mode |
| Local OCR unavailable → no provider fallback | **PASS** | `provider_required=false`, `available=false`, 0 network |
| Results refusal/coverage reconciliation | **PASS** | screenshots + contract text + PDF text |
| PDF failure/provider reconciliation | **FAIL** | blocker F-1 (§9.3) |
| Independent GUI click-through | **NOT VERIFIED** | no independent re-drive; implementer screenshots/JSON supporting |
| Full Python suite (2,390/14 skipped) | **NOT VERIFIED** | implementer report; focused 107 + 71 passed here |
| Real OCR runtime | **NOT VERIFIED** | OCR-only evidence uses persisted identity shape, not a live OCR model; no `.venv-ocr` |
| Installed/frozen build, Save As dialog | **NOT VERIFIED** | not exercised |

---

## 11. Confirmed blocker

### F-1 — V1 report projection falsely reports failure completion and provider usage

**Classification:** BLOCKING (truthfulness, Results/PDF consistency, false completion after execution failure, false offline-isolation statement).

**Reproducible facts:**

1. `CORE3BF Changed V1` has 8 confirmed DeepSeek HTTP 200 responses. Both PDF formats say `DeepSeekþjónusta: Uppsett en ekki notuð í þessari lotu`, `Greiningarhamur: Staðbundin greining (engin utanaðkomandi sending)`, and `Öll greining ... er staðbundin`.
2. `CORE3BF Changed V1 Null` has a full visual run `status=completed_with_failures`, 3 failed tasks, 2 failed page-coverage entries, 3 local provider refusals and 0 external responses. Both PDF formats say `Framkvæmdarstaða: Lokið`, `Verkfræðileg þekja: Full verkfræðileg þekja`, and `Líkan í beinni notkun: já`.
3. The current source reproduces both outputs from copied databases via `collect_report_data` + `build_review_report_pdf`; this is not stale evidence.
4. The UI and `gui-verification.json` provider accounting are correct; the defect is the report projection.

**Why this is blocking:** the task requires accurate failure/resume status and Results/PDF consistency, and explicitly lists false engineering completion after execution failure as blocking. A report that states "no external transmission" after 8 external responses, or "full/live" after a failed, locally refused visual pass, cannot be accepted as a truthful offline engineering deliverable. The eight calls are synthetic and disclosed, but the report must still say they happened.

---

## 12. Smallest safe correction boundary for F-1

No provider architecture, scheduler, OCR, schema or finding pipeline change is needed.

1. **Contract projection:** for V1 runs, derive provider accounting from the persisted visual run / provider attempt records (`provider_accounting`: external responses, local refusals, scripted responses), not only from `analysis_mode.v2`.
2. **Execution/coverage projection:** consult the latest persisted `phase=full` visual run and `coverage.passes[].coverage.page_status`; when it is `failed`, `completed_with_failures`, `stopped` or `interrupted`, render `Greining mistókst` / partial coverage instead of `Lokið` / `Full`. Keep the deterministic V1 engineering findings intact.
3. **AI section:** render `Líkan í beinni notkun` and `DeepSeekþjónusta` from actual confirmed external responses / refusals, not from the configured `is_live` flag; if a V1 run used the scripted fixture, say so as local/scripted, not "DeepSeek used".
4. **Regression tests:** render both PDFs for (a) the failed V1 full visual pass, (b) the 8-response V1 live run, (c) the V1 scripted fixture, and assert:
   - `Lokið`/`Full` are absent when the full pass failed;
   - the external-response count is present and non-zero for the live run;
   - `Líkan í beinni notkun` is `nei`/not-live for the null/refused run;
   - the UI/Results and both PDFs agree.
5. **No new provider call, schema migration, or installed-shell change is required.**

The V2 offline report is already correct and must remain unchanged except for any shared helper refactor used to add the V1 projection.

---

## 13. Known non-blocking limitations

- **L-1 — direct bridge `visual --resume` source mutation.** The normal Rust job runs extract first and fails closed with `ManifestChangedError` ("Start a new run instead of resuming"); the contract marks stale and withholds current confirmation. A direct low-level `bim_bridge.py pipeline --step visual --phase full --resume` on a changed source reuses the completed full run because the visual manifest fingerprint is index-based. The product path is safe, but the bridge CLI should not be treated as a standalone source-freshness boundary. Adding a source-freshness check in `_run_visual` would harden it.
- **L-2 — V1 scripted visual fixture is not removed by the installed `base_command`.** It is gated by `BIM_TEST_VISUAL_FIXTURE=1` and a contained `BIM_TEST_VISUAL_ROOT`; it is local, `is_live=false`, and makes no external request. It is a test-hook exposure, not an external-inference path. V2 dev/offline-response variables are removed in installed builds.
- **L-3 — V2 possible-inconsistency findings on OCR-only-linked pages.** The OCR-only project has two V2 `conflicting_dimension` advisory findings backed by native chains; they are not revision findings and the F1 refusal text is present. If policy requires OCR-only page linkage to suppress all V2 comparisons, that is a broader Core 3B policy change.
- **L-4 — V1 legacy online mode.** A legacy V1 `heild` request with `cloud_authorized=true` and a credential can be online; a comparison-only checkpoint creates a new full pass under that request (the disclosed incident). This is an existing product boundary, not an offline-mode failure, but the UI should keep it clearly separate from the explicit offline V2 action.
- **L-5 — V2 live consent auto-selection.** A current content-bound V2 live consent makes the same Full Review button send `cloud=true`. This is an authorized live mode. The explicit offline profile is enforceable by not presenting/clearing that consent; the final offline product should make the no-provider choice explicit rather than implicit.
- **L-6 — GUI coverage.** The visible null-run failure callout, native Save As dialog and installed/frozen build were not independently re-executed. The implementer's screenshots and JSON are supporting evidence only.
- **L-7 — Test coverage scope.** The focused suites passed (107 passed, 1 skipped; 71 passed) and Rust/desktop suites passed (171/1 ignored; 115/115), but the full 2,390-test Python run was not repeated. Real OCR inference was not exercised; OCR-only evidence is persisted identity shape with FakeOcrEngine/patched identities.
- **L-8 — The disclosed 8 DeepSeek calls were not repeated.** They were synthetic, isolated and excluded from the no-network claim. No real client/employer drawing was transmitted in this review.

---

## Final verdict

The Core 3B-F identity-authority and phase-scoped resume corrections are independently verified, and the explicit offline V2 Full Review is isolated from external inference even with a fake key, ambient provider overrides, a synthetic legacy cloud authorization and blocked sockets. The legacy V1 online path is a separate, documented product boundary and is not an offline-mode failure.

The acceptance is blocked by the report projection defect F-1: the PDFs falsely report a failed V1 full visual pass as `Lokið`/`Full` with `Líkan í beinni notkun: já`, and falsely report the disclosed 8-response V1 DeepSeek run as "DeepSeek not used / all analysis local". The UI and persisted accounting are correct; the PDFs are not. The smallest safe correction is bounded to the report contract/PDF projection and its regression tests, with no provider, scheduler, OCR, schema or finding-pipeline change.

**B — CORE 3B NOT ACCEPTED — SPECIFIC CONFIRMED BLOCKER**
