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

The release was built from clean commit
`541caf19c51a4af4652970ae2cd275fbfbfd57fb` after the native source-app
acceptance passed.

| Field | Value |
|---|---|
| Version | **0.9.5** |
| Channel / mode | release / installed |
| Installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.5-x64.exe` |
| Installer bytes | 342,747,127 |
| Installer SHA-256 | `51E62304815F3512B51C1EE30DC2BAC8A5945AA05ECCDDC47CCF522891B6F90F` |
| Built at (UTC) | 2026-11-06T10:20:26Z |
| Main exe SHA-256 | `1DE2196AFE1E933FA4F8EA4ED658A26202C354F12F3BAE7A729743B561DF43F4` |
| Engine SHA-256 | `CA9C69A4B8F314BEF192D03096B4BFA49CC8A5F3DA1F5F855E6459A737435977` |
| Engine tree | 128 files, `ff45f12d21b79b58c6dc4b060448f819918dead0e35ee3fab0b987bb2e0f53b8` |
| Payload | full approved OCR bundle (3 models + marker) and offline WebView2 1.3.315.17 |
| Manifest | `dist/phase6c/release/build-manifest-0.9.5.json` |
| Signature | unsigned |

### MAIN upgrade

- MAIN data (`%LOCALAPPDATA%\Teikningayfirferd`) and the 0.9.4 application
  directory (`%LOCALAPPDATA%\Teikningayfirferð`) were backed up first with a
  verified byte-for-byte copy; the copies match 2,855 files / 664,631,018 bytes
  and 131 files / 326,742,490 bytes respectively.
- The installer was run with the standard per-user NSIS workflow (`/S`, no
  elevation). Exit code 0. Registry `DisplayVersion` and the installed
  file/product versions are **0.9.5**; the installed main exe and engine hashes
  match the manifest exactly.
- MAIN data after the upgrade: **18 databases, all byte-identical to the
  pre-install hashes (0 changed)**; 2,855 files / 664,631,018 bytes unchanged.
- The installed app was then exercised against the **isolated synthetic
  fixture**, not MAIN data, with `BIM_APP_ROOT` / `BIM_ENGINE_DATA_ROOT` /
  `WEBVIEW2_USER_DATA_FOLDER` and CDP port 9336.

### Installed 0.9.5 acceptance

`installed-native-visibility.json` — 17/17 steps passed on
`http://tauri.localhost/`: all four decisions, single and bulk review under
Virkar/Allar/Hafnað, `Allar` retained the selected rejected row with both PDF
panes, and bulk rejection under Virkar left the filter at Virkar with the
rejected rows gone.

`installed-native-restart.json` — after a full process restart: 32 actionable
rows, 38 under Allar, 6 under Hafnað, project B isolated, project A restored.

`installed-native-results-filters.json` — explicit Results
`Óyfirfarið`/Allar/`Hafnað` filters agreed for single and bulk rejection.

`installed-native-sqlite.json` — 38 findings, exact status counts, 31
append-only events and correct revision sequences.

The installed run used the frozen engine and recorded no console, page or
failed-request errors.

Installed frozen-engine preservation checks
(`installed-engine-diagnostics.json`):

- offline OCR profile `offline_full_review`: `state=available`,
  `qualification_authorized=true`, `models_verified=true`,
  `backend_available=true`, 3 approved models, RapidOCR 3.10.0 / ONNX Runtime
  1.31.0 CPU;
- grounded deterministic assistant 1.3.0 answered
  `findings.rejected` with **9**, matching the SQLite status count, with no
  model or network required;
- both report kinds rendered from the same isolated fixture: management 6 pages
  / 156,116 bytes and detailed 82 pages / 350,454 bytes.

### USB delivery

The USB was **not assumed present and was not modified**. The technical drafter
previously received 0.9.4, so **a new 0.9.5 transfer is required** before that
handoff is current. No delivery files were silently overwritten.

## 6. Limitations and honesty

- This is an implementer **self-acceptance**, not an independent adversarial
  review, human certification or release gate by itself.
- The change is presentation/state coordination only; it does not change
  engineering findings, comparisons, evidence, review audit semantics or the
  review backend.
- Native Save As and PDF report generation are not part of this UI-only slice
  and were not re-automated here.
- The single-process full Python suite was not run for this slice; focused
  review tests (96), Rust (173 + 3 integration), all desktop contracts and the
  installed/source native acceptance passed.
- Two pre-existing packaging-test environment failures remain and are not
  caused by this change: three `workspace_paths` assertions about the
  mis-encoded sibling folder names, and one `offline_installer` assertion that
  still expects packaging workflow `1.3.0` instead of the current `1.4.0`.
- The installed app was verified against the isolated fixture; MAIN production
  project data was not opened or written. That preserves user data but means a
  fresh MAIN-data UI journey is not part of this record.
- The release is unsigned and remains **NOT READY FOR GENERAL SIGNED
  DISTRIBUTION**; it is **READY FOR A CONTROLLED, POLICY-PERMITTED
  TECHNICAL-DRAFTER PILOT**.
