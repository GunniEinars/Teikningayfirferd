# CONSTRUCTION REVIEW-25 — Real Source, Controlled Benchmarks and Rights

Status: source only, uncommitted, unreleased, not independently reviewed.

## Real professional source regression (PROVEN)

Preserved real runs were measured read-only on disposable copies with the CR25
engine. Full output: `snapshots/construction_review_25/real-regression.json`.

| Collection | Baseline | CR25 result |
|---|---|---|
| 44-sheet structural reference | 18 current comparisons (13 type-level + 5 grid), 10 distinct claims, 4 findings | **18 new pass rows (13 + 5), 0 cross-drawing rows, 4 findings before/after, 0 new findings** |
| WCU 49-page imperial architectural set | 244 supported dimensions, 0 comparisons, 3 documentary findings | unchanged; 0 comparisons, 0 findings |
| Icelandic 20-page mixed structural/plumbing set | 43 supported dimensions, 0 comparisons, 1 documentary finding | unchanged; 0 comparisons, 0 findings |

The 44-sheet engineering coverage remains partial/truthful; the five grid rows
and thirteen type-level rows are unchanged and no cross-drawing revision claim
was admitted on that real set. The preserved WCU and Icelandic sets do not
contain a subject-local cross-drawing callout, so the new authority correctly has
nothing to admit there.

Important distinction: the 13 type-level comparisons are not same-instance
agreements. They are type-level claims over the same printed mark and property.
The 5 grid comparisons are a different type-level correspondence family.

## CR24 model-derived clinic reclassification (PROVEN)

The CR24 Medical-Dental Clinic PDFs are controlled model-derived drawings, not
professional issued sheets. They were re-run through the CR25 production path
without changing the PDFs. Full output:
`snapshots/construction_review_25/cr24-clinic-reclassification.json`.

- `equal` and `changed` A-101/S-101 variants: page-note-only; previously 1 equal
  and 1 changed+inquiry; now **0 admitted cross-drawing comparisons and 0 new
  findings**, because no subject-local callout binds the marked subject to the
  referenced view.
- `same_base`: unchanged; two pre-existing documentary findings and no
  comparison.
- `unrelated_equal`, `different_mark`, `no_reference`, `wrong_project`: no
  cross-drawing admission.

This is the central CR25 adversarial result: the CR24 model-derived equality was
not proof of subject identity. It is retained as evidence of the old behaviour,
not as a current engineering result.

## Controlled CR25 subject-local benchmark (PROVEN)

Six controlled, production-pipeline PDF scenes were built in an external
workspace from the existing CORE-Q5 fixture conventions; no client content is in
Git. Full output:
`snapshots/construction_review_25/subject-local-benchmark-results.json`.

| Scene | Ground truth | CR25 outcome |
|---|---|---|
| subject-local equal | admitted equal | 1 admitted, 1 equal, 0 findings |
| subject-local changed | admitted, advisory inquiry | 1 admitted, 1 different, 1 inquiry |
| page note, subject outside referenced view | refused | 1 refused, precise reason, 0 findings |
| callout, subject outside referenced view | refused | refused by Q5, 0 findings |
| equal value, different mark | no correspondence | 0 pairs |
| missing reference | no correspondence | 0 pairs |
| ambiguous target view | refused | refused by Q5 |

PDF SHA-256 values and byte sizes are recorded in the JSON. These are
**controlled synthetic drawings**, not professional generalization.

## Authorized source research

### Glyn Davis Building Archive, University of Melbourne

The archive contains real structural drawing PDFs (e.g. S001, S003, S795), but
its own licensing page and every item record state
**CC BY-NC-SA 4.0**: non-commercial use only, creator credit required. It was
**not imported** or evaluated. Commercial-development use would require separate
permission. The archive also contains design-stage and unrelated building
records, so it must not be assumed to be one coherent issued set.

### Open Building Institute

OBI's licensing page declares its own module/structure designs and instructionals
**CC BY-SA**. Its library is published as Sweet Home 3D/3D model files and
technical module diagrams, and its structures are explicitly conceptual designs
that have not necessarily been prototyped. It is a lawful source class, but it is
not a coherent professionally issued 2D PDF drawing set with printed title
blocks, sheet revisions, independent view references and MEP sheets. No PDF
benchmark was imported in CR25; the source class is recorded as
**insufficient for the professional-PDF target**, not as an engine failure.

### Existing authorized classes

- Professional PDFs: WCU 49-page imperial set and the Icelandic collections
  already preserved outside Git.
- Educational/model-derived PDFs: CR24 Medical-Dental Clinic, BIM4LCA office
  models.
- Synthetic/counterfactual: CR25 subject-local scenes.
- Real professional architectural/structural/MEP PDF set with an independently
  printed cross-drawing subject relationship: **not acquired**. This remains the
  benchmark gate, not an engine claim.

## Rights and storage

- All real/source bytes stay outside Git under
  `C:\Users\goe\Build\_teikningayfirferd_benchmarks\` or the preserved corpus
  roots; no source bytes, client metadata or review ledger were committed.
- CR25 evidence JSON contains counts, hashes, reasons and sanitized fixture
  descriptions only.
- No provider, cloud, OCR model, VLM or network acquisition was used.
