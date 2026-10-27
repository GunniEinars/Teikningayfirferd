# CORE 3B — EVIDENCE-SAFE CROSS-REVISION ENGINEERING COMPARISON

Implementation, qualification and limitations record.

**Status:** implemented in source, uncommitted, unreleased and **not independently
reviewed**. This document is the implementer's evidence, not an independent
acceptance, certification or release authorization.

> **CORE 3B-R supersedes the identity-admission part of this record.** The
> independent review confirmed that a filename-only identity and a persisted
> competing-titleblock ambiguity could still be admitted. CORE 3B-R requires the
> complete, unambiguous printed title-block identifier on both pages, records
> `revision_pair.identity_evidence`, refuses missing/ambiguous printed identity
> explicitly and keeps coverage partial. See
> `CORE3BR_IDENTITY_CORRECTION.md`. The comparator, revision-change semantics,
> V2 authority and all other Core 3B behavior described here remain in force.

---

## 1. Verified baseline and final Git state

| Item | Value |
|---|---|
| Authoritative repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Baseline HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` |
| Baseline tree | `1cb22145a87732e93533eb29441ca91b6809893c` |
| Baseline commit | `Core3A: checkpoint accepted` |
| Final state | working tree modified/untracked; **no commit, push, merge, release or install** |

The required decision document `CORE3B_IMPLEMENTATION_DECISION.md` was read,
preserved and not overwritten. It remains untracked.

Changed/added files at the final state:

```text
 M AGENTS.md
 M ARCHITECTURE.md
 M CHANGELOG.md
 M README.md
 M TESTING.md
 M bim_review_engine/bim_engine/constants.py
 M bim_review_engine/bim_engine/detection.py
 M bim_review_engine/bim_engine/native_dimension_comparison.py
 M bim_review_engine/bim_engine/report_pdf.py
 M bim_review_engine/bim_engine/review_contract.py
 M bim_review_engine/tests/test_stage4b_p1_provenance.py
 M bim_review_engine/tests/test_v2_comparison_pipeline.py
 M desktop/scripts/layout_contract_test.mjs
 M desktop/src/i18n.ts
 M desktop/src/types.ts
 M desktop/src/views/nidurstodur.ts
 M desktop/src/views/teikningayfirferd.ts
 M desktop/src/views/verkefni.ts
 M snapshots/phase5h/phase5h-baseline-manifest.json
 M snapshots/phase5i/phase5i-integrity.json
 M snapshots/phase6d/code-registry-history.json
?? CORE3B_IMPLEMENTATION_DECISION.md
?? CORE3B_CROSS_REVISION_IMPLEMENTATION.md
?? bim_review_engine/tests/_core3b_revision_fixture.py
?? bim_review_engine/tests/test_core3b_cross_revision.py
?? snapshots/core3b/
```

No installed application, `%LOCALAPPDATA%\Teikningayfirferd`, production
database, historical SLN21/DEMO21 project, credential, DPAPI or cloud-consent
state was read or written. The GUI qualification used disposable synthetic roots
under `%TEMP%\kilo\core3b\gui`.

---

## 2. Exact existing architecture reused

CORE 3B does **not** add a second comparison engine, relationship graph,
evidence store, finding pipeline, parser, scheduler or orchestrator. It extends
the existing V1 path:

| Existing owner | Reuse |
|---|---|
| `tagged_dimensions.add_shared_element_edges` | Creates the existing `shared_element_mark` edge and its shared element/property set. |
| `native_dimension_comparison._edge_subjects` | Derives the value-independent `(element, property, direction)` subject from that edge. |
| `native_dimension_comparison._admitted_observations` / `native_tagged_dimension_observations` | Supplies the native validated printed-mm S-chain observations. |
| `native_dimension_comparison._PageContext.refusal_for_pair` | Keeps the historical identity/source/project/revision refusal order and reasons. |
| `skill_dimension.compare_dimension_pairs` | Decides equal, different and incompatible. No numerical logic was copied. |
| `visual_comparisons` / `VisualStore.record_comparison_once` | Persists the comparison record through the existing durable store. |
| `visual_findings` / `VisualStore.upsert_visual_finding` | Persists the advisory finding through the existing fingerprint/review lifecycle. |
| `review_contract` | Projects comparisons, findings, coverage, currentness, human review and staleness. |
| `report_pdf` | Renders both existing report experiences. |
| `detection.DetectionController.detect` | Runs the comparison after indexing; no new job or phase. |

The new code is an admission proof (`drawing_revision_of`) and a projection
classification. It does not change `compare_dimension_pairs`, the V2 planner,
V2 materialization authority, the OCR engine or the schema.

---

## 3. Revision identity and admission logic

### 3.1 What is read

The proof uses only persisted title-block / run evidence already used by the
existing V1 comparison:

- `drawing_identities.full_identifier`, `normalized_identifier`,
  `titleblock_identifier`, `agreement`, `drawing_type`, `drawing_category`,
  `discipline`, `scale`;
- title-block issue/revision fields through the existing `_revision_evidence`;
- title-block `project_number` through the existing `_project_evidence`;
- `pages` / `run_files` current-source evidence;
- `dimension_chains` validated native observations and the existing
  `shared_element_mark` graph.

### 3.2 Admission requires

1. **Same unambiguous base drawing identity.** The complete normalized printed
   drawing number must be equal on both pages. The code never strips a guessed
   suffix and never treats a similar number as the same base.
2. **Two explicit, complete, valid revision identifiers** from the existing
   issue/revision field parser, distinct from each other, not missing, not
   placeholder and not ambiguous.
3. **Same project** (`project_number` normalized, unambiguous, equal).
4. **Compatible drawing purpose/context.** No conflicting discipline, drawing
   type or drawing category, and at least one of those fields positively agrees.
   Missing context fails closed (`revision_pair_context_unproven`).
5. **Verified source/page identity.** Non-conflicting identity, current
   `pages.sha256 == run_files.sha256`, content-derived page id and
   `extraction_status=extracted`.
6. **A value-independent shared subject.** The existing explicit element mark,
   element class, property and direction from the `shared_element_mark` edge.
   The compared value is not part of the correspondence key.
7. **Compatible property/unit semantics.** Both sides must be admitted native
   `DIM_BASIS_NATIVE_TAGGED_CHAIN` observations with the existing printed-mm
   basis. OCR-assisted cross-revision is refused in this slice.
8. **A current native chain on each side.** The predecessor (Stage 4B-2) and
   chain-freshness gates remain in force.

### 3.3 What is refused

| Condition | Result |
|---|---|
| Missing/empty revision | `revision_missing` (existing) |
| Known placeholder | `revision_placeholder` (existing) |
| Multiple/conflicting issue fields | `revision_ambiguous` (existing) |
| Unparseable revision | `revision_unparseable` (existing) |
| Missing/ambiguous project | `project_missing` / `project_ambiguous` (existing) |
| Different revisions, base not proven | historical `revision_mismatch`; additive `revision_pair_base_unproven` |
| Different revisions, context conflict | historical `revision_mismatch`; additive `revision_pair_context_mismatch` |
| No positive context | `revision_pair_context_unproven` |
| Identity/source/project not proven | corresponding additive reason |
| OCR-assisted side | `revision_pair_ocr_evidence_unsupported` |
| Not current source | existing `source_*` refusal |
| Missing observation / quarantined chain | existing refusal or cross-revision quarantine limitation |
| No shared mark / incompatible property or direction | no candidate subject; no finding |

### 3.4 Embedded revision suffix — explicit limitation

A common real-world drawing number embeds the revision, for example
`21031-TC-902-20000-1-00-A41` in revision A and `…-A42` in revision B. The
existing identifier grammar’s explicit `REV`/`R` suffix is not used here, and
CORE 3B does **not** strip `A41`/`A42`. Such a pair has different full printed
numbers, so it remains `revision_mismatch` even when the issue fields differ.
This is deliberate: inventing a base by stripping the last segment could pair
unrelated drawings. Supporting that grammar requires a separate, independently
reviewed base-identity proof.

The supported case is the same complete printed number with distinct explicit
issue/revision fields (for example both sheets print
`21031-TC-902-20000-1`, issue `A` and issue `B`).

---

## 4. Engineering semantics of revision changes versus defects

CORE 3B distinguishes three concepts:

| Concept | CORE 3B treatment |
|---|---|
| **A. Revision change** — two explicitly identified revisions of the same base drawing carry different supported measurements for the same type-level subject | Persisted and projected as `revision_dimension_change`, confidence `revision_change`, severity `inquiry`. It is a documented design-change question, not an automatic defect. |
| **B. Supported engineering contradiction** — two contemporaneously authoritative sources make incompatible claims about the same subject | The existing same-revision `conflicting_dimension` path is unchanged. CORE 3B does not infer a contradiction from differing revision values. |
| **C. Insufficient revision evidence** — identity, base, source, subject or evidence correspondence is ambiguous | Refused or quarantined; no finding is fabricated; coverage is partial. |

The revision-change text says explicitly that the value differs between two
explicit revisions, that this is not a confirmed design error, that neither
revision is asserted to be newer or correct, and that a human must decide
whether the change is intentional. It never says “Hönnunarvilla” or “Ósamræmi
sem þarf að leiðrétta”.

A changed comparison is persisted in the existing `conflicting_dimension`-shaped
comparison record (so the evidence store and lifecycle are unchanged) but is
projected with `classification=revision_change`, category
`revision_dimension_change`, and a distinct fingerprint (`vfind-revision-change`)
so it does not merge with a same-revision or V2 contradiction.

---

## 5. Comparator orientation and provenance proof

The comparator sorts observations by `(page_uid, value, raw_value)`; its
`source`/`target` are therefore **ascending page uid**, not revision age. CORE
3B preserves that orientation and never invents chronology.

The persisted `revision_pair` block records:

- `kind=drawing_revision_of`, its basis/version and
  `advisory_authority=advisory_type_level_revision_change`;
- `base_identifier` and normalized base;
- both sides with page uid/index, relative path, printed identifier, explicit
  revision, project, drawing type/category, discipline and scale;
- `revision_order_known=false` and
  `revision_order_basis=not_established_by_authoritative_metadata`;
- `comparator_orientation=ascending_page_uid`;
- per-side exact `value`, `raw_value`, `unit`, `unit_basis`, `pdf_x`/`pdf_y`,
  `chain_key`, `scale`, evidence basis and validation status;
- `element_identifier`, `property_name`, `direction`;
- `attribution_consistent`, a stored self-check that the side page/value/unit/
  chain key equals the actual comparator anchor.

The read path (`_revision_proof_for_comparator`) swaps the proof only when both
page ids prove the swap; otherwise it discards the proof. The contract projection
(`_revision_pair_finding_projection`) independently re-checks the same anchors
and reports `attribution_consistent=false` rather than pairing a revision label
with a reading from another revision.

Proof:

- `test_changed_cross_revision_values_are_revision_changes_not_defects` asserts
  both sides’ revision/value/page/chain-key attribution.
- `test_reversed_input_order_and_reversed_value_orientation_preserve_attribution`
  uses revision A=550 and B=500 (the opposite of a naïve “A is old” or “A is
  source” assumption) and still attributes every value and chain key correctly.
- `test_three_revisions_have_no_chronology_and_bounded_pairs` asserts
  `revision_order_known=false` and that no summary claims “nýrri”/“eldri”.

---

## 6. New result classification

| Field | Value |
|---|---|
| Category | `revision_dimension_change` |
| Confidence | `revision_change` (“Greind breyting milli útgáfa”) |
| Severity | `inquiry` |
| Comparison pipeline | `v1_cross_revision` |
| Scope | `cross_revision_type_level` |
| Correspondence basis | `explicit_element_mark+shared_element_mark_edge+drawing_revision_of` |
| Advisory authority | `advisory_type_level_revision_change` |
| Finding key | `vfind-revision-change` + base + both revisions |
| Equal value | completed `comparable_equal`, no finding |
| Different value | revision-change advisory, requires human review |
| Incompatible | `not_comparable`, no fabricated finding |

Title concept: “Breyting á málsetningu milli teikningaútgáfa (breidd) —
gerðarstig”.

Summary concept: “Málsetning COLUMN TYPE S2 (breidd) er 500 mm í útgáfu A en
550 mm í útgáfu B af sama grunnteikningi (21031-…). Þetta er breyting milli
útgáfa, ekki staðfest hönnunarvilla, og krefst mannlegrar yfirferðar.”

The detailed text adds the base drawing, both page locations, both chain keys,
the absolute numeric difference (for example “Munur að stærð: 50 mm”) with an
explicit note that the sign is not a revision chronology, the revision-order
limitation, the native evidence basis, the type-level scope and the explicit
non-defect limitation. The Results review panel also uses a revision-specific
trust note rather than the generic “possible discrepancy” note.

---

## 7. Refusal and coverage behavior

The pass adds additive cross-revision accounting under the existing
`native_dimension_comparison` report and contract:

- `cross_revision_status` (`completed`, `not_applicable`, `not_evaluated`,
  `failed`);
- `cross_revision_pairs_considered`, `_admitted`, `_refused`,
  `_suppressed_by_subject_anchor`;
- `cross_revision_equal_comparisons`, `_different_comparisons`,
  `_incompatible_comparisons`;
- `cross_revision_findings_inserted/_refreshed`;
- `cross_revision_quarantined_candidates`;
- `cross_revision_refusal_counts` and bounded examples;
- `cross_revision_limited`.

Coverage rules:

- `completed` / `not_applicable` are neutral; a legacy report without the key is
  neutral.
- Any explicit `failed`/`not_evaluated`/other state is an engineering gap.
- A refusal or a quarantine makes `engineering_complete` false and
  `analysis_coverage.engineering_rules=partial`.
- A failed native pass reports `cross_revision_status=failed` and cannot be
  projected as full coverage.
- Unrelated drawings with no proven pair are not treated as a cross-revision
  requirement. The pass does not globally penalise a project merely for
  containing unrelated historical or placeholder revision data.
- A quarantined same-subject chain on a proven revision pair is counted once per
  `(pair, subject)` as a limitation, never as a finding.
- The existing duplicate-number Phase 3 warning is **not** reclassified in this
  slice; it remains a warning the explicit revision pair can explain.

Differentiation is therefore explicit: not applicable, no supported pair,
unproven base, ambiguous revision, project/context/source refusal, unsupported
subject, missing/quarantined evidence, valid equal, valid changed, incompatible,
failed execution.

---

## 8. Regression tests

### 8.1 Focused CORE 3B suite

`bim_review_engine/tests/test_core3b_cross_revision.py` — **21 tests**:

1. Equal A/B 500/500 → 2 equal comparisons, no finding.
2. Changed A/B 500/550 → 2 `revision_dimension_change` findings, not
   `conflicting_dimension`, with both revisions/values/chain keys.
3. Reversed input and reversed value orientation (A=550, B=500) preserve
   attribution; no chronology claim.
4. Context mismatch → no admission, no finding, partial coverage.
5. Ambiguous revision evidence → refusal, no finding, partial coverage.
6. Missing revision → `revision_missing`, no finding.
7. Placeholder revision → `revision_placeholder`, no finding.
8. Similar-looking but unproven identifiers → `revision_pair_base_unproven`,
   historical `revision_mismatch`, no finding, partial coverage.
9. Different element marks → no shared subject, no finding, complete coverage.
10. Same mark but incompatible width/depth property → no shared subject.
11. Duplicate footprint chains → 2 findings, not 4.
12. Supported `0.5 m → 500 mm` normalization; non-length family not comparable.
13. Same-revision `…-A41`/`…-A42` remains `conflicting_dimension` with
    `pipeline=v1_native`, no `revision_pair`.
14. Quarantine on one revision → 2 quarantine limitations, no finding, partial
    coverage.
15. Three revisions A/B/C → 4 current revision changes, 2 pairs suppressed by
    the subject anchor, no chronology claim.
16. Source mutation → stale/withheld current confirmation, accepted review
    preserved.
17. Repeat detection → no duplicate findings/comparisons.
18. Accepted human review → preserved across repeat detection.
19. Failed proof injection → `cross_revision_status=failed`, partial coverage,
    no fabricated finding.
20. V2 duplicate projection → V2 claim attached as provenance, not counted
    twice; a stale V1 claim does not absorb a current V2 claim.
21. Contract + both rendered PDFs → revision classification, values, exact
    locations/chain keys, order limitation, history row, no defect label.

`tests/_core3b_revision_fixture.py` builds the synthetic sheets. It contains no
client drawing content.

### 8.2 Neighbouring regressions

The following were run and passed:

- `test_stage4b2_native_dimension_comparison.py` (existing same-revision
  cross-sheet behavior, V1/V2 collapse, source/project/revision gates).
- `test_stage4b2r_remediation.py`, `test_stage4b_p1_provenance.py`.
- `test_core3a_cross_view.py`, `test_core3ar_correction.py`,
  `test_core3af_failure_propagation.py`,
  `test_core3a_v1_v2_materialization.py`.
- `test_offline_core1rd.py`, `1re`, `1rf`, `1rg`, `test_offline_core2rf.py`.
- `test_v2_comparison_pipeline.py`, `test_v2_native_level_comparison.py`,
  `test_v2_native_pdf_evidence.py`, `test_v2_corrective_localized_contract.py`.
- `test_reporting.py`, `test_report_export_honesty.py`, `test_phase5d_report.py`,
  `test_phase5c_review.py`, `test_review_inventory.py`,
  `test_drawing_set_review.py`.
- `test_detection.py`, `test_drawing_identity.py`,
  `test_tagged_dimension_chains.py`, `test_phase9_cross_drawing.py`.
- `test_phase5i_frozen_artifacts.py`, `test_phase5h_quality_safeguards.py`,
  `test_phase5j_runner.py`, `test_phase5j1_corrections.py`.

### 8.3 Full suites

| Suite | Result |
|---|---|
| Python `python -m pytest tests -q` | **2370 passed, 14 skipped** |
| Desktop `npm run typecheck` | clean |
| Desktop layout / localization / analysis / analysis-copy | passed (layout contract includes 5 CORE 3B checks) |
| Rust `cargo test` | **165 passed, 1 ignored** |
| Packaging workspace paths / release publish / qualification / toolchain | passed |

The Phase 5H tracked `constants.py` hash was re-baselined twice through the
logged Phase 5H/5I mechanism (CORE 3B vocabulary constants, then the V1
dimension skill version 1.6.0 → 1.7.0). The final tracked hash is
`829d9d3e520437418548617127acbcfee5e312ccbd365f797a75d098da5307ee`; the
baseline-manifest hash is
`8889ed55479ad2485976d877520f59a3ab440c337543398ca511f87d5936ecd3`, matching
the Phase 5I integrity record. No Phase 5F/5G evaluation artifact changed.

---

## 9. Real Tauri/WebView2 proof

The actual source Tauri/WebView2 development app was launched with:

```text
BIM_APP_ROOT=%TEMP%\kilo\core3b\gui\app
BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\core3b\gui\engine
WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\core3b\webview2
BIM_V2_DEV=1
BIM_DEBUG_WS_PORT=9333
npm run tauri dev
```

Four isolated synthetic projects were registered and exercised through the
normal offline Full Review action (`Innbyggt verkfræðigreiningarlag (heild)`):

| Project | Pages / revisions | Observed result |
|---|---|---|
| `CORE3B Changed` | same number, A/B, 500/550 | 2 current revision changes; 2 stale history comparisons; 2 current findings (one accepted review preserved, one unreviewed); 1 Phase3 duplicate-number warning; 0 current V2 duplicates |
| `CORE3B Equal` | same number, A/B, 500/500 | 2 current equal comparisons; 0 visual findings; no false discrepancy; partial overall coverage only because OCR/V2 limitations remain |
| `CORE3B Three` | same number, A/B/C, 500/550/600 | 4 current revision changes; 2 pairs suppressed by the subject anchor; 4 findings; no chronology claim |
| `CORE3B Unrelated` | `…-1`/A and `…-2`/B, 500/550 | 0 revision changes; 2 `revision_pair_base_unproven` refusals; partial coverage; V2 still reports its 2 existing possible conflicts |

The Results view showed:

- a distinct `Breytingar milli útgáfa` card and filter;
- `Mögulegur munur 0` for the changed revision project (not 2);
- row identity `21031-… · Útgáfa A → 21031-… · Útgáfa B`;
- a `Saga (úrelt)` badge and a “2 eldri samanburður er varðveittur sem saga…”
  note after the skill-version change;
- a revision-specific review trust note, not the generic “possible
  discrepancy” note;
- detail rows `Niðurstaða: Breyting milli teikningaútgáfa`, `Útgáfa: C → A`,
  `Röð útgáfa: Ekki staðfest af heimildum`;
- the comparison stage detail
  “2/4 samanburðarpör milli skýrt aðgreindra útgáfa voru metin; … breyting(ar)
  milli útgáfa…”.

Additional GUI proofs:

- **Accepted review preserved.** A revision finding was accepted with the note
  “CORE 3B GUI review: intentional revision change confirmed with design”. A
  repeat Full Review kept the same run and the accepted note; findings stayed 2,
  current comparisons stayed 2 and no duplicate was created.
- **Source mutation currentness.** `rev-b.pdf` was replaced with a synthetic
  600 mm variant. The Results view showed
  “VIÐVÖRUN: Upprunateikningar hafa breyst eftir greiningu (1 breyttar, 0
  horfnar, 0 ólæsilegar)… Niðurstöður … eru sýndar sem úreltar. Mannleg
  yfirferð er varðveitt…”. Restoring the exact original bytes removed the
  warning; the persisted contract returned to current.
  Evidence: `snapshots/core3b/source-mutation-verification.json`.
- **No remote provider.** `provider_live=false`, `live_requests=0`,
  `external_requests=0`, `mock_external_requests=0`, `images=0`,
  `total_tokens=0`. No cloud consent or credential state was touched.

The actual app and the production Python contract were both exercised; the
browser preview was not substituted for the Tauri app.

---

## 10. Results and PDF evidence

`snapshots/core3b/verify_pdfs.py` renders management and detailed PDFs from the
same persisted GUI runs. `snapshots/core3b/pdf/verification.json` records the
result. Key observations:

- **Changed:** management PDF preserves the revision-change classification,
  current count 2, history note and no “Misræmi í vídd”; detailed PDF contains
  the structured revision block, 500/550, both revision ids, both locations and
  chain keys, `Röð útgáfa er ekki staðfest`, the non-defect limitation and the
  V2 duplicate-provenance note.
- **Equal:** no revision-change finding and no dimension-discrepancy label;
  current comparisons are equal; history is separate.
- **Three:** detailed PDF contains 500/550/600, the order limitation, the
  revision block and a history row; management shows 4 current comparisons.
- **Unrelated:** no revision-change finding; detailed PDF contains the explicit
  refusal/limitation and the existing V2 possible-conflict data; management
  shows no revision-change classification.

The management PDF intentionally presents classification/current counts rather
than every numeric reading; the detailed PDF carries the exact per-side
readings, units, pages, coordinates and chain keys.

The native GUI Save As dialog was **not automated**. The PDFs were rendered by
the production report builder from the same persisted GUI runs, which is the
same boundary used in prior accepted slices.

---

## 11. Known limitations

1. **Embedded revision suffix is not parsed.** A drawing number such as
   `…-A41`/`…-A42` is not split into a base and revision. Such a pair is refused
   unless the complete printed identifier and explicit revision fields
   independently prove the same base. This is conservative, but it means many
   real Tekla-style revision sets are not yet admitted.
2. **No chronology.** `revision_order_known=false` always; the tool does not
   claim which revision is newer or correct. A future slice may use an
   authoritative revision register, but that is not implemented.
3. **No physical-instance identity.** The claim is type-level, not a specific
   cast column or physical occurrence.
4. **Only supported column width/depth subjects.** Other element classes,
   properties, non-column subjects and view-reference properties remain
   unsupported.
5. **OCR-assisted cross-revision is refused.** Only native printed-mm chains are
   admitted. This is a deliberate evidence-strength boundary.
6. **Three or more revisions use the existing subject anchor.** One redundant
   pair per subject is suppressed to bound work. The stage detail explains the
   suppression; the generic pair-coverage line can still say “ekki hæf” for the
   suppressed pair.
7. **The existing duplicate-number Phase 3 warning remains.** A proven revision
   pair still triggers the historical “two sheets carry the same identifier”
   warning. It is not reclassified in this slice; it is a warning the revision
   pair can explain, not a dimension defect.
8. **V2 is unchanged and may remain partial.** V2 can still record its own
   questions and, for an unproven similar-number pair, its own possible
   conflicts. Exact/subject-equivalent V2 duplicates of a canonical revision
   change are projected as provenance and excluded from current counts, but V2
   materialization authority was deliberately not changed.
9. **Quarantine accounting is bounded.** It counts current-extractor,
   evidence-compatible quarantined rows that share a subject on a proven pair.
   Legacy/incompatible rows remain history and are not counted as current
   limitations.
10. **No real customer drawings.** All proof is synthetic. This is an
    integration/contract proof, not an engineering-accuracy claim.
11. **Installed/frozen shell not wired.** The feature is source-only; no
    installer, release or frozen-build qualification marker was produced.
12. **Native Save As dialog not automated.** The PDF rendering and content were
    verified; the interactive save dialog was not.
13. **No independent review.** This document is the implementer's evidence.

---

## 12. Remaining unverified behavior

- The actual installed/frozen Windows shell with CORE 3B.
- Real customer/drawing collections, mixed disciplines and office-specific
  revision numbering.
- Embedded-revision identifiers (`…-A41`) and other revision grammars.
- OCR-assisted cross-revision chains (deliberately refused here).
- Physical-instance/occurrence correspondence.
- Large-collection performance and memory beyond the small synthetic fixtures.
- Interactive native Save As and installed PDF export.
- Independent adversarial acceptance.

---

## 13. Source files and versions changed

### Engine

- `bim_review_engine/bim_engine/native_dimension_comparison.py`:
  `drawing_revision_of` proof, revision-proof orientation/anchor self-check,
  cross-revision admission/refusal accounting, quarantine accounting,
  revision-pair comparison records, revision-change candidate projection,
  input-digest invalidation versions.
- `bim_review_engine/bim_engine/constants.py`: new vocabulary
  `revision_dimension_change`, `revision_change`; V1 dimension skill 1.7.0.
- `bim_review_engine/bim_engine/review_contract.py`: revision-pair finding and
  comparison projection, revision-change counts, current-vs-history counts,
  V2 duplicate provenance/canonicalisation, cross-revision notes/coverage;
  `CONTRACT_VERSION` 1.21.0.
- `bim_review_engine/bim_engine/detection.py`: cross-revision coverage
  limitations and rule-completeness integration.
- `bim_review_engine/bim_engine/report_pdf.py`: revision category/confidence,
  structured revision block, current/history rows, duplicate note, management
  wording; `REPORT_VERSION` 1.5.2.

### Desktop

- `desktop/src/types.ts`: revision-pair/duplicate/stale comparison types.
- `desktop/src/i18n.ts`: revision-change category, confidence, review note,
  history/stale copy.
- `desktop/src/views/nidurstodur.ts`: revision-change card/filter/badge,
  revision identity and order detail, current-vs-history counts, stale badges,
  duplicate/stale notes, current-first ordering.
- `desktop/src/views/teikningayfirferd.ts`: revision-specific review trust note
  and duplicate-provenance hint.
- `desktop/src/views/verkefni.ts`: cross-revision stage status/detail.
- `desktop/scripts/layout_contract_test.mjs`: 5 CORE 3B static contract checks.

### Tests and evidence

- `bim_review_engine/tests/test_core3b_cross_revision.py` (new, 21 tests).
- `bim_review_engine/tests/_core3b_revision_fixture.py` (new).
- `bim_review_engine/tests/test_stage4b_p1_provenance.py` (contract version).
- `bim_review_engine/tests/test_v2_comparison_pipeline.py` (V2 skill-version
  assertion separated from the V1 skill version).
- `snapshots/core3b/` (GUI setup/verification scripts, PDFs, JSON evidence).
- `snapshots/phase5h/phase5h-baseline-manifest.json`,
  `snapshots/phase5i/phase5i-integrity.json`,
  `snapshots/phase6d/code-registry-history.json` (logged Phase 5H/5I rebaseline).

### Documentation

- `CORE3B_CROSS_REVISION_IMPLEMENTATION.md` (this document).
- `CHANGELOG.md`, `AGENTS.md`, `README.md`, `ARCHITECTURE.md`, `TESTING.md`.

### Versions

| Version | Value |
|---|---|
| `CONTRACT_VERSION` | **1.21.0** |
| `NATIVE_DIMENSION_COMPARISON_VERSION` | **1.6.0** |
| `SKILL_DIMENSION_CONSISTENCY_VERSION` | **1.7.0** |
| `CROSS_REVISION_COMPARISON_VERSION` | **1.0.0** |
| `REPORT_VERSION` (PDF) | **1.5.2** |
| `COVERAGE_VERSION` | 1.6.0 (unchanged) |
| `INDEX_RULE_VERSION` | 2.6.0 (unchanged) |
| Schema | v18 (unchanged; no migration) |
| V2 skill policy | unchanged |

---

## 14. Recommendation for independent acceptance

An independent adversarial review should try to break, at minimum:

1. **Base identity** — same number but unrelated drawings; embedded revision
   suffixes; missing/ambiguous context; project/type/discipline conflicts.
2. **Revision identity** — placeholder/ambiguous/missing values; conflicting
   issue fields; revision-order claims.
3. **Orientation** — reversed page ids, reversed values, three revisions,
   proof/anchor mismatch, stale proof.
4. **Evidence correspondence** — shared mark vs same mark on unrelated
   drawings; width/depth/class/direction mismatch; duplicate chains; OCR-assisted
   sides.
5. **Coverage** — refusal, quarantine, failed/deferred/not-applicable states;
   unrelated drawings not penalised; no false “full coverage”.
6. **Result semantics** — no design-defect wording; equal values no finding;
   revision change counted separately from possible difference.
7. **Currentness and review** — repeat run, accepted review, source mutation,
   skill-version invalidation, stale V1 not absorbing current V2.
8. **V2 duplicate projection** — exact vs subject-equivalent vs
   revision-group-equivalent duplicates; genuinely new V2 claims preserved;
   stale V1 not canonical.
9. **Results and PDFs** — both revision identities/values/locations, order
   limitation, current-vs-history counts, no misleading defect labels.
10. **Actual installed shell** — not claimed here; independent release
    qualification would be a separate authorization.

**Final implementer verdict:**

**CORE 3B IMPLEMENTED — READY FOR INDEPENDENT ENGINEERING ACCEPTANCE**
