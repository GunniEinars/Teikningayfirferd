# PHASE 16 — DEV real-project V2 trial path (offline implementation)

Status: **implemented and tested offline; no live provider call made, no installer
built or launched, no real client data accessed, the installed 0.6.12 release
application and the installed DEV application were not modified, rebuilt,
reinstalled or launched.**

Provider: `DeepSeek-V4.1-Flash` / `deepseek-flash` (unchanged).

---

## A. The minimum remaining product barrier

The V2 live path was DEV-gated *and* restricted to an explicitly authorized
**synthetic** root (`BIM_V2_SYNTHETIC_ROOTS`), and the normal DEV application data
root (`%LOCALAPPDATA%\Teikningayfirferd-DEV`) was explicitly refused as a known
"installed/portable production data root". The only way to run a live V2 analysis
through the GUI was therefore to point the application at a disposable synthetic
app root — an operator override, not the normal DEV workflow.

Everything else the first real review needs already existed and is reused
unchanged:

| Concept | Owner | State before |
|---|---|---|
| Installed/release/portable vs DEV application data roots | `desktop/src-tauri/src/paths.rs`, engine `_production_data_roots` | separate, fail-closed |
| Project source-document directories | registry / `engine_data_dir` | per project |
| Authorized source identities | `v2_live_consent` source SHA-256 set | content-bound |
| External-provider transmission consent | `v2_consent.rs` → `v2_live_consent.py` (`BIM_V2_LIVE_CONSENT`) | explicit, scope-bound |
| DEV-only synthetic fixture mode | `v2_offline_fixture.py` | synthetic-only |
| DEV-only live engineering-review mode | `v2_dev_runtime.run_v2_dev_analysis` | live-capable, synthetic-root-bound |

The remaining barrier was therefore a single one: **the synthetic-root guard had
no way to admit the DEV application data root for a project the operator had
explicitly authorized.**

## B. Exact change implemented

A content-bound live consent now also **binds the exact engine data directory it
authorizes**. The engine admits that directory for that run only, so the normal DEV
application data root works with no disposable app-root override.

- **Engine** `v2_dev_runtime.authorize_live_data_dir(data_dir, live_authorization)`:
  admits a directory inside an authorized synthetic root (unchanged) **or** the data
  root a valid live authorization binds (`permits_data_dir`) **and which lies inside
  the DEV application data root** (`%LOCALAPPDATA%\Teikningayfirferd-DEV`).
  `_authorize_run_targets` selects this path by the **presence of a live
  authorization**; the offline fixture/mock path passes none and stays
  synthetic-only. The bound root is refused if it is, or would contain, the
  installed release or portable production root, and refused if it is anywhere
  outside the DEV root (including an arbitrary operator-chosen engine root). The
  function also requires the DEV gate.
- **Engine** `V2LiveConsent.data_root` (+ parsing/validation; `permits_data_dir`;
  `to_provenance` records only a boolean, never the path).
- **Bridge** `bim_bridge._run_v2_analysis`: consent parsed first (pure), then
  `authorize_live_data_dir` when consent is present, else `authorize_synthetic_data_dir`.
- **Shell** `v2_consent.rs`: the record carries `data_root` (serde-defaulted for
  legacy files); `state()` treats a record with no bound root as not granted;
  `set_v2_live_authorization` binds `project.engine_data_dir`, requires it to lie
  inside the DEV application data root (`paths::installed_dev_root`), and refuses a
  project whose data lives in a foreign distribution root (`paths::trial_protected_roots`).
- **GUI** the report scope is made explicit (see §F).

No second provider, scheduler, results store or consent concept was added. The
existing V2 evidence/comparison/materialization/reporting route is unchanged.

## C. Real-project mode vs synthetic fixture mode

| | Synthetic fixture (unchanged) | Real-project trial (new) |
|---|---|---|
| Trigger | `--offline-responses <file>` + `BIM_V2_DEV=1` | live consent (`BIM_V2_LIVE_CONSENT`) + `BIM_V2_DEV=1` + explicit "live" |
| Data root | must be an authorized **synthetic** root | the exact engine data dir the consent binds (the DEV root) |
| Provider | deterministic offline fixture; **no network** | the shipped DeepSeek provider (or a DEV test seam) |
| Consent | none | content-bound: provider/model + scope + exact source SHA-256 |
| Production roots | refused | refused |

The two modes are **mutually exclusive** (a live consent and an offline fixture
together fail closed), so there is no silent fallback in either direction.

## D. Source scope and explicit consent enforcement

- The consent declares the provider/model (`deepseek`/`deepseek-flash`), the exact
  **source-file SHA-256 set**, the transmission scope (`overview`, `localized_crops`,
  `crop_expansion`) and an optional request ceiling (`null` = no arbitrary cap).
- The shell binds the grant to the project's current **content identity**; a changed
  collection becomes stale and requires a fresh grant.
- The engine re-verifies the binding at the provider boundary *before* any render or
  transmission (`_authorization_binds_to_snapshot`) and the bound data directory
  before any write (`authorize_live_data_dir`). A mismatch fails closed.
- The declared regime is an invariant: a crops-only consent never runs the
  whole-page overview pass, and a necessary region with no localized crop under an
  overview prohibition is refused, never widened.

## E. Why existing user data remains protected

- The bound data root must not be — and must not contain — the installed release
  (`%LOCALAPPDATA%\Teikningayfirferd`) or portable (`.teikningayfirferd`) production
  root; only the DEV qualification root can be a trial root.
- The shell additionally refuses a project whose engine data lives in a *foreign*
  distribution root (`paths::foreign_roots`, which excludes the DEV build's own
  root).
- The trial is reached only through `BIM_V2_DEV=1`; the release 0.6.12 application
  never sets it, and the V2 mode is refused in the shell and independently in the
  engine without it.
- A record that predates the data-root binding is treated as not granted and
  requires a fresh one-time consent.
- No historical project is imported, resumed or transmitted automatically: the V2
  mode is opt-in per run, and a resume of a run created as V1 may not become V2
  (`select_analysis_mode`).

## F. First-use UX correction

The report scope defaulted to **confirmed-only**, which would silently exclude every
fresh (unreviewed) AI candidate and produce an apparently empty report. The results
view now states explicitly how many unreviewed candidates the current scope omits
(counted from the review contract) and names the scope that includes them. Report
scope semantics are unchanged; only the omission is made explicit.

## G. Actual offline end-to-end verification

`tests/test_v2_real_project_trial.py` (15) drives the **real bridge child process**
through the trial route using synthetic PDFs and a DEV-only, network-free,
declared-live provider:

- the bound DEV root is admitted (non-synthetic, no `BIM_V2_SYNTHETIC_ROOTS`) and
  the GRID A-B `9400/9700` conflict surfaces as exactly one `interpreted` candidate
  (`provider_live`, `live_requests >= 1`, `binding_reconstructed == 1`, persisted
  into the review contract);
- the GRID B-C `5000/5000` control yields **no** finding;
- an unbound consent, a mismatched root, and a release-root data root are all
  refused (`v2_dev_refused`), with no provider construction;
- an offline fixture against a non-synthetic root stays refused (synthetic-only);
- a historical V1 run cannot be resumed as V2 (`analysis_mode_refused`);
- without `BIM_V2_DEV=1` the route is refused;
- the previous synthetic route still works.

`tests/test_v2_live_desktop.py` and the other V2 suites remain green; Rust consent
tests cover the bound root, legacy records and the shell binding.

**A mocked live dispatch is not a live-provider verification.** No network call was
made in this phase.

## H. Independent review

Focused independent security and product-behaviour reviews were obtained; their
confirmed findings are recorded in §I of the run summary / commit and were fixed
before commit. The security review's one non-theoretical finding — the docs
overstated "only the DEV root" — was closed by making the engine and shell enforce
exactly that. A subsequent self-review found and fixed a minor GUI reactivity issue
(the report-scope notice now re-renders when an include checkbox is toggled, so it
never goes stale). (This change was not exercised live and is not claimed as
independently certified.)

## I. Smallest remaining step to a 2–5 PDF real-document trial

`DEV REAL-DOCUMENT TRIAL PATH READY FOR CONTROLLED DEPLOYMENT` — the next step is a
separate, explicitly authorized deployment: build and install the DEV update, then
register a **new** project containing a 2–5 PDF subset, grant a fresh live consent
for that collection, and press "Keyra lifandi". That step requires separate operator
authorization and was deliberately **not** performed here.

## J. Git commit

Committed as `f9d7a17ef318cb60f39fa3a050110d33e0e23a24` on `master` (parent
`4ce0962`), pushed to `origin/master`; only the intended files were staged (no
secrets, no client material). No installer was built or published; the installed
release 0.6.12 and installed DEV applications were not modified, rebuilt,
reinstalled or launched.

## LIMITATIONS (stated, not hidden)

- The trial is PROVEN ONLY OFFLINE; no live network dispatch and no installed-GUI
  run were performed in this phase.
- A trial run writes V2 rows and findings into the selected project's database in
  the DEV root — that is the intended behaviour of the DEV trial, not of production.
- The DEV root may contain historical DEV projects; the protection is that the
  operator must explicitly select a project and grant a fresh, content-bound consent
  — no project is imported, resumed or transmitted automatically.
- The provider boundary remains a *declared-live* admission guard, not a sandbox.
