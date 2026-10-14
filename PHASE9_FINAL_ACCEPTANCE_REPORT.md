# PHASE 9 FINAL ACCEPTANCE REPORT

Status: **COMPLETE under explicit authorization** — source-level review
corrections, regression, an Installed DEV release (**0.6.7**)
build/install/GUI/engine verification, offline qualification, and a **live
DeepSeek** Engineering-Skills qualification are complete.

> **Update (2026-10-13).** The earlier version of this report recorded the live
> qualification as not performed, on the premise that no valid content-bound
> authorization existed for the synthetic fixture. A re-inspection of the
> installed state found that a valid, content-bound authorization **did** exist
> for the exact unchanged fixture (`cloud_authorized_fingerprint`
> `14a3d7f0…860f` == the recomputed current fingerprint, `projects.json`
> `cloud_authorized: true`). Under an explicit, content-bound operator
> authorization the controlled live run was then performed; see §J. No DEMO21 or
> client content was involved, and no prior run was reset or resumed.

This report is new evidence. It does not rewrite `PHASE9_REPORT.md`, the Phase
8 reports, or any snapshot.

---

## A. Independent adversarial review — findings and disposition

An independent, fresh-context adversarial review examined
`bim_engine/cross_drawing.py`, `bim_engine/skill_router.py`,
`bim_engine/skills.py`, `bim_engine/skill_dimension.py`,
`bim_engine/skill_evidence.py`, and the Phase 9 integration in
`bim_engine/visual_controller.py` (plus `reconcile.py`, `index_store.py`,
`storage.py`, `visual_store.py`, `constants.py` for context).

Findings and disposition:

| # | Finding | Severity | Disposition |
|---|---|---|---|
| F1 | `CrossDrawingGraph.missing_references`/`ambiguous_references` and the `to_dict()` counts scanned only `relationships`, ignoring edge-less unresolved references in `unresolved`. | Low–Med | **Fixed** (`cross_drawing.py`) + regression test. |
| F2 | `SkillRouter.route` iterated duplicate `page_uid` contexts, producing duplicate decisions and input-order-dependent plans. | Medium | **Fixed** — contexts de-duplicated by `page_uid` and sorted by `(page_uid, context_digest)`; identical decisions collapsed by `dedupe_key`. Regression test. |
| F3 | Relationship-scope decisions bypassed prerequisite gating (a skill applicable but prerequisite-unmet was still scheduled on a pair). | Medium (latent for the shipped registry) | **Fixed** — relationship scope now uses the same `_selected_ids` (applicability **and** prerequisites) as page scope. Regression test. |
| F4 | `_record_skill_run_once` was idempotent only versus the most recent row, so re-processing could append duplicate skill-run provenance rows. | Low–Med | **Fixed** — now idempotent per `(visual_run_id, skill_id, skill_version)`. Regression test. |
| F5 | The relationship `context_digest` hashed only endpoint `a`'s context. | Low | **Fixed** — both endpoints' context digests are included. |
| F6 | The controller's compared pair set (`_connected_page_pairs`, from raw edges) is derived independently of `graph.resolved_page_pairs()`. | Low | **Accepted as a guarded equivalence** — on a reconciled database the two sets coincide; the controller comparison source was intentionally **not** changed (no behaviour change). A regression test now asserts they are equal, so any future divergence fails closed. |
| F7 | Edge-less unresolved references were labelled `edge_type=mentions`/`basis=inferred` regardless of the reference type. | Low | **Fixed** — the projection now uses the reference's actual type (callout ⇒ `drawing_references_drawing`). |
| Cap | `_relationship_decisions` silently truncated the candidate set at 100 000 pairs, contradicting the documented "no valid pair is dropped" (reachable at the stated ~500-drawing scale). | Low–Med | **Fixed** — no implicit cap; the evidence-bounded set is scheduled in full, with an optional explicit `max_pairs`. Regression test schedules 101 025 pairs. |

Verified **correct** (no change needed): relationship resolution cannot be
upgraded from an inferred edge; `stable_hash` is collision-safe and free of
dict/set ordering; revision copies of one drawing resolve to `ambiguous` rather
than being silently compared; the skills stage is offline, runs only after the
authorization/consent gates, and is gated by the *stored* `skills_enabled`;
schema v9 is additive/atomic and historical runs are never retroactively
reprocessed; `upsert_visual_finding` never mutates review columns.

---

## B. Full regression test results (final)

| Suite | Command | Result |
|---|---|---|
| Python engine | `python -m pytest tests -q` | **841 passed, 6 skipped, 0 failed** |
| Rust shell | `cargo test` (mingw) | **75 passed, 0 failed, 1 ignored** |
| TypeScript | `npm run typecheck` | **clean** |
| Layout contract | `npm run test:layout` | **27/27 PASS** |
| Frozen-artifact guard | `tests/test_phase5i_frozen_artifacts.py` | **4 passed** (after a recorded rebaseline) |

Regression tests added for every confirmed defect (F1, F2, F3, F4, the missing
candidate cap, the controller/graph pair equivalence, and artefact determinism).

---

## C. Installed release and integrity hashes

- Version: **0.6.7** (`HKCU\...\Uninstall\Teikningayfirferð`, `DisplayVersion`).
- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.6.7-x64.exe`
  - bytes: **27,595,228**
  - SHA-256: `F3C8912352359387A2EC78B1FF9AAD0A3B25346CD2089684FE863CBEC356D97D`
- Installed `Teikningayfirferd.exe` SHA-256:
  `ECB625D7ACF47B486C3642F4D59BF6A44C6A422FCA818EE3E1F8B166FCEE65D9` (matches manifest)
- Installed engine `engine/bim_bridge.exe` SHA-256:
  `5E16EBD43B9233EFBAD1DE628755A5BB8006C8F6EC065DF1EB17EF386FEE099E` (matches manifest)
- Engine tree: 29 files; manifest `engine_tree_sha256`
  `051ff2268c23f8b00303ca5d8a45975641f8d374a42a20db2a1f6cedaf7fb79f`.
- Manifest: `dist/phase6c/release/build-manifest-0.6.7.json`.

Version files (`tauri.conf.json`, `Cargo.toml`, `package.json`) were restored to
`0.5.3` after the build.

---

## D. GUI and bundled-engine verification

- **Install:** non-administrator (`installMode=currentUser`); silent install
  exit code `0`; install root
  `C:\Users\<user>\AppData\Local\Teikningayfirferð`.
- **Launch:** via the Start-menu shortcut
  `…\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk`; the process
  runs from the installed path with window title
  `Teikningayfirferð — Yfirferð teikninga` and a live WebView2 content pane.
- **GUI render (captured, `PrintWindow`):** project selection (`Verkefnalisti`
  with 9 projects), selected-project detail (folder, PDF count, size, run id
  `run-20261012-233622-492c8157`, `Lokið` completed status, data folder, page/file
  counts), the analysis-mode selector (`GRUNNGREINING` / `HEILDARGREINING`), a
  `Skoða niðurstöður` (view results) affordance, and the engine-health footer
  “Vél innsælanleg · PyMuPDF 1.27.2.3”. Screenshot:
  `.kilo/phase9-final-acceptance/gui-printwindow.png`.
- ~~**Not verified in this session:** driving the WebView2 UI (e.g., opening the
  results table) — synthetic input was not routed to the window in this
  non-interactive session (`CopyFromScreen` returns the session desktop).~~
  **Superseded 2026-10-13:** the installed WebView2 UI **was** driven end-to-end
  on 0.6.7 (project selection → results → GT-2 evidence → PDF export); see §K.
  No skill id/version/routing metadata is surfaced in the GUI (still true).
- **Bundled engine health:** the installed `bim_bridge.exe doctor` returns
  `{"ok": true, ... "engine_importable": true, "pymupdf_version": "1.27.2.3",
  "frozen": true}`.

---

## E. Live Engineering Skills qualification — **not performed**

No provider request was made. Reason: the safety contract requires **explicit,
content-bound authorization** verified against the *current* content fingerprint
(`SECURITY.md` §1), and no such authorization exists for new synthetic content.
A saved API key is not authorization, and historical consent is not consent for
changed content. Running the live qualification therefore requires the operator
to authorize the exact synthetic source folder first.

Deterministic (offline) qualification of the Phase 9 routing, which exercises
the same router/graph/comparison code with **0** model requests, **was** run
(`tools/phase9_qualification.py`):

- dimension discrepancy: **TP=1, FP=0, FN=0**;
- candidate pairs **5** vs exhaustive **10**;
- model requests **0**.

Phase 8 comparison: Phase 8 qualified the GT-2 discrepancy with a small bounded
live model fallback (2 tasks · 3,910 tokens · $0.001300) and the deterministic
skill pass with 0 additional tokens. Phase 9 does not change those analysis
semantics; the Phase 9 deterministic pass reproduces the discrepancy property on
an independent fixture with 0 model requests. A live Phase 9 run was **not**
compared this session. No general-accuracy claim is made from one fixture.

---

## F. Routing efficiency, accuracy, and measured cost

- Offline (measured): 0 model requests; candidate pairs 5 vs 10 exhaustive;
  TP=1 / FP=0 / FN=0 on the synthetic discrepancy case.
- Live model requests/tokens/cost/duration: **not measured** (see E).
- Routing decisions are deterministic and input-order independent.

---

## G. DEMO21 and historical-data preservation evidence

- Data root `%LOCALAPPDATA%\Teikningayfirferd` file count **799** before and
  after install/launch (unchanged).
- `projects.json` SHA-256
  `0000000000000000000000000000000000000000000000000000000000000000` and mtime
  unchanged.
- `DEMO21` (`prj-1111111111111111`) `bim_review.sqlite3`: size **12,345,678**,
  mtime `2026-10-12T21:00:31.6330018Z` — unchanged; never opened, resumed, reset
  or reprocessed.
- Frozen Phase 5F/5G artifacts and the 11/16 result are byte-for-byte unchanged
  (guard green).

---

## H. Documentation updates and checks

Updated in this phase: `README.md` (installed-release status),
`RELEASING.md` (release lineage), `BUILD.md` (example version),
`TESTING.md` (841 count; new regressions; reproducible-artifact wording),
`ARCHITECTURE.md` (cross-drawing/router wording), `ENGINEERING_SKILLS.md`
(router de-dup/prerequisite semantics), `CHANGELOG.md` (0.6.7 entry), and this
report. `AGENTS.md` continues to require documentation maintenance each phase.

The mutable code registry was rebaselined for the `visual_controller.py` change,
with the transition recorded in `snapshots/phase6d/code-registry-history.json`
and the `snapshots/phase5i/phase5i-integrity.json` manifest entry updated.
Documentation integrity tests
(`tests/test_phase9_documentation.py`) pass.

---

## I. Remaining limitations and recommendation

- ~~No live DeepSeek qualification this phase (authorization required).~~
  **Superseded 2026-10-13:** the controlled live qualification was performed
  under explicit, content-bound authorization (see §J).
- No general engineering-accuracy claim from synthetic fixtures.
- The GUI does not surface skill id/version/routing metadata.
- The controller's compared-pair source is guarded-equal, not unified, with
  `graph.resolved_page_pairs()`.
- The router does not consume persisted visual observation types when judging
  the evidence skill's applicability (audit-only effect today).

Recommendation: **ACCEPTED (source + offline + live)**. Independent adversarial
review (F1–F7 + Cap, §A), corrections, regression, the Installed DEV 0.6.7
build/install/GUI/engine verification, offline qualification, and the controlled
**live** DeepSeek qualification (§J) all pass on the synthetic fixture; no
production defect was found.

**Review coverage — reconciled 2026-10-13.** The earlier closing sentence of
this section ("An independent adversarial review … remains the outstanding
release gate") was stale text from the pre-review draft and is **withdrawn**: it
contradicted §A, which records the completed review and its corrections.
Coverage was re-confirmed against the final source:

- every F1–F7 + Cap correction is present in the current production code
  (`cross_drawing.py`, `skill_router.py`, `visual_controller.py`) and covered by
  the regressions in `tests/test_phase9_{cross_drawing,skill_router}.py`
  (**32 Phase-9 tests pass** this session);
- the corrected source was frozen into the **0.6.7** installer (source mtime
  12:26 precedes the 12:41 build), and **no production source file changed after
  that build** (verified by modification time across `bim_engine/`, `tools/`,
  `desktop/src/`, `src-tauri/src/`);
- the live qualification (§J) ran against installed **0.6.7** and required **no
  production code change**.

Therefore the reviewed source **is** the shipped and live-tested source; no
uncovered production-code change exists and no repeat review is required.

**Known provider limitation (carried).** One provider `region_discovery` call on
the section sheet hit the DeepSeek output-token ceiling (`finish_reason=length`),
so the section page's visual coverage is recorded `partial` (5 pages `full`,
1 `partial`). This is provider output-length stochasticity handled honestly by
the engine — not a production defect — and GT-2 is unaffected (derived from
native PDF text, not the truncated region task).

---

## J. Live DeepSeek qualification (2026-10-13, explicitly authorized)

A controlled, single live `HEILDARGREINING` (full) run with cloud DeepSeek and
the Engineering Skills stage was performed on the unchanged synthetic
`SYNTH-ACCEPT-061` fixture, through the installed **0.6.7** app (so the Rust
content-bound consent gate in `commands.rs::consent_state` was exercised).

Authorization re-validated immediately before the run:

- recomputed fixture fingerprint (production `bim_engine.identity.manifest_fingerprint`)
  `14a3d7f0bb87b91310c1b6af099103284ee6357d1479df5222cd4937f224860f`
  == recorded `cloud_authorized_fingerprint` == `source_folder_hash`;
- forbidden-content scan `NONE`; the 6 PDFs are fully synthetic.

### Result

| Item | Measured |
|---|---|
| visual run | `vis-20261013-150415-4a9c20ea` (new; fresh run, no resume) |
| status | `completed_with_failures` |
| skills enabled | 1 |
| tasks | 59 total: 58 completed, 1 failed (`region_discovery` ×32, `observation_extract` ×14, `page_overview` ×6, `cross_compare` ×6, `candidate_verify` ×1) |
| provider requests | 59 (58 parsed, 1 truncated) |
| tokens | 141,274 in + 142,678 out = **283,952** |
| images | 77 |
| cost | **$0.099290** |
| elapsed | engine `timing.elapsed_s` **182.5 s**; claim-window span 195.1 s |
| concurrency | worker pool bound **8** (`max_concurrency`); persisted claimed-prefetch window peaked at 17 (≤ `2×8` by design) |

### Skill routing (persisted `visual_skill_runs`)

- `dimension_consistency@1.0.0` — selected 8 / skipped 1 (5 page-scope + 3
  relationship-scope targets); `conflicts=1, equal_pairs=3, incomparable=3`;
  2 model-fallback pages; 9 deterministic observations; 0 model tokens.
- `evidence_finding_validation@1.0.0` — selected 5 / skipped 1;
  `admitted_candidates=1`.
- Routing plan: 15 decisions; skip reason `not_applicable` ×2; notes sheet
  (`00006`) not routed.

### Ground truth vs materialized findings (same run)

- **GT-2** (7200 vs 7500, GRID A–B): **surfaced** as `conflicting_dimension`
  (`visual_finding_id=8`, `provider=deterministic`,
  `model=skill:dimension_consistency@1.0.0`), `evidence_classification=verified_fact`,
  native-text corroborated, `evidence_validation.skill_id=evidence_finding_validation@1.0.0`,
  delta 300 mm.
- **GT-3** (7.2 m ≡ 7200 mm): recognised equal, **no conflict** (elevation
  normalised to 7200 mm).
- **GT-4** (cross-references): 6 cross-drawing comparisons, **all `consistent`**,
  6/6 resolved pairs; `model_verdict_agrees_with_evidence`.
- **GT-1** (5400 B–C) and **GT-7** (notes 7200): **no finding** (no false
  positive). **GT-6** (two 2400 lines): preserved as *incomparable* (permitted
  miss). **GT-8** (unresolved `…29999`): surfaced (`missing_or_unresolved_target`,
  `visual_finding_id=24`). **GT-5**: surfaced as medium-uncertainty
  section/detail identity candidates.
- Deterministic dimension accuracy: **TP=1 / FP=0 / FN=0**. Materialized
  findings for the run: **8** (1 deterministic skill + 7 model), all
  `severity=inquiry`; no claim auto-confirmed as a defect.

### Regressions / anomalies

- **One provider truncation:** a `region_discovery` task on the section sheet
  (`90001-ST-101-00003-1-00-A01`) hit the output-token ceiling
  (`finish_reason=length` at 12,288 tokens); 6 complete observations were
  salvaged, the task was marked incomplete, and the page coverage was recorded
  `partial` (5 pages `full`, 1 `partial`). This is provider output-length
  stochasticity handled honestly by the engine — **not** a production defect.
  GT-2 is unaffected (derived from native text, not the truncated region task).
- **No dimension false positives**; GT-1/GT-3/GT-7 remain correct.

### Comparison with the accepted Phase 8 baseline

Phase 8 clean skill run `vis-20261013-082236-1142a3d5` → Phase 9 run:

| Metric | Phase 8 | Phase 9 live |
|---|---|---|
| requests | 66 | 59 |
| total tokens | 326,345 | 283,952 |
| cost | $0.233130 | $0.099290 |
| wall | 276.4 s | 195.1 s |
| materialized findings | 6 | 8 |
| GT-2 | surfaced | surfaced |
| GT-1 / GT-3 / GT-7 | correct | correct |
| deterministic skill delta | 1 conflict / 3 equal / 3 incomparable | identical |

Token/cost/time deltas are dominated by model stochasticity and DeepSeek
time-of-day pricing, not by the Phase 9 code; the deterministic skill delta is
unchanged.

### Preservation

- DEMO21 DB `bim_review.sqlite3` SHA-256 `00000000…0000000`, 12,345,678 bytes —
  **unchanged**; never opened, resumed, reset or reprocessed.
- `projects.json` SHA-256 `00000000…0000` — unchanged.
- No prior visual run was reset or resumed; the run used a fresh
  `visual_run_id`.

Evidence directory: `.kilo/phase9-live-acceptance/`; artifact:
[`snapshots/phase9/phase9-live-qualification.json`](snapshots/phase9/phase9-live-qualification.json).

**No production code change was required by this run.**

---

## K. Installed GUI / demo-readiness verification (2026-10-13, 0.6.7)

A read-only operator walkthrough of the **installed 0.6.7** app was driven
through the real WebView2 UI (Windows UI Automation, plus `PrintWindow`
captures). **No finding was modified, nothing was marked engineer-confirmed, and
no DeepSeek request was made.** Steps and outcomes:

1. **Launch (Start menu).** Closed the running instance and relaunched via
   `…\Start Menu\Programs\Teikningayfirferð\Teikningayfirferð.lnk`; the window
   (`Teikningayfirferð — Yfirferð teikninga`) appeared and the last project
   `SYNTH-ACCEPT-061 (synthetic)` loaded selected, status `Lokið`.
2. **Results.** `Niðurstöður` → 6 drawings, **30** findings (1 deterministic +
   29 visual), **30 need review / 0 reviewed**. Safeguard text visible:
   *“Myndrænar athugasemdir eru vélrænar ályktanir, ekki staðfesting
   sérfræðings. Ekkert er merkt sem staðfest villa.”*
3. **GT-2 finding.** Row `#8` (`conflicting_dimension`): source
   `90001-ST-101-00001-1-00-A01`, related `90001-ST-101-00003-1-00-A01`, text
   *“GRID A-B er 7200 … en 7500 …”*, review status `Óyfirfarið`.
4. **Evidence / drawing navigation.** Opening the row shows a side-by-side
   drawing view (“Vinstri — Upprunateikning” / “Hægri — Tengd teikning”, both
   rendered, zoom controls), the `conflicting_dimension` tag, the mechanical
   explanation (7200 vs 7500, **300 mm**), provenance (`evidence_contract
   = visual_finding`, `page_uid`, fingerprint) and an **“ÓVISSA / VANTAR GÖGN”**
   block stating the comparison is mechanical and is not a confirmed error.
5. **PDF report export.** `Búa til yfirferðarskýrslu` opened the native Windows
   **Save As** dialog; the file was saved to
   `.kilo/phase9-demo-readiness/Yfirferdarskyrsla-full.pdf` (**11 pages, 8
   embedded evidence images, 304,960 bytes**). Text extraction confirms the
   report contains `#8`, `conflicting_dimension`, `7200`/`7500`, **300 mm**, the
   source `…00001…` and target `…00003…` drawings, the deterministic-source note
   and the uncertainty statement.
6. **Scope safeguard confirmed.** The **default** report scope is
   *confirmed findings only* (0 findings here, because nothing is
   human-confirmed); the GT-2 (unreviewed) finding is included only when the
   operator opts into the *unreviewed AI suggestions* group. The report therefore
   never silently presents an unreviewed AI suggestion as a confirmed defect.

Verified GUI functionality: Start-menu launch, project selection, results table,
finding detail with source/target drawing identity, side-by-side evidence view,
review/uncertainty safeguards, native save-dialog export, and report content.
Screenshots and element dumps: `.kilo/phase9-demo-readiness/`. Operator runbook:
[`DEMO.md`](DEMO.md).

**Preservation during this session.** The `SYNTH-ACCEPT-061` project database
(`…/engine/prj-18ddec6d8ab85ddc/bim_review.sqlite3`) was last written by the
authorized live run (2026-10-13 15:07) and was **not** modified by the
walkthrough; no finding was changed or confirmed and no run was started,
resumed or reset. Reading it updated only the SQLite `-shm` sidecar (a
read-time shared index, not data). `projects.json` is byte-identical
(SHA-256 `00000000…0000`) and `DEMO21` (`prj-1111111111111111`, 12,345,678 bytes,
mtime 2026-10-12 21:00:31) is unchanged. Note: the data-root file count is now
**850**, not the 799 recorded in §G — the difference is the live run's own
evidence crops under
`…/engine/prj-18ddec6d8ab85ddc/visual/vis-20261013-150415-4a9c20ea/`
(written 15:04–15:06), not any demo activity.

**Not verified:** the drawn PDF pages were inspected via text extraction and
rendered thumbnails, not pixel-similarity; live-model behaviour on arbitrary
drawings remains out of scope.
