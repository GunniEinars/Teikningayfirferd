# PHASE 14 — GUI V2 ACCEPTANCE BLOCKER FIX: GENUINE RELATIONSHIP EVIDENCE AND HONEST COMPLETION

Status: **offline code/fixture correction and verification complete; the installer
build, installation and GUI launch gates remain explicitly unexecuted and require
operator authorization.**

Honesty legend: **PROVEN** = observed directly from code/runtime/tests here;
**IMPLEMENTED** = a production change was made; **VERIFIED** = a specific runtime
path was exercised here; **NOT VERIFIED** = needs another environment/provider/
reviewer; **LIMITATION** = a boundary intentionally left in place.

- **Authoritative root** (`git rev-parse --show-toplevel`):
  `…/Yfirferð teikninga númera sniða` (the accented-`sníða` sibling was not used).
- **No installer was built, installed or launched; no GUI was opened. No live
  provider call was made. V2 remains off by default. No installed database,
  SLN21/DEMO21 project or real client drawing was accessed, opened, resumed,
  migrated or copied.** All work used disposable `tmp_path` synthetic projects.
- Accepted source commit of the failing GUI acceptance:
  `1f346bcd2d515b505b2ebfa0ec615da0fa8f77ec`.

---

## 1. Exact original cause

**PROVEN** (traced in code, reproduced end-to-end, and confirmed against the
preserved acceptance artifacts).

The accepted Gate B synthetic fixture (`tests/_v2_realistic_fixture.py`) joined the
native sheet and its raster counterpart through a **test helper**:

```python
run_pdf_run(root, pdfs, edges=(("native-a.pdf", "scan-b.pdf"),))
```

`run_pdf_run` wrote that edge directly into `relationship_edges` *after* indexing
(`_pdf_fixture.add_page_relationships`). Production reconciliation
(`bim_engine/reconcile.py`) is a **pure function of stored evidence** (identities
and printed references) and clears/rebuilds the graph on every `index`. The normal
GUI sequence runs `extract → index → detect → visual`, so the `index` step removed
the injected edge. With no evidence-backed relationship:

- `build_cross_drawing_graph(...).candidate_pairs()` became **empty**;
- `skill_router` routed no cross-drawing pair, so `dimension_consistency` never
  compared the two sheets;
- the raster sheet's readability gap was closed by its localized model read, and
  no question remained, so the run reported
  `engineering_complete=true`, `partial_coverage=false`, `unresolved_mandatory=0`.

The preserved acceptance database
(`%TEMP%\kilo\v2gui-20261016-1\prep\realistic_conflict\data\bim_review.sqlite3`)
confirms this: it contains only the native self-reference and two `identity_of_page`
edges — **no** native↔raster edge — and its `analysis_mode_selected` event records
`{"engineering_complete": true, "partial_coverage": false, "unresolved_mandatory": 0,
"open_questions": []}`.

A faithful local reproduction (same fixture, structured `--offline-responses`)
produced exactly the same result pre-fix (`engineering_complete: true`,
`open_questions: []`).

## 2. Genuine source reference added to the new fixture

**IMPLEMENTED / VERIFIED.** New fixture
`tests/_v2_gui_acceptance_fixture.py`. It matches the production resolver's real
capability (`bim_engine/references.py` extracts a printed drawing identifier placed
as a standalone token, classified by marker geometry; `reconcile` resolves it
against a page's drawing identity):

- the **native** sheet prints a real section callout (`SECT` glyph + marker `1`
  above the token) whose token is the counterpart's drawing number
  `90071-ST-902-60100-1-00-A41`; and
- the **raster** sheet's *filename* is that drawing number, so the engine derives
  its identity from the file name (a scan has no text layer).

**Nothing is injected.** `project_gui_acceptance` calls
`run_pdf_run(root, gui_acceptance_pdfs())` with **no** `edges`. The accepted Gate B
fixture and its hashes/bindings are unchanged. The new native PDF bytes differ
(SHA-256 `26f958d8a21a…` vs the accepted `c80335315229…`), and the structured
offline response fixture is regenerated fresh for this project (bound to its own
`page_uids` + source SHA-256 set); no old binding is reused.

## 3. Evidence that production `index` discovers and preserves the relationship

**PROVEN.** After the production `extract`+`index` path, then a forced re-`index`
(the exact work the GUI `index` step performs), `tests/test_v2_gui_acceptance.py`
asserts and observes:

```
ref: {reference_type: "callout_target",
      raw_identifier: "90071-ST-902-60100-1-00-A41",
      resolution_status: "resolved_unique",
      resolved_target_page_uid: <raster page>}
identity: {full_identifier: "90071-ST-902-60100-1-00-A41", agreement: "filename_only"}
edge: drawing_references_drawing  <native> -> <raster>  resolved_unique
candidate_pairs() == 1 ; resolved_page_pairs() == 1   (before AND after re-index)
```

Because the edge rests on the printed reference (stored evidence), the normal
`index`/`reconcile` step **keeps** it. An injected/unsupported edge cannot survive
that step — which is the point.

## 4. Full extract → index → detect → visual result

**VERIFIED** through the real bridge child process
(`desktop/bridge/bim_bridge.py pipeline`), DEV-gated, on a disposable synthetic
root (`tests/test_v2_gui_acceptance.py::test_full_pipeline_yields_the_ab_discrepancy_and_the_bc_control`):

- `--step index` (rebuild graph) → relationship preserved (1 resolved pair);
- `--step detect` → ok;
- `--step visual --analysis-mode v2_engineering --v2-localized-escalation
  --offline-responses <regenerated fixture>` → the V2 pass runs, persists and
  returns its envelope.
- `provider_live == false`, `live_requests == 0`, `provider_requests >= 1` (the DEV
  offline fixture only — no network).

## 5. GRID A-B discrepancy and GRID B-C matching-control results

**VERIFIED.**

- Exactly **one** `interpreted` finding: `GRID A-B`, values `["9400", "9700"]`,
  `evidence_class == "interpreted"` (never `verified`),
  `binding_reconstructed == 1`; `persisted_findings.inserted == 1`.
- **GRID B-C** `5000/5000` control (`build_fixture(..., control=True)`): the pair is
  genuinely admitted for comparison (`comparison_ready_admitted >= 1`) and produces
  **no** finding (`persisted_findings.inserted == 0`).
- Unrelated dimensions (`GRID C-D`, the detail value, the marker) do not bind to
  the compared element.
- Source page, coordinates and human-verification status survive persistence: the
  review contract's `visual_finding` carries `evidence.source_locations` and the
  finding requires human review.

## 6. Correct incomplete-review behaviour when a required comparison is missing

**IMPLEMENTED / VERIFIED.** New mandatory question origin
`required_comparison_not_performed`
(`bim_engine/v2_engineering_policy.COMPARISON_NOT_PERFORMED_ORIGIN`), emitted by
`bim_engine/specialist_planning._required_comparison_questions`:

> A page whose native text was insufficient has **no** native evidence; its only
> evidence is a model reading. When that reading is comparison-ready — a
> **model-localized, element-bound grid-span measurement** — the review must
> corroborate it against the counterpart drawing, which requires a **resolved
> relationship edge**. If the page has none, the required comparison was not
> performed and the review must not report itself complete.

Narrow by construction:

- a natively-readable drawing (no alternative read) is never affected — an
  independent drawing set with no cross-references stays complete
  (`test_independent_native_drawings_are_not_flagged_incomplete`);
- an unreadable page whose model reading is **not** element-bound is never affected;
- the resolution is a **resolved relationship edge**, never a further page read, so
  it justifies no paid perception.

**Reproduction of the original failure** (`tests/test_v2_gui_acceptance.py::
test_empty_candidate_pairs_is_not_reported_complete`): the accepted fixture PDFs
without any cross-reference (zero candidate pairs) run through the same production
sequence now report `engineering_complete=false`, `partial_coverage=true`,
`unresolved_mandatory >= 1`, with the `required_comparison_not_performed` question —
and **no** fabricated conflict finding. Against the pre-fix code the same run
reported `engineering_complete=true` / `open_questions: []`, so the regression is
non-vacuous.

## 7. GUI / report contract verification

**IMPLEMENTED / VERIFIED.**

- The review contract (`review_contract.py`) already projects
  `analysis_mode.v2` (`engineering_complete`, `partial_coverage`,
  `unresolved_mandatory`, `open_questions`) — the new origin appears in
  `open_questions`; asserted directly.
- `jobs.rs` lifts `engineering_complete=false`/`partial_coverage=true` onto the job
  as `visual_incomplete` ("Lokið að hluta"); the TS layout contract
  ("results view renders the analysis-mode/partial-coverage note") passes.
- `report_pdf.py` now copies the contract's `analysis_mode` projection into the
  report model and adds an explicit Icelandic caveat when a V2 run is not complete
  ("Greiningin er ÓLOKIN verkfræðileg yfirferð …"); asserted via
  `collect_report_data` (`test_pdf_report_surfaces_the_partial_engineering_review`).

## 8. Regression and independent review results

**VERIFIED (own tests).** Applicable suites run here:

- Python engine: `python -m pytest tests -q` → **1574 passed, 6 skipped** (the 6
  skips are environmental/opt-in); includes the 9 new GUI-acceptance tests.
- Desktop: `npm run typecheck` (clean) and `npm run test:layout` → **39/39 passed**.
- Rust: `cargo test` (mingw) → all binaries pass.
- Packaging guards: `workspace_paths`, `release_publish`, `qualification`,
  `toolchain` test scripts → all passed.

**Independent adversarial review (performed; two focused reviewers, separate
context, research-only, no edits).**

- Review A (genuine source relationship discovery; index/reconciliation
  durability; native/raster pairing; DEV-only fixture isolation; guard weakening):
  **PASS on every focus.** It independently reproduced the stored rows
  (`callout_target`/`resolved_unique`), the filename-derived raster identity, a
  forced re-index preserving the pair, and a direct probe showing an injected edge
  *is* removed by `reconcile` (so the test is meaningful). Confirmed defects: two
  **low-severity fixture issues only** — (D1) a mis-named guard test that asserted
  equality instead of distinctness, and (D2) an inaccurate docstring claim about
  reused source bytes. Both are **fixed** here (the guard now compares real source
  bytes and the docstring is corrected; the test count grew to 9).
- Review B (false-complete review semantics; narrowness; paid-perception safety;
  determinism; observability; V1 compatibility): **PASS on every focus; zero
  confirmed defects.** It traced the new origin to a *mandatory* blocker in both
  the coarse coverage and the ledger, confirmed the three fail-closed narrowness
  gates, confirmed no paid read is proposed (`_marginal_resolution_gain` False),
  confirmed deterministic ids/ordering, and confirmed the V1 path is unaffected.
  Its recommended hardening (require `page_completeness`; distinct `subject_key`; a
  negative report-caveat test) is **implemented** here.

Per the change rules this is an implementation-owner summary with independent
review notes — **not** a certification, and not a substitute for the eventual
installed-GUI acceptance.

## 8a. Documented boundaries / limitations

- `reconcile` is a pure function of *stored evidence* (identities + reference
  rows); it cannot distinguish a fabricated *reference row* from a printed one
  (though it will not resolve a reference whose target identity does not exist).
  The correction guards the *edge* injection the original fixture used; a
  fabricated reference row is outside its scope (Review A, non-defect boundary).
- `_required_comparison_questions` suppresses the question when the page
  participates in *any* resolved relationship, whereas its stated resolution is "a
  resolved relationship edge **and** a performed comparison". If a resolved
  counterpart carried no comparable reading, the question would not be raised; the
  relationship-scope requirement still requires both-endpoint evidence, so this is
  a nuance, not a false-complete (Review B, non-defect concern).
- A genuinely independent scanned sheet whose element-bound reading has no
  counterpart in the collection remains `partial` (resolution is a relationship
  edge, never a further read). Intended policy boundary.

## 9. Git commit and clean working tree

Recorded after the qualified commit (see the repository history); the working tree
is clean at the recorded commit. The exact SHA and push status are stated in the
final delivery message.

## 10. Is an updated DEV build required?

**YES.** The packaged/DEV application resolves its engine through a PyInstaller
*onedir* bundle (`desktop/src-tauri/src/bridge.rs` →
`<app>/engine/bim_bridge.exe`). The completion rule
(`specialist_planning.py`, `v2_engineering_policy.py`) and the report caveat
(`report_pdf.py`) are **engine** changes, so the installed DEV application will not
reflect them until the engine bundle is rebuilt into a new DEV installer. The
synthetic fixture itself lives under `tests/` and is generated by operator tooling
from the source tree; it needs no bundling.

## 11. Shortest safe next step for GUI acceptance (not executed)

**NOT EXECUTED (requires separate operator authorization).**

1. Rebuild the DEV installer from the accepted commit (new DEV version), with the
   updated engine bundle.
2. Build the GUI acceptance project from the **new** fixture and regenerate its
   structured offline fixture with the existing tool:
   `python tools/v2_offline_fixture.py --data-dir <new project> --out <root>/responses.json`
   (and `--control` for the B-C control), entirely offline.
3. Launch the DEV app; run `heild` with the DEV V2 mode selected; confirm the
   GRID A-B `interpreted` finding appears on record, the GRID B-C control yields no
   finding, the run shows "Lokið að hluta", and no live provider request is made.

No application was built, installed or launched as part of this phase.

---

## Provenance of this change

- New: `bim_review_engine/tests/_v2_gui_acceptance_fixture.py`,
  `bim_review_engine/tests/test_v2_gui_acceptance.py`,
  `PHASE14_GUI_ACCEPTANCE_BLOCKER_FIX_REPORT.md`.
- Engine: `bim_engine/v2_engineering_policy.py` (new origin constant),
  `bim_engine/specialist_planning.py` (`_required_comparison_questions` + wiring),
  `bim_engine/report_pdf.py` (analysis-mode projection + caveat).
- Docs: `ARCHITECTURE.md` §17, `README.md` (limitations), `TESTING.md` §16,
  `CHANGELOG.md`, and a supersession note on
  `PHASE13_OFFLINE_V2_FIXTURE_REPORT.md`.
- Unchanged: `tests/_v2_realistic_fixture.py` (Gate B fixture), `bim_engine/reconcile.py`,
  all Rust/TS application code, provider prompts/models, packaging.
