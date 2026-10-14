# PHASE 9 COMPLETION — Synthetic Ground-Truth Harness & Per-Question Coverage

Status: **COMPLETE offline; independent adversarial review performed and its
confirmed findings corrected.** No live provider call was made (not authorized). V2
remains off by default. Installed data, SLN21, DEMO21 and the installer are
untouched; Phase 10 was not started.

This report completes the two gaps the localized-intelligence report recorded as
outstanding
([`PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md`](PHASE9_LOCALIZED_VISUAL_INTELLIGENCE_REPORT.md)
§G ground-truth harness, §H per-question coverage, §O/§P). That report is preserved
unchanged except for explicit *superseded* pointers to this one.

It distinguishes **PROVEN**, **IMPLEMENTED**, **VERIFIED**, **NOT VERIFIED** and
**LIMITATIONS**.

---

## A. Scope reconciliation and roadmap status

**PROVEN.**

- Authoritative root: `git rev-parse --show-toplevel` →
  `…/Yfirferð teikninga númera sniða` (the `sníða` sibling is stale and was not
  used). Starting revision `60ccf02` (HEAD == `origin/master`, clean tree).
- V2 off by default: `V2_SPECIALIST_PLANNING_ENABLED`, `V2_ORCHESTRATOR_ENABLED`,
  `V2_DEV_RUNTIME_ENABLED`, `V2_DURABLE_ENABLED`, `V2_ENGINEERING_POLICY_ENABLED`
  remain `False`; the new `V2_QUESTION_COVERAGE_ENABLED` is `False`; the DEV runtime
  additionally requires `BIM_V2_DEV=1` + `BIM_V2_SYNTHETIC_ROOTS`.
- No second scheduler, provider, evidence store, pipeline or agent framework was
  created. The per-question ledger is a **pure read-only projection** over the
  existing contracts (`CollectionModel` observations/questions + `EvidenceEnvelope`
  authority rules).

Phase 9 lineage status: A1 and A2 were already accepted. This change adds the two
named missing deliverables (G, H) and re-verifies A1/A2 through the new harness. It
does not begin Phase 10.

---

## B. Dedicated synthetic engineering ground-truth harness

**IMPLEMENTED.** `bim_review_engine/tools/phase9_ground_truth.py` (harness) and
`tests/test_phase9_ground_truth.py` (assertions). Artifact:
`snapshots/phase9/phase9-ground-truth.json`.

The harness builds genuinely synthetic PDF drawings (PyMuPDF) and drives them through
the **actual established processing path**:

```
synthetic PDF generation
  → production extraction / indexing (ProcessingController → IndexingController)
  → canonical evidence (native dimensions; model observations through the
     production materializer v2_evidence_materialization.materialize_provider_outcomes)
  → specialist planning / routing (plan_specialist_work)
  → overview inspection and justified localized inspection (acquisitions:
     page_overview vs the localized `region` regime)
  → validation / source-region containment
  → canonical materialization
  → Engineering Skills (deterministic orchestrator)
  → engineering coverage (per-question ledger)
```

One scenario additionally drives the **end-to-end DEV runtime**
(`run_v2_dev_analysis`) with the offline `InstrumentedMockProvider`: render with the
shipped renderer → validate → materialize → re-derive coverage, twice.

**Ground truth is defined before each analysis runs**: each scenario names the exact
drawings, elements, relationships, values and expected outcome. Cases cover the
required list: raster-only small annotations; correct measurements; conflicting
measurements across related drawings; equivalent measurements in different units;
similar numbers on adjacent elements; repeated grid labels on different pages;
multiple dimensions within one crop; multiple distinct inspection regions on one
page; incorrect/hallucinated model interpretations; source-coordinate mismatch;
rotated annotations; insufficiently readable annotations; overview evidence later
strengthened by a genuine localized read; conflicting overview and crop observations;
and native-readable cases that require no provider call.

**Reported metrics** (per case + aggregate): exact discrepancy recall, false-positive
findings, false-negative findings, correct source-to-element binding, dimension/unit
interpretation, evidence authority/provenance, legitimate unresolved questions,
necessary vs unnecessary provider inspections, correct use of stronger localized
evidence, and duplicate-inspection suppression.

---

## C. Exact engineering recall / false-positive / false-negative measurements

**PROVEN (offline, deterministic).** From `snapshots/phase9/phase9-ground-truth.json`:

| Metric | Result |
|---|---|
| Discrepancy cases | 5 |
| True positives | **2** |
| False positives | **0** |
| False negatives | **0** |
| Recall | **1.00** |
| Native no-false-positive cases | 3 (correct, equivalent-unit, unrelated) |
| Provider requests (deterministic path) | **0** |
| Live provider calls | **0** |

Exact discrepancy binding (a correct number on the wrong element is **not** a hit —
`GroundTruthDiscrepancy.matches` requires the element *and* the unordered pair of
drawing identifiers):

- `native_conflict` (GRID A-B, 7200 vs 7500 across two related sheets): **TP=1,
  FP=0**, evidence class `verified`.
- `adjacent_similar_numbers` (GRID B-C, 7200 vs 5400; the equal GRID A-B must not be
  a finding): **TP=1, FP=0** — the correct element and both drawings bound.
- `native_correct`, `equivalent_units` (`7200` ≡ `7200 mm`), `repeated_grid_labels`
  (unrelated drawings carrying the same label): **TP=0, FP=0**.

Selected per-case results (from the artifact):

| Case | Measured |
|---|---|
| `raster_only_overview_then_localized` | overview quarantined; question unresolved after overview; localized crop trusted; subject resolved; localized upgrade retained |
| `conflicting_overview_and_crop` | question stays open; `engineering_complete=False` |
| `hallucinated_interpretation` | model reading materialized; model evidence level `ai_supported_candidate`; **no `verified_fact`** |
| `source_coordinate_mismatch` | reading outside the crop **refused**; source-fingerprint mismatch **refused** |
| `multiple_regions_one_page` | 2 independent low-trust questions, all unresolved; `engineering_complete=False` |
| `multiple_dimensions_in_one_crop` | 2 readings inserted, both trusted |
| `rotated_annotations` | crop rendered, localized, **source unmodified** |
| `insufficiently_readable` | origins `low_trust_observation` + `native_evidence_incomplete`; `engineering_complete=False` |
| `whole_page_not_localized` | whole-page crop flagged, inner crop not |
| `dev_runtime_amplification` | first pass 1 provider request, 1 materialized; second pass **0** (duplicate suppressed); 0 live requests |

**LIMITATIONS.** Mock-provider accuracy does **not** predict DeepSeek accuracy. Only
natively-readable discrepancies are detectable by the deterministic comparison; a
conflict that exists only in scanned pixels is an honest gap (the engine keeps it as
an explicit unresolved question, never a false completeness). No general engineering
accuracy claim is made from these synthetic cases.

---

## D. Per-question coverage implementation and results

**IMPLEMENTED.** `bim_review_engine/v2_question_coverage.py`:
`subject_coverage`, `question_coverage`, `QuestionCoverageLedger`. It is a pure,
read-only projection over the existing contracts (no second question model).

It distinguishes two scopes that the coarse page/relationship/collection model
conflated:

- a **broad page-readability requirement** (`native_evidence_incomplete`) — closed by
  a conclusive read of the page;
- a **subject-specific question** (`low_trust_observation`) — closed only by a
  *trusted, source-bound, source-region-contained* read of **that exact subject**
  (same identity key and ≈ same source coordinate; a whole-page overview or a crop of
  another region does not close it).

The ledger additionally enumerates every observed **subject** and reports whether a
trusted, source-bound acquisition resolves it — so the accounting is explicit and
non-vacuous (it lists unresolved subjects and their weak acquisitions, not only that a
page is "partial").

Wired additively: `OrchestratorExecution.question_coverage` and
`V2DevReport.question_coverage`; `engineering_complete()` now requires the ledger to
be complete (fail closed) in addition to all coverage scopes being complete.

**IMPLEMENTED (confirmed defect, regression).** `drawing_model.observation_source_bound`:
an observation whose recorded acquisition source differs from the page's current
source SHA-256 is no longer trusted — it neither closes a question nor satisfies a
requirement. Previously a source-mismatched "trusted" reading **closed the question
and completed coverage** (fail-open); the regression is
`test_source_mismatched_observation_never_closes_a_question`. `derive_questions` also
de-duplicates a question by identity so several acquisitions of one claim are not
double-counted.

**VERIFIED** (`tests/test_phase9_question_coverage.py`, 10 tests) against the ten
required properties:

| # | Property | Result |
|---|---|---|
| 1 | a page can carry several independent questions | 2 independent subjects on one page |
| 2 | resolving one does not resolve the others | only the addressed subject resolves |
| 3 | a localized crop satisfies only its own region | different-region crop leaves the question open |
| 4 | a page overview does not grant page-wide completeness | different-subject overview read leaves the page partial |
| 5 | a weak/quarantined reading stays visible and unresolved | subject + question unresolved |
| 6 | an unrelated valid observation cannot close a question | question stays open |
| 7 | a source-mismatched observation never closes a question | **regression, fail-closed** |
| 8 | an unresolved relationship stays unresolved | `relationship_unresolved` stays open |
| 9 | coverage is reconstructed consistently after restart | ledger + content fingerprint identical on a fresh connection |
| 10 | `engineering_complete()` needs every mandatory question addressed | `False` while open, `True` only when genuinely addressed |

The transport-level `resolved_question` flag remains non-authoritative; coverage is
derived from canonical evidence.

**LIMITATIONS.** The engine can only account for subjects it *observes*: a page that
is wholly unreadable and about which nothing specific is known is bounded by the broad
page-readability requirement, not by invented per-region questions. Human-review
requirements are preserved (a question is never auto-confirmed).

---

## E. Localized evidence and A1 reconciliation verification

**VERIFIED through the harness.** `raster_only_overview_then_localized` and
`conflicting_overview_and_crop` re-exercise A1 end-to-end on synthetic PDFs:

- a weak overview reading of small text is quarantined and leaves the question open;
- a genuine localized crop of the same claim is trusted and resolves the subject (the
  stronger acquisition is never discarded);
- a crop that *contradicts* the overview leaves the contradiction visible and the
  question open (never resolved by recency/confidence);
- a whole-page crop is flagged as not localized;
- a reading outside its crop, or from a mismatched source, is refused.

Existing A1 regressions (`tests/test_phase9_evidence_identity.py`, 17) and localized
tests (`test_phase9_localized_inspection.py`, 11; `test_phase9_localized_escalation.py`,
3) continue to pass.

---

## F. A2 request identity and recovery verification

**VERIFIED.** The source-content-bound request fingerprint and durable reuse are
covered by `tests/test_phase9_provider_identity.py` (7) and, through the harness, by
`dev_runtime_amplification`: the first DEV pass dispatches the one necessary region
and materializes the result; the second pass dispatches **zero** (the committed
durable result is reused), with `live_requests=0` and `provider_live=False`. A changed
source or provider generation fails closed (provider-identity regressions); cancelled
runs remain terminal (lifecycle regressions). The documented mutable-snapshot fallback
is not reachable from the V2 DEV/live path (a source digest is supplied at every
production call site).

---

## G. Specialist evidence reuse and follow-up results

**VERIFIED.** Shared-evidence reuse and the follow-up-necessity policy are unchanged
and continue to pass. The deterministic native path makes **0** provider requests; a
page that is already inspected is not re-authorized; the harness measures necessary vs
unnecessary follow-ups per case.

---

## H. Synthetic workload amplification results

**VERIFIED (offline).** The DEV-runtime harness pass admits exactly the necessary
inspection(s) and refuses to re-dispatch an identical, already-committed inspection
(second pass 0 requests). The existing amplification controls (follow-up V3,
`prior_region_keys`, the planning circuit breaker, one-crop-per-region escalation
bound) are unchanged and their suites pass. No arbitrary per-page or monetary ceiling
is imposed as an engineering-completeness rule.

---

## I. Independent adversarial review findings and corrections

Three independent, fresh-context adversarial reviews were run (per-question
coverage; A1/A2 identity, geometry and recovery; ground-truth harness quality). Each
was asked to falsify the change and to report severity/evidence; confirmed defects
were fixed and re-reviewed by running the affected suites. **This is an engineer's
report; it is not independent certification.**

| # | Finding (severity) | Disposition |
|---|---|---|
| C1 | `subject_coverage`/`question_coverage` subject anchor was row-order dependent; a trusted read of the same text at a *different* coordinate could report a weak subject/question resolved (Med/High) | **Fixed.** Resolution is now coordinate-aware: a weak reading is resolved only by a trusted, source-bound read *at the same coordinate*; the ledger mirrors the derivation. Regression: `test_subject_resolution_is_not_row_order_dependent`. |
| C2 | `QuestionCoverageLedger.complete`/`addressed_but_open` did not match their documented contract (Med) | **Fixed.** Renamed to `resolved_but_open` with an accurate contract and docstring; `complete` = no unresolved mandatory *and* no question whose own evidence addresses it. Exercised by `test_ledger_flags_a_question_its_evidence_actually_addresses`. |
| C3 | A source-mismatched (stale) *trusted* duplicate of an already-resolved subject raised a spurious open question (Med) | **Fixed.** `derive_questions` now suppresses any observation failing source binding when a trusted, source-bound same-subject sibling exists. Regression: `test_stale_trusted_duplicate_does_not_keep_a_resolved_subject_open`. |
| C4 | Localized containment failed open at the materialization boundary when crop geometry was absent (Med) | **Fixed.** A localized acquisition with no crop geometry is refused; the ledger additionally rejects a whole-page-as-localized crop. (Whole-page crops are also downgraded by the DEV renderer.) |
| C5 | `observation_source_bound` crashed on a non-mapping acquisition instead of failing closed (Low) | **Fixed.** A present-but-malformed acquisition fails closed; a genuinely absent acquisition (legacy) is unchanged. |
| C6 | `AcquisitionIdentity.is_complete` docstring claimed the image was required; `reconcile.upgraded` docstring implied arrival order (Low/Info) | **Fixed** (docstrings corrected to the actual, safe semantics). |
| C7 | Low-trust question identity was coordinate-insensitive, so two weak readings of the same text at different locations collapsed to one question (Info) | **Fixed.** The question identity now includes the rounded source coordinate; distinct locations are distinct questions, and same-coordinate acquisitions still de-duplicate. |
| C8 | Harness "duplicate-inspection suppression" was tautological (the second pass had no necessary region) (Med) | **Fixed.** The harness now simulates the A2 crash window (committed durable result, canonical row deleted) and asserts `second_necessary_follow_ups >= 1`, `second_provider_requests == 0`, `second_reused_durable >= 1`. |
| C9 | Harness `discrepancy_cases` over-counted and aggregate provider-request naming was ambiguous; several scenarios were unasserted; some assertions were vacuous (Low/Med) | **Fixed.** Correct counts/names; assertions added for the multi-crop, rotation and unreadable scenarios; vacuous assertions replaced with checks. |
| C10 | Materialization scenarios inject the validation status rather than running the shipped validator; the collection-wide source digest re-invalidates unchanged pages (Info) | **Documented** as explicit limitations (the shipped validator is exercised end-to-end in the DEV-runtime scenario; the digest behaviour is fail-safe). |

Each confirmed defect was fixed with a regression (or a documented limitation where
the behaviour is deliberately fail-safe), and the affected suites plus the full
Python suite were re-run green.

---

## J. Regression results

**VERIFIED (this repository state):**

| Suite | Command | Result |
|---|---|---|
| Python engine | `python -m pytest tests -q` | **1347 passed, 6 skipped, 0 failed** |
| Rust shell | `cargo test` (mingw) | **104 passed, 0 failed, 1 ignored** |
| TypeScript | `npm run typecheck` | clean |
| Layout contract | `npm run test:layout` | **27/27 passed** |
| Ground-truth harness | `python -m tools.phase9_ground_truth` | TP=2, FP=0, FN=0; 0 live calls |
| Frozen-artifact guard | `tests/test_phase5i_frozen_artifacts.py` | passes (no frozen artifact changed) |

23 tests were added (13 per-question coverage + 10 ground-truth).

---

## K. Git commits and verified remote synchronization

**PROVEN.**

- Authoritative repository (from `git rev-parse --show-toplevel`):
  `…/Yfirferð teikninga númera sniða` (the `…sníða` sibling is stale and unused).
- Starting revision `60ccf02` (`HEAD == origin/master`, clean tree).
- Implementation commit **`3c56674`** — `feat(v2): Phase 9 completion — synthetic
  engineering ground-truth harness & per-question coverage` (16 files, +2660/−30).
- Pushed `60ccf02..3c56674  master -> master`; verified
  `HEAD == origin/master == 3c56674ef4c805122794ed497728110360b6c87c` and a clean,
  fully-synchronized `master`.
- Only intended files were staged (no `git add -A`). Committed content is synthetic
  (`phase9-ground-truth.json` has `"synthetic": true, "confidential": false`); no
  drawings, runtime databases, credentials or proprietary branding assets.

---

## L. Updated proposed live DeepSeek qualification manifest

`snapshots/phase9/deepseek-qualification-manifest.json` remains a **proposal** that
authorizes nothing. It is updated so the eventual live run can be compared against the
offline ground-truth baseline measured here. **No live call was made in this phase.**

---

## M. Remaining limitations and known engineering-analysis gaps

- **No live DeepSeek qualification.** Deliberately not executed (not authorized by the
  Phase 9 instruction). Only the manifest is prepared. Mock accuracy does not predict
  real-model accuracy.
- **Only native discrepancies are detectable** by the deterministic comparison; a
  conflict existing only in scanned pixels stays an honest unresolved question.
- **Unobserved subjects cannot be accounted for.** The engine accounts for the
  questions it can derive; it does not invent per-region questions for a page about
  which nothing specific is known.
- **The localized regime is `region`** (frozen-artifact gate unchanged).
- **Escalation is opt-in** and not enabled by default.

---

## N. Final verdict

Both named gaps are completed and verified: a dedicated synthetic engineering
ground-truth harness (§B/C) and explicit, fail-closed per-question coverage accounting
(§D), with A1/A2 re-verified through the harness (§E/F) and no live provider call. Three
independent adversarial reviews were run and every confirmed defect was fixed with a
regression (§I); the full Python, Rust and desktop suites are green (§J). The only
unfinished item is the live DeepSeek qualification, which the Phase 9 instruction
explicitly did **not** authorize — Phase 9 delivers the prepared manifest, not the
execution (§L).

**PHASE 9 ACCEPTED — READY FOR LIVE ENGINEERING QUALIFICATION**
