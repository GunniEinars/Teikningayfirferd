# PHASE 9 — Localized Visual Intelligence, Evidence Upgrades & Reliable Provider Reuse

> **Naming note (historical evidence preserved).** The repository already contains a
> *different*, earlier `PHASE9_REPORT.md` and `PHASE9_FINAL_ACCEPTANCE_REPORT.md`
> (Phase 9 "Cross-Drawing Intelligence, Intelligent Skill Routing & Project
> Documentation") imported by the sanitized baseline commit `6eac2bc`. Per
> `AGENTS.md` ("Historical phase reports are evidence: preserve them"), those files
> are **not** modified or overwritten. This report is the current Phase 9 lineage
> (`0dfba2d` → this change) and is the authoritative Phase 9 record.

Status: implementation of the accepted-scope corrections (findings **A1** and
**A2**) plus a genuinely localized inspection regime and a bounded
overview→localized escalation. Verified offline on synthetic fixtures and the real
PyMuPDF renderer. **No live provider call was made.** V2 remains off by default.

This report distinguishes **PROVEN**, **IMPLEMENTED**, **VERIFIED**, **NOT
VERIFIED**, and **LIMITATIONS**.

---

## A. Source and roadmap verification

**PROVEN.**

- Authoritative root: `git rev-parse --show-toplevel` →
  `…/Yfirferð teikninga númera sniða` (the `sníða` sibling is stale; it is not a git
  root and was not used).
- Reviewed Phase 8 implementation `22129c5`; independent review record `0dfba2d`
  (HEAD at phase start).
- V2 is off by default: `V2_SPECIALIST_PLANNING_ENABLED`, `V2_ORCHESTRATOR_ENABLED`,
  `V2_DEV_RUNTIME_ENABLED`, `V2_DURABLE_ENABLED` remain `False`; the DEV runtime
  additionally requires `BIM_V2_DEV=1` + `BIM_V2_SYNTHETIC_ROOTS`.
- No second scheduler, provider, evidence store or agent framework was created; the
  existing canonical store (`visual_observations`), provider boundary, durable
  lifecycle and orchestrator are reused.

## B. A1 — observation identity collision (PROVEN / IMPLEMENTED / VERIFIED)

**Root cause (PROVEN).** The canonical identity key was
`(visual_run_id, observation_fingerprint)` with the fingerprint derived only from
page/type/text/target/rounded-coordinates. A stronger *localized* read of the same
claim therefore produced the same fingerprint and was silently discarded by
`INSERT OR IGNORE`.

**IMPLEMENTED.**

- New pure module `bim_engine/v2_evidence_identity.py`: separates the engineering
  **claim** (`claim_key`: page, type, text, target, canonical value **and the
  rounded source coordinate**) from the **acquisition** (`AcquisitionIdentity`: source
  content fingerprint, page, region, origin, task kind, render regime, image
  SHA-256, crop bbox, provider/model/prompt/schema/validator versions). Identity is
  `H(claim, acquisition)`; the validation classification is deliberately excluded.
- `bim_engine/v2_evidence_materialization.py` stores the versioned identity, the
  full acquisition provenance in `region_json.acquisition`, and computes a
  deterministic reconciliation (`refused`/`upgraded`/`superseded`/`conflicts`).
- `bim_engine/drawing_model.py`: `ObservationEvidence` retains the acquisition; the
  envelope `validation` carries it; `derive_questions` no longer keeps a low-trust
  question open for a claim that already has a trusted acquisition.

**VERIFIED (`tests/test_phase9_evidence_identity.py`, 17 tests).** A different
acquisition of the same claim coexists; an identical acquisition is idempotent; a
status-string change neither forks the identity nor increases authority; a weaker
acquisition can never replace the stronger; conflicting values are preserved and
surfaced; a missing/mismatched source fails closed; a claim on another page cannot
share identity; a model observation never becomes `verified_fact`.

## C. A2 — stable provider request identity & crash recovery (PROVEN / IMPLEMENTED / VERIFIED)

**Root cause (PROVEN).** The request fingerprint defaulted its `evidence_digest` to
`EvidenceSnapshot.fingerprint()`, which embeds the derived envelope set (and the
materialized `visual_run_id`). A crash inside the canonical-materialization window
changed the fingerprint → duplicate paid dispatch.

**IMPLEMENTED.** `plan_provider_dispatch` now binds the request identity to a
**source-content** digest (`v2_dev_runtime.source_snapshot_id`) plus region/crop
identity, task kind, provider/model/reasoning/output settings and the
prompt/schema/contract versions; `V2_PROVIDER_BOUNDARY_VERSION` is bumped to
`2.0.0`. The V2 DEV runtime supplies the source digest at every production call
site and propagates per-region crop digests. The committed durable result retains
the render `acquisition` so the canonical identity is reproduced on replay without
re-rendering.

**VERIFIED (`tests/test_phase9_provider_identity.py`, 7 tests).** The identity is
stable across snapshot changes, changes with source content / region / crop
geometry / question / task kind, and the legacy snapshot fallback is documented as
a limitation. An independent reviewer reproduced the crash window end-to-end
(both whole-page and escalated paths): after the materialized `visual_runs` row
exists with no observation, a restart reuses the committed result with **zero** new
provider calls.

## D. Localized inspection (IMPLEMENTED / VERIFIED)

**IMPLEMENTED.** `bim_engine/v2_localized_inspection.py`:

- page-bound region identity (`region_key`, `digest`) and a padded, clamped, min-
  sized crop (`plan_localized_region`);
- rendering through the shipped renderer (`render_localized_region` →
  `render_region`), which neutralises rotation in memory and records the transform;
- `contains_pdf` (source-region containment) and `is_whole_page` (a crop equal to
  the page is **not** localized proof);
- the localized regime is the **existing** high-resolution regime `"region"`, which
  the shipped (frozen) short-label validator already trusts where it quarantines an
  overview. **No frozen artifact was modified** (see §L).

**VERIFIED (`tests/test_phase9_localized_inspection.py`, 11 tests).** A crop is a
real bounded sub-region (not the whole page); it differs from the page render and is
page-bound; PDF↔pixel round-trips inside the crop; containment rejects outside
readings; rotation is handled and the source PDF is never modified; padded/clamped/
min-size behaviour; a whole-page "crop" is detectable as not localized.

**Containment enforcement (VERIFIED).** The materializer refuses a localized
acquisition whose reading maps outside the crop that was sent
(`_within_localized_crop`), so "the claimed text is inside the requested source
region" is a production invariant, not only a unit test.

## E. Overview→localized escalation (IMPLEMENTED / VERIFIED)

**IMPLEMENTED.** Opt-in `localized_escalation=True` on the DEV runtime. For a
necessary region whose authoritative question is a `low_trust_observation` with a
known source coordinate, `_escalation_descriptors` plans a genuine crop and
`_render_inspections` renders it; the crop geometry participates in the request
identity. The follow-up policy admits **exactly one** crop per region: a claim that
is trusted, or a region that already carries a localized acquisition, is
already-investigated. A whole-page "crop" falls back to the honest page regime
rather than being falsely trusted.

**VERIFIED (`tests/test_phase9_localized_escalation.py`, 3 tests).** Escalation
dispatches a real crop and trusts the localized reading; it is not blanket-applied;
and it **converges** even when the crop contradicts the overview (a review finding,
fixed and regression-pinned). The default (`localized_escalation=False`) path is
gated and unchanged; all anti-amplification suites pass.

## F. Engineering skills & canonical evidence (VERIFIED)

A localized observation enters the same canonical model with full acquisition
provenance; compatible specialists reuse it; `evidence_index` selects the strongest
acquisition per claim; coverage is recomputed from persisted evidence. The
`ai_supported_candidate` vs `verified_fact` distinction is preserved (a model
observation cannot reach `verified_fact`).

## G. Engineering ground-truth results

**LIMITATIONS.** A dedicated multi-scenario engineering ground-truth harness
(exact text recognition, dimension/unit interpretation, discrepancy recall, etc.)
was **not** completed in this phase; the existing synthetic pilot fixtures exercise
the orchestration and evidence-authority paths (see §H). This is the principal
not-verified item.

> **Superseded 2026-10-14.** The dedicated harness was subsequently built
> (`tools/phase9_ground_truth.py`; tests `tests/test_phase9_ground_truth.py`) and
> reports exact discrepancy recall/FP/FN with correct source-to-element binding.
> See [`PHASE9_COMPLETION_REPORT.md`](PHASE9_COMPLETION_REPORT.md) §B/C. Historical
> text preserved above.

## H. Multi-question coverage correctness

**IMPLEMENTED / VERIFIED for the corrected cases.** The Phase 8 guarantee holds: a
readability gap does not close unrelated mandatory questions; a superseded
low-trust claim no longer leaves a permanent open question; and an escalated crop
that contradicts the overview leaves the contradiction visible and the question
open (coverage stays partial). **LIMITATION:** full per-question coverage
accounting (distinct "page partially readable" vs "annotation readable" vs
"requirement verified" scopes) remains modelled at page/relationship/collection
scope, as recorded for a later phase.

> **Superseded 2026-10-14.** Explicit per-question coverage accounting was
> subsequently implemented (`bim_engine/v2_question_coverage.py`, wired into the
> orchestrator and the DEV report) and demonstrated by
> `tests/test_phase9_question_coverage.py`. See
> [`PHASE9_COMPLETION_REPORT.md`](PHASE9_COMPLETION_REPORT.md) §D. Historical text
> preserved above.

## I. Provider reuse & amplification results (VERIFIED)

- Canonical reuse, durable reuse and one-intent-per-region are preserved.
- No duplicate compatible dispatch after committed results; duplicate regions are
  de-duplicated by region identity.
- The circuit breaker and `prior_region_keys` bound repeated work; escalation is
  bounded to one crop per region.

## J. Crash recovery & deterministic replay (VERIFIED, offline)

Independently reproduced for the materialization window: a committed result is
reused with zero new calls; replay inserts no new canonical rows; a changed source
fails closed; cancellation is honoured. §C.

## K. Independent adversarial review & corrections

Three independent fresh-context reviewers examined A1, A2 and localized
geometry/escalation. Confirmed findings and disposition:

| # | Sev | Finding | Disposition |
|---|---|---|---|
| R1 | High | Escalation did not converge when the crop read a different value than the overview (region re-justified forever). | **Fixed** — escalation is bounded by *region* (not claim); a localized acquisition of the region satisfies the one-crop bound. Regression added. |
| R2 | Med | A "crop" equal to the whole page was still labelled localized and trusted. | **Fixed** — `LocalizedRegion.is_whole_page`; the runtime falls back to the honest page regime. Regression added. |
| R3 | Low | Production crop render lost rotation provenance (double `open_page_frame`). | **Fixed** — the page rotation is restored before rendering so the renderer re-captures it. |
| R4 | Low | `contains_pdf` was unwired in production. | **Fixed** — containment enforced in the materializer; outside readings are refused. Regression added. |
| R5 | Low | Escalation `region_digest` bound the crop *centre*, not the crop policy. | **Fixed** — the digest now binds the localized-inspection version, centre, and the context/min-size policy. |
| R6 | Info | Test/tool callers still fall back to `snapshot_id`. | **Recorded limitation** — no production/live path falls back. |
| R7 | Info | Fingerprint "task kind" is the plan-level default, not the dispatched origin. | **Recorded** — question/region identity disambiguate; no duplicate-dispatch consequence found. |
| R8 | High | A1 follow-up review: `claim_key` dropped the source coordinate, so two readings of the same text at *different* coordinates collapsed to one identity (silently deduped/superseded, question suppressed). | **Fixed** — the rounded coordinate is part of the claim (as in the legacy fingerprint) and question supersession is **subject-aware** (same claim + approximately same coordinate). Regressions added. |
| R9 | Med | A1 follow-up review: the materializer accepted the literal provider `"deterministic"`, which could yield `verified_fact`. | **Fixed** — refused explicitly. Regression added. |
| R10 | Low | A1 follow-up review: `normalized_value` was serialised by insertion-order-sensitive `str()`. | **Fixed** — canonical (sorted) JSON for dict/list values. Regression added. |
| R11 | Low | A1 follow-up review: a supplied fingerprint with no stored page sha was trusted unverified. | **Fixed** — fails closed. Regression added. |
| R12 | Info | A1 follow-up review: `refused` could exceed `considered`. | **Fixed** — refused observations are counted as considered. |

The A1-focused reviewer returned no report on the first attempt and was re-run; it
confirmed the core A1 guarantees and found one **High** defect (R8) plus secondary
items (R9–R12), all fixed with regressions. This review is an independent *review*,
not a production certification.

## L. Regression, documentation and frozen artifacts

**VERIFIED.**

- Engine: `python -m pytest tests -q` → **1324 passed / 6 skipped** (final run; one
  timing-sensitive concurrency benchmark passed in isolation).
- `tests/test_phase5i_frozen_artifacts.py` passes: **`constants.py` and
  `visual_schema.py` remain byte-identical** to the Phase 5H baseline. The localized
  regime therefore reuses the already-recognised `"region"` kind instead of adding a
  new constant.
- Rust and desktop suites are unchanged by this phase (no Rust/TS file changed) —
  see §M for the re-run record.

Documented differences (overview vs localized authority): a short label read from a
page overview is quarantined (`overview_only_small_text` → `unsupported`); the same
label read from a localized crop is trusted (`short_label_localized_supported` →
`ai_supported_candidate`). Provider-request identity guarantees: source-content +
region/crop + task kind + provider/model settings + prompt/schema/contract versions;
limitation: a legacy caller that omits a source digest falls back to the mutable
snapshot.

## M. Git commit SHAs and remote synchronization

**PROVEN.**

- Implementation commit: `abda847cd8a2ddfe74d033b0f83cbc68d1f6b618` —
  "feat(v2): Phase 9 localized visual intelligence, evidence upgrades & reliable
  provider reuse"; 16 files changed, 2863 insertions(+), 50 deletions(-).
- Pushed to `origin/master`; after `git fetch origin`, `git rev-parse HEAD` ==
  `git rev-parse origin/master` (`0  0` ahead/behind).
- The frozen Phase 5H artifacts (`constants.py`, `visual_schema.py`) remain
  byte-identical (the Phase 5I guard passes).
- Rust suite: `cargo test` EXIT 0 (built against an ASCII target dir to avoid the
  GNU linker's handling of the non-ASCII repository path).
- Desktop: `npm run typecheck` clean; `npm run test:layout` 27/27.

## N. Proposed multi-scenario live DeepSeek qualification manifest

See [`snapshots/phase9/deepseek-qualification-manifest.json`](snapshots/phase9/deepseek-qualification-manifest.json).
It is a **proposal**; it authorizes nothing. It specifies synthetic authorization,
source fingerprints (pinned at authorization), inspection types, provider settings,
concurrency/retry, a cumulative request ceiling, expected evidence improvements,
ground-truth measurements, token/latency telemetry and abort/recovery conditions.
**No live call was made in this phase.**

## O. Remaining limitations and risks

- A dedicated engineering ground-truth harness (§G) and per-question coverage
  accounting (§H) are not complete. **[Superseded 2026-10-14 — see
  [`PHASE9_COMPLETION_REPORT.md`](PHASE9_COMPLETION_REPORT.md).]**
- Escalation is opt-in; it is not enabled by default and is not exercised by any
  pre-existing regression suite other than the Phase 9 files.
- Provider delivery is not claimed exactly-once; an uncertain in-flight request is
  recovered by durable reuse with honest telemetry, not by an unsupported guarantee.
- A pre-existing legacy caller that omits a source digest keeps the mutable-snapshot
  fallback (documented).
- The localized regime is `"region"`; a future phase may add a dedicated regime once
  the frozen-artifact gate is formally revised.

## P. Final verdict

**PHASE 9 REQUIRES CORRECTION.** The two named limitations (A1, A2) are corrected,
implemented and verified offline with failing-first regressions, and a genuine
localized inspection + bounded escalation regime was added and independently
reviewed with confirmed defects fixed. The phase is **not** complete against the
full instruction: the engineering ground-truth harness (§7/G), explicit
per-question coverage accounting (§5/H), and the live qualification (§9) remain; the
live experiment was deliberately not executed (not authorized). V2 remains off by
default; no installed data, installer, or live provider call was involved.

> **Superseded 2026-10-14.** The engineering ground-truth harness (§G) and explicit
> per-question coverage accounting (§H) were subsequently completed and independently
> reviewed; the live DeepSeek qualification remains deliberately unexecuted (only a
> manifest is prepared). The current authoritative Phase 9 status is in
> [`PHASE9_COMPLETION_REPORT.md`](PHASE9_COMPLETION_REPORT.md). Historical verdict
> preserved above.
