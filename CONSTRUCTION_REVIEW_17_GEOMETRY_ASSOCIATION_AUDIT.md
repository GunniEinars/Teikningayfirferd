# CONSTRUCTION REVIEW-17 — GEOMETRY ASSOCIATION AUDIT

Date: 2026-11-09
Evidence source: the preserved CR16 WCU database
`C:\Users\goe\AppData\Local\Temp\kilo\cr16_wcu_after\...\bim_review.sqlite3`
(read-only; the evaluation for CR17 used a disposable copy).

## 1. Exact meaning of the CR16 figures

The 1,073 rows are **dimension-annotation rows**, i.e. one printed value plus
whatever native evidence was found. Their status split is:

| Status | Count |
|---|---:|
| observed | 346 |
| ambiguous | 331 |
| supported | 244 |
| refused | 151 |
| partial | 1 |
| **total** | **1,073** |

The 244 `supported` rows are **not** 244 understood objects. Cross-tabulating the
persisted magnitude stage (A–G) with the persisted closed-footprint association
status gives the exact composition:

| Closed footprint | Magnitude stage | Count |
|---|---|---:|
| none | D (measured geometric span) | 178 |
| none | C (view/scale + line, span not established) | 16 |
| ambiguous (multiple footprints) | D | 10 |
| ambiguous | C | 1 |
| associated (one closed footprint) | D | 38 |
| associated | E (printed-mark subject) | 1 |
| **total** | | **244** |

So:

- **194 rows have no closed footprint** (178 D + 16 C).
- **11 rows have an ambiguous footprint** (10 D + 1 C).
- **39 rows have exactly one closed footprint association** (38 D + 1 E). This is
  the "39 geometric associations".
- **All 244 rows have `comparison_eligible = 0`.** None is a comparison.
- 0 completed comparisons and 3 documentary findings (R-D1, R-E1, R-E2) are
  reproduced exactly.

The 194 no-footprint rows are the real binding gap: CR16 established the
measurement (line, terminations, scale, unit) but not a subject for them. The
CR17 feature-span subject targets exactly those rows.

## 2. What was independently wrong or weak in the baseline

The baseline's 39 associations are a **closed-rectangle** subject model. A
dimension between two parallel faces, a wall/opening width, a clear distance, a
member depth or an elevation band is not a closed footprint and received no
subject. This is not a parsing fault; it is a subject-model limitation.

The "line was chosen because it matches the printed value" risk is real and was
tested directly (section 4). CR17 does not change the pre-existing candidate-line
selection; it adds an **independent** geometric check that the two measured
boundaries coincide with real native lines. The printed value still selects the
line before that check, and this is recorded as a limitation, not hidden.

## 3. Manual source audit

Stratified sample of the new feature-span evidence on the real WCU set:

- **12 rendered source crops inspected** (10 admitted, 2 withheld), covering both
  orientations, multiple pages, multiple scales, short and long dimensions, a
  bolt-stagger spacing, a window width, a terrace width, a room height, a beam
  depth and an accessibility clearance. Overlays marked the dimension line (red),
  the two reconstructed feature runs (green) and the measured boundaries (blue).
- In every inspected admitted case, the two green feature runs followed real
  drawn lines at the measured boundaries. No wrong-feature association was
  observed.
- The withheld cases visibly had a real feature but were conservatively refused
  because the collinear evidence was split or competing.

This is a **12-crop visual sample**, not a population-wide precision estimate.
The programmatic audit below covers all 204 candidate rows.

## 4. Programmatic audit of all 204 feature-span candidates

- 132 admitted, 72 withheld (explicit reason on every withheld row).
- Admitted boundary-to-feature coordinate offset: **max 0.00017 pt** (all
  effectively exact; tolerance is 1.0 pt).
- Feature run length: min 20.16 pt, median 138.2 pt, max 2,416.8 pt.
- 4 of 264 admitted endpoints are short (20–25 pt); 69 of 264 are a single native
  stroke; 264/264 are solid. No admitted row has a scale error above the 2 %
  admission tolerance; all are `status = supported`.
- 0 admitted row wrote a comparison or a finding.

Withheld reasons (feature class only; the 1 grid candidate is separate):

| Reason | Count |
|---|---:|
| both boundaries lack a unique native feature line | 25 |
| boundary has no feature line (left / right) | 11 + 11 |
| boundary has competing feature lines (left / right) | 10 + 10 |
| feature lines found but stage D not qualified | 5 |
| **total** | **72** |

## 5. Adversarial geometry tests (production path)

All are synthetic PDFs driven through the real extract → index path; see
`tests/test_construction_review_17_feature_span.py`.

1. **Two equal-length unrelated objects / value-vs-feature:** two dimensions share
   a left boundary and a third nearby feature line; values 1000 and 1300. Each
   dimension binds its **own** measured boundaries; the value never moves a
   binding. Pass.
2. **Correct subject with a different printed length:** the identity is unchanged
   when the same feature pair is measured with two scale-agreeing values (1000 and
   1005). Pass.
3. **Similar nearby parallel lines:** a second collinear run at one boundary is
   refused as `competing`, not resolved by proximity. Pass.
4. **Missing terminator/feature:** ticks only → withheld, no subject. Pass.
5. **Vertical dimension:** the symmetric case is admitted (this exposed and fixed
   a real distance-to-line bug where a run spanning the line was scored as its
   endpoint gap). Pass.
6. **Closed footprint:** a closed rectangle keeps its footprint subject and is
   **not** re-described as a feature span. Pass.
7. **Imperial feature span:** `3'-6"` at 1:24 is admitted with
   `explicit_imperial_value_notation`. Pass.
8. **Rotation, multi-scale, raster-only:** the feature reconstruction operates in
   the stored coordinate frame and is skipped when no native geometry exists;
   the existing view/scale and OCR gates are untouched.

Not every CR17 required adversarial case is a *new* dimension-geometry case
(duplicate compiled drawings, wrong project/revision, source-generation change are
covered by the existing CR3B/CR4/CR9/CR10 rules and by the full regression).
Those include the repository's existing covered cases, not a new claim by this
slice.

## 6. Failure boundaries recorded (not hidden)

- A feature line may be a leader line or a short collinear segment rather than an
  object edge. The subject claims only "the measured boundary coincides with a
  native line"; it does **not** assert an element class. This is deliberate.
- When the true feature is a long dashed line split by the dimension apparatus,
  the reconstruction can split it into competing runs and refuse. 72 candidates
  were withheld; 25 because both boundaries lacked a unique line.
- The printed value still influences which candidate dimension line is selected
  upstream. The feature check is independent **given** the selected line.
- The 194-row gap is not fully closed: 132 of the 188 no-footprint stage-D rows
  and 0 of the 17 stage-C rows got an admitted feature subject.
