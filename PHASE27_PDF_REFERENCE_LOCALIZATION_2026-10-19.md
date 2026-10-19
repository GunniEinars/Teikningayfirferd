# Phase 27 — PDF reference-status localization and MAIN 0.7.5 release candidate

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
- Implementation commit: `5c3ed1aa18c6aedbe8a5ced6456deb10b579db5c`.
- MAIN 0.7.5 candidate was built from `5c3ed1a`, `source_dirty=false`,
  `source_canonical=true`.
- Installed MAIN 0.7.4 remains at
  `C:\Users\goe\AppData\Local\Teikningayfirferð` with executable SHA-256
  `1ADCDCB7F7C08359E28D2DB9EAB6E0265D7ADAF32F00CC3793FA5456027F57F7`.

## Root cause

`bim_review_engine/bim_engine/report_pdf.py` rendered the persisted group values
directly:

```python
("Staða marks", str(group.get("target_availability") or "—")),
("Sönnunargögn", str(group.get("evidence_state") or "—")),
```

The same enum values were already localized in the GUI. The detailed report was
therefore the only user-facing surface that exposed them. The technical reason
and raw printed source text were not the problem.

## Fix

- Added `drawing_set_availability`, `drawing_set_evidence_states` and
  `drawing_set_review_statuses` to `desktop/src/presentation_is.json`.
- Added the corresponding loaders to `desktop/src/presentation.ts` and
  `bim_review_engine/bim_engine/presentation_is.py`.
- Replaced the GUI's local switch statements with the shared loaders.
- Added `_drawing_set_group_pairs()` in `report_pdf.py`; user-facing fields are
  `Staða marks`, `Sönnunargögn` and `Rýnistaða`. Raw values are never rendered
  there.
- Added four explicitly labelled **Tæknileg skráning** rows per group containing
  the persisted `category`, `target_availability`, `evidence_state` and
  `review_status`, so technical traceability is retained.
- Unknown future values fall back to truthful Icelandic labels
  (`Óþekkt staða marks`, `Óþekkt sönnunarstaða`, `Óþekkt rýnistaða`) instead of a
  raw token.
- Changed `Fonts` to use `fitz.TextWriter` when the base-14 font contains a
  typographic glyph that `insert_text` cannot encode. This preserves the
  approved em dash in **Samanburði lokið — gildi samsvara** and the curly quotes
  used elsewhere, without changing the stored engineering facts.

## Regression tests

`bim_review_engine/tests/test_phase27_pdf_localization.py` covers:

- Every real drawing-set category and evidence state.
- Every real target-availability value.
- Missing-from-package, confirmed package observation, open review question,
  supplied-but-unresolved, unresolved source view, identifier variant,
  ambiguous/incomplete identifier and mixed status.
- Rejection of raw enum tokens in user-facing report fields.
- Retention of raw values in the labelled technical record.
- Verbatim preservation of drawing identifiers `77031-TC-902-20200-3-20-002`
  and `77031-TC-902-20000-1-00-A41`.
- PDF preservation of the em dash and the human-review heading.
- A real fixture-rendered detailed PDF with the Phase 22 not-supplied group.

`desktop/scripts/localization_contract_test.mjs` now checks the new shared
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
| DEV installed GUI exports | Both report types exported and audited |

## Installed DEV qualification

- Build: `dist/qualification/qual-phase27-20261019-5c3ed1a/`
- Installer SHA-256: `60479C1561BFC832CAB5606F2C760AAF22F7D8480DC06F090B2768D0E70671DE`
- Installed executable SHA-256: `03F347A9D45FA68AA98B87BD1C1C939D1FFA5B8182E5F69B2618D6364D03B1F9`
- Installed engine SHA-256: `A77F6FD1C1414670827128744FE3591A450ACAFC1FAD452162F29E10D5E4E739`
- Installation identity: `Teikningayfirferð DEV`, isolated side-by-side.
- MAIN 0.7.4 executable was byte-identical before and after the DEV installation.

The disposable accepted-run copy `prj-18dff6b7bd8ba768` (run
`run-20261019-095222-4aa71031`) was used; it contains 116 files, 330
comparisons, 38 unreviewed findings, 151 questions, 79 groups, 354 occurrences,
14 absent targets and 69 source locations, with zero provider rows.

### DEV management report

- Path: `C:\Users\goe\TeikningayfirferdAcceptance\phase27-evidence-20261019\reports\DEV-0.5.3-Yfirlit-greiningar-SLN21-116.pdf`
- Pages: **6**
- Bytes: 571,911
- SHA-256: `9E12E240BCBC8CA840A705632E47AE3B7705DD39ED1ED09DA8E9A51733D3568A`
- Zero user-facing raw enum leaks; `Bls. X af 6` on every page; counts present.

### DEV detailed report

- Path: `C:\Users\goe\TeikningayfirferdAcceptance\phase27-evidence-20261019\reports\DEV-0.5.3-Itarleg-greinargerd-SLN21-116.pdf`
- Pages: **302** (was 293 in Phase 25; the increase is legitimate layout space
  for the explicitly labelled technical rows and preserved typography)
- Bytes: 10,620,661
- SHA-256: `04E63E5A663419FDE16B23A0CEC3E5666B9EFD6919F958F920D5902B8526AB86`
- Zero user-facing raw enum leaks outside the labelled technical record.
- Localized examples: `Ekki í pakkanum`, `Staðfest pakkaathugun`,
  `Opin rýnispurning`, `Aðeins mögulegt eintak`, `Tvírætt mark`, `Tvíræð sönnun`,
  `Órýnt`.
- `Samanburði lokið — gildi samsvara` present with the approved em dash; the
  hyphen form and `Lokinn jafnvirðis-samanburður` are absent.
- `Takmarkanir og yfirferð verkfræðings` present; no certification claim.
- 330 / 38 / 79 / 354 / 14 / 69 / 151 / 116 are present.
- Genuine source drawing images and red source markers are rendered.
- No clipped text blocks, no blank pages, `Bls. X af 302` correct on all pages.

### Verkís logo

The embedded logo XObject on every page is 188×54 at the approved aspect ratio.
Its pixel difference against the approved asset
`F2969EA6F5A042FBD0A636850890EB8D87E0EEF48CE9DD80170E3D3CDBD38E19` is **0.0**.
The management report has 6/6 pages with the logo; the detailed report has
302/302 pages with the logo; the same XObject is reused.

## MAIN 0.7.5 release candidate

Built from clean `5c3ed1a` with `-Mode installed -Channel release -Version 0.7.5`.
**Not installed and not tagged.**

- Installer: `dist/phase6c/release/Teikningayfirferd-Setup-0.7.5-x64.exe`
- Installer bytes: 44,333,658
- Installer SHA-256: `479B35003E482A2D022667A83490263918D7FDB159413AC769860CB031ECBFAB`
- MAIN executable SHA-256: `24283D589A093831BF56B89DAEBEEA49CF8C55CA6D33B4FFDEE007DBB856D22B`
- Frozen engine SHA-256: `50AC4F8CE83CAD387B8F89572840C5CC260A9BBC2025DBECDF409720D5EB52CF`
- Engine tree SHA-256: `f6ee87723e70ed4dc929bb270dbdedefbfd4f9dd24a83b4f274c0c916b209b75`
- Engine files: 81
- Product/version metadata: `Teikningayfirferð` 0.7.5
- Build manifest: `dist/phase6c/release/build-manifest-0.7.5.json`
- Staged engine `doctor`: PyMuPDF 1.27.2.3, Shapely 2.2.0/GEOS-3.14.1.
- The staged 0.7.5 engine generated a detailed report from the disposable
  accepted copy with **zero** raw enum leaks and the corrected labels/em dash.

## Preservation and safety

- MAIN 0.7.4 installation, 0.7.2/0.7.4 installers, Phase 26 backup
  `phase26-main-0.7.2-backup-20261019-20261019-182647` and all 12 project
  databases remain in place.
- Phase 26 post-install logical diff re-run after Phase 27: **0 problems**, all
  integrity checks `ok`, FK 0, project registry equal, zero new provider records.
- No production project was rerun, rewritten or deleted.
- No live DeepSeek call and no provider content transmission. Live DeepSeek
  remains **NOT VERIFIED — AWAITING PROJECT-BOUND AUTHORIZATION**.
- No Git push, force-push, history rewrite or tag.
- The separate second-computer offline installer was not started.

## Remaining limitations

- MAIN 0.7.5 is an approval-ready candidate; it is not installed.
- DeepSeek live behavior remains unverified.
- Independent adversarial review is requested before installation approval.
- The DEV acceptance used a disposable copy named
  `Fas 25 — 330 samanburðir (afrit)`, not the production project name; the stored
  run and all engineering facts are the accepted run.
- The detailed report page count changed from 293 to 302 because of the labelled
  technical rows and corrected typography; this is a presentation change, not an
  engineering-result change.
