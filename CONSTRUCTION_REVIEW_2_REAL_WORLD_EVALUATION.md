# CONSTRUCTION REVIEW-2 — Real-World Evaluation

## 1. Evaluation status

**Non-blind.** The known 44-sheet, 116-sheet and 19-family collections were
already inspected in earlier slices. They are regression evidence, not blind
generalization evidence. No previously untouched authorized real collection was
available in this session. This is an explicit limitation, not a claim of
cross-office or cross-discipline generalization.

The real 44-sheet evidence is recorded in
`snapshots/construction_review_2/evaluation.json`. No drawing content is
committed.

## 2. The real 44-sheet collection (project 17184)

Run `run-20261108-141500-e3853ee4`, 44 pages, preserved in an isolated disposable
copy. CORE-Q10 finds confirmed grid systems on 19 pages. CORE-Q12 evaluates 171
page pairs / 177 systems.

### Before this slice (CONSTRUCTION REVIEW-1)

| Metric | Value |
|---|---|
| CORE-Q12 confirmed systems | 2 |
| Value-independent axis pairs matched | 5 |
| Admitted grid comparisons | 5 |
| Equal grid comparisons | 5 |
| Different grid comparisons | 0 |
| Grid findings | 0 |
| Existing general type-level comparisons | 13 |
| Stored findings | 1 (R-H1 identifier inquiry) |

The 5 spans on the two confirmed pairs are:

| Axis pair | Orientation | Printed value (both pages) |
|---|---|---|
| A9–A10 | H | 5,820 mm |
| A10–A11 | H | 7,400 mm |
| A11–A12 | H | 7,580 mm |
| A12–A13 | H | 7,580 mm |
| A13–A14 | H | 7,400 mm |

### After this slice (CONSTRUCTION REVIEW-2)

| Metric | Value |
|---|---|
| CORE-Q12 value-agreement confirmed systems | 2 |
| Value-independent structural confirmed systems | **2** |
| Q12-corroborated structural systems | 2 |
| Value-independent axis pairs admitted | **5** |
| Equal grid comparisons | 5 |
| Different grid comparisons | **0** |
| Grid pairs refused | 0 |
| Grid findings | 0 |
| Existing general comparisons preserved | 13 |
| Existing stored findings preserved | 1 |
| Engineering complete | true |

**Result:** the structural rule reproduces exactly the two real, legitimate grid
correspondences the accepted rule already proved. It does **not** invent a new
real pairing. Both real pairs happen to have agreeing printed values, so they do
not exercise the different-value path in real data.

The structural proof for both real pairs records:

* `correspondence_qualification = "value_independent_structural"`;
* `q12_value_agreement_corroborated = true`;
* `printed_value_used_for_correspondence = false`;
* `physical_instance_identity = false`;
* the contract's identity inputs contain no printed value.

## 3. Real-value agreement is not used as identity

The two real pairs are confirmed by the same structural inputs whether the
printed values agree or not:

* two independent page-scoped native grid classifications;
* one contiguous shared canonical axis interval (A8–A12 and A12–A15);
* native grid-line coordinates and the same declared scale cohort;
* the same stored-coordinate progression direction;
* native, current, agreeing project/drawing/discipline authority;
* an existing shared-section page relationship.

The printed values are observed and compared afterwards. The synthetic proof in
Section 4 removes their agreement while keeping every structural input, and the
correspondence still holds.

## 4. Different-value proof (production pipeline, synthetic)

Two materialised PDFs with a real title block, native grid lines, printed axis
labels, a printed dimension line and a real relationship row were indexed and
compared through the production path:

* left: A8–A9 = 7,380 mm, A9–A10 = 5,820 mm;
* right: A8–A9 = 7,380 mm, A9–A10 = 6,000 mm;
* same project, discipline, scale (1:100), orientation, progression and
  shared-section relationship.

| Method | A8–A9 | A9–A10 |
|---|---|---|
| CORE-Q12 value-agreement rule | would confirm | **refuses the whole pair** (different values) |
| Value-independent structural rule | confirms | **confirms** |
| Existing comparator | equal | **different** |
| Finding | none | 1 advisory inquiry (`conflicting_dimension`, `inquiry`) |

This is the required proof that correspondence is established before the values
are compared. It is synthetic; it does **not** establish a real-world defect.

## 5. Refusals and false-positive review

The structural rule was tested adversarially on real PDFs:

| Case | Correspondence | Comparison |
|---|---|---|
| Equal values, no independent relationship | candidate | none |
| Equal values, competing drawing identity | ambiguous | none |
| Equal values, reversed stored view | ambiguous | none |
| Equal values, different scale cohort | candidate | none |
| Equal values, changed/stale source hash | insufficient | none |
| Equal values, different project | ambiguous/unsupported | none |
| Different values, unambiguous structure | confirmed | advisory inquiry |
| Same values but inconsistent native spacing | ambiguous | none |

The real 44-sheet run produced 0 unsupported physical-instance claims, 0 invented
relationships, 0 false engineering comparisons and 0 new findings.

A refused grid candidate still makes engineering coverage partial through the
existing mechanism; a different-value comparison does not, because the analysis
completed and produced a legitimate engineering result.

## 6. Bulk performance

All measurements are on the same host, isolated disposable copies, one process.

### 44-page collection

| Measurement | Result |
|---|---|
| Full V1 comparison pass, three runs | 3.26 s / 4.54 s / 4.45 s (median **4.45 s**) |
| Final verification run | **3.66 s** |
| CONSTRUCTION REVIEW-1 recorded pass | 2.88 s |
| Value-independent projection, three runs | 4.24 s / 3.98 s / 4.01 s |
| CORE-Q12 value-agreement projection, three runs | 2.52 s / 5.17 s / 4.26 s |

The dominant cost is the existing per-page CORE-Q10 grid classification (2.5–5.2 s
of noise on this host), not the new structural evaluation. The structural
evaluation reuses the one classification and adds only the per-pair structural
checks. The observed full-pass increment is ~1.6 s; it is within the same order
as the existing classification variance.

### 20-page non-grid collection (`case-USK24030047`)

| Measurement | Result |
|---|---|
| Full V1 comparison pass | **60.6 ms** |
| Grid correspondence | `not_applicable` (no grid subjects) |

The pass short-circuits before the cross-page classification when no grid subject
exists, so non-grid collections pay essentially nothing.

### Bounded execution

* Candidate page pairs are restricted to the reconciled relationship graph.
* There is no all-pairs scan.
* Same-content work is unchanged.
* No new index, OCR, provider or network work is performed.
* **A 200-sheet figure is not measured and is not reported as measured.**

## 7. Integration verification

* Persisted evidence: 5 current grid comparison rows, each carrying the
  value-independent contract, identity inputs, observed value inputs,
  qualification and `physical_instance_identity=false`.
* Review contract 1.41.0 exposes the new counts; current comparisons 18 (13
  existing + 5 grid), distinct current claims 10.
* Detailed PDF 1.5.15 contains the `Hnitnetssamsvörun — gildisfrjáls kerfi`,
  `— gildisfrjáls ásapör` and `— frábrugðin gildi` rows; the management PDF
  contains the value-independent narrative sentence.
* The deterministic assistant 1.3.3 answers the “why not more comparisons?”
  question with the 2 value-independent systems, 5 compared spans and the
  statement that the correspondence did not require equal values.
* The source Tauri/WebView2 Results UI was **not** exercised natively in this
  session. TypeScript typecheck, 146/146 layout checks and the four desktop
  contract scripts passed.
* Native Save As, installed/frozen GUI and installer behavior were **not**
  exercised.

## 8. What was not found

* **No real different-value correspondence** was found in the available real
  collections. The real confirmed pairs are legitimate equalities.
* No real plan-to-section, plan-to-detail, cross-discipline or
  physical-instance correspondence met the evidence standard. The earlier
  GENERALIZATION-4E–4G finding (no admitted source and target same-subject pair)
  still holds.
* No blind evaluation was possible.
* A false shared-section relationship would produce a false different-value
  candidate. The structural rule trusts the same independently admitted
  relationship CORE-Q12 trusts; it does not invent a new relationship type. Every
  result remains advisory and requires human engineering review.

Consequently Gate B (different-value capability) is proven synthetically and at
the production integration boundary, but its **real-world** engineering usefulness
is **PARTIAL**, not proven.
