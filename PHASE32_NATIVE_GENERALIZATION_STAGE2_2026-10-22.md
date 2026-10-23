# Stage 2 — Adaptive native drawing identification and title-block generalisation (2026-10-22)

**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Starting HEAD:** `000e95fad5bc1289e51670997dc23e2d4931547e`
**Scope:** Stage 2 only. Native PDF. OCR remains feature-flagged OFF and unfused.
**Classification:** **STAGE 2 PASSED — NATIVE GENERALIZATION VERIFIED — OCR FUSION NEXT**

This report is the implementation engineer's account. It is **not** an
independent adversarial review or a production certification.

---

## 1. Stage 1 checkpoint and recoverability proof

The Stage 1 working tree was inspected before Stage 2 coding:

- Stage 1 source modules, isolated tests, documentation, vendored OCR models,
  `requirements-ocr.txt` and the Stage 1 report were present.
- All three model hashes matched `ocr_models/manifest.json`:

| Model | SHA-256 | Bytes |
|---|---|---:|
| `PP-OCRv6_det_small.onnx` | `090F04ABCD9D9A7498BC4EBF677E4CB9BDCE1FE4197DDB7E529F1EF44E1FF94F` | 9,929,594 |
| `PP-OCRv6_rec_small.onnx` | `6F327246B50388F3C176AE304BD95767EA6DC0C9AE92153EF8CBE210B3C14884` | 21,234,383 |
| `ch_ppocr_mobile_v2.0_cls_mobile.onnx` | `E47ACEDF663230F8863FF1AB0E64DD2D82B838FCEB5957146DAB185A89D6215C` | 585,532 |

**Process deviation:** a pre-Stage-2 checkpoint commit/archive was **not**
created before coding began. Stage 1 source and assets were never deleted or
rewritten, and the complete Stage 1 + Stage 2 working tree has now been captured
and verified locally.

**Checkpoint:** `C:\Users\goe\Build\recovery\teikningayfirferd-stage1-stage2-2026-10-22-final`
(an earlier checkpoint directory from the same session is retained; the final
one is the current verified recovery point)

| Artifact | Verification |
|---|---|
| `working-tree-source.zip` (tracked + untracked source entries, including the three ONNX models and this report) | SHA-256 recorded in `CHECKPOINT.txt`; all three model hashes re-verified after extraction |
| `repo-head.bundle` (all refs) | `git bundle verify` reports a complete history; SHA-256 recorded in `CHECKPOINT.txt` |
| `source-sha256.txt` | per-file SHA-256 manifest |
| `tracked-working-tree.patch` | binary-capable tracked diff |
| `status-porcelain.txt` | exact working-tree status |
| Model extraction re-check | all three hashes/sizes match the manifest after extracting from the zip |

No commit or push was made. The existing USB backup was not touched or assumed
current. The checkpoint contains no tracked `.db`, `.sqlite3`, `.env`, key,
credential or PDF file (checked by path pattern before creation).

---

## 2. Historical snapshot / registry evidence review

- Stage 1's transitions in `snapshots/phase5h/phase5h-baseline-manifest.json`,
  `snapshots/phase5i/phase5i-integrity.json` and
  `snapshots/phase6d/code-registry-history.json` were **additive and explicitly
  logged**; frozen Phase 5F/5G artifact hashes and the 11/16 result were not
  rewritten.
- No silent rebaselining was found.
- Stage 2 bumps `INDEX_RULE_VERSION` from `2.5.0` to `2.6.0` and adds logged
  transitions for the new `constants.py` hash and the new Phase 5H manifest hash.
- `tests/test_phase5i_frozen_artifacts.py` passes.

---

## 3. Exact code changes

### New

| File | Purpose |
|---|---|
| `bim_review_engine/bim_engine/titleblock.py` | Shared spatial title-block discovery, multilingual label lookup, ranked region hypotheses, orientation geometry. |
| `bim_review_engine/tests/_stage2_pdfgen.py` | Synthetic native-PDF fixture generator for 16 Stage 2 pages. |
| `bim_review_engine/tests/test_native_generalization.py` | 13 Stage 2 tests: ground truth, metrics, negatives, persistence, no-OCR. |

### Modified

| File | Change |
|---|---|
| `bim_engine/profiles.py` | Adaptive identifier grammar; typographic separator normalisation; generic Icelandic/English label lexicon; profile language hints; collection hints; `get_profile("auto")` no longer Tekla; evidence-based `detect_profile`; cached regex compilation. |
| `bim_engine/textgroups.py` | Direction-aware run construction for 0/90/180/270; shared oriented geometry; correct preservation of `0.0` direction components. |
| `bim_engine/drawing_identity.py` | Adaptive identity assembly; spatial identity field; all field observations retained; candidate evidence/ambiguity/rejection; direction-aware label→value slots; filename correlation; project/date fields in evidence. |
| `bim_engine/references.py` | Adaptive candidates; short body identifiers gated by cue/callout/collection membership. |
| `bim_engine/indexing.py` | One collection-hint pass per run; explicit profile-selection reason; hints passed to identity/reference interpretation. |
| `bim_engine/project_metadata.py` | `auto` is general-purpose; adaptive filename extraction; positive-evidence profile detection. |
| `bim_engine/constants.py` | `INDEX_RULE_VERSION = "2.6.0"`. |
| `snapshots/**` | Logged Stage 2 registry transitions only. |
| Documentation | `README.md`, `ARCHITECTURE.md`, `TESTING.md`, `CHANGELOG.md`, `DEVELOPMENT.md`, `AGENTS.md`, `BUILD.md`, `THIRD_PARTY_NOTICES.md`, this report. |

No schema change. No desktop source change for Stage 2. No Rust change. No
provider/prompt/consent change. No installer change.

---

## 4. Generalised title-block algorithm

1. Reconstruct direction-aware text runs from native spans in their own reading
   frame.
2. Recognise label clues from a multilingual lexicon (Icelandic/English/generic:
   Verkefni/Project, Teikninganúmer/Drawing No./DWG No., Útgáfa/Revision/Rev.,
   Heiti/Title, Kvarði/Scale, Dagsetning/Date, and related fields).
3. Discover candidate regions from page structure using right/bottom priors,
   grid density, row/column alignment and identifier presence. Right/bottom is a
   prior, not a requirement.
4. Return multiple ranked hypotheses and select the best labelled region; if
   none is labelled, select a sufficiently structured spatial region; otherwise
   use a conservative fallback.
5. Associate values with labels in the label's own `(reading, next-row)` frame,
   which works for horizontal and rotated text.
6. If no `drawing_number` label exists, admit a spatial identifier only with
   contextual evidence; retain every observation and rejection reason.
7. Extract only trustworthy unlabeled patterns (`REV x`, a scale ratio, a
   date-shaped token); do not assign arbitrary text to fields.

The existing `drawing_identities` and `titleblock_fields` tables remain the
canonical persistence. Stage 2 hypotheses/candidates/rejections are additive
`evidence_json`, not a parallel drawing model.

---

## 5. Adaptive identifier recognition

Supported candidate grammars include:

- SLN21/Tekla: `77031-TC-902-20000-1-00-A41`;
- short sheet numbers: `A-101`, `S-201`, `S-202`;
- long engineering identifiers: `PRJ-2026-STR-DWG-1042`;
- other 3–10 part alphanumeric structures with at least one letter and digit.

Rejected by grammar regardless of context: all-numeric date-like or dimension
tokens, bare revision tokens (`REV 2`, `R2`), scale ratios, over-long tokens and
embedded substrings.

Admission is evidence-based:

- a labelled drawing-number field is strong context for any grammar;
- filename correlation is independent evidence;
- collection membership/prefix support admits short identifiers;
- an unlabeled spatial candidate needs structural location plus sufficient
  score; a short unlabeled identifier without filename/collection support is
  retained as a rejected observation, not an identity.

Typographic separators (soft hyphen, en/em dash, non-breaking space) are folded
one-to-one for matching; the raw source text and exact offsets are preserved.

---

## 6. Automatic profile selection

- `get_profile("auto")` and `get_profile(None)` now return the general-purpose
  profile.
- `detect_profile` selects a specific profile only from positive label evidence:
  at least two profile labels, and for Tekla at least one distinctive
  Icelandic-family label hint. English `Project` + `Scale` alone does **not**
  select Tekla.
- `tekla_is` remains selectable and is a compatibility mode: its own label
  vocabulary defines value slots; generic labels do not reinterpret a Tekla value
  area (this preserved the existing `drawing_type`/`drawing_category` baseline).
- Unknown/ambiguous profiles fall back to general-purpose extraction without
  failing the drawing.

---

## 7. Direction-aware native text results

- PyMuPDF direction metadata is preserved per span.
- Runs are grouped along their own reading axis; cross-line proximity is measured
  perpendicular to that axis.
- 0°, 90°, 180° and 270° text each group correctly and never merge across
  orientations.
- A pre-existing bug that coerced a valid `0.0` direction component to `1.0` was
  fixed.
- Synthetic native PDFs with mixed 90/180/270 title-block fields extract the
  correct identity, revision and scale.
- OCR is not used as a workaround.

---

## 8. Synthetic ground-truth precision / recall

16 independent synthetic native pages, hand-authored ground truth, production
extraction + grouping + identity functions:

| Metric | Result |
|---|---:|
| Drawing identity exact match | 16 / 16 |
| Precision | 1.000 |
| Recall | 1.000 |
| Revision accuracy | 16 / 16 |
| Scale accuracy | 16 / 16 |
| Title-block discovery recall | 16 / 16 |
| False-positive identities | 0 |
| Ambiguous pages | 1 (deliberately competing candidates) |

The fixtures cover the existing SLN21 block, English right-margin block,
Icelandic alternative order, unlabeled right-side block, A3 portrait, A2
landscape, A1/A0 landscape, `A-101`, `S-201`, `S-202`,
`PRJ-2026-STR-DWG-1042`, rotated native text, missing project title, competing
candidates, an unrelated detail reference, similar-but-distinct `A-101`/`A-102`,
and a clean drawing.

---

## 9. False positives and ambiguity behaviour

- Body-only dimensions, dates, scales and `A-101` text do **not** become a sheet
  identity (`test_body_text_only_never_becomes_a_sheet_identity`).
- A detail reference (`A-999`) beside a `DETAIL` glyph is retained as reference
  evidence but is never promoted to the sheet identity.
- Short body references require a drawing cue (`Sjá`, `see`, `drawing`, `DWG`,
  …), callout geometry or collection membership; otherwise they are ignored.
- Competing title-block candidates produce an explicit `ambiguity` string and
  retain every admitted/rejected hypothesis. An exact filename match resolves the
  ranking without deleting the competing observation.
- Every candidate keeps raw text, page/source hash, bbox, grammar, parsed parts,
  normalisation steps, evidence origin, score and rejection reason.

---

## 10. SLN21 baseline comparison

- Existing Tekla/SLN21 unit tests pass unchanged (`test_profiles`,
  `test_textgroups`, `test_drawing_identity`, `test_references`,
  `test_indexing`, `test_project_metadata`, `test_phase9_cross_drawing`,
  `test_rules_phase3`, qualification suites).
- The full engine suite passed: **1950 passed, 10 skipped**.
- Stage 1's full suite was 1937 passed, 10 skipped; the difference is the 13 new
  Stage 2 tests (no existing test count changed).
- The real 116-drawing SLN21 collection and the real 44-drawing collection were
  **not** run. No claim is made that the 44-drawing failure is resolved.

---

## 11. Stage 1 OCR regression

- The full suite still includes the Stage 1 OCR tests; default pipeline modules
  still do not import OCR.
- `Config.ocr_experimental_enabled` remains `False`; the feature flag remains OFF.
- The native Stage 2 test asserts that native identity extraction does not invoke
  OCR.
- No OCR model, table or code path was modified by Stage 2.

---

## 12. Provider regression

- Provider-mock suites ran as part of the full engine suite.
- No live provider call was made.
- Prompts, adapters, dispatch, consent records, content-bound hashes and API-key
  handling were not changed.
- DeepSeek remains an optional, consent-gated capability.

---

## 13. Performance

Measured on the 16-page synthetic native suite (development machine):

| Measurement | Result |
|---|---:|
| Total extract→group→identity time | 1.224 s |
| Peak traced Python memory | 1.20 MiB |
| Regex recompilation | eliminated via bounded compiled-pattern cache |
| Collection hints | one pass per run, not per page |

PyMuPDF C-level allocations are not fully visible to `tracemalloc`, so this is a
rough Python-side envelope, not a production memory claim. No unbounded loops or
new external calls were introduced.

---

## 14. Compatibility / feature-flag state

| Item | State |
|---|---|
| OCR in normal analysis | OFF |
| Native/OCR fusion | Not implemented |
| Schema | v14 unchanged; no new table/column |
| `INDEX_RULE_VERSION` | `2.6.0` (older indexes become pending) |
| `tekla_is` | Preserved; explicit/compatibility mode |
| `get_profile("auto")` | General-purpose, not Tekla |
| Short IDs | Supported with contextual evidence |
| Rotated native text | Supported 0/90/180/270 |
| DeepSeek | Optional, unchanged, no live call |
| Installed 0.7.9 | Unchanged; not rebuilt |
| Production database | Not migrated or modified |
| Commit/push | None |

---

## 15. Updated documentation

- `README.md` — Stage 2 capability, limits, report link.
- `ARCHITECTURE.md` — Stage 2 modules, identity pipeline, compatibility, limits.
- `TESTING.md` — Stage 2 fixtures, metrics, commands and non-claims.
- `CHANGELOG.md` — Stage 2 entry above the preserved Stage 1 entry.
- `DEVELOPMENT.md` — evidence-first identity/profile guidance.
- `AGENTS.md` — unreleased Stage 1/Stage 2 status and stage boundaries.
- `BUILD.md` — no new dependency/packaging change; no 0.7.9 rebuild.
- `THIRD_PARTY_NOTICES.md` — Stage 2 adds no third-party component.
- This report — evidence, limitations and Stage 3 handover.
- Historical Stage 1 report and phase evidence were not rewritten.

---

## 16. Remaining unsupported formats / limitations

- Scanned/image-only sheets with no native text (Stage 3 OCR).
- Text that is neither horizontal nor a quarter-turn (for example arbitrary
  diagonal text) is not grouped as a title-block field.
- A zero-width-space-only identifier spelling is not normalised (explicit recall
  limitation chosen to preserve exact source offsets).
- An unlabeled short identifier with no filename/collection support is retained
  as a rejected observation, not admitted.
- Unlabeled regions far from the right/bottom priors may not be discovered;
  labelled blocks are discovered anywhere.
- Revision/project/drawing separation is conservative: the full printed
  identifier is preserved; only explicit `REV/R` suffixes are parsed as a
  revision component. Project/title-block revision fields remain the primary
  source.
- Multi-sheet PDFs are interpreted page by page; collection-level identity
  selection across pages is not a Stage 2 feature.
- The real client collections and installed GUI are not verified.
- Stage 4 graph/rule integration and Stage 5 provider work are not included.

---

## 17. Exact remaining work for Stage 3

> **Additive Stage 3 update (2026-10-22).** Items 1–3 are implemented
> experimentally behind the default-OFF `ocr_fusion_enabled` flag; item 4 remains
> partly open (flag OFF, isolated acceptance only; frozen-sidecar and installed
> acceptance pending); item 5 is unchanged. See
> `PHASE33_OCR_FUSION_STAGE3_2026-10-22.md`. This note does not alter the Stage 2
> record that follows.

1. Project OCR observations onto the same `SpanRef`/`TextRun` contract and pass
   them through `titleblock.py`, `profiles.find_identifier_candidates` and the
   canonical identity/reference interpretation.
2. Add native/OCR duplicate suppression and deterministic agreement/conflict
   evidence; never let OCR silently override a native observation.
3. Extend policy to decide when OCR is required (native insufficiency, raster
   regions, rotated scans) and gate detection/report completeness on read
   coverage.
4. Keep the feature flag OFF until isolated OCR qualification, frozen-sidecar
   packaging, model-hash verification inside the sidecar and installed-GUI
   acceptance are complete.
5. Build a new immutable version/installer if and only if separately authorized;
   never rebuild or replace 0.7.9.

---

## 18. Release and production safety confirmation

- No production/installed database was opened for writes or migrated.
- No project data or `DEMO21` run was modified, resumed or reinterpreted.
- No real drawing/client content was committed.
- No provider call was made.
- No installer was built, rebuilt or published; 0.7.9 is unchanged.
- No commit or push was made; the working tree remains uncommitted for
  independent review.
- The local recovery checkpoint is outside the repository and contains no
  credentials or production data.
- All claimed passes above were executed locally; the external 44-drawing
  collection, installed GUI and installer remain **not verified**.

---

**FINAL:** STAGE 2 PASSED — NATIVE GENERALIZATION VERIFIED — OCR FUSION NEXT
