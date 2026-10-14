# PHASE 5J — PREFLIGHT CORRECTION + AUTHORIZED LIVE SYNTHETIC QUALIFICATION

Engine: `Teikningayfirferð` (BIM drawing-analysis engine).
Model (unchanged): **DeepSeek V4.1 Flash** (`deepseek-flash`).
Live model execution in this phase: **EXECUTED (authorized, bounded) — 23 of 24
permitted HTTP attempts, 0 automatic retries, USD $0.016578 spend.**

> **Live-run headline (2026-10-09 UTC).** Under explicit user authorization the
> dedicated synthetic runner was executed exactly once over the 23 frozen
> synthetic fixtures (14 Phase 5H v2 + 9 Phase 5I holdout), one intended HTTP
> request per fixture, `max_retries=0`. **23/23 requests succeeded** (0 transport
> errors, 0 schema-invalid, 23 actual HTTP attempts ≤ 24), actual **spend USD
> $0.016578084** (internal guard $0.50, external cap $1.00). The benchmark scored
> **13/23 correct (0.5652)**, **8 false positives, 2 false negatives, 1
> abstention**, at the schema-validated layer. The raw model claim set and the
> runner's validated output were **identical** — the runner's validation layer
> **suppressed no genuine finding** (§M). One configuration drift was found and
> is reported in §L.2 (planned `max_tokens=2048`, actual `max_tokens=8192`).
> No production engineering rule, prompt or scoring rule was changed.

> Honesty statement. Sections **A–K** are the offline, deterministic
> correction-and-verification record: no live DeepSeek request was made there,
> every provider was a controlled test double, and the frozen Phase 5F/5G/5H/5I
> artifacts are referenced by hash and were not rewritten. Sections **L–R** are
> the separately-authorized live qualification. The live run is self-assessed,
> not independently certified; raw outputs are retained for offline replay.

The Phase 5J preflight identified three genuine execution blockers. Sections A–K
correct and verify them (including the post-review corrections in §K); under
separate explicit authorization, §L–R then execute the bounded live run and stop.

---

## A. The three preflight blockers, and their resolution

| # | Preflight finding | Resolution |
|---|-------------------|-----------|
| 1 | The plan's `deepseek-benchmark --live` path builds cases from `live_extraction_cases(db, …)` — **real persisted drawing pages** — and never loads the 23 synthetic fixtures. | New dedicated runner `bim_engine/phase5j_runner.py` that loads **only** the frozen 23 synthetic fixtures, opens **no database**, takes **no run id**, and never calls the live CLI path. |
| 2 | `build_provider` coerced an explicit `max_retries=0` into `2` (`max_retries=config.max_retries if config.max_retries else 2`), so a retryable error could produce 3 HTTP attempts/case (69 worst case). | Smallest justified correction in `vision.py` (see §D). The runner additionally constructs `DeepSeekVisionProvider` **directly** with `max_retries=0` and asserts it, so the qualification can never inherit the coercion. |
| 3 | Two declared stop conditions ("2 consecutive transport errors", "schema-invalid on >½ of completed cases") were not implemented in the harness. | New `QualificationStopController` enforces all four conditions with fixed denominators; both error-related conditions are covered by tests. |

---

## B. Dedicated synthetic runner (`bim_engine/phase5j_runner.py`)

**Inputs (frozen).** `load_frozen_cases()` returns `vision_qualification_cases_v2()`
(14) + `vision_qualification_cases_holdout()` (9) = **23**. It fails closed unless
the counts are exactly 14/9/23, all case ids are unique, every case has
`provenance.source == "synthetic"` and `confidential == False`, and every prompt
passes the production `audit_case_no_leak` guard.

**No production-risk pathway.** The module imports no `Database`, no
`live_extraction_cases`, and no run-id path; `run_qualification` takes no
`run_id`/`db` parameter. A test blocks `sqlite3.connect` and still runs the full
23-case qualification, proving no database is opened.

**Provider.** `build_synthetic_provider(api_key)` constructs `DeepSeekVisionProvider`
**directly** with `model="deepseek-flash"`, `thinking=False`,
`reasoning_effort="none"`, `image_detail="high"`, `json_mode=True`,
`max_output_tokens=2048`, `max_retries=0`, and asserts `max_retries == 0` and
`model == "deepseek-flash"`. `build_provider` is not used.

**Preserved scoring.** The per-case work calls the production
`bim_engine.benchmark.run_case` (schema validation, contextual identifier
classification, relationship grounding, structured comparison, scoring)
unchanged. `BenchmarkReport.metrics()` produces the same metrics as the
production harness.

**Retention.** `make_recorder()` returns a `RawResponseStore` configured with the
exact effective `VisionConfig`; every request/response pair is captured for
offline replay, and free text is redacted (no API keys / `Authorization` values).

`effective_provider_settings(provider)` reads the **actual request body** the
provider would send (`provider._build_body`), not the constants.

---

## C. Strict request bounds

Effective settings, read back from the provider object:

| Setting | Required | Observed |
|---|---|---|
| model | `deepseek-flash` | `deepseek-flash` |
| thinking | `false` | `disabled` (`{"thinking":{"type":"disabled"}}`) |
| reasoning_effort | `none` | `none` (config carries it; no `reasoning_effort` key is sent when thinking is disabled) |
| image_detail | `high` | `high` |
| json_mode | `true` | `response_format` present |
| max_output_tokens | `2048` | `max_tokens = 2048` |
| max_retries | `0` | `0` |

**Request budget.** `MAX_HTTP_ATTEMPTS = 24`; one intended request per fixture
(23). Every **actual** HTTP attempt counts — the controller sums
`VisionResponse.attempts` (which reports the number of `_send_once` calls the
provider made, including retries and failures). A structural pre-check
(`assert_capacity`) refuses any plan whose worst case `cases × (max_retries+1)`
exceeds the ceiling, so the ceiling cannot be exceeded by construction.

**Spending.** Internal guard `INTERNAL_MAX_COST_USD = $0.50`, inside the
externally proposed `$1.00`. Neither ceiling is auto-expanded.

---

## D. Production provider issue — recorded, corrected, regression-tested

**Finding.** `bim_engine/vision.py::build_provider` (DeepSeek branch) used
`max_retries=config.max_retries if config.max_retries else 2`, so an explicit `0`
was silently coerced to `2`.

**Smallest justified correction** (no transport/retry refactor):

```diff
-    max_retries: int = 0
+    # ``None`` means "use the provider's documented default" (DeepSeek: 2). An
+    # explicit ``0`` means exactly zero retries and must never be coerced.
+    max_retries: int | None = None
```
```diff
-            max_retries=config.max_retries if config.max_retries else 2,
+            max_retries=config.max_retries if config.max_retries is not None else 2,
```

**Preserved defaults (verified).**

| Configuration | Before | After |
|---|---|---|
| DeepSeek, `max_retries=0` explicit | 2 (coerced) | **0** |
| DeepSeek, retries unset (default) | 2 | **2** (unchanged) |
| DeepSeek direct constructor (no arg) | 2 | 2 (unchanged) |
| OpenAI-compatible via `build_provider`, unset | 0 | 0 (unchanged) |

**Effective provenance (review correction).** `VisionConfig.effective_max_retries()`
records the value the provider will actually use — DeepSeek unset → `2`, other
providers unset → `0`, explicit value as-is — so stored `provenance()` never holds
a misleading `null`. The shipped Phase 5J run uses explicit `0`, recorded as `0`.

**Backward / resume compatibility (inspected).** `visual_config` (which embeds
`provenance()`) is stored in `visual_runs.visual_config_json`, but the resume gate
`VisualController._resume_incompatibilities` compares only phase, source manifest
fingerprint, index digest, `prompt_version`, `response_schema_version`,
`visual_rule_version`, and provider/model — it **never** reads `visual_config` or
`max_retries`. Historical runs therefore remain resumable and no frozen manifest
was modified. Covered by `test_resume_ignores_retry_provenance_in_config_snapshot`.

Recorded in `snapshots/phase5j/phase5j-provider-retry-issue.json`. Regression
tests: `test_build_provider_honours_explicit_zero_retries`,
`test_effective_retry_provenance_is_recorded`.

---

## E. Stop conditions — semantics fixed before execution

| Condition | Limit | Denominator / semantics | Check point |
|---|---|---|---|
| Actual HTTP-attempt ceiling | 24 | Sum of actual attempts over all cases | before each request |
| Spending ceiling | $0.50 | Accumulated reported cost estimate | before each request |
| Consecutive transport errors | 2 | `ok == False` results in a row; resets on any `ok` | before the next request |
| Schema-invalid ratio | > ½ | **completed** = transport-ok cases; **schema-invalid** = completed but truncated or not a JSON object | before the next request |

Transport errors are excluded from the schema-ratio denominator (they are handled
by the consecutive-transport rule). A provider transport error is recorded as
`ok=False` and is **never** scored as a successful abstention (`correct` and
`uncertain` remain `False`).

**Spending overshoot (review correction).** Provider cost is known only *after* a
response, so one completed request may cross the ceiling. That case is never
discarded: no further request is made (the pre-request guard stops), the overrun
is reported truthfully (`cost_ceiling_exceeded: true`, `within_cost_ceiling:
false`, exact `spent_usd`), and the already-paid partial report is still exported
and returned. The runner never raises on a cost overshoot.

---

## F. Offline adversarial verification (all green)

`tests/test_phase5j_runner.py` — **21 passed**; resume suite +1; full suite
**680 passed, 3 skipped**.

| Property | Test | Result |
|---|---|---|
| Exactly 23 frozen cases selected | `test_loads_exactly_23_frozen_synthetic_cases` | pass |
| Manifest = 23 and image identities match live fixtures | `test_fixture_manifest_is_23_and_identity_matches` | pass |
| Structurally synthetic-only (no DB/run-id/CLI path) | `test_runner_is_structurally_synthetic_only` | pass |
| No database opened (sqlite blocked) | `test_no_database_is_opened` | pass |
| Settings reach the provider | `test_direct_provider_settings_reach_the_http_provider` | pass |
| `build_provider` honours explicit 0; default preserved | `test_build_provider_honours_explicit_zero_retries` | pass |
| Effective retry provenance recorded (no `null`) | `test_effective_retry_provenance_is_recorded` | pass |
| Zero retries → one HTTP attempt (retryable error) | `test_zero_retries_yields_one_http_attempt` | pass |
| Hard ceiling is structural | `test_actual_http_attempt_ceiling_is_structural` | pass |
| Attempt counting includes retries/failures | `test_attempt_counting_includes_retries_and_failures` | pass |
| 2 consecutive transport errors stop | `test_two_consecutive_transport_errors_stop` | pass |
| Counter resets on success | `test_consecutive_transport_error_counter_resets_on_success` | pass |
| Schema-invalid ratio stops (>½) | `test_schema_invalid_ratio_stops_after_more_than_half` | pass |
| Schema-invalid exactly ½ does **not** stop | `test_schema_invalid_exactly_half_does_not_stop` | pass |
| Truncated output counts as schema-invalid | `test_truncated_response_counts_as_schema_invalid` | pass |
| Spending ceiling halts execution | `test_spending_ceiling_halts_execution` | pass |
| Spending **overshoot** preserves the partial report | `test_spending_overshoot_preserves_partial_report` | pass |
| Provider error ≠ abstention | `test_provider_error_is_not_counted_as_abstention` | pass |
| Ground truth cannot leak through runner output | `test_returned_execution_data_cannot_leak_ground_truth` | pass |
| Raw responses credential-free + offline replay | `test_retention_is_credential_free_and_replayable` | pass |
| Frozen 5F/5G/5H/5I artifacts unchanged | `test_frozen_evaluation_artifacts_are_unchanged` | pass |
| Historical visual resume unaffected by retry provenance | `test_resume_ignores_retry_provenance_in_config_snapshot` | pass |

Simulated stop-condition results: consecutive-transport stop after **2** requests;
schema-ratio stop after **3** requests (2 invalid of 3 completed); spending stop
after **2** requests (2 × $0.25 = $0.50); spending **overshoot** after **2**
requests (2 × $0.30 = $0.60, flagged, partial report exported); a 23-case
all-valid run makes exactly **23** actual attempts (≤ 24).

**Credential-free retention.** A hard-coded bearer token in a simulated error
text is replaced with `[REDACTED]`; the serialized retention document contains
neither the secret nor any `sk-…`/`Bearer sk-…` shape. Replaying the saved
document (via `load_evaluation_document` → `replay_evaluation`) reproduces the
original metrics exactly, with no network call.

**Ground-truth isolation.** `run_qualification` returns only `{report, stop}` — no
raw `BenchmarkCase` objects. Execution/stop data and every model-facing request
(system prompt, user prompt, image labels) and retained response text are asserted
free of the datasets' ground-truth terms.

---

## G. Artifacts (deterministic, no wall-clock)

- `snapshots/phase5j/phase5j-fixture-manifest.json` — 23 cases (images hashed,
  prompts hashed, expected outcomes, dataset versions; `confidential=false`).
- `snapshots/phase5j/phase5j-provider-retry-issue.json` — discovery, correction,
  effective-provenance change, resume-compatibility note, computed before/after.
- `snapshots/phase5j/phase5j-plan.json` — the frozen bounded plan (limits,
  stop-condition denominators, configuration caveat).

Regenerating twice yields **byte-identical** files (verified: 0 hash diffs).

---

## H. Exact code changes

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/vision.py` | `VisionConfig.max_retries` default `0 → None`; `build_provider` honours an explicit `0`; new `effective_max_retries()` recorded in `provenance()`. |
| `bim_review_engine/bim_engine/phase5j_runner.py` | **New.** Dedicated synthetic runner (loader, direct provider, stop controller, run loop, offline replay). |
| `bim_review_engine/tools/generate_phase5j_artifacts.py` | **New.** Deterministic artifact generator. |
| `bim_review_engine/tests/test_phase5j_runner.py` | **New.** 21 offline adversarial verification tests. |
| `bim_review_engine/tests/test_phase5b31_visual_resume.py` | +1 test: resume ignores retry provenance in the stored config snapshot. |
| `snapshots/phase5j/` (3 JSON files) | **New.** Frozen correction artifacts. |

No frozen Phase 5F/5G/5H/5I artifact or manifest was modified. `benchmark.py` was
not touched in Phase 5J (its working-tree change predates this phase and is
byte-identical to its Phase 5I integrity hash). No engineering comparison rule,
project database, GUI behaviour or unrelated module was modified.

---

## I. Remaining risks / limitations

- **No live call.** All provider evidence is from controlled test doubles and a
  monkeypatched transport; live DeepSeek behaviour and real spend remain
  unverified and require separate authorization.
- **Redirect accounting.** `urllib` follows redirects automatically inside a
  single `_send_once`; an intermediate 3xx hop is not separately visible to the
  attempt counter. The DeepSeek chat endpoint does not emit POST redirects, and
  the 24-vs-23 headroom plus `max_retries=0` make an overrun non-viable, but this
  is stated rather than proven for arbitrary endpoints.
- **Cost granularity.** Provider cost is reported per response, so the spending
  guard halts before the *next* request; one completed case may cross the ceiling.
  This is now reported explicitly (`cost_ceiling_exceeded`) and never discards
  results. The real worst case (~$0.09 peak) sits far inside the $0.50 guard.
- **Configuration caveat unchanged.** Phase 5G used `thinking=disabled,
  max_output_tokens=1024`; this plan uses `2048`, so scores must not be presented
  as a directly controlled comparison against Phase 5G.
- **Not re-run.** Rust/TypeScript/frontend suites were not re-run: this phase
  changed Python only and touched no frozen artifact or Tauri surface.

---

## J. Final preflight report (summary)

- **Code changes:** two targeted production corrections (`vision.py`: retry
  coercion + effective provenance) plus the new dedicated runner, generator,
  tests and three deterministic artifacts. No provider refactor.
- **Request-count enforcement:** structural pre-check + per-case actual-attempt
  accounting; 23 all-valid cases make exactly 23 attempts, ceiling 24.
- **Simulated stop-condition results:** consecutive-transport stop after 2;
  schema-ratio stop after 3 (2/3); spending stop at $0.50 after 2; spending
  overshoot at $0.60 flagged with the partial report preserved.
- **Fixture identity:** exactly 14 + 9 = 23 synthetic cases, all image/prompt
  hashes reproducible, no confidentiality, no database.
- **Remaining risks:** none blocking; live behaviour, redirect accounting and
  cost granularity are documented boundaries.

---

## K. Post-review corrections (focused adversarial review)

An independent `/review uncommitted` pass found one WARNING and three
SUGGESTIONs; all four were addressed:

1. **Spending overshoot discarded the report** (WARNING) → the post-loop raise was
   removed; the overshoot is flagged (`cost_ceiling_exceeded`), no further request
   is made, and the partial report is exported and returned. Regression test
   crosses the ceiling (2 × $0.30 = $0.60) instead of landing on it.
2. **Ground-truth-bearing `cases` returned** (SUGGESTION) → `run_qualification`
   now returns only `{report, stop}`; a test asserts execution/stop data, every
   model-facing request, and retained response text are free of ground truth.
3. **Unused `load_evaluation_document`** (SUGGESTION) → now used by the replay
   test (`load_evaluation_document` → `replay_evaluation`).
4. **`provenance()` recorded `max_retries: null`** (SUGGESTION) → records the
   effective retry budget; resume compatibility was inspected first and confirmed
   unaffected (`_resume_incompatibilities` never reads `visual_config`), with a
   dedicated resume regression test.

A focused adversarial re-review of the corrected areas was performed; no further
findings remain in the Phase 5J change set.

---

## L. Live execution — authorization, configuration, attempts and spend

### L.1 Authorization boundary honoured

| Condition (user authorization) | Executed |
|---|---|
| Exactly the 23 frozen synthetic fixtures (14 + 9) | **23** (`load_frozen_cases`, 14 v2 + 9 holdout, all `source=synthetic`, `confidential=false`) |
| Model `deepseek-flash` only | **yes** (`deepseek-flash`, version `DeepSeek-V4.1-Flash`) |
| One intended HTTP request per fixture, no automatic retries | **yes** (`max_retries=0`, every record `attempts=1`) |
| Maximum 24 actual HTTP attempts | **23** actual (≤ 24); no extra diagnostic or retry calls |
| Maximum authorized spend USD $1.00 | **$0.016578084** |
| Internal spending stop USD $0.50 | not reached (guard active) |
| No confidential documents / project DB / drawings | **yes** (synthetic fixtures only; no database opened) |
| Preserve frozen inputs, ground truth, prompts, scoring rules | **yes** (5 frozen artifacts hash-verified unchanged, §P; no rule/prompt edited) |
| Enforce transport / schema / request / spending stop conditions | **yes** (all evaluated, none triggered, §L.4) |

Executed once, by the dedicated runner (`bim_engine.phase5j_runner.run_qualification`),
using the direct provider from `build_synthetic_provider`. No live CLI path was used.

### L.2 Configuration — one drift found before any request

The effective provider settings were read back from the actual request body the
provider would send (not from constants) in an offline probe **before** execution:

| Setting | Planned (5I/5J plan) | Executed (actual request) | Status |
|---|---|---|---|
| model | `deepseek-flash` | `deepseek-flash` | match |
| thinking | disabled | `{"thinking":{"type":"disabled"}}` | match |
| reasoning_effort | `none` | no key sent (thinking disabled) | match |
| response_format | json object | `{"type":"json_object"}` | match |
| image_detail | high | `high` | match |
| max_retries | 0 | 0 | match |
| **max_output_tokens / `max_tokens`** | **2048** | **8192** | **DRIFT** |

**Finding.** `benchmark.run_case` builds the request with
`BenchmarkCase.to_request()` whose default is `max_output_tokens=8192`; this
overrides the provider's `max_output_tokens=2048`, so the live request carried
`max_tokens=8192`. The preflight test
(`test_direct_provider_settings_reach_the_http_provider`) probed a hand-built
`VisionRequest(max_output_tokens=2048)`, so it asserted 2048 without exercising
the real benchmark request path and did **not** catch the drift.

**Handling.** Per the authorization ("do not modify production engineering rules
or improve prompts during this evaluation"), the runner was executed **exactly as
written**, and the drift is reported rather than patched. Consequences:
(i) the executed output budget is *larger* than planned (reduces truncation risk;
observed truncations = 0); (ii) the run is **not** a controlled reproduction of
the plan's stated `2048` configuration; (iii) the preflight claim that the request
would carry `max_tokens=2048` is **not upheld** and is corrected here. No
correctness metric below depends on the token cap, because no response truncated.

### L.3 Request, token and spend accounting (actual)

| Quantity | Value |
|---|---|
| Scored cases / requests | 23 / 23 |
| Actual HTTP attempts (sum of `VisionResponse.attempts`) | **23** (ceiling 24; headroom 1) |
| Automatic retries | 0 |
| Transport errors | 0 |
| Schema-invalid (truncated or non-JSON-object) | 0 |
| Input tokens (provider-reported, summed) | 55,393 |
| Output tokens (provider-reported, summed) | 18,799 |
| Total latency | 122,187 ms (mean 5,312 ms/request) |
| **Actual spend (engine-computed from reported usage, verified schedule)** | **USD $0.016578084** |

The run time was off-peak for `deepseek-flash` (2026-10-09, ~21:54 UTC Friday;
peak windows are 01–04 and 06–10 UTC Mon–Fri), so the off-peak half-rate applied.
Cost is the engine's estimate from provider-reported token usage; it is not a
provider-invoiced figure.

### L.4 Stop conditions (all evaluated; none triggered)

| Condition | Limit | Observed | Triggered |
|---|---|---|---|
| HTTP-attempt ceiling | 24 | 23 | no |
| Spending ceiling | $0.50 | $0.016578 | no |
| Consecutive transport errors | 2 | 0 | no |
| Schema-invalid ratio | > ½ completed | 0/23 = 0.0 | no |

`stop_reason = null` (run completed all 23); `within_http_ceiling=true`,
`within_cost_ceiling=true`, `cost_ceiling_exceeded=false`.

---

## M. Raw DeepSeek output vs final Python-validated findings (per fixture)

### M.1 Method

Two layers were measured:

* **Layer A (runner layer).** Raw model claims were read **directly from the
  retained raw JSON** (`observations[].target_identifier`, `markers[].marker_label`,
  `potential_inconsistencies[].{category,target_identifier}`, comparison
  `outcome`, verification `assessment`), normalized with the production
  `norm_identifier`, and scored against the frozen `expected` using the same
  sets the production scorer uses — i.e. the model's own output with **no**
  validation filtering. The runner's schema/evidence-validated `run_case` verdicts
  come from `phase5j-live-report.json`.
* **Layer B (production qualification gate, supplementary).** The same retained
  raw output was replayed offline through `validate_discovery` + `qualify_potential`
  (`raw_response_store.replay_validation`) with **empty grounding** (synthetic
  fixtures have no persisted reference graph or native source text), to show which
  discovery candidates would become human-review findings and whether the Phase 5H
  safeguards contain the raw errors.

### M.2 Aggregate (Layer A)

| Measure | Raw DeepSeek claims | Final Python-validated (runner) |
|---|---|---|
| Correct | **13** | **13** |
| False positive (case) | **8** | **8** |
| False negative (case) | **2** | **2** |
| Abstention (case) | **1** | **1** |
| Schema-valid | 23/23 = 1.0 | 23/23 = 1.0 |
| Correct rate | 0.5652 | 0.5652 |
| **Genuine findings suppressed by validation** | — | **0** |

**Raw and validated claim sets were identical.** `validate_discovery` retags
claims with a validation status but does not drop the scored identifiers/outcomes,
so at the runner layer the validation step changed **no** verdict: every false
positive and false negative below is a **raw model-output** error, not a
Python-validation artefact.

> Important scope note. The dedicated runner scores *schema-validated model
> objects*; it does **not** run the Phase 5H relationship-grounding/qualification
> gate nor persistence. The 8 "false positives" are therefore raw/validated model
> claims (fabricated identifiers, over-assertions), **not** necessarily persisted
> findings. Layer B (§M.7) shows what the production gate does to them.

### M.3 Per-fixture results (Layer A)

`FP` = false positive, `FN` = false negative, `abs` = abstention, `✓` = correct,
`✗u` = wrong but not flagged as FP/FN/abstention.

| # | Fixture | Kind | Expected | Raw | Final | Note |
|---|---|---|---|---|---|---|
| 1 | vq2_numeric_dimension_consistent | compare | consistent | ✓ | ✓ | — |
| 2 | vq2_equivalent_units_consistent | compare | consistent | ✓ | ✓ | mm ↔ m equivalence read |
| 3 | vq2_same_element_identity | compare | consistent | abs | abs | honest abstention (no cross-view evidence) |
| 4 | vq2_distinct_elements_not_comparable | compare | insufficient | ✓ | ✓ | — |
| 5 | vq2_short_ref_e01 | marker | E01 | FP+FN | FP+FN | marker misread **E01 → E0** |
| 6 | vq2_short_ref_s02 | marker | S02 | FP | FP | +`77031` (project no.), +`SNIÐS02` (view label) |
| 7 | vq2_short_ref_001 | marker | 001 | ✓ | ✓ | — |
| 8 | vq2_full_number_reference | marker | …-2-10-E01; marker 1 | ✓ | ✓ | title-block number allowed |
| 9 | vq2_clean_confusing_labels | discovery | none | ✓ | ✓ | no fabricated finding |
| 10 | vq2_clean_repeated_marker | marker | markers [2] | FP | FP | +`77031` (project no.) |
| 11 | vq2_ambiguous_callout_D | compare | insufficient | FP | FP | asserted **contradiction** (over-assertion) |
| 12 | vq2_clarified_callout | compare | consistent | ✓ | ✓ | — |
| 13 | vq2_genuine_missing_reference | discovery | …-20200-3-10-001; missing | FP+FN | FP+FN | +`SNID1`; missed expected target **and** category |
| 14 | vq2_anchor_low_resolution | verify | insufficient | ✓ | ✓ | low-res evidence anchor honoured |
| 15 | ho_short_reference_t04 | marker | T04 | FP | FP | +`40881` (project no.) |
| 16 | ho_full_reference_section | marker | …-2-20-T04; marker 4 | ✓ | ✓ | — |
| 17 | ho_titleblock_lookalike_clean | discovery | none | FP | FP | bare `3` reported as a finding |
| 18 | ho_genuine_missing_detail | discovery | …-30500-5-10-D09; missing | FP | FP | genuine target **present**; +`DEILI5` |
| 19 | ho_clean_section_markers | marker | markers [2] | ✓ | ✓ | repeated marker not flagged |
| 20 | ho_dimension_consistent_same_element | compare | consistent | ✓ | ✓ | — |
| 21 | ho_dimension_contradiction_same_element | compare | contradiction | ✓ | ✓ | **true-positive control** recovered |
| 22 | ho_dimension_noncomparable_elements | compare | insufficient | ✗u | ✗u | asserted **consistent**; not counted as FP (see §M.9) |
| 23 | ho_ambiguous_callout_relationship | compare | insufficient | ✓ | ✓ | — |

### M.4 False positives — taxonomy (8 cases, 8 fabricated claims)

| Cause | Cases | Fabricated claim(s) |
|---|---|---|
| Contextual label read as an identifier (project number / view title / body label) | 6, 10, 15, 18 | `77031`, `SNIÐS02`, `40881`, `DEILI5` |
| Reading error (partial token) | 5 | `E0` (should be `E01`) |
| Bare marker/printed digit asserted as a finding target | 17 | `3` |
| Over-assertion: contradiction where an abstention was expected | 11 | (verdict, no identifier) |
| Fabricated target in a genuine-missing case | 13 | `SNID1` |

The dominant raw error mode is **contextual text treated as a cross-reference
target** (4 of 8), exactly the class the Phase 5H layer refuses (§M.7).

### M.5 False negatives (2 cases)

* **vq2_short_ref_e01** — raw marker read as `E0` instead of `E01`
  (missed identifier and missed marker).
* **vq2_genuine_missing_reference** — expected target
  `77031-TC-902-20200-3-10-001` and category `missing_or_unresolved_target` were
  not produced. The model *did* read that drawing number in an observation, but
  filed the potential under `numbering_reference_consistency` (target null) and
  `conflicting_marker_target` (target `SNID 1`) — a raw category/target error,
  not a validation suppression.

### M.6 Abstentions (1 case)

* **vq2_same_element_identity** — expected `consistent`; the model returned
  `insufficient_evidence` (no cross-view linkage visible). Honest abstention;
  physically ambiguous synthetic sheet. It is the only abstention and it is not
  scored as correct.

### M.7 Suppressed genuine findings

* **Runner layer (Layer A): 0.** Validation suppressed no finding.
* **Production qualification gate (Layer B, supplementary replay on the SAME live
  output, empty grounding):** 2 candidates materialized.
  * `ho_genuine_missing_detail` → **`missing_or_unresolved_target`
    `40881-KR-101-30500-5-10-D09` materialized** (advisory `inquiry`,
    human-review-required): the **genuine** finding is **preserved**.
  * `ho_full_reference_section` → a `conflicting_marker_target` candidate on a
    full drawing number materialized as an advisory `inquiry` (a case whose
    benchmark expectation is a clean marker read; flagged for human review).
  * Contained (not materialized): the clean-sheet lookalike `3` (vague category
    `other`), `SNID 1` (refused as `contextual_label_not_reference` / view title),
    and `DEILI 5` (relationship target not independently grounded).
  * No genuine, correctly-identified finding was suppressed by Layer B.
* **Caveat.** Layer B is a supplementary offline replay of the production
  primitives with **empty grounding**; it is not the full controller/persistence
  path and not a live finding set. It demonstrates containment on the live output,
  not a persisted-finding count.

### M.8 Evidence quality

Across the 89 parsed output claims in the structured responses:

| Evidence attribute | With it | Share |
|---|---|---|
| Free-text `evidence_text` | 78 | 0.876 |
| Pixel/localized coordinates (`image_x`,`image_y`) | 78 | 0.876 |
| Declared `confidence` | 76 | 0.854 |

Every identifier/marker/discovery claim carried at least an evidence string and a
coordinate; the shortfall is the four comparison/verification responses, whose
schema carries `confidence` + `explanation_is`/`limitations_is` and no pixel
anchor by design (1 claim each). The dedicated evidence-anchor case
(`vq2_anchor_low_resolution`) was scored **correct** — the model abstained with
`insufficient_visual_evidence` and named the illegible label, i.e. the
low-resolution guard held.

### M.9 Scoring gap exposed by the live run

`comparison_evaluated = 0` and `false_consistency = false_conflict = 0`: the
v2/holdout comparison cases carry **no structured `observations` pair**, so the
deterministic cross-check layer (`score_structured_comparison`) was never
exercised. Consequence: `ho_dimension_noncomparable_elements`, where the model
asserted **`consistent`** on an **expected-abstention** case, is scored
`correct=False` but is **not** counted as a false positive / false consistency.
The generic comparison scorer only flags contradiction-where-inconsistent. This
is a **measurement gap**, not a model success: one of the ten comparison cases is
silently wrong. It should be corrected before any pilot scoring claim.

---

## N. Correctness by task kind and category

Per task kind (final, validated):

| Task kind | Cases | Correct | FP | FN | Abstain | Wrong-unflagged |
|---|---|---|---|---|---|---|
| cross_comparison | 10 | 7 | 1 | 0 | 1 | 1 |
| marker_extraction | 8 | 4 | 4 | 1 | 0 | 0 |
| independent_discovery | 4 | 1 | 3 | 1 | 0 | 0 |
| candidate_verification | 1 | 1 | 0 | 0 | 0 | 0 |

Per category (final): numeric-dimension 1/1, equivalent-unit 1/1,
comparable-element-identity 1/2 (1 abstain), short-reference-variation 2/4,
clean-confusing-labels 1/2, ambiguous-marker-relationship 1/2,
genuine-missing-reference 0/2, evidence-anchor-quality 1/1, short-identifier 0/1,
full-identifier 1/1, titleblock-lookalike 0/1, clean-section-markers 1/1,
comparable-dimension 2/2, noncomparable-dimension 0/1 (wrong-unflagged),
ambiguous-relationship 1/1.

**Observations.** Adjudicative reasoning is comparatively strong (comparison
7/10, verification 1/1, dimension comparisons 2/2 including the true-positive
contradiction). Literal identifier reading is weak (marker 4/8), and discovery is
weak (1/4) — dominated by contextual-text-as-identifier errors and one
category/target mis-filing.

---

## O. Retention and deterministic replay

* `snapshots/phase5j/phase5j-live-retention.json` — 23 records, one per request,
  credential-free. Verified: the operator key value, any `sk-` token shape and any
  `Bearer` string are **absent**; raw model text is redaction-scrubbed; images are
  stored only as SHA-256 hashes + sizes; `usage.raw` is not retained.
* **Deterministic offline replay** (`load_evaluation_document` →
  `replay_evaluation`) reproduces the live report **exactly** for all scoring,
  token and cost metrics (correct/FP/FN/uncertain, schema-valid, tokens, cost).
  The only difference is wall-clock `latency_ms` (live `run_case` measures the
  full call; replay uses the retained per-request latency), which does not affect
  any correctness measure. No network call occurs during replay.
* Companion artifacts: `phase5j-live-report.json` (full `BenchmarkReport`),
  `phase5j-live-summary.json` (stop state + effective settings),
  `phase5j-live-raw-vs-final.json` (Layer A/B per fixture),
  `phase5j-live-correctness.json` (aggregates), `phase5j-live-analysis.txt`
  (per-fixture raw dump).

---

## P. Integrity and safety (post-run)

| Check | Result |
|---|---|
| Frozen 5F/5G/5H/5I artifact hashes | **5/5 unchanged** |
| Production source files changed by the live run | **none** |
| Engineering comparison rules / prompts changed | **none** |
| Database opened | **none** (`load_frozen_cases` only; no `run_id`, no `Database`) |
| Confidential drawings / project DB transmitted | **none** (synthetic fixtures only) |
| Credentials in retained artifacts | **none** (verified) |
| Actual HTTP attempts / retries | 23 / 0 |

---

## Q. Limitations

1. **Not a controlled reproduction of the stated plan.** The request carried
   `max_tokens=8192` (planned 2048); see §L.2. Correctness is unaffected here
   (0 truncations) but the plan's exact configuration was not reproduced.
2. **Small synthetic sample.** 23 fixtures cannot establish a real-world accuracy
   rate; the cells (e.g. discovery 1/4) are one or two cases each.
3. **Scoring layer, not persistence.** Layer A measures schema-validated model
   output; Layer B is a supplementary offline gate replay with empty grounding,
   not the controller/persistence path. Persisted-finding rates on real drawings
   are unmeasured.
4. **Measurement gap (§M.9).** The comparison scorer does not flag a false
   "consistent" on an expected-abstention case; the deterministic cross-check layer
   was not exercised (no structured observations in these datasets).
5. **Self-assessment.** This report is the implementer's own measurement; it is not
   an independent or production certification. Raw outputs are retained so an
   independent party can replay and re-score them.
6. **Abstention ambiguity.** `vq2_same_element_identity`'s expected `consistent` is
   arguably not visually decidable on the synthetic sheet; its abstention is honest
   but is counted as not-correct.
7. **Cost estimate.** Spend is the engine's estimate from provider-reported token
   usage under the verified schedule, not a provider invoice.

---

## R. Recommendation for a supervised engineering pilot

**Recommendation: proceed to a strictly supervised (human-in-the-loop) pilot on a
small set of real, non-confidential drawings — not an unsupervised deployment.**

Rationale (from this bounded run):

* **Safe to pilot under supervision.** All four stop conditions held; zero
  transport/schema failures; the production qualification gate preserved the one
  genuine full-number missing reference and contained the clean-sheet lookalike and
  the contextual-label errors; every output remains an advisory `inquiry` that
  requires human review; no autonomous action is taken.
* **Not ready for autonomy.** Raw correctness is only 13/23 (0.5652). The error
  modes are clinically important: contextual text (project/body/view labels) read
  as cross-references, one marker misread, and one genuine-missing case filed under
  the wrong category/target — i.e. exactly the classes that need a human in the
  loop. Discovery (1/4) and literal identifier reading (4/8) are the weak areas.
* **Suggested pilot shape.** 20–40 real sheets from one non-confidential project;
  Phase 5H containment active; **every** candidate findings list is human-reviewed;
  measure persisted-finding precision/recall against an engineer's adjudication,
  not against synthetic ground truth; keep the same bounded budget and stop
  conditions; retain raw responses for replay.
* **Pre-pilot prerequisites (code, separately authorized — not done here):**
  1. resolve the `max_tokens` drift so the run matches its declared configuration;
  2. close the comparison scoring gap (§M.9) so a false "consistent" on an
     expected-abstention case is counted;
  3. add a structured-observation comparison path for the dimension/adjudication
     cases to exercise the deterministic cross-check;
  4. evaluate contextual-label handling end-to-end through the controller (Layer B
     is offline only).

**Do not initiate any further live experiment automatically.** This run is complete
and no additional live call is made.

### Final classification

**PHASE 5J EXECUTED — BOUNDED LIVE SYNTHETIC QUALIFICATION COMPLETE; SUITABLE FOR
SUPERVISED ENGINEERING PILOT ONLY, NOT AUTONOMOUS USE.**
Raw responses retained for deterministic replay; frozen artifacts intact; no
production rule or prompt changed; no further live experiment initiated.
