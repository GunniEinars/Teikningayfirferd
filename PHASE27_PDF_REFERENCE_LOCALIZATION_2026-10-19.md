# Phase 27 — PDF reference-status localization and final MAIN candidate

Date: 2026-10-19

## Scope

Correct the single Phase 26 acceptance defect: the detailed PDF rendered raw
drawing-set reference enums (`not_supplied`, `confirmed_package_observation`,
`open_review_question`, `ambiguous_identifier`) in ordinary user-facing fields.
No analysis, schema, consent, provider or DeepSeek behavior changed.

## Baseline and commits

- Starting tracked commit: `7a21753a7be4375914c6cbed919c4a95957271ff`
  (`fix/main-navigation-restore`, clean tree).
- Isolated branch: `fix/pdf-localization`.
- Initial implementation commit: `5c3ed1aa18c6aedbe8a5ced6456deb10b579db5c`.
- Final code commit: `ab474c18d51f9e45d4266ed9a3354b5f960e9732`
  (closes latent raw-status fallbacks and strengthens the regression tests).
- Final candidate was built from `ab474c1` with `source_dirty=false`,
  `source_canonical=true`.

### Versioning note

A 0.7.5 candidate was built and DEV-qualified from `5c3ed1a`. The adversarial
review led to the low-severity hardening commit `ab474c1`. The build policy
forbids republishing an already-published release version, so the final
approval-ready candidate is **0.7.6** from `ab474c1`. The 0.7.5 candidate is
preserved at `dist/phase6c/release/Teikningayfirferd-Setup-0.7.5-x64.exe`
(SHA-256 `479B35003E482A2D022667A83490263918D7FDB159413AC769860CB031ECBFAB`),
is **not installed and not tagged**, and is superseded by 0.7.6.

## Root cause

`bim_review_engine/bim_engine/report_pdf.py` rendered the persisted group values
directly:

```python
("Staða marks", str(group.get("target_availability") or "—")),
("Sönnunargögn", str(group.get("evidence_state") or "—")),
```

The GUI already localized these concepts, but the detailed report did not. The
technical reason and raw printed source text were not the problem.

## Fix

- Added `drawing_set_availability`, `drawing_set_evidence_states` and
  `drawing_set_review_statuses` to `desktop/src/presentation_is.json`.
- Added the corresponding loaders to `desktop/src/presentation.ts` and
  `bim_review_engine/bim_engine/presentation_is.py`; the GUI now uses the same
  loaders instead of local switch statements.
- Added `_drawing_set_group_pairs()` in `report_pdf.py`. The user-facing fields
  are `Staða marks`, `Sönnunargögn` and `Rýnistaða`.
- Added four explicitly labelled **Tæknileg skráning** rows per group containing
  the persisted `category`, `target_availability`, `evidence_state` and
  `review_status`, so technical traceability is retained.
- Unknown future values fall back to truthful Icelandic labels
  (`Óþekkt staða marks`, `Óþekkt sönnunarstaða`, `Óþekkt rýnistaða`), never a raw
  token.
- Closed latent raw fallbacks in other report fields (finding severity,
  confidence and review status; finding category; evidence caption).
- Changed `Fonts` to use `fitz.TextWriter` when the base-14 font has a
  typographic glyph that `insert_text` cannot encode. This preserves the
  approved em dash in **Samanburði lokið — gildi samsvara**, curly quotes,
  middle dots, arrows and comparison symbols without changing stored facts.

## Regression tests

`bim_review_engine/tests/test_phase27_pdf_localization.py` covers:

- Every real drawing-set category and evidence state.
- Every real target-availability value.
- Missing-from-package, confirmed package observation, open review question,
  supplied-but-unresolved, unresolved source view, identifier variant,
  ambiguous/incomplete identifier and mixed status.
- Rejection of raw enum tokens in user-facing report fields.
- Exact four technical values for the fixture group in the rendered PDF; the
  production renderer emits the four labelled rows for every group.
- Verbatim preservation of drawing identifiers; rendered source images are
  confirmed by the final report audit and the sampled pages.
- Mixed typography: em dash, middle dot, arrow, `≤`, `≥`, curly quotes and
  ellipsis.
- The human-review heading.
- A real fixture-rendered detailed PDF with the Phase 22 not-supplied group.

`desktop/scripts/localization_contract_test.mjs` checks the new shared
vocabulary.

## Quality gates

| Gate | Result |
|---|---|
| Python `pytest tests -q` | **1881 passed, 6 skipped** |
| Rust `cargo test` (desktop/src-tauri) | **143 passed, 1 ignored; 3 integration passed** |
| TypeScript `npm run typecheck` | Passed |
| Layout contract | **97/97 passed** |
| Localization contract | Passed |
| Packaging workspace/release/qualification/toolchain guards | Passed |
| Final DEV installed GUI exports | Both report types exported and audited |

## Final installed DEV qualification

- Build: `dist/qualification/qual-phase27-20261019-ab474c1/`
- Source commit: `ab474c1`
- Installer SHA-256: `3FB39BFCA1320CB88433CFE3C206F3093B256B8FEC6D5CD406574D570674F3B9`
- Installed executable SHA-256: `419406861B5AD7D91E2658966A3E22A12919676D6C56D8BC62298F1DB6D47BD7`
- Installed engine SHA-256: `85F389E1B33E51B265FA977526B83A9849EAF5D565FFD4D7884971D9A4446274`
- Installation identity: `Teikningayfirferð DEV`, isolated side-by-side.
- MAIN 0.7.4 executable was byte-identical before and after the DEV installation.

The disposable accepted-run copy `prj-18dff6b7bd8ba768` (run
`run-20261019-095222-4aa71031`) was used: 116 files, 330 comparisons, 38
unreviewed findings, 151 questions, 79 groups, 354 occurrences, 14 absent
targets and 69 source locations, with zero provider rows.

### Final DEV management report

- Path: `C:\Users\goe\TeikningayfirferdAcceptance\phase27-evidence-20261019\reports\DEV-final-0.5.3-Yfirlit-greiningar-SLN21-116.pdf`
- Pages: **6**
- Bytes: 571,920
- SHA-256: `9B9CB077CB4EAB1CD073D87DD3E2B0B51B294EC329DC66F3F3E485F473693F13`
- Zero user-facing raw enum leaks; `Bls. X af 6` on every page; counts present.

### Final DEV detailed report

- Path: `C:\Users\goe\TeikningayfirferdAcceptance\phase27-evidence-20261019\reports\DEV-final-0.5.3-Itarleg-greinargerd-SLN21-116.pdf`
- Pages: **302** (was 293 in Phase 25; the increase is legitimate layout space
  for the explicitly labelled technical rows and preserved typography)
- Bytes: 10,620,673
- SHA-256: `0F93CDA645B35BBB9DCA0F3193FF3F40654FB36AEDF1C8860882723588858AFF`
- Zero user-facing raw enum leaks outside the labelled technical record.
- Localized examples: `Ekki í pakkanum`, `Staðfest pakkaathugun`,
  `Opin rýnispurning`, `Aðeins mögulegt eintak`, `Tvírætt mark`, `Tvíræð sönnun`,
  `Órýnt`.
- `Samanburði lokið — gildi samsvara` present with the approved em dash; the
  hyphen form and `Lokinn jafnvirðis-samanburður` are absent.
- `Takmarkanir og yfirferð verkfræðings` present; no certification claim.
- 330 / 38 / 79 / 354 / 14 / 69 / 151 / 116 are present.
- Genuine source drawing images and red source markers are rendered.
- No blank pages, no text-block overflow, `Bls. X af 302` correct on all pages.

### Full-page audit

`DEV-FINAL-AUDIT.json` records for both reports:

- zero user-facing raw enum leaks;
- no blank pages;
- no text blocks outside the page;
- correct `Bls. X af Y` on every page;
- logo present on every page, one reused XObject per report, pixel difference
  **0.0** against the approved asset.

Management: 6/6 logo pages. Detailed: 302/302 logo pages.

### Verkís logo

The embedded logo XObject is 188×54 at the approved aspect ratio. Its pixel
difference against the approved asset
`F2969EA6F5A042FBD0A636850890EB8D87E0EEF48CE9DD80170E3D3CDBD38E19` is **0.0**.

## Final MAIN 0.7.6 release candidate

Built from clean `ab474c1` with `-Mode installed -Channel release -Version 0.7.6`.
**Not installed and not tagged.**

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.7.6-x64.exe`
- Installer bytes: 44,333,662
- Installer SHA-256: `8315C0653002CAB2AA6798DF91564B97EF36C44D418ECB10B043BC1B9AE04423`
- MAIN executable SHA-256: `98BBD156368603F63B0F7C66D0D4344EDC41079B863B3783D3E6E19B10EA6C49`
- Frozen engine SHA-256: `4445FB608F42511F873F74ECDEA4F2B605D5C6DEE43FC226948AB8A438247B56`
- Engine tree SHA-256: `f4a3b45d15ca982e6deeaf58756e85c53b8aae231bc71ce306671df5118c4dba`
- Engine files: 81
- Product/version metadata: `Teikningayfirferð` 0.7.6
- Build manifest: `dist/phase6c/release/build-manifest-0.7.6.json`
- Staged engine `doctor`: PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS-3.14.1.
- The staged 0.7.6 engine generated a 212-page text-only detailed report from
  the disposable accepted copy with zero raw enum leaks, the corrected labels
  and the approved em dash (`RC-0.7.6-AUDIT.json`, `RC-0.7.6-detailed.pdf`).

## Preservation and safety

- MAIN 0.7.4 remains installed at
  `C:\Users\goe\AppData\Local\Teikningayfirferð`: executable
  `1ADCDCB7F7C08359E28D2DB9EAB6E0265D7ADAF32F00CC3793FA5456027F57F7`,
  engine `02CF08B66B79E3EBE09584E2AE4012C337FC5B809C594AB4E044D9942D1A0C9C`,
  registry `DisplayVersion` 0.7.4.
- Phase 26 backup `phase26-main-0.7.2-backup-20261019-20261019-182647` and all
  12 project database files remain in place. Logical equality is proven for the
  10 registered projects; the two additional databases are preserved and listed
  in the sidecar inventory.
- Phase 27 post-install diff: **0 problems**, all integrity checks `ok`, FK 0,
  project registry equal, zero new provider records.
- No production project was rerun, rewritten or deleted.
- No live DeepSeek call and no provider content transmission. Live DeepSeek
  remains **NOT VERIFIED — AWAITING PROJECT-BOUND AUTHORIZATION**.
- No Git push, force-push, history rewrite or tag was performed in this
  session. Only the historical `v0.7.2` tag exists.
- The separate second-computer offline installer was not started.

## Evidence files

- `PHASE27-FINAL-EVIDENCE.json`
- `DEV-FINAL-AUDIT.json`
- `POST-INSTALL-DIFF-PHASE27.json`
- `RC-0.7.6-AUDIT.json`, `RC-0.7.6-detailed.pdf`
- `reports/DEV-final-0.5.3-*.pdf`
- final rendered page images `dev-final-management-p002.png`,
  `dev-final-management-p006.png`, `dev-final-detailed-p146.png`,
  `dev-final-detailed-p149.png`, `dev-final-detailed-p302.png`

## Remaining limitations

- MAIN 0.7.6 is an approval-ready candidate; it is not installed.
- DeepSeek live behavior remains unverified.
- The DEV acceptance used a disposable copy named
  `Fas 25 — 330 samanburðir (afrit)`, not the production project name; the stored
  run and all engineering facts are the accepted run.
- The detailed report page count changed from 293 to 302 because of the labelled
  technical rows and corrected typography; this is a presentation change, not an
  engineering-result change.
- The 0.7.5 candidate remains in the release directory as a superseded,
  uninstalled artifact; 0.7.6 is the candidate for approval.
