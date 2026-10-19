# Phase 20 — Engineering relationship intelligence (DEV)

**Report date:** 2026-10-18 (work completed 2026-10-19)
**Repository:** `C:\Users\goe\Build\Formatting\Yfirferð teikninga númera sniða`
**Branch:** `feat/element-bound-column-dimensions`
**Starting HEAD:** `0659c98e6bb4d5e3eb88d7de4e2e77420b366517`
**Implementation HEAD:** `374ea3d5d45f2010479a6562cadda44ef305f4c8`
**Installed MAIN production:** Teikningayfirferð 0.6.16 (unchanged)
**Live provider calls:** none

This report distinguishes **proven**, **implemented**, **verified**, and **not
verified**. A machine-admitted printed reference is not qualified-engineer
approval, element-instance identity, or an admitted engineering comparison.

---

## 1. Final verdict

**VIEW REFERENCES VERIFIED — ENGINEERING ELEMENT IDENTITY STILL INSUFFICIENT**

The Phase 20 engine now resolves authentic printed callouts from a source view
to a **unique printed view label** on the correct target drawing for 222
references in the 116-sheet structural collection. The links are deterministic,
namespaced, reversible, and inspectable in the DEV UI. Three target views expose
explicit type-level printed subjects/6 properties. **No** property comparison was
admitted or written: the corpus does not contain a source-side engineering
property that can be independently tied to the same type-level subject.

The Phase 19 claim that all 43 supported-to-ambiguous demotions were "correctly
demoted" is **not supported** by this review. All 43 have a different declared
scale on the same sheet that agrees with the reconstructed span while the local
scale chosen by view assignment does not. They remain ambiguous as unresolved
scale-authority conflicts. No scale or line-termination check was weakened.

---

## 2. Phase 1 — review of the high-risk Phase 19 evidence

The review set is outside Git:

`C:\Users\goe\TeikningayfirferdAcceptance\phase20-view-references-20261018\review-set\`

- `cases.json` — 79 automated cases.
- `review.html` — compact 30-case review pack.
- `crops/` — source/target PDF crops with evidence overlays.

No qualified-engineer labels were supplied. Labels are either machine
observations or the Phase 19 **provisional software-review** labels. Overlays
mark source printed values (red/green), dimension lines (blue), footprints
(blue), target view headings (magenta) and target type-level notes (cyan).

### 2.1 The 43 demotions

All 43 are `supported → ambiguous` under Phase 19 view-local scale authority.
For every one:

- the assigned local declaration does **not** agree with the reconstructed span;
- at least one *other* declared scale on the same sheet does agree;
- the Phase 19 reason is a scale-authority conflict, not a missing dimension
  line or missing termination.

Examples visually inspected:

| Source label | Printed value | Phase 19 local scale | Conflicting scale that agrees |
|---|---:|---:|---:|
| S1-005 detail | 1550 | 1:50 | 1:20 |
| S1-005 detail | 600 | 1:50 | 1:20 |
| 00-004 detail | 700 | 1:50 | 1:20 |
| 00-007 detail | 300 | 1:10 | 1:20 |

The 1550 case has a clear dimension line and both terminations; the 1:20 page
scale agrees exactly, while the nearer 1:50 declaration does not. This is a
**local view-assignment / multi-scale boundary defect**, not evidence that the
annotation is not a dimension.

**Disposition:** keep the 43 ambiguous. Do not recover them by choosing a scale
from the printed value. The next remediation must improve view boundary
assignment (closed frames or verified local regions), not weaken the scale gate.
The Phase 19 report and CHANGELOG wording should be corrected accordingly.

### 2.2 The 8 provisional false negatives

The 8 provisional labels marked `correct` remain false negatives under the
current engine. The review pack includes all 8, including the 2000 value whose
crop shows a 1000 + 1000 chain with a 2000 total and clear extension geometry.
These are **provisional software-review labels**, not engineer decisions. No
engine change was made to force them back to supported.

### 2.3 The four decisive held-out labels

| Case | Printed | Phase 19 status | Provisional decision | Outcome |
|---|---:|---|---|---|
| 005 | 25 | refused | valid dimension at 1:10 | FN |
| 006 | 2000 | ambiguous | valid 2000 chain at 1:20 | FN |
| 021 | 200 | observed | callout balloon, not a linear dimension | TN |
| 026 | 500 | supported (S2) | valid 500 plan dimension | TP |

The held-out sample is stratified and non-prevalence; these four labels are not
an accuracy estimate.

### 2.4 Genuine local-detail note bindings

Four distinct printed cast-element notes are bound to supported geometry:

- `Steypt súla 500x500mm`
- `Steypt súla 1000x300mm`
- `Steypt súla 1000x1000mm`
- `Steypt veggsúla 300x230mm`

Phase 20 additionally exposes three explicit type-level notes that were **not**
note-bound in Phase 19: `Steypt veggsúla 300x300mm` (section S4),
`Steypt veggsúla 300x150mm` (section S5), and the 1000x1000 note at S1-2. These
are printed-note context only; they are not new dimension annotations.

### 2.5 Multi-scale boundaries and S2

- The 43 demotions are the multi-scale boundary evidence set.
- Four authentic S2 occurrences and their eight chain rows remain; the six
  pairwise comparisons and all 330 accepted comparison records are unchanged.
- The S2 review crops show the S2 mark, leader, closed 500x500 dashed footprint
  and both 500 dimensions.

---

## 3. Phase 2/3 — discipline-neutral reference model and view linking

### 3.1 Model

`bim_engine/view_references.py` is a deterministic projection over existing
evidence. It adds no parallel source of truth and no schema migration.

Represented identities:

- run/project namespace;
- drawing identifier, normalized identifier and revision;
- page UID;
- view key, heading, scope kind, scale status, applicable scales and region;
- printed reference id, raw/normalized drawing identifier, printed callout label
  and marker kind;
- source view and assignment basis;
- target drawing/page resolution status and candidates;
- target view resolution status and candidates;
- target type-level subject observation: element type, printed note, properties,
  units, unit status, identity scope and evidence bbox;
- relationship type, basis, admission/refusal reason and missing evidence;
- reciprocal view/page reference flags.

Namespaced identity:

```
run:<run>/drawing:<normalized-or-page>/rev:<revision-or-unknown>
    /page:<page_uid>/view:<view_key>
```

Equal labels in unrelated drawings, revisions, pages or views cannot collide.

### 3.2 Admission gates (kept separate)

A view-to-view relationship is admitted only when:

1. the printed drawing identifier resolves to exactly one target page;
2. the source callout is grounded to a view (page-scope, containing closed frame,
   or a uniquely nearest declaration anchor with a clear margin);
3. the printed callout label equals the **complete** target view heading label,
   with only an optional generic view-kind suffix (`SNIÐ`, `SECTION`, …);
4. the target view is not the source view.

Dotted (`1.2`) and hyphenated (`S1-2`) labels are never split. A generic word
(`ELEVATION`) is not an identity. A cross-reference-list mention is not a
printed view label. Scale, dimension values, proximity and "the only view on the
page" are never fallbacks.

A view reference is **not** element identity. A property comparison has a
separate gate: matched subject signature, independently supported source
property, explicit equal revisions, type-level scope, explicit identical units.
Even when that gate passes, Phase 20 writes **no** comparison record.

### 3.3 Persistence

`reconcile.py` writes `drawing_view` nodes and `view_references_view` edges in
one transaction. The edge type is outside `RELATIONSHIP_EDGE_TYPES`, so the
page-level comparison scheduler cannot consume it. No schema change: schema v13.

---

## 4. Actual SLN21 references

Examples verified in the crop pack:

| Source | Printed callout | Target drawing/view | Evidence |
|---|---|---|---|
| Plan B41 | `S4` | ZZ-020 section `S4` | Balloon and full drawing number; target heading `S4`, note `Steypt veggsúla 300x300mm`, scale 1:20 |
| Plan B41 | `7` | 00-005 section `7 SNIÐ` | Unique heading label |
| Plan A43 | `25` | 10-001 section `25` | Unique heading label |
| Detail 00-001 | `2` | ZZ-001 section `2 SNIÐ` | Section callout; reciprocal page reference back to the source |
| S1-006 | `3` | Same sheet section `3 SNIÐ` | Intra-page section reference |
| Plan B41 | `S4` | ZZ-020 | Reciprocal page reference: ZZ-020 S4 balloon points back to B41 |

The S4 example is the clearest navigation gain: a reviewer starts at the plan
balloon and lands on the exact target section with the explicit type note,
instead of manually finding the target sheet and section.

---

## 5. Measured reference results (116 PDFs)

Run: Phase 19 `run-20261018-175235-8e25314f`, schema v13.

| Measure | Value |
|---|---:|
| References evaluated | 970 |
| Printed callout references | 608 |
| Target drawing page resolved (all reference types) | 889 |
| Source view grounded | 772 |
| **View links admitted** | **222** |
| Distinct source views | 49 |
| Distinct target views | 147 |
| Distinct target drawings | 37 |
| Distinct view pairs | 219 |
| View links with reciprocal view reference | 4 |
| View links with reciprocal page reference | 158 |
| Ambiguous target drawings | 12 |
| Ambiguous target views | 0 |
| Refused source view (ambiguous anchor) | 91 |
| Self references | 21 |
| Unresolved (includes 362 non-callout body references) | 624 |
| Admitted links with target type-level context | 3 |
| Distinct target type-level subjects | 3 |
| Distinct target type-level properties | 6 |
| Property comparisons eligible | 0 |
| Property comparisons written | 0 |

Correctly resolved examples and rejected/ambiguous cases are preserved with
their candidates and reasons. No target view was guessed from a numeric value or
from being the only view on the page.

The 222 admitted links were not all individually visually reviewed. A
purposeful sample of 3 (plan B41 S4 → ZZ-020 S4, detail 00-001 2 → ZZ-001 2,
and intra-page S1-006 3 → 3 SNIÐ) was visually consistent with the printed
evidence. This is **not** a statistical false-positive estimate.

---

## 6. Phase 4/6 — engineering subject and property result

### What was linked

For the S4 target view, the system links:

```
plan B41
  -> printed balloon S4 + target drawing ZZ-020
  -> target view S4
  -> printed type-level note "Steypt veggsúla 300x300mm" (1:20)
  -> cross-section width 300 mm, depth 300 mm (explicit printed note)
```

S5 similarly links `Steypt veggsúla 300x150mm`; S1-2 links the 1000x1000 note.

### What was not admitted

- The source plan callout is a **view/section reference**, not an instance mark
  for a specific physical column.
- The source view does not independently identify an engineering subject or
  property at the callout location.
- Therefore no cross-drawing property comparison is admitted.
- The target note is **type-level local-detail context**, not proof that the
  plan feature is the same physical object.
- No comparison record, finding or design-defect label was created.

### Actionable engineering questions (distinct, unresolved)

1. Does plan marker S4 denote the 300x300 wall-column type in section S4, and is
   that type used consistently on the other plan sheets that repeat S4?
2. Are the 43 scale-contested annotations genuine dimensions (and at which
   declared scale), or are some of them rebar-spacing/callout graphics?
3. Can the 12 truncated callout drawing identifiers be resolved from a sheet
   index without guessing between the preserved candidates?
4. For the three type-level notes, is there an independent schedule or type mark
   that promotes the type-level reading to a verifiable plan-to-section
   comparison?

None of these is a confirmed design defect.

---

## 7. Phase 7 — controlled baseline comparison

Acceptance proof on a disposable copy of the Phase 19 DB (original untouched):

| Measure | Before | After |
|---|---:|---:|
| `visual_comparisons` rows | 330 | 330 |
| Comparison row digest | — | identical |
| Page-level relationship edges | 2240 | 2240 |
| Page-level edge semantics (type, node keys, basis, key, confidence, reference) | — | identical |
| View-level edges | 0 | 222 |
| View nodes | 0 | 186 |
| Total edges | 2240 | 2462 |
| Graph signature | — | changed by view edges, deterministic |
| Second reconcile | — | identical signature; 330 rows identical |

The graph signature/digest necessarily changes because the view graph is now
persisted. The page-level comparison semantics and all 330 accepted records are
unchanged.

Runtime on the real DB:

- projection without target-note provider: **0.40–0.44 s**;
- full reconcile (including 222 view edges): **0.92–0.93 s**;
- DEV bridge command (source Python): **0.79 s**, 222 links, 2.1 MB JSON;
- installed frozen DEV bridge: **2.76 s** including process startup;
- full Python suite: **1801 passed, 6 skipped**;
- Rust: **143 passed, 1 ignored**, plus 3 integration tests passed;
- frontend: typecheck clean; layout contract **78/78**.

Reviewer navigation time was **not measured**. A defined future task is: from a
plan callout label and target drawing number, locate the target view and the
type note manually vs via the inspector, measured on 10 cases by an independent
reviewer. Do not claim review-time savings until that task is timed.

---

## 8. Phase 8 — DeepSeek 1017 readiness

- API identifier preserved: `deepseek-flash`.
- Proposed human label remains `DeepSeek V4.1 Flash 1017`; **provider
  compatibility with the current deployment was not verified** because no live
  call was authorized.
- Offline bounded tasks (3 real cases, outside Git):
  `...\phase20-view-references-20261018\deepseek-1017-offline-tasks.json`
  - B41 marker 2, target drawing candidate set of 3;
  - B44 marker 3, target drawing candidate set of 7;
  - B41 marker 7, resolved target view 7, no type-level subject.
- Each task carries source-localized context (page UID, evidence bbox, view
  heading, crop rule), supplied candidate pages/views, structured answer shape,
  and `live_dispatch_authorized=false`.
- `validate_reference_proposal` requires an exact supplied (page, view) pair,
  known cited source fields, and rejects any comparison/finding/identity claim.
  Acceptance is still only a review hypothesis, never an admitted relationship.
- No model call, no increased AI usage, no new provider ledger entry.

---

## 9. Phase 5 — acquisition specification for the next corpora

No MEP/architectural/electrical comparisons were implemented against the
structural-only corpus. For the next authentic test collection, acquire:

1. **Architectural** — floor plans, room/door schedules, wall/ceiling details,
   section/elevation callouts, revision clouds; pairs where a plan marker points
   to a detail with a printed room/door type.
2. **Plumbing/drainage** — plans, riser diagrams, fixture schedules, pipe-size
   notes, pump/equipment details; explicit plan-to-riser and plan-to-schedule
   references.
3. **HVAC** — duct/equipment plans, ventilation schedules, equipment details,
   system diagrams; explicit equipment tag on plan and matching tag/size in the
   schedule.
4. **Electrical** — lighting/power plans, panel schedules, single-line diagrams,
   circuit/equipment tags; explicit panel/circuit references.
5. **Cross-discipline coordination set** — at least one real project where a
   structural, architectural and MEP drawing reference the same space/system.
6. For each set: original PDFs, revision/issue identity, calibrated printed
   scales, page/view labels, and at least 20 independently checkable
   source→target relationships with known answers.

Do not claim discipline-level accuracy before these are tested.

---

## 10. Phase 9 — review, tests and DEV qualification

### Independent adversarial review

A separate software-review pass found two blocking defects before commit:

- **B1** — token-intersection label matching could admit `1 → 1.2 SNIÐ`,
  `S1 → S1 2 SNIÐ`, or a reference-list mention as a target view.
- **B2** — the property gate checked support globally rather than on the matched
  subject pair, so an unrelated supported subject could rescue a note-only pair.

Both were fixed and re-reviewed. The re-review confirmed B1/B2 fixed, no new
blocking regression, and reproduced the acceptance proof (330 comparison rows
identical, 2240 page edges semantically identical, 222 view edges, idempotent
signature). This is an independent software review, **not** qualified-engineer
certification.

### Tests

- `bim_review_engine/tests/test_view_references.py` (21 tests) — label matching,
  ambiguity/refusal, source assignment, property gate, persistence, structural
  note association.
- `test_dimension_interpretation.py` — offline reference task and proposal
  validator.
- Full Python suite: **1801 passed, 6 skipped**.
- Rust: **143 passed, 1 ignored** + 3 integration tests.
- Frontend typecheck and **78/78** layout checks, including the DEV inspector
  contract and production gate.
- Packaging guards: workspace paths, release publication, qualification channel,
  toolchain — all passed.
- `test_phase116_rehearsal.py` still reports 45 page-level edges and 0 view
  edges; `page_relationship_edges` and `view_reference_edges` are now explicit.

### DEV qualification artifact

- Qualification ID: `phase20-view-refs-r1`
- Source commit: `374ea3d5d45f2010479a6562cadda44ef305f4c8`
- `source_dirty=false` in the manifest
- Installer SHA-256:
  `1D13F4046ED81BB24DDEBC5CE5F29FA5AC4C63C854678F1E86B288124D527400`
- Engine SHA-256:
  `D4467CDC47EF91F745D9FDD45C51FBF1336818BDCA65045449FD74833CD48D63`
- Installed DEV `TeikningayfirferdDEV.exe` and `engine\bim_bridge.exe` hashes
  match the manifest.
- Installed DEV GUI launches and displays its project list. The installed DEV
  data root contains no schema-v13 project, so the new inspector card was **not
  visually exercised** in the installed GUI. The installed frozen bridge command
  **was** exercised on the disposable Phase 19 DB: 222 links, 4 groups,
  `available=true`.
- MAIN 0.6.16 and all production project DBs were not modified.

---

## 11. Limitations

- No qualified-engineer labels; all labels are machine or provisional software
  review.
- Only 3 target type-level subjects/6 properties; no instance identity and no
  admitted comparison.
- 222 admitted view links, 6 visually sampled; no statistical accuracy estimate.
- View segmentation still treats some callout bubbles as view headings. The
  unique-label gate and reciprocal flags reduce risk, but a callout bubble can
  be the only printed label for a real detail.
- 43 demotions remain scale-authority conflicts; the Phase 19 "correctly
  demoted" claim is withdrawn in this report.
- Installed GUI inspector visual acceptance not performed (no v13 project in
  the installed DEV data root).
- DeepSeek provider compatibility not verified; no live dispatch.
- No MEP/electrical/architectural corpus tested.
- Human review-time improvement not measured.
- Graph signature/digest changes because view edges are persisted; this is
  expected and deterministic.

---

## 12. Next high-value milestone

**Resolve scale authority at multi-scale view boundaries and obtain an
independent qualified-engineer label set for the 43 contested annotations and
the 8 provisional false negatives, then use those corrected local properties to
attempt one type-level plan-to-section comparison.** Do not widen to MEP until
this structural evidence chain is independently labelled and the view-boundary
defect is fixed by better view segmentation, not by weakening scale checks.
