# GENERALIZATION-4H — Review Coverage and Engineering Evidence

Date: 2026-11-07
Status: implemented in source, uncommitted, unreleased and not independently reviewed

This document describes what the application genuinely checks on the 44-sheet
native reference run, what it only extracts, what remains unresolved, and where a
reviewer should look. It is bound to the same source digest as the authority
audit: `6e553d311163cfb1edb41211289fe543bd05a4794e400a4fb3c8aca65c248a45`.

## 1. What is actually established

| Layer | What the application does | Count on the reference run |
|---|---|---:|
| Input | Reads registered PDFs and accounts for every selected occurrence | 44 inputs / 44 PDFs / 44 pages |
| Native extraction | Reads embedded vector text and geometry | 44 / 44 pages read from vector data |
| Alternative reading | Flags pages with no usable native text | 0 pages required OCR |
| Printed identity | Resolves the printed title-block identity | 44 resolved / 0 ambiguous / 0 unresolved |
| Dimension annotations | Extracts and classifies printed dimension evidence | 2,983 annotations |
| Supported annotations | Annotation has a complete association and bounded evidence | 1,485 |
| Ambiguous annotations | Association or context is not unique | 1,113 |
| Observed annotations | Printed value observed without a supported association | 217 |
| Refused annotations | Explicit deterministic refusal | 163 |
| Partial annotations | Evidence exists but is incomplete | 5 |
| Stage-D-or-higher geometric spans (includes stage E) | Value-independent measured geometry | 886 spans on 39 pages (884 D + 2 E) |
| Stage-E semantic subjects (subset of the 886) | Component designation + leader + footprint | 2 subjects |
| Stage-F cross-view correspondence | Validated printed relation + same subject | 0 |
| Stage-G comparison-admitted subjects | Subject identity admitted for comparison | 0 |
| Stored findings | Deterministic findings requiring review | 1 |

The only current engineering comparisons are type-level equality checks: 13
records representing 5 distinct `(type, property, direction, value)` claims.
They are not same-instance agreements and they are not findings.

## 2. What is only extracted, not checked

- Printed text, marks and dimension values are extracted regardless of whether a
  subject is admitted.
- Ambiguous annotations are preserved with their uncertainty; they are not
  counted as supported.
- Navigation references are extracted and resolved to target pages/views, but a
  navigation link is not an engineering subject correspondence.
- Stage-E component subjects are local to one view. A shared label or equal value
  is never cross-view correspondence.
- The OCR path in this run is inactive; 0 OCR annotations exist. OCR evidence,
  when present elsewhere, remains advisory until independent native geometry and
  scale corroborate it.

## 3. Navigation/reference coverage

| Measure | Count |
|---|---:|
| Printed reference records | 744 |
| Printed callouts | 494 |
| Target pages resolved | 744 |
| Reference links with a grounded source view | 573 |
| View links admitted (occurrences) | 289 |
| Distinct documentary relationships | 244 |
| Distinct target views | 104 |
| Distinct target drawings | 10 |
| Admitted cross-drawing links | 288 |
| Admitted same-drawing link (same revision) | 1 |
| Reciprocal page references | 224 |
| Reciprocal view links | 0 |
| Refused links | 45 |
| Unresolved links | 408 |
| Self references | 2 |
| Target engineering subjects found | 0 |
| Admissible property comparisons | 0 |
| Property comparisons written | 0 |

Review items after the G4H correction:

| Reason | Groups | Occasions |
|---|---:|---:|
| Target drawing present, unique printed target view not found | 20 | 158 |
| Source view not grounded | 6 | 33 |
| Revision-authority conflict | 0 | 0 |
| **Total requiring review** | **26** | **191** |

The 158 target-view-not-located items mean a detail heading with the callout
label was not found. That is not proof that the view is absent or the drawing is
wrong. The 33 source-view items mean the callout could not be assigned to a
grounded source view without guessing. Both are navigation review categories,
not engineering-subject conclusions. The projection reports 45 refused links;
the drawing-set review classifies printed callouts only, so its source-view
group has 33 occurrences.

## 4. Coverage denominators and missing facts

- Exact denominators exist for pages, identities and annotation rows.
- The reference layer counts occurrences and distinct relationships separately;
  “289” must not be read as 289 independent documentary relationships.
- There is no denominator for “all true drawing relationships” or “all
  engineering contradictions in the design”; those are not known. No completion
  percentage is computed for them.
- A drawing may be present in the package but the specific detail view may not be
  identifiable; this is reported explicitly rather than converted into a
  correctness claim.
- “Zero findings” is not a clean-review claim. The Results coverage card says so
  in Icelandic and the management/detailed reports repeat it.

## 5. Where to review

- **Results → Þekja greiningar → Sundurliðun þekju** — pages, identity,
  annotation statuses, stage D/E, OCR and the zero-not-clean note.
- **Results → Samanburðir** — 13 current records, 5 distinct claims, type-level
  scope, authority class and the why-not-more breakdown (25 pairs considered,
  13 admitted, 12 suppressed by subject anchoring, 0 refused).
- **Results → Teikningatengsl** — 289 admitted navigation occurrences, 244 view
  pairs, 10 target drawings, 0 subjects, navigation-only note, and per-link
  source/target evidence.
- **Results → Teikningapakkinn** — 191 reference-review occurrences in 26 groups,
  split into target-view-not-located and source-view-unresolved.
- **Comparison detail** — both PDF panes, values, units, scales and the explicit
  “type level, not a physical instance” scope.
- **Management/detailed PDFs** — the same facts, including the coverage
  breakdown, the five-distinct-claim note and the reference-review counts.

## 6. Presentation changes

- Coverage card: annotation status counts, stage-D spans, stage-E subjects,
  pages with geometric subjects and the zero-not-clean note.
- Comparison card: distinct-claim count, scope/authority badges, type-level note
  and the why-not-more block with localized reasons.
- Comparison detail: explicit identity scope.
- Reference card: admitted/refused/unresolved counts, distinct view pairs,
  target drawings/views, subject/comparison counts and the navigation note.
- Management and detailed reports: the same coverage and type-level wording;
  reference review counts use the corrected 191/26 figures.
- Assistant: comparison-count answer names the 5 distinct claims and the
  type-level scope; it never turns navigation into engineering correspondence.

## 7. Honest limits

- No human reviewer has validated these cases; the qualification package is
  pending.
- Installed/frozen GUI, native Save As and a production MAIN database were not
  used.
- The reference run is one authorized 44-sheet native collection; these coverage
  ratios are not a general statement about all drawing sets.
- A future OCR or raster path would need its own denominator and would not
  inherit these native-coverage claims.
