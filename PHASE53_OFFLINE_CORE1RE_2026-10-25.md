# Phase 53 — Offline Core 1R-E: final correction of stale V2 findings and OCR coverage truth

Date: 2026-10-25
Baseline: `39ae84e74a226ec72540be75c24b82b8db82ad4c` / tree
`37ee21fefae27e55b0980070ad45399a4dee7f2e`
Status: **implemented in source, unreleased, not pushed, not independently reviewed**

Implementer's classification:

**OFFLINE CORE 1R-E IMPLEMENTATION PASSED — READY FOR FINAL TARGETED VERIFICATION**

This is a self-assessment, not an independent review, human certification,
release authorization or installer.

## 1. Authorization and scope

The project owner authorized only the two confirmed derived-projection defects
from the independent Offline Core 1R-D recheck:

- **D-1** — a historical V2 canonical finding/comparison could remain current
  while its source or target page carried incompatible derived engineering
  evidence;
- **D-2** — analysis coverage counted an incompatible OCR annotation as
  currently admitted engineering evidence.

The accepted 1R-D invalidation boundary, V1/V2 fail-closed adapters, narrow page
revalidation, relationship rebuild, raw OCR reuse, accepted-review preservation
and durable resume were preserved. No new engine, comparator, finding store,
coverage subsystem, scheduler, schema, provider path, OCR model, bridge,
installer or release was added. Offline Core 2 was not started.

## 2. Pre-edit recovery checkpoint

Created before any edit (outside the repository):

- `C:\Users\goe\AppData\Local\Temp\kilo\offline-core1re-pre-edit-20261025\repo.bundle`
  SHA-256 `E5EA5A2A3FAAD3E64FA87F6E9C84042B0E0663DD52C602E8D509AD260ECA9B82`
- `…\source-tree-39ae84e.zip`
  SHA-256 `9E77477987273BED085B1E3510C098E8460FB00074B4FFC5493589A74176133B`

The baseline HEAD/tree matched exactly and the worktree was clean.

## 3. D-1 — root cause and correction

### Root cause

`review_contract._visual_findings()` decided V2 staleness from
`latest_visual_run_id`, and `_comparisons()` decided staleness only from stale V1
native comparison run ids. A canonical V2 materialization lives in a
`v2_canonical_materialization` visual run that is the latest provider run, so its
finding stayed current. The V2 comparison row had no native-run staleness rule.
Neither projection consulted the authoritative evidence-revalidation state. A
page could therefore be `stale_evidence=true` for V1 and coverage while the V2
finding remained in `counts.confirmed_current` and the PDF confirmed bucket.

A second gap followed from the same design: after revalidation the page becomes
current again, and `latest_visual_run_id` would reactivate the old V2 finding even
though no comparison had been re-produced against the revalidated evidence.

### Correction

`IndexStore.evidence_revalidation_state()` is now the single read-side state for
both revalidation and V2 dependency decisions. It records per page:

- whether any persisted chain is incompatible (and whether a usable comparison
  chain remains);
- current/stale OCR annotation counts and generations;
- the coverage-pass generation for the page;
- one derived evidence generation built only from existing durable rows.

`evidence_revalidation_pages()` is derived from this state, so the invalidation
queue and the projections cannot disagree. Chain validation now inspects every
persisted chain, not only rows that visibly lack a marker; a row carrying the
current version string with corrupt/contradictory component provenance still
fails closed.

New V2 dimension comparisons record an additive `evidence_dependencies` snapshot
inside their existing `deterministic_json` (no new table, no schema change). It
contains the dependency pages, whether the comparison is chain-dependent, and
each page's evidence generation and compatibility at production time. The
snapshot participates in the existing comparison dedupe identity, so a
comparison produced again against revalidated evidence is a genuine refresh and
cannot be silently deduped onto the old row.

`review_contract` now:

- marks a V2 comparison machine-stale when `evidence_dependencies` no longer
  matches current evidence, when a dependent page's chain is incompatible/not
  comparable, or when no dependency can be established;
- marks a V2 deterministic finding machine-stale unless its source/target pages
  are current and a current V2 comparison with the same
  page/element/property/direction signature exists (the comparison's dependency
  snapshot is the freshness authority; a review edit alone cannot refresh it);
- adds `machine_stale_reason` for operator diagnosis;
- applies the rule to findings, comparisons, `counts.confirmed_current`,
  `current_by_review_status`, the PDF confirmed/stale buckets, coverage and the
  recorded V2 analysis-mode projection.

Page scope is explicit: invalidating page A/B marks only results whose
source/target anchors include A or B; an independent C/D pair stays current.
There is no global V2 suppression, and no second source of truth.

### D-1 reproduction result

Focused test: `tests/test_offline_core1re.py::test_stale_v2_finding_and_comparison_do_not_remain_current`.

Synthetic 4-page run, two independent native chain pairs (S2: A/B, S3: C/D):

| Step | A/B V2 finding | C/D control | `confirmed_current` |
|---|---|---:|---:|
| V2 materialization + accepted review | current | current | 2 |
| A source chain admission invalidated | **stale** | current | 1 |
| A page revalidated (no new comparison) | **still stale** | current | 1 |
| Fresh V2 comparison/materialization | current (review preserved) | current | 2 |

Observed projection values (synthetic run):

| Step | A/B finding | A/B stale reason | A/B comparisons | PDF A/B | confirmed |
|---|---|---|---|---|---|
| initial | current | — | 2 current | confirmed | 2 |
| invalidated | stale | `source_evidence_incompatible:<page>` | 2 stale | stale | 1 |
| revalidated | stale | `comparison_not_refreshed_after_evidence` | 2 stale (`evidence_changed_since_comparison`) | stale | 1 |
| fresh V2 | current | — | 2 current | confirmed | 2 |

The C/D independent pair stayed current at every step. The stale A/B finding is
absent from the PDF confirmed bucket and present in the stale bucket; its accepted
status and note remained intact. No finding row was duplicated when it became
current again (4 finding rows before and after). While A was incompatible,
analysis coverage was partial and the native comparison reports
`stale_evidence=true` when that projection exists.

## 4. D-2 — root cause and correction

### Root cause

`analysis_coverage.build_coverage_summary()` classified every persisted OCR
annotation by `engineering_admission` alone. It never applied
`ocr_annotation_evidence_is_current()`, so removing
`ocr_engineering_version` still produced `annotations_total=1`,
`geometry_corroborated=1`, `comparison_admitted=1` and the misleading wording
that the value had entered a valid current V1 comparison, while the comparison
itself correctly returned `deferred_evidence_incompatible`.

### Correction

`COVERAGE_VERSION` is **1.6.0**. The OCR evidence object now separates:

- `annotations_total` — historical persisted OCR annotations;
- `annotations_current` / `annotations_stale`;
- `geometry_corroborated` / `geometry_corroborated_stale` (current counts only in
  the unqualified field);
- `comparison_admitted` / `comparison_admitted_stale` (current counts only);
- `observed_advisory`, `ambiguous_advisory`, `other_advisory` (current only) and
  `advisory_stale`;
- `pages`, `pages_current`, `pages_stale`;
- `deferred_comparison_candidates`.

A stale annotation is preserved as history and its raw OCR/cache data is not
deleted, but it can never be counted as current geometry-corroborated or
comparison-admitted. Coverage emits an explicit limitation that stale OCR
engineering evidence is excluded and its comparison deferred, and a second
limitation that historically comparison-eligible stale values are **NOT**
currently admitted. If engineering rules otherwise looked complete, stale OCR
annotations make `engineering_analysis_status=partial` and overall coverage
partial.

The PDF coverage paragraph and the Results coverage card show total/current/stale
counts and never claim a stale value entered a current comparison.

### D-2 reproduction result

Focused test: `tests/test_offline_core1re.py::test_stale_ocr_annotation_is_not_current_engineering_evidence`.

| State | total | current | stale | geometry-corrob. | comparison-admitted | coverage |
|---|---:|---:|---:|---:|---:|---|
| Current OCR-assisted pair | ≥1 | ≥1 | 0 | ≥1 | ≥1 | complete |
| Marker removed from persisted annotation | unchanged | 0 | all | 0 | 0 | partial |
| Warm revalidation with raw OCR cache | unchanged | ≥1 | 0 | ≥1 | ≥1 | counts recovered; overall stays partial until a fresh detection pass |

Observed values in the synthetic one-annotation fixture:

| State | total | current | stale | geom. | geom. stale | admitted | admitted stale | deferred | engineering |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| initial | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | complete |
| marker removed | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 1 | partial |
| warm revalidation | 1 | 1 | 0 | 1 | 0 | 1 | 0 | 0 | complete |

The comparison is `deferred_evidence_incompatible` while stale; the limitation
text explicitly denies current admission and the historical classification is
labelled stale; warm revalidation performs zero new inference (OCR call count
stayed 1). Overall coverage stayed `partially_analyzed` until a fresh detection
pass, which is the truthful state; only the OCR evidence counts recovered.

## 5. Versioning and compatibility

- `CONTRACT_VERSION` **1.11.0 → 1.12.0** (new `machine_stale_reason`, V2
  dependency/staleness semantics).
- `COVERAGE_VERSION` **1.5.0 → 1.6.0** (current/stale OCR populations).
- New `EVIDENCE_DEPENDENCY_VERSION` **1.0.0** for the additive comparison
  dependency snapshot.
- `INDEX_RULE_VERSION` remains **2.6.0**.
- No schema migration and no new table/column. Existing rows are not rewritten;
  the snapshot is additive JSON inside the comparison payload.
- Raw OCR observations/cache remain reusable.

## 6. Files changed

Production:

- `bim_review_engine/bim_engine/index_store.py`
- `bim_review_engine/bim_engine/v2_comparison.py`
- `bim_review_engine/bim_engine/review_contract.py`
- `bim_review_engine/bim_engine/analysis_coverage.py`
- `bim_review_engine/bim_engine/report_pdf.py`
- `desktop/src/views/nidurstodur.ts`
- `desktop/src/i18n.ts`

Tests:

- `bim_review_engine/tests/test_offline_core1re.py` (new)
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` (version assertion)

Documentation:

- this file, `CHANGELOG.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`,
  `TESTING.md`, `OPERATIONS.md`.

Local commits (not pushed, not merged, not tagged):

| Commit | Subject |
|---|---|
| `68527e4` | `Offline Core 1R-E: scope V2 evidence and correct OCR coverage` |
| `96aac09` | `Docs: record Offline Core 1R-E correction and verification` |

## 7. Verification results (actual)

| Suite | Result |
|---|---|
| New 1R-E focused tests (final) | **2 passed in 1.91 s** |
| Broad focused V1/V2/OCR/coverage/report set | **195 passed, 1 skipped in 70.50 s** (before final freshness refinement) and **160 passed, 1 skipped in 103.59 s** (after it) |
| Complete Python suite (final) | **2260 passed, 13 skipped in 1018.71 s** |
| Desktop `npm run typecheck` | PASS |
| Desktop `npm run test:layout` | **103/103 checks passed** |
| Desktop `npm run test:analysis` | PASS |
| Desktop `npm run test:analysis-copy` | PASS |
| Packaging workspace/release/qualification/toolchain | all PASS, exit 0 |

Real OCR inference was not repeated: this slice changes only reporting
projections and dependency freshness, and the pinned-model real contracts were
not changed. Raw OCR cache reuse is covered by the focused D-2 proof.

## 8. Safety confirmation

- Isolated synthetic PDFs/databases only; no installed application, production
  database, DEMO21/SLN21 state, paused customer run, customer drawing, recovery
  archive, installer artifact, credential or DPAPI secret was accessed.
- No cloud provider call, no DeepSeek call, no model download, no consent-state
  change.
- No installation, packaging, push, merge or release.
- Workspace guard still identifies the authoritative repository root.

## 9. Known limitations

- **Legacy V2 findings with no current comparison signature** are reported stale.
  That is intentional fail-closed behaviour, not a claim that the historical
  row was wrong.
- **Legacy V2 comparisons without the additive dependency snapshot** use the
  existing durable generation timestamps. If a legacy database has no chain,
  annotation or coverage-pass generation at all, absence of change cannot be
  proven, and the comparison is only kept current while no incompatibility is
  detectable. New comparisons always carry the snapshot.
- **D-1 is page-scoped, not basis-perfect** for a page that carries both chain and
  unrelated OCR evidence: a stale chain makes chain-dependent V2 results on that
  page stale. The negative control covers the important inverse case (a different
  page's invalidation does not touch an independent result).
- The installed desktop bridge is still not wired for Offline OCR/V2; installed
  0.7.9 cannot activate these paths. No installed-GUI claim is made.
- V2 dependency freshness is recomputed on contract build; very large runs may
  notice the chain-validation scan. It remains bounded to one run and is not a
  second analysis pipeline.

## 10. Recommended next step

Immediate bounded independent verification of D-1/D-2 only, using isolated
synthetic PDFs and databases. Do not begin Offline Core 2, Stage 4C-3 or any
later slice without a new explicit authorization.
