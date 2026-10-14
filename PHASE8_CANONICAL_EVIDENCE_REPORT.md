# PHASE 8 — Canonical Visual Evidence Integration & End-to-End Engineering Qualification

Repository root: `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
(confirmed `git rev-parse --show-toplevel`; **not** the stale sibling `…númera sníða`).
Start of work: HEAD `e3cc78b` == `origin/master`, clean tree, no V2 env flags set.

V2 remains **off by default**; the paused SLN21 analysis, the installed data root
(`%LOCALAPPDATA%\Teikningayfirferd`) and the `DEMO21` fixtures were not touched.
**No live provider call was made in this phase.** No DEV/USER installer was built.

---

## A. Final PDF export qualification verdict and sample PDF locations

The corrected PDF implementation at `e3cc78b` was re-reviewed **adversarially**
(independent, read-only) and was found to cover the fully corrected diff.

- **Verdict: PASS (with three minor findings, now closed).** All seven claims —
  neutral `default` text/geometry/drawings unchanged; engineering content identical
  across templates; no proprietary branding asset committed; fail-safe template
  selection; chrome never overlaps content; no data-integrity/safety regression;
  `--template` forwarded only for a supported value — were **SUPPORTED**.
- **Corrected findings (closure work, no redesign):**
  - **D1 (test hygiene, real).** The template content-parity test filtered any line
    containing `Umfang: allar`, which matched *both* the neutral cover-only scope
    label **and** the shared body coverage statement, so the parity assertion did
    **not** actually compare the coverage statement. Fixed: the cover page is now
    excluded and the body coverage line is compared. `test_pdf_template.py` passes
    (7 tests) with the stronger check.
  - **D2 (docs).** `PDF_EXPORT_UPGRADE_REPORT.md` “6 tests” → 7; `CHANGELOG.md`
    “Engine 1264 passed” → 1265.
  - **D3 (dead code).** Removed the unused `_Writer._banner_line` assignments.
- **Sample PDFs (synthetic only, no client data or committed branding assets):**
  `%TEMP%\kilo\pdf-preview\sample-default.pdf`, `sample-verkis.pdf` plus per-page
  PNGs. Both render 5 pages; the Verkís sample shows the vector wordmark, centred
  title, right-aligned metadata, header rule and footer identity + page number; the
  neutral sample shows none of the Verkís chrome. Engineering content is identical.

## B. Exact canonical evidence routing defect and correction

- **Defect (proven).** The second live pilot committed twelve schema-valid,
  source-bound observations durably (`v2_requirement_results` →
  `commit_provider_result`), but the V2 DEV runtime **never routed them into the
  canonical `visual_observations` model**. `build_collection_model` therefore
  projected **zero** `visual_observation` envelopes for the run, the scanned page's
  readability-gap requirement (`required_evidence_kinds=(visual_observation,)`) was
  never satisfied, and coverage stayed partial (collection 5/6,
  `engineering_complete=false`). It was an **integration gap**, not a model or
  validator failure.
- **Correction.** One adapter — `bim_engine/v2_evidence_materialization.py` — routes
  the *already validated and committed* provider outcomes into the shipped
  `visual_observations` store, then the runtime re-derives the deterministic
  synthesis over the enriched evidence. No second evidence model, no second
  provider path, no second pipeline.

## C. Observation materialization and provenance guarantees

`materialize_provider_outcomes(db, run_id, outcomes=…)` writes into the **shipped**
`visual_observations` table via `VisualStore.record_observation`. Every row retains:

| Retained | Column / mechanism |
|---|---|
| Source drawing identity | `source_identifier` (from the canonical drawing identity) |
| Page identity | `page_uid` |
| Durable run/task lineage | `run_id`, `input_fingerprint` (the provider request fingerprint) |
| Region provenance | `region_json` (`region_key`, `origin`, `question_id`, render kind) |
| Image + source coordinates | `image_x0`/`image_y0`, `pdf_x0`/`pdf_y0` |
| Model/prompt/schema versions | `provider`, `model`, `prompt_version`, `response_schema_version` |
| Validation classification | `validation_status`, `validation_note`, `comparison_json` |
| Reported evidence | `text_seen`, `evidence_text`, `uncertainty`, `confidence` |
| Identity / generation keys | `observation_fingerprint`, `visual_run_id` (deterministic) |

Authority guarantees:
- A model observation is **never** promoted to `verified_fact`: the shipped
  envelope projection (`drawing_model._obs_envelope_level`) caps a model producer at
  `ai_supported_candidate`; a quarantined read becomes `unsupported` and can never
  satisfy a requirement (`evidence_envelope.materialize_allowed`).
- Admitted, quarantined, contradictory and unusable observations remain
  **distinguishable** (by `validation_status` / evidence level); quarantined reads
  are persisted but cannot inflate coverage.
- Only a **committed** provider outcome is materialized (`dispatched` /
  `reused_durable_result`); a truncated/unusable response stays in the durable
  attempt ledger and is not routed into canonical evidence.

## D. Engineering Skill integration results

- After materialization the deterministic specialist synthesis is re-derived over
  the enriched canonical evidence (same `plan_specialist_work` + `run_from_plan`,
  **no** provider dispatch).
- **One admissible observation supports multiple compatible requirements.** The
  trusted read satisfies both the page's readability-gap requirement and the
  evidence-validation requirement (verified by `shared_evidence_use`, which reports
  `reuse_count ≥ 1`, `avoids_duplicate_perception=true`); deterministic candidates
  consumed it without re-perception.
- The evidence-validation skill now declares a **disjunction** prerequisite
  (`SKILL_ANY_OF_EVIDENCE_KINDS`: `native_dimension` **or** `visual_observation`)
  via a new `AnalysisRequirement.any_of_evidence_kinds` field resolved in
  `resolve_requirements`. This corrects *which canonical kind* satisfies the
  negative page's prerequisite; it does **not** lower the evidence *level* bar.
- Source-mismatched / out-of-bounds reads are rejected (`validation_status =
  rejected`) and cannot satisfy a requirement; contradictions remain visible.
  Native observations are not regenerated.

## E. Coverage / question-resolution correctness

The runtime distinguishes the layers honestly: provider response received →
observation validated → evidence materialized → skill consumed evidence →
requirement satisfied → question resolved → coverage complete.

- **Trusted localized read** (a coordinate-bound note): materialized (inserted 1,
  trusted 1) → the scanned page's gap requirement satisfies → collection coverage
  `complete`, **0** open questions, `engineering_complete=true`.
- **Quarantined short label** (`9500` from a whole-page image): materialized
  (inserted 1, **quarantined 1**) → coverage stays `partial`, `engineering_complete
  = false`, and both the readability gap **and** a `low_trust_observation` question
  remain **open** (visible, not discarded).
- **`resolved_question: true` in the transport cannot close a question**: the flag
  is ignored; closure is derived only from canonical evidence satisfying the
  requirement (regression test `test_resolved_question_flag_cannot_close_an_engineered_question`).

## F. Durable replay and recovery results

- **Idempotent replay.** A replay inserts **0** new rows and reports
  `deduplicated ≥ 1`; the observation count is unchanged (`INSERT OR IGNORE` on
  `(deterministic visual_run_id, observation_fingerprint)`).
- **Restart.** Copying the SQLite file and reopening with a fresh connection
  reconstructs the same canonical evidence and the same satisfied coverage.
- **Fail closed on changed source.** The durable run identity is source-bound
  (`source_snapshot_id`); persisting the same run against a tampered source
  fingerprint raises `V2DurableError`. Re-persisting against unchanged source is an
  idempotent no-op.
- **No resurrected work.** `reopen_deferred` touches only `deferred` rows, and the
  run-writable guard refuses a terminally cancelled run. Cancelled runs cannot be
  revived by a delayed materialization.
- **Central admission.** No independent worker writes canonical observations; the
  only writer is the shipped `VisualStore`, reached through the DEV runtime.
- The real crash/restart helper (`tools/v2_phase7_crash.py`) now delegates to the
  runtime's single-source durable identity (`plan_dev_durable`), so a restart
  reproduces byte-identical content.

## G. Synthetic engineering ground-truth results

New offline suite `bim_review_engine/tests/test_v2_phase8_canonical_materialization.py`
(16 tests) drives the production extraction path and the real DEV runtime with the
deterministic instrumented mock (no network, no installed data). Ground truth is the
synthetic fixture's planted discrepancy set and page identities. Cases covered:
trusted localized read (closes the gap, complete coverage); short-label/whole-page
dimension (quarantined → honest partial); out-of-bounds coordinate (rejected);
`resolved_question` claim (ignored); replay idempotency; adapter dedup; restart
reconstruction; changed-source fail-closed; multi-requirement evidence sharing;
provenance completeness.

## H. SLN21-style amplification regression results

- Equivalent requests are de-duplicated *structurally*: once a read is canonical,
  the page's region is "already investigated", so an equivalent whole-page read is
  **not re-proposed** (a stronger guarantee than durable-result reuse: no request at
  all). Existing `test_v2_phase7_amplification.py` / `test_v2_phase7_dev_runtime.py`
  bounded-rounds and cancellation tests pass; the second-pass assertions were updated
  from “reused the durable result” to the stronger “nothing re-dispatched and no
  duplicate stored”.
- Legitimately necessary inspections are preserved (multi-region and partial-dispatch
  cases still dispatch; a region without canonical evidence remains necessary).
- Non-progressing amplification is still suspended by the existing circuit breaker;
  a quarantined read leaves the run **incomplete** with its outstanding questions
  visible rather than reporting false completeness. No per-drawing cap was added.

## I. Performance and evidence-reuse measurements

Measured offline (synthetic, single machine; exploratory, not a production budget):

- Materialization is O(observations) `INSERT OR IGNORE` plus one deterministic
  visual-run row per run; a replay inserts 0 rows.
- The reassessment adds **one** deterministic planning + execution pass (no provider,
  no render); order of milliseconds on the synthetic fixtures. No repeated external
  requests.
- Evidence reuse: `shared_evidence_use` reports one observation supporting ≥ 2
  requirements with no re-perception; native evidence is not regenerated.

## J. Independent adversarial review findings and corrections

- **PDF (commit `e3cc78b`):** independent read-only adversarial review — all seven
  claims SUPPORTED; D1/D2/D3 above; corrected and re-tested (7/7 pass with the
  strengthened parity check).
- **Phase 8 change:** independent read-only adversarial review against the
  working-tree diff returned six areas **SUPPORTED/PARTIAL** and nine findings, all
  now resolved or explicitly recorded:

| # | Sev | Finding | Resolution |
|---|---|---|---|
| 1 | Med | Durable identity was run-scoped and ignored the plan/version, so a behavioural planner/skill change resumed silently instead of failing closed | **FIXED** — `dev_plan_digest` now includes `ORCHESTRATOR_VERSION` + `SPECIALIST_PLANNER_VERSION` (bumped to `1.1.0`) + the plan-scheme version, so an **incompatible version fails closed**; evidence enrichment (same versions) is still allowed. Source change still fails closed. |
| 2 | Med | The `any_of` alternative could be satisfied by an `uncertain_observation` model reading | **FIXED** — added `AnalysisRequirement.any_of_evidence_levels` + `SKILL_ANY_OF_EVIDENCE_LEVELS`; the alternative must be `verified_fact`/`ai_supported_candidate`. The mandatory native kind's bar is unchanged. Regression test added. |
| 3 | Med | Report mixed pre-materialization dispatch fields with post-materialization coverage | **FIXED** — added `remaining_necessary_follow_ups` (post-enrichment) alongside `necessary_follow_ups` (the pass's own dispatch decision); the two are never conflated. Regression test added. |
| 4 | Med | `reopen_deferred` untested; runtime `OUTCOME_REUSED_DURABLE` path no longer asserted | **PARTLY FIXED** — `reopen_deferred` is now tested (only `deferred` rows, idempotent). The runtime *reuse* outcome is not reachable once evidence is canonical (equivalent regions are not re-proposed); the mechanism stays unit-covered in `tests/test_v2_phase6_provider.py` and is noted as a limitation (§N). |
| 5 | Low | Any single trusted observation closes the whole-page readability gap | **ACKNOWLEDGED (by design)** — the gap requirement is about the page's readability to a conclusive level; the specific annotated dimension is a separate engineering question. Recorded in §N. |
| 6 | Low | Provenance: `region_json.render_kind` mislabelled; `visual_runs` version fields hard-coded; no render row on the observation | **FIXED** the mislabel (`task_kind`) and the visual-run versions (taken from the task). Render linkage remains via the deterministic request fingerprint; recorded in §N. |
| 7 | Low | Planner/skill version not bumped for a behavioural requirement-scheme change | **FIXED** — `SPECIALIST_PLANNER_VERSION` → `1.1.0` (the skill *executor* is unchanged, so the skill identity is preserved; the prerequisite scheme is a planner concern). |
| 8 | Low/latent | Producer kind is inferred from the `provider` string; the materializer is public and unguarded | **FIXED** — the materializer now requires a non-empty provider identity and fails closed to no write otherwise. |
| 9 | Low | Crash/restart helper did not pin the materialized visual run | **FIXED** — the helper now pins `existing_materialized_visual_run_id`, matching the runtime. |

The reviewer also confirmed: no second evidence model; a model observation can never
reach `verified_fact`; `pdf_x/pdf_y` are deterministically mapped and out-of-bounds
readings rejected; idempotent replay stores nothing new; and the reassessment cannot
re-authorize a read (structural anti-amplification).

**Re-review of the corrections (independent, read-only, commit `455fb89`).** The
corrected code was re-reviewed; fixes 1-5 were verified, and seven further items were
surfaced, all now resolved or explicitly recorded:

| # | Sev | Finding | Resolution |
|---|---|---|---|
| D1 | Med | The run-scoped digest omitted skill versions, so a skill-version bump would silently insert a parallel requirement (orphaning the committed row) instead of failing closed | **FIXED** — `dev_plan_digest` now also covers `skill_version_fingerprint()` (every shipped skill's `(id, version)`), so a version bump fails a resume closed. Regression test added. |
| D2 | Low/Med | The native-dimension alternative had been tightened to `verified_fact`/`ai_supported_candidate`, contradicting “the native bar is unchanged” | **FIXED** — the level bar is now *per kind*: only the model alternative is barred; the native-dimension alternative keeps its permissive bar. Regression test added. |
| D3 | Low | A future alternative kind declared without a level bar would silently accept any level | **ADDRESSED** — bars are per kind; a kind with no bar is explicitly the permissive native case (documented). |
| D4 | Low | The crash helper's `try-commit` key path did not pin the materialized visual run | **FIXED** — `_keys()` now pins it. |
| D5 | Low | `report.plan_digest` (a content fingerprint) differs from the durable run's `plan_digest` (a version identity) under one name | **RECORDED** — both are documented; the durable identity is the version identity. |
| D6 | Low | The live-pilot “reuse under an exhausted budget” test no longer reaches its named path | **RECORDED** in §N4. |
| D7 | Low | A docstring/section said `region_json` carries a “render kind” | **FIXED** — now `task_kind`. |

The re-review ran read-only and could not execute the suite; the counts in §K are
from this phase's own executed runs.

## K. Complete regression results

- **Baseline (before this phase, HEAD `e3cc78b`):** Python **1265 passed / 6 skipped**.
- **After this phase:** Python **1281 passed / 6 skipped** (1265 baseline + 16 new
  Phase 8 tests; **no** pre-existing test regressed, and none was removed).

| Suite | Command | Result |
|---|---|---|
| Engine | `python -m pytest tests -q` (in `bim_review_engine`) | **1281 passed / 6 skipped** |
| Desktop | `npm run typecheck`; `npm run test:layout` | typecheck clean; **27/27** checks passed |
| Rust | `cargo test` (in `desktop/src-tauri`, mingw64 on `PATH`) | **107 passed / 1 ignored** |

The PDF suite (`tests/test_pdf_template.py`) passes **7/7** including the
strengthened content-parity check. The Rust and desktop suites are unaffected by
this Python-only change and are reported for completeness.

## L. Git commits and verified remote state

- **Commits (base `e3cc78b`):**
  - `455fb89` — *feat(v2): materialise committed model observations into canonical
    evidence* (18 files).
  - `c4540ce` — *docs(v2): record Phase 8 commit hash and verified remote state*.
  - `e179392` — *fix(v2): close Phase 8 re-review findings (skill-version
    fail-closed, per-kind bars)* (8 files).
- Source, tests and documentation only — no raw provider payloads, real drawing
  data, credentials or runtime databases.
- **Remote verified:** `git rev-parse HEAD == git rev-parse origin/master`;
  `git status` clean after each push (`e3cc78b..455fb89`, `455fb89..c4540ce`,
  `c4540ce..e179392` `master -> master`).
- The private sanitized GitHub repository (`GunniEinars/Teikningayfirfer-`) was
  preserved; only permitted source/tests/docs and synthetic fixtures were committed.

## M. Proposed scope for the next live DeepSeek engineering qualification

**Prepared, not executed; no live call is authorized by this report.**

- **Purpose.** Confirm, with real DeepSeek calls, that committed model evidence is
  materialized and consumed end-to-end, and that coverage/recall are honest.
- **Workload (content-bound, synthetic only).**
  1. A raster-only sheet whose *localized* note/legend text is non-fragment (expected
     trusted → coverage complete).
  2. The same sheet's short numeric dimension(s) read from a whole-page overview
     (expected quarantined → honest partial; no false completeness).
  3. A native-readable control page (no provider need).
  4. A negative/out-of-bounds synthetic reading (expected rejected).
- **Controls.** Explicit content authorization bound to the current
  `pilot_content_fingerprint`; a declared request ceiling (a small batch, not a
  single call) with cumulative accounting; bounded provider concurrency;
  diagnostic-abort conditions; per-request token/latency/cost capture.
- **Metrics.** Engineering recall, false positives, unresolved questions, evidence
  reuse, latency, tokens; a baseline of the deterministic native findings.
- **Out of scope until authorized:** a genuinely localized crop/tiling provider
  regime. This phase **evaluates** it as necessary to trust raster short labels
  (see §N) but does not implement it.

## N. Remaining limitations and risks

1. **Raster short labels cannot be trusted from a whole-page read** (by design). To
   bind a raster dimension (`9500`) as trusted evidence a genuinely localized crop
   regime is required; the mission asked to *evaluate* this and it is **not**
   implemented here (it is a substantial new evidence contract + provider task kind
   and is proposed for the next phase, §M).
2. **One read per region.** Once any observation exists for a page, the same
   whole-page region is treated as "already investigated", so a page whose read was
   quarantined is left suspended with open questions until a different regime or a
   human review. This is the intended anti-amplification behaviour but means a weak
   read is not automatically retried.
3. **Any conclusive read closes the readability gap.** A single trusted model
   observation (of any observation type) satisfies the page's readability-gap
   requirement; the annotated dimension is a separate engineering question and the
   gap requirement does not assert it. Reviewers should read `coverage_complete`
   together with the per-question ledger, not as a claim that every annotation was
   transcribed.
4. **The runtime durable *provider-result reuse* path is no longer reached** once
   the region's evidence is canonical: an equivalent region is not re-proposed, so no
   request is made at all (a strictly stronger guarantee than the old "reuse the
   durable result"). The `OUTCOME_REUSED_DURABLE` mechanism remains implemented and
   unit-covered (`tests/test_v2_phase6_provider.py`) but is not exercised end-to-end
   by the DEV runtime. A future localized-crop regime may re-reach it.
5. **Live-pilot content fingerprint semantics changed** (source-bound). A
   previously recorded pilot fingerprint computed with the old formula is not
   comparable; this is a documented, versioned change. Source-binding is preserved:
   a changed source file still invalidates authorization. The authorization no longer
   covers the *derived* request set (only the source bytes + projection schema).
6. **Durable plan identity** is run-scoped and version-bound (orchestrator +
   specialist-planner + plan-scheme version + every shipped skill version). An
   incompatible version, like a changed source, fails a resume closed; enriching the
   canonical evidence does not. A same-version, semantically different plan is not
   detected by digest, but that cannot orphan committed work: requirement keys embed
   `(skill_id, skill_version)`, and both a skill-version bump (via
   `skill_version_fingerprint()`) and a source change now fail closed.
7. **Provenance: no render/image row** is stored on the materialized observation;
   the exact rendered image is bound by the deterministic request fingerprint (which
   covers the render config) rather than replayable from the row alone.
8. **The reassessment re-runs the deterministic specialists** within the same pass
   (cheap, deterministic, no provider). It is bounded and dependency-safe but adds a
   second planning/execution pass.
9. The persisted quarantined observation is visible as a `low_trust_observation`
   question; reviewers should expect honest partial coverage rather than a fabricated
   "complete" for such sheets.

## O. Final verdict

**PHASE 8 — IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW.**

The Phase 8 acceptance condition is met: committed visual model evidence is now
safely and meaningfully consumed by the existing canonical engineering-analysis
system **without** compromising provenance, evidence authority or honest coverage.
The next live DeepSeek qualification (§M) and any installer build await explicit
operator authorization; this phase stops here.

---

## P. Independent final review (revision `22129c5`, focused, read-only)

A third, independent, focused final review of the corrected Phase 8 revision was
performed. It did **not** repeat the architectural review of §J; it targeted the
five stated priorities and reproduced each behaviour on the production paths
(offline synthetic fixtures and the deterministic instrumented mock; no network,
no installed data, no live call). This section records the outcome. It is a
review record, not an independent production certification.

### P.1 Verified (reproduced on the production path)

- **Engineering completeness (Priority 1).** With the scanned sheet's readability
  gap closed by a trusted model read **and** an unrelated mandatory question still
  open (an unresolved cross-reference on a natively readable sheet), coverage stays
  `partial` and `engineering_complete()` is `False`. Requirement satisfaction is
  per-requirement (`resolve_requirements` → `build_coverage` →
  `OrchestratorExecution.engineering_complete`); closing one requirement cannot
  imply the others.
- **Evidence authority (Priority 2).** A model observation is capped at
  `ai_supported_candidate` and never reaches `verified_fact` (the model producer is
  excluded from the fact branch, and model reads always carry
  `coordinate_approximate=True`, so no corroboration proof is fabricated); short
  labels from a whole-page overview stay `overview_only_small_text` →
  `unsupported`; the transport `resolved_question` flag is never consulted by the
  materializer or the runtime; a canonical observation bound to a *different* page
  does not close a page's gap; provenance (page/drawing identity, request
  fingerprint, region, provider/model/prompt/schema, coordinates) is retained on
  the row. The `any_of` alternative is level-barred per kind (model alternative
  requires `ai_supported_candidate`+; the native alternative keeps its permissive
  bar).
- **Persistence and replay (Priority 3).** Replay inserts 0 new rows
  (`deduplicated ≥ 1`); a copied SQLite reopened with a fresh connection
  reconstructs the same canonical evidence and satisfied coverage; a changed source
  fails closed (`V2DurableError`); a run cancelled before dispatch stores no
  observation and reports incomplete; `reopen_deferred` refuses a terminally
  cancelled run; the materializer fails closed to no write without a provider
  identity. **Crash-before-materialization recovery works**: after the paid result
  is committed durably but the canonical projection is absent (no `visual_runs`
  row), an independent pass reprojects it via `OUTCOME_REUSED_DURABLE` with **zero**
  new provider calls — so the reuse branch is the recovery path and is not dead.
- **Follow-up safety (Priority 4).** Region identity is page-bound, so materialized
  evidence on one page cannot suppress a necessary inspection of another; weak
  (quarantined) reads leave their open questions visible while suppressing a
  redundant re-read; the multi-sheet "all preserved, never repeated" behaviour is
  unchanged.
- **PDF export (Priority 5).** The neutral `default` render path executes the same
  code as before the template change (the `template` switch is confined to
  `_Writer`/`finish`/`_cover`/`report_pdf` branches and never reached for
  `default`); `tests/test_pdf_template.py` passes 7/7 with the strengthened parity
  check (cover excluded, body coverage line compared); the synthetic preview PDFs
  remain under `%TEMP%\kilo\pdf-preview\` for inspection and are not committed.

### P.2 Findings

| # | Sev | Finding | Status |
|---|---|---|---|
| 1 | Med (latent) | The canonical observation identity `(visual_run_id, observation_fingerprint)` deliberately omits the validation classification, so `INSERT OR IGNORE` silently discards a later observation that shares the page/type/text/coordinates but carries a **stronger** class — e.g. a trusted localized read of a token previously read only from a whole-page overview. The earlier (quarantined) row keeps the identity, so the trusted upgrade is concealed. **Not reachable through the shipped runtime today** (once a region carries any canonical observation it is not re-proposed), and **fail-closed** (it under-credits, never produces false completeness). It becomes reachable when the proposed localized-crop regime (§N.1) re-reads the same short label under a different regime. | Recorded for the localized-crop phase; recommend a same-identity/incompatible-class detection that fails closed or reconciles explicitly. |
| 2 | Low/Med | The provider request fingerprint includes an `evidence_digest` (the snapshot fingerprint) that embeds each drawing's `visual_run_id`. A crash **after** the materialized `visual_runs` row is created but **before** its first observation leaves a restart state whose fingerprint differs from the original, so the durable paid result is not reused and a duplicate paid dispatch occurs. The realistic crash-before-materialization path reuses correctly. Bounded by the live-pilot request ceiling. | Recorded; a cost/duplication nuance in an off-by-default DEV path, never a false result. |
| 3 | Low | Hygiene: `PHASE8_CANONICAL_EVIDENCE_REPORT.md` §G says "11 tests" while the suite has 16; `test_pdf_template._content_lines` documents a "multiset" but returns a set; `test_resolved_question_flag_cannot_close_an_engineered_question` is a weak regression (its observation is quarantined independently of the flag) even though the property holds structurally. | Documented; no behavioural effect. |

Neither finding violates the Phase 8 acceptance invariants: no model observation is
promoted, no mandatory engineering question is closed by a readability gap, and no
false completeness is produced. Finding 1 is a prerequisite to address before the
localized-crop regime is enabled; Finding 2 is a bounded cost nuance.

### P.3 Regressions re-run for this review

| Suite | Command | Result |
|---|---|---|
| Engine | `python -m pytest tests -q` | **1281 passed / 6 skipped** |
| Desktop | `npm run typecheck`; `npm run test:layout` | clean; **27/27** |
| Rust | `cargo test` (mingw64 on `PATH`) | **107 passed / 1 ignored** |

### P.4 Git and remote state

Tree clean; `HEAD == origin/master == 22129c5` after the review record commit. No
source, test, migration, schema, installer or runtime-data change was made by this
review.

### P.5 Verdict

**PHASE 8 ACCEPTED — READY FOR LIVE ENGINEERING QUALIFICATION.** The Phase 8
acceptance condition (safe, meaningful consumption of committed visual model
evidence without weakening provenance, authority or honest coverage) is met on the
reviewed revision. Findings P.2.1 and P.2.2 are recorded conditions for the next
(localized-crop) phase and do not block the separately-authorized live
qualification. This review does not itself authorize any live provider call.
