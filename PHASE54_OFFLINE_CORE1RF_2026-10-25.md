# Phase 54 — Offline Core 1R-F: V2 claim identity and legacy chain fail-closed

Date: 2026-10-25
Baseline: `63145887948710d0c6cf2d3b36abd9506e344fc2` / tree
`b1187575890b7e8c6a940b4076d29c3f939ab7c9`
Status: **implemented in source, unreleased, not pushed, not independently
reviewed**

Implementer's classification:

**OFFLINE CORE 1R-F IMPLEMENTATION PASSED — READY FOR FINAL BOUNDED RECHECK**

This is a self-assessment, not an independent review, human certification,
release authorization or installer.

## 1. Authorization and scope

The independent verification of Offline Core 1R-E returned **PARTIAL** and
reproduced two remaining defects in production readers using isolated synthetic
data:

- **F1** — a historical V2 finding could become current after a fresh comparison
  for the same pages/element/property/direction even when the actual dimension
  values had changed;
- **F2** — a chain-dependent historical comparison without the additive
  dependency snapshot could remain current when its required chain rows were
  absent but an unrelated coverage-pass generation still existed.

The project owner authorized **only** the correction of F1 and F2. No analysis
engine, comparator, OCR recogniser, provider path, schema, scheduler, bridge,
installer, package or release was changed. Offline Core 2 was not started.

## 2. Verified baseline and pre-edit checkpoint

- HEAD `63145887948710d0c6cf2d3b36abd9506e344fc2` — exact match.
- Tree `b1187575890b7e8c6a940b4076d29c3f939ab7c9` — exact match.
- Branch `review/stage3-source-freeze-2026-10-23`; worktree clean; the prior
  1R-E commits are ancestors.
- Pre-edit checkpoint created outside the repository:
  - `…\Temp\kilo\offline-core1rf-pre-edit-20261025\repo.bundle`
    SHA-256 `4A718EC4DBC44608FE51B9C8BC130F5C40A1D91D01557E57914B38FFF6EBD2E9`
  - `…\source-tree-6314588.zip`
    SHA-256 `68126EE3D2B67E14F27398C244B0E0A4027E827C66956938DA0397374EB6F13E`

No historical report or review evidence was modified.

## 3. F1 — a finding must match the actual engineering claim

### 3.1 Root cause

`review_contract._dependency_signature()` identified a V2 claim only by:

```text
(pages, element_identifier, property_name, direction)
```

It did not include the measured values. A fresh comparison of the same subject
therefore satisfied an old finding even when the engineering claim had changed:

- historical finding 500 vs 550;
- re-extracted source evidence 500 vs 500 (resolved);
- fresh equal comparison;
- the historical discrepancy was presented as current and remained in
  `counts.confirmed_current` and the PDF confirmed bucket.

Changing 550 to 510 produced two simultaneous current findings for one subject:
the historical 500 vs 550 row and the new 500 vs 510 row.

### 3.2 Correction

`review_contract` now builds one canonical claim signature from the same
normalised fields on both sides:

- ordered source/target page identities;
- element/subject identity;
- property name;
- direction;
- normalised source and target numeric values, rounded to the comparison
  engine's canonical precision (3 decimals);
- canonical unit per side;
- datum/reference identity per side;
- canonical outcome category (`equal`, `different`, `not_comparable`,
  `insufficient`, `source_conflict`, `error`).

Two sides are sorted by page uid, so source/target orientation cannot create an
artificial difference. Raw display text is not used when a normalised number is
available, so `500` and an equivalent supported representation are not treated as
different claims. The comparison identity (`comparison_key`) remains the durable
write-side identity; the read-side signature is the value-specific projection
both a finding and a comparison can establish, because findings persist the
normalised anchors and outcome rather than the comparison key.

If any required component is missing or non-numeric, the signature is `None` and
a historical finding stays non-current (`comparison_dependency_unknown`) instead
of matching an unrelated comparison. A finding whose current comparison is
stale, or whose claim no longer matches any current comparison, is marked
`machine_stale_reason=comparison_claim_not_current`.

An existing finding's identity, fingerprint and persisted accepted review are
never rewritten to make it match new evidence. A genuinely changed claim is a new
finding row with its own unreviewed status; the old row and its accepted review
remain as historical evidence.

### 3.3 F1 reproduction result

Focused tests in `tests/test_offline_core1rf.py`. The synthetic four-page run
contains two independent native chain pairs (S2: A/B, S3: C/D).

| Case | Action | Old finding | Current width findings | `confirmed_current` | PDF old row |
|---|---|---|---:|---:|---|
| F1-A | 500 vs 550 accepted; B re-extracted to 500; fresh comparison | stale, `comparison_claim_not_current`, review accepted | 0 | 0 | stale, not confirmed |
| F1-B | 500 vs 550 accepted; B re-extracted to 510; fresh comparison | stale, review accepted | exactly 1 (500 vs 510, unreviewed) | 0 | old stale; new not confirmed |
| F1-C | identical supported claim produced again after an evidence-generation change | current, same id, review accepted | 1 | 1 | confirmed |
| F1-D | A/B changed while C/D untouched | A/B stale | C/D current | 1 (C/D accepted) | C/D confirmed |

Actual persisted values for F1-A:

```text
before: stale=False reason=None review=accepted confirmed=1 pdf_confirmed=True
after:  stale=True reason=comparison_claim_not_current
        review=accepted confirmed=0 pdf_confirmed=False pdf_stale=True
```

The persisted comparison items show the old claim and the new equal claim are
distinct:

```text
(550.0, 500.0, different_comparable) -> stale, evidence_changed_since_comparison:<page>
(500.0, 500.0, equal_comparable)     -> current
```

No new current finding was invented for the resolved width. The old row count
remained four.

Actual persisted values for F1-B:

```text
old 500 vs 550 -> stale=True, review=accepted
new 500 vs 510 -> stale=False, review=unreviewed
confirmed_current=0; PDF old confirmed=False, stale=True
```

## 4. F2 — legacy chain-dependent comparisons fail closed

### 4.1 Root cause

`_v2_pages_compatible()` checked a chain-dependent page only when
`has_chains` was already true:

```text
if entry.has_chains and not entry.chain_comparison_current: stale
```

When the chain rows had disappeared, `has_chains` was false, so the check was
skipped. The legacy fallback in `_v2_dependency_current()` then used
`dependency_generation()`, which includes the coverage-pass timestamp. A
preserved pass generation made the comparison look current even though the
required dimension chain no longer existed.

### 4.2 Correction

Both current-state and snapshot validation now require demonstrable chain
evidence for every page of a chain-dependent comparison:

- `chain_stale` false;
- `has_chains == true`;
- the chain's own evidence generation is present (a chain row without a
  generation is not proven by an unrelated coverage-pass timestamp);
- `chain_comparison_current == true`;
- the recorded snapshot, when present, also says the comparison consumed a chain
  (`has_chains == true`, `chain_comparison_current == true`, `chain_stale`
  false);
- then the existing generation equality/ordering rule applies.

A missing current chain produces `source_evidence_unproven:<page>`; a chain that
exists but cannot be compared produces `source_evidence_not_comparable:<page>`;
incompatible chain evidence produces `source_evidence_incompatible:<page>`; a
changed generation still produces
`source_evidence_revalidated_since_result:<page>`.

The rule is scoped to `chain_dependent` comparisons. Non-chain results (native
level, native axis span, specification, model-localized advisory) are unchanged
and are not suppressed merely because a page carries no chain rows. The previous
conservative default remains: a payload with no basis metadata is treated as
chain-dependent.

### 4.3 Coverage and completion

`_detection_coverage_projection()` now receives `v2_results_stale`. A stored V2
comparison or finding that cannot be confirmed against current matching evidence
makes `native_comparison_complete=false` and the projected engineering rules
`partial`, even when no page is flagged for revalidation. Coverage emits
`v2_results_stale` so the operator can distinguish this from stale source
evidence. This is an extension of the existing coverage projection, not a second
coverage model.

### 4.4 F2 reproduction result

Focused test:
`tests/test_offline_core1rf.py::test_f2_legacy_missing_chain_evidence_fails_closed_then_recovers`.

| State | Finding | Comparison reason | `confirmed_current` | PDF | Coverage |
|---|---|---|---:|---|---|
| Valid snapshot + chains | current | — | 1 | confirmed | complete rules |
| Snapshot removed, chains present | current | — | 1 | confirmed | complete rules |
| Snapshot removed, A chains deleted, pass generation preserved | stale, review accepted | `source_evidence_unproven:<A>` | 0 | stale | partial; `v2_results_stale=true` |
| Snapshot removed, chain rows present but their own generation absent | stale, review accepted | `source_evidence_unproven:<B>` | 0 | stale | partial; `v2_results_stale=true` |
| A re-indexed, chains restored, no fresh comparison | still stale | `source_evidence_revalidated_since_result:<A>` | 0 | stale | partial |
| Fresh V2 comparison/materialization | current, same row, review accepted | — | 1 | confirmed | recovered |

Actual persisted values:

```text
legacy+chains: stale=False comparisons_current=True
chains_removed=2: stale=True reason=source_evidence_unproven:<A>
                  review=accepted confirmed=0 pdf_confirmed=False pdf_stale=True
comparison reasons=[source_evidence_unproven:<A>, source_evidence_unproven:<A>]
coverage: engineering=partial v2_results_stale=True native_complete=False
```

A fresh recomputation restored the finding to current with its accepted review
and no duplicate row. The unrelated C/D pair stayed current throughout.

Snapshot validation also fails closed when the snapshot itself records no
consumed chain for a chain-dependent result, even if a generation string happens
to match. A chain row whose own generation is empty is also `unproven`: an
unrelated coverage-pass generation cannot stand in for the chain's evidence
generation. The non-chain scoping test confirms that a native/non-chain result
with no chain rows remains current.

## 5. Cross-system consistency

The corrected projection enforces:

> a current finding requires current, compatible source evidence **and** a
> current comparison representing the same actual engineering claim.

The same state drives:

- V2 comparison `machine_stale` / `machine_stale_reason`;
- V2 finding `machine_stale` / `machine_stale_reason`;
- `counts.current` / `stale` / `confirmed_current`;
- `current_by_review_status`;
- analysis-mode completion;
- analysis coverage (`v2_results_stale`, `native_comparison_complete`);
- the Results contract;
- the PDF confirmed/stale buckets.

A historical accepted review is preserved as history but is not evidence that
the machine conclusion remains valid. A new comparison of the same
element/property is not proof that an old numeric claim remains valid.

## 6. Versioning and compatibility

- `CONTRACT_VERSION` **1.12.0 → 1.13.0** (value-specific claim identity; explicit
  legacy chain-proof requirement; `v2_results_stale` coverage field; new
  `comparison_claim_not_current` reason).
- `EVIDENCE_DEPENDENCY_VERSION` remains **1.0.0**: the additive snapshot shape is
  unchanged; only the read-side validation is stricter.
- `COVERAGE_VERSION` remains **1.6.0**; `INDEX_RULE_VERSION` remains **2.6.0**.
- No schema, migration, table or column change. No historical row is rewritten;
  the correction is a read-side projection rule plus new regression tests.
- No comparison identity, finding fingerprint or review row is changed.
- Valid unchanged evidence is not recomputed unnecessarily: a matching current
  comparison still makes its identical finding current, with the same id and
  accepted review.

## 7. Files changed

Production:

- `bim_review_engine/bim_engine/review_contract.py`
- `bim_review_engine/bim_engine/index_store.py`

Tests:

- `bim_review_engine/tests/test_offline_core1rf.py` (new)
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` (contract-version
  assertion)

Documentation:

- this file, `CHANGELOG.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`,
  `TESTING.md`, `OPERATIONS.md`.

Local commits (not pushed, not merged, not tagged):

| Commit | Subject |
|---|---|
| `bce6768` | `Offline Core 1R-F: match V2 claims by value and require chain proof` |
| `707d1bc` | `Docs: record Offline Core 1R-F correction and verification` |
| `eb0367c` | `Offline Core 1R-F: require a chain evidence generation` |
| `c28ddc1` | `Docs: record 1R-F chain-generation hardening and final results` |

## 8. Verification results (actual)

| Suite | Result |
|---|---|
| New 1R-F focused tests | **9 passed in 8.73 s** |
| Focused V1/V2/OCR/coverage/report set (16 files) | **184 passed in 72.47 s** |
| Complete Python suite | **2269 passed, 13 skipped in 1007.96 s** |
| Baseline proof (new F1-A/F1-B/F2 tests against `6314588`) | **4 failed, 1 passed** — the F1 and F2 defects reproduce on the baseline |
| Desktop `npm run typecheck` | PASS |
| Desktop `npm run test:layout` | **103/103 checks passed** |
| Desktop `npm run test:analysis` | PASS |
| Desktop `npm run test:analysis-copy` | PASS |

No live provider, DeepSeek or OCR-model call was made. Real pinned-model OCR
contracts were not rerun because no OCR engine, model, admission or recognition
path changed.

## 9. Safety confirmation

- Isolated synthetic PDFs and temporary databases only.
- No installed application/database, production project, customer drawing,
  DEMO21/SLN21 state, paused customer run, credential, DPAPI secret, cloud
  consent or provider setting was accessed.
- No production migration, installer, packaging, push, merge or release.
- No model download.
- Workspace guard still identifies the authoritative repository root.

## 10. Known limitations

- The claim signature is conservative: a finding with missing/non-numeric
  normalised values, missing direction, or an unknown outcome is treated as
  unconfirmed rather than matched. That is intentional fail-closed behaviour.
- For a chain-dependent comparison, current chain evidence is required on every
  dependent page. A legitimate mixed-basis comparison on a page with no chain
  rows would be reported stale until recomputed; this follows the authorized
  per-page rule and errs toward refusing an unproven claim.
- The installed desktop bridge is still not wired for Offline OCR/V2; installed
  0.7.9 cannot activate these paths. No installed-GUI claim is made.
- The 116/200/500-drawing and released-installer qualifications remain
  outstanding; this slice was proven on isolated synthetic fixtures and the
  complete Python/desktop contract suites.
- Dependency freshness is recomputed when the review contract is built. Very
  large runs may notice the existing bounded chain-validation scan; no global
  reindex or new pipeline was introduced.

## 11. Recommended next step

Immediate final bounded recheck of F1 and F2 only, using isolated synthetic
drawings and databases. Do not begin Offline Core 2, Stage 4C-3 or any later
slice without a new explicit authorization.
