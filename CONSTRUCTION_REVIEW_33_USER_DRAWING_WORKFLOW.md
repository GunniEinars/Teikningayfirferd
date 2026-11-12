# CONSTRUCTION REVIEW-33 — User-assisted drawing-addition workflow

Date: 2026-11-11
Status: implemented in source, uncommitted, unreleased, not pushed, not independently reviewed.

## What CR32 left open

CR32 added a truthful Results card (`Teikningar sem vantar í safnið`) but the two
actions did not let the application accept a document:

- `Opna teikningamöppu` only opened the folder in Explorer.
- `Endurgreina eftir viðbót` only opened a confirmation dialog.
- Adding the sheet still required a manual copy outside the application.

CR33 completes the workflow with the smallest addition that fits the existing
architecture. There is no second project database, file manager, index or
scheduler.

## Reused versus added

Reused unchanged:

- project registry and project folder/relink root;
- the ordinary full-review job (`extract → index → detect`);
- source-folder discovery and the verified per-run source snapshot;
- reference reconciliation and R-D1/R-E1 findings;
- the review service, review events and per-run history;
- Results, Review, coverage, source freshness, reports and assistant;
- the native Tauri/WebView2 shell and its existing native dialog plugin.

Added:

- Rust command `choose_pdf_files` — native multi-PDF picker.
- Rust command `add_source_drawings` — validated copy into the project's
  registered source collection.
- `api.choosePdfFiles` / `api.addSourceDrawings` and result types.
- One card action `Bæta við teikningum…` with an explicit copy confirmation and
  an explicit re-analysis offer.
- Three Rust unit tests covering copy, refusal/skip/no-overwrite, and
  case-insensitive containment.

## Safety rules of the addition

`add_source_drawings` refuses to run while a job for that project is active or
paused (the existing exclusive job guard is held for the copy). Every selected
file is validated: absolute path, existing regular file, `.pdf`, non-empty,
bounded size, `%PDF-` header, and not already inside the collection. A file with
the same name as an existing drawing is skipped, never overwritten. Files are
written to a unique temporary name in the destination and renamed into place;
on any failure every file added by that call is removed again, so the
collection is either fully updated or unchanged.

The registry's `pdf_count` and `pdf_total_bytes` are refreshed from the actual
folder. The previous run's `source_folder_hash` is deliberately not rewritten:
it records what was analysed, and the existing source-freshness check reports
the added drawing as a change until the user starts a new review.

The originals are only read. The user confirms the copy; the target is the
project's registered drawing folder (or its verified relink root). No automatic
search outside the selected sources, no internet retrieval, and no incremental
analyser is claimed.

## Verified user journey (real source Tauri/WebView2 app)

1. New Project wizard registered a disposable 115-PDF collection.
2. Ordinary local review completed: 115/115 pages, 19 findings, 24 comparisons.
3. Results showed **14 missing targets / 89 occurrences**, including
   `21031-TC-902-20100-3-00-001` with **21 occurrences** on A41/A42/A44.
4. Clicking the row opened the real source evidence (source PDF with the recorded
   location; target pane empty).
5. The finding was deferred with the ordinary review control and saved
   (finding 1, revision 1, event 1).
6. `Bæta við teikningum…` opened the native PDF picker; one file was selected;
   the application confirmation listed one drawing; the copy succeeded and the
   toast reported 116 drawings.
7. The offered re-analysis was started from the UI and completed a new run:
   **13 missing targets / 68 occurrences**, **18 findings**, **24 comparisons**
   (24 equal, 0 different).
8. The omitted target is resolved and is no longer an active completeness item.
9. The old run and its deferred review are preserved; the new run has no
   transferred acceptance for the resolved claim.
10. Restart, duplicate-input idempotence and an unchanged repeat review were
    verified (see `CONSTRUCTION_REVIEW_33_ACCEPTANCE.md`).

Evidence: `snapshots/construction_review_33/add-back-ui-result.json`,
`snapshots/construction_review_33/native-acceptance.json`.

## Counts are not collapsed

`14 → 13 targets` and `89 → 68 occurrences` are different units. A target
referenced 21 times is one missing drawing with 21 navigable source occurrences.
The 67 absent `callout_target` and 2 absent `body_standalone` references are 69
references; one is a foreign-project identifier reported as reference quality,
leaving 68 document-completeness occurrences. The 450 `note_reference` tokens are
steel/product designations, not drawing references, and are never presented as
missing drawings.

## Not claimed

- No new same-subject cross-drawing comparison was created. The added sheet had
  no newly admissible value-independent shared subject; that is a correct
  refusal, not a completed check.
- The installed/frozen application was not exercised.
- The copy action writes into the project's source collection; on a
  synchronization-managed folder that is a user-visible write, which is why the
  UI asks for an explicit confirmation and states that only originals are read.
