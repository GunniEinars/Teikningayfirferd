# V2 FIRST LIVE DEEPSEEK SYNTHETIC PILOT — PREPARATION REPORT

Roadmap: `ARCHITECTURE_V2.md` §M (Phase 8 preparation). Status: see §N.

Honesty legend: **PROVEN** = observed from code/runtime/tests here; **IMPLEMENTED**
= production/qualification code added; **VERIFIED** = a specific runtime path was
exercised here; **NOT VERIFIED** = needs another environment/provider/reviewer;
**LIMITATION** = a boundary intentionally left in place.

**No live DeepSeek request is made or authorized by this report.** This is the
preparation and the authorization gate only.

Related authoritative documents: [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (§M),
[PHASE7_V2_REPORT.md](PHASE7_V2_REPORT.md) (§M), [AGENTS.md](AGENTS.md),
[GIT_WORKFLOW.md](GIT_WORKFLOW.md), [CHANGELOG.md](CHANGELOG.md).

---

## A. Git baseline and source revision

**PROVEN.**

- Authoritative repository root confirmed by Git:
  `…\Yfirferð teikninga númera sniða` (the `.git` repo; the accented stale sibling
  `…sníða` was not touched, and an accidental stray directory created by a tool
  typo was removed).
- Baseline on entry: `master` clean and equal to `origin/master` at
  **`b8a1aefe0e0165bdda001bf8e3da54c2e207227e`** (Phase 7 final branch-review
  corrections). `AGENTS.md`, `GIT_WORKFLOW.md`, `ARCHITECTURE_V2.md` (§M) and
  `PHASE7_V2_REPORT.md` (incl. §M) were read before any change.
- The accepted V2 modules (off by default, imported by no production path) and the
  Phase 7 DEV runtime were inspected directly. Working tree was clean on entry.
- The preparation commit and its pushed SHA are recorded in §L.

---

## B. Existing DeepSeek integration assessment

**PROVEN (code reading + targeted tests).** V2 reuses the established V1 provider
infrastructure; it introduces no second HTTP/provider implementation.

| Aspect | Finding |
|---|---|
| Model identity | `DEEPSEEK_MODEL_ID = "deepseek-flash"`; reported version `DeepSeek-V4.1-Flash` (`bim_engine/deepseek.py`). |
| Endpoint / auth | `https://api.deepseek.com/chat/completions`, `Authorization: Bearer <key>`; key read from `DEEPSEEK_API_KEY` at call time (`vision.py`). |
| Multimodal format | OpenAI-compatible `messages` with `image_url` data-URLs and per-image `detail`; JSON Output via `response_format`; thinking via `thinking`/`reasoning_effort`. |
| Credential storage | Per-user Windows DPAPI blob (Rust `credentials.rs`) plus `DEEPSEEK_API_KEY` env fallback; the shell injects the resolved secret into the child **environment only** (never argv) and redacts it from diagnostics. |
| Authorization | `VisionConfig.authorized` + collection-specific consent (`collection_authorized`); the null provider refuses everything by default. |
| Response parsing / validation | JSON recovery, truncation salvage (`finish_reason=length`), schema validation via `visual_schema.validate_discovery`; `recognition_basis` and the four-way evidence ladder preserved. |
| Timeout / retry / rate-limit | `timeout_s` per request; bounded retries (2 by default; **0 for the pilot**); `Retry-After` honoured; `429` classified. |
| Telemetry | `VisionUsage` (input/output/total, cache hit/miss split, reasoning tokens, `finish_reason`, peak/off-peak cost estimate) — stored, safe-for-storage, no secret. |
| Error propagation | `VisionResponse.ok/transport_status/http_status/error`, redacted; never a silent success. |

**Assessment:** the smallest safe V2 integration is to construct this exact
provider through `bim_engine.vision.build_provider` and dispatch through the
existing Phase 6 boundary. No new credential store, HTTP client or prompt
machinery is added.

---

## C. V2 live-provider adapter implementation

**IMPLEMENTED / VERIFIED.**

- **New `bim_engine/v2_live_pilot.py`** — the single sanctioned live path.
  - `LivePilotAuthorization` (`pilot_id`, exact `content_fingerprint`,
    `max_requests`, `provider_kind=deepseek`).
  - `live_pilot_authorization(env)` — parses `BIM_V2_LIVE_PILOT`,
    `BIM_V2_LIVE_PILOT_ID`, `BIM_V2_LIVE_PILOT_CONTENT`,
    `BIM_V2_LIVE_PILOT_MAX_REQUESTS`; a *declared-but-incomplete* pilot fails
    closed.
  - `authorize_live_pilot(snapshot, env)` — requires the DEV gate and the exact
    content fingerprint of the run's pinned evidence.
  - `build_deepseek_provider(authorization, env)` — builds the shipped provider
    (`max_retries=0`, `thinking=False`, bounded output) and fails closed without
    `DEEPSEEK_API_KEY`; never prints/exports/stores the key.
  - `run_live_pilot(db, config, run_id, *, authorization, session, …)` — one pass.
- **`v2_provider_integration.py`** — `_ensure_mock_provider` now refuses a live
  provider unless a valid `live_authorization` permits it; added
  `OUTCOME_BUDGET_EXHAUSTED`, `provider_called`, `live_requests`; the ceiling is
  enforced before dispatch and *never* blocks a free durable reuse.
- **`v2_dev_runtime.py`** — `pilot_content_fingerprint()` (collection digest +
  per-page source SHA-256), `live_authorization`/`dispatch_vision_config`
  parameters, and `provider_live`/`live_requests` on `V2DevReport`. The
  fingerprint is verified against the *actual* snapshot **before** any render or
  transmission.
- **`v2_durable.py`** — `provider_request_count()`: cumulative external attempts
  (`SUM(attempts) + COUNT(completed)` over provider rows), making the ceiling
  experiment-wide rather than per invocation.

**Default refusal is preserved.** A live provider is admitted only by all of:
DEV gate ∧ authorized synthetic root ∧ declared pilot ∧ exact content fingerprint
∧ positive budget ∧ credential present. An environment variable or Python method
alone does **not** admit a live call.

**NOT VERIFIED:** any live request. No content has been transmitted.

---

## D. Synthetic collection and ground-truth inventory

**IMPLEMENTED / VERIFIED.** `tests/_v2_pilot_fixture.py` — 3 **generated**
PyMuPDF sheets (never anonymized real drawings), driven through the production
extract → index path. Planted ground truth (`GroundTruthCase`):

| Sheet | Content | Role |
|---|---|---|
| `plan-a.pdf` (AR) | `GRID A-B = 7200`, `GRID B-C = 5400` | native-readable conflict side |
| `burd-b.pdf` (ST) | `GRID A-B = 7500`, `GRID B-C = 5400` | native conflict side + equivalent band |
| `scan-c.pdf` (VS) | raster-only (no text layer) | the one genuinely necessary visual inspection |

| Ground-truth item | Expected |
|---|---|
| Discrepancy | `GRID A-B` 7200 vs 7500 (plan-a ↔ burd-b) |
| Must **not** fire | `GRID B-C` (equivalent 5400) |
| Open-question origin | `native_evidence_incomplete` |
| Necessary visual inspections | **1** (the scanned sheet) |
| Provider calls for natively-answerable work | **0** |

This covers: a known conflict requiring interpretation; an equivalent dimension
that must not become a false finding; an ambiguous/partially unreadable
annotation; a cross-sheet relationship (explicit edge); a native-sufficient case;
and a genuinely visual-only case. A *visual-only conflict* (a real conflict that
exists only in scanned pixels) is covered separately by
`_v2_phase6_fixtures.project_visual_only_conflict`.

**Verified (mock):** recall 1.0, zero false positives, exactly 1 necessary
inspection, 0 calls for the native case.

---

## E. Authorized storage-root and database isolation proof

**VERIFIED.**

- The pilot project is built under an explicitly authorized synthetic root
  (`BIM_V2_SYNTHETIC_ROOTS`), a disposable `/tmp`-style directory, **not** a
  home-directory ancestor that the deny rules reject.
- `authorize_synthetic_data_dir` accepts the project data dir and the *actual*
  database directory, both inside the authorized root; a database outside the root
  is refused (`test_pilot_storage_is_isolated_and_authorized`).
- `_authorize_run_targets` authorizes **both** `config.data_dir` and the database
  actually written to, so a caller cannot authorize one path and write to another.
- Known installed/portable production roots (`%LOCALAPPDATA%\Teikningayfirferd`,
  `%USERPROFILE%\.teikningayfirferd`) are refused even if listed; the allowlist is
  default-deny, so an unknown root (e.g. an SLN21 working copy) is excluded.
- The project contains only the approved synthetic PDFs and the disposable
  SQLite DB. No installed data, no DEMO21, no SLN21, no client content is read or
  written. The DEV gates (`BIM_V2_DEV`, `BIM_V2_SYNTHETIC_ROOTS`) remain effective
  and the pilot cannot change an existing analysis run.

---

## F. Full mock end-to-end results

**VERIFIED.** `tests/test_v2_live_pilot.py` (23 tests) + the existing Phase 7
suites drive the **integrated DEV runtime** with a deterministic instrumented
mock (no network). Measured on the pilot fixture:

| Behaviour | Result |
|---|---|
| Necessary visual inspections identified | 1 (the scanned sheet) |
| Unnecessary provider calls authorized | 0 |
| Provider task durably recorded before dispatch | yes (durable row) |
| One shared observation satisfying multiple specialists | yes (canonical-evidence reuse path) |
| Valid response entering the canonical evidence model | yes (schema-validated) |
| Invalid/truncated response becoming a verified fact | no (unusable/`truncated_salvaged`, never resolved) |
| Findings/unresolved questions evidence-bound | yes |
| Committed result reused on repeat execution | yes (0 new calls, `reused_durable_result`) |
| Cancellation prevents subsequent dispatch | yes (mid-render and mid-dispatch) |
| Coverage distinguishes execution vs engineering completeness | yes (separate signals) |
| Unexpected task expansion → diagnostic suspension | yes (Phase 4/7 circuit breaker, unchanged) |
| Failed/uncertain outcomes remain visible/recoverable | yes (`failed`/`deferred`, retryable) |

Ground truth: recall 1.0, false positives 0, exactly 1 necessary inspection.

---

## G. Provider call admission, reuse, cancellation and idempotency findings

**VERIFIED.**

- **Admission.** No live provider without a valid, content-bound, bounded
  authorization; env alone insufficient; a declared-live mock with no
  authorization raises `ProviderIntegrationError` and is never called.
- **Reuse.** An already-committed request is reused with **0** calls, even when
  the budget is already spent (reuse-first check).
- **Cancellation.** A cancel during rendering skips dispatch; a cancel during
  dispatch stops further regions; remaining regions stay necessary and unresolved.
- **Idempotency / exactly-once.** Durable result commitment is exactly-once;
  a repeated commit is a no-op; a cancelled run cannot be committed.
- **Bounded ceiling (post-review).** The ceiling counts **cumulative external
  attempts**, so retryable failures across repeated invocations cannot exceed it
  (regression `test_cumulative_ceiling_counts_retryable_failures`). `max_retries=0`
  makes each `analyze` = one external attempt.
- **NOT CLAIMED:** provider-side exactly-once delivery/billing; a crash in the
  in-flight window can still duplicate an external request (documented).
  **LIMITATION:** the ceiling and content binding are scoped per `run_id`; a new
  `run_id` over byte-identical content is a new experiment (operator-trust
  boundary). Exactly-once is at the durable-commitment level only.

---

## H. Proposed live pilot manifest, external scope and abort conditions

**NOT EXECUTED (proposed).** The exact, inspectable manifest is emitted by
`tools/v2_pilot_manifest.py` (offline) for the *current* collection; the operator
must regenerate it immediately before authorization so that
`content_fingerprint` and the per-PDF SHA-256 values are current.

Proposed manifest (values are derived at generation time):

```
pilot.kind                 first_live_deepseek_synthetic_pilot
pilot.synthetic_project_id deepseek_pilot
pilot.content_fingerprint  <pilot_content_fingerprint of the pinned collection>
sources.pdfs_sha256        { plan-a.pdf, burd-b.pdf, scan-c.pdf }  (exact SHA-256)
ground_truth               discrepancy GRID A-B; non-discrepancy GRID B-C;
                           unreadable_pages 1; necessary 1
planned inspections        1 necessary region (the scanned sheet), sequential
authorization.max_requests 3         (for THIS bounded experiment only)
provider_concurrency       1
versions                   model deepseek-flash (DeepSeek-V4.1-Flash);
                           prompt 5b.0; visual schema 4.3.0
estimated_usage            1 expected call; ~0.0028 USD upper bound (peak, cache-miss)
```

**External scope:** 1–3 requests, one small synthetic collection, one pass, no
follow-up rounds. The finite ceiling is for this experiment only and is **not** a
production engineering-coverage limit.

**Abort conditions** (also in the manifest): source-fingerprint mismatch; a
request targeting anything outside the authorized synthetic collection; request
count exceeding the authorized maximum; identical questions repeatedly generating
equivalent inspections; a durable task dispatched more than intended;
structurally unusable or repeatedly-invalid output; circuit-breaker
non-progressing expansion; inconsistent runtime state/provenance/coverage; any
transport error/refusal or credential/scope error.

**Exact authorized execution form** (run only after explicit authorization):

```powershell
$env:BIM_V2_DEV            = "1"
$env:BIM_V2_SYNTHETIC_ROOTS= "<authorized-synthetic-root>"
$env:BIM_V2_LIVE_PILOT     = "1"
$env:BIM_V2_LIVE_PILOT_ID  = "<pilot id>"
$env:BIM_V2_LIVE_PILOT_CONTENT = "<content_fingerprint from the manifest>"
$env:BIM_V2_LIVE_PILOT_MAX_REQUESTS = "3"
# DEEPSEEK_API_KEY is injected by the shell's credential mechanism (never set here)
python tools/v2_live_pilot_run.py --data-dir <authorized-synthetic-root> --run-id <id>
```

---

## I. Expected measurements and acceptance criteria

**Prepared (to be measured during the authorized pilot).** Ground-truth
discrepancy recall; false-positive findings; observation quality/specificity;
native-vs-model evidence usage; number of genuinely necessary inspections;
avoided/reused requests; token/cost telemetry; elapsed time; specialist dependency
handling; coverage completeness; unresolved questions; determinism after responses
are persisted; behaviour on a repeated execution.

**Acceptance criteria:** only necessary inspections authorized; each necessary read
dispatched exactly once and durably recorded before dispatch; one shared
observation can satisfy multiple specialist needs; valid responses enter the
canonical evidence model and invalid/truncated do not; findings/questions remain
evidence-bound; committed results reused on repeat (0 new calls); coverage
distinguishes execution completion from engineering completeness; no unexpected
expansion and the run stops within the ceiling. **Improved engineering recall is
not claimed until measured.**

---

## J. Independent adversarial review findings and corrections

**VERIFIED.** Two independent read-only reviewers ran with a falsification
mandate (executable counterexamples). Confirmed defects and corrections:

| # | Sev | Finding | Disposition |
|---|---|---|---|
| 1 | **HIGH** | The experiment-wide request ceiling was not cumulative on *retryable failures*: `provider_task_count()` counted distinct rows, so repeated invocations re-granted the shortfall (measured 10 calls against a ceiling of 4) | **Fixed** — `provider_request_count()` now counts `SUM(attempts)+COUNT(completed)`; regression `test_cumulative_ceiling_counts_retryable_failures` (5 invocations ≤ ceiling) |
| 2 | **MEDIUM** | `tools/v2_pilot_manifest.py` wrote PDFs/a DB under any `--base-dir` without the synthetic-root allowlist (could write inside an installed root) | **Fixed** — the tool now requires `BIM_V2_DEV=1` and `authorize_synthetic_data_dir(base_dir)` before any write; regression `test_manifest_tool_refuses_unauthorized_or_production_root` |
| 3 | LOW | `build_deepseek_provider` treated `os.environ` as an additional key source even when an explicit `env` was passed (test seam not authoritative) | **Fixed** — the passed `env` is authoritative; production passes `env=None` (process environment) |
| 4 | LOW | A merged line in `v2_durable.py`'s `completed_ids` signature | **Fixed** — formatting restored |
| 5 | LOW | The false-positive test helper was narrower than claimed (would tolerate a spurious finding on an unexpected element) | **Fixed** — the test now also asserts `len(findings) == len(discrepancies)` |
| 6 | LOW | "Execution may be completed while engineering is partial" was inaccurate for a scanned sheet (execution is `insufficient`); the pilot fixture did not exercise orthogonality | **Corrected** — the test now asserts the honest `execution_status == "insufficient"`; orthogonality remains proven by `test_v2_phase6_status_vs_coverage.py` |
| 7 | LOW | "Visual-only case" wording overstated the scan (it is an unreadable-page gap, not a planted pixel-only conflict) | **Corrected** — fixture docstring/report reworded |
| 8 | LOW | "No production module imports `v2_dev_runtime`" was inaccurate (the bridge lazily imports it under the DEV gate, pre-existing) | **Corrected** — the claim is now: the *new* module is imported by no production module; the bridge's DEV commands lazily import `v2_dev_runtime` behind the gate |

**Checked with no defect found (executed):** no live provider admitted without an
authorization; content binding fails closed before render/transmit; the synthetic
allowlist applies to the live path; the credential is never leaked; the ceiling
never blocks a free reuse; cancellation honoured during render and dispatch;
durable exactly-once preserved and a cancelled run not committable; the manifest
is accurate and makes no network call; V2 stays off by default and
`SCHEMA_VERSION` is unchanged (9).

---

## K. Full regression results

**VERIFIED.**

- Engine: **1228 passed / 6 skipped** (`python -m pytest tests -q`); baseline
  1205 + 23 new live-pilot tests.
- Rust (`cargo test`, Windows GNU): **104 unit passed (1 pre-existing ignored) + 3
  integration = 107 passed**.
- Desktop: `npm run typecheck` clean; `npm run test:layout` **27/27**.
- No production-path behaviour change; V2 remains off by default; no installed
  data touched; no live provider call.

---

## L. Git commit and push verification

**IMPLEMENTED.** Implementation → tests → independent review → corrections →
qualified commit → push, per `GIT_WORKFLOW.md`. Only sanitized source, tests,
tools and documentation are staged. No installers, databases, credentials, client
content or generated confidential artifacts are committed.

- Preparation source revision: `f4dc3f78a96bd536c1bc6c9a2d2c4f85b2f774a1`
  (`master`, pushed to `origin`, 2026-10-14 UTC), recorded in `CHANGELOG.md`.
  Baseline entering the phase:
  `b8a1aefe0e0165bdda001bf8e3da54c2e207227e`.

---

## M. Remaining limitations

- **No live request made or authorized.** All results are mock/synthetic.
- **Not a sandbox.** An in-process caller could construct an authorization object
  directly; the operator path (`run_live_pilot`/`authorize_live_pilot` + the tool)
  is env-gated. The guarantee is that *this* path refuses every live call without a
  valid content-bound authorization.
- **Ceiling scope.** The cumulative ceiling and the content binding are per
  `run_id`; a new `run_id` over byte-identical content is a separate experiment.
  The ceiling bounds `analyze` invocations, not provider-internal HTTP retries
  (mitigated by `max_retries=0`).
- **Provider-side exactly-once is not claimed**; durable commitment is
  exactly-once. A crash in the in-flight external window can duplicate a request.
- **Model output cannot set `verified_fact`;** the four-way evidence ladder and the
  "who may confirm what" matrix are unchanged. Invalid/truncated output is never a
  verified fact.
- **Not measured / not implemented in this phase:** live recall/cost; coverage
  persistence into the GUI; the S1–S5 specialist catalogue; vector-geometry/
  annotation extraction; a DEV/USER installer (none built).
- **Authorization binding** covers provider *kind* (DeepSeek), not a specific
  model/prompt/schema version; those are pinned by the request fingerprint and the
  manifest, and recorded in provenance.

---

## N. Final verdict

The first live DeepSeek synthetic pilot is **prepared but not executed**: a
narrow, explicit, auditable, content-bound and bounded live-provider adapter
reuses the established DeepSeek infrastructure; a small, genuinely synthetic
collection with exact ground truth exercises the orchestration decisions; the
isolated synthetic storage is proven; the full mock end-to-end passes; and the
authorized external scope is specified with abort conditions. Two independent
adversarial reviewers' confirmed defects (a non-cumulative request ceiling, a
manifest-tool confinement gap, and minor claim/format issues) are corrected with
regressions and re-verified. **No live request has been made.**

The next user decision is whether to authorize the exact proposed live DeepSeek
synthetic pilot described in §H.

**READY FOR EXPLICIT LIVE PILOT AUTHORIZATION**

Stop after this report.
