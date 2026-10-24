# PHASE41 - Stage 4B-2: ordinary V1 reuse of the type-level comparison

**Date:** 2026-10-24
**Status:** implemented in source, verified on synthetic fixtures; **feature
defaults OFF and is not wired to the installed application**.
**Classification:** `STAGE 4B-2 IMPLEMENTATION PASSED - READY FOR INDEPENDENT REVIEW`
(subject to the limitations and non-claims in section 18; this is not an
independent review and not a release claim).

---

## 1. Authorization and scope

The Project Owner authorized Stage 4B-2: determine and, if the mandatory safety
gates pass, implement the smallest reliable integration by which ordinary V1
analysis can consume the **existing** deterministic, type-level cross-drawing
comparison capability.

Explicitly forbidden and **not** created:

- a new dimension parser;
- a new geometry library;
- a second relationship graph;
- a new comparison engine;
- a second finding storage pipeline;
- an AI-agent framework;
- new cloud/provider dependencies;
- a parallel OCR workflow.

This record is implementation evidence. It is not an independent adversarial
review, not human certification and not a release gate.

## 2. Verified baseline and pre-edit checkpoint

- Authoritative repository:
  `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
- Branch: `review/stage3-source-freeze-2026-10-23`
- Baseline HEAD: `ff59341596d93c3082a321f27f064c49d3815b62`
- Baseline worktree: clean (no modified or untracked source files) before the
  first edit.
- PHASE40 record SHA-256:
  `1BFE1B0E8702E325D0D7E1C6EB3A4AC11731A3B4A5AA7CFD169DB2D6AAEBB791`
- Recovery checkpoint:
  `C:\Users\goe\Build\recovery\teikningayfirferd-pre-stage4b2-2026-10-24T012809Z`
  - `repo-head.bundle`: all refs; `git bundle verify` succeeded.
  - `working-tree-source.zip`: `_stage/` prefix, 634 files.
  - `MANIFEST.sha256`: per-file hashes, verified with zero mismatches.
  - `CHECKPOINT.txt`: baseline SHA, hashes, counts.
  - Bundle SHA-256 `6B7FD1552EA69764B4BF017CFF313C4D629A7E7195A325BF6A01FD628E0ED80A`;
    source zip SHA-256 `798EBE93D427026433C268682C79E03146758196A68FE106EBE5C53EFB1868BB`.
- Production databases, installed applications and existing recovery archives
  were not accessed or modified. No migration was run.

## 3. Real-module inspection before implementation

Inspected and exercised (not merely read): `tagged_dimensions.py`
(`dimension_chains`, `EDGE_SHARED_ELEMENT_MARK`, `PROPERTY_WIDTH/DEPTH`,
`ELEMENT_TYPE_COLUMN`, `UNIT_BASIS_PRINTED_MM`), `cross_drawing.py`
(`build_cross_drawing_graph`, `resolved_page_pairs`), `skill_dimension.py`
(`_tagged_chain_dimensions`, `compare_dimension_pairs`, `dimension_subject`,
`build_dimension_candidate`), `visual_comparison.py` (`compare_observations`),
`visual_store.py` (`record_comparison_once`, `upsert_visual_finding`),
`specialist_planning.py` (V2 deterministic comparison and durable record shape),
`v2_comparison.py`, `detection.py`, `indexing.py`, `review_contract.py`,
`report_pdf.py`, `analysis_coverage.py`, and the existing tagged-chain tests.

The real synthetic fixtures use the **production** extract/index/reconcile path.
No comparison result is injected into storage.

## 4. Gate A - independent type-level correspondence (PASS)

**Established correspondence key**

```
(normalized explicitly printed element mark,
 normalized declared property,
 measurement direction)
```

The compared value is not part of the key. No pair is admitted because two values
happen to be equal.

**Admission requirements (all present)**

1. A persisted `shared_element_mark` relationship edge between the pages, whose
   evidence names the same mark and property. A drawing-reference edge alone is
   insufficient.
2. Both sides are persisted native tagged chains
   (`DIM_BASIS_NATIVE_TAGGED_CHAIN`), `validation_status=validated`.
3. Both sides carry `element_type=column` and an explicit
   `COLUMN TYPE <mark>` type-level identifier (the mark is printed on each
   drawing independently).
4. `matching_basis` contains `explicit_element_mark`.
5. An explicit printed-millimetre unit basis.
6. Property/direction is `cross_section_width`/horizontal or
   `cross_section_depth`/vertical.
7. The subject/direction pair has observations on both pages.

The persisted chains are already the accepted output of the V1 geometric
extractor (leader + closed footprint + dual-axis segments + printed column note),
so this adapter adds no parsing or geometry.

**Result:** Gate A passes. The capability is genuinely type-level; it is not
physical-instance correspondence.

## 5. Gate B - revision, project and current-source consistency (PASS with a conservative contract)

The native dimension adapter does not populate `revision_context`. V1 therefore
uses the existing title-block identity fields and run evidence, and refuses
rather than inventing or equating values.

For a pair to be admitted, **both** pages must have:

- a non-conflicting drawing identity (`agreement` not disagree/ambiguous/conflict);
- exactly one explicit normalized issue/revision from `issue`/`revision`
  title-block fields plus `drawing_identities.revision_issue`, and the two pages'
  values must be equal;
- exactly one explicit normalized `project_number`, and the two pages' values
  must be equal;
- current source evidence: `pages.sha256 == run_files.sha256`,
  `page_uid == content-derived id(sha256, run_pages.page_index)` and
  `pages.extraction_status=extracted`.

Defined handling:

| Case | Result |
|---|---|
| Explicit equal revisions and projects | admitted |
| Missing revision/project on either side | refused (`revision_missing` / `project_missing`) |
| Multiple/conflicting revision values on a page | refused (`revision_ambiguous`) |
| Different revisions (including two different sheets) | refused (`revision_mismatch`) |
| Multiple project values | refused (`project_ambiguous`) |
| Different projects | refused (`project_mismatch`) |
| Changed/invalidated source | refused (`source_content_mismatch`) |
| Historical pass | not read: every query is run-scoped and current-source gated |
| Unrelated drawing collection | no shared-mark edge, so no pair |

No new schema field was introduced. A refusal is persisted as a
`not_comparable` comparison record with reason `refused:<reason>`, produces no
finding, and marks engineering coverage partial.

**Conservative limitation:** two different sheets with different issue/revision
codes are refused even if they might be comparable as a set. Safe refusal is
preferred over a false comparison.

## 6. Gate C - integration and execution (PASS)

- **Exact integration point:** `DetectionController.detect`, after
  `_build_context`, when V1 indexing has `index_run_meta.status=completed` and
  reconciliation has written `shared_element_mark` edges. If the index is not
  complete, the comparison is deferred and no partial graph is compared.
- **No unrelated V2 visual job:** the module calls the existing comparator and
  candidate builder directly. It does not import or invoke the V2 orchestrator,
  visual controller, planner or provider adapter.
- **Cache/checkpoint/run-pass validity:** comparison reads only persisted
  current-run evidence. It writes a new deterministic visual-run container and
  existing comparison/finding rows. Index and detection checkpoints are
  untouched. A repeated detection pass is idempotent.
- **Duplicate handling with V2:** comparison rows use the existing durable
  comparison identity (`comparison_key`); findings use the existing
  `(run_id, fingerprint)` key. A V2 comparison of the same native pair yields the
  same fingerprint and key; the review projection shows one logical comparison.
- **Bounded work:** only subjects with an existing `shared_element_mark` edge
  enter the comparator. No all-drawings/all-pairs fan-out; no re-extraction.
- **Incomplete work:** a deferred/failed comparison or any refused candidate pair
  keeps `engineering_rules=partial` and `overall_status=partially_analyzed`. The
  UI/contract cannot present a deferred comparison as a successful check.

## 7. Existing modules reused

| Concern | Existing owner reused |
|---|---|
| Native chain value adapter | `skill_dimension.native_tagged_dimension_observations` (thin public wrapper over `_tagged_chain_dimensions`) |
| Subject key | `skill_dimension.dimension_subject` |
| Deterministic comparison | `skill_dimension.compare_dimension_pairs` / `compare_observations` |
| Tolerance/unit compatibility | existing comparator |
| Advisory candidate text/semantics | `skill_dimension.build_dimension_candidate` |
| Relationship graph/edges | `cross_drawing.build_cross_drawing_graph` |
| Comparison persistence | `visual_store.VisualStore.record_comparison_once` |
| Finding persistence/review | `visual_store.VisualStore.upsert_visual_finding` |
| Review projection | `review_contract.py` (additive `origin` and native projection) |
| Report projection | `report_pdf.py` (provenance label and findings-count split) |
| Coverage | `analysis_coverage.build_coverage_summary` (additive reportable-findings input) |

No separate comparator exists. `native_dimension_comparison.py` is an
orchestration/gate adapter only.

## 8. Activation control

`Config.native_dimension_comparison_enabled` (default `False`) is the only
control. The Tauri bridge and installed analysis do not set it. There is no
environment-variable override. Development/tests must pass it explicitly.

Consequence: installed 0.7.8/0.7.9 users start no new comparison workload. A
later authorized activation stage would need an explicit UI/development surface.

## 9. Results contract (implemented)

| Result | Persisted | Operator-facing |
|---|---|---|
| Comparable and equal | `comparable_equal` / `equal_comparable` | No mismatch finding; counted as a completed comparison |
| Comparable and different | `comparable_different` / `different_comparable` | Existing `conflicting_dimension` advisory candidate, severity `inquiry`, one per property/direction |
| Incompatible | `not_comparable` | No finding |
| Refused revision/project/source | `not_comparable`, `refused:<reason>` | No finding; refusal note; partial coverage |
| Unrelated | no row | Not eligible; never "compared, no issue" |

Candidate payload includes: both drawing identifiers; both source evidence
anchors (page, `pdf_x`/`pdf_y`, printed and normalized values, unit, unit basis,
datum, validation status, evidence geometry); shared type-level mark; property and
direction; delta; comparison method and compatibility state; source/target
revision and project; matching basis; and explicit `scope=type_level`.

Title: `Mögulegt ósamræmi í málsetningu milli teikninga (gerðarstig)`.
Uncertainty explicitly states: type-level, not a physical instance, not a design
defect, requires engineering review.

The candidate is not written to the Phase 3 `findings` table. R-C1 remains
`deferred_visual` and emits no finding. The candidate uses the established
`visual_findings` admission/human-review path.

## 10. Persistence, provenance and evidence anchors

- V1 container phase: `v1_native_dimension_comparison`.
- Comparison kind: `v1_native_dimension_consistency`.
- Container id includes the index digest, the revision/project/source context
  and an admitted-input digest; changed input creates a new container. Old
  unreconfirmed findings are shown stale by the review contract. A stored event
  whose index digest or integration version no longer matches is projected as
  `stale_index`/`stale_version` and its findings are stale.
- Finding origin: `native_dimension_comparison` (provider findings keep
  `visual_discovery`).
- `CONTRACT_VERSION` 1.8.0 -> 1.9.0; `REPORT_VERSION` 1.1.0 -> 1.2.0.
- No schema change. Existing tables/columns are used. The frozen Phase-5H
  `constants.py` remains byte-identical; Stage 4B-2's phase/kind/status
  vocabulary lives in `native_dimension_comparison.py`.
- Review contract exposes `native_dimension_comparison` status/counts,
  `native_dimension_comparison_run_ids`, native/provider finding counts, and the
  refusal note.
- Report labels a native finding as a mechanical V1 type-level comparison, not
  AI; the AI/model finding count excludes it.

## 11. Synthetic end-to-end evidence

Main fixture: independent two-page PDFs, printed column note `Steyptar súlur S1
til S11...`, explicit `S2`, dashed closed footprint + leader + dual-axis
dimensions (`750 / 500 / 750` or `750 / 550 / 750`), title-block number, project
`77031`, issue `A`, printed millimetre declaration.

Production path: `ProcessingController.start_run` -> `IndexingController.index_run`
(reconcile writes `shared_element_mark`) -> `DetectionController.detect`.

Observed on the mismatch case:

- 2 candidate subjects (`cross_section_width` horizontal, `cross_section_depth`
  vertical), 2 admitted, 0 refused;
- 2 persisted `comparable_different` records;
- 2 advisory findings, severity `inquiry`, category `conflicting_dimension`;
- 0 Phase 3 findings; R-C1 stays `deferred_visual`;
- both findings carry both drawing identifiers, both anchors, 500/550 mm,
  revision `A`/`A`, project `77031`/`77031`, `scope=type_level`;
- contract counts: `visual=2`, `native_dimension_comparison_findings=2`,
  `provider_visual_findings=0`, `comparisons=2`;
- report AI findings count 0; native limitation present;
- a real management PDF (4 pages) and detailed PDF (7 pages) were generated with
  `scope=all`, each including the 2 native findings and 0 evidence images
  (`included_findings=2`).

Agreement case (500/500): 2 `comparable_equal` records, 0 findings, coverage
`analyzed_with_no_reportable_findings`.

## 12. Required regression matrix

| # | Case | Evidence |
|---|---|---|
| 1 | Same marked type, same dimension | agreement test; 2 equal records, 0 findings |
| 2 | Same marked type, different dimension | mismatch test; 2 advisory candidates, type-level payload |
| 3 | Different marks | no shared edge, no pair, no finding |
| 4 | Same mark, different measurement direction | direct comparator contract test: no pair |
| 5 | Different property | direct comparator contract test: no pair |
| 6 | Type-level mark repeated across instances | 4 chains, still 2 findings, `scope=type_level` |
| 7 | Missing mark / unsupported binding | no admitted chain, no comparison |
| 8 | Missing units | quarantined page, no shared edge, no comparison |
| 9 | Missing/different/ambiguous revision | explicit refusal, no finding, partial coverage |
| 10 | Unrelated pages | shared-mark edges deleted; no comparison |
| 11 | Invalidated source | content-derived page id mismatch; `source_content_mismatch` refusal |
| 12 | Duplicate observations / second pass | no duplicate rows; `findings_refreshed=2` |
| 12b | Revision changes after a finding | new container; old findings stale; explicit refusal; partial coverage |
| 12c | Index digest changes after a comparison | packed comparison marked `stale_index`; all native findings stale; no current check |
| 13 | V2 after V1 | identical fingerprints; review projection count unchanged |
| 14 | R-C1 remains deferred | no Phase 3 finding; evaluation outcome `deferred_visual` |
| 15 | V1 without the capability | no container/rows/events/findings; historical coverage |

The full test is
`bim_review_engine/tests/test_stage4b2_native_dimension_comparison.py` (21 tests,
including the synthetic performance bound and the report/contract projection).

## 13. V1/V2 duplicate handling

On the same fixture, the V1 candidate fingerprints equal the V2
`execution.candidates` fingerprints. After `persist_dimension_comparisons`, the
durable comparison rows may carry both provenance kinds, but the
`review_contract` comparison projection collapses identical `comparison_key`
values to one operator-facing comparison. Findings remain one row per
`(run_id, fingerprint)`. A later pass refreshes the same finding; it does not
create a duplicate.

## 14. Coverage, version and cache behavior

- Coverage consumes `additional_reportable_findings` (current-pass advisory
  candidates) and distinguishes them from Phase 3 findings.
- Refusal/deferral sets `engineering_rules=partial` and
  `overall_status=partially_analyzed`; the limitation text says the absence of
  findings is not evidence of a clean drawing.
- Equal comparisons do not become findings but are counted as performed
  comparisons.
- No cache was added. The container input digest prevents stale comparison
  containers from being reused after evidence changes.
- Versions: `NATIVE_DIMENSION_COMPARISON_VERSION=1.0.0`,
  `CONTRACT_VERSION=1.9.0`, `REPORT_VERSION=1.2.0`; no schema,
  `INDEX_RULE_VERSION`, `RULE_SET_VERSION` or `COVERAGE_VERSION` change.

## 15. Measured performance (synthetic)

Collection: the same independent 2-page fixture; 5 fresh runs, one process.

| Metric | Median |
|---|---:|
| Detection without feature | 4.5 ms |
| Detection with feature | 43.7 ms |
| Incremental detection | 39.2 ms |
| Comparison module (`duration_ms`) | 31.9 ms |
| Traced peak memory | ~0.2 MB |

Counts on the measured run: 2 pairs considered, 2 admitted, 0 refused, 0 equal,
2 different, 2 advisory candidates. **Do not extrapolate** these numbers to the
real 44- or 116-drawing collections. Tracemalloc does not capture every native
allocator, so memory is a lower-bound observation only.

## 16. Commands and results

```powershell
cd bim_review_engine
python -m pytest tests\test_stage4b2_native_dimension_comparison.py -q
# 21 passed

python -m pytest tests\test_tagged_dimension_chains.py tests\test_rules_phase3.py `
  tests\test_detection.py tests\test_phase4e4_contracts.py `
  tests\test_phase5c_bridge_review.py tests\test_phase5c_review.py `
  tests\test_review_inventory.py tests\test_phase4c1_comparison.py `
  tests\test_v2_comparison_pipeline.py tests\test_v2_native_level_comparison.py `
  tests\test_phase5d_report.py tests\test_reporting.py `
  tests\test_report_export_honesty.py -q
# 163 passed
```

Final results:

```text
Python engine (full): 2095 passed, 12 skipped in 722.96s
Stage 4B-2 file:      21 passed
Related focused set:  163 passed
Bridge/review/detect: 79 passed, 1 skipped
Desktop:              typecheck PASS; layout 99/99 PASS;
                      analysis 5 states PASS; analysis copy 11/20 PASS
Rust shell:           157 passed, 1 ignored (no Rust source changed by 4B-2)
Packaging contracts:  workspace paths PASS; release publish PASS (1 host skip);
                      qualification PASS (1 host skip); toolchain PASS
```

The first full-suite attempt exposed three *stale test expectations*, not runtime
defects: a frozen Phase-5H artifact manifest pinned `constants.py`, the P1 test
pinned review-contract 1.8.0, and a Phase-3 import guard saw the word
`specialist_planning` in a docstring. The new constant vocabulary was moved into
`native_dimension_comparison.py` (leaving the frozen `constants.py`
byte-identical), the current contract-version assertion was updated to 1.9.0, and
the docstring reference was removed. The final full suite above is clean. No
provider/cloud call, OCR runtime, installer build or installed GUI run was
performed for this record.

## 17. Changed files

Production:

- `bim_review_engine/bim_engine/native_dimension_comparison.py` (new adapter)
- `bim_review_engine/bim_engine/config.py` (default-OFF flag)
- `bim_review_engine/bim_engine/detection.py` (integration + truthful coverage)
- `bim_review_engine/bim_engine/skill_dimension.py` (public adapter wrapper)
- `bim_review_engine/bim_engine/analysis_coverage.py` (additive reportable findings)
- `bim_review_engine/bim_engine/review_contract.py` (origin/projection/staleness)
- `bim_review_engine/bim_engine/report_pdf.py` (provenance label, counts, limitation)
- `desktop/bridge/bim_bridge.py` (pass-through comparison status in the detect step;
  the flag is still not set by the bridge)

Tests:

- `bim_review_engine/tests/test_stage4b2_native_dimension_comparison.py` (new)
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` (current review-contract
  version expectation 1.8.0 -> 1.9.0; the additivity test itself is unchanged)

Documentation:

- `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `README.md`, `AGENTS.md`,
  this record.

No schema migration, Rust, desktop TypeScript, installer, build script, OCR or
provider file changed.

## 18. Remaining limitations and engineering uncertainties

- Type-level only. It does not prove that two observations refer to the same
  physical column/instance.
- Only the explicit column cross-section family (width/depth) is admitted.
- Requires explicit equal issue/revision and project number on both pages; a real
  set that omits either is conservatively refused.
- No OCR, provider, live-model, installed-GUI, real 44/116-drawing accuracy or
  release claim.
- The V1 comparison is not exposed in installed analysis; activation is a later
  authorized decision.
- The report's mechanical/native label and the review-contract `origin` are
  additive; no independent adversarial review has accepted their semantics yet.
- A V1 pass can refresh a finding row previously written by a V2 pass (the store
  keeps one `(run_id, fingerprint)` row and the latest producer's machine text).
  This avoids operator-facing duplicates; it is recorded as a known provenance
  behavior.
- Synthetic timings do not characterize large collections.

## 19. Final verification and classification

**PROVEN**

- The existing comparator and candidate builder run end-to-end on real synthetic
  PDFs through extraction, indexing, reconciliation, detection, persistence,
  review contract and report data.
- Equal and different outcomes are distinct; only a different outcome becomes an
  advisory candidate.
- Revision/project/source gates fail closed; no such pair produces a finding.
- Repeated passes and a later V2 pass do not duplicate the operator-facing issue.
- The feature flag OFF preserves V1 behavior.

**IMPLEMENTED**

- `native_dimension_comparison.py` integration adapter and the listed additive
  contract/report/coverage changes.

**VERIFIED**

- 21 new Stage 4B-2 tests; 162 related existing tests; full-suite results below.

**NOT VERIFIED**

- Independent adversarial acceptance, human certification, installed GUI,
  provider/OCR, real drawing collections, release/installer.

**IMPLEMENTATION COMMIT**

`e4a122dfb9af4b8d79777ac9bdbee969d0913cd9` — bounded local commit, **not pushed
and not tagged**.

**CLASSIFICATION**

`STAGE 4B-2 IMPLEMENTATION PASSED - READY FOR INDEPENDENT REVIEW`

---

## 20. Additive correction - Stage 4B-2R (2026-10-24)

This historical record is preserved. A separate adversarial acceptance review of
`e4a122df…` found D1-D6. The project owner authorized only the bounded Stage
4B-2R remediation; the record is
`PHASE42_STAGE4B2R_CROSS_PRODUCER_REMEDIATION_2026-10-24.md`.

Corrections to statements above:

- Section 6's "no all-drawings/all-pairs fan-out" was incomplete. Shared-mark
  reconciliation creates `P(P-1)/2` page-pair edges for a mark on P pages
  (O(P²)). Stage 4B-2R bounds the comparison/finding work per subject to O(P)
  with a deterministic anchor page and retains all distinct observations; graph
  enumeration itself remains O(P²).
- Section 10/13's "one durable comparison / same fingerprint" remains true, but
  the previous store let the latest producer overwrite the other producer's
  machine interpretation. Stage 4B-2R preserves producer variants and projects
  canonical fields deterministically. V2 deterministic findings are no longer
  counted as provider/visual findings.
- Section 5's revision/project gate now also refuses placeholders and
  unparseable values, and requires a current `index_run_meta.rule_version`.
- The documented bridge status field was actually absent from the `detect` step;
  Stage 4B-2R transports it from `DetectionOutcome` and removes the nonexistent
  read from `index`.
- `NATIVE_DIMENSION_COMPARISON_VERSION` is now 1.1.0, `CONTRACT_VERSION` 1.10.0,
  `REPORT_VERSION` 1.3.0 and `V2_FINDING_MATERIALIZATION_VERSION` 1.1.0.
- Section 18's known provenance behavior is superseded by the D1 remediation;
  the remaining limitations are listed in PHASE42.
