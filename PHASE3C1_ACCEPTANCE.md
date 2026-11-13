# PHASE 3C-1 — Previous-decision banner in the Review pane (TypeScript only)

## 1. Phase and goal

Show the PHASE 3A read-only `previous_decision` projection in the Review detail
pane without applying it. A candidate is confirmable in one explicit human
action; a needs-confirmation projection is informational and may only prefill a
draft. The banner must never appear for an already-reviewed or machine-stale
finding, must never confirm while the draft is dirty, and must remain truthful
for an unknown future reason code.

The slice is UI only: no engine, Rust, bridge, schema, contract-shape, version,
PDF, assistant, bulk-review, list-filter or installed-data change.

## 2. Files changed

Production (3 files + 1 new pure helper):

- `desktop/src/types.ts` — new `PreviousDecision` and `ReviewCarry`; optional
  `Finding.previous_decision` and `ReviewContract.review_carry`.
- **new** `desktop/src/previous_decision.ts` — pure `previousDecisionView`,
  `reasonKey` and `confirmationNote`; no DOM or application state.
- `desktop/src/i18n.ts` — the `review.previous.*` banner, button, provenance and
  closed-reason texts.
- `desktop/src/views/teikningayfirferd.ts` — the banner above the status/note
  controls, the two explicit actions, and focus-preserving button updates on the
  existing `reviewDirty` event.

Tests and evidence:

- **new** `desktop/scripts/previous_decision_test.mjs`, wired as
  `npm run test:previous-decision`;
- `desktop/scripts/localization_contract_test.mjs` — the previous-decision labels
  and reason keys;
- **new** `snapshots/phase3c1/tools/build_fixture.py`,
  `launch_exe.ps1`, `native_acceptance_probe.mjs`, `results_check.mjs` and
  `verify_db.py`;
- `snapshots/phase3c1/native-acceptance.json`,
  `native-results-check.json` and `db-verification.json`.

Docs: `CHANGELOG.md`, `TESTING.md` and this file.

## 3. Behaviour

`previousDecisionView(finding, draftDirty)` returns `null` when there is no
`previous_decision`, when `review_status` is present and not `unreviewed`, or
when `machine_stale` is true. A `candidate` is shown only for an
`accepted`/`deferred` previous status; `canConfirm` additionally requires a clean
draft, and `canPrefill` always requires a clean draft. A `candidate` that carries
`rejected`/`resolved` is downgraded to needs-confirmation with
`rejected_or_resolved_never_auto` and can never confirm. Any unknown
classification or reason becomes the generic Icelandic explanation.

`confirmationNote(pd)` produces exactly:
`Staðfest eftir endurgreiningu. Fyrri ákvörðun: {status} {date} af {reviewer}.`
and appends the previous human note on a new line when present, capped at 300
characters. Tag-like and control characters are removed; the note is plain text.

The candidate action fills the draft (status + provenance note) through the
existing `chooseReviewStatus`/`setReviewNote` setters and calls the existing
`saveReview`, so the normal expected-revision write, review event, history and
toast all apply. A failed or conflicting save keeps the draft and uses the
existing error handling; nothing retries silently. “Nota sem drög” only fills
the draft and leaves it dirty and unsaved.

## 4. UI implementation

The banner is rendered inside the review panel above the saved-status/choice/note
controls. Candidate text names the previous status, date and reviewer and states
that the decision has not been transferred automatically. Needs-confirmation text
names the same facts and renders the exact closed reason sentence. The previous
note is always shown read-only inside the banner.

Confirmed and prefilled buttons are disabled while `state.reviewDraft.dirty` and
carry `title="Vistaðu eða hentu óvistuðum breytingum fyrst."`. Typing only updates
the live button state through the existing `reviewDirty` event, so the textarea
never loses focus. No new global state was added; the panel continues to
re-render on `selection`, `reviewDraft` and `contract`.

## 5. Unit and frontend tests

- `npm run test:previous-decision` — **passed**. Covers hidden states, candidate
  statuses, the rejected/resolved defence, dirty draft, unknown reason and
  classification, the exact reason texts, the provenance note and its 300-char
  cap, HTML stripping and i18n key presence.
- `npm run typecheck` — **passed**.
- `test:layout` **147/147**, `test:localization`, `test:review-list`,
  `test:review-draft`, `test:review-status`, `test:bulk-review`, `test:state`,
  `test:viewer-focus`, `test:settings-remove`, `test:analysis` and
  `test:assistant-context` — **all passed**.

## 6. Native fixture

`build_fixture.py` writes synthetic PDFs under
`%TEMP%\kilo\phase3c1\gui` and runs the production `extract → index → detect`
path twice. Run A's R-A1 (A42), R-A1 (A45), R-E1 and R-D1 are reviewed by a human
through `apply_review` as accepted, deferred, rejected and accepted. A41's bytes
then change; run B re-registers the unchanged current sources and carries the
production note `Fresh review after verified source change; previous_run=<run A>`.

Before the GUI opens the builder asserts the run-B contract:

- `source_freshness.status == "current"` and `current == true`;
- `review_carry.candidate_count == 2` and `needs_confirmation_count == 2`;
- accepted R-A1 → `candidate`, deferred R-A1 → `candidate`,
  R-E1 → `rejected_or_resolved_never_auto`, R-D1 → `evidence_changed`.

The builder fails closed if that shape is not produced.

## 7. Native acceptance

The actual isolated Tauri/WebView2 debug shell was attached through its verified
CDP endpoint (`http://127.0.0.1:9351`, exactly one `http://127.0.0.1:1420/` page
target) with current TypeScript served by Vite; no Rust source changed in this
slice. `native_acceptance_probe.mjs` passed **4/4 journeys**:

1. accepted candidate banner shows the correct `Samþykkt`, date and reviewer,
   shows the previous note, and confirms in one click; the banner disappears and
   the row shows `Samþykkt`;
2. deferred candidate shows `Frestað` and confirms; the row shows `Frestað`;
3. rejected previous decision shows the needs-confirmation banner with
   `rejected_or_resolved_never_auto`, **no confirm button**, and “Nota sem drög”
   fills the rejected draft without saving; the persisted badge remains
   `Óyfirfarið`;
4. evidence change shows `evidence_changed`.

Also proven: a dirty draft disables the candidate confirm and shows the exact
blocked title; switching to another finding while dirty is refused with the
existing 1B-R toast; discarding restores the clean banner. Console errors, page
errors, failed requests and JS dialogs were **0**.

An explicit Results check (`results_check.mjs`) confirmed the flat Results rows
for the accepted and deferred findings carry `Samþykkt` and `Frestað`
respectively.

## 8. Database verification

`verify_db.py` passed **29/29 checks** against the disposable database:

- accepted and deferred findings each have status accepted/deferred,
  `review_revision = 1`, exactly **one** run-B review event with
  `expected_revision = 0`, `resulting_revision = 1`, the correct new status and
  `origin = human_reviewer_local`;
- the database note is byte-equal to the note captured from the UI and ends with
  the previous run-A note; the head contains the Icelandic status label, the
  formatted date and the previous reviewer;
- the rejected and evidence-changed findings remain `unreviewed` with revision 0
  and **no** run-B event, proving the prefill did not save;
- run A's four human events are preserved.

## 9. Corrections and limitations

- The first native probe exposed a real UI defect: the two banner buttons were
  created without label text, so the confirm action could not be found or
  clicked. The buttons now render `Staðfesta fyrri ákvörðun` / `Nota sem drög`;
  the final probe and database verification above are from the corrected build.
- The pre-existing `tauri dev` rebuild did not complete in the bounded window, so
  the acceptance used the already-built debug shell with Vite serving the current
  TypeScript. This is the real Tauri/WebView2 application boundary; no Rust
  source changed.
- Installed/frozen GUI, installer, native Save As, PDF and assistant presentation
  were not exercised. They are outside this UI-only slice.
- The fixture is synthetic; it proves the carry presentation contract, not
  real-project engineering accuracy.
- A forced banner-save failure or revision conflict was not induced natively;
  the button calls the unchanged `saveReview` path, which keeps the draft and
  shows the existing error/conflict handling.
- No independent adversarial review has been performed.

## 10. No production data, installer, commit or push

No `%LOCALAPPDATA%\Teikningayfirferd` data, real project database, installed
application, installer, release or USB artifact was opened, written or
distributed. All native data is under `%TEMP%\kilo\phase3c1\`. No commit, push,
tag, reset, checkout, stash or installer build was performed; the existing dirty
working tree was preserved.

## Verdict

**PASS** — the PHASE 3C-1 UI scope is implemented and verified by unit,
frontend-contract and isolated native two-run acceptance. This is a
self-acceptance, not independent certification.
