# BULK-REVIEW — FINAL INSTALLED ACCEPTANCE (0.9.3)

**Date:** 2026-11-05  
**Release:** 0.9.3  
**Build source commit:** `f7b7b6f664df6813b2a8d0f609ef32b062b90c57`  
**Installed application:** `Teikningayfirferð 0.9.3` (installed on MAIN)  
**Acceptance type:** self-acceptance of the installed Windows application; **not** an independent adversarial review

## Verdict

**PASS — 0.9.3 READY FOR CONTROLLED PILOT**

No product defect was found. The previously missing end-to-end installed Tauri/WebView2 bulk-write journey was exercised successfully. The accepted 0.9.3 artifact was not rebuilt or modified. The USB was not attached during this session, so it was neither read nor changed; no USB refresh was required.

## 1. Release and artifact identity

| Item | Value |
|---|---|
| Release installer | `dist/phase6c/release/Teikningayfirferd-Setup-0.9.3-x64.exe` |
| Installer bytes | `342,711,263` |
| Installer SHA-256 | `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D` |
| Expected accepted SHA-256 | `91D10699272234AB824550F25AA380A34DF1892489D41F97F0381A18F4DF406D` |
| Match | **YES** |
| Installed app version | `0.9.3` (FileVersion / ProductVersion) |
| Installed app SHA-256 | `2F747D734756C3549015A6BD9A98F15FC569139C139ED518F5C1EC3DDDE0171C` |
| Installed engine SHA-256 | `DB7FB6078D0B4AA561D9350DB32335E2F8F3E5D5C89B23EB15C92D4FCEC2F370` |
| USB attached during acceptance | **NO** — not read, modified or re-hashed |
| USB action | **None** (no defect, no rebuild) |

Evidence: `snapshots/bulk_review/release-integrity.json`.

## 2. Isolation and method

The actual installed 0.9.3 Tauri/WebView2 application and its frozen backend were launched with a dedicated disposable environment:

- `BIM_APP_ROOT=%TEMP%\kilo\core_results_9\bulk_installed\app`
- `BIM_ENGINE_DATA_ROOT=%TEMP%\kilo\core_results_9\bulk_installed\engine`
- `WEBVIEW2_USER_DATA_FOLDER=%TEMP%\kilo\core_results_9\bulk_installed\webview2`
- WebView2 DevTools target: `http://tauri.localhost/` on a dedicated loopback debugging port
- Automation was attached only to that explicitly identified installed-application target. No personal browser tab, MAIN user data, installed production database or client drawing was touched. The real MAIN data root `%LOCALAPPDATA%\Teikningayfirferd` was not used; its newest database remained dated 2026-10-30. The delivered USB was not attached.

The synthetic fixture contains **38 findings** in `CORE-RESULTS-9 A` (19 accepted, 19 unreviewed) and a second project `CORE-RESULTS-9 B` with a distinct run. Findings use native point anchors and synthetic two-sided PDFs produced by the production extract → index → detect path.

## 3. Installed write-path journeys

Evidence: `snapshots/bulk_review/installed-bulk-write.json` — **8/8 PASS**.

| # | Journey | Result |
|---|---|---|
| 1 | Load project with at least 38 findings | **PASS** — 38 visible; 19 accepted / 19 unreviewed; 1 audit event |
| 2 | Select one finding normally; verify two-sided marked PDF evidence | **PASS** — finding `#2` active; 2 PDF panes; 1 evidence marker per pane; canvas present |
| 3 | Enter multi-select; Ctrl+click non-contiguous; Shift+click range | **PASS** — explicit selection `21, 23, 24, 25` |
| 4 | Inspect confirmation dialog and exact selected count | **PASS** — “4 athugasemdir”; confirm list 4 rows; `Framkvæma á 4` enabled |
| 5 | Cancel and prove zero writes | **PASS** — authoritative changed IDs `[]`; events `1 → 1`; UI statuses unchanged; multi-select stayed active |
| 6 | Apply **Hafna — á ekki við** to a selected group | **PASS** — 8 selected (`2, 4, 5, 6, 7, 8, 9, 10`); confirmation 8 rows; toast “8 athugasemdum breytt.” |
| 7 | Verify exactly those findings changed | **PASS** — changed IDs exactly `[2,4,5,6,7,8,9,10]`; 8 new events; status `rejected`; shared note on every row |
| 8 | Verify unrelated findings remain unchanged | **PASS** — no unselected row changed status, revision or note |
| 9 | Apply another action to a different selected group | **PASS** — `11, 13, 15` → `deferred`; toast “3 athugasemdum breytt.” |
| 10 | Verify independent review events and correct revisions | **PASS** — 3 new independent events; revisions `2`; each finding’s existing note preserved |
| 11 | Restart the installed application | **PASS** — full process close and relaunch |
| 12 | Verify persisted decisions | **PASS** — 38 visible; `14 accepted / 8 rejected / 4 deferred / 12 unreviewed`; 14 events; UI statuses match SQLite; multi-select off |
| 13 | Verify correct selected-finding evidence after restart | **PASS** — rejected finding `#2`; 2 PDF panes; 1 marker per pane; detail shows `Hafnað` and the bulk note |
| 14 | Generate management and detailed reports | **PASS** — both generated through the installed UI and native Save As (6 and 82 pages) |
| 15 | Ask the deterministic assistant a review-status question | **PASS** — rejected answer **8**, pending answer **12**, both match authoritative SQLite |

### 3.1 First bulk decision — authoritative rows

Selected by Ctrl+click and Shift+click: `2, 4, 5, 6, 7, 8, 9, 10`.

- Confirmation summary: “Þú ert að fara að framkvæma „Hafna — á ekki við“ á 8 athugasemdum. Viltu halda áfram?”
- Confirm list: “Athugasemdir sem breytast (8)” — 8 rows.
- Result toast: “8 athugasemdum breytt.”
- Authoritative result: all 8 rows `rejected`; revisions `1` for originally unreviewed rows and `2` for originally accepted rows; shared note `Synthetic lotuyfirferð 0.9.3 installed acceptance` on all 8.
- Exactly 8 `review_events` appended, all `new_status=rejected`, with per-finding resulting revisions.
- No unselected finding changed; multi-select exited after success.

### 3.2 Second independent action

Selected `11, 13, 15`; action `Þarfnast frekari rannsóknar`.

- Confirm list: “Athugasemdir sem breytast (3)”.
- Result toast: “3 athugasemdum breytt.”
- All three rows `deferred`, revision `2`.
- 3 independent events appended; each event preserves that finding’s pre-existing note.
- No unrelated row changed.

### 3.3 Stale-revision conflict and atomic rollback

A genuine concurrent reviewer decision was made through the installed frozen engine’s public `review-visual-finding` command (not a direct SQL `UPDATE`): finding `#14` changed from `unreviewed` revision `0` to `deferred` revision `1` while the UI confirmation was open for `14, 16, 18`.

- UI action: `Hafna — á ekki við` on 3 findings.
- Truthful failure toast: “Engum athugasemdum var breytt (3 í lotunni): athugasemdin hefur breyst síðan hún var sótt (vænt 0, raun 1)”.
- **No success toast was shown.**
- Authoritative final state: `#14` remains `deferred` revision `1`; `#16` and `#18` remain `unreviewed` revision `0`; **zero** events for `#16`/`#18`.
- The confirmation modal closed; the failed selection remained visible (3 selected) and no partial write occurred.

### 3.4 Project/run context invalidation

- A selection (`21, 22`) was made in project A.
- Switching the topbar to project B (a distinct project with a distinct `run_id`) cleared the selection and hid the bulk toolbar.
- Switching back to project A did not resurrect the selection or the toolbar.
- Authoritative changed IDs during the switch: `[]`.

This confirms the UI cannot apply a stale project/run selection; the native command also resolves the run identity from the registered project, not from frontend-supplied context.

## 4. Failure-safety summary

| Check | Result |
|---|---|
| Cancellation writes nothing | **PASS** — 0 rows, 0 events |
| Stale revision rolls back whole batch | **PASS** — no partial updates |
| No premature success | **PASS** — success toast absent; explicit failure toast |
| Project/run change invalidates selection | **PASS** — 0 selected and no toolbar after switch |
| Single-finding workflow still works | **PASS** — finding `#20` accepted with note and exactly one audit event; persisted across restart |
| Engineering evidence/comparison authority unchanged | **PASS** — no comparison or evidence write was made by this acceptance |

## 5. Installed UI quality

| Check | 1280×800 | 1600×900 |
|---|---|---|
| CSS viewport | `1264 × 761` | `1584 × 861` |
| Horizontal document overflow | None (`scrollWidth = innerWidth`) | None (`scrollWidth = innerWidth`) |
| Bulk toolbar inside viewport | Yes | Yes |
| All four action buttons visible and unclipped | Yes | Yes |
| Confirmation dialog inside viewport | Yes | Yes |
| Modal internal horizontal overflow | None (`758 / 758`) | None (`758 / 758`) |
| Footer buttons visible and unclipped | Yes | Yes |
| Selected-row and active-evidence styling distinct | Yes (`multi-selected` outline vs `active`) | Yes |
| Toast count after checks | 0 | 0 |

Keyboard isolation:

- In the confirmation note field, `Ctrl+A` selected exactly the 3 characters in the textarea (`selectionStart=0`, `selectionEnd=3`); the bulk selection remained 3.
- After focusing the PDF.js pane and pressing `Ctrl+A`, the bulk selection remained 3.
- No toolbar, row or evidence state was changed by those keys.

Screenshots:

- `snapshots/bulk_review/screenshots/08-installed-ui-1280.png`
- `snapshots/bulk_review/screenshots/09-installed-confirm-1280.png`

## 6. Restart, persistence, reports and assistant

Evidence: `snapshots/bulk_review/installed-restart.json` — **5/5 PASS**; authoritative snapshot: `snapshots/bulk_review/final-review-state.json`.

### 6.1 Persisted state

After a full process restart:

- 38 findings; UI statuses matched SQLite exactly.
- Counts: **14 accepted, 8 rejected, 4 deferred, 12 unreviewed**.
- Audit events: **14**.
- Multi-select was off; no stale selection survived.

### 6.2 Persisted single-finding decision

Finding `#20`:

- `review_status=accepted`
- `review_revision=1`
- note `Synthetic single-finding decision after restart`
- exactly one audit event: `unreviewed → accepted`, resulting revision `1`
- the installed detail panel showed `Samþykkt` and the persisted note after restart.

### 6.3 Reports

Both reports were generated through the installed Tauri UI and the native Save As dialog after the write journey:

| Report | Pages | Bytes | SHA-256 |
|---|---:|---:|---|
| Management | 6 | 162,984 | `58f52867e9507a7c41d5e30d945afc38ae89d4f9987606abe545baa1315d8a62` |
| Detailed | 82 | 360,839 | `e3c1eda85958c0f596aa9cf0f23d6837d1ac344044d654b709e2e349a1cc7c24` |

Report verification against authoritative SQLite (`snapshots/bulk_review/report-verification.json`) returned **PASS**:

- Management summary: total 38; pending 16; confirmed 14; rejected 8; stale 0.
- Detailed summary: confirmed 14; investigation 4; unreviewed 12; rejected 8; stale 0; total 38.
- Detailed group finding IDs matched SQLite exactly:
  - confirmed: `1, 3, 17, 19, 20, 21, 23, 25, 27, 29, 31, 33, 35, 37`
  - investigation: `11, 13, 14, 15`
  - unreviewed: `12, 16, 18, 22, 24, 26, 28, 30, 32, 34, 36, 38`
  - rejected: `2, 4, 5, 6, 7, 8, 9, 10`
- The detailed report contains all 38 finding IDs, the bulk shared note 8 times, and the single-finding note once.

The Results last-report card is in-memory UI state and is not expected to survive a further process restart. The PDF files and their verified content are the authoritative evidence; this is not a product defect.

### 6.4 Deterministic assistant

Through the installed Results assistant:

- “Hversu mörgum athugasemdum hefur verið hafnað?” → “**8 athugasemdum hefur verið hafnað.** …”
- “Hvað er eftir að yfirfara?” → “**12 athugasemdir í gildandi niðurstöðu bíða yfirferðar.**”

Both answers match the authoritative state (`rejected=8`, `unreviewed=12`). No model, provider or network call was used.

## 7. Defects and limitations

**No product defect was found.**

Limitations and observations:

1. **USB not attached.** No USB mass-storage device was present during this acceptance. The USB was not read, modified or re-hashed. The local release installer still matches the accepted SHA-256; no USB refresh was required because no defect was found.
2. **Detailed report runtime.** The 82-page detailed report took approximately 11 minutes to render on this host. This is a performance observation, not a correctness blocker. The acceptance harness therefore waits for the file and completed card state rather than a transient toast.
3. **Last-report card is session state.** After a further restart, the Results card does not display the previously generated report. The PDF files exist and verify; the card is not a persisted record.
4. **Conflict setup.** The stale-revision conflict was provoked by a legitimate concurrent review decision through the installed frozen engine’s public review command. The bulk action and rollback themselves were executed through the installed UI.
5. **Self-acceptance.** This is an implementation self-acceptance, not an independent adversarial review or human/organizational certification.

## 8. Evidence index

| Artifact | Purpose |
|---|---|
| `snapshots/bulk_review/installed-bulk-write.json` | 8/8 installed UI write-path journeys with SQLite assertions |
| `snapshots/bulk_review/installed-restart.json` | 5/5 restart, persistence, report and assistant journeys |
| `snapshots/bulk_review/report-verification.json` | Independent read-only report-text vs SQLite verification |
| `snapshots/bulk_review/final-review-state.json` | Final authoritative SQLite review rows and audit events |
| `snapshots/bulk_review/release-integrity.json` | Installer/installed binary hashes and USB status |
| `snapshots/bulk_review/screenshots/08-installed-ui-1280.png` | Installed multi-select UI at 1280×800 |
| `snapshots/bulk_review/screenshots/09-installed-confirm-1280.png` | Installed confirmation dialog at 1280×800 |
| `snapshots/bulk_review/tools/` | Reproducible acceptance probes and read-only verifiers |

## 9. Final decision

The single verdict is recorded at the top of this document: **PASS for controlled pilot**. The accepted 0.9.3 release, installed MAIN application and delivered USB installer are retained unchanged. No production source, accepted artifact, engineering logic, comparison authority or user project was modified.
