# PHASE 1A — Óyfirfarið review view and next-undecided action

**Date:** 2026-11-12
**Status:** implemented in source, uncommitted, unreleased
**Scope:** TypeScript only (`desktop/src/findings.ts`,
`desktop/src/views/teikningayfirferd.ts`, `desktop/src/i18n.ts`,
`desktop/scripts/review_list_test.mjs`). No engine, Rust, schema or contract
change.

## 1. Step 0 — what "open" means and the undecided rule

**PROVEN from source:**

- `bim_review_engine/bim_engine/constants.py` defines `REVIEW_OPEN = "open"` as
  one of the six human `REVIEW_STATUSES`, with explicit `REVIEW_TRANSITIONS` in
  and out of it. It is a recorded reviewer status, not a machine state (the
  machine state is `MACHINE_DETECTED` / `machine_status`).
- `report_pdf.py` groups `open` with `deferred` as `investigation`, separate from
  `unreviewed`, and `desktop/src/views/nidurstodur.ts` lists it in
  `NON_UNREVIEWED_STATUSES`.
- `review_assistant.py` and `findingStats` count `unreviewed` + `open` together
  as "pending"/"needs review", which is why both readings were considered.

**Decision:** only `unreviewed` (or a missing/empty status, which the engine
treats as `unreviewed`) is **undecided**. `open` is an explicit human decision
and is excluded, as are `accepted`, `deferred`, `resolved` and `rejected`.

The rule lives in one exported function, `isUndecided(f)` in
`desktop/src/findings.ts`, and is used by the new view and both navigation
helpers.

## 2. Implemented

- `ReviewListMode` extended with `"unreviewed"`; `reviewListIncludes` dispatches
  to `isUndecided`. `active`, `all` and `rejected` behaviour is unchanged.
- New `nextUndecidedFinding(findings, currentKey)`: next undecided row strictly
  after the current row in contract order, wrapping once; never returns the
  current row; `null` when no other undecided row exists; `null`/unknown key
  starts at the first undecided row.
- Drawing Review mode select gains **Óyfirfarið** (after **Virkar**), with keys
  `review.list.unreviewed`, `review.list.emptyUnreviewed.title` and
  `review.list.emptyUnreviewed.body`.
- New **Næsta óyfirfarna** button next to the existing next-finding control. It
  operates on the findings visible in the current mode, shows the existing
  non-blocking toast (`review.nextUndecided.none`) when there is no other
  undecided row, and never wraps onto the current finding. Existing
  `goToNextFinding` is untouched.
- i18n keys added beside their neighbouring `review.list.*` / `review.*` keys.

## 3. Tests

Tests first; the new assertions failed before implementation because the module
did not export `isUndecided`/`nextUndecidedFinding` (right reason), then passed.

- `cd desktop; npm run test:review-list` — existing active/all/rejected
  assertions unchanged; new coverage for `isUndecided`, the `unreviewed`
  membership, `nextUndecidedFinding` (null/unknown key, following row, wrap,
  decided current row, single-row null, empty list, ignores decided rows) and
  `nextReviewListFinding` in `unreviewed` mode after a row becomes `accepted`
  (nearest following, nearest preceding, `null` when none remain).

## 4. Verification (all green, from `desktop/`)

| Command | Result |
|---|---|
| `npm run typecheck` | pass |
| `npm run test:review-list` | pass |
| `npm run test:layout` | 147/147 checks pass |
| `npm run test:analysis` | pass |
| `npm run test:assistant-context` | pass |
| `npm run test:localization` (extra i18n gate) | pass |

`test:layout` was not modified; its check total did not change because of this
slice. No cargo or pytest was run: no Rust/Python source changed.

## 5. NOT VERIFIED

**UI not run.** The DEV Tauri/WebView2 app was not launched in this session, so
the new option/button being visible in the DEV configuration and the
"Næsta óyfirfarna" click path were not exercised natively. The installed
application was never touched. Only the pure helpers and static contracts above
are verified.

## 6. Engineering and safety boundaries

- No finding status, save path, `expectedRevision` logic, contract or rejection
  meaning changed; this slice adds a view and a navigation action only.
- No finding is hidden from **Allar**.
- Undecided never includes accepted, deferred, resolved, rejected or `open`.
- No engine, Rust, schema, contract, provider or installed-data change.

## 7. Final verdict

**IMPLEMENTATION GATES PASSED — READY FOR ADVERSARIAL REVIEW** for the bounded
Phase 1A source scope, with the native DEV UI explicitly NOT VERIFIED.
