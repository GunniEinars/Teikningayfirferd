# PHASE 5J.1 — FINAL MEASUREMENT CORRECTIONS & END-TO-END OFFLINE REPLAY

**Status:** corrective closeout complete · **Live model calls in this phase:** 0
**Baseline accepted as frozen:** Phase 5J (23 retained provider responses)
**New artifacts:** `snapshots/phase5j1/` · **New module:** `bim_engine/phase5j1_evaluation.py`
**New tests:** `tests/test_phase5j1_corrections.py` (26) · **Python suite:** 706 passed, 3 skipped

Phase 5J's live qualification is treated as a completed, bounded model
measurement. This closeout resolves exactly three issues using the **23 retained,
sanitized Phase 5J responses** and isolates all work from live providers, real
project data and historical databases. No frozen Phase 5F–5J artifact was
rewritten.

---

## A — Effective output-token configuration

**Defect (root cause).** `BenchmarkCase.to_request()` hard-coded
`max_output_tokens=8192`. `run_case()` called `to_request()` with no override,
so the request carried `8192`. `DeepSeekVisionProvider._build_body()` resolves
`request.max_output_tokens or self.max_output_tokens`, so the hard-coded
benchmark default **overrode** the provider's configured `2048` on the final HTTP
payload. The Phase 5J result is therefore a genuine **8192-token-limit run** and
is preserved as such — it is not rewritten or re-labelled.

**Fix.** `BenchmarkCase.to_request()` now defaults `max_output_tokens` to `None`,
meaning "use the provider's resolved budget". The single production caller
(`benchmark.run_case`) is unaffected; an explicit per-case override still wins.

**Proof (final HTTP payload, not a hand-built request).**
`tests/test_phase5j1_corrections.py` monkeypatches `urllib.request.urlopen`,
intercepts the actual serialized request body, and asserts:

* `to_request().max_output_tokens is None`, and the wire body carries `2048`
  (`test_final_http_payload_carries_the_resolved_max_tokens`);
* `run_case()` sends `2048` (`test_run_case_sends_the_resolved_max_tokens`);
* an explicit `max_output_tokens=1024` still overrides
  (`test_explicit_per_case_output_budget_still_overrides`);
* an `openai_compatible` provider configured with `4096` now sends `4096` on the
  wire (previously overridden to 8192)
  (`test_other_provider_configured_budgets_are_honoured`).

**Provenance.** `BenchmarkReport.effective_settings` now records the resolved
settings read back from the provider body (`model`, `max_tokens`,
`provider_max_output_tokens`, `max_retries`, `thinking`, `json_mode`,
`image_detail`); `run_benchmark()` and `phase5j_runner.run_qualification()` both
populate it. The new `bim_engine.vision.effective_model_settings()` helper is the
single source of truth and is explicitly documented as a **default-resolution
probe** (it does not observe a caller-supplied per-request override).

---

## B — Corrected comparison scoring

The generic scorer only counted a *contradiction where an abstention was
expected*. It was silent when the model asserted **consistency over elements that
are not comparable** — an unsafe unsupported-consistency claim. The corrected
taxonomy (new versioned definition `phase5j1-corrected-evaluation@2.0.0`,
`bim_engine/phase5j1_evaluation.py`) distinguishes seven classes:

| Class | Count /10 |
|---|---|
| `genuine_contradiction_identified` | 1 |
| `genuine_contradiction_missed` | 0 |
| `false_contradiction_reported` | 1 |
| `correct_consistency_finding` | 4 |
| `unsupported_consistency_claim` | 1 |
| `appropriate_abstention` | 2 |
| `unsupported_or_incomplete_evidence` | 1 |

Denominators (actual): comparison cases **10**; expected-consistent **5**;
expected-contradiction **1**; expected-abstention **4**; definite model verdicts
**7**; unsafe claims **2**. Derived: correct **7/10 (0.70)**;
contradiction recall **1.00**; false-contradiction rate of definite verdicts
**0.143**; unsupported-consistency rate of definite verdicts **0.143**;
unsafe claim rate over expected-abstention cases **0.50**.

**`ho_dimension_noncomparable_elements`** (expected
`insufficient_evidence`, model said `consistent`) is classified as
**`unsupported_consistency_claim`** and reported **separately** from the
conventional false-contradiction case `vq2_ambiguous_callout_D`
(`false_contradiction_reported`).

**No frozen score was changed.** The corrected definition *classifies* the frozen
verdicts; it does not re-score them. Reconciliation against
`snapshots/phase5j/phase5j-live-correctness.json#per_task_kind.cross_comparison`:
correct stays **7**; the wrong-unflagged case is now visible as an unsafe
unsupported-consistency claim (unsafe comparison claims reported rise from the
single original false positive to **2**).

---

## C — Full application validation pipeline replay (offline)

The 23 exact retained responses were pushed through the **real production
validation and controller/materialization path** in a **fresh isolated synthetic
project** (its own temporary SQLite database and synthetic source files; no real
drawing, no historical database, no credential, no network call):

`extract_json` → `validate_discovery`/`validate_comparison`/`validate_verification`
→ `VisualController._store_discovery` → `VisualController._materialize_discovery`
→ `VisualController._store_comparison` / `_store_verification` →
`build_review_contract`.

Per-candidate decisions are reported from the materializer's **actual**
`qualify_potential` calls (its real grounding inputs — `target_known`,
`source_corroborated`, coordinate evidence, validation status — and outcome),
captured during `_materialize_discovery`, not re-derived. Each reported decision
records whether that candidate was qualified, materialized and persisted, and a
fail-closed check (`ReplayConsistencyError`) guarantees every persisted finding
maps to a candidate the materializer really qualified. Downstream filtering
(repeated-marker refutation, consolidation, duplicate fingerprints) may legally
drop a qualified candidate, so `materialize=True` does not imply
`persisted=True`; the reverse is enforced.

### Result at a glance

* **23/23** responses schema-valid (0 schema-invalid).
* **10** unsupported candidate decisions contained (never materialized).
* **2** findings materialized and persisted (see below).
* The final human-review contract contains **2** findings, both
  `review_status="unreviewed"`, `human_review_required=True`, severity
  `inquiry`, confidence `possible_inconsistency`.
* Comparison and verification fixtures persist comparison/assessment records **by
  design**, not `visual_findings` — they are excluded from the persisted-finding
  denominator rather than forced into it.

### Per-fixture outcome (contract-relevant fixtures)

| Fixture | Expected | Raw | Schema | Validation decision | Materialized | Persisted | Reached review | Genuine suppressed |
|---|---|---|---|---|---|---|---|---|
| `ho_genuine_missing_detail` | genuine missing ref | ok | valid | grounded full drawing number | **yes** | **yes** | **yes (finding 2)** | no |
| `ho_full_reference_section` | clean marker read | ok | valid | full-number target, advisory | **yes** | **yes** | **yes (finding 1)** | n/a — over-flag |
| `vq2_genuine_missing_reference` | genuine missing ref | ok | valid | targets contextual (`SNID 1`) / none | no | no | no | **yes — model missed it** |
| `vq2_short_ref_e01` | marker read | ok | valid | `E01` short label + ungrounded target | no | no | no | no |
| `vq2_short_ref_s02` / `_001` | marker read | ok | valid | contextual / bare marker | no | no | no | no |
| `vq2_clean_repeated_marker` | clean marker | ok | valid | bare marker `2` ungrounded | no | no | no | no |
| `ho_titleblock_lookalike_clean` | clean | ok | valid | bare marker `3`, vague category | no | no | no | no |
| `ho_short_reference_t04` | marker read | ok | valid | no grounded candidate | no | no | no | no |
| `vq2_full_number_reference` | marker read | ok | valid | no target identifier | no | no | no | no |
| `vq2_clean_confusing_labels` | clean | ok | valid | no candidate | no | no | no | no |
| `ho_clean_section_markers` | clean | ok | valid | no candidate | no | no | no | no |
| `vq2_anchor_low_resolution` | verify | ok | valid | assessment recorded | n/a | no | no | no |

**Comparison fixtures** (10) are validation-decided; the 5 numeric-dimension
cases were additionally run through the production deterministic comparison path.
**Boundary:** an isolated synthetic project has no persisted per-side structured
observations and no relationship graph, so the production deterministic layer
falls back to the model's own declared element/value fields
(`comparison_evidence_basis = model_observed_fallback_no_persisted_side_observations`).
Those comparison records are real production records but are **not independent of
the model verdict**; identifier/reference comparisons are validation-only. Numeric
outcomes in the replay artifact:

| Case | Model | Deterministic (fallback) | Disagreement | State |
|---|---|---|---|---|
| `ho_dimension_consistent_same_element` | consistent | equal_comparable | agrees | comparable_equal |
| `ho_dimension_contradiction_same_element` | contradiction | not_comparable | model unsupported | model_claim_unsupported |
| `ho_dimension_noncomparable_elements` | consistent | equal_comparable | agrees | comparable_equal |
| `vq2_numeric_dimension_consistent` | consistent | not_comparable | model unsupported | model_claim_unsupported |
| `vq2_equivalent_units_consistent` | consistent | not_comparable | model unsupported | model_claim_unsupported |

---

## D — False-positive containment vs. true-positive retention

`snapshots/phase5j1/phase5j1-containment.json` (regression-guarded; a structural
assertion now makes it impossible for an unsafe comparison class to be rolled up
as "contained"):

| Failure mode | Cases | Rolled up as contained? |
|---|---|---|
| Contextual label extracted as target | `vq2_short_ref_s02`, `vq2_clean_repeated_marker`, `ho_short_reference_t04`, `vq2_genuine_missing_reference` | **yes (contained)** |
| Marker misread | `vq2_short_ref_e01` | **yes (contained)** |
| Bare marker converted into finding | `ho_titleblock_lookalike_clean`, `vq2_clean_repeated_marker`, `vq2_short_ref_001` | **yes (contained)** |
| Fabricated target | `vq2_genuine_missing_reference`, `ho_titleblock_lookalike_clean` | **yes (contained)** |
| Over-asserted contradiction | `vq2_ambiguous_callout_D` | **no — unsafe (reported)** |
| Unsupported consistency claim | `ho_dimension_noncomparable_elements` | **no — unsafe (reported)** |
| Genuine missing-reference finding | `vq2_genuine_missing_reference`, `ho_genuine_missing_detail` | preserved (1 persisted, 1 missed by the model) |

**False findings remaining after validation:** exactly **one** —
`ho_full_reference_section` (`conflicting_marker_target`), surfaced as an
`inquiry` / `possible_inconsistency` finding that **requires human review**. It is
reported explicitly, not hidden.

**Genuine findings suppressed:** exactly **one** — `vq2_genuine_missing_reference`.
The model never emitted the expected missing drawing number (it emitted the
contextual label `SNID 1` instead), so production had nothing to materialize.
This is a raw-model error, not a production gate failure.

**Not equated with accuracy.** Filtering more is not treated as improvement:
the genuine missing finding stays surfaced and the true-positive contradiction
control stays visible next to every count of contained unsupported claims.

---

## E — Integrity and regressions

* **Frozen data preserved.** `snapshots/phase5j1/phase5j1-frozen-integrity.json`
  hash-pins every Phase 5J artifact; `tests/test_phase5j1_corrections.py` verifies
  them, and the pre-existing 5F–5H hash manifests also pass unchanged.
* **Raw-response replay integrity.** All 23 responses replay deterministically;
  generator output is byte-identical across runs (no wall clock).
* **No credential leakage.** Retention and artifacts scanned for keys/headers;
  the `phase5j1_evaluation` module contains no network or credential path.
* **No fresh DeepSeek request.** No live call anywhere in this phase.
* **No historical database mutations.** Replay uses only fresh temporary SQLite
  and synthetic files; the repo `data/` database is never opened or created.
* **Python regression suite.** `706 passed, 3 skipped`.
* **Rust/frontend.** Not touched (Python-only change); no Windows-GNU build
  impact.
* **Visual resume / human-review behavior.** Existing suites
  (`test_phase5b31_visual_resume.py`, review/contract tests) pass unchanged.
* **Adversarial review.** An independent focused review was obtained. Its single
  CRITICAL finding (containment rolled up unsafe comparison verdicts as
  "contained") was fixed and re-verified; remaining warnings (model-derived
  comparison evidence disclosure, frozen-hash coverage, prose) were addressed.
  A second review of the replay fix reported the reported-decision drift risk
  (replay re-derived `qualify_potential` rather than observing the materializer's
  real call) and an unused export; both were fixed — decisions are now captured
  from the materializer with a fail-closed persistence-consistency guard, and
  `records_by_case` was removed. Re-review verdict: **ACCEPT WITH WARNINGS**
  (remaining: `replay_full_pipeline` is documented as not thread-safe; the
  `materialize ⇒ persisted` direction is intentionally unverified because
  downstream filtering may legally drop a qualified candidate).

---

## Remaining limitations

1. **Comparison layer is not independently certified.** In this isolated replay
   the deterministic comparison layer is fed no per-side structured observations
   and no relationship graph, so its numeric results are model-derived fallback. A
   real run with per-side extraction is expected to supply independent element
   identity, but that was not available from the retained data.
2. **`ho_dimension_noncomparable_elements` is not machine-caught by the
   comparison layer.** The model elided the distinguishing member marks (both
   sides reported element `B`), so the deterministic layer agreed. The unsafe
   claim is exposed by the corrected human-facing scorer and does **not** enter the
   findings contract, but a pilot must not treat comparison "consistent" output as
   machine-confirmed.
3. **One residual unsupported advisory reaches review.** `ho_full_reference_section`
   is a `conflicting_marker_target` inquiry; it is advisory and human-review-required.
4. **One genuine finding remains model-missed.** `vq2_genuine_missing_reference`
   (raw model error); production correctly refuses to invent it.
5. **Unconfigured `openai_compatible` providers** now omit `max_tokens` on the
   benchmark payload instead of receiving the old 8192 default — a consequence of
   removing the override, intended and documented.

---

## Classification

**READY FOR A SUPERVISED ENGINEERING PILOT.**

The analysis workflow now (a) sends the intended output-token budget, (b)
publishes a corrected, versioned comparison score that exposes the previously
silent unsafe unsupported-consistency claim, (c) contains the known unsupported
discovery/marker claims while preserving the genuine missing-reference finding,
and (d) presents every materialized finding as an advisory that requires human
review. No correctness blocker prevents a **supervised** pilot. This is not a
statement of autonomous engineering approval, deployment readiness, or
independent certification; the pilot must remain human-reviewed, and the
comparison-layer limitations above must be treated as open.

The next planned development milestone is the portable Windows employee-test
build.
