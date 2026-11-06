# DEVELOPMENT

Developer workflow, conventions, and safety rules for working in this
repository. For build/release specifics see `BUILD.md` and `RELEASING.md`.

## Source tree organisation

```
bim_review_engine/
  bim_engine/        engine modules (importable package)
  tests/             pytest suite (offline by default; live tests are opt-in)
  tools/             offline qualification harnesses (no model, no network)
desktop/
  src/               TypeScript UI (Vite)
  src-tauri/src/     Rust shell (bridge, IPC commands, jobs, credential store)
  packaging/         PyInstaller spec + release-publish helpers
snapshots/           immutable qualification artifacts + mutable code registry
dist/phase6c/release/  current 0.9.5 installer + previous 0.9.4 + build manifests
PHASE*.md            historical phase reports (preserved; do not delete)
clean_dev_workspace.ps1  dry-run-first cleanup of regenerable build artifacts
```

## Workspace hygiene

- One active repository root, one artifact root. Do not create sibling project
  copies, experimental clones or per-build directories beside the repository.
- Regenerable outputs live in `dist/`, `desktop/dist`,
  `desktop/src-tauri/engine` (staged), `%USERPROFILE%\Build\bim-pkg`, and
  `%USERPROFILE%\Build\bim-target`.
- `clean_dev_workspace.ps1` is a preview unless `-Execute` is supplied. Use
  `-Categories` to select `PythonCaches`, `RustTarget`, `FrontendBundle`,
  `BuildStaging` (default) or the opt-in `StagedEngine` / `NodeModules`.
- Never clean `%LOCALAPPDATA%\Teikningayfirferd`, `bim_review_engine/data`,
  `snapshots`, `bim_review_engine/bim_engine/ocr_models`, `.venv-ocr`, or
  `dist/phase6c/release`.
- Historical archive and recovery material:
  `%USERPROFILE%\Build\_archive\teikningayfirferd\workspace-cleanup-2026-11-06`.
  The one-time deletion record is
  `snapshots/workspace_cleanup_2026-11-06/deletion-manifest.json`.

## Python / Rust / TypeScript responsibilities

- **Python** owns *all* engineering logic: extraction, indexing, reconciliation,
  detection, visual planning/execution, comparison, evidence validation, skills,
  persistence and reporting. It is the frozen sidecar at release.
- **Rust** owns the OS shell: launching/monitoring the engine, the JSON bridge,
  IPC commands, Windows credential storage, job-object crash cleanup, and
  locating paths. It must not implement analysis.
- **TypeScript** owns presentation and user interaction. It must not decide
  engineering conclusions; it displays engine verdicts and review state.

## Development conventions

- **Deterministic first.** Prefer a deterministic computation over a model call.
  A model is used only where native evidence cannot answer the question.
- **Fail closed.** Without evidence, do not compare, do not resolve, do not
  assert. Prefer a false negative over a fabricated positive.
- **Additive persistence.** Schema changes are new `_SCHEMA_Vn_SQL` blocks +
  an ordered migration step. Never drop/rewrite/reinterpret a historical row.
- **Evidence + provenance.** Every derived row must point back at the source
  (page/span/reference/skill id/version). No anonymous findings.
- **No new pipelines.** Extend the existing scheduler/controller; do not add a
  parallel execution path or an autonomous agent framework.
- **Skill identity is immutable.** A changed skill behavior means a new
  `skill_version`; never silently reinterpret an old version's results.
- **Small, focused diffs.** No unrelated refactors/renames/formatting.
- **Native identity is evidence-first.** Add title-block labels/identifier
  grammars in `profiles.py`, spatial discovery in `titleblock.py`, and canonical
  assembly in `drawing_identity.py`. Do not create a second parser; OCR evidence
  in Stage 3 must project onto the same `SpanRef`/`TextRun` contract. Short
  identifiers require a labelled field, filename correlation or collection
  membership, and every rejected/ambiguous candidate must keep its reason.
- **Profile changes are versioned.** `get_profile("auto")` is the
  general-purpose path, never Tekla. A specific profile is a compatibility mode;
  do not let generic labels reinterpret its existing value areas. Any change to
  identity/reference interpretation requires an `INDEX_RULE_VERSION` review.
- **Destructive filesystem code is closed.** Project removal, permanent deletion
  and orphan cleanup live only in `desktop/src-tauri/src/deletion.rs` and
  `orphans.rs`. The frontend names a registered project id (or an orphan
  directory name), never a path; the target is one canonical per-project engine
  data directory. Extend these modules rather than adding a generic delete API,
  and cover any change with synthetic-directory unit tests.

## Local debugging

- Engine: run the CLI directly, e.g.
  `python -m bim_engine --data-dir <dir> <command>`. Useful read-only commands:
  `status`, `index-status`, `visual-status`, `visual-findings`, `unresolved`.
- Bridge protocol: `desktop/bridge/bim_bridge.py` implements the stdio JSON
  protocol; the Rust side is `desktop/src-tauri/src/bridge.rs`.
- Frontend: `npm run dev` (Vite) + the Tauri shell.

## Safe testing environments

- **Never** point tests or ad-hoc scripts at the installed data root
  (`%LOCALAPPDATA%\Teikningayfirferd`) for writes. Use pytest `tmp_path` or a
  disposable copy.
- Migration tests build a genuine old-version database **inside the test's own
  temp directory** (see `tests/test_phase9_*` and `tests/test_migration.py`);
  they never read or mutate the installed fixture.
- Live provider tests are opt-in and require explicit authorization; do not run
  them against real client drawings.

## Version control

Source control and GitHub integration follow `GIT_WORKFLOW.md`: confirm the
authoritative root with `git rev-parse --show-toplevel`, use feature branches for
risky work, commit/test/review before pushing, never commit secrets or
confidential client/drawing content, and keep every installer traceable to one
exact commit (commit → annotated tag → installer SHA-256).

## Agent / coding-assistant handoff

- Read `AGENTS.md` and this file before changing code.
- Update the authoritative docs in the same change when behaviour, commands or
  architecture change.
- Do not commit unless asked. When committing, stage only intended files and
  never secrets.
- Report honestly: distinguish *proven* (code/tests/runtime), *implemented*,
  *verified*, and *not verified*.

## Rules protecting Installed DEV data

1. The installed data root is **production state**. Do not delete, reset,
   migrate, reindex or resume anything under it without explicit instruction.
2. `DEMO21` (`prj-1111111111111111`) is a **stopped historical run** that must be
   preserved: do not reset its queue, repeat its tasks, or reinterpret its
   results.
3. Any migration must be atomic and backward compatible; validate on a
   **disposable copy**, never on the installed database.
4. Preserve `projects.json`, credentials and content-bound authorization.

## V2 canonical evidence foundation (Phases 1–2)

Additive engine modules implement the approved first two phases of
`ARCHITECTURE_V2.md`. They are **off by default** and must stay off the live
execution path until the documented benchmarks pass:

- `bim_engine/evidence_envelope.py` — evidence identity/generation keys,
  provenance, replayable corroboration proofs, and the frozen "who may confirm
  what" matrix. It owns the new V2 vocabulary so the frozen Phase-5H
  `constants.py` stays byte-identical (a repository guard checks that hash).
- `bim_engine/drawing_model.py` — the canonical read-only `DrawingModel` /
  `CollectionModel` projection. It must remain a pure function of the database +
  pinned `DRAWING_MODEL_VERSION`, with stable ordering and no writes. Phase 2 adds
  the shared `native_span_anchor_key` (used by both the DB projection and the live
  extraction adapter) and the public `drawing_envelopes` accessor.
- `bim_engine/orchestration.py` — orchestrator/worker/Skill execution
  **contracts** and pure decision functions. No executor, no queue, no scheduler,
  no second mutation path.
- `bim_engine/native_evidence.py` (Phase 2) — native PDF → canonical evidence
  adapters and explicit incompleteness/uncertainty (`ExtractionCompleteness`),
  evidence-bearing `NativeSourceRegion`s, and the composed `NativeEvidenceBundle`.
  It must reuse the production parsers, read only, and never fabricate a region or
  a coordinate.
- `bim_engine/semantic_corroboration.py` (Phase 2) — replayable semantic
  verification. **Every verifier must enforce the deterministic-producer guard**
  and re-derive the claim from the source; a proof type's capability set and
  required aspects are frozen in `PROOF_CAPABILITIES`/`REQUIRED_ASPECTS`, and
  `semantic_promotion_allowed` only trusts a verification bound to the exact claim
  (`claim_digest`). Unit normalisation must use the shared
  `skill_dimension.normalize_dimension_quantity` (never a private copy); a verifier
  must require a usable source location and fail closed on malformed claims; and
  page derivation is memoised per verification operation, keyed by the page's own
  source fingerprint. A new claim kind must add a proof type *and* tests, or it
  fails closed as `unprovable`.

Rules for future work on this layer:

1. **No new table, no migration, no second source of truth.** If a schema change
   is ever genuinely required, it is additive, version-gated and validated on a
   disposable copy — never on `%LOCALAPPDATA%\Teikningayfirferd`.
2. Do not modify the frozen Phase-5H files listed in
   `snapshots/phase5h/phase5h-baseline-manifest.json`
   (`test_phase5i_frozen_artifacts.py` enforces this); add new modules instead.
3. Keep the layer network-free and AI-import-free
   (`test_detection.py::test_package_has_no_network_or_ai_imports`).
4. A behaviour change is a new version (`DRAWING_MODEL_VERSION`,
   `ORCHESTRATOR_CONTRACT_VERSION`, `EVIDENCE_ENVELOPE_VERSION`,
   `SEMANTIC_VERIFICATION_VERSION`, `NATIVE_EVIDENCE_ADAPTER_VERSION`).
5. Phase 2 tests that make a "native PDF" claim must use *real* synthetic PDFs
   (`tests/_pdf_fixture.py`) driven through `ProcessingController` →
   `IndexingController`, not hand-seeded rows.

## Offline Core 2 full-review and input accountability

- The canonical source full-review profile is explicit: the desktop sends
  `offline_full_review: true` and `ocr: true` with
  `analysis_mode: "v2_engineering"`; Rust validates and forwards
  `--offline-full-review`, `--offline-ocr` and
  `--native-dimension-comparison`. The bridge builds the engine configuration
  from those flags. Do not add an environment-variable activation for the normal
  review path; the only environment variables are the existing V2 development
  qualification root and the frozen-build OCR marker.
- Schema v18 adds `run_inputs` and `run_input_pages`. `run_files`/`run_pages`
  remain the content/evidence layer; occurrence identity lives in `run_inputs`.
  A duplicate-content path must keep its own `input_id` and map onto the shared
  `run_pages` rows. Do not collapse occurrences by content hash. Historical
  pre-v18 runs have no occurrence rows and must use the explicit legacy
  projection (`authoritative: false`).
- Processing accountability and engineering comprehension are separate.
  `accountability_complete` means every occurrence/page has a terminal
  disposition; `processing_complete` additionally excludes failed/unsupported
  inputs, failed pages and incomplete required OCR; `engineering_complete`
  requires V1 and V2 stage completion. Never present `accountability_complete` as
  a successful engineering review.
- The normal job may report "Lokið" only when the persisted reconciliation says
  `processing_complete` and the V2 projection is not partial. Missing/unreadable
  status is incomplete.
- The source bridge is still not wired into installed 0.7.9; frozen builds remain
  fail-closed for OCR. Do not package or release this profile without a new
  authorization.

## Stage 1–3 offline OCR and fusion (isolated, feature-flagged OFF)

The OCR layer is deliberately separate from the default engine, and Stage 3
fusion is also opt-in:

- Both flags default OFF: the Stage 1 master (`ocr_experimental_enabled` /
  `BIM_OCR_EXPERIMENTAL`) and the Stage 3 fusion flag (`ocr_fusion_enabled` /
  `BIM_OCR_FUSION`). Fusion does nothing unless both are enabled. A frozen
  build additionally requires `bim_engine/ocr_models/QUALIFICATION_AUTHORIZED`;
  the bridge and Rust launcher strip ambient OCR variables for installed builds.
- `ocr_engine.py`, `ocr_policy.py`, `ocr_evidence.py`, `ocr_store.py`,
  `ocr_qualification.py`, `ocr_fusion.py`, `ocr_integration.py` and
  `analysis_coverage.py` are the canonical owners. Do not add a second OCR
  pipeline, title-block parser, graph, scheduler, database or provider path.
- The default V1/V2 modules must not import the OCR runtime. `indexing.py`
  imports only the neutral feature flag; the integration module is imported
  lazily inside the guarded branch. `tests/test_ocr_qualification.py` enforces
  the source-level guard.
- OCR observations remain raw evidence in the v14/v15 `ocr_*` tables.
  `text_spans`
  stays native-only. When fusion is enabled, OCR observations are projected onto
  the same `SpanRef`/`TextRun` contract and may flow through the existing
  identity/reference parsers with `evidence_origin` and confidence; they must
  never be written directly to identity/edge/finding tables by the OCR layer.
- Agreement keeps native coordinates; disagreement retains both observations;
  duplicate/truncated OCR observations and duplicate native/OCR references are
  suppressed; ambiguity is preserved. OCR confidence alone must not admit a
  short identifier or create a verified engineering fact.
- Read coverage is separate from task completion and is **pass-scoped** (schema
  v16). `analysis_run_passes` names a processing pass,
  `analysis_run_pass_completeness` is immutable history and
  `analysis_run_completeness` is the latest-row pointer. Use
  `analysis_coverage`/`coverage_status`/`pass_id`; do not reinterpret the legacy
  `complete` field as engineering completeness. An OCR-disabled or failed
  re-index of the same run writes an explicit current-pass row and cannot inherit
  an earlier pass's `fully_analyzed`. A blank OCR result is unread; a mixed page
  with native evidence and failed required OCR is partially analyzed. A required
  identity that is neither resolved nor explicitly ambiguous cannot be
  `fully_analyzed`, unless the page is explicitly classified as a non-drawing
  page (`identity_applicability=not_applicable`). The legacy page-scoped
  `analysis_completeness` table is historical and must not be used for a new
  run's report.
- Non-drawing classification is positive evidence, not the absence of a drawing
  number: an explicit cover/index/notes/legend heading (English/Icelandic) with
  no title-block structure is `not_applicable`; a text-only page with no title
  block/geometry may also be a supporting document. Everything else without
  enough evidence is `insufficient`. Never classify every numberless page as a
  cover.
- OCR work is cache-keyed and durable. The key includes the renderer version and
  the model/runtime generation. Reuse completed evidence before rendering (do
  not pay render cost on a warm cache hit), recover interrupted work for the
  current analysis run only, and cancel only at safe page/region boundaries. Do
  not invent a parallel scheduler.
- Verify the source through `project_files.resolve_source` **before creating any
  durable OCR run/region**, copy the verified bytes into a per-runtime immutable
  snapshot, verify the snapshot hash, and recheck the original file stat at the
  page boundary. A changed/missing/unregistered source fails closed and the new
  OCR evidence is rejected. Never attribute OCR evidence to a stored hash
  without checking the current bytes.
- Observation queries must be scoped by `region_id`, `generation_id` or
  `analysis_run_id`. Normal queries exclude failed/superseded regions; audit
  callers must opt into `include_invalidated=True`. Do not add an unscoped
  page-level "all lines" accessor.
- Raster-only/image-dominant regions use a bounded 0/90/180/270 candidate set and
  a bounded ±5° deskew fallback when the best quadrant read is weak. Preserve the
  chosen applied rotation and the actual line orientation; do not force a
  single orientation on a mixed native/rotated page.
- Every OCR region carries a stable plan/model/render `generation_id`. Current
  coverage counts only the active generation; superseded rows stay auditable.
  A page may be marked indexed only when no current-generation required region
  remains pending.
- A bounded local pre-check runs before inference. Confidently blank regions are
  recorded `inspected_no_text` and skip all rotations/deskew; sparse/line-work
  regions get one upright pass and bounded fallbacks. Do not lower the
  faint-ink threshold or discard line work to make a benchmark faster, and do
  not assume whitespace means engineering analysis is complete.
- Tile plans are capped and an aggregate page pixel budget applies. A truncated
  plan must force partial coverage; never report `fully_analyzed` for unprocessed
  area. Adaptive contrast uses 2-D grayscale, not an RGB round-trip.
- Models are pinned under `bim_engine/ocr_models/` with a versioned manifest and
  SHA-256 verification. Never add a runtime model download, PaddleOCR or a second
  OCR engine. Any model change requires a new manifest/hash and a new cache
  generation.
- OCR tests that need the runtime use the isolated environment in
  `requirements-ocr.txt`; the standard suite must keep working without those
  dependencies (real-model tests skip). Real acceptance is
  `tests/test_ocr_stage3_real.py`; the deterministic final-gate regressions are
  `tests/test_stage3_remediation_2026_10_23.py`; measurements are produced by
  `tools/benchmark_stage3_remediation.py`.
- Never run OCR qualification or migration tests against
  `%LOCALAPPDATA%\Teikningayfirferd` or any installed database. The qualification
  tool refuses production/application data roots and creates a new temporary DB.
- Stage 3 does not change title-block grammar, identifier profiles, references,
  reconciliation, rules, prompt versions, analysis execution or consent
  enforcement. It reuses the Stage 2 owners. Stage 4–7 work remains out of scope.
- UI copy follows the product identity: Teikningayfirferð is the analysis
  engine; external AI is optional assistance. Keep provider names out of
  ordinary analysis headings/labels/buttons. Provider identity must remain in
  Settings and in detailed consent text (provider + data categories).
- Use `desktop/src/analysis_status.ts` for the optional-AI status state; do not
  duplicate provider-consent logic in view code. Missing optional AI consent is
  informational, not a warning. Run `npm run test:analysis` and
  `npm run test:analysis-copy` after copy/status changes.
- Do not advertise OCR, universal drawing interpretation or Stage 4–7
  capabilities in the UI. Capability metadata remains versioned and future
  dynamic capability rendering is deferred to the UI integration stage.
