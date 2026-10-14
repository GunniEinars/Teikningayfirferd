# PHASE 5H — Evidence-Grounded Identifiers & False-Positive Containment

Engine: `Teikningayfirferð` (BIM drawing-analysis engine).
Model (unchanged): **DeepSeek V4.1 Flash** (`deepseek-flash`).
Live model execution in this phase: **NOT EXECUTED** — zero HTTP calls.

> Honesty statement. This is an offline, deterministic quality-safeguard phase.
> Nothing below is an independent engineering certification, and **no live
> accuracy improvement is claimed**. The Phase 5G 11/16 result is frozen and
> untouched; the offline figures measure the *validation and persistence chain*,
> not a fresh model run.

---

## CHECKPOINT A — Phase 5G baseline preserved

- Frozen artifacts are referenced and hashed, never rewritten:
  `snapshots/phase5h/phase5h-baseline-manifest.json` records SHA-256 of
  `snapshots/phase5g/phase5g-live-vision.json`,
  `snapshots/phase5g/phase5g-preflight.json`,
  `snapshots/phase5f/phase5f-vision-qualification.json` and
  `snapshots/phase5f/phase5f-deterministic-results.json`.
- The frozen result (`11/16`, `3` false positives, `1` false negative, `1`
  abstention; `correct_rate = 0.6875`) is copied verbatim for reference only and
  is never recomputed or overwritten.
- **Configuration caveat recorded:** the Phase 5G trial ran with **thinking
  disabled** and `max_output_tokens=1024`. Full application analysis may run
  with different reasoning settings, so this is **not** a configuration-
  equivalent result and no such claim is made.
- `phase5h_changed_code_hashes` records SHA-256 of every production/test file
  added or modified in Phase 5H.

No Phase 5F/5G input, expectation, score, configuration or live-response
artifact was altered.

---

## A. Root cause of each Phase 5G failure

The failure is split at the correct layer: what the **model** produced vs. what
the **production validation/persistence chain** accepted. See Checkpoint B for
the distinction.

| Case | Drawing actually contains | DeepSeek returned | Schema accepted | Independent validation (pre-5H) | Could a false finding persist? | Smallest defensible correction |
|------|---------------------------|-------------------|-----------------|--------------------------------|-------------------------------|-------------------------------|
| **vq01** plan/section marker | Marker `1` **plus** the target drawing number `…-2-10-E01` printed as adjacent body text | marker `1` only; **empty** identifiers | yes | yes | No finding, but a **missed** target | Native-PDF marker→target proximity already links `1 → E01` deterministically; do not force the benchmark to pass (Checkpoint E) |
| **vq02** view-title as identifier | Title block `GRUNNMYND 1:50`, body `SNID 2 …S02` | `…-2-10-S02` **and** `GRUNNMYND1:50` as `target_identifier` | yes | `verify_identifier_evidence` only acted on drawing-number-shaped values, so a **scale/view title passed untouched** (`validated`) | yes (untrusted target persisted) | classify contextual labels and refuse them as targets (Checkpoint C) |
| **vq03** project/body/marker text as identifiers | Title block `…-3-10-001`, `Verknúmer 77031`, marker `D`, body `DET 01` | `77031`, `~001`, `D`, `DET01` | yes | project number / body label accepted (`validated`); marker `D` only quarantined when it had no coordinates | yes | classify project number / body annotation and demote or refuse (Checkpoint C) |
| **vq15** unsupported inconsistency on a clean sheet | One clean section marker `1`; no missing reference | `broken_or_conflicting_relationship` **and** `missing_or_unresolved_target` with `target_identifier = "1"` | yes | short label localized → `short_label_localized_supported`; `qualify_potential` admitted it because a bare target satisfied the "has a target" gate | **yes — a fabricated missing-drawing finding** | require an independently grounded relationship target (Checkpoint D) |
| **vq04** (abstention) | Ambiguous: source callout letter `D`, target label `DET 01` | `insufficient_evidence` | yes | honest abstention preserved | no | document the ambiguity; add a clarified fixture (Checkpoint F) |

Reproduction evidence (pre-fix, run against the production validators): the
scratch run showed `vq02 "GRUNNMYND1:50" → validated`, `vq03 "77031" → validated`
and `"DET01" → validated`, and **both vq15 potentials `materialize → True`**.
Those observations are recorded in
`snapshots/phase5h/phase5h-regression-results.json` under
`estimated_prefix_behavior`.

---

## B. Raw-model vs. final-system failure distinction

The Phase 5G benchmark counters score **validated model objects**, which is not
the same as what the engine would *persist* as a human-review finding. Phase 5H
adds an explicit chain harness (`bim_engine/phase5h_regression.py`) that measures
each stage separately and is exercised by
`tests/test_phase5h_quality_safeguards.py`:

```
raw provider output → schema-valid → independent source/context verification
→ relationship validation → persisted candidate findings → human-review output
```

Result over the four reconstructed failures (offline):

| Metric | Raw model claims | Final system |
|--------|------------------|--------------|
| False positives | **5** (`1`, `77031`, `D`, `DET01`, `GRUNNMYND1:50`) | **0** |
| False negatives | **1** (`…-2-10-E01`) | **0** |

The raw errors are preserved (the frozen picture is not rewritten); the final
system promotes **no unsupported finding** from these cases. Where a claim is
rejected/downgraded is recorded per case in `phase5h-regression-results.json`
(`rejected_claims`), e.g. `rejected_as_contextual_label`, `not_materialized`.

**Limitation L-1.** The Phase 5G harness did not persist raw provider response
bytes, so the raw outputs are **reconstructed** from the frozen `observed`
summaries (claimed identifiers, markers and categories match exactly). This is
documented in `phase5h-reconstructed-raw-outputs.json`.

---

## C. Identifier-validation changes

`bim_engine/visual_schema.py`:

- New `classify_reference_identifier(value, ctx)` returning one of
  `drawing_identifier | project_number | view_title | scale_label |
  section_marker | body_annotation | empty`.
- Order is fail-safe: a value matching the drawing-number grammar is **always** a
  drawing identifier, so a real drawing number can never be reclassified.
- **No single project format is hard-coded.** The project number is derived from
  the identifiers the run actually knows
  (`ValidationContext.project_number_like`): a bare token equal to the leading
  group of a known multi-group identifier.
- `verify_identifier_evidence` now:
  - refuses a **scale label / view title / project number** as a cross-drawing
    target → new status `VALID_CONTEXTUAL_LABEL` (retained as an observation,
    never a target);
  - demotes a **body annotation** to `unverified_target_reference` **unless** the
    manifest or native source text corroborates it.
- Legitimate short references (`E01`, `S02`, `001`) are classified as
  `section_marker` and left to the existing localized/native-text short-label
  corroboration path — they are **not** categorically rejected. (Verified by
  `test_legitimate_short_references_are_not_categorically_rejected`.)
- New constant `VALID_CONTEXTUAL_LABEL` (`constants.py`), wired into
  `evidence_level_for` (`visual_comparison.py`) as `evidence_unverified`.

**No model-quoted evidence counts as independent corroboration**: a contextual
label is only ever trusted through the manifest/reference graph or the extracted
native text, never through the model's own `evidence_text`.

---

## D. Unsupported-discrepancy containment

`bim_engine/visual_discovery.qualify_potential` plus
`VisualController._materialize_discovery`:

- For the *relationship* categories (`missing_or_unresolved_target`,
  `broken_or_conflicting_relationship`) the named target must be **independently
  grounded**: drawing-number-shaped, present in the run's references
  (`target_known`, computed from the page's persisted `references`), or
  corroborated by native source text.
- A bare marker number / arbitrary printed digit with no such grounding is
  **retained only as a raw observation** and never becomes a finding.
- Genuine cases are preserved: a real missing drawing cited by its full number
  still materialises
  (`test_genuine_missing_reference_is_still_promoted`), as does a short target
  grounded by the reference graph (`test_graph_grounded_short_target_is_still_promoted`).
- The Phase 4E.4 repeated-marker refutation and all marker-conflict behaviour are
  unchanged (the gate is scoped to relationship/missing categories only).
- Every persisted candidate keeps its supporting/contradicting evidence,
  uncertainty text and actual qualification level
  (`possible_inconsistency` / `strong_candidate`), and always requires human
  review. Nothing is promoted to a verified construction defect.

A controller-level test proves a **high-resolution tile** cannot promote the vq15
finding (`test_localized_tile_cannot_promote_a_bare_marker_finding`; the run
issued 1 overview + 4 tiles and materialised **0** findings).

---

## E. Marker→target association (vq01)

The missed `1 → E01` association is a **raw model-output error**, not a systemic
gap: the Phase 2 pipeline deterministically links a section marker to the drawing
number printed directly above it (`bim_engine/references.py::_find_marker_above`,
already used by `page_marker_target_map`). A new DB-backed regression test seeds
marker `1` above `…-2-10-E01` and asserts the persisted reference graph resolves
`1 → {E01}` (`test_native_text_supplies_the_marker_to_target_association`).

No relationship is invented and the frozen vq01 benchmark is **not** forced to
pass; the value delivered is a *verifiable* production path that supplies the
association without the model. The existing marker-vicinity crop remains the
targeted context improvement (no extra unrelated pages are scanned).

---

## F. Ambiguous-case assessment (vq04)

The frozen expected outcome is `consistent`, but the fixture is **objectively
ambiguous**: the source prints a callout **letter** `D` while the target prints
the detail label `DET 01`. Equality is a drafting-convention interpretation, not
a read-off, so DeepSeek's `insufficient_evidence` is an honest abstention.

- The frozen Phase 5G score is **not** modified (`frozen_score_modified: false`).
- The ambiguity is documented in
  `vision_qualification_v2.ambiguous_case_assessment()`.
- A **clarified** fixture (`vq2_clarified_callout`, both sides print `DET 01`,
  expected `consistent`) and an explicit **ambiguous** fixture
  (`vq2_ambiguous_callout_D`, expected `insufficient_evidence`) were added to the
  new v2 dataset.

Honest abstention remains a valid behaviour where evidence is genuinely
insufficient.

---

## G. New independently annotated quality dataset (v2)

New module `bim_engine/vision_qualification_v2.py`
(`phase5h-vision-qualification`, version **2.0.0**), leaving v1 (`1.0.0`) frozen.
It reuses the existing benchmark harness, prompts and rendering conventions, and
covers the required content list with **14 frozen synthetic fixtures**:

| Category | Fixtures |
|----------|----------|
| Numeric dimension extraction | `vq2_numeric_dimension_consistent` |
| Equivalent-unit value extraction | `vq2_equivalent_units_consistent` |
| Comparable element identity (same / different) | `vq2_same_element_identity`, `vq2_distinct_elements_not_comparable` |
| Legitimate short reference variations | `vq2_short_ref_e01`, `vq2_short_ref_s02`, `vq2_short_ref_001`, `vq2_full_number_reference` |
| Clean drawings with confusing labels | `vq2_clean_confusing_labels`, `vq2_clean_repeated_marker` |
| Ambiguous marker relationship | `vq2_ambiguous_callout_D`, `vq2_clarified_callout` |
| Genuine missing reference (positive control) | `vq2_genuine_missing_reference` |
| Evidence-anchor quality (single low-res crop) | `vq2_anchor_low_resolution` |

Ground truth lives only in `BenchmarkCase.expected`; `model_inputs()` excludes it
and `audit_all()` fails closed on any leak. Source-coordinate and rotation
conventions are unchanged from v1 (the renderer is reused). Fixtures are
holdout-shaped and not tuned only against the four known failures (they include a
positive missing-reference control, a clean-confusing-labels negative and a
clarified/ambiguous pair).

---

## H. Before/after offline regression results

"Before" = the frozen Phase 5G raw-model picture; "after" = the Phase 5H
final-system behaviour on the same reconstructed claims, plus the v2 dataset.

| Signal | Before (raw model) | After (final system) |
|--------|--------------------|----------------------|
| vq02 scale/view title accepted as target | yes | **no** (contextual label refused) |
| vq03 project number / body label accepted | yes | **no** (project refused; body demoted) |
| vq15 fabricated missing-drawing finding | **materialised** | **not materialised** |
| Final-system false positives on the 4 failures | (would persist) | **0** |
| Genuine missing reference (full number) | detected | **still detected** |
| Marker→target `1 → E01` from native text | implicit | **verified deterministically** |

Regression suites (measured on this machine; full record in
`snapshots/phase5h/phase5h-regression-results.json`):

| Suite | Command | Result |
|-------|---------|--------|
| Python | `python -m pytest -q` | **626 passed, 3 skipped** (baseline 599/3; +27 new) |
| Rust | `cargo test --features custom-protocol` | **36 passed** (33 unit + 3 integration) |
| TypeScript | `npx tsc --noEmit` | **0 errors** |
| Frontend | `npm run build` | **clean** (38 modules) |
| GNU release | `cargo build --release --target x86_64-pc-windows-gnu` | artifact present (`bim-teikningar.exe`) |
| v2 dataset (offline) | perfect / flawed scripted responders | **14/14**; flawed responder detected (13 FP, 6 FN) |

**No live accuracy improvement is claimed from these offline tests.**

---

## I. Remaining model-dependent uncertainty

- The four raw outputs are **reconstructions** (L-1); the true raw bytes may
  differ in the evidence prose, though the claimed identifiers/markers/categories
  match the frozen record.
- Short legitimate references are trusted via localized/native-text
  corroboration; where corroboration is absent they are deliberately kept
  **provisional** — a genuine short-numbering project may therefore see more
  "needs review" items rather than auto-findings (intended fail-safe).
- Whether DeepSeek, under different reasoning settings, would *also* stop
  producing these claims is **unmeasured**; Phase 5H fixes the system's
  containment, not the model's tendency.
- The v2 fixtures are synthetic; no real project drawing was transmitted or used.

---

## J. Bounded proposal for the next live A/B comparison (separate authorization)

A single, explicitly-authorized, cost-bounded run to measure whether the
safeguards hold against a *live* model — **not executed here**:

| Parameter | Value |
|-----------|-------|
| Model | `deepseek-flash` (unchanged) |
| Arms | A = v1 dataset (frozen), B = v2 dataset (new) |
| Requests | ≤ `len(v1) + len(v2)` = 30 scored fixtures (one per fixture), `max_retries=0` |
| Cost ceiling | ≤ **USD 2.00** (estimate-backed); no automatic expansion |
| Ground truth | `benchmark.run_benchmark` vs frozen `expected`; never prompted |
| Measured | raw-model error rate **and** final-system false-positive rate (via the 5H chain), separately |
| Stop conditions | request cap; cost ceiling; 2 consecutive transport errors; schema-invalid on > half of completed requests |
| Confidentiality | all inputs synthetic; no credentials; no real drawings |
| Authorization | requires explicit user authorization and a configured `DEEPSEEK_API_KEY` |

This is the smallest step that can turn the offline containment evidence into a
live A/B result. It must not be run without separate authorization.

---

## Final classification

**PHASE 5H ACCEPTED — TARGETED QUALITY SAFEGUARDS VERIFIED**

Scope delivered: baseline preserved and hashed; the four failures traced to
root cause and separated into raw-model vs. final-system; contextual identifier
classification and relationship-target grounding added; unsupported-discrepancy
containment verified (including through the controller tile path); the vq01
association proven recoverable from native text; the vq04 ambiguity documented
with clarified/ambiguous v2 fixtures; a new independently annotated v2 dataset
built; and offline before/after regressions run (Python/Rust/TS/frontend/GNU).

Boundaries (honest): no live call was made, no live accuracy claim is made, and
remaining model-dependent uncertainty is listed in §I.
