# ADAPTIVE ENGINE-2A — Real-World Evaluation

Evaluation of the native grid-axis span measurement-subject class against the
existing 44-sheet reference collection.

Status: implemented in source, unreleased, not independently reviewed.

## 1. Evaluation corpus and provenance

- **Collection:** the existing 44-drawing reference collection used by earlier
  CORE slices. The source PDFs were not modified. A disposable copy of the 44
  drawing PDFs was scanned into an isolated data root; the original collection
  was left untouched.
- **Baseline run:** `run-20261108-133926-c9e00a95` (current pre-change source).
- **Final run:** `run-20261108-141500-e3853ee4` (ADAPTIVE ENGINE-2A source).
- **Pipeline:** normal `extract -> index -> detect` path with the accepted V1
  native comparison enabled, no provider, no OCR, no VLM, no network.
- **Excluded input:** a 47-page report PDF present in the same folder was not a
  drawing and was excluded from the disposable source subset.
- **Blindness:** **none.** This collection is the known reference set used during
  earlier development. No untouched real drawing family was available in this
  session. Synthetic production-shaped PDFs are used for focused tests and
  negative cases, but they are never presented as unseen real data.

## 2. Baseline vs final

| Measure | Baseline | Final |
|---|---:|---:|
| Printed dimension annotations | 2,983 | 2,983 |
| Supported annotations | 1,485 | 1,485 |
| Ambiguous / observed / refused / partial | 1,113 / 217 / 163 / 5 | 1,113 / 217 / 163 / 5 |
| Stage A / B / C | 385 / 446 / 1,266 | 385 / 446 / 1,266 |
| Stage D | 884 | 809 |
| Stage E | 2 | 77 |
| Distinct semantic-subject identities | 19 | 88 |
| Native grid-axis span subjects | 0 | 75 |
| Distinct grid-axis pair identities | 0 | 69 |
| Equal comparisons | 13 | 13 |
| Different comparisons | 0 | 0 |
| Stored findings | 1 (pre-existing R-H1 drawing-set identifier inquiry) | 1 (same) |

The stage-D decrease is not lost evidence: 75 previously stage-D rows are now
stage E because a value-independent grid-axis subject was admitted. The D+E
population is unchanged. All 13 pre-existing equal comparisons and the stored
finding are preserved.

## 3. Grid classification and subject-layer counts

The existing read-only classifier reported:

| Classification | Count |
|---|---:|
| `grid_axis_span_confirmed` | 108 |
| `inset_or_face_dimension` | 9 |
| `insufficient_scale_evidence` | 1 |
| `ambiguous_axis_identity` | 7 |
| `ambiguous_geometry` | 10 |
| `non_grid_dimension` | 1,350 |

The new subject layer produced:

| Outcome | Count |
|---|---:|
| Admitted grid-axis subjects | 75 |
| Distinct grid-axis pair identities | 69 |
| Pages with admitted subjects | 19 |
| Horizontal / vertical | 59 / 16 |
| 1:100 / 1:50 | 38 / 37 |
| Withheld total | 60 |

Withheld reasons:

| Reason | Count |
|---|---:|
| Confirmed grid span, but existing stage D not qualified | 32 |
| Inset/face reading | 9 |
| Competing existing explicit element subject | 1 |
| Scale relationship unresolved | 1 |
| Ambiguous printed axis identity | 3 |
| No unique grid-axis identity | 1 |
| No unique native grid line (ambiguous geometry) | 10 |
| Endpoints do not resolve to two distinct labels of one family | 3 |

Total subject candidates: 135 (108 confirmed + 27 grid-adjacent refusals).

The 75 admitted observations share 69 identities because duplicate chain-level
readings of the same axis pair share the same value-independent identity.

## 4. Engineering usefulness

This is not merely an increased stage-E count. Each admitted subject now tells the
reviewer what the measurement represents:

- the two printed grid axes (canonical labels);
- the displayed orientation;
- the explicit scale;
- the native grid-line coordinates;
- the measured grid-line separation;
- the page and view provenance;
- the documentary printed value;
- the explicit property meaning (`grid_span_length`).

That is a genuine engineering conclusion about a measured relationship. It is
still **type-level** and **page-scoped**: it is not a physical grid-line instance
and it is not a cross-drawing agreement.

The deterministic assistant's coverage facts read 75 grid subjects / 69 distinct
identities / 0 comparison-admitted from the real contract, and its overview and
why-not-compared answers state the missing cross-page authority.

## 5. Manual evidence review

The source was inspected visually through rendered crops of the actual PDFs. The
crops are not committed because they contain drawing content.

Positive examples inspected:

- a horizontal grid span between two identified axis labels, where the
  dimension line crosses both native grid lines and the printed value matches the
  native grid-line separation under the declared scale;
- a vertical grid span between two identified axis labels;
- the same axis pair on a second sheet at a different declared scale;
- a second horizontal pair on a different sheet.

In each case the axis labels, the two native lines, the dimension line and the
scale were visible in the crop and agreed with the persisted evidence.

Negative / withholding examples inspected:

- an inset/face reading printed shorter than the native grid-line separation; the
  subject was withheld, not admitted;
- a confirmed grid span whose annotation did not reach the existing stage D
  because the recorded terminations do not bound the recorded span; the subject
  was withheld;
- an annotation near multiple axis-compatible lines; the axis identity was
  ambiguous and the subject was withheld;
- a visually plausible grid span classified as ambiguous geometry; the subject
  was withheld (a false negative, not a false admission);
- one annotation that already carried an explicit leader-bound component subject;
  the existing subject was preserved and the grid candidate was recorded as
  competing evidence, not promoted alongside it.

No false grid admission was found in the inspected examples. This is a bounded
manual review, not an exhaustive audit of all 75 rows.

## 6. False-positive review

- Matching printed values do not create subjects: two equal values on different
  axis pairs remain two identities (tested).
- A value matching a different pair's geometry does not borrow that pair's
  identity (tested).
- A shorter inset reading is refused (tested and observed in the real set).
- A confirmed grid span whose stage D is not qualified is withheld (observed 32
  times).
- An existing element subject wins; the grid candidate is withheld (observed
  once).
- No comparison or finding was created from any grid subject. The comparator
  still consumed only its existing evidence.

## 7. Comparison coverage

**No grid-axis comparison was admitted.** This is intentional:

- `grid_axis_span` is page-scoped; cross-page grid identity is
  `not_established`;
- CORE-Q12 grid correspondence is read-only evidence and is not comparison
  authority;
- a shared axis label or equal printed value is never correspondence;
- no comparison-partner authority exists for the new subject class.

The subject is qualified evidence, not a completed comparison. The review
contract, Results and both PDFs state this explicitly. The 13 pre-existing
type-level equal comparisons remain the run's comparison result.

## 8. Runtime and resource cost

- Read-only classification plus candidate building over the 44-page final
  database: **2.74 s total, ~62 ms/page**.
- The full 44-sheet indexing session measured 17.7 s after vs 24.2 s before;
  this is not a controlled benchmark and is reported only as "no visible
  regression in this session".
- The indexing path reuses the already-decoded geometry; the existing
  once-per-page geometry test passes.
- No new dependency, provider call, OCR inference or network access was added.

## 9. Known limitations

1. **Strict stage D:** 32 confirmed grid spans are withheld because the existing
   annotation-level measured-span rule is not qualified. The grid classifier is
   not allowed to establish stage D by itself in this slice.
2. **Classifier false negatives:** 10 visually plausible spans are classified
   `ambiguous_geometry` and withheld. This is the existing CORE-Q10 classifier's
   conservative behaviour, not a new admission.
3. **Page-scoped identity:** the subject is not a physical grid-line instance
   and cannot be compared across pages/drawings in this slice.
4. **Type-level only:** a grid-axis pair is a type-level relationship.
5. **One competing explicit subject:** the grid candidate is preserved as
   competing evidence rather than admitted alongside the existing element
   subject.
6. **No untouched real corpus:** the evaluation is non-blind and uses the known
   reference collection. Synthetic fixtures are used for focused tests, not as
   unseen real data.
7. **No installed/frozen GUI acceptance:** this slice does not build or install a
   package, and does not exercise the installed application or native Save As.
8. **OCR/VLM/provider:** not exercised and not changed.

## 10. Real versus synthetic evidence

- **Real:** the 44-sheet reference collection, its baseline/final runs, the
  aggregate counts, the manually inspected crops and the preserved comparisons.
- **Synthetic:** the 12 focused tests use production-shaped PDFs through the real
  extraction/indexing/detection/report path to prove positive and negative
  behaviour deterministically, including rotation, ambiguity, conflicting values
  and persistence. They are qualification fixtures, not claims about a new real
  drawing family.
