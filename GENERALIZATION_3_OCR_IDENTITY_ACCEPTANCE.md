# GENERALIZATION-3 — ADAPTIVE NATIVE/OCR TITLE-BLOCK UNDERSTANDING AND DRAWING IDENTITY QUALIFICATION

**Date:** 2026-11-06
**Status:** implementation complete; **development-level identity recovery proven, blind-generalization gate not met**
**Scope:** existing title-block/OCR path only. No new parser, OCR engine/model, comparator, provider, VLM, scheduler, schema, installer or installed-data change.

---

## 1. Why this slice exists

GENERALIZATION-2 raised native title-block identities from 3 to 58 across the
development partition, but the declared validation partition still produced zero
identities:

| Validation family | Representation | Why native failed |
|---|---|---|
| `case-440-83` | raster scan | no native text layer |
| `case-613-94` | raster scan | no native text layer |
| `case-USK23050295` | mixed, broken font encoding | decoded strings are plausible but wrong (`TE(AW)34-02`) |
| `case-USK23100364` | mixed, broken native encoding | drawing-number values are not trustworthy |

A successfully decoded string is not automatically correct. That is the defect
this slice addresses.

The owner's permanent requirement remains: adapt to unfamiliar drawing sets
instead of depending on known title-block layouts, offices, project names or
fixed drawing-number formats.

---

## 2. Existing architecture inspected (Phase 1)

| Concern | Existing owner |
|---|---|
| Page/image classification | `ocr_policy.assess_page`, `RegionRole`, `PageContentClass` |
| Native text/font decoding | `extract_pdf.py`, `textgroups.SpanRef/TextRun` |
| OCR triggering and region selection | `ocr_policy.plan_ocr`, `ocr_integration._page_signals` |
| RapidOCR/ONNX inference | `ocr_engine.OcrEngine` (pinned `rapidocr` 3.10.0 + three models) |
| OCR boxes/source coordinates | `OcrObservation`, `ocr_fusion.observation_to_span` |
| Title-block localization | `titleblock.discover_titleblock_hypotheses`, `select_region` |
| Field/value association | `drawing_identity._label_field*`, `_field_candidates` |
| Printed identity authority | `drawing_identity.build_identity` |
| Set reconciliation | `IndexStore.annotate_set_identity_scope`, `R-E1`, `R-H1` |
| Revision/sheet separation | identity parts, `sheet_codes`, CORE 3B admission |
| Evidence/provenance | `evidence_json`, `identifier_hypotheses`, OCR tables |
| Failure/uncertainty | `UncertaintyClass`, `analysis_coverage`, `analysis_completeness` |

The important pre-existing fact: OCR runs were already fused into the same
`TextRun` stream and the same title-block parser. There is no second OCR parser
or second identity pipeline. The missing pieces were **when OCR is mandatory**,
**how a rotated/upside-down OCR value is associated**, and **whether an OCR
reading is allowed to become authoritative identity**.

---

## 3. Trust contract (changed explicitly, not weakened)

### 3.1 Native text

A native string is used as trustworthy only when its title-block region is
lexically plausible. `textgroups.text_reliability` reports replacement
characters, control/private-use code points, unexpected non-Latin scripts and a
low lexical ratio. A single replacement/control character in a small
identifier-bearing region marks that region **unreliable** and requires local OCR.
The native observation is preserved; it is not deleted.

### 3.2 OCR text

OCR is documentary evidence, not engineering geometry authority. An OCR-only
drawing-number reading is admitted as authoritative printed identity **only when
all of these hold**:

1. the value came from a recognised **drawing-number label slot** (not
   unlabelled spatial discovery);
2. the field contains exactly one admitted candidate (no competing reading);
3. no reported title-block ambiguity remains;
4. the OCR mean confidence of the label/value run is at least `0.80`;
5. the value is standalone, non-prose and passes the field grammar;
6. the supporting label is not a corrupt native label.

If any check fails, the candidate remains in `identifier_hypotheses` /
`titleblock_identifier` as evidence, but `full_identifier` is **not** set and the
page is reported as ambiguous or unresolved. There is no silent promotion.

### 3.3 Authority classes

Every persisted identity records `identifier_authority`:

| Authority | Meaning |
|---|---|
| `native_printed` | native or fused native+OCR title-block value |
| `ocr_supported` | qualified OCR-only labelled value |
| `filename_suggestion` | filename-only suggestion (never printed authority) |
| `ambiguous` | competing/corrupt/unqualified evidence |
| `unresolved` | no identity evidence |

`ocr_supported` is capped below clean native confidence (<0.85) and is never
geometry authority. CORE 3B continues to refuse OCR-supported identity for
revision-pair admission. `identity_match_keys` does not expose an unqualified
OCR candidate.

### 3.4 Set-level reconciliation

`IndexStore.annotate_set_identity_scope` is extended additively with
`set_identity_reconciliation` (series key, series page count, repeated-identity
count, authority). It records what the set structure supports but never changes
the printed identity, its authority or a finding. Set inference cannot override
contradictory printed evidence.

---

## 4. Implementation (Phase 3)

### 4.1 OCR triggering (`ocr_policy.py`, `ocr_integration.py`)

- New `UncertaintyClass.NATIVE_TEXT_UNRELIABLE` and
  `RegionSignals.native_text_reliable`.
- An identifier-bearing region with corrupt/unmapped native text is `required`
  for OCR even when the page has plenty of native characters.
- New `textgroups.text_reliability` / `native_text_reliability`.
- `POLICY_VERSION` 1.1.0.

### 4.2 Rotation-consensus identity reading (`ocr_integration.py`)

A title-block region is read at all four quarter turns. The selected identity
value is the canonical reading supported by the most distinct turns; a shorter
reading that is a strict prefix of an equally supported complete reading is
treated as a truncated fragment. Rotation 0, explicit printed separators and
confidence only break ties. Rejected quarter-turn readings are persisted as
`identity_rotation_observation` hypotheses. No model or language prior is used.

- `IDENTITY_CONSENSUS_ROTATIONS = (0, 90, 180, 270)`.
- `OCR_INTEGRATION_VERSION` 1.2.0 (cache key changes, old OCR cache is not reused).

### 4.3 Adaptive title-block OCR region (`ocr_integration.py`)

A discovered title-block label cluster can be narrower than the real
title-block grid. The OCR crop is expanded by a bounded margin (one tenth of the
shorter page side, capped at 150 pt) for `TITLE_BLOCK` regions only. No fixed
bottom-right coordinate is assumed; the expansion follows the discovered region.

### 4.4 Field/value association (`drawing_identity.py`)

- New `above` slot (mirror of `below`) in the label's reading frame.
- New `inline_left` slot (mirror of the existing `inline_right`).
- New **upside-down page-frame row** fallback for drawing-number fields when the
  label reading orientation is 180: the value is the next page row whose column
  is centred under/over the label. The value remains an OCR/native observation;
  no fixed layout is encoded.
- `_narrow_identifier_field` keeps the identifier-bearing row of a slot that
  swallowed a neighbouring title/prose line.
- Field grammars added only to labelled field slots:
  - `numeric_composite` — `85.01-101`, `85.01 1.02`, `85,01-1,03`, `85.01-106`;
  - `numeric_dotted_pair` — `85.01`;
  - `alnum_field_id` — `(A+V)34-01`, `AB12-34`.
  Dates (`06.07`, `06.07.2005`, `2026-10-22`), scales (`1:20`), concrete grades,
  profile designations, UUID UUID-fragments and prose remain refused.
- OCR-damaged labels (`N�MER TEIKNINGAR`, `�TG�FA`) are matched by a
  length-preserving wildcard fallback over the existing label lexicon; values
  are never matched this way.

### 4.5 Identity authority (`drawing_identity.py`, `analysis_coverage.py`, `rules.py`)

- `drawing_identities` gains additive `identifier_authority` /
  `identifier_authority_reason` fields; the persisted evidence adds
  `identity_authority_contract_version`, `native_text_reliability`,
  `ocr_identity_qualification`, `identifier_authority`,
  `identifier_authority_reason` and `set_identity_reconciliation`.
- `identity_coverage` adds `authority_counts` (`native_printed`,
  `ocr_supported`, `filename_suggestion`, `ambiguous`, `unresolved`).
- `R-A1` (3.1.0) does not create a filename-vs-title-block finding from an
  unqualified OCR candidate. `RULE_SET_VERSION` 3.2.0.
- `COVERAGE_VERSION` 1.7.0; `CONTRACT_VERSION` 1.33.0; `INDEX_RULE_VERSION` 2.8.0.

### 4.6 PDF viewer isolation (separate source ownership)

`desktop/src/pdf/evidence_context.ts` adds a pure project/run generation guard.
`desktop/src/views/teikningayfirferd.ts` now:

- scopes every asynchronous pane load by **project id and run id**;
- invalidates every older `updatePanes` generation after an await;
- clears both panes and shows `review.pdf.loading` when the new contract has not
  arrived, and `review.noDrawings` when there is no finding;
- reuses the loaded document only inside the same project/run;
- never lets a late old-project load repopulate a new-project pane.

`PdfPane.clearDoc` also resets its project/path identity. No Python, schema,
comparator or installed-data change is involved in this correction.

---

## 5. Results (details in `GENERALIZATION_3_VALIDATION_RESULTS.md`)

### 5.1 Development / validation evidence

| Family | Representation | Baseline native identities | Final OCR-supported identities | Wrong authoritative | Unresolved |
|---|---|---:|---:|---:|---:|
| `case-157-85` | raster scan, 6 sheets | 0 | 4 | 0 | 2 |
| `case-USK23050295` | mixed, broken native font, 2 pages | 0 | 2 | 0 | 0 |

Combined: **6 of 8 correctly attributed printed identities**, **0 incorrect
authoritative assignments**, **2 abstentions**. Before this slice the same
families produced **0** identities.

The two `case-157-85` abstentions are deliberate:
- `157-85-1901-0001.pdf` prints `85.01-101`; the production crop reads
  `85.01-1.01` at the selected quarter turn. The field association does not admit
  the unverified value, so the page stays unresolved rather than wrong.
- `157-85-1901-0006.pdf` prints `85.01-106`; OCR reads it correctly, but the
  label/value cells are diagonally offset and the current slot model does not
  associate them. The page therefore stays unresolved rather than guessed.

These are real OCR and field-association limits. They are the reason the result
is **development-level**, not blind-generalization success.

### 5.2 Native versus OCR

- `case-157-85`: 0 native identities; 4 OCR-supported identities; 2 unresolved.
- `case-USK23050295`: native text exists but is corrupt; 2 OCR-supported
  identities; 0 native identities; 0 wrong.

### 5.3 Authority / precision

- Correctly attributed OCR identities: 6.
- Incorrect authoritative identities: 0.
- Abstentions: 2.
- Every admitted OCR identity records its label, value slot, OCR confidence,
  qualification checks and authority reason.

### 5.4 Existing benchmark and engineering authority

- No comparator, chain admission, scale, subject-binding or finding-generation
  code changed.
- The 44-sheet reference collection source was **not available** in this
  environment, so the 44-sheet rerun is **NOT VERIFIED**. The native/OCR identity
  change cannot add a comparison, but this is not a substitute for the rerun.
- The raster validation run's native comparison completed with 0 pairs and 0
  comparisons. Its 48 OCR dimension annotations remain advisory
  (`geometry_corroborated=0`, `comparison_admitted=0`); no engineering
  comparison authority was added. The single advisory R-H1 inquiry is a
  set-convention question about the visibly varied printed formats, not a
  confirmed discrepancy.

---

## 6. Known limitations

1. **No untouched blind family.** The four GENERALIZATION-1 validation families
   were inspected during implementation and are development/validation evidence,
   not fresh blind qualification. No new independent family was acquired. No
   claim of blind generalization success is made.
2. **Hand-lettered OCR digit ambiguity.** `101` can be read as `1.01` at a wrong
   quarter turn. The consensus policy did not resolve every such case; the
   conservative authority policy abstains.
3. **Rotated raster title-block geometry.** The expanded crop and consensus
   recover four of six sheets. One abstention is an uncorroborated wrong reading
   (`85.01-101` read as `85.01-1.01`); one is a correct OCR value (`85.01-106`)
   whose diagonally offset label/value cells were not associated.
4. **Upside-down title blocks** required a page-frame row fallback; this is
   bounded to the drawing-number field and orientation 180.
5. **44-sheet reference rerun unavailable** in this environment.
6. **Installed 0.9.5 / technical-drafter USB untouched.** No installer, release,
   MAIN data, installed application or USB content was changed.
7. **Native Tauri/WebView2 viewer exercise not performed in this session.** The
   pure guard and source contract tests pass; the final rendered-app claim is
   NOT VERIFIED.

---

## 7. Next highest-impact obstacle

General-purpose **engineering subject binding and scale qualification**, not more
identifier patterns. The 44-sheet and CORE-Q evidence already show that native
dimensions are abundant but subject association and scale authority are the
binding constraints. Identity recovery must remain documentary and must not be
mistaken for comparison capability.

---

## 8. Verdict

**PARTIAL — IMPLEMENTATION COMPLETE; DEVELOPMENT-LEVEL IDENTITY RECOVERY PROVEN;
NO BLIND-GENERALIZATION OR RELEASE CLAIM.**

The slice materially increases correctly attributed printed identities on
previously zero-identity raster/broken-font families with zero false
authoritative assignments in the measured sample. It does not prove general
OCR identity precision or recall, and it does not promote a release.

---

## 9. GENERALIZATION-3F follow-up (2026-11-06)

The follow-up slice is recorded in `GENERALIZATION_3F_ACCEPTANCE.md`.

- The 612.5 s → 808.1 s regression observed here was diagnosed as four
  quarter-turn OCR inferences per raster body tile (168 inferences, 663.7 s of a
  722 s controlled profile). The fixed right/bottom title-block prior missed the
  rotated family's title block, so body tiles were also supplying identity.
- The corrected source uses two bounded right-edge title-block priors, a
  page-oriented two-stage quarter-turn plan for tiled raster body regions, and
  native/title-block-only identity runs. Existing indexes re-queue under
  `INDEX_RULE_VERSION` 2.9.0.
- Controlled after: `index` wall **461.0 s**, **130** inferences, identity
  **7/8 correct, 0 wrong, 1 abstention** (all six original correct identities
  preserved, one additional raster identity recovered). Advisory OCR annotations
  48 → 46.
- Blind generalization and the actual native Tauri/WebView2 PDF-isolation
  journeys remain **NOT VERIFIED**; the 44-sheet reference collection was
  unavailable.
