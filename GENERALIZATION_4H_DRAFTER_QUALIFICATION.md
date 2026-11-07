# GENERALIZATION-4H — Targeted Technical-Drafter Qualification

Date: 2026-11-07
Status: package prepared; **human qualification is pending**
Human decisions recorded: **0**

This package asks a qualified technical drafter or engineer to decide the
missing value-independent subject relationships. It does not prefill, infer or
claim a human decision. The machine-readable package is
`snapshots/generalization_4h/data/drafter-qualification-package.json`; the
evaluation worksheet is
`snapshots/generalization_4h/data/pilot-evaluation-template.json`.

## 1. Handling and authorization

- Use only the authorized local drawings already registered for this
  qualification. Do not copy, distribute or commit drawing content.
- The committed package contains `SHEET-NNN` labels, view headings, printed
  marks, values, units, scales, bounding boxes and short hashes only. No drawing
  number, file name, path, project identifier or image is committed.
- The reviewer should open the drawings in the isolated application or the
  authorized local files, not in a production database.
- Record the reviewer's own decision and rationale. Do not mark a case confirmed
  on the basis of this document.

## 2. How to review one case

1. Open the isolated application and select the G4H project (or open the
   authorized local drawings).
2. Locate the source sheet/view and the target sheet/view from the case record.
3. Inspect the highlighted callout/marker region and the target view heading.
4. Answer the engineering question independently.
5. Record in the evaluation JSON:
   - `decision`: `valid`, `invalid`, `ambiguous` or `cannot_determine`;
   - `relationship_valid`, `same_engineering_subject`, `same_physical_component`,
     `property_evidence_sufficient`;
   - `rationale` in the reviewer's own words;
   - `decision_seconds` and `source_lookup_seconds` from an observed timer;
   - `app_reference_correct`, `app_highlight_correct`,
     `app_comparison_useful`, `incorrect_or_misleading_suggestion`,
     `manual_intervention_required`, `useful_assistance` and a subjective
     `reviewer_confidence` (1–5).
6. Leave `reviewer_role` as the reviewer's role, not a personal identifier.

## 3. Cases

### G4H-Q1 — Plan/detail navigation (SHEET-010 → SHEET-018, `1 SNIÐ`)

- **Engine stage:** admitted navigation link; cross-drawing revision difference;
  no subject, no comparison.
- **Evidence:** printed callout on SHEET-010 and the unique `1 SNIÐ` target view
  on SHEET-018; both PDF panes are available in the reference detail.
- **Question:** Does the printed callout point to that exact detail view, and is
  it correctly treated as navigation only?
- **Missing evidence:** confirmation that the callout means this detail view; any
  same-entity or same-property evidence.

### G4H-Q2 — Unique component mark (SHEET-010 ↔ SHEET-013, U1 / 2000 mm)

- **Engine stage:** type-level comparison; same printed mark and property.
- **Evidence:** a supported dimension annotation associated with the printed U1
  mark on each page; 2000 mm on both sides at 1:50.
- **Question:** Is the dimension associated with the mark the dimension of that
  component, and is the mark unambiguous in the view?
- **Missing evidence:** proof that the mark and dimension belong to the same
  component and that no competing mark/dimension exists.

### G4H-Q3 — Grid-qualified structural member (SHEET-016 ↔ SHEET-017, HEB160)

- **Engine stage:** type-level comparison, `member_transverse_extent`,
  190 mm = 190 mm at 1:50.
- **Question:** Is the 190 mm dimension the transverse dimension of the HEB160
  profile on both sheets, under the same specification, and is type-level
  equality the correct level of claim?
- **Missing evidence:** confirmation of the HEB160 specification on both sides,
  that the measured property is the transverse extent, and that equality does not
  imply the same physical member.

### G4H-Q4 — Region/assembly callout (SHEET-014 stage-E UPN180 → SHEET-020 `4 SNIÐ`)

- **Engine stage:** stage-E view-local component subject; cross-view
  correspondence withheld (`withheld_no_validated_view_relationship`); admitted
  navigation link only.
- **Question:** Can the UPN180 component in the source view be shown to be the
  same component as anything in the referenced view, or must the correspondence
  remain unconfirmed?
- **Missing evidence:** a validated printed cross-view relation, an independent
  value-independent same-component subject in the target view, and compatible
  property/direction/scale authority.

### G4H-Q5 — Type-level match must not imply physical-instance identity
(SHEET-010 ↔ SHEET-013, U2 / 1500 mm)

- **Engine stage:** type-level equality only.
- **Question:** Do the data support only that the same specified U2 pad type has
  the same 1500 mm dimension on both sheets, not that it is the same physical pad?
- **Missing evidence:** instance identity and location/identifier evidence — the
  engine intentionally does not claim them.

### G4H-Q6 — Rejected/ambiguous candidate (SHEET-015 → SHEET-023, callout `5`)

- **Engine stage:** unresolved navigation link; no unique printed target view
  heading equals the callout label; no subject or comparison.
- **Question:** Is the printed callout still a genuine reference to the target
  drawing, and what independent evidence would be required before navigation is
  admitted?
- **Missing evidence:** a unique printed target view heading, and a grounded
  source view for the callout.

## 4. What the reviewer must not do

- Do not treat type-level equality as same-instance agreement.
- Do not convert a navigation link into an engineering finding.
- Do not confirm a relationship merely because both values are equal.
- Do not copy confidential drawing content into the evaluation record.
- Do not record an invented time saving or confidence score.

## 5. Pilot usefulness evaluation (Phase 5)

The worksheet records, per case:

- tasks attempted;
- correct automatically located references;
- correctly highlighted source evidence;
- useful confirmed comparisons;
- incorrect or misleading suggestions;
- items requiring manual intervention;
- observed decision time;
- observed time spent locating the relevant source drawings;
- subjective reviewer confidence (feedback, not algorithmic confidence);
- tasks where the application offered no useful assistance.

All aggregate values remain `null` until a human reviewer supplies observed
results. No time saving is claimed. The status is **pending**, not completed.

## 6. Result handling

When a reviewer completes the worksheet:

1. Keep the decision and rationale as supplied; do not rewrite them as engine
   output.
2. Recompute aggregates only from recorded observations.
3. Report negative and no-useful-assistance outcomes explicitly.
4. Treat any disagreement as evidence about the admission boundary, not as an
   instruction to weaken a deterministic verifier.

## 7. Current conclusion

The application now gives a reviewer an actionable, truthful path to the missing
subject evidence, while keeping navigation, type-level equality and
same-instance correspondence distinct. The next feature decision must be based
on the completed qualification results; no new geometric matching heuristic is
authorized or implemented by G4H.
