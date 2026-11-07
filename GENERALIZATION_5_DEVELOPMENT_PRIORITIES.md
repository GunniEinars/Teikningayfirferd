# GENERALIZATION-5 — Evidence-Based Development Priorities

Date: 2026-11-07
Status: **evidence-dependent decision PENDING the human pilot**
Provisional technical ranking: **provided separately, not a decision**

## 1. Decision status

The mission requires the next development milestone to be justified by real
engineering usefulness, not merely additional parser coverage. No qualified
reviewer has used the source application for the six cases or the
manual-vs-assisted trials. Therefore:

- the **final priority decision is pending**;
- the ranking below is a **provisional technical candidate list**, derived from
  persisted evidence and observed application behavior, not from reviewer work;
- no candidate is authorized for implementation by this document.

The final decision must use
`GENERALIZATION_5_PILOT_RESULTS.json` after the six decisions and six trial
measurements are recorded.

## 2. What the current evidence actually shows

### 2.1 Navigation is well covered, but the remaining review items are concentrated

| Reason family | Groups | Occurrences | Meaning |
|---|---:|---:|---|
| `no_printed_view_label_match` | 20 | 158 | The target drawing is present, but no unique printed target view heading equals the callout label. |
| `source_view_unresolved` | 6 | 33 | The callout cannot be assigned to a grounded source view without guessing. |
| **Total** | **26** | **191** | Two common evidence gaps, not 191 independent problems. |

The largest single group has 24 occurrences from 3 source drawings; the next
has 20 from 7 source drawings; two more have 19 and 16. Resolving the target
view heading or the source view for one group can remove many review items.

### 2.2 Engineering subject identity is still the binding constraint

- 0 target engineering subjects;
- 0 same-subject matches;
- 0 comparison-ready property relationships across 289 navigation occurrences;
- 0 stage-F cross-view correspondences and 0 stage-G comparison-admitted
  subjects;
- 2 stage-E local semantic subjects;
- 13 type-level comparison records representing 5 distinct value claims.

The 13 records are real, deterministic and type-level. They are not
same-instance agreements. Additional comparison classes would require
value-independent subject identity and independent ground truth that this run
does not contain.

### 2.3 The application is truthful but not yet reviewed by a human

- The zero-not-clean note, the type-level scope note, the distinct-claim count
  and the navigation-only note are present in the Results UI and both report
  kinds.
- The comparison and view-reference details show both PDF panes and the
  recorded evidence.
- The deterministic assistant agrees with the contract.
- Native Save As and installed/frozen operation are not verified.
- No reviewer has judged whether the evidence presentation is actually useful.

### 2.4 The reviewer capture is durable but not in the app

The append-only sidecar is validated, provenance-bound and separate from engine
evidence. The reviewer must run a command to record a decision. Whether that
friction is a real problem is exactly what the pilot must measure.

## 3. Provisional technical candidates

The list is ordered by the strength of the current evidence. Ordering is not a
decision and does not authorize implementation.

### P1 — Printed target-view heading resolution (navigation coverage)

- **Observed problem:** 158 of 191 review occurrences, 20 groups.
- **Frequency:** highest; the top group alone has 24 occurrences.
- **Engineering correctness risk:** low if the existing fail-closed rules are
  preserved; the work is to locate an already-printed heading, not to infer a
  new relationship.
- **Expected coverage:** up to 158 review occurrences if the headings exist and
  are printed in a form the current parser misses; unknown until the reviewer
  checks a sample.
- **Effort:** medium; existing `drawing_views`/`printed_callouts`/heading
  resolution path, no new pipeline.
- **Independent ground truth:** the printed target heading itself; the reviewer
  can confirm it directly.
- **Regression risk:** medium; must not admit a bare marker bubble or a
  non-unique heading.

### P2 — Source-view grounding (navigation coverage)

- **Observed problem:** 33 occurrences in 6 groups; one group has 16.
- **Frequency:** second; concentrated in a few source drawings.
- **Engineering correctness risk:** low if containment/line geometry remains
  fail-closed and distance guessing is not introduced.
- **Expected coverage:** up to 33 occurrences.
- **Effort:** medium; existing `view_segmentation`/`drawing_views` path.
- **Independent ground truth:** the printed source view boundary and heading.
- **Regression risk:** medium; a wrong source view would be worse than an open
  question.

### P3 — In-app reviewer capture

- **Observed problem:** the durable record is a CLI sidecar; the app has no
  qualification panel.
- **Frequency:** once per task; six qualification decisions and six trial
  records.
- **Engineering correctness risk:** low if the sidecar remains the record and
  the app only writes it; high if a second mutable review store is introduced.
- **Expected coverage:** improves pilot participation and reduces transcription
  errors; does not add engineering coverage.
- **Effort:** medium; UI plus a bridge command, no engine change.
- **Independent ground truth:** not applicable; it is a workflow feature.
- **Regression risk:** medium if it touches the existing review workspace.

### P4 — Evidence highlighting precision

- **Observed problem:** the application labels evidence as approximate
  (“Punktstaðsetning” / “Nálguð staðsetning”); comparison and reference details
  show point anchors rather than exact rectangles for some records.
- **Frequency:** affects every comparison/reference detail the reviewer opens.
- **Engineering correctness risk:** low if the underlying evidence is unchanged;
  this is a presentation/precision improvement.
- **Expected coverage:** improves reviewer speed and trust; no new comparisons.
- **Effort:** medium.
- **Independent ground truth:** the source PDF region.
- **Regression risk:** low-to-medium; must not imply precision the evidence does
  not have.

### P5 — Review-list triage

- **Observed problem:** 191 items in 26 groups; the package already groups by
  reason and shows group counts.
- **Frequency:** every review session.
- **Engineering correctness risk:** low if the grouping and reason codes are
  preserved.
- **Expected coverage:** improves navigation of existing questions; no new
  evidence.
- **Effort:** low.
- **Independent ground truth:** not applicable.
- **Regression risk:** low.

### P6 — Same-instance cross-view subject identity

- **Observed problem:** 0 same-subject cross-view cases in the real corpus.
- **Frequency:** not demonstrated.
- **Engineering correctness risk:** high; a wrong same-instance claim is a
  serious engineering error.
- **Expected coverage:** unknown; no independent ground truth in this run.
- **Effort:** high; requires a new value-independent subject binding and a
  validated view relationship.
- **Independent ground truth:** absent.
- **Regression risk:** high.
- **Status:** **blocked** until a real case with independent ground truth is
  found. Do not implement a F.3-only heuristic.

### P7 — Additional engineering comparison classes

- **Observed problem:** no subject identity or independent ground truth for a
  new class.
- **Frequency:** not demonstrated.
- **Engineering correctness risk:** high.
- **Expected coverage:** unknown.
- **Effort:** high.
- **Independent ground truth:** absent.
- **Regression risk:** high.
- **Status:** **blocked** behind P6.

### P8 — Raster/OCR performance and accuracy

- **Observed problem:** 0 OCR pages in this 44-sheet native run; OCR was not
  required.
- **Frequency:** zero on this target collection.
- **Engineering correctness risk:** medium; OCR evidence remains advisory until
  native geometry and scale corroborate it.
- **Expected coverage:** depends on a different raster/image-only corpus.
- **Effort:** high.
- **Independent ground truth:** a human reading of the scanned drawing.
- **Regression risk:** medium.
- **Status:** not justified by this native run; relevant only if the pilot
  target is a raster collection.

### P9 — More coverage explanations

- **Observed problem:** none observed; the zero-not-clean, type-level,
  navigation-only and distinct-claim notes are present and truthful.
- **Frequency:** not demonstrated as a problem.
- **Engineering correctness risk:** low.
- **Expected coverage:** presentation only.
- **Effort:** low.
- **Independent ground truth:** not applicable.
- **Regression risk:** low.
- **Status:** no evidence of a need; do not expand the interface speculatively.

## 4. Decision matrix to complete after the pilot

Score each candidate after the human data is available. Use observed values,
not estimates.

| Candidate | Demonstrated reviewer problem | Frequency | Correctness risk | Expected coverage | Effort | Independent ground truth | Regression risk |
|---|---|---|---|---|---|---|---|
| P1 target-view heading | pending | 158 occurrences / 20 groups | low if fail-closed | up to 158 | medium | printed heading | medium |
| P2 source-view grounding | pending | 33 / 6 | low if fail-closed | up to 33 | medium | printed view boundary | medium |
| P3 in-app capture | pending | 12 tasks | low if sidecar-only | pilot friction | medium | n/a | medium |
| P4 evidence highlighting | pending | every detail | low | reviewer speed | medium | source PDF | low-medium |
| P5 review triage | pending | 191 / 26 | low | navigation | low | n/a | low |
| P6 same-instance identity | not demonstrated | 0 | high | unknown | high | absent | high |
| P7 new comparison classes | not demonstrated | 0 | high | unknown | high | absent | high |
| P8 raster/OCR | not demonstrated | 0 pages | medium | different corpus | high | human reading | medium |
| P9 coverage wording | not demonstrated | n/a | low | presentation | low | n/a | low |

## 5. Decision rules

After the pilot:

1. If the reviewer's largest observed time sink is locating the target view or
   source view, and the printed heading/boundary is confirmable, prioritize P1
   or P2.
2. If the reviewer reports that the evidence highlighting is insufficient or
   misleading, prioritize P4 before adding coverage.
3. If the reviewer cannot efficiently triage the 191 items, prioritize P5.
4. If the reviewer finds the CLI recording burdensome or error-prone,
   prioritize P3; keep the append-only sidecar as the authoritative human
   record and do not mix it with engine evidence.
5. Do not prioritize P6/P7 unless the pilot produces a real same-subject case
   with independent ground truth.
6. Do not prioritize P8 unless the pilot target is a raster/image-only
   collection.
7. Do not prioritize P9 unless a reviewer demonstrates a specific misleading or
   missing coverage statement; the current wording is already truthful.

## 6. Explicit non-decision

No parser, comparator, evidence store, schema, provider, OCR/VLM, scheduler,
installer or release change is authorized by this document. The current source
is ready for the pilot, not for another speculative geometry workstream.
