# Baseline Generalization Results

**Baseline:** unchanged 0.9.5 source logic at
`f91ba142018f6436904cd6d5c838184dff3d3804` (the commits after `541caf1` are workspace-cleanup tooling/docs only).
**Corpus:** `REAL_WORLD_CORPUS_MANIFEST.json` — 19 sets, 201 PDFs, 469 pages,
1,026.6 MiB.
**Mode:** native deterministic V1 (`--native-dimension-comparison`, OCR off),
plus one OCR pilot with the canonical `--offline-full-review` profile.
**Evidence:** `snapshots/generalization_1/baseline-summary.json`,
`snapshots/generalization_1/uuid-correction-comparison.json`.

The baseline was collected before any production analysis change. The only
correction in this slice is the UUID-identifier correction documented in
[`GENERALIZATION_VALIDATION_RESULTS.md`](GENERALIZATION_VALIDATION_RESULTS.md); it
changes identity-derived false findings only and adds no comparisons.

The deterministic V1 native comparison is the engineering path measured here.
The V2 visual/provider step was not run because this task prohibits external
LLM/VLM/cloud dependencies and no local provider qualification was in scope. The
OCR pilot used only the pinned local OCR engine. V2 results are therefore not
claimed for this corpus.

Corpus integrity was verified against the acquisition manifests: **201/201 files
exist, 201/201 SHA-256 hashes match, and 201/201 page counts match**
(`snapshots/generalization_1/corpus-integrity.json`).

---

## 1. Aggregate

| Metric | Value |
|---|---:|
| Sets imported | 19 / 19 |
| PDFs | 201 |
| Pages | 469 |
| Pages with a printed title-block identity string | 3 (all `LU-23022`, repeated; not proven unique) |
| Pages with no identity | 466 |
| Dimension annotations located | 2,453 |
| Annotations with `comparison_eligible=1` | 0 |
| Persisted dimension chains | 0 |
| Visual comparisons | 0 |
| Findings after UUID correction | 2 |
| Findings before UUID correction (same sets) | 243 |
| Sets `not_analyzed` | 11 |
| Sets `partially_analyzed` | 8 |
| Sets fully `analyzed` | 0 |
| Native baseline wall time (sum of steps) | ~332 s |

No set completed a full engineering review. The 2 findings are identity-derived
inquiries on one set, not dimension discrepancies.

### Partition view

| Partition | Sets | Pages | Annotations | Comparisons | Findings | Printed identities |
|---|---:|---:|---:|---:|---:|---:|
| Development | 11 | 247 | 2,234 | 0 | 2 | 3 |
| Validation | 4 | 78 | 29 | 0 | 0 | 0 |
| Held-out blind | 4 | 144 | 190 | 0 | 0 | 0 |

The held-out result is unambiguous: after the UUID correction, the four blind
sets produced **0 comparisons, 0 findings and 0 printed identities**. The engine
did not generalize its comparison capability to them.

---

## 2. Per-set results

“Identity” columns are the post-correction identity source. “Ann.” is located
dimension annotations; “Elig.” is `comparison_eligible`; “Cmp.” is persisted
visual comparisons; “Find.” is findings; “Cov.” is the coverage status.

| Set | Partition | Pages | Title-block identity | No identity | Ann. | Elig. | Chains | Cmp. | Find. | Cov. | Wall s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| `case-0-51` | held-out | 21 | 0 | 21 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.5 |
| `case-123-64` | development | 10 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.5 |
| `case-157-85` | development | 6 | 0 | 6 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.0 |
| `case-205-65` | held-out | 12 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.4 |
| `case-279-62` | development | 10 | 0 | 10 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.2 |
| `case-332-67` | development | 12 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.3 |
| `case-440-83` | validation | 17 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.7 |
| `case-613-94` | validation | 14 | 0 | 14 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.5 |
| `case-732-91` | development | 17 | 0 | 17 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 4.0 |
| `case-747-95` | development | 12 | 0 | 12 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.6 |
| `case-89-87` | development | 15 | 0 | 15 | 0 | 0 | 0 | 0 | 0 | not_analyzed | 3.4 |
| `case-USK23020107` | development | 39 | 0 | 39 | 112 | 0 | 0 | 0 | 0 | partially_analyzed | 43.9 |
| `case-USK23050295` | validation | 2 | 0 | 2 | 3 | 0 | 0 | 0 | 0 | partially_analyzed | 3.4 |
| `case-USK23070155` | development | 75 | 3 | 72 | 1,713 | 0 | 0 | 0 | 2 | partially_analyzed | 76.5 |
| `case-USK23080234` | held-out | 35 | 0 | 35 | 188 | 0 | 0 | 0 | 0 | partially_analyzed | 22.5 |
| `case-USK23100364` | validation | 45 | 0 | 45 | 26 | 0 | 0 | 0 | 0 | partially_analyzed | 41.6 |
| `case-USK24020089` | development | 31 | 0 | 31 | 161 | 0 | 0 | 0 | 0 | partially_analyzed | 20.5 |
| `case-USK24030047` | development | 20 | 0 | 20 | 248 | 0 | 0 | 0 | 0 | partially_analyzed | 12.3 |
| `case-USK24100226` | held-out | 76 | 0 | 76 | 2 | 0 | 0 | 0 | 0 | partially_analyzed | 73.6 |

Native baseline wall times are dominated by vector extraction on the modern
sets (9–92 s per set); old raster sets finish in ~3–4 s because no OCR is run.
Memory: native per-step peak working set was not reliably captured by the
development harness; the OCR pilot was observed at ~833 MB (external process
observation). The OCR pilot took ~20 minutes for 20 pages.

---

## 3. Failure classes observed

### F1 — Printed identity is not recovered from modern title blocks

`case-USK23020107` had 75 title-block field observations but no
`drawing_number`; 39/39 pages were filename-only before the UUID correction and
0/39 after. `case-USK23070155` recovered a printed string (`LU-23022`) on only
3/75 pages, and that string repeats across sheets, so it is not a unique sheet
number.

**Consequence:** the engine cannot perform any identity-scoped rule or
cross-sheet/cross-revision matching on these sets.

### F2 — General printed dimensions do not bind to an engineering subject

2,453 annotations were located; 0 had a value-independent subject and 0 were
comparison-eligible. The dominant reasons were:

- no plausible dimension line with termination geometry (`observed`);
- termination geometry exists but the drawn span does not agree with the
  detected scale (`ambiguous`);
- no view-local scale declaration could be grounded (`ambiguous`);
- the annotation is a closed-footprint side, not a separate dimension line
  (`ambiguous`).

This is evidence-correct refusal, not a hidden crash. It is the main reason the
comparison count is zero.

### F3 — Scale/view qualification is inconsistent across modern details

`case-USK23080234` produced 176 ambiguous annotations because the detected local
view scale (1:10) did not agree with the drawn span. `case-USK24030047` produced
180 ambiguous annotations because no view-local scale could be grounded. The
engine correctly refuses to substitute a page-global scale; the missing
capability is reliable view-local scale identification.

### F4 — OCR does not establish engineering meaning

The OCR pilot recovered 173 dimension-like values from raster pages. Zero were
geometry-corroborated; 172 remained advisory `observed` and 1 was ambiguous. The
engine did not create a comparison from OCR text alone. This is the intended
safety boundary, but it means OCR does not yet close the raster-drawing gap.

### F5 — Cross-sheet / cross-revision relationships were not admitted

No printed view reference resolved to exactly one target view with a shared
subject; no proven cross-revision pair with printed identity and revisions
existed. The read-only grid/reference projections produced evidence but did not
authorize comparisons.

### F7 — "rules complete" can be misread when no evidence is eligible

For the 11 raster sets the contract correctly reports
`analysis_coverage.status=not_analyzed` and `coverage.available=false`, but it
also reports `engineering_rules=complete` and
`native_dimension_comparison.engineering_complete=true` with
`pairs_considered=0`. The notes explicitly say no comparison was admitted and
that this is not evidence of agreement, but the phrase "complete" can still be
misread by a UI/PDF consumer as full engineering coverage.

This is a coverage-semantics risk, not a new comparison defect. The corrective
direction is to report "rules executed; no eligible evidence" (or
`insufficient`) when identity/subject/scale evidence is absent, and to keep the
top-level status authoritative. No such change was made in this slice.

### F6 — Identity-derived rules treated a filename fallback as a confirmed
identity (corrected)

Before the correction, UUID filenames were admitted as "structured" drawing
identifiers. On multi-page PDFs every page then shared the file's UUID, producing
false duplicate-sheet and set-convention findings. Across the common 18-set
comparison the counts were:

| Rule | Before | After |
|---|---:|---:|
| `R-E1` duplicate identifier | 35 | 1 |
| `R-H1` set convention | 205 | 1 |
| `R-A1` filename/title-block disagreement | 3 | 0 |
| **Total** | **243** | **2** |

The remaining 2 findings are on `case-USK23070155`, where a printed string is
repeated across sheets; they are retained as inquiries because the engine cannot
prove the string is a unique sheet number.

---

## 4. OCR pilot detail

Set: `case-USK24030047` (20 pages, four PDFs, structural/plumbing/electrical/
specialist, 2024).

| Metric | Value |
|---|---:|
| OCR runs completed | 20 |
| OCR regions | 84 |
| OCR lines | 1,672 |
| Dimension annotations | 421 |
| Native annotations | 248 |
| OCR annotations | 173 |
| Geometry-corroborated OCR annotations | 0 |
| OCR-assisted comparisons | 0 |
| Findings before UUID correction | 14 (3 R-E1, 11 R-H1) |
| Findings after UUID correction | 0 |
| Runtime | ~20 min (~2 min per raster page) |
| Observed peak working set | ~833 MB |

The OCR text is useful document evidence. It is not an engineering authority.

**Coverage gap:** no OCR-enabled full review was run on the 11 old sepia/cyan
raster sets. Their OCR requirement is established by PDF structure (0 native text
characters, full-page images) and their native baseline is correctly
`not_analyzed`, but OCR contribution on those specific scans is **not measured**
in this slice. That is a deliberate runtime bound, not a claim that OCR would
succeed or fail.

---

## 5. Evidence integrity

- All 19 sets were imported; none was dropped from the result table.
- `not_analyzed` is used for the 11 raster sets; it is not reported as a clean
  review.
- The 2 remaining findings are preserved as inquiries, not converted to
  verified defects.
- The pre-correction 243 findings are preserved as the measured baseline; the
  post-correction 2 are the measured result.
- No precision/recall is claimed. Independent ground truth is not available; the
  pilot protocol is recorded separately.

---

## 6. What must not be concluded

Do **not** conclude from this baseline that:

- the drawings are defect-free (most pages were not engineering-analyzed);
- OCR failure means the drawings are unreadable (OCR recovered printed values);
- recognizing a discipline means the discipline-specific engineering checks
  exist (they do not);
- zero false positives means zero missed discrepancies (there is no independent
  denominator);
- the UUID correction improves engineering comparison capability (it only
  removes a false identity class).
