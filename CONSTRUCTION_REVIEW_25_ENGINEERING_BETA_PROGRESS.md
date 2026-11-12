# CONSTRUCTION REVIEW-25 — Engineering BETA Progress

Status: source only, uncommitted, unreleased, not independently reviewed.
This matrix records what the current source actually does, not what an extracted
dimension might suggest.

## Discipline matrix

| Discipline | Current source evidence interpreted | Qualifiable subjects | Completed real checks | Link support | Main limitation | What the end user sees |
|---|---|---|---|---|---|---|
| Architecture (plans/elevations/sections) | native text/vector, views, scales, printed marks, title blocks, references, door/window schedules, opening dimensions | printed element marks, view-scoped openings, general annotation subjects, feature spans, property declarations | opening-schedule defined/undefined (R-J3), same-basis opening-property checks (R-J4), type-level dimension equality, grid spans | printed callouts/view references, section/detail context, shared-section pairs | no subject-local cross-view binding for most architectural details; 2D raster-only sheets unsupported | advisory type-level comparisons, documentary inquiries, explicit coverage limits |
| Structures | native dimensions/terminations, scale, tagged chains, foundation type views, pads, profiles, levels, concrete cover | `TYPELEVEL:<mark>`, feature spans, foundation types, member profiles, explicit levels/cover | R-J1 chain arithmetic, R-J2 foundation type consistency, R-I1 duplicate-extent, same-basis opening-property, type-level dimension equality | printed callouts, shared section/detail context, cross-revision (CORE 3B), CR24 subject-local cross-drawing (now narrow) | subject identity is the bottleneck; no physical-instance identity; few real cross-drawing callouts | equal/different type-level claims, chain/foundation checks, inquiries with source evidence |
| Foundations | foundation type views, `Undirstöður U1–U9` notes, pad footprints, plan dimensions | foundation type and type-level occurrence | R-J2 type occurrence vs type definition (34/34 consistent on the 116-sheet set) | printed mark + geometry, same project series | not present in every collection; U1/U4/U5/U10 and ambiguous cases refuse | type consistency coverage, explicit refusals |
| Civil/site | general native dimensions, grid axes, view scales, references | generic feature spans, grid spans; no site-element semantic database | grid span classification, generic dimension equality | grid correspondence, shared-section context | no site-specific subjects (levels, falls, road geometry) | truthful “not applicable/insufficient evidence”, not an invented check |
| Plumbing/heating | native geometry on some sheets; OCR-only on many; title blocks; references | documentary drawing references, OCR documentary candidates; opening/schedule only when present | R-D1/R-D2 documentary inquiries, R-J3/R-J4 where applicable | printed references, OCR qualification | most plumbing sheets are raster/no native geometry; no pipe-size/route semantic checks | documentary references and explicit raster limitations |
| HVAC | mixed native/raster; title blocks; references; some model-derived benchmarks | documentary references; no duct/equipment semantic subjects | R-D1/R-D2 only where printed references exist | printed references | no duct sizing/route or equipment schedule comparison | needs-review documentary references, not engineering verification |
| Electrical | mostly raster in the available real sets; title blocks/references where native | documentary references only | R-D1/R-D2 where applicable | printed references | no cable/panel/load subjects or independent properties | explicit unsupported/insufficient evidence |
| Fire protection | little/no preserved native source | none in the preserved real sets | none | none admitted | no fire-specific subjects, rules or source evidence | explicit unsupported/limitation, not “clean” |

## What is genuinely completed

- 44-sheet structural reference: 18 current type-level/grid comparisons, 10
  distinct claims, 4 findings, truthful partial coverage.
- WCU imperial: 244 supported scale-corroborated dimensions, 0 comparisons, 3
  documentary findings (subject/correspondence bottleneck).
- Icelandic mixed: 43 supported dimensions, 0 comparisons, 1 documentary
  finding.
- 116-sheet structural: R-J1/R-J2 and project-property checks complete where the
  evidence exists.
- 25-file/75-page architectural: R-J3 128/128 defined, R-J4 2 same-basis claims
  (the 20 mm fabrication/hole difference is a refusal, not a defect).
- CR25 subject-local controlled scenes: the only new admission is a real
  view-bound callout pair; page notes are refused.

## What is not completed

- Physical-instance coordination between disciplines.
- Cross-discipline correspondence with independently printed subject-local
  evidence (the benchmark gate is open; no professional set acquired).
- Raster line/termination and scale recovery.
- Site/civil, HVAC, electrical and fire-protection semantic subjects/rules.
- Any claim that zero findings means a clean engineering review.

## Highest-value next reusable capability

**Subject-local cross-view/cross-drawing binding for one additional real
evidence class** is the next bottleneck. The CR25 result shows the reference and
comparator are not the problem; the missing layer is an independently printed
local subject anchor that resolves to a specific view/subject on both sides.
The most reusable candidate is a bounded, deterministic printed detail/section
callout + subject anchor for a second real family, not a new universal element
database and not raster CV. The exact source package required is recorded in
`CONSTRUCTION_REVIEW_25_REAL_SOURCE_AND_BENCHMARK.md` (professional PDFs with a
subject-local printed relationship and independent properties).
