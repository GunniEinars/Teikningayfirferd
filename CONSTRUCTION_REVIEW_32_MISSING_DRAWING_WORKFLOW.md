# CONSTRUCTION REVIEW-32 — User-assisted missing-drawing workflow

**State:** implemented in the frontend over the existing review contract; no
schema, comparator, evidence store, provider, OCR/VLM or scheduler change.
Uncommitted, unreleased and not independently reviewed.

## Permanent product principle

Analyze the drawings the user supplies as thoroughly as the evidence allows.
Report what the evidence supports. Clearly identify what cannot be checked.
Never treat missing source material as an engineering defect merely because it
was not supplied. Help the user resolve it while preserving their control and
previous work.

An absent drawing is not automatically an incorrect drawing. A valid reference is
useful evidence even when its target is outside the selected collection. A
navigation edge is not a same-subject comparison.

## Implemented behaviour

The Results view gains **“Teikningar sem vantar í safnið”**, derived only from
existing document-completeness findings and their persisted per-occurrence
evidence. Per missing target it shows:

- the exact referenced drawing identifier;
- the persisted resolution status (for example `Markteikning ekki í pakka`);
- the supplied drawings that contain the reference;
- the occurrence count and the reviewer state;
- a row click that opens the representative finding in Drawing Review.

The card states explicitly that this is a documentary completeness item, not an
engineering defect, that the supplied collection may be a subset, what remains
unverifiable until the drawing is supplied, and how to add it: copy the PDF into
the same source folder and re-run the ordinary local full review. The two actions
are real, not inert:

- **Opna teikningamöppu** → existing `reveal_folder`;
- **Endurgreina eftir viðbót** → existing ordinary local full review, behind an
  explicit confirmation (V2 engineering profile when available, otherwise the
  basic local profile). It never silently selects a cloud provider.

No file copier, automatic retrieval, second file manager or second review store
was added. Source drawings are never modified or copied by the action.

## Add-drawing proof (disposable SET-A copy)

| Metric | Before (115) | After (116) |
|---|---:|---:|
| References | 1 404 | 1 420 |
| Document-completeness references | 14 | 13 |
| Current findings | 19 | 18 |
| Issue groups | 7 | 7 |
| Comparisons / current | 24 / 24 | 24 / 24 |

The removed referenced sheet (`21031-TC-902-20100-3-00-001`, 21 occurrences on
A41/A42/A44) was document completeness before and resolved after. The prior run
and its accepted review remained (`accepted`, revision 1, one audit event); the
prior 19 findings and 24 comparisons remain as history. A full re-analysis
creates a new immutable run and inserts no duplicate comparison row within it.

All 67 absent `callout_target` references and both absent `body_standalone`
references are surfaced. The 450 unresolved `note_reference` tokens
(steel/product designations such as `HI215-11-20`) are not drawings and are
correctly not promoted to completeness.

## Native source-app proof

The isolated source Tauri/WebView2 app (dedicated roots/profile/CDP target)
loaded the 116-sheet after-run and rendered the card with **13 real missing
targets**, both actions and the honesty copy. A row click navigated to
**Teikningayfirferð**; **Endurgreina eftir viðbót** opened the exact confirmation
and cancel started no analysis. Opna teikningamöppu was not clicked.

## Limitations

- A full re-analysis creates a new run; the prior run and review are preserved in
  the database, but there is no side-by-side supersession/diff UI. The current
  Results contract shows the new run.
- The native card/actions were verified in the isolation debug app, not the
  installed/frozen application.
- Automatic retrieval from arbitrary paths is deliberately not implemented.

Evidence: `snapshots/construction_review_32/missing-drawing-add-back-proof.json`
and `snapshots/construction_review_32/regression-summary.json`.
