# CONSTRUCTION REVIEW-4 — IMPLEMENTATION

Status: implemented in source, uncommitted, unreleased and not independently
reviewed. No schema migration, provider, OCR model, VLM, scheduler, installer,
installed-data or release change.

---

## 1. Selected capability

**Cue-gated printed body-text drawing-reference recognition for compact and
prefixed sheet identifiers, integrated into the existing documentary
reference → resolution → R-D1 → drawing-set-review path.**

The capability is documentary coordination. It establishes that a sheet prints a
reference to another drawing, resolves that reference against the drawings in the
selected run, and reports an unresolved reference as an advisory inquiry. It
never creates an engineering subject, a physical-instance identity, a
comparison, a confirmed defect or a cross-discipline engineering claim.

## 2. Exact source changes

| File | Change |
|---|---|
| `bim_review_engine/bim_engine/references.py` | Inflected cue stems (`teikn*`, `drawing*`, `sj[áa]`, `vís*`); `_BODY_REFERENCE_CUE_RE`; conservative compact/prefixed code patterns; native-only cue-gated `_extract_body_references`; abbreviation-period handling; shape/unit/grade/date guards; title-block skip; per-normalized-identifier span dedupe. |
| `bim_review_engine/bim_engine/rules.py` | R-D1 `3.0.0 → 3.1.0`; `_body_series_prefix`/`_series_family`; body-text references use their printed drawing series (and same-letter series family) to distinguish a missing sheet from an external reference. |
| `bim_review_engine/bim_engine/detection.py` | Collection prefix/arity extraction splits a printed identifier on `-`, `.` and whitespace, so `P1 -11`/`B1 036` have the same series structure as `C50.101`. |
| `bim_review_engine/bim_engine/constants.py` | `INDEX_RULE_VERSION` 2.9.11 → **2.9.12**; `RULE_SET_VERSION` 3.3.0 → **3.4.0**. |
| `bim_review_engine/tests/test_construction_review_4_body_references.py` | 8 focused tests (admission, negative guards, trailing period, OCR refusal, self reference, resolution, missing-target inquiries, contract/assistant). |
| `snapshots/phase5h/`, `snapshots/phase5i/` | Re-baselined through the logged Phase 5H/5I generators (required because `constants.py` is tracked). |
| `CONSTRUCTION_REVIEW_4_*.md`, `AGENTS.md`, `ARCHITECTURE.md`, `README.md`, `TESTING.md`, `CHANGELOG.md` | Required documentation. |
| `snapshots/construction_review_4/` | Sanitized evaluation counts (no drawing content or images). |

No change was made to the comparator, `skill_dimension`, `native_dimension_comparison`,
`grid_axes`, `grid_correspondence`, `project_property_consistency`, the schema,
`report_pdf.py`, `review_contract.py`, the assistant code, the Rust shell or the
desktop UI.

## 3. Admission rules

A body-text code becomes a reference only when **all** of the following hold:

1. The text run has `evidence_origin == "native"`. OCR-only and fused-with-OCR
   runs are refused in this slice (an OCR digit misread must not create a
   documentary finding).
2. The run is not inside the page's title-block region; the title block is the
   page's own identity.
3. An explicit reference cue occurs in the same sentence, before the code:
   `teikn*` (including `teikningu`, `teikningar`, `sérteikn.`), `drawing*`,
   `dwg`, `sheet`, `sjá`/`sja`, `sbr.`, `ref.`, `see`, `refer*`, `vís*`.
   The gap is at most 32 characters and contains no sentence terminator. A
   period immediately after an abbreviation (`teikn.`, `sbr.`) is part of the
   cue, not a boundary.
4. The code has a conservative sheet-code shape:
   - dotted: `C50.003`
   - separated: `P0 000`, `P1 -11`, `P2-04`, `S-006`, `B2 011`
   - compact: `B201`
   - structured: `21031-TC-902-20000-1-10-025`
   - numeric composite: `85.01-101`
   The token must contain an upper-case letter and a digit, or be a numeric
   composite with a decimal/separator group.
5. It is not a material/concrete grade (`S235`, `C400`), nominal diameter
   (`DN15`), standard (`EN 10025`), paper size (`A0`–`A4`), explicit scale
   (`1:50`), date, or a code followed by a unit (`B1 036 mm`). A lower-case
   token such as `c400` is never a printed sheet code.
6. It does not overlap an already-admitted reference with the same normalized
   identifier. Two **different** codes on one printed line (`P0 000 og P0 001`)
   are both admissible.

The reference is stored with its exact printed raw identifier, normalized
identifier, source span/anchors, context line, `method="body_text_reference_cue"`,
`evidence_origin="native"` and a confidence of 0.7 (drawing-word cue) or 0.6
(other cue).

## 4. Resolution and review statement

The existing `reconcile.py` resolves the new reference exactly as any other
reference:

- exact single target → `resolved_unique` + a `drawing_mentions_drawing`
  documentary relationship;
- self reference → `resolved_self`, no finding;
- no target → `target_absent`;
- two or more exact targets → `ambiguous` (R-E2 owns the duplicate).

R-D1 groups unresolved references by normalized identifier. For a body-text
reference only, the drawing-series prefix is derived from the **printed raw
token**:

- an explicit separator (`P0 000`, `B2 011`, `C50.003`) gives the series
  directly;
- a compact token (`B201`) uses the longest imported series prefix it starts
  with;
- a series that matches an imported series, or shares its alphabetic series
  family (`P0` vs imported `P1`, `R0` vs `R1`), is a **missing** sheet;
- a series with no printed relation to the imported set is **external** and
  creates no finding.

The result is a severity-`inquiry` R-D1 finding with the exact source anchor
text and coordinates. It is explicitly not a confirmed defect and not a claim
that the sheet is absent from the formal issue register.

## 5. Normal full-analysis execution path

```
select project folder
→ discovery / extraction / index              (references.py, per page)
→ reconcile                                    (relationship graph, statuses)
→ detection                                    (R-D1 among ALL_RULES)
→ review contract / findings / comparisons
→ Results + view-reference inspector
→ management and detailed PDFs                 (drawing_set_review)
→ deterministic assistant                      (findings/contract facts)
```

The capability is not a test helper and does not require a developer command. It
runs when a normal full analysis indexes a page with native text. The adaptive
plan records R-D1 as `selected` on pages whose `reference_count` is non-zero and
`not_applicable` on pages with no references; the plan is observational and does
not replace V1/V2 execution.

## 6. Versions

| Version | Before | After |
|---|---|---|
| `INDEX_RULE_VERSION` | 2.9.11 | **2.9.12** |
| `RULE_SET_VERSION` | 3.3.0 | **3.4.0** |
| R-D1 `rule_version` | 3.0.0 | **3.1.0** |
| `CONTRACT_VERSION` | 1.42.0 | unchanged (no contract-shape change) |
| `COVERAGE_VERSION` | 1.11.0 | unchanged |
| `REPORT_VERSION` | 1.5.16 | unchanged |
| `ASSISTANT_VERSION` | 1.3.4 | unchanged |
| schema | v18 | unchanged |

`INDEX_RULE_VERSION` re-queues existing indexes so the new references are
rebuilt. A new analysis is required for the capability; old persisted runs keep
their history but are not silently reinterpreted.

## 7. What is deliberately not implemented

- No discipline-specific plumbing/HVAC/electrical/fire engineering check.
- No physical-instance identity, clash detection or cross-discipline subject
  correspondence.
- No raster line/termination detector; OCR-only body references are refused.
- No new dashboard, database, relationship store, scheduler or PDF builder.
- No change to CR1/CR2/CR3, grid, type-level, cross-view, cross-revision or
  duplicate-submission logic.
