# EV-15B-8E — Independent adversarial review of the OCR identity gate, the rotation fix and the F2/F3 changes (read-only; findings only, NO fix)

**Why (reviewer + advisor, 2026-11-16).** After EV-15B-8A the reviewer changed how scanned identities are accepted and read. The reviewer coded it, so you
are the independent reviewer. Target commit: `ddc2139` (pin it, see isolation below). Commits to read: `git diff a62bce5..ddc2139 -- bim_review_engine`
(EV-15B-8D guard 1.1.0, EV-15B-8F left-edge priors and score order, EV-15B-8H one gate for every OCR identity with guard 1.2.0, EV-15B-8G your own
hygiene fixes, EV-15B-8I the F2/F3 changes).

**You do not fix anything.** Find defects, prove each on synthetic or disposable data, rank them (wrong result > missed result > cost > wording).
A review that finds nothing must say exactly what was attacked.

## Review target isolation (read first)

Create a pinned copy and work only there:

```
git worktree add "%TEMP%\kilo\EV-15B-8E\src" ddc2139
```

Run the main repository's `.venv-ocr\Scripts\python.exe` (absolute path) with the current directory set to `%TEMP%\kilo\EV-15B-8E\src\bim_review_engine`.
Your two new files are written into the main repository paths named below. Remove the copy with `git worktree remove --force` when done.

## Data rules

Synthetic fixtures and disposable copies under `%TEMP%\kilo\EV-15B-8E\` only. No dev corpus, no sealed or holdout family, no `%LOCALAPPDATA%\Teikningayfirferd`, no network,
no provider, no key. Do not print drawing identifiers from client drawings (you will not need any).

## Allowed new files only

* `bim_review_engine/tests/test_ev15b8e_review_probes.py` (each confirmed defect as a test asserting the CORRECT behaviour, marked
  `@pytest.mark.xfail(strict=True, reason="EV-15B-8E F<n>: ...")`; plus passing probes for attacked-and-held claims),
* `docs/deepseek/reports/EV-15B-8E.md`. Anchored edit: the queue status cell. No source, other test, version or document edit.

## Attack list

1. **The gate (`indexing.fallback_block_is_title_block`, `FALLBACK_MIN_DISTINCT_LABELS` 3, `FALLBACK_NOT_COUNTED_LABELS`, the `ocr_identity_gate` evidence).**
   Build blocks that (a) are a REAL title block but fail the gate (what real label sets, in Icelandic and English, show fewer than three
   distinct non-revision labels near the drawing-number label? use the label lexicon in `profiles.py`); (b) are NOT the sheet's title block but pass
   it (a revision table with DATE, DRAWN BY and DRAWING NO. columns; a title-block-like stamp with three non-revision labels; a legend with
   SCALE, DATE and SHEET NO.). Report each case with the stored and effective identity. The 5 shapes of EV-15B-8A F1 are already refused: do not repeat them.
2. **Gate coverage and consumers.** The gate blanks only the EFFECTIVE view; the stored column keeps the reading. List every reader of
   `drawing_identities.full_identifier` / `normalized_identifier` / `titleblock_identifier` in `bim_review_engine/bim_engine`, `desktop/bridge` and
   `desktop/src-tauri/src` that does NOT go through `identity_guard.effective_identity` (reports, Results, review, assistant, comparison, references, exports).
   For each, say whether a gated number can still reach a user-visible claim. This is the highest-value item.
3. **Guard rules** (`identity_guard.py` 1.2.0): the page-local project-field rule and the gate rule. Attack the digest/skip path (`index_store.annotate_identity_guard`):
   does an index annotated by 1.0.0 or 1.1.0 ever keep stale evidence? Does a number rejected only by the gate/project rule reappear after a re-index? Can a native number
   be rejected by an OCR rule?
4. **Left-edge priors** (`ocr_integration._deferred_left_priors`, `_titleblock_labels_seen`, `TITLEBLOCK_LEFT_SKIP_LABELS`). They run only when fewer than 3
   distinct title-block labels were read by earlier title-block regions and leave no region row when they read nothing. Attack: partial-coverage or
   resume semantics (a page cancelled or timed out between the right and left priors), the cache key, the page pixel budget, cost on pages with
   weak but real right-hand blocks (count inferences per page before/after on 10 synthetic pages; report the ratio), and a left-edge false block that
   becomes an identity.
5. **Result score order** (`_result_score`: has-text first, geometry, order). Find a candidate pair where the new order selects a worse reading than
   the old order (geometry above the raw order test), on upright, 90, 180 and 270 text.
6. **F2/F3 changes** (`ocr_fusion._vertical_context_direction` per-observation nearest-long-line rule; `textgroups._make_run` separator between abutting OCR lines).
   Attack: a sideways title block with a nearer horizontal long line (a note beside it), a one-line label split by OCR into two boxes inside one
   word ("A-" + "101" must still read as one identifier when the boxes abut: report whether the separator now splits an identifier that the old code
   kept whole), markers and references on native-only pages (byte-identical expected).
7. **8G changes you wrote** (allowlist copy in `local_vlm.py`): is a variable a real llama-server needs missing (CUDA, GPU, HOME, USERPROFILE, APPDATA)?

## Report

`docs/deepseek/reports/EV-15B-8E.md`: what was attacked, each defect with reproduction path and severity, what held, counts. Stop after the report.
