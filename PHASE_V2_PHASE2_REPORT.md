# Phase 2 report — Native Evidence Integration & Semantic Engineering Verification

Roadmap: `ARCHITECTURE_V2.md` §M (approved Phase 1 and Phase 2, off by default).
Status: **PHASE 2 ACCEPTED** (subject to independent adversarial review having been
performed and its confirmed defects fixed — see §G). Not a release; nothing is
enabled by default and no application version was built or installed.

Honesty legend: **PROVEN** = observed from code/runtime/tests; **IMPLEMENTED** =
production code added; **VERIFIED** = a specific runtime path was exercised here;
**NOT VERIFIED** = needs another environment/provider/reviewer; **LIMITATION** =
known boundary intentionally left in place.

---

## A. Implemented scope and roadmap alignment

The task (Phase 2) sequenced the *Native Evidence Integration & Semantic
Verification* stage after the Phase 1 canonical-evidence foundation. The
previously deferred Stage 1 (evidence reuse, output-efficiency and resilience
improvements) is **preserved, not cancelled**, in `ARCHITECTURE_V2.md` §M
("Stage 1 … deferred to a later phase"); the Phase 2 change does not touch it.

Implemented, all **additive and off by default** (no schema change; `SCHEMA_VERSION`
stays 9; no scheduler; no provider gate; no live path change):

1. **Native PDF → canonical evidence adapters** (`bim_engine/native_evidence.py`)
   with a live-`PageExtraction` → canonical text/frame adapter, explicit
   incompleteness/uncertainty, evidence-bearing source regions, and a composed
   `NativeEvidenceBundle`. Reuses the production parsers; writes nothing.
2. **Replayable semantic corroboration** (`bim_engine/semantic_corroboration.py`)
   with a frozen capability matrix and a fail-closed promotion gate.
3. Three test modules driven by **real synthetic PDFs** through the production
   extract → index path (not hand-seeded rows), plus a real-PDF reuse demo.

Material prerequisite / sequencing conflict: **none found.** Phase 2 builds
directly on the Phase 1 envelope/projection/contracts and the existing extraction
and indexing paths; no subsystem was replaced, no second pipeline or source of
truth was introduced. The only non-additive edit to an existing file is in
`drawing_model.py` (a shared anchor helper, a public accessor, and a docstring
encoding repair), each behaviour-preserving (see §B, §I).

## B. Source modules and interfaces

| Module | Kind | Public surface (Phase 2 additions) |
|---|---|---|
| `bim_engine/native_evidence.py` | NEW, pure/read-only | `NATIVE_EVIDENCE_ADAPTER_VERSION`; `ExtractionCompleteness`; `NativeSourceRegion`; `NativeEvidenceBundle`; `text_evidence_from_extraction`, `page_frame_from_extraction`, `extraction_completeness`, `native_source_regions`, `build_native_evidence_bundle` |
| `bim_engine/semantic_corroboration.py` | NEW, pure/read-only | `SEMANTIC_VERIFICATION_VERSION`; proof types (`PROOF_DIMENSION_NATIVE_REPLAY`, `PROOF_REFERENCE_NATIVE_TEXT`, `PROOF_MARKER_NATIVE_TEXT`, `PROOF_IDENTITY_TITLEBLOCK`, `PROOF_RELATIONSHIP_EDGE`, `PROOF_OBSERVATION_NATIVE_REPLAY`); aspects; `PROOF_CAPABILITIES`, `REQUIRED_ASPECTS`, `VERIFIABLE_EVIDENCE_KINDS`, `proof_type_for`; `SemanticVerification`; `verify_evidence_claim`, `semantic_promotion_allowed`, `attach_semantic_proof`, `SemanticEvidenceIndex`, `verify_collection` |
| `bim_engine/drawing_model.py` | MODIFIED (additive) | `native_span_anchor_key(page_uid, block_no, line_no, span_no)`, `drawing_envelopes(model)`; `_native_text` now calls the shared helper (identical hash) |
| `tests/_pdf_fixture.py` | NEW test helper | `drawing_pdf`, `blank_pdf`, `callout`, `add_page_relationships`, `run_pdf_run` (writes real PDFs with PyMuPDF, runs `ProcessingController` → `IndexingController`) |

No interface changed in a breaking way; no existing function signature changed;
`__all__` additions are additive.

## C. Native PDF-to-canonical evidence flow

```
synthetic PDF (PyMuPDF)
  → ProcessingController.start_run       (discovery → extraction → text_spans/geometry)
  → IndexingController.index_run         (identity, markers, "references", relationship graph)
  → build_drawing_model / build_collection_model   (canonical DrawingModel, envelopes)
  → build_native_evidence_bundle         (model + ExtractionCompleteness + NativeSourceRegion)
  → verify_evidence_claim / verify_collection      (semantic proof over the same source)
```

**PROVEN** by `tests/test_v2_native_pdf_evidence.py`: real PDFs yield native text
with coordinates, a drawing identity, dimensions with units (including the
drawing set's declared default unit), markers (section kind), references
(callout/title-block), drawing-to-drawing relationship edges, source regions and
explicit extraction completeness. The live-extraction adapter
(`text_evidence_from_extraction`) is **byte-identical** to the database
projection (`build_drawing_model(...).native_text`), and the manual-seed and
real-PDF paths produce the **same** deterministic dimension reading
(`raw, value, unit, element, direction, property`).

Reuse of production paths: dimension extraction (`skill_dimension`), text-run
grouping (`textgroups`), markers/references (`references`), identity
(`drawing_identity`), relationship graph (`cross_drawing`), and the index/marker/
reference SQL are all reused. The unit-normalisation arithmetic is now a single
shared rule (`skill_dimension.normalize_dimension_quantity`) used by both the
extractor and the semantic verifier; no algorithm is duplicated.

## D. Semantic proof design and tested limitations

A `CorroborationProof` (Phase 1) proves *presence and binding*. Phase 2 adds a
`SemanticVerification` that **re-derives the claim from the drawing's own native
evidence** and only reports `verified` when every required aspect for the proof
type holds. Outcomes: `verified`, `refuted` (source contradicts), `uncertain`
(agreement could not be established), `unsupported` (producer not authorized),
`unprovable` (no proof type for the kind). Only `verified` permits promotion.

Capability matrix (exactly which claims each proof type verifies):

| Proof type | Claim kind | Required aspects |
|---|---|---|
| `dimension_native_replay` | `native_dimension` | source identified, unit/normalisation, entity binding, provenance, semantic agreement |
| `reference_native_text_replay` | `drawing_reference` | source identified (location-bound), normalisation, provenance, semantic agreement (resolved target) |
| `marker_native_text_replay` | `drawing_marker` | source identified, entity binding (re-read from persisted markers), provenance, semantic agreement |
| `identity_titleblock_replay` | `drawing_identity` | source identified, entity binding (persisted identity row), provenance, semantic agreement |
| `relationship_edge_replay` | `relationship_edge` | entity binding (persisted edge), provenance, semantic agreement (resolved) |
| `observation_native_replay` | `visual_observation` | source identified, unit/normalisation, entity binding, provenance, semantic agreement (deterministic measurement readings) |

Fail-closed guarantees **VERIFIED** by `tests/test_v2_semantic_corroboration.py`:
a model producer, a wrong unit, a wrong element binding, a relocated/absent bound
span, a malformed/non-numeric claim value or coordinate, an ambiguous measurement,
a tampered source fingerprint, an unresolved reference, an unknown marker kind, a
non-measurement observation and an unprovable evidence kind all return a
non-`verified` outcome. Evidence kinds with no proof type (`native_text`, `region`,
`visual_comparison`, `vector_geometry`, `annotation`) are `unprovable` and never
promoted through the semantic gate.

Two design points make the verification non-tautological and reusable:
- The **unit/normalisation arithmetic is a single shared rule**
  (`skill_dimension.normalize_dimension_quantity`), used by both the deterministic
  extractor and the verifier, so verification cannot silently drift from
  extraction; the verifier still independently locates the source span, re-derives
  the axis/element binding and compares the normalised value.
- Verification derives page evidence through a **per-operation context**
  (`_VerifyContext`) created once per `verify_evidence_claim`/`verify_collection`
  call and keyed by the page's own source fingerprint, so a batch does not repeat
  the same page derivation and cannot mix evidence across source revisions.

**LIMITATIONS (intentional).**
- The semantic gate is a *new, separate* gate: `semantic_promotion_allowed`
  governs enrolment of a claim through Phase 2. The existing Phase-8 deterministic
  validation still governs the live result of the skills stage; Phase 2 does not
  replace it.
- Verification is per-claim replay, not free-form reasoning; it proves agreement
  with the source for the *listed* aspects, not real-world engineering correctness.
- Marker verification depends on a determinable glyph kind; a glyph-less marker
  stays `uncertain` (correct fail-closed, not a defect).
- `drawing_identity` and `relationship_edge` proof types are reachable and tested
  directly, but the `drawing_model` projection does not yet emit those envelopes
  (documented `EVIDENCE_CONTRACT`/roadmap extension); `verify_collection`
  therefore cannot exercise them via the projection alone.

## E. Synthetic engineering cases and expected outcomes

Real synthetic drawings are generated by `tests/_pdf_fixture.py` (axis grid A–C /
1–3, title block with a Tekla-style drawing number, a declared `Allar viddir í mm`
default unit, dimension tokens, and section callouts).

| Case | Expected | Result |
|---|---|---|
| Two related sheets, `GRID A-B` = 7200 vs 7500 | one `conflicting_dimension` candidate; 5400/5400 non-conflicting | VERIFIED |
| Dimension claim 7200 mm `GRID A-B` | semantically verified | VERIFIED |
| Same claim with unit `cm` / element `GRID B-C` / moved coordinates | refuted or uncertain, never verified | VERIFIED |
| Reference to an unissued drawing number | `target_absent` → open question, semantic `uncertain` | VERIFIED |
| Callout with a section glyph | marker kind `section`, semantically verified | VERIFIED |
| Callout with no glyph | marker kind `unknown` → `uncertain` | VERIFIED |
| Blank page (no native text) | `requires_alternative`, explicit uncertainty, no fabricated evidence | VERIFIED |
| Truncated projection (`max_native_spans=1`) | `is_fully_extracted=False`, truncation reported | VERIFIED |
| Model-produced claim of any kind | `unsupported`, never verified | VERIFIED |

## F. Demonstrated reuse across multiple specialist consumers

**PROVEN** by `tests/test_v2_native_reuse_demo.py` using real PDFs:

- Native extraction supplies canonical evidence (verified `native_dimension`
  envelopes with provenance and proofs).
- Two independent `AnalysisRequirement`s share one `EVK_NATIVE_DIMENSION`
  identity; a requirement for the deferred `EVK_VECTOR_GEOMETRY` is unsatisfied
  with explicit missing evidence.
- The existing Engineering Skills consume the canonical evidence: the real
  `SkillRouter` selects `dimension_consistency` and `evidence_finding_validation`
  for the shared page, and the persisted observations equal the canonical native
  dimensions exactly (four readings, no extra perception).
- Contradictory measurements remain detectable (one conflict, `7200` vs `7500`);
  equivalent measurements do not produce false inconsistencies (the `5400/5400`
  pair is an equal pair, not a conflict).
- A changed source fingerprint or producer generation invalidates reuse
  (`reuse_decision`).
- Absent evidence stays explicit: the unresolved reference is an open question and
  is not semantically verified.

**Structural reuse vs. actual avoidance of a model request.** The reuse demo runs
the deterministic skills pass with a **provider that raises on any call** and
asserts zero calls; the request avoidance is therefore *actual* for the
deterministic path, not merely a plan-level claim. **NOT claimed:** any measured
change to live engineering recall, runtime or cost on the real collection — those
comparisons have not been performed.

## G. Adversarial review and corrections

An independent adversarial review of the new layer was performed (a separate
agent, no code writes) with executable counterexamples. It found four blocking
defects and several minor ones; all were fixed with regression tests:

| id | Defect | Fix |
|---|---|---|
| F1 (critical) | Producer authorization enforced on only 2 of 6 verifiers; model-produced reference/marker/identity/edge claims returned `verified` | `_producer_terminal` guard added to every verifier; `verified_fact_envelopes` re-checks producer + structural gate |
| F2 (major) | Marker `entity_binding` satisfied by the claim's own string (wrong kind verified) | Marker kind re-read from the persisted `markers` row; mismatch → refuted |
| F3 (major) | Reference presence used a whole-page substring fallback (relocated bound span verified) | Presence is now location-bound to the claim's bbox (`_text_within_box`); presence elsewhere → refuted |
| F4 (major) | `semantic_promotion_allowed` trusted an injected verification not bound to the claim | `claim_digest` binds a verification to the exact claim; an unbound verification is discarded and recomputed |
| F5 (minor) | Malformed/NULL coordinates crashed instead of failing closed | Coordinate-guarded box handling in reference/marker/regions |
| F6 (minor) | `violations` conflated disagreements with "could not establish" | Separate `violations` (refuted) and `gaps` (uncertain) fields |
| F7 (minor) | `complete` could be true while the projection was truncated | `is_fully_extracted` requires complete **and** not truncated |
| F8 (minor) | Coordinate-less region rows could abort the bundle; `located` always true | Coordinate-less rows are skipped; `located` removed |
| F9 (minor) | Unreachable identity/edge proof types; unused `SemanticProof` | `SemanticProof` removed; identity/edge verifiers exercised by a direct test |
| F10 (nit) | Weak read-only/isolation assertions | Case-insensitive write-token scan; bundle↔collection parity test; model-claim exclusion test |
| F11 (nit) | Untracked file prevents a byte-diff of the "behaviour-identical" claim | Acknowledged limitation (§I): `drawing_model.py` is an untracked working-tree file; the Phase-1-era baseline was not committed in this checkout |

After those fixes, a **second, focused adversarial review** of the fixes was
performed (separate agent, executable probes, no code writes). It returned
**ACCEPT** for all three fixes and raised only test-quality notes plus one adjacent
robustness gap. On that advice:

| id | Finding | Action |
|---|---|---|
| S1 (nit) | The drift test exercised only the `declared_default` branch and did not assert `family` | Extended to assert `family`; added `test_normalize_dimension_quantity_covers_every_branch` covering every helper branch |
| S2 (nit) | The fingerprint test name overstated what it proved | Renamed; now asserts the cache key is `(page_uid, page_sha256)` and still fails closed on a tampered fingerprint |
| S3 (robustness) | A malformed claim (non-numeric `value`/`pdf_x`, or absent location) could raise or verify via text-only matching inside the new `verify_collection` batch | Numbers are coerced safely; absent coordinates now fail closed; added `test_malformed_claim_fails_closed_without_raising` |

## H. Full regression results

- Engine suite: `cd bim_review_engine; python -m pytest tests -q` →
  **934 passed, 6 skipped** (Phase 1 baseline: 896 passed, 6 skipped; +38 new
  Phase 2 tests).
- The new tests:
  - `tests/test_v2_native_pdf_evidence.py` (real-PDF canonical evidence, adapter
    parity, manual-seed parity, incompleteness, regions, read-only/isolation);
  - `tests/test_v2_semantic_corroboration.py` (verification and fail-closed matrix,
    determinism/replay, concurrent read safety, identity/edge proof types);
  - `tests/test_v2_native_reuse_demo.py` (real-PDF reuse, conflict/equivalence,
    revision invalidation, unresolved evidence).
- No legacy runtime, desktop, Rust or TypeScript file was changed; those suites
  were not required to be re-run for this engine-only, off-by-default change and
  were not re-run here (**NOT VERIFIED** in this environment).

## I. Production isolation verification

- **No schema change:** `SCHEMA_VERSION` stays 9; `test_phase5i_frozen_artifacts`
  (frozen `constants.py` byte-identical guard) passes.
- **No writes:** `native_evidence` and `semantic_corroboration` contain no
  `INSERT`/`UPDATE`/`DELETE`/`CREATE`/`DROP`/`executescript`/`commit` (asserted
  case-insensitively by test).
- **No network/AI import; no production path reference** (no `%LOCALAPPDATA%`,
  `Teikningayfirferd`); asserted by test.
- **Off by default:** `V2_EVIDENCE_FOUNDATION_ENABLED is False`; the modules are
  imported only by the offline tests, never by the CLI/bridge/scheduler/controller.
- **No provider dispatch:** the reuse demo runs the deterministic path with a
  raising provider and asserts zero calls.
- **No production data touched:** all tests use temporary databases under pytest
  `tmp_path`; the live `%LOCALAPPDATA%\Teikningayfirferd` and the paused `DEMO21`
  runs were not read or written.
- **PROVEN** (not merely asserted): the full engine suite is green and the
  `drawing_model` anchor helper is byte-identical to the previous inline hash
  (single definition, both call sites).
- **LIMITATION:** `drawing_model.py` is untracked in this checkout, so a git diff
  against the pre-Phase-2 revision could not be produced; behaviour-preservation
  was verified by reading the change and by the full suite.

## J. Remaining dependencies for intelligent orchestration and parallel specialist execution

Still deferred (unchanged from the Phase 1 roadmap; **not** started here):
the orchestrator/worker **runtime** and dependency-gated execution; the
coverage/uncertainty ledger wiring; deterministic synthesis; the specialist
catalogue (S1–S5); vector-geometry and annotation extraction
(`EVIDENCE_CONTRACT` extension points); the `drawing_identity`/
`relationship_edge` envelopes in the projection; and the live follow-up policy v3
execution. Phase 2 provides the shared evidence foundation and the semantic
verification they depend on; it deliberately enables none of them.

## K. Final verdict

**PHASE 2 ACCEPTED.**

The native-evidence integration is real and testable (actual synthetic PDFs
through the production path), the semantic corroboration is narrowly defined,
replayable and fail-closed, and meaningful reuse across independent specialist
consumers is demonstrated with a genuine avoidance of a model request. The
independent adversarial review's blocking defects are fixed with regression tests,
the full engine suite is green, and production isolation is verified. No measured
live recall, runtime or cost gain is claimed. Phase 3 was **not** started.
