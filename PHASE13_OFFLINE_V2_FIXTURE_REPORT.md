# PHASE 13 — DEV-ONLY STRUCTURED OFFLINE RESPONSE FIXTURE FOR THE NORMAL V2 DESKTOP ROUTE

Status: **offline integration complete; the installer build, installation and GUI
launch gates remain explicitly unexecuted and require operator authorization.**

> **Superseded in part (2026-10-16).** The first installed DEV GUI acceptance
> exposed two blockers in the *synthetic acceptance material and completion rule*,
> not in the fixture mechanism itself: this fixture's native/raster relationship
> was **injected** by a helper after indexing, so the normal `index` step removed
> it, and an empty-candidate-pair run still reported `engineering_complete=true`.
> The fixture machinery here (structured offline responses, bridge seam, honest
> provenance) is unchanged and still authoritative. For the GUI acceptance
> material and the completion rule, see the authoritative replacement:
> [`PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`](PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md).

Honesty legend: **PROVEN** = observed directly from code/runtime/tests here;
**IMPLEMENTED** = a production change was made; **VERIFIED** = a specific runtime
path was exercised here; **NOT VERIFIED** = needs another environment/provider/
reviewer; **LIMITATION** = a boundary intentionally left in place.

- **Authoritative root** (`git rev-parse --show-toplevel`):
  `…/Yfirferð teikninga númera sniða` (the accented-`sníða` sibling was not used).
- **No installer was built, installed or launched; no GUI was opened. No live
  provider call was made. V2 remains off by default and is not enabled in the
  installed 0.6.12 application. No installed database, SLN21/DEMO21 project or real
  client drawing was accessed, opened, resumed, migrated or copied.**

---

## 1. A. Confirmed cause of the missing offline GUI V2 response path

**PROVEN** (traced in code and reproduced). A registered project is analysed
through exactly one Rust command and one bridge pipeline:

```
verkefni.ts  startAnalysis(grunn|heild)
  → commands.rs:start_analysis
  → jobs.rs:JobManager::start (steps: extract,index,detect[,visual])
  → bridge bim_bridge.py cmd_pipeline --step <s>
  → V1 processing controllers, or (visual + v2_engineering) _run_v2_analysis
```

Phase 12 connected the V2 layer to that route and selected the mode, but
`jobs.rs::pipeline_args` forwarded only `--analysis-mode v2_engineering` and
`--v2-localized-escalation`. The bridge's `_run_v2_analysis` constructed a provider
only from the Python-only `--offline-responder module:attr` seam, which the shell
**never** forwards. A GUI-launched V2 run therefore reached the engine with
`provider = None`: `provider_requests == 0`, deterministic synthesis only, and — as
the model-localized raster reading is what drives the corrected `GRID A-B`
reconstruction — **no interpreted discrepancy could be produced**. That was the
last blocker before a synthetic GUI V2 run could exercise the complete path.

## 2. B. Minimal implementation

**IMPLEMENTED.** The smallest coherent connection is a **structured response file**
(the existing scripted-provider interface, reused) rather than exposing arbitrary
Python imports to the application:

| Layer | Change |
|---|---|
| `bim_engine/v2_offline_fixture.py` (new) | Versioned JSON fixture; `load_offline_fixture` (DEV gate + `authorize_synthetic_path` real-path confinement + provider-response schema check), `verify_offline_fixture` (exact `page_uids` + source SHA-256 binding), `page_source_identities` (read-only). |
| `bim_engine/v2_dev_runtime.py` | New public `authorize_synthetic_path` (shared containment); `authorize_synthetic_data_dir` now delegates to the shared `_authorize_synthetic` (behaviour-preserving). |
| `desktop/bridge/bim_bridge.py` | New `pipeline --step visual --offline-responses <file>`; consumed only by `_run_v2_analysis`; mutually exclusive with `--offline-responder`; absent = dispatch nothing. |
| `desktop/src-tauri/src/jobs.rs` | `JobOptions.offline_responses`; forwarded for the `visual` step under `v2_engineering` only. |
| `desktop/src-tauri/src/commands.rs` | `offline_responses_for_mode` + `v2_offline_fixture_env`; `start_analysis` derives the path from the process-scoped `BIM_V2_OFFLINE_RESPONSES` only (never from `StartAnalysisReq`). |
| `bim_engine/review_contract.py` + `v2_analysis_mode.py` | `analysis_mode.v2.provider_fixture`, read durably (a later fixture-less replay cannot erase it), plus a synthetic-provenance contract note. |
| `desktop/src` | `AnalysisModeProjection.provider_fixture`; results-view DEV/gervigögn callout; i18n string. |
| `bim_review_engine/tools/v2_offline_fixture.py` (new) | Offline generator for the synthetic project (A-B discrepancy or B-C control). |

No second scheduler, results store, evidence model or analysis pipeline was added.
The fixture enters through the **existing** provider-shaped observation boundary
(`ScriptedVisionProvider.responses` → `visual_schema` validation → canonical
materialization → finding materialization) and the **existing** review/report
contract.

## 3. C. Exact end-to-end synthetic path exercised

**VERIFIED.** `bim_review_engine/tests/test_v2_offline_fixture.py` (16) drives the
**exact bridge contract the Rust shell issues** as a real child process:

```
python bim_bridge.py pipeline --data-dir <synthetic> --run-id <run> --step visual
    --phase full --analysis-mode v2_engineering --v2-localized-escalation
    --offline-responses <authorized-synthetic-root>/responses.json
```

against the accepted synthetic GRID project (built through the production
`run_pdf_run` ingest/index path), with `BIM_V2_DEV=1` and
`BIM_V2_SYNTHETIC_ROOTS=<root>`, and **no network access**. The fixture supplies the
two passes' readings (overview `native_evidence_incomplete`, localized
`low_trust_observation`), each of which is validated by the real schema validator
and materialized by the real pipeline.

## 4. D. Persisted GRID A-B interpreted finding and B-C equal control

**VERIFIED.**

- `test_offline_fixture_drives_the_ab_finding_through_the_normal_route`: exactly one
  `interpreted` finding for `GRID A-B` with values `["9400","9700"]`, persisted
  (`persisted_findings.inserted == 1`), with
  `pipeline_diagnostics.counts.binding_reconstructed == 1`; the review contract
  carries it as a `visual_finding` of category `conflicting_dimension` with source
  locations.
- `test_structured_fixture_control_band_produces_no_finding`: the `GRID B-C` control
  is genuinely admitted/compared (`comparison_ready_admitted >= 1`) and produces no
  finding and no row.
- Unrelated `2600`/detail values remain unbound; the `GRID A-B` question stays open
  (`unresolved_mandatory == 1`; `engineering_complete == false`).

## 5. E. Frontend / report contract evidence

**VERIFIED (contract) / NOT VERIFIED (live GUI).** `build_review_contract` returns
`analysis_mode.mode == "v2_engineering"`, `analysis_mode.v2.provider_fixture.kind ==
"offline_responses"`, `partial_coverage == true`, and the bounded open-question list.
The results view (`nidurstodur.ts`) renders the partial-coverage note and a
DEV/gervigögn fixture callout (typed in `types.ts`; `npm run typecheck` clean;
`npm run test:layout` 39/39). **Live GUI rendering is not claimed: only contract and
frontend/layout tests were run.**

## 6. F. Source/evidence and synthetic provenance behaviour

**VERIFIED.** Evidence source, page, coordinates and acquisition identity survive
persistence (the finding's `evidence.source_locations` is non-empty; the
comparison payload keeps `evidence_authority = ai_supported_candidate`). Provenance
is honest and durable: the run records `provider_fixture`, exposed in the contract
and labelled in the UI; `test_fixture_provenance_survives_a_later_fixtureless_replay`
proves a later fixture-less replay cannot wash it away. A normal user project cannot
contain such a finding: the fixture (and the whole V2 mode) requires the DEV gate and
an authorized synthetic root. No injected finding or raw SQLite write was used.

## 7. G. DEV-only isolation and zero-provider verification

**VERIFIED.** The path requires, in order: the explicit `v2_engineering` selection;
`BIM_V2_DEV=1` (checked in the shell *and* independently in the bridge/engine); an
authorized synthetic data root; and the fixture resolved inside that root (real
path, so a junction/symlink escape is refused). The bridge builds only
`InstrumentedMockProvider` (`is_live = False`); the shell uses the non-AI bridge and
injects no credential; `provider_live == false`, `live_requests == 0`, and no
network call is made. `test_fixture_is_inert_without_the_dev_gate` and
`test_v1_route_gains_no_fixture_behaviour` pin the outer gates.

## 8. H. Negative controls, cancellation and replay

**VERIFIED (offline).**

- Missing, malformed, wrong-`kind`/version, out-of-root, extra-page-bound,
  stale-source-fingerprint and double-fixture inputs all fail closed
  (`error_kind = v2_dev_refused`) and dispatch nothing.
- `test_structured_fixture_replay_does_not_duplicate`: a replay inserts 0 new
  findings and performs 0 live requests (durable reuse), and provenance survives.
- **NOT VERIFIED:** shell-level Stop (process kill) of a *V2* job under the real GUI
  remains unexercised (unchanged from Phase 12; the DEV runtime's cooperative
  cancellation and crash recovery are covered by the existing `v2_dev_*` lifecycle
  suites).

## 9. I. Regression and independent review results

**Regression** (this repository state):

| Suite | Result |
|---|---|
| Python engine `python -m pytest tests -q` | **1565 passed, 6 skipped** (+16 new) |
| Rust shell `cargo test` (GNU, ASCII `CARGO_TARGET_DIR`) | **131 passed, 0 failed, 1 ignored** (+3 new) |
| TypeScript `npm run typecheck` | clean |
| Layout `npm run test:layout` | **39/39 passed** |
| Packaging `workspace_paths / release_publish / qualification / toolchain .tests.ps1` | all passed |

**Independent adversarial review.** Two focused passes (correctness/backward-compat;
safety/authority) were run with fresh context. Genuine findings and dispositions:

| id | finding | disposition |
|---|---|---|
| R1 | Synthetic-fixture provenance could be washed by a later fixture-less V2 replay (durable reuse) while the fixture-derived finding remained | **Fixed:** `v2_analysis_mode.recorded_provider_fixture` reads the provenance durably (newest non-empty across the append-only events); the contract uses it; regression `test_fixture_provenance_survives_a_later_fixtureless_replay` (fails pre-fix) |
| R2 | The fixture `kind` guard failed open when the field was absent (contrary to its stated purpose) | **Fixed:** `kind` is now required and must match; regression `test_module_requires_the_fixture_kind` |
| R3 | A fixture *refused* after `select_analysis_mode` leaves the run durably bound to V2 (a later V1 run on that run is refused) | **Accepted (pre-existing, fail-closed):** the mode is recorded on selection (Phase 12 R4); the refusal is `v2_dev_refused` and the run can only be continued as V2 — the mode the operator explicitly selected. Reordering would change the documented mode-on-selection semantics for the pre-existing `--offline-responder` seam too; not changed here |

Both reviewers confirmed: the V1 invocation is byte-for-byte unchanged; the fixture
path is content-bound and fails closed for absent/malformed/out-of-root/junction
escape/mis-bound inputs; no live provider or credential is reachable; the shell
never forwards `--offline-responder`; and the DEV-flag/allowlist/run-mode-immutability
gates are intact. The pre-existing `v2-dev-run --responses` DEV command has weaker
containment (any readable file, frontend-supplied) but is unchanged and out of scope
(§L). A focused independent re-review confirmed both corrections are correct and
complete, and demonstrated that each new regression test **fails against the
reconstructed pre-fix code** (non-vacuous). **This is an engineer's report; it is not
independent certification.**

## 10. J. Git commit, push and cleanliness

Recorded at delivery (final message): the commit SHA, the `origin/master`
synchronisation state and a clean working tree. Only sanitized code, tests and
documentation are committed; no client drawings, credentials, runtime databases or
installed data.

## 11. K. Exact next DEV build and host GUI acceptance procedure — NOT EXECUTED

> The build/install/launch steps below are **authorized follow-ups**, not performed
> here. The DEV product identity is exactly **`Teikningayfirferð DEV`** (the
> identifier `is.bimreview.teikningar.dev`, executable `TeikningayfirferdDEV.exe`,
> installation folder `%LOCALAPPDATA%\Teikningayfirferð DEV`, DEV data root
> `%LOCALAPPDATA%\Teikningayfirferd-DEV`). The earlier spelling
> `Teikningayfirð DEV` is a typo and must not be used.

1. From the authoritative root, build the isolated DEV qualification channel
   (never a release): `desktop\packaging\build_release.ps1 -Channel qualification …`
   (see `BUILD.md`). Install it side-by-side; it never matches the 0.6.12 release
   process by name and owns its own root.
2. Prepare a disposable synthetic root, e.g. `%TEMP%\v2-fixture`, and build the
   synthetic GRID project there (the production ingest/index path, e.g. via
   `tools/v2_gateb_prepare.py` or an equivalent synthetic project tool).
3. Generate the fixture:
   `python -m tools.v2_offline_fixture --data-dir <root>\<project> --run-id <run> --out <root>\responses.json`
4. Launch the DEV app with the process-scoped configuration:
   `BIM_V2_DEV=1`; `BIM_V2_SYNTHETIC_ROOTS=<root>`;
   `BIM_V2_OFFLINE_RESPONSES=<root>\responses.json`.
5. In the start card, select **Heildargreining** and the DEV V2 option, point it at
   the synthetic project, and start. Confirm: the job ends "Lokið að hluta"; the
   results view shows the DEV/gervigögn fixture callout, the partial-coverage note,
   one `GRID A-B` `9400` vs `9700` interpreted finding with its source location and
   human-verification requirement, and the unresolved question; the PDF report
   renders it. Confirm the DEV data root received the rows (never the 0.6.12 root).

## 12. L. Remaining blockers — first-use vs later

**First-use blockers (before any real-document review):**

1. The DEV installer must actually be built and the GUI procedure in §K executed
   (this task was explicitly forbidden from building/installing/launching).
2. Live provider dispatch for the integrated V2 mode is still not available: the
   secure credential → per-run content-bound consent/budget boundary is not wired
   for it (unchanged from Phase 12). The offline fixture proves the application
   path; it does not prove a live reading.

**Later improvements (not blockers for the first synthetic GUI test):**

- **Deferred review suggestions (post-`aa59ad5` branch review, APPROVED WITH
  SUGGESTIONS; no functional or security blocker, deferred by operator decision):**
  1. Remove or consume the write-only `OfflineFixture.path` field
     (`bim_engine/v2_offline_fixture.py`).
  2. Single-source `page_source_identities` from the engine's canonical
     collection projection (`EvidenceSnapshot.page_source_fingerprints`) rather
     than its own `run_pages ⋈ pages` query, so the fixture binding cannot drift
     from the identity the durable run is bound to
     (`bim_engine/v2_offline_fixture.py`).
  3. De-duplicate DEV-fixture path containment: `authorize_synthetic_path`
     (`bim_engine/v2_dev_runtime.py`) vs the bridge's pre-existing
     `_apply_dev_visual_fixture._inside` (`desktop/bridge/bim_bridge.py`), which
     has divergent semantics (no `normcase`, no production-root deny).
- Harden the pre-existing `v2-dev-run --responses` DEV command to the same
  synthetic-root containment and identity binding (it currently checks only
  `is_file()` and accepts a frontend-supplied path). DEV-only and unchanged here to
  keep this change narrow.
- The 500-PDF capacity observation remains un-run (unchanged from Phase 12); any
  result would be a scale observation only, never an accuracy proof.

## FINAL VERDICT

**OFFLINE V2 DESKTOP ACCEPTANCE PATH READY FOR HOST GUI TEST**

The normal `start_analysis` → Rust job runner → bridge → V2 engineering pipeline
route can now consume an explicitly supplied, strictly DEV-only, synthetic-root-
confined, schema- and source-bound structured offline fixture; the interpreted
`GRID A-B` finding persists through the existing evidence/materialization/review
contract with honest synthetic provenance; the `GRID B-C` matching control produces
no finding; the negative controls, replay and zero-provider guarantees are proven
offline; and the shipped V1 path is unchanged. The remaining steps — building and
launching the DEV application and observing the live GUI — are the explicitly
authorized operator actions above.
