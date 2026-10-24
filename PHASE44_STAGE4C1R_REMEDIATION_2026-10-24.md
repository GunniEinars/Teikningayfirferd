# PHASE 44 — STAGE 4C-1R: V2 lifecycle, dispatch and accounting safety remediation

**Date:** 2026-10-24
**Status:** IMPLEMENTED — LOCAL, UNRELEASED, NOT INDEPENDENTLY REVIEWED
**Classification:** `STAGE 4C-1R REMEDIATION PASSED — READY FOR INDEPENDENT REVIEW`
**Authorization:** Project-owner bounded remediation of the confirmed Stage 4C-1
independent acceptance findings only. No Stage 4C-2, concurrency expansion,
performance optimization, OCR deployment, installer, push, merge or release.

This report is a **builder's report**. It is not an independent acceptance review,
not a release, and not a claim of installed-GUI acceptance or production
certification.

---

## 1. Baseline and pre-edit checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (`git rev-parse --show-toplevel`) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Reviewed Stage 4C-1 HEAD | `7efa7755fff8a5cc7ee98f3a593ef6c8669d03c6` |
| Reviewed tree | `cd845b84e1d8aedd758ae9721788b7526bbf0d68` |
| Accepted 4B-2R implementation | `e7d7d790067e4de19ce63f602066ca46227f5fe1` (ancestor of HEAD) |
| Accepted 4B-2R docs successor | `ca7903f200210b0d76f020475ed0dc70e306afa6` (ancestor of HEAD) |
| Working tree at start | clean |
| Checkpoint directory | `dist\recovery\stage4c1r-pre-edit-20261024-111946\` (git-ignored, durable) |
| `repo-all-refs.bundle` SHA-256 | `A30D21BC4B272A1648A6BE0C8F80EBC15AFFF64998CE3A87F3C01EA461962EB1` |
| `source-HEAD-7efa775.zip` SHA-256 | `DADE7D30E239F607F69E419FE014B8E883D3BFEFF0FF2F2A88B81C74A7199D2F` |

Installers recorded at the checkpoint (not rebuilt): 0.7.8
`C019278E…F9F9`, 0.7.9 `CB98E2EC…403C`. No production data, installed
application, SLN21 collection, credential/DPAPI secret, provider endpoint or
paused user run was accessed or modified.

---

## 2. Confirmed findings and corrections

| ID | Confirmed defect | Correction |
|---|---|---|
| C1 | `VRESP_TIMEOUT` became a retryable `failed` attempt and was automatically re-sent on Resume (unintended repeated billable request). | Persisted attempt classes; timeout/ambiguous transport → `uncertain`, never automatic. Known response → retryable failure with real transport evidence. |
| A1 | A pause arriving after the task-loop checkpoint but before `dispatch_task()` could still start a provider call. | Durable pause is read inside the `begin_provider_attempt` transaction and again at the final pre-send gate; a never-sent reservation is released as `not_dispatched`. |
| C2 | `release_uncertain()` released every uncertain request in the run, wrote its audit event in another transaction, and lost uncertainty history. | Exact request fingerprint + non-empty reason; one row only; transition and `v2_uncertain_released` event in one transaction; append-only attempt history preserved. |
| A2/E1 | `cancel()` could change a completed run to `cancelled`. | Terminal guard: completed/insufficient/error refuse cancel; already-cancelled is idempotent; committed rows untouched. |
| B1 | A reuse-only resume reported 0 total requests and null costs. | Cumulative durable accounting (all calls, confirmed responses, failed/uncertain attempts, measured cost or explicit unknown) separated from current-invocation activity. |
| D1 | `overall.terminal` included cancelled work and was displayed as "Lokið". | Engine `terminal` is genuinely completed; `terminal_total` names completed + terminally cancelled; the desktop "Lokið" uses `completed`. |
| D2 | Initial planned size was the current expanded count; follow-up growth was hardcoded zero. | Derived from persisted provider rows: `initial_planned = total − provider_rows`, `followup_tasks_added = provider_rows`. |
| D3 | Retried count was hardcoded zero. | Derived from durable calls minus provider rows. |
| Version | `V2_DURABLE_VERSION` stayed `1.0.0` despite new states/semantics. | `V2_DURABLE_VERSION`, `V2_DEV_RUNTIME_VERSION`, `V2_PROVIDER_INTEGRATION_VERSION` → `1.1.0`; incompatible readers/runs refused explicitly. |

---

## 3. Dispatch linearization (pause vs. send)

The durable ordering is:

1. **Pause requested** — the control file/ledger flag is written (`pausing` if a pass
   is live).
2. **Dispatch reservation** — `begin_provider_attempt` opens one
   `BEGIN IMMEDIATE` transaction, re-reads the run's `paused`/status, and either
   returns `paused` (no reservation) or inserts the `running` intent.
3. **Final pre-send gate** — the same gate is evaluated immediately after the
   reservation commits. If a pause won the race, `abandon_provider_attempt` marks
   the reservation `not_dispatched`, decrements the attempt count, and returns
   `paused_before_dispatch`; the provider is not called.
4. **Actual provider-send initiation / in-flight** — once the reservation is
   admitted and the gate is clear, the request is genuinely in flight. A pause that
   arrives after this point may let the call finish at its safe checkpoint.
5. **Pause effective** — the pass writes `paused` only after in-flight work is safe.
   `pausing` is therefore *request accepted / settling*, not *finished*.

No SQLite write transaction is held across the network call. The control is
run-scoped (no global lock). The correction does not claim cross-instance safety:
the architecture remains single-owner, and two application instances pointing at
the same data root are still not coordinated.

Proof: `test_pause_at_final_gate_sends_nothing_and_leaves_retryable_work` and
`test_pause_race_from_a_second_connection_blocks_the_send` assert **zero** provider
calls, no `running`/`uncertain` leftover, an attempt count of zero after
abandonment, and a successful retry after an explicit resume. The earlier
`test_pause_during_dispatch_stops_further_work_and_resume_never_duplicates` still
proves exactly one in-flight call and no duplicate fingerprint.

---

## 4. Timeout / uncertainty and non-replay

Persisted classes (additive JSON on the provider row; no schema change):

- `not_dispatched` — never transmitted (pre-send pause, local refusal, abandoned
  reservation). Safe to retry.
- `response_received` — a known response, even if malformed/unusable/truncated or
  an HTTP error. Retryable failure; real transport evidence retained.
- `transmission_unknown` — timeout, connection failure without a server response,
  exception after dispatch intent, or crash. Durable `uncertain`; never automatic.
- `in_flight` / `released_for_retry` — lifecycle markers in the history.

A pre-remediation `failed` row has no class. `begin_provider_attempt` conservatively
converts it to `uncertain` (with a history entry) instead of silently retrying it.
Historical rows and their uncertainty are preserved.

Proof: timeout, connection-error, exception, known-malformed, explicit-release,
second-timeout, and legacy-row tests in
`tests/test_v2_stage4c1r_remediation.py`; the real-process crash test in
`tests/test_v2_stage4c1_lifecycle.py`. Exactly-once provider billing is still **not
claimed**.

---

## 5. Request-scoped release and audit integrity

`V2DurableRun.release_uncertain(request_fingerprint=…, reason=…, authorized_by=…)`:

- rejects an empty reason or fingerprint;
- reads the exact row for this run/plan and requires `uncertain`;
- appends a `released` history entry and changes only that row to retryable
  `failed`;
- inserts the `v2_uncertain_released` event in the **same** transaction through
  `_insert_release_audit`;
- returns the fingerprint, requirement id and attempts at release.

Negative coverage: another uncertain request stays uncertain; wrong fingerprint and
wrong run are refused; missing reason and missing authorization are refused; an
audit-write exception rolls the release back; a **real process death** at the
audit-insert step (after the state `UPDATE`, before `COMMIT`) leaves the row
uncertain with no audit event; release alone sends nothing; a successful retry
preserves the uncertainty/release history; another timeout returns to `uncertain`;
live authorization is still required for the retry. The retry path still applies the
existing source-binding and request-ceiling checks.

The audit uses the existing `run_events` table (no parallel audit database). In the
normal architecture the V2 `run_id` always has the canonical `runs` row required by
that table's foreign key.

---

## 6. Cumulative accounting

`V2DurableRun.provider_accounting()` reconstructs from durable rows and the
append-only attempt history:

- `external_requests` (all durable calls, including failed/uncertain),
- `live_external_requests` / `mock_external_requests`,
- `confirmed_responses`, failed attempts, uncertain attempts, running attempts,
- measured tokens/images and `measured_cost_usd` for live calls whose cost is
  known,
- `uncertain_cost_usd` separately (never confirmed spend),
- `cost_unknown_attempts` when no cost evidence exists; `measured_cost_usd` is
  `None` rather than a fabricated zero,
- a conservative estimated upper bound where tokens were measured.

`aggregate_run_accounting(..., durable_accounting=…)` makes the durable ledger
authoritative for the **run totals** while preserving the current invocation under
`invocation`. `live_requests` keeps its established invocation meaning; explicit
`cumulative_live_requests`, `cumulative_provider_requests` and
`provider_accounting` carry the run totals. The bridge envelope and the review
contract read the same values.

Proof: six measured calls + one uncertain attempt remain 7 calls / `$0.0738` after
a reuse-only invocation; a real bridge subprocess performs a reuse-only resume and
reports the same cumulative `provider_requests`; a cost-less run exposes an unknown
state instead of `$0`.

---

## 7. Terminal lifecycle and truthful progress

- `cancel()` refuses a completed/insufficient/error run; repeated cancel is
  idempotent; Pause/Stop already refuse terminal runs.
- `overall.terminal` is the genuinely completed count. `terminal_total` is the
  separately named completed + cancelled count. The desktop "Lokið" stat uses
  `completed`.
- `initial_planned` / `followup_tasks_added` / `workload_grew` come from the
  persisted provider rows; `retried_tasks` comes from durable attempt counts.
- `last_successful_response` comes only from a completed provider row's
  `completed_at`, never arbitrary activity.
- 100% requires a settled `completed` run with no outstanding and no cancelled task;
  paused/failed/uncertain runs stay below 100%.

---

## 8. Lifecycle/version compatibility

`V2_DURABLE_VERSION` = `1.1.0`, `V2_DEV_RUNTIME_VERSION` = `1.1.0`,
`V2_PROVIDER_INTEGRATION_VERSION` = `1.1.0`; the additive attempt format is
`1.0.0`. A 1.0.0 reader cannot inspect a 1.1.0 run (and vice versa): the ledger
raises an explicit lifecycle-version error and preserves the row. An upgraded
reader does not auto-retry an unclassified historical failed attempt. No schema
migration was required or performed.

---

## 9. Verification

| Suite | Result |
|---|---|
| New Stage 4C-1R suite | **23 passed** |
| Stage 4C-1 lifecycle suite (updated release fixture) | **17 passed** |
| Affected V2/bridge/provider suites | passed |
| Full Python suite (`python -m pytest tests -q`) | **2164 passed, 12 skipped** (866.97 s) |
| Desktop typecheck | **passed** (`tsc --noEmit`) |
| Desktop layout contract | **99/99 passed** |
| Desktop analysis status / copy contract | **passed** (5 states; 11 exact strings, 20 labels, consent preserved) |
| Rust/Tauri (`cargo test`) | **156 passed, 1 ignored** (lib) + 3 credential tests passed |
| Post-run HTTP-timeout classification check | provider + Stage 4C-1R focused suites **40 passed** after the final 408/504 ambiguity tweak |

### Synthetic timing / duplication

Measurements are from disposable synthetic fixtures only; no production
extrapolation is made. The Stage 4C-1 measured pause settle/resume overhead remains
of the same order (tens of milliseconds in the fixture). The remediation adds:

- one durable history JSON update per attempt (bounded to 100 entries),
- one extra read of the run pause state inside the existing intent transaction,
- one audit row per explicit release,
- no additional network request and no duplicated provider call in any test.

The final focused run printed `pause_settle_ms=20.0 resume_ms=16.8
duplicated_work=0 reused=5` on the synthetic fixture. These are fixture timings,
not a production performance claim. Duplicated deterministic work remains 0 in the
reuse tests.

---

## 10. Changed files

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/v2_durable.py` | Attempt classes/history, pause-aware intent, abandon, request-scoped atomic release, terminal cancel guard, cumulative accounting, progress fields, version 1.1.0. |
| `bim_review_engine/bim_engine/v2_provider_integration.py` | Timeout/ambiguity contract, transport evidence, final dispatch gate, `paused_before_dispatch`, live/mock provenance, version 1.1.0. |
| `bim_review_engine/bim_engine/v2_dev_runtime.py` | Truthful shell progress, completed-only `terminal`, cumulative vs invocation accounting, request-scoped release function, version 1.1.0. |
| `desktop/bridge/bim_bridge.py` | Request-scoped release arguments; durable cumulative accounting merged into the envelope and mode provenance. |
| `desktop/src/types.ts`, `desktop/src/views/verkefni.ts` | Optional `terminal_total`; "Lokið" uses `completed`. |
| `bim_review_engine/tests/test_v2_stage4c1r_remediation.py` | New 23-test remediation suite. |
| `bim_review_engine/tools/v2_stage4c1r_release_crash.py` | Real-process crash inside the release transaction (proves rollback). |
| Existing tests | Updated only where the corrected semantics deliberately changed (transport ambiguity is `uncertain`; release requires a fingerprint; fake durable supports the new parameters). |
| Documentation | `ARCHITECTURE.md`, `OPERATIONS.md`, `SECURITY.md`, `TESTING.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`, additive correction to `PHASE43`, this report. |

No schema column/table, migration, `INDEX_RULE_VERSION`, OCR flag, native
comparison flag, provider model/prompt version or installed feature changed. The
installed V2 Pause control remains hidden.

---

## 11. Limitations and unverified boundaries

1. No independent adversarial review of this remediation has occurred; this report
   does not certify it.
2. No live provider call was made. The true billing outcome of a transmitted
   request that never returns cannot be observed; it is represented as `uncertain`.
3. No installed-GUI or real-collection validation was performed. Runtime claims are
   the Python/bridge/Rust/desktop test boundaries.
4. Single-owner process assumption remains. Cross-instance coordination is not
   provided; do not resume a run active in another application instance.
5. The durable ledger distinguishes live from mock rows using the persisted
   `provider_live` flag (and a conservative provider-kind fallback for legacy
   rows). A legacy row with no provenance is conservatively treated as possibly
   external for cost reporting.
6. Cumulative cost is only as complete as the provider-reported `cost_estimate`
   and the retained attempt history; a crash before any response has no cost
   evidence and is reported as unknown, not estimated.
7. Per-subject/real-scale timing and SQLite contention remain unmeasured in this
   slice, as in Stage 4C-1.
8. Existing pre-remediation 1.0.0 V2 runs are refused by this reader rather than
   migrated. This is deliberate fail-closed compatibility, not data loss; the rows
   are preserved. In particular the paused 116-sheet DEMO21 run was **not opened,
   resumed, reconciled or migrated**; under this version it would be refused and
   must not be resumed without the separate reconciliation authorization required
   by `AGENTS.md`.

---

## 12. State safety and readiness

No production/installed data, credentials, DPAPI secrets, SLN21 collection, paused
user run, release artifact or cloud provider was accessed or changed. No push,
merge, tag, package, installer or release was performed. All tests used disposable
synthetic fixtures and temporary SQLite databases.

## 13. Local commits

| Purpose | Commit | Tree |
|---|---|---|
| Implementation + regressions | `10ec2d241734b83eea285bf561b9175680b8d2d0` | `7016ee25a243e86352e1e5faf2e1b66f7202e9e2` |
| Documentation successor | `6ee4708ef1502f5995ea1ecb1911839c7f55ef68` | (this provenance commit follows) |

These are **local** commits only. No push, merge, tag, package, installer or
release was produced.

---

**Final classification:** `STAGE 4C-1R REMEDIATION PASSED — READY FOR INDEPENDENT
REVIEW`

---

## 14. Additive correction — 2026-10-24 (Stage 4C-1R2)

This historical report is preserved unchanged above. The independent adversarial
acceptance review of Stage 4C-1R returned **PARTIAL** with four reproduced
attempt-accounting defects (D-1..D-4) and one stopped-run dispatch observation
(O-1). The project owner authorized only the bounded **Stage 4C-1R2** remediation,
recorded in `PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md`.

The statements in §4 and §6 above that a local refusal is a retryable `failed`
attempt counted by `SUM(attempts) + COUNT(completed)`, and that accounting is
fully reconstructed by the final row state, are superseded for the corrected
accounting contract. In particular:

- a definitively unsent local refusal (`not_dispatched`) is **not** an external
  request and consumes no request ceiling or per-content retry budget;
- releasing an uncertain request does not convert its tentative cost into
  measured cost;
- cumulative failed/uncertain categories are derived from the append-only attempt
  history, so a later success cannot erase them;
- an abandoned pre-send reservation does not consume the content retry budget;
- a durably stopped/terminal run refuses a new provider attempt until explicit
  resume.

The V2 architecture, pause/dispatch linearization, timeout-uncertainty contract,
request-scoped release, terminal guards and cumulative-vs-invocation envelope are
retained and corrected, not rebuilt. Lifecycle remains `1.1.0`; the additive
attempt-history format is `1.1.0`.
