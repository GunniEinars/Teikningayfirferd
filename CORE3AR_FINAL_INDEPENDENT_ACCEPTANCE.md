# CORE 3A-R — FINAL INDEPENDENT ENGINEERING ACCEPTANCE

**Date:** 2026-10-26  
**Role:** Independent Senior Engineering Software Validation Specialist, Deterministic Evidence Reviewer and Windows Tauri/Python Integration Engineer.  
**Scope:** Independent verification of F1 (source/target provenance), F2 (quarantine/coverage integrity) and F3 (reporting/UI consistency) in the uncommitted Core 3A + Core 3A-R working tree. No implementation changes were made during this acceptance.

---

## 1. Repository and authoritative state

| Item | Value |
|---|---|
| Repository | `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða` |
| HEAD | `e1d2e5459f55926926de6e192e866ebf3cb0f90a` (verified) |
| HEAD tree | `9e1a255a83fd447f66e6df0e70e33fc4103ee595` (verified via `git cat-file -p HEAD`) |
| Working tree | Core 3A / Core 3A-R changes remain uncommitted and unmodified by acceptance |

The working tree contains the expected 16 modified tracked files plus the new
`cross_view_comparison.py`, the Core 3A test/fixture files and
`snapshots/core3ar/`. The only file added by this acceptance is this report.
No reset, checkout, stash, merge, commit, tag, release, push or install was
performed.

Production data was not accessed. The GUI run used an isolated application
root (`C:\Users\goe\core3ar-gui-acceptance`) with synthetic PDFs only. No
`%LOCALAPPDATA%\Teikningayfirferd` project database, DEMO21/SLN21 project,
credential store, DPAPI state or provider-consent state was read or written.
The GUI full reviews made **0 external requests** and used **no provider**.

---

## 2. Source change scope inspected

- `bim_review_engine/bim_engine/cross_view_comparison.py` (new).
- `bim_review_engine/bim_engine/native_dimension_comparison.py` (cross-view pass,
  evidence orientation, persistence/finding enrichment).
- `bim_review_engine/bim_engine/skill_dimension.py` (same-page view-pair
  admission for the existing comparator).
- `bim_review_engine/bim_engine/detection.py` (coverage propagation).
- `bim_review_engine/bim_engine/review_contract.py` (contract projection).
- `bim_review_engine/bim_engine/report_pdf.py` (management/detailed sections).
- `bim_review_engine/bim_engine/analysis_coverage.py` (extra limitations).
- Desktop `verkefni.ts`, `types.ts`, `i18n.ts`, layout contract.
- New and updated tests/fixtures and the four Core 3A/3A-R documents.

No Rust source was changed by this slice. No schema migration, comparator
algorithm change, provider path, OCR model, scheduler or V2 materialization
policy change was introduced for this acceptance.

---

## 3. F1 — Independent source/target provenance

### Implemented mechanism verified in source

`CrossViewAnalysis.evidence_for` (`cross_view_comparison.py:971`) looks up the
pair evidence in the comparator's `(a, b)` view order, falls back to the reverse
anchor-keyed record, and calls `_reorient_pair_evidence` (`:916`) when the
stored orientation differs. The reversal swaps:

- `source_view` and `target_view` (including heading, view key and scale);
- `source_chain_key` and `target_chain_key`;
- `applied_scale_denominator` (taken from the new source view).

`_evidence_matches_pair` (`:940`) then revalidates both view keys and both chain
keys against the actual observations; a mismatch returns `{}` and the caller
persists no claim. This is not a rendering-only swap: the oriented evidence is
stored in the comparison record and finding JSON, and the contract/PDF read
that stored evidence.

### Adversarial results (production pipeline, isolated synthetic PDFs)

| Scenario | Result |
|---|---|
| View A = 500, View B = 550 | **PASS** — 2 findings; source is perspective 1 (500), target perspective 2 (550) |
| View A = 550, View B = 500 | **PASS** — source is perspective 2 (500), target perspective 1 (550) |
| Equal values (both orders) | **PASS** — 2 equal comparisons, 0 different, 0 findings |
| Reversed input enumeration (`reverse_draw`) | **PASS** — same value/heading/chain attribution |
| Repeated processing / resume | **PASS** — 2 refreshed, 0 inserted; fingerprints unchanged |
| Source modification + re-analysis | **PASS** — old run stale, old accepted review preserved, fresh run has 500/560 in the correct orientation |
| Missing chain evidence (delete the 550 width chain and re-detect) | **PASS** — no width claim, only the unaffected depth claim; the old width claim becomes machine-stale |
| Mismatched chain evidence | **PASS** — unit check returns `{}`; persisted mismatch cannot be substituted |

For every admitted comparison the following were reconciled against durable
records and the contract:

- drawing identifier and page uid (`21031-TC-902-20000-1-00-A41`, page 1);
- view heading and view key;
- element mark/class (`COLUMN TYPE S2`), property (`cross_section_width` /
  `cross_section_depth`) and direction;
- original reading and unit (`500 mm`, `550 mm`, `560 mm`);
- applied scale (1:50);
- canonical full chain key (table, comparison JSON, finding JSON, contract);
- evidence coordinates (for example `712.5, 252.3 pt` and `214.2, 255.7 pt`);
- comparator source/target orientation;
- persisted comparison record, finding evidence, Results contract, management and
  detailed PDF.

Representative evidence:
`C:\Users\goe\core3ar-gui-acceptance\evidence\f1-f2-f3-gui-runs.json`.

**F1 verdict: PASS.**

---

## 4. F2 — Quarantine and coverage integrity

### Adversarial results

| Scenario | Result |
|---|---|
| Missing class note | **PASS** — 2 `quarantined_cross_view_candidate` limitations (width/depth), 0 findings, `engineering_complete=false`, `partially_analyzed` |
| Missing millimetre declaration | **PASS** — same truthful partial coverage |
| Quarantined chain in one view only | **PASS** — 1 relevant limitation; the other property remains a valid depth finding; coverage partial |
| Two distinct rejected chains with the same mark and different validation states | **PASS** — 2 distinct limitations preserved |
| Duplicate/repeated observations of one rejected chain | **PASS** — still 2 subject limitations, no inflation, no finding |
| Unrelated rejected annotation in one view (S99) | **PASS** — 0 limitations; the valid S2 pair remains 2 findings and `engineering_complete=true` |
| Mixed valid and quarantined subjects | **PASS** — valid findings remain current; quarantined subject adds a partial-coverage limitation |
| Fully valid comparable subjects | **PASS** — 2 findings, 0 limitations, complete |

The quarantine limitation is durable and traceable: the contract carries
`validation_status`, `validation_note`, chain key, view key(s), subject and
property. It appears in `contract.notes`, `analysis_coverage.limitations`, the
Results coverage card (inside the limitations details) and both PDFs. Rejected
rows are never admitted to the comparison or a finding.

GUI evidence (`C:\Users\goe\core3ar-gui-acceptance\screenshots`):

- `12b-quarantine-project-done.png` — project comparison stage:
  “2 sjónarhorn í 0 sjónarhornapari metin í 0 eiginleikasamanburði, en 2 atriði
  gátu ekki verið staðfest; yfirferð er ekki full.”
- `13-quarantine-results.png` — “Hlutaþekja — verkfræðilegri yfirferð er ekki
  lokið”, 4 limitations, 0 visual findings.

**F2 verdict: PASS for the specified F2 scenarios.** A separate failure-path
coverage defect was found in the new cross-view pass; see §10.

---

## 5. F3 — Reporting and UI consistency

### Distinct units

The contract and real project page expose these as separate quantities:

| Concept | 550/500 GUI run |
|---|---|
| Distinct views | 2 |
| Admitted view pairs | 1 |
| Property comparisons | 2 |
| Equal property comparisons | 0 |
| Contradictory property comparisons | 2 |
| Refused candidates | 0 |
| Stored comparisons | 2 |
| Unresolved engineering questions (V2) | 1 |

The project-page copy is explicit: “2 sjónarhorn í 1 sjónarhornapari borin saman
í 2 eiginleikasamanburði … 2 ósamræmi”. A property-comparison count is not
labelled as a view count. The V2 card has separate pair/comparison/question
counts.

### PDFs

Production report-builder PDFs were generated from the same persisted GUI run
and inspected as rendered pages:

- `C:\Users\goe\core3ar-gui-acceptance\reports\core3ar-run-20261026-230312-92e189eb-management.pdf`
- `C:\Users\goe\core3ar-gui-acceptance\reports\core3ar-run-20261026-230312-92e189eb-detailed.pdf`
- Long-Icelandic-heading fixture:
  `C:\Users\goe\AppData\Local\Temp\kilo\core3ar-independent\long2\management-p3.png`
  and `...\detailed-p4.png` / `...\detailed-p6.png`
- Quarantine fixture:
  `C:\Users\goe\AppData\Local\Temp\kilo\core3ar-independent\work\F3-quarantined-management-p3.png`

Verified on the rendered pages:

- both full view headings, both values and units, in the correct source/target
  order (500 mm at “2 SNIÐ”, 560 mm at “1 SNIÐ” in the fresh GUI run);
- drawing/page identity, element/property/direction, exact coordinates and
  chain-key references;
- advisory authority (“gerðarstig”, “vísbending”, “krefst mannlegrar
  yfirferðar”), not a confirmed design error;
- no text line outside the page box; long headings wrap without clipping;
- quarantine PDFs contain the limitation and no unsupported 500/550 finding;
- totals agree with the persisted contract.

**Minor presentation observation:** the management report’s “Fyrirspurnir”
summary table still truncates its one-line “Dæmi” example mid-string. The
dedicated “Sömu teikning — mismunandi sjónarhorn” section immediately below
contains the complete headings, values, coordinates and chain keys, so this is
not materially misleading and not counted as an acceptance blocker.

### Results / review actions

- The finding list shows `#1` and `#2` with distinct stable keys
  (`visual_finding:1`, `visual_finding:2`) and correct descriptions.
- Finding #1 was accepted in the running GUI with the note
  “Sjálfstætt mat: 2 SNIÐ 500 mm á móti 1 SNIÐ 550 mm; staðfest sem raunveruleg
  athugasemd.” The review history shows the note and reviewer, and the persisted
  row has `review_status=accepted`.
- Equal-value GUI run: 2 equal comparisons, 0 visual findings.
- Source change: a new engine run was created, the old run became stale, the old
  accepted review was preserved, and the new run displayed 500/560 correctly.
- Quarantine GUI run: 0 comparisons/findings, partial coverage.

**F3 verdict: PASS (content and labels), with the minor summary-table truncation
noted. Native Save As dialog: NOT VERIFIED** — the PDFs were produced by the
production report builder from GUI-persisted runs and rendered/inspected; the
native Tauri Save As interaction was not automated.

---

## 6. Existing V1/V2 policy

Verified as unchanged for this slice:

- `compare_dimension_pairs` still refuses unrelated pages and same-page
  observations by default. The only Core 3A addition is the explicit
  `same_page_view_pairs` allow-list; `None` preserves the historical refusal.
- Cross-view admission still requires two unambiguously identified closed-frame
  views with printed headings and compatible explicit scales, the same explicit
  S-mark, element class, property and direction, one admitted reading per view,
  and the chain fully inside its view.
- V1/V2 evidence authority is unchanged: V2 still does not materialize a
  duplicate tagged-chain finding; it opened a mandatory question instead.
- Duplicate finding suppression: repeated processing refreshed 2 findings and
  inserted 0.
- Source freshness and human review preservation: verified in the GUI after a
  source rewrite and in the fresh-run contract.
- V2 made 0 external requests; `provider_live=false`; no cloud consent was
  present or used.

---

## 7. Tests actually run

| Suite | Result |
|---|---|
| `tests/test_core3ar_correction.py` + `test_core3a_cross_view.py` + `test_core3a_v1_v2_materialization.py` | **25 passed** |
| Neighboring provenance/evidence/coverage suites (`test_stage4b_p1_provenance.py`, `test_stage4b2_native_dimension_comparison.py`, `test_stage4b2r_remediation.py`, `test_offline_core1rf.py`, `test_offline_core1rg.py`, `test_offline_core2_accountability.py`, `test_offline_core2_full_review.py`) | **89 passed** |
| Desktop `npm run typecheck` | pass |
| Desktop `npm run test:layout` | **107/107 checks passed**, `LAYOUT CONTRACT: PASSED` |
| Desktop `npm run test:analysis` | pass (5 states) |
| Desktop `npm run test:analysis-copy` | pass (11 exact strings, 20 neutral labels) |
| GUI Tauri/WebView2 development build | built from current source and launched against isolated roots; actual offline full reviews performed |

The assertions inspected test the underlying evidence (chain keys, view keys,
coordinates, persisted comparison JSON, contract values), not only display
strings. The entire Python suite was deliberately not rerun, per the acceptance
instructions; no broad shared-regression change was observed.

---

## 8. GUI and PDF evidence paths

### GUI screenshots

- `C:\Users\goe\core3ar-gui-acceptance\screenshots\04-full-review-done.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\05-results.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\07-review-open.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\08-review-saved.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\09-results-after-change.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\10-equal-project.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\11-equal-results.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\12b-quarantine-project-done.png`
- `C:\Users\goe\core3ar-gui-acceptance\screenshots\13-quarantine-results.png`

### PDFs and rendered pages

- `C:\Users\goe\core3ar-gui-acceptance\reports\core3ar-run-20261026-230312-92e189eb-management.pdf`
- `C:\Users\goe\core3ar-gui-acceptance\reports\core3ar-run-20261026-230312-92e189eb-detailed.pdf`
- `...\core3ar-run-20261026-230312-92e189eb-management-p3.png` / `-p4.png`
- `...\core3ar-run-20261026-230312-92e189eb-detailed-p7.png`
- Long-heading PDFs/PNGs under
  `C:\Users\goe\AppData\Local\Temp\kilo\core3ar-independent\long2\`
- Quarantine PDFs/PNGs under
  `C:\Users\goe\AppData\Local\Temp\kilo\core3ar-independent\work\`

### JSON evidence

- `C:\Users\goe\core3ar-gui-acceptance\evidence\f1-f2-f3-gui-runs.json`
- `C:\Users\goe\core3ar-gui-acceptance\evidence\failure-path-coverage.json`
- `C:\Users\goe\core3ar-gui-acceptance\evidence\evidence-for-missing-chain-unit.json`
- Test logs under `C:\Users\goe\core3ar-gui-acceptance\evidence\`

---

## 9. Acceptance matrix

| Requirement | Classification | Evidence |
|---|---|---|
| F1 orientation, persistence, contract and PDF | **PASS** | §3; orientation probes; durable JSON |
| F1 equal values, repeated processing, source change | **PASS** | §3; GUI equal/source-change runs |
| F1 missing/mismatched chain fails closed at the production boundary | **PASS** | missing-chain probe; old claim stale; no width claim |
| F2 quarantine never becomes a measurement | **PASS** | §4; 0 findings in all quarantine cases |
| F2 coverage is partial and traceable | **PASS** | §4; contract/Results/PDF limitation |
| F2 unrelated rejection does not invalidate a valid pair | **PASS** | S99 case, 2 findings, complete |
| F2 deduplication does not inflate repeated observations | **PASS** | duplicate/repeat cases |
| F3 units are distinct (views/pairs/properties/equal/different/refused/questions) | **PASS** | §5; UI and contract counts |
| F3 PDF headings/values/authority/coordinates/chain keys | **PASS** | §5; rendered pages |
| F3 no material clipping/overflow | **PASS** with minor summary-truncation note | §5 |
| F3 review decisions and notes persist | **PASS** | GUI accept + note + history |
| F3 source change invalidates old findings | **PASS** | old run stale; new run correct |
| F3 native Save As dialog | **NOT VERIFIED** | not automated |
| Existing comparator/admission/evidence/V2 policy intact | **PASS** | §6 |
| **Cross-view failure propagates to truthful coverage** | **FAIL** | §10 |

---

## 10. Confirmed acceptance blocker

### B-1 — A failed cross-view pass is reported as complete engineering coverage

The cross-view adapter is explicitly designed to fail closed:

- `native_dimension_comparison._run_cross_view_pass` catches any exception and
  returns `{"status": "failed", ...}` (`native_dimension_comparison.py:1478`).
- `run_native_dimension_comparison` merges the cross-view counts
  (`:2025-2036`) but still constructs the top-level report with
  `status=NATIVE_DIMENSION_COMPARISON_STATUS_COMPLETED` (`:2053-2055`).
- The nested contract projection correctly sets
  `native_dimension_comparison.engineering_complete=false` for
  `cross_view_status == "failed"` (`review_contract.py:2856-2863`).
- The **top-level** coverage projection does not check the failed status:
  `review_contract._engineering_coverage` computes `rules_complete` from
  `status == "completed"`, `pairs_refused` and cross-view refusal/quarantine
  counts, but not `cross_view_status` (`review_contract.py:2264-2278`).
- `detection.all_rules_complete` likewise checks completed status, page-pair
  refusals and cross-view refusal/quarantine counts, but not
  `cross_view_status` (`detection.py:505-524`).

### Smallest reproducible fixture

`C:\Users\goe\core3ar-gui-acceptance\evidence\failure-path-coverage.json`

One synthetic two-view sheet (500/550) is extracted/indexed/detected normally;
`bim_engine.native_dimension_comparison.build_cross_view_inputs` is replaced
with a function that raises `RuntimeError`; detection is rerun on the same
isolated database. The result is:

```
native report:              status=completed, cross_view_status=failed
native report:              engineering_complete=false, cross_view_limited=true
contract nested:            engineering_complete=false, cross_view_status=failed
contract analysis_coverage: overall_status=analyzed_with_no_reportable_findings
contract analysis_coverage: engineering_rules=complete
contract limitations:       ["native evidence is complete; OCR not required",
                             "1 reference(s) are unresolved or ambiguous"]
detection coverage:         status=fully_analyzed, engineering_rules=partial
```

The user-visible Results coverage card reads the contract `analysis_coverage`,
and the PDF builder reads the same contract. Both therefore claim full
engineering/reading coverage while the cross-view pass failed. The project page
also suppresses the comparison stage because `nativeCrossViewCoverage` returns
`null` for any status other than `"completed"`
(`desktop/src/views/verkefni.ts:981-983`), so the failure is not shown as a
partial/failed stage.

This is a material false engineering-completeness claim and a violation of the
documented fail-closed intent (“never claim coverage”). It is not a cosmetic
label issue: the failure reason is durable in the native report but is omitted
from the coverage contract and from both reports.

An unhandled exception in the new adapter (for example an unexpected persisted
evidence shape, a database/IO error during the pass, or a findings/status write
failure) reaches this path. The pass must not be able to turn into a “complete”
coverage claim.

**Responsible boundaries (do not implement during acceptance):**
`native_dimension_comparison.py` cross-view pass/status merge,
`review_contract._engineering_coverage`, `detection.all_rules_complete`, and the
project-page cross-view stage. The minimal correction is to make the top-level
coverage rules fail when `cross_view_status == "failed"` (and emit an explicit
limitation), and to show a failed/partial cross-view stage instead of silently
falling back.

---

## 11. Non-blocking observations and remaining limitations

- **Unit-level `evidence_for` missing-chain API.** If an observation has no
  `evidence_geometry` chain key, `_evidence_matches_pair` skips that chain check
  and can return evidence (`evidence-for-missing-chain-unit.json`). The
  production builder refuses a missing row chain key
  (`chain_identity_missing`) before an observation can enter the allowed pair,
  so this was not reachable in the production probes. It is an API-hardening
  observation, not an acceptance blocker.
- **In-place quarantine without re-index.** Changing a persisted chain’s
  validation status in place and re-running only the comparison left the earlier
  width finding current, because the comparison pass reused the same visual run
  and did not supersede the old finding. A normal source change creates a new
  run and marks the old findings stale; this artificial state transition is not
  a normal production path and is not counted as the blocker.
- **V1 engineering badge.** The project page still displays the V1 engineering
  stage as “Lokið” during a partial cross-view/quarantine run, while the
  comparison stage and coverage card correctly show partial. This is a label
  refinement opportunity, not a material false claim in the inspected runs.
- F3 summary-table “Dæmi” truncation: full evidence is present in the dedicated
  section below; noted for presentation quality.
- Known rule limitations remain: same-sheet only, type-level advisory claims,
  explicit S-mark/class/property/direction, closed frames and compatible explicit
  scales, synthetic-only validation, no general component recognition, the
  view-reference note comparison gate remains closed, and V2 remains
  native-equivalent/restricted.
- Native report Save As interaction was not automated (NOT VERIFIED).

---

## 12. Final recommendation

Core 3A-R corrects the three reported defects F1–F3 for the tested evidence:
source/value/chain attribution is bound to the comparator pair at persistence
level, quarantine is durable and truthfully partial, and the UI/PDF distinguish
views, view pairs, property comparisons and findings. The comparator, admission
rules, V2 policy, duplicate suppression, source freshness and human-review
preservation remain intact.

However, a confirmed remaining correctness blocker exists: **a failed cross-view
pass is projected as complete engineering coverage**, with “native evidence is
complete” in the contract/PDF and no failed/partial comparison stage in the
Results/project UI. Because materially false engineering completeness is an
acceptance blocker, Core 3A cannot be accepted in its current state.

Do not commit or publish this working tree as accepted. Preserve it exactly for
the bounded remediation of B-1, then repeat this acceptance and the focused
tests.

**B — CORE 3A NOT ACCEPTED — SPECIFIC CONFIRMED BLOCKER**
