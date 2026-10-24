# PHASE 46 — STAGE 4C-1R2-F1: legacy provider attempt accounting correction

**Date:** 2026-10-24
**Status:** IMPLEMENTED — LOCAL, UNRELEASED, NOT INDEPENDENTLY REVIEWED
**Classification:** `STAGE 4C-1R2-F1 CORRECTION PASSED — READY FOR FOCUSED INDEPENDENT VERIFICATION`
**Authorization:** Project-owner bounded correction of the single remaining F1
defect from the independent Stage 4C-1R2 PARTIAL review. No Stage 4C-2 work, no
lifecycle/dispatch/retry/graph/comparison/consent redesign, no schema migration,
no provider path, no OCR activation, no installed-GUI Pause activation, no release,
installer, push or merge.

This report is a **builder's report**. It is not an independent acceptance review,
not a release and not a claim of installed-GUI or production certification.

---

## 1. Baseline and pre-edit recovery checkpoint

| Item | Value |
|---|---|
| Repository root | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` (`git rev-parse --show-toplevel`) |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Reviewed baseline HEAD | `c0c719174c15d8393397b922e4a849dcbc930c04` |
| Reviewed tree | `811ecdf0a5de90a08e280b334cfd33ee6b89bf09` |
| Reviewed predecessor | `9cb139bf76360a19ce76b3454ae0283903f2e7bc` (Stage 4C-1R2 docs); implementation `a1ce1394` |
| Working tree at start | clean |
| Checkpoint directory | `dist\recovery\stage4c1r2f1-pre-edit-20261024-155500\` (git-ignored, durable) |
| `repo-all-refs.bundle` SHA-256 | `9AD37D5FC8710510083594BBDCC676EFCF85C2883B253B776110A2D0D7780FD7` |
| `source-HEAD-c0c7191.zip` SHA-256 | `DF0F6E0984BD0E18C59EC7222A89CB2E4CBADDBED176DBCC22143DF4CB767959` |
| `BASELINE.txt` SHA-256 | `0774910A712D37F41BAA0898B325A1D04B37FE3C166B07F66CDBF37454274A50` |

The independent Stage 4C-1R2 PARTIAL reviewer report was supplied as authorization
input. No reviewer report file was present in the repository, so none is reproduced
or altered here; the report above (`PHASE45`) is preserved unchanged apart from the
clearly marked additive correction section.

No production database, installed application, credential/DPAPI secret, SLN21 or
DEMO21 collection, paused user run, provider endpoint or release artifact was
accessed or modified. All verification used disposable synthetic SQLite databases
and scripted/offline providers.

---

## 2. Mandatory reproduction against the unmodified baseline

The focused file `tests/test_v2_stage4c1r2f1_legacy_accounting.py` was written and
run against `c0c7191` **before** any source change: **13 failed, 4 passed**. The
four passing cases are the intended controls (a proven local refusal, an abandoned
reservation, a truncated-history reconciliation and the refusal/legacy-counter
control).

A separate reproduction script used the production ledger and a disposable
synthetic database. Baseline output:

```json
before: {"content_budget": 5, "cost_unknown_attempts": 5, "external_requests": 5,
         "history_incomplete_rows": 1, "history_legacy_rows": null,
         "history_limited": true, "measured_cost_usd": null,
         "request_ceiling": 5, "uncertain_attempts": 0,
         "unclassified_attempts": 5}
begin: uncertain
after:  {"content_budget": 2, "cost_unknown_attempts": 1, "external_requests": 1,
         "history_incomplete_rows": 0, "history_legacy_rows": null,
         "history_limited": false, "measured_cost_usd": null,
         "request_ceiling": 5, "uncertain_attempts": 1,
         "unclassified_attempts": 1}
```

This is the independently reported F1 sequence exactly: no dispatch, yet external
and unclassified attempts fell from five to one, `history_limited` cleared, the
per-content budget fell from five to two, and the experiment-wide ceiling stayed
five.

After the correction, the same script reports:

```json
before: {"content_budget": 5, "cost_unknown_attempts": 5, "external_requests": 5,
         "history_incomplete_rows": 1, "history_legacy_rows": 0,
         "history_limited": true, "measured_cost_usd": null,
         "request_ceiling": 5, "uncertain_attempts": 0,
         "unclassified_attempts": 5}
begin: uncertain
after:  {"content_budget": 5, "cost_unknown_attempts": 5, "external_requests": 5,
         "history_incomplete_rows": 0, "history_legacy_rows": 1,
         "history_limited": true, "measured_cost_usd": null,
         "request_ceiling": 5, "uncertain_attempts": 1,
         "unclassified_attempts": 5}
```

A separately recorded later response makes the total six (see §5), matching the
five legacy attempts plus one genuinely recorded attempt.

### Root cause

- `_summarize_attempt_history` counts the synthetic
  `reclassified_legacy_unknown` entry as one physical/external/unclassified
  attempt. That is correct as far as it goes, but it is not historical evidence for
  the older attempts.
- `provider_accounting` then entered the history-present path. It reconciled the
  durable counter only when `history_truncated` was true, so the marker-only history
  bypassed reconciliation.
- `provider_failed_attempts_by_content` had the same gap, and also summed the
  marker in both the `uncertain` and `unclassified` axes.

---

## 3. Legacy counter reconciliation algorithm

For every persisted `provider_visual_read` row the projection computes:

```
durable_external = attempts + (1 if final status == completed else 0)
history_external = classified external/possible attempts in attempt_history
```

`durable_external` is the ledger's cumulative external-intent total: `attempts`
counts reservations/unresolved attempts; a committed success has already released
its reservation, so the `completed` row contributes the final successful call.

Classification of historical evidence:

| Evidence | Treatment |
|---|---|
| No usable history (`physical_entries == 0`) | Existing legacy fallback: the durable counter is a conservative upper bound; `history_limited=true`; no fabricated known response. |
| Complete history, counter matches | Count the history exactly once; no counter addition. |
| History containing a `reclassified_legacy_unknown` marker | `history_legacy_rows += 1`; `gap = max(0, durable_external - history_external)`; gap is added to external **and** `unclassified_attempts`; `history_limited=true`. |
| History truncated at the 100-entry bound | `history_truncated_rows += 1`; the same conservative gap reconciliation. |
| Non-truncated history smaller than the counter | `history_incomplete_rows += 1`; `unexplained = max(0, durable_external - history_external - not_dispatched)`; only the unexplained remainder becomes external/unclassified, so a proven local refusal never becomes external. |

The retry budget uses the same counter and gap, with one correction: a marker
contributes to both the `uncertain` and `unclassified` axes but represents one
physical attempt, so it is counted once:

```
history_budget = max(0, failed + uncertain + unclassified - marker_entries)
if marker or truncated:
    budget += max(0, durable_external - history_external)
else:
    budget += max(0, durable_external - history_external - not_dispatched)
```

The gap never receives usage/cost evidence. It therefore stays in
`cost_unknown_attempts`; measured cost is only provider-reported usage attached to a
known-response attempt, and tentative cost only attached to a possibly-transmitted
attempt.

No persisted row is rewritten. No schema, column, migration, lifecycle or provider
path changes.

---

## 4. No-double-count evidence

- A complete two-failure history with a matching `attempts=2` counter reports two
  external attempts, two confirmed responses, two failed attempts and zero
  unclassified attempts; it is not four, and `history_limited=false`.
- A later successful attempt after a marker and release reports six external
  attempts, not ten: `durable_external` already includes the marker and the
  committed attempt, so only the four unrepresented legacy attempts are added.
- A later known failed response after a marker and release reports six external
  attempts, one known failure, one historical uncertain attempt (the marker) and
  five unclassified attempts. The marker's double membership in the uncertainty and
  unclassified axes is counted once in the retry budget.
- A truncated 100-entry history with `attempts=105` reports 105 external attempts
  (100 individually evidenced + five conservative unclassified), not 205. A 101-entry
  synthetic history with `attempts=106` follows the same reconciliation.
- A non-truncated two-entry history with `attempts=5` reports five external
  attempts and three unclassified attempts (`history_incomplete_rows=1`), not
  seven.

---

## 5. Retry-budget and request-ceiling evidence

| Fixture | Before reclassification | After no-dispatch reclassification | After release | After one later attempt |
|---|---|---|---|---|
| `attempts=1` | budget 1 | budget 1 | — | — |
| `attempts=2` | budget 2 | budget 2 | — | — |
| `attempts=5` | budget 5 | budget 5 | budget 5 | 5 (later success) / 6 (later known failure) |
| Experiment-wide `provider_request_count()` | 5 | **5** | 5 | 6 (later committed attempt) |

`MAX_CONTENT_ATTEMPTS` remains 2 and the live-pilot request ceiling remains the
existing durable `SUM(attempts) + COUNT(completed)` projection. The correction does
not bypass either ceiling: with a legacy budget of five, the policy already refuses
a sixth content attempt. The six-attempt projection is proven with an explicitly
seeded/recorded later attempt through the production ledger, not by weakening the
dispatch policy or sending anything.

---

## 6. Historical uncertainty and cost preservation

- The five unreconciled legacy attempts are reported as `unclassified_attempts`,
  never as confirmed responses or known failures.
- `history_limited=true` and `history_legacy_rows=1` remain visible after the
  reclassification and after an operator release.
- A legacy row carrying a top-level provider usage/cost estimate is **not** turned
  into measured cost by reclassification. Measured cost stays absent, tentative cost
  stays absent, `measured_outcomes` is zero, and the five attempts remain in
  `cost_unknown_attempts`.
- A later response contributes only its own usage: a committed later response with
  `$0.02` reports measured `$0.02` and five cost-unknown legacy attempts; a later
  known failed response reports measured `$0.01` and the same five unknown legacy
  attempts. The historical gap itself never receives a price.
- A proven local `not_dispatched` event remains non-external even when an ambiguous
  legacy counter exists; an abandoned pre-send reservation remains non-external and
  consumes no budget.

---

## 7. Fresh-process, runtime-envelope and bridge verification

- `tools/v2_stage4c1r2_accounting_reopen.py` reopened the same persistent SQLite
  file in a separate OS process. The vector
  (`attempts=5` → reclassify → release → one committed later response) reported
  `external_requests=6`, `confirmed_response_attempts=1`,
  `uncertain_attempts=1`, `unclassified_attempts=5`,
  `history_legacy_rows=1`, `history_limited=true`, measured `$0.02`,
  `cost_unknown_attempts=5`, `accounting_version=1.1.1` and
  `provider_request_count=6`.
- `aggregate_run_accounting` (the runtime envelope used by the bridge) reports
  `provider_requests=5`, cumulative external 5, unclassified 5,
  `history_legacy_rows=1`, `history_limited=true` for the marker fixture, with the
  same value in `provider_usage`.
- A real desktop bridge subprocess (existing synthetic fixture, offline scripted
  provider) exposes `history_legacy_rows` in both the raw `provider_accounting`
  object and the final JSON, and reports `accounting_version=1.1.1`. The nonzero
  marker projection is proven by the fresh-process and runtime-envelope tests above;
  no synthetic legacy row was injected into the bridge's own run.

---

## 8. Version and compatibility decision

| Version | Before | After | Reason |
|---|---|---|---|
| `V2_DURABLE_VERSION` | `1.1.0` | `1.1.0` | Lifecycle/state contract unchanged; 1.0.0 remains refused. |
| `V2_PROVIDER_ATTEMPT_FORMAT_VERSION` | `1.1.0` | `1.1.0` | No persisted representation change; existing histories are read unchanged. |
| `V2_PROVIDER_ACCOUNTING_VERSION` | `1.1.0` | **`1.1.1`** | Derived projection correction plus the additive `history_legacy_rows` diagnostic. Not persisted per row. |
| `V2_DEV_RUNTIME_VERSION` / `V2_PROVIDER_INTEGRATION_VERSION` | `1.1.0` | `1.1.0` | No runtime/provider contract change. |

No schema/table/column, migration, `INDEX_RULE_VERSION`, OCR/native flag, provider
model/prompt version or installed feature changed.

---

## 9. Changed files

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/v2_durable.py` | Marker count in the history summary; legacy/truncated counter reconciliation in `provider_accounting`; budget reconciliation and marker single-count in `provider_failed_attempts_by_content`; `history_legacy_rows`; accounting contract 1.1.1; documentation comments. |
| `bim_review_engine/bim_engine/v2_dev_runtime.py` | Runtime envelope carries `history_legacy_rows` in `provider_usage` and at the top level. |
| `desktop/bridge/bim_bridge.py` | Final JSON and recorded analysis extra carry `history_legacy_rows`. |
| `bim_review_engine/tests/test_v2_stage4c1r2_accounting.py` | Accounting-version assertions updated to 1.1.1. |
| `bim_review_engine/tests/test_v2_stage4c1r2f1_legacy_accounting.py` | New 18-test F1 regression matrix. |
| Documentation | `ARCHITECTURE.md`, `OPERATIONS.md`, `SECURITY.md`, `TESTING.md`, `README.md`, `AGENTS.md`, `CHANGELOG.md`, additive correction to `PHASE45`, this report. |

No `v2_provider_integration.py` change was required: the defect was purely in the
derived accounting/budget projection. The dispatch, timeout, release, pause/resume
and graph/comparison paths are untouched.

---

## 10. Verification results

| Suite | Result |
|---|---|
| New F1 matrix (`tests/test_v2_stage4c1r2f1_legacy_accounting.py`) | **18 passed** |
| Stage 4C-1R2 accounting suite | **23 passed** (within the 179-test targeted run) |
| Targeted V2/durable/provider/accounting/bridge set (11 files) | **179 passed** |
| Ceiling/findings/fan-out set (7 files) | **73 passed** |
| Full Python suite (`python -m pytest tests -q`) | **2205 passed, 12 skipped** (final run, 860.10 s; an earlier run before the added 101-entry boundary case passed 2204/12 in 875.97 s) |
| Desktop typecheck (`tsc --noEmit`) | **passed** |
| Desktop layout contract | **99/99 passed** |
| Desktop analysis status / copy contract | **passed** (5 states; 11 exact strings, 20 labels, consent preserved) |
| Rust/Tauri (`cargo test`) | **156 passed, 1 ignored** (lib) + **3** credential tests passed |

Desktop and Rust source were not changed by this slice, but their suites were
rerun as a regression boundary. The full Python run was completed after creating
this report so the documentation link test resolves. No live-provider or
customer-data benchmark was run.

Honesty note: one intermediate full run (same production code) failed only the
wall-clock concurrency benchmark `test_phase7_benchmark.py::test_concurrency_is_deterministic_and_faster`
at a measured speedup of 1.26 against its 1.3 threshold. It passed immediately in
isolation and the final full run passed. This slice does not touch concurrency,
scheduling, benchmark or timing code; the observation is recorded rather than
hidden.

Honest boundary: the earlier independent Stage 4C-1R2 review did not complete a full
Python suite; the full-suite result above belongs to this F1 correction and is not
attributed to that review. The F1 slice itself has **not** been independently
reviewed.

---

## 11. Documentation and local commits

| Purpose | Commit | Tree |
|---|---|---|
| Bounded F1 implementation and tests (17-test matrix) | `a0bd53a31155c125408840a6533f275d7763b114` | `3f0d161e0d189bf3cf8388d98c0cf4462059a19c` |
| Documentation successor: evidence report and Markdown updates | `1d533f84367708476723f4639ecd5b6fbd89427e` | `0be1f84a1fdbc3b72e508849a919f135c02b1c9d` |
| Documentation clarification: marker wording and historical ceiling | `f6dfc361ddc37198f8c51f563dbd39c08e58e88b` | `301f0b7ab060d0b8b7910fb383828a09d21a48f2` |
| Truncated-boundary test (101-entry case) and count updates | `a0ef1da27ff38f6a8d98a581a8fe50560472bd63` | `13a5dd36e1fff29b24774a03a8662ed0ad0fc615` |

These are **local** commits only. A final local provenance commit records the
completed chain in the handover. No push, merge, tag, package, installer or release
was produced. No production or installed state was touched.

---

## 12. Limitations

1. No independent adversarial review of this F1 correction has occurred; this
   report does not certify it.
2. No live provider call was made. The true billing outcome of a possibly
   transmitted legacy attempt remains unobservable; the gap stays
   unclassified/unknown, never confirmed spend.
3. A pre-fix 1.1.0 row may have a local-refusal attempt included in its persisted
   `attempts` counter. The non-marker contradictory-history path subtracts only
   *proven* `not_dispatched` events; an ambiguous legacy surplus is reported
   conservatively as possibly external and `history_limited` rather than claimed as
   an exact billable count. Historical rows are never rewritten. For such a
   historical pre-fix row, `provider_request_count()` may still count the old
   counter as an experiment-wide reservation; the corrected projection excludes the
   proven refusal from external accounting but does not silently lower the ceiling.
4. The bounded 100-entry history can drop early attempts. Truncation keeps its
   existing conservative reconciliation and remains visibly limited.
5. No installed-GUI or real-collection validation was performed. Runtime claims are
   the Python ledger, runtime-envelope and real bridge-subprocess boundaries.
6. Single-owner process assumption unchanged; cross-instance coordination is not
   provided.
7. The installed V2 Pause control remains hidden. Stage 4C-2 was not started.
8. Desktop/Rust source was not changed; their suites were rerun and passed as a
   regression boundary, not as a claim that this Python-only correction changes
   those layers.

---

## 13. State safety and final classification

No production/installed data, credentials, DPAPI secrets, SLN21/DEMO21 collection,
paused user run, release artifact or cloud provider was accessed or changed. No
push, merge, tag, package, installer or release was performed. All tests used
disposable synthetic fixtures and temporary SQLite databases.

**Final classification:**
`STAGE 4C-1R2-F1 CORRECTION PASSED — READY FOR FOCUSED INDEPENDENT VERIFICATION`
