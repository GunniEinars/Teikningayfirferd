# Review visibility consistency — single and bulk review (2026-11-06)

Release: **0.9.5** (unsigned; self-acceptance, not independently reviewed).
Scope: one focused Results/Drawing Review UI consistency correction. No review
backend, status vocabulary, audit history, comparator, provider, OCR/VLM,
schema, engineering evidence, installer policy or installed-data schema change.

## 1. Confirmed defect and root cause

The two review paths did not share filter semantics:

- **Single review** persisted the decision, then resolved the selection inside
  the chosen view (`Virkar`/`Allar`/`Hafnað`). A rejection left `Virkar`
  because that view excludes rejected rows; it remained in `Allar`.
- **Bulk review** persisted the atomic batch through the same review service and
  then re-read the authoritative contract. `loadContract()` saw that the
  currently selected row no longer matched `Virkar` and **silently changed the
  view to `Allar`** before re-rendering.

That is why an owner could see a bulk-rejected row remain visible under `Allar`
while a single-rejected row disappeared. The discrepancy was a hidden filter
rewrite, not a difference in persistence, status, or audit history.

A second, narrower path had the same problem: if the reviewer typed a newer note
while a single save was in flight, the write response widened `Virkar` to
`Allar` instead of preserving the chosen view and the unsaved draft.

## 2. Correction

The smallest coherent correction is in the existing state/filter architecture:

- `reviewSelectionAfterMutation(findings, mode, currentKey, preserveCurrent)`
  resolves the selection **inside the chosen view**:
  - `Allar` keeps the row, including a rejection.
  - `Virkar` and `Hafnað` move to the nearest row that still matches, or clear
    the detail panel when the view is empty.
  - A dirty reviewer draft preserves the current finding and the chosen view.
- `loadContract()` now uses that helper after an authoritative refresh. It never
  widens `state.reviewListMode`.
- The single-save dirty-draft branch no longer widens the view; it retains the
  selected finding, its marked PDF evidence and the unsaved note.

No second Results state system, review store, filter type or backend change was
introduced. Single review and bulk review still use the same Phase 5C review
service and the same authoritative contract.

### Changed files

| File | Change |
|---|---|
| `desktop/src/findings.ts` | Shared filter-preserving selection helper |
| `desktop/src/state.ts` | Contract refresh and timed single-save no longer rewrite the chosen view |
| `desktop/scripts/review_list_test.mjs` | Regression cases for Allar/Virkar/Hafnað, rejection/acceptance and unsaved draft |
| `desktop/scripts/layout_contract_test.mjs` | Contract guard that the refresh path uses the shared helper |
| `README.md`, `TESTING.md`, `CHANGELOG.md` | Canonical documentation |

## 3. Required behavior verified

For both single and bulk actions:

| Condition | Single | Bulk |
|---|---|---|
| `Allar` after rejection | row remains, `Hafnað`, selected, both PDF panes stay loaded | rows remain under `Allar`, filter stays `Allar` |
| `Virkar` after rejection | rejected row leaves; filter stays `Virkar`; next actionable row selected | rejected rows leave; **filter stays `Virkar`** (the reproduced regression); next actionable row selected |
| `Hafnað` after acceptance | accepted row leaves; filter stays `Hafnað` | accepted rows leave; filter stays `Hafnað` |
| Results `Óyfirfarið` after rejection | row disappears | rows disappear |
| Results Allar/`Hafnað` after rejection | row visible as `Hafnað` | rows visible as `Hafnað` |
| All four decisions (`accepted`/`rejected`/`deferred`/`resolved`) | status and visibility agree | status and visibility agree |
| Persistence before success | success only after the authoritative write returns | success only after the atomic batch and contract refresh |
| Audit/revisions | append-only events and revisions preserved | append-only events and revisions preserved |

## 4. Test evidence

### 4.1 Source and contract tests

- `cd desktop; npm run typecheck` — passed.
- All desktop contract scripts — passed. `npm run test:layout` is **146/146**;
  `review_list_test.mjs` includes the new filter-preserving cases.
- Focused Python review tests:
  `tests/test_bulk_review.py tests/test_phase5c_review.py
  tests/test_phase5c_bridge_review.py tests/test_wp6_review_assistant.py`
  — **96 passed**.
- `cd desktop/src-tauri; cargo test` — **173 passed, 0 failed, 1 ignored** plus
  3 integration tests.

### 4.2 Actual Tauri/WebView2 source-development app

Fixture: disposable 38-finding synthetic production-pipeline run (two projects,
real synthetic PDFs) with isolated `BIM_APP_ROOT`, `BIM_ENGINE_DATA_ROOT` and
`WEBVIEW2_USER_DATA_FOLDER`. Evidence: `snapshots/review_visibility_unification/`.

- `native-visibility.json`: 17 steps passed. Single and bulk review for all four
  decisions; `Allar` keeps rejected rows and the selected evidence; `Virkar`
  hides rejected rows **and stays `Virkar`** for bulk (the corrected defect);
  `Hafnað` loses accepted rows; two PDF panes remain loaded under `Allar`.
- `native-restart.json`: after a full process restart, default `Virkar` has 32
  rows with no rejected row, `Allar` has 38, `Hafnað` has 6, project B remains
  independent and project A is intact after switching away and back.
- `native-results-filters.json`: explicit Results `Óyfirfarið` hides a rejected
  row, while Allar and `Hafnað` show it, for both single and bulk rejection.
- `native-sqlite.json`: 38 findings, exact status counts (21 accepted, 9
  rejected, 4 deferred, 4 resolved), 31 append-only events, every non-null
  expected revision advanced by one and every finding revision equals its last
  event revision.
- No console, page or failed-request errors were recorded by the probes.

## 5. Release delivery

To be completed after the release-channel build and isolated/MAIN installation.

- Version: 0.9.5
- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.9.5-x64.exe`
- SHA-256: pending
- Installed behaviour: pending
- USB: not assumed present; delivery status will be reported after the build.

## 6. Limitations and honesty

- This is an implementer **self-acceptance**, not an independent adversarial
  review, human certification or release gate by itself.
- The change is presentation/state coordination only; it does not change
  engineering findings, comparisons, evidence, review audit semantics or the
  review backend.
- Native Save As and PDF report generation are not part of this UI-only slice
  and were not re-automated here.
- The installed/frozen GUI acceptance, MAIN upgrade and release artefact
  verification are recorded in §5 only after they actually occur.
