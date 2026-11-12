# CONSTRUCTION REVIEW-32 — Windows acceptance, regression and delivery status

**State:** source app exercised; installed/frozen app not exercised.

## Source Tauri/WebView2 acceptance (isolated)

Environment:

- dedicated `BIM_APP_ROOT` and `BIM_ENGINE_DATA_ROOT`;
- dedicated `WEBVIEW2_USER_DATA_FOLDER`;
- CDP target `http://127.0.0.1:1420/` (verified application target, never an
  unrelated browser tab);
- project `CR32 Vantar teikningar` → `run-20261111-155914-a49b7933` (116 sheets).

Verified:

- project and Results contract loaded;
- missing-drawing card rendered with 13 real missing targets;
- both actions present;
- target row click navigated to **Teikningayfirferð** (Review);
- **Endurgreina eftir viðbót** opened the exact confirmation; cancel closed it
  and started no analysis;
- no functional failure during the journey.

Not verified: Opna teikningamöppu click (deliberately avoided), full
folder-to-review run, native Save As, both PDF reports, restart/idempotence,
installed/frozen app, genuine upgrade.

Observed debug warning: `[bim] could not assign bridge child … to the
crash-cleanup job object: Access is denied. (os error 5)`. The UI remained
functional; this is an environment warning, not a CR32 change.

## Regression summary

| Area | Result |
|---|---|
| Frontend typecheck | pass |
| Layout contract | 146/146 |
| Localization / analysis / analysis-view / analysis-copy / assistant-context / review-status / state | pass |
| Missing-drawings unit test | 5 scenarios pass |
| Rendered browser harness | missing card PASS; 3 pre-existing `verkefni` closed-`<details>` failures remain |
| Python focused | 140 passed, 1 skipped |
| Python full suite | not run (no engine change) |
| Rust | 179 unit + 3 integration passed, 1 ignored |
| Packaging / installer | not run; nothing built |

The rendered browser harness also exposed and corrected a real crash: the
Results comparison section now tolerates a legacy/partial contract without a
`comparisons` block instead of throwing on `distinct_current_claims`.

## Frozen-delivery readiness

Not assessed in CR32. No packaging, installer, installation, release or
distribution was authorized or performed. The existing release gates (installed
acceptance, native Save As, upgrade, signing/vendor determination, independent
review) remain unchanged. Any candidate requires a separate authorization, a
disposable Windows candidate and the installed acceptance procedure.

Evidence: `snapshots/construction_review_32/regression-summary.json` and
`snapshots/construction_review_32/source-verification.json`.
