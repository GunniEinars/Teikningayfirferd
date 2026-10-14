# SPECIALIST B — Engineering Drawing Intelligence

Architecture v2 research report. Independent investigator, read-only. The only
artifact produced is this file.

## 1. Scope

This report assesses the most technically sound way for the product to review a
**collection** of structural engineering drawings as one related project, and
designs specialist roles plus Engineering Skills that fit the engine that
actually exists. It covers drawing classification and discipline identification;
dimensions and units; geometric/spatial relations and scale; reference
consistency (callouts, series, reciprocity/bijection); cross-drawing
dependencies; structural and multidisciplinary coordination; evidence and honest
uncertainty; the concrete skill contracts; the parallel-vs-sequential dependency
order; and — explicitly — how to stop each new skill from becoming an untracked
work amplifier. Ground truth is a confidential project review ledger (retained
locally; not published — 32 sheets, error cases 002–016) and the existing
GT-1..GT-7 fixtures.

## 2. Method & sources

I read the implementation rather than the marketing: `README.md`,
`ARCHITECTURE.md`, `ENGINEERING_SKILLS.md`, `TESTING.md`, `AGENTS.md`; and the
code — `skills.py`, `skill_router.py`, `skill_dimension.py`,
`skill_evidence.py`, `cross_drawing.py`, `references.py`, `reconcile.py`,
`rules.py`, `indexing.py`, `drawing_identity.py`, `profiles.py`, `constants.py`,
`tests/_seed.py`, `tests/test_phase9_skill_router.py`. I verified two facts the
findings depend on by direct search: the engine persists text spans, raster-image
counts and page geometry only — **no vector path geometry** (`page.get_drawings`)
and **no PDF annotation layer** (`page.annots`) — and the title-block profile
captures drawing type, discipline, scale, issue and number but **not the `Svæði`
(area) field**. Claims below are labelled proven (behaviour confirmed in code),
already-implemented, gap (deterministically computable but absent), or
deferred/model.

## 3. Findings

### 3.1 Already deterministic and sound

- **Reference resolution** (`reconcile.resolve_reference`) is a pure function of
  stored evidence with honest states `resolved_unique`, `resolved_self`,
  `ambiguous`, `target_absent`, `insufficient`; a number match alone never
  becomes `confirmed`, and partial matches are never auto-resolved.
- **View-kind classification** (`cross_drawing.classify_view_kinds`) uses located
  marker glyphs first, a title-block category only as a weak hint, and returns
  exactly `("unknown",)` with no evidence — never a guess. This is the correct
  posture and must be preserved.
- **Deterministic rules** (`rules.py`) already cover several review classes:
  R-A1 filename/title-block identity disagreement, R-B1 one marker→several
  targets, R-D1 missing/malformed/foreign references, R-E1 duplicate identity,
  R-E2 ambiguous exact target, R-F1 narrow reciprocal-marker mismatch, R-H1
  set-convention deviation. R-C1 and R-G1 are explicitly deferred to "visual".
- **Dimension consistency** (`skill_dimension.py`) extracts individual native
  tokens only, normalises `7.2 m ≡ 7200 mm`, quarantines combined/ambiguous
  strings (`7200,5400 mm`) rather than normalising them, associates a token to a
  grid span via the page's own axis geometry, and compares only across a stored
  relationship edge with matching element/property/direction.
- **Evidence validation** (`skill_evidence.py`) classifies every candidate and
  refuses self-restatement; it is the universal gate before materialisation.

### 3.2 Deterministically computable but NOT implemented (gaps)

Mapping each ledger case to the code shows real holes, all computable from
evidence the engine already stores:

1. **Per-sheet duplicate marker number with a single target** (case 005,
   ZZ-017: eight elevations numbered `1,2,3,4` ×2, *all* pointing to A43).
   R-B1 requires **≥2 distinct targets**, so this case — the single most
   documented defect — does **not fire**. Rule A (`count(sheet,N)>1`) is absent.
2. **View/number collision** (case 005/007: 8 views, 4 numbers). Rule C is
   absent. The deterministic floor is: distinct marker labels vs marker
   instances of the same kind on one sheet; the exact "view count" needs visual
   counting and is the model-assisted part.
3. **Dangling cut marker** (cases 008/009/010: a bare `SNIÐ 1:50` with no number
   and no target). `references.extract_markers_and_references` only emits a
   marker when a standalone target number is found, so an orphan glyph produces
   neither a `Marker` nor a `Reference`. A `section_glyphs` run that is never
   consumed and has no adjacent marker-number is a deterministic signal.
4. **Reference to a non-issued series** (case 013: six references to the `20200`
   series; only `20100` was issued). R-D1 reports each as "missing"
   per-reference; there is no **series-level aggregate**: "this series has
   references but zero issued pages, while peer series have both." `_series()`
   already computes the four-part key.
5. **Wrong-level token** (cases 011/012: `…-1-30-A42`, `…-1-00-A43`). These are
   reported as missing; there is no check that the level token deviates from the
   dominant level token of the same episode series across the set.
6. **Mixed scale within a series** (case 003: File 01 spans 1:20 and 1:50).
   `DrawingNode.scale` exists per sheet; no rule compares scales within a series.
7. **Title-block area-prefix inconsistency** (case 002: `TS10` vs `TC10`).
   The `Svæði`/area field is not in the profile's `titleblock_labels`, so it is
   not captured and cannot be compared.
8. **Generalised reciprocity/bijection** (0005/0006/0015). R-F1 only fires when
   *both* markers are typed `MARKER_SECTION` and the categories are `Grunnmynd`
   → `Ásýnd`; the ledger notes plan markers are usually untyped, so most cases
   land in `insufficient`. A structural bijection check (each resolved cut
   marker's `(plan, label)` should map to an elevation that references the plan
   back) is deterministic wherever the edges exist, and honestly `insufficient`
   otherwise.

### 3.3 Genuinely needs interpretation (or new evidence)

- **Pixel→mm / scale-bar calibration and line geometry** (case 004 `mótlína er
  ekki við vegg`; `5000 mm` bar). The bar is stroked vector geometry; the engine
  does not persist vector paths, and the raster `mynd.png` is explicitly
  unusable per the ledger. This is **model-assisted or requires a new additive
  extraction field**, not deterministic from current evidence.
- **Cross-drawing geometric/spatial alignment** (wall lines, axis-grid
  co-location, repeated element positions) — same constraint.
- **View identity of a dangling marker** ("which view does bare `SNIÐ` belong
  to") and **true view counting** — visual.
- **Structural/multidisciplinary coordination** (member/load-path agreement) —
  domain interpretation; not in scope for deterministic checks.
- **Reviewer-note harvest** (ledger Rule E; 28/32 sheets carry machine-readable
  FreeText). The engine does **not** read `page.annots()` at all, so this
  strong, free signal is currently unused.

### 3.4 Evidence-availability constraint

`SkillContext` carries `drawing_identifier/category/type/discipline/scale`,
native-text and dimension counts, `has_axis_grid`, `relationship_edge_count` and
`observation_types` — but **no marker/reference counts or scale/issue values for
routing**. New marker/reference/scale skills therefore require an additive,
serialisable `SkillContext` extension (counts and short fields only, never raw
drawing text), and the controller must project them. This keeps contexts safe to
log and preserves the "no second source of truth" rule.

## 4. Candidate specialist roles & Engineering Skills

Each role is one capability realized as deterministic logic first, with a model
used only where native evidence cannot resolve the question. All use the real
`Skill` contract from `skills.py` (`skill_id`, `skill_version`, `title_is`,
`description`, `task_kinds`, `evidence_requirements`, `failure_policy`,
`applies_to(ctx)`, `required_context(ctx)`, optional `applicability_reason`,
optional `relationship_scope`). New deterministic checks that need no model
should be **`rules.py` `Rule` subclasses** (they materialise candidates directly);
only the model-assisted parts become skills scheduling `observation_extract` /
`cross_compare` / `region_discovery`.

### S1 — View & Discipline Classification (`view_discipline_classification`, v1.0.0)

- **Purpose:** canonical, honest page classification (`plan/section/elevation/
  detail/view/unknown`) plus discipline from the title-block `Fagsvið` field, so
  downstream skills have one shared prerequisite instead of each re-deriving it.
- **Input:** located marker kinds, title-block category, discipline field.
- **Deterministic vs model:** fully deterministic; wraps `classify_view_kinds`.
  Model only optionally to *propose* a category for a marker-less sheet, and even
  then the stored result stays `unknown`.
- **Output:** `{page_uid, view_kinds[], primary, discipline, provenance,
  confidence, agreement}`.
- **Validation:** every key present; `view_kinds == ("unknown",)` when no
  evidence; discipline is null when the field is absent.
- **Uncertainty:** `unknown` is a first-class result, never replaced by a guess.
- **Provenance:** `markers` + `drawing_identities` rows.
- **Prerequisites:** none. **Scope:** page. **Qualification:** GT-8 marker→kind;
  a marker-less sheet must return `unknown` (must-not-fire case).

### S2 — Marker Numbering Consistency (`marker_numbering_consistency`, v1.0.0)

- **Purpose:** the proven case-005 class. Per sheet, per marker kind: (a) duplicate
  marker label (`count>1`), (b) same label→multiple distinct targets, (c)
  view/number collision (distinct labels vs marker instances), (d) a resolved
  marker whose label collides with a label already used for a *different* target
  on the same sheet.
- **Input:** markers (kind, label, position), resolved callout references.
- **Deterministic vs model:** (a),(b),(d) fully deterministic; (c)'s true view
  count is model-assisted only when the sheet is an elevation/section with more
  marker glyphs than labels.
- **Output:** candidates `{page, marker_kind, label, target_set, instance_count,
  distinct_count, severity, confidence, uncertainty}`.
- **Validation:** fail closed when marker kind or target is unresolved; a
  duplicate with a **single** target is still emitted (the exact case R-B1
  misses) but as `inquiry`.
- **Uncertainty:** "repeated identical callout may be intentional."
- **Prerequisites:** S1 for the (c) sub-check. **Scope:** page. **Qualification:**
  GT-9 (ZZ-017 shape: 8 instances, 4 labels, one target) must fire; GT-10
  (distinct labels, distinct targets) must not.

### S3 — Reference & Series Integrity (`reference_series_integrity`, v1.0.0)

- **Purpose:** aggregate reference integrity beyond R-D1's per-reference view.
- **Checks:** series referenced but with zero issued pages while peer series have
  both sides (case 013); level token deviating from the series' dominant level
  token (cases 011/012); malformed/truncated identifiers (reuse R-D1 classes);
  cross-discipline references (discipline tag differs) as an informational
  coordination signal.
- **Deterministic vs model:** fully deterministic. **Output:** candidates
  `{series|identifier, class (missing_series|offset_token|malformed|external),
  reference_count, pages, peer_series_evidence}`.
- **Validation:** never reclassify R-D1's `external` references as defects;
  require the project-prefix match before "missing_series".
- **Uncertainty:** a series may be issued separately; emit `inquiry`.
- **Prerequisites:** none beyond evidence validation. **Scope:** page. **Qual:**
  GT-11 (`20200` referenced, `20100` issued) fires; a reference to an issued
  series must not.

### S4 — Marker Reciprocity & Bijection (`marker_reciprocity`, v1.0.0)

- **Purpose:** generalise R-F1 from a narrow typed-marker special case to a
  structural plan↔elevation/section mapping, always `insufficient` when marker
  kinds are unknown.
- **Checks:** for each resolved `(source,label)→target` cut marker, does the
  target carry a reciprocal marker to the source with a compatible label; is the
  mapping a bijection (no label maps to two targets, no target receives two
  incompatible labels).
- **Deterministic vs model:** deterministic where both endpoints resolve and S1
  classifies plan vs elevation; otherwise recorded `insufficient`, never a
  candidate. `relationship_scope = True`.
- **Output:** candidates/`insufficient` per pair. **Prerequisites:** S1 + S3
  (needs classification and resolved edges). **Scope:** relationship. **Qual:**
  GT-12 (plan 5↔elevation 6 mismatch) fires; matched 5↔5 must not.

### S5 — Scale & Calibration Consistency (`scale_calibration_consistency`, v1.0.0)

- **Purpose:** case 003. Deterministic: detect mixed `Mælikvarði@A1` within a
  series, and a scale field disagreeing between related sheets. Model-assisted
  (deferred): measured scale-bar length → pixel→mm calibration.
- **Deterministic vs model:** the title-block comparison is deterministic; the
  calibration half requires `page.get_drawings` (new extraction) or a bounded
  model contract — **not to be enabled until qualified**.
- **Output:** candidates `{series, scales, sheets, severity=inquiry}`.
- **Uncertainty:** mixed scale can be legitimate; escalate only alongside a
  dimension taken off without a scale note. **Prereq:** none. **Scope:** page +
  series. **Qual:** GT-13 (two sheets 1:20/1:50) fires; uniform series does not.

### S6 — Dimension Consistency (existing, `dimension_consistency` v1.0.0)

Assessed sound. Recommended **additions, not a new skill**: keep mm/m
equivalence and quarantine behaviour; treat "scale-derived" dimensions as a
distinct `unit_basis` and never compare a scale-derived value against a native
one; expose tolerance as an explicit, recorded parameter. Element association
stays axis-geometry-driven and fails closed.

### S7 — Evidence & Finding Validation (existing, `evidence_finding_validation` v1.0.0)

Unchanged and universal. It must be declared a **prerequisite of S2/S3/S4/S5**
exactly as it is for S6, so no new candidate materialises without evidential
classification.

### S8–S10 — Deferred (documented, not built)

`geometric_alignment`, `visual view identity`, `multidisciplinary coordination`
are **not** proposed as active skills yet: they lack deterministic native
evidence (§3.3) and would need either a new additive extraction field or a
bounded, qualified model contract. Documenting them as deferred prevents a
shadow catalogue.

## 5. Parallel vs sequential dependency map

**Layer 0 — shared evidence (serial, once):** discovery → extraction → indexing →
reconcile. Every skill reads this immutable projection; no skill writes back.

**Layer 1 — pure page-scope, fully parallel (no model):** S1, S2(a/b/d), S3, S5,
S7, and the existing S6 page pass. These read only persisted rows and never
depend on each other's outputs, so they can run concurrently with zero paid
calls.

**Layer 2 — dependency-gated:**

- S2(c) view/number sub-check needs **S1**.
- S4 needs **S1** (plan/elevation) **and** resolved relationship edges from
  reconcile; runs in **relationship scope** across `candidate_pairs()`.
- S6 relationship pass needs the same pairs (already wired).

**Layer 3 — model-assisted, bounded:** S2(c) true view counting, S5 calibration,
S8 geometry, and any visual view-identity. These schedule existing task kinds
through the existing scheduler and are subject to the **follow-up eligibility
policy v2** (ARCHITECTURE §14) and per-page caps.

**Layer 4 — gating (last):** S7 classifies every Layer 1–3 candidate; only ones
meeting the evidence bar materialise, then human review. No skill confirms a
defect.

**Ordering theorem:** S1 ≺ {S2(c), S4}; reconcile ≺ S4; S3 ≺ S4 (resolved
edges); {S1,S3,S4,S5} ≺ S7 (page-scope at minimum).

### Anti-amplification design

Each skill can only ever be a *cheap deterministic pass* unless a native-evidence
failure is proven:

1. **No model task unless native evidence is insufficient** — S1–S5 schedule
   zero provider calls on well-formed native drawings; the model is reached only
   for a bounded, named sub-check.
2. **Bounded routing:** every decision carries a stable `dedupe_key` and
   `context_digest`, is de-duplicated, and records `skipped_reason`
   (`not_applicable`/`prerequisite_unmet`/`insufficient_context`). A skill that
   cannot establish applicability produces **no work**.
3. **One candidate per subject:** each skill emits at most one candidate per
   `(page, marker-group | series | pair)` with a stable fingerprint, mirroring
   R-B1/R-D1.
4. **Reuse, don't fork, the scheduler:** no new queue, pool, agent or pipeline;
   `task_kinds` must be existing kinds, and the DEMO21 anti-amplification
   (per-page cap, cell-level exclusion) applies automatically.
5. **Provenance as the throttle:** `visual_skill_runs` records counts per
   `(skill_id, skill_version)`; a skill whose candidate count or task count grows
   without a matching recall gain is visible and can be disabled by version.

## 6. Trade-offs

- **Deterministic rules vs model skills.** Deterministic rules are free,
  reproducible, consent-free and auditable; they cover the majority of the
  ledger. Model skills cover geometry/visual intent but add cost, consent burden
  and false-positive risk — and are the amplifier the DEMO21 remediation exists
  to contain.
- **Coverage vs honesty.** Returning `unknown`/`insufficient` lowers apparent
  capability but preserves trust; inflating classification to raise recall would
  violate the deterministic-first and fail-closed constraints.
- **New extraction field vs model.** Persisting vector geometry makes geometry
  checks deterministic and cheap forever, but is an additive schema/freeze
  change; the model route is faster to prototype but is a recurring paid,
  consented dependency.
- **Skill granularity.** Many narrow skills are auditable and fail closed
  individually, but increase routing overhead and catalogue risk; four or five
  well-qualified skills is the sweet spot.

## 7. Failure modes (including false positives)

- **A duplicate number may be intentional.** The same section number repeated on
  one sheet can be legitimate (mirrored views, generic details). Emit `inquiry`,
  scope strictly per marker kind and per sheet, and never escalate to `warning`
  without corroboration (the ledger's human redline).
- **Mixed scale can be legitimate** (an overview among details). Only flag as
  inquiry; escalate in context of an unscaled dimension take-off.
- **Series-level false positives.** A reference may target a separate issued
  package; reuse R-D1's `external` classification and require a project-prefix
  match before calling a series missing.
- **Reciprocity absence ≠ defect** (R-F1's own rule). Stay `insufficient`.
- **Wrong-level token from a legitimate scheme.** `-00-` may denote a real
  level; require it to deviate from the series' dominant token and to match no
  issued page before flagging.
- **Classification errors.** A misread title-block field must degrade to
  `unknown`/`insufficient`, never propagate into a comparison.
- **Model-assisted geometric checks.** Crop resolution, approximate coordinates
  (`VALID_APPROXIMATE`), and restatement are the classic false-positive sources;
  they must remain inquiry-only and pass S7.
- **Work amplification.** The dominant systemic risk: a skill that schedules a
  model task per sheet×marker. Mitigated only by deterministic-first logic,
  native-insufficiency gating, dedupe keys and the existing caps.
- **Dangling-glyph false positives.** A `SNIÐ` glyph whose number is genuinely
  absent (not merely relocated) is a real finding; a glyph whose number sits
  outside the extraction tolerance is not — preserve as uncertain, don't assert.

## 8. Recommendation

1. **Implement the proven deterministic gaps** before any new model skill: (a)
   per-sheet duplicate marker number with a single target, (b) view/number
   collision, (c) dangling cut marker, (d) series-level non-issued reference, (e)
   wrong-level offset token, (f) mixed scale within a series, (g) generalised
   reciprocity/bijection. Prefer `rules.py` `Rule` subclasses; they need no model,
   no consent, and no scheduler change.
2. **Formalize S1 (View & Discipline Classification)** as an explicit
   deterministic skill so every downstream skill can declare a single, honest
   prerequisite and `unknown` is a shared contract value.
3. **Add S2, S3, S4, S5 as versioned skills** with `evidence_finding_validation`
   as a prerequisite, following the `skill_dimension` pattern; extend
   `SkillContext` additively with marker/reference/scale counts (no raw text).
4. **Capture the `Svæði`/area field** in the profile so case 002 becomes
   deterministic.
5. **Defer S8–S10**; if geometry is required, add vector-path extraction as an
   additive field first, and only then a bounded, qualified model contract.
6. **Keep working the anti-amplification invariants** (Section 5) as acceptance
   criteria for every new skill.

## 9. Open questions

- Does persisting `page.get_drawings` geometry (lines, scale bar) materially
  raise recall on `mótlína`/wall alignment, at what storage cost, and can it be
  done without disturbing the frozen extraction contract?
- How should "view count" be defined deterministically for Rule C when a sheet
  mixes a plan and elevations?
- Should the unused `page.annots()` reviewer-note layer be harvested as a
  first-class evidence source (case 017)?
- What is the right `SkillContext` projection for marker/reference evidence such
  that it stays small and raw-text-free while remaining decisive?
- For multi-sheet elevation families, what is the correct bijection scope (per
  sheet, per series, or per zone)?

## 10. Confidence & limitations

**High confidence** in the code-level findings — which checks are deterministic,
which are already implemented, and which ledger cases fall through (verified
against `rules.py`/`cross_drawing.py`). **Medium** confidence in the priority
ranking of gaps. **Low** confidence in any geometry or pixel→mm claim: the
engine persists no vector geometry or annotations, and the ledger explicitly
forbids trusting the raster capture. No new code was written and no test was run
for this report; the proposed checks are design-level and each is paired with a
must-fire and a must-not-fire fixture (GT-8..GT-13) that a future implementation
must satisfy. No general engineering-accuracy claim is made.
