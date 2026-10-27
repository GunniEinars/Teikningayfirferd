# CORE 3B — INDEPENDENT CROSS-REVISION ENGINEERING ACCEPTANCE

**Date:** 2026-10-27
**Role:** Independent Principal Engineering Software Validation Specialist,
Deterministic Evidence Architect and Windows Tauri/Python Acceptance Engineer
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Scope:** Independent acceptance of the uncommitted CORE 3B cross-revision
type-level comparison. This is a bounded acceptance review. No Core 3B source,
test, evidence or Git state was modified by this review. No push, merge,
installer, release or production-data operation was performed.

This document is an independent acceptance record. It is not the implementer's
evidence document and it does not claim human or organizational certification.

---

## 0. Executive result

The core comparator, projection, currentness, PDF/UI semantics and duplicate
handling are substantially sound. The valid two-revision, equal, three-revision,
unchanged-currentness and V1/V2 duplicate scenarios behaved correctly in the
production path.

However, the **identity proof admits two unsupported revision pairs**:

1. a pair whose base identity is only a **filename**, with no printed title-block
   drawing number; and
2. a pair whose title blocks carry **two competing printed drawing numbers** and
   whose persisted identity evidence explicitly records that ambiguity.

Both cases produced persisted `revision_dimension_change` findings, claimed
`engineering_complete=true` and `analysis_coverage.engineering_rules=complete`,
and described the pages as the same base drawing. That is a false admission of
a revision relationship and materially false engineering coverage.

The implementation is therefore **not accepted** as written. The narrow
identity-proof correction described in §11 is required before a new acceptance
pass.

---

## 1. Verified Git state and source integrity

Commands run from the authoritative root (`git rev-parse --show-toplevel`
returned the path above, not a stale accented sibling).

| Item | Value |
|---|---|
| Branch | `review/stage3-source-freeze-2026-10-23` |
| HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` |
| `HEAD^{tree}` | `1cb22145a87732e93533eb29441ca91b6809893c` |
| Parent / accepted checkpoint | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` / Core 3A checkpoint |
| Core 3B state | uncommitted working tree on top of the accepted Core 3A checkpoint |

The HEAD and tree match the accepted Core 3A checkpoint declared in the
assignment. The working tree contains the documented Core 3B change set.

**Modified tracked files (21):** `AGENTS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`,
`README.md`, `TESTING.md`, `bim_review_engine/bim_engine/constants.py`,
`detection.py`, `native_dimension_comparison.py`, `report_pdf.py`,
`review_contract.py`, `bim_review_engine/tests/test_stage4b_p1_provenance.py`,
`test_v2_comparison_pipeline.py`, `desktop/scripts/layout_contract_test.mjs`,
`desktop/src/i18n.ts`, `types.ts`, `views/nidurstodur.ts`,
`views/teikningayfirferd.ts`, `views/verkefni.ts`,
`snapshots/phase5h/phase5h-baseline-manifest.json`,
`snapshots/phase5i/phase5i-integrity.json`,
`snapshots/phase6d/code-registry-history.json`.

**Untracked files (5):** `CORE3B_IMPLEMENTATION_DECISION.md`,
`CORE3B_CROSS_REVISION_IMPLEMENTATION.md`,
`bim_review_engine/tests/_core3b_revision_fixture.py`,
`bim_review_engine/tests/test_core3b_cross_revision.py`, `snapshots/core3b/`.
The acceptance report itself is the only file added by this review.

Diffstat: 21 tracked files, **2,863 insertions, 54 deletions**. The diff was
inspected. It is confined to the documented V1 native comparison, contract,
PDF, desktop Results/project surfaces, version assertions, tests, Phase 5H/5I
rebaseline records and synthetic evidence. No Rust, packaging, schema,
provider, scheduler, OCR-model or installed-shell source changed.

**Version constants observed in the working tree:**

| Constant | Value |
|---|---|
| `CONTRACT_VERSION` | `1.21.0` |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | `1.6.0` |
| `SKILL_DIMENSION_CONSISTENCY_VERSION` | `1.7.0` |
| `CROSS_REVISION_COMPARISON_VERSION` | `1.0.0` |
| `REPORT_VERSION` | `1.5.2` |
| `COVERAGE_VERSION` | `1.6.0` (unchanged) |
| `INDEX_RULE_VERSION` | `2.6.0` (unchanged) |
| `SCHEMA_VERSION` | `18` (unchanged; no migration) |

**Phase 5H/5I integrity:** the raw `constants.py` SHA-256 is
`829d9d3e520437418548617127acbcfee5e312ccbd365f797a75d098da5307ee`, matching
`phase5h_changed_code_hashes` and the logged CORE 3B rebaseline. The Phase 5H
baseline manifest raw SHA-256 is
`8889ed55479ad2485976d877520f59a3ab440c337543398ca511f87d5936ecd3`, matching the
logged Phase 5I transition. `test_phase5h_quality_safeguards.py`,
`test_phase5i_frozen_artifacts.py`, `test_phase5j_runner.py` and
`test_phase5j1_corrections.py` passed (70 tests).

No source or test file was edited during this acceptance. Probe scripts were
created only under `%TEMP%\kilo` and used disposable synthetic databases.

---

## 2. Exact scenarios executed

All scenarios used the production `ProcessingController` / `IndexingController`
extraction and indexing path, the production `DetectionController.detect` path,
the production `review_contract`/`report_pdf` builders and real SQLite
persistence. Synthetic PDFs were built with the production-shaped CORE 3B
fixture or a temporary variant of it. No installed or production data was read
or written.

| # | Scenario | Result |
|---|---|---|
| 1 | Same printed number `21031-TC-902-20000-1`, issue A/B, 500/550 | 2 admitted pairs, 2 `revision_dimension_change` findings, coverage complete |
| 2 | Same printed number, issue A/B, 500/500 | 2 equal comparisons, 0 findings, coverage complete |
| 3 | Similar but different printed numbers `…-1`/`…-2`, issue A/B, 500/550 | 0 admitted, 2 `revision_pair_base_unproven`, 0 findings, partial coverage |
| 4 | Three printed revisions A/B/C, 500/550/600 | 6 considered, 4 admitted, 2 suppressed by the subject anchor, 4 findings, no chronology |
| 5 | Conflicting drawing type | 0 admitted, `revision_pair_context_mismatch`, partial coverage |
| 6 | No positive drawing context | 0 admitted, `revision_pair_context_unproven`, partial coverage |
| 7 | Different project number | 0 admitted, `revision_pair_project_unproven`, partial coverage |
| 8 | Missing revision | `revision_missing`, no finding, partial coverage |
| 9 | Placeholder revision (`0` in the issue field) | `revision_placeholder`, no finding, partial coverage |
| 10 | Unparseable revision (`B!`) | `revision_unparseable`, no finding, partial coverage |
| 11 | Ambiguous revision (second `revision` field injected) | `revision_ambiguous`, no finding, partial coverage |
| 12 | Embedded suffix `…-A41`/`…-A42` with distinct explicit issues A/B | 0 admitted, `revision_pair_base_unproven`, no finding, partial coverage |
| 13 | Embedded suffix `…-A41`/`…-A42` with the same explicit issue A | no revision pair; existing same-revision `conflicting_dimension` path unchanged (documented limitation) |
| 14 | Reversed input/file order | same attribution and values as scenario 1 |
| 15 | Repeated detection | 0 inserted, 2 refreshed, no duplicate |
| 16 | Source bytes changed after detection | source freshness `changed`, findings stale, current counts 0 |
| 17 | Original bytes restored | source freshness `current`, findings current again |
| 18 | Source file deleted | source freshness `missing`, findings stale, current counts 0 |
| 19 | Deleted source restored | source freshness `current`, findings current again |
| 20 | Fresh new run after a source change (500/550 → 500/600) | new run records 500/600; old run is stale; no obsolete claim revived |
| 21 | Quarantined same-subject chain (missing explicit mm declaration on one side) | 2 quarantine limitations, 0 findings, partial coverage |
| 22 | Failed cross-revision proof (injected failure) | `cross_revision_status=failed`, partial coverage, no finding |
| 23 | Different element marks | no shared subject, 0 findings, coverage complete |
| 24 | Same mark but incompatible width/depth property | no shared subject, 0 findings, coverage complete |
| 25 | Duplicate identical footprint chains | 2 findings, not 4 |
| 26 | **Filename-only base identity, no printed number** | **2 admitted pairs, 2 findings, coverage complete — unsupported admission** |
| 27 | **Two competing printed title-block numbers (ambiguous identity)** | **2 admitted pairs, 2 findings, coverage complete — unsupported admission** |

Scenario 26 details: two PDFs at
`one/21031-TC-902-20000-1.pdf` and `two/21031-TC-902-20000-1.pdf`, both with
the printed number field present as a label but **the printed number value
omitted**, and with explicit title-block project `77031`, issue `A`/`B`, type
`Grunnmynd` and scale `1:50`. The persisted identity rows were:

```text
full_identifier      = 21031-TC-902-20000-1
filename_identifier  = 21031-TC-902-20000-1
titleblock_identifier = None
agreement            = filename_only
revision             = A / B
```

The production path admitted both subjects, emitted two
`revision_dimension_change` findings (500/550 width and depth), persisted
`revision_pair.base_identifier=21031-TC-902-20000-1`, reported
`engineering_complete=true`, and stated “af sama grunnteikningi”. The number was
never printed on either drawing.

Scenario 27 details: two PDFs with the normal printed number
`21031-TC-902-20000-1` **and** a second competing “Nr. teikningar” value
(`99999-TC-902-20000-9` on A, `88888-TC-902-20000-8` on B). The persisted
identity rows were:

```text
full_identifier       = 21031-TC-902-20000-1
titleblock_identifier = 21031-TC-902-20000-1
agreement             = titleblock_only
evidence_json.ambiguity = "multiple competing title-block identifiers:
                          21031-TC-902-20000-1, 88888-TC-902-20000-8"
                          (or …, 99999-TC-902-20000-9)
```

The production path admitted both subjects and emitted two
`revision_dimension_change` findings, despite the identity layer explicitly
recording that each page has two competing printed numbers.

---

## 3. Revision identity and admission reconciliation

### 3.1 What is correctly enforced

`_revision_pair_proof` (`native_dimension_comparison.py`, around lines
651–734) correctly fails closed for:

- missing revision (`revision_missing`);
- placeholder revision (`revision_placeholder`);
- ambiguous revision fields (`revision_ambiguous`);
- unparseable revision (`revision_unparseable`);
- a different normalized identifier (similar numbers are not stripped or
  guessed);
- missing/ambiguous/conflicting project evidence;
- conflicting discipline, drawing type or drawing category;
- no positive drawing-context agreement;
- non-current persisted page/source identity.

The proof never strips an embedded revision suffix. The `…-A41`/`…-A42` pair
with distinct explicit issues A/B is refused as `revision_pair_base_unproven`.
The same-suffix pair with the same explicit issue A is not treated as a
cross-revision pair; it remains on the pre-existing same-revision path and is a
documented limitation.

### 3.2 The confirmed identity-proof gap

The proof uses `normalized_identifier` (the `full_identifier` primary) and an
`identity_ok` flag. In `_contexts` (around lines 1079–1083):

```python
identity_ok = bool(
    identity
    and str(identity.get("full_identifier") or "").strip()
    and agreement not in ("disagree", "ambiguous", "conflict")
)
```

Two problems follow:

1. **`agreement == "filename_only"` is accepted.** The identity layer
   (`drawing_identity.py`, around lines 1243–1251) explicitly says that
   `filename_only` is “useful but is not equivalent to a printed title-block
   confirmation.” `_PageContext` already carries `titleblock_identifier`, but
   `_revision_pair_proof` never requires it. A filename-only pair is therefore
   treated as a printed base drawing.
2. **Persisted identity ambiguity is not read.** The real identity agreement
   values are `agree`, `disagree`, `filename_only`, `titleblock_only` and
   `none`; there is no `"ambiguous"`/`"conflict"` agreement value. The actual
   ambiguity is stored in `drawing_identities.evidence_json` (`ambiguity:
   "multiple competing title-block identifiers: …"`). `_contexts` does not
   parse that evidence, so `identity_ok` remains true for a `titleblock_only`
   row with two competing printed numbers.

The result is that `_revision_pair_proof` admits both scenarios 26 and 27. This
is a deviation from the implementation document §3.2 (“The complete normalized
printed drawing number must be equal on both pages”; “non-conflicting
identity”), not an intentionally unsupported feature.

### 3.3 Required conservative behavior

The identity proof should fail closed unless both sides have a **printed,
unambiguous** title-block base identity. A minimal correction is to require:

- `titleblock_identifier` present and normalized-equal on both sides, or an
  equivalent `agreement` of `agree`/`titleblock_only` with a non-empty
  title-block identifier; and
- no persisted `evidence_json.ambiguity` (and no competing title-block
  identifiers) on either side.

The proof should also persist the identity provenance (`agreement`,
`titleblock_identifier`, `filename_only`, ambiguity) in the `revision_pair`
block so the resulting finding is traceable.

---

## 4. Comparator orientation and provenance proof

For the valid printed-number pair (scenario 1), the persisted records were
consistent:

- comparator orientation: ascending `page_uid`, not chronology;
- source A 500 mm → target B 550 mm (or the reverse, depending on page uid);
- `revision_pair.source`/`target` each carried the exact `page_uid`,
  `page_index`, `rel_path`, revision, value, raw value, unit, unit basis,
  `pdf_x`/`pdf_y`, `scale`, `chain_key`, evidence basis and validation status;
- `attribution_consistent=true`;
- `revision_order_known=false`,
  `revision_order_basis=not_established_by_authoritative_metadata`;
- `delta=50.0` with the finding/detail wording treating the sign as arithmetic,
  not chronology;
- the finding summary used both revisions and both readings, and explicitly
  said “ekki staðfest hönnunarvilla” and “krefst mannlegrar yfirferðar”.

The reversed-value case (A=550, B=500) preserved the same attribution: each
revision label stayed attached to the correct page, value and chain key; the
absolute difference remained 50 mm. Reversing the input file order did not
change the result because page ids are content-derived.

The **false-admission scenarios 26/27** keep the internal comparator
attribution self-check `true`, but the *base identity* attached to the pair is
not supported: in scenario 26 it is a filename, and in scenario 27 it is one of
two competing printed numbers. The self-check proves that values belong to the
two pages; it does not prove that the pages are revisions of the same base
drawing.

The `revision_pair` block does not currently persist `identity_agreement`,
`titleblock_identifier`, or the ambiguity evidence. That omission is part of
the traceability defect.

---

## 5. Three-revision pairing matrix

Scenario 4 (A=500, B=550, C=600; two subjects: width and depth):

| Subject | Candidate pair | Result | Values |
|---|---|---|---|
| width | C–A | admitted | 600 / 500 |
| width | C–B | admitted | 600 / 550 |
| width | A–B | suppressed by subject anchor | 500 / 550 (visible through C–A/C–B) |
| depth | C–A | admitted | 600 / 500 |
| depth | C–B | admitted | 600 / 550 |
| depth | A–B | suppressed by subject anchor | 500 / 550 (visible through C–A/C–B) |

Counts: 6 considered, 4 admitted, 2 suppressed by
`subject_anchor`; 4 persisted revision comparisons; 4 findings; no chronology
claim; no duplicate findings. The anchor was the lowest page uid (C in this
run), not the oldest revision.

The suppression follows the existing Stage 4B-2 subject-anchor rule: each
subject is compared against one deterministic anchor page, and every other
page is compared to that anchor. The suppressed A–B difference is not hidden:
both A=500 and B=550 appear in the admitted C–A and C–B findings, and the
contract note explicitly records that 2 indirect pairs were skipped while all
identifiable values of the subject were preserved (`pair_selection=subject_anchor`,
`cross_revision_pairs_suppressed_by_subject_anchor=2`).

**Limitation:** suppression is persisted as a pass-level rule/count and a
contract note, not as an individual per-pair suppression record. That is a
traceability limitation, not a correctness defect, because the suppressed pair
is redundant under the anchor rule.

---

## 6. V1/V2 duplicate and currentness reconciliation

- **Current revision changes counted once.** The changed GUI run persisted V1
  comparisons 1/2 (first pass), V2 comparisons 3/4, and current V1 comparisons
  5/6. The contract presented 2 current revision changes; the V2 rows were
  attached as duplicate provenance, not counted as current V2 findings.
- **Three-revision run.** The contract presented 4 current revision changes
  with `duplicate_claims` of 2/1/2/1 from the V2 pass; the durable V2
  `conflicting_dimension` rows remained in the database but were excluded from
  the current counts.
- **Stale V1 cannot absorb a current V2 claim.** The dedupe helpers skip
  `machine_stale` V1 items when building the canonical map. The focused test
  `test_v2_duplicate_projection_does_not_inflate_revision_counts` covers the
  stale-V1/current-V2 split and passes.
- **Current and stale counts are separate.** The contract exposes
  `current_count`/`stale_count`, `by_current_state`, and
  `current_revision_changes`; stale comparisons/findings are excluded from
  current totals.
- **Human review is preserved.** In the changed GUI database, finding 1 is
  `accepted` with note “CORE 3B GUI review: intentional revision change
  confirmed with design”; a repeat Full Review kept the same run and review.
  The focused test also preserves an accepted review across repeat detection
  and source mutation.
- **Source changes invalidate current findings.** Probe 16 marks the source
  `changed`, findings `machine_stale=true`, `current=0`, and
  `current_confirmation=false`; probe 17 restores the exact bytes and the
  findings return current (`machine_stale=false`; `current_confirmation` remains
  a human-review field). Probe 18/19 does the same for a deleted/restored
  source.
- **Fresh new run does not revive obsolete claims.** Probe 20 created a new run
  after changing B from 550 to 600. The new run recorded 500/600; the old run
  became stale with current 0. No 500/550 claim was revived.
- **V2 materialization authority is unchanged.** No V2 policy or materializer
  change was made. The dedupe is a read-side projection. The GUI “changed” and
  “three” runs show V2 provenance attached to the canonical revision change;
  the “unrelated” run retains the pre-existing V2 possible-conflict findings.

**Non-blocking limitation:** the unrelated printed-number pair (scenario 3)
still produces the pre-existing V2 `conflicting_dimension` findings while the
V1 cross-revision path refuses. That is documented V2 behavior and outside the
Core 3B materialization authority; it is not a new Core 3B finding.

---

## 7. Coverage and refusal reconciliation

| Case | `cross_revision_status` | Refusal/limitation | Coverage |
|---|---|---|---|
| Valid equal A/B 500/500 | `completed` | none | `complete` |
| Valid changed A/B 500/550 | `completed` | none | `complete` |
| Different printed numbers | `completed` | 2 × `revision_pair_base_unproven` | `partial` |
| Missing revision | `not_applicable` | existing `revision_missing` pair refusal | `partial` |
| Placeholder revision | `not_applicable` | existing `revision_placeholder` | `partial` |
| Unparseable revision | `not_applicable` | existing `revision_unparseable` | `partial` |
| Ambiguous revision | `not_applicable` | existing `revision_ambiguous` | `partial` |
| Context mismatch | `completed` | 2 × `revision_pair_context_mismatch` | `partial` |
| No positive context | `completed` | 2 × `revision_pair_context_unproven` | `partial` |
| Project mismatch/missing | `completed` | `revision_pair_project_unproven` | `partial` |
| Quarantined same-subject chain | `completed` | 2 quarantine limitations | `partial` |
| Failed proof | `failed` | execution failure | `partial` |
| No shared mark subject | `completed` (`no_shared_mark_subject`) | none | `complete` |
| **Filename-only identity** | **`completed`** | **none** | **`complete` (false)** |
| **Ambiguous identity** | **`completed`** | **none** | **`complete` (false)** |

The valid refusals persist their reasons in the report and comparison records,
and the existing pair-level refusal reason is preserved for compatibility. The
failed pass cannot claim full coverage. The quarantine path produces a
limitation, not a finding. Unsupported OCR-assisted evidence is refused by the
explicit `DIM_BASIS_NATIVE_TAGGED_CHAIN` check (`revision_pair_ocr_evidence_unsupported`);
a real OCR-assisted cross-revision fixture was **not** independently executed.

The two false-admission rows are the blocker: the pass reports full coverage
and produces a finding from an identity that the system itself cannot prove is
a printed, unambiguous base drawing.

---

## 8. Real Windows Tauri/WebView2 evidence

The implementer's disposable GUI roots still exist under
`%TEMP%\kilo\core3b\gui`. The four persisted SQLite databases were queried
read-only and compared with `snapshots/core3b/gui-verification.json`. They
match.

| Project | Persisted GUI state |
|---|---|
| Changed | run completed; V1 native visual runs completed at 02:28 and 03:23; V1 comparisons 1/2, V2 3/4, current V1 5/6; findings 1/2 `revision_dimension_change` (finding 1 accepted with review note), V2 3/4 durable but deduped; contract 2 current / 2 stale, 2 revision changes, coverage complete |
| Equal | V1 equal comparisons 1/2, V2 equal 3/4, current V1 5/6; 0 findings; coverage complete |
| Three | 4 first-pass V1 revision comparisons, 6 V2 comparisons, 4 current V1 comparisons; 4 revision findings with V2 duplicate claims; 2 suppressed pairs; coverage complete; no chronology claim |
| Unrelated | 2 V1 `not_comparable` refusals, 2 V2 `comparable_different`, 2 V2 `conflicting_dimension` findings; 0 revision changes; coverage partial |

The GUI JSON reports `provider_live=false`, `live_requests=0`,
`external_requests=0`, `mock_external_requests=0`, `images=0`,
`total_tokens=0`; no provider-usage table was present in the project
databases, and the persisted analysis-mode record reports no live or mock
provider usage. The Core 3B V1 path is local and deterministic; no cloud
consent or credential state was touched.

The implementer's `source-mutation-verification.json` records the actual
WebView2 warning after changing `rev-b.pdf`, and the warning disappearing after
restoring the exact bytes. The persisted contract independently confirms
`source_freshness=current` after restoration.

**NOT VERIFIED INDEPENDENTLY:** the live Tauri/WebView2 app was not re-launched
or re-clicked by this reviewer. The Results DOM text, the interactive review
control and the native Save As dialog were not re-exercised. The persisted GUI
databases, the production contract, the report builder, the UI source and the
static layout contract were inspected instead. The implementer's live-app claim
is therefore supporting evidence, not an independently reproduced GUI run.

---

## 9. Rendered PDF evidence

The four management/detailed PDF pairs in `snapshots/core3b/pdf/` were opened
with PyMuPDF and their extracted text inspected independently.

**Changed detailed PDF (10 pages):**
- contains “Breyting á málsetningu milli teikningaútgáfa”, “COLUMN TYPE S2”,
  both values 500 and 550, both revisions, both page locations, both chain
  keys, “Röð útgáfa er ekki staðfest”, “ekki staðfest hönnunarvilla” and
  “Mismunur að stærð: 50 mm (formerki er ekki túlkað sem tímaröð)”;
- does **not** contain “er hönnunarvilla” or “Misræmi í vídd”;
- the “nýrri” occurrences are the explicit negative statement that neither
  revision is asserted to be newer.

**Changed management PDF (5 pages):**
- contains “Breyting á málsetningu milli teikningaútgáfa”, the
  revision-change classification, “2 breyting(ar) krefjast mannlegrar
  yfirferðar” and the current/history note;
- does **not** contain “Misræmi í vídd” or “er hönnunarvilla”;
- intentionally presents classification/current counts rather than the exact
  per-side numeric readings. The exact readings are in the detailed PDF. This
  is a management-summary limitation, not a false claim.

**Equal PDF pair:** no revision-change finding, no “Misræmi í vídd”, no defect
label. The detailed PDF still contains the generic category header “Milli
útgáfa / breytingar 0 / Breyting milli útgáfa — ekki hönnunarvilla”, which is a
category count of zero, not a finding.

**Three detailed PDF:** contains 500, 550 and 600, the order limitation, the
revision block and the history row; no “Misræmi í vídd”.

**Unrelated PDF pair:** the V1 cross-revision refusal is present (“hafnað”) and
there is no `revision_dimension_change`/`revision_change` classification. The
detailed PDF contains two “Misræmi í vídd” occurrences from the pre-existing V2
possible-conflict findings; this is the documented V2 limitation, not a Core 3B
revision-change finding. The management PDF contains no revision-change or
defect classification.

The native Save As dialog was not automated; the PDFs were rendered by the
production report builder from the persisted GUI runs.

---

## 10. PASS / FAIL / NOT VERIFIED matrix

| Requirement | Result | Evidence |
|---|---|---|
| Baseline HEAD/tree match accepted Core 3A checkpoint | **PASS** | `git rev-parse`, `git cat-file -p HEAD` |
| Working-tree/diff/untracked state recorded | **PASS** | `git status`, `git diff --stat` |
| No source/Git alteration during acceptance | **PASS** | only this report added |
| Phase 5H/5I integrity and version constants | **PASS** | hash check + 70 tests |
| Same complete normalized **printed** base drawing number | **FAIL** | filename-only pair admitted (scenario 26) |
| Unambiguous base identity | **FAIL** | two competing printed numbers admitted (scenario 27) |
| Distinct complete explicit revisions | **PASS** | missing/placeholder/ambiguous/unparseable refused |
| Same project identity | **PASS** | project mismatch/missing refused |
| Positively compatible discipline/type/category | **PASS** | mismatch/no-context refused |
| Current source verification | **PASS** | `source_ok`; stale/current and unavailable-source behavior verified |
| Explicit matching engineering subject | **PASS** | shared-mark edge; different mark/property no subject |
| Placeholder/missing revision treatment | **PASS** | focused tests + probes |
| Similar but different printed identifiers refused | **PASS** | scenario 3 |
| Embedded revision suffix without base proof refused | **PASS** | scenario 12; same-issue suffix is existing behavior (limitation) |
| Equal values → completed equal, no finding | **PASS** | scenario 2; GUI equal DB; PDFs |
| Changed values → `revision_dimension_change`/`revision_change`/`inquiry` | **PASS** | persisted findings, contract, PDFs, GUI |
| Correct Icelandic non-defect wording | **PASS** | finding/contract/PDF/UI strings |
| Correct absolute numeric difference | **PASS** | 50 mm in finding/detail/PDF |
| Both explicit revisions and both values | **PASS** | persisted `revision_pair`, detailed PDF |
| `revision_order_known=false` / no chronology | **PASS** | probes, three-revision run, UI/PDF |
| 500/550 and 550/500 orientation | **PASS** | focused test + probe |
| Reversed input/file enumeration | **PASS** | scenario 14 |
| Three-revision bounded pairing | **PASS** | 6/4/2 matrix; 4 findings; no duplicate |
| No valid comparison silently lost by suppression | **PASS** (subject-anchor rule) | values visible via anchor findings; suppression count/note persisted |
| Per-pair suppression reason persisted | **NOT VERIFIED** | only pass-level `subject_anchor`/count/note, no per-pair record |
| Repeated detection / no duplicate | **PASS** | scenario 15 |
| V1/V2 current revision-change dedupe | **PASS** | changed/three GUI DBs; helper test |
| V2 provenance attached without duplicate current finding | **PASS** | `duplicate_claims`; current V2 finding count 0 in changed/three |
| Stale V1 cannot absorb current V2 | **PASS** | helper test; stale guards |
| Current/stale counts separate | **PASS** | contract `current_count`/`stale_count` |
| Human review preserved | **PASS** | accepted GUI finding; focused test |
| Source change stales findings; restore restores current | **PASS** | freshness probe; GUI mutation evidence |
| Fresh new run does not revive obsolete claim | **PASS** | scenario 20 |
| V2 materialization authority unchanged | **PASS** | no V2 policy change; V2 rows durable/deduped |
| Valid equal/changed coverage complete | **PASS** | scenarios 1/2 |
| Unproven base/missing/placeholder/ambiguous/context/project refused with accurate reasons | **PASS** | scenarios 3, 5–12, 21, 22 |
| Failed execution never claims complete coverage | **PASS** | scenario 22 |
| Unsupported evidence never fabricates a finding | **PASS** | quarantine/OCR/incompatible paths; OCR real pair **NOT VERIFIED** |
| OCR-assisted cross-revision refused | **PASS** by code inspection; **NOT VERIFIED** with a real OCR pair | `DIM_BASIS_NATIVE_TAGGED_CHAIN` check |
| Multiple ambiguous subject candidates | **NOT VERIFIED** | existing chain-extractor gates; no independent multi-valued same-subject fixture |
| Unrelated invalid historical evidence does not falsely incomplete | **PASS** for different marks/quarantine filters | scenarios 21, 23, 24 |
| **False admission of unrelated revisions** | **FAIL** | scenarios 26 and 27 |
| **Materially false engineering coverage** | **FAIL** | scenarios 26/27 report `complete` |
| **Persisted base identity is traceable/proven** | **FAIL** | `revision_pair` lacks identity provenance; base can be filename/ambiguous |
| Results identifies both revisions and values | **PASS** by code/static contract; live DOM **NOT VERIFIED** | `nidurstodur.ts`, layout 114/114 |
| Results never labels a revision change as a possible defect | **PASS** by code/static contract; live DOM **NOT VERIFIED** | UI grouping subtracts revision changes; i18n |
| Management and detailed PDFs preserve semantics | **PASS** (detailed exact; management summary-level) | extracted PDF text |
| No external provider/cloud/network dependency | **PASS** | GUI JSON counts; no provider tables |
| Focused Core 3B tests | **PASS** | 21 passed |
| Neighboring Python regressions | **PASS** | 109 + 70 + 50 passed |
| Desktop typecheck / layout | **PASS** | typecheck clean; 114/114 |
| Full Python/Rust/packaging suites | **NOT VERIFIED** | not required by this bounded acceptance; no source change by reviewer |
| Installed/frozen Windows shell qualification | **NOT VERIFIED** | explicitly out of scope |
| Native Save As dialog | **NOT VERIFIED** | not automated |
| Real customer-drawing accuracy | **NOT VERIFIED** | synthetic-only evidence |

---

## 11. Confirmed blockers

### B-1 — Filename-only base identity is admitted as a printed drawing identity

**Reproduced.** Two synthetic PDFs in different folders with the same filename
`21031-TC-902-20000-1.pdf`, no printed title-block number value, explicit
issues A/B, same project/type/scale, values 500/550:

- the persisted identity rows report `agreement=filename_only` and
  `titleblock_identifier=None`;
- the production detection path admits both width and depth subjects;
- two `revision_dimension_change` findings are persisted with
  `revision_pair.base_identifier=21031-TC-902-20000-1`;
- the contract and report state the pages are the same base drawing;
- `engineering_complete=true` and coverage `complete`.

This violates the stated admission rule (“the complete normalized **printed**
drawing number must be equal”) and the identity layer's own distinction that
`filename_only` is not a printed title-block confirmation. It is a false
admission of a base-drawing relationship.

**Root cause:** `_revision_pair_proof` checks `normalized_identifier` and
`identity_ok`; `identity_ok` accepts `agreement=filename_only`; the existing
`_PageContext.titleblock_identifier` is never required or compared.

### B-2 — Persisted identity ambiguity is ignored

**Reproduced.** Two synthetic PDFs with the common printed number
`21031-TC-902-20000-1` and a second competing “Nr. teikningar” value on each
page (`99999-…` / `88888-…`), explicit issues A/B, values 500/550:

- the persisted identity evidence explicitly records
  `ambiguity="multiple competing title-block identifiers: 21031-…, 88888-…"`
  (and `…, 99999-…`);
- `agreement` is `titleblock_only`, so `identity_ok` remains true;
- the production path admits both subjects and persists two
  `revision_dimension_change` findings with coverage `complete`.

This violates the stated “non-conflicting/ambiguous identity” admission rule.
The `identity_ok` string check for `"ambiguous"`/`"conflict"` never matches a
real `drawing_identities.agreement` value; the actual ambiguity is in
`evidence_json`, which `_contexts` does not read.

**Root cause:** `_contexts`/`identity_ok` do not consult
`drawing_identities.evidence_json.ambiguity` (or the pass-scoped identity
snapshot), and `_revision_pair_proof` accepts a selected primary number even
when the identity layer says the page has competing printed numbers.

### B-3 — False coverage and incomplete identity provenance (consequence)

Both false admissions report `engineering_complete=true` and
`analysis_coverage.engineering_rules=complete`, and persist a `revision_pair`
whose `base_identifier` is a filename or one of two competing printed numbers.
The `revision_pair` block does not record `identity_agreement`,
`titleblock_identifier`, `filename_only`, or the ambiguity evidence. Results
and both PDFs would therefore present a machine claim of “same base drawing”
that the persisted identity evidence does not support.

### Required correction boundary (for the next authorized slice)

This is a narrow identity-proof correction, not a new feature:

1. Require a printed, unambiguous title-block base identity on both sides:
   `titleblock_identifier` present and normalized-equal, or an equivalent
   `agreement=agree`/`titleblock_only` with no persisted ambiguity.
2. Read and honor `drawing_identities.evidence_json.ambiguity` (and the
   pass-scoped identity snapshot where applicable). An ambiguous identity must
   fail closed with an explicit refusal; it must not be downgraded to the
   selected primary number.
3. Persist the identity provenance in the `revision_pair` block
   (`agreement`, `titleblock_identifier`, `filename_only`, ambiguity) so the
   finding is traceable.
4. Add production-path regression tests for:
   - filename-only, no printed number, same filename in different folders;
   - two competing printed numbers, same selected primary;
   - the existing valid titleblock-only pair and the printed-number negatives
     must remain unchanged.
5. Do not change the comparator, schema, V2 materialization policy, OCR
   admission, scheduler, provider boundary, or the accepted same-revision
   behavior. Re-run the focused and neighboring suites, the identity tests,
   and the PDF/contract checks after the correction.

No source fix was applied during this acceptance.

---

## 12. Remaining limitations and next development boundary

The following are known, documented and **not** the basis of the rejection:

- unsupported embedded revision-suffix grammar (`…-A41`/`…-A42` without
  independent explicit revision evidence);
- no verified revision chronology (`revision_order_known=false`);
- type-level rather than physical-instance matching;
- OCR-assisted cross-revision evidence is refused;
- no real customer-drawing accuracy validation (synthetic-only evidence);
- no installed/frozen Windows shell qualification;
- no native Save As automation;
- management PDF is count/classification-level and does not repeat every
  numeric reading;
- the pre-existing V2 path can still record its own possible conflicts for a
  similar but unproven printed-number pair;
- the three-revision subject anchor persists a suppression count/rule, not an
  individual per-pair suppression record;
- multi-page source files are not the clean case: `_contexts.source_ok`
  requires the page hash to equal the run-file hash, so a multi-page revision
  source is refused rather than compared; that behavior was not separately
  qualified;
- a real OCR-assisted cross-revision pair and a multi-valued same-subject chain
  were not independently exercised.

**Next boundary:** do not begin Core 3C, do not activate V2 Pause, do not
package or release. The only appropriate next step is the narrow identity-proof
correction above, followed by a new independent acceptance pass. No Core 3B
local checkpoint should be treated as accepted until B-1/B-2/B-3 are closed.

**Verdict:**

**B — CORE 3B NOT ACCEPTED — SPECIFIC CONFIRMED BLOCKER**
