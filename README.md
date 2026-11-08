# Teikningayfirferð (Drawing Review)

Teikningayfirferð is a Windows desktop application for **engineering drawing
review**. It ingests a collection of structural engineering drawings (PDF),
extracts their native text and geometry deterministically, builds a
cross-drawing relationship graph, and runs deterministic discrepancy rules.
Every result is evidence-backed and requires **human review** before it becomes
an engineering conclusion.

**Product identity:** Teikningayfirferð is the analysis engine. External AI is
an **optional assistant**, not the product identity. With explicit, content-bound
consent, the same analysis system can add visual interpretation through a
configured provider (DeepSeek is the currently supported provider). The local
engine works without an API key or internet connection. Provider identity remains
visible in Settings and in the detailed consent interaction.

> This file is the authoritative entry point. If any other document disagrees
> with the code, the code wins; please correct the document.

**Current production release (2026-11-06): 0.9.5, unsigned, release channel.**
It is installed on MAIN and delivered to the technical drafter. 0.9.5 unifies
single and bulk review visibility under `Virkar` / `Allar` / `Hafnað` without
changing the review backend, status vocabulary, schema, provider, OCR/VLM or
engineering evidence. It was built from clean source `541caf1` with the final
evidence/docs commit `1f04229`. The installer is
`dist/phase6c/release/Teikningayfirferd-Setup-0.9.5-x64.exe` (SHA-256
`51E62304815F3512B51C1EE30DC2BAC8A5945AA05ECCDDC47CCF522891B6F90F`). The
previous 0.9.4 installer (SHA-256
`CE2C17CE360391922C2903EEA3D97E355D00300CD642DE7034DBD5A8CF349B08`) is retained
as the rollback artifact. See `REVIEW_VISIBILITY_CONSISTENCY_ACCEPTANCE.md` and
`REPORT_PERF_RELEASE_ACCEPTANCE.md`.

**PILOT-6 technical-drafter pilot (2026-11-08, unsigned, unreleased).** A
separately identified per-user pilot application (`Teikningayfirferð PILOT`,
identifier `is.bimreview.teikningar.pilot`, data root
`%LOCALAPPDATA%\Teikningayfirferd-PILOT`) was built and installed side-by-side.
MAIN 0.9.5 and its data were proven byte-unchanged by content hashes across
pilot install, uninstall and reinstall. The installed pilot was exercised against
the preserved 44-sheet run and the six G5A qualification cases; synthetic records
were isolated and excluded from human totals, and no real human reviewer has
completed the pilot. See `PILOT_6_BUILD_ACCEPTANCE.md`,
`PILOT_6_ISOLATION_VERIFICATION.md`, `PILOT_6_FROZEN_APP_ACCEPTANCE.md`,
`PILOT_6_DRAFTER_GUIDE_IS.md` and `PILOT_6_RELEASE_DECISION.md`.

**Canonical development workspace.** The only active repository is
`C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`. Historical
sibling copies and the original bare-repository backup were archived under
`%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06`.
Run `.\clean_dev_workspace.ps1` for a non-destructive preview of regenerable
build artifacts; see `PROJECT_WORKSPACE_CLEANUP_REPORT.md`.

**Unreleased engineering-subject-association correction (2026-10-29).** The
native annotation band now admits the production set's 10.0/10.001 pt upright
text (real 44-sheet 17184: 442 → 2,982 located values), and the geometry
extractor now retains the real 0.283 pt dimension chain instead of discarding it
at the former 0.3 pt cut-off. A printed type mark is associated only when it
lies inside the same closed footprint the admitted dimension measures; view
titles (`U1 SNIÐ`), callout labels (`U1` over `C50.141`) and profile/rebar
designations are classified and never treated as plan element marks. The
existing deterministic comparator is reused, not duplicated. On the real 17184
set this yields **9 equal type-level comparisons** across the four sibling parts
of the foundation plan (U1 2000 mm, U2 1500 mm; 0 different, 0 findings). The
plan-to-section U1/U2 comparison remains refused because the section drawing's
measured overall span is 2.01% off its declared 1:20 scale (and the U2 1500 text
is not recovered); that limitation is explicit. `INDEX_RULE_VERSION` is 2.7.0,
the geometry extractor 2.1.0, the annotation producer 2.3.0 and the V1 native
comparison 1.10.1; a previously indexed project re-extracts on the next Full
Review scan without manual data clearing. The detailed and management PDFs
render both comparison sides. Legacy 116 native remains 116/116 identities,
330 V2 + 4 V1 comparisons and 38 findings. No schema, provider, OCR engine or
installed-shell change; unreleased, not pushed and not independently reviewed.
See `ENGINEERING_SUBJECT_ASSOCIATION_FINAL_RESULT.md` and `CHANGELOG.md`.

## Project purpose

Given a folder of, say, 500 engineering drawings, treat it as a **related
collection**, not 500 independent PDFs:

- discover drawing identities, title blocks, references and relationships;
- schedule targeted (not exhaustive) deterministic and visual comparisons;
- surface discrepancies as **candidate findings** with provenance, never as
  confirmed defects;
- keep a full audit trail (observations, comparisons, skill versions, human
  review events) and export a PDF/JSON report.

## Current functionality

| Capability | Status | Where |
|---|---|---|
| PDF discovery, hashing, text/geometry extraction (PyMuPDF; native-first — local OCR only when the explicit source full-review profile enables it) | Implemented, tested | `bim_review_engine/bim_engine/{discovery,extraction,controller}.py` |
| **Offline OCR foundation** (Stage 1; RapidOCR/ONNX, pinned PP-OCRv6 small models, region-first policy, v14 evidence/cache tables) | Experimental, feature-flagged **OFF**; isolated tests/qualification only; **not in the default V1/V2 pipeline, frozen sidecar or installer** | `ocr_engine.py`, `ocr_policy.py`, `ocr_evidence.py`, `ocr_store.py`, `ocr_feature.py`, `ocr_qualification.py`, `ocr_models/`, `PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md` |
| Drawing identity (filename + title block, agreement and ambiguity preserved) | Implemented, tested | `drawing_identity.py`, `indexing.py`, `index_store.py` |
| **Native/OCR integration correction** (merged Verkis label/value rows, rotated OCR row frame, native project/discipline precedence over OCR duplicates, truncated-fragment suppression with genuine conflicts preserved; no schema/comparator/provider change) | Implemented in source and tested against the 116/17184 native suites plus the real-world scan/mixed suite; unreleased, not pushed, not independently reviewed | `drawing_identity.py`, `profiles.py`, `ocr_fusion.py`, `tests/test_real_drawing_verkis_regression.py`, `tests/test_ocr_fusion.py`, `NATIVE_OCR_INTEGRATION_CORRECTION_RESULT.md` |
| **Stage 2 adaptive native generalisation** (spatial title-block discovery, Icelandic/English lexicon, short/long identifier grammar, collection-aware admission, direction-aware 0/90/180/270 text grouping, evidence-based profile selection) | Implemented, tested; native-first; `INDEX_RULE_VERSION` 2.6.0 | `titleblock.py`, `profiles.py`, `drawing_identity.py`, `textgroups.py`, `references.py`, `tests/test_native_generalization.py`, `PHASE32_NATIVE_GENERALIZATION_STAGE2_2026-10-22.md` |
| **Stage 3 experimental native/OCR fusion** (native-first region/tile OCR, OCR-only/agreement/conflict evidence, truncated-fragment and duplicate suppression, rotated/skewed raster selection, pass-scoped coverage and identity/provenance snapshots, verified source snapshots with crash-orphan cleanup, generation-scoped observations, bounded blank/line-work pre-checks, fail-closed historical pass attribution, persisted ambiguity/partial coverage) | Remediation and narrow closure implemented and verified in isolated development (real-OCR suite and OCR-venv qualification); **OFF in the installed shell**; the source full-review profile can enable it through typed configuration, but it is not advertised or packaged in installed 0.7.8/0.7.9; the original 2026-10-23 gate **FAILED**; a separate-session technical review of the frozen baseline (`f8de9c6e…`) **PASSED**, and the project owner accepted that result for **read-only Stage 4A planning only** — not as human/organizational certification and not as release authorization (see `PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md`, `PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`, `PHASE35_STAGE3_CLOSURE_2026-10-23.md`, `PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md`, `PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`) | `ocr_fusion.py`, `ocr_integration.py`, `ocr_engine.py`, `analysis_coverage.py`, `indexing.py`, `drawing_identity.py`, `references.py`, `tests/test_ocr_fusion.py`, `tests/test_ocr_integration.py`, `tests/test_stage3_remediation_2026_10_23.py`, `tests/test_stage3_closure_2026_10_23.py`, `tests/test_stage3_narrow_closure_2026_10_23.py`, `tests/test_stage3_two_blocker_2026_10_23.py`, `tests/test_stage3_snapshot_lifecycle_2026_10_23.py`, `tests/test_ocr_stage3_real.py`, `tools/benchmark_stage3_remediation.py`, `PHASE33_OCR_FUSION_STAGE3_2026-10-22.md` |
| **Stage 4B-2/2R experimental V1 type-level comparison** (reuses the existing deterministic `compare_dimension_pairs` over already-indexed native tagged column chains and persisted `shared_element_mark` edges; equal is a completed comparison, a genuine difference is a type-level advisory candidate; conservative revision/project/current-source/index-version gates; cross-producer provenance variants and review-claim integrity; bounded subject-anchor comparison with preserved observations; truthful bridge/coverage/PDF status; OFF by default and not wired to the bridge/installed analysis) | Implemented in source, tested (synthetic); remediation implemented, not released | `native_dimension_comparison.py`, `finding_provenance.py`, `visual_store.py`, `detection.py`, `skill_dimension.py`, `review_contract.py`, `report_pdf.py`, `tests/test_stage4b2_native_dimension_comparison.py`, `tests/test_stage4b2r_remediation.py`, `PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`, `PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md` |
| **Stage 4C-1 durable V2 operational reliability** (cooperative pause through the existing per-run control file, explicit resume with committed deterministic/provider-result reuse, crash recovery that marks possibly-billed in-flight requests `uncertain` instead of replaying them, truthful ledger-derived progress, V2-aware recovery mode; no schema change, no new scheduler, no installed-UI Pause activation) | Implemented in source, tested (synthetic, including a real process-boundary crash); unreleased, not pushed, not independently reviewed; an independent acceptance review found safety/correctness defects | `v2_durable.py`, `v2_dev_runtime.py`, `v2_provider_integration.py`, `orchestrator.py`, `bim_bridge.py`, `jobs.rs`, `tests/test_v2_stage4c1_lifecycle.py`, `tools/v2_stage4c1_crash.py`, `PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md` |
| **Stage 4C-1R bounded remediation** (final dispatch pause gate, timeout/ambiguity `uncertain` contract, request-scoped atomic release audit, terminal cancel guard, cumulative vs invocation accounting, truthful completed/workload/retry projections, durable lifecycle version 1.1.0; no schema change, no new scheduler, installed V2 Pause still hidden) | Implemented in source, tested (synthetic + real bridge/process restart); unreleased, not pushed, not independently reviewed; an independent acceptance review found four accounting defects | `v2_durable.py`, `v2_dev_runtime.py`, `v2_provider_integration.py`, `bim_bridge.py`, `verkefni.ts`, `tests/test_v2_stage4c1r_remediation.py`, `tools/v2_stage4c1r_release_crash.py`, `PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md` |
| **Stage 4C-1R2 attempt accounting remediation** (definitively unsent local refusal is not external/billable and consumes no ceiling or retry budget; tentative cost survives release; cumulative failed/uncertain categories come from append-only attempt history; stopped/terminal runs refuse new attempts until explicit resume; attempt format 1.1.0; no schema change, no new scheduler, installed V2 Pause still hidden) | Implemented in source, tested (23 focused synthetic tests, fresh-process SQLite reopen, real bridge subprocess, full Python/desktop/Rust regressions); unreleased, not pushed, not independently reviewed | `v2_durable.py`, `v2_dev_runtime.py`, `v2_provider_integration.py`, `bim_bridge.py`, `tests/test_v2_stage4c1r2_accounting.py`, `tools/v2_stage4c1r2_accounting_reopen.py`, `PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md` |
| **Stage 4C-1R2-F1 legacy attempt accounting correction** (a synthetic `reclassified_legacy_unknown` marker is not complete history; the durable counter is reconciled so a no-dispatch reclassification cannot reduce external/unclassified attempts, `history_limited`, or the per-content retry budget; complete history is not double-counted; no fabricated measured cost; accounting contract 1.1.1; persisted format/lifecycle unchanged) | Implemented in source, tested (19 focused synthetic tests, fresh-process SQLite reopen, runtime envelope, real bridge subprocess); unreleased, not pushed, not independently reviewed | `v2_durable.py`, `v2_dev_runtime.py`, `bim_bridge.py`, `tests/test_v2_stage4c1r2f1_legacy_accounting.py`, `PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md` |
| **Stage 4C-2 performance baseline and bounded concurrent V2 worker pilot** (explicit development-only provider-dispatch count, default **1**; authorized 2/4; atomic request/content budget admission in the existing ledger transaction; per-worker SQLite connection and pause gate; same-content dedupe; ordered outcome reassembly; no scheduler/schema/provider-path change; installed shell never activates it) | Implemented in source, tested (synthetic); independent adversarial review returned **PARTIAL**; **Stage 4C-2A** corrects benchmark provenance, refuses explicit invalid worker counts (0/negative/non-integer) and documents the live ceiling-scan limitation; unreleased, not pushed; synthetic 1.40×/1.36×/1.36× V2-pass median speedup at 4 workers for 8/24/48 files with identical engineering content | `v2_provider_integration.py`, `v2_durable.py`, `v2_dev_runtime.py`, `storage.py`, `performance.py`, `bim_bridge.py`, `tests/test_stage4c2_worker_pilot.py`, `tools/benchmark_stage4c2.py`, `tools/v2_stage4c2_worker_crash.py`, `snapshots/stage4c2/`, `PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`, `PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md` |
| **Offline Core 1R — OCR-to-engineering V1 consumption** (an OCR-only printed number may join the existing tagged-dimension chain only when native element mark/footprint/leader/extension ticks/scale/printed-mm/class note all corroborate it; only that Level C chain enters the existing deterministic V1 type-level comparison as an advisory `ocr_corroborated_candidate`; Levels A/B stay advisory; V2 stays native-equivalent; `--offline-ocr` qualification switch; no schema change) | Implemented in source and tested (synthetic matching/contradictory/insufficient controls + real pinned-model pair); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R PASSED — READY FOR INDEPENDENT VERIFICATION` as an implementer's self-assessment only | `ocr_engineering_evidence.py`, `tagged_dimensions.py`, `native_dimension_comparison.py`, `skill_dimension.py`, `indexing.py`, `detection.py`, `analysis_coverage.py`, `tests/test_offline_core1r.py`, `tests/_offline_core1r_fixture.py`, `PHASE50_OFFLINE_CORE1R_2026-10-25.md` |
| **Offline Core 1R-C — confirmed provenance/attribution correction** (only a supported dimension number is an OCR chain candidate; OCR mark/unit/class/scale cannot supply native context; per-component provenance and native-only comparison context; hybrid chains quarantined and excluded by V2 `include_ocr=False`; corroborated-without-chain is Level B; OCR-assisted findings use producer `v1_ocr_assisted`/origin `v1_ocr_assisted_comparison`/class `deterministic_ocr_corroborated`; same-engine zero-inference cache proof; explicit `ocr_failed`/limited state; OCR status terminology reconciled; no schema/bridge/installer change) | Implemented in source and tested (focused synthetic, real pinned-model same-engine warm cache with zero inference, full Python 2252 passed/13 skipped, desktop typecheck and contracts); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R-C IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK` as an implementer's self-assessment only | `ocr_engineering_evidence.py`, `tagged_dimensions.py`, `skill_dimension.py`, `finding_provenance.py`, `review_contract.py`, `report_pdf.py`, `indexing.py`, `analysis_coverage.py`, `tests/test_offline_core1r.py`, `tests/test_offline_core1_real.py`, `tests/test_offline_core1_fixture.py`, `tests/_offline_core1r_fixture.py`, `PHASE51_OFFLINE_CORE1RC_2026-10-25.md` |
| **Offline Core 1R-D — legacy engineering-evidence reuse correction** (persisted chain admission version plus complete component provenance; legacy/missing provenance never inferred native; V1/V2 exclude it; only pages with stale chain/OCR-annotation evidence are re-queued; `INDEX_RULE_VERSION` unchanged; raw OCR/cache reuse preserved; comparison `deferred_evidence_incompatible`; stored comparisons/findings stale and excluded from current counts/PDF confirmed; accepted reviews preserved; interrupted revalidation resumes idempotently; V1 comparison 1.3.0, native extractor 1.7.0, adapter 1.3.0; no schema/bridge/installer change) | Implemented in source and tested (legacy persisted-record reproduction, fresh reopen, V2 native-only exclusion, warm-cache zero inference, OCR-disabled, interrupted/resumed, native-only non-reprocessing, full Python/desktop regressions); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R-D IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK` as an implementer's self-assessment only | `tagged_dimensions.py`, `skill_dimension.py`, `index_store.py`, `indexing.py`, `native_dimension_comparison.py`, `review_contract.py`, `report_pdf.py`, `detection.py`, `ocr_engineering_evidence.py`, `tests/test_offline_core1rd.py`, `PHASE52_OFFLINE_CORE1RD_2026-10-25.md` |
| **Offline Core 1R-E — stale V2 findings and OCR coverage truth** (page-scoped V2 evidence-dependency snapshots in existing comparison JSON; V2 findings/comparisons machine-stale when a source/target page is incompatible or was revalidated after the result; re-index alone never reactivates; fresh comparison preserves review and does not duplicate the finding; coverage separates historical/current/stale OCR annotations and never counts stale rows as geometry-corroborated or comparison-admitted; explicit stale-evidence limitation; `CONTRACT_VERSION` 1.12.0, `COVERAGE_VERSION` 1.6.0, dependency contract 1.0.0; no schema/bridge/installer change) | Implemented in source and tested (D-1 current→stale→still-stale-after-revalidation→fresh-current with unrelated-current control and accepted-review preservation; D-2 current→stale→warm-revalidation recovery with zero inference; full Python/desktop/packaging regressions); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R-E IMPLEMENTATION PASSED — READY FOR FINAL TARGETED VERIFICATION` as an implementer's self-assessment only | `index_store.py`, `v2_comparison.py`, `review_contract.py`, `analysis_coverage.py`, `report_pdf.py`, `desktop/src/views/nidurstodur.ts`, `tests/test_offline_core1re.py`, `PHASE53_OFFLINE_CORE1RE_2026-10-25.md` |
| **Offline Core 1R-F — V2 claim identity and legacy chain fail-closed** (V2 finding currentness requires the same actual engineering claim: ordered pages, element, property, direction, normalised values, per-side unit/datum and outcome; a fresh same-subject comparison never reactivates an obsolete numeric claim; changed claim is a new unreviewed finding while the old row keeps its accepted review as stale history; identical evidence keeps the same id/review with no duplicate; legacy chain-dependent comparisons without a snapshot require `has_chains`, a present chain evidence generation and `chain_comparison_current` on every dependent page or `source_evidence_unproven`; coverage marks unconfirmable V2 results partial; `CONTRACT_VERSION` 1.13.0; no schema/comparator/provider/OCR/scheduler/bridge/installer change) | Implemented in source and tested (F1-A resolved discrepancy, F1-B changed discrepancy, F1-C identical claim, F1-D isolation, F2 legacy missing chain → reindex → fresh recovery, snapshot-declared missing chain, missing chain generation, non-chain scoping, changed generation; 9 focused passes; baseline proof 4 failed/1 passed; complete Python 2269 passed/13 skipped; desktop 103/103); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R-F IMPLEMENTATION PASSED — READY FOR FINAL BOUNDED RECHECK` as an implementer's self-assessment only | `review_contract.py`, `index_store.py`, `tests/test_offline_core1rf.py`, `PHASE54_OFFLINE_CORE1RF_2026-10-25.md` |
| **Offline Core 1R-G — per-chain evidence freshness** (the exact consumed dimension chain, not page-level chain presence, governs V2 currentness; `evidence_geometry.chain_key` plus per-chain admission/eligibility/generation records; strict historical geometry fallback; legacy and snapshot paths fail closed when the consumed width chain is deleted or lacks a generation; a surviving depth chain or same-value other-element chain never validates it; accepted reviews preserved, re-index alone never reactivates, fresh comparison restores current with no duplicate; non-chain results unaffected; `CONTRACT_VERSION` 1.14.0; no schema/comparator/provider/OCR/scheduler/bridge/installer change) | Implemented in source and tested (P1–P4 snapshot/legacy deleted/missing-generation, P5 unchanged, P6 same-page depth control, P7 same-value different element, P8/P10 re-created chain then fresh recovery, P9 non-chain specification; 10 focused passes; baseline proof 7 failed/3 passed; complete Python 2279 passed/13 skipped; desktop 103/103); unreleased, not pushed, not independently reviewed; classify `OFFLINE CORE 1R-G IMPLEMENTATION PASSED — READY FOR TARGETED ACCEPTANCE` as an implementer's self-assessment only | `review_contract.py`, `index_store.py`, `tagged_dimensions.py`, `skill_dimension.py`, `tests/test_offline_core1rg.py`, `PHASE55_OFFLINE_CORE1RG_2026-10-26.md` |
| **Offline Core 2 — standalone full review and universal input accountability** (the `heild` desktop action sends an explicit typed offline-full-review/OCR profile; `extract → index → detect → visual` enables V1 native/OCR-assisted comparison and keeps V2 native-equivalent; additive schema v18 `run_inputs`/`run_input_pages` gives every selected occurrence a durable disposition, including duplicate content, unsupported non-PDF, corrupt, encrypted, zero-page and disappeared inputs; status/contract/PDF expose reconciliation separately from engineering comprehension; resume reuses completed detection and OCR cache; real local pinned OCR produces an OCR-assisted V1 finding with no provider/network) | Implemented in source and isolated qualification (cases A–H, exact run IDs, socket-blocked OCR, pause/resume, repeatability); unreleased, not pushed, not independently reviewed; actual installed GUI action not automated; classify `OFFLINE CORE 2 IMPLEMENTATION PASSED — READY FOR INDEPENDENT END-TO-END ACCEPTANCE` as an implementer's self-assessment only | `input_accountability.py`, `offline_review.py`, `controller.py`, `storage.py`, `review_contract.py`, `report_pdf.py`, `bim_bridge.py`, `jobs.rs`, `commands.rs`, `verkefni.ts`, `nidurstodur.ts`, `tests/test_offline_core2_*.py`, `tools/offline_core2_qualification.py`, `snapshots/offline_core2/qualification-2026-10-26.json`, `PHASE56_OFFLINE_CORE2_2026-10-26.md` |
| **CORE 3A — first same-sheet cross-view engineering comparison** (bounded V1 native type-level S-mark comparison between two unambiguously identified closed-frame views on one sheet; same explicit mark/class/property/direction, compatible printed scale/unit, the existing `compare_dimension_pairs` comparator and finding lifecycle; cross-view refusals fail closed and make coverage partial; the `view_references` note-based property gate remains closed; no schema, provider or OCR change) | Implemented in source, synthetic fixtures (matching/conflict/ambiguous/different-subject/unsupported/duplicate/source-change) and actual Tauri WebView2 GUI qualification; unreleased, not pushed, not independently reviewed; classify `CORE 3A IMPLEMENTED — READY FOR INDEPENDENT ENGINEERING VALIDATION` as an implementer's self-assessment only | `cross_view_comparison.py`, `native_dimension_comparison.py`, `skill_dimension.py`, `review_contract.py`, `desktop/src/views/verkefni.ts`, `tests/test_core3a_*.py`, `tests/_core3a_cross_view_fixture.py`, `CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md` |
| **CORE 3A-R — cross-view evidence correctness, coverage and reporting repair** (pair evidence oriented to the actual comparator source/target with view/chain/scale moved together and re-validated; quarantined same-mark candidates recorded as durable coverage limitations without admission or findings; explicit distinct-view/view-pair/property-comparison counts; management and detailed PDF cross-view sections with full headings, values, units, coordinates and chain keys; `CONTRACT_VERSION` 1.19.0, V1 comparison 1.5.0, adapter 1.1.0, PDF 1.5.0; schema v18 and `INDEX_RULE_VERSION` 2.6.0 unchanged) | Implemented in source and focused regression tests (F1 both value orders/reversed enumeration/equal/repeat/source mutation/review preservation; F2 missing note/mm, ambiguous identity, duplicate chains, unrelated annotation, mixed valid/invalid subjects; F3 rendered long-heading PDFs and desktop counting labels); actual Tauri WebView2 GUI qualification; full Python 2339 passed/14 skipped, desktop 107/107; unreleased, not pushed, not independently reviewed; classify `CORE 3A-R IMPLEMENTED — READY FOR INDEPENDENT ACCEPTANCE` as an implementer's self-assessment only | `cross_view_comparison.py`, `native_dimension_comparison.py`, `analysis_coverage.py`, `detection.py`, `review_contract.py`, `report_pdf.py`, `desktop/src/views/verkefni.ts`, `desktop/src/i18n.ts`, `tests/test_core3ar_correction.py`, `CORE3AR_CORRECTION_AND_VALIDATION.md` |
| **CORE 3A-F — cross-view failure propagation correction** (a failed/stopped/interrupted same-sheet cross-view pass is an explicit engineering gap; detection completeness, `review_contract._engineering_coverage`, top-level coverage, Results stage visibility and both PDFs agree; completed passes with equal values, supported discrepancies or quarantined evidence keep their existing truth; inapplicable and legacy missing-metadata passes stay neutral; existing comparisons/findings/reviews are preserved and no finding is fabricated; `CONTRACT_VERSION` 1.20.0, PDF 1.5.1; no schema/comparator/admission/provider/OCR/bridge change) | Implemented in source and focused regression tests (10 scenarios including failed no-findings, failed after persisted findings, stopped/interrupted, legacy metadata and mixed V1/V2); actual Tauri WebView2 GUI qualification against isolated roots plus both PDFs from the same persisted run; full Python 2349 passed/14 skipped, desktop 109/109, Rust 165 passed/1 ignored; unreleased, not pushed, not independently reviewed; classify `CORE 3A-F IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE` as an implementer's self-assessment only | `native_dimension_comparison.py`, `detection.py`, `review_contract.py`, `report_pdf.py`, `desktop/src/views/verkefni.ts`, `desktop/src/i18n.ts`, `desktop/src/types.ts`, `tests/test_core3af_failure_propagation.py`, `CORE3AF_FAILURE_PROPAGATION_CORRECTION.md` |
| **CORE 3B — evidence-safe cross-revision engineering comparison** (one bounded V1 native type-level comparison between two explicitly identified revisions of the same printed base drawing; requires the same complete drawing number, distinct complete non-placeholder revisions, the same project and a positively agreeing drawing context, current source bytes, a shared explicit element mark and native printed-mm S-chains; reuses `skill_dimension.compare_dimension_pairs`, the existing evidence store and the finding lifecycle; an equal value is a completed comparison, a changed value is a `revision_dimension_change` advisory, never a confirmed design defect; no chronological order is invented; ambiguity/unproven base/context/source/missing-or-quarantined evidence fails closed and makes coverage partial; V2 duplicate observations are preserved as provenance and are not counted as current defects; `CONTRACT_VERSION` 1.21.0, V1 native comparison 1.6.0, dimension skill 1.7.0, cross-revision adapter 1.0.0, PDF 1.5.2; schema v18 and `INDEX_RULE_VERSION` 2.6.0 unchanged; no schema/comparator/provider/OCR/scheduler/bridge/installer change) | Implemented in source and tested with 21 focused synthetic scenarios (equal, changed, reversed orientation, unproven/ambiguous/placeholder revisions, unrelated identifiers, different marks/properties, duplicate chains, units, same-revision preservation, source mutation, repeat/review preservation, three revisions, bounded pairs, failure coverage, quarantine, PDFs) plus the full 2370-test Python suite, desktop contracts, Rust and packaging checks; actual Tauri/WebView2 GUI qualification against isolated roots with four projects, current-vs-history comparison counts, accepted-review preservation, source-mutation/restore currentness and both PDFs from the same persisted run; the native Save As dialog was not automated; unreleased, not pushed, not independently reviewed | `native_dimension_comparison.py`, `skill_dimension.py`, `constants.py`, `review_contract.py`, `detection.py`, `report_pdf.py`, `desktop/src/views/verkefni.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/views/teikningayfirferd.ts`, `desktop/src/types.ts`, `desktop/src/i18n.ts`, `tests/test_core3b_cross_revision.py`, `tests/_core3b_revision_fixture.py`, `snapshots/core3b/`, `CORE3B_CROSS_REVISION_IMPLEMENTATION.md` |
| **CORE 3B-R — cross-revision printed-identity authority and provenance correction** (cross-revision admission now requires the complete, non-placeholder, unambiguous printed title-block identifier on both pages and never treats a filename-only identity or a persisted competing-title-block ambiguity as a base drawing; missing and ambiguous printed identities are distinct persisted refusals; refusals create no finding and make engineering coverage partial; exact page-pair provenance records both printed/normalized identifiers, filename context, agreement, ambiguity evaluation and admission reason; comparator reorientation moves identity provenance with the sides; `CONTRACT_VERSION` 1.22.0, V1 native comparison 1.7.0, cross-revision adapter 1.1.0, PDF 1.5.3; `COVERAGE_VERSION` 1.6.0, dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged; no comparator/parser/provider/OCR/scheduler/bridge/installer change) | Implemented in source and tested with 31 focused synthetic scenarios (filename-only, competing printed numbers, mixed printed/filename, placeholder, equal/changed printed pairs, different filenames, different bases, same revision, conflicting context, unavailable source, three revisions, reversed provenance, repeat/resume, valid-plus-invalid, human-review preservation, PDFs) plus the full 2380-pass/14-skip Python suite, desktop contracts, Rust 165-pass/1-ignore and packaging checks; actual Tauri/WebView2 GUI qualification against isolated synthetic roots through the normal offline Full Review action, with filename-only and competing identities refused, the valid printed pair admitted, equal values producing no finding, and Results/PDFs agreeing with the persisted contract; the native Save As dialog was not automated; unreleased, not pushed, not independently reviewed | `native_dimension_comparison.py`, `review_contract.py`, `report_pdf.py`, `tests/test_core3b_cross_revision.py`, `tests/_core3b_revision_fixture.py`, `snapshots/core3br/`, `CORE3BR_IDENTITY_CORRECTION.md` |
| **CORE 3B-F — OCR identity authority and Full Review visual-resume correction** (cross-revision admission now also requires native/fused printed-identity authority and native per-field revision/project evidence; OCR-only identity, missing/unverified origin and a native base with an OCR-read required field are distinct refusals that create no revision finding and leave coverage partial; the identity evidence additively persists per-field origins; the V1 visual step consults the persisted `phase=full` checkpoint before forwarding `--resume`, so a comparison-only checkpoint no longer fails with `VisualRunNotFoundError` while genuine resume compatibility remains fail-closed; the job failure card shows the failed step and the Icelandic error while technical detail stays in logs; `CONTRACT_VERSION` 1.23.0, V1 native comparison 1.8.0, cross-revision adapter 1.2.0, PDF 1.5.4; `COVERAGE_VERSION` 1.6.0, dimension skill 1.7.0, `INDEX_RULE_VERSION` 2.6.0 and schema v18 unchanged; no new comparator/provider/OCR/scheduler/installer path) | Implemented in source and tested with 39 Core 3B scenarios plus 2 phase-scope resume tests, the full 2390-pass/14-skip Python suite, desktop 115/115 layout plus typecheck/analysis, Rust 171-pass/1-ignore and all packaging guards; actual Tauri/WebView2 source-app qualification against isolated synthetic roots: normal V2 fresh full review produced two V1 revision findings with V2 partial and zero external requests, a visible-UI V1 resume with a comparison-only checkpoint created a real full visual pass (3/3 tasks, `scripted_fixture`, `is_live=0`) and preserved both findings, OCR-only and mixed-origin projects refused with partial coverage and correct persisted reasons, and both PDFs carried the refusal/revision text; one first V1 run accidentally used the configured DeepSeek provider with synthetic PDFs only, disclosed in the report and excluded from the no-network claim; unreleased, not pushed, not independently reviewed | `native_dimension_comparison.py`, `drawing_identity.py`, `detection.py`, `review_contract.py`, `report_pdf.py`, `visual_controller.py`, `desktop/bridge/bim_bridge.py`, `desktop/src-tauri/src/jobs.rs`, `desktop/src/views/verkefni.ts`, `desktop/src/i18n.ts`, `tests/test_core3b_cross_revision.py`, `tests/test_core3bf_resume_phase.py`, `snapshots/core3bf/`, `CORE3BF_IDENTITY_AND_RESUME_CORRECTION.md` |
| **CORE-Q12R2 — cross-page grid-system correspondence evidence integrity** (read-only; production projection `GRID_CORRESPONDENCE_VERSION` 1.2.0 requires a genuine non-empty shared-target page/identifier set, rejects placeholder/empty discipline and printed identifiers, and records deterministic project/discipline/drawing-identity equality witnesses; the evidence verifier independently re-derives the confirmed span claims and all CORE-Q11 readiness totals from the authoritative Q11 records, rejects modified source readiness, empty shared-target evidence, page/system authority disagreement and altered summaries; no comparison, finding, subject identity, review, schema, Results/PDF, provider, OCR/VLM, installer or installed-data change) | Implemented in source and focused production-PDF/verifier tests; unreleased; independently reviewed (uncommitted review: APPROVE, no findings) and recorded in the local CORE-Q12 checkpoint | `bim_review_engine/bim_engine/grid_correspondence.py`, `bim_review_engine/tests/test_core_q12_*.py`, `snapshots/core_q12/`, `CORE_Q12_CROSS_PAGE_GRID_CORRESPONDENCE_RESULT.md` |
| **GENERALIZATION-4A — duplicate-submission correspondence integration** (a value-blind correspondence adapter admits two different source documents as duplicate submissions of the same sheet from native project/title/scale, distinct submission dates and source hashes, a calibrated page-structure floor and one unique exact native dimension geometry; feeds the unchanged `compare_dimension_pairs` through the existing comparison/finding/Results/PDF/assistant path; equal values create no finding, a changed value is an advisory inquiry, and printed identity is never invented or silently promoted; `DUPLICATE_SUBMISSION_VERSION` 1.0.0, V1 native comparison 1.15.0, `CONTRACT_VERSION` 1.34.0, PDF 1.5.10; `INDEX_RULE_VERSION` 2.9.7 and schema v18 unchanged; one real archive equality persisted and displayed in the source Tauri/WebView2 app; 19 synthetic qualification tests; not arbitrary drawing-set generalization) | Implemented in source, unreleased, not pushed, not independently reviewed; self-assessed `IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW` | `bim_review_engine/bim_engine/duplicate_submission.py`, `native_dimension_comparison.py`, `review_contract.py`, `report_pdf.py`, `drawing_evidence.py`, `desktop/src/views/nidurstodur.ts`, `desktop/src/types.ts`, `desktop/src/i18n.ts`, `bim_review_engine/tests/test_generalization_4a_duplicate_submission.py`, `GENERALIZATION_4A_INTEGRATION_ACCEPTANCE.md`, `GENERALIZATION_4A_COMPARISON_EVIDENCE.json`, `snapshots/generalization_4a/` |
| **GENERALIZATION-4C — termination-grounded dimension membership and value-independent subject binding** (every annotation persists explicit A–G evidence stages and a geometry-only subject identity in the existing `dimension_annotations.evidence_json`; a gutter label may be attributed from its measured dimension line, both terminations and extension-line far endpoints when that geometry belongs to exactly one `geometry_cluster` view, while a crossing/multi-view dimension is refused; generic geometry remains `generic_geometric_span` and is never labelled wall/beam/column/opening; stage D never implies stage E/F/G; the printed value is documentary and never selects the subject; `SUBJECT_BINDING_VERSION` 1.0.0, `EVIDENCE_STAGE_VERSION` 1.0.0, `DIMENSION_ANNOTATION_VERSION` 2.11.0; `INDEX_RULE_VERSION` 2.9.7 and schema v18 unchanged; no comparator, evidence-store, provider, OCR, VLM, scheduler, bridge, installer or installed-data change) | Implemented in source, unreleased, not pushed, not independently reviewed; real corpus 2,453 annotations → 618 stage-B / 257 stage-C / **82 admitted value-independent stage-D geometric subjects** (0 in G4B), 82 distinct identities, 0 collisions, 0 stage-E semantic subjects (withheld), 0 false comparisons/findings, 1 preserved G4A equality; 82/82 stage-D source audit; 18 real ground-truth cases from 5 families + 4 synthetic adversarial; 16 new tests, focused 172 passed including G4C, OCR 172 passed/9 skipped; isolated Tauri/WebView2 app 20/20 pages, 0 findings/comparisons, truthful partial coverage, both reports built; self-assessed `IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW` | `bim_review_engine/bim_engine/dimension_subject_binding.py`, `dimension_annotations.py`, `tests/test_generalization_4c_subject_binding.py`, `GENERALIZATION_4C_SUBJECT_BINDING_ACCEPTANCE.md`, `GENERALIZATION_4C_GROUND_TRUTH.json`, `GENERALIZATION_4C_SUBJECT_EVIDENCE.json`, `snapshots/generalization_4c/` |
| **GENERALIZATION-4D — leader-connected component semantics and stage-D evidence correction** (one bounded value-independent stage-E rule: a dimension may bind to a component only when an explicit printed profile-size or material/thickness designation is connected by a real native leader to the exact closed footprint whose extent the admitted stage-D dimension measures; a leader crossing the footprint is refused and two different designations on one footprint are an explicit ambiguity; the raw label is preserved, identity is `COMPONENT:<view>:<LABEL>`, property `component_extent_along_annotation_axis`, direction is part of the key, and comparison admission stays false; termination selection now ranks an extension line by its own anchor coordinate and stage D fails closed when the anchors do not bound the recorded span; stage F is prepared but withheld; `DIMENSION_ANNOTATION_VERSION` 2.12.0, `SUBJECT_BINDING_VERSION` 1.1.0, `EVIDENCE_STAGE_VERSION` 1.1.0, `INDEX_RULE_VERSION` 2.9.8, contract 1.34.0 and schema v18; no new parser, semantic database, comparator, provider, OCR/VLM, scheduler, bridge, installer or installed-data change) | Implemented in source, uncommitted, unreleased, not pushed, not independently reviewed; real corpus 80 stage-D + **2 stage-E** rows (one F.3 component, 90 mm and 200 mm face extents), 2 F.2 competing-designation refusals, 82/82 stage-D source-consistent after correcting six baseline anchor mismatches, 0 new comparisons/findings, preserved G4A 1445 mm equality; stage F **not established**, cross-family transfer **not proven**; actual source Tauri/WebView2 app displayed stage E and the subject; self-assessed `IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW` | `bim_review_engine/bim_engine/dimension_annotations.py`, `dimension_subject_binding.py`, `constants.py`, `tests/test_generalization_4d_leader_component.py`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`, `GENERALIZATION_4D_SEMANTIC_BINDING_ACCEPTANCE.md`, `GENERALIZATION_4D_GROUND_TRUTH.json`, `GENERALIZATION_4D_SEMANTIC_EVIDENCE.json`, `snapshots/generalization_4d/` |
| **GENERALIZATION-4F — source-pointer subject localization and cross-view engineering correspondence** (an admitted printed callout's native pointer is localized to real source drawing geometry by the new `source_pointer.py`; the callout's own leader is excluded, component/region/ambiguous/no-contact states are explicit, and a nearest element is never chosen by proximity alone; a source stage-E subject is considered only when its persisted footprint is the pointer-localized component, and a region/assembly outcome is recorded truthfully without subject identity or comparison; the read-only projection, bridge, Results view-reference inspector and DEV dimension inspector expose the stage-F scope and source-pointer status; `SOURCE_POINTER_VERSION` 1.0.0, `SUBJECT_BINDING_VERSION`/`EVIDENCE_STAGE_VERSION` 1.3.0, `VIEW_REFERENCE_VERSION` 1.3.0, `DIMENSION_ANNOTATION_VERSION` 2.14.0, `INDEX_RULE_VERSION` 2.9.10; `PRINTED_CALLOUT_VERSION` 1.0.0, contract 1.35.0 and schema v18 unchanged; no comparator/provider/OCR/VLM/scheduler/installer change) | Implemented in source, uncommitted, unreleased, not pushed, not independently reviewed; real corpus 2,453 annotations / 82 supported / 496 views / 5 callouts unchanged, the 2 F.3 target annotations move from withheld to **region/assembly correspondence**, 0 same-subject admissions, 1 preserved G4A 1445 mm equality, 0 comparisons/findings; 24 synthetic production-pipeline tests; actual source Tauri/WebView2 app showed the F.3 source-pointer/region status, a truthful comparison refusal, a 0-comparison assistant answer, project isolation, restart persistence and both report builders; self-assessed `IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW` | `bim_review_engine/bim_engine/source_pointer.py`, `dimension_subject_binding.py`, `dimension_annotations.py`, `view_references.py`, `desktop/bridge/bim_bridge.py`, `desktop/src/types.ts`, `desktop/src/views/nidurstodur.ts`, `desktop/src/i18n.ts`, `bim_review_engine/tests/test_generalization_4f_source_pointer.py`, `GENERALIZATION_4F_SOURCE_TARGET_ACCEPTANCE.md`, `GENERALIZATION_4F_GROUND_TRUTH.json`, `GENERALIZATION_4F_CORRESPONDENCE_EVIDENCE.json`, `snapshots/generalization_4f/` |
| **GENERALIZATION-4H — engineering authority audit and review coverage** (audits the G4G 13→289 navigation change: 288 cross-drawing + 1 same-drawing occurrences over 244 distinct relationships, 744/744 resolved targets match the printed reference identifier, 45 repeated occurrences have distinct printed boxes; requires proven native/fused printed authority before accepting a cross-drawing revision difference, so filename/OCR/legacy bases fail closed; the drawing-set review no longer re-opens admitted cross-drawing revision-difference links as revision conflicts, correcting `references_needing_review` 467→191 and `revision_conflict_records` 276→0 while preserving 289 links / 244 pairs / 0 subjects / 0 comparisons; audits the 13 type-level comparisons as 5 distinct claims and adds annotation-status/stage-D/E denominators, distinct-claim and type-level presentation, a why-not-more block, navigation-only reference wording and a zero-findings-is-not-clean note; `VIEW_REFERENCE_VERSION` 1.5.0, `DRAWING_SET_REVIEW_VERSION` 1.1.0, `COVERAGE_VERSION` 1.8.0, `CONTRACT_VERSION` 1.37.0, `REPORT_VERSION` 1.5.11; schema v18 and `INDEX_RULE_VERSION` 2.9.10 unchanged) | Implemented in source, uncommitted, unreleased, not independently reviewed; 288 focused Python + 109 report/assistant tests; isolated per-file full suite 255 files / 3,054 passed / 9 skipped / 3 known baseline failures (1 run_liveness socket audit, 2 OCR title-block identity); Rust 173+3 (1 ignored), desktop typecheck + 146/146 layout, packaging gates; source Tauri/WebView2 isolated acceptance with both PDFs, restart and project isolation; native Save As, installed/frozen GUI and human qualification NOT VERIFIED; adds a six-case pending drafter package and evaluation worksheet; no provider/OCR/VLM/installer/release/push | `bim_review_engine/bim_engine/view_references.py`, `drawing_set_review.py`, `analysis_coverage.py`, `review_contract.py`, `report_pdf.py`, `review_assistant.py`, `desktop/src/views/nidurstodur.ts`, `desktop/src/types.ts`, `desktop/src/i18n.ts`, `bim_review_engine/tests/test_generalization_4h_authority.py`, `GENERALIZATION_4H_AUTHORITY_AUDIT.md`, `GENERALIZATION_4H_REVIEW_COVERAGE.md`, `GENERALIZATION_4H_DRAFTER_QUALIFICATION.md`, `snapshots/generalization_4h/` |
| Reference / marker extraction and reference resolution | Implemented, tested | `references.py`, `reconcile.py` |
| Deterministic discrepancy rules + findings + human review | Implemented, tested | `rules.py`, `detection.py`, `findings*.py`, `review_*.py` |
| **Results bulk review and multi-selection** (explicit `Velja margar`, stable-identity Ctrl/Shift selection, list-scoped keyboard behavior, atomic four-decision bulk reviewer action, optional shared note with per-finding note preservation, eligible/ineligible confirmation, authoritative refresh, and the same filter-preserving visibility as single review) | Implemented in source; native Tauri/WebView2 and persistence acceptance recorded; released in 0.9.5, not independently reviewed | `desktop/src/review_multiselect.ts`, `desktop/src/views/teikningayfirferd.ts`, `desktop/src/state.ts`, `desktop/src-tauri/src/commands.rs`, `desktop/bridge/bim_bridge.py`, `bim_engine/review_mutation.py`, `tests/test_bulk_review.py`, `snapshots/bulk_review/`, `BULK_REVIEW_RELEASE_ACCEPTANCE.md` |
| **Unified single and bulk review visibility** (a persisted rejection leaves Virkar/Óyfirfarið but remains visible in Allar and Hafnað; both single and bulk review preserve the chosen filter, keep the selected finding and marked PDF evidence under Allar, and refresh only from the authoritative persisted write; no second review state or filter rewrite) | Implemented in source and actual Tauri/WebView2 acceptance; released in 0.9.5, not independently reviewed | `desktop/src/findings.ts`, `desktop/src/state.ts`, `desktop/scripts/review_list_test.mjs`, `desktop/scripts/layout_contract_test.mjs`, `REVIEW_VISIBILITY_CONSISTENCY_ACCEPTANCE.md`, `snapshots/review_visibility_unification/` |
| Provider-neutral visual analysis (planner/controller/executor) | Implemented, tested | `visual_*.py` |
| Concurrent DeepSeek execution, bounded concurrency, pause/stop/resume, crash recovery | Implemented, tested | `visual_controller.py`, `jobs.rs`, `job_object.rs` |
| Versioned Engineering Skills + deterministic skill router | Implemented, tested | `skills.py`, `skill_dimension.py`, `skill_evidence.py`, `skill_router.py` |
| **V2 canonical evidence foundation** (off by default; canonical `DrawingModel`, provenance-complete evidence envelopes, orchestrator contracts) | Implemented (Phases 1–2), tested | `evidence_envelope.py`, `drawing_model.py`, `orchestration.py` |
| **V2 native evidence integration & semantic corroboration** (off by default; native-PDF→canonical adapters, replayable fail-closed semantic verification) | Implemented (Phase 2), tested | `native_evidence.py`, `semantic_corroboration.py` |
| **V2 evidence-driven specialist planning & routing** (off by default; evidence-derived requirements, both-endpoint prerequisites, dependency-ordered deterministic specialists, reproducible coverage/decision record, follow-up proposals) | Implemented (Phase 3), tested | `specialist_planning.py` |
| **V2 visual-to-element binding** (off by default; a dimension value is bound to a grid span only when the bounding axis labels are located in the same acquisition — verified deterministically, never asserted; context-aware localized crop; per-stage pipeline diagnostics; advisory model-followup policy) | Implemented (correction), tested | `v2_element_binding.py`, `v2_pipeline_diagnostics.py`, `skill_dimension.py`, `v2_localized_inspection.py` |
| **Cross-drawing intelligence** (deterministic graph projection) | Implemented (Phase 9), tested | `cross_drawing.py` |
| **Printed view-to-view references** (read-only inspector in DEV and installed MAIN: printed callout → unique printed target view, source/target evidence, type-level context, explicit refusals; no comparison admission) | Implemented (Phases 20/23), tested | `view_references.py`, `bim_bridge.py`, `commands.rs`, `nidurstodur.ts`, `PHASE20_VIEW_REFERENCES_REPORT_2026-10-18.md` |
| **Validated cross-view evidence** (marker/heading-kind evidence, source-callout and target-note highlighting, competing scale declarations, bounded ambiguous/refused lists; 70-link developer review) | Implemented (Phase 21), tested | `view_references.py`, `drawing_views.py`, `dimension_annotations.py`, `bim_bridge.py`, `nidurstodur.ts`, `PHASE21_VIEW_REFERENCE_VALIDATION_REPORT_2026-10-19.md` |
| **Drawing-set reference coverage review** (grouped missing/variant/ambiguous/ungrounded references, exact source PDF evidence, no design-error inference, no new Findings class; read-only and available in installed MAIN) | Implemented (Phases 22/23), tested | `drawing_set_review.py`, `bim_bridge.py`, `nidurstodur.ts`, `PHASE22_DRAWING_SET_REFERENCE_REVIEW_2026-10-19.md` |
| **116-document offline rehearsal** (116 distinct synthetic PDFs through the production pipeline + DEV specialist layer; measured recall/false-positives, finiteness, cancel/replay) | Implemented (Phase 11), tested | `tools/phase116_rehearsal.py`, `tests/test_phase116_rehearsal.py` |
| **Document inventory in the review workspace** (every registered drawing with status, identifier and processed vs incomplete page counts) | Implemented (Phase 11), tested | `review_contract.py`, `desktop/src/views/nidurstodur.ts` |
| **Review navigation preservation** (Results → Drawing Review → back restores the exact project-scoped scroll position, filters, search and selected finding; no timer-based restore; cannot cross project boundaries) | Implemented (Phase 24), tested | `desktop/src/navigation.ts`, `desktop/src/main.ts`, `desktop/src/state.ts`, `desktop/src/views/nidurstodur.ts` |
| **Active review list and optional reviewer notes** (Athugasemdir defaults to Virkar, hiding saved rejections without deleting them; Allar/Hafnað views; row status shows saved decision beside the original class; an empty note is optional and persisted as no note; selection/count/navigation follow a rejection after a successful save without changing the chosen view; single and bulk review share the same filter-preserving visibility; no schema/engine/report change) | Implemented in source, focused regression + browser demo workflow; unreleased, not independently reviewed | `desktop/src/findings.ts`, `desktop/src/state.ts`, `desktop/src/views/teikningayfirferd.ts`, `desktop/src/i18n.ts`, `desktop/scripts/review_list_test.mjs`, `bim_review_engine/tests/test_phase5c_review.py`, `REVIEW_FINDINGS_LIST_AND_OPTIONAL_NOTES_RESULT.md` |
| **Local OCR in the automatic project-metadata draft** (native PDF text first; pinned local OCR fills only missing required title-block fields on image-only/mixed/rotated sheets; per-field `pdf_text` vs `ocr` provenance; native values always win; OCR capped at 0.80 and shown as confirmable suggestions; no provider/API key/network/Full Review; bounded sample, no OCR after metadata is established; no schema/report/comparator change) | Implemented in source, focused fake + real pinned-model tests and actual isolated Tauri/WebView2 wizard proof; unreleased, not independently reviewed | `bim_review_engine/bim_engine/project_metadata.py`, `bim_review_engine/tests/test_wp1_project_metadata_ocr.py`, `bim_review_engine/tests/test_wp1_project_metadata_ocr_real.py`, `desktop/bridge/bim_bridge.py`, `desktop/src-tauri/src/commands.rs`, `desktop/src/views/verkefni.ts`, `desktop/src/wizard_helpers.ts`, `desktop/src/types.ts`, `WP1_LOCAL_OCR_PROJECT_METADATA_RESULT.md` |
| **Rotation-aware native dimension geometry** (`/Rotate` 0/90/180/270 vector primitives preserved in the stored CropBox frame; displayed H/V orientation and title-block/scale-bar layout interpreted through `PageCoordinateFrame`; persisted evidence anchors stay stored-frame; legacy rotated pages re-queued; rotated page with no vectors records current empty geometry; no schema/comparator/provider change) | Implemented in source, focused synthetic + real 17184 rotated-page tests; unreleased, not independently reviewed | `bim_review_engine/bim_engine/extraction.py`, `tagged_dimensions.py`, `dimension_annotations.py`, `drawing_views.py`, `indexing.py`, `controller.py`, `storage.py`, `skill_dimension.py`, `bim_review_engine/tests/test_wp2a_rotation_geometry.py`, `WP2A_ROTATION_GEOMETRY_RESULT.md` |
| **Non-grid element-to-dimension binding** (WP2B: a native printed structural profile `HEB160` alongside an admitted elongated member strip labels its drawn transverse extent; type-level `member_transverse_extent`, advisory only; profile inside a bay/opening/member, span dimensions, material/clear notes, nested columns and OCR-only labels refused; no schema/comparator/provider change) | Implemented in source, synthetic production-path + focused negative tests and the real 44-sheet 17184 measurement; unreleased, not independently reviewed | `bim_review_engine/bim_engine/dimension_annotations.py`, `skill_dimension.py`, `native_dimension_comparison.py`, `review_contract.py`, `bim_review_engine/tests/test_member_profile_binding.py`, `WP2B_NON_GRID_BINDING_RESULT.md` |
| **Controlled local VLM assistance** (WP4A: Qwen3-VL-2B-Instruct through a bundled llama.cpp loopback runtime and the existing `VisualModelProvider` contract; only ambiguous/refused dimension→subject associations with a computed candidate allowlist are asked; every answer is strictly parsed and recorded as advisory `VISUAL CANDIDATE — NOT ENGINEERING VERIFIED`; no cloud provider, no API key, no comparison/finding created; content-addressed report cache and pause/stop gate) | Implemented in source, synthetic production-path tests + real local inference on the 6-sheet WP3 evidence; unreleased, not packaged, not independently reviewed; no additional admissible engineering value was demonstrated on that corpus | `bim_review_engine/bim_engine/local_vlm.py`, `vlm_assist.py`, `vision.py`, `offline_review.py`, `review_contract.py`, `bim_review_engine/tests/test_wp4a_local_vlm.py`, `desktop/bridge/bim_bridge.py`, `snapshots/wp4a/`, `WP4A_CONTROLLED_LOCAL_VLM_INTEGRATION_RESULT.md` |
| **Evidence-completable VLM assistance** (WP4B: footprint-relative element-mark binding recovers real type marks printed in the near-edge band of an admitted closed pad; benefit-aware deterministic VLM task classification/priority with no model-supplied priority; every eligible question on both real corpora is advisory-only and admissions stay 0; no schema/comparator/provider/OCR-model/installer change) | Implemented in source, function + production-pipeline negative tests, real 44-sheet before/after (+8 subjects, +3 equal comparisons, 0 new findings), real 6-sheet re-index, real local VLM rerun and cache check; unreleased, not independently reviewed; **VLM-assisted engineering value remains unproven** | `bim_review_engine/bim_engine/dimension_annotations.py`, `vlm_assist.py`, `native_dimension_comparison.py`, `review_contract.py`, `bim_review_engine/tests/test_wp4b_evidence_completion.py`, `bim_review_engine/tests/test_wp4a_local_vlm.py`, `snapshots/wp4b/`, `WP4B_EVIDENCE_COMPLETABLE_VLM_RESULT.md` |
| **Grounded review assistant** (WP6B + WP6-C-R + CORE-AI-6 + CORE-AI-6R + CORE-AI-7 + CORE-AI-8 + CORE-RESULTS-9: “Spyrja um yfirferðina” in Results; explicit Icelandic intent contract over the existing review contract; authoritative counts, review-status and coverage honesty; drawing/mark scoping and refusal of unknown references; stale-source and stale-answer warnings; optional validated selected-finding/comparison context for explain/status/evidence/drawing/admission/open questions; finding/comparison navigation reuses the existing workspace and two-sided modal and revalidates the current project/run/record; context changes preserve the engine-unavailable notice and clear the previous comparison-row highlight; the two read-only evidence projections are reused per materialized contract and the DEV-only dimension inspector is explicit-load, so a cold Results open no longer queues the assistant behind duplicate bridge processes; a contract-bound projection guard refuses a reload after a fresh review moves the project's stored run id, so new-run evidence can never be displayed under the previous run; no model, provider, network or second database; WP6A found no safe deterministic scanned-drawing improvement) | Implemented in source, 71 assistant tests (50 WP6 + 21 CORE-AI-6), desktop context/navigation contract tests, a real bridge subprocess with selected-record context, an actual isolated Tauri/WebView2 source-app acceptance of the complete contextual finding/comparison path, a deterministic bridge-queue probe (8.567 s → 1.489 s) and native cold ask 37.9 s → ~3.08 s median with 0 console/page/request errors; CORE-AI-8 reproduced and corrected a run-identity projection mix, qualified all six read-only commands (2.51× concurrent bridge wall, 0 failures, 0 writer-interleaving errors) and kept the blocking command model; CORE-RESULTS-9 then verified the already implemented finding-evidence experience in the actual Tauri/WebView2 source app on an isolated synthetic production-pipeline fixture: correct finding row and accepted review state, both source/target PDFs with recorded point markers, evidence drawing/page/path/provenance agreement, a selected-finding evidence answer that used only persisted facts, the existing finding navigation, and no cross-finding, cross-project or post-refresh run leakage (8/8 journeys, 0 console/page/request errors); no model integration; unreleased, not independently reviewed; **no scanned-raster comparison admission and no installed/frozen GUI proof**; 3 pre-existing `test:layout:browser` `verkefni` closed-details audit failures remain outside this scope | `bim_review_engine/bim_engine/review_assistant.py`, `bim_review_engine/tests/test_wp6_review_assistant.py`, `bim_review_engine/tests/test_core_ai_6_context_assistant.py`, `desktop/src/assistant_context.ts`, `desktop/src/assistant_state.ts`, `desktop/bridge/bim_bridge.py`, `desktop/src-tauri/src/commands.rs`, `desktop/src/views/nidurstodur.ts`, `desktop/scripts/assistant_contract_test.mjs`, `desktop/scripts/assistant_context_test.mjs`, `desktop/scripts/assistant_state_test.mjs`, `desktop/scripts/layout_contract_test.mjs`, `snapshots/core_ai_6/`, `snapshots/core_ai_6r/`, `snapshots/core_ai_7/`, `CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`, `CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md`, `CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`, `CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md`, `snapshots/core_results_9/`, `WP6_ENGINEERING_COVERAGE_AND_REVIEW_ASSISTANT_RESULT.md`, `WP6CR_ADVERSARIAL_REVIEW_CORRECTIONS_RESULT.md` |
| **Integrated V2 engineering review** (the installed release runs it automatically for a full review; the ordinary user does not choose native vs AI; findings persist into the existing `visual_findings` contract; a partial result is never shown as complete) | Implemented, tested; production-enabled in 0.6.13 | `v2_analysis_mode.py`, `v2_dev_runtime.py`, `v2_finding_materialization.py`, `bim_bridge.py`, `jobs.rs`, `commands.rs`, `nidurstodur.ts` |
| PDF reporting (two experiences: management overview and detailed engineering report; selectable neutral / Verkís template; both include Phase 22 reference review and exact `Bls. X af Y` pagination; current-vs-stale comparisons are separated, changed/unavailable sources are explicit, and native Save As/Open/Cancel are exercised on an isolated synthetic run) | Implemented (Phase 23), tested; CORE-REPORTS-1 verified report 1.5.8 / contract 1.32.1, 13 synthetic variants and actual Tauri/WebView2 export; installed/frozen GUI export not verified | `report_pdf.py`, `findings_report.py`, `CORE_REPORTS_1_PDF_REPORTING_ACCEPTANCE.md`, `snapshots/core_reports_1/`, `PDF_EXPORT_UPGRADE_REPORT.md`, `PHASE23_MAIN_RELEASE_HANDOVER_2026-10-19.md` |
| Authentic Verkís report branding and Icelandic presentation | Implemented (Phases 25/27): exact operator-supplied logo on every report page, hash-verified and packaged; shared UI/PDF Icelandic state/reason/reference-status contract; equal-comparison wording separated from design approval; drawing-set reference statuses localized in both UI and detailed PDF; approved em dash preserved | `bim_engine/assets/verkis-logo.png`, `desktop/src/presentation_is.json`, `bim_engine/presentation_is.py`, `bim_engine/report_pdf.py`, `PHASE25_PROFESSIONAL_FINISH_AND_BRANDING_2026-10-19.md`, `PHASE27_PDF_REFERENCE_LOCALIZATION_2026-10-19.md` |
| **Safe project lifecycle**: remove from application vs permanent delete | Implemented (Phase 10), tested | `deletion.rs`, `commands.rs` |
| **Orphaned project data discovery & cleanup** | Implemented (Phase 10), tested | `orphans.rs`, `components/settings.ts` |
| **Clean re-import & fresh skill-enabled analysis** | Implemented, documented | `commands.rs`, `visual_controller.py`, `skill_router.py` |
| Installed DEV NSIS qualification | **0.5.3 / phase29-offline-trial-20261019** installed, hash-verified, exercised and silently uninstalled; DEV data root preserved; MAIN 0.7.6 untouched | `build_release.ps1`, `dist/qualification/` |
| MAIN release integration | **0.7.6** installed, tagged `v0.7.6` → `ab474c1`, and hash-verified; source documentation HEAD `ce6b770`. Corrects the Phase 26 detailed-PDF reference-status localization and restores the approved em dash typography. | `bim_engine/report_pdf.py`, `desktop/src/presentation_is.json`, `dist/phase6c/release/Teikningayfirferd-Setup-0.7.6-x64.exe` |
| Self-contained offline test installer (Phase 29) | **0.7.7** built from `eacb46e` with `-OfflineWebView2`: one 261,295,544-byte NSIS setup, SHA-256 `801DEEDC6B2F5B6EDC7A46C08ED54A1928189599EAF52B7FB76484F4F8E57876`, bundling WebView2 runtime 155.0.4283.62 (source wrapper 1.3.287.9, signature Valid). Payload and final engine verified; release-identity setup **not installed** on this host (would upgrade MAIN). Clean-machine qualification is **incomplete** because no clean Windows VM/sandbox is available; see `PHASE29_STANDALONE_OFFLINE_INSTALLER_2026-10-19.md`. | `build_release.ps1 -OfflineWebView2`, `dist/phase6c/release/` |
| USER distribution installer | **Not produced** (commercial distribution remains a separate milestone); the Phase 29 EXE is a private qualification artifact | — |

## Technology stack

- **Desktop shell:** Tauri 2 (Rust `x86_64-pc-windows-gnu`), TypeScript + Vite
  frontend (`desktop/`).
- **Analysis engine:** Python 3.12, frozen with PyInstaller to a single
  `bim_bridge.exe` sidecar (`bim_review_engine/`).
- **Persistence:** SQLite (WAL) with an ordered, additive schema migration chain.
- **Model provider:** DeepSeek vision (content-bound authorization, per-run
  consent, content fingerprint verification).

## Repository overview

```
bim_review_engine/          Python analysis engine (frozen at release)
  bim_engine/               engine modules
  tests/                    pytest suite (offline + live opt-in)
  tools/                    offline qualification/evaluation harnesses
desktop/                    Tauri 2 + TypeScript application
  src/                      TypeScript UI
  src-tauri/                Rust shell, bridge, jobs, IPC commands
  packaging/                PyInstaller spec + release publishing helpers
snapshots/                  qualification artifacts (immutable evidence)
dist/phase6c/release/       built NSIS installers + build manifests
build_release.ps1           one-command reproducible release build
PHASE*.md                   historical phase reports (preserved)
```

## Development prerequisites

See `BUILD.md` for the full list and setup. In short: Python 3.12 + PyMuPDF,
Node.js + npm, Rust with the GNU toolchain and MinGW-w64, the Tauri CLI, and
NSIS (only needed to build the installer).

The Stage 1 OCR tests, Stage 3 fusion tests and the qualification tool need an
**isolated** environment with the pinned OCR dependencies:

```powershell
cd bim_review_engine
python -m venv .venv-ocr
.venv-ocr\Scripts\python -m pip install -r requirements-ocr.txt pytest
.venv-ocr\Scripts\python -m pytest tests\test_ocr_policy.py tests\test_ocr_engine.py tests\test_ocr_storage.py tests\test_ocr_qualification.py tests\test_ocr_fusion.py tests\test_ocr_integration.py tests\test_ocr_remediation.py tests\test_stage3_remediation_2026_10_23.py tests\test_stage3_closure_2026_10_23.py tests\test_ocr_stage3_real.py -q
.venv-ocr\Scripts\python -m pytest tests\test_offline_core1.py tests\test_offline_core1_fixture.py tests\test_offline_core1r.py tests\test_offline_core1_real.py -q
.venv-ocr\Scripts\python -m pytest tests\test_offline_core2_accountability.py tests\test_offline_core2_full_review.py tests\test_offline_core2_real.py -q
.venv-ocr\Scripts\python tools\offline_core2_qualification.py --output snapshots\offline_core2\qualification-2026-10-26.json
.venv-ocr\Scripts\python -m bim_engine.ocr_qualification --workdir $env:TEMP\ocr-stage1 --json
.venv-ocr\Scripts\python tools\benchmark_stage3_remediation.py
# Matched source/render DPI large-page case (one process per case):
.venv-ocr\Scripts\python tools\benchmark_stage3_closure.py --label A1 --width-pt 2384 --height-pt 1684 --source-dpi 200 --fixture sparse --out snapshots\phase34-stage3-closure\bench-sparse-A1-200.json
```

Stage 3 closure benchmarks (sparse and line-work-heavy A1/A0 rasters at 120,
150 and 200 source DPI) are recorded in `snapshots/phase34-stage3-closure/` and
summarised in `PHASE35_STAGE3_CLOSURE_2026-10-23.md`.

The Stage 3 fusion path is **OFF by default**. An isolated development run must
set both `BIM_OCR_EXPERIMENTAL=1` (or `Config(ocr_experimental_enabled=True)`)
and `BIM_OCR_FUSION=1` (or `Config(ocr_fusion_enabled=True)`). The standard
engine requirements and frozen sidecar do **not** install OCR.

Offline Core 1/1R adds one explicit source CLI qualification switch that sets the
existing OCR flags and the V1 OCR-comparison flag for the normal analysis path:

```powershell
python -m bim_engine --data-dir <isolated-dir> --offline-ocr index --run-id <id>
python -m bim_engine --data-dir <isolated-dir> --offline-ocr detect --run-id <id>
```

Since Offline Core 2 the source desktop full review forwards its explicit
`--offline-full-review`/`--offline-ocr` profile through Rust to the bridge; an
installed/frozen 0.7.9 build is still not wired and fails closed without the
explicit OCR qualification marker. `ocr-status` reports local readiness without
inference or a provider. See `OPERATIONS.md` §21.1,
`PHASE49_OFFLINE_CORE1_2026-10-25.md`, `PHASE50_OFFLINE_CORE1R_2026-10-25.md` and
`PHASE56_OFFLINE_CORE2_2026-10-26.md`.

## Getting started

```powershell
# 1. Engine tests (offline, deterministic)
cd bim_review_engine
python -m pytest tests -q

# 2. Frontend typecheck + contracts
cd ..\desktop
npm install
npm run typecheck
npm run test:layout
npm run test:analysis
npm run test:analysis-copy
npm run test:localization
npm run test:state

# 3. Rust shell tests (needs MinGW on PATH)
cd src-tauri
$env:PATH = "C:\msys64\mingw64\bin;$env:PATH"
cargo test
```

## Documentation map

- [`ARCHITECTURE.md`](ARCHITECTURE.md) — system architecture and data flows.
- [`BUILD.md`](BUILD.md) — reproducible build instructions and release integrity.
- [`DEVELOPMENT.md`](DEVELOPMENT.md) — developer workflow and conventions.
- [`TESTING.md`](TESTING.md) — tests, fixtures, and acceptance criteria.
- [`PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md`](PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md)
  — Stage 1 offline OCR evidence and limitations.
- [`PHASE32_NATIVE_GENERALIZATION_STAGE2_2026-10-22.md`](PHASE32_NATIVE_GENERALIZATION_STAGE2_2026-10-22.md)
  — Stage 2 native title-block/identifier generalisation evidence and Stage 3 handover.
- [`PHASE33_OCR_FUSION_STAGE3_2026-10-22.md`](PHASE33_OCR_FUSION_STAGE3_2026-10-22.md)
  — Stage 3 experimental native/OCR fusion evidence, coverage semantics and
  explicit limitations.
- [`PHASE34_STAGE3_FINAL_GATE_2026-10-23.md`](PHASE34_STAGE3_FINAL_GATE_2026-10-23.md)
  — Stage 3 final gate (SELF-REVIEW): 19-item closure status, rotated/skewed
  raster results, coverage correctness blockers and narrow remediation list.
- [`PHASE35_STAGE3_CLOSURE_2026-10-23.md`](PHASE35_STAGE3_CLOSURE_2026-10-23.md)
  — Stage 3 F1–F10 closure matrix, real orientation/deskew evidence, A1/A0
  benchmarks at matched DPI and remaining limitations.
- [`PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md`](PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md)
  — pass-scoped identity/provenance (schema v17), admitted title-block conflict
  coverage, verified snapshot lifecycle/retention and narrow-closure evidence.
- [`PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md`](PHASE37_STAGE3_TWO_BLOCKER_2026-10-23.md)
  — final two-blocker closure: fail-closed historical v16 pass attribution and
  persisted ambiguity/partial coverage, with migration and persisted-row
  evidence.
- [`PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md`](PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md)
  — recorded project-owner acceptance of the frozen-commit technical review and
  the limited read-only Stage 4A authorization; includes the preserved review
  evidence SHA-256 and explicit exclusions.
- [`PHASE39_STAGE4A_READONLY_AUDIT_2026-10-23.md`](PHASE39_STAGE4A_READONLY_AUDIT_2026-10-23.md)
  — read-only Stage 4A source audit and candidate slice ranking. Its R-C1 I1
  mismatch fixture premise is corrected, not rewritten, by the Stage 4B-P1
  successor record.
- [`PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md`](PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md)
  — bounded Stage 4B-P1 implementation: per-finding evidence provenance,
  truthful R-C1 deferral text, compatibility/version decisions, tests and the
  source-grounded proposal for the next comparison slice.
- [`PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`](PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md)
  — bounded Stage 4B-2 implementation: feasibility gates, the exact type-level
  correspondence and revision/source contracts, V1 detection integration and
  activation control, synthetic end-to-end evidence, performance and limitations.
- [`PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md`](PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md)
  — bounded Stage 4B-2R remediation: cross-producer provenance variants and
  review-claim integrity, conservative placeholders, bridge/coverage truth,
  index-version compatibility, measured fan-out bounds and full regression
  evidence.
- [`PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md`](PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md)
  — Stage 4C-1 durable V2 pause/resume/recovery: feasibility gate, pause
  transitions, committed-work reuse, uncertain external requests, truthful
  progress, the 20-case synthetic matrix, real process-boundary evidence and
  measured synthetic overhead.
- [`PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md`](PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md)
  — bounded Stage 4C-1R remediation: dispatch linearization, timeout
  uncertainty, request-scoped release audit, terminal guards, cumulative
  accounting, truthful progress and lifecycle 1.1.0 compatibility.
- [`PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md`](PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md)
  — Stage 4C-1R2 accounting remediation: unsent refusal exclusion, tentative
  cost preservation through release, cumulative attempt-history categories,
  retry-budget correctness, and the stopped-run dispatch admission guard.
- [`PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md`](PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md)
  — final bounded F1 correction: legacy counter reconciliation against synthetic
  reclassification markers, truthful history limitation, retry-budget conservation,
  no double counting and preserved cost uncertainty.
- [`PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md`](PHASE47_STAGE4C2_WORKER_PILOT_2026-10-25.md)
  - Stage 4C-2 performance baseline and bounded concurrent V2 worker pilot:
    owner acceptance of the 4C-1 final review, measured bottlenecks, the
    default-OFF development activation, atomic budget admission, task/evidence
    equivalence, pause/crash evidence, synthetic benchmarks, limitations and the
    recommended next optimization; the independent review verdict (PARTIAL) and the
    Stage 4C-2A correction addendum.
- [`PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md`](PHASE48_STAGE4C2A_CORRECTION_2026-10-25.md)
  - Stage 4C-2A narrow correction: reconciled benchmark provenance, explicit
    worker-count validation and the documented live request-ceiling scan cost.
- [`PHASE49_OFFLINE_CORE1_2026-10-25.md`](PHASE49_OFFLINE_CORE1_2026-10-25.md)
  - Offline Core 1: `--offline-ocr` normal-path qualification activation, the
    conservative OCR → printed-dimension evidence bridge, coverage/UI/report
    truthfulness, the 12-page integrated fixture and real-model proof, and the
    explicit remaining gates (rotated/skew corpus, V2 comparison expansion,
    116/200/500-drawing qualification, installed packaging).
- [`PHASE50_OFFLINE_CORE1R_2026-10-25.md`](PHASE50_OFFLINE_CORE1R_2026-10-25.md)
  - Offline Core 1R: Level A/B/C OCR engineering admission, OCR-corroborated
    chains in the existing V1 type-level comparison, matching/contradictory/
    insufficient controls, real pinned-model proof, coverage reconciliation,
    routing evidence and the remaining V2/installed limitations.
- [`PHASE52_OFFLINE_CORE1RD_2026-10-25.md`](PHASE52_OFFLINE_CORE1RD_2026-10-25.md)
  - Offline Core 1R-D: semantic invalidation of persisted legacy chains,
    narrow page revalidation, OCR/cache reuse, V1/V2 fail-closed behavior,
    preserved review history, interrupted-resume proof and the remaining
    installed/release boundaries.
- [`PHASE53_OFFLINE_CORE1RE_2026-10-25.md`](PHASE53_OFFLINE_CORE1RE_2026-10-25.md)
  - Offline Core 1R-E: page-scoped V2 finding/comparison evidence dependencies,
    no automatic reactivation after re-index, fresh-comparison recovery with
    review preservation/no duplicate, current/stale OCR coverage separation and
    the corrected PDF/Results wording.
- [`PHASE54_OFFLINE_CORE1RF_2026-10-25.md`](PHASE54_OFFLINE_CORE1RF_2026-10-25.md)
  - Offline Core 1R-F: value-specific V2 claim signature shared by findings and
    comparisons, changed-claim replacement without dual current findings,
    legacy chain-dependent fail-closed (`source_evidence_unproven`), coverage
    completion truth and the F1/F2 regression controls.
- [`PHASE55_OFFLINE_CORE1RG_2026-10-26.md`](PHASE55_OFFLINE_CORE1RG_2026-10-26.md)
  - Offline Core 1R-G: exact per-chain consumed-evidence validation, legacy and
    snapshot fail-closed behavior, same-page/depth and same-value/element
    controls, review preservation, fresh-comparison recovery, performance and
    the remaining installed/Desktop limitations.
- [`PHASE56_OFFLINE_CORE2_2026-10-26.md`](PHASE56_OFFLINE_CORE2_2026-10-26.md)
  - Offline Core 2: canonical desktop full-review orchestration, typed local OCR
    activation, schema v18 occurrence-level input accountability, truthful
    reconciliation/PDF/progress, resume/cache reuse, isolated cases A–H and the
    explicit GUI/packaging boundaries.
- [`snapshots/offline_core2/qualification-2026-10-26.json`](snapshots/offline_core2/qualification-2026-10-26.json)
  - exact isolated run IDs, counts, stage timings, OCR evidence, pause/resume,
    socket-blocked execution and repeatability.
- [`CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md`](CORE3A_CROSS_VIEW_ENGINEERING_COMPARISON.md)
  - CORE 3A same-sheet cross-view S-chain comparison: reuse boundary, why the
    view-reference property gate remains closed, the V1/V2 materialization
    resolution, the exact admission/fail-closed rules, synthetic controls,
    actual Tauri GUI evidence and remaining limitations.
- [`CORE3AR_CORRECTION_AND_VALIDATION.md`](CORE3AR_CORRECTION_AND_VALIDATION.md)
  - CORE 3A-R root causes and corrections for F1 orientation, F2 quarantined
    coverage and F3 counting/PDF evidence; exact regressions, rendered PDF and
    Tauri GUI evidence, and remaining unverified actions.
- [`CORE3B_CROSS_REVISION_IMPLEMENTATION.md`](CORE3B_CROSS_REVISION_IMPLEMENTATION.md)
  - CORE 3B cross-revision admission/proof, revision-change versus defect
    semantics, comparator orientation and provenance, refusal/coverage behavior,
    current-versus-history comparison counts, synthetic controls, actual Tauri
    GUI evidence, both PDFs and remaining limitations.
- [`CORE3BR_IDENTITY_CORRECTION.md`](CORE3BR_IDENTITY_CORRECTION.md)
  - CORE 3B-R printed-titleblock identity authority, filename-only and
    competing-titleblock refusals, exact page-pair provenance, coverage
    reconciliation, focused tests and isolated Tauri/WebView2/PDF evidence.
- [`RELEASE_P0_SOURCE_BASELINE.md`](RELEASE_P0_SOURCE_BASELINE.md),
  [`RELEASE_P1_PDF_EXTRACTION_ACCEPTANCE.md`](RELEASE_P1_PDF_EXTRACTION_ACCEPTANCE.md),
  [`RELEASE_P2_TEXT_LLM_QUALIFICATION.md`](RELEASE_P2_TEXT_LLM_QUALIFICATION.md),
  [`RELEASE_P3_INSTALLER_ACCEPTANCE.md`](RELEASE_P3_INSTALLER_ACCEPTANCE.md),
  [`RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md`](RELEASE_P4_FINAL_INSTALLED_ACCEPTANCE.md),
  [`FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md`](FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md),
  [`TECHNICAL_DRAFTER_HANDOFF_IS.md`](TECHNICAL_DRAFTER_HANDOFF_IS.md)
  - the 2026-11-03 delivery program: preserved source baseline, measured A–F
    extraction layers with no production change, a TEXT-LLM no-go, a
    qualification installer that installs/runs/uninstalls safely, and the P4
    installed acceptance (native Save As/cancel, import wizard, stop/resume,
    restart, offline operation, deterministic terminology corrections). The
    final bounded assistant correction adds English question variants and short
    selected-record follow-ups, and the final truth correction removes the
    remaining provider-origin overgeneralisation from Results and both PDFs.
    The final candidate `finalpilot1` is **READY FOR A CONTROLLED,
    POLICY-PERMITTED TECHNICAL-DRAFTER PILOT**, but **not ready for general
    signed distribution**; a genuine previous-version upgrade, the app shell-open
    button under a safe handler and multi-page evidence navigation remain
    unverified on this candidate.
- [`CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md`](CORE_Q8_REAL_ENGINEERING_DETECTION_QUALIFICATION.md)
  - real 44-sheet qualification of the cross-drawing comparison funnel: 55 of
    1,602 supported native dimensions acquire a subject, resolving to 6
    type-level identities and 13 legitimate equal comparisons; the earliest
    coverage bottleneck is closed-footprint subject geometry. Production
    result: no change (two candidates deferred to engineer review).
- [`CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md`](CORE_Q9_GRID_SPAN_SUBJECT_ASSOCIATION_RESULT.md)
  - read-only grid-span subject-association investigation over the verified
    grid evidence; no safely admissible missed comparison was established, so
    the bounded implementation gate stayed closed. Evidence only.
- [`CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md`](CORE_AI_1_LOCAL_VLM_VALUE_ASSESSMENT.md)
  - local VLM engineering-value, drawing-Q&A and go/no-go assessment: 0
    admitted bindings/comparisons/findings and no improvement over the
    deterministic assistant. Verdict: VLM value not proven; deterministic
    engine remains the product.
- [`CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md`](CORE_AI_4_RESULTS_CHAT_INTEGRATION_BASELINE.md)
  - source-verified Results/evidence/assistant architecture, identifier and
    navigation contracts, user-question capability matrix, measured baselines,
    documentation accuracy review and the proposed isolated A/B/C
    tool-augmentation test.
- [`CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md`](CORE_AI_5_TOOL_AUGMENTED_RESULTS_QA_QUALIFICATION.md)
  - evaluation-only A/B/C measurement of the existing Results assistant with
    the trusted local Qwen3.5-4B model, the read-only tool contract, the fixed
    24-question baseline, the independent holdout, citation/navigation
    validation, hallucination/refusal analysis and the resulting GO/NO-GO.
    No production model path, UI or database was changed.
- [`CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md`](CORE_AI_6_CONTEXT_AWARE_RESULTS_ASSISTANT_RESULT.md)
  - deterministic selected-finding/comparison context for the existing Results
    assistant, project/run/record validation, bounded explain/evidence/admission
    wording, reuse of the existing Results navigation, focus/negative tests,
    measured latency and remaining limitations. No model was integrated.
- [`CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md`](CORE_AI_6R_BROWSER_NAVIGATION_ACCEPTANCE.md)
  - HEAD-baseline classification of the seven rendered browser failures, the two
    bounded CORE-AI-6 state corrections, the complete actual Tauri/WebView2
    contextual finding/comparison navigation proof, and the three remaining
    pre-existing test-harness `verkefni` failures. No new navigation mechanism
    or model was added.
- [`CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md`](CORE_AI_7_RESULTS_BRIDGE_RESPONSIVENESS_RESULT.md)
  - source and runtime diagnosis of the ~37.9-second first contextual response:
    repeated per-render projection bridge calls, blocking main-thread command
    execution and the synchronous DEV inspector render. The bounded corrections
    reuse the two read-only projections per materialized contract and make the
    DEV dimension inspector explicit-load; deterministic queue wait falls
    8.116 s → 1.034 s and the native cold ask 37.9 s → ~3.08 s median. No model,
    provider, schema, comparator or installed-data change.
- [`CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md`](CORE_AI_8_RESULTS_BRIDGE_CONCURRENCY_QUALIFICATION.md)
  - qualification of the remaining main-thread blocking and concurrency risk:
    the six read-only commands mapped individually, the projection cache matrix
    re-tested, real concurrent bridge/SQLite workloads (2.51× wall speed-up, 0
    failures, truthful locked/corrupt/timeout behaviour), and the reproduced
    run-identity defect where a manual reload could place a new run's evidence
    under the previous run (now refused by a contract-bound guard). No blanket
    async conversion was made; the next bounded candidate is recorded, not
    authorized.
- [`CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md`](CORE_RESULTS_9_FINDING_EVIDENCE_NATIVE_ACCEPTANCE.md)
  - acceptance of the already implemented finding-evidence experience in the
    actual Tauri/WebView2 source app on an isolated synthetic
    production-pipeline fixture: Results/finding/review-state identity,
    two-sided PDFs with recorded point markers, evidence drawing/page/path
    agreement, a selected-finding evidence answer from persisted facts, the
    existing finding navigation, and cross-finding/project/refresh isolation
    (8/8 journeys, 0 console/page/request errors). No production source change.
    Installed/frozen GUI and native Save As remain unverified.
- [`snapshots/stage4c2/PROVENANCE.md`](snapshots/stage4c2/PROVENANCE.md)
  - which snapshot is the authoritative accepted baseline, the earlier exploratory
    snapshot label, exact medians and the separate reviewer reproduction.
- [`DEMO.md`](DEMO.md) — repeatable management demonstration runbook.
- [`RELEASING.md`](RELEASING.md) — versioning and release procedure.
- [`GIT_WORKFLOW.md`](GIT_WORKFLOW.md) — source control, GitHub remote, commit/push
  conventions and installer-to-commit traceability.
- [`OPERATIONS.md`](OPERATIONS.md) — running analyses, recovery, diagnostics.
- [`ENGINEERING_SKILLS.md`](ENGINEERING_SKILLS.md) — the skills contract and routing.
- [`SECURITY.md`](SECURITY.md) — consent, credentials, transmission boundaries.
- [`CHANGELOG.md`](CHANGELOG.md) — factual version history.
- [`DRAWING_SET_GENERALIZATION_AUDIT.md`](DRAWING_SET_GENERALIZATION_AUDIT.md)
  — real-world drawing acquisition, unchanged-engine baseline, stage audit and
  explicit generalization limits (GENERALIZATION-1).
- [`BASELINE_GENERALIZATION_RESULTS.md`](BASELINE_GENERALIZATION_RESULTS.md)
  — 19-set measured baseline results.
- [`DRAWING_SET_ADAPTATION_PLAN.md`](DRAWING_SET_ADAPTATION_PLAN.md)
  — prioritised document-adaptation, interpretation and verification plan.
- [`GENERALIZATION_VALIDATION_RESULTS.md`](GENERALIZATION_VALIDATION_RESULTS.md)
  — the bounded UUID-identifier correction and its measured validation.
- [`GENERALIZATION_2_IDENTITY_ACCEPTANCE.md`](GENERALIZATION_2_IDENTITY_ACCEPTANCE.md)
  — GENERALIZATION-2 layout-adaptive identity work, measured before/after,
  native UI verification and the open blind-validation gate.
- [`REAL_WORLD_CORPUS_MANIFEST.json`](REAL_WORLD_CORPUS_MANIFEST.json)
  — metadata-only corpus manifest; originals stay outside Git.
- [`ARCHITECTURE_V2.md`](ARCHITECTURE_V2.md) — **proposed** next-generation
  architecture and implementation plan (research; no production change yet),
  with companion [specialist investigation reports](architecture_v2/).
- [`AGENTS.md`](AGENTS.md) — rules for coding assistants working in this repo.

## Demonstration

A short, repeatable, **no-live-call** demonstration of the installed product for
a non-technical manager is documented in [`DEMO.md`](DEMO.md). It replays the
completed `SYNTH-ACCEPT-061` analysis (including the 7200 mm vs 7500 mm
`conflicting_dimension` finding), shows the evidence navigation and the
engineer-review safeguards, and exports the PDF report. Division of
responsibility: the vision model reads drawings, the application indexes and
maps them, Engineering Skills select checks, deterministic Python validates
measurements, and **engineers review the candidates** — the application does not
certify engineering correctness.

## Current known limitations

- **The final `finalpilot1` qualification candidate is a controlled pilot, not a
  signed release.** It is unsigned and has no general distribution approval;
  Defender/SmartScreen or enterprise policy may still block it. This candidate
  scanned clean with Defender, but that is not a signing or policy guarantee.
  OCR is not packaged in the native-only build, so scanned/image-only drawings
  remain unsupported for engineering comparison. A genuine previous-version
  upgrade, the app's shell-open button under a safe handler and multi-page
  evidence navigation were not verified. The assistant answers in Icelandic and
  requires an explicit finding/comparison selection for short follow-ups. See
  `FINAL_TECHNICAL_DRAFTER_PILOT_DECISION.md`.
- **Scanned raster drawings remain unsupported for engineering comparison.**
  WP6A confirmed that local OCR recognizes printed values on image-only and mixed
  pages but provides no dimension-line/termination geometry, no authoritative
  scale and no admitted subject binding. Every OCR-only annotation stays
  `observed`/advisory and no comparison is admitted. The missing prerequisite is a
  deterministic raster line/termination detector with independent scale evidence
  and verified subject binding; no such engine exists in WP6.
- **The WP6B assistant answers a fixed Icelandic question contract.** It is not a
  general chatbot and refuses unsupported questions. It reads the existing
  review contract read-only and never uses a model, provider, network, OCR
  inference or a second database. Warm questions cost ~1–2.4 s on 44 sheets; the
  first question after a fresh app/process start can take ~30 s while the bridge
  imports and verifies the source, and larger collections may be slower. The
  installed 0.8.3 frozen engine does not include the new commands; a future
  release must rebuild and qualify the frozen engine.
- **No claim of general engineering accuracy.** Qualification uses small
  synthetic fixtures; results do not generalise to production drawings without
  further qualification.
- The **model-assisted** dimension extraction contract is validated by unit
  tests and the routing rule; it is exercised live only under explicit
  content-bound authorization.
- Drawing **view-kind** classification (plan/section/elevation/detail) is
  evidence-based and reports `unknown` rather than guessing; a title-block
  category is only a hint.
- Quarantine is deliberately conservative: a combined annotation
  (`7200,5400 mm`) is preserved for investigation, never normalised.
- **Tagged level comparison is narrow by design.** A level is admitted only when
  the drawing prints an explicit tag (`+59.75_TS50`), the title block declares a
  project number (the datum identity) and the two sheets have a resolved direct
  relationship edge. An untagged level (`+40.610`), a drawing-frame tick, a
  section-marker glyph and a whole-page model reading are never admitted. On the
  protected 116-sheet SLN21 set this yields 59 agreeing comparisons over 10
  eligible pairs (including six `TS.10` equalities); the remaining named levels
  are refused where the sheets have no direct edge (no comparison is inferred
  through a shared neighbour).
- **Native concrete-cover comparison is a separate, explicitly labelled family.**
  Only printed element-class declarations inside the native `Steypuhulur:`
  (concrete cover) note block, from its left edge across its value width
  (`Undirstöður: 40 mm`, `Veggir að utanverðu: 40 mm`, …), are admitted, with an
  explicit millimetre unit
  and a 10–100 mm cover range; the label is the element-class identity and the
  direction is `not_applicable`. `Slitplata að ofan` and `Ásteypulag á
  stálplötur` are layer thicknesses, not cover, and are not admitted. Inside the
  block the label/value colon is optional; the whole block is consumed, so a
  split value cannot become a dimension. Rebar designations, section/detail
  numbers, frame ticks, arbitrary nearby numbers and malformed or contradictory
  declarations never become comparable cover evidence. On the protected
  116-sheet set this yields 265 equal comparisons over 50 related pairs (426
  native observations on 82 pages, every page carrying the heading) with no
  supported real difference; the values are native text, never model readings.
- A stopped historical run (DEMO21) is kept on its original recorded plan and
  skill versions; new Phase 9 routing does not retroactively change it.
- **The Stage 4C-2 concurrent V2 worker pilot is development-only and OFF in
  installed analysis.** Its default is one worker; the desktop shell never
  forwards the activation argument, and an explicit invalid count (0, negative or
  non-integer) is refused rather than coerced. Synthetic benchmarks injected an
  artificial 120 ms provider latency and are not real DeepSeek throughput. Four
  workers are not four times faster; provider validation, reservations and SQLite
  serialisation bound the gain. Rendering remains sequential and is now the
  largest stage. The live request-ceiling admission scan is not exercised by the
  synthetic benchmark; on a long-lived database with roughly 20,000 historical
  provider rows the independent review measured ≈93.9 ms per admission (see
  `PHASE47` §8 and `OPERATIONS.md` §16), so synthetic results justify no live-scale
  throughput or billing claim. Multiple independent application instances owning
  the same run are still unsupported.
- **Permanent deletion is bounded.** It removes only an application-owned engine
  data directory that is a **direct child of the engine data root** and is
  exclusively registered to that project — so an imported project is deletable
  even when its directory name differs from its id. A project whose engine
  directory lies **outside** the application data root can be *removed from the
  application* but not permanently deleted by the app. Reports the user exported
  elsewhere, and any copy of the drawings outside the engine data directory, are
  **not** erased; no claim of forensic erasure is made.
- Orphaned-data cleanup only deletes **verified** orphans whose database the
  engine can read and whose directory name matches a project id; an incomplete or
  unreadable orphan is reported as *ambiguous* and is not deleted.
- **Offline OCR is a Stage 1 foundation, not an installed capability.** The OCR
  adapter, policy, evidence contract, cache and v14 tables are implemented and
  tested in isolation with the pinned local models. The default `grunn`/`heild`
  and V2 paths do not invoke OCR, and no OCR payload has been built into the
  frozen sidecar or a qualification installer. See
  `PHASE31_OFFLINE_OCR_STAGE1_2026-10-22.md`.
- **Stage 2 generalises native identity and stays native-first.** It recognises
  unlabeled structured title blocks, short identifiers such as `A-101`/`S-201`,
  long identifiers such as `PRJ-2026-STR-DWG-1042`, rotated native text and
  alternative Icelandic/English labels, with explicit evidence, ambiguity and
  rejection reasons. Existing indexes are invalidated by `INDEX_RULE_VERSION`
  2.6.0. See `PHASE32_NATIVE_GENERALIZATION_STAGE2_2026-10-22.md`.
- **Stage 3 adds experimental native/OCR fusion, not an installed OCR product.**
  When both experimental flags are set, a raster-only page is OCRed locally and
  a mixed page OCRs only the missing/image-dominant regions. Fused runs enter the
  same Stage 2 identity and reference parsers; agreement, OCR-only evidence,
  disagreement, duplicate suppression, ambiguity and coverage are preserved.
  OCR confidence is not a fact, and OCR success does not mean engineering
  completeness. A frozen production build fails closed unless explicitly marked
  as a qualification build; the bridge/Rust launcher strip ambient OCR flags.
  The OCR source is verified before durable OCR provenance, copied to an
  immutable verified snapshot for rendering, and the original is rechecked at
  the page boundary; warm cache hits are reused before any render. Observation
  queries require an explicit region/generation/run scope. Coverage is
  pass-scoped (schema v17) and cannot inherit an earlier same-run pass's
  success; each pass stores its own compact identity/provenance snapshot, so a
  failed or disabled re-index reports zero current resolved/OCR-supported
  identity while the historical pass retains its original result. Legacy v16
  passes without a snapshot are credited only from a completed pass window that
  contains the identity creation time and has no overlapping pass; otherwise the
  historical identity is reported stale/unresolved rather than borrowed from a
  later pass. Admitted competing title-block identifiers are exposed as a
  conflict/ambiguity; the native selection is retained, but the page persists as
  `partially_analyzed` with `identity_status=ambiguous`, matching aggregate
  coverage. A bounded blank/line-work pre-check skips inference only for
  confidently blank regions and never treats whitespace as engineering
  completeness. The default path remains native-only; no provider call is made;
  MAIN 0.7.8 and accepted 0.7.9 are unchanged. Verified source snapshots live
  under the app-owned data directory (`ocr_source_snapshots/`), are removed when
  the runtime closes, and crash leftovers are reclaimed at the next OCR runtime
  start only when an ownership marker matches and the owning process is gone (or
  the marker is stale on another host). Active runs, unowned paths, links and
  unrelated files are preserved. Per-run snapshot bytes and minimum free space
  are bounded; exhaustion fails closed before any unverified read.
  Real local OCR passed the synthetic suite, including
  90/180/270 rotation, 5° skew, a degraded fixture that validates deskew
  provenance when the engine selects it, a mixed native/rotated scanned title
  block and a rotated reference. No fixture was found where identity resolution
  *requires* deskew (measured limitation). The real
  44-drawing collection, V2 job-layer pause/resume wiring and Stage 6 packaging
  remain unverified. The original 2026-10-23 gate is preserved as failed
  evidence; the closure outcome and measured A1/A0 benchmarks are in
  `PHASE35_STAGE3_CLOSURE_2026-10-23.md`, and the F1/conflict/snapshot narrow
  closure is in `PHASE36_STAGE3_NARROW_CLOSURE_2026-10-23.md`. A separate-session
  AI technical review of the frozen commit `f8de9c6e…` recorded **PASSED**; the
  project owner accepted that result for **read-only Stage 4A planning only**
  (`PHASE38_STAGE3_ACCEPTANCE_2026-10-23.md`). This is not human or organizational
  certification. The subsequent bounded Stage 4B-P1 slice (per-finding evidence
  provenance and truthful R-C1 deferral wording) was separately authorized and
  implemented; it adds no R-C1 detection, property comparison or new evidence
  store (`PHASE40_STAGE4B_P1_EVIDENCE_PROVENANCE_2026-10-24.md`). The subsequent
  **Stage 4B-2** slice (ordinary V1 reuse of the existing deterministic type-level
  comparison) is implemented behind the default-OFF
  `Config.native_dimension_comparison_enabled` flag and is **not** wired to the
  bridge or installed analysis. It compares only explicitly marked column
  cross-section subjects over persisted shared-mark edges, requires explicit equal
  revisions and project numbers plus current-source evidence, persists equal
  comparisons without a finding, and surfaces a genuine difference only as a
  type-level advisory candidate that is not a physical-instance or design-defect
  confirmation. It adds no parser, comparator, schema, OCR or provider path.
  See `PHASE41_STAGE4B2_NATIVE_DIMENSION_COMPARISON_2026-10-24.md`. A separate
  adversarial review found cross-producer evidence loss, placeholder admission,
  bridge-status misplacement, coverage under-reporting and shared-mark fan-out;
  the bounded **Stage 4B-2R** remediation corrects those within the same
  architecture, preserves producer variants and human review decisions, gates on
  a current index rule version, and bounds per-subject comparison work while
  retaining every distinct observation. See
  `PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md`. Stage 4B-P2 and
  later, OCR enablement, packaging and release remain unauthorized. No installed
  or production state was changed.
- **CORE 3B adds a cross-revision type-level comparison, not a general revision
  diff.** It accepts only two pages with the same complete, unambiguous printed
  title-block drawing number, two distinct explicit non-placeholder revisions,
  the same project and a positively agreeing discipline/type/category, current
  source bytes, a shared explicit element mark and native printed-mm S-chains.
  CORE 3B-R corrects the identity authority: a filename-only identity and a
  persisted competing-titleblock ambiguity are refused, never admitted as the
  base drawing; missing and ambiguous printed identities are distinct refusals
  and make engineering coverage partial. It does not parse a revision suffix out
  of a drawing number (for example `…-A41`), does not pair similar-but-unproven
  identifiers, does not infer physical-instance identity, and does not claim
  which revision is newer. A changed value is reported as a revision change, not
  as a design error; ambiguous or unproven evidence is refused and makes
  engineering coverage partial. The existing duplicate-number Phase 3 warning is
  not reclassified in this slice (it remains a warning that the explicit revision
  pair can explain). The V2 pipeline is unchanged; its duplicate current
  observations are attached to the canonical revision change as provenance and
  are not counted as a second current defect. The feature is source-only and
  unreleased. See `CORE3BR_IDENTITY_CORRECTION.md`.
- **Offline Core 1 connects local OCR evidence to the existing engineering path
  (source-only qualification mode).** `bim_engine ... --offline-ocr` enables the
  existing native-first OCR policy, local pinned models and fusion in the normal
  index path. OCR-only or explicitly conflicting numeric observations are admitted
  into the existing printed-dimension evidence layer with full provenance
  (observation id, region, confidence, engine/model, render id, page/source hash)
  and are persisted in the existing `dimension_annotations` table. In Offline
  Core 1 they remained advisory and comparison-ineligible; Offline Core 1R adds
  the bounded Level C path below. They never become confirmed defects from OCR
  text alone. The native 4–10 pt printed-text band is unchanged;
  OCR spans may use a documented wider band because scanned text has a different
  physical size. Coverage now reports native vs OCR engineering evidence and
  explicit OCR limitations, and the Results UI/PDF report expose them. The 12-page
  synthetic integrated fixture measured 3.5 s cold / 0.4 s warm with zero new
  inference on re-index; a real pinned-model test recovered a numeric annotation
  through the same path in ~17 s on this machine. This is not 116/200/500-drawing
  qualification, not a rotated/skew corpus proof, not V2 comparison expansion and
  not an installed OCR capability: the desktop bridge is deliberately not wired,
  frozen builds still fail closed without the qualification marker, and installed
  0.7.9 remains untouched. See
  `PHASE49_OFFLINE_CORE1_2026-10-25.md`.
- **Offline Core 1R makes OCR-assisted values usable by the existing V1
  deterministic comparison, under strict native corroboration.** An OCR-only
  printed number can form a tagged dimension chain only if the native explicit
  element mark, closed footprint, separate leader, dual-axis extension ticks,
  declared scale, printed-mm declaration and element-class note all agree. Only
  that Level C chain is admitted to the existing type-level comparison, as an
  advisory `ocr_corroborated_candidate`; a matching pair produces no finding and
  a contradictory pair produces one traceable advisory finding. Level A/B OCR
  text stays advisory and is never compared, and OCR confidence never establishes
  Level C. V2 remains native-equivalent and does not consume OCR in this slice.
  No schema, migration, scheduler, comparator or provider path was added; the
  desktop bridge is still not wired and installed 0.7.9 is unchanged. See
  `PHASE50_OFFLINE_CORE1R_2026-10-25.md`.
- **Offline Core 1R-C corrects confirmed OCR evidence-provenance and
  finding-attribution defects (unreleased, not pushed, not independently
  reviewed).** Only a bare supported dimension number is an OCR chain candidate;
  `S2`, `5000 mm`, class notes and scales remain OCR evidence but cannot supply a
  comparison subject. Element mark, class note and unit must be native; an OCR or
  unverified scale quarantines the chain. Every chain records per-component
  provenance and `comparison_context_origin`, so a hybrid chain is never labelled
  entirely native and V2 `include_ocr=False` excludes it. A corroborated
  annotation without an admitted chain is Level B, not C. The OCR-assisted finding
  is projected as producer `v1_ocr_assisted`, origin
  `v1_ocr_assisted_comparison`, class `deterministic_ocr_corroborated`, and gets a
  correct current/stale projection and PDF label. The real warm-cache test now
  reuses the exact engine identity and proves zero inference; a forced failure is
  recorded as `ocr_failed`/limited instead of a false success. OCR region state
  terminology distinguishes `text_present`, `content_no_text`,
  `inspected_no_text`, `not_inspected` and `ocr_failed`. The normal desktop
  full-review OCR path and installer packaging remain unestablished. See
  `PHASE51_OFFLINE_CORE1RC_2026-10-25.md`.
- **Offline Core 1R-D closes the legacy engineering-evidence reuse gap
  (unreleased, not pushed, not independently reviewed).** An unchanged PDF hash
  and index-rule version no longer make a previously persisted chain current.
  Every current chain carries `evidence_admission_version` plus complete
  per-component provenance; missing provenance is never treated as native, and a
  native claim containing an OCR component is refused. Pages with stale chains
  or OCR annotations are the only pages re-queued; native-only pages without that
  evidence are untouched. `INDEX_RULE_VERSION` stays 2.6.0 and raw OCR/cache
  observations remain reusable (warm revalidation: zero inference). While stale
  evidence remains, comparison is explicitly `deferred_evidence_incompatible`;
  stored comparisons/findings are marked stale, excluded from current counts and
  the PDF confirmed bucket, and accepted human reviews are preserved as stale
  history. Interrupted revalidation stays pending and resumes idempotently. The
  desktop/installer and production database remain untouched. See
  `PHASE52_OFFLINE_CORE1RD_2026-10-25.md`.
- **Offline Core 1R-E closes the remaining stale-projection gap (unreleased, not
  pushed, not independently reviewed).** A persisted V2 canonical finding or
  comparison is now current only while the source/target pages it actually
  depends on carry compatible engineering evidence and the comparison was
  produced against that evidence generation. Invalidating one page marks only
  its dependent results stale; an independent pair stays current. Re-indexing a
  page removes the incompatibility but does **not** reactivate the old V2 result:
  a fresh V2 comparison/materialization is required, and it preserves the
  accepted human review without duplicating the finding. Coverage no longer
  counts a stale OCR annotation as currently geometry-corroborated or
  comparison-admitted; historical observations are preserved and labelled, the
  raw OCR cache stays reusable, and a stale value is never described as having
  entered a current valid comparison. The installed bridge/installer is still
  not wired and no production data is touched. See
  `PHASE53_OFFLINE_CORE1RE_2026-10-25.md`.
- **Offline Core 1R-F closes the value-matching and legacy-chain proof gaps
  (unreleased, not pushed, not independently reviewed).** A V2 finding is now
  current only when a current comparison represents the same actual engineering
  claim: ordered pages, element, property, direction, normalised source/target
  values, per-side unit and datum, and outcome. A fresh comparison of the same
  element/property can no longer reactivate an obsolete numeric conclusion. A
  changed claim is a new unreviewed finding; the old row keeps its identity and
  accepted review as stale history. Identical evidence keeps the finding current
  with the same id/review and creates no duplicate. A chain-dependent historical
  comparison without the additive dependency snapshot must now prove current
  chain evidence (`has_chains`, its own evidence generation,
  `chain_comparison_current`) on every dependent page; a coverage-pass timestamp
  alone yields `source_evidence_unproven:<page>`. Non-chain results are
  unaffected. `CONTRACT_VERSION` is 1.13.0 with no schema,
  comparator, provider, OCR, scheduler, bridge or installer change. See
  `PHASE54_OFFLINE_CORE1RF_2026-10-25.md`.
- **Offline Core 1R-G closes the per-chain freshness gap (unreleased, not
  pushed, not independently reviewed).** A chain-dependent V2 comparison is now
  current only when the *exact* dimension chain each side consumed is still
  present, admission-compatible, comparison-eligible and generation-current.
  Page-level chain presence is no longer accepted as proof: deleting only the
  consumed width chain while the page's depth chain remains no longer leaves the
  width comparison, its accepted finding, `confirmed_current` or the PDF
  confirmed bucket current. Current records persist the canonical
  `evidence_geometry.chain_key`; historical records without it use a strict
  page/element/property/direction/value/unit/footprint/boundary match and fail
  closed when ambiguous. The same rule applies to snapshot and legacy
  comparisons; a surviving depth chain or a same-value chain for another
  element never validates the old claim. Re-indexing alone does not reactivate
  the result; a fresh comparison of the same value-specific claim restores it
  with the accepted review and no duplicate. Non-chain specification results are
  unaffected. `CONTRACT_VERSION` is 1.14.0; no schema, comparator, provider, OCR,
  scheduler, bridge or installer change. See
  `PHASE55_OFFLINE_CORE1RG_2026-10-26.md`.
- **Stage 4C-1 V2 pause/resume/recovery is implemented but not installed-UI
  activated; Stage 4C-1R2 and its F1 correction fix the remaining
  attempt-accounting defects.**
  The engine honours the existing per-run pause request at safe checkpoints and at
  the final provider dispatch gate, resumes a paused/stopped run from its durable
  ledger without repeating committed work, and represents a timeout, ambiguous
  transport failure or otherwise possibly-transmitted request as `uncertain`
  (never automatically replayed). A durably stopped/terminal run refuses a new
  provider attempt until an explicit resume. `visual-status` reports genuinely
  completed work, workload growth and retry counts truthfully from the durable
  ledger, and the run envelope reports cumulative requests/costs separately from
  the current invocation. Cumulative failed/uncertain categories come from the
  append-only attempt history, so a later success or an operator release does not
  erase them; a definitively unsent local refusal is not external/billable and
  consumes no request ceiling or per-content retry budget; tentative cost remains
  tentative through release. A synthetic legacy reclassification marker is not
  complete history: the durable counter is reconciled so the external/unclassified
  totals, `history_limited` and the retry budget cannot shrink without external
  activity, while a complete matching history is never double-counted and no
  historical uncertainty becomes measured spend. Uncertain requests have no UI retry
  action; only the explicit, request-scoped
  `v2-dev-control --action release-uncertain --request-fingerprint <fp>
  --reason <decision>` makes one retryable, with an atomic audit record. This stage
  did not touch installed 0.7.8/0.7.9, production data, SLN21, OCR, native
  comparison or any live provider. See
  `PHASE43_STAGE4C1_DURABLE_LIFECYCLE_2026-10-24.md`,
  `PHASE44_STAGE4C1R_REMEDIATION_2026-10-24.md`,
  `PHASE45_STAGE4C1R2_ACCOUNTING_2026-10-24.md` and
  `PHASE46_STAGE4C1R2F1_LEGACY_ACCOUNTING_2026-10-24.md`.
- No commercial USER distribution workflow is produced. A **private,
  self-contained offline test setup** can be built for a second computer with
  `-OfflineWebView2`; it keeps the normal release identity and bundles the
  WebView2 offline runtime. It is not a commercial release, and it must not be
  installed over MAIN on the development computer. See `BUILD.md` and
  `PHASE29_STANDALONE_OFFLINE_INSTALLER_2026-10-19.md`.
- **Visual-to-element binding is verified against *located* grid labels**, not
  against an independently extracted grid geometry: for a raster-only sheet the
  engine has no native text, so the binding rests on the model-located labels and a
  deterministic geometric check (bracketing/band). The result is always an
  AI-supported candidate requiring human verification, never a verified fact. The
  wider dimension-context crop and the binding-evidence contract
  (`V2_REGION_READ_PROMPT_VERSION = 3.2.0`) are **proven offline only** — not yet
  exercised against real DeepSeek (see `snapshots/phase9-binding/`).
- **The integrated V2 engineering review is the production full-review workflow
  (0.6.13+).** A full review runs V2 automatically; the ordinary user does not
  choose native vs AI, an analysis mode, or a worker count. The engine runs the
  deterministic/native layer first and, when a content-bound consent is recorded,
  dispatches only the evidence-driven visual follow-ups through the existing
  DeepSeek adapter. Without a consent it runs the native/deterministic review and
  explicitly discloses that AI-capable tasks did not execute. The mode is recorded
  durably; a partial result is never shown as complete. Development/qualification
  processes retain the explicit `BIM_V2_DEV=1` opt-in and synthetic-root
  confinement. The offline provider-response fixture remains DEV-only. The live
  production route is exercised on the protected 116-sheet set for 0.6.13; the
  comparison breadth remains the two proven native families (tagged levels and
  concrete-cover specification notes), and general element/geometry/load
  comparison is **not** claimed.
- **Phase 23 MAIN acceptance is local-only by design.** The fresh 116-drawing
  project (`prj-d69dfa2c00464a72` / `run-20261019-095222-4aa71031`) ran extract,
  index, detect and V2 native engineering with no provider dispatch. The
  DeepSeek adapter, consent gate and no-key path are installed and offline-tested,
  but no live DeepSeek call was authorized for this new project; live-provider
  acceptance remains **NOT VERIFIED**. A configured API key alone is never a
  transmission authorization.
- **The production V2 runtime is confined to the canonical release data root.**
  The installed shell sets `BIM_V2_PRODUCTION=1` on its own engine child; the
  engine admits only `%LOCALAPPDATA%\Teikningayfirferd` and refuses the DEV and
  portable roots. A live consent additionally binds the exact project engine data
  directory and the exact source SHA-256 set. The development runtime remains
  isolated and cannot write production data. A project imported or relinked
  outside that root can still be opened, but a V2 full review is refused before
  the job starts; the project must be moved into the installed root first.
- **The isolated qualification build runs the same local V2 layer online-free.**
  The `installed-dev` shell sets `BIM_V2_QUALIFICATION=1` and the exact
  shell-resolved `BIM_V2_QUALIFICATION_ROOT` on its own engine child. The engine
  admits only that root, refuses the release and portable roots, and refuses every
  live consent. This is what lets the qualification candidate complete a real
  offline Full Review without an API key, cloud consent or provider request; it
  does not advertise the DEV runtime panel and does not enable the experimental
  VLM.
- **Historical V1 runs are readable but are not resumed as V2.** The installed
  release disables the resume action for a run recorded as V1 and explains why;
  the engine independently refuses a V2 resume of a run with no recorded V2 mode.
  A new full review of that project still uses the integrated V2 workflow.
- **The V2 offline provider-response fixture is DEV-only and strictly confined.**
  A synthetic GUI V2 run can only produce the interpreted `GRID A-B` discrepancy if
  it is given a structured offline fixture
  (`bim_engine/v2_offline_fixture.py`; `PHASE13_OFFLINE_V2_FIXTURE_REPORT.md`). The
  fixture is a versioned JSON document that must resolve inside an authorized
  synthetic root, pass the provider-response schema check, and be bound to the run's
  `page_uids` and source SHA-256 set; a missing/malformed/out-of-root/mis-bound
  fixture fails closed (`v2_dev_refused`) and leaves the questions unresolved. It is
  forwarded only by the normal V2 visual step, only from the process-scoped
  `BIM_V2_OFFLINE_RESPONSES` variable (never from the UI), requires no credential,
  and makes no network call. The run records that a synthetic fixture was used and
  the results view labels it; a fixture-derived finding is never presented as a
  live-model reading.
- **A native/raster relationship must rest on genuine printed evidence, and a
  required comparison must actually be performed.** The synthetic GUI acceptance
  fixture (`tests/_v2_gui_acceptance_fixture.py`) therefore carries a real printed
  reference to its counterpart sheet, so the production `index`/reconcile step
  discovers and keeps the relationship; no relationship is ever injected.
  Additionally, an alternative-read page whose comparison-ready, element-bound
  visual reading has no resolved relationship to a counterpart drawing stays an
  explicit `required_comparison_not_performed` open question, so such a run is
  reported **incomplete** (`engineering_complete=false`, visible in the review
  contract, the GUI and the PDF report) — it is never shown as a finished
  engineering review. The rule never marks a plain independent drawing as
  incomplete. See `PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`.
