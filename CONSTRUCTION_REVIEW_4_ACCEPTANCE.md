# CONSTRUCTION REVIEW-4 — ACCEPTANCE

Status: implemented in source, uncommitted, unreleased, not pushed and **not
independently reviewed**. This is a self-acceptance record.

Overall for the bounded CR4 documentary scope: **ACCEPTABLE**.
For the broader multi-discipline construction-review objective: **PARTIAL** —
discipline-specific plumbing/HVAC/electrical/fire engineering review is not
implemented.

---

## 1. Gate results

| Gate | Result | Evidence |
|---|---|---|
| **A — Product breadth** | **PASS (bounded)** | Real plumbing (`Lagnir`) + electrical (`Raflagnir`) project `case-USK23020107` and structural-steel + plumbing project `case-USK24030047` are processed more usefully: their printed cross-document references are now recognised, resolved and reported. |
| **B — Actual review capability** | **PASS** | Four real advisory inquiries on the P/R project (`P0 000`, `P0 001`, `P2 013`, `R0 000`) and one on the B/P project (`B2 011`/`B201`); nine resolved documentary references on the P/R project. |
| **C — Drawing-set intelligence** | **PASS** | Resolution uses the complete selected run (all pages and printed identities), the existing relationship graph and the existing drawing-set review. No page-isolated matching. |
| **D — Correctness** | **PASS** | No invented links; no value-based correspondence; negative guards reject `K12`, `c400`, `S235`, `1:50`, unit-suffixed codes and cue-less codes; held-out and 30-sheet results unchanged; no duplicate references. |
| **E — Adaptive applicability** | **PASS** | The adaptive plan records R-D1 `selected` on pages with references and `not_applicable` on pages without; admission is native-only and cue-gated. V1/V2 execution is untouched. |
| **F — Bulk reliability** | **PARTIAL** | Folder-level runs of 39 pages (P/R) and 44 pages (structural) completed with source isolation and stable persistence; runtime impact +3 % to +10 % index. No 200-sheet benchmark, no resume/restart test of the new pass, no concurrent-worker stress. |
| **G — Professional integration** | **PARTIAL** | Review contract counts, drawing-set review projection, management PDF, detailed PDF and deterministic assistant were verified from persisted evidence. The actual Tauri/WebView2 Results screen, native Save As and installed/frozen GUI were **not** automated. |
| **H — Preservation** | **PASS** | 44-sheet: 13 comparisons and the R-H1 inquiry preserved; 30-sheet: references, 30 R-D1 inquiries and 17 comparisons identical; held-out: R-E1/R-E2 and 0 comparisons identical; CR1/CR2/CR3/AE-2A code untouched. |
| **I — Real-world evidence** | **PARTIAL** | Real non-structural files were used, but all were previously inspected (non-blind); no untouched real family exists in the authorized material. `case-USK23080234` is a declared held-out family but does not exercise the new capability. |

## 2. Required CR3 engineering-authority validation

CR3 was reviewed against the five required checks. **No demonstrated correctness
defect was found; CR3 is preserved unchanged.** The residual risks are:

1. A strict minority printed project number in one drawing series is an
   advisory documentary inquiry and is excluded from the property comparison; a
   1:1 tie or a two-page disagreement is refused. Different project numbers are
   never merged into one property comparison.
2. Level identity is the printed tag/property/direction scoped by the project
   datum; concrete-cover identity is the printed element-class label scoped by
   `(project, printed discipline)`. This is type-level, not physical-instance.
   A producer that omits the discipline and reuses one element-class label across
   disciplines could compare the same label across them; the finding is advisory
   and asks the engineer to confirm the building part.
3. Revision/issue is not used to exclude a page pair from the property
   comparison; a cross-revision change could appear as a project-property
   inquiry. It remains advisory and both drawing identifiers are shown.
4. `engineering_rules=complete` means all **implemented applicable** checks
   completed, not that the entire construction set received every possible
   engineering review. The Results and report wording is qualified, and any
   known gap marks the overall coverage partial.

These are documented residual risks, not demonstrated errors. No CR3 rewrite
was performed.

## 3. Verification performed

| Area | Command / evidence | Result |
|---|---|---|
| New CR4 tests | `pytest tests/test_construction_review_4_body_references.py` | 8 passed |
| Reference/reconcile/rules/drawing-set/Phase 22 | focused pytest set | 96 passed |
| CR1/CR2/CR3/AE-2A/G4/Q5–Q7 | focused pytest set | 166 passed, 2 skipped |
| Phase 5H/5I integrity after re-baseline | 4 test modules | 56 passed |
| Real P/R pipeline | 39 pages, isolated root | 44 refs, 10 resolved body refs, 34 missing occurrences, 4 R-D1 inquiries, 0 comparisons |
| Real B/P pipeline | 20 pages, isolated root | 10 body refs, 1 R-D1 inquiry, 0 comparisons |
| 44-sheet regression | fresh production pipeline | 13 comparisons preserved, R-H1 preserved, 1 new C50.003 inquiry |
| 30-sheet regression | fresh production pipeline | identical references/findings/comparisons |
| Held-out regression | fresh production pipeline | identical R-E1/R-E2, 0 comparisons, 0 new body refs |
| Management PDF | production builder, P/R run | 44 reference cases, 4 groups, 34 occurrences, 4 missing targets |
| Detailed PDF | production builder, P/R run | lists P0000, P0001, P2013, R0000 with the drawing-set review |
| Assistant | deterministic `answer_question` | 4 findings, 15 drawings with open items; no invented identifier |
| Frontend | `npm run typecheck`, `test:layout`, `test:analysis`, `test:analysis-copy`, `test:assistant-context` | passed; layout 146/146 |
| Rust | `cargo test` (MinGW PATH) | 177 unit + 3 integration passed, 1 ignored |

### Full Python suite (one process, 2026-11-08)

`pytest tests -q` recorded **3175 passed, 33 skipped, 17 failed** in 28:25.
Two of the failures were CR4 version-expectation tests
(`CORE-Q3`/`G4D`), which were corrected to `INDEX_RULE_VERSION` 2.9.12 and
verified individually. The remaining 15 are not CR4 regressions:

- 13 OCR title-block identity tests on synthetic raster pages
  (`test_ocr_stage3_real.py` and two `test_real_drawing_verkis_regression.py`
  cases). No OCR, identity, model or extraction code changed in CR4; this is the
  known OCR-identity baseline family in this environment.
- `test_detection.py::test_package_has_no_network_or_ai_imports` reports the
  pre-existing `run_liveness.py: socket` audit finding.
- `test_stage4b2r_remediation.py::test_inapplicable_pairs_do_not_downgrade_completed_coverage`
  expects the pre-CR3/AE-2A coverage status; the uncommitted CR3/AE-2A coverage
  limitations (deferred R-C1/R-G1 and undisclosed discipline) now truthfully make
  the overall status `partially_analyzed`. CR4 did not add those limitations and
  did not change that test.

The single-process suite is not claimed as a clean pass. The focused CR4,
reference/rule, CR/AE/G4/Q and Phase 5H/5I suites passed as recorded above.

## 4. Not verified

- Native Tauri/WebView2 Results rendering and the view-reference inspector.
- Installed/frozen GUI, native Save As, installer, release and MAIN/USB data.
- A 200-sheet workload, concurrent-worker stress and resume/restart of the new
  pass.
- An untouched (truly blind) real drawing family.
- Discipline-specific engineering review of plumbing, HVAC, electrical or fire
  systems.
- Independent adversarial review.

## 5. Release-preservation status

- No commit, push, tag, release, installer, package or distribution.
- No installed data, MAIN, PILOT or USB artifact was modified.
- The working tree also contains the pre-existing uncommitted CR1/CR2/CR3/AE-2A
  work; it was preserved and not rewritten.
- `INDEX_RULE_VERSION` 2.9.12 re-queues existing indexes; old runs are not
  silently reinterpreted.
