# OFFLINE CORE 2 — standalone full-review integration and universal input accountability

**Date:** 2026-10-26
**Baseline:** `05d77dd853523ae651ac5ea474a9343fd56a10de` / tree
`e5e5edc8e9109ebe71e38165c5ddabf99009c608` (accepted Offline Core 1R-G).
**Pre-edit checkpoint:** annotated local tag `offline-core2-baseline-2026-10-26`
and `snapshots/offline_core2/BASELINE.md`.
**Implementation commit:** `a1047adef1c71db438329c87c332a01454dac4a9` /
tree `c91bc9690b063edb4bc0428e745d5985fba0b1c2`.
**Status:** source implementation and isolated qualification; unreleased, not
pushed, not independently reviewed, no installer built.

This record is implementation evidence, not an independent acceptance review.
The implementer is not the certifier of this work.

## 1. Scope actually delivered

| Deliverable | State |
|---|---|
| One canonical full offline review through the desktop bridge/Rust contract | Implemented |
| Explicit typed OCR/full-review configuration from UI → Rust → bridge → engine | Implemented |
| Universal selected-input occurrence accountability (schema v18) | Implemented |
| Failed/corrupt/encrypted/zero-page/unsupported/disappeared dispositions | Implemented |
| Duplicate-content occurrence identity with shared evidence | Implemented |
| Truthful input/page/OCR/V1/V2 reconciliation in status, contract and PDF | Implemented |
| Resume reuse of completed detection and OCR cache evidence | Implemented and measured |
| Pause/resume at a safe boundary | Verified through the bridge |
| Real local OCR reaching the engineering evidence layer | Verified |
| Actual installed Windows GUI end-to-end action | **Not automated in this environment** |

## 2. Baseline and recovery

- HEAD/tree matched exactly before the first edit.
- Worktree was clean.
- Local annotated tag: `offline-core2-baseline-2026-10-26`.
- `snapshots/offline_core2/BASELINE.md` records the hashes and isolation state.
- No installed data, production database, historical collection, credential,
  DPAPI secret or cloud consent was accessed.
- No provider call, network download or installer action was performed.

## 3. Canonical full offline review

The normal `heild` flow remains the one full-review level. The desktop now sends
an explicit typed profile:

- `offline_full_review: true`
- `ocr: true`
- `analysis_mode: "v2_engineering"`
- cloud fields only when the operator separately requests the existing optional
  cloud-assisted V2 path

`start_analysis` validates that the offline profile requires `heild` plus the
integrated engineering mode, and that local OCR cannot be requested outside that
profile. It passes the flags to every pipeline step:

`extract → index → detect → visual`

- `extract` / `index`: native-first extraction and indexing; local OCR is routed
  only by the existing policy.
- `detect`: the accepted deterministic V1 rules plus the V1 native/OCR-assisted
  type-level comparison.
- `visual`: the existing V2 engineering orchestration and materialization.
- V1 and V2 findings keep their distinct provenance and share the existing
  value-specific fingerprint dedupe. A V2 candidate that repeats a V1 claim does
  not create a second finding.

The bridge builds the engine configuration from the flags, not from an inherited
environment variable:

`desktop/src-tauri/src/jobs.rs` → `--offline-full-review`, `--offline-ocr`,
`--native-dimension-comparison` → `desktop/bridge/bim_bridge.py`
`_engine_config` → `bim_engine.offline_review.build_full_review_config`.

A frozen/installed build still refuses OCR without its explicit qualification
marker. No global gate was weakened.

## 4. Local OCR integration

The source qualification used the isolated `.venv-ocr` pinned RapidOCR/ONNX
Runtime stack. The real OCR run:

- produced a completed local OCR run for the raster page;
- recorded dimension evidence with `evidence_origin: ocr`;
- admitted an OCR-assisted width chain only because the native element mark,
  footprint, leader, dual-axis ticks, scale, printed-mm declaration and class note
  all corroborated it;
- produced a `v1_ocr_assisted` finding with origin
  `v1_ocr_assisted_comparison`;
- used no provider, no API key, no network and no model download.

The `ocr-status` command reports `available`, `disabled` or `unavailable` with the
real reason (missing pinned models, missing local backend, frozen build without
marker). The analysis view shows the same state and the limitation that an
OCR-dependent page is limited, not fully analyzed. The bridge is not wired into
the installed 0.7.9 shell; that remains a packaging/release decision.

## 5. Universal input accountability (schema v18)

Purely additive tables:

- `run_inputs` — one row per selected input occurrence with ordinal, path, kind,
  content hash, detailed status, disposition, reason, duplicate-of occurrence,
  run-file link and page counters.
- `run_input_pages` — per-occurrence mapping onto the existing shared
  `run_pages` evidence, with reuse flag and per-page disposition.

Identity is occurrence-based, not content-based. Two paths with identical bytes
get distinct `input_id`s and share the same evidence; a corrupt, encrypted,
zero-page, unsupported or disappeared row never overwrites another occurrence.
Historical pre-v18 runs use an explicit legacy projection and are flagged
`authoritative: false`.

Handled dispositions include: valid single/multipage PDF, native/raster/mixed,
rotated pages, identical content at different paths, corrupt PDF, zero-page PDF,
encrypted/password-protected PDF, unsupported non-PDF, disappeared source and
newly unreadable source. Individual page extraction failures remain page-scoped.

## 6. Reconciliation and truthfulness

Every full review exposes:

- selected occurrences, PDF occurrences, unsupported inputs;
- accepted supported PDFs and corrupt/unreadable inputs;
- duplicate-content occurrences and shared-evidence reuse;
- discovered pages (per occurrence) and unique evidence pages;
- registered pages, native-analyzed pages, OCR-required/completed/incomplete;
- failed/limited pages;
- processed/limited/failed/pending/deferred inputs;
- V1 and V2 stage completion;
- outstanding work and explicit limitations.

`accountability_complete` means every selected occurrence and page has a terminal
disposition. `processing_complete` additionally requires no failed/unsupported
input, no failed page and no incomplete required OCR. `engineering_complete`
requires V1 and V2 stage completion. These are deliberately different claims.
A run may be fully accountable while remaining partially analyzed.

The Rust job only reports a clean "Lokið" when the persisted reconciliation says
`processing_complete: true` and the V2 projection says engineering work is
complete. Otherwise it reports "Lokið að hluta". A missing or unreadable status
is treated as incomplete.

## 7. Isolated qualification evidence

Full JSON: `snapshots/offline_core2/qualification-2026-10-26.json`.
Runner: `bim_review_engine/tools/offline_core2_qualification.py`.
The JSON records `source.head = a1047adef1c71db438329c87c332a01454dac4a9` and
`tree = c91bc9690b063edb4bc0428e745d5985fba0b1c2`.
Local OCR runtime: `available`, RapidOCR 3.10.0 + ONNX Runtime, pinned manifest
`ppocrv6-small-onnx-rapidocr-3.10.0`; `provider_required: false`.

All runs used disposable synthetic collections under a temporary data root.
Provider keys were removed from every child process; case G additionally
monkey-patched Python socket APIs to refuse all network access.

| Case | Run ID | Inputs | Pages | OCR | Findings | Result |
|---|---|---:|---:|---|---:|---|
| A native full review | `run-20261026-053300-03a5283f` | 2 | 2 | 0/0 | 2 V1 native | V1 complete; V2 partial/open questions |
| B mixed native+raster OCR | `run-20261026-053303-bb50947f` | 2 | 2 | 1/1 | 2 (1 native, 1 OCR-assisted) | real local OCR admitted |
| C input accountability | `run-20261026-053309-8de7282d` | 7 | 6 | 1/4 | 0 | run failed; 1 unsupported, 3 corrupt, 1 duplicate |
| D matching control | `run-20261026-053425-75795c91` | 2 | 2 | 0/0 | 0 | no false finding |
| E pause/resume | `run-20261026-053429-b0bbcff1` | 2 | 2 | 0/0 | 2 | paused then resumed |
| F OCR unavailable | `run-20261026-053434-679c66cf` | 2 | 2 | 0/1 | 0 | native work continued; page limited |
| G network blocked | `run-20261026-053438-59a1c5b7` | 2 | 2 | 1/1 | 2 (1 OCR-assisted) | completed with sockets blocked |
| H repeatability 1 | `run-20261026-053443-06acec8a` | 2 | 2 | 1/1 | 2 | stable fingerprints |
| H repeatability 2 | `run-20261026-053448-7a1ff189` | 2 | 2 | 1/1 (cache) | 2 | same fingerprints; OCR 1.423 s → 0.002 s |

Additional evidence:

- Case C: `run_status=failed`, `accountability_complete=true`,
  `processing_complete=false`, `outstanding_work=13`; every one of the 7 selected
  occurrences has its own disposition. The duplicate `sub/a-copy.pdf` keeps a
  distinct `input_id` and points to `a.pdf` as its content source.
- Case E: pause request confirmed `paused=true` and `status=paused`; resume
  returned `paused=false` and the same 2 findings.
- Case G: `provider_requests=0`, `provider_live=false`; the OCR run completed in
  1.433 s with all socket APIs blocked.
- Case H: identical finding fingerprints across two runs; the second OCR run
  completed in 0.002 s from the local cache instead of 1.423 s of inference.

## 8. Performance baseline

Single-machine, isolated, synthetic, warm OS caches. Times are bridge stage wall
time, not a production benchmark.

| Case | scan | extract | index | detect | visual | Total |
|---|---:|---:|---:|---:|---:|---:|
| A native | 0.429 | 0.370 | 0.632 | 0.612 | 0.716 | 2.759 s |
| B mixed OCR | 0.350 | 0.315 | 2.168 | 0.614 | 0.832 | 4.279 s |
| C accountability | 0.401 | 0.346 | 73.207 | 0.872 | 0.813 | 75.639 s |
| D control | 0.332 | 0.298 | 0.607 | 0.634 | 0.772 | 2.643 s |
| E pause/resume | 0.369 | 0.381 | 0.633 | 0.626 | 0.703 | 2.712 s |
| F OCR unavailable | 0.400 | 0.344 | 0.715 | 0.616 | 0.722 | 2.797 s |
| G network blocked | 0.336 | 0.310 | 2.191 | 0.583 | 0.738 | 4.158 s |
| H run 1 | 0.379 | 0.329 | 2.252 | 0.590 | 0.696 | 4.246 s |
| H run 2 | 0.283 | 0.302 | 0.603 | 0.684 | 0.848 | 2.720 s |

The accountability collection is deliberately abnormal: four sparse pages with
almost no native text each trigger a bounded full-page OCR pass (16.3–22.6 s per
page, 73.2 s total). This is the current worst case for pages with too little
native text to establish sufficiency. Normal native sheets skip OCR (A, D, E =
0 OCR pages). The OCR planner and pre-check remain bounded; no worker count was
increased.

Rendering and OCR inference dominate the abnormal case. This baseline is small
and synthetic; it is not a 116/200/500-sheet corpus result.

## 9. Tests added or updated

Python:

- `tests/test_offline_core2_accountability.py` — occurrence identity, duplicate
  evidence reuse, corrupt/encrypted/zero-page/unsupported dispositions, resume
  idempotence, disappeared inputs, contract/PDF agreement.
- `tests/test_offline_core2_full_review.py` — bridge full review, V1+V2 execution,
  cross-pipeline no-duplicate, detect reuse, pause/resume, OCR status and no
  provider.
- `tests/test_offline_core2_real.py` — real pinned OCR through the bridge,
  OCR-assisted evidence/finding and no provider.
- `tests/test_migration.py`, `test_ocr_storage.py`,
  `test_stage3_two_blocker_2026_10_23.py`, `test_stage4b_p1_provenance.py` —
  schema 18 / contract 1.15.0 assertions.
- `test_phase5i_frozen_artifacts.py` — logged constants.py rebaseline.

Rust:

- `heild` plans `extract/index/detect/visual`.
- Offline flags are forwarded to every step.
- `--resume` reaches `detect`.
- Explicit offline-review request validation.
- A completed V2 ledger with open mandatory questions is still partial.
- Missing processing-completion evidence is incomplete.

Desktop:

- `layout_contract_test.mjs` — offline full review is the default; the quick level
  does not discard it; the explicit UI flags are sent.
- `analysis_copy_contract_test.mjs` — local OCR is surfaced with a limitation, not
  as a provider feature.

Results on the final code state: focused Core 2 suite **10 passed in 15.25 s**;
complete Python suite **2318 passed, 7 skipped in 1535.02 s**; desktop
`typecheck`, layout **104/104**, analysis and analysis-copy contracts passed;
Rust `cargo test` **165 passed, 1 ignored**; packaging contract tests passed. See
`TESTING.md` for the exact commands.

## 10. Frozen/installed boundary

- No installed application or production database was touched.
- The desktop bridge is not wired into installed 0.7.9.
- A frozen build still fails closed on OCR without the explicit qualification
  marker.
- No installer, release, tag or push was produced.
- The source V2 path still requires the existing `BIM_V2_DEV` + synthetic-root
  qualification environment outside the installed production shell.

## 11. Known gaps and non-claims

1. **GUI action not automated.** The source bridge/Rust contract and real
   OCR/analysis runs were exercised, but no graphical Windows WebView2 session
   was clicked through end-to-end in this environment. This is not an installed
   GUI PASS.
2. **Installed OCR is still gated.** The normal packaged 0.7.9 application cannot
   activate OCR until a later authorized packaging/release gate. Core 2 does not
   change that.
3. **V2 remains native-equivalent.** The accepted boundary from Offline Core
   1R-C is preserved: V2 does not consume OCR text. OCR-assisted comparisons are
   V1 and require independent native geometry. A raster-only page with no native
   geometry may therefore produce advisory OCR evidence but no OCR-assisted
   comparison; it is reported as limited, not compared.
4. **Same-path duplicate selection is not a normal UI operation.** The desktop
   selects a folder, so one path appears once. Identical bytes at different paths
   are preserved as distinct occurrences. Explicit same-path repetition would
   need a future multi-root/occurrence selector.
5. **Abnormal sparse-page OCR cost.** Four sparse synthetic pages cost 75 s of
   local OCR. A future performance slice should consider a stricter native-
   sufficiency rule for pages with no dimension/title-block content.
6. **V2 open questions make many runs partial.** A completed V2 task ledger with
   unresolved mandatory questions is reported as partial by design. This is
   truthful but may surprise an operator who expects "Lokið" whenever tasks
   finish.
7. **Pause granularity during indexing/OCR.** The cooperative Pause is honoured
   by the V2 engineering pass at task boundaries. During extraction/indexing or
   an executing OCR inference, the child completes the current step/page; Stop is
   the hard interruption path. Completed pages and OCR cache evidence are durable
   and are reused on resume. No hard cancellation of an executing ONNX inference
   is claimed.

## 12. Next authorized stage

No later Offline Core, packaging or release slice is authorized by this record.
The next step is an **independent end-to-end acceptance review** that includes
the graphical source-desktop action, a clean installed/frozen qualification
decision for OCR, and an adversarial check of schema v18 occurrence mapping. Do
not start Offline Core 3 or package an installer automatically.

## 13. Classification

**OFFLINE CORE 2 IMPLEMENTATION PASSED — READY FOR INDEPENDENT END-TO-END
ACCEPTANCE**

with the explicit limitation that the graphical source-desktop action is not
automated and the installed/frozen packaging gate is intentionally untouched.
An independent reviewer must still perform the GUI action and the independent
adversarial review before any release claim.

