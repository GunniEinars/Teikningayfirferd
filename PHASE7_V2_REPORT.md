# PHASE 7 REPORT — Controlled Runtime Integration & Synthetic End-to-End Qualification

Roadmap: `ARCHITECTURE_V2.md` §M (approved Phase 7, off by default).
Status: see §O (final verdict).

Honesty legend: **PROVEN** = observed from code/runtime/tests here; **IMPLEMENTED**
= production/qualification code added; **VERIFIED** = a specific runtime path was
exercised here; **NOT VERIFIED** = needs another environment/provider/reviewer;
**LIMITATION** = a boundary intentionally left in place.

Governing principle (unchanged): *how do we perform the best possible engineering
review of this particular drawing collection, with the least unnecessary work?*

Related authoritative documents: [ARCHITECTURE_V2.md](ARCHITECTURE_V2.md) (§M),
[ENGINEERING_SKILLS.md](ENGINEERING_SKILLS.md), [CHANGELOG.md](CHANGELOG.md),
[GIT_WORKFLOW.md](GIT_WORKFLOW.md), and the Phase 1–6 reports.

---

## A. Roadmap and Git starting point (Gate 0)

**PROVEN.** Before any change: `AGENTS.md`, `ARCHITECTURE_V2.md` (§M), the Phase
5–6 reports, the DEMO21 audits and the follow-up-amplification remediation were
read, and the V2 modules were inspected directly.

- **Authoritative repository confirmed:** `git rev-parse --show-toplevel` prints
  `…\Yfirferð teikninga númera sniða` (the `.git` repo), not the stale accented
  sibling. Working tree was clean at the documented sanitized root.
- **GitHub synchronized:** `origin` = `https://github.com/GunniEinars/Teikningayfir-.git`;
  `master` up to date with `origin/master`; single sanitized root commit
  `6eac2bc` at the start of this phase.
- **Accepted V2 modules (off by default, imported by no production path):**
  `drawing_model`, `evidence_envelope`, `native_evidence`, `semantic_corroboration`,
  `skill_dimension`, `skill_router`/`skills`, `specialist_planning`, `orchestrator`,
  `v2_qualification`, `v2_lifecycle`, `v2_engineering_policy`, `v2_durable`,
  `v2_provider_boundary`, `v2_provider_integration`.
- **Production boundary (unchanged):** the shipped V1 path
  (`ProcessingController` → `IndexingController` → `DetectionController` →
  `VisualController`) and the Tauri shell. Phase 6 verified no production module
  imports any V2 module; `SCHEMA_VERSION` is 9 with no `v2_*` DDL in `storage.py`.
- **Smallest correct implementation path:** the V2 modules already implement
  planning, deterministic execution, durable lifecycle and a gated provider
  boundary as *libraries*. Phase 7 adds **one** integrated DEV-only driver that
  connects them through the existing runtime (evidence → plan → durable →
  bounded execution → rendered region → provider boundary → coverage), and
  surfaces it through the bridge/Rust/UI behind an explicit dev gate. No second
  scheduler, task database, provider stack or application is created.
- **Confidentiality:** every fixture used here is a synthetic PyMuPDF drawing
  (`tests/_pdf_fixture.py`, `tests/_v2_phase5_fixtures.py`,
  `tests/_v2_phase6_fixtures.py`). No client data was reintroduced; the local-only
  confidential backup was not read or uploaded.

---

## B. Actual V2 runtime integration implemented

**IMPLEMENTED / VERIFIED.** New module
`bim_review_engine/bim_engine/v2_dev_runtime.py` (`V2_DEV_RUNTIME_ENABLED = False`,
gate `BIM_V2_DEV=1`). One pass (`run_v2_dev_analysis`) does:

1. **Evidence** — consumes the canonical evidence the shipped extraction/indexing
   already produced (`build_collection_model`, `build_cross_drawing_graph`); it
   never extracts or indexes.
2. **Planning** — `specialist_plan_work` + immutable `build_evidence_snapshot`.
3. **Durable task identity** — `V2DurableRun.plan(...)` persists one durable
   requirement per planner `dedupe_key`, keyed `(run_id, requirement_id,
   plan_digest)`. Additive tables only; no migration.
4. **Execution** — `orchestrator.run_from_plan` runs the deterministic specialists
   in bounded dependency waves (the established worker pool).
5. **Durable mirror** — each per-requirement result is claimed and committed
   exactly once; a non-completed result is recorded `failed`/`blocked`/`deferred`
   (or re-queued for cancellation), never as `completed`.
6. **Perception** — necessary follow-up regions are rendered with the shipped
   `VisualController` renderer and dispatched through the existing Phase 6
   provider boundary with a deterministic instrumented mock.
7. **Reporting** — an honest `V2DevReport`.

`V2DevReport` deliberately keeps orthogonal signals distinct: `execution_status`
(execution-only), `engineering_complete` (coverage-derived), `partial_coverage`,
open questions, necessary/unnecessary follow-ups, provider telemetry, durable
counts, content fingerprint and stage timings. A region whose request is already
durably committed is **reused without re-rendering**; a stopped/cancelled pass
performs **no** perception work.

**Reused, not re-implemented:** project/document ingestion, task identity and
persistence, bounded worker concurrency, Pause/Stop/Resume (durable flags +
cooperative `cancel_event`), durable evidence/results, progress/status reporting,
and the provider abstraction.

---

## C. Provider boundary implementation and mock-execution results

**IMPLEMENTED / VERIFIED (mock only).** The DEV runtime reuses the Phase 6 path
(`v2_provider_boundary.plan_provider_dispatch` → `v2_provider_integration.dispatch_provider_requests`):
the boundary records one dispatch intent per necessary region; canonical evidence
is checked first; the versioned task (provider/model/prompt/schema/thinking/
reasoning/output-size/timeout) is persisted before use; the returned response is
validated (JSON recovery, truncation salvage, schema validation) before it enters
the evidence model.

`InstrumentedMockProvider` is a `ScriptedVisionProvider` subclass
(`is_live=False`, `requires_authorization=False`) that records every served call.
Tests (`tests/test_v2_phase7_dev_runtime.py`) show on real synthetic PDFs:

| Behaviour | Result |
|---|---|
| Necessary region rendered + dispatched | `rendered_regions=1`, `provider_requests=1`, outcome `dispatched` |
| Identical request on a fresh provider | `provider_requests=0`, outcome `reused_durable_result`, mock calls `0` |
| Duplicate/equivalent work across rounds | unique request fingerprints; no repetition |
| Declared live provider | refused by `_ensure_mock_provider` |
| Truncated/unusable response | recorded as a retryable failure, never a committed resolved result (Phase 6 path) |

**NOT VERIFIED (by design):** no live DeepSeek call; no content transmitted. The
gated flow through `bim_bridge.py` (`v2-dev-run`) and Tauri (`v2_dev_run`) is
**VERIFIED** via `tests/test_bridge_v2_dev.py` (real subprocess) with the mock.

---

## D. Genuine process-restart and lifecycle test results

**VERIFIED (real OS processes).** `tests/test_v2_phase7_lifecycle_restart.py`
runs `tools/v2_phase7_crash.py` as a **separate process** that hard-exits
(`os._exit(0)`) after committing one requirement and claiming a second. A new
connection then:

- recovers **exactly** the in-flight (`running`) row (`requeued == 1`), leaving the
  committed row byte-identical;
- completes the run without re-executing the committed requirement;
- re-produces a byte-identical `content_fingerprint` across passes;
- fails closed on a changed plan digest;
- refuses a cancelled run's resume in-process **and** refuses a commit from a
  separate process.

Durable semantics verified: `stop()` non-destructive (re-queues in-flight work);
`cancel()` terminal; `pause()`/`resume()` preserve committed work; `recover()`
never reverts `completed`/`cancelled`.

**Guarantee boundary (stated, not hidden).** Exactly-once **durable result
commitment** is guaranteed. A crash during an in-flight *external* request can
make provider-side exactly-once execution impossible without provider-supported
idempotency; the independent reviewer reproduced a duplicate provider call in that
window and a concurrent same-fingerprint double dispatch, while durable state
still produced a single committed row. **No zero-duplicate-billing promise is
made.**

---

## E. DEV-only user interface and status/coverage behaviour

**IMPLEMENTED / VERIFIED.**
- Bridge commands `v2-dev-run`, `v2-dev-status`, `v2-dev-recover`,
  `v2-dev-control` (all gate on `BIM_V2_DEV=1` before any DB access).
- Rust commands `v2_dev_available`, `v2_dev_run`, `v2_dev_status` (gated by the
  pure `v2_dev_flag`; credential-free `state.bridge()`; argv-only, no shell).
- A minimal DEV-only UI panel (`desktop/src/views/v2dev.ts`) mounted into
  navigation only when `v2_dev_available` is true. The panel shows
  `execution_status` and coverage-derived `engineering_complete` as **separate**
  signals with an explicit "Coverage PARTIAL — review not complete" badge, plus
  open questions, follow-ups and provider telemetry.

The distinction required by the mission is explicit in the model, the report and
the UI: *execution completed* ≠ *engineering review complete* ≠ *partial coverage*
≠ *unresolved questions* ≠ *failed/suspended* ≠ *further inspection required*. A
technically completed execution with mandatory open questions renders as partial.

**Correction from the independent review:** the panel was initially mounted
unconditionally (only the nav entry was conditional), so it could be visible
though inert in a production process. Fixed: it is mounted (and shown) only when
enabled. Typecheck and the layout contract remain green.

---

## F. Synthetic engineering ground-truth results

**VERIFIED.** `tests/test_v2_phase7_synthetic_engineering.py` runs the
**integrated DEV runtime** (not the isolated A/B harness) over the Phase 5/6
synthetic collections (real PyMuPDF through the production extract/index path)
and measures exact ground truth:

| Case | recall | false positives | coverage |
|---|---|---|---|
| clean_plans | 1.0 | 0 | complete |
| unreadable_page | 1.0 | 0 | partial (native gap) |
| multi_conflict (2 conflicts) | 1.0 | 0 | complete |
| mixed_units (equivalent) | n/a (none planted) | 0 | complete |
| quarantined (ambiguous) | n/a | 0 | partial |
| interdisciplinary (AR↔ST) | 1.0 | 0 | complete |
| incomplete_and_dense | 1.0 | 0 | partial |
| unresolved_relationship | 0.0 (deliberate) | 0 | partial |
| visual_only_conflict (scanned) | 0.0 (perception gap) | 0 | partial |

The DEV path reproduces the same findings as the shipped deterministic path (it
reuses the same rules and the same normalisation). Determinism across passes is
asserted. This restores meaningful end-to-end engineering coverage with **entirely
synthetic** fixtures; no client drawing is used.

---

## G. SLN21-style amplification regression results

**VERIFIED.** `tests/test_v2_phase7_amplification.py` reproduces the failure
mechanism synthetically:

- **200 model-flagged (low-trust) observations → 0 authorized provider reads**, 0
  provider calls, coverage partial, `low_trust_observation` kept open. (The
  DEMO21-shaped mass-follow-up population does not amplify.)
- **6 genuinely unreadable sheets → 6 necessary reads preserved** (no per-page
  ceiling), each dispatched exactly once, 6 distinct fingerprints, loop bounded to
  ≤2 rounds.
- **A second full pass reuses every durable result** (`reused_durable_result=6`,
  0 calls), proving already-investigated regions are never re-authorized.

No artificial low task ceiling is used to make these pass.

---

## H. Evidence reuse and performance measurements

**VERIFIED.** `tools/benchmark_v2_phase7.py` → `snapshots/phase7/v2-performance.json`
(synthetic `multi_conflict`, real PyMuPDF; deterministic across repeats; no
network). One DEV pass, 5 repeats, wall-clock per stage (ms):

| stage | sequential (workers=1) | bounded (workers=4) |
|---|---|---|
| plan derivation | ~4.4 | ~3.9 |
| durable plan | ~0.8 | ~0.9 |
| orchestrate | ~2.2 | ~3.5 |
| durable mirror | ~0.4 | ~0.6 |

Content fingerprint is byte-identical across repeats at both worker counts. The
deterministic stages are sub-millisecond to low-single-digit ms, so the 1-vs-4
difference is within noise; **no speedup is claimed** and the default remains
`max_workers=1`. Provider latency/cost is excluded (mock; the region count for
this fixture is zero).

**Evidence reuse (measured):** a second pass over 6 already-read regions performs
**0** provider calls, **0** re-renders, and reports `reused_durable_result` for
each; the region-level reuse is exact. Unfavourable findings are reported as
clearly as favourable ones: the deterministic orchestrator recomputes every
requirement per pass (durable reuse is at the *provider result* and *commitment*
level, not a deriver-level memo), and a crash in the in-flight-provider window can
duplicate a provider call (documented §D).

---

## I. Independent adversarial review and corrections

**VERIFIED.** Three independent read-only reviewers (fresh context) were run: (A)
engine/provider correctness and amplification; (B) lifecycle recovery and
concurrency; (C) integration gating, confidentiality and user-visible
completeness. Each was asked to falsify specific claims with executable
counterexamples.

### Confirmed defects and corrections

| # | Reviewer | Sev | Finding | Disposition |
|---|---|---|---|---|
| 1 | C | medium | The DEV panel was mounted unconditionally; only its nav entry was conditional, so it could render visibly (though inert) in a normal/production process | **Fixed** — mounted/shown only when `v2_dev_available`; typecheck + layout green |
| 2 | A | medium | Cooperative cancellation was not honoured during rendering/provider dispatch (a pre-set `cancel_event` still rendered and dispatched) | **Fixed** — the perception block is skipped when the cancel event is set; regression added |
| 3 | A | low | A fully-cached second pass still re-rendered the source regions before the durable reuse check | **Fixed** — committed regions are detected from the recorded dispatch intents and reused without re-rendering; regression added |
| 4 | A | low | `unrenderable_regions` was effectively dead (a render failure aborted the pass) | **Fixed** — an unrenderable page now leaves the region a visible unresolved inspection (coverage stays partial) instead of aborting; a missing source binding is still a hard error |

### Checked with no defect found (executed)

- Fail-closed gating on every public entry point and on the bridge/Rust commands.
- `_mirror_results` alignment (real-path `skill_id` match), duplicate-key and
  count-mismatch fail-closed, non-completed handling.
- Exactly-once durable commitment; no overwrite; truncated/unusable responses
  never resolved.
- No cross-`run_id` leakage; parameterised SQL only; bounded loops.
- Lifecycle-version/plan-digest/snapshot guards; a 480-trial concurrent
  commit/resume/plan-vs-cancel stress test found no bypass (structural: every
  mutation re-reads the guard inside `BEGIN IMMEDIATE`).
- No content transmission / no credential / no network for V2; no command
  injection (argv-only); V1 nav/routing preserved.

### Documented residuals (not defects against the stated claims)

- The bridge gate uses `.strip() == "1"` while Rust requires the exact string
  `"1"`; the Rust layer blocks the Tauri entry point, so this is
  permissive-in-bridge only.
- `v2_dev_run` forwards a caller-supplied `responses` **path** (dev-only,
  argv-single-element, never supplied by the UI) — a claim-precision caveat, not
  an injection.
- `v2_provider_integration.py`'s module summary says "never billed twice" without
  the crash/concurrency caveat; the function-level docs and this phase are
  correctly qualified.
- A `deferred`/`blocked` durable row has no transition back to `pending`
  (needs-more-evidence ⇒ new `run_id`); `paused`/`stopped` runs are resumable by
  running the pass again (equivalent to resume).

---

## J. Full Python, Rust and TypeScript regression results

**VERIFIED.**
- Engine suite: **1192 passed / 6 skipped** (measured baseline 1156 at the start of this phase + 36 new Phase 7
  tests, minus the two isolation-guard failures corrected in place). The 6 skips
  are the pre-existing environment-gated skips.
- Rust: `cargo test` (Windows GNU) **104 passed** (103 baseline + 1 new
  `v2_dev_flag` unit test); `cargo test` also builds the new commands.
- Desktop: `npm run typecheck` clean; `npm run test:layout` **27/27**.
- New Phase 7 tests: `test_v2_phase7_dev_runtime.py` (9),
  `test_v2_phase7_lifecycle_restart.py` (3), `test_v2_phase7_amplification.py` (3),
  `test_v2_phase7_synthetic_engineering.py` (17), `test_bridge_v2_dev.py` (4).

Two pre-existing V2 isolation allowlists were extended to permit the new
off-by-default module (`v2_dev_runtime.py`); the guards' intent is unchanged.

---

## K. Git commits pushed and exact source revision

**IMPLEMENTED.** Commit convention from `GIT_WORKFLOW.md`. The Phase 7 change is a
single qualified commit on `master` containing only sanitized source, tests, the
synthetic benchmark snapshot and documentation. No installers, databases, client
content or credentials were committed. The exact source revision is recorded here
and in `CHANGELOG.md` after the commit:

- **Source revision:** `98052bf5df002b887a3d9448ce4daf4f86790114` (2026-10-14 14:56 UTC), pushed to `origin/master`.
  (`git log -1 --format="%H %ci %s"`)

---

## L. Remaining limitations and operational risks

- **Dev-only and mocked.** No live DeepSeek call was made; the provider path is
  exercised only with the deterministic mock. Model-observation re-synthesis
  (routing model evidence back into deterministic synthesis as first-class
  evidence) is still deferred (Phase 6 boundary).
- **Duplication window.** A crash or a concurrent same-fingerprint dispatch in the
  in-flight provider window can duplicate a provider call; durable commitment
  stays exactly-once. No provider-side idempotency is assumed.
- **Power-loss durability** is not claimed (`synchronous = NORMAL`).
- **Render failure** now yields a visible unrenderable region, but the DEV runtime
  only renders whole pages (not anchored crops); region-precise rendering reuses
  the production planner only in the V1 visual step.
- **Recomputation per pass.** The orchestrator re-derives the plan/execution each
  pass; reuse is at the durable provider-result and commitment level.
- **Env-gate scope.** The gate is environment-only; an operator who sets
  `BIM_V2_DEV=1` and points the DEV command at an installed database would create
  `v2_*` rows there. No code path does this on its own, and the installed app was
  not touched. A future phase must add a data-dir allowlist before any operator
  use against real data.
  **[Superseded — see §P: the synthetic data-directory allowlist was added in the
  Phase 7 final branch review; operator use against non-synthetic data now fails
  closed.]**
- **UI** is a minimal DEV-only panel (not a full V2 workspace); the remainder of
  the GUI wiring (coverage ledger persistence, per-page coverage view) is
  documented as deferred.

---

## M. Proposed small, separately authorized live DeepSeek synthetic pilot

**NOT VERIFIED (specified, not executed).** No live call is authorized or made
here. A future pilot must:

1. use a **disposable synthetic** collection only (never client drawings, never
   DEMO21) inside an isolated root;
2. require explicit, **content-bound** operator authorization plus verification of
   the exact current content fingerprint (historical authorization is not consent
   for changed files);
3. replace the mock in the DEV runtime with the existing authorized
   `bim_engine.vision.build_provider` DeepSeek V4.1 Flash provider, dispatching at
   most one call per necessary region through `plan_provider_dispatch`;
4. **precise scope:** one small synthetic collection (≈2–4 sheets, ≈1–3 necessary
   regions), one pass, no follow-up rounds;
5. **expected workload:** ≈1–3 provider calls, bounded output tokens per call,
   observable via `provider_telemetry` and durable counts;
6. **observable telemetry:** requests, tokens/usage, `finish_reason`, outcomes
   (`dispatched`/`truncated_salvaged`/`unusable`), reused-durable counts, and the
   `content_fingerprint`;
7. **abort conditions:** any transport error/refusal, any content-fingerprint
   mismatch, any unexpected request count, any attempt to dispatch a region
   without a verified render, or any credential/scope error — abort and record;
8. measure ground-truth recall/false-positives, evidence validity, repeated work
   and duplicate billing against the planted labels.

---

## N. Requirements for a separately authorized DEV installer

**NOT VERIFIED (specified, not executed).**
- **Source commit:** build only from the clean, committed, pushed Phase 7
  revision (`git rev-parse HEAD`); record source SHA → annotated tag → installer
  SHA-256 (`GIT_WORKFLOW.md` §9).
- **Version:** a **new** version (never reuse an immutable version/tag).
- **Safety checks:** `git status --porcelain` empty; V2 still off by default
  (`V2_DEV_RUNTIME_ENABLED=False`, no `BIM_V2_DEV`); no `v2_*` DDL in
  `storage.py`; `SCHEMA_VERSION` unchanged; no production import of any V2 module;
  full suites green; the GUI shows no DEV panel unless `BIM_V2_DEV=1`.
- **Rollback:** retain the previous installer; the change is additive (off by
  default) and requires no data migration, so rollback is re-install of the prior
  version; validate on disposable synthetic data first.
- **Toolchain unchanged:** Tauri 2 / Rust Windows-GNU, frozen `bim_bridge.exe`,
  existing NSIS packaging, non-admin Installed DEV.

---

## O. Final verdict

A complete V2 analysis now runs end-to-end through the real development
application infrastructure — synthetic PDFs through the production
extract/index pipeline, the integrated DEV runtime, a controlled mock provider,
persistent durable evidence, reliable lifecycle behavior and honest engineering
coverage — with V2 explicitly opt-in, off by default, inert in production, and no
client data, live provider call or installed application touched. V1 behaviour is
preserved. Three independent adversarial reviewers' confirmed defects (production-
visible DEV panel; cancellation during perception; cached-region re-render;
unrenderable-region visibility) are corrected with regressions and re-verified.

**PHASE 7 ACCEPTED.**

Stop and await authorization for the small live DeepSeek synthetic pilot (§M) and
a later separately verified Installed DEV build (§N).

---

## P. Phase 7 final branch review (2026-10-14) — corrections

An independent final branch review of the integrated Phase 7 runtime
(`98052bf`/`9564f3b`) was performed before authorizing the live synthetic pilot.
Findings and disposition:

| # | Sev | Finding | Disposition |
|---|---|---|---|
| R1 | high | The DEV gate was environment-only: with `BIM_V2_DEV=1`, the DEV runtime and `v2-dev-*` commands would operate on *any* data directory, including an installed production database, creating `v2_*` rows there (§L "Env-gate scope", §I residual) | **Fixed** — fail-closed synthetic data-directory allowlist (§L bullet now superseded) |
| R2 | medium | The unrenderable-region fix (defect #4, §I) had **no** regression test | **Fixed** — `test_unrenderable_necessary_region_stays_visible_and_partial` added |
| R3 | low | §J reported the Rust unit-test count (104) without the 3 integration tests; §J's total is 107 passed / 1 ignored | **Corrected** — see §P.2 |
| R4 | medium | The R1 allowlist authorized `config.data_dir` while the run wrote to a separately-passed `db`; a mismatched pair bypassed the control (independent re-review) | **Fixed** — `_authorize_run_targets` authorizes the database actually written to *and* the configured data dir |
| R5 | medium | Cancellation was a single pre-check: a cancel set *during* rendering or provider dispatch still rendered/dispatched (independent re-review) | **Fixed** — cancel honoured per page and per region; `run_v2_dev_rounds` accepts `cancel_event`; regression tests added |

### P.1 Synthetic data-directory allowlist (R1)

The minimum safe control added (R1, now superseding §L's env-gate-scope
limitation):

- `BIM_V2_SYNTHETIC_ROOTS` (a `os.pathsep`-separated list) authorizes the only
  directories V2 may operate on. Unset, empty or unmatched **fails closed**.
- The known installed/portable production roots (`%LOCALAPPDATA%\Teikningayfirferd`,
  `%USERPROFILE%\.teikningayfirferd`) are refused even if an operator lists them.
  An unknown production root (e.g. an SLN21 working copy) is excluded because the
  allowlist is default-deny.
- Enforced by `authorize_synthetic_data_dir()` at every engine entry point
  (`run_v2_dev_analysis`, `run_v2_dev_rounds`, all `v2_dev_*` lifecycle helpers),
  at the bridge `v2-dev-*` commands **before any database access**
  (`v2_dev_unauthorized_data_dir`), and in `tools/v2_phase7_crash.py`.

Regression proof: `tests/test_v2_phase7_synthetic_allowlist.py` (authorized root
accepted; no roots / outside-root / production-root rejected;
`run_v2_dev_analysis`/lifecycle helpers refuse an unauthorized directory) and a
bridge test asserting the `v2_dev_unauthorized_data_dir` refusal. These fail
against the pre-correction code (the control did not exist).

### P.2 Test counts and scope (R3)

`cargo test` (Windows GNU) runs 105 lib unit tests (**104 passed, 1 ignored** —
the pre-existing `#[ignore]` forced-termination helper) **plus** 3 integration
tests in `tests/ai_credentials.rs` = **107 passed**. The reduced "104" in §J is
the *unit-test* count only; it is a test-scope reporting difference, not lost
coverage (103 baseline + 1 new `v2_dev_flag` unit test). The ignored helper is
not new.

### P.3 Post-correction verification

- Engine: **1205 passed / 6 skipped** (1192 baseline + 13 new regression tests).
- Rust: 104 unit passed (1 ignored) + 3 integration = 107 passed.
- Desktop: `npm run typecheck` clean; `npm run test:layout` 27/27.
- V2 remains off by default; no live provider call; no installed data touched.

### P.4 Second review round (allowlist bypass and cancellation)

An independent adversarial re-review of §P.1/P.2 confirmed two further defects,
both corrected with regressions (R4, R5):

- **R4 — allowlist checked the wrong path.** `_run_pass` authorized
  `config.data_dir` but wrote to the passed `db`. A caller passing an authorized
  `config` with a database elsewhere wrote `v2_*` rows outside the authorized
  root (reproduced on disposable temp directories). Not reachable from the
  bridge/Rust (which derive `Config` and `Database` from one directory), but a
  real engine-API hole. Fixed: the database actually written to is now authorized
  independently of `config.data_dir`; regression
  `test_dev_runtime_refuses_a_db_outside_the_authorized_root`.
- **R5 — cancellation only pre-checked.** The earlier fix skipped perception only
  if `cancel_event` was already set on entry; a cancel arriving *during* rendering
  or dispatch still rendered/dispatched every region (reproduced). Fixed:
  `_render_regions` and `dispatch_provider_requests` check the cancel per page and
  per region, a cancel mid-render skips the paid dispatch, and
  `run_v2_dev_rounds` checks between rounds; regressions
  `test_cancel_set_during_provider_dispatch_stops_further_regions`,
  `test_cancel_set_during_rendering_stops_further_pages_and_dispatch`,
  `test_rounds_can_be_cancelled_between_rounds`.

A third adversarial verification round confirmed R4/R5 and found two low issues,
both fixed: (i) the installed-root deny preferred the caller's `env` over
`os.environ`, so a supplied falsified `LOCALAPPDATA` could hide the real root — the
deny now unions `env`, `os.environ` and the current home
(`test_deny_cannot_be_hidden_by_a_supplied_env`); (ii) regions not attempted
because of a mid-render cancel were labelled `unrenderable_regions` — they are now
correctly left as necessary/unresolved without being called render *failures*
(`test_cancel_set_during_rendering_stops_further_pages_and_dispatch`).

Documented (not defects against the stated claims): the durable `stop()`/`pause()`
flags are cleared by `resume()` and a fresh pass after `stop` is the documented
"resume by running again"; Pause/Stop/Resume are driven through the bridge
(`v2-dev-control`), not the minimal DEV panel (which exposes run + status only);
two Phase-6 benchmark/AB tools under `tools/` write `v2_*` rows on synthetic temp
fixtures without the DEV gate (test-only, not a product path).

