# PHASE 52 — OFFLINE CORE 1R-D: LEGACY ENGINEERING-EVIDENCE REUSE CORRECTION

Date: 2026-10-25
Status: **implemented in source, tested, unreleased, not pushed, not independently reviewed**
Classification: **OFFLINE CORE 1R-D IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK**
(implementer's self-assessment only; not an independent review, release authorization or installer)

## 1. Authorization and scope

The project owner authorized one bounded implementation after the targeted
independent recheck of Offline Core 1R-C reported D-1–D-5 PASS and Section 9
(reuse of pre-correction engineering evidence) **NOT PROTECTED**. This slice:

- closes the reuse/invalidation gap only;
- does not restart Offline Core 1, repeat the adversarial review, begin Offline
  Core 2–5, construct an installer, migrate production data, or change the
  installed application;
- preserves the 1R and 1R-C reports unchanged.

The targeted independent recheck report itself is not present as a repository
file; this implementation record uses the authorized Section 9 finding
("reuse of pre-correction engineering evidence: **NOT PROTECTED**") and the
D-1–D-5 PASS summary supplied with the authorization. Earlier reports were read
unchanged.

## 2. Verified baseline and recovery checkpoint

| Item | Value |
|---|---|
| Repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| HEAD | `c0bb8b15d243a6cfaf7e648187a016306577b35d` |
| Tree | `54541bc8200547af233f6a4f63ec51da87562e33` |
| Branch | `review/stage3-source-freeze-2026-10-23` |
| Worktree before edits | clean (`git status --porcelain` empty) |
| Ancestry | `b50d9ab` (pre-1R-C baseline used for the before-proof) is an ancestor of HEAD |

Hash-verified pre-edit checkpoint (outside the repository, under
`C:\Users\goe\AppData\Local\Temp\kilo\offline-core1rd-pre-edit-20261025\`):

| Artifact | SHA-256 |
|---|---|
| `repo.bundle` (31,506,939 bytes) | `4A65A552C53B752FFB178598E59C928D03FC6F8408B7645B998F7E38ACA6F45C` |
| `source-tree-c0bb8b1.zip` (31,222,890 bytes) | `585396ECAB5A3BD39595C56BD8634180DB01DBB2BEE5744BD1C0BA7BC16DA635` |

No installed database, production state, customer document, credential,
provider setting or release artifact was read or written.

## 3. Root cause of unsafe legacy reuse

Before 1R-C, the detector could persist a chain whose comparison-relevant
element identity came from OCR (`S2`) while `chain_json.evidence_origin` was
`"native"` because the field reflected only the dimension-value segment. 1R-C
corrected the detector and added per-component provenance, but:

1. the persisted chain carried no semantic *admission* version separate from
   `TAGGED_DIMENSION_EXTRACTOR_VERSION`;
2. the V1/V2 adapters filtered only `extractor_version` and
   `validation_status=validated`;
3. `window` reuse skipped an unchanged page based on `INDEX_RULE_VERSION` and
   the source PDF hash;
4. a missing `component_provenance` was treated as absent metadata, not as
   unproven native evidence.

Consequently an unchanged source PDF could keep a legacy OCR-context chain
eligible for a current comparison. A validated legacy row was not proof that
its element identity was native.

A read-only direct-detector probe of pre-1R-C commit `b50d9ab`, with the native
`S2` removed and an OCR `S2` at the mark bbox, produced:

```text
CHAINS 2
cross_section_depth 500.0 S2 native
cross_section_width 500.0 S2 native
```

The same probe on the corrected tree produced:

```text
CURRENT_CHAINS 0 []
CANDIDATES []
```

## 4. Implemented invalidation boundary

No new cache framework, schema, scheduler, comparator or pipeline was added.
The existing persisted-chain/index architecture was extended:

- `CHAIN_EVIDENCE_ADMISSION_VERSION = "1.0.0"` (in `tagged_dimensions.py`).
  Every current chain writes it to `chain_json` together with its existing
  `component_provenance`.
- `chain_component_provenance()` returns a complete record or `None`; missing,
  partial or unknown-origin provenance fails closed. It is never inferred as
  native.
- `chain_evidence_compatibility()` requires the current admission version,
  complete provenance, a known overall origin/context and no OCR component in a
  chain claimed native.
- `chain_context_is_native()` requires every comparison-context component
  (mark, class note, unit, scale, footprint, leader, terminations, context) to
  be native/fused; an OCR value may be the dimension number only.
- V1 (`native_tagged_dimension_observations`) and V2 (`include_ocr=False`)
  apply the same gate. Legacy rows are preserved for history but produce no
  observation, edge, comparison or finding.
- `add_shared_element_edges()` refuses an incompatible payload; `reconcile`
  already clears prior edges before rebuilding, so old shared-mark edges cannot
  survive a reconcile.
- OCR annotation evidence now persists `ocr_engineering_version` (currently
  `1.2.0`) and `ocr_provenance`; an OCR annotation without the current marker is
  stale. Native annotations are unaffected.
- `IndexStore.evidence_revalidation_pages()` is the narrow boundary. It returns
  only pages with a stale chain or stale OCR annotation. It does not inspect or
  invalidate raw OCR observations/cache.
- `IndexStore.queue_evidence_revalidation()` returns exactly those pages to the
  existing pending queue. `index_run` emits an `evidence_revalidation` event and
  re-indexes them under current rules. Pages with no chain/OCR-annotation
  evidence keep their completed index.
- `run_native_dimension_comparison` refuses to compare while any stale evidence
  remains and records `deferred_evidence_incompatible`.
- The review contract projects `stale_evidence`, marks stored native
  comparisons/findings stale, keeps accepted reviews/notes, and adds current
  counts (`current`, `stale`, `current_by_review_status`, `confirmed_current`).
- The PDF puts those findings in the existing stale bucket and no longer shows
  `Full` native coverage when `stale_evidence` is true.
- Detection coverage is `partial` while revalidation is incomplete.

`INDEX_RULE_VERSION` stays **2.6.0**; schema stays **v17**; no migration.

## 5. Versions and compatibility

| Version | Before | After | Reason |
|---|---:|---:|---|
| `CHAIN_EVIDENCE_ADMISSION_VERSION` | — | **1.0.0** | new semantic admission/provenance contract in `chain_json` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | 1.2.0 | **1.3.0** | comparison now defers on incompatible persisted evidence |
| `NATIVE_DIMENSION_EXTRACTOR_VERSION` | 1.6.0 | **1.7.0** | V2 adapter excludes legacy/incomplete chains |
| `DIMENSION_ADAPTER_VERSION` | 1.2.0 | **1.3.0** | persisted-evidence gate in the canonical adapter |
| `OCR_ENGINEERING_EVIDENCE_VERSION` | 1.2.0 | 1.2.0 | 1R-C interpretation unchanged; now persisted on OCR annotations |
| `INDEX_RULE_VERSION` | 2.6.0 | 2.6.0 | native-only indexing output unchanged; page-level revalidation is narrower |
| Schema | v17 | v17 | no schema change |

Generated V2 requalification manifests were re-baselined for the version bumps:
`snapshots/phase9-corrective`, `phase9-relationship`,
`phase9-schema-escalation` and `phase9-binding`. Old V2 plans fail their
identity/manifest checks rather than resume against the old adapter.

## 6. Legacy-to-current reproduction

`tests/test_offline_core1rd.py` constructs the legacy state (not an empty DB):
- a raster-only `S2` identity on sheet B, native dimension values/geometry;
- persisted `dimension_chains` rows labelled `evidence_origin=native` with
  `extractor_version=2.0.0`, `validation_status=validated`, no
  `evidence_admission_version`/`component_provenance`;
- a derived visual finding and an accepted human review, plus the old
  completed comparison event (version 1.2.0).

After closing and reopening the SQLite file:

1. `evidence_revalidation_pages` returns exactly the B page.
2. V1 and V2 `include_ocr=False` return no observation.
3. comparison is `deferred_evidence_incompatible`, with zero pairs considered.
4. the old finding is `machine_stale`, `confirmed_current=0`, and its accepted
   review/note survive.
5. the PDF places it in the stale bucket, not confirmed.
6. `index_run(limit=0)` simulates interruption: the page stays pending, the old
   chain remains non-current, and the review stays stale.
7. resume re-indexes the page with **zero** additional OCR engine calls; the
   stale chain is replaced by current evidence (none, because `S2` is OCR-only).
8. detection completes without re-creating the unsupported finding; the single
   historical finding remains accepted/stale, with no duplicate and no lost
   review.
9. repeating the operation performs no OCR inference and creates no duplicate.

## 7. Positive and regression controls

| Control | Result |
|---|---|
| Valid current OCR-assisted pair (native mark/context, OCR number) | admission version/provenance present, Level C chain, `v1_ocr_assisted` finding current, V2 native-only does not misclassify |
| Matching 500 vs 500 | no unsupported finding (existing 1R control) |
| Contradictory 500 vs 550 | existing advisory discrepancy (existing 1R control) |
| Native-only dimensions | unchanged V1/V2 observations; `evidence_revalidation_pages=[]`; second index `indexed_now=0` and no OCR call |
| Compatible OCR observation cache | version correction/revalidation performed **0** new inferences in deterministic and real pinned-model tests |
| Interrupted reanalysis | pending/partial; resumes to completion; no duplicate/lost history |
| OCR disabled | legacy OCR chain cannot become native; no OCR-only observation; old finding remains stale |

## 8. Measured synthetic cost

Two-page synthetic pair with one real OCR call cold:

| Measurement | Value |
|---|---:|
| Cold run (build/extract/index/detect) | 0.621 s |
| OCR engine calls cold | 1 |
| Pages total | 2 |
| Pages requiring revalidation | 1 |
| Warm revalidation of the affected page | 0.062 s |
| Pages indexed warm | 1 |
| OCR engine calls warm | 0 |

This is a bounded synthetic measurement. It is **not** a 500-drawing
performance result. The design intentionally avoids global re-indexing: only
pages carrying stale derived chain/annotation evidence are queued.

## 9. Review, coverage and reporting

- Historical accepted/rejected review rows are never deleted or rewritten.
- A legacy finding is stale/non-current, excluded from `confirmed_current` and
  `current_by_review_status`, and appears only in the stale PDF bucket.
- A corrected, materially identical supported finding can still refresh its
  existing fingerprint and preserve review history through the established
  contract; a materially different claim does not inherit it.
- Old native comparison rows carry `machine_stale=true`.
- `stale_evidence` is explicit in the review contract's native comparison and
  coverage projection; the PDF coverage label becomes `Hluta` when true.
- Detection/analysis coverage is partial while stale evidence remains.

## 10. Tests run

| Suite | Result |
|---|---|
| `tests/test_offline_core1rd.py` | **6 passed in 5.3 s** |
| Focused 1R/1R-C/tagged/comparison/contract/V2 set | 173 passed and 106 passed (two runs; one expected skip) |
| Real pinned-model OCR (`tests/test_offline_core1_real.py`, `.venv-ocr`) | **2 passed in 22.29 s** |
| Full Python suite | **2258 passed, 13 skipped in 909.05 s** (final rerun, including the regenerated V2 manifests) |
| Desktop | `npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy` (see §11) |
| Packaging PowerShell suites | see §11 |

## 11. Validation after documentation

| Command | Result |
|---|---|
| `python -m pytest tests -q` (full rerun after manifest re-baseline) | **2258 passed, 13 skipped in 909.05 s** |
| `npm run typecheck` | passed |
| `npm run test:layout` | **103/103 checks passed** |
| `npm run test:analysis` | passed (5 states) |
| `npm run test:analysis-copy` | passed (11 exact strings, 20 labels) |
| `desktop\packaging\workspace_paths.tests.ps1` | all scenarios passed |
| `desktop\packaging\release_publish.tests.ps1` | all scenarios passed (one environment-dependent symlink skip) |
| `desktop\packaging\qualification.tests.ps1` | all scenarios passed |
| `desktop\packaging\toolchain.tests.ps1` | all scenarios passed |

## 12. Files changed

Local commits (not pushed, not merged, not tagged):

| Commit | Subject |
|---|---|
| `63c9882` | `Offline Core 1R-D: invalidate legacy engineering evidence` |
| `5add667` | `Docs: record Offline Core 1R-D correction and verification` |

Production:

- `bim_engine/tagged_dimensions.py`
- `bim_engine/skill_dimension.py`
- `bim_engine/index_store.py`
- `bim_engine/indexing.py`
- `bim_engine/native_dimension_comparison.py`
- `bim_engine/review_contract.py`
- `bim_engine/report_pdf.py`
- `bim_engine/detection.py`
- `bim_engine/ocr_engineering_evidence.py`

Tests:

- `tests/test_offline_core1rd.py` (new)
- `tests/test_tagged_dimension_chains.py`
- `tests/test_stage4b2r_remediation.py`
- `tests/test_stage4b_p1_provenance.py`
- `tests/test_v2_corrective_e1_dimension_bridge.py`
- `tests/test_v2_relationship_reconciliation.py`

Generated/re-baselined:

- `snapshots/phase9-corrective/deepseek-requalification-manifest.json`
- `snapshots/phase9-relationship/deepseek-requalification-manifest.json`
- `snapshots/phase9-schema-escalation/deepseek-requalification-manifest.json`
- `snapshots/phase9-binding/deepseek-requalification-manifest.json`

Documentation: this record, `README.md`, `ARCHITECTURE.md`, `TESTING.md`,
`OPERATIONS.md`, `CHANGELOG.md`, `AGENTS.md`.

## 13. Safety confirmation

- No installed production database, `%LOCALAPPDATA%\Teikningayfirferd`,
  historical SLN21/DEMO21 run, paused user analysis, customer document,
  credential/DPAPI secret, recovery archive, installer/release artifact, cloud
  consent or provider setting was accessed or modified.
- No live DeepSeek or other provider call was made.
- No model download occurred.
- No production migration, push, merge, tag, package or release was performed.
- All tests used disposable synthetic databases under the pytest temporary
  directory or `%TEMP%`.

## 14. Remaining boundaries / not verified

- Not independently reviewed or certified.
- Not wired to the installed desktop bridge/installer; installed 0.7.9 and the
  normal desktop full-review OCR path remain unchanged.
- No production database migration/resume was performed or claimed.
- The 500-drawing performance claim is not made; only the bounded two-page
  synthetic measurement above is recorded.
- Rotated/skew collection qualification, V2 OCR consumption, Offline Core 2–5,
  installer construction and release remain out of scope.

## 15. Classification

**OFFLINE CORE 1R-D IMPLEMENTATION PASSED — READY FOR TARGETED INDEPENDENT RECHECK**

