# PHASE 45 — STAGE 4C-1R2: final provider attempt accounting and retry-budget remediation

**Date:** 2026-10-24
**Status:** IMPLEMENTED — LOCAL, UNRELEASED, NOT INDEPENDENTLY REVIEWED
**Classification:** `STAGE 4C-1R2 REMEDIATION PASSED — READY FOR INDEPENDENT REVIEW`
**Authorization:** Project-owner bounded remediation of the four independently
reproduced Stage 4C-1R accounting defects (D-1..D-4) and a bounded reachability
assessment of the stopped-run dispatch observation (O-1). No Stage 4C-2
concurrency/performance work, new scheduler, schema migration, provider path, OCR
activation, installed-GUI Pause activation, installer, release, push or merge.

This report is a **builder's report**. It is not an independent acceptance review,
not a release, and not a claim of installed-GUI or production certification.

---

## 1. Baseline and pre-edit recovery checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (`git rev-parse --show-toplevel`) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Reviewed Stage 4C-1R HEAD | `0df36fceef1735339874d753c7c489610f82b4f1` |
| Reviewed tree | `591128ccaa86950074d358d8e354e51cbf960684` |
| Implementation predecessor | `10ec2d241734b83eea285bf561b9175680b8d2d0` (ancestry verified) |
| Working tree at start | clean |
| Checkpoint directory | `dist\recovery\stage4c1r2-pre-edit-20261024-143005\` (git-ignored, durable) |
| `repo-all-refs.bundle` SHA-256 | `EA19B175D19BC8B414A266EA071A74148661FE9C3AF3C034BDB7881BE2755B28` |
| `source-HEAD-0df36fc.zip` SHA-256 | `B7B1DB432DF79033A87913C6F85FB8FDEADE68FFCC7D709E2AADAF7E8AB077EA` |
| `BASELINE.txt` SHA-256 | `E5942FABD70AF5879F631F9FC15F8DBB641C93328E74CEDA8BBB6D9995269AE4` |

No production database, installed application, credential/DPAPI secret, SLN21 or
DEMO21 collection, paused user run, provider endpoint or release artifact was
accessed or modified. All verification used disposable synthetic SQLite databases
and scripted fake providers.

---

## 2. Mandatory reproduction against the reviewed baseline

The focused regression file `tests/test_v2_stage4c1r2_accounting.py` was written
first and run against the unmodified `0df36fce` baseline. All four defects
reproduced:

| Defect | Baseline observation | Expected (and now verified) |
|---|---|---|
| D-1 | `VisionResponse.refused(...)` produced `provider_called=True`; the durable row counted one external request and `provider_request_count()==1` | local refusal is `not_dispatched`: `provider_called=False`, external requests 0, ceiling 0, no cost |
| D-2 | after `release_uncertain`, `measured_cost_usd==0.01` and `uncertain_cost_usd` disappeared | release keeps `measured_cost_usd is None`; tentative cost stays `0.01` |
| D-3A | malformed then success: two external attempts but `failed_attempts==0` | `failed_attempts==1`, `confirmed_response_attempts==2` |
| D-3B | timeout → release → success: two external attempts but `uncertain_attempts==0` | `uncertain_attempts==1`, `released_uncertain_attempts==1` |
| D-3C | timeout ($0.01 tentative) → release → success ($0.02): `measured_cost_usd==0.03` | measured `0.02`; tentative `0.01` remains separate |
| D-4 | four `begin` → `abandon` cycles: `provider_failed_attempts_by_content("CK")==1` | `0`; a real known failure then counts 1, a possible transmission counts 2, release does not erase it |

These were observed through the production durable ledger and provider dispatch
boundary, not copied test logic.

---

## 3. Attempt accounting contract

The durable row is the **current logical request**. The append-only
`attempt_history` is the **historical record of physical attempts**. The two are
never substituted for one another.

| Concept | Persisted representation | Accounting meaning |
|---|---|---|
| Reserved preparation | `in_flight` history entry + `running` row | Not yet an external attempt |
| Abandoned before dispatch | `abandoned_before_send` / `not_dispatched` | Recorded, never external/billable; attempt counter decremented |
| Local pre-transmission refusal | `not_dispatched` with transport evidence | Recorded diagnostically, never external/billable; no ceiling/retry consumption |
| Dispatched / possibly dispatched | `response_received` or `transmission_unknown` terminal history | External or possibly external attempt |
| Response confirmed | `committed` or known failed response | `confirmed_response_attempts` |
| Response unusable | known failed response | `failed_attempts` / `historical_failed_attempts` |
| Transport unknown | timeout / 408 / 504 / ambiguous exception / crash | `uncertain_attempts` / `historical_uncertain_attempts` |
| Operator release | `released` history; row `uncertain` → retryable `failed` | `released_uncertain_attempts`; not a new attempt, not billing evidence |
| Later retry | a new `in_flight` + terminal history | Its own attempt and cost evidence |
| Later success | final row `completed` | Does not erase earlier failed/uncertain attempts |

Two views are reported side by side:

- **Cumulative historical accounting:** `external_requests` /
  `cumulative_external_attempts` / `possibly_external_attempts`,
  `confirmed_response_attempts`, `failed_attempts` / `historical_failed_attempts`,
  `uncertain_attempts` / `historical_uncertain_attempts`,
  `not_dispatched_attempts`, `released_uncertain_attempts`,
  `unclassified_attempts`, `unresolved_possible_attempts`.
- **Current logical-request status:** `confirmed_responses`,
  `current_completed_requests`, `current_failed_requests`,
  `current_running_requests`, `unresolved_uncertain_requests`,
  `current_request_status`.
- **Cost:** `measured_cost_usd` for known responses only;
  `uncertain_cost_usd` / `tentative_uncertain_cost_usd` for possible
  transmissions; `cost_unknown_attempts` / `unknown_potentially_billable_attempts`
  for live attempts with no cost evidence. These counts are deliberately not forced
  into one equation: a completed request can coexist with historical failed and
  uncertain attempts.
- **Invocation:** `new_external_requests_invocation`,
  `reused_results_invocation` (plus the existing `invocation` object) keep the
  current call's work separate from cumulative run totals.

Legacy/incomplete evidence is explicit: `history_incomplete_rows`,
`history_truncated_rows`, `history_limited` and `unclassified_attempts`. A legacy
failed row is conservatively possibly external but is **not** fabricated into a
known failed or confirmed category. A 1.0.0 lifecycle run is still refused; a
1.0.0 attempt history is readable.

---

## 4. Implemented corrections

### D-1 — local refusal is not external

`validate_provider_response` already classified `VRESP_REFUSED` as
`not_dispatched`; the defect was downstream. `record_provider_attempt` now:

- does not increment the external attempt counter for a direct not-dispatched
  record, and releases the reservation (decrements one) when the caller already
  called `begin_provider_attempt`;
- records a distinct `not_dispatched` history outcome while retaining the refusal
  reason/transport evidence.

`dispatch_task` reports `provider_called=False` for a not-dispatched assessment, so
the integration report's live request count and the durable request ceiling are not
consumed. A remote refusal received over the network (for example HTTP 403) remains
`response_received` and a real external known failure.

### D-2 — tentative cost survives release

The accounting projection classifies cost from the **attempt outcome**, not the
current row status. A committed/known-response attempt contributes measured cost; an
uncertain attempt contributes tentative cost. The `released` history entry is not an
attempt and does not change the original outcome. `release_uncertain` itself is
unchanged; its audit/atomicity behavior is preserved.

### D-3 — cumulative categories from history

`provider_accounting()` now walks the append-only history, pairing each `in_flight`
reservation with its terminal outcome. It reports cumulative categories separately
from current row status and keeps the existing envelope fields compatible
(`external_requests`, `confirmed_responses`, `failed_attempts`,
`uncertain_attempts`, `measured_cost_usd`, `uncertain_cost_usd`,
`cost_unknown_attempts`, `provider_rows`, token totals), adding explicit names for
the distinctions above. The bridge and runtime envelopes carry the same values.

### D-4 — retry budget reflects transmission, not reservations

`provider_failed_attempts_by_content()` no longer uses `max(1, attempts)`. It counts
historical known failures, uncertain/possible transmissions and conservatively
unclassified attempts for the matching content key; it excludes abandoned
pre-send reservations and local refusals. A released uncertain attempt remains
counted. A completed result does not erase earlier failures. The durable
`attempts` counter and the request ceiling are unchanged for genuine external
attempts.

### O-1 — stopped-run dispatch admission (bounded)

Reachability assessment:

- **Installed shell Stop** sets the cancel flag and kills the engine child
  (`jobs.rs`); no live pass remains to dispatch. Not reachable.
- **Plain Start on a stopped/paused run** is refused by `run_v2_dev_analysis`
  before planning; `resume=True` calls `durable.resume`, which moves the run back to
  `running`. Not reachable without an explicit Resume.
- **Direct durable `stop()` / `v2-dev-control --action stop`** writes `RUN_STOPPED`
  but does not signal a concurrent live pass through the control file. A concurrent
  live pass could previously call `begin_provider_attempt` and start a new request.
  This is a reachable dev-control/direct-API path (not the installed Stop path) and
  it violated the documented "Stop stops dispatching new tasks" contract.

A narrow existing-state admission guard was added: `begin_provider_attempt` returns
`not_running` for a durably stopped or terminally finished run, without reserving or
sending anything. `dispatch_task` surfaces `not_running_before_dispatch` and the
report counts it separately. Only an explicit resume moves the run back to
`running`. No concurrency, cross-instance coordination, scheduler or stop-semantics
redesign was introduced.

---

## 5. Version and compatibility decisions

| Version | Before | After | Reason |
|---|---|---|---|
| `V2_DURABLE_VERSION` | `1.1.0` | `1.1.0` | The lifecycle/state contract is unchanged; existing 1.1.0 runs remain readable; 1.0.0 remains refused. |
| `V2_PROVIDER_ATTEMPT_FORMAT_VERSION` | `1.0.0` | **`1.1.0`** | The persisted attempt history now distinguishes not-dispatched outcomes and supports the corrected projection. Additive JSON only; a 1.0.0 history is still read with a limited classification. |
| `V2_PROVIDER_ACCOUNTING_VERSION` | — | **`1.1.0`** | Names the derived envelope semantics (new field, no persistence/schema change). |
| `V2_DEV_RUNTIME_VERSION` / `V2_PROVIDER_INTEGRATION_VERSION` | `1.1.0` | `1.1.0` | No incompatible runtime/provider contract change; the new outcome and fields are additive under the same lifecycle. |

No schema column/table, migration, `INDEX_RULE_VERSION`, OCR flag, native
comparison flag, provider model/prompt version or installed feature changed.

---

## 6. Verification

### Focused and affected suites

| Suite | Result |
|---|---|
| New `tests/test_v2_stage4c1r2_accounting.py` | **23 passed** |
| Existing Stage 4C-1R + 4C-1 lifecycle suites | **40 passed** |
| Focused V2/durable/provider/bridge/lifecycle set (14 files incl. the new suite) | **188 passed** |
| Full Python suite (`python -m pytest tests -q`) | **2187 passed, 12 skipped** (869.58 s) |
| Desktop typecheck (`tsc --noEmit`) | **passed** |
| Desktop layout contract | **99/99 passed** |
| Desktop analysis status / copy contract | **passed** (5 states; 11 exact strings, 20 labels, consent preserved) |
| Rust/Tauri (`cargo test`) | **156 passed, 1 ignored** (lib) + **3** credential tests passed |
| Packaging guards (workspace paths, release publish, qualification, toolchain) | **all scenarios passed** (one symlink scenario skipped by host policy) |

The independent Stage 4C-1R reviewer did **not** finish its full Python run; the
full-suite result above is this remediation's own run and is not attributed to that
review.

### Synthetic accounting overhead (fixture only)

`provider_accounting()` over **200 provider rows / 400 attempts** (each row with a
known failure and a successful retry) averaged **2.744 ms** per projection over 20
iterations in an isolated synthetic database. This is a fixture measurement, not a
production or customer-collection extrapolation. The projection already parsed one
JSON payload per row; the additional work is bounded history pairing.

### Fresh-process and bridge proof

- `tools/v2_stage4c1r2_accounting_reopen.py` reopens the same persistent SQLite file
  in a separate OS process and reproduces `external_requests==2`,
  `confirmed_response_attempts==1`, `historical_uncertain_attempts==1`,
  `unresolved_uncertain_requests==1`, measured `$0.02`, tentative `$0.01` and
  `attempt_format_version=="1.1.0"`.
- A real desktop bridge subprocess performed a first run and a reuse-only resume.
  Actual selected envelope values:

```json
{
  "first_invocation": {
    "provider_requests": 2,
    "live_requests": 2,
    "cumulative_live_requests": 2,
    "confirmed_response_attempts": 2,
    "historical_failed_attempts": 0,
    "historical_uncertain_attempts": 0,
    "currently_unresolved_uncertain_requests": 0,
    "measured_cost_usd": null,
    "uncertain_cost_usd": null,
    "cost_unknown_attempts": 2,
    "history_limited": false,
    "accounting_version": "1.1.0",
    "current_request_status": {"completed": 2},
    "provider_accounting": {
      "external_requests": 2,
      "confirmed_response_attempts": 2,
      "not_dispatched_attempts": 0,
      "failed_attempts": 0,
      "uncertain_attempts": 0,
      "unresolved_uncertain_requests": 0
    }
  },
  "reuse_only_resume": {
    "provider_requests": 2,
    "live_requests": 0,
    "new_external_requests_invocation": 0,
    "reused_results_invocation": 8,
    "confirmed_response_attempts": 2,
    "historical_failed_attempts": 0,
    "historical_uncertain_attempts": 0,
    "currently_unresolved_uncertain_requests": 0,
    "history_limited": false,
    "accounting_version": "1.1.0",
    "current_request_status": {"completed": 2}
  }
}
```

The live-shaped fixture reports no provider `cost_estimate`, so
`measured_cost_usd` is `null` and `cost_unknown_attempts` is 2 — an explicit
unknown, never a fabricated zero. A reuse-only resume keeps the cumulative two
requests while reporting zero new external requests and the reused deterministic
results.

---

## 7. Changed files

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/v2_durable.py` | Attempt-history summary/classification; not-dispatched attempt does not increment/consumes no reservation; history-based cumulative accounting; content retry budget from history; stopped/terminal admission guard (`not_running`); additive version constants. |
| `bim_review_engine/bim_engine/v2_provider_integration.py` | `provider_called=False` for local not-dispatched refusals; `OUTCOME_NOT_RUNNING` and report field; no send after durable stop/terminal. |
| `bim_review_engine/bim_engine/v2_dev_runtime.py` | Bridge/runtime envelope exposes cumulative categories, current status, measured/tentative/unknown cost, invocation new/reused work. |
| `desktop/bridge/bim_bridge.py` | Propagates the new accounting fields into the recorded analysis extra and final JSON. |
| `bim_review_engine/tests/test_v2_stage4c1r2_accounting.py` | New 23-test focused matrix, including fresh-process and real bridge subprocess checks. |
| `bim_review_engine/tools/v2_stage4c1r2_accounting_reopen.py` | Separate-process SQLite reopen/accounting projection helper. |
| Documentation | `ARCHITECTURE.md`, `OPERATIONS.md`, `SECURITY.md`, `TESTING.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`, additive correction to `PHASE44`, this report. |

No schema/table/column, migration, OCR flag, native comparison flag, installed UI,
installer, release, tag, push or merge.

---

## 8. Limitations and unverified boundaries

1. No independent adversarial review of this remediation has occurred; this report
   does not certify it.
2. No live provider call was made. The true billing outcome of a transmitted
   request that never returns remains unobservable; it is represented as
   `uncertain`, and release is not treated as billing evidence.
3. No installed-GUI or real-collection validation was performed. Runtime claims are
   the Python/bridge/Rust/desktop test boundaries.
4. Single-owner process assumption remains. Cross-instance coordination is not
   provided; do not resume a run active in another application instance.
5. A pre-fix 1.1.0 row may have a local-refusal attempt included in its persisted
   `attempts` counter; the corrected projection excludes it from external attempt
   accounting, while `provider_request_count()` for such a historical row may still
   reflect the old counter. New rows are correct. No historical row is rewritten.
6. A row without usable attempt history is reported with `history_limited` and
   `unclassified_attempts`; it is conservatively counted as possibly external but
   not fabricated into a known failed/confirmed category.
7. Bounded history (100 entries) can lose early attempts; a truncated history is
   reported and reconciled conservatively from the durable counter as a limited
   classification.
8. Per-subject/real-scale timing and SQLite contention remain unmeasured in this
   slice.
9. Existing pre-remediation 1.0.0 V2 runs are still refused, not migrated. In
   particular the paused 116-sheet DEMO21 run was **not** opened, resumed,
   reconciled or migrated.
10. The installed V2 Pause control remains hidden; this slice does not activate it.

---

## 9. State safety and handover

No production/installed data, credentials, DPAPI secrets, SLN21/DEMO21 collection,
paused user run, release artifact or cloud provider was accessed or changed. No
push, merge, tag, package, installer or release was performed. All tests used
disposable synthetic fixtures and temporary SQLite databases.

### Local commits

| Purpose | Commit | Tree |
|---|---|---|
| Bounded Stage 4C-1R2 implementation and tests | `a1ce13949121cee29829f8f7a1c8c86fe5535d89` | `f7538c87aa89aeb8474831410b41ed4beb98580e` |
| Documentation successor | `9cb139bf76360a19ce76b3454ae0283903f2e7bc` | `fe6a6f82b3f38d28cac06245e35246db5a55f089` |

These are **local** commits only. This provenance update is itself a local
documentation commit and does not change source behavior. No push, merge, tag,
package, installer or release was produced.

### Readiness

The implementation, focused matrix, full regression boundary and documentation are
ready for an **independent adversarial acceptance review**. This is a builder's
report and does not independently certify the work.

**Final classification:** `STAGE 4C-1R2 REMEDIATION PASSED — READY FOR INDEPENDENT REVIEW`

---

## Additive correction — 2026-10-24 (Stage 4C-1R2-F1)

This section is appended after the independent Stage 4C-1R2 acceptance review. It
does **not** rewrite the review result or the report above.

The independent review returned **PARTIAL**. D-1, D-2, D-4, O-1 and
normal/truncated D-3 accounting were independently verified. One defect remained:

- **F1.** A legacy `provider_visual_read` row with `status=failed`, `attempts=5`
  and no usable attempt history was conservatively reclassified to `uncertain` by
  `begin_provider_attempt` without any send. The synthetic
  `reclassified_legacy_unknown` marker made `provider_accounting()` take the
  history-present path; because the history was not "truncated", counter
  reconciliation was skipped. External and unclassified attempts fell from five to
  one, `history_limited` became false, the per-content budget fell from five to two,
  and the experiment-wide ceiling stayed five. After an authorized release and a
  separately recorded successful attempt, external accounting reported two while
  the durable counters demonstrated six possible/actual external attempts.

The project owner authorized only the bounded F1 correction documented in
`PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md`. It treats the synthetic
marker as incomplete historical evidence, reconciles the durable counter for the
unrepresented gap, keeps `history_limited` true, preserves the retry budget and the
request ceiling, prevents double counting on a complete history, preserves proven
local refusals as non-external, and keeps unknown legacy attempts out of measured
and tentative cost. The persisted attempt format remains `1.1.0`; only the derived
accounting contract moves to `1.1.1`. No schema, provider path, consent, scheduler,
installed UI, OCR, release or push is involved. The F1 slice is unreleased, not
pushed and not independently reviewed.
