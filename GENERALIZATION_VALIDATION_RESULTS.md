# Generalization Validation Results

**Slice:** GENERALIZATION-1 bounded correction.
**Change:** `bim_review_engine/bim_engine/profiles.py` — reject UUID/GUID tokens as
drawing-identifier candidates.
**Tests:** `bim_review_engine/tests/test_generalization_1_identity.py`.
**Status:** implemented in the working tree, not committed, not released, not
independently reviewed.

---

## 1. Defect proven by the baseline

The baseline showed that modern archive PDFs are commonly named with UUIDs, for
example `7b826f5a-8c53-4240-beae-3cf152da164f.pdf`. The adaptive identifier
grammar `_STRUCTURED_RE` accepted this as a "structured" drawing number because
it has five dash-separated alphanumeric groups.

Consequences measured before the correction:

- every page of a multi-page PDF inherited the same filename-derived identity;
- `drawing_identities.identifier_source` was `filename` and
  `agreement=filename_only`, but detection rules treated the value as a
  confirmed identity;
- `R-E1` (duplicate drawing identity), `R-H1` (set-convention mismatch) and
  `R-A1` (filename/title-block disagreement) fired on drawings that had no
  printed drawing number at all.

The defect is general: it affects any drawing set delivered with UUID/GUID file
names, including archive exports and document-management-system downloads. It is
not specific to one project, title block or filename pattern.

---

## 2. Correction

In `bim_engine/profiles.py`:

- added `_UUID_RE` recognising canonical 8-4-4-4-12 UUID/GUID tokens, optional
  braces, and the 32-hex form;
- `_candidate_from_match()` returns `None` for a UUID/GUID token before it can
  become a drawing-identifier candidate.

This applies to filename candidates and to identifier candidates found in
printed text. It does not change:

- title-block field recognition;
- drawing-number grammar for real identifiers (`A-101`, `S-201`,
  `PRJ-2026-STR-DWG-1042`, `C50.030`, `LU-23022`,
  `77031-TC-902-20000-1-00-A41` are preserved);
- comparison admission, scale/termination validation, subject binding, chains,
  coverage thresholds, OCR, providers, schema or reports;
- any title-block or project-specific rule.

Rationale for the evidence boundary: a UUID is an opaque storage token, not a
printed engineering identity. Refusing it is an explicit abstention, not a
heuristic identity. Multi-page pages of one file are not separate drawings merely
because they share the file's name.

---

## 3. Regression tests

`bim_review_engine/tests/test_generalization_1_identity.py` covers:

- UUID filenames (upper/lower case, braced, 32-hex) produce no identifier;
- UUID tokens in printed text produce no identifier;
- a `urn:uuid:` filename produces no identifier;
- real drawing identifiers remain accepted, including short, structured, dotted,
  Icelandic producer and Tekla forms.

Focused regression result:

```text
tests/test_generalization_1_identity.py
tests/test_drawing_identity.py
tests/test_native_generalization.py
tests/test_rules_phase3.py
tests/test_extraction.py
tests/test_indexing.py
tests/test_phase4e4_contracts.py
tests/test_phase5i_frozen_artifacts.py
→ 88 passed, 1 skipped
```

A separate run of `tests/test_detection.py tests/test_dimension_annotations.py`
produced `26 passed, 1 failed`; the failure is the same known pre-existing
`run_liveness.py: socket` audit, not this change.

The full suite was also started (`python -m pytest tests -q`, 3,003 tests
collected). It reached 26% and reported the **known pre-existing**
`test_detection.py::test_package_has_no_network_or_ai_imports` failure
(`run_liveness.py: socket`, unrelated to this change), then did not complete
within the bounded session window and was stopped. The single-process full suite
is therefore **not claimed as passed**; this is consistent with the repository's
documented long-single-process limitation.

---

## 4. Corpus result

Same 18-set comparison before and after the correction. The `case-USK24030047` "before" snapshot is the OCR-assisted pilot and contributes 14 of the 243 findings; the other 17 before-snapshots are native-only. The identity mechanism is identical.

| Rule | Before | After | Removed |
|---|---:|---:|---:|
| `R-E1` duplicate identifier | 35 | 1 | 34 |
| `R-H1` set convention | 205 | 1 | 204 |
| `R-A1` filename/title-block disagreement | 3 | 0 | 3 |
| **Total findings** | **243** | **2** | **241** |

Per-set examples:

| Set | Before | After | Why |
|---|---:|---:|---|
| `case-USK23020107` | 28 | 0 | UUID filename no longer an identity |
| `case-USK23050295` | 1 | 0 | UUID filename no longer an identity |
| `case-USK23070155` | 64 | 2 | 72 UUID pages no longer identities; 3 printed pages retain 1 R-E1 + 1 R-H1 |
| `case-USK23080234` | 33 | 0 | UUID filename no longer an identity |
| `case-USK23100364` | 33 | 0 | UUID filename no longer an identity |
| `case-USK24030047` | 14 | 0 | UUID filename no longer an identity |
| `case-USK24100226` | 70 | 0 | UUID filename no longer an identity |

After the correction, 466/469 pages are reported as no identity
(`unresolved`/`insufficient`) instead of as filename-only identities. This is the
truthful state for those files.

The correction does **not** add an identity or a comparison. The aggregate after
the correction remains:

- 2,453 annotations;
- 0 comparison-eligible annotations;
- 0 chains;
- 0 visual comparisons;
- 2 identity inquiries on one set.

---

## 5. Held-out blind result

The defect was demonstrated on the development set `case-USK23020107` and the
validation set `case-USK23050295`; the held-out sets were not used to select,
parameterize or tune the correction. After the correction:

| Set | Pages | Printed identities | Comparisons | Findings | Coverage |
|---|---:|---:|---:|---:|---|
| `case-0-51` | 21 | 0 | 0 | 0 | not_analyzed |
| `case-205-65` | 12 | 0 | 0 | 0 | not_analyzed |
| `case-USK23080234` | 35 | 0 | 0 | 0 | partially_analyzed |
| `case-USK24100226` | 76 | 0 | 0 | 0 | partially_analyzed |

The held-out result confirms the correction removes the false-positive class, and
also confirms the engine still has **no engineering comparison capability** on
those sets. The correction is not evidence of generalization beyond identity
truthfulness.

---

## 6. Limitations

1. **No `INDEX_RULE_VERSION` bump.** Existing indexes built before this source
   change still contain UUID-derived identities; they must be re-indexed for the
   correction to take effect. A release must bump the rule version through the
   established Phase 5H/5I re-baseline process. This slice does not do that
   because no release is authorized.
2. **Two remaining findings.** `case-USK23070155` retains 1 `R-E1` and 1 `R-H1`
   because a printed string (`LU-23022`) repeats across sheets and appears to be a
   series/project code rather than a unique sheet number. They are retained as
   inquiries for reviewer confirmation, not declared false.
3. **No new comparisons.** The correction only removes false identity findings.
   The 2,453 annotations remain 0 comparison-eligible.
4. **OCR pilot not rerun after the correction.** The OCR annotations and their
   advisory status are unaffected by identifier candidate rejection; the pilot's
   14 identity findings would drop to 0 by the same mechanism, and the 173 OCR
   annotations remain unchanged in the measured pilot.
5. **No independent ground truth.** No precision/recall is claimed.
6. **No independent review.** This validation is my own measurement; it is not an
   adversarial acceptance review.
7. **UUID-shaped drawing numbers would also be refused.** A producer that
   literally used an 8-4-4-4-12 hex token as a printed drawing number would be
   indistinguishable from an opaque storage token. No such convention was
   observed; the trade-off is deliberate because the false-positive cost is
   measured and the false-negative case is theoretical.

---

## 7. Verdict

The correction is:

- **proven** against the measured failure mechanism (UUID admitted as a drawing
  identity);
- **implemented** in one production module and covered by regression tests;
- **verified** on the real corpus (241 false findings removed, no real identifier
  regression in the focused suites);
- **not sufficient** to claim general engineering review capability; it is a
  truthfulness correction, not a comparison-capability improvement.

The next authorized slice should be P1 in
[`DRAWING_SET_ADAPTATION_PLAN.md`](DRAWING_SET_ADAPTATION_PLAN.md): printed
sheet-identity recovery across layouts, with ambiguity refusal. P2 (general
printed-dimension subject binding) should not begin until P1 is independently
reviewed and measured on the held-out partition.
