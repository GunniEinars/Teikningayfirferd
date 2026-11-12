# CONSTRUCTION REVIEW-30 — scope, existing capability and workflow selection

**Status:** implemented in source, uncommitted, unreleased, not independently
reviewed. **Date:** 2026-11-11.

## 1. Current state inspected

The accumulated CR1–CR29 working tree is present in the authoritative repository
root. The historical HEAD does not represent it, so no reset, stash, stage,
commit, push, tag, package or install was performed. The immediate predecessor
recovery checkpoint `cr29r3-source-final-20261111T1100Z` verifies with **0
missing / 0 SHA-256 mismatch** across its 2,716 original entries, and its
reconciled manifest adds the four previously omitted nested evidence
`manifest.json` files (see `CONSTRUCTION_REVIEW_30_CR29_HARDENING.md`). A new
complete CR30 source checkpoint was created at
`C:\Users\goe\Build\_archive\teikningayfirferd\cr30-source-final-20261111T1315Z`
(2,866 files, complete `manifest.json`, 0 SHA-256 mismatches), recorded in
`snapshots/construction_review_30/data/source-checkpoint.json`. The
CR17/CR19/CR23/CR25 checkpoint directories are present under
`C:\Users\goe\Build\_archive\teikningayfirferd\`; they do not carry the same
single root `manifest.json` layout, so only the CR29-R3 checkpoint was used for
the byte-level manifest reconciliation.

The real 44-sheet professional reference collection and the 116-sheet
structural collection cited in earlier slices are **not present in this
workspace**. The available real professional development corpus is
`C:\Users\goe\Build\drawing-corpus\generalization-1` (19 families, 469 pages).
The WCU 49-page imperial bid set and the model-derived buildingSMART clinic /
BIM4LCA material remain external benchmark assets. The 44-sheet baseline of
**18 current comparisons / 10 distinct claims** is therefore protected by the
untouched comparison path and focused regression, not by re-running that absent
source.

## 2. Existing engine capabilities relevant to CR30

| Capability | State reused by CR30 |
|---|---|
| Native text/vector extraction; persisted spans | Used directly |
| Native drawing identity and set/series reconciliation | Used directly (`set_identity_reconciliation.series_key`) |
| R-J1 dimension chain | Unchanged; regression-protected |
| R-J2 foundation type/occurrence | Unchanged; regression-protected |
| R-J3 opening schedule | Unchanged; regression-protected |
| R-J4 opening property | Unchanged; regression-protected |
| Project property/level comparison (`CR3`) | Unchanged; its level tag identity is `TC10`-style, not generic `GK` |
| Measurement subject / A–G evidence | Not modified |
| V1/V2 comparison and findings lifecycle | Unchanged; the new rule uses the same findings lifecycle |
| CR9 issue grouping, Results, PDF, assistant | Reused unchanged |
| Adaptive analysis plan | Extended with the new check selection |
| CR29 OCR containment | Hardened in F1–F5; not otherwise touched |

## 3. Candidate assessment

### Candidate A — architectural/structural openings

- **Evidence:** the 75-page architectural set has a door/window schedule
  (11 types) and plan/elevation occurrences (128 printed marks); R-J3/R-J4
  already complete 128 schedule checks and 2 same-basis property checks.
- **Maturity:** highest (R-J3/R-J4).
- **Gap:** the available real corpus does **not** contain a coherent
  architectural+structural opening pair with a value-independent shared
  opening subject. The model-derived clinic is not a professional drawing set.
- **Decision:** not selected as a new workflow; R-J3/R-J4 are preserved.

### Candidate B — levels and vertical coordination

- **Evidence:** the 75-page architectural set prints explicit `GK`
  finished-floor levels (`GK +44,25`, `GK +35,25`, `GK +40,27`, `GK +40,25`,
  `GK +34,05`) on plans, elevations and sections. One pair of drawings differs
  by 20 mm on the rank-aligned 2nd-floor level.
- **Maturity:** medium. Existing CR3 compares `TC10`-style tagged levels; it does
  not establish storey identity for generic `GK` levels, and it does not
  rank-align a level set.
- **Reusability:** high; the check is discipline-agnostic and applies to any
  drawing that prints explicit `GK` levels.
- **Identity:** the storey level is identified by its **ascending rank within
  the page's distinct `GK` set**, corroborated by all-but-one agreeing levels
  and the datum anchor; the printed value is the property under comparison,
  never the identity.
- **Decision:** **selected.** It is the strongest combination of real evidence,
  existing maturity, value and a defensible value-independent correspondence.

### Candidate C — structural element/type consistency

- **Evidence:** the 20-page structural steel set contains named member
  designations with sections (`Mónisbiti 70×220`, `Biti 70×220`,
  `Timburreim 45×95`, `Gólfbitar 45×95`, `RHS 70×70×4`, `UNP 160`, …).
- **Maturity:** medium-high (R-J2 foundation types; G4D stage-E component
  designations).
- **Gap:** without an explicit member mark or a printed member schedule, the
  same generic noun (e.g. `Biti`, `Vegggrind`) legitimately carries several
  sections. Grouping by noun would produce false associations; grouping by the
  full `RHS`/`UNP` designation is tautological. No real type-mark/schedule
  relationship was available.
- **Decision:** not selected; the evidence does not support a defensible
  identity rule without inventing one.

## 4. Selection requirement applied

The selected workflow meets the CR30 selection requirement:

1. **Actual source evidence:** 8 pages in the real 75-page set carry ≥3 explicit
   `GK` levels; one real cross-drawing discrepancy exists.
2. **Existing maturity:** it reuses native spans, persisted identities, the
   set/series reconciliation, the rule/finding lifecycle, coverage, PDF and
   assistant.
3. **Reusability:** the rule is discipline-agnostic (`GK` role, rank alignment,
   set/series scope), not project-specific.
4. **Value to the drafter:** a cross-drawing floor-level inconsistency is a
   genuine coordination item that the previous engine could not surface.
5. **No equal-value identity:** the level rank and the corroborating levels
   establish correspondence; the printed value is the property compared.
6. **A meaningful completed check:** three aligned set comparisons, two
   consistent and one differing, plus explicit refusals.

## 5. Cross-discipline potential

The rule has **no discipline gate**. A controlled production-path fixture
(architectural `GRUNNMYND` vs structural `BURDARMYND`, same set/series, four
`GK` levels, one differing) produces the same advisory inquiry
(`tests/test_construction_review_30_level_consistency.py::test_cross_discipline_level_check_is_not_architectural_only`).
This demonstrates cross-discipline potential only. No real professional
architectural+structural level pair was available in this workspace, so
**real professional cross-discipline generalization remains unproven**.

## 6. Explicit non-goals

- No new OCR/raster development cycle.
- No new comparator, evidence store, schema or parallel pipeline.
- No weakening of subject/type identity, source authority or refusal rules.
- No promotion of equal values, shared marks, shared project numbers or nearby
  geometry to correspondence.
