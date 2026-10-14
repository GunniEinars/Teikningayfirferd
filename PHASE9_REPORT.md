# Phase 9 — Cross-Drawing Intelligence, Intelligent Skill Routing & Project Documentation

Version context: source change on top of the accepted **Installed DEV 0.6.5**
(Phase 8). Prior accepted release: 0.6.3 → 0.6.4 → 0.6.5.

This report distinguishes **PROVEN** (observed from code/runtime/tests),
**IMPLEMENTED** (production changes), **VERIFIED** (paths actually exercised),
**NOT VERIFIED** (requires another environment/manual action), and
**LIMITATIONS**.

---

## A. Architecture changes and relationship-graph improvements

**IMPLEMENTED (deterministic, offline).**

- New module `bim_engine/cross_drawing.py`: a **read-only projection** over the
  existing relationship graph (`relationship_nodes`/`relationship_edges`),
  `drawing_identities`, `markers` and `"references"`. No parallel source of
  truth, no new pipeline.
  - `DrawingNode` — identifier, discipline, type, category, revision, scale,
    agreement, evidence-based `view_kinds`, confidence, provenance.
  - `Relationship` — source/target, edge type, basis, confidence, reference id,
    marker kind, **resolution status copied verbatim**, provenance, stable
    `dedupe_key`.
  - `missing_references` / `ambiguous_references` surfaced honestly.
  - `resolved_page_pairs()` / `candidate_pairs()` — the **narrowed** candidate
    set drawn only from stored evidence.
  - `classify_view_kinds()` — located marker glyphs first; a title-block
    category only as a fallback hint; `("unknown",)` when unsupported.
- The engine already represented identifiers, references/targets,
  missing/ambiguous references and source-to-target edges (Phase 2). Phase 9
  adds the typed, provenance-carrying projection and the narrowed candidate set
  used for targeted scheduling.

**PROVEN:** `test_phase9_cross_drawing.py` (7 tests) drives the production
`IndexingController` path and asserts attributes, resolution/provenance,
missing/ambiguous surfacing, unrelated-pair exclusion, determinism and
view-kind honesty.

## B. Intelligent Skill Router

**IMPLEMENTED.**

- New module `bim_engine/skill_router.py`: deterministic-first `SkillRouter`
  producing a `RoutingPlan` of `SkillDecision`s.
  - page scope: `selected` + `reason`, or `skipped_reason ∈ {not_applicable,
    prerequisite_unmet, insufficient_context}` with `missing_context`;
  - relationship scope: targeted cross-drawing decisions for candidate pairs
    where both endpoints selected a `relationship_scope` skill;
  - prerequisites (`evidence_finding_validation` gates `dimension_consistency`);
  - stable `dedupe_key` + `context_digest` per decision;
  - `RoutingPlan.summary()` = bounded audit projection.
- Extends the Phase 8 registry (`skills.py`) without changing its `route()`
  contract. `DimensionConsistencySkill` declares `relationship_scope = True`.
- Uses only the two qualified skills (Dimension Consistency, Evidence &
  Finding Validation). No speculative discipline catalogue added.

**PROVEN:** `test_phase9_skill_router.py` (7 tests): selection/skip reasons,
determinism, dedupe stability, insufficient-context honesty, prerequisite
reporting, relationship-scope scheduling, and the controller's persisted audit.

## C. Concurrent task integration and persistence compatibility

**IMPLEMENTED.**

- `VisualController._run_engineering_skills` now builds the cross-drawing graph,
  builds contexts, routes through `SkillRouter`, derives the scheduled pages
  from the plan, and records an auditable `routing` summary plus
  `relationship_targets` on the `visual_skill_runs` provenance row.
- Analysis semantics are unchanged: `compare_dimension_pairs` and persistence are
  untouched; only *why/how* scheduling proceeds is added.
- Schema, migrations, atomic claiming, concurrency, consent, checkpoints,
  pause/stop/resume and progress reporting are unchanged.
- Historical/stopped runs (`skills_enabled = 0`) are never retroactively
  reprocessed — unchanged from Phase 8.

**PROVEN:** Phase 8 tests (28) still pass; the new controller-integration test
asserts the routing audit is persisted and GT-2 is unaffected. Full suite: see
§F.

## D. Engineering quality comparison with Phase 8

Reproducible offline harness: `bim_review_engine/tools/phase9_qualification.py`
→ artifact `snapshots/phase9/phase9-qualification.json`. It builds several
**independent** synthetic runs (not one hard-coded GT-2 case) through the
production persistence path and measures the deterministic behaviour.

| Metric | Result |
|---|---|
| Genuine discrepancy (7200 vs 7500, grid A–B) | surfaced (TP=1) |
| Equivalent measurements (`7.2 m` ≡ `7200 mm`) | recognised equal, not a conflict |
| Incorrectly associated dimension (A–B vs B–C) | not a conflict |
| Unrelated drawings (same labels, no edge) | not compared |
| Missing reference | surfaced, not compared |
| Ambiguous reference | surfaced, not compared |
| Candidate pairs vs exhaustive | **5 vs 10** (narrowed) |
| Model requests | **0** (offline deterministic) |
| Aggregate TP / FP / FN | **1 / 0 / 0** |

Phase 8's qualified behaviour (GT-2 detection, GT-3 unit equivalence) is
preserved. **No general engineering-accuracy claim is made from these synthetic
cases.**

## E. Runtime, tokens, and performance measurements

**PROVEN (offline):** the deterministic Phase 9 pass makes **0** model requests
and runs in microseconds–milliseconds per small fixture. Phase 8's accepted live
measurement remains the reference for live workload (2 fallback tasks · 3,910
tokens · $0.001300); Phase 9 adds no live model workload of its own and the
router itself is pure.

**UPDATE (2026-10-13) — live measurement now PROVEN.** A controlled, explicitly
authorized live DeepSeek qualification was subsequently run on the unchanged
synthetic `SYNTH-ACCEPT-061` fixture under Installed DEV **0.6.7** (see
`PHASE9_FINAL_ACCEPTANCE_REPORT.md` §J and
[`snapshots/phase9/phase9-live-qualification.json`](snapshots/phase9/phase9-live-qualification.json)).
Measured: `vis-20261013-150415-4a9c20ea`, **59** provider requests · **283,952**
tokens · **$0.099290** · **182.5 s** engine elapsed · 8-worker concurrency;
deterministic dimension **TP=1 / FP=0 / FN=0**; GT-2 surfaced, GT-3 correct. One
provider `region_discovery` call was truncated at the output-token ceiling
 (partial coverage on the section page), handled honestly; no production defect.

## F. Regression tests and independent adversarial review

**VERIFIED (this repository):**

| Suite | Result |
|---|---|
| Python engine (`pytest tests`) | **834 passed, 6 skipped, 0 failed** (incl. 25 Phase-9 tests + documentation-integrity tests) |
| Rust (`cargo test`, x86_64-pc-windows-gnu) | **75 passed, 0 failed, 1 ignored** |
| TypeScript (`tsc --noEmit`) | clean |
| Frontend layout contract | **27/27 passed** |
| Phase 9 offline qualification | TP=1, FP=0, FN=0; 0 model requests |
| Frozen-artifact guard | green (mutable code registry rebaselined with recorded transitions) |

**Independent adversarial review: NOT PERFORMED in this session.** The Phase 9
changes are ready for it; per `AGENTS.md` a substantial change requires an
independent adversarial review before release, and this report does not claim
one.

> **Superseded 2026-10-13.** An independent, fresh-context adversarial review was
> subsequently performed (findings F1–F7 + Cap; corrections shipped in Installed
> DEV **0.6.7**) and a controlled live DeepSeek qualification was run. See
> [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §A and
> §J. The original statement is preserved above as history.

## G. Installed DEV release version and integrity verification

**VERIFIED (built):** `./build_release.ps1 -Mode installed -Version 0.6.6`
completed against the current source. The Python engine was frozen with
PyInstaller, staged and verified byte-identical to the fresh freeze; the Tauri
app built for `x86_64-pc-windows-gnu`; NSIS produced a non-admin (`currentUser`)
setup; version files were restored afterwards (no `0.6.6` residue in
`tauri.conf.json`/`Cargo.toml`/`package.json`/`Cargo.lock`).

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.6.6-x64.exe`
- Size: **27,585,937 bytes**
- SHA-256: **2308C9B94A9ACA1A41AB4177366B55B37DE09CE69E968C7FDDADE74005EF9B9B**
- Main exe SHA-256: **AF6CADE0F883B41BAD5F35EEA50779866505EE2719AC813FCD8FAA015C61542D**
- Engine `bim_bridge.exe` SHA-256: **0F15DD2CBEB4C58857CB4394301F9D24A616B3817727E2A7EAFA28185CB923F1**
- Engine tree SHA-256: **8efed2339c18127fda22b86a2c17c8e4ee7474ff858281c4b38424933c8b1803** (29 files)
- Manifest: `dist/phase6c/release/build-manifest-0.6.6.json`

**NOT VERIFIED:** the installer was **not executed/installed** in this session, so
Start-menu launch and installed-engine hash after install are not confirmed. No
USER/portable installer was produced. The previously accepted installed release
remains 0.6.5 until 0.6.6 is installed and manually validated.

## H. DEMO21 and historical data preservation

**VERIFIED (read-only):**

- Data root `%LOCALAPPDATA%\Teikningayfirferd`: file count **799**; `projects.json`
  SHA-256 `0000000000000000000000000000000000000000000000000000000000000000`
  (unchanged prefix `00000000…0000`); `projects.json` last written
  `2026-10-12T23:50:12Z` (before this session).
- **DEMO21** (`prj-1111111111111111`): `bim_review.sqlite3` last written
  **2026-10-12T21:00:31Z**, byte size 12,345,678 — untouched (matches the Phase 8
  record). It was never opened for writes, resumed, reset or reprocessed.
- Frozen Phase 5F/5G artifacts verified byte-for-byte unchanged by the guard
  test.

## I. Documentation audit, updates and verification

**IMPLEMENTED.** Authoritative documents created at the repository root (none
existed before):

`README.md`, `ARCHITECTURE.md`, `BUILD.md`, `DEVELOPMENT.md`, `TESTING.md`,
`RELEASING.md`, `ENGINEERING_SKILLS.md`, `OPERATIONS.md`, `SECURITY.md`,
`CHANGELOG.md`, `AGENTS.md`.

**Outdated/absent information corrected:** there was **no** authoritative README,
architecture, build, development, testing, release, skills, operations or
security documentation; there was **no** `AGENTS.md`. The historical `PHASE*.md`
reports and `snapshots/**` are preserved untouched as evidence.

**Build instructions** document the actual scripts (`build_release.ps1`,
`desktop/packaging/bim_bridge.spec`, `package.json` scripts), the
`x86_64-pc-windows-gnu` target, MinGW, NSIS, non-admin install, ASCII build
paths, build manifests and hash verification.

**Verification:** `tests/test_phase9_documentation.py` (PROVEN) checks that all
authoritative docs exist, that every internal Markdown link resolves, and that
the code modules/scripts/snapshots the documents reference exist.

**Remaining documentation gaps:** competitive/UX documentation and a
localisation guide are not yet written; no USER-distribution guide exists because
no USER distribution exists.

## J. Known limitations and recommended next priorities

**LIMITATIONS**

- The 0.6.6 installer was built and hash-verified but **not installed**, so the
  installed GUI launch and post-install engine hash are not validated.
- ~~No Phase-9 live DeepSeek qualification was run (offline deterministic pass
  only). Live token/cost for Phase 9 is not measured.~~ **Superseded
  2026-10-13:** a controlled live qualification was run on the synthetic fixture
  (§E update; acceptance report §J). Live token/cost for a Phase-9 workflow are
  now measured (59 requests · 283,952 tokens · $0.099290 · 182.5 s).
- ~~No independent adversarial review of Phase 9 was performed.~~ **Superseded
  2026-10-13:** the review was performed (F1–F7 + Cap) and its corrections were
  shipped in Installed DEV **0.6.7**; see
  [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §A.
- Reference resolution for truncated identifiers remains conservative
  (`insufficient`/`ambiguous` are recorded, not resolved).
- View-kind classification is intentionally honest (`unknown`) rather than
  exhaustive.
- The model-assisted dimension extraction contract on arbitrary real drawings is
  validated by unit tests and the deterministic routing rule, not by broad live
  production evidence.

**Recommended next priorities**

1. ~~Independent adversarial review of the Phase 9 modules and integration.~~
   **Done 2026-10-13** (F1–F7 + Cap; see
   [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md) §A).
2. ~~A content-authorized live qualification run to measure Phase 9 routing on
   synthetic content (verify the exact content fingerprint first).~~ **Done
   2026-10-13** (acceptance report §J).
3. Extend `cross_drawing.py` with disciplined, evidence-backed relationship
   enrichment only where it demonstrably improves coverage.
4. Add discipline-specific skills **only** with measured value and offline
   qualification, one at a time.

---

## FINAL VERDICT

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW

(Independent adversarial review and a live Phase-9 qualification have **not**
been performed; this is not a production-certified result.)

> **Superseded 2026-10-13.** Both the independent adversarial review and the
> controlled live Phase-9 qualification were subsequently completed, and the
> Installed DEV **0.6.7** release built from the review corrections is the current
> accepted install. The current authoritative status and verdict live in
> [`PHASE9_FINAL_ACCEPTANCE_REPORT.md`](PHASE9_FINAL_ACCEPTANCE_REPORT.md)
> (§A review, §J live qualification, §K installed-GUI/demo verification). This
> historical verdict is preserved unchanged above.
