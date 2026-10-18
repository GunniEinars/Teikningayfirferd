# PHASE 19 — VIEW-LOCAL DRAWING CONTEXT, SCALE AUTHORITY AND UNIT SEMANTICS

Date: 2026-10-18
Branch: `feat/element-bound-column-dimensions`
Starting source commit: `f1c5aa5a1b787284a164b7f9e39f8c6445b1df30`
Implementation/build source commit: `d5432e110ef5bbd6d1ead5ddc8db73eaf4be91de`
Final report commit: the commit containing this file (`git log -1`)

This report distinguishes **PROVEN** (observed in code/runtime/tests),
**IMPLEMENTED** (production change), **VERIFIED** (path actually exercised),
**NOT VERIFIED** (requires another environment, reviewer or dataset) and
**LIMITATIONS** (known boundaries).

---

## 1. What changed

The previous general printed-dimension layer treated every standalone `1:N`
token on a page as applicable to every printed value on that page. A value in a
1:10 detail could therefore be validated against a 1:50 plan declaration
elsewhere on the same sheet.

Phase 19 adds:

- `bim_engine/drawing_views.py` — conservative view/declaration evidence.
- Schema v13 (additive) — `drawing_views` table and annotation columns for view,
  scale authority, unit status, annotation kind and property status.
- View-local scale resolution:
  - one declaration → page scope;
  - several declarations → the printed value and measured span must agree with
    exactly one local declaration;
  - otherwise the row remains `ambiguous`/`unknown` and scale-dependent
    validation is refused;
  - all alternatives, distances and candidate views are preserved.
- Explicit / inferred / unresolved unit states. A bare scaled linear dimension is
  `inferred_construction_mm_convention`, never presented as explicit.
- `bim_engine/structural_notes.py` — structural cast-element note semantics moved
  out of the common geometry layer.
- A bounded per-plan envelope projection in `specialist_planning.py`.
- DEV inspector fields and a reviewer reference-set workflow.
- Build-script robustness for Windows PowerShell 5 native stderr.

The common geometry layer still emits only geometric evidence. It does not
assert that a dimensioned rectangle is a structural member.

---

## 2. Phase 1 — installed verification of the previous candidate

The existing phase-18 qualification artifact was hash-verified and installed
side-by-side with a fresh disposable data root. The actual installed DEV GUI was
driven over the WebView2 CDP endpoint.

**VERIFIED in the installed phase-18 GUI:**

- 330 / 330 comparison rows displayed.
- Dimension annotation inspector: 3,200 rows, 2,622 supported, 123 ambiguous,
  179 refused, 273 observed, 3 partial; 432 associations (418 geometric + 14
  printed-note); 8 S2 provenance links.
- Printed value, source PDF identity, line/boundaries, scale, unit, exact reason
  and focused PDF region.
- A rendered PDF canvas (308 × 218 CSS px) with non-transparent source content.
- DEV inspection available; production 0.6.16 files and data were not modified.

Evidence kept outside Git:
`C:\Users\goe\AppData\Local\Temp\kilo\phase19-gui\` (screenshots
`results.png`, `comparisons-330.png`, `comparison-detail.png`,
`s2-annotation-detail.png`).

---

## 3. The multi-scale page analysis

**Measured raw text tokens on the 116-page SLN21 structural set:**

- 115 pages contain more than one standalone `1:N` text token.
- 9 pages contain more than one **distinct denominator** (the other pages repeat
  the same denominator in different blocks/legends).
- Examples: `2-ZZ-001` has 1:5, 1:10 and 1:50 views plus a 1:5/1:10/1:50 scale
  bar and a title-block scale; `3-S1-010` has 1:10 details, 1:20 sections and a
  1:20 scale bar; `1-00-A41` has one plan 1:50, a title-block 1:500 and a bottom
  scale bar.

The earlier “48 pages” claim is not the raw-token count. Under this phase's
conservative grouping, **52 pages have more than one grounded view**. The
difference is definitional: repeated identical tokens, title-block tokens and
scale-bar legends are not independent view declarations. This is a documentation
conflict, resolved in favour of the measured source state.

**PROVEN:** 450 grounded views on 116 pages (386 view-scope, 64 page-scope; 320
detail, 73 plan, 57 general). 449 views have an explicit single scale; one page
has no declaration and stays unresolved.

---

## 4. View segmentation results

`drawing_views` stores, per view:

- page identity and view index/key;
- candidate heading/title and heading bbox;
- printed scale declaration bbox and text;
- a region in original PDF coordinates, with `region_basis` one of
  `closed_frame`, `declaration_anchor`, `page_scope_*`, `identity_scale_page_scope`;
- applicable scales and scale status;
- detail/section/plan kind and candidate references;
- confidence and detection version;
- excluded title-block / scale-bar declarations (audit evidence).

No view boundary is invented. A real closed frame is used only when the PDF
contains one; otherwise the stored region is the printed declaration anchor and
is labelled as such. An annotation whose view cannot be grounded remains
`unknown`.

**Known boundary:** heading detection still accepts a nearby printed text span as
a candidate heading; a numeric detail marker can appear in the heading string.
This affects view provenance labels, not the scale-agreement test. It is recorded
as a limitation, not hidden.

---

## 5. Correct versus ambiguous scale assignments

Final persisted assignment counts (3,269 rows):

| Assignment | Rows |
|---|---:|
| unique local declaration | 2,502 |
| printed value/span agreement among several local declarations | 191 |
| page declaration | 453 |
| locally ambiguous (no unique agreement) | 23 |
| view unknown | 100 |

Scale authority: 453 page declarations, 2,502 view declarations, 191
view declarations resolved by printed-value/span agreement, 23 ambiguous, 100
unresolved.

**Ambiguity is a refusal, not a guess.** A row with `view_scale_status !=
explicit` has no applicable scale and cannot become `supported` through scale
agreement. The only path from several local declarations to an explicit view is
a unique printed-value/span agreement; all alternatives are retained.

Final declared-scale distribution: 1:5 = 33, 1:10 = 1,526, 1:20 = 942,
1:50 = 450, unresolved = 318.

---

## 6. Units and dimension semantics

| Unit state | Rows |
|---|---:|
| explicit note notation (`Steypt … mm`) | 14 |
| inferred construction-millimetre convention | 2,937 |
| unresolved | 318 |

- `printed_unit` is populated only for explicit note/page declarations. It is
  **null** for inferred and unresolved rows.
- A component note such as `Þvermál stangar í mm.` or `Mál súlu í mm.` is not a
  page-level unit declaration.
- No page-level explicit “all dimensions in mm” declaration was found in the
  116-page structural set.
- `annotation_kind` = `linear_dimension` for 2,996 line-supported rows and
  `unclassified_numeric_annotation` for 273 observed values.
- Diameter/radius/level/slope/spacing/component-size notation is classified as
  form only. A printed 500 is not promoted to a beam width, slab thickness or
  pipe diameter.

---

## 7. Source-grounded reference set

Generated outside Git under
`C:\Users\goe\TeikningayfirferdAcceptance\phase19-view-local-20261018\reference-set\`.

- 80 deterministic stratified cases, nine categories: supported single-view (10),
  supported multi-view (10), ambiguous geometry (10), ambiguous scale (4),
  note-bound (9), observed (10), refused (10), S2-linked (8), unknown view (9).
- Each case has a real annotation crop and a view-declaration/context crop.
- `review.html` provides confirm/correct/reject/unsure, a source-validity field,
  correction fields, notes, local-storage persistence and JSON export.
- 25% of cases are flagged held out.

**Provisional developer review (not a qualified engineer):** 22 decisive labels
from visual source checks — 10 true positives, 0 false positives, 8 false
negatives, 4 true negatives. Precision 1.0, recall 0.556 **on this deliberately
non-prevalence labelled subset only**. Held-out: 4 decisive labels (1 TP, 2 FN,
1 TN), too small to report as a subset metric.

The eight false negatives are mostly small or densely packed dimensions (20, 25,
200, 1500, 2000) where the deterministic termination/line evidence was refused.
They are questions for an engineer, not confirmed engine errors. No engineer
approval is claimed.

---

## 8. Correct and incorrect associations

- 432 geometric associations (Stage C) and 14 printed-note bindings (Stage D):
  446 associated rows total.
- 19 geometric associations remain explicitly `ambiguous_geometry`.
- 14 note bindings: 4 × `Steypt súla 1000x1000mm`, 4 ×
  `Steypt súla 1000x300mm`, 4 × `Steypt súla 500x500mm`, 2 ×
  `Steypt veggsúla 300x230mm`.
- 8 annotations retain S2 provenance links; no new comparison is admitted.
- Property status: 432 geometric-extent-only, 14 type-level note bindings, 19
  ambiguous geometry, 2,804 none.

Note binding uses the same view when available. Where the note's nearest anchor
differs, it is admitted only when both axes and the note share one explicit
denominator and the closed footprint, boundary alignment, note-above-footprint
and note-distance checks pass; the weaker basis is recorded as
`same_scale_geometric`, not disguised as same-view.

---

## 9. Changes to the previous 2,622 supported annotations

Key-matched against the v12 baseline (3,200 → 3,269 rows):

- 2,577 supported → supported;
- 43 supported → ambiguous (the local declaration contradicted the old
  page-global scale, or the geometry did not meet the local evidence bar);
- 2 title-strip values dropped (they were not drawing dimensions);
- 71 lower-row annotations added (67 supported, 4 otherwise);
- 73 rows changed scale evidence: 36 changed to another explicit denominator and
  37 became unresolved (17 from 1:10, 10 from 1:20, 4 from 1:5, 6 from 1:50).

No promotion from ambiguous/refused to supported occurred through a weakened
gate. The 43 demotions are the intended quality correction; the 2,622 count was
not preserved as a target.

---

## 10. Effect on the 330 comparisons

**VERIFIED:** `visual_comparisons` contains 330 rows both before and after, and
the full row content is byte-identical (SHA-256 comparison of all columns).
`dimension_chains` (8) and `dimension_candidates` (148) keep identical keys and
semantic values; only their per-page re-derivation timestamps differ.

No non-S2 cross-drawing comparison was admitted. No source discrepancy was
manufactured.

---

## 11. Performance and cache decision

Measured on the same 116-page indexed run with 151 planner questions:

| Metric | Before | After |
|---|---:|---:|
| `plan_specialist_work` | 25.4 s | 0.67 s |
| cProfile plan | 58.4 s | 1.43 s |
| `_drawing_envelopes` calls | 17,632 | 232 |
| `stable_hash` calls | ~3.8 M | ~53 k |

The cache is a per-plan projection grouped by `page_uid` from one canonical
`envelope_list()`; the uncached fallback remains for external callers. The
planner fingerprint was identical with and without the projection on the real
run, and `tests/test_planning_envelope_cache.py` checks both the call bound and
cached-vs-uncached identity. No global or stateful cache was introduced; run,
checkpoint, resume and deduplication behaviour are unchanged.

The user-reported 8,236 recomputations is lower than this profile's 17,632; the
difference is the current question count/plan shape. Both are evidence of the
same repeated-projection defect.

---

## 12. Discipline-neutral architecture

- Common layer: page/view identity, printed annotation, vector geometry,
  measurement/unit status, source-element candidate, property candidate,
  relationship/evidence uncertainty and comparison eligibility.
- `structural_notes.py` owns the only current domain semantics:
  `discipline = structural`, `specialization = cast_element_size_note`.
- The S2 mark/leader/dual-axis family remains a structural specialization and is
  supplied to the common layer as admitted chains; the common layer does not
  create S-mark semantics.
- No speculative plugin framework or new pipeline was added.

**LIMITATION:** the 116-PDF collection is structural only. It cannot validate
architectural, plumbing/drainage/heating, ventilation/mechanical or electrical
accuracy. Those capabilities must not be advertised as validated.

---

## 13. Future authentic corpus requirements

For each additional discipline, the minimum milestone corpus should contain:

- **Architecture:** plans, sections, enlarged details, schedules, mixed scales,
  wall/opening/level notation, dimensions with explicit unit declarations.
- **Plumbing/drainage/heating:** plan and riser diagrams, pipe diameter/slope
  notation, equipment schedules, invert levels, mixed pipe/duct symbols.
- **Ventilation/mechanical:** duct plans/sections, duct size and airflow
  notation, equipment schedules, access/clearance dimensions.
- **Electrical:** layouts, single-line diagrams, cable/tray schedules, equipment
  clearances, mixed symbol legends.
- Each set needs engineer-confirmed labels (including scale/view identity and
  unit declarations), a held-out subset and known non-comparable controls.

Mixed-discipline sheets must be allowed to keep `discipline` uncertain rather
than being forced into the structural specialization.

---

## 14. Independent review and corrections

A separate software-review pass was run against the working diff before commit.
Confirmed blockers and their fixes:

1. **v13 migration defaults fabricated classification/property.** Historical
   rows received `linear_dimension` / `geometric_extent_only`. Fixed to neutral
   `unknown` defaults; migration test updated.
2. **Ambiguous geometry received `geometric_extent_only`.** Fixed: only
   `association.status == "associated"` yields that status; ambiguous geometry
   is `ambiguous_geometry`.
3. **Inferred units were exposed as printed mm.** Fixed: `printed_unit` is null
   unless explicit; the offline interpretation task no longer hardcodes `mm` and
   now carries view/scale/unit/notation fields.
4. **Missing report and unpersisted excluded declarations.** This report was
   added; excluded title-block/scale-bar declarations are now persisted in each
   view's evidence.

Additional corrections: forced-ambiguity `scale_agreement=false`; pre-v13 bridge
defaults; `drawing_identity` inference; component-note unit overreach removed;
`sýla` spelling accepted; review HTML JSON escaped; reference tools select the
latest run, filter pages by run and confine source paths; evaluator passes the
drawing-identity scale and filters by run; cache test now proves cached-vs-uncached
identity.

**Not independently certified:** no qualified engineer reviewed the labels or the
view boundaries, and no second organization audited the release. The software
review is not engineering approval.

---

## 15. Regression tests

**VERIFIED (2026-10-18):**

- Python: `1778 passed, 6 skipped` (`python -m pytest tests -q`, 477 s).
- TypeScript: `npm run typecheck` clean.
- UI layout: `75/75 checks passed`, `LAYOUT CONTRACT: PASSED`.
- Rust: `143 passed, 0 failed, 1 ignored` plus 3 credential tests passed.
- Packaging: workspace paths, release publish, qualification and toolchain
  scripts all passed.

Installed-GUI acceptance is separate from these suites and was performed against
the packaged artifact.

---

## 16. Installed DEV acceptance (final artifact)

- Qualification id: `qual-phase19-20261018e`
- Source commit: `d5432e110ef5bbd6d1ead5ddc8db73eaf4be91de`
- `source_dirty: false`
- Installer SHA-256:
  `D30F927C5C2636432D8CD7AAC6407C758791910A86FD2843515D43E628934098`
- Engine SHA-256:
  `30339653A399A7CB4CC46B82BF8097DD11997CC0E14A5E3041584D7250F62C64`
- Main exe SHA-256:
  `ECC03BA70B9754FF7285484B35CE3266A860F1A8EE92AC3C9879432F5B2D0D91`

Installed side-by-side under `%LOCALAPPDATA%\Teikningayfirferð DEV`, with a fresh
disposable data root and the 116-page v13 database.

**VERIFIED in the installed GUI:**

- 330 / 330 comparisons (`Samanburðir teikningar`, 330 total, 330 equivalent).
- Dimension inspector: 3,269 evidence rows; 2,646 supported; 273 observed;
  168 ambiguous; 179 refused; 3 partial; 432 geometric associations; 14
  printed-note bindings; 450 views; 23 ambiguous scale; 318 unresolved units.
- The table and detail show view heading (`1 SNIÐ`), applicable scale (`1:20`),
  scale authority (`view_declaration`), unit (`mm · Eining gefin upp`), notation
  kind, property status (`type_level_note_binding`), source PDF identity and
  focused PDF region.
- Note binding shows `discipline = structural`,
  `specialization = cast_element_size_note`, `view_basis = same_scale_geometric`.
- Inspector reload leaves the counts unchanged.
- Production 0.6.16 executable timestamp and production data root were not
  modified.

Evidence: `C:\Users\goe\AppData\Local\Temp\kilo\phase19-gui-final\installed-view-evidence.png`.

---

## 17. Verdict

The view context and scale authority are now deterministic, auditable and
installed-GUI verified. The 330 comparisons are unchanged. The remaining
uncertainty is **engineering accuracy**: the reference labels are provisional,
the held-out set is small, and no qualified engineer has confirmed the eight
false negatives or the ambiguous view boundaries.

**VIEW CONTEXT IMPROVED — INDEPENDENT ENGINEERING ACCURACY STILL UNVERIFIED**

---

## 18. Exact next engineering-value opportunity

The highest-value next step is an **engineer-adjudicated held-out reference set**
for the 43 demoted and 8 provisional false-negative cases, focused on:

1. whether small chain dimensions (20/25) have real termination evidence that
   the current deterministic gate misses;
2. whether a plan dimension near a detail label can be assigned by a stronger
   geometric view-membership rule rather than the local declaration neighborhood;
3. explicit page-level unit declarations in the remaining drawing families;
4. the first authentic MEP/electrical/architectural corpus, with discipline kept
   uncertain until the source evidence establishes it.

Do not increase supported counts by weakening scale or termination evidence.
