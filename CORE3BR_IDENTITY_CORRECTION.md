# CORE 3B-R — CROSS-REVISION IDENTITY AUTHORITY, PROVENANCE AND COVERAGE CORRECTION

Implementation, correction and qualification record.

**Status:** implemented in source, uncommitted, unreleased and **not
independently reviewed**. This document is the implementer's evidence, not an
independent acceptance, certification or release authorization.

**Verdict:** see the final line. This is an implementer's self-assessment only.

---

## 1. Verified starting point and working-tree integrity

| Item | Value |
|---|---|
| Authoritative repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| Starting HEAD | `5a38828aea94c63271c8798a240475a480f9c58d` |
| Starting tree | `1cb22145a87732e93533eb29441ca91b6809893c` |
| Starting commit | `Core3A: checkpoint accepted` |
| Core 3B state | present as uncommitted/untracked source and documentation |
| Installed/production state | not read, migrated, reset or written |
| Remote/provider state | no provider call, no network dependence, no credential use |
| Final Git operation | none: no commit, reset, merge, push, installer or release |

The work was performed only in the authoritative repository root. The stale
accented sibling was not used for any implementation. During evidence collection,
the tool's working-directory resolution briefly placed a helper script, this
document and UI screenshots under the stale sibling's empty `snapshots` path.
They were moved to the authoritative repository, the accidentally created empty
directories were removed, and no source file, build output or production state in
the stale sibling was changed.

---

## 2. Confirmed root causes

### F1 — filename-only identity was treated as a base drawing

`native_dimension_comparison._contexts` built the page context from
`drawing_identities.full_identifier` and `normalized_identifier`. For a
`filename_only` identity those values are the *filename*, not a printed
title-block number. `_revision_pair_proof` compared
`left.normalized_identifier == right.normalized_identifier`; a filename-only
pair therefore proved a common "base" from the filename alone. The proof never
required `titleblock_identifier`, and `_proven_revision_page_pairs` grouped
candidates by the same full/filename-normalized value. Two files with the same
name in different folders, no printed number and distinct revisions were
admitted, and two `revision_dimension_change` findings were produced.

### F2 — persisted competing-titleblock ambiguity was ignored

`_PageContext.identity_ok` only checked that a full identifier existed and that
the `agreement` vocabulary was not one of `disagree`/`ambiguous`/`conflict`.
The actual competing-titleblock evidence is persisted in
`drawing_identities.evidence_json.ambiguity` (and in the admitted identifier
hypotheses); it is not represented by `agreement=ambiguous`. `_contexts` never
read that evidence, so a `titleblock_only` page with several competing printed
numbers was accepted, and the selected primary display number was used as the
base.

The two defects are independent: F1 is a false authority source; F2 is an
unresolved ambiguity that was never inspected.

---

## 3. Admission contract after the correction

Cross-revision admission now requires all of the following:

1. both pages have a complete, non-placeholder **printed title-block**
   identifier;
2. both printed identifiers normalize exactly equal;
3. the persisted identity evidence has no non-empty `ambiguity` and no competing
   admitted title-block hypotheses;
4. both revisions are explicit, complete, non-placeholder and distinct;
5. project identity is compatible and unambiguous;
6. discipline/type/category positively agree and do not conflict;
7. both source snapshots are current and verifiable by the existing
   page/run-file hash check;
8. the subject is supported by the existing value-independent S-chain evidence;
9. the result remains a type-level advisory revision change, not a design
   defect, with `revision_order_known=false`.

A filename may appear in provenance as supporting context. It can never
authorize a cross-revision comparison. Identical full filenames are not
required when the printed identifiers establish the base.

The existing general filename fallback used by other pathways is unchanged.
Only the cross-revision proof is tightened.

---

## 4. Implementation

### 4.1 `bim_review_engine/bim_engine/native_dimension_comparison.py`

- `NATIVE_DIMENSION_COMPARISON_VERSION` 1.6.0 → **1.7.0**.
- `CROSS_REVISION_COMPARISON_VERSION` 1.0.0 → **1.1.0**.
- Added refusal constants:
  - `revision_pair_printed_identity_missing`
  - `revision_pair_printed_identity_ambiguous`
  - `revision_pair_printed_identity_placeholder`
- `_PageContext` now carries the printed identifier, its normalized form, the
  filename identifier, identifier source, agreement, persisted ambiguity,
  titleblock evidence origin and the OCR-only identity flag.
- `_contexts` parses `drawing_identities.evidence_json`, reads `ambiguity`, and
  independently re-derives competing admitted title-block hypotheses if the
  field is absent. A competing set larger than one is an unresolved identity.
- `_printed_identity_problem` classifies missing, ambiguous and placeholder
  printed identities. `_printed_identity_refusal` applies a deterministic
  precedence when the two sides have different problems.
- `_same_printed_base_identifier` is the only base-equality helper.
- `_revision_pair_proof` now:
  - checks printed identity before identity/source/base/project/context;
  - compares normalized **printed title-block** identifiers;
  - records `admission_reason` and `identity_evidence`;
  - records both printed identifiers, filename context, agreement, ambiguity
    evaluation, identifier source, evidence origin and OCR-only flag on each
    side.
- `_proven_revision_page_pairs` groups only by printed normalized identifier
  plus project. A filename-only page is not a group key and cannot establish a
  revision family.
- `_revision_proof_for_comparator` now swaps `identity_evidence.source/target`
  with the source/target sides, so reversed comparator orientation cannot attach
  one page's printed identity to the other revision.
- Refusal records now preserve the exact `page_uid` pair, `source_revision`,
  `target_revision`, `identity_evidence`, and a `base_identifier` that is
  `None` unless the two printed identifiers are genuinely equal and usable. A
  filename is never presented as a proven base in a refusal.
- The comparison input digest includes the printed/filename identifiers,
  agreement, ambiguity, source/origin and OCR-only flag. A changed ambiguity is
  therefore a changed input, not a reusable current claim.
- The cross-revision refusal examples carry the same identity evidence.

### 4.2 `bim_review_engine/bim_engine/review_contract.py`

`_revision_pair_finding_projection` now passes through:
`titleblock_identifier`, `normalized_titleblock_identifier`,
`filename_identifier`, `identity_agreement`, `identity_ambiguity`,
`identifier_source`, `titleblock_evidence_origin`,
`ocr_only_titleblock_identity`, `admission_reason` and `identity_evidence`.
`CONTRACT_VERSION` 1.21.0 → **1.22.0**.

### 4.3 `bim_review_engine/bim_engine/report_pdf.py`

The detailed revision evidence block now prints the printed title-block
identifiers for both revisions, the agreement classification and whether the
persisted identity evidence contains ambiguity. `REPORT_VERSION` 1.5.2 →
**1.5.3**.

### 4.4 Tests and fixtures

- `tests/_core3b_revision_fixture.py` adds `include_number=False` (label present,
  printed value omitted) and `extra_number` (a second competing labelled printed
  number), and creates nested parent directories for same-filename/different-
  folder fixtures.
- `tests/test_core3b_cross_revision.py` adds 31 focused tests, including all
  eighteen mandatory cases and a direct orientation-provenance test.
- `tests/test_stage4b_p1_provenance.py` expected contract version updated to
  1.22.0.

No schema migration, comparator change, parser change, evidence-store change,
provider path, OCR engine, scheduler, bridge, installer or release change was
made.

---

## 5. Before / after identity admission

| Case | Before 3B-R | After 3B-R |
|---|---|---|
| Same filename, different folders, no printed number, explicit A/B | admitted; 2 revision-change findings; engineering complete | **refused** `revision_pair_printed_identity_missing`; no finding; coverage partial |
| Competing printed title-block numbers, explicit A/B | admitted (selected primary used); 2 findings; complete | **refused** `revision_pair_printed_identity_ambiguous`; no finding; coverage partial |
| One printed number, one filename-only number | admitted | **refused** missing printed identity; no finding; partial |
| Same complete printed number, distinct A/B | admitted | admitted unchanged |
| Same printed number, equal value | equal comparison, no finding | equal comparison, no finding |
| Same printed number, changed value | revision change | revision change, advisory inquiry |
| Different printed numbers | refused | refused; no false base recorded |
| Same printed number, different filenames | admitted only if identity did not conflict | admitted; filename is context only |
| Placeholder printed number | refused by identity admission | refused; no finding; partial |
| Same revision | ordinary same-revision path | ordinary same-revision path; no revision-change finding |
| Conflicting context | refused | refused |
| Unavailable source bytes | contract currentness withholds/removes current confirmation | unchanged; no current claim |
| Three printed revisions | bounded pairs | bounded pairs |
| Reversed enumeration/orientation | proof re-oriented | proof and identity provenance re-oriented |
| Repeat/resume | no duplicate finding | no duplicate finding, comparison or refusal |
| Valid pair plus unrelated invalid identity | could be polluted | valid pair remains admitted; invalid candidate refused |
| Human review after source change | preserved | preserved |

---

## 6. Persisted provenance

### 6.1 Admitted pair (isolated GUI run, `CORE3BR Changed`)

The real Tauri/WebView2 run persisted a pair with:

- `base_identifier` / `normalized_base_identifier`:
  `21031-TC-902-20000-1`
- `admission_reason`:
  `complete_unambiguous_printed_titleblock_identifier_equal+distinct_explicit_revisions+same_project+compatible_drawing_context`
- `identity_evidence.identity_basis`: `printed_titleblock_identifier`
- `identity_evidence.ambiguity_evaluated`: `true`
- `identity_evidence.competing_titleblock_identifiers`: `false`
- source page: `rev-b.pdf`, revision `B`, printed
  `21031-TC-902-20000-1`, agreement `titleblock_only`, origin `native`
- target page: `rev-a.pdf`, revision `A`, printed
  `21031-TC-902-20000-1`, agreement `titleblock_only`, origin `native`
- `revision_order_known`: `false`
- `attribution_consistent`: `true`
- width and depth values: `550 mm` vs `500 mm`, with both S-chain keys present.

The pair was projected as two `revision_dimension_change` findings:
severity `inquiry`, confidence `revision_change`, explicitly not a confirmed
design defect. Results and the detailed PDF show the same printed identifiers
and revisions.

### 6.2 Missing printed identity (isolated GUI run, `CORE3BR Filenameonly`)

Persisted identities:

- `agreement=filename_only`
- `titleblock_identifier=null`
- `filename_identifier=21031-TC-902-20000-1`
- `ambiguity=null`
- revisions `A` and `B`

Persisted comparisons:

- two `not_comparable` records (width and depth)
- `revision_pair_refusal.reason=revision_pair_printed_identity_missing`
- `base_identifier=null`
- `normalized_base_identifier=null`
- `identity_evidence.source/target.printed_titleblock_identifier=null`
- `identity_evidence.source/target.filename_identifier=21031-TC-902-20000-1`
- `identity_evidence.competing_titleblock_identifiers=false`

No finding was created. Engineering coverage became `partial`.

### 6.3 Competing printed identity (isolated GUI run, `CORE3BR Ambiguous`)

Persisted identities:

- `titleblock_identifier=21031-TC-902-20000-1` (selected primary)
- `agreement=titleblock_only`
- persisted `ambiguity`:
  - `multiple competing title-block identifiers: 21031-TC-902-20000-1, 99999-TC-902-20000-9`
  - `multiple competing title-block identifiers: 21031-TC-902-20000-1, 88888-TC-902-20000-8`
- revisions `A` and `B`

Persisted comparisons:

- two `not_comparable` records
- `revision_pair_refusal.reason=revision_pair_printed_identity_ambiguous`
- `base_identifier=null`
- `identity_evidence.competing_titleblock_identifiers=true`
- both side ambiguity strings retained

No finding was created. Coverage became `partial` and the contract limitations
explicitly record both the ambiguous identity and the refused cross-revision
candidate.

### 6.4 Equal pair

`CORE3BR Equal` persisted two `comparable_equal` cross-revision comparisons with
the same printed identity and revisions A/B, `cross_revision_different_comparisons=0`,
`cross_revision_findings=0`, `engineering_complete=true`. No revision-change
finding was created.

---

## 7. Refusal and coverage reconciliation

For the two refused GUI projects the contract reported:

```text
cross_revision_pairs_considered     2
cross_revision_pairs_admitted       0
cross_revision_pairs_refused        2
cross_revision_refusal_counts       {"revision_pair_printed_identity_missing": 2}
# or
cross_revision_refusal_counts       {"revision_pair_printed_identity_ambiguous": 2}
engineering_complete               false
cross_revision_limited             true
analysis_coverage.engineering_rules "partial"
```

The limitations included:

```text
2 possible cross-revision comparison(s) were refused because the base drawing
number, revision identity, project, drawing context or current source could not
be proven. A refusal is not agreement and leaves engineering coverage partial.
```

The project progress stage, after its contract refresh, showed
`0 samanburðarpör milli skýrt aðgreindra útgáfa voru metin; 0 breyting(ar) ...
og 2 atriði sem ekki var hægt að staðfesta. Þekja er ófull` with state
`Að hluta`. The Results view showed the same refused drawing pair and
`Ekki sambærilegt — samanburði hafnað`; it did not present a revision-change
finding.

An unrelated valid pair is not made incomplete merely for lacking a revision
relationship. A valid pair in the same run remains admitted; only the actual
invalid candidate is refused. Refusal records are deduplicated on repeat
detection.

---

## 8. Focused tests

Command and result:

```powershell
cd bim_review_engine
python -m pytest tests/test_core3b_cross_revision.py -q
# 31 passed
```

The focused tests cover:

1. same filename / different folders / no printed number — refuse;
2. competing printed title-block numbers — refuse;
3. one printed and one filename-only number — refuse;
4. same unambiguous printed base with distinct revisions — admit;
5. equal measurement — equal comparison, no finding;
6. changed measurement — revision change;
7. different printed bases — refuse;
8. matching printed base, different filenames — admit;
9. placeholder printed number — refuse;
10. ambiguous or missing revision — refuse;
11. same revision — no revision-change finding;
12. conflicting discipline/type/category — refuse;
13. stale/unavailable source — no current revision-change claim;
14. three valid revisions — bounded pair behavior;
15. reversed enumeration/orientation — provenance follows the sides;
16. repeat/resume — no duplicate finding or refusal;
17. valid pair plus unrelated invalid identity — valid pair remains supported;
18. human review and historical finding preserved after a source change;
plus refusal provenance, admission provenance, contract projection and PDF
content.

Neighboring suites run:

```text
tests/test_core3b_cross_revision.py
tests/test_drawing_identity.py
tests/test_stage4b2_native_dimension_comparison.py
tests/test_stage4b_p1_provenance.py
tests/test_v2_comparison_pipeline.py
tests/test_tagged_dimension_chains.py
tests/test_phase9_cross_drawing.py
# 100 passed
```

```text
tests/test_core3af_failure_propagation.py
tests/test_core3ar_correction.py
tests/test_core3a_cross_view.py
tests/test_core3a_v1_v2_materialization.py
tests/test_phase5c_review.py
tests/test_review_inventory.py
tests/test_phase5d_report.py
tests/test_reporting.py
tests/test_report_export_honesty.py
tests/test_drawing_set_review.py
# 100 passed
```

Full Python suite: **2380 passed, 14 skipped** (final clean run after this
document was created, 24:38). Intermediate runs saw one unrelated V2 binding
test and one unrelated concurrency benchmark flake; both passed in isolation
(`1 passed` each), and the documentation-link test passed after this document
was placed at the repository root (`4 passed`).

Desktop:

```text
npm run typecheck; npm run test:layout; npm run test:analysis; npm run test:analysis-copy
# 114 passed
```

Rust:

```text
cargo test
# 165 passed, 1 ignored
```

Packaging:

```text
workspace_paths.tests.ps1
release_publish.tests.ps1
qualification.tests.ps1
toolchain.tests.ps1
# all passed
```

---

## 9. Real desktop verification

The actual Tauri/WebView2 **source** development application was built and run
with:

- `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and `WEBVIEW2_USER_DATA_FOLDER` pointed
  at isolated synthetic roots under
  `C:\Users\goe\AppData\Local\Temp\kilo\core3br\gui`;
- `BIM_V2_DEV=1`;
- `BIM_DEBUG_WS_PORT=9222` for the debug WebView2 CDP endpoint;
- the normal offline **Full Review** action (`Halda greiningu áfram`) for four
  synthetic projects.

No installed application data, production database, DEMO21/SLN21, provider,
credential or network state was touched. No provider request was observed or
required; the analysis mode persisted as `v1` and there were no live/external
requests.

Observed through the real app:

| Project | Persisted result |
|---|---|
| `CORE3BR Changed` | printed base `21031-TC-902-20000-1`, revisions A/B, 500/550; two `revision_dimension_change` inquiries; contract `completed` |
| `CORE3BR Filenameonly` | `filename_only`, no printed number; two refusals `revision_pair_printed_identity_missing`; no finding; partial coverage |
| `CORE3BR Ambiguous` | selected primary printed number plus persisted competing `99999…`/`88888…`; two refusals `revision_pair_printed_identity_ambiguous`; no finding; partial coverage |
| `CORE3BR Equal` | printed base, A/B, 500/500; two `comparable_equal`; no finding |

The Results view showed:

- changed: two revision-change comparison rows with `21031-TC-902-20000-1 ·
  Útgáfa B → Útgáfa A`, 550 → 500, the inquiry wording and the order-unknown
  caveat;
- filename-only: `Hlutaþekja`, `1 tengd pör · 1 skipulögð · 0 metin · 1 hafnað`,
  `Ekki sambærilegt — samanburði hafnað`;
- ambiguous: `Auðkenning tvíræð: 2`, `Hlutaþekja`, refused comparison rows;
- equal: `Samanburði lokið — gildi samsvara`, no revision-change finding.

Repeated resumes of changed and filename-only did not create a second detection
run, finding, comparison or refusal. The first project page read immediately
after resume could show a stale "nothing to compare" stage while the contract
was still refreshing; after the contract refresh it showed the partial/refused
state. The persisted contract is authoritative.

Screenshots: `snapshots/core3br/ui/`.
Raw evidence: `snapshots/core3br/gui-verification.json`.
Setup/verification scripts: `snapshots/core3br/setup_gui.py`,
`snapshots/core3br/verify_gui.py`.

---

## 10. Rendered PDF evidence

Both production PDF kinds were rendered from the same persisted GUI runs:
management and detailed, for all four projects (`snapshots/core3br/pdf/`).
`snapshots/core3br/verify_pdfs.py` extracts the text and writes
`snapshots/core3br/pdf/verification.json`.

Verified:

| PDF | Evidence |
|---|---|
| changed detailed | `Prentað auðkenni í titilblokk`, both `21031-TC-902-20000-1` values, `titleblock_only/titleblock_only`, `engin tvíræðni`, 500/550, `Breyting á málsetningu`, `ekki staðfest hönnunarvilla`, `Röð útgáfa er ekki staðfest` |
| changed management | Revision-change category and count; no design-defect label |
| filename-only detailed/management | Refused comparison and `2 möguleg samanburðarpör … hafnað`; no printed-identity admission block and no revision-change finding |
| ambiguous detailed/management | Refused comparison and the same limitation; no printed-identity admission block and no revision-change finding |
| equal detailed/management | Printed base present; no revision-change finding, no `Prentað auðkenni…` admission block and no defect wording |

The accent bytes in the PDF are correct; the verification script uses Unicode
escapes so a Windows console cannot corrupt the assertion text.

The native GUI Save As dialog was **not automated**. The PDFs were rendered by
the production report builder directly from the same persisted runs; that is
not the same as proving the interactive Save As dialog.

---

## 11. Known limitations and unverified cases

- This is an implementer's self-assessment, not an independent adversarial
  acceptance or certification.
- The installed/frozen application, production database, installer and release
  were not built, changed, installed or validated.
- The native GUI Save As dialog was not automated. PDF rendering was exercised
  through the production builder.
- The source app was exercised against synthetic drawings only, not real client
  or employer drawings.
- OCR-only title-block identity is recorded in provenance
  (`ocr_only_titleblock_identity`) but is not separately refused by this slice.
  Cross-revision **values** remain native-only; no OCR-assisted cross-revision
  comparison is admitted. Excluding OCR-only identity would be a further policy
  decision, not part of the independently reported F1/F2 defect.
- An identity row whose `evidence_json` is legacy/empty has no ambiguity field;
  the identity layer is expected to have current evidence for a current index.
  A malformed or missing printed identifier still fails closed by the printed
  identity precedence.
- The project progress card can briefly show a stale comparison stage while the
  contract is refreshing; the persisted contract, Results and PDFs are the
  authoritative current state.
- The source GUI progress card displayed a generic `Villa` banner on these
  synthetic full-review runs even though the V1 contract, comparisons, Results
  and PDFs completed and no `processing_errors` row was persisted. Local OCR was
  unavailable in the environment. The banner's precise cause was not investigated
  in this bounded slice and is not used as evidence of Core 3B-R correctness.
- The placeholder printed-number row is rejected by the identity layer before a
  titleblock identity exists, so the persisted refusal is the existing general
  `identity_missing_or_conflicting` rather than the cross-revision
  `printed_identity_placeholder` reason. The latter exists for an
  already-admitted malformed printed value. No finding or complete coverage is
  produced in either case.
- Full-suite counts in this document reflect the runs described in §8. The final
  clean full Python run after this document was created was **2380 passed, 14
  skipped**.

---

## 12. Final Git state

No commit, reset, merge, push, installer or release was performed. The working
tree contains the Core 3B implementation plus this bounded correction and its
documentation/evidence. The authoritative HEAD remains
`5a38828aea94c63271c8798a240475a480f9c58d` and the tree remains
`1cb22145a87732e93533eb29441ca91b6809893c`. No installed or production state was
modified.

**CORE 3B-R IMPLEMENTED — READY FOR FOCUSED INDEPENDENT ACCEPTANCE**
