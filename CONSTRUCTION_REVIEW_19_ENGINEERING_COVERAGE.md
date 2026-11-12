# CONSTRUCTION REVIEW-19 — Product-wide engineering coverage

**Status:** measured from the actual CR19 WCU run (49 pages), the actual source
owners and the CR10–CR18 records. This is a strategic assessment, not a new rule
implementation.

---

## 1. Runtime snapshot (WCU, 49 pages)

| Measure | Value |
|---|---|
| pages / registered sources | 49 / 1 PDF |
| views | 112 |
| native annotations | 1,073 |
| supported / ambiguous / observed / refused / partial | 244 / 331 / 346 / 151 / 1 |
| admitted measurement subjects | 129 `feature_span` (+1 marked-element subject in the semantic layer) |
| withheld subject candidates | 84 |
| comparisons (V1/V2 current) | **0** |
| documentary findings | **3** (R-D1 1, R-E1 1, R-E2 1) |
| R-J1 chains | 8 qualified / 8 exact / 0 disagreements |
| R-J2 foundation | not applicable |
| R-J3 opening schedule | not applicable |
| R-J4 opening property | not applicable |
| references | 140 (10 resolved unique, 122 self, 7 target absent, 1 ambiguous) |
| view-reference links | 13 admitted navigation links, 0 admitted target engineering subjects |
| coverage status | `partially_analyzed` |

The zero comparisons are not a software failure: WCU has no admitted
value-independent comparison partner. The product must say so, and does.

---

## 2. Capability matrix by engineering area

| Area | Existing method(s) | Executes on WCU? | Qualifies real subjects? | Completes engineering checks? | Authority / limitation |
|---|---|---|---|---|---|
| Architecture — plans/sections/elevations | view detection, annotation geometry, feature spans | yes (112 views) | yes (129 feature spans) | partial: geometric spans only | generic spacing, no building-element class |
| Architecture — doors/windows | R-J3 schedule, R-J4 opening property | no (no schedule) | no | no | working on the 75-page fixture; blocked on WCU by missing schedule |
| Architecture — room/space identity | none beyond printed labels | no | no | no | unsupported from PDF alone |
| Structural — dimensions/chains | R-J1, feature spans, R-I1 | yes (8 chains) | yes | yes for 8 exact chains | advisory arithmetic; no member design check |
| Structural — foundations | R-J2 | no | no | no | working when `Undirstaða` type view exists |
| Structural — member sizes/classes | profile designations, type-level subjects | partial | 1 marked-element subject | no | no general member schedule comparator |
| Civil/site | drawing references, views | references only | no | no | no site-specific rule |
| Plumbing/heating | references, dimensions | references/dimensions only | no MEP semantic subject | no | no pipe/equipment schedule or system check |
| HVAC | references, dimensions | references/dimensions only | no MEP semantic subject | no | no duct/equipment schedule or system check |
| Electrical | references, dimensions | references/dimensions only | no MEP semantic subject | no | no circuit/equipment schedule check |
| Fire protection | references, dimensions | references only | no | no | unsupported |
| Schedules | R-J3/R-J4, project properties | n/a on WCU | n/a | n/a | working on controlled architectural data |
| Drawing references | R-D1/R-D2, references/reconcile | yes (140) | documentary | 3 inquiries | package/reference evidence, not design defect |
| Revision consistency | CORE 3B | not applicable | no | no | requires proven printed revision pair |
| Within-discipline comparison | V1 native, CORE 3A cross-view | no admitted pair | no | no | subject/relationship authority missing |
| Cross-discipline coordination | none | no | no | no | **unsupported**; no coherent native multi-discipline real source yet |
| Duplicate submission | duplicate-submission adapter | no | n/a | n/a | working on the real archive pair |
| Grid systems | CORE-Q10/Q12, CR1/CR2 | grid not exercised on WCU | no | no | requires confirmed cross-page grid correspondence |
| Project/document identity | title block, R-E1/R-E2 | yes | documentary | 2 inquiries | no design authority |

---

## 3. What actually completed

Real completed engineering checks on WCU:

* 8 R-J1 dimension chains, all exact within integer-mm rounding, 0 disagreements;
* 129 geometric feature-span subjects (type-level/geometric, not building
  elements);
* 3 documentary package/reference inquiries;
* no V1/V2 comparison, because no admitted comparison partner exists.

Controlled checks proven on production-shaped fixtures (not WCU):

* R-J2 foundation type/occurrence consistency (116-sheet structural collection);
* R-J3 opening type membership and R-J4 same-basis opening property (75-page
  architectural collection);
* CORE 3A cross-view and CORE 3B cross-revision V1 comparisons on controlled
  drawings;
* duplicate-submission equality on a real archive pair;
* grid-subject comparison on a confirmed cross-page grid system.

These are **separate evidence bases** and are not mixed into WCU claims.

---

## 4. Why full-product coverage is still partial

1. **Subject association, not text extraction, is the binding constraint.** On
   WCU, 84 subject candidates remain withheld; 27 lack a unique feature line on
   both boundaries and 34 have a missing/competing feature on one boundary.
2. **A geometric span is not a building element.** The product correctly refuses
   to convert `feature_span` into a wall, beam or physical instance.
3. **No real multi-discipline native source is available.** CR14/CR15/CR18 found
   no coherent native architectural + structural + MEP project with a
   value-independent shared subject. The BIM4LCA models are IFC, not
   office-produced PDFs.
4. **Specialist rules exist only where a schedule/type surface exists.** There is
   no fire, civil, electrical or HVAC semantic check.
5. **Comparison admission is relationship-gated.** WCU has 13 navigation links
   but no admitted target engineering subject; a link is not a correspondence.

---

## 5. Most valuable next capability after CR19

**Recommendation: a value-independent subject-correspondence layer that turns an
already-admitted feature span into a comparison only when a validated printed
callout/view reference localizes a target subject in a related view or drawing.**

Why this one:

* it directly addresses the binding constraint (129 admitted subjects, 0
  comparisons);
* it reuses the existing `view_references`, `printed_callouts`,
  `source_pointer`, A–G subject evidence and `compare_dimension_pairs` owners;
* it can be developed on the model-derived BIM4LCA benchmark (same element,
  different view) without claiming professional drawing generalization;
* it preserves the product's value-independent identity rule and the refusal
  behaviour when the target subject is absent.

It is **not authorized or started** by CR19. It requires a new source-evidence
gate and a separate authorization. If the source evidence cannot supply a
value-independent target subject, the second candidate is an MEP
schedule/type consistency check using the BIM4LCA HVAC/ELE models; that would add
a new discipline-specific surface but is less immediately connected to the
current user workflow.

---

## 6. Product truth statement

The product is not a complete engineering reviewer. On the CR19 WCU run it:

* reads every page natively;
* extracts real dimension evidence;
* completes 8 arithmetic chain checks;
* admits 129 geometric subjects;
* reports 3 documentary inquiries;
* admits **0** engineering comparisons and **0** dimension findings.

It reports that outcome as partial coverage. Zero findings are not a clean bill
of health.
