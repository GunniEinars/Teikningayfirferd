# Phase 8 — Engineering Skills Foundation

Version: **0.6.5** (Installed DEV NSIS, `x86_64-pc-windows-gnu`).
Prior accepted release: 0.6.3. Interim: 0.6.4.

This phase moves from *execution performance* to *engineering-analysis
intelligence*: a lightweight, versioned **Engineering Skills** layer integrated
into the existing Python analysis engine, with two skills, deterministic routing,
and a measured improvement over the 0.6.3 baseline on the synthetic GT fixture.

Success criterion: **measurable analytical value vs 0.6.3, with no regression on
already-correct cases.** That is met (see §5): the GT-2 dimension discrepancy that
0.6.3 did not surface is now surfaced as an investigation candidate. The
**deterministic skill pass uses 0 additional model tokens**; the complete live
skill-enabled workflow is **not** 0-token — the accepted live qualification
measured a small bounded model fallback (2 tasks · 3,910 tokens · $0.001300),
while GT-1/GT-3/GT-7 stay correct.

---

## 1. Architecture (deliverable 1)

New modules, no second execution pipeline, no new autonomous agent framework:

| Module | Responsibility |
|---|---|
| `bim_engine/skills.py` | The versioned `Skill` contract (`skill_id`, `skill_version`, applicability, required context, task kinds, evidence requirements, failure policy), `SkillRegistry`, and pure deterministic routing. |
| `bim_engine/skill_dimension.py` | **Dimension Consistency** skill: deterministic native dimension extraction + unit normalisation + element/property/direction matching + discrepancy detection, plus a model extraction contract for drawings whose native text is insufficient. |
| `bim_engine/skill_evidence.py` | **Evidence & Finding Validation** skill: classifies every candidate as verified fact / AI-supported candidate / uncertain observation / unsupported claim; rejects self-validation-by-repetition. |

Each skill declares task kinds it may schedule through the **existing** scheduler
(`observation_extract`, `cross_compare`). The engine keeps its analysis scheduler,
SQLite durability, cloud authorization, human review and deterministic
verification unchanged.

**Persistence of skill provenance (schema v9, additive).** `visual_tasks`,
`visual_observations`, `visual_findings`, `visual_comparisons` gain
`skill_id`/`skill_version`; `visual_runs` gains `skills_enabled`; a new
`visual_skill_runs` table records one provenance row per skill execution. No prior
table/row is dropped, rewritten or reinterpreted.

---

## 2. Dimension Consistency skill (deliverable 2)

* Extracts **individual** dimensions (a clean native measurement token only —
  never a combined string, a prose number, a single-digit grid/marker glyph, or a
  title-block digit).
* Determines **unit** (explicit, or the drawing set's declared default), **direction**,
  **location** (PDF coordinates) and the **element/property** the dimension measures
  where the page's own axis geometry supports it.
* **Normalises** units (`7.2 m` → `7200 mm`).
* Matches comparable dimensions across **related** drawings only (an explicit
  Phase-2 relationship edge); requires the same element + property + direction.
* Detects genuine numerical discrepancies via the engine's existing
  `compare_observations` (tolerance 0.5 mm).
* Emits a **candidate** (`severity=inquiry`, `confidence=possible_inconsistency`),
  never a confirmed defect; ambiguous/unassociated readings are preserved as
  observations, not dropped.

## 3. Evidence & Finding Validation skill (deliverable 3)

Requires source drawing/page identity, evidence coordinates (or a declared
location uncertainty), the original observed value/reference text, related
drawings and an explanation; separates verified facts, AI-supported candidates and
uncertain observations. A model **cannot** validate its own claim by restating it
(repetition → `unsupported_claim`, never materialised). An untrusted validation
status can never be materialised. Human review remains the only path to confirmation.

## 4. Routing, concurrency and resume (deliverable 4)

* `SkillRegistry.route(context)` selects only applicable skills per drawing; the
  dimension skill schedules a skill-bound `observation_extract` task **only** where
  native text does not already resolve comparable dimensions, so a drawing whose
  native dimensions are comparable adds **no** model workload. The fallback is
  **not** universally zero: on the fixture 4 of 6 pages resolved natively (0 extra
  tasks) while 2 pages (the general-arrangement and detail sheets) required a model
  fallback — **2 extra tasks, 3,910 tokens, $0.001300** on the accepted live run.
* Concurrency, atomic claiming, durable persistence, content-bound cloud consent,
  dependency ordering, dedupe and progress reporting are unchanged. Skill-bound
  tasks carry a distinct dedupe key and persist their skill id/version.
* The Engineering Skills stage is **opt-in per run**, decided at plan time and
  stored on the `visual_run`. A run created without it — including every
  historical/stopped run such as DEMO21 — is **never** retroactively reprocessed on
  resume, even if `skills_enabled` is passed at run time.

---

## 5. Qualification (deliverable 5)

Reproducible, offline harness: `bim_review_engine/tools/phase8_qualification.py`
(artifact: `snapshots/phase8/phase8-qualification.json`). It reads the persisted
skills-disabled 0.6.3 analysis of the synthetic fixture read-only and re-runs the
deterministic skill analysis over the same Phase-1/2 evidence. No model, no
network, no client data. The harness measures the **deterministic** half only; the
measured live fallback is recorded alongside it (see the row and note below).

| Metric (GT fixture) | 0.6.3 baseline | Skill-enabled |
|---|---|---|
| Dimension discrepancy GT-2 (7200 vs 7500, grid A-B) | **not surfaced (FN=1)** | **surfaced (TP=1)** |
| False positives (GT-1 B-C 5400; GT-3 equivalent unit; GT-7 notes 7200) | 0 | **0** |
| GT-3 `7.2 m` ≡ `7200 mm` recognised equivalent | n/a (never compared) | **yes** |
| Evidence localisation | — | exact page ids + PDF coordinates + raw values |
| Element/property matching | — | `GRID A-B` / `span_length` / `horizontal` |
| Cross-drawing pairs compared | — | 4 related pairs; 3 equal pairs; 3 incomparable preserved |
| Model tokens (deterministic skill pass) | 498,392 tokens across 2 live runs (~$0.16) | **0** (native text + axis geometry only) |
| Runtime (deterministic skill pass) | — | **~1.3 ms** |
| Added model workload from routing (measured live) | — | **2 fallback tasks · 3,910 tokens · $0.001300** (GA + detail pages) |

**Deterministic vs live (important).** The "0" above is the *deterministic skill
pass* only (native text + axis geometry; no model, no network). The complete
skill-enabled workflow is **not** 0-token: the accepted live qualification
(`PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md`, clean run
`vis-20261013-082236-1142a3d5`) measured the model fallback at **2 tasks ·
3,910 tokens · $0.001300**. The offline harness makes no live call, but it
**derives** those totals read-only from the persisted `visual_tasks`/`visual_usage`
rows and reports them as `measured` in `snapshots/phase8/phase8-qualification.json`
(`live_skill_enabled_fallback`), keeping the recorded constants separately as
`recorded_historical_baseline` and flagging partial usage.

The 0.6.3 **root cause (PROVEN):** dimension observations carried no
`comparison_type`/element/property/unit/group, so `assess_compatibility` returned
*insufficient metadata* and the relationship-graph fallback overrode the model's
correct "contradiction" (recorded as `model_verdict_conflicts_with_evidence`).
0 of the persisted 0.6.3 visual findings were a dimension discrepancy.

**Not claimed:** no speculative accuracy numbers are asserted. The model-assisted
extraction contract is validated by unit tests; the live skill-enabled run (Phase-8
live qualification) added stochastic model observations plus the measured fallback
on top of the deterministic core, so the offline "0 tokens" here is the
deterministic pass only, not the whole workflow.

---

## 6. Independent adversarial review (deliverable 6)

A separate reviewer (fresh context, read-only) attacked every claim and reproduced
counterexamples. **Genuine findings were fixed:**

| Finding | Fix |
|---|---|
| Default-unit check over-triggered on an unrelated `... 110 mm ...` note → false conflict | Tightened to a *dimension-unit declaration* matcher (`Allar víddir … mm` / `Víddir í mm` / `Dimensions in mm`); `detect_default_unit` now ignores plumbing notes. |
| Cross-page comparison proceeded with **no** relationship edge (label identity alone) | `_related` now **fails closed**: without an explicit relationship edge, no comparison. |
| Top-strip letters used as detail markers could fabricate `GRID A-B` | Axis association now requires a collinear, minimum-gap labelled row and a token clear of the grid band. |
| `float(NULL)` on a nullable coordinate could abort planning | Spans with NULL coordinates are skipped; skill routing is additionally wrapped so it can never abort planning. |
| Combined `7200,5400` read as one number | Unitless comma-group forms (≥3 digits after a ≥2-digit integer part) are rejected. |
| Repetition hole: a non-empty `observed_value` equal to the claim exempted the restatement veto | The veto now also treats an "observed value" that merely repeats the claim as unsupported. |
| Salvaged (truncated) observations omitted skill provenance | Salvage now persists `skill_id`/`skill_version`. |
| `coordinate_approximate`/`validation_status` disagreed | Status/flag now agree with the schema convention. |
| Dead `comparison_exists` helper; `_record_skill_run_once` keyed on skill id only | Removed the dead helper; provenance is now per `(skill_id, skill_version)`. |

Each fix has a regression test in
`bim_review_engine/tests/test_phase8_engineering_skills.py`.

Known limitation left in place (pre-existing semantics, documented): the visual
finding upsert dedupes by `run_id`, so if two *different* visual runs exist for the
same analysis run, the conflict finding's `visual_run_id` follows the newest run.
This is existing behaviour for all visual findings, not introduced here.

---

## 7. Release integrity (deliverable 7)

* Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.6.5-x64.exe`
* Size: **27,585,284 bytes**; SHA-256 **A4D1069E578A307E4E3F4CA60BBF8BEB26FC2D5CC6EA313C0A8C7DF4BA844E53**
* Target: **x86_64-pc-windows-gnu** (GNU toolchain; MSVC never used). Mode: **installed**.
* Frozen engine `bim_bridge.exe` SHA-256 **513F58C5FDDDA4AF50EDD2B2D5E2886B2B82DF772101A4A47E7D6974C832C12B**
  — verified byte-identical after install (`%LOCALAPPDATA%\Teikningayfirferð\engine\bim_bridge.exe`).
* Installed: uninstall registry `DisplayVersion = 0.6.5`; installed engine `doctor`
  reports `ok`, `frozen`, engine importable.
* **No USER/portable installer produced** (`dist/phase6c/portable` is empty).

---

## 8. Preservation (evidence)

* Data root `%LOCALAPPDATA%\Teikningayfirferd` file count **567 → 567** and
  `projects.json` SHA-256 unchanged (`00000000…0000`) across build + install.
* **DEMO21** (`prj-1111111111111111`): main `bim_review.sqlite3` last written
  **2026-10-12 21:00:31**, untouched by this phase; never opened, resumed, reset or
  reprocessed. No confidential client drawing was analysed.
* Frozen Phase 5F/5G evaluation artifacts (11/16) byte-for-byte unchanged; the
  mutable code registry was rebaselined with the audit transition recorded in
  `snapshots/phase6d/code-registry-history.json`.

---

## 9. Test results

| Suite | Result |
|---|---|
| Python engine (`pytest tests`) | **799 passed, 6 skipped, 0 failed** (incl. 28 Phase-8 tests) |
| Rust (`cargo test`, x86_64-pc-windows-gnu) | **75 passed, 0 failed, 1 ignored** (incl. Phase-8 `--skills` gating tests) |
| TypeScript (`tsc --noEmit`) | clean |
| Frontend layout contract | 27/27 passed |

Skips are environmental/opt-in only (live A/B and live vision opt-in, symlink
privilege, one fixture-absent offline test).

---

## 10. What improved / what did not / what remains uncertain

**Improved (measured):** the plan-vs-section dimension discrepancy (GT-2) is now
surfaced as a candidate, with exact evidence localisation and element/property
matching. The deterministic skill pass adds zero model tokens; on the accepted
live run the complete skill-enabled workflow added a bounded model fallback
(2 tasks · 3,910 tokens · $0.001300). Unit normalisation (`7.2 m` ≡ `7200 mm`) is
engaged and GT-3 is positively recognised as equivalent.

**Did not change:** all existing deterministic findings, comparisons, prompts,
human-review flow, scheduling, concurrency, consent and progress reporting.

**Remains uncertain / not verified:** real-world false-positive/negative rates on
production drawings are not claimed, and the model-assisted extraction contract on
arbitrary real drawings is validated by unit tests plus the routing rule (model
only when native text is insufficient). A live skill-enabled DeepSeek run *was*
later performed under the Phase-8 live qualification
(`PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md`); it measured the live routing
workload as 2 fallback tasks · 3,910 tokens · $0.001300 (see §5).

---

## FINAL VERDICT

IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW


---

## 11. Local code review + second adversarial review (fix round → 0.6.5)

After the first release (0.6.4) a local code review and a second independent
adversarial review were performed. All reported defects were fixed before 0.6.5,
each with a regression test.

| Finding | Severity | Fix |
|---|---|---|
| Combined annotation carrying a unit (`7200,5400 mm`) bypassed the guard and was parsed as one number | WARNING | A single shared `classify_dimension_text` now governs BOTH the native extractor and the model validator; combined/ambiguous readings are quarantined, never normalised. |
| Native extraction and model validation used inconsistent rules | WARNING | Same classifier on both paths; invalid text is not parsed, combined/ambiguous is quarantined. |
| `validate_dimension_observations` ignored `default_unit`; model unitless dimensions could never match native mm | WARNING | The declared default is applied (flagged `unit_basis="declared_default"`); verified to reach the controller comparison (`_measurement_label` joins the unit). |
| Evidence restatement check discarded genuinely independent evidence and (after the first fix) promoted numeric-only restatements | WARNING | `_restatement_class` (same / numbers_only / independent): pure repetition → unsupported; numbers/fillers only → uncertain (retained, never promoted); independent source/reference text → retained. |
| Model `unit` field could override the verbatim unit in `text_seen` (1000× normalisation error) | WARNING (2nd review) | The printed unit wins; a printed/declared disagreement is quarantined. |
| Native quarantine status was lost on persistence (`VALID_OK` hardcoded) | WARNING (2nd review) | Persisted with the observation's real status and a `quarantined` marker. |
| Native `unit_basis` assumption flag was never surfaced | SUGGESTION (2nd review) | Written into the persisted structured comparison and the candidate detail. |
| Duplicated length→mm conversion table | SUGGESTION | Replaced with the shared `visual_comparison.to_base_value`. |
| Unused Phase-8 symbols/helpers | SUGGESTION | Removed (`DIM_DIRECTIONS`, `EVIDENCE_CLASSIFICATIONS`, `REGION_SOURCE_SKILL`, module-level `route`, `describe_skills`, `list_skill_runs`, `find_dimension_conflicts`). |

The qualified GT-2/GT-3 result is unchanged by the fix round: GT-2 surfaced
(TP=1, FP=0, FN=0), GT-3 recognised equivalent, 0 false positives. The
*deterministic* skill pass adds 0 model tokens; the complete live skill-enabled
workflow is not 0-token (measured live fallback: 2 tasks · 3,910 tokens ·
$0.001300 — see §5 and `PHASE8_LIVE_SKILL_QUALIFICATION_REPORT.md`). Regression
after the fixes: **Python 799 passed / 6 skipped / 0 failed**,
**Rust 75 lib + 3 integration passed / 0 failed**, **TS typecheck clean**, **layout
27/27**. Concurrency, atomic claiming, content-bound consent, Pause/Stop/Resume,
task dedupe and progress reporting are covered by the Phase 6D/7 tests that remain
green; skill identifiers/versions and evidence provenance are persisted on
observations, findings and `visual_skill_runs`. DEMO21 remains untouched.

### Release 0.6.5 (supersedes 0.6.4)

* Installer `dist/phase6c/release/Teikningayfirferd-Setup-0.6.5-x64.exe`,
  27,585,284 bytes, SHA-256
  `A4D1069E578A307E4E3F4CA60BBF8BEB26FC2D5CC6EA313C0A8C7DF4BA844E53`;
  engine `513F58C5FDDDA4AF50EDD2B2D5E2886B2B82DF772101A4A47E7D6974C832C12B`;
  installed (registry `DisplayVersion 0.6.5`), engine hash verified
  byte-identical, `doctor` ok, data root unchanged (567→567 files,
  `projects.json` identical), no USER/portable installer.

### Remaining limitations

* The model-assisted extraction contract is validated by unit tests and by the
  verified default-unit comparison path; the later Phase-8 live qualification
  measured its live fallback workload (2 tasks · 3,910 tokens · $0.001300) rather
  than the 0 tokens of the deterministic pass.
* Quarantine is deliberately conservative: a genuine ≥3-fraction-digit decimal
  (`0,456`) is treated as combined and preserved for investigation rather than
  compared; a combined token with no unit and no axis association is ignored.
* The visual-finding upsert dedupes by `run_id` (pre-existing behaviour), so with
  two different visual runs for one analysis run the conflict finding's
  `visual_run_id` follows the newest run.
