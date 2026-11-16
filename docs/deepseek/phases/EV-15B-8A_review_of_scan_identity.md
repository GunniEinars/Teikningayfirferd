# EV-15B-8A — Independent adversarial review of EV-15B-7 (scan identity and the key boundary; read-only; findings only, NO fix)

**Why (reviewer + advisor, 2026-11-16).** EV-15B-7 changed how a scanned sheet gets its identity and was coded and
"reviewed" by the same party. You did not write it, so you are the independent reviewer. The owner has decided the app must be
self-sufficient with no AI key and that a key must influence nothing the owner has not decided. This phase attacks both claims.
Commits to read: `git diff c54cd9d..a62bce5 -- bim_review_engine desktop` (EV-15B-7 is `7b8947d`, `455bc9d`; `47640c0` is the key-boundary
fix). The target is pinned to `a62bce5`; later reviewer commits (EV-15B-8D guard) are NOT part of this review.

**You do not fix anything.** Find defects, prove each with a concrete reproduction on synthetic or disposable data, rank them.
A review that finds nothing must say exactly what was attacked, not "no issues".

## Review target isolation (read first)

The working tree may contain later, uncommitted reviewer changes. Do not review or run against it. Create a pinned copy and work only there:

```
git worktree add "%TEMP%\kilo\EV-15B-8A\src" a62bce5
```

Run the main repository's `.venv-ocr\Scripts\python.exe` (absolute path) with the current directory set to `%TEMP%\kilo\EV-15B-8A\src\bim_review_engine`, so imports resolve to the pinned copy. Your two new files are written into the main repository paths named below, not into the copy. When finished, `git worktree remove --force "%TEMP%\kilo\EV-15B-8A\src"`.

## Data rules

* Synthetic fixtures and disposable copies under `%TEMP%\kilo\EV-15B-8A\` only. Dev data only under
  `C:\Users\goe\Build\drawing-corpus\truth\dev_export\` and only for counts. Forbidden: `%LOCALAPPDATA%\Teikningayfirferd`, sealed
  or holdout families, the private truth directory outside `dev_export`, network, providers, any real API key.
* Use `.venv-ocr\Scripts\python.exe`. Do not print drawing identifiers or text from client drawings.

## Allowed new files only

* `bim_review_engine/tests/test_ev15b8a_review_probes.py` (each confirmed defect as a test asserting the CORRECT behaviour,
  marked `@pytest.mark.xfail(strict=True, reason="EV-15B-8A F<n>: ...")`; plus passing probes for attacked-and-held claims),
* `docs/deepseek/reports/EV-15B-8A.md`.

Anchored edits only: the queue status cell. No source, other test, version or document edit.

## Attack list

1. **False identity from the body-tile fallback** (`indexing.py` `fallback_block_is_title_block`, `identity_text_scope =
   body_tile_fallback`). Build synthetic raster pages where a *wrong* number would be accepted: a detail's mini title block
   with a drawing-number label and a revision label; a revisions table with "DRAWING NO." and "REV" headers; a keynote legend;
   a stamp from another discipline; two blocks with different numbers. The authority policy must refuse or mark ambiguous. Report
   every case that yields a wrong `full_identifier` (wrong is the costly outcome; silent is acceptable).
2. **Wrong-sign / wrong-axis vertical text** (`ocr_fusion.py` `_applied_direction_contradicts_box`, `_vertical_context_direction`,
   `ocr_integration._fuse_identity_observations`). Attack with sideways blocks where label and value order is reversed, values
   above labels, two columns, and an upright block with vertical dimension strings in the same crop. Look for a drawing number,
   revision or scale attributed to the wrong field (a wrong revision is worse than a missing one).
3. **Rotation selection and early exit** (`_label_geometry_score`, `ORIENTATION_CONSISTENT_MIN`, the consensus break). Find a page
   where the new score or the extra turns select a worse reading than before, or where cost grows unreasonably (count inferences
   per region before and after on 10 synthetic pages; report the ratio).
4. **Cache and version identity.** `OCR_INTEGRATION_VERSION` 1.5.0, `INDEX_RULE_VERSION` 2.9.23: does a warm cache or an existing
   completed index ever return a pre-change reading? Prove with a copy of a project indexed at 2.9.22.
5. **Shared fusion side effects.** `observation_to_span` is used for references and markers too. Show whether any reference or
   marker result changes for native-only pages and for scanned pages (before/after on synthetic sets; counts).
6. **The key boundary.** (a) `start_analysis` in `desktop/src-tauri/src/commands.rs`: list every path that gives the child process the
   credential (`ai_bridge`) and the condition for each; confirm none runs without an explicit user action plus a recorded
   content-bound consent. (b) Search `desktop/src` for any default, auto-run or status text that changes because a key exists.
   (c) Search `bim_review_engine/bim_engine` for any read of a key environment variable outside the provider modules. Report each
   location.
7. **Services status honesty** (`services_status.py`): a service reported "Available" that cannot actually run (a model file missing,
   a worker that cannot start), and a service reported off that is in fact needed.

## Report

`docs/deepseek/reports/EV-15B-8A.md`: what was attacked, each defect with reproduction path and severity (wrong result > missed
result > cost > wording), what held, counts. Stop after the report.
