# GENERALIZATION-2 — ADAPTIVE DRAWING-SET IDENTITY AND LAYOUT UNDERSTANDING

**Date:** 2026-11-06
**Status:** implementation and integration complete; **qualification gate not met on the declared blind validation partition**
**Scope:** native (non-OCR) drawing identity extraction, title-block layout adaptation, bounded set-level reconciliation and the affected rules. No comparator, schema, provider, OCR/VLM, installer or installed-data change.

---

## 1. Source and functions inspected

Baseline and evidence documents:

- `DRAWING_SET_GENERALIZATION_AUDIT.md`
- `BASELINE_GENERALIZATION_RESULTS.md`
- `DRAWING_SET_ADAPTATION_PLAN.md`
- `GENERALIZATION_VALIDATION_RESULTS.md`
- `REAL_WORLD_CORPUS_MANIFEST.json`
- `snapshots/generalization_1/`
- `snapshots/generalization_2/`

Production source:

- `bim_engine/profiles.py` — lexicon, identifier grammars, candidate admission.
- `bim_engine/titleblock.py` — spatial hypotheses, selected title-block region.
- `bim_engine/drawing_identity.py` — label/value association, title-block fields, identity assembly, evidence.
- `bim_engine/textgroups.py` — orientation-aware text runs.
- `bim_engine/indexing.py` / `index_store.py` — identity persistence and set-level annotation.
- `bim_engine/rules.py` — `R-E1` duplicate identity and `R-H1` set convention.
- `bim_engine/constants.py` — `INDEX_RULE_VERSION`, `RULE_SET_VERSION`.

The baseline UUID/GUID correction in `profiles._candidate_from_match` was verified and committed first as `305770d`.

---

## 2. Proven identity failure mechanisms

Each mechanism was reproduced from real source-page geometry or rendered title-block crops, not inferred from filenames or a regex outcome alone.

| # | Mechanism | Evidence |
|---|---|---|
| 1 | UUID/GUID filename stems admitted as structured drawing identifiers | 18-set comparison: identity findings 243 → 2 after rejection; all 39 pages of `case-USK23020107` were filename-only |
| 2 | Identifier grammar too narrow. No grammar for `13-06`, `101481`, `P1-11`, `R6 041`, `B1 031`, `S001` or `2.00.01` | `case-USK23070155` had 75 title-block fields and 21 `TEIKNING NR.` values, but only 3 identities; `case-USK23020107` had `Teikning R1-04/P1-11` but 0 identities |
| 3 | The bare `Teikning`/`Drawing` label was mapped only to the drawing **title**, although two producers use it to head the drawing **number** cell | `case-USK23020107` and `case-USK24030047` rendered crops show `Teikning / P1-11`, `Teikning / B1 031`, `Teikning / R6 041` |
| 4 | Missing generic label variants (`TEIKNINÚMER`, `Teikn. nr.`, `Tegund teikningar`) | `case-USK24020089` rendered crop: `TEIKNINÚMER / 101481`; `case-USK23080234` rendered crop: `Teikn. nr.: / S001` |
| 5 | Value-slot geometry: label/value bounding boxes overlap by a few points, or the value is inline in a rotated title block | `additional local family A 2.00.01` label ends at y 2323.2 while the value starts at y 2319.1; `case-USK23080234` puts `S001` and `Dags. / 03.01.2024` side by side in the rotated frame |
| 6 | A value slot swallowed a revision-table title or path and an identifier was found inside the prose | `case-USK23070155` revision table produced `LU-23022`, `VK-01..04` and `10-10`; these are not the page drawing numbers |
| 7 | A set-wide printed drawing number looked like a duplicate sheet | `case-USK24020089`: 16 pages print `TEIKNINÚMER / 101481`, while each page also prints a distinct secondary code (`02_2_23_01`, `XX_2_01_01`, …) |
| 8 | Set-level convention check treated legitimate multiple series as one convention | `case-USK23020107`: R1/P1/P2/R6/R7; `additional local family A`: architectural `2.00.0x` and fire `U81.xxx` |
| 9 | Raster-only pages and broken native font encodings yield no reliable native label/value text | `case-USK23100364`, `case-USK24100226`, `case-USK23050295`; 11 of 19 families are raster-only |

Mechanisms 9 is a source-text limitation, not a title-block-layout failure. No OCR text is granted authoritative identity in this slice.

---

## 3. Generic implementation changes

All changes extend the existing title-block/identity pipeline. There is no second parser and no new pipeline.

### 3.1 Field-context identifier grammars (`profiles.py`)

Added four grammars that are **only** offered to a recognised drawing-number label slot (`include_field_grammars=True`):

- `numeric_pair` — `13-06`, `157-85`, `0-51`
- `numeric_single` — `101481` (5–7 digits; 4-digit years and 8-digit/compact date spellings refused)
- `numeric_dotted` — `2.00.01`
- `prefixed_pair` — `P1-11`, `R1-06`, `B1-032`
- `compact_sheet` — `S001`, `R6041`, `B1031`; whitespace inside the drawn token is preserved as raw evidence and removed by the existing normalizer

Filename discovery and unlabelled spatial discovery still use only the conservative grammars. `13-06.pdf` and `101481.pdf` are not admitted from the filename.

### 3.2 Ambiguous bare label (`drawing_identity.py`)

`Teikning` and `Drawing` now map to `drawing_label`. The value decides the field:

- an identifier-shaped value becomes `drawing_number`;
- prose becomes `drawing_title`;
- the original label and the decision are persisted in evidence (`ambiguous_label`, `label_disambiguation`).

### 3.3 Vocabulary and label boundaries (`profiles.py`)

Added `Teikninúmer`, `Teikn. nr.`, `Teikn nr`, `Tkn nr`, `Teikningarnúmer`, `Dwg nr`, `Teikniheiti`, `Tegund teikningar`, `Verkheiti`, `Hannað`, `Yfirfarið` and related forms. These are generic Icelandic/English engineering-title-block words, not project-specific rules.

### 3.4 Value-slot adaptation (`drawing_identity.py`)

The historical `below` slot remains first. Only when its value does not fit the field is another observable layout tried:

- `below_overlap` — a value whose box overlaps the label by up to half the label thickness, with the value centre below the label centre;
- `inline_right` — same reading row, after the label, bounded by the next label.

The accepted slot and the rejected primary value are recorded. Profiles that declare their own slots are never reinterpreted.

### 3.5 Prose guard (`drawing_identity.py`)

A drawing-number cell must not be a title, revision note or path. If the first value line is prose, the field is refused. If a later prose line begins with a recognised label (for example `Tegund teikningar`), that line is the next cell and does not invalidate the identifier. This preserves valid cells that accidentally swallowed a neighbouring label while refusing the revision-table `LU-23022`/`VK-01`/`10-10` cases.

### 3.6 Secondary sheet code and set-level reconciliation (`drawing_identity.py`, `index_store.py`, `indexing.py`)

When a drawing-number field also carries an unlabelled underscored code beside the number (`02_2_23_01`), the code is recorded as `sheet_codes` evidence with `authority=secondary_unlabelled_not_identity`. After a complete indexing pass, `IndexStore.annotate_set_identity_scope` marks a repeated printed number as:

`repeated_drawing_number_with_distinct_sheet_codes`

only when **every** page in the group has a non-empty secondary code and at least two distinct codes exist. The annotation is additive `evidence_json`; it never changes the identity.

### 3.7 Rule corrections (`rules.py`)

- `R-H1` (rule version 3.1.0) now uses the identifier **structure** when multiple series coexist. If one prefix is a strict two-thirds majority, the original prefix + component-count convention is retained; otherwise established structure groups (at least two pages and at least one fifth of the set) are accepted. This removes the false convention findings on R1/P1/P2 and on architectural + fire sets.
- `R-E1` (rule version 3.1.0) treats a proven set-wide number with distinct secondary sheet codes as **not** a duplicate sheet.
- `RULE_SET_VERSION` 3.1.0.
- `INDEX_RULE_VERSION` 2.7.5, so existing indexes re-queue for the new identity extraction.

No schema migration, comparator admission change, provider call, OCR model change, VLM change or installed-data change.

---

## 4. Before/after per family

Baseline from `snapshots/generalization_1/baseline-summary.json` (after the UUID correction). After values from isolated production runs of the final source tree.

| Partition | Sets | Pages | Before title-block identities | After title-block identities | Before findings | After findings |
|---|---:|---:|---:|---:|---:|---:|
| Development | 11 | 247 | 3 | **58** | 2 | **0** |
| Validation | 4 | 78 | 0 | **0** | 0 | 0 |
| Held-out (non-blind) | 4 | 144 | 0 | **6** | 0 | 2 truthful |

Per native development family:

| Set | Pages | Before | After | After result |
|---|---:|---:|---:|---|
| `case-USK23020107` | 39 | 0 | **15** | 15 distinct `Teikning` P/R drawing numbers; 24 raster pages unresolved |
| `case-USK23070155` | 75 | 3 | **17** | 17 unique `TEIKNING NR. 13-xx`; revision-table prose refused |
| `case-USK24020089` | 31 | 0 | **16** | `101481` on 16 native pages; 16 distinct secondary sheet codes |
| `case-USK24030047` | 20 | 0 | **10** | 10 `Teikning` B/P drawing numbers; 10 raster pages unresolved |
| `case-USK23080234` | 35 | 0 | **6** | S001/S002/S003/S004/S-006; 2 truthful S-006 findings |
| `case-USK23050295` | 2 | 0 | 0 | native font encoding garbled |
| `case-USK23100364` | 45 | 0 | 0 | native font encoding garbled |
| `case-USK24100226` | 76 | 0 | 0 | native font encoding garbled |

Additional independent family used for correction (not blind):

| Family | Pages | Before | After | Findings |
|---|---:|---:|---:|---:|
| additional local family A (architecture + fire) | 9 | 0 | **9** | 0 |

This family exposed two real defects and triggered the `numeric_dotted` and `below_overlap` corrections. It is therefore a development/correction family, not an untouched validation family.

---

## 5. Independent manual ground truth

`snapshots/generalization_2/manual-ground-truth.json` records 14 pages across six families. Each entry has the page uid, the printed label, the printed value, the normalized value and the native text-span bounding boxes. Values were established from rendered title-block crops and raw span geometry; the engine's identity output was not used as the answer key.

Result: **14/14 correct**, 0 wrong, 0 unresolved, precision 1.0, recall 1.0 on the sample (`snapshots/generalization_2/ground-truth-score.json`).

This is a targeted representative sample, not an exhaustive random sample. It includes visually confirmed pages for `P1-11`, `R6 041`, `13-06`, `101481`, `B1 031`, `S001`, `2.00.01` and `U81.001`.

---

## 6. Validation on unrelated drawing families

- The declared **validation partition** contains only raster-only or font-encoding-garbled native sets. After the change it still recovers 0 authoritative identities. The acceptance gate is therefore **not met on the declared blind validation partition**.
- The declared **held-out partition** recovers 6 printed identities on `case-USK23080234` (0 before). This is a **non-blind** diagnostic: the held-out data had already been measured in GENERALIZATION-1 and was visible during this session.
- The 44-sheet internal reference family is unchanged: **44/44** identities agree, 0 duplicate findings, 1 `R-H1` inquiry for `C10.031` (the same single-series outlier as before). This is a regression check, not a blind validation.
- Additional local family A is an additional independent family used for correction (9/9, 0 findings), not an untouched validation family.

No new untouched project family with recoverable native title blocks was available on this workstation. A final blind qualification therefore remains open.

---

## 7. False-positive and false-negative results

- **Observed false authoritative assignments in the audited native sets:** 0. The 14-page manual sample is 14/14; the 44-sheet reference is 44/44 unchanged.
- **False positive removed:** the revision-table `LU-23022`, `VK-01..04` and `10-10` candidates in `case-USK23070155` are no longer admitted (26 → 17 identities after the prose guard; the seven excluded values are revision/document-title text, not the page drawing number).
- **False positive removed:** a page-size note (`x 1189`) in additional local family A was initially admitted as `X1189`; the final pipeline reads `2.00.01` from the same cell instead.
- **False duplicate finding removed:** 16 pages of `case-USK24020089` share `101481`; the set-level annotation proves 16 distinct secondary sheet codes and `R-E1` reports 0 duplicates.
- **False set-convention findings removed:** R1/P1/P2 and architectural/fire sets no longer produce `R-H1` inquiries merely because the prefix differs.
- **Truthful findings retained:** `case-USK23080234` has two S-006 findings (duplicate printed identifier and ambiguous reference). These are not false; the same printed identifier genuinely appears on two pages.
- **False negatives:** the raster-only and garbled-native sets remain unresolved; `R6 041`/`B1 031` are admitted with the drawn whitespace preserved, but a token whose separator is missing from extraction is not invented.

---

## 8. Downstream engineering impact

- The 44-sheet reference identity rows are unchanged (44/44 agree), so its cross-drawing/cross-revision inputs are unchanged; it still has 1 `R-H1` inquiry and 0 duplicate findings.
- The four native development sets produce **0** deterministic findings after the change. They have no comparison-eligible annotations, so no new comparison relationships were created.
- `case-USK24020089` now has 16 set-wide identities with distinct secondary sheet codes; `R-E1` is clean and there is no false sheet-duplication inquiry.
- `case-USK23080234` produces two truthful identity/reference findings; no comparator gate was loosened and no comparison was fabricated.
- No change was made to subject association, dimension comparison admission, finding provenance, reviewer decisions, PDF report semantics or the comparison engine. The next task's subject-binding problem remains exactly as it was.

---

## 9. Native UI verification

Performed in the actual source Tauri/WebView2 debug application with isolated roots and the final source Python bridge (`INDEX_RULE_VERSION` 2.7.5). Evidence: `snapshots/generalization_2/native-ui-verification.json`.

- Imported `additional local family A` (9 PDFs) and `case-USK23080234` (6 PDFs, 35 pages) through the same `create_project` command used by the import wizard.
- Ran the supported local basic analysis through the actual UI mode radio and start button.
- Results displayed all 9 additional local family A identities (`2.00.00`–`2.00.04`, `U81.001/101/105/201`) and all 6 USK identities (`S001`–`S004`, `S-006`), with truthful partial coverage.
- Opened the marked source PDF evidence for `R-E2`: `e93cc6dd-…pdf`, page 1/6, marker `S001`, precise location confirmed against drawing text, target `S-006` explicitly ambiguous.
- Saved a reviewer decision (`Hafna — á ekki við`) for `R-E2`; after save and app reload, `read_review_contract` returned `R-E1 unreviewed` and `R-E2 rejected`.
- Project data is isolated per engine data directory and run id.
- Limitation observed: switching projects from inside the review view can leave stale PDF-pane content until the app is reloaded. Persisted data and the findings list remain project-scoped. This is a pre-existing UI state issue, not an identity or data-isolation defect, and was not modified in this slice.
- No provider request was made. The debug app logged a non-fatal `could not assign bridge child … to the crash-cleanup job object: Access is denied` warning; analysis completed normally.

---

## 10. Remaining limitations

1. **Blind validation is unmet.** The declared validation partition has no recoverable native title blocks (raster-only or broken font encodings). The gate cannot be demonstrated on it.
2. **Held-out is non-blind.** `case-USK23080234` was measured in GENERALIZATION-1 and visible in this session.
3. **Additional family is not blind.** Additional local family A was used to correct the dotted and overlap defects.
4. **Native-only.** No OCR text is granted authoritative identity. Offline OCR remains behind the existing qualification policy and is not wired into the desktop bridge.
5. **Labelled title blocks only.** Numeric-pair and compact grammars are admitted only from a recognised drawing-number label slot. An unlabelled spatial numeric pair is still refused, even when it might be a sheet number.
6. **Whitespace separation.** Drawn whitespace is preserved but not converted to a hyphen. `R6 041` normalizes to `R6041`; a missing separator in extraction is not invented.
7. **Set-wide numbers.** A repeated printed number is reconciled only when every page carries a distinct secondary sheet code in the same title-block field. Otherwise `R-E1` retains its duplicate inquiry.
8. **Raster/font-encoding sets.** These need a separate extraction or OCR-corroboration slice; no such path was added here.
9. **Single-process full suite.** The full Python suite was run with the isolated per-file runner: 246 files, **2,933 passed, 9 skipped, 1 failed, 0 crashes** (`snapshots/generalization_2/suite-isolated-final.json`). The single failure is the known pre-existing `run_liveness.py: socket` audit failure. The historical long-single-process native access violation is unchanged and not claimed fixed.
10. **Native UI stale pane.** See §9. No UI change was made.

---

## 11. Qualification verdict

**Implementation:** complete. The generic layout-adaptive identity pipeline is implemented, indexed, tested and integrated in the source application.

**Integration:** verified in the actual Tauri/WebView2 source app with isolated data, including marked evidence and persisted review decisions.

**Proof:** 58 development identities recovered from 3; 0 false authoritative assignments in the audited native sets; 14/14 manual ground truth; 44/44 reference identities unchanged; 0 duplicate findings on a set-wide number with distinct sheet codes.

**Acceptance gate:** **NOT MET on the declared blind validation partition.** That partition recovers 0 authoritative identities before and after because its native text is raster-only or garbled. The development and non-blind held-out results are not a substitute for blind validation.

**Final verdict: `IMPLEMENTATION BLOCKED`** — blocked by the validation-evidence gap, not by a code, test or native-integration defect. A final qualification requires either:

1. an untouched drawing family with recoverable native title blocks, reserved and not viewed during implementation; or
2. an explicitly authorized OCR identity path with the corroboration required by the existing contract.

Do not distribute, install over MAIN, push, tag or promote this slice as qualified until that gate is closed.
