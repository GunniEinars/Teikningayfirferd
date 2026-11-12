# CONSTRUCTION REVIEW-4 — REAL-WORLD EVALUATION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed. Evaluation is **non-blind**: the 44-sheet, 30-sheet and 19-family
collections were previously inspected. The declared held-out plumbing/electrical
family was inspected in earlier slices. No untouched real family exists in the
authorized material.

All runs are fresh current-source full pipelines (discovery → extraction → index
→ reconcile → detect), in isolated temporary data roots. No installed data, MAIN,
PILOT, USB or production database was opened for writing.

---

## 1. Real drawing material

| Set | Pages / files | Content | Role |
|---|---:|---|---|
| `case-USK23020107` (project 22150) | 39 / 4 | mixed; 15 native title-block pages; plumbing (`Lagnir`) + electrical (`Raflagnir`) | primary non-structural before/after |
| `case-USK24030047` (project 23224) | 20 / 4 | mixed; 10 native title-block pages; structural steel (`Burðarvirki`) + plumbing (`Hreinlætis- og hitalagnir`) | second multi-discipline before/after |
| `case-USK23080234` (declared held-out) | 35 / 6 | mixed; 6 native title-block pages; plumbing + electrical; `SJÁ SÉRTEIKN. S-006` | held-out regression |
| 44-sheet structural reference | 44 / 44 | native structural concrete (project 17184) | structural regression |
| 30-sheet structural source | 30 / 30 | native structural 21031-TC-902 series | structural regression |
| 19-family archive corpus | 469 pages | mostly raster, mixed disciplines | context only; not a single project |

The 44-sheet and 30-sheet sets are **not** presented as multi-discipline proof.
The 19 families are not combined into one project.

## 2. Before / after by set

### 2.1 `case-USK23020107` — plumbing + electrical (39 pages)

| Metric | Before | After |
|---|---:|---:|
| References (all) | 0 | 44 |
| Body-text cue references | 0 | 44 |
| Resolved body references | 0 | 10 (9 unique + 1 self) |
| Missing-target body occurrences | 0 | 34 |
| Distinct missing target identifiers | 0 | 4: `P0 000`, `P0 001`, `P2 013`, `R0 000` |
| R-D1 inquiries | 0 | 4 (all severity `inquiry`) |
| Resolved documentary relationships | 0 | 9 (plus the existing view links) |
| Comparisons | 0 | 0 (unchanged) |
| Drawing-set review | unavailable/empty | 44 evaluated, 4 groups, 34 occurrences from 15 source drawings |
| Index wall time | 30.73 s | 33.68 s (+9.6 %); a repeat under load measured 41.8 s |
| Detect wall time | 0.05 s | 0.06 s |

The printed source lines include `Almennar skýringar sjá teikningu P0 000 og
P0 001`, `Sjá teikningu P2 013` and `Almennar skýringar sjá teikningu R0 000`.
The four missing identifiers are not supplied in the imported set. This is a
documentary completeness result, not an engineering defect.

### 2.2 `case-USK24030047` — structural steel + plumbing (20 pages)

Before: 5 callout references, 0 body references, 0 findings, 0 comparisons.
After: 5 callout + 10 body references, 1 R-D1 inquiry (`B2 011`), 0 comparisons.

The body references that resolve are `P0 000`, `P0 001`, `B0 000`, `B1 034` and
`B1 036` (four occurrences); `B2 011` is absent from the imported set and
generates the advisory inquiry. `B201` is also an explicit target-absent
reference and appears in the drawing-set review, but no imported `B2` series
family exists, so R-D1 classifies it as external and does not create a separate
finding. The existing five callout targets and the accepted behaviour are
preserved.

### 2.3 Declared held-out `case-USK23080234` (35 pages)

| Metric | Before | After |
|---|---:|---:|
| References | 1 note + 2 title block | 1 note + 2 title block |
| R-D1 | 0 | 0 |
| R-E1 / R-E2 | 1 / 1 | 1 / 1 |
| Body-text cue references | 0 | 0 |
| Comparisons | 0 | 0 |

The existing `S-006` reference remains an ambiguous reference to two sheets
(R-E1/R-E2). The new pass does not duplicate it and creates no new finding.

### 2.4 44-sheet structural reference

| Metric | Before | After |
|---|---:|---:|
| References (all) | 744 (154 body, 494 callout, 52 note, 44 title) | 832 (241 body, 494 callout, 53 note, 44 title) |
| Resolved unique | 579 | 617 |
| Target absent | 0 | 50 |
| Body-text cue references | 0 | 88 (38 resolved, 50 absent) |
| R-H1 inquiry | 1 | 1 (preserved) |
| R-D1 inquiry | 0 | 1 (`C50.003`) |
| Comparisons | 13 | **13 (unchanged)** |
| Coverage | partially analysed | partially analysed |
| Index wall time | 21.70 s | 22.42 s (+3.3 %); a repeat under load measured 25.5 s |
| Detect wall time | 3.82 s | 4.02 s (+5.2 %) |

The 50 `C50.003` occurrences come from 19 source sheets: each load note prints
`Sjá almennar skýringar, teikn. C50.003.` and the general-notes sheet is not in
the imported 44-sheet subset. R-D1 groups the occurrences into one advisory
inquiry. The 38 resolved additions are occurrences of already-present sheets:
`C50.030` (31), `C50.090` (5) and `C50.103` (2). The 13 type-level comparisons
are unchanged.

### 2.5 30-sheet structural source

Before and after are **identical**: 15 body, 194 callout, 100 note, 30 title
references; the same 30 R-D1 inquiries; 17 comparisons; no body-text cue
references. This is the strongest project-level negative regression: a set with
no compact/prefixed body references produces no new references and no new
findings.

## 3. Correctness and false-positive analysis

- **Cue-gated admission.** Of the real code-shaped tokens in the corpora, the
  pass admitted only printed sheet references. It refused `K12` (rebar mark),
  `c400` (spacing), `S235` (steel grade), `1:50` (scale) and a unit-suffixed
  `B1 036 mm`.
- **No value-based correspondence.** The pass never uses a measured value to
  select or link a drawing. The relationship is printed code identity only.
- **No invented identity.** A body code whose printed series has no relation to
  the imported set remains external and creates no finding. A compact code with
  no matching imported series (for example a hypothetical `Z201`) is external.
- **A missing target is an inquiry, not a defect.** R-D1 is severity `inquiry`,
  confidence `possible`; its text says the drawing may be in another issued
  package and does not claim the design is wrong. The drawing-set review repeats
  the package-level limitation.
- **Resolver confirmation.** Every new reference was resolved by the existing
  `reconcile.py`; no new resolver, substring match or nearest-wins logic was
  added. The evidence anchor is the exact printed text span and coordinates.
- **No duplicate outcomes.** On the 44-sheet, the pre-existing dotted references
  were not duplicated; on the held-out set, the existing `S-006` reference was
  not duplicated. Two different codes on one printed line (`P0 000 og P0 001`)
  are both admitted, while the same normalized code at the same location is
  stored once.
- **Preserved engineering behaviour.** The 13 type-level comparisons and the
  R-H1 inquiry on the 44-sheet are unchanged; the 17 comparisons and 30 R-D1
  inquiries on the 30-sheet are unchanged; the held-out ambiguity is unchanged.

## 4. Professional integration

- The review contract counts the four R-D1 inquiries and the existing phase-3
  findings (4 total on the P/R run).
- The Results view-reference payload (`load_drawing_set_review`) reports 44
  evaluated references, 9 resolved document references, 4 review groups and 34
  occurrences from 15 source drawings.
- The **detailed** PDF lists the four missing identifiers and the full
  drawing-set review table; it includes the exact anchors.
- The **management** PDF reports the aggregate truthfully: 44 reference cases,
  4 groups, 34 occurrences, 4 missing target identifiers; it does not list each
  identifier and does not claim a confirmed defect.
- The deterministic assistant reports 4 findings and 15 drawings with open
  items. It has no dedicated missing-reference intent; a question phrased as
  "tilvísanir" may return the supported open-items answer or a truthful
  unsupported answer. It does not invent an identifier or a missing count.

## 5. What the evaluation does not prove

- It does not prove discipline-specific plumbing, HVAC, electrical or fire
  engineering review; none is implemented.
- It does not prove cross-discipline physical-instance correspondence or clash
  detection.
- It does not prove generalisation to an untouched real drawing family.
- It does not prove a 200-sheet workload; the largest new run is 44 pages.
- It does not prove the native Results UI, installed/frozen GUI, native Save As
  or a reviewer workflow; only the engine/contract/report/assistant boundaries
  and the drawing-set projection were exercised.
- The absence of a referenced sheet in the imported subset is a package
  observation, not proof that the sheet is missing from the formal issue
  register.
