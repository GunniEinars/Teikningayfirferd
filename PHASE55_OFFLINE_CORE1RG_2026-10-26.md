# Phase 55 — Offline Core 1R-G: per-chain consumed-evidence freshness

Date: 2026-10-26
Baseline: `fed7d1dc8ca9aaedb7d642b383d965f0bea09ae1` / tree
`48121f9b957ee5f3a01b1076eb5fafeae1b9bbd3`
Status: **implemented in source, unreleased, not pushed, not independently
reviewed**

Implementer's classification:

**OFFLINE CORE 1R-G IMPLEMENTATION PASSED — READY FOR TARGETED ACCEPTANCE**

This is a self-assessment, not an independent review, human certification,
release authorization or installer.

## 1. Authorization and scope

The final independent verification of Offline Core 1R-F accepted F1 and the
original F2 zero-chain fail-open correction, but returned **PARTIAL** with one
remaining confirmed correctness defect:

- **F2-P1** — a chain-dependent V2 comparison/finding could remain current when
  the exact dimension chain it consumed was missing or invalid, provided another
  valid chain survived on the same page. This reproduced with the additive
  `evidence_dependencies` snapshot and without it (legacy path).

The project owner authorized only the smallest safe correction of F2-P1. No
analysis engine, comparator, OCR recogniser/model, provider path, schema,
scheduler, bridge, installer, package or release was changed. F1 was not
reopened. Offline Core 2 was not started.

## 2. Verified baseline and pre-edit checkpoint

- HEAD `fed7d1dc8ca9aaedb7d642b383d965f0bea09ae1` — exact match.
- Tree `48121f9b957ee5f3a01b1076eb5fafeae1b9bbd3` — exact match.
- Branch `review/stage3-source-freeze-2026-10-23`; worktree clean; the prior
  1R-F commits are ancestors.
- Pre-edit checkpoint created outside the repository:
  - `…\Temp\kilo\offline-core1rg-pre-edit-20261026\repo.bundle`
    SHA-256 `7D7AE67B7442ADCE8DA5164D899BDFFE0DF0F2FCC9B8CE5358D26A15ACC390AF`
  - `…\source-tree-fed7d1d.zip`
    SHA-256 `C16C65F895B553DB9A9A8D1C43655C36E998DC55104C922842FAECC647132C92`

No historical report or review evidence was modified.

## 3. F2-P1 root cause

`IndexStore.evidence_revalidation_state()` aggregated each page's dimension
chains into page-level fields:

- `has_chains`
- `chain_generation`
- `chain_comparison_current`

The V2 freshness checks used these fields. They prove only that **some** current
chain exists on a page; they do not prove that the exact chain consumed by a
particular engineering comparison is still present and compatible. In the
reviewer's reproduction:

1. a legitimate A/B V2 width comparison was produced;
2. the width finding was accepted;
3. only A's width chain was deleted, leaving A's depth chain intact;
4. the review contract and PDF were rebuilt.

The width comparison and finding incorrectly remained current, the accepted
review contributed to `confirmed_current`, the PDF listed the unsupported width
finding as confirmed, and V2 engineering completion could remain true. The same
failure occurred when the width chain's own `created_at` was emptied while the
valid depth chain remained. It reproduced with and without the additive
dependency snapshot.

The page-level test was too broad for a chain-dependent engineering claim.

## 4. Per-chain evidence projection

`IndexStore.evidence_revalidation_state()` remains the single shared read-side
projection and still uses one run-scoped `dimension_chains` query. Each page
entry now additionally carries `chains`, a map keyed by the canonical
`chain_key`. Each record contains:

- durable chain key, element mark, element type, property name, direction,
  value, unit and scale;
- validation status and evidence origin;
- the chain row's own `created_at` generation;
- admission/provenance compatibility (`chain_evidence_compatibility` including
  the current extractor version and complete component provenance);
- comparison eligibility (native, or OCR only with an explicitly native
  comparison context);
- validation eligibility (not `quarantined_unverified_identifier`);
- persisted footprint and boundaries for the historical identity fallback.

No table, column, index or migration was added. `EXPLAIN QUERY PLAN` still uses
`SEARCH dimension_chains USING COVERING INDEX idx_dimchains_run_page (run_id=?)`.
The projection is computed once per contract build and shared by every V2
comparison/finding, avoiding a per-finding or full-table scan.

## 5. Exact consumed-chain identity

The tagged-chain value adapter (`skill_dimension._tagged_chain_dimensions`) now
records the durable `chain_key` of the exact chain it consumed in
`evidence_geometry.chain_key` (and in each occurrence record). This is additive
provenance inside the existing comparison JSON; it is not a new evidence store
and does not change the comparison identity or finding fingerprint.

`review_contract._v2_chain_evidence_current()` validates each chain-dependent
side:

1. resolve the recorded `chain_key` in the page's current per-chain map;
2. require the exact record (a missing key is never replaced by a similar row);
3. require current admission/provenance compatibility;
4. require comparison eligibility and non-quarantined validation;
5. require page, element mark, property, direction, normalised value, unit and
   recorded scale agreement;
6. require the chain's own durable generation.

For historical anchors persisted before `chain_key` existed, the validator uses a
strict page/element/property/direction/value/unit/footprint/boundary match.
Exactly one current row must match; zero or multiple matches fail closed. This is
necessary because the extractor's original hash used full-precision boundaries
while the persisted chain payload rounds them, so the hash cannot always be
recomputed from stored display geometry.

A surviving depth chain therefore never validates a missing width chain, and a
chain with the same numeric value for another element or property never validates
the old claim.

## 6. Legacy and snapshot compatibility paths

Both paths apply the same per-chain rule.

### 6.1 Dependency snapshot present

- The recorded snapshot's per-page generation equality remains the authority for
  detecting re-extraction/change.
- The per-chain validator requires the consumed chain to exist, be compatible,
  be comparison-eligible and have a non-empty own generation.
- A fresh comparison records the current generation/key and is current; an old
  comparison whose page generation changed is stale
  (`evidence_changed_since_comparison:<page>`), even when another chain on the
  page still has the old generation.

### 6.2 Legacy comparison without a snapshot

- The existing page-level generation rule remains.
- In addition, the consumed chain's own `created_at` must not postdate the
  comparison's durable `created_at`; otherwise the result is
  `source_evidence_revalidated_since_result:<page>`.
- A missing chain is `source_evidence_unproven:<page>`; a present but
  incompatible/non-comparable chain is
  `source_evidence_incompatible:<page>` /
  `source_evidence_not_comparable:<page>`.

`EVIDENCE_DEPENDENCY_VERSION` stays **1.0.0** because the snapshot shape is
unchanged. Only the read-side validation is stricter; a legacy row without the
new `chain_key` is validated by the strict geometry/attribute identity above.

## 7. Findings, reviews and recovery

- A V2 comparison is current only when its exact consumed chains are current.
- A V2 finding is current only when a current comparison of the same
  value-specific claim exists (1R-F) **and** the finding's own payload names an
  existing, compatible, comparison-eligible chain. Its generation is proven by
  the current comparison signature, so a fresh comparison does not make a
  historical finding stale merely because it re-recorded the same evidence.
- Historical findings and accepted reviews are preserved unchanged.
- Re-indexing a page restores chains but does **not** reactivate the old V2
  comparison. A fresh V2 comparison/materialization is required.
- A fresh comparison of the same claim keeps the same finding id and accepted
  review and creates no duplicate row.
- `confirmed_current`, `current_by_review_status`, analysis-mode completion,
  detection coverage (`v2_results_stale`, `native_comparison_complete`), the
  Results contract and the PDF confirmed/stale buckets all consume the same
  machine-staleness state.
- A legitimate non-chain V2 result (native specification/level/axis-span or
  model-localized advisory, `chain_dependent=false`) is not rejected by the
  chain-specific validator.

## 8. Required regression tests (actual)

New file: `bim_review_engine/tests/test_offline_core1rg.py`.

| Case | What it proves |
|---|---|
| P1/P3 | Consumed width chain deleted with a snapshot: width comparison/finding stale; depth on the same page current; review preserved; not in `confirmed_current`/PDF confirmed; coverage partial. |
| P2/P3 | Width chain row present but own generation empty with a snapshot: same fail-closed behavior. |
| P1/P2/P4 | The same two cases after removing the dependency snapshot (legacy path). |
| P5 | Unchanged chains: both findings current with accepted reviews, no duplicate, no pending index state, no re-queue. |
| P6 | Same page, unrelated property: invalid width, depth and an independent C/D pair remain current. |
| P7 | Same numeric value/different element (S9 vs S2), snapshot and legacy; the legacy case strips `chain_key` to exercise the strict historical match. |
| P8 | Delete then re-index the drawing: historical width result stays stale; no automatic reactivation. |
| P9 | Persisted non-chain native-specification comparison is not falsely rejected. |
| P10 | Fresh V2 comparison after revalidation: correct current result, same finding id/review, no duplicate. |

Actual results:

```text
focused 1R-G: 10 passed in 4.26 s
baseline fed7d1d: 7 failed, 3 passed
  (P1 snapshot/legacy, P2 snapshot/legacy, P6, P7 snapshot, P7 legacy)
```

The baseline failures are the F2-P1 reproduction: a surviving depth chain kept a
deleted/missing-generation width comparison current.

Additional verification:

| Suite | Result |
|---|---|
| Focused V1/V2/evidence/report/contract set (19 files) | **206 passed, 1 skipped in 62.56 s** |
| Complete Python suite (final code state) | **2279 passed, 13 skipped in 835.24 s** |
| Desktop `npm run typecheck` | PASS |
| Desktop `npm run test:layout` | **103/103 checks passed** |
| Desktop `npm run test:analysis` | PASS |
| Desktop `npm run test:analysis-copy` | PASS |

No live provider, DeepSeek or OCR-model call was made. No new OCR test was
required because no OCR recognition/admission contract changed.

## 9. Focused performance

Identical synthetic run: 4 pages, 1000 persisted chains (the same production
projection path and query), seven projection samples and three full contract
samples; best observed:

| Measurement | Baseline `fed7d1d` | 1R-G | Delta |
|---|---:|---:|---:|
| `evidence_revalidation_state()` | 60.66 ms | 70.92 ms | +10.26 ms (~17%) |
| `build_review_contract()` | 82.31 ms | 90.45 ms | +8.14 ms (~10%) |
| per-chain projected records | 0 | 1000 | additive projection |

Query plan on both: `SEARCH dimension_chains USING COVERING INDEX
idx_dimchains_run_page (run_id=?)`. The cost is one run-scoped indexed scan plus
in-memory per-chain facts, not a per-finding or full-table scan. No new index was
required; the existing `(run_id, page_uid)` index covers the query.

## 10. Versioning

- `CONTRACT_VERSION` **1.13.0 → 1.14.0** (per-chain consumed-evidence rule).
- `EVIDENCE_DEPENDENCY_VERSION` remains **1.0.0** (snapshot shape unchanged;
  read-side validation stricter).
- `COVERAGE_VERSION` remains **1.6.0**; `INDEX_RULE_VERSION` remains **2.6.0**.
- `V2_COMPARISON_VERSION`, `SKILL_DIMENSION_CONSISTENCY_VERSION`,
  `NATIVE_DIMENSION_COMPARISON_VERSION`, `TAGGED_DIMENSION_EXTRACTOR_VERSION`
  and `DIMENSION_ADAPTER_VERSION` are unchanged: no comparison identity,
  extraction geometry, admission decision or finding fingerprint changed. The
  new `chain_key` is additive provenance for the read-side check.
- No schema version change, migration, table or column change.

## 11. Files changed

Production:

- `bim_review_engine/bim_engine/index_store.py`
- `bim_review_engine/bim_engine/review_contract.py`
- `bim_review_engine/bim_engine/skill_dimension.py`
- `bim_review_engine/bim_engine/tagged_dimensions.py`

Tests:

- `bim_review_engine/tests/test_offline_core1rg.py` (new)
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` (contract-version
  assertion)

Documentation:

- this file, `CHANGELOG.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`,
  `TESTING.md`, `OPERATIONS.md`.

Local commits (not pushed, not merged, not tagged):

| Commit | Subject |
|---|---|
| `a2bcf36` | `Offline Core 1R-G: validate the exact consumed dimension chain` |
| `0b9a1dc` | `Docs: record Offline Core 1R-G per-chain freshness correction` (this report and the documentation updates) |

A final `Docs: record 1R-G commit sequence` commit records this table without
changing code or behavior.

## 12. Safety confirmation

- Isolated synthetic PDFs and temporary SQLite databases only.
- No installed application/database, production project, customer drawing,
  DEMO21/SLN21 state, paused customer run, credential, DPAPI secret, cloud
  consent or provider setting was accessed.
- No production migration, installer, packaging, push, merge, tag or release.
- No model download or external provider call.
- Workspace guard still identifies the authoritative repository root.

## 13. Known limitations

- The per-chain rule is deliberately strict. A historical anchor with no
  `chain_key` and no unambiguous geometry/attribute match is stale until a
  fresh comparison is produced; that is the authorized fail-closed behavior.
- A comparison with mixed basis (one chain side, one non-chain side) must still
  satisfy the existing 1R-F per-page chain-presence requirement on every
  dependent page. A legitimate mixed-basis claim on a page with no chain rows is
  refused; this conservative per-page rule was not broadened in this slice.
- Tagged chains do not persist a datum field; the datum component of the 1R-F
  claim signature remains unchanged, and the per-chain check validates unit,
  scale and geometry where those are persisted.
- The installed desktop bridge is still not wired for Offline OCR/V2. Installed
  0.7.9 cannot activate these paths; no installed-GUI claim is made.
- The 116/200/500-drawing and released-installer qualifications remain
  outstanding. The performance measurement above is a synthetic row-count
  measurement, not a full real-drawing qualification.
- Dependency freshness is recomputed when the review contract is built. The
  measured projection overhead is bounded and documented above; no global
  reindex or new pipeline was introduced.

## 14. Recommended next step

Targeted independent acceptance of F2-P1 only, using isolated synthetic drawings
and databases, including baseline reproduction and the P1–P10 matrix. Do not
begin Offline Core 2, Stage 4C-3 or any later slice without a new explicit
authorization.
