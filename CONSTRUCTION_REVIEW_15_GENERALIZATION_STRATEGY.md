# CONSTRUCTION REVIEW-15 — Generalization Strategy

Date: 2026-11-09

## 1. Principle

The product must improve at reviewing **unfamiliar** drawings, not at passing
familiar tests. A change is admitted only when real evidence supports it and it
reuses the existing architecture rather than adding a parallel pipeline.

## 2. What the real evidence showed

On the acquired real 7-discipline US set, the current full review produced:

- complete native extraction (49/49 pages, text + vector),
- no scale authority (49/49 views `unresolved`),
- no engineering subjects/chains/comparisons,
- `engineering_gap_reason = no_comparable_subjects`.

The earliest incorrect assumption in the reasoning chain was therefore **scale
convention**: the recogniser understood only the metric ratio `1:N`, while genuine
imperial offices print `N/D" = F'-0"`. This is a drawing-convention gap, not a
project-specific rule, and it blocks the entire measurement chain for a large class
of real offices.

## 3. Why the selected advance is the scale convention (and not a new
cross-discipline check)

The task allows a bounded, independently useful **prerequisite** when the real
data does not yet support a defensible cross-discipline subject/property
comparison. That is exactly this situation:

- No real cross-discipline subject with a value-independent identity is present in
  the acquired set. There is no grid correspondence, no shared admitted subject on
  a cross-view or cross-revision pair, and no architectural↔structural opening
  correspondence with independent anchors.
- Inventing such a correspondence would violate the correctness gate.
- Scale recognition is required by *every* downstream measurement, is reusable
  across all imperial offices, can be tested across conventions, and fails closed.

Therefore the selected advance is **imperial architectural scale recognition**,
implemented once in a shared parser and consumed by the existing scale-dependent
path. It is **not** another documentary rule and **not** a filename/text-pattern
rule.

## 4. Reused architecture (no new pipeline, comparator, store or schema)

- `bim_engine/scale_convention.py` — new, dependency-free shared parser
  (`SCALE_CONVENTION_VERSION 1.0.0`). Converts metric `1:N` and imperial
  `N/D" = F'-0"` to one unitless denominator.
- `drawing_views._scale_tokens` — uses the parser; candidate views become explicit
  when a real declaration exists. `VIEW_DETECTION_VERSION 1.5.0`.
- `dimension_annotations` scale reads (`_read_scales`, `_title_has_scale`,
  standalone-mark classification) — use the parser.
  `DIMENSION_ANNOTATION_VERSION 2.16.0`.
- `tagged_dimensions` chain scale read, `cross_view_comparison` and
  `duplicate_submission` scale re-parse, `printed_callouts` heading cleanup — use
  the same parser so a persisted imperial scale is never misread downstream.
- `constants.INDEX_RULE_VERSION 2.9.12 -> 2.9.13` re-queues pages so view/annotation
  scale evidence is rebuilt. No schema migration, no comparator change, no
  provider/OCR/VLM/scheduler change.

## 5. Eligibility / correspondence authority for the prerequisite

- A view's scale is `explicit` **only** when a complete printed scale label exists
  (metric ratio or imperial architectural label). A ratio embedded in a note is
  not a standalone label.
- Imperial denominators are converted exactly (`1/8" = 1'-0" -> 96`,
  `1/4" = 1'-0" -> 48`, `1" = 30'-0" -> 360`) and bounded by the same
  `5..500` acceptance the metric path already uses.
- Measurement still requires the printed value to corroborate the drawn span within
  the existing 2 % tolerance **at the declared scale**. A non-agreeing span stays
  `ambiguous`/`observed`, never `supported`.
- The parser never establishes a subject, a correspondence or a comparison. Subject
  binding and comparison admission remain the existing engine's authority.

## 6. The method direction for a future cross-discipline check (not implemented)

The reusable relationship the engines already support is:

1. two legitimately related drawings (existing cross-drawing graph);
2. compatible view/level context (existing view + scale authority);
3. a value-independent anchor (explicit mark, component designation, grid axis,
   printed view reference);
4. compatible element class and property;
5. compare independent property observations through the unchanged comparator;
6. record agreement / disagreement / ambiguity / refusal.

This slice advances step 2 (scale authority) on a real imperial set. Steps 3–5
remain **BLOCKED BY ENGINEERING EVIDENCE** on the acquired corpus: the US set
supplies no admitted value-independent subject. The exact required source package
is a coherent multi-discipline set whose drawings carry an explicit, value-
independent subject (printed element mark or component designation) on at least two
related views *and* a matching scale/unit convention the engine can validate.

## 7. What is explicitly NOT done

- No invented physical-instance identity.
- No speculative architectural↔structural opening correspondence.
- No new comparator, evidence store, planner, schema or parallel pipeline.
- No imperial **linear unit** support (feet/inches as mm) — a distinct future slice.
- No discipline-classifier change for US conventions — a distinct, independently
  actionable gap.
