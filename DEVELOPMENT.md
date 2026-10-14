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
dist/phase6c/        built installers + build manifests
PHASE*.md            historical phase reports (preserved; do not delete)
```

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
