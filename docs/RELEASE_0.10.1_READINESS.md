# 0.10.1 readiness: what is proven, what is declared, what the owner decides (2026-11-17, reviewer)

Installed production remains **0.10.0**. **Update 2026-11-17:** the owner authorised the build; the 0.10.1 installer is BUILT (`dist/phase6c/release/Teikningayfirferd-Setup-0.10.1-x64.exe`, SHA-256 `A6D8D8B11ECAAC1AC6050A39F55A8F1A565CA185E1476B8B2A933CDE4D03B044`, commit `cf350ae` = tag `v0.10.1`, see `CHANGELOG.md`). **Update (same day, later): the owner authorised the install and 0.10.1 is INSTALLED on this computer over 0.10.0** (backup and hash checks in `OWNER_INSTALL_0101_ACCEPTANCE.md`); installed acceptance on a disposable data copy passed (16/16 projects, 18/18 databases upgraded to v19, English toggle; the real data root was not opened by the app), and the USB copy is COMPLETE (`D:\Teikningayfirferð-0.10.1\`, SHA-256 verified, Defender clean; owner-authorised).
This document is the honest status of the 0.10.1 working tree (branch `review/stage3-source-freeze-2026-10-23`); it is not a release claim.

## What 0.10.1 contains (all unreleased)

* **English engine text** for rules, coverage, contract notes, assistant answers and both PDFs (EV-15B-0..4d, 8B); the desktop shows `*_en` text in the English interface (EV-15B-5).
* **Local-first review with no AI key** (EV-15B-7/8): scanned-sheet identity from OCR, all-services status in Settings, visible Basic fallback; the key reaches the child process only for a cloud request (pinned by a Rust test).
* **One gate for OCR identities** (EV-15B-8H, guard 1.2.0): an OCR sheet number is accepted only from a block with at least three distinct non-revision field labels near the drawing-number label; page-local project-field rule; rotation priors on the left edge (EV-15B-8F); F2/F3 fixes (8I); F6/F7/F9 fixes after the independent review (8E).
* **Every identity reader uses the guard's effective view** (EV-15B-8J): a rejected number is shown like a page with no number in evidence, PDF drawing set, opening rules, grid/OCR evidence, contract labels and coverage provenance. This also closes the same leak for the native guard rejections that exists in the installed 0.10.0, and reverses the EV-9F limit "labels keep the printed value".
* **Mechanical UI fixes and the review-workspace width budget** (EV-16B-1/2).

## Proven (measured, this tree)

* Isolated per-file suite (2026-11-17, after EV-15B-9, commit `0c7cd59`): 338 files, 5,564 passed, 70 skipped, 0 failed, 0 crashed, 0 timed out (3,631 s). Later wording-only changes (partial-OCR sentence, Results progress line, footer OCR indicator) were re-checked with the assistant/coverage/catalogue selection (1,059 passed) and the desktop gates, not with a second full run.
* No-key native walkthrough in the isolated source app (Icelandic): wizard, full review, Results, Review, Settings, assistant and the saved PDF work end to end without a key; the sidebar footer now shows OCR. Not yet exercised: the Basic-fallback notice, the saved-key path, the English interface and English PDF on the final tree.
* Earlier line (after EV-15B-8B): 338 files, 5,561 passed, 70 skipped, 0 crashed, 1 failed (`test_offline_core1re.py`, a test asserting the former English-in-Icelandic text; fixed by the reviewer and re-run green). The long real-OCR file `test_ev15b8d_ocr_project_cells.py` passed within the 2,400 s cap (25 passed, 2 pinned xfails). Not run: a single-process full suite, the desktop and Rust gates (no desktop/Rust code changed since the last measured run), a native GUI session (next step).
* Scan identity on the 23 synthetic stage-3 fixtures and the owner's own scan; the five EV-15B-8A F1 non-title-block shapes are refused end to end on real OCR.
* Census of the EV-15B-8J reader conversion on disposable copies of 41 distinct families: 40 silent roots identical, the one firing root lost and gained no finding.
* English bytes of the converted coverage sentences are unchanged (golden captured before conversion).

## Declared gaps (known, not fixed in 0.10.1)

| Id | Gap | Effect | Direction |
|---|---|---|---|
| F1 | A real title block with fewer than three non-revision labels near the drawing-number label reads **no sheet number** | missed identity (quiet), a real duplicate-number finding can be suppressed on such a page | **owner decision below** |
| F2 | A revision table, legend or approval stamp with three labels can pass the OCR gate | wrong identity, only on a page where no real title block was read | tighten with a border-adjacency/position term, judged on paired scan runs |
| F4 | Geometry-first rotation score can prefer a garbled turn over a correct one in a constructed pair | wrong reading, not seen on dev pages | measure on the rotated paired variants before changing |
| F5 | A sideways short token is lost when a horizontal note is nearer | missed orientation | accept (silent beats wrong) |
| F8 | Deferred left-edge priors sit outside the page pixel budget | cost only (each capped near 4 Mpx) | accept |
| F10 | Abutting OCR lines print with a space ("A- 101") | display only; matching folds it | accept |
| P1 | Two values in one drawing-number cell: the engine picks the job number (also natively) | wrong identity (scan and native) | separate slice with a native census |
| P3 | OCR slot binding can put a project value into the drawing-number field | wrong identity on some scans | separate slice |
| R | Revision recall on scans is low (paired dev sample 3 correct, 9 silent of 12) | missing revision | measure and improve after the build decision |
| C | A scanned printed dimension is not compared with the native one without AI visual assistance | reported as linked, not compared | EV-15B-8C design, inert shadow first |
| E | Stored coverage `reasons_json`, `detection.py`/`adaptive_analysis.py` extra limitations and one R-D2 sentence stay in their original language | a few English/Icelandic sentences in the other language | later slice |
| I | New Icelandic technical sentences were written by the model | needs a native proofreader (tækniteiknari) | review before general distribution |
| S | No census on real scanned sets; per-page OCR time about 38 s | unknown frequency of the declared shapes | after the first real scanned project |
| G | Saved-key path and the Basic-fallback notice were not exercised in the GUI; no signed installer | | walkthrough in this release gate |

## Owner decisions

1. **Sparse title blocks (F1).** Today: a scan whose title block shows fewer than three non-revision labels yields no sheet number (silent). Alternative: accept two labels, which re-opens wrong identities (the five 8A shapes were refused only because of the three-label floor). Recommendation: keep three (silent beats wrong), and say so in the coverage statement.
2. **Label reversal (8J).** Reports and the review contract now show a guard-rejected page as unnumbered. Recommendation: keep.
3. **Authorise the 0.10.1 build** only after the walkthrough and the suite line above are recorded.
