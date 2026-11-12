# CONSTRUCTION REVIEW-4 — SCOPE DECISION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed.

This decision was made after inspecting the current source, the preserved
real-world corpora and the accepted CR1/CR2/CR3/AE-2A behaviour. It is a
pre-implementation record; implementation evidence is in
`CONSTRUCTION_REVIEW_4_IMPLEMENTATION.md`.

---

## 1. Real non-structural drawing evidence available

The repository has no client project with a complete architectural + structural
+ plumbing + electrical + fire set. The evidence that does exist is:

| Evidence set | Content | Pages / files | Native / raster | Disciplines printed in the source |
|---|---|---:|---|---|
| `case-USK24030047` | Bæjarhrauni 20, project 23224 | 20 pages / 4 PDFs | mixed; 10 native-vector pages with title blocks, 10 alternate/empty | structural steel (`Burðarvirki`), plumbing/heating (`Hreinlætis- og hitalagnir` / `Lagnir`) |
| `case-USK23020107` | project 22150 | 39 pages / 4 PDFs | mixed; 15 native-vector pages with title blocks, 24 raster/empty | plumbing (`Lagnir`) and electrical (`Raflagnir`) |
| `case-USK23080234` (declared held-out) | project-level plumbing/electrical | 35 pages / 6 PDFs | mixed; 6 native-vector pages | plumbing (`Lagnir`) and electrical (`Raflagnir`); reference to specialist detail `S-006` |
| 44-sheet reference (`02_17184_NATIVE/src`) | project 17184 structural concrete | 44 pages / 44 PDFs | 40 native geometry, 4 native text | structural (`Burðarvirki`) |
| 30-sheet real structural set (`01_LEGACY_NATIVE/src`) | 21031-TC-902 series | 30 pages / 30 PDFs | native | structural |
| 19-family archive corpus | 11 raster-only, mixed families | 469 pages | mostly raster | architecture / structure / plumbing / electrical / special drawings |

The 44-sheet and 30/116-sheet structural collections remain regression
benchmarks. They are not proof of multi-discipline capability. The 19-family
archive families are real but non-blind (previously inspected) and are not
combined into one alleged project.

## 2. Biggest current bottleneck in reviewing the non-structural evidence

The non-structural sets are **documentary-rich and geometry-poor**. Their native
title blocks resolve drawing identities (for example `P1 -11`, `R1 -04`,
`B1 034`, `P0 000`), and their notes print explicit cross-document references:

- `Almennar skýringar sjá teikningu P0 000 og P0 001`
- `Sjá teikningu P1 -11`
- `Almennar skýringar sjá teikningu R0 000`
- `Stálsvalir sjá teikningu B1 036`
- `Snið tekið af teikningu B2 011`
- `SJÁ SÉRTEIKN. S-006`
- `Sjá almennar skýringar, teikn. C50.003.`

The current extractor recognises callout markers and dotted/structured drawing
numbers, but it does **not** recognise the compact/prefixed identifier families
(`B1 036`, `P1 -11`, `P0 000`, `B201`, `S-006`) in body text, and it loses a
dotted code when a sentence-ending period follows it (`C50.003.`). On a fresh
current-source run of `case-USK24030047` the reference table contains only 5
callout targets and no body references; the plumbing/electrical relationship
evidence printed on the sheets is invisible to the review.

Consequence: the drawing-set review cannot tell the engineer that the set
references a general-notes or detail sheet that was not supplied, and it cannot
build the documentary relationships that already exist on the drawings.

## 3. Existing modules that already address parts of the problem

| Module | Reused capability |
|---|---|
| `references.py` | printed reference extraction, callout association, title-block self reference, short-code cue rule |
| `indexing.py` / `index_store.py` | per-page persistence of references, anchors and evidence |
| `reconcile.py` / `cross_drawing.py` | exact/partial/variant target resolution, relationship nodes/edges, missing/ambiguous status |
| `rules.py` R-D1/R-E2 | unresolved, missing, malformed, foreign and ambiguous reference lifecycle |
| `drawing_set_review.py` | drawing-set review groups/occurrences for unresolved references |
| `view_references.py` | read-only navigation projection and detail-callout links |
| `analysis_coverage.py` | reference extraction/resolution accounting and truthful partial coverage |
| `detection.py` | normal V1 detection pass, rule evaluation and finding persistence |
| `report_pdf.py`, `review_contract.py`, `review_assistant.py` | existing Results/PDF/assistant presentation |

No new comparator, evidence store, schema, scheduler, provider, OCR model or UI
dashboard is needed.

## 4. Proposed new capability

**Cue-gated printed body-text drawing-reference recognition for compact and
prefixed sheet identifiers, feeding the existing documentary resolution and
drawing-set review pipeline.**

Rules:

1. A body-text code is admitted only when it is **native** text, carries an
   explicit drawing-reference cue immediately before it (`teikn*`, `drawing*`,
   `dwg`, `sheet`, `sjá`, `sbr.`, `vís*`, `see`, `refer*`), has a recognised
   sheet-code shape, and is not a scale, date, material grade, concrete grade,
   nominal diameter, standard, paper size or measurement.
2. The code is resolved against the run's printed identities by the existing
   `reconcile.py` logic. Exact match creates a documentary
   `drawing_mentions_drawing` relationship (navigation/coordination evidence,
   never engineering identity). Absence creates the existing `target_absent`
   status and the existing R-D1 advisory inquiry; ambiguity remains ambiguous.
3. R-D1's series classifier is extended **only for body-text references** so
   that a compact/prefixed code such as `P0 000`, `R0 000` or `B201` is
   recognised as belonging to the same drawing series family as the imported
   sheets. Without this, the code is misclassified as "external" and no review
   question is produced. A code whose series family is absent from the set
   remains external and creates no finding.
4. A sentence-ending period after a dotted code is accepted; the stored
   identifier excludes the punctuation.
5. OCR-only and fused-with-OCR text is refused in this slice. The real evidence
   is native, and an OCR digit misread must not create a documentary finding.

The capability is **documentary coordination**, not an engineering property or
physical-instance claim. Its output is admissibly:

- a resolved cross-document reference (coordination evidence), or
- an advisory `referenced_target_not_supplied` / `unresolved` review question,
  or
- an explicit ambiguity/refusal.

## 5. Actual engineering / documentary usefulness

- It tells the drafter that a plumbing sheet refers to a general-notes sheet
  (`P0 000`, `P0 001`) or an electrical sheet refers to `R0 000` that is not in
  the supplied set. This is a real document-completeness issue in bulk review.
- It exposes a printed `B2 011` reference on the `B0 000` sheet that does not
  match any supplied sheet, and a `B201` mention that the drawing-set review also
  records as not supplied. The `B2 011` case is an advisory R-D1 inquiry; `B201`
  remains a drawing-set-review observation because no imported `B2` series
  family exists. Neither is an invented geometry claim.
- It turns real printed cross-document references into the existing relationship
  graph, so Results, the drawing-set review and both PDFs can show what the set
  itself claims about its own composition.
- It is discipline-agnostic: it works on the compact/prefixed identifiers used by
  plumbing, electrical and structural producers in the same way. It does not
  pretend to review pipe sizing, circuits, fire ratings or architectural intent.

## 6. Why it generalises beyond the examined project

- Admission is driven by **printed text and an explicit reference cue**, not by
  folder name, filename or an office-specific drawing-number pattern.
- The identifier itself is whatever the title block and body text print; the
  resolver only compares printed identifiers within the selected run.
- The cue vocabulary is small and generic (Icelandic and English), and the code
  shape rules are conservative.
- A set with no compact/prefixed references produces no new references and no
  new findings (verified on the 30-sheet structural regression run).
- The pass cannot merge projects: resolution is per run; a foreign series is
  classified external and produces no finding.

## 7. Alternatives rejected

| Alternative | Why rejected |
|---|---|
| Add discipline-specific plumbing/HVAC/electrical/fire checks | The real native evidence is text + a few title blocks; there is no verified pipe/circuit/equipment subject binding, scale or physical-instance authority. Implementing them would invent identity. |
| Build a general discipline classifier from drawing-series prefixes | Office-specific and would not change any check; a label alone is not a review capability. |
| Use matching numeric values to link drawings across disciplines | Explicitly forbidden; would create false correspondence. |
| Add a raster line/termination detector | Real scope, but requires new CV architecture and is not the identified documentary gap; 11/19 families are raster, but OCR cannot supply independent geometry. |
| Broad all-pairs string matching of sheet-shaped tokens | Demonstrated false positives (`K12` rebar, `c400` spacing, `S235` steel). Rejected in favour of cue-gated, shape-gated native text. |
| Implement R-C1/R-G1 deferred placeholders | Their engineering contract is not the same as a documentary reference-completeness check; reusing a placeholder would misstate what was evaluated. |
| A new drawing-set dashboard/table | A second reporting layer; the existing drawing-set review/Results/PDF/assistant already carry the same lifecycle. |

## 8. Explicit non-goals

- No claim that architectural, plumbing, electrical, HVAC or fire drawings are
  deeply engineering-reviewed.
- No physical-instance correspondence, clash detection or cross-discipline
  engineering identity.
- No new schema, migration, provider, OCR/VLM, scheduler, installer or release.
- No change to the accepted comparison, grid, type-level or CR1/CR2/CR3
  engineering logic.

## 9. CR3 engineering-authority validation

CR3 was reviewed against the required checks and **no demonstrated correctness
defect was found**; it is preserved unchanged. Residual risks are recorded:

1. A minority printed project number inside one drawing series becomes an
   advisory documentary inquiry and is excluded from the property comparison; a
   1:1 tie or a two-page disagreement is refused entirely. Separate projects
   with different numbers are never merged. A legitimate subproject with a
   strict-minority number is therefore flagged for review, not silently merged.
2. Level identity is `(printed tag, property, direction)` scoped by the project
   datum; concrete-cover identity is the printed element-class label scoped by
   `(project, printed discipline)`. This is type-level, not physical-instance.
   If a producer omits the discipline and reuses one element-class label across
   disciplines, the same label could be compared across them; the finding is
   advisory and asks the engineer to confirm the building part.
3. Revision/issue is not used to exclude a page pair from the property
   comparison; a cross-revision value change could appear as a project-property
   inquiry. It remains advisory and the source drawing identifiers are shown.
4. `engineering_rules=complete` means every **implemented applicable** check
   completed. The Results wording is already qualified ("complete as far as the
   analysis layer can confirm") and the coverage model marks the overall result
   partial when any known gap exists. It is not proof that the whole construction
   set received all possible engineering review.
