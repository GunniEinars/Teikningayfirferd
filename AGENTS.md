# AGENTS.md — guidance for coding assistants

This file tells automated coding agents (and humans) how to work safely in this
repository. It is intentionally short; the authoritative detail lives in the
linked documents.

## Authoritative documentation (update these, don't duplicate them)

| Topic | File |
|---|---|
| Entry point / overview / limitations | `README.md` |
| Architecture and data flows | `ARCHITECTURE.md` |
| Build + release integrity | `BUILD.md` |
| Developer workflow and conventions | `DEVELOPMENT.md` |
| Tests and acceptance | `TESTING.md` |
| Management demonstration runbook | `DEMO.md` |
| Release procedure | `RELEASING.md` |
| Engineering Skills contract/routing | `ENGINEERING_SKILLS.md` |
| Operation, recovery, diagnostics | `OPERATIONS.md` |
| Consent, credentials, security | `SECURITY.md` |
| Source control / GitHub / release provenance | `GIT_WORKFLOW.md` |
| Full integration release acceptance | `FULL_INTEGRATION_RELEASE_ACCEPTANCE.md` |
| Version history | `CHANGELOG.md` |

Historical phase reports (`PHASE*.md`, `snapshots/**`) are **evidence**: preserve
them. If an instruction is superseded, mark the current authoritative replacement
rather than deleting history.

**Unreleased staged work (2026-10-23).** Stage 1 adds an offline OCR foundation
that is feature-flagged **OFF** and not packaged. Stage 2 adds adaptive
**native** title-block/identifier generalisation and bumps
`INDEX_RULE_VERSION` to 2.6.0. Stage 3 adds experimental **native/OCR fusion**
behind a second default-OFF flag; it was verified only in isolated development
and is not packaged, advertised or enabled in normal analysis. The 2026-10-23
final gate was performed as a **SELF-REVIEW** and **FAILED** on coverage
correctness (a mixed rotated sheet could be `fully_analyzed` with no identity;
coverage was page-scoped; stale plan regions polluted completeness). The
subsequent Stage 3 closure remediation (schema v16) adds pass-scoped coverage
history, explicit identity applicability and provenance, recorded blank-region
inspection, verified per-run source snapshots, generation-scoped observation
queries and bounded blank/sparse pre-checks; see
`PHASE34_STAGE3_FINAL_GATE_2026-10-23.md` (failed gate preserved) and
`PHASE35_STAGE3_CLOSURE_2026-10-23.md` (F1–F10 evidence and limitations). The
Stage 3 narrow closure (schema v17) adds pass-scoped identity/provenance
snapshots so a failed/disabled re-index cannot inherit an earlier pass's
identity, exposes admitted competing title-block identifiers as a
conflict/ambiguity instead of a clean resolution, and makes the verified source
snapshot lifecycle deterministic with marker-guarded crash cleanup, active-run
preservation and bounded disk budgets; see
`PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md`. The final two-blocker closure
adds fail-closed historical v16 pass attribution (a legacy pass can never borrow
a later live identity without a completed, non-overlapping pass window and
source-hash agreement) and makes an admitted competing title-block observation
persist as `identity_status=ambiguous`/`partially_analyzed` consistently with
aggregate coverage; see `PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`. A
separate-session AI technical review of the frozen commit `f8de9c6e…` recorded
**PASSED**; on 2026-10-24 the project owner accepted that result as sufficient
**only** for read-only Stage 4A planning and recorded the decision in
`PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md`. That acceptance is not human or
organizational certification and does not satisfy a release gate by itself. The
Stage 4A audit is read-only. On 2026-10-24 the project owner separately authorized
**only** Stage 4B-P1: per-finding evidence provenance preservation and truthful
R-C1 deferral wording (`PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md`).
That slice changes no R-C1 matching logic, no link admission, no finding
generation, no evidence store and no schema; its R-C1 text change does not turn
the rule into an evaluation. On 2026-10-24 the project owner separately authorized
**Stage 4B-2**: ordinary V1 detection may reuse the existing deterministic
type-level dimension comparison over already-indexed native tagged chains and
persisted `shared_element_mark` edges. It is implemented behind the default-OFF
`Config.native_dimension_comparison_enabled` flag, is not wired to the bridge,
adds no parser/comparator/schema/OCR/provider path, and produces only a
type-level advisory candidate (`scope=type_level`) after explicit
revision/project/current-source checks. See
`PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`. A separate
adversarial acceptance review found D1–D6; the owner authorized **only** the
bounded **Stage 4B-2R** remediation within the same architecture: cross-producer
provenance variants and review-claim integrity, conservative placeholder
validation, correct bridge detection-status transport, truthful coverage/PDF
presentation, conservative shared-mark subject-anchor bounding, and an
index-rule-version compatibility gate. It adds no schema, comparator, provider or
OCR path and remains default-OFF. See
`PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md`. Do not begin
Stage 4B-P2 or any later slice automatically.

On 2026-10-24 the project owner accepted the separate-session independent review of
Stage 4B-2R (`e7d7d790067e4de19ce63f602066ca46227f5fe1`; documentation successor
`ca7903f200210b0d76f020475ed0dc70e306afa6`) for the authorized 4B-2R scope and
authorized **only** Stage 4C-1: bounded V2 operational reliability (durable pause,
resume/recovery, no unnecessary repeated work or duplicate findings, truthful
progress, safe interruption/cleanup). **Stage 4C-1 is implemented in source and
documented in `PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md`; it is
unreleased, not pushed and not independently reviewed.** It adds no schema change,
uses the existing V2 durable ledger/orchestrator/provider boundary, keeps V1 and the
Stage 4B comparison behavior intact, and does not activate V2 Pause in the installed
UI (the engine honours it; the installed control remains hidden pending independent
acceptance/release). An interrupted external request is represented as `uncertain`
and is never replayed automatically; only the explicit `release-uncertain` control
makes it retryable. The independent acceptance review of that slice **FAILED** on
confirmed safety/correctness defects; the project owner authorized **only Stage
4C-1R**, the bounded remediation documented in
`PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md` (dispatch linearization, timeout
uncertainty, request-scoped atomic release audit, terminal cancel guards,
cumulative accounting, truthful completed/workload/retry projections and durable
lifecycle 1.1.0; no schema migration, no new scheduler, installed V2 Pause still
hidden). Stage 4C-1R is unreleased, not pushed and not independently reviewed. The
independent Stage 4C-1R acceptance review returned **PARTIAL** with four reproduced
attempt-accounting defects (D-1..D-4) and one stopped-run dispatch observation
(O-1). The project owner authorized **only Stage 4C-1R2**, documented in
`PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md`: a definitively unsent local refusal
is not external/billable and consumes no request ceiling or per-content retry
budget; tentative cost remains tentative through release; cumulative
failed/uncertain categories are derived from append-only attempt history; a
stopped/terminal run refuses a new provider attempt until explicit resume; the
additive attempt-history format is 1.1.0 (lifecycle remains 1.1.0 and a 1.0.0
lifecycle run is still refused). Stage 4C-1R2 is unreleased, not pushed and not
independently reviewed. The independent Stage 4C-1R2 acceptance review returned
**PARTIAL**: D-1, D-2, D-4, O-1 and normal/truncated D-3 accounting were verified;
one defect (F1) remained — a synthetic legacy-reclassification marker made the
accounting projection ignore the durable attempt counter, reducing the external
and unclassified totals, clearing `history_limited` and shrinking the per-content
retry budget without any external activity. The project owner authorized **only
Stage 4C-1R2-F1**, documented in
`PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md`: reconcile a synthetic
marker against the durable counter (no count loss, truthful `history_limited`,
conservative retry budget, no double counting, preserved local-refusal and
cost-uncertainty semantics) and bump only the derived accounting contract to
`1.1.1`; the persisted attempt format remains `1.1.0`, lifecycle remains `1.1.0`,
and a 1.0.0 lifecycle run is still refused. Stage 4C-1R2-F1 is unreleased, not
pushed and not independently reviewed.

On 2026-10-25 the project owner accepted the independent verdict
**`STAGE 4C-1 FINAL INDEPENDENT TECHNICAL REVIEW PASSED`** for HEAD
`695de81093fa520661a2f66b57e0a8741c508ee9` / tree
`3181e761d0174d99d3934a5368a90da970fee4c1` as technical acceptance of the bounded
Stage 4C-1 source-development scope only (not human certification, an installed
release, or authorization to resume historical customer runs) and authorized
**only Stage 4C-2**: measure the existing V2 performance and, if safe and
beneficial, implement a first bounded concurrent V2 worker pilot. It is
implemented in source and documented in
`PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`; it is **unreleased** and not pushed.
Its independent Stage 4C-2 adversarial acceptance review returned **PARTIAL**: the
core concurrency, provider-ceiling, evidence, Pause/Resume, crash-recovery, SQLite
and synthetic-performance gates passed, while benchmark provenance, explicit
zero-count coercion and the live ceiling-scan limitation remained. The owner
authorized **only Stage 4C-2A** (documented in
`PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`): reconcile benchmark figures and
provenance (`snapshots/stage4c2/PROVENANCE.md`), reject explicit invalid worker
counts instead of coercing them, and document the live request-ceiling scan cost.
Stage 4C-2 adds an explicit development-only
`worker_pilot` provider-dispatch count (default **1**; authorized 2/4; higher
counts only with the synthetic stress flag). Activation requires `BIM_V2_DEV=1`
plus an authorized synthetic root; there is no environment-variable or
installed-GUI activation and the installed shell never forwards the argument.
An explicit `0`, negative or non-integer count is refused. It adds atomic
request/content budget admission inside the existing ledger transaction, one
short-lived SQLite connection per worker, ordered outcome reassembly and a
per-worker pause/cancel gate. Same-content work is deduplicated;
engineering content is identical at 1/2/4 workers in the synthetic benchmarks.
No schema migration, scheduler replacement, provider-path change, OCR activation,
installed V2 Pause activation, release or push is included. The live
request-ceiling admission scan is a documented performance limitation before
future live-provider activation; the global ceilings remain authoritative and
were not weakened. Rendering is now the largest stage; independent page rendering
is the evidence-based next candidate but is not authorized or started. Do not
begin Stage 4C-3 or any later slice automatically.
**INSTALLER PHASE 2 (2026-10-27) is implemented in source and built as an
internal-test candidate; it is not independently reviewed and not released.**
The accepted Phase 1/1-R/1-S source is checkpointed locally
(`813be4fc40d1f104b2eb2c9f22f126c6fed0caca`, tree
`9e7a8da32799169c51e7cef9639a4dac9623c0aa`). A distinct `-ReleaseOcr` authority
packages the same approved OCR payload for `-Channel release -Mode installed`;
it is mutually exclusive with `-QualificationOcr` and is bound to the compiled
model-approval record, staged executable and tree hash. The clean release build
(`8b08898530b4cbe1b8cf90ffe0606fa23105471c`, tree
`a02035317b657d4e8d01d0a69bb69b6f53b4a0e8`) produced a 128-file qualified
engine (tree `ee14578…`) and the unsigned candidate
`dist/phase6c/release/Teikningayfirferd-Setup-0.8.0-x64.exe`
(SHA-256 `EADFA9C0…`). Frozen-engine OCR (`550`), V1, Core 3A/3B, offline V2,
repeat deduplication and both PDF builders were verified with zero provider
requests and zero canary connections. **Installation, installed-GUI operation
and native Save As are NOT VERIFIED** because no disposable Windows VM/profile
is available; the release UI's explicit live-V2 provider action remains a
pre-distribution boundary. See
`INSTALLER_PHASE2_WINDOWS_QUALIFICATION.md`. Do not distribute, install over
the existing application, push or begin a later installer phase automatically.

**CORE-Q8/Q9 and CORE-AI-1 preservation (2026-11-01/02).** Three read-only
evidence increments are preserved in local checkpoints: CORE-Q8 qualified the
real cross-drawing comparison funnel (55 of 1,602 supported native dimensions
carry a subject; 6 type-level identities; 13 legitimate equal comparisons) and
found closed-footprint subject geometry to be the earliest coverage bottleneck;
CORE-Q9 investigated grid-span subject association and made no production
change because no safely admissible missed comparison was established; CORE-AI-1
measured local VLM engineering value and drawing Q&A and recorded VLM VALUE NOT
PROVEN (0 admitted bindings/comparisons/findings; no improvement over the
deterministic assistant). None of the three changed production source, schema,
comparator admission, installed data, provider or network behavior.

Do not enable OCR in normal analysis, do not start Stage 4B-P2–7 without a new
authorization, and do not rebuild or replace 0.7.8/0.7.9 without a new authorized
release. Frozen production builds fail closed unless they carry the explicit OCR
qualification marker; do not add that marker to a normal release. See
`PHASE33_OCR_FUSION_STAGE3_2026-10-22.md`.

**Offline Core 1 (2026-10-25) is implemented in source and unreleased.** The
normal source CLI gains an explicit `--offline-ocr` qualification switch that
enables the existing native-first OCR policy/fusion path. OCR-only or explicitly
conflicting numeric observations are admitted into the existing
`dimension_annotations` evidence layer with observation/region/confidence/
engine/model/render/page/source provenance; they are advisory unless independent
native vector geometry and scale corroborate them and are never
comparison-eligible from OCR text alone. Coverage reports native vs OCR
engineering evidence and explicit limitations; the Results UI and PDF report
surface them. The desktop bridge is deliberately not wired, so installed 0.7.9
cannot activate OCR; frozen builds still require the qualification marker. No
schema/migration, no scheduler/comparator/provider/OCR-model change, no installed
or production-data change. See `PHASE49_OFFLINE_CORE1_2026-10-25.md`. Do not
begin Offline Core 2–5 automatically.

**Offline Core 1R (2026-10-25) is implemented in source and unreleased, not
pushed and not independently reviewed.** It closes the Offline Core 1 integration
gap without a new engine, schema, comparator or finding pipeline: an OCR-only
numeric span may enter the existing tagged-dimension detector, but only when the
native explicit element mark, closed footprint, separate leader, dual-axis
extension ticks, declared scale, printed-mm declaration and element-class note
all corroborate it. Only such a Level C chain may enter the existing
deterministic **V1 type-level** comparison, with a distinct
`DIM_BASIS_OCR_CORROBORATED_CHAIN` basis, `pipeline=v1_ocr_assisted`,
`evidence_class=ocr_geometry_corroborated` and an advisory
`ocr_corroborated_candidate` authority. Level A/B OCR annotations remain
advisory and are never compared; OCR confidence never establishes Level C. V2
stays native-equivalent and does not consume OCR in this slice. The source
`--offline-ocr` switch enables the comparison flag; the desktop bridge is still
not wired and frozen builds still fail closed without the qualification marker.
No schema/INDEX_RULE_VERSION change; the only Phase 5H registry change is the
new constant, re-baselined through the existing logged Phase 5H/5I mechanism.
See `PHASE50_OFFLINE_CORE1R_2026-10-25.md`. Do not begin Offline Core 2–5
automatically.

**Offline Core 1R-C (2026-10-25) is implemented in source and unreleased, not
pushed and not independently reviewed.** It corrects the independent 1R review's
confirmed D-1–D-5 defects without a new engine, schema, comparator or finding
pipeline. OCR chain candidates are restricted to a bare supported dimension
number; OCR-derived `S2`, units, class notes, identifiers and scales are preserved
as OCR evidence but cannot establish comparison context. Chains persist
per-component provenance and `comparison_context_origin`; OCR-involved chains
require an explicit native-only context record, and V2 `include_ocr=False`
excludes them. A corroborated annotation without an admitted chain is Level B, not
C. The OCR-assisted finding is projected as producer `v1_ocr_assisted`, origin
`v1_ocr_assisted_comparison`, class `deterministic_ocr_corroborated`, with correct
current/stale behaviour and PDF label. The real warm-cache proof uses the exact
cold engine identity and zero inference; forced OCR failure is recorded as
`ocr_failed`/limited, not success. OCR region terminology distinguishes
`text_present`, `content_no_text`, `inspected_no_text`, `not_inspected` and
`ocr_failed`. `OCR_ENGINEERING_EVIDENCE_VERSION` is 1.2.0; no schema or
`INDEX_RULE_VERSION` change. The normal desktop full-review OCR path, desktop
bridge, installer and production database remain untouched/unestablished. See
`PHASE51_OFFLINE_CORE1RC_2026-10-25.md`. Do not begin Offline Core 2–5
automatically.

**Offline Core 1R-D (2026-10-25) is implemented in source and unreleased, not
pushed and not independently reviewed.** It closes the targeted recheck's
remaining reuse gap: an unchanged source PDF/index version no longer makes a
persisted derived chain current. Every current chain persists
`CHAIN_EVIDENCE_ADMISSION_VERSION` plus complete `component_provenance`; a
missing record is never inferred native, and V1/V2 `include_ocr=False` exclude
legacy or contradictory rows. `IndexStore.evidence_revalidation_pages` re-queues
only pages with stale chain/OCR-annotation evidence; `INDEX_RULE_VERSION` stays
2.6.0, raw OCR/cache observations remain reusable, and a warm revalidation
performs zero inference. While stale evidence exists, comparison is
`deferred_evidence_incompatible`; stored comparisons/findings are stale,
excluded from current counts/PDF confirmed buckets, and accepted reviews are
preserved. Interrupted revalidation stays pending and resumes idempotently.
Versions advanced: `NATIVE_DIMENSION_COMPARISON_VERSION` 1.3.0,
`NATIVE_DIMENSION_EXTRACTOR_VERSION` 1.7.0, `DIMENSION_ADAPTER_VERSION` 1.3.0;
no schema/migration, bridge, installer or production-data change. See
`PHASE52_OFFLINE_CORE1RD_2026-10-25.md`. Do not begin Offline Core 2–5
automatically.

**Offline Core 1R-E (2026-10-25) is implemented in source and unreleased, not
pushed and not independently reviewed.** It corrects only the two confirmed
derived-projection defects from the 1R-D recheck. V2 findings/comparisons now
consult the authoritative per-page evidence-revalidation state and an additive
per-comparison `evidence_dependencies` generation snapshot (inside the existing
`deterministic_json`; no schema). A V2 result whose dependent page is
incompatible, whose evidence was revalidated after it was produced, or whose
required comparison cannot be established is machine-stale and excluded from
`confirmed_current`/PDF confirmed; re-indexing alone never reactivates it. Only a
fresh V2 comparison/materialization makes an identical claim current again, with
the accepted human review preserved and no duplicate finding. Analysis coverage
now separates historical OCR annotations from current/stale engineering evidence
using `ocr_annotation_evidence_is_current()`; stale OCR rows are preserved and
their raw cache remains reusable, but they are never counted as currently
geometry-corroborated or comparison-admitted, and coverage/PDF/UI say so
explicitly. `CONTRACT_VERSION` is **1.12.0**, `COVERAGE_VERSION` is **1.6.0**,
`EVIDENCE_DEPENDENCY_VERSION` is **1.0.0**; `INDEX_RULE_VERSION` stays 2.6.0 and
there is no schema migration, provider call, OCR inference, bridge/installer or
release change. See `PHASE53_OFFLINE_CORE1RE_2026-10-25.md`. Do not begin Offline
Core 2 automatically.

**Offline Core 1R-F (2026-10-25) is implemented in source and unreleased, not
pushed and not independently reviewed.** It corrects only the two confirmed
defects from the 1R-E independent verification. V2 finding currentness now
requires a *value-specific* canonical claim signature (pages, element, property,
direction, normalised source/target values, per-side unit and datum, and
outcome) shared by findings and comparison records; a fresh comparison of the
same element/property no longer reactivates an obsolete numeric claim. A changed
claim is a new unreviewed finding, while the old row keeps its identity and
accepted review as stale history; identical evidence keeps the finding current
with the same id/review and creates no duplicate. Legacy chain-dependent
comparisons without a dependency snapshot must now prove current chain evidence
(`has_chains=true`, a present chain evidence generation and
`chain_comparison_current=true`) on every dependent page;
`source_evidence_unproven:<page>` replaces the old coverage-pass-timestamp
fallback. A chain row with no generation of its own, and a snapshot that records
no consumed chain, also fail closed, while non-chain-dependent V2 results are
unaffected. `CONTRACT_VERSION` is **1.13.0**;
`EVIDENCE_DEPENDENCY_VERSION` stays 1.0.0 (shape unchanged, validation stricter),
`COVERAGE_VERSION` 1.6.0 and `INDEX_RULE_VERSION` 2.6.0 are unchanged. No
schema/migration, comparator, provider, OCR engine, scheduler, bridge/installer
or release change. See `PHASE54_OFFLINE_CORE1RF_2026-10-25.md`. Do not begin
Offline Core 2 automatically.

**Offline Core 2 (2026-10-26) is implemented in source and unreleased, not
pushed and not independently reviewed.** It integrates the existing offline
engine into the normal desktop full-review boundary: the `heild` action sends an
explicit typed `offline_full_review`/`ocr` profile through Rust to the bridge,
runs `extract → index → detect → visual`, enables the accepted deterministic V1
native/OCR-assisted comparison and local pinned OCR, and keeps V2
native-equivalent. Additive schema v18 adds `run_inputs`/`run_input_pages`
occurrence-level accountability for every selected input (duplicate content,
unsupported non-PDF, corrupt, encrypted, zero-page, disappeared) without
collapsing distinct occurrences; the existing run/pages evidence is shared.
Status, contract and PDF expose reconciliation, OCR and V1/V2 completeness
separately, and the Rust job only reports a clean completion when persisted work
and engineering stages actually completed. A real local OCR run through the
source bridge produced an OCR-corroborated V1 finding with no provider and no
network. The installed/frozen shell, production data, OCR packaging gate and
release remain untouched; a normal installed GUI full-review action was not
automated. See `PHASE56_OFFLINE_CORE2_2026-10-26.md` and
`snapshots/offline_core2/qualification-2026-10-26.json`. Do not package, release
or begin a later offline core automatically.

**Offline Core 2R (2026-10-26) is implemented in source and unreleased, not
pushed and not independently reviewed.** It corrects the confirmed Core 2
integration defects without a new engine, schema, comparator, provider or OCR
model: V2 workers no longer touch the main thread's SQLite connection at
`--max-concurrency 8` (worker-owned short-lived connections; main-thread
wave-boundary pause/stop; no `check_same_thread=False` workaround); a failed or
stopped V2 pass records a durable terminal outcome and unresolved counts; the
review contract separates execution status, engineering coverage and work
disposition and counts unique limited pages separately from limitation events;
the contract re-hashes registered source files and marks affected results stale
while preserving human review (Icelandic warning in Results/PDF, stale findings
not exported as current); the PDF has structured input-occurrence
accountability; V1 visual failures are durably failed, operator stop/unexpected
disappearance are distinct resumable `stopped`/`interrupted` statuses with a
narrow age-guarded startup reconciliation; and local `v1_ocr_assisted` findings
are no longer counted as provider-origin. Contract **1.16.0**, input
accountability **1.1.0**, report **1.4.0**; `INDEX_RULE_VERSION` 2.6.0 and
schema v18 unchanged. The Phase 5H tracked `constants.py` and
`visual_controller.py` hashes were re-baselined through the logged Phase 5H/5I
mechanism. See `PHASE57_OFFLINE_CORE2R_2026-10-26.md` and
`snapshots/core2r/`. Do not release, package, push or begin D-7/D-8 optimization
automatically.

**Offline Core 2R-F (2026-10-26) is implemented in source, uncommitted and
unreleased; it is not independently reviewed.** It addresses the three
independently confirmed Core 2R acceptance blockers plus the related
unavailable-source verification gap, without a new pipeline, schema or provider
path. A deliberate desktop Full Review now probes the registered manifest
read-only and, only on verified readable content change, creates a new immutable
engine run from the project's current source collection, atomically moves the
registry `run_id`, and keeps the previous run/findings/evidence/human review as
history; a genuine Resume keeps the existing run and still fails closed on a
changed manifest. The Results header/summary/mode note and both PDF reports use
one execution-status projection in which V2 failure/stop/interruption/pause/running take
precedence over extraction completion; successful execution with open mandatory
questions remains `completed_with_limits`, not execution failure.
`v2_canonical_materialization` now finalizes its own deterministic visual run
(`completed` + `completed_at`) on success, records `failed` on an error, and
reuses the same run id on idempotent resume. Source unavailability/unverified
bytes withhold `confirmed_current` and `current_confirmation` without setting
`machine_stale`, preserve accepted reviews/notes, and appear explicitly in
Results and both PDFs; verification success restores current confirmation
without deleting history. Contract **1.17.0**, source freshness **1.1.0**,
finding materialization **1.2.0**; `INDEX_RULE_VERSION` 2.6.0 and schema v18
unchanged. See `OFFLINE_CORE2RF_FINAL_CORRECTION_2026-10-26.md`. Do not release,
package, push or begin Core 3 automatically.

**Offline Core 1R-G (2026-10-26) is implemented in source and unreleased, not
pushed and not independently reviewed.** It corrects only the confirmed F2-P1
per-chain freshness defect from the 1R-F verification: a page-level
`has_chains`/`chain_comparison_current` flag proved only that *some* chain
survived, so deleting one consumed width chain could leave a width comparison and
its accepted finding current because an unrelated depth chain remained on the
same page. The value adapter now records the exact durable
`evidence_geometry.chain_key` it consumed; the read-side projection exposes a
per-chain record (identity, property/direction/value/unit/scale, admission,
provenance, validation eligibility, own generation and compatibility) and
requires the exact consumed chain on each chain-dependent side. Historical
anchors without `chain_key` use a strict page/element/property/direction/value/
unit/footprint/boundary match; an ambiguous or unprovable match fails closed.
Both the snapshot and legacy paths apply the same rule; snapshot generation
equality remains authoritative for a snapshot, while a legacy comparison also
requires the consumed chain's own generation not to postdate the result. A
surviving depth chain never validates a missing width chain, and a same-value
chain for another element or property never validates the old claim. Findings
remain current only when a current comparison of the same value-specific claim
exists; re-indexing alone still cannot reactivate them, and a fresh
comparison/materialization preserves the accepted review without duplicating
the finding. `CONTRACT_VERSION` is **1.14.0**; `EVIDENCE_DEPENDENCY_VERSION`
stays 1.0.0 (snapshot shape unchanged; per-chain read-side validation stricter),
`COVERAGE_VERSION` 1.6.0 and `INDEX_RULE_VERSION` 2.6.0 are unchanged. No
schema/migration, comparator, provider, OCR engine, scheduler, bridge/installer
or release change. See `PHASE55_OFFLINE_CORE1RG_2026-10-26.md`. Do not begin
Offline Core 2 automatically.

**CORE 3A (2026-10-26) is implemented in source, uncommitted and unreleased; it
is not independently reviewed.** It adds exactly one bounded same-sheet
cross-view V1 native comparison: when one sheet has two unambiguously identified
closed-frame views with printed headings and compatible explicit scales, and each
view carries an admitted S-mark chain for the same explicit mark, element class,
property and direction, the existing `skill_dimension` adapter/comparator compares
the two view-scoped readings. The chain's tag and footprint must both lie fully
inside the same view; view/scale ambiguity, a boundary-crossing reading, a
same-view disagreement or multiple readings per view fail closed and make
`engineering_complete` false. Findings reuse the existing
`visual_comparisons`/`visual_findings` lifecycle and are advisory, same-drawing,
different-view, type-level claims. The `view_references` note-based property gate
remains closed (it still lacks a value-independent source-view subject binding),
and a navigation callout is not used as subject identity. Contract **1.18.0**,
V1 native comparison **1.4.0**, cross-view adapter **1.0.0**;
`INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged. There is no schema,
provider, OCR, scheduler, bridge/installer or installed-shell change. The V1/V2
materialization ambiguity is resolved from persisted records: V2 does execute
`dimension_consistency` and records comparisons, but its evidence validator does
not treat `native_tagged_dimension_chain` as independently native-corroborated,
so it opens questions instead of materialising a duplicate finding. Do not change
that V2 policy in a later slice without a new authorization. See
`CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`. Do not begin a later CORE slice
automatically.

**CORE 3A-R (2026-10-26) is implemented in source, uncommitted and unreleased; it
is not independently reviewed.** It corrects only the three confirmed Core 3A
defects without a new comparator, evidence store, schema, provider or OCR path.
Cross-view pair evidence is now oriented to the actual comparator
`(source, target)` pair (view identity, chain key and applied scale move
together) and is re-validated before any claim; a mismatch produces no claim.
Same-mark candidates that the chain extractor quarantined (for example a missing
printed column-class note or explicit millimetre declaration) are resolved to
their closed-frame view and recorded once per `(mark, property,
validation_status)` as `quarantined_cross_view_candidate`; they are never
comparable, never produce a finding, and make stored/projected engineering
coverage partial with explicit limitation text. A rejected duplicate of an
admitted reading and an unrelated single-view annotation do not reduce coverage.
The UI counts distinct views, view pairs and engineering property comparisons as
different units and never labels a comparison count as a view count; the
management and detailed PDFs show both full view headings, both values/units,
element/property, drawing/page identity, coordinates, chain keys and advisory
authority without clipping. `CONTRACT_VERSION` **1.19.0**, V1 native comparison
**1.5.0**, cross-view adapter **1.1.0**, PDF report **1.5.0**;
`COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
The actual Tauri/WebView2 development app was exercised against isolated roots;
the native report save dialog was not automated. See
`CORE3AR_CORRECTION_AND_VALIDATION.md`. Do not begin Core 3B automatically.

**CORE 3A-F (2026-10-26) is implemented in source, uncommitted and unreleased;
it is not independently reviewed.** It corrects only the independently confirmed
Core 3A-R acceptance blocker B-1: a failed same-sheet cross-view pass could still
be projected as complete engineering coverage because
`review_contract._engineering_coverage` and detection's rule-completeness check
did not consult the persisted cross-view status. The existing
`cross_view_status` is now authoritative through one helper; `completed` and
`not_applicable` (and a legacy missing key) are neutral, while any explicit
`failed`/`stopped`/`interrupted` value is an engineering gap. The top-level
coverage, contract notes/limitations, Results comparison-stage visibility (red
`Mistókst` or partial interrupted/stopped copy; done stage never `Lokið`) and
both PDFs (management coverage label and detailed `V1 gerðarstigur — þekja` row)
now agree. Existing comparisons, findings and human reviews are preserved; no
finding is fabricated. `CONTRACT_VERSION` **1.20.0**, PDF report **1.5.1**; V1
native comparison **1.5.0**, cross-view adapter **1.1.0**, `COVERAGE_VERSION`
1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 are unchanged, so a legacy
completed run without cross-view metadata stays neutral and is not made stale.
The actual Tauri/WebView2 app was exercised against isolated synthetic roots and
the production report builder rendered both PDFs from the same persisted run;
the native GUI save dialog was not automated. See
`CORE3AF_FAILURE_PROPAGATION_CORRECTION.md`. Do not begin Core 3B or any later
slice automatically.

**CORE 3B (2026-10-27) is implemented in source, committed locally in the Core 3B
checkpoint and unreleased. The bounded source scope is accepted by the final
Core 3B-P independent acceptance.** It adds exactly one bounded cross-revision V1
native type-level comparison through the existing
`shared_element_mark`/`skill_dimension.compare_dimension_pairs` path. A pair is
admitted only when both pages have the same complete normalized printed drawing
number, distinct complete non-placeholder explicit revisions, the same project,
a positively agreeing discipline/type/category, current source bytes, a shared
explicit element mark and native printed-mm S-chains. Equal values are completed
comparisons with no finding; a changed value is the advisory category
`revision_dimension_change` with confidence `revision_change`, explicitly not a
design defect or a confirmed physical-instance contradiction. No revision
chronology is invented (`revision_order_known=false`). Missing/ambiguous/
placeholder revisions, an unproven base, context/project/source mismatch and
OCR-assisted evidence are refused; quarantined same-subject chains are coverage
limitations without findings; both make engineering coverage partial. V2
materialization authority is unchanged; exact/subject-equivalent V2 duplicates
are preserved as provenance on the canonical V1 revision change and excluded
from current counts. The contract adds `current_count`/`stale_count` and
`by_current_state` so preserved history is not counted as current. Versions:
`CONTRACT_VERSION` 1.21.0, V1 native comparison 1.6.0, dimension skill 1.7.0,
cross-revision adapter 1.0.0, PDF 1.5.2; `INDEX_RULE_VERSION` 2.6.0 and schema
v18 unchanged. The Phase 5H tracked `constants.py` hash was re-baselined through
the logged Phase 5H/5I mechanism. The actual Tauri/WebView2 app was exercised
against isolated roots through the normal offline Full Review action; the native
GUI Save As dialog was not automated. See
`CORE3B_CROSS_REVISION_IMPLEMENTATION.md`. Do not begin a later CORE slice
automatically.

**CORE 3B-R (2026-10-27) is implemented in source, committed locally in the Core
3B checkpoint and unreleased; it is accepted as part of the final Core 3B-P
independent acceptance.** It corrects the two independently confirmed
Core 3B identity defects without changing the comparator, drawing parser,
evidence store, provider/OCR path or Schema v18. Cross-revision admission now
requires the complete, non-placeholder, unambiguous **printed title-block**
drawing identifier on both pages; a filename-only identity and a persisted
competing-title-block ambiguity are refused even when the identity layer selected
a primary display number. Missing (`revision_pair_printed_identity_missing`) and
ambiguous (`revision_pair_printed_identity_ambiguous`) printed identities are
distinct persisted refusals, with a placeholder vocabulary available for an
already-admitted malformed value. Refusals never present a filename as a proven
base, preserve the exact page pair, create no finding, and make engineering
coverage partial; valid pairs elsewhere in the same run remain admitted. The
`revision_pair.identity_evidence` provenance records both page identities, both
printed/normalized title-block identifiers, filename context, agreement,
ambiguity evaluation, native/OCR identity origin and the admission reason, and is
swapped with the sides under comparator reorientation. Versions:
`CONTRACT_VERSION` 1.22.0, V1 native comparison 1.7.0, cross-revision adapter
1.1.0, PDF 1.5.3; `COVERAGE_VERSION` 1.6.0, dimension skill 1.7.0,
`INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged. The actual Tauri/WebView2
source app was exercised through the normal offline Full Review action against
isolated synthetic roots; filename-only and competing printed identities were
refused, the valid printed pair produced two advisory revision changes, equal
values produced none, and results/PDFs reported the same evidence. The native GUI
Save As dialog was not automated. See `CORE3BR_IDENTITY_CORRECTION.md` and
`snapshots/core3br/`. Do not begin a later CORE slice automatically.

**CORE 3B-F (2026-10-27) is implemented in source, committed locally in the Core
3B checkpoint and unreleased; it is accepted as part of the final Core 3B-P
independent acceptance.** It corrects the two confirmed Core 3B
blockers without a new comparator, provider, OCR engine, scheduler, schema or
finding pipeline. Cross-revision admission now consults the persisted identity
authority: OCR-only printed identity (`ocr_only_titleblock_identity` or
`titleblock_evidence_origin="ocr"`) is refused with
`revision_pair_printed_identity_ocr_supported`; a missing/unverified origin is
refused with `revision_pair_printed_identity_authority_unproven`; and revision
and project fields must each carry native per-field authority, otherwise
`revision_pair_evidence_authority_unproven`. The identity layer additively
 persists `evidence_json.titleblock_field_origins` from the existing field
 evidence origin; a legacy identity without it fails closed. Native/fused
 printed identity and native required fields remain admitted, and filename
 agreement is never corroboration. The desktop V1 visual step now asks the
 engine for the persisted `phase=full` visual run before forwarding `--resume`,
 so a comparison-only `v1_native_dimension_comparison` checkpoint creates a real
 new full pass instead of failing with `VisualRunNotFoundError`; genuine resume
 compatibility, `VisualRunNotFoundError`, V2 ledger semantics and the engine's
 fail-closed checks are unchanged. The project progress card shows the failed
 step and the Icelandic job error; technical detail remains in logs. Versions:
 `CONTRACT_VERSION` 1.23.0, V1 native comparison 1.8.0, cross-revision adapter
 1.2.0, PDF 1.5.4; `COVERAGE_VERSION` 1.6.0, dimension skill 1.7.0,
 `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged. Evidence: 39 Core 3B tests
 plus 2 resume-phase tests, full Python 2390/14 skipped, desktop contracts,
 Rust 171/1 ignored and packaging guards; actual Tauri/WebView2 source-app proof
 against isolated synthetic roots. **Disclosed verification incident:** the first
 V1 GUI resume used the configured DeepSeek provider with synthetic PDFs only
 (8 HTTP 200 responses) in the isolated root; it is excluded from the no-network
 claim. A later null-provider attempt was refused locally with no HTTP and failed
 honestly in the UI. The clean visible-UI resume proof used the existing DEV-only
 `BIM_TEST_VISUAL_FIXTURE` scripted provider (`is_live=False`). See
`CORE3BF_IDENTITY_AND_RESUME_CORRECTION.md` and `snapshots/core3bf/`. Do not
begin a later CORE slice automatically.

**CORE 3B-P (2026-10-27) is implemented in source, committed locally in the Core
3B checkpoint and unreleased; it is accepted by the final Core 3B-P independent
acceptance.** It corrects the confirmed Core 3B PDF truth
blocker in both report kinds without changing the comparator, revision identity
admission, OCR identity authority, scheduling, resume, provider routing,
authorization, schema or finding persistence. The review contract now exposes
`analysis_mode.v1` (latest `phase=full` status, task/page counts, failure
reasons and per-run provider accounting from `visual_model_responses`) and a
top-level `provider_accounting`; a recorded failed/incomplete full visual pass
forces `analysis_coverage.engineering_rules=partial`, adds
`visual_pass_complete`/`visual_pass_limitations`, and can no longer be reported
as `Lokið` + `Full verkfræðileg þekja`. The PDFs and the Results status helper
distinguish configured / attempted / used / scripted / offline / unknown provider
states; eight confirmed DeepSeek HTTP 200 responses are disclosed as external
activity, a local refusal is not an external response, and a configured provider
name is never proof of use. Detection findings and accepted reviews are preserved.
Versions: `CONTRACT_VERSION` **1.24.0**, PDF report **1.5.5**; V1 native
comparison 1.8.0, cross-revision adapter 1.2.0, dimension skill 1.7.0,
`COVERAGE_VERSION` 1.6.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged.
Evidence: `tests/test_core3bp_pdf_truth.py` (17 tests), neighboring report/contract
suites, full Python 2406/14 skipped, desktop typecheck/status tests, Rust 171/1
ignored, packaging guards and rendered production PDFs from copied isolated Core
3BF evidence. No provider request, installer, release or push. See
`CORE3BP_PDF_TRUTH_CORRECTION.md`. Do not begin a later CORE slice automatically.

**INSTALLER PHASE 1 (2026-10-27) is implemented in source, uncommitted and
unreleased; it is not independently reviewed.** It adds the explicit
`build_release.ps1 -QualificationOcr` and `-FreezeOnly` packaging path: a normal
freeze stays native-only, while an explicit OCR qualification freeze requires an
exact `requirements-ocr.txt` environment, collects RapidOCR/ONNX Runtime CPU,
OpenCV, Pillow and the verified three-model bundle, and writes the
`QUALIFICATION_AUTHORIZED` marker only into the staged engine. The spec refuses
dependency drift, missing/hash-mismatched models, missing licence/notice and a
source-tree marker. The frozen engine was exercised with authorized models for
genuine local OCR inference (synthetic scanned value `550`, confidence 0.99999),
V1/V2, both PDFs, and missing-marker/missing-model/corrupt-model fail-closed
paths; a final reproducibility check produced identical engine freeze trees and
`bim_bridge.exe` SHA-256 with `SOURCE_DATE_EPOCH`/`PYTHONHASHSEED=0`. No
installer, installation, release, tag, push, schema change or installed-data
change was made; no Tauri/Rust code changed. See
`INSTALLER_PHASE1_FROZEN_OCR_QUALIFICATION.md` and
`snapshots/installer_phase1/qualification-2026-10-27.json`. Phase 2 may begin
only as read-only planning after independent adversarial review and separate
authorization.

**INSTALLER PHASE 1-R (2026-10-27) is implemented in source, uncommitted and
unreleased; it is not independently reviewed.** It corrects the two confirmed
Phase 1 defects. The frozen OCR qualification gate no longer accepts a file by
name: it validates the marker schema/version/build switch, binds it to the
approved model identities and composite digest in a source-controlled compiled
approval record (`bim_engine/ocr_model_approval.py`), verifies the actual model
bytes, licence/notice, exact resource allowlist and the staged
`bim_bridge.exe` digest, and refuses empty, malformed, forged, substituted,
extra-resource and symlink/junction payloads. A failed validation leaves OCR
unavailable, records an explicit coverage limitation and keeps native analysis
valid; it never falls back to a provider. Native-only freezes now exclude the
OCR packages/data explicitly in the spec and are re-checked after staging, so a
build from the OCR-enabled environment is native-only. Python 3.12.10/PyInstaller
6.22.3 are asserted for every freeze; an OCR freeze also asserts
hooks-contrib 2026.9 and is restricted to the qualification channel. Same-
toolchain repeated OCR freezes produced identical pre-marker freeze trees and
`bim_bridge.exe` SHA-256. The authorized frozen engine still performs real local
OCR (`550`, confidence 0.99999), preserves native/Core 3A/Core 3B comparisons and
both PDFs, and completed V2 offline with zero provider requests and zero canary
connections. No installer, installation, release, tag, push, schema change or
installed-data change was made; no Tauri/Rust code changed. See
`INSTALLER_PHASE1R_AUTHORIZATION_AND_ISOLATION_CORRECTION.md` and
`snapshots/installer_phase1r/`. Phase 2 may begin only as read-only planning
after independent adversarial acceptance of this correction and separate
authorization.

**INSTALLER PHASE 1-S (2026-10-27) is implemented in source, uncommitted and
unreleased; it is not independently reviewed.** It closes the remaining Phase 1
blocker: a qualified frozen engine validated the bundled approved OCR payload but
could load an alternate `--ocr-model-dir` and verify it only against its own
editable manifest. A frozen build now resolves the model directory through the
qualification authority and loads the bundled approved directory itself; an
explicit override is accepted only if it is an absolute canonical path with no
`..`/symlink/junction component that resolves to exactly that directory, and is
otherwise refused before any OCR engine or inference (`model_dir_unapproved` or
`path_escape`). The loader independently refuses a non-bundled directory and
re-verifies the manifest/model identities against the compiled approval record
in `verify_models()`/`initialize()`/`doctor()`, closing the post-qualification
check-then-use gap. Source development keeps the explicit override. A refusal
records an explicit coverage limitation, persists no OCR run, preserves native
Core 3A/3B/V2 analysis and never falls back to a provider; an accepted run
persists the selected model directory, manifest id, composite digest, marker hash
and model keys as an `ocr_model_authority` event (no schema change). The frozen
matrix covers approved, alternate valid/self-consistent/invalid, same-bytes
unapproved, relative/traversal/junction/symlink, missing/corrupt bundled,
empty/forged marker, native-only override, repeated Full Review, Core 3A/3B and
offline V2; a local TCP canary accepted no connection. No installer,
installation, release, tag, push, schema change or installed-data change was
made; no Tauri/Rust code changed. See
`INSTALLER_PHASE1S_MODEL_DIRECTORY_CORRECTION.md` and
`snapshots/installer_phase1s/`. A later slice may begin only after focused
independent adversarial acceptance of this correction and separate
authorization.

**WP2A rotation-aware dimension geometry (2026-10-30) is implemented in source and
unreleased; it is not independently reviewed.** It removes the extractor's hard
skip for `/Rotate` pages. Native text and vector primitives are both preserved in
the unrotated CropBox frame; detectors classify displayed H/V orientation and
title-block/scale-bar layout through `PageCoordinateFrame`, while every persisted
coordinate and evidence anchor stays in the stored frame. The extractor version is
2.2.0; a legacy rotated page with no geometry row is re-queued and a rotated page
with no vector work records an explicit empty geometry row so it is not
re-extracted forever. The 4/44 `rotated_native` 17184 sheets now recover 15,487
native primitives and 447 located annotations (35 supported), with 0 S-mark
chains and 0 comparisons because those sheets carry no admitted subject binding.
The unrotated 44-sheet run still produces the 9 equal type-level comparisons. No
schema, comparator, provider, OCR-model, installer, release or installed-data
change. See `WP2A_ROTATION_GEOMETRY_RESULT.md`.

**WP2B non-grid element binding (2026-10-30) is implemented in source and
unreleased; it is not independently reviewed.** It adds exactly one bounded
V1 general-annotation subject class beyond the printed-mark rule: a printed
structural-profile designation (`HEB160`) that runs parallel to the long side of
an already admitted elongated (aspect ≥ 3) member footprint, touches that side,
lies wholly inside the member's long extent, and labels a dimension that
measures the member's short/transverse side. The label must be native text and
the only designation in that band; two different designations are an explicit
`ambiguous` refusal, never a nearest-wins choice. The subject is type-level
(`identity_scope = type_level_member_profile`) with the distinct property
`member_transverse_extent`, so it can never mix with `marked_element_extent` or
`cross_section_width`, and the comparison remains advisory. A profile printed
inside a bay, opening or the measured member, a length/span dimension, a
material/clear note (`PL.5`, `Ljósmál`), a nested column inside a marked pad,
and an OCR-only label are all refused. Real 17184 evidence: 20 admitted
observations on `C50.137`/`C50.138`, 15 real profile-in-bay/opening refusals,
one new equal comparison (`TYPELEVEL:HEB160`, 190 = 190) and no new finding;
the nine prior `U1`/`U2` comparisons and 44/44 identities are unchanged.
Versions: `DIMENSION_ANNOTATION_VERSION` 2.5.0,
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.11.0, `CONTRACT_VERSION` 1.27.0. No
schema/migration, comparator, evidence-store, provider, OCR-model, scheduler,
bridge/installer, release or installed-data change. See
`WP2B_NON_GRID_BINDING_RESULT.md`. Do not begin a later WP2 slice
automatically.

**WP4A controlled local VLM integration (2026-10-31) is implemented in source and
unreleased; it is not packaged and not independently reviewed.** It adds a
loopback-only llama.cpp provider (`local_vlm.py`) implementing the existing
`VisualModelProvider` contract (`is_local=True`, `is_live=False`,
`requires_authorization=False`) with manifest-bound model/mmproj/runtime SHA-256
verification, explicit timeouts, cancellation and a `finally` shutdown. It adds a
bounded advisory pass (`vlm_assist.py`) that only asks about persisted
ambiguous/refused dimension→subject associations with ≥2 printed candidate
identifiers and verified source bytes. The candidate allowlist is computed by the
engine; responses are strictly parsed (unknown candidate, contradictory
abstention, out-of-range confidence and explanation/selection contradictions are
refused). Every proposal is recorded as
`VISUAL CANDIDATE — NOT ENGINEERING VERIFIED` and can never create a binding, a
comparison or a finding. Content-addressed reports make an unchanged repeat a
zero-inference cache hit. Real inference on the six-sheet WP3 evidence: 6 planned,
6 calls, 4 advisory candidates, 2 refused as self-contradictory, 0 admitted
bindings/comparisons/findings. `CONTRACT_VERSION` is 1.28.0 (read-only
`local_vlm` projection); `INDEX_RULE_VERSION` 2.7.0, schema v18 and the Phase 5H
`constants.py` hash are unchanged. No installer, model packaging, installed-data,
V2 provider-path or desktop-shell activation is included; the shell does not yet
forward `--local-vlm`. See
`WP4A_CONTROLLED_LOCAL_VLM_INTEGRATION_RESULT.md` and `snapshots/wp4a/`. Do not
package weights or begin a later WP4 slice automatically.

**WP4B evidence-completable VLM assistance (2026-10-31) is implemented in source,
unreleased, and not independently reviewed.** It explains why the WP4A pass
produced zero engineering value: every eligible visual question was an
ambiguous/refused *dimension-line/scale* annotation, so no existing deterministic
verifier could accept a subject choice, and many candidate identifiers were
printed grid-axis bubbles rather than element marks. Two bounded changes were
made. (1) The element-mark subject rule is now footprint-relative: a native mark
printed inside an admitted closed footprint is accepted when it lies within the
near-edge band of the footprint on the side facing the dimension line, instead of
only within a fixed 30 pt distance from the line. On the 44-sheet collection this
recovers 8 real `U2`/1500 pad bindings (the pad pattern was visually checked on
rendered crops) and produces 3 new
equal type-level `U2` vertical comparisons; the roofline/bay profile negatives and
the nested-pad 400 dimensions remain refused. `DIMENSION_ANNOTATION_VERSION` is
2.6.0, `NATIVE_DIMENSION_COMPARISON_VERSION` 1.12.0, `CONTRACT_VERSION` 1.29.0.
(2) Visual-task selection is now benefit-aware and deterministic
(`VLM_ASSIST_VERSION`/`RULE_VERSION` 1.1.0): each question is classified as having
a deterministic admission path or as advisory-only, then scored on observable
evidence (partial measurement, candidate count, stable element identities,
termination geometry, an already-admitted subject) and ordered; the model never
supplies priority. On both corpora every eligible question remains advisory-only,
so VLM-assisted engineering value is still unproven; the 44-sheet after pass made
10 calls, produced 8 advisory candidates and 2 refusals, and admitted 0. No
schema, `INDEX_RULE_VERSION` (2.7.0), comparator, provider, OCR model, installer
or installed-data change. See
`WP4B_EVIDENCE_COMPLETABLE_VLM_RESULT.md` and `snapshots/wp4b/`. Do not begin a
later WP4 slice, package weights or disable the legacy provider code automatically.

**WP5 visual understanding and evidence recovery (2026-10-31) is a read-only
investigation; no production source changed, and it is not independently
reviewed.** It re-ran the 44-sheet native collection (44/44 identities, 2,983
annotations, 55 subject associations, 13 equal comparisons, 1 deterministic
finding) and classified the real recovery opportunities. Parallel same-chain
dimension lines (39 ambiguous annotations) share measured boundaries, so choosing
one adds no evidence; widening the local line window from 2.4 to 12 × text size
recovered 133 annotation supports and 2 marks but **zero** comparisons and was
reverted. The one bounded Class B experiment — a local Qwen3-VL-2B selecting one
of six application-supplied dimension-line regions and the existing
scale/termination check verifying it — admitted nothing: the model chose a
different candidate than the engine's supported line in 6/6 crops, and 2/6
choices were scale-disagreeing lines that the deterministic check rejects. The
image-only/mixed corpus produces OCR annotations but no native geometry/scale and
therefore no engineering comparison. Full Python suite 2,564 passed / 19 skipped.
No schema, version, comparator, provider, OCR-model, installer or installed-data
change. See `WP5_VISUAL_EVIDENCE_RECOVERY_RESULT.md` and `snapshots/wp5/`. Do not
expand the VLM's role, package weights or begin another WP5 slice automatically;
the next deterministic work is the candidate-vocabulary classifier.

**WP6 engineering coverage and grounded review intelligence (2026-10-31) is
implemented in source, unreleased, not pushed and not independently reviewed.**
WP6A re-ran the image-only and mixed 17184 collections with the existing local
OCR and confirmed the limitation is not a software defect: OCR recognizes printed
values but neither raster dimension-line/termination geometry nor an authoritative
scale or subject binding exists, so every OCR-only annotation remains `observed`
and no scanned comparison is admitted. The mixed case has native title-block
geometry but no shared-subject pair. **No safe deterministic WP6A improvement was
identified and none was implemented**; the exact missing prerequisite is a
deterministic raster line/termination detector with independent scale evidence and
verified subject binding. WP6B adds a read-only, offline **Spyrja um yfirferðina**
assistant in Results: an explicit Icelandic intent contract
(`bim_engine/review_assistant.py`, `ASSISTANT_VERSION` 1.1.0) over the existing
`build_review_contract` projection, with authoritative counts, review-status and
coverage honesty, drawing/mark/finding ambiguity handling, stale-source warnings,
and evidence navigation through the existing review workspace and two-sided
comparison modal. It adds no second database, index, model, provider, network call,
OCR inference, schema change, installer or installed-data change.

The subsequent independent adversarial review of the uncommitted WP6 work found
20 high-confidence findings; all were corrected within the same architecture
(`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`, `snapshots/wp6cr/`). The
corrections: consistent drawing/mark scoping with refusal of unknown references;
engineering-coverage-aware overview/equality wording; exhaustive comparison-state
grouping with the shared presentation contract; correct VLM `model_calls`/
`visual_candidates` and not-applicable handling; open-only question counts;
kind-qualified duplicate finding ids; required/completed-aware OCR narration;
truthful why-not-compared across failed/native/cross-view/cross-revision work;
Results-aligned subject/linked drawing ownership and a reachable input-occurrence
fallback; per-finding review/source fingerprint invalidation of cached answers;
correct coverage-card metric labels and comparison total; complete Icelandic
status labels; a module-scoped capability probe (no 2-second process spawn); async
Tauri commands via `spawn_blocking`; one compact bounded answer payload; detached
renderer pruning; and an explicit unavailable state when the paired engine lacks
the assistant command. The actual Tauri/WebView2 app was exercised on isolated
roots (counts, scope, finding/comparison navigation, persisted accepted/rejected
decisions, stale-answer notice, 10 ms UI probe during an ask, one capability probe
and zero additional probes over 10 s idle, and an unsupported-engine wrapper).
No provider request occurred. Focused Python regression 326 passed (including 45
assistant tests); Rust 168 unit + 3 integration passed (1 ignored); desktop
contracts passed. The complete 227-file Python suite did not finish in the bounded
window (a first attempt stalled at ~2 %; a second unbuffered attempt reached ~55 %
and the Python process exited without a traceback); `workspace_paths.tests.ps1`
has one pre-existing environment failure for the mojibake sibling folder. See
`WP6_ENGINEERING_COVERAGE_AND_REVIEW_ASSISTANT_RESULT.md`,
`WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md`, `snapshots/wp6/` and
`snapshots/wp6cr/`. Do not treat WP6A as achieving scanned coverage, do not weaken
the verifier to raise comparison counts, and do not begin WP7 or raster CV
automatically.

**WP7-R release-blocker closure (2026-10-31) is implemented in source and
unreleased; it is not independently reviewed.** It corrects the WP7 defects
without changing engineering findings or comparison counts:

- The review assistant (`review_assistant.py`, `ASSISTANT_VERSION` 1.1.1) now
  refuses or clarifies an explicit short unknown element mark such as `U9`
  instead of silently dropping the mark scope and answering project-wide. Marks
  recorded only on findings are known identifiers; `V1`/`V2`/work-package tokens
  are not marks. No model, provider, network or OCR path was added.
- The installed engine directory is application-owned. Both installed channel
  configs apply `nsis/engine_upgrade_hooks.nsh`, whose pre-install hook removes
  only `$INSTDIR\engine`; the release config now sets
  `bundle.windows.allowDowngrades=false`. `build_release.ps1` refuses a generated
  installer that lost the hook, and `desktop/packaging/installer_hooks.tests.ps1`
  gates the static contract. User data under `%LOCALAPPDATA%` is never touched.
- `bim_review_engine/tools/run_suite_isolated.py` provides fresh-process
  per-file suite coverage. The unresolved long-single-process native access
  violation (`0xc0000005` in `python312.dll`) is **not fixed**; partitioned
  coverage must never be reported as a single-process full-suite pass.
- The WP2A real-collection test now reads `BIM_REAL_17184_ROOT`; no client
  directory path is stored in source.

See `WP7R_RELEASE_BLOCKER_CLOSURE_RESULT.md` and `snapshots/wp7r/`. Do not treat
this as release acceptance, do not distribute the qualification candidate, and
do not begin another work package automatically.

**WP8 offline Full Review activation (2026-10-31) is implemented in source and
unreleased; it is not independently reviewed.** It corrects the installed
qualification capability gate that reported `v2Available=false`: the local V2
engineering runtime is now also enabled for the isolated `installed-dev`
distribution, confined to the exact shell-resolved
`BIM_V2_QUALIFICATION_ROOT`, with live consent refused. The release production
root and the portable DEV opt-in are unchanged. A real installed qualification
candidate completed the 44-sheet offline Full Review through the Tauri/WebView2
UI (44/44 pages, 2,983 annotations, 13 equal comparisons, 0 different, 1
deterministic inquiry, 4 OCR pages, 43 open conditional items, 0 provider
requests), and image-only/mixed corpora completed with explicit limitations.
Durable V2 stop + resume was verified through the installed UI after an engine
stop; a UI Stop click during the short visual pass was not captured and remains
NOT VERIFIED. The unresolved long-lived CPython access violation is unchanged.
See `WP8_OFFLINE_FULL_REVIEW_RELEASE_ACCEPTANCE_RESULT.md` and `snapshots/wp8/`.
Do not distribute, install over 0.8.3, push or begin a later work package
automatically.

**WP8-R runtime reliability, OCR performance and candidate qualification
(2026-10-31) is implemented in source and unreleased; it is not independently
reviewed.** Source checkpoint `ad8ead8fda19a23121d175c001a19c3afc1388df`;
record `WP8R_RUNTIME_RELIABILITY_AND_OCR_QUALIFICATION_RESULT.md`,
`snapshots/wp8r/`. It adds a durable extraction-worker lease and a narrow
`run-recover` bridge/shell reconciliation: a killed worker becomes
`stopped`/`interrupted`/`partial`, a live worker is never stolen, `completed_at`
is cleared, and pages, findings, comparisons and accepted review are preserved.
The shell calls it after every terminal job outcome; project selection runs the
startup `probe`. It adds `Config.ocr_page_time_budget_s` (default 300 s) with
truthful partial OCR coverage and a Results performance note; 150 dpi, a
per-page orientation hint and extra ONNX threads were measured and rejected
because they lose or change recognised text or are not repeatable. It adds
`desktop/packaging/save_as_guard.ps1` and its test so an isolated Save As
harness fails closed outside the disposable root. `CONTRACT_VERSION` is 1.30.0;
schema v18, `INDEX_RULE_VERSION` 2.6.0, the comparator, provider, OCR model and
installed data are unchanged. The clean 0.5.3 qualification candidate
(installer SHA-256 `F8040E…`) was installed in an isolated root and completed
the real 44-sheet installed Full Review (44/44 identities, 2,983 native
annotations, 13 equal comparisons, 1 deterministic finding, 0 VLM) with results,
evidence navigation, an accepted reviewer decision, the offline grounded
assistant, UI Stop/resume, and an app-restart reconciliation. Image-only and
mixed reviews completed at the installed-engine boundary with explicit
limitations. **Native Save As and a mid-pass V2 UI Stop are NOT VERIFIED** on
this exact candidate; the historical `0xc0000005` root cause is unknown and is
contained, not fixed. Final verdict **B**. Do not distribute, install over
0.8.3, push or begin a later work package automatically.

**WP9 controlled user acceptance (2026-10-31) is a read-only acceptance record;
no production source changed.** It re-verified the exact WP8-R candidate hashes
and reproduced the 44-sheet installed figures (44/44 identities, 2,983 native
annotations, 13 equal comparisons, 1 finding, 4/4 OCR pages, 0 provider/VLM),
the grounded assistant on ten question families, and accept/reject/restore at
the append-only review contract level. Native Save As to an approved disposable
destination is **NOT VERIFIED** (one native save wrote a test report into the OS
default folder; the artifact was removed). During acceptance, Microsoft Defender
quarantined the unsigned engine (`Trojan:Win32/Bearfoos.A!ml`, engine SHA-256
`87ACC4D…`) and blocked a clean reinstall from being read or executed, making the
product unusable on the tested managed Windows 11 host. Focused Python 251
passed, Rust 173 passed (1 ignored), desktop and packaging contracts passed; the
single-process full Python suite was not run. **Final verdict C — NO-GO** until
the binaries are signed, the false positive is corrected or an approved
enterprise allowlist is in place, and a new release-channel version greater than
0.8.3 repeats the installed acceptance including native Save As and stop/resume.
See `WP9_CONTROLLED_USER_ACCEPTANCE_RESULT.md` and `snapshots/wp9/`. Do not
install over 0.8.3, distribute or push.

**WP9-R Defender detection investigation and packaging review (2026-11-01) is a
read-only investigation; no production source changed.** It establishes that the
WP9 block is a Defender Antivirus malware classification
(`Trojan:Win32/Bearfoos.A!ml`, threat 2147731250) of the frozen engine
`engine/bim_bridge.exe` (SHA-256 `87ACC4D…`) alone — not SmartScreen, not Smart
App Control (off), and not a WDAC user-mode policy. Four real-time detections
followed the same bytes through a reinstall, a hash read and an out-of-`%TEMP%`
extraction; `DidThreatExecute` is false and no scan (1006/1007) was involved. The
event-2010 "cloud protection" reading in `snapshots/wp9/defender-quarantine.json`
is corrected: 2010 is a security-intelligence update. The frozen engine's
executable code (`.text`/`.data`/`.pdata`) is byte-identical to the stock
PyInstaller 6.22.3 bootloader; 67 native binaries are all attributable to CPython,
Microsoft or declared PyPI packages, the three OCR models hash-match, and no
persistence, script, extra executable or unexpected network path exists. Under
current intelligence the stock bootloader, the unsigned shell and four earlier
engines (including OCR-bundled builds) scan clean, so the verdict is specific to
this build. An incorrect classification is the leading but **unproven**
hypothesis; a rebuild cannot help because the freeze is reproducible to the same
bytes. Microsoft submission is prepared but **not made** (no transmission
authorization) and no determination exists; no code-signing certificate (nothing
with the Code Signing EKU in either certificate store) and no signing step or
Tauri signing configuration exists, and signing would not by itself clear a
malware verdict.
Verdict **B — INVESTIGATION COMPLETE; VENDOR OR SECURITY APPROVAL PENDING**. Do
not install the blocked build, do not add exclusions or allowlists, do not
repack/rename the engine, and do not treat a clean scan of a different hash as
safety. See `WP9R_DEFENDER_SECURITY_AND_PACKAGING_RESULT.md` and
`snapshots/wp9r/`.

**CORE-Q1 real engineering detection and coverage improvement (2026-11-01) is
implemented in source, committed locally (1c1f8f5), unreleased and not
independently reviewed.** It makes exactly one bounded production correction and adds one
companion subject-property correction, with no schema, comparator, provider, OCR
model, VLM, desktop, installer or installed-data change. A general printed
dimension is now measured between the real termination geometry the producer
already locates, instead of the dimension-line stroke endpoints that the reference
producer runs on past both extension lines. The correction applies only when the
stroke span disagrees with the declared scale, only when the termination span
reproduces the printed value under the same 2 % tolerance, and never wider than
the stroke span; the basis and the replaced stroke span are persisted.
`DIMENSION_ANNOTATION_VERSION` 2.6.0 → 2.7.0 and `INDEX_RULE_VERSION` 2.7.0 →
2.7.1, so existing indexes re-queue. A section/detail view headed by an element
mark now projects `view_overall_extent`, never `marked_element_extent`, so a view's
overall extent can never be compared with a pad's footprint extent. Reference
collection (44 sheets): supported annotations 943 → 1 602, ambiguous 1 650 → 997,
734 recorded corrections (714 supported, all boundaries exactly the recorded
terminations, max relative span error 1.97 %), **comparison outcome unchanged**
(13 equal, 0 different, 1 inquiry, no refusals). Nine synthetic ground-truth cases
through the production bridge: 8/9 → 9/9; the added case is a genuine 100 mm
conflict drawn with the production drafting overshoot that previously produced no
comparison at all. Subject association is now the binding constraint (1 549
supported annotations without a subject, 1 369 of them with no closed footprint at
all). Full isolated Python suite 2 638 passed / 4 skipped with two pre-existing
unrelated failures; the single-process suite was not run; the blocked WP9-R
binary was not executed. See `CORE_Q1_ENGINEERING_DETECTION_QUALITY_RESULT.md` and
`snapshots/core_q1/`. Do not treat a synthetic discrepancy as real-project
detection performance, and do not begin the recommended next slice automatically.

**CORE-Q2 engineering subject association and evidence recovery (2026-11-01) is
implemented in source, committed locally (60aa05a), unreleased, not pushed and not
independently reviewed.** It adds exactly one bounded fail-closed correction: a
measured closed footprint that admits more than one *different* printed element
mark no longer promotes the label nearest the dimension line to a subject; it
records an explicit `mark_refusal` and leaves the annotation unassociated, exactly
as the member-profile rule already refuses two different designations. Containment,
the near-edge/line band, the measured-span bound, footprint construction, scale
rules, the comparator, coverage, PDF, UI, schema v18, providers, OCR and VLM are
unchanged. `DIMENSION_ANNOTATION_VERSION` 2.7.0 → 2.8.0 and `INDEX_RULE_VERSION`
2.7.1 → 2.7.2, so existing indexes re-queue; the mutable Phase 5H/5I registry was
re-baselined through the logged mechanism. The 1 549 unassociated supported
annotations were classified exactly (replay reproduces all 2 983 rows with zero
mismatches): 1 345 no closed subject geometry, 74 mark absent from eligible
evidence, 31 different object/property, 18 ambiguous refusal, 81 unproven, and **0**
where an extracted mark was incorrectly rejected. The CORE-Q1 “126 + 54” split was
re-derived: all 54 candidate rows were non-mark text or profile designations, so no
association was recoverable without weakening containment. 55 crops were rendered
from the real PDFs (13 visually inspected); adversarially, the baseline claimed
`TYPELEVEL:U1` from two competing marks in one footprint and the correction now
refuses it, while the reference collection is row-identical (53 subjects, 13 equal
comparisons, 0 findings, 0 row differences). Full isolated Python suite 2 679
passed / 4 skipped with the one pre-existing `run_liveness.py: socket` audit
failure; the single-process suite was not run and the blocked WP9-R binary was not
executed. Two residual, uncorrected findings are recorded for separate slices: the
V-family view label is still admissible as a plan mark, and
`SpatialIndex.rectangles_with_axis_bounds` can lose a real footprint side to its
per-boundary `[:12]` candidate window (15 reference rows, none with a mark). See
`CORE_Q2_SUBJECT_ASSOCIATION_QUALITY_RESULT.md` and `snapshots/core_q2/`. Do not
begin the recommended next slice automatically.

**CORE-Q3 contextual view-label classification (2026-11-01) is implemented in
source, committed locally in the CORE-Q3 checkpoint, unreleased, not pushed and
not independently reviewed.** It adds exactly one bounded semantic-eligibility
correction: a printed single-letter V identifier that is structurally part of a
recognised view heading (a view-kind word from the existing vocabulary, including
the Icelandic elevation words `ÁSÝND`/`ASYND`, plus a local scale declaration on
the same title line or column) is a view label, not an engineering element mark.
A V identifier elsewhere on the sheet, or near but not structurally part of a
title, keeps its existing element-mark eligibility; an attached view word without
a local scale is an explicit unresolved refusal rather than an element identity.
The spelling alone is never a rejection rule, and the existing `U`/`K` element
path is unchanged. Containment, the near-edge/line band, the competing-mark
refusal, property semantics, comparison admission, revision identity, human
review and schema v18 are unchanged. `DIMENSION_ANNOTATION_VERSION` 2.8.0 → 2.9.0
and `INDEX_RULE_VERSION` 2.7.2 → 2.7.3, so existing indexes re-queue; the mutable
Phase 5H/5I registry was re-baselined through the logged mechanism. The
engineering-realistic fixture set (10 production scenes, 19 tests) reproduces the
pre-change `TYPELEVEL:V1` admission and removes it while preserving the four
legitimate V-element associations and the non-V controls. The 44-sheet reference
run is **row-identical**: 2 983 annotations, 1 602 supported, 53 subjects, 13
equal comparisons, 0 different, 0 findings, 0 row differences. The V labels on
that collection are outside every footprint, so the real data proves zero
regression but does not exercise the inner-footprint case. No schema, comparator,
provider, OCR-model, VLM, desktop, installer or installed-data change. See
`CORE_Q3_VIEW_LABEL_CLASSIFICATION_RESULT.md` and `snapshots/core_q3/`. Do not
begin CORE-Q4 automatically.

**CORE-Q4 deterministic footprint-side recovery (2026-11-01) is implemented in
source, locally checkpointed (implementation commit `287d297`), unreleased, not
pushed and not independently reviewed.** It adds exactly one bounded geometry-candidate correction:
`SpatialIndex.rectangles_with_axis_bounds` no longer keeps only the first 12
perpendicular strokes per measured boundary in storage order. A hatched section
could put many short strokes at a real footprint side's coordinate and hide the
side before any four-side validation ran. Candidate selection is now geometric:
only perpendicular strokes that reach a real closing stroke spanning the measured
width are retained, and the candidate coordinate is that drawn closing stroke,
not a raw endpoint within the one-point edge tolerance. Every retained closure is
still validated by the unchanged `rectangle_at`; containment, scale, competing
mark (CORE-Q2), view-label (CORE-Q3), property and comparison rules are
unchanged. Sub-stroke variants of one footprint are collapsed with the existing
`_dedupe_rectangles` rule. `SPATIAL_GEOMETRY_VERSION` 2.0.0 → 2.1.0,
`DIMENSION_ANNOTATION_VERSION` 2.9.0 → 2.10.0, `INDEX_RULE_VERSION` 2.7.3 →
2.7.4, so existing indexes re-queue; the mutable Phase 5H/5I registry was
re-baselined through the logged mechanism. Evidence: 14 of the 15 CORE-Q2
candidate-window rows now reconstruct and are re-verified by `rectangle_at`, all
remain unassociated, and the 15th is a tolerance-blended endpoint artefact that
is deliberately not manufactured. The 44-sheet reference run keeps 2 983
annotations, 1 602 supported, 13 equal comparisons, 0 different, 0 findings and
32 unchanged printed-mark subjects; 49 rows change geometry state (13 recovered,
2 recovered as ambiguous, 17 false sub-stroke ambiguities resolved, 15 bounds
refined, 2 member-profile subjects gained from deduplicating sub-stroke variants,
0 subjects lost). New adversarial gate: 12 real-PDF scenes / 16 tests, including
storage-order pair, >12 hatch strokes, dense geometry, ambiguous pairs and open
geometry. Focused Python 274 passed; Phase 5H/5I 39 passed; isolated full suite
2 677 passed / 9 skipped with the one pre-existing `run_liveness.py: socket`
audit failure; the single-process suite was not run; the Defender-flagged WP9-R
binary was not executed. No schema, comparator, contract, provider, OCR-model,
VLM, desktop, installer or installed-data change. See
`CORE_Q4_FOOTPRINT_SIDE_RECOVERY_RESULT.md` and `snapshots/core_q4/`. Do not
begin a later CORE slice automatically.

**CORE-Q5 printed view-reference subject-binding scope (2026-11-01) is
implemented in source, unreleased, not pushed and not independently reviewed.**
It adds exactly one bounded admission correction: for two pages with different
printed title-block identifiers whose only graph relation is printed drawing
callouts, the existing V1 page-pair path now requires an admitted callout to
resolve to exactly one target view and both the source and target readings to
belong to the referenced views before it may bind the same value-independent
`(explicit printed element mark, property, direction)` subject. An ambiguous,
refused or unresolved callout, or a reading outside the referenced view, refuses
the subject comparison with a persisted reason instead of falling back to the
whole page. A pair joined by an explicit drawing mention or the shared
section/detail context keeps that established admission; a same-printed-base
revision pair remains owned by CORE 3B. The existing comparator, evidence store,
`view_references` projection (still no comparison writer), schema, provider, OCR
model, VLM, scheduler, desktop shell, installer and installed data are unchanged.
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.12.0 → 1.13.0,
`VIEW_REFERENCE_BINDING_VERSION` 1.0.0, `CONTRACT_VERSION` 1.30.0 → 1.31.0.
Evidence: 12 synthetic production-pipeline scenes (materialised PDFs) covering
equal/different same-subject, two subjects in one referenced view, no shared
subject, ambiguous target view, missing target drawing, incompatible properties,
revision relationship, equal values on different subjects, OCR-only reference,
repeated target identifier and a target view with a conflicting subject. Before:
5 admitted, 2 incorrect bindings and 2 false discrepancies; after: 3 admitted,
0 incorrect, 2 true discrepancies, 1 equality and 9 correct refusals. The real
44-sheet reference run is row-identical (2 983 annotations, 1 602 supported,
55 subjects, 13 equal comparisons, 0 different, 0 findings); its 13 admitted
printed view links still have no independently admitted target subject, so the
new constraint is correctly `not_applicable` there. I have not independently
reviewed or certified this slice. See
`CORE_Q5_CROSS_DRAWING_SUBJECT_BINDING_RESULT.md` and `snapshots/core_q5/`. Do
not begin a later CORE slice automatically.

**CORE-Q6 view-reference projection consistency (2026-11-01) is implemented in
source, committed locally (implementation commit `b39dab1`), unreleased, not
pushed and not independently reviewed.** It makes exactly one bounded read-only correction to
`bim_engine/view_references.py` and adds no comparison admission rule,
comparator, subject heuristic, schema, provider, OCR/model, VLM, scheduler,
desktop, installer or installed-data change. The projection now consumes the
same already-admitted native general-annotation subjects the native comparator
consumes (`skill_dimension.general_annotation_dimensions`), respects each
subject's persisted `view_key`, and identifies it with the comparator's
value-independent `(normalised element identifier, property, direction)`
identity (`profiles.norm_identifier`, matching `dimension_subject`). The legacy
printed-note subject signature no longer contains the compared numeric value.
Candidates are exposed only as read-only evidence: `native_subject_status` is
`reference_resolved` / `subject_candidate` / `subject_candidate_match` /
`insufficient_evidence`, with per-side value/unit/view/annotation provenance and
`native_subject_authority="projection_candidate_not_admitted"`;
`comparison_admitted` and `comparison_record_written` stay false, and the
projection never writes `visual_comparisons` or `visual_findings`. Subject
binding admission (`subject_binding_admitted`) and comparison admission
(`comparison_admitted`) remain the native comparison report's authority.
`NATIVE_SUBJECT_EVIDENCE_VERSION` and
`VALUE_INDEPENDENT_SUBJECT_IDENTITY_VERSION` are 1.0.0;
`NATIVE_DIMENSION_COMPARISON_VERSION` stays 1.13.0,
`VIEW_REFERENCE_BINDING_VERSION` 1.0.0, `CONTRACT_VERSION` 1.31.0,
`VIEW_REFERENCE_VERSION` `view-reference/1.1.0`, `INDEX_RULE_VERSION` 2.7.4,
schema 18. On the real 44-sheet reference run the native result is unchanged
(2 983 annotations, 1 602 supported, 55 subjects, 13 equal comparisons, 0
different, 0 findings); the projection now represents the 55 admitted native
subjects (21 observations in 3 admitted source views, 1 distinct identity) as
candidates with 0 matches in the admitted target views. The independent-relation
audit (printed body mention, production pipeline) found no false subject binding
or false discrepancy: the mention/shared-section exemption is page-level
relationship evidence only, and every resulting comparison remains
`scope=type_level`, `deterministic_native_advisory` and view/instance-free. Two
documented limitations remain: a body mention bypasses the callout view
restriction, and the comparison payload's `source_view_key`/`target_view_key`
name the observation's own view even when `cross_view` is null. The isolated
Python suite recorded 2 697 passed / 9 skipped with two pre-existing unrelated
failures (`run_liveness.py: socket`; a stale CORE-Q5 `CONTRACT_VERSION` test
expectation). See `CORE_Q6_VIEW_REFERENCE_PROJECTION_RESULT.md` and
`snapshots/core_q6/`.

**CORE-Q7 comparison relationship semantics (2026-11-01) is implemented in
source, committed locally (`1c99a91`), unreleased, not pushed and not
independently reviewed.** It makes
exactly one bounded evidence-truth correction: a comparison's persisted
`source_view_key`/`target_view_key` now mean a *validated view relationship*
only (a same-sheet CORE 3A cross-view pair or an admitted CORE-Q5 printed view
reference), while each reading's own view is recorded separately as
`source_observation_view_key`/`target_observation_view_key`. The old payload used
the relationship names for observation location even when `scope=type_level`,
`relationship` was a page-level mention/shared-section relation and `cross_view`
was null; on the real 44-sheet set all 13 comparisons had that shape. The review
contract now projects `scope`, `correspondence_basis`, `relationship`, the
validated relationship view keys, the observation view keys and
`view_relationship_established`, and normalizes legacy rows on read without
rewriting them. Comparison identity, admission, values, findings, human review,
comparator, schema v18, `INDEX_RULE_VERSION` 2.7.4 and
`VIEW_REFERENCE_BINDING_VERSION` 1.0.0 are unchanged. Versions:
`NATIVE_DIMENSION_COMPARISON_VERSION` 1.14.0, `CONTRACT_VERSION` 1.32.0. The real
44-sheet regression is unchanged (2 983 annotations, 1 602 supported, 13 current
equal type-level comparisons, 0 different, 0 dimension findings; all 13
comparison keys and engineering fields identical), and both PDFs plus the
grounded assistant make no cross-view claim. See
`CORE_Q7_COMPARISON_RELATIONSHIP_TRUTH_RESULT.md` and `snapshots/core_q7/`. Do not
begin a later CORE slice automatically.
**CORE-Q10 canonical grid-axis geometry and classification (2026-11-02) is
implemented in source, committed locally (`cc0ecb8`), unreleased, not pushed and
not independently reviewed.** It adds one read-only production capability
(`bim_engine/grid_axes.py`, `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0) and the
additive canonical axis identity parser `canonical_axis_label` in
`v2_element_binding` (single letters, single digits and multi-character
`A8`/`A10`/`AB12`). The V2 declaration parser and all comparison admission are
deliberately unchanged. A grid span is confirmed only from two distinct printed
axes, two native grid lines, a dimension line crossing both, a declared mm scale
and a grid-line separation matching the printed value within 0.1 %; the line
coordinate, not the text-bbox centre, is authoritative, and the longest stroke in
a collinear cluster wins. Shorter same-pair readings are
`inset_or_face_dimension`; longer ones are `insufficient_scale_evidence`;
duplicate labels, missing/competing lines, non-crossing dimensions and
nearest-level ties are refused. The grid system is page-scoped
(`cross_page_identity=not_established`). No `visual_comparison`, `visual_finding`,
subject identity or review row is written; every result carries
`authority=read_only_classification_not_admitted`. On a fresh 44-sheet native run
the baseline is unchanged (2 983 annotations, 1 602 supported, 55 subjects, 13
equal comparisons, 0 different, 0 findings); the four CORE-Q9 verified repeats
are confirmed and all seven different-value secondary/inset readings are refused.
24 synthetic production-pipeline cases and 522 related tests passed. See
`CORE_Q10_CANONICAL_GRID_GEOMETRY_RESULT.md` and `snapshots/core_q10/`. Do not
convert these classifications into comparisons or begin a later CORE slice
automatically.

**CORE-Q11 grid-axis engineering-review readiness (2026-11-02) is a read-only
evidence increment and is not independently reviewed; no production source,
schema, comparator, comparison admission, finding, Results UI, PDF report,
provider, OCR/VLM, installer or installed-data change was made.** It reproduces CORE-Q10 on a fresh 44-sheet
native run: 108 confirmed observations (98 primary and 10 chain-level duplicates;
98 unique primary axis pairs), 13 repeated families, 9 inset, 10 ambiguous
geometry, 8 ambiguous axis identity and 1 scale refusal. The package classifies
391 page-pair candidates: 7 relationships (4 on SHEET-010↔012 and 3 on
SHEET-011↔013) are `READY_FOR_ENGINEER_SIGNOFF`; 356 require more source
evidence; 28 are blocked because SHEET-016 carries an unresolved axis-identity
observation with no resolved pair; 10 historical CORE-Q9-selected rows remain
unconfirmed. Readiness is fail-closed: a relationship is READY only when an
independent inspection record matches the current source hash, render hash, ROI,
manual reading, confirmed annotation identity, declared scale and shared-context
relationship;
a missing or stale record yields no READY status for the affected relationship. No candidate is an admitted
comparison subject: cross-page grid identity is still `not_established` and no
engineer sign-off exists. An observed limitation remains: two SHEET-037 readings
fall just outside the 0.1 % value tolerance (0.146 % and 0.161 %) and are
classified as inset/scale-refused, so their status must be re-examined rather
than treated as a true inset. Results/PDF can carry the generic comparison shape
but lack a `grid_span_length` presentation label and a grid-axis evidence
projection; no schema change is needed. See
`CORE_Q11_GRID_AXIS_ENGINEERING_REVIEW_RESULT.md` and `snapshots/core_q11/`.
The reconciliation is reproducible from
`snapshots/core_q11/data/reconciliation-inputs.json` with
`snapshots/core_q11/tools/reconcile_runs.py`. Do not convert classifications into
comparisons automatically and do not begin CORE-Q12 automatically.

**CORE-Q12 / CORE-Q12R / CORE-Q12R2 cross-page grid-system correspondence
(2026-11-02; integrity correction 2026-11-03) is implemented in source,
unreleased, independently reviewed (uncommitted review: APPROVE, no findings) and
recorded in the local CORE-Q12 checkpoint; it is not an installed release.** It
adds one read-only production capability
(`bim_engine/grid_correspondence.py`, `GRID_CORRESPONDENCE_VERSION` 1.2.0) and no
schema, comparator, comparison admission, finding, subject identity, Results/PDF,
provider, OCR/VLM, scheduler, bridge/installer or installed-data change. It
reuses `classify_page_grid_axes`, `canonical_axis_label`, persisted drawing
identity/title-block authority, the reconciled cross-drawing graph and the
persisted `shared_section_reference_context` relationship payload. A page pair is
`CORRESPONDENCE_CONFIRMED_BY_SUPPORTED_EVIDENCE` only when both pages have one
contiguous shared axis interval of at least three canonical labels (two
independent spans), every shared span is a primary native
`grid_axis_span_confirmed` with agreeing printed value and the same declared
scale, scale-normalised spacings agree within 0.1 %, coordinate progression has
the same direction, neither page has a page-wide unresolved axis identity or a
competing family on the border, both pages have native text evidence, native
title-block identity, `agree`/`titleblock_only` printed identity agreement and
native origins for drawing number, project number and discipline, each page has
exactly one canonical project number equal to the relationship project, the
source identity is current, and an existing shared-section relationship
independently joins the pair. A native project *name* is never authority for a
fused/OCR project *number*; filename-only, OCR-only and fused identity are
refused. Matching labels/values alone, one span, a different scale cohort, a
weaker mention-only relationship, a missing project number or missing/unknown
identity authority is at most `CORRESPONDENCE_CANDIDATE_REQUIRES_REVIEW`; a
contradiction is `AMBIGUOUS_OR_COMPETING_GRID_SYSTEM` or `UNSUPPORTED`. On the
fresh 44-sheet run it evaluates 171 page pairs / 177 systems: 2 confirmed systems
(SHEET-010 / SHEET-012 with 4 spans and SHEET-011 / SHEET-013 with 3 spans), 101
candidate, 18 ambiguous (all involving SHEET-016 page-wide ambiguity) and 56
insufficient (partial overlapping axis intervals). It maps all 391 CORE-Q11
relationship candidates: 7 `READY_FOR_ENGINEER_SIGNOFF` -> confirmed, 356
`REQUIRES_MORE_SOURCE_EVIDENCE` -> candidate, 28
`AMBIGUOUS_OR_COMPETING_EVIDENCE` -> ambiguous; every non-ambiguous Q11 axis pair
is contained in the applicable Q12 shared interval. The package records native
authority and unresolved observations, distinguishes independent support from
consistency prerequisites, and verifies agreement with the preserved CORE-Q11
source-hash set; current on-disk source bytes were **not** verified
(`current_on_disk_source_verified: false`). A confirmed correspondence is **not**
engineering sign-off and does not authorize a comparison, finding, subject
identity or review decision; no such row was written. A shared-section
relationship must carry a genuine non-empty shared target page/identifier set
distinct from both compared pages; native field origin does not make a
placeholder/empty discipline or printed identifier authoritative; project,
discipline and drawing-identity equality witnesses are package-invariant
evidence, not an independent source re-read.
`GRID_CORRESPONDENCE_VERSION` is 1.2.0; `GRID_AXIS_CLASSIFICATION_VERSION` 1.0.0,
`INDEX_RULE_VERSION` 2.7.4 and schema v18 are unchanged. Evidence: 55
production-PDF + 33 reconciliation/verifier + 24 CORE-Q10 tests (112 focused),
17 CORE-Q11 package tests and neighbouring dimension/spatial/Q7/Q3A regressions;
the Q12 package verifier independently recomputes the span and Q11 invariants and
reports 0 failures over 2,361 checks; the fresh 44-sheet run reproduces 108
confirmed observations / 98 primary pairs and the Q11 verifier passes. See
`CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md` and `snapshots/core_q12/`.
Do not convert a confirmed correspondence into a comparison, finding or sign-off
and do not begin CORE-Q13 automatically.

**CORE-AI-5 tool-augmented Results Q&A qualification (2026-11-02) is an
evaluation-only increment; no production source, database, UI, bridge, installer
or package was changed.** It measures the existing deterministic assistant
(mode A), a grounded Qwen3.5-4B model without tools (mode B) and the same model
with allowlisted read-only tools over `build_review_contract` (mode C) on the
preserved 24-question set and a new independently specified 15-case holdout. The
model was served only on loopback from the already acquired Qwen3.5-4B assets;
no provider, cloud, API key or extra model download occurred. Tool results are
bounded and scoped to the selected run; every model citation is independently
resolved against the contract and the existing
`openFindingInReview`/`openComparisonDetail` targets. The holdout covers selected
finding follow-ups, status summaries, inquiry-versus-defect wording, two-drawing
evidence, side-by-side references, navigation, missing dimensions, unsupported
subject identity, non-existent findings and prior-run references. The harness
lives only under `snapshots/core_ai_5/`; it must not be imported into production.
See `CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md` and
`snapshots/core_ai_5/`. Do not integrate a model into the Results assistant, add
a chat panel or begin a later CORE-AI slice automatically.

**CORE-AI-6 selected-record Results context (2026-11-02) is implemented in source,
unreleased, not pushed and not independently reviewed.** It adds only an optional
typed finding/comparison context to the existing project-bound `ask_review`
transport. The Rust command refuses a context bound to another project or run;
`review_assistant.validate_context` revalidates the same identities and the exact
current record, refuses unknown/stale/ambiguous records, and never falls back to
a project-wide answer. Record-relative questions (explain, inquiry/status,
evidence, drawings, comparison admission, open) use the existing contract facts;
no selected context, an ambiguous reference, or a selected record of the wrong
type returns `clarification_required`. Answers keep the existing bounded
`evidence_links`; the UI revalidates the answer scope, context identity and record
existence through `desktop/src/assistant_context.ts` before calling the existing
`openFindingInReview`/`openComparisonDetail`. It adds no model, provider, network,
OCR, comparator, evidence-store, schema, installer or installed-data change.
`ASSISTANT_VERSION` 1.2.0, context contract 1.0.0; the 17 published question
intents are unchanged. See `CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`
and `snapshots/core_ai_6/`. Do not begin CORE-AI-7 automatically.

**CORE-AI-6R browser/navigation acceptance (2026-11-02) is implemented in
source, unreleased, not pushed and not independently reviewed.** It closes the
seven rendered `test:layout:browser` failures observed in CORE-AI-6 without
expanding product scope. Four were a confirmed CORE-AI-6 regression: a context
change cleared the engine-unavailable notice from the answer host, shrinking
Results by 45 px during the finding click and breaking saved-scroll restore at
all four viewports. `renderContext` now preserves that capability notice (a real
answer is still cleared on any selection change), and the selection handler
clears a previous comparison-row highlight. The three remaining `verkefni`
failures reproduce identically on an unmodified HEAD baseline: the audit treats
a control inside a closed `<details class="ai-optional">` as reachable although
Chromium does not render closed-details content. That is a pre-existing
test-harness visibility defect, is recorded but not modified, and is never
reported as a pass. The actual Tauri/WebView2 source app was exercised against
isolated `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT` roots on a copy of the preserved
44-sheet run, driven through the WebView2 CDP endpoint: finding and comparison
selection, contextual explain, both existing navigation targets, context
switching with answer invalidation and return to Results all passed. The Rust
parent spawned `bim_bridge.py review-assistant --context-json` for both asks
(0.44 s and 0.83 s); the first ask after a fresh Results render waited behind
pre-existing background contract/annotation/reference calls. DevTools console
capture contained only Vite debug messages and one development-server favicon
404, with no exceptions or failed requests; the Chromium frontend run had no
console/page/resource errors. The sole finding in that run has no recorded
source drawing, so finding-level marked evidence was not available; comparison
detail displayed both recorded sides and both PDF panes painted with one evidence
marker each. No installed/frozen GUI, native Save As,
provider, OCR, VLM, schema, comparator, packaging or release change is included.
See `CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md` and `snapshots/core_ai_6r/`.
CORE-AI-7 was subsequently authorized and is recorded below.

**CORE-AI-7 Results responsiveness and bridge scheduling (2026-11-02) is
implemented in source, unreleased, not pushed and not independently reviewed.**
It makes two frontend-only corrections. The two read-only evidence projections
(`dimension-annotations`, `view-references`) are now stored in a `WeakMap` keyed
by the materialized `state.contract` object, so the settle emit and `run-status`
poll re-append the existing sections instead of spawning another Python process;
a new contract (project selection, a review-conflict reload, analysis completion)
still refreshes them; a successful review write applies its result to the
existing contract in place and correctly reuses the evidence projections. The
per-card reload controls are unchanged. The DEV-only
dimension inspector is now explicit-load, because its synchronous parse/render
blocked the main thread for ~2.2 s; its existing controls and disclaimer remain.
The installed view-reference inspector still auto-loads once per contract. The
read-only commands remain blocking `#[tauri::command]` functions on the main
thread; no scheduler, parallel execution pipeline, Rust, Python, schema,
comparator, provider, OCR, VLM, installer or installed-data change was made.
Deterministic probe: projection calls 7+7 → 0+1 per cold open, ask queue wait
8.116 s → 1.034 s, total 8.567 s → 1.489 s. Native isolated Tauri/WebView2 debug
app on the preserved 44-sheet fixture: first contextual ask 37.9 s → ~3.08 s
median across three fresh questions; assistant bridge 0.75–1.10 s; 0
console/page/request errors. `npm run test:layout:browser` retains the same 3
pre-existing `verkefni` failures. Installed/frozen GUI and native Save As remain
NOT VERIFIED. See `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md` and
`snapshots/core_ai_7/`. Do not begin a later CORE-AI slice automatically; the
next bounded candidate (async `spawn_blocking` for the six read-only
projection/status commands) is a recommendation only and is not authorized.

**CORE-AI-8 Results bridge concurrency and cache safety qualification
(2026-11-02) is implemented in source, unreleased, not pushed and not
independently reviewed.** It makes one bounded frontend correction and performs a
read-only qualification; no model, provider, network, OCR, comparator, finding,
evidence-store, schema, Rust command, bridge, installer or installed-data change.
A renewed analysis moves the project's stored run id immediately while the
previous Results contract is deliberately still shown until the job settles. The
view-reference and DEV dimension sections fetch by project id, so a manual reload
in that window could display the new run's evidence under the old run. Both
sections now capture their contract and require
`selectedProject().run_id === contract.run.run_id` before the bridge call and
again before rendering; a changed run shows an explicit Icelandic notice. The
six read-only commands were qualified individually on a disposable copy of the
isolated 44-sheet database: all are `SAFE_TO_PARALLELIZE`, six simultaneous real
bridge children produced identical facts with a 2.51× wall speed-up, 417
interleaved synthetic reviewer commits produced 0 read/writer errors, and
locked/corrupt/missing-database and killed-child paths failed truthfully. No
async conversion was made; the installed view-reference projection remains the
last read-only call that can queue an ask after Results renders. Verification:
cache probe 9/9 cases (the run-identity mix was reproduced before correction and
refused after), bridge probe 0 failures, focused Python 71 passed, Rust 170 unit +
3 integration (1 ignored), desktop 131/131 layout checks, native isolated
Tauri/WebView2 journeys with 0 console/page/request errors; the same 3
pre-existing `verkefni` browser-harness failures remain. See
`CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md` and
`snapshots/core_ai_8/`. Do not begin CORE-AI-9, a blanket async conversion or a
later CORE slice automatically.

**RESULTS BULK REVIEW (2026-11-05) is implemented in source, released as 0.9.3
and not independently reviewed.** The Drawing Review Findings list gains an explicit
`Velja margar` mode that keeps the unchanged single-finding evidence workflow
when inactive. Selection is by stable `kind:id`, never list position, with
Windows-style click/Ctrl/Shift/Ctrl+Shift, list-scoped Ctrl+A, Space and arrows,
Escape clear-then-exit, a selected count, select-all-visible, clear, an explicit
`Opna í skoðun` action and a checkbox/outline highlight distinct from hover,
active evidence, status and keyboard focus. Filter changes clear the selection
with feedback; project/run changes invalidate it; missing identities are pruned.
One bulk action applies the existing `accepted`/`rejected`/`deferred`/`resolved`
review status to explicitly selected findings through the same Phase 5C review
service. `apply_review_batch` revalidates the exact run, each finding and its
expected revision inside one SQLite transaction, appends an independent audit
event per changed finding and rolls the whole batch back on any conflict. A
blank shared note preserves each finding's existing note; a supplied note is
recorded separately on every affected finding. The confirmation dialog shows the
exact eligible/ineligible counts and affected list, cancel changes nothing, and
the UI refreshes from the authoritative contract (no optimistic success, no
toast flood). The native boundary is a bounded request file plus the
`review-findings-bulk` bridge command and the validated Rust
`review_findings_bulk` command; there is no parallel review store, scheduler,
comparator, provider, OCR/VLM, schema, installer-policy or installed-data change.
Evidence: `BULK_REVIEW_RELEASE_ACCEPTANCE.md` and `snapshots/bulk_review/`
(38-finding disposable fixture, 16/16 native journeys, 5/5 native keyboard
journeys, restart persistence, both PDFs, assistant agreement). Do not redesign
the single-finding workflow or add a second review backend. Do not treat the
source slice alone as installed-release acceptance; use the release,
installed-upgrade and installed write-path records.

**Installed bulk-write acceptance closure (2026-11-05).** The installed 0.9.3
Tauri/WebView2 application was exercised end-to-end against an isolated
38-finding production-pipeline fixture: **8/8 write-path journeys and 5/5
restart/report/assistant journeys passed**. This covered ordinary single-finding
two-sided evidence, cancel-with-zero-writes, Ctrl+click and Shift+click
selection, exact confirmation counts, two independent bulk decisions with
per-finding SQLite rows/events, atomic stale-revision rollback with no partial
write and no premature success, project/run-context invalidation, native UI
quality and keyboard isolation at 1280×800 and 1600×900, restart persistence,
both PDF reports generated through the installed UI and native Save As, and the
deterministic assistant agreeing with authoritative state. Verdict: **PASS —
0.9.3 READY FOR CONTROLLED PILOT**. No production source, accepted artifact,
engineering logic or USB contents were changed; the USB was not attached during
this session and was not re-hashed. This is a self-acceptance, not independent
review. See `BULK_REVIEW_INSTALLED_FINAL_ACCEPTANCE.md` and
`snapshots/bulk_review/` (`installed-bulk-write.json`, `installed-restart.json`,
`report-verification.json`, `release-integrity.json`).

**REPORT-PERF-1 PDF report performance (2026-11-05) is released as 0.9.4 and
delivered; it is not independently reviewed.** It changes only the report text
measurement fast path. The detailed report measured every wrapped line, table
cell and key/value value through PyMuPDF `Font.text_length` (35,141 calls at
~0.4 ms each, ~76% of total time); `Fonts.width` now sums cached per-code-point
glyph advances, which is numerically identical to `text_length`. On the identical
82-page detailed fixture the source-app mean was **18.97 s → 4.39 s** (4.32×);
the installed release measured **20.12 s (0.9.3) → 5.64 s (0.9.4)** (3.57×).
The strengthened A/B proves identical text layout, decoded images, full
drawings/markers and rendered page pixels; bytes are identical except PyMuPDF's
random trailer `/ID`. A committed exhaustive probe covers every BMP code point,
astral samples, randomized strings and long strings: 342,304 measurements, zero
mismatches. Peak working set 102.6 → 103.3 MB. Native source-app acceptance
covered the actual UI, native Save As, truthful busy state, cancel-with-no-file
and unchanged review state. Installed 0.9.4 built both report kinds and was
measured; native Save As through the installed 0.9.4 UI was not re-automated in
the release check (0.9.3 verified it and the report/UI code path is unchanged),
so that specific installed-UI claim is NOT VERIFIED for 0.9.4. No
schema/contract/comparator/evidence/provider/OCR/VLM/scheduler change. Source
commit `bc3d433`; installer
`CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`; USB
`D:\Teikningayferd-0.9.4` (0.9.3 archived and removed after verification). See
`REPORT_PERF_RELEASE_ACCEPTANCE.md`, `REPORT_PERFORMANCE_INVESTIGATION.md`,
`snapshots/report_perf_release/` and `snapshots/report_perf1/`.

**CORE-RESULTS-9 finding-evidence native acceptance (2026-11-02) is a
verification-only record; no production source, schema, comparator, evidence
store, viewer, navigation, assistant contract, provider, OCR, VLM, installer or
installed data changed.** It verifies the already implemented finding experience
in the actual Tauri/WebView2 debug source app against an isolated synthetic
fixture built by the production extract → index → detect path
(`snapshots/core_results_9/tools/build_fixture.py`). Two projects, three
findings and one validated accepted review decision were used. All eight native
journeys passed: Results identity and run pill; accepted finding with both PDFs,
recorded point markers, drawing/path/page/uid agreement and reviewer state;
fresh contextual evidence answer from persisted facts (1.451 s); existing
finding navigation; finding switch; project switch; project-B answer; and a
contract refresh, with no cross-finding/project/run leakage. Console/page/failed
requests were 0; one real `review-assistant --context-json` bridge child was
observed. The fixture uses synthetic PDFs and native point anchors (no verified
rectangles). Installed/frozen GUI, native Save As, packaging and release remain
NOT VERIFIED. See
`CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md` and
`snapshots/core_results_9/`. Do not add a new viewer, navigation mechanism or
evidence generator as a follow-up; the next bounded recommendation is a
multi-location evidence-index acceptance only.

**CORE-REPORTS-1 PDF reporting acceptance (2026-11-02) is implemented in source,
unreleased, not pushed and not independently reviewed.** It verifies the existing
management and detailed PDF reporting system against the current review contract
and makes only bounded truth/presentation corrections. `by_current_state` is now
authoritative even when empty, so stale comparisons are never presented as
current; the management subject table/examples are current-only; the detailed
report lists stale comparisons in a separate `Úreltir samanburðir` section with an
explicit `ÚRELDT` row. Changed/unavailable source notes are valid Icelandic
(previously double-encoded), the approximate-location label matches Results
(`Áætluð staðsetning - ekki nákvæm`) instead of calling a native point anchor a
model assessment, label/value blocks no longer split across pages, singular
summary grammar is correct, and an unavailable source never leaves an empty
evidence-examples heading. `CONTRACT_VERSION` 1.32.1, `REPORT_VERSION` 1.5.8; no
schema, comparator, provider, OCR/VLM, installer or installed-data change.
Evidence: 13 isolated synthetic report variants covering both kinds, both
templates, all/confirmed scope, evidence on/off, changed source, unavailable
source and an empty/no-comparison run, with rendered-page inspection; the actual
Tauri/WebView2 debug app exported management, detailed and
confirmed/default/no-evidence reports through the native Save As dialog, opened
the last report and reported cancellation. Installed/frozen GUI export and
release remain NOT VERIFIED. See
`CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md` and
`snapshots/core_reports_1/`. Do not add new report types or rebuild the report
engine as a follow-up.


## Release delivery program (2026-11-03)

`RELEASE_P0_SOURCE_BASELINE.md`, `RELEASE_P1_PDF_EXTRACTION_ACCEPTANCE.md`,
`RELEASE_P2_TEXT_LLM_QUALIFICATION.md` and `RELEASE_P3_INSTALLER_ACCEPTANCE.md`
record a bounded delivery program. The source baseline is preserved; CORE-AI-2
and CORE-AI-3 remain intentionally untracked because their evidence has not been
sanitized. Extraction was measured on the real 44-sheet collection with no
production change (native text reconciliation is exact; the remaining gap is
subject association, not extraction). The small text-only LLM qualification
returned **TEXT-LLM NO-GO** and no model was integrated. A qualification NSIS
candidate installed, ran the installed frozen engine and eight installed-UI
journeys, and uninstalled without touching MAIN, but the release classification
is **NOT RELEASE READY FOR DISTRIBUTION** until native Save As, stop/resume,
restart, a genuine upgrade and a clean source build are verified. Do not
distribute, install over MAIN, push or tag from this program automatically.

**RELEASE-P4 (2026-11-03) is implemented in source, uncommitted and not
independently reviewed.** It keeps the product deterministic-first and adds no
model, VLM, speech or new engineering feature. The presentation layer no longer
attributes deterministic geometry findings to AI inference: the Results trust
note, open-question note, user-facing comparison status, summary label and PDF
unreviewed-group/limitations/origin wording were corrected, and coverage detail
rows are secondary. The qualification candidate `releasep5` (installer SHA-256
`32B956BC62B63A708B7FEF38CC96EF42D030CE040F73D1BF8C662CE6FED9F021`,
unsigned) was installed and exercised through the frozen app: native management
and detailed Save As, cancel, import wizard, stop/resume, restart, accepted
review, contextual assistant isolation, PDF.js readiness (harmless ~1.5 s loader
delay), a no-key offline full review with zero provider requests and uninstall
data retention. Verdict: **READY FOR CONTROLLED TECHNICAL-DRAFTER PILOT**
(unsigned, policy-permitted local use), **NOT READY FOR GENERAL SIGNED
DISTRIBUTION**. Genuine previous-version upgrade, the app shell-open button under
a safe handler, multi-page evidence navigation, a P4 cross-project assistant
re-run, full Python/Rust suites and clean committed release provenance remain
unverified. See `RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md`,
`TECHNICAL_DRAFTER_HANDOFF_IS.md` and `snapshots/release_p4/`. Do not distribute,
install over MAIN, push, tag or begin a later feature slice automatically.

**FINAL TECHNICAL-DRAFTER PILOT (2026-11-03) is the current handoff decision.**
Source commit `91dabe1` / tree `504c0b1`, version 0.5.3, was checkpointed and
built clean (`source_dirty=false`, `source_override=false`) as the unsigned
qualification candidate `finalpilot1` (installer SHA-256 `FD96C978…`). The final
bounded assistant correction (`ASSISTANT_VERSION` 1.3.0) adds English question
variants and short selected-record follow-ups only; answers remain Icelandic and
no model/provider/network path was added. The final P4 truth correction removes
provider-origin overgeneralisation from the Results trust note, the summary label
and both PDFs (`REPORT_VERSION` 1.5.9). Installed acceptance verified PDF import,
full review, Results, marked evidence, five-turn assistant, stop/resume, restart,
both PDFs, native Save As, zero provider responses and clean Defender scans of the
installer and installed executables. No post-P1 subject-association change was
made; the 44-sheet reference remains 2,983 annotations / 1,602 supported / 55
subjects / 13 equal comparisons. The verdict is **READY FOR CONTROLLED
TECHNICAL-DRAFTER PILOT** (unsigned, policy-permitted local use), **NOT READY FOR
GENERAL SIGNED DISTRIBUTION**. See `FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md` and
`snapshots/final_pilot/`. Do not push, tag, publish or install over MAIN.

**FULL INTEGRATION RELEASE CANDIDATE 0.9.0 (2026-11-03) is built but NOT a
supported 0.8.3 replacement.** The unsigned release artifact
`Teikningayfirferd-Setup-0.9.0-x64.exe` (SHA-256 `64F57DF4…`, 341,966,782 bytes)
contains the same 128-file frozen engine payload and identical engine executable
(`3E9986A6…`; the full tree differs only by the qualification marker) as the
same-source DEV qualification candidate, the three approved OCR models, and the
bundled offline
WebView2 `1.3.307.15`. Native 44-sheet acceptance remains 2,983 annotations / 55
subjects / 13 equal comparisons / 1 finding. A genuine installed 0.8.3 44-sheet
database was upgraded on a disposable copy with schema 18, run/pages/finding and
an accepted review preserved, and 13 current equal comparisons (0.8.3 baseline
9); the 0.8.3 registry/settings and the 116-sheet database load in 0.9.0. The DEV
qualification installer was installed, driven through the actual Tauri/WebView2
app (including an OCR full review, marked evidence, review persistence, assistant,
native management Save As/cancel), upgraded over a previous DEV install with the
engine replaced and user data retained, and uninstalled with data retained.
Defender scans were clean with no exclusion added. **The release identity was not
installed and the installed 0.8.3 → 0.9.0 upgrade was not executed** because MAIN
is live on this host and no disposable Windows VM/profile exists; external
independent review was not obtained. Record:
`FULL_INTEGRATION_RELEASE_ACCEPTANCE.md`; sanitized evidence:
`snapshots/full_integration/`. Do not distribute, install over MAIN, push, tag or
modify the USB until the release-identity upgrade and independent review close.

**RELEASE 0.9.0 FINAL GATE (2026-11-03) re-confirmed NO-GO.** No safe disposable
Windows environment exists on this host (Windows Sandbox disabled, Hyper-V
management absent, no WSL/VirtualBox/VMware/Docker, only the live MAIN profile), so
the release-identity install and genuine 0.8.3 → 0.9.0 upgrade were not executed.
The installer hash and build manifest were re-verified, the installer was rescanned
clean with no exclusion, a prepared independent-review package now exists, and the
release-path packaging gates were re-run (two pre-existing test-environment defects
remain recorded). External independent review, signing/vendor determination and the
release-identity upgrade remain open blockers. Record:
`TEIKNINGAYFIRFERD_090_FINAL_RELEASE_GATE.md`; package index:
`RELEASE_090_INDEPENDENT_REVIEW_PACKAGE.md`; gate evidence:
`snapshots/release_090_gate/`. Do not install over MAIN, distribute, push, tag or
alter the USB.

**GENERALIZATION-3R (2026-11-06) is implemented in source, uncommitted and not
independently reviewed.** It closes the three GENERALIZATION-3F acceptance gaps
without a new OCR architecture: `open_page_frame` no longer leaves the shared
in-memory page rotation-neutralised (the true source rotation is restored before
returning and `render_clip` neutralises only for the single pixmap call);
engineering OCR span direction is derived from the stored polygon while
identity/title-block fusion keeps its established projection; title-block roles
no longer consume the bounded engineering-span budget, a suppressed body
duplicate inherits the overlapping OCR-only status, and the bounded budget is 80.
`INDEX_RULE_VERSION` 2.9.7. The six-page advisory set is 48 → 67; the previously
dropped page-4 value `70` is restored, while one printed `9600` is still returned
as the rotated/reordered `0096` (unresolved recognition limitation, not
equivalent coverage). Identity remains 5/6 + 2/2 correct, 0 wrong, 1 abstention.
The current cold six-page index is 498.12 s (3F documented 461.0 s; pre-3F
862.3 s). The actual source-development Tauri/WebView2 app passed 8/8 isolated
viewer journeys (rapid A→B→A, finding switch, missing target, single/bulk review
navigation, same-project run switch) with 0 console/page/request errors. No
installer, MAIN data, USB, push, provider or VLM change. See
`GENERALIZATION_3R_CLOSURE.md`, `GENERALIZATION_4_ENGINEERING_HANDOFF.md` and
`snapshots/generalization_3r/`. Do not begin GENERALIZATION-4 automatically; the
handoff is a planning document only.

**GENERALIZATION-4 (2026-11-06) is a read-only evidence increment and is not
independently reviewed.** No production source, schema, configuration or
installed data changed. It audited all 2,453 baseline annotations, separated
annotation binding from subject binding and engineering identity, and refused all
11 same-value cross-page pairs and 5 same-page groups because identity or view
authority is missing. Two blockers are recorded: `case-USK24030047` page 5 merges
two non-congruent gable sections into one view (section-cluster Jaccard 0.6984),
and `case-USK23020107` labels are Type0 Identity-H control glyphs with no
ToUnicode map. One genuine equality is proven at the unchanged comparator level:
two archive submissions of the same drawing in `case-USK23070155` share the
printed project number, drawing title, 1:50 scale and identical 1445 mm dimension
geometry (page-structure Jaccard 0.9563), and
`skill_dimension.compare_dimension_pairs` returns one equal pair. It is **not
integrated**: both pages persist as `identity_source=none`, no correspondence
adapter supplies the layout identity, and the app still reports 0 comparisons.
Verdict **IMPLEMENTATION BLOCKED** on production integration. See
`GENERALIZATION_4_ENGINEERING_ACCEPTANCE.md`,
`GENERALIZATION_4_GROUND_TRUTH.json`,
`GENERALIZATION_4_COMPARISON_EVIDENCE.json` and
`snapshots/generalization_4/`. Do not treat the comparator-level equality as an
installed result; do not convert duplicate submissions into defect findings.

**GENERALIZATION-4A (2026-11-07) is implemented in source, committed locally,
unreleased and not independently reviewed.** It integrates the proven
duplicate-submission equality into the existing V1 production comparison path
without a second comparator, review table, evidence store, Results projection,
schema, provider, OCR/VLM or scheduler. A new correspondence adapter
(`bim_engine/duplicate_submission.py`) establishes that two **different source
documents** are duplicate submissions of the same sheet from native project/
title/scale fields, distinct parseable submission dates, distinct source hashes,
a page-structure Jaccard at or above a calibrated (provisional, never sufficient
alone) 0.90 floor, and at least one unique exact native dimension geometry match
(0.5 pt). The printed value is never used to select the pair. The subject
identity is value-blind; an equal native printed drawing number is preserved as
corroboration, a one-sided/conflicting number is refused, and an absent number is
recorded as absent rather than invented. The pass reuses
`skill_dimension.compare_dimension_pairs`, `_comparison_record`/`_persist_record`
and the existing finding lifecycle. Equal comparisons create no finding;
different values create one advisory `duplicate_submission_change` inquiry, not
a confirmed defect. Contract 1.34.0, V1 native comparison 1.15.0, PDF 1.5.10;
`INDEX_RULE_VERSION` 2.9.7 and schema v18 unchanged. The real archive pair
(`case-USK23070155`, 1445 mm = 1445 mm, a native printed drawing number on both documents, Jaccard 0.9563) was
re-indexed and detected through the production path, persisted, displayed in the
actual source Tauri/WebView2 app with exact evidence rectangles, reflected in
both reports and answered by the deterministic assistant. The real run has 1
admitted pair, 5 truthful candidate refusals and 7 screened negatives; it stays
partially covered by design. The 19-case synthetic qualification covers 2
positive, 13 negative/refusal, 1 changed-value and 1 human-review case.
`snapshots/generalization_4a/` records the sanitized evidence; real UI
screenshots contain drawing content and are not committed. The native Save As
dialog, installed/frozen GUI, full single-process Python suite and Rust suite
were not exercised. This is **not** arbitrary drawing-set generalization; the
merged-view limitation in `case-USK24030047` page 5 remains the next
workstream. See `GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`,
`GENERALIZATION_4A_COMPARISON_EVIDENCE.json` and
`snapshots/generalization_4a/`. Do not begin a later generalization slice, add
cross-view subject binding or weaken the value-blind admission automatically.

**GENERALIZATION-4B (2026-11-07) is implemented in source, committed locally,
unreleased and not independently reviewed.** It resolves the demonstrated
merged-view blocker without a second comparator, evidence store, schema,
provider, OCR/VLM, scheduler, bridge/installer or installed-data path. New
`bim_engine/view_segmentation.py` (`VIEW_SEGMENTATION_VERSION` 1.0.0) clusters
native vector geometry after a conservative page-border/title-block exclusion,
maps printed view headings to their own drawing groups (with a reading-order
penalty so a lower heading cannot absorb the drawing above it), and returns
source-backed regions only when the mapping is unambiguous. `drawing_views.py`
(`VIEW_DETECTION_VERSION` 1.3.0) attempts this only for a page with one shared
denominator and at least two spatially distinct printed headings; a real closed
frame remains `closed_frame` and CORE 3A is preserved. Open views use
`region_basis=geometry_cluster`. Membership is `geometry_cluster_containment` or
`geometry_cluster_proximity` (≤ 30 pt and ≥ 60 pt closer than the next view); a
label in the printed gutter is `ambiguous_view_boundary`/`unknown` with no scale
and is never awarded to the nearest view. Scale authority is the view's own
printed declaration. On the real family `case-USK24030047`, page 5 (the
demonstrated `SNIÐ I` / `SNIÐ J` merge) goes from 1 page-scope view to 4 native
views; the whole case goes 29 → 36 views (11 → 21 view-scope, 15
`geometry_cluster`), 248 annotations, 43 supported/186 ambiguous/17 observed
unchanged, 0 comparisons and 0 findings. The other 18 preserved corpus families
are view-count and status identical. Dimension-to-view membership is 30/30
across four manually checked pages; two-page `false splits = 0`, `false merges
= 0`. No new comparison is justified: the separated gables still lack a
value-independent engineering subject (no explicit mark, grid node or admitted
view reference), so `GENERALIZATION_4B_SUBJECT_EVIDENCE.json` records the exact
missing stage as `engineering_subject_identity`. The G4A 1445 mm equality
remains correctly admitted (1 equal, 0 different, 5 refusals, 0 findings). The
actual isolated Tauri/WebView2 source app loaded the run (20/20 pages, 0
findings/comparisons, truthful partial coverage) and the deterministic
assistant agreed; both production report builders rendered. No native Save As,
installed/frozen GUI, marked evidence (no findings) or reviewer persistence
(not applicable) was verified. `INDEX_RULE_VERSION` 2.9.7 and
`DIMENSION_ANNOTATION_VERSION` 2.10.0 are unchanged, so existing indexed runs
are not silently reinterpreted; a new analysis applies the layer. See
`GENERALIZATION_4B_VIEW_SEGMENTATION_ACCEPTANCE.md`,
`GENERALIZATION_4B_VIEW_GROUND_TRUTH.json`,
`GENERALIZATION_4B_SUBJECT_EVIDENCE.json` and `snapshots/generalization_4b/`.
Do not begin a later generalization slice, infer cross-view subject identity
from equal values, or weaken comparison admission automatically.

**GENERALIZATION-4C (2026-11-07) is implemented in source, uncommitted, unreleased
and not independently reviewed.** It adds the value-independent geometric-subject
evidence that G4B recorded as missing, without a second comparator, evidence store,
schema, provider, OCR/VLM, scheduler, bridge/installer or installed-data path. New
`bim_engine/dimension_subject_binding.py` (`SUBJECT_BINDING_VERSION` 1.0.0,
`EVIDENCE_STAGE_VERSION` 1.0.0) persists explicit A–G stages in the existing
`dimension_annotations.evidence_json`: printed value, line + two terminations,
view-local scale membership, measured geometric span, value-independent engineering
subject, cross-view correspondence and comparison admission. Stage D never implies
E/F/G. The geometry-only identity hashes page, view, frame, orientation,
termination-bounded boundaries and denominator; the printed value, text position
and annotation key are absent. A second scale-consistent boundary pair for the same
value is a persisted competing span and refuses D. A gutter label may be attributed
from the measured dimension line when both termination anchors, or both
extension-line far endpoints, lie in exactly one `geometry_cluster` view; crossing
or multi-view geometry is refused and a valid explicit view relationship is never
overridden. Generic geometry remains `generic_geometric_span`; no wall/beam/column/
opening label is invented. Only an existing value-independent printed
mark/profile/view-heading subject reaches stage E; a value-paired size note is
preserved but marked value-dependent. `DIMENSION_ANNOTATION_VERSION` is 2.11.0;
`INDEX_RULE_VERSION` 2.9.7 and schema v18 are unchanged. The real corpus (19
families, 469 pages, 2,453 annotations) records 618 stage-B, 257 stage-C and **82
admitted stage-D value-independent geometric subjects** (0 in G4B), 82 distinct
identities, 0 identity collisions, **0 stage-E semantic subjects** (explicitly
withheld), 0 false comparisons/findings and the preserved G4A 1445 equality. All
82 stage-D records pass a source audit for printed text, both terminations, the
dimension line, view-local scale agreement and an explicit view; 10 positive cases
were independently reviewed across 5 families, with 8 negative/refusal cases and 4
synthetic adversarial cases in `GENERALIZATION_4C_GROUND_TRUTH.json`. The
isolated per-file Python suite records 250 files, 2,993 passed, 9 skipped and 3
known baseline failures, with 0 crashes and 0 timeouts. The two OCR
title-block identity failures and the `run_liveness.py: socket` audit failure are
known pre-existing baseline failures, not G4C regressions. The isolated source
Tauri/WebView2 app loaded the run (20/20 pages, 0 findings/comparisons, truthful
partial coverage), the deterministic assistant agreed and both production reports
built. Installed/frozen GUI, native Save As, MAIN data, USB and 0.9.5 were not
touched or re-verified. See `GENERALIZATION_4C_SUBJECT_BINDING_ACCEPTANCE.md`,
`GENERALIZATION_4C_GROUND_TRUTH.json`, `GENERALIZATION_4C_SUBJECT_EVIDENCE.json`
and `snapshots/generalization_4c/`. Do not infer semantic engineering identity or
cross-view subject identity from equal values, and do not begin a later slice
automatically.

**GENERALIZATION-4D (2026-11-07) is implemented in source, uncommitted, unreleased
and not independently reviewed.** It adds exactly one bounded value-independent
stage-E rule and corrects the reproduced stage-D termination-evidence defect,
without a new parser, semantic database, comparator, evidence store, schema,
provider, OCR/VLM, scheduler, bridge/installer or installed-data path. A dimension
may bind to a component only when (a) it is already a qualified stage-D span with
a closed native footprint whose opposite edges are the measured boundaries, (b) a
native non-title-block label is an explicit dimension-bearing designation — a
standard profile size (`RHS 70x70x4`, `UNP 160`) or a material/thickness
declaration (`Flatstál t=6mm`) — (c) a real native solid leader reaches that exact
footprint boundary within drafting tolerance, and (d) the leader does not cross
through the footprint to a component behind it. Two different designations
reaching one footprint are an explicit ambiguity, never nearest-wins. The raw
label is preserved separately; identity is `COMPONENT:<view>:<LABEL>` with scope
`view_component_designation`, type-level within one view, property
`component_extent_along_annotation_axis`, and direction is part of the identity
key. `comparison_eligible`/`comparison_admitted` remain false. Stage F is
prepared but **not admitted**: a stage-E subject carries
`cross_view_correspondence.status=withheld_no_validated_view_relationship`; a
shared label or equal value is never correspondence. The termination fix ranks an
extension line by its own anchor coordinate before the old centre/length
tie-break; the evidence layer fails closed with
`recorded_terminations_do_not_bound_the_recorded_span` when the anchors do not
bound the recorded span. Real corpus (19 families, 469 pages, 2,453 annotations):
82 stage-D-or-higher rows (80 D + **2 E**), 82/82 source-consistent after the fix,
0 remaining anchor mismatches, 2 real stage-E rows on one F.3 steel plate
(90 mm and 200 mm face extents), 2 explicit F.2 competing-designation refusals, 0
new comparisons and 0 findings; the G4A 1445 equality is preserved. Stage F is
**not established** (0 correspondences) and cross-family transfer is **not
proven**; only one real family contains the full evidence chain. The actual source
Tauri/WebView2 app was exercised against isolated roots and displayed stage E and
the semantic subject; installed/frozen GUI and native Save As were not verified.
`DIMENSION_ANNOTATION_VERSION` 2.12.0, `SUBJECT_BINDING_VERSION` 1.1.0,
`EVIDENCE_STAGE_VERSION` 1.1.0, `INDEX_RULE_VERSION` 2.9.8 (mutable Phase 5H/5I
registry re-baselined), contract 1.34.0 and schema v18. Isolated per-file Python
suite 251 files / 3,000 passed / 9 skipped / 3 known baseline failures (the two
OCR title-block identity failures and `run_liveness.py: socket`), 0 crashes and 0
timeouts. See `GENERALIZATION_4D_SEMANTIC_BINDING_ACCEPTANCE.md`,
`GENERALIZATION_4D_GROUND_TRUTH.json`,
`GENERALIZATION_4D_SEMANTIC_EVIDENCE.json` and `snapshots/generalization_4d/`.
Do not convert a stage-E subject into a comparison, do not infer stage F from a
shared label or equal value, and do not begin a later slice automatically.

**GENERALIZATION-4E (2026-11-07) is implemented in source, uncommitted, unreleased
and not independently reviewed.** It adds exactly one bounded same-page printed
cross-view correspondence class: a native detail/section callout balloon whose
label equals exactly one printed view heading, whose source view is the unique
printed parent label (`F` for `F.3`), and whose target view contains at most one
admitted stage-E component instance. It reuses the existing
`references`/`markers`, `dimension_annotations.evidence_json`, `view_references`
projection and `relationship_edges` graph; it adds no schema, comparator, finding
route, provider, OCR/VLM, scheduler, installer or desktop command. Printed values
are never used. A view relationship may be admitted without a subject property
pair; a same-subject pair additionally requires one source stage-E instance at the
callout pointer, the same type/property/direction and native printed title-block
identity authority. `Flatstál t=6mm` is a local material designation, not a global
component key; stage-E now records a view-scoped `component_instance_key` from the
type label and measured footprint, so two plates with the same note do not merge,
while the two extents of one footprint share the instance and keep distinct H/V
axis identities. The comparator value adapter now refuses leader-bound component
designations entirely, closing a real type-label comparison defect found during
the G4D authority review. Real corpus: 2,453 annotations / 82 supported / 80 stage
D / 2 stage E / 496 views unchanged; **5** printed callouts and view relationships
admitted (`B.1`, `F.1`, `F.2`, `F.3`, `H.1`); `F.3` localizes one target component
(`90`/`200` mm) but the source view has no independent engineering subject at the
callout pointer, so **0** subject-property pairs and **0** comparisons are
admitted; the G4A `1445 mm` equality is preserved. `INDEX_RULE_VERSION` 2.9.8 →
2.9.9, `DIMENSION_ANNOTATION_VERSION` 2.12.0 → 2.13.0, `VIEW_DETECTION_VERSION`
1.3.0 → 1.4.0, `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.1.0 → 1.2.0,
`PRINTED_CALLOUT_VERSION` 1.0.0, `VIEW_REFERENCE_VERSION` 1.2.0, contract 1.35.0;
schema v18 unchanged. The mutable Phase 5H `constants.py` and Phase 5I manifest
hashes were re-baselined through the logged mechanism. Isolated per-file Python
suite 2,962 passed / 9 skipped / 6 failed on the first run; the three intentional
Phase 5H/5I registry-hash failures were fixed by the logged rebaseline and those
files then passed 53/53. The remaining three are known baseline failures
(`run_liveness.py: socket` and the two OCR title-block identity tests); Rust
173 + 3 passed (1 ignored); desktop typecheck and 146/146 layout checks; both PDFs
built. The actual
Tauri/WebView2 GUI, native Save As and the deterministic assistant were not
exercised for this slice. Only one real family supplies dotted printed detail
labels; cross-family transfer is proven by a second synthetic production-pipeline
layout, not by a second real family. See
`GENERALIZATION_4E_CROSS_VIEW_ACCEPTANCE.md`,
`GENERALIZATION_4E_GROUND_TRUTH.json`,
`GENERALIZATION_4E_RELATIONSHIP_EVIDENCE.json` and
`snapshots/generalization_4e/`. Do not infer a source subject from a target value,
do not merge type labels into instance identity, and do not begin a later
generalization slice automatically.

**GENERALIZATION-4F (2026-11-07) is implemented in source, uncommitted, unreleased
and not independently reviewed.** It localizes an admitted printed callout's
native pointer to real source drawing geometry (`bim_engine/source_pointer.py`,
`SOURCE_POINTER_VERSION` 1.0.0) and separates four facts that were previously
collapsed: the printed view relationship, what the source pointer reaches, the
target view's single component instance, and a same-instance property
correspondence. The callout's own leader is excluded by exact and
collinear-contiguous identity; a pointer inside one closed component is
`localized_component`, more than one is `ambiguous_source_components`, native
geometry without a single closed footprint is `localized_region`
(region/assembly context), and no contact within 6 pt is an explicit refusal. A
nearest element is never chosen by proximity alone. A source stage-E subject is
considered only when its persisted footprint is the pointer-localized component
(IoU ≥ 0.5 or coverage ≥ 0.7; a text bbox is never used). A region/assembly
localization admits only `region_or_assembly_correspondence_admitted`; subject
identity and comparison stay false, and the native page-identity gate applies
only to a claimed subject-level correspondence. The read-only projection
(`view-reference/1.3.0`), the bridge's custom link record, the Results
view-reference inspector and the DEV dimension inspector expose the stage-F
scope and source-pointer status. Real corpus: 2,453 annotations / 82 supported
/ 80 stage D / 2 stage E / 496 views / 5 callouts unchanged; the two F.3 target
annotations move from withheld to **region/assembly correspondence** with a real
source-pointer localization; **0** same-subject admissions, **0** new
comparisons, **0** findings; the G4A `1445 mm` equality is preserved.
`INDEX_RULE_VERSION` 2.9.9 → 2.9.10, `DIMENSION_ANNOTATION_VERSION` 2.13.0 →
2.14.0, `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.2.0 → 1.3.0,
`VIEW_REFERENCE_VERSION` 1.2.0 → 1.3.0; `PRINTED_CALLOUT_VERSION` 1.0.0, contract
1.35.0 and schema v18 unchanged. The mutable Phase 5H `constants.py` and Phase 5I
manifest hashes were re-baselined through the logged mechanism. 24 synthetic
production-pipeline tests; focused Python 185 + 78 passed; desktop typecheck and
146/146 layout; Rust 173 + 3 (1 ignored); packaging contracts; isolated full
Python suite with the three known baseline failures only. The actual source
Tauri/WebView2 app was exercised against isolated roots: it showed the F.3
source-pointer/region status, a truthful comparison refusal, a 0-comparison
assistant answer, project isolation, restart persistence and both report
builders; native Save As was not automated. No real family supplies a
value-independent same-subject callout, so region/assembly is the highest
defensible real stage. See `GENERALIZATION_4F_SOURCE_TARGET_ACCEPTANCE.md`,
`GENERALIZATION_4F_GROUND_TRUTH.json`,
`GENERALIZATION_4F_CORRESPONDENCE_EVIDENCE.json` and
`snapshots/generalization_4f/`. Do not convert a view reference or region
relationship into subject identity, do not admit a comparison without a
value-independent same-subject property pair, and do not begin a later
generalization slice automatically.

**GENERALIZATION-4G (2026-11-07) is implemented in source, uncommitted, unreleased
and not independently reviewed.** It searches both authorized real corpora before
changing production: the 19-family corpus has no cross-drawing printed callout and
no same-subject cross-view case; the preserved 44-sheet reference collection has
494 cross-drawing detail callouts, but no source balloon carries a native leader to
a unique component and its details carry type-level components only. **No real
same-component or same-property cross-view relationship is available at the
required evidence level**, so the mandatory checkpoint applies: no F.3-only
heuristic and no speculative open-geometry subject was added. The one bounded
correction that the real data justified is a `view_references.py` distinction: the
Phase 21 title-block revision guard was written for two revisions of the *same*
printed drawing, but was applied to every view link. Two independent drawings have
independent revision histories, so an explicit printed detail callout between them
is now admitted as navigation evidence even when the revisions differ. A
same-printed-base revision pair is still refused (CORE 3B owns it) and an unknown
printed base fails closed. Both revisions and `revision_difference_accepted` are
persisted and exposed in the bridge, Results view-reference inspector and desktop
types. The link remains navigation evidence only: `comparison_admitted=false`, no
subject identity, no property binding and no finding; the unique-target-view,
bare-marker, source-view-grounding, scale, direction and comparison gates are
unchanged. Real 44-sheet before/after: admitted view links 13 → 289, distinct view
pairs 13 → 244, distinct target drawings 2 → 10, reciprocal printed page
references 10 → 224, 276 new cross-drawing revision-difference links, 0 target
engineering subjects, 0 native subject matches, 0 new comparisons, 0 findings; the
13 pre-existing equal type-level comparisons are unchanged and the 19-family
corpus is row-identical. `VIEW_REFERENCE_VERSION` `view-reference/1.4.0`,
`CONTRACT_VERSION` 1.36.0; `INDEX_RULE_VERSION` 2.9.10 and schema v18 unchanged.
The actual Tauri/WebView2 debug source app was exercised against isolated roots
(289 supported links, cross-drawing detail modal with two PDF panes and two
evidence boxes, revision-difference note, second-project isolation, restart
persistence, 5-page management and 40-page detailed reports, assistant with 13
equal comparisons); native Save As and console-error capture were not automated.
The G4F worker-concurrency observation was investigated (12/12 isolated, 10/10
repeated; load-dependent `max_active>=2` test timing, not a reproduced worker
defect; no assertion weakened). Verdict: **IMPLEMENTATION BLOCKED** on the
same-component/same-property cross-view milestone; the bounded cross-drawing
printed-reference distinction is implemented and verified. See
`GENERALIZATION_4G_CROSS_VIEW_ACCEPTANCE.md`,
`GENERALIZATION_4G_GROUND_TRUTH.json`,
`GENERALIZATION_4G_CORRESPONDENCE_EVIDENCE.json` and
`snapshots/generalization_4g/`. Do not convert a view reference into subject
identity, do not admit a comparison without a value-independent same-subject
property pair, and do not begin a later generalization slice automatically.

**GENERALIZATION-4H (2026-11-07) is implemented in source, uncommitted,
unreleased and not independently reviewed.** It audits the G4G navigation change
and makes only the smallest authority/coverage corrections justified by the real
44-sheet run (source digest `6e553d31…`). A cross-drawing revision difference is
now accepted as navigation only when both printed bases carry proven
native/fused printed authority; a filename-only, OCR-only or legacy base fails
closed (`view-reference/1.5.0`). The drawing-set review no longer re-opens an
admitted cross-drawing revision-difference link as an unresolved revision
question (`drawing-set-review/1.1.0`), so `references_needing_review` is 191
(158 target view not located + 33 source view unresolved, 26 groups) and
`revision_conflict_records` is 0, while the 289 admitted occurrences / 244
distinct view pairs / 288 cross-drawing + 1 same-drawing links / 0 target
engineering subjects / 0 comparisons are unchanged. The 13 type-level comparison
records are audited as 5 distinct value claims (HEB160 190; U1 2000 H/V; U2 1500
H/V), all supported, 1:50, mm, `scope=type_level`, deterministic native advisory;
they are not same-instance agreements. Coverage is now additive and truthful in
Results and both reports: 2,983 annotations (1,485 supported / 1,113 ambiguous /
217 observed / 163 refused / 5 partial), 886 stage-D spans on 39 pages, 2 stage-E
subjects, 0 stage-F/G, and a zero-findings-is-not-clean note. Results and reports
distinguish navigation from engineering correspondence, show 289/244/10/104
reference occurrences/pairs/drawings/views, a why-not-more comparison block and
`distinct_current_claims=5`; the assistant names the 5 claims and the type-level
scope. `COVERAGE_VERSION` 1.8.0, `CONTRACT_VERSION` 1.37.0,
`REPORT_VERSION` 1.5.11; schema v18 and `INDEX_RULE_VERSION` 2.9.10 unchanged.
The isolated per-file full Python suite recorded 255 files / 3,054 passed /
9 skipped / 3 known baseline failures (1 `run_liveness.py: socket` audit,
2 OCR title-block identity), 0 errors, 0 crashes and 0 timeouts; the
single-process suite was not run. The source Tauri/WebView2 app was exercised
against isolated roots (reference detail with two PDF panes and revision
difference, comparison detail with type-level scope, both report builders:
management 8 pages / detailed 33 pages, restart, project isolation); native
Save As, installed/frozen GUI, human qualification and console-error capture
remain NOT VERIFIED. No provider, OCR,
VLM, installer, release, push, MAIN/USB change. See
`GENERALIZATION_4H_AUTHORITY_AUDIT.md`,
`GENERALIZATION_4H_REVIEW_COVERAGE.md`,
`GENERALIZATION_4H_DRAFTER_QUALIFICATION.md` and
`snapshots/generalization_4h/`. Do not implement another speculative
same-component heuristic, do not convert navigation or type-level equality into
engineering correspondence, and do not begin a later slice automatically.

**GENERALIZATION-5 (2026-11-07) is a ready-for-pilot package; the human pilot is
PENDING and no reviewer decision or timing is recorded.** It establishes that
installed 0.9.5 (source `541caf1`) does not contain the unreleased G4A-G4H
features and that current-source figures are not 0.9.5 figures. All six G4H
reviewer cases are verified read-only against the persisted 44-sheet run and
authorized PDFs; the original G4H questions were leading in Q1/Q3/Q4/Q5/Q6, so
neutral G5 prompts were added while the G4H package remains as provenance. A
new append-only reviewer workflow
(`snapshots/generalization_5/tools/reviewer_workflow.py`) provides read-only
case verification, neutral task build, optional `%TEMP%` red-bbox crops,
provenance-bound human decision recording, manual/assisted trial recording and
observed-only aggregation; it never writes the review database or engine
evidence, enforces `engine_evidence_modified=false` and a confidentiality guard,
and adds no schema or second review platform. The 191 review occurrences group
into 26 groups and two persisted reason families (158 `no_printed_view_label_match`
in 20 groups; 33 `source_view_unresolved` in 6 groups), all with the target
drawing present; missing/ambiguous targets, ambiguous views and revision
conflicts are zero. Results, both report builders and the assistant were
re-verified (zero-not-clean, type-level scope, 13 records / 5 distinct claims,
navigation-only, 191/26 and 158/33); the management report omits the 289/244
admitted-link counts, the detailed report contains them. Native source
Tauri/WebView2 acceptance on isolated roots covered Results, comparison detail,
view-reference detail with the `G → C` revision difference, assistant,
restart and project isolation; native Save As, installed/frozen 0.9.5 and a G5
installer are NOT VERIFIED. Verification: focused Python 494 passed, G5
workflow 8 passed, Rust 173 unit + 3 integration (1 ignored), desktop typecheck
and 146/146 layout; the single-process and isolated full Python suites were not
run. No provider, cloud, OCR/VLM, schema, comparator, installer, release, push,
tag, MAIN or USB change. The next implementation decision is evidence-dependent
and pending; see `GENERALIZATION_5_PILOT_READINESS.md`,
`GENERALIZATION_5_DEVELOPMENT_PRIORITIES.md`,
`GENERALIZATION_5_REVIEWER_TASKS.json`,
`GENERALIZATION_5_PILOT_RESULTS.json` and `snapshots/generalization_5/`. Do not
treat the readiness package as a completed pilot, do not manufacture reviewer
data or time savings, and do not begin a later slice automatically.

**GENERALIZATION-5A (2026-11-07) is implemented in source, committed locally,
unreleased, not pushed and not independently reviewed.** It adds the smallest
in-app workflow that lets a qualified technical drafter complete the six G5
cases and the six manual/assisted measurements. The source Tauri/WebView2
application gains a separate **Þátttökumat** view (nav item gated by
`qualification_capability`): six neutral question cards, neutral source/target
PDF evidence opened before any suggestion, an explicit delayed engine-
interpretation reveal, decision/draft/correction forms, manual/assisted trial
forms with application-observed timers, and a sanitized completed/pending
export. The workflow re-verifies the sanitized G5 task asset against the
persisted run's source-set digest and the engine versions; a mismatch refuses
all saves. Human decisions, drafts and trials are written to a project-scoped,
append-only JSONL sidecar (`<app_data_dir>/qualification/<project-id>.jsonl`),
not to the review database; no schema, comparator, finding, provider, OCR/VLM,
scheduler, installer or installed-data change was made. Every record describes
attribution as `self_declared`; a test-only `BIM_QUALIFICATION_SYNTHETIC=1`
marker writes `record_class=synthetic_test`/`counts_as_human=false`, and
synthetic records are excluded from human counts and from all time-saving
calculations. The isolated source application was exercised through its own
WebView2 CDP target on a fresh copy of the preserved 44-sheet run: all six cases
opened the correct source/target PDFs; synthetic decisions and an
insufficient-evidence decision were saved; Q3/Q4 drafts survived an application
restart; Q2 and the synthetic manual trial were corrected with complete supersession
history; the trial recorded explicit start/completion timestamps; a control project without a run
was refused; run/source mismatches and an invalid decision were refused; and
Results/Review still load. The G5/G4 finding count is reconciled exactly: **1
stored finding** is the pre-existing deterministic R-H1 drawing-set identifier
inquiry (`drawing_set_consistency`, severity `inquiry`, `unreviewed`), while
the dimension comparator produced **0 findings** and **13 equal type-level
comparisons** (5 distinct claims); earlier G4 “0 findings” statements referred
to the dimension-comparison slice, not to the whole stored run, and no historical
row was rewritten. Evidence: 7 new G5A tests, 304 focused Python tests, Rust
177 unit + 3 integration (1 ignored), desktop typecheck and 146/146 layout plus
analysis/copy/assistant-context contracts, packaging contracts, and the native
13-item acceptance. The isolated per-file full suite recorded 3062 passed /
9 skipped / 10 failed; 7 G5A failures were a mid-run module-rename artifact and
pass 7/7 on the final tree, 1 is the known `run_liveness.py: socket` audit and
2 are the known OCR title-block identity cases. No unknown failure. No installer was built or installed, no MAIN/USB data was
touched, and no human decision exists. The next event is a genuine
technical-drafter pilot in a separate DEV/user-local build, not another
speculative engineering slice. See
`GENERALIZATION_5A_IN_APP_PILOT_ACCEPTANCE.md`,
`GENERALIZATION_5A_PILOT_EXECUTION_GUIDE.md`,
`GENERALIZATION_5A_RELEASE_READINESS.md` and
`snapshots/generalization_5a/`. Do not treat synthetic acceptance records as
human evidence, do not release/install over MAIN, and do not begin a later
slice automatically.

**PILOT-6 (2026-11-08) is implemented in source, built locally, installed
side-by-side and verified; it is unreleased, not pushed, unsigned and not
independently reviewed.** It adds a third build channel (`pilot`) and a fourth
runtime distribution (`installed-pilot`): product `Teikningayfirferð PILOT`,
identifier `is.bimreview.teikningar.pilot`, executable
`TeikningayfirferdPILOT.exe`, data root
`%LOCALAPPDATA%\Teikningayfirferd-PILOT`, its own WebView2 profile, start-menu
folder and uninstall registration. The packaging gate refuses collisions with the
release or DEV identity; `paths.rs` fails closed on an identifier mismatch; the
pilot refuses V2 live consent and hides the DEV controls. The built installer
`Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe` (343,512,214
bytes, SHA-256 `A77086FF…9860B5`) is unsigned and includes the offline WebView2
runtime and approved OCR payload. MAIN 0.9.5 install, data and WebView2 trees
were byte-identical before/after pilot install, uninstall and reinstall; MAIN was
not uninstalled. The installed pilot reproduced 44/44 pages, 2,983 annotations,
13 equal type-level comparisons, 0 visual findings and 1 stored R-H1 inquiry;
single/bulk review, restart persistence, both PDFs through the real native Save
As dialog and the offline assistant (0 provider responses) passed. The six G5A
cases opened with evidence; synthetic drafts, a corrected decision and a trial
were isolated and excluded from human totals; the genuine sidecar stayed empty.
Known limitations at PILOT-6 time: unsigned; no real human reviewer; Q4 appeared
to have no overlay marker (superseded by PILOT-6H: it is present); the assistant
has no dedicated unresolved-view-reference intent; the preserved run is legacy
V1 so the installed UI truthfully refuses automatic resume (superseded for a
fresh V2 run by PILOT-6H); the G4A 1445 mm archive pair is outside the pilot
fixture. See `PILOT_6_BUILD_ACCEPTANCE.md`,
`PILOT_6_ISOLATION_VERIFICATION.md`, `PILOT_6_FROZEN_APP_ACCEPTANCE.md`,
`PILOT_6_DRAFTER_GUIDE_IS.md`, `PILOT_6_RELEASE_DECISION.md` and
`snapshots/pilot_6/`. Do not push, tag, distribute, install over MAIN or begin a
later slice automatically.

**PILOT-6H (2026-11-08) is the final pilot reconciliation and controlled handoff
record; it is unreleased, not pushed, unsigned and not independently reviewed.**
It retains the unchanged qualified installer
`Teikningayfirferd-Pilot-Setup-0.5.3-pilot-20261108-01-x64.exe` (SHA-256
`A77086FF…9860B5`; source `bf9407b`; no rebuild). The 744 reference records
reconcile exactly as 289 admitted + 408 unresolved + 45 refused + 2
self-references; the 191 drawing-set review occurrences are a narrower layer (158
target-view-not-located + 33 source-view-unresolved), not a second total. The
in-product status badges omit the 2 self-references; the package block reconciles
744/744. The original Q4 "no marker" reading was an automation timing artifact:
Q4's source pane carries an evidence box and its target pane is sheet-only by
design; Q6 has the same shape. A fresh 44-sheet V2 run was stopped at 88 planned
tasks, the app was restarted, and the same run resumed to 88/88 completed tasks
(one attempt each, one run id, no duplicate work), ending `insufficient`/
`Lokið með takmörkunum` with 43 open questions, 13 comparisons, 1 R-H1 inquiry and
0 visual findings; the preserved legacy-V1 run still refuses resume. MAIN
remained byte-identical, the pilot was left in a clean first-run state with no
genuine sidecar, and the local handoff directory
`dist/pilot/20261108-01/handoff/` contains the unchanged installer, hashes,
Icelandic installation/six-case/measurement/export/limitations/uninstall guides,
and no PDF drawings. See `PILOT_6H_HANDOFF_ACCEPTANCE.md` and
`snapshots/pilot_6h/`. Do not push, tag, distribute, install over MAIN, alter the
0.9.5 USB or hand off automatically without owner approval.

**ADAPTIVE ENGINE-1 (2026-11-08) is implemented in source, unreleased and not
independently reviewed.** It adds a read-only, versioned evidence-driven analysis
plan (`bim_engine/adaptive_analysis.py`, `ADAPTIVE_ANALYSIS_VERSION` 1.0.0) and
one general geometry-grounded check, R-I1 (`bim_engine/duplicate_dimension.py`,
`DUPLICATE_DIMENSION_VERSION` 1.0.0): the same measured closed-footprint extent
must not carry two different printed values. The plan classifies each page's real
strategy, records which supported checks are selected/skipped/deferred/unsupported
and why, and persists planned/outcome-recorded records as append-only `run_events`; it is
never evidence by itself and every existing gate remains authoritative. R-I1
corroborates equal duplicates (no finding) and emits one advisory inquiry for a
genuine conflict; it is not a confirmed defect and never chooses which value is
correct. The plan drives R-I1's scope, is exposed in the review contract and both
PDF kinds, and is rendered through the existing coverage limitations; the normal
full review needs no developer-only command. Versions: `RULE_SET_VERSION` 3.3.0,
`CONTRACT_VERSION` 1.38.0, `COVERAGE_VERSION` 1.9.0, `REPORT_VERSION` 1.5.12;
`INDEX_RULE_VERSION` 2.9.10 and schema v18 unchanged; no comparator, provider,
OCR/VLM, scheduler, installer or installed-data change. Evaluation is **non-blind**
(the preserved 44/116 collections are known; no untouched real family was
available) and includes eight independent production-shaped synthetic families.
The audit still records no discipline-specific architecture/plumbing/electrical
checks and no raster line/termination detector. See
`ADAPTIVE_ENGINE_1_ARCHITECTURE_AUDIT.md`,
`ADAPTIVE_ENGINE_1_IMPLEMENTATION.md`,
`ADAPTIVE_ENGINE_1_REAL_WORLD_EVALUATION.md`,
`ADAPTIVE_ENGINE_1_ACCEPTANCE.md` and `snapshots/adaptive_engine_1/`. Do not
install, release, push, tag or alter MAIN/USB from this slice.

## Documentation is a release gate

Every change that alters behaviour, commands, architecture, versions, or
requirements **must** update the relevant document(s) above in the same change,
and note it in `CHANGELOG.md`. A phase/prompt is not complete until its
documentation is current.

## Build and test expectations

Before claiming a change works, run the relevant suites:

```powershell
cd bim_review_engine;  python -m pytest tests -q
# Optional isolated OCR/fusion proof (install requirements-ocr.txt in a venv):
# .venv-ocr\Scripts\python -m pytest tests\test_ocr_stage3_real.py -q
# .venv-ocr\Scripts\python -m pytest tests\test_offline_core1.py tests\test_offline_core1_fixture.py tests\test_offline_core1_real.py -q
# .venv-ocr\Scripts\python -m pytest tests\test_offline_core2_accountability.py tests\test_offline_core2_full_review.py tests\test_offline_core2_real.py -q
cd ..\desktop;         npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy; npm run test:assistant-context
cd src-tauri;          $env:PATH="C:\msys64\mingw64\bin;$env:PATH"; cargo test
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\workspace_paths.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\release_publish.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\qualification.tests.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File desktop\packaging\toolchain.tests.ps1
```

**Development qualification is not production release publication.** A
`-Channel qualification` build writes only to `dist\qualification\<id>\`; it is
never a release, is never tagged and must never be treated or published as one.
Only `-Channel release` consumes an immutable version. Use
`build_release.ps1 -ValidateOnly` to check a build plan without building.

Prefer the built/native artifacts for runtime claims; mocks prove plumbing only.

Build only from the authoritative repository
(`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`).
`build_release.ps1` refuses the historical stale accented sibling leaf names
and any source tree that is not the authoritative root (including a legitimate
clone). An explicitly authorized alternate build (CI, relocation, another
developer) requires the deliberate `-AllowNonCanonicalSource` switch; see
`BUILD.md` → "Canonical workspace layout". The stale siblings themselves were
removed or archived on 2026-11-06; see `PROJECT_WORKSPACE_CLEANUP_REPORT.md`.

## Workspace hygiene

- Keep one active repository root. Do not create sibling project copies,
  experimental clones or per-build directories beside it.
- Regenerable outputs live in `dist/`, `desktop/dist`,
  `desktop/src-tauri/engine` (staged), `%USERPROFILE%\Build\bim-pkg`, and
  `%USERPROFILE%\Build\bim-target`.
- Run `.\clean_dev_workspace.ps1` for a dry-run inventory; add `-Execute` only
  after reviewing the listed paths and sizes. Use `-Categories` to select
  `PythonCaches`, `RustTarget`, `FrontendBundle`, `BuildStaging` (default) or
  the opt-in `StagedEngine` / `NodeModules`.
- Never clean `%LOCALAPPDATA%\Teikningayfirferd`, `bim_review_engine/data`,
  `snapshots`, `bim_review_engine/bim_engine/ocr_models`, `.venv-ocr`, or
  `dist/phase6c/release`.
- The one-time cleanup is recorded in
  `snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json`; historical
  recovery/archive material is under
  `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06`.

## Browser and UI automation safety (non-negotiable)

Automated browser, DevTools, CDP and UI interaction must never touch a human's
browser session or an unrelated website.

- **Always launch a new, dedicated browser window/session for automated
  testing.** Never reuse or drive whichever tab/window happens to be active or
  focused, and never use an existing user browser tab.
- Use an isolated browser context/profile with a unique temporary user-data
  directory. Keep automation windows separate from the normal browser session,
  and close only automation-owned windows/contexts afterwards.
- Before any click, typing, keyboard shortcut or form submission, explicitly
  identify and verify the target URL, window and page. If the expected
  application target cannot be identified unambiguously, **stop** rather than
  guess. Never type into or submit content on ChatGPT, Kilo, personal tabs or
  any unrelated website.
- For native Tauri/WebView2 testing, attach only to the explicitly identified
  application WebView2 debugging target (verify the expected application URL,
  e.g. `http://tauri.localhost/`), never to an arbitrary Chrome/Edge tab. Launch
  the installed or source application with an isolated
  `BIM_APP_ROOT`/`BIM_ENGINE_DATA_ROOT`/`WEBVIEW2_USER_DATA_FOLDER` and record
  the verified automation target and isolation method in the test evidence.

## Safety rules (non-negotiable)

- **Do not modify installed data.** `%LOCALAPPDATA%\Teikningayfirferd` is
  production state. Do not write, migrate, reindex, reset or resume it. Validate
  migrations on a disposable copy or an in-test temporary database.
- **Preserve `DEMO21`** (`prj-1111111111111111`): a stopped historical run. Do not
  reset its queue, repeat its tasks, or reinterpret its results. Do not use it
  for new benchmark requests.
- **Paused 116-sheet DEMO21 run.** The active project displayed as `DEMO21`
  (`prj-0000000000000000`) is a *different* project from the stopped historical
  id above. It is **durably paused** with a large pending follow-up backlog.
  Do not resume it, reconcile it, or transmit further content to any provider
  without explicit operator authorization. Follow-up eligibility and
  reconciliation are policy-versioned (see
  `REMEDIATION_FOLLOWUP_AMPLIFICATION_2026-10-13.md`); never resume a run
  planned under an older follow-up policy without reconciling it first.- **No unauthorized cloud transmission.** Live provider calls require explicit,
  content-bound consent and verification of the exact current content
  fingerprint. Historical authorization is not consent for changed files.
- **Never commit secrets** or confidential drawing content.
- **Additive migrations only.** Never drop, rewrite or reinterpret a historical
  row; keep migrations atomic.
- **Preserve skill identity.** A behavioural change to a skill requires a new
  `skill_version`.
- **No new parallel pipelines or autonomous agents.** Extend the existing
  scheduler/controller.
- **Destructive operations are user-selected only.** Never delete `DEMO21`, a
  registered project, or an orphaned project directory during development or
  testing. Verify project removal, permanent deletion and orphan cleanup only on
  disposable synthetic data; never run them against `%LOCALAPPDATA%\Teikningayfirferd`.
  A real orphan may be deleted only after the user has reviewed and explicitly
  selected it in the installed application.

## Review and release requirements

- Substantial changes require an **independent adversarial review**; fix
  confirmed correctness/security defects before release.
- Releases are immutable; use a new version. Follow `RELEASING.md`.
- Validate the **actual installed Windows GUI** for release claims.

## Version control (mandatory workflow)

- Work only in the authoritative repository root confirmed by
  `git rev-parse --show-toplevel` (`…númera sniða`, **not** the stale sibling
  `…númera sníða`). See `GIT_WORKFLOW.md` §1.
- Follow `GIT_WORKFLOW.md` for commit/push conventions, branch strategy, the
  confidentiality exclusions and installer-to-commit traceability.
- **Implementation → tests → adversarial review → corrections → qualified
  commit → push.** Do not accumulate large uncommitted/untracked source backlogs.
- Stage only intended files; never `git add -A` blindly; never commit secrets or
  confidential client/drawing content; never force-push or rewrite history.
- **Never commit or push employer/client material** (real drawings, project
  metadata, review ledgers, production results, installed databases) even to a
  private repository. If such content is already in history, **stop and report**
  with a remediation plan rather than pushing.
- Every future qualified installer must be traceable to one exact commit
  (commit → annotated version tag → installer SHA-256). Record the source SHA
  before building.

## Honesty rules

- Do not overstate: distinguish **proven**, **implemented**, **verified**, and
  **not verified**. Never present a test as production validation unless that
  validation actually happened.
- Do not claim a USER installer exists unless it was built and verified.
- If a change unexpectedly requires replacing a subsystem or weakening a safety
  boundary, **stop and report** instead of hiding the expansion.
