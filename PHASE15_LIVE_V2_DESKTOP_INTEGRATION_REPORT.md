# PHASE 15 — Live V2 DeepSeek integration in the normal desktop workflow (offline implementation)

Status: **implemented and tested offline; no live provider call made, no installer
built or launched, no real client data accessed.**

Accepted source commit at start: `bcb35a2fc7e272a1e53e096fa05fa6b7b6b650f6`.
Provider: `DeepSeek-V4.1-Flash` / `deepseek-flash` (unchanged).

---

## A. Exact gap between the live Gate B pilot and normal GUI V2 execution

The two proven paths were:

1. **Gate B live pilot** (`bim_engine/v2_live_pilot.py`, `tools/v2_live_pilot_run.py`):
   `run_live_pilot` → `authorize_live_pilot` → `build_deepseek_provider` →
   `run_v2_dev_analysis(live_authorization=…, dispatch_vision_config=…)`. Fully live,
   but a **standalone tool** with an experiment-wide six-request ceiling and a
   hard-coded pilot authorization; not reachable from the desktop.

2. **GUI V2** (`start_analysis` → `jobs.rs` → `bim_bridge.py pipeline --step visual
   --analysis-mode v2_engineering` → `v2_dev_runtime.run_v2_dev_analysis`): identical
   evidence/comparison/materialization pipeline, but `_run_v2_analysis` only ever
   built `provider = None` (dispatch nothing) or an `InstrumentedMockProvider`
   (offline fixture). It never constructed a live provider.

The gap was therefore a single, narrow one: **`_run_v2_analysis` had no way to build
the shipped DeepSeek provider and no accepted, content-bound authorization to admit
it through the already-present provider boundary.** Everything else — the provider
adapter, prompts, schemas, durable ledger, content-level reuse, source-grounded
verification, evidence authority and partial-coverage reporting — already existed
and is reused unchanged.

## B. Implemented live provider integration

- `bim_engine/v2_live_consent.py` (new): `load_live_consent` /
  `V2LiveConsent` / `V2LiveScope` / `build_live_provider`. The consent is a duck-typed
  authorization the **existing** boundary already understands
  (`permits_provider`/`permits_content`/`localized_escalation`/`max_requests`) plus a
  `permits_sources` source-set binding. No second provider engine, scheduler,
  comparison system or result database was added.
- `desktop/bridge/bim_bridge.py::_run_v2_analysis`: when a valid consent is present,
  it builds the shipped provider (`vision.build_provider` + `deepseek`) — or, for the
  engine's own tests only, a DEV `--live-provider module:attr` seam — and passes
  `live_authorization`/`dispatch_vision_config` into the unchanged V2 runtime.
- `desktop/src-tauri`: new `v2_consent.rs` store, two DEV-only commands, and
  `start_analysis` wiring (`Bridge::with_v2_live_consent`, environment only).
- `review_contract`/`v2_analysis_mode`: the run's live authorization provenance and
  measured usage are surfaced durably on the append-only analysis-mode record.

## C. Source-bound user authorization mechanism

The consent document declares, and the backend enforces:

- the **provider/model** (`deepseek` / `deepseek-flash`; the only accepted value);
- the exact **source-file SHA-256 set** the operator approved;
- the **scope** (whole-page overview, bounded localized crops, bounded crop
  expansion within the approved pages);
- an optional positive **request ceiling**, or `null` (the default) = no cap;
- an **authorization id** and timestamp.

The engine re-verifies the binding at the backend provider boundary
(`v2_dev_runtime._authorization_binds_to_snapshot`) against the run's exact source
identities before anything is rendered or transmitted. The shell additionally
requires the recorded consent to match the project's current **content identity**
(`cloud_content_fingerprint`); a changed collection becomes `stale` and is refused.
An available API key is **never** implied authorization. The consent carries no
secret and no drawing payload, travels in the child **environment** (never argv), and
is recorded durably (identities/scope only) for audit.

## D. Which data types and images can be transmitted

When — and only when — a live consent is granted: a rendered **whole-page overview**
image and/or a **bounded localized crop** of a page within the approved source set,
together with the region prompt, the requested output schema and the page's
associated text context the task requires. This matches the accepted Gate B pilot.
It is **not** a text-only product and it is **not** claimed that no drawing images
leave the workstation. The original PDFs and the project database remain local.

## E. Why no unapproved content can be transmitted

- The provider boundary admits a live provider **only** through a valid authorization
  (`_ensure_mock_provider`); no other V2 dispatch path exists.
- Source identity is checked **before** any render or dispatch; a wrong/absent/stale
  source set fails closed and the provider is never called (proved: `analyze_calls == 0`).
- The declared regime is an invariant: a crops-only consent never runs the
  whole-page overview pass, and a necessary region without a localized crop is
  **refused** rather than widened to a whole-page render (regression test
  `test_crops_only_consent_never_transmits_a_whole_page`).
- A live consent and an offline fixture are mutually exclusive; a declared-but-invalid
  consent never falls back to the fixture or to a live-without-consent read.
- The DEV gate (`BIM_V2_DEV=1`) and the authorized-synthetic-root guard are enforced
  in the shell **and** independently in the bridge/engine.
- The bridge now explicitly removes an ambient `BIM_V2_LIVE_CONSENT` (and key) from a
  non-live child, so a dev-configured process environment cannot leak a consent into
  an offline run.

## F. Progress, usage, time and cost — without arbitrary spending caps

- `MAX_CONTENT_ATTEMPTS` (finite per-content attempts), request/content
  deduplication, canonical/durable reuse, controlled concurrency, cooperative
  cancellation and the durable exactly-once commitment are **retained**.
- The project-wide money/request cap is **removed by default** (`max_requests = null`
  = run to the natural end of the finite work queue). A positive ceiling remains
  available for a bounded experiment and is enforced **cumulatively over the whole
  run** (both passes), never silently truncating: an over-budget region stays an
  explicit unresolved question and the run is honestly partial.
- Measured `provider_usage` (tokens/images, external requests, content reuse) and a
  conservative peak cache-miss `estimated_cost_usd` are recorded and shown; they are
  *reported*, never enforced as a project cap.

## G. Finite retry / escalation / replay safeguards

Per-content attempt budget; one bounded overview + one evidence-driven localized
escalation (never an infinite loop); deduplication; durable reuse that precedes any
external request (a replay dispatches nothing and re-inserts nothing); cooperative
pause/stop; meaningful provider-unavailable errors; unreadable evidence stays an
explicit unresolved question and can never yield a false "verified/complete" claim.

## H. Actual offline desktop-to-provider integration evidence

`tests/test_v2_live_desktop.py` (28) drives the **real bridge child process**
(`pipeline --step visual --analysis-mode v2_engineering`) with a content-bound
consent and a DEV-only, network-free, **declared-live** provider factory. It exercises
the real consent verification → provider boundary → evidence/materialization path.
The shipped DeepSeek provider build is exercised only for credential fail-closed
behaviour. **A mocked live dispatch is not a live-provider verification.**

## I. GRID A-B and GRID B-C verification

Through the normal route, the live-shaped reading yields exactly one `interpreted`
GRID A-B `9400/9700` finding (persisted once, `binding_reconstructed == 1`,
`provider_live is True`, `live_requests >= 1`), and GRID B-C `5000/5000` yields **no**
finding. Evidence authority is unchanged (`interpreted`; never `verified`).

## J. Honest incomplete-review behaviour

The bridge records `engineering_complete`/`partial_coverage`; the job surfaces
"Lokið að hluta"; the review contract and PDF report carry an explicit
incomplete-review note. A positive ceiling leaves the over-budget question open and
reports the run partial (`engineering_complete == false`), never complete.

## K. Independent review and regression results

Two independent, read-only adversarial reviews were obtained (backend provider
authorization; shell consent + evidence authority/partial/V1 isolation).

- **Reviewed defect 1 (High) — fixed:** a crops-only (`overview=false`) consent did
  not stop the localized regime's whole-page fallback from transmitting a
  `page_overview`. Fixed by refusing non-descriptor regions under an overview
  prohibition and skipping the overview pass entirely for a crops-only consent;
  regression test added.
- **Reviewed defect 2 (Low) — fixed:** an inherited `BIM_V2_LIVE_CONSENT` in the
  desktop process environment was not scrubbed for non-live runs. Fixed with an
  explicit `env_remove` in `Bridge::base_command`; a regression test asserts the
  consent is present in env and absent from argv.
- **Reviewed defect 3 (Low) — fixed:** a missing phase report broke an internal
  markdown-link test; this report resolves it.
- All other reviewed properties were reported **PASS** (live admission, source
  binding, no silent fallback, cumulative ceiling, credential safety, evidence
  authority, partial-completion semantics, V1 compatibility, data isolation).

Regressions: Python `1601 passed, 6 skipped`; Rust `138 + 3 passed`; `npm run
typecheck` clean; `npm run test:layout` 43/43; the four packaging PowerShell suites
passed.

## L. Git commit and clean-tree verification

Committed as `36e20d5ff2398daca3d321e18f1a9700b21803e2` on `master` (parent
`bcb35a2`), pushed to `origin/master`; only the intended files were staged (no
secrets, no client material) and the working tree is clean
(`## master...origin/master`, nothing ahead/behind). No installer was built or
published.

## M. Exact smallest next test requiring operator approval

**A single small, live synthetic run through the normal DEV desktop path**: with
`BIM_V2_DEV=1`, a disposable synthetic project (not SLN21/DEMO21/the 116 PDFs) under
an authorized synthetic root, and a freshly granted live consent
(overview + localized crops + bounded expansion, `max_requests = null`), press
"Keyra lifandi" and confirm exactly one `interpreted` GRID A-B finding, no GRID B-C
finding, an honest completion flag, and that the recorded usage matches the provider
console. This is the first authorized network dispatch and requires explicit operator
approval. It must not be chained automatically into the real-document sample or the
116-PDF review.

## LIMITATIONS (stated, not hidden)

- The live V2 path remains DEV-gated and **synthetic-root constrained**, so the first
  authorized live test is synthetic. Lifting the synthetic-root constraint for real
  documents is a separate, explicitly authorized change.
- The provider boundary is a *declared-live* admission guard, not a sandbox: arbitrary
  caller-supplied provider code could perform its own I/O. The shipped DeepSeek
  provider is the only provider the shell can build.
- No live network dispatch and no installed GUI run were performed in this phase; a
  mocked live dispatch is NOT claimed as live-provider verification.
- Pre-existing unrelated lint findings in the bridge tool were left untouched (out of
  scope).

## FINAL VERDICT

**LIVE V2 DESKTOP INTEGRATION READY FOR CONTROLLED SYNTHETIC PROVIDER TEST**
